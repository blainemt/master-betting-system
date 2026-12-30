
import os, math, warnings, functools
import numpy as np
import pandas as pd
import lightgbm as lgb
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, brier_score_loss
from scipy import stats

print = functools.partial(print, flush=True)
warnings.filterwarnings("ignore")
ROOT = "/workspace/master-betting"
os.chdir(ROOT)
OUT = "research/creative/work/gb206"

legs = pd.read_parquet(f"{OUT}/stage2_kalshi_legs.parquet")
print(f"Loaded stage2_kalshi_legs.parquet: {legs.shape}, sports={legs['sport'].value_counts().to_dict()}")

def cluster_edge(df, ask_col="ask", y_col="y_side", gcol="game_key"):
    n = len(df)
    if n < 20: return None
    g = df.groupby(gcol, observed=True).agg(sr=(y_col, "sum"), sa=(ask_col, "sum"), c=(y_col, "size"))
    G = len(g)
    if G < 5: return None
    hit = g["sr"].sum() / n
    ask = g["sa"].sum() / n
    diff = hit - ask
    resid = (g["sr"] - g["sa"]) - g["c"] * diff
    se = math.sqrt(max((G / max(G - 1, 1)) * float((resid ** 2).sum()) / (n ** 2), 1e-12))
    z = diff / se
    p = float(2 * stats.t.sf(abs(z), df=max(G - 1, 1)))
    return dict(n=int(n), G=int(G), ask=round(float(ask), 4), hit=round(float(hit), 4),
                edge_pp=round(float(diff*100), 2), se_pp=round(float(se*100), 2), z=round(float(z), 2), p=round(p, 5))

# 1. Per-sport LightGBM + TreeSHAP on gh029 Kalshi settled contracts (ask 0.85..0.98)
for sp in ["NBA", "NHL", "NCAAB"]:
    sub = legs[(legs["sport"] == sp) & (legs["ask"] >= 0.85) & (legs["ask"] <= 0.98)].copy()
    print(f"\n==================== KALSHI {sp} (ask 0.85..0.98, n={len(sub):,}) ====================")
    if len(sub) < 50: continue
    print("  OVERALL:", cluster_edge(sub))

    # Market type x side
    rows = []
    for (mt, sd), grp in sub.groupby(["market_type", "side"]):
        st = cluster_edge(grp)
        if st and st["n"] >= 30:
            rows.append(dict(market_type=mt, side=sd, **st))
    if rows:
        print("  By market_type x side:")
        print(pd.DataFrame(rows).sort_values("edge_pp").to_string(index=False))

    # Key splits for NHL & NCAAB (NBA splits already seen, still print top ones)
    splits = [
        ("side_first == 1 (aligned)", sub["side_first_aligned"] == 1),
        ("side_first == 0 (opposed)", sub["side_first_aligned"] == 0),
        ("spread <= 0.02", sub["spread_side"] <= 0.02),
        ("spread > 0.04", sub["spread_side"] > 0.04),
        ("quote_age <= 1m (fresh)", sub["quote_age_min"] <= 1),
        ("quote_age > 30m (stale)", sub["quote_age_min"] > 30),
        ("mp - ask >= +0.01", sub["mp_minus_ask"] >= 0.01),
        ("mp - ask < -0.02", sub["mp_minus_ask"] < -0.02),
        ("CLV > +0.005", sub["clv"] > 0.005),
        ("CLV < -0.005", sub["clv"] < -0.005),
        ("saturated == 1", sub["saturated"] == 1),
    ]
    if sp == "NBA":
        splits += [
            ("YES & l10_min >= 30 & cv <= 0.15", (sub["side"] == "yes") & (sub["l10_min"] >= 30) & (sub["l10_min_cv"] <= 0.15)),
            ("YES & (l10_min < 24 | cv > 0.20)", (sub["side"] == "yes") & ((sub["l10_min"] < 24) | (sub["l10_min_cv"] > 0.20))),
            ("NO & l10_min >= 32 & cv <= 0.15", (sub["side"] == "no") & (sub["l10_min"] >= 32) & (sub["l10_min_cv"] <= 0.15)),
            ("NO & (l10_min < 26 | cv > 0.20)", (sub["side"] == "no") & ((sub["l10_min"] < 26) | (sub["l10_min_cv"] > 0.20))),
        ]
    srows = []
    for name, mask in splits:
        st = cluster_edge(sub[mask])
        if st: srows.append(dict(signal=name, **st))
    if srows:
        print("  Signal splits:")
        print(pd.DataFrame(srows).to_string(index=False))

    # LightGBM + TreeSHAP (n_jobs=2!)
    feat_cols = ["ask", "spread_side", "mp_minus_ask", "quote_age_min", "model_age_min", "minutes_to_tip",
                 "is_no", "is_prot", "side_first_aligned", "main_lean_strength", "line_minus_main", "saturated"]
    if sp == "NBA":
        feat_cols += ["l10_min", "l10_min_sd", "l10_min_cv", "l10_starter_rate", "is_b2b", "rest_days", "is_home"]
    sub["mt_code"] = sub["market_type"].astype("category").cat.codes
    feat_cols.append("mt_code")

    X = sub[feat_cols].apply(pd.to_numeric, errors="coerce")
    y_bin = sub["y_side"].values
    y_exc = sub["excess"].values

    dates = sorted(sub["date_et"].unique())
    split_idx = max(1, int(len(dates) * 0.7))
    tr_mask = sub["date_et"].isin(dates[:split_idx]).values
    va_mask = ~tr_mask

    if tr_mask.sum() >= 100 and va_mask.sum() >= 50:
        gbm = lgb.LGBMRegressor(
            n_estimators=120, max_depth=4, num_leaves=12, learning_rate=0.04,
            min_child_samples=40, subsample=0.8, colsample_bytree=0.8, n_jobs=2, random_state=42, verbose=-1
        )
        gbm.fit(X[tr_mask], y_exc[tr_mask])
        preds = gbm.predict(X[va_mask])
        va_df = sub[va_mask].copy()
        va_df["pred_exc"] = preds
        q80, q20 = np.quantile(preds, [0.80, 0.20])
        print(f"  LGBM OOS (last 30% dates, n={va_mask.sum()}): Top20%={cluster_edge(va_df[va_df['pred_exc']>=q80])} | Bot20%={cluster_edge(va_df[va_df['pred_exc']<=q20])}")

        shap_vals = gbm.predict(X[va_mask], pred_contrib=True)[:, :-1]
        mean_abs = np.abs(shap_vals).mean(axis=0)
        s_rows = []
        for i, col in enumerate(feat_cols):
            vals = X[va_mask][col].values
            ok = np.isfinite(vals)
            sgn = np.corrcoef(vals[ok], shap_vals[ok, i])[0, 1] if ok.sum() > 10 and np.std(vals[ok]) > 0 and np.std(shap_vals[ok, i]) > 0 else 0.0
            s_rows.append(dict(feature=col, shap_pp=round(float(mean_abs[i]*100), 3), dir=round(float(sgn), 3)))
        print("  Top 8 TreeSHAP drivers of (y - ask):")
        print(pd.DataFrame(s_rows).sort_values("shap_pp", ascending=False).head(8).to_string(index=False))

        X_imp = X.fillna(X.median()).fillna(0.0)
        sc = StandardScaler()
        lr = LogisticRegression(C=0.5, max_iter=300)
        lr.fit(sc.fit_transform(X_imp[tr_mask]), y_bin[tr_mask])
        p_lr = lr.predict_proba(sc.transform(X_imp[va_mask]))[:, 1]
        print(f"  Logistic OOS AUC={roc_auc_score(y_bin[va_mask], p_lr):.4f}, Brier={brier_score_loss(y_bin[va_mask], p_lr):.4f} vs ask Brier={brier_score_loss(y_bin[va_mask], sub[va_mask]['ask']):.4f}")

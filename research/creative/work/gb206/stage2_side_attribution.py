
import os, re, json, math, duckdb, warnings, functools
print = functools.partial(print, flush=True)
import numpy as np
import pandas as pd
import lightgbm as lgb
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, brier_score_loss
from scipy import stats

warnings.filterwarnings("ignore")
ROOT = "/workspace/master-betting"
os.chdir(ROOT)
OUT = "research/creative/work/gb206"
HOLDOUT_START = "2026-12-28"

# 1. Load gh029 kalshi_settled_with_quotes.parquet (all dates are 2026-12-03..2026-12-25, strictly pre-holdout!)
K = pd.read_parquet("research/freebuff_runs/gh029_work/kalshi_settled_with_quotes.parquet")
print(f"Loaded gh029 Kalshi quotes: {K.shape}, dates={K['date_et'].min()}..{K['date_et'].max()}, sports={K['sport'].value_counts().to_dict()}")
assert K["date_et"].max() < HOLDOUT_START, "Holdout leak in gh029!"

# Compute entry snapshot (closest to 60 min pre-tip, or earliest >= 15 min pre-tip) and closing snapshot (last pre-tip >= 1 min)
K_pre = K[K["minutes_to_tip"] >= 1.0].copy()
K_pre = K_pre.sort_values(["ticker", "snapshot_ts"])

# Closing mid per ticker (last pre-tip snapshot)
close_df = K_pre.groupby("ticker", as_index=False).last()[["ticker", "mid", "yes_ask", "no_ask"]].rename(
    columns={"mid": "close_mid", "yes_ask": "close_yes_ask", "no_ask": "close_no_ask"}
)
# Entry snapshot: prefer snapshot ~30-90 min before tip (closest to 45 min), fallback to last >= 8 min
K_pre["dist45"] = (K_pre["minutes_to_tip"] - 45.0).abs()
entry_df = K_pre.sort_values(["ticker", "dist45"]).groupby("ticker", as_index=False).first()
entry_df = entry_df.merge(close_df, on="ticker", how="left")

# Expand into BOTH YES and NO candidate legs
yes_df = entry_df.copy()
yes_df["side"] = "yes"
yes_df["ask"] = yes_df["yes_ask"]
yes_df["bid"] = yes_df["yes_bid"]
yes_df["spread_side"] = yes_df["yes_ask"] - yes_df["yes_bid"]
yes_df["mp"] = yes_df["model_p"]
yes_df["y_side"] = yes_df["y"].astype(float)
yes_df["clv"] = yes_df["close_mid"] - yes_df["mid"]

no_df = entry_df.copy()
no_df["side"] = "no"
no_df["ask"] = no_df["no_ask"]
no_df["bid"] = no_df["no_bid"]
no_df["spread_side"] = no_df["no_ask"] - no_df["no_bid"]
no_df["mp"] = 1.0 - no_df["model_p"]
no_df["y_side"] = 1.0 - no_df["y"].astype(float)
no_df["clv"] = (1.0 - no_df["close_mid"]) - (1.0 - no_df["mid"])

legs = pd.concat([yes_df, no_df], ignore_index=True)
legs = legs[(legs["ask"] > 0.01) & (legs["ask"] < 0.995) & legs["y_side"].notna()].copy()
legs["is_prot"] = legs["series"].str.contains("PROT", na=False).astype(int)
legs["is_no"] = (legs["side"] == "no").astype(int)
legs["mp_minus_ask"] = legs["mp"] - legs["ask"]
legs["excess"] = legs["y_side"] - legs["ask"]

# Compute main-line (closest to mid=0.50) per (sport, game_key, market_type, player, team) for side-first alignment & rung distance!
entry_df["mid_dist50"] = (entry_df["mid"] - 0.50).abs()
grp_cols = ["sport", "game_key", "market_type", "player", "team"]
for c in grp_cols:
    entry_df[c] = entry_df[c].fillna("")
    legs[c] = legs[c].fillna("")

main_lines = entry_df.sort_values(grp_cols + ["mid_dist50"]).groupby(grp_cols, as_index=False).first()[
    grp_cols + ["line", "mid", "model_p"]
].rename(columns={"line": "k_main", "mid": "main_mid", "model_p": "main_model_p"})
n_rungs_df = entry_df.groupby(grp_cols, as_index=False)["ticker"].nunique().rename(columns={"ticker": "n_rungs"})
main_lines = main_lines.merge(n_rungs_df, on=grp_cols, how="left")

legs = legs.merge(main_lines, on=grp_cols, how="left")
legs["line_minus_main"] = legs["line"] - legs["k_main"]
# Side-first alignment:
# If main_model_p > 0.50 -> model leans OVER (YES); aligned if side=='yes' (or YES_low: line <= k_main)
# If main_model_p < 0.50 -> model leans UNDER (NO); aligned if side=='no' (or NO_high: line >= k_main)
legs["main_lean_over"] = (legs["main_model_p"] > 0.50).astype(float)
legs.loc[legs["main_model_p"].isna(), "main_lean_over"] = np.nan
legs["side_first_aligned"] = np.where(
    legs["main_lean_over"].isna(), np.nan,
    np.where(((legs["side"] == "yes") & (legs["main_lean_over"] == 1)) | ((legs["side"] == "no") & (legs["main_lean_over"] == 0)), 1.0, 0.0)
)
legs["main_lean_strength"] = (legs["main_model_p"] - 0.50).abs()

# Join NBA point-in-time player rolling L10 minutes & team gold features from lake.duckdb
dc = duckdb.connect("data/lake/lake.duckdb", read_only=True)
nba_p = dc.execute("""
    WITH base AS (
        SELECT CAST(game_date AS VARCHAR) AS date_et,
               UPPER(REGEXP_REPLACE(athlete_display_name, '[^A-Za-z]', '', 'g')) AS pnorm,
               athlete_display_name,
               CAST(COALESCE(minutes, 0) AS DOUBLE) AS minutes,
               CAST(COALESCE(points, 0) AS DOUBLE) AS pts,
               CAST(COALESCE(rebounds, 0) AS DOUBLE) AS reb,
               CAST(COALESCE(assists, 0) AS DOUBLE) AS ast,
               CAST(COALESCE(three_point_field_goals_made, 0) AS DOUBLE) AS fg3m,
               COALESCE(starter, false) AS starter,
               team_id, game_id
        FROM main.nba_player_box
        WHERE game_date >= DATE '2026-10-01' AND game_date < DATE '2026-12-28'
    ),
    rolled AS (
        SELECT *,
            AVG(CASE WHEN minutes > 0 THEN minutes END) OVER w AS l10_min,
            STDDEV_SAMP(CASE WHEN minutes > 0 THEN minutes END) OVER w AS l10_min_sd,
            AVG(CAST(starter AS DOUBLE)) OVER w AS l10_starter_rate,
            AVG(pts) OVER w AS l10_pts, STDDEV_SAMP(pts) OVER w AS l10_pts_sd,
            AVG(reb) OVER w AS l10_reb, STDDEV_SAMP(reb) OVER w AS l10_reb_sd,
            AVG(ast) OVER w AS l10_ast, STDDEV_SAMP(ast) OVER w AS l10_ast_sd,
            AVG(fg3m) OVER w AS l10_fg3m, STDDEV_SAMP(fg3m) OVER w AS l10_fg3m_sd
        FROM base
        WINDOW w AS (PARTITION BY athlete_display_name ORDER BY date_et, game_id ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING)
    )
    SELECT r.date_et, r.pnorm, r.athlete_display_name, r.minutes AS actual_min,
           r.pts AS actual_pts, r.reb AS actual_reb, r.ast AS actual_ast, r.fg3m AS actual_fg3m,
           r.l10_min, r.l10_min_sd, r.l10_starter_rate,
           r.l10_pts, r.l10_pts_sd, r.l10_reb, r.l10_reb_sd, r.l10_ast, r.l10_ast_sd, r.l10_fg3m, r.l10_fg3m_sd,
           t.is_b2b, t.rest_days, t.is_home,
           ABS(t.margin) AS actual_abs_margin
    FROM rolled r
    LEFT JOIN main.gold_nba_team_features t
      ON CAST(t.game_id AS VARCHAR) = CAST(r.game_id AS VARCHAR) AND CAST(t.team_id AS VARCHAR) = CAST(r.team_id AS VARCHAR)
    WHERE r.date_et >= '2026-12-01'
""").df()
dc.close()

legs["pnorm"] = legs["player"].fillna("").str.replace(r"[^A-Za-z]", "", regex=True).str.upper()
# Deduplicate nba_p on (date_et, pnorm)
nba_p = nba_p.drop_duplicates(["date_et", "pnorm"])
legs = legs.merge(nba_p, on=["date_et", "pnorm"], how="left")
legs["l10_min_cv"] = legs["l10_min_sd"] / legs["l10_min"].clip(lower=1.0)

# Save prepared Kalshi panel for Stage 3 & Stage 4
legs.to_parquet(f"{OUT}/stage2_kalshi_legs.parquet", index=False)
print(f"Saved stage2_kalshi_legs.parquet: shape={legs.shape}")

# Helper: game-clustered edge stats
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
    return dict(n=int(n), G=int(G), ask=round(ask, 4), hit=round(hit, 4), edge_pp=round(diff*100, 2), se_pp=round(se*100, 2), z=round(z, 2), p=p)

# Run strictly per-sport Side Attribution on >=0.85 ask band!
for sp in ["NBA", "NHL", "NFL"]:
    sub = legs[(legs["sport"] == sp) & (legs["ask"] >= 0.85) & (legs["ask"] <= 0.98)].copy()
    print(f"\n==================== {sp} (ask 0.85..0.98, n={len(sub):,}) ====================")
    if len(sub) < 50: continue
    ov = cluster_edge(sub)
    print("  OVERALL:", ov)

    # Breakdown by market_type x side
    print("  By market_type x side (n>=30):")
    rows = []
    for (mt, sd), grp in sub.groupby(["market_type", "side"]):
        st = cluster_edge(grp)
        if st and st["n"] >= 30:
            rows.append(dict(market_type=mt, side=sd, **st))
    if rows:
        print(pd.DataFrame(rows).sort_values("edge_pp").to_string(index=False))

    # Feature splits: Side-first, Spread, Quote Age, Model-Ask Gap, CLV, PROT, Minutes (NBA)
    splits = [
        ("side_first == 1 (aligned)", sub["side_first_aligned"] == 1),
        ("side_first == 0 (opposed)", sub["side_first_aligned"] == 0),
        ("spread <= 0.02 (tight)", sub["spread_side"] <= 0.02),
        ("spread > 0.04 (wide)", sub["spread_side"] > 0.04),
        ("quote_age == 0 (fresh)", sub["quote_age_min"] <= 1),
        ("quote_age > 30m (stale)", sub["quote_age_min"] > 30),
        ("mp - ask >= +0.01", sub["mp_minus_ask"] >= 0.01),
        ("mp - ask < -0.02", sub["mp_minus_ask"] < -0.02),
        ("CLV > +0.005 (steamed)", sub["clv"] > 0.005),
        ("CLV < -0.005 (drifted)", sub["clv"] < -0.005),
        ("is_prot == 1", sub["is_prot"] == 1),
        ("is_prot == 0", sub["is_prot"] == 0),
    ]
    if sp == "NBA":
        splits += [
            ("YES & l10_min >= 30", (sub["side"] == "yes") & (sub["l10_min"] >= 30)),
            ("YES & l10_min < 24", (sub["side"] == "yes") & (sub["l10_min"] < 24)),
            ("NO & l10_min >= 32 (maxed starter)", (sub["side"] == "no") & (sub["l10_min"] >= 32)),
            ("NO & l10_min < 26 (upside bench)", (sub["side"] == "no") & (sub["l10_min"] < 26)),
            ("NO & l10_min_cv > 0.20 (volatile min)", (sub["side"] == "no") & (sub["l10_min_cv"] > 0.20)),
            ("YES & l10_min_cv > 0.20 (volatile min)", (sub["side"] == "yes") & (sub["l10_min_cv"] > 0.20)),
            ("B2B == 1", sub["is_b2b"] == 1),
            ("B2B == 0", sub["is_b2b"] == 0),
        ]
    print("  Pre-game signal splits:")
    srows = []
    for name, mask in splits:
        st = cluster_edge(sub[mask])
        if st:
            srows.append(dict(signal=name, **st))
    if srows:
        print(pd.DataFrame(srows).to_string(index=False))

    # Train LightGBM + exact TreeSHAP predicting excess = y_side - ask (and Logistic predicting y_side)
    feat_cols = ["ask", "spread_side", "mp_minus_ask", "quote_age_min", "model_age_min", "minutes_to_tip",
                 "is_no", "is_prot", "side_first_aligned", "main_lean_strength", "line_minus_main", "saturated"]
    if sp == "NBA":
        feat_cols += ["l10_min", "l10_min_sd", "l10_min_cv", "l10_starter_rate", "is_b2b", "rest_days", "is_home"]
    # Encode market_type
    sub["mt_code"] = sub["market_type"].astype("category").cat.codes
    feat_cols.append("mt_code")

    X = sub[feat_cols].copy()
    for c in feat_cols:
        X[c] = pd.to_numeric(X[c], errors="coerce")
    y_bin = sub["y_side"].values
    y_exc = sub["excess"].values

    # Out-of-fold by date_et (time-respecting 3-fold split)
    dates = sorted(sub["date_et"].unique())
    split_idx = int(len(dates) * 0.7)
    tr_mask = sub["date_et"].isin(dates[:split_idx]).values
    va_mask = ~tr_mask

    if tr_mask.sum() >= 100 and va_mask.sum() >= 50:
        # 1. LightGBM Regressor on excess (y - ask) with TreeSHAP
        gbm = lgb.LGBMRegressor(
            n_estimators=150, max_depth=4, num_leaves=12, learning_rate=0.04,
            min_child_samples=40, subsample=0.8, colsample_bytree=0.8, random_state=42, verbose=-1
        )
        gbm.fit(X[tr_mask], y_exc[tr_mask])
        preds = gbm.predict(X[va_mask])
        corr = np.corrcoef(preds, y_exc[va_mask])[0, 1]
        # Top quintile vs bottom quintile on OOS validation!
        va_df = sub[va_mask].copy()
        va_df["pred_exc"] = preds
        q80, q20 = np.quantile(preds, [0.80, 0.20])
        top_st = cluster_edge(va_df[va_df["pred_exc"] >= q80])
        bot_st = cluster_edge(va_df[va_df["pred_exc"] <= q20])
        print(f"  LightGBM OOS (last 30% dates): corr(pred_exc, y-ask)={corr:.4f}")
        print(f"    Top 20% predicted excess: {top_st}")
        print(f"    Bot 20% predicted excess: {bot_st}")

        # Exact TreeSHAP via pred_contrib=True
        shap_vals = gbm.predict(X[va_mask], pred_contrib=True)[:, :-1]
        mean_abs_shap = np.abs(shap_vals).mean(axis=0)
        # Direction: correlation of feature value with its SHAP contribution
        shap_rows = []
        for i, col in enumerate(feat_cols):
            vals = X[va_mask][col].values
            ok = np.isfinite(vals)
            sgn = np.corrcoef(vals[ok], shap_vals[ok, i])[0, 1] if ok.sum() > 10 and np.std(vals[ok]) > 0 and np.std(shap_vals[ok, i]) > 0 else 0.0
            shap_rows.append(dict(feature=col, mean_abs_shap_pp=round(mean_abs_shap[i]*100, 3), direction_corr=round(sgn, 3)))
        print("  Top 10 TreeSHAP drivers of (y - ask) excess hit rate:")
        print(pd.DataFrame(shap_rows).sort_values("mean_abs_shap_pp", ascending=False).head(10).to_string(index=False))

        # 2. Logistic Regression on y_side (AUC)
        X_imp = X.fillna(X.median())
        sc = StandardScaler()
        lr = LogisticRegression(C=0.5, max_iter=500)
        lr.fit(sc.fit_transform(X_imp[tr_mask]), y_bin[tr_mask])
        p_lr = lr.predict_proba(sc.transform(X_imp[va_mask]))[:, 1]
        print(f"  Logistic OOS AUC(y_side)={roc_auc_score(y_bin[va_mask], p_lr):.4f}, Brier={brier_score_loss(y_bin[va_mask], p_lr):.4f} (ask Brier={brier_score_loss(y_bin[va_mask], sub[va_mask]['ask']):.4f})")

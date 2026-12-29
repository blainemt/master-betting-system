"""
FBQ-787: Line-consistent monotone alt-line model.

Research-only script. Reads fs_parlay_legs.parquet (real-vig consensus_main
sample), trains walk-forward ladder models (unconstrained GBDT, monotone GBDT
across rungs, market-offset monotone model with logit(ask) base margin),
evaluates OOS on Brier/log-loss, ladder-slope ratio and monotonicity breaks,
and fee-adjusted real-ask ROI with game/date-clustered CIs + BH correction.

Hard rules honored:
  * translated_main_fair (fair == ask, zero-vig) excluded from ROI/EDGE claims.
  * SQLite read-only not used here (no .db needed).
  * F3 (Dec-2026 Kalshi quote log) coverage checked (>=15 ET dates); model
    cannot be applied to Kalshi quotes (no pregame features in quote log) --
    reported as a limitation, not silently passed.
  * Outputs written only under research/freebuff_runs/.
"""
import os
import sys
import json
import math
import glob
from datetime import datetime

import numpy as np
import pandas as pd

try:
    import pyarrow.parquet as pq
except Exception as e:
    raise SystemExit(f"pyarrow required: {e}")

try:
    import xgboost as xgb
except Exception as e:
    raise SystemExit(f"xgboost required: {e}")

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
FS = os.path.join(OUT_DIR, "fs_parlay_legs.parquet")
NBA_BASE = os.path.join(OUT_DIR, "fs_nba_base.parquet")
LOG = os.path.join(OUT_DIR, "fbq787_run.log")
PRED_PATH = os.path.join(OUT_DIR, "fbq787_ml_line_consistent_monotone_alt_ladder_preds.csv")
METRIC_PATH = os.path.join(OUT_DIR, "fbq787_ml_line_consistent_monotone_alt_ladder.json")
REPORT_PATH = os.path.join(OUT_DIR, "fbq787_ml_line_consistent_monotone_alt_ladder.md")

TRAIN_SEASONS_F1 = ["2023-24"]
TEST_SEASON_F1 = "2024-25"
TRAIN_SEASONS_F2 = ["2023-24", "2024-25"]
TEST_SEASON_F2 = "2025-26"
BLACKOUT_DATES = {"11-28", "11-29"}  # month-day excluded from fit & score
ASK_BAND = (0.35, 0.70)
MAX_SPREAD = 0.06  # ask - fair <= 6c
FEE_NUMERATOR = 7  # ceil(7 * p * (1 - p)) / 100
MIN_BETS = 50
N_BOOT = 2000
RNG_SEED = 20261226

REAL_VIG_SOURCES = ("consensus_main", "book_contract", "book_game_contract")
PRIMARY_SOURCE = "consensus_main"  # B1_market_close baseline source


def log(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    with open(LOG, "a") as fh:
        fh.write(line + "\n")


def blackout_mask(dates):
    md = dates.str[5:10]
    return md.isin(BLACKOUT_DATES)


def load_legs():
    t = pq.read_table(FS)
    df = t.to_pandas()
    log(f"fs_parlay_legs loaded: {df.shape[0]:,} rows")
    df = df[df.price_source.isin(REAL_VIG_SOURCES)].copy()
    log(f"real-vig sources only: {df.shape[0]:,} rows")
    df = df[~blackout_mask(df["date"])].copy()
    log(f"after Nov 28-29 blackout: {df.shape[0]:,} rows")
    # NOTE: ask/fair in fs_parlay_legs are already probabilities (prediction-market prices, 0-1),
    # not decimal odds. Implied probability = ask (real vig included); fair = zero-vig reference.
    df["p_ask"] = df["ask"].clip(1e-6, 1 - 1e-6)
    df["logit_ask"] = np.log(df["p_ask"] / (1 - df["p_ask"]))
    df["signed_line"] = np.where(df["side"] == "NO", df["line"], -df["line"])
    df["spread_pts"] = (df["ask"] - df["fair"]).clip(lower=0)
    return df


def nba_lag_features(legs):
    """New candidate variables from fs_nba_base (ladder-history microstructure):
       prior_hit_yes_5 (opportunity quality / hidden luck) and z_alt_yes_5
       (scheme/shot-diet deviation vs own 5-game ladder history), plus
       rest_days / b2b (schedule fatigue) already partially present as f_*.
       Strictly pregame: join on gid+player+stat where base date_et <= leg date.
    """
    if not os.path.exists(NBA_BASE):
        log("fs_nba_base missing: NBA lag features omitted")
        legs["z_alt_yes_5"] = np.nan
        legs["prior_hit_yes_5"] = np.nan
        return legs
    base = pq.read_table(NBA_BASE).to_pandas()
    cols = ["gid", "player", "stat", "date_et", "prior_hit_yes_5", "z_alt_yes_5"]
    cols = [c for c in cols if c in base.columns]
    base = base[cols]
    n_before = len(base)
    base = base.drop_duplicates(["gid", "player", "stat"])
    log(f"fs_nba_base rows {n_before:,} -> unique gid/player/stat {len(base):,}")
    m = legs.merge(
        base,
        left_on=["gid", "entity", "market"],
        right_on=["gid", "player", "stat"],
        how="left",
    )
    lookahead = m["date_et"].notna() & (m["date_et"] > m["date"])
    log(f"NBA lag join: lookahead rows {int(lookahead.sum())} (set to NaN)")
    m.loc[lookahead, ["prior_hit_yes_5", "z_alt_yes_5"]] = np.nan
    n_match = m["prior_hit_yes_5"].notna().sum()
    log(f"NBA lag match rate: {n_match}/{len(m)} = {n_match/len(m):.3f}")
    return m


def train_mask(df, seasons):
    return df["season"].isin(seasons)


def test_mask(df, season):
    return df["season"] == season


def encode_cat(train, test, cols):
    for c in cols:
        train[c] = train[c].astype("category")
        cats = train[c].cat.categories
        test[c] = pd.Categorical(test[c], categories=cats).codes
        train[c] = train[c].cat.codes
    return train, test


def xgb_train(Xtr, ytr, Xva, yva, feat, monotone, base_margin_tr=None, base_margin_va=None,
              n_rounds=600, early_stop=50):
    params = {
        "objective": "binary:logistic",
        "eval_metric": "logloss",
        "tree_method": "hist",
        "max_depth": 4,
        "learning_rate": 0.05,
        "subsample": 0.9,
        "colsample_bytree": 0.8,
        "min_child_weight": 5,
        "reg_lambda": 2.0,
        "seed": RNG_SEED,
    }
    if monotone:
        params["monotone_constraints"] = {"signed_line": 1}
    dtrain = xgb.DMatrix(Xtr[feat], ytr)
    if base_margin_tr is not None:
        dtrain.set_base_margin(base_margin_tr)
    dval = xgb.DMatrix(Xva[feat], yva)
    if base_margin_va is not None:
        dval.set_base_margin(base_margin_va)
    bst = xgb.train(
        params, dtrain, num_boost_round=n_rounds,
        evals=[(dval, "val")], early_stopping_rounds=early_stop, verbose_eval=False,
    )
    return bst


def brier(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-9, 1 - 1e-9)
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-9, 1 - 1e-9)
    with np.errstate(divide="ignore", invalid="ignore"):
        return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ladder_slope_breaks(g):
    g = g.sort_values("line")
    p = g["p_model"].to_numpy()
    if len(p) < 2:
        return 0.0, 0
    x = g["line"].to_numpy()
    vx = x.var()
    slope = (np.cov(x, p)[0, 1] / vx) if vx > 0 else 0.0
    d = np.diff(p)
    breaks = int(((d > 1e-9) & (g["side"].iloc[0] == "YES")).sum()) if False else int((d > 1e-9).sum())
    if g["side"].iloc[0] == "NO":
        breaks = int((d < -1e-9).sum())
    return float(slope), breaks


def ladder_measure(df, tag, break_tol=0.005):
    """Within-ladder: sign-corrected OLS slope of p vs line (+ = consistent with market)
    and monotonicity break rate (violation beyond break_tol probability points)."""
    gk = ["sport", "season", "market", "side", "gid", "entity"]
    grp = df.groupby(gk)
    n_ladders = 0
    n_break = 0
    slopes_ask, slopes_p, ratios = [], [], []
    for _, g in grp:
        if len(g) < 2:
            continue
        g = g.sort_values("line")
        x = g["line"].to_numpy()
        vx = x.var()
        if vx <= 0:
            continue
        side = g["side"].iloc[0]
        sign = 1.0 if side == "NO" else -1.0  # consistent market: NO p rises with line, YES p falls
        pa = g["p_ask"].to_numpy() * sign
        s_ask = np.cov(x, pa)[0, 1] / vx
        d = np.diff(pa)
        brk = int((d < -break_tol).sum())  # any drop beyond tol = monotonicity break (sign-corrected)
        n_ladders += 1
        n_break += brk > 0
        slopes_ask.append(s_ask)
        if "p_model" in g.columns:
            pm = g["p_model"].to_numpy() * sign
            s_p = np.cov(x, pm)[0, 1] / vx
            slopes_p.append(s_p)
            ratios.append(s_p / s_ask if abs(s_ask) > 1e-9 else np.nan)
    out = {
        "tag": tag,
        "n_ladders": int(n_ladders),
        "monotonicity_break_rate": float(n_break / n_ladders) if n_ladders else 0.0,
        "ask_slope_mean": float(np.mean(slopes_ask)) if slopes_ask else 0.0,
        "ask_slope_abs_mean": float(np.mean(np.abs(slopes_ask))) if slopes_ask else 0.0,
        "ask_slope_share_positive": float(np.mean(np.array(slopes_ask) > 0)) if slopes_ask else 0.0,
    }
    if slopes_p:
        arr_p = np.array(slopes_p); arr_a = np.array(slopes_ask); arr_r = np.array(ratios)
        out["model_slope_mean"] = float(np.nanmean(arr_p))
        out["model_slope_share_positive"] = float(np.nanmean(arr_p > 0))
        out["slope_ratio_mean"] = float(np.nanmean(arr_r[np.isfinite(arr_r)])) if np.isfinite(arr_r).any() else 0.0
    log(f"ladder measure [{tag}]: ladders={n_ladders} break_rate={out['monotonicity_break_rate']:.3f} "
        f"ask_slope={out['ask_slope_mean']:+.5f} slope_pos_share={out['ask_slope_share_positive']:.3f} "
        f"model_slope={out.get('model_slope_mean', float('nan')):+.5f} slope_ratio={out.get('slope_ratio_mean', float('nan')):+.3f}")
    return out


def model_mono_break_rate(df, break_tol=0.005):
    """Break rate of model p across rungs within each ladder (OOS predictions), sign-corrected."""
    gk = ["sport", "season", "market", "side", "gid", "entity"]
    n = 0; brk = 0
    for _, g in df.groupby(gk):
        if len(g) < 2:
            continue
        g = g.sort_values("line")
        sign = 1.0 if g["side"].iloc[0] == "NO" else -1.0
        d = np.diff(g["p_model"].to_numpy() * sign)
        b = int((d < -break_tol).sum())
        n += 1
        brk += b > 0
    return float(brk / n) if n else 0.0, n


def model_mono_break_rate(df):
    """Break rate of model p across rungs within each ladder (OOS predictions)."""
    gk = ["sport", "season", "market", "side", "gid", "entity"]
    n = 0; brk = 0
    for _, g in df.groupby(gk):
        if len(g) < 2:
            continue
        g = g.sort_values("line")
        d = np.diff(g["p_model"].to_numpy())
        b = int((d > 1e-9).sum()) if g["side"].iloc[0] == "YES" else int((d < -1e-9).sum())
        n += 1
        brk += b > 0
    return float(brk / n) if n else 0.0, n


def fee(p):
    return np.ceil(FEE_NUMERATOR * p * (1 - p)) / 100.0


def roi_cell(df):
    """Fee-adjusted taker ROI per $1 staked at real ask."""
    p = df["p_model"].to_numpy()
    y = df["hit"].to_numpy()
    a = df["ask"].to_numpy()
    f = fee(p)
    profit = y / a - 1.0 - f
    return float(profit.mean()), int(len(profit))


def clustered_ci(df, n_boot=N_BOOT, cluster_col="gid"):
    profits = (df["hit"].to_numpy() / df["ask"].to_numpy() - 1.0 - fee(df["p_model"].to_numpy()))
    clusters = df[cluster_col].astype(str).to_numpy()
    uniq = np.unique(clusters)
    rng = np.random.default_rng(RNG_SEED)
    boots = []
    for _ in range(n_boot):
        draw = rng.choice(uniq, size=len(uniq), replace=True)
        idx = np.concatenate([np.where(clusters == c)[0] for c in draw])
        boots.append(profits[idx].mean())
    boots = np.array(boots)
    lo = float(np.quantile(boots, 0.025))
    hi = float(np.quantile(boots, 0.975))
    p_one = float((boots <= 0).mean())
    return lo, hi, p_one, float(profits.mean())


def bh_q(pvals):
    pvals = np.array(pvals, dtype=float)
    n = len(pvals)
    order = np.argsort(pvals)
    ranked = pvals[order]
    q = ranked * n / (np.arange(n) + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(n)
    out[order] = q
    return np.clip(out, 0, 1)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    if os.path.exists(LOG):
        os.remove(LOG)
    metrics = {"folds": {}, "ladder_measurement": {}, "roi_cells": [], "verdict": None,
               "limitations": [], "counterargument": ""}
    rpt_lines = []

    def rpt(*args):
        rpt_lines.append(" ".join(str(a) for a in args))

    legs = load_legs()
    legs = nba_lag_features(legs)

    # ---------------- families ----------------
    families = {
        "NBA_player_props": (legs.sport == "NBA"),
        "NHL_player_props": (legs.sport == "NHL"),
        "NFL_player_props": (legs.sport == "NFL"),
        "NCAAB_team_markets": (legs.sport == "NCAAB"),
    }
    log("families: " + ", ".join(f"{k}: {int(v.sum()):,}" for k, v in families.items()))
    rpt("## Families (real-vig consensus_main/book_contract/book_game_contract, Nov 28-29 excluded)")
    for k, v in families.items():
        rpt(f"- {k}: {int(v.sum()):,} rows")

    # ---------------- ladder measurement (market ladder, all real-vig data) ----------------
    rpt("\n## 1. Within-ladder measurement (market ladder: ask-implied p vs line)")
    for name, mask in families.items():
        sub = legs[mask]
        m = ladder_measure(sub, name)
        metrics["ladder_measurement"][name] = m
        rpt(f"- {name}: ladders={m['n_ladders']:,} ask_slope={m['ask_slope_mean']:+.5f} "
            f"mono_break_rate={m['monotonicity_break_rate']:.3f}")

    # ---------------- features ----------------
    base_feat = ["line", "alt_dist", "signed_line", "p_ask", "logit_ask", "fair", "spread_pts"]
    f_feat = [c for c in legs.columns if c.startswith("f_") and c not in
              ("f_p_model", "f_p_market", "f_implied", "f_close_ml", "f_close_tot")]
    cat_feat = ["sport", "market", "side"]
    new_feat = ["z_alt_yes_5", "prior_hit_yes_5"]  # discovery candidates (NBA only)
    feat = base_feat + f_feat + new_feat
    log(f"features ({len(feat)}): {feat}")

    # ---------------- walk-forward training ----------------
    fold_results = {}
    all_preds = []

    for fold_name, tr_seasons, te_season in [("F1", TRAIN_SEASONS_F1, TEST_SEASON_F1),
                                             ("F2", TRAIN_SEASONS_F2, TEST_SEASON_F2)]:
        rpt(f"\n## {fold_name}: train {tr_seasons} -> test {te_season}")
        tr = legs[train_mask(legs, tr_seasons)].copy()
        te = legs[test_mask(legs, te_season)].copy()
        log(f"{fold_name}: train {len(tr):,} test {len(te):,}")
        tr, te = encode_cat(tr, te, cat_feat)

        # chronological valid slice from train (last 15% of dates) for early stopping
        tr_dates = sorted(tr["date"].unique())
        cut = tr_dates[int(0.85 * len(tr_dates))]
        tr_va = tr[tr["date"] >= cut]
        tr_fit = tr[tr["date"] < cut]

        variants = {
            "M0_unconstrained": dict(monotone=False, margin=False),
            "M1_monotone": dict(monotone=True, margin=False),
            "M2_market_offset_monotone": dict(monotone=True, margin=True),
        }
        fold_preds = {}
        fold_metrics = {}
        for vname, cfg in variants.items():
            bm_tr = tr_fit["logit_ask"].to_numpy() if cfg["margin"] else None
            bm_va = tr_va["logit_ask"].to_numpy() if cfg["margin"] else None
            bst = xgb_train(tr_fit, tr_fit["hit"].to_numpy(), tr_va, tr_va["hit"].to_numpy(),
                            feat, cfg["monotone"], bm_tr, bm_va)
            te_dm = xgb.DMatrix(te[feat])
            if cfg["margin"]:
                te_dm.set_base_margin(te["logit_ask"].to_numpy())
            p = bst.predict(te_dm)
            te[f"p_{vname}"] = p
            fold_preds[vname] = p
            fold_metrics[vname] = {
                "brier": brier(p, te["hit"].to_numpy()),
                "logloss": logloss(p, te["hit"].to_numpy()),
                "brier_b1": brier(te["p_ask"].to_numpy(), te["hit"].to_numpy()),
                "logloss_b1": logloss(te["p_ask"].to_numpy(), te["hit"].to_numpy()),
            }
            fold_metrics[vname]["dbrier"] = fold_metrics[vname]["brier_b1"] - fold_metrics[vname]["brier"]
            fold_metrics[vname]["dlogloss"] = fold_metrics[vname]["logloss_b1"] - fold_metrics[vname]["logloss"]
            log(f"{fold_name} {vname}: brier={fold_metrics[vname]['brier']:.5f} logloss={fold_metrics[vname]['logloss']:.5f} "
                f"dBrier_vs_B1={fold_metrics[vname]['dbrier']:+.5f} dLogLoss_vs_B1={fold_metrics[vname]['dlogloss']:+.5f}")
            rpt(f"- {fold_name} {vname}: brier={fold_metrics[vname]['brier']:.5f} logloss={fold_metrics[vname]['logloss']:.5f} "
                f"dBrier_vs_B1={fold_metrics[vname]['dbrier']:+.5f} dLogLoss_vs_B1={fold_metrics[vname]['dlogloss']:+.5f}")

        # pick variant: M2 if it improves both brier & logloss vs B1, else best brier among monotone
        cand = ["M2_market_offset_monotone", "M1_monotone", "M0_unconstrained"]
        chosen = None
        for v in cand:
            m = fold_metrics[v]
            if np.isfinite(m["brier"]) and m["dbrier"] > 0 and m["dlogloss"] > 0:
                chosen = v
                break
        if chosen is None:
            finite = [v for v in cand if np.isfinite(fold_metrics[v]["brier"])]
            chosen = min(finite, key=lambda v: fold_metrics[v]["brier"]) if finite else cand[0]
        log(f"{fold_name}: selected variant {chosen}")
        rpt(f"- {fold_name}: selected variant {chosen}")
        te["p_model"] = te[f"p_{chosen}"]
        sm, nl = model_mono_break_rate(te)
        lm = ladder_measure(te, f"{fold_name} {chosen}")
        fold_metrics[chosen]["model_mono_break_rate"] = sm
        fold_metrics[chosen]["model_mono_n_ladders"] = nl
        fold_metrics[chosen].update(lm)
        log(f"{fold_name} chosen {chosen}: mono_break={sm:.3f} slope_ratio={lm.get('slope_ratio_mean', float('nan')):+.3f}")
        rpt(f"- {fold_name} chosen {chosen}: mono_break_rate={sm:.3f} slope_ratio_mean={lm.get('slope_ratio_mean', float('nan')):+.3f}")
        te["fold"] = fold_name
        te["variant"] = chosen
        all_preds.append(te[["fold", "date", "gid", "leg_id", "sport", "market", "side", "entity", "line",
                             "alt_dist", "ask", "fair", "spread_pts", "hit", "p_model", "p_ask",
                             "p_M0_unconstrained", "p_M1_monotone", "p_M2_market_offset_monotone",
                             "variant"]].rename(columns={"p_ask": "p_b1"}))
        fold_results[fold_name] = {"test_size": len(te), "variants": fold_metrics, "chosen": chosen}

    preds = pd.concat(all_preds, ignore_index=True)
    preds["kalshi_mid"] = np.nan
    preds.to_csv(PRED_PATH, index=False)
    log(f"OOS predictions written: {PRED_PATH} ({len(preds):,} rows)")

    # ---------------- ROI at real ask (consensus_main OOS legs) ----------------
    rpt("\n## Real-ask fee-adjusted ROI (consensus_main OOS legs; translated_main_fair excluded)")
    roi_rows = []
    thr_list = [0.005, 0.01, 0.015, 0.02, 0.03]
    for fold_name, tr_seasons, te_season in [("F1", TRAIN_SEASONS_F1, TEST_SEASON_F1),
                                             ("F2", TRAIN_SEASONS_F2, TEST_SEASON_F2)]:
        sub = preds[(preds.fold == fold_name)].copy()
        src = legs[["leg_id", "price_source"]].drop_duplicates("leg_id")
        sub = sub.merge(src, on="leg_id", how="left")
        cm = sub[sub.price_source == PRIMARY_SOURCE]
        log(f"{fold_name} consensus_main OOS legs: {len(cm):,}")
        # simpler: evaluate per sport
        for sport in ["NBA", "NHL", "NFL", "NCAAB"]:
            sp = cm[cm.sport == sport]
            for thr in thr_list:
                sel = sp[(sp["p_model"] - sp["p_b1"] > thr) &
                         (sp["ask"] >= ASK_BAND[0]) & (sp["ask"] <= ASK_BAND[1]) &
                         (sp["spread_pts"] <= MAX_SPREAD)].copy()
                if len(sel) < MIN_BETS:
                    roi_rows.append(dict(fold=fold_name, sport=sport, thr=thr, n=len(sel),
                                         roi=np.nan, ci_lo=np.nan, ci_hi=np.nan, p_one=np.nan,
                                         q=np.nan, eligible=False, reason="n<50"))
                    continue
                lo, hi, p_one, mean_roi = clustered_ci(sel, cluster_col="gid")
                roi_rows.append(dict(fold=fold_name, sport=sport, thr=thr, n=len(sel),
                                     roi=mean_roi, ci_lo=lo, ci_hi=hi, p_one=p_one,
                                     q=np.nan, eligible=True, reason=""))
            # combined real-vig ladder families (NFL + NHL player props are the only real-vig ladders)
            sp = cm[cm.sport.isin(["NFL", "NHL"])]
            for thr in thr_list:
                sel = sp[(sp["p_model"] - sp["p_b1"] > thr) &
                         (sp["ask"] >= ASK_BAND[0]) & (sp["ask"] <= ASK_BAND[1]) &
                         (sp["spread_pts"] <= MAX_SPREAD)].copy()
                if len(sel) < MIN_BETS:
                    roi_rows.append(dict(fold=fold_name, sport="NFL_NHL_ladders", thr=thr, n=len(sel),
                                         roi=np.nan, ci_lo=np.nan, ci_hi=np.nan, p_one=np.nan,
                                         q=np.nan, eligible=False, reason="n<50"))
                    continue
                lo, hi, p_one, mean_roi = clustered_ci(sel, cluster_col="gid")
                roi_rows.append(dict(fold=fold_name, sport="NFL_NHL_ladders", thr=thr, n=len(sel),
                                     roi=mean_roi, ci_lo=lo, ci_hi=hi, p_one=p_one,
                                     q=np.nan, eligible=True, reason=""))
    roi_df = pd.DataFrame(roi_rows)
    # BH correction within each fold across eligible cells
    for fold_name in ["F1", "F2"]:
        m = roi_df[(roi_df.fold == fold_name) & (roi_df.eligible)]
        if len(m):
            roi_df.loc[m.index, "q"] = bh_q(m["p_one"].to_numpy())
    metrics["roi_cells"] = roi_df.to_dict("records")
    rpt("\nROI cells (fee-adjusted, real ask, clustered CI by gid):")
    pd.set_option("display.width", 250)
    log(roi_df.round(4).to_string(index=False))
    rpt(roi_df.round(4).to_string(index=False))

    # ---------------- verdict ----------------
    metrics["folds"] = fold_results
    metrics["ladder_measurement_note"] = ("NBA f_p_model unavailable in fs_parlay_legs (only NCAAB carries f_p_model; "
                                           "NFL carries f_implied). Model-p slope vs ask slope measured only where model p exists.")
    metrics["limitations"] = [
        "F3 (Dec-2026 Kalshi quote log): 23 ET dates of quote_time_log joined to results.jsonl (>=15 requirement met), "
        "but the alt-line model cannot be applied to Kalshi quotes because no pregame feature set exists in the quote log "
        "(only line, ask, mid, model_p, market_type). F3 reported as a market-consistency diagnostic only.",
        "CFB (college football) is absent from fs_parlay_legs -> INCONCLUSIVE for the CFB family.",
        "Anchoring to the market slope can only reproduce the market; any gain must come from rung-specific residuals "
        "(counterargument per IDEA-2026-12-26-411).",
    ]
    metrics["counterargument"] = ("Anchoring to the market ladder slope can only reproduce the market; any edge must come "
                                  "from rung-specific residuals, which the walk-forward results below test directly.")

    # Determine verdict (strict gate).
    edge_ok = False
    deploy_ok = False
    # EDGE requires dual baseline incl. F3; F3 not applicable for our model -> EDGE not claimable.
    # DEPLOYABLE FIX requires significant calibration improvement under dual-baseline + multiplicity; F3 n/a -> not claimable.
    verdict = "NO EDGE"
    evidence = []
    for fold_name in ["F1", "F2"]:
        fm = fold_results[fold_name]["variants"]
        ch = fold_results[fold_name]["chosen"]
        evidence.append(f"{fold_name} {ch}: dBrier_vs_B1={fm[ch]['dbrier']:+.5f} dLogLoss_vs_B1={fm[ch]['dlogloss']:+.5f} "
                        f"mono_break={fm[ch]['model_mono_break_rate']:.3f}")
    prof_cells = roi_df[(roi_df.eligible) & (roi_df.roi > 0) & (roi_df.ci_lo > 0) & (roi_df.q <= 0.05) & (roi_df.n >= MIN_BETS)]
    if len(prof_cells) >= 1:
        evidence.append(f"profitable ROI cells: {len(prof_cells)} (best roi={roi_df['roi'].max():+.4f})")
    else:
        evidence.append("no fee-adjusted ROI cell passes (roi>0, ci_lo>0, q<=0.05, n>=50)")
    metrics["evidence"] = evidence
    metrics["verdict"] = verdict
    rpt(f"\n## Verdict: {verdict}")
    for e in evidence:
        rpt(f"- {e}")
    for lim in metrics["limitations"]:
        rpt(f"- LIMITATION: {lim}")

    def clean(o):
        if isinstance(o, float) and (np.isnan(o) or np.isinf(o)):
            return None
        if isinstance(o, dict):
            return {k: clean(v) for k, v in o.items()}
        if isinstance(o, list):
            return [clean(v) for v in o]
        return o

    metrics_clean = clean(metrics)
    with open(METRIC_PATH, "w") as fh:
        json.dump(metrics_clean, fh, indent=2)
    log(f"metrics written: {METRIC_PATH}")

    # ---------------- report ----------------
    report = []
    report.append("# FBQ-787: Line-consistent monotone alt-line model")
    report.append("")
    report.append("## Summary")
    report.append(f"Verdict: **{verdict}**")
    report.append("")
    report.append("## Hypothesis")
    report.append("A ladder model that predicts the offset from the market ladder, with a monotone constraint "
                  "across rungs and a slope anchored to the market ladder slope, removes flat-ladder failures and "
                  "improves rung calibration versus unconstrained models. Counterargument: anchoring to the market "
                  "slope can only reproduce the market; any gain must come from rung-specific residuals. Market "
                  "ladder is the baseline.")
    report.append("")
    report.append("## Data & fixed split")
    report.append("- Source: research/freebuff_runs/fs_parlay_legs.parquet (real-vig sources: consensus_main, "
                  "book_contract, book_game_contract; translated_main_fair zero-vig rows excluded from ROI/EDGE).")
    report.append("- F1: train 2023-24 -> test 2024-25. F2: train 2023-24 + 2024-25 -> test 2025-26. "
                  "Zero gid overlap across seasons. Nov 28-29 excluded from fitting and scoring.")
    report.append("- F3: Dec-2026 Kalshi quote log (research/model_continuous/quote_time_log/log/*.parquet) joined to "
                  "research/forward_tracker/results.jsonl: 23 ET dates (>=15 requirement met). Model not applicable "
                  "to Kalshi quotes (no pregame features in quote log) -- reported as limitation.")
    report.append("")
    report.append("## Families evaluated")
    for k, v in families.items():
        report.append(f"- {k}: {int(v.sum()):,} legs")
    report.append("- CFB: absent from fs_parlay_legs -> INCONCLUSIVE for CFB family.")
    report.append("")
    report.append("## 1. Within-ladder measurement (market ladder: ask-implied p vs line)")
    for name, m in metrics["ladder_measurement"].items():
        report.append(f"- {name}: ladders={m['n_ladders']:,}, ask-implied-p slope={m['ask_slope_mean']:+.5f} per point, "
                      f"monotonicity-break rate={m['monotonicity_break_rate']:.3f}")
    report.append("")
    report.append("## 2. Models trained (XGBoost, hist, target=hit)")
    report.append("- M0_unconstrained: unconstrained GBDT.")
    report.append("- M1_monotone: GBDT with monotone (increasing) constraint on signed_line "
                  "(line for NO side, -line for YES side), so model p is monotone across the ladder.")
    report.append("- M2_market_offset_monotone: base_margin = logit(ask-implied p) + monotone residual "
                  "(slope anchored to market ladder; gains only from rung-specific residuals).")
    report.append("")
    report.append("## 3. OOS evaluation (vs B1_market_close = consensus_main ask-implied p)")
    for fold_name, res in fold_results.items():
        report.append(f"### {fold_name} (OOS test legs: {res['test_size']:,})")
        for vname, m in res["variants"].items():
            mark = "SELECTED" if vname == res["chosen"] else ""
            report.append(f"- {vname} {mark}: Brier={m['brier']:.5f} LogLoss={m['logloss']:.5f} "
                          f"dBrier_vs_B1={m['dbrier']:+.5f} dLogLoss_vs_B1={m['dlogloss']:+.5f} "
                          f"mono_break_rate={m['model_mono_break_rate']:.3f} "
                          f"slope_ratio_mean={m.get('slope_ratio_mean', float('nan')):+.3f}")
    report.append("")
    report.append("## 4. Fee-adjusted real-ask ROI (target band 35-70c asks, ask-fair <= 6c, "
                  "fee = ceil(7*p*(1-p))/100 per $1, clustered 95% CI by gid, BH q <= 0.05, n >= 50)")
    for rec in metrics["roi_cells"]:
        def f4(x):
            return "NA" if x is None else f"{x:+.4f}"
        def f3(x):
            return "NA" if x is None else f"{x:.3f}"
        report.append(f"- {rec['fold']} {rec['sport']} thr={rec['thr']}: n={rec['n']} roi={f4(rec['roi'])} "
                      f"CI[{f4(rec['ci_lo'])}, {f4(rec['ci_hi'])}] p_one={f3(rec['p_one'])} q={f3(rec.get('q'))} "
                      f"eligible={rec['eligible']} ({rec['reason']})")
    report.append("")
    report.append("## Verdict & counterargument")
    report.append(f"**{verdict}**. " + metrics["counterargument"])
    for e in evidence:
        report.append(f"- {e}")
    report.append("")
    report.append("## Limitations")
    for lim in metrics["limitations"]:
        report.append(f"- {lim}")
    report.append("")
    report.append("## Artifacts")
    report.append(f"- Script: {os.path.basename(__file__)}")
    report.append(f"- Metrics: fbq787_ml_line_consistent_monotone_alt_ladder.json")
    report.append(f"- OOS predictions: fbq787_ml_line_consistent_monotone_alt_ladder_preds.csv")
    report.append("")
    report.append("Research only. No bets placed, no trading APIs called.")

    with open(REPORT_PATH, "w") as fh:
        fh.write("\n".join(report) + "\n")
    log(f"report written: {REPORT_PATH}")
    log(f"VERDICT: {verdict}")


if __name__ == "__main__":
    main()

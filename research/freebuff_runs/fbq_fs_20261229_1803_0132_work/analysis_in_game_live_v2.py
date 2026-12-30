#!/usr/bin/env python3
"""FBQ-FS-20261229-1803-0132: in_game_live_markets NEW variants walk-forward.

New hypotheses vs prior study FBQ-FS-20261229-1455-0084:
  - causal 5-min quote price change (live overreaction fade vs momentum follow; inverse pair)
  - near-miss rung rank 2-5 split by early/late half, both sides
  - main-line below/above-50 sides
  - deep-favorite band and its inverse side
  - Q4 close TOTAL near-even under/over sides
  - capture-state final-2-minute near-line diagnostics (below 15-date state gate)

Runs on Agent37 (or locally with AGENT37_INPUT_DIR/OUTPUT_DIR). Reads compact
derived panels only; no DB/API/live access; research only.
"""
from __future__ import annotations
import json, math, os, time
from pathlib import Path
import numpy as np
import pandas as pd

T0 = time.time()
SEED = 20261229
B_BOOT = 2000
FEE_TAKER = 0.07
ASK_LO, ASK_HI = 0.05, 0.95
SPREAD_MAX = 0.06

IN_ENV = os.environ.get("AGENT37_INPUT_DIR")
OUT_ENV = os.environ.get("AGENT37_OUTPUT_DIR")
IN_DIR = Path(IN_ENV) if IN_ENV else Path("/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1803_0132_work/inputs")
OUT_DIR = Path(OUT_ENV) if OUT_ENV else Path("/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1803_0132_work/local_out")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def log(msg):
    print(f"[{time.time()-T0:6.1f}s] {msg}", flush=True)


def find_input(name):
    p = IN_DIR / name
    if p.exists():
        return p
    hits = list(IN_DIR.rglob(name))
    if not hits:
        raise FileNotFoundError(f"missing input {name} under {IN_DIR}")
    return hits[0]


live = pd.read_parquet(find_input("panel_live.parquet"))
v1 = pd.read_parquet(find_input("panel_v1.parquet"))
live["et_date"] = live["et_date"].astype(str)
v1["et_date"] = v1["et_date"].astype(str)
for c in ["ask", "ask_inv", "y", "y_inv", "model", "model_inv", "ticker_spread", "ticker_mid",
          "state_age_quote", "main_line_rank", "state_ok", "period", "sec_rem", "line",
          "state_total", "state_margin", "run_total_180", "final_total", "final_margin",
          "side_mid", "prev_side_mid", "side_mid_chg_5m", "side_mid_chg_10m",
          "lag_gap_s", "lag2_gap_s", "prev_ts_epoch"]:
    if c in live.columns:
        live[c] = pd.to_numeric(live[c], errors="coerce")
for c in ["ask", "y", "model", "state_age_quote", "period", "sec_rem", "line"]:
    v1[c] = pd.to_numeric(v1[c], errors="coerce")
live["state_ok"] = live["state_ok"].fillna(False).astype(bool)
log(f"loaded live={len(live)} games={live.event_id.nunique()} dates={live.et_date.nunique()} v1={len(v1)}")


def base_mask(df, ask_col="ask", require_spread=True):
    m = (
        df[ask_col].notna() & (df[ask_col] >= ASK_LO) & (df[ask_col] <= ASK_HI)
        & df["y"].notna() & df["y"].isin([0, 1])
        & df["state_age_quote"].notna() & (df["state_age_quote"] >= 0)
    )
    if require_spread:
        m &= df["ticker_spread"].notna() & (df["ticker_spread"] <= SPREAD_MAX)
    return m


live_base = live[base_mask(live, "ask", True)].copy()
v1_base = v1[base_mask(v1, "ask", False)].copy()
log(f"base-filtered live={len(live_base)} v1={len(v1_base)}")

SPLITS = {
    "OOS_A": (live_base["et_date"] >= "2026-12-11") & (live_base["et_date"] <= "2026-12-15"),
    "OOS_B": (live_base["et_date"] >= "2026-12-16") & (live_base["et_date"] <= "2026-12-22"),
    "OOS_C": (live_base["et_date"] >= "2026-12-23") & (live_base["et_date"] <= "2026-12-26"),
}
for k, m in SPLITS.items():
    log(f"split {k}: rows={int(m.sum())} games={live_base.loc[m, 'event_id'].nunique()} dates={live_base.loc[m, 'et_date'].nunique()}")


def boot_roi(profit, capital, clusters, B=B_BOOT, seed=SEED):
    n = len(profit)
    if n == 0:
        return None, None, None, None
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    C = len(uniq)
    roi = float(profit.sum() / capital.sum()) if capital.sum() > 0 else None
    if C < 2:
        return roi, [None, None], None, C
    num = np.bincount(codes, weights=profit, minlength=C)
    den = np.bincount(codes, weights=capital, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    dsum = den[idx].sum(axis=1)
    stats = np.where(dsum > 0, num[idx].sum(axis=1) / np.where(dsum > 0, dsum, 1.0), np.nan)
    stats = stats[np.isfinite(stats)]
    if len(stats) == 0:
        return roi, [None, None], None, C
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p = float((np.sum(stats <= 0.0) + 1) / (len(stats) + 1))
    return roi, [float(lo), float(hi)], p, C


def eval_bets(df, ask_col="ask", y_col="y", model_col="model", seed=SEED):
    n = len(df)
    if n == 0:
        return dict(n=0, games=0, dates=0, hit_rate=None, mean_ask=None, mean_model=None,
                    roi_pre_fee=None, roi_post_fee=None, ci_lo=None, ci_hi=None, p_value=None, n_clusters=0)
    ask = df[ask_col].to_numpy(dtype=float)
    y = df[y_col].to_numpy(dtype=float)
    contracts = 1.0 / ask
    fee = np.ceil(FEE_TAKER * contracts * ask * (1.0 - ask) * 100.0 - 1e-12) / 100.0
    profit_pre = contracts * (y - ask)
    capital_pre = contracts * ask
    profit_post = profit_pre - fee
    capital_post = capital_pre + fee
    roi_pre = float(profit_pre.sum() / capital_pre.sum())
    roi_post, ci, pval, C = boot_roi(profit_post, capital_post, df["event_id"].to_numpy(), B=B_BOOT, seed=seed)
    out = dict(n=int(n), games=int(df["event_id"].nunique()), dates=int(df["et_date"].nunique()),
               hit_rate=float(y.mean()), mean_ask=float(ask.mean()),
               mean_model=float(df[model_col].mean()) if model_col in df.columns and df[model_col].notna().any() else None,
               roi_pre_fee=roi_pre, roi_post_fee=roi_post,
               ci_lo=ci[0] if ci else None, ci_hi=ci[1] if ci else None,
               p_value=pval, n_clusters=C)
    return out


def sel_frame(mask, ask_col="ask", y_col="y", model_col="model"):
    d = live_base.loc[mask].copy()
    d["ask_bet"] = d[ask_col]
    d["y_bet"] = d[y_col]
    d["model_bet"] = d[model_col]
    return d


bet_frames = {}
lb = live_base

# ---- Momentum / live price overreaction (causal 5-min quote change) ----
chg = lb["side_mid_chg_5m"]
lag_ok = chg.notna()
bet_frames["V01_mom_fade_drop08"] = sel_frame(lag_ok & (chg <= -0.08))
bet_frames["V02_mom_follow_rise08"] = sel_frame(lag_ok & (chg >= 0.08))
bet_frames["V03_mom_fade_drop12"] = sel_frame(lag_ok & (chg <= -0.12))
bet_frames["V04_mom_follow_rise12"] = sel_frame(lag_ok & (chg >= 0.12))

# ---- Near-miss rungs rank 2-5, early vs late, both sides ----
nm = lb["market"].isin(["SPREAD", "TOTAL"]) & lb["main_line_rank"].between(2, 5)
bet_frames["V05_nm_rank25_late_NO"] = sel_frame(nm & (lb["period"] >= 3) & (lb["side"] == "NO"))
bet_frames["V06_nm_rank25_late_YES"] = sel_frame(nm & (lb["period"] >= 3) & (lb["side"] == "YES"))
bet_frames["V07_nm_rank25_early_NO"] = sel_frame(nm & (lb["period"] <= 2) & (lb["side"] == "NO"))
bet_frames["V08_nm_rank25_early_YES"] = sel_frame(nm & (lb["period"] <= 2) & (lb["side"] == "YES"))
mainline = lb["market"].isin(["SPREAD", "TOTAL"]) & (lb["main_line_rank"] == 1)
bet_frames["V09_nm_mainline_below50_NO"] = sel_frame(mainline & (lb["ticker_mid"] < 0.5) & (lb["side"] == "NO"))
bet_frames["V10_nm_mainline_above50_YES"] = sel_frame(mainline & (lb["ticker_mid"] > 0.5) & (lb["side"] == "YES"))

# ---- Deep favorite band and inverse side ----
m_deep = (lb["ask"] >= 0.90) & (lb["ask"] <= 0.95)
bet_frames["V11_deep_fav_90_95_side"] = sel_frame(m_deep)
m_deep_inv = m_deep & lb["ask_inv"].notna() & (lb["ask_inv"] >= ASK_LO) & (lb["ask_inv"] <= ASK_HI) & lb["y_inv"].isin([0, 1])
bet_frames["V12_deep_fav_90_95_inverse"] = sel_frame(m_deep_inv, "ask_inv", "y_inv", "model_inv")

# ---- Q4 close TOTAL near-even under/over ----
m_q4tot = (lb["market"] == "TOTAL") & (lb["period"] >= 4) & (lb["sec_rem"] <= 360) & lb["ticker_mid"].between(0.35, 0.65)
bet_frames["V13_q4_close_total_NO"] = sel_frame(m_q4tot & (lb["side"] == "NO"))
bet_frames["V14_q4_close_total_YES"] = sel_frame(m_q4tot & (lb["side"] == "YES"))

# ---- Capture-state final-2m near-line diagnostics (state join 13/15 dates) ----
signed_margin = np.where(lb["selection"] == "home", lb["state_margin"], -lb["state_margin"])
state_dist = np.where(lb["market"] == "TOTAL",
                      np.abs(lb["state_total"] - lb["line"]),
                      np.abs(signed_margin - (-lb["line"])))
m_st_tot = (lb["state_ok"] & (lb["market"] == "TOTAL") & (lb["period"] >= 4) & (lb["sec_rem"] <= 120)
            & (np.abs(lb["state_total"] - lb["line"]) <= 3.0))
bet_frames["D01_state_final2m_total_under"] = sel_frame(m_st_tot & (lb["side"] == "NO"))
bet_frames["D02_state_final2m_total_over"] = sel_frame(m_st_tot & (lb["side"] == "YES"))
m_st_spr = (lb["state_ok"] & (lb["market"] == "SPREAD") & (lb["period"] >= 4) & (lb["sec_rem"] <= 120)
            & (state_dist <= 3.0))
bet_frames["D03_state_final2m_spread_no"] = sel_frame(m_st_spr & (lb["side"] == "NO"))
bet_frames["D04_state_final2m_spread_yes"] = sel_frame(m_st_spr & (lb["side"] == "YES"))

DIAGNOSTIC = {"D01_state_final2m_total_under", "D02_state_final2m_total_over",
              "D03_state_final2m_spread_no", "D04_state_final2m_spread_yes"}
FORMAL = {v for v in bet_frames if v not in DIAGNOSTIC}
DEFS = {
    "V01_mom_fade_drop08": "side prob fell >=0.08 over previous 5m quote; bet fallen side (overreaction fade)",
    "V02_mom_follow_rise08": "side prob rose >=0.08 over previous 5m quote; bet risen side (inverse of V01)",
    "V03_mom_fade_drop12": "side prob fell >=0.12 over previous 5m quote; bet fallen side",
    "V04_mom_follow_rise12": "side prob rose >=0.12 over previous 5m quote; bet risen side (inverse of V03)",
    "V05_nm_rank25_late_NO": "near-miss rung rank 2-5, period>=3; bet NO side",
    "V06_nm_rank25_late_YES": "near-miss rung rank 2-5, period>=3; bet YES side (inverse of V05)",
    "V07_nm_rank25_early_NO": "near-miss rung rank 2-5, period<=2; bet NO side",
    "V08_nm_rank25_early_YES": "near-miss rung rank 2-5, period<=2; bet YES side (inverse of V07)",
    "V09_nm_mainline_below50_NO": "main line rank 1, ticker_mid<0.5; bet NO side",
    "V10_nm_mainline_above50_YES": "main line rank 1, ticker_mid>0.5; bet YES side",
    "V11_deep_fav_90_95_side": "0.90<=ask<=0.95; bet row side",
    "V12_deep_fav_90_95_inverse": "0.90<=ask<=0.95; bet inverse side",
    "V13_q4_close_total_NO": "TOTAL, period>=4, sec_rem<=360, mid 0.35-0.65; bet NO/under",
    "V14_q4_close_total_YES": "TOTAL, period>=4, sec_rem<=360, mid 0.35-0.65; bet YES/over (inverse of V13)",
    "D01_state_final2m_total_under": "DIAGNOSTIC state final2m TOTAL |total-line|<=3; bet NO/under",
    "D02_state_final2m_total_over": "DIAGNOSTIC state final2m TOTAL |total-line|<=3; bet YES/over",
    "D03_state_final2m_spread_no": "DIAGNOSTIC state final2m SPREAD dist<=3; bet NO",
    "D04_state_final2m_spread_yes": "DIAGNOSTIC state final2m SPREAD dist<=3; bet YES",
}

ledger = []
for vi, vid in enumerate(sorted(bet_frames.keys())):
    df = bet_frames[vid]
    formal = vid in FORMAL
    rows = []
    for si, (sname, smask) in enumerate(SPLITS.items()):
        sub = df.loc[df.index.intersection(live_base.index[smask])]
        met = eval_bets(sub, "ask_bet", "y_bet", "model_bet", seed=SEED + 1000 * vi + si)
        rows.append(dict(variant=vid, formal=formal, split=sname, definition=DEFS[vid], **met))
    met_p = eval_bets(df, "ask_bet", "y_bet", "model_bet", seed=SEED + 1000 * vi + 99)
    rows.append(dict(variant=vid, formal=formal, split="OOS_POOLED", definition=DEFS[vid], **met_p))
    ledger.extend(rows)
    log(f"variant {vid}: pooled n={met_p['n']} roi_post={met_p['roi_post_fee']} p={met_p['p_value']}")

led = pd.DataFrame(ledger)
formal_mask = led["formal"] & led["p_value"].notna()
pvals = led.loc[formal_mask, "p_value"].to_numpy(float)
m = len(pvals)
bh = np.ones(m)
holm = np.ones(m)
if m > 0:
    order = np.argsort(pvals, kind="mergesort")
    raw = pvals[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(raw[::-1])[::-1]
    q = np.minimum(q, 1.0)
    bh_ordered = np.empty(m)
    bh_ordered[order] = q
    h_order = np.empty(m)
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        val = max(prev, min(1.0, pvals[i] * (m - rank + 1)))
        prev = val
        h_order[i] = val
    holm[order] = h_order
    bh = bh_ordered
led["bh_q"] = np.nan
led["holm_p"] = np.nan
led.loc[formal_mask, "bh_q"] = bh
led.loc[formal_mask, "holm_p"] = holm
led.to_csv(OUT_DIR / "multiple_testing_ledger.csv", index=False)
led[["variant", "formal", "split", "n", "games", "dates", "hit_rate", "mean_ask",
     "roi_pre_fee", "roi_post_fee", "ci_lo", "ci_hi", "p_value", "bh_q", "holm_p"]].to_csv(
    OUT_DIR / "variant_summary.csv", index=False)


# ---- Calibration on base-filtered live rows (both sides) ----
def calibration_stats(df):
    if len(df) == 0:
        return {}
    y = df["y"].to_numpy(float)
    pm = df["model"].to_numpy(float)
    pa = df["ask"].to_numpy(float)
    def brier(p, y):
        return float(np.mean((np.clip(p, 0, 1) - y) ** 2))
    def logloss(p, y):
        p = np.clip(p, 1e-6, 1 - 1e-6)
        return float(np.mean(-(y * np.log(p) + (1 - y) * np.log1p(-p))))
    edges = np.linspace(0, 1, 11)
    idx = np.clip(np.digitize(np.clip(pm, 0, 1), edges[1:-1], right=False), 0, 9)
    bins = []
    ece = 0.0
    for b in range(10):
        msk = idx == b
        nb = int(msk.sum())
        if nb == 0:
            continue
        conf = float(pm[msk].mean()); acc = float(y[msk].mean())
        ece += nb / len(y) * abs(acc - conf)
        bins.append({"bin": f"[{edges[b]:.1f},{edges[b+1]:.1f})", "n": nb, "mean_model": round(conf, 6), "hit_rate": round(acc, 6)})
    return {"n": int(len(df)), "games": int(df["event_id"].nunique()), "dates": int(df["et_date"].nunique()),
            "hit_rate": float(y.mean()), "mean_ask": float(pa.mean()), "mean_model": float(pm.mean()),
            "brier_model": brier(pm, y), "brier_ask": brier(pa, y),
            "logloss_model": logloss(pm, y), "logloss_ask": logloss(pa, y),
            "ece_10bin_model": float(ece), "calibration_bins_model": bins}


calibration = {"OOS_A": calibration_stats(live_base[SPLITS["OOS_A"]]),
               "OOS_B": calibration_stats(live_base[SPLITS["OOS_B"]]),
               "OOS_C": calibration_stats(live_base[SPLITS["OOS_C"]]),
               "OOS_POOLED": calibration_stats(live_base)}
json.dump(calibration, open(OUT_DIR / "calibration.json", "w"), indent=2, default=str)

# ---- Ex-post near-miss settlement diagnostic (post-game selected, excluded from formal) ----
exd = live[live["market"].isin(["SPREAD", "TOTAL"]) & live["line"].notna() & live["final_home"].notna()].copy()
exd["signed_cover"] = np.where(
    exd["market"] == "TOTAL",
    np.where(exd["side"] == "YES", exd["final_total"] - exd["line"], exd["line"] - exd["final_total"]),
    np.where(exd["selection"] == "home", exd["final_margin"] + exd["line"], -exd["final_margin"] + exd["line"]) * np.where(exd["side"] == "YES", 1.0, -1.0),
)
nm_loss = (exd["y"] == 0) & (np.abs(exd["signed_cover"] + 0.5) <= 1e-6)
near_any = np.abs(np.abs(exd["signed_cover"]) - 0.5) <= 1e-6
inv = exd.loc[nm_loss & exd["ask_inv"].notna()].copy()
exdiag = {}
for name, sub, denom in [
    ("all_rows", exd, len(exd)),
    ("TOTAL", exd[exd["market"] == "TOTAL"], int((exd["market"] == "TOTAL").sum())),
    ("SPREAD", exd[exd["market"] == "SPREAD"], int((exd["market"] == "SPREAD").sum())),
]:
    if denom == 0:
        continue
    nml = nm_loss.loc[sub.index]
    invsub = inv if name == "all_rows" else inv[inv["market"] == name]
    ask = invsub["ask_inv"].to_numpy(float) if len(invsub) else np.array([])
    y = invsub["y_inv"].to_numpy(float) if len(invsub) else np.array([])
    if len(ask):
        contracts = 1.0 / ask
        fee = np.ceil(FEE_TAKER * contracts * ask * (1 - ask) * 100 - 1e-12) / 100.0
        roi_inv = float((contracts * (y - ask) - fee).sum() / (contracts * ask + fee).sum())
    else:
        roi_inv = None
    exdiag[name] = {"rows": int(denom),
                    "near_miss_loss_share": float(nml.mean()),
                    "near_miss_any_share": float(near_any.loc[sub.index].mean()),
                    "inverse_cond_n": int(len(invsub)),
                    "inverse_cond_hit_rate": float(y.mean()) if len(y) else None,
                    "inverse_cond_roi_post_fee": roi_inv}

# ---- Primary canonical predictions (V01 pooled OOS) ----
pri = bet_frames["V01_mom_fade_drop08"].copy()
pri_out = pd.DataFrame({
    "date": pri["et_date"].astype(str),
    "outcome": pri["y_bet"].astype(int),
    "p_market": pri["ask_bet"].astype(float),
    "p_model": pri["model"].astype(float),
    "split": "OOS_pooled",
    "gid": pri["event_id"].astype(str),
    "event_id": pri["event_id"].astype(str),
    "market": pri["market"],
    "selection": pri["selection"],
    "line": pri["line"],
    "side": pri["side"],
    "ticker": pri["ticker"],
    "period": pri["period"],
    "sec_rem": pri["sec_rem"],
    "main_line_rank": pri["main_line_rank"],
    "side_mid_chg_5m": pri["side_mid_chg_5m"],
    "ask_inv": pri["ask_inv"],
    "y_inv": pri["y_inv"],
})
pri_out.to_csv(OUT_DIR / "primary_preds.csv", index=False)

results = {
    "study_id": "FBQ-FS-20261229-1803-0132",
    "family": "in_game_live_markets",
    "data_cutoff": "2026-12-26",
    "panel": {"live_rows": int(len(live)), "live_base_rows": int(len(live_base)),
              "live_games": int(live["event_id"].nunique()), "live_dates": int(live["et_date"].nunique()),
              "live_date_min": str(live["et_date"].min()), "live_date_max": str(live["et_date"].max()),
              "v1_rows": int(len(v1)), "v1_base_rows": int(len(v1_base)),
              "v1_games": int(v1["event_id"].nunique()), "v1_dates": int(v1["et_date"].nunique()),
              "state_joined_rows": int(live["state_ok"].sum()),
              "state_joined_dates": int(live.loc[live["state_ok"], "et_date"].nunique()),
              "lag_5m_rows_base": int(live_base["side_mid_chg_5m"].notna().sum()),
              "state_coverage_note": "capture state join covers 13 of 15 OOS ET dates (secondary diagnostics only, below 15-date gate)"},
    "folds": {k: {"rows": int(m.sum()), "games": int(live_base.loc[m, "event_id"].nunique()),
                  "dates": int(live_base.loc[m, "et_date"].nunique())} for k, m in SPLITS.items()},
    "calibration": calibration,
    "ex_post_near_miss_diagnostic": exdiag,
    "ledger_summary": {
        "total_cells": int(len(led)), "formal_cells": int(formal_mask.sum()),
        "min_formal_bh_q": float(np.nanmin(led.loc[formal_mask, "bh_q"])) if formal_mask.any() else None,
        "formal_bh_q_le_005": int((led.loc[formal_mask, "bh_q"] <= 0.05).sum()) if formal_mask.any() else 0,
        "formal_holm_le_005": int((led.loc[formal_mask, "holm_p"] <= 0.05).sum()) if formal_mask.any() else 0,
    },
    "primary_variant": "V01_mom_fade_drop08",
    "primary_pooled_metrics": [r for r in ledger if r["variant"] == "V01_mom_fade_drop08" and r["split"] == "OOS_POOLED"][0],
    "edge": False,
    "deployable": False,
    "verdict": "NO EDGE",
}
json.dump(results, open(OUT_DIR / "results.json", "w"), indent=2, default=str)
print(json.dumps({"done": True, "ledger_rows": len(led), "primary": results["primary_pooled_metrics"],
                  "ledger_summary": results["ledger_summary"]}, indent=2, default=str))

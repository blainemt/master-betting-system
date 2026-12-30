#!/usr/bin/env python3
"""FBQ-FS-20261229-1455-0084: in_game_live_markets new variants walk-forward.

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
IN_DIR = Path(IN_ENV) if IN_ENV else Path("/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1455_0084_work/inputs")
OUT_DIR = Path(OUT_ENV) if OUT_ENV else Path("/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1455_0084_work/local_out")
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
          "state_total", "state_margin", "run_total_180", "final_total", "final_margin"]:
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


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def expit(x):
    x = np.asarray(x, dtype=float)
    out = np.empty_like(x)
    pos = x >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-x[pos]))
    ex = np.exp(x[~pos])
    out[~pos] = ex / (1.0 + ex)
    return out


def fit_logistic_1d(p_in, y, ridge=1e-6, iters=30):
    x = logit(p_in)
    X = np.column_stack([np.ones(len(x)), x])
    y = np.asarray(y, dtype=float)
    beta = np.zeros(2)
    for _ in range(iters):
        eta = X @ beta
        mu = expit(eta)
        w = np.maximum(mu * (1 - mu), 1e-9)
        grad = X.T @ (y - mu) - ridge * np.array([0.0, beta[1]])
        H = X.T @ (X * w[:, None]) + np.diag([ridge * 0.0, ridge])
        step = np.linalg.solve(H + 1e-9 * np.eye(2), grad)
        beta = beta + step
        if np.max(np.abs(step)) < 1e-8:
            break
    return float(beta[0]), float(beta[1])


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


def apply_split_eval(bet_df, variant_id, formal, definition, seed_offset=0):
    rows = []
    for si, (sname, mask) in enumerate(SPLITS.items()):
        sub = bet_df[mask[bet_df.index]] if len(bet_df) else bet_df
        # masks are indexed to live_base; align by index
        met = eval_bets(sub, seed=SEED + 1000 * seed_offset + si)
        rows.append(dict(variant=variant_id, formal=bool(formal), split=sname, definition=definition, **met))
    met_p = eval_bets(bet_df, seed=SEED + 1000 * seed_offset + 99)
    rows.append(dict(variant=variant_id, formal=bool(formal), split="OOS_POOLED", definition=definition, **met_p))
    return rows


# Build variant selected betting frames on live_base (index preserved)
def sel_frame(mask, ask_col="ask", y_col="y", model_col="model"):
    d = live_base.loc[mask].copy()
    d["ask_bet"] = d[ask_col]
    d["y_bet"] = d[y_col]
    d["model_bet"] = d[model_col]
    return d


# variant masks / frames
variants_meta = []
bet_frames = {}

# V01-V05 side rules
m = base_mask(live_base) & ((live_base["model"] - live_base["ask"]) >= 0.05)
bet_frames["V01_model_edge_ge05_side"] = sel_frame(m)
m = base_mask(live_base) & ((live_base["model"] - live_base["ask"]) >= 0.10)
bet_frames["V02_model_edge_ge10_side"] = sel_frame(m)
# V03 inverse side when ask - model >= 0.05; bet side must pass base on ask_inv/y_inv
m3 = (base_mask(live_base) & ((live_base["ask"] - live_base["model"]) >= 0.05)
      & live_base["ask_inv"].notna() & (live_base["ask_inv"] >= ASK_LO) & (live_base["ask_inv"] <= ASK_HI)
      & live_base["y_inv"].notna())
bet_frames["V03_model_fade_ge05_inverse"] = sel_frame(m3, "ask_inv", "y_inv", "model_inv")
m = base_mask(live_base) & (live_base["ask"] >= 0.80) & (live_base["ask"] <= 0.95)
bet_frames["V04_favorite_side_80_95"] = sel_frame(m)
m = base_mask(live_base) & (live_base["ask"] >= 0.05) & (live_base["ask"] <= 0.20)
bet_frames["V05_longshot_side_05_20"] = sel_frame(m)
# V06 fade heavy favorite NO
m = base_mask(live_base) & (live_base["side"] == "NO") & (live_base["ticker_mid"] >= 0.85)
bet_frames["V06_fade_heavy_favorite_no"] = sel_frame(m)
# near-miss rungs rank 2-5
nm_mask = base_mask(live_base) & live_base["market"].isin(["SPREAD", "TOTAL"]) & live_base["main_line_rank"].between(2, 5)
bet_frames["V07_nearmiss_adjacent_NO"] = sel_frame(nm_mask & (live_base["side"] == "NO"))
bet_frames["V08_nearmiss_adjacent_YES"] = sel_frame(nm_mask & (live_base["side"] == "YES"))
bet_frames["V09_nearmiss_below50_YES"] = sel_frame(nm_mask & (live_base["side"] == "YES") & (live_base["ticker_mid"] < 0.5))
bet_frames["V10_nearmiss_below50_NO"] = sel_frame(nm_mask & (live_base["side"] == "NO") & (live_base["ticker_mid"] < 0.5))
bet_frames["V11_nearmiss_above50_NO"] = sel_frame(nm_mask & (live_base["side"] == "NO") & (live_base["ticker_mid"] > 0.5))
bet_frames["V12_nearmiss_above50_YES"] = sel_frame(nm_mask & (live_base["side"] == "YES") & (live_base["ticker_mid"] > 0.5))
# V13
m = base_mask(live_base) & ((live_base["model"] - live_base["ask"]) >= 0.05) & (live_base["period"] >= 3)
bet_frames["V13_model_edge_ge05_q3q4"] = sel_frame(m)
# V16-V18 state diagnostics
side_no = live_base["side"] == "NO"
side_yes = live_base["side"] == "YES"
signed_margin = np.where(live_base["selection"] == "home", live_base["state_margin"], -live_base["state_margin"])
state_dist = np.where(live_base["market"] == "TOTAL",
                      np.abs(live_base["state_total"] - live_base["line"]),
                      np.abs(signed_margin - (-live_base["line"])))
m16 = (base_mask(live_base) & live_base["state_ok"] & live_base["market"].isin(["SPREAD", "TOTAL"])
       & (live_base["period"] >= 4) & (live_base["sec_rem"] <= 360)
       & (state_dist <= 3.0) & side_no)
bet_frames["V16_state_nearmiss_no"] = sel_frame(m16)
m17 = base_mask(live_base) & live_base["state_ok"] & (live_base["market"] == "TOTAL") & (live_base["run_total_180"] >= 12) & side_no
bet_frames["V17_state_run_fade_under"] = sel_frame(m17)
m18 = base_mask(live_base) & live_base["state_ok"] & (live_base["market"] == "TOTAL") & (live_base["run_total_180"] >= 12) & side_yes
bet_frames["V18_state_run_continue_over"] = sel_frame(m18)

# V14/V15 fitted walk-forward Platt calibration
def fitted_platt_frame(kind):
    parts = []
    params = {}
    test_min_dates = {"OOS_A": "2026-12-11", "OOS_B": "2026-12-16", "OOS_C": "2026-12-23"}
    for fname, test_min in test_min_dates.items():
        tr_v1 = v1_base
        tr_live = live_base[live_base["et_date"] < test_min]
        if kind == "model":
            p_in_tr = np.concatenate([tr_v1["model"].to_numpy(float), tr_live["model"].to_numpy(float)])
            p_in_te = live_base["model"].to_numpy(float)
        else:
            p_in_tr = np.concatenate([tr_v1["ask"].to_numpy(float), tr_live["ask"].to_numpy(float)])
            p_in_te = live_base["ask"].to_numpy(float)
        y_tr = np.concatenate([tr_v1["y"].to_numpy(float), tr_live["y"].to_numpy(float)])
        a, b = fit_logistic_1d(p_in_tr, y_tr)
        params[fname] = {"a": a, "b": b, "train_rows": int(len(y_tr)), "max_train_date": str(max(tr_v1["et_date"].max(), tr_live["et_date"].max() if len(tr_live) else ""))}
        p_cal = expit(a + b * logit(p_in_te))
        test_mask = (live_base["et_date"] >= test_min) & (
            (live_base["et_date"] <= "2026-12-15") if fname == "OOS_A" else
            ((live_base["et_date"] <= "2026-12-22") if fname == "OOS_B" else True))
        sel = test_mask & (live_base["ask"] >= ASK_LO) & (live_base["ask"] <= ASK_HI) & ((p_cal - live_base["ask"].to_numpy(float)) >= 0.03)
        d = live_base.loc[sel].copy()
        d["ask_bet"] = d["ask"]
        d["y_bet"] = d["y"]
        d["model_bet"] = p_cal[sel.to_numpy()]
        parts.append(d)
    return pd.concat(parts, ignore_index=False) if parts else live_base.iloc[0:0], params

v14, v14_params = fitted_platt_frame("model")
bet_frames["V14_platt_model_cal_edge03"] = v14
v15, v15_params = fitted_platt_frame("ask")
bet_frames["V15_platt_ask_cal_edge03"] = v15

FORMAL = {v for v in bet_frames if v not in ("V16_state_nearmiss_no", "V17_state_run_fade_under", "V18_state_run_continue_over")}
DEFS = {
    "V01_model_edge_ge05_side": "model - ask >= 0.05; bet row side",
    "V02_model_edge_ge10_side": "model - ask >= 0.10; bet row side",
    "V03_model_fade_ge05_inverse": "ask - model >= 0.05; bet inverse side",
    "V04_favorite_side_80_95": "0.80 <= ask <= 0.95; bet row side",
    "V05_longshot_side_05_20": "0.05 <= ask <= 0.20; bet row side",
    "V06_fade_heavy_favorite_no": "ticker_mid >= 0.85; bet NO side",
    "V07_nearmiss_adjacent_NO": "near-miss rung rank 2-5; bet NO/inverse side",
    "V08_nearmiss_adjacent_YES": "near-miss rung rank 2-5; bet YES side",
    "V09_nearmiss_below50_YES": "near-miss rung mid<0.5; bet YES",
    "V10_nearmiss_below50_NO": "near-miss rung mid<0.5; bet NO",
    "V11_nearmiss_above50_NO": "near-miss rung mid>0.5; bet NO",
    "V12_nearmiss_above50_YES": "near-miss rung mid>0.5; bet YES",
    "V13_model_edge_ge05_q3q4": "model - ask >= 0.05 and period>=3",
    "V14_platt_model_cal_edge03": "walk-forward Platt y~logit(model); p_cal - ask >= 0.03",
    "V15_platt_ask_cal_edge03": "walk-forward Platt y~logit(ask); p_cal - ask >= 0.03",
    "V16_state_nearmiss_no": "DIAGNOSTIC state near-miss Q4<=360s dist<=3; bet NO",
    "V17_state_run_fade_under": "DIAGNOSTIC 180s run_total>=12; bet TOTAL under/NO",
    "V18_state_run_continue_over": "DIAGNOSTIC 180s run_total>=12; bet TOTAL over/YES",
}

ledger = []
for vi, vid in enumerate(sorted(bet_frames.keys())):
    df = bet_frames[vid]
    # preserve index alignment to live_base for splits; for fitted df index subset of live_base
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
# BH/Holm on formal cells
formal_mask = led["formal"] & led["p_value"].notna()
pvals = led.loc[formal_mask, "p_value"].to_numpy(float)
m = len(pvals)
bh = np.ones(m)
holm = np.ones(m)
if m > 0:
    order = np.argsort(pvals, kind="mergesort")
    # BH step-up
    raw = pvals[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(raw[::-1])[::-1]
    q = np.minimum(q, 1.0)
    bh_ordered = np.empty(m)
    bh_ordered[order] = q
    # Holm step-down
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
# compact summary
led[["variant", "formal", "split", "n", "games", "dates", "hit_rate", "mean_ask",
     "roi_pre_fee", "roi_post_fee", "ci_lo", "ci_hi", "p_value", "bh_q", "holm_p"]].to_csv(
    OUT_DIR / "variant_summary.csv", index=False)

# Calibration analysis on base-filtered live rows (both sides) by fold and pooled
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

# Ex-post near-miss settlement diagnostic (post-game selected; excluded from formal tests)
exd = live[live["market"].isin(["SPREAD", "TOTAL"]) & live["line"].notna() & live["final_home"].notna()].copy()
exd["signed_cover"] = np.where(
    exd["market"] == "TOTAL",
    np.where(exd["side"] == "YES", exd["final_total"] - exd["line"], exd["line"] - exd["final_total"]),
    np.where(exd["selection"] == "home", exd["final_margin"] + exd["line"], -exd["final_margin"] + exd["line"]) * np.where(exd["side"] == "YES", 1.0, -1.0),
)
nm_loss = (exd["y"] == 0) & (np.abs(exd["signed_cover"] + 0.5) <= 1e-6)
# near-miss either direction (outcome 0.5 from line regardless of side won/lost)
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
    exdiag[name] = {"rows": int(denom), "near_miss_loss_share": float(nml.mean() / denom * denom) if False else float(nm_loss.loc[sub.index].mean()),
                    "near_miss_any_share": float(near_any.loc[sub.index].mean()),
                    "inverse_cond_n": int(len(invsub)), "inverse_cond_hit_rate": float(y.mean()) if len(y) else None,
                    "inverse_cond_roi_post_fee": roi_inv}

# Primary canonical predictions (V07 pooled OOS)
pri = bet_frames["V07_nearmiss_adjacent_NO"].copy()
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
})
pri_out.to_csv(OUT_DIR / "primary_preds.csv", index=False)

results = {
    "study_id": "FBQ-FS-20261229-1455-0084",
    "family": "in_game_live_markets",
    "data_cutoff": "2026-12-26",
    "panel": {"live_rows": int(len(live)), "live_base_rows": int(len(live_base)),
              "live_games": int(live["event_id"].nunique()), "live_dates": int(live["et_date"].nunique()),
              "live_date_min": str(live["et_date"].min()), "live_date_max": str(live["et_date"].max()),
              "v1_rows": int(len(v1)), "v1_base_rows": int(len(v1_base)),
              "v1_games": int(v1["event_id"].nunique()), "v1_dates": int(v1["et_date"].nunique()),
              "state_joined_rows": int(live["state_ok"].sum()),
              "state_joined_dates": int(live.loc[live["state_ok"], "et_date"].nunique()),
              "state_coverage_note": "capture state join covers 13 of 15 OOS ET dates (secondary diagnostics only, below 15-date gate)"},
    "folds": {k: {"rows": int(m.sum()), "games": int(live_base.loc[m, "event_id"].nunique()),
                  "dates": int(live_base.loc[m, "et_date"].nunique())} for k, m in SPLITS.items()},
    "calibration": calibration,
    "ex_post_near_miss_diagnostic": exdiag,
    "platt_params": {"V14_model": v14_params, "V15_ask": v15_params},
    "ledger_summary": {
        "total_cells": int(len(led)), "formal_cells": int(formal_mask.sum()),
        "min_formal_bh_q": float(np.nanmin(led.loc[formal_mask, "bh_q"])) if formal_mask.any() else None,
        "formal_bh_q_le_005": int((led.loc[formal_mask, "bh_q"] <= 0.05).sum()) if formal_mask.any() else 0,
        "formal_holm_le_005": int((led.loc[formal_mask, "holm_p"] <= 0.05).sum()) if formal_mask.any() else 0,
    },
    "primary_variant": "V07_nearmiss_adjacent_NO",
    "primary_pooled_metrics": [r for r in ledger if r["variant"] == "V07_nearmiss_adjacent_NO" and r["split"] == "OOS_POOLED"][0],
    "edge": False,
    "deployable": False,
    "verdict": "NO EDGE",
}
json.dump(results, open(OUT_DIR / "results.json", "w"), indent=2, default=str)
print(json.dumps({"done": True, "ledger_rows": len(led), "primary": results["primary_pooled_metrics"],
                  "ledger_summary": results["ledger_summary"]}, indent=2, default=str))

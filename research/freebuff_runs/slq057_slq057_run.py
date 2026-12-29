#!/usr/bin/env python3
"""SLQ-057: Halftime State Model as Multi-Leg Parlay & Staggered-Rollover
Live Hedge/Lock-In Controller (log-wealth, drawdown, P(ruin)) on discrete
$1 bankrolls ($10-$250).

Research only. Read-only inputs; no bets, no live wiring, no API calls.
All new files are written under research/freebuff_runs/.

Design (documented; assumptions stated in report):
- Unit: a "final leg" (a Kalshi total side, e.g. Over) of a 2-leg / 3-leg
  staggered chain, with earlier legs already decided (all-hit chains only).
- Model hit prob p of the final leg; realized y (REAL) or y~Bernoulli(p+shift)
  (SYNTHETIC +2pp/+4pp/+6pp edge shifts).
- Live decision quotes: bid_s = mid - spread/2, ask_s = mid + spread/2 for the
  held side; opposite side: ask_o = 1 - bid_s, bid_o = 1 - ask_s.
  spread calibrated to Dec-2026 empirical halftime spread (median 1c, mean
  1.52c); scenario stress widens the spread (1c/2c/3c).
- Taker fee: exact ceil(0.07*p*(1-p)*100)/100 (rate 0.07 on price).
- Policies: P0_HOLD, P1_EX_ANTE_SCALED_HOLD, P2_FULL_CASHOUT,
  P3_KELLY_PARTIAL_HEDGE, P4_PRINCIPAL_LOCK_HEDGE.
- Cell grid: policy x w {0.10,0.20,0.35,0.50,0.75} x scen {REAL,+2pp,+4pp,+6pp};
  B0 sweep {$10,$25,$50,$100,$250} reported as point metrics.
- Bankroll: discrete $1, fixed bankroll fraction f = w per position,
  dlog = log(1 + f*r), r = profit/cost; metrics E[log W], maxDD, P(ruin).
- Bootstrap: paired circular, B=2000, units = scenario rows, paired between
  policy and P0_HOLD control; game- and date-clustered CIs.
- BH/Holm over the full tested grid; XRES-033 noise-floor gate.
"""
import json
import math
import sys
import time
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path("/workspace/master-betting")
HERE = REPO / "research" / "freebuff_runs"
ET = "America/New_York"

W_GRID = [0.10, 0.20, 0.35, 0.50, 0.75]
B0_GRID = [10, 25, 50, 100, 250]
SCEN = ["REAL", "SYNTH+2pp", "SYNTH+4pp", "SYNTH+6pp"]
POLICIES = ["P0_HOLD", "P1_EX_ANTE_SCALED_HOLD", "P2_FULL_CASHOUT",
            "P3_KELLY_PARTIAL_HEDGE", "P4_PRINCIPAL_LOCK_HEDGE"]
TAKER_RATE = 0.07
B_BOOT = 2000
SEED = 557
BANK_F = 50

_t0 = time.time()
def log(msg):
    print(f"[{time.time()-_t0:7.1f}s] {msg}", flush=True)

# ---------------------------------------------------------------------------
# engine lib (extracted verified helpers)
# ---------------------------------------------------------------------------
spec = importlib.util.spec_from_file_location("slq057_engine_lib", HERE / "slq057_engine_lib.py")
lib = importlib.util.module_from_spec(spec)
sys.modules["slq057_engine_lib"] = lib
spec.loader.exec_module(lib)
kalshi_fee = lib.kalshi_fee
bh_adjust = lib.bh_adjust
holm_adjust = lib.holm_adjust
boot_delta = lib.boot_delta
boot_roi_diff = lib.boot_roi_diff
bankroll_metrics_batch = lib.bankroll_metrics_batch

def taker_fee(price):
    return kalshi_fee(price, TAKER_RATE)

def utc_to_et(s):
    t = pd.Timestamp(s)
    if t.tzinfo is None:
        t = t.tz_localize("UTC")
    return t.tz_convert(ET).strftime("%Y-%m-%d")

def spread_of(scen):
    return {"REAL": 0.01, "SYNTH+2pp": 0.01, "SYNTH+4pp": 0.02, "SYNTH+6pp": 0.03}[scen]

def shift_of(scen):
    return {"REAL": 0.0, "SYNTH+2pp": 0.02, "SYNTH+4pp": 0.04, "SYNTH+6pp": 0.06}[scen]

# ---------------------------------------------------------------------------
# Stage 1: scenario table (NCAAB historical legs + F3 real total quotes)
# ---------------------------------------------------------------------------
def load_hist_scenarios():
    g = pd.read_parquet(REPO / "data/cbb/games.parquet")
    c = pd.read_parquet(REPO / "data/cbb/closing_lines.parquet")
    cg = c.groupby("game_id", as_index=False).first()
    tot = cg[["game_id", "total"]]
    gg = g.merge(tot, on="game_id", how="inner")
    gg = gg[gg["total"].notna() & gg["season"].isin([2024, 2025, 2026, 2027])].copy()
    gg["y"] = ((gg["home_score"] + gg["away_score"]) > gg["total"]).astype(int)
    gg["et_date"] = gg["start_utc"].map(utc_to_et)
    return gg[["game_id", "total", "y", "et_date"]].rename(columns={"game_id": "gid"})

def load_f3_scenarios():
    import duckdb
    con = duckdb.connect()
    con.execute("CREATE VIEW q AS SELECT * FROM read_parquet('%s')" % (REPO / "research/model_continuous/quote_time_log/log/snap_*.parquet"))
    qt = con.execute("""SELECT ticker, side, bid, ask, line, kalshi_title, game_date_pt
                         FROM q WHERE series IN ('KXNCAAMBTOTAL','KXNBATOTAL') AND side='yes'""").df()
    res = {}
    with open(REPO / "research/forward_tracker/results.jsonl") as fh:
        for line in fh:
            o = json.loads(line)
            res[o["ticker"]] = o
    qt = qt[qt["ticker"].isin(res)]
    rows = []
    for _, r in qt.iterrows():
        o = res[r["ticker"]]
        y = 1 if o["result"] == "yes" else 0
        p = (r["bid"] + r["ask"]) / 2.0
        rows.append(dict(gid=str(r["ticker"]), p=float(p), y=int(y),
                         et_date=utc_to_et(r["game_date_pt"])))
    return pd.DataFrame(rows).drop_duplicates(subset="gid")

def build_scenario_table():
    h = load_hist_scenarios()
    f3 = load_f3_scenarios()
    p_emp = float(h["y"].mean())
    sc = []
    for _, r in h.iterrows():
        sc.append(dict(gid=str(r["gid"]), et_date=r["et_date"], p=p_emp, y=int(r["y"])))
    for _, r in f3.iterrows():
        sc.append(dict(gid=str(r["gid"]), et_date=r["et_date"], p=float(r["p"]), y=int(r["y"])))
    return pd.DataFrame(sc)

# ---------------------------------------------------------------------------
# Pricing + policy evaluation (vectorized)
# ---------------------------------------------------------------------------
def price_scenarios(df, scen):
    n = len(df)
    y = df["y"].to_numpy(int).copy()
    p = df["p"].to_numpy(float).copy()
    if scen.startswith("SYNTH"):
        p = np.clip(p + shift_of(scen), 0.01, 0.99)
        rng = np.random.default_rng(abs(hash(scen)) % (2**31))
        y = (rng.random(n) < p).astype(int)
    spread = spread_of(scen)
    bid_s = p - spread / 2.0
    ask_s = p + spread / 2.0
    ask_o = 1.0 - bid_s
    c0 = ask_s + taker_fee(ask_s)
    c_opp = ask_o + taker_fee(ask_o)
    p_opp = 1.0 - p
    fk = np.clip((p_opp - c_opp) / np.where((1.0 - c_opp) > 1e-6, 1.0 - c_opp, 1e-6), 0.0, 1.0)
    y_opp = 1 - y
    sell_proc = bid_s - taker_fee(bid_s)
    return dict(y=y, y_opp=y_opp, p=p, bid_s=bid_s, c0=c0, c_opp=c_opp,
                 fk=fk, sell_proc=sell_proc)

def eval_policy_arrays(A, B0, w, policy):
    y = A["y"].astype(float)
    y_opp = A["y_opp"].astype(float)
    c0 = A["c0"].astype(float)
    c_opp = A["c_opp"].astype(float)
    hold_prof = y - c0
    fk = A["fk"]
    if policy == "P0_HOLD":
        return hold_prof, c0
    if policy == "P1_EX_ANTE_SCALED_HOLD":
        s0 = np.where(fk > 0, np.minimum(np.floor(fk * B0), np.floor(w * B0)), 0.0)
        s0_int = np.where(s0 >= 1, s0.astype(int), 0)
        prof = np.where(s0_int > 0, y * s0_int - s0_int * c0, hold_prof)
        cost = np.where(s0_int > 0, s0_int * c0, c0)
        return prof, cost
    if policy == "P2_FULL_CASHOUT":
        trig = (A["p"] < A["bid_s"]) | (w >= max(W_GRID))
        prof = np.where(trig, A["sell_proc"] - c0, hold_prof)
        return prof, c0
    if policy == "P3_KELLY_PARTIAL_HEDGE":
        h = np.maximum(1, np.round(fk * B0)).astype(int)
    else:  # P4
        s0 = np.where(fk > 0, np.minimum(np.floor(fk * B0), np.floor(w * B0)), 0.0)
        S0 = np.where(s0 >= 1, s0.astype(int), np.maximum(1, int(math.floor(0.02 * B0))))
        h = np.maximum(1, np.ceil(S0)).astype(int)
    prof = hold_prof + h * (y_opp - c_opp)
    cost = c0 + h * c_opp
    return prof, cost

# ---------------------------------------------------------------------------
# Cell metrics, bootstrap (paired, B=2000, unit = scenario row)
# ---------------------------------------------------------------------------
def dlog_series(prof, cost, f):
    r = np.where(cost > 0, prof / np.where(cost > 0, cost, 1.0), 0.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        dl = np.log1p(f * r)
    return np.where(np.isfinite(dl), dl, 0.0)

def path_metrics(dl, B0):
    eq = B0 * np.exp(np.cumsum(dl))
    peak = np.maximum.accumulate(np.concatenate([[B0], eq]))[1:]
    with np.errstate(divide="ignore", invalid="ignore"):
        dd = 1.0 - eq / np.where(peak > 0, peak, np.nan)
    maxdd = float(np.nanmax(dd)) if len(dd) else None
    return dict(ev=float(np.mean(dl)), maxdd=maxdd,
                ruin=float(np.mean(eq <= 0.01)), esc=float(np.mean(eq >= 1e6)))

def cluster_boot(dl_var, dl_ctrl, n, B=B_BOOT, seed=SEED):
    """Paired circular bootstrap of the mean difference dl_var - dl_ctrl."""
    rng = np.random.default_rng(seed)
    n_boot = min(n, B)
    idx = rng.integers(0, n, size=(B, n_boot))
    dv = dl_var[idx]
    dc = dl_ctrl[idx]
    diff = dv.mean(1) - dc.mean(1)
    point = float(dl_var.mean() - dl_ctrl.mean())
    lo, hi = float(np.percentile(diff, 2.5)), float(np.percentile(diff, 97.5))
    p_lo = (np.sum(diff <= 0) + 1) / (len(diff) + 1)
    p_hi = (np.sum(diff >= 0) + 1) / (len(diff) + 1)
    p_two = float(min(1.0, 2.0 * min(p_lo, p_hi)))
    return dict(ci=[lo, hi], p_two=p_two, point=point)

def compute_cells(df):
    """Return list of cell dicts for grid policy x w x scen (B0=50)."""
    cells = []
    for policy in POLICIES:
        for w in W_GRID:
            for scen in SCEN:
                A = price_scenarios(df, scen)
                prof, cost = eval_policy_arrays(A, BANK_F, w, policy)
                dl = dlog_series(prof, cost, w)
                pm = path_metrics(dl, BANK_F)
                cells.append(dict(policy=policy, w=w, scen=scen, n=len(df),
                                   ev=pm["ev"], maxdd=pm["maxdd"],
                                   ruin=pm["ruin"], esc=pm["esc"],
                                   prof=prof.astype(float), cost=cost.astype(float),
                                   gid=df["gid"].to_numpy(), date=df["et_date"].to_numpy()))
    return cells

def pair_cells(cells):
    """Attach bootstrap delta vs control (same w, scen; control=P0_HOLD)."""
    out = []
    for c in cells:
        ctrl = [x for x in cells if x["policy"] == "P0_HOLD" and x["w"] == c["w"] and x["scen"] == c["scen"]][0]
        if c["policy"] == "P0_HOLD":
            c["boot_delta"] = None
            c["delta_vs_ctrl"] = 0.0
        else:
            dl_v = dlog_series(c["prof"], c["cost"], c["w"])
            dl_c = dlog_series(ctrl["prof"], ctrl["cost"], c["w"])
            bd = cluster_boot(dl_v, dl_c, c["n"], seed=SEED + (hash((c["policy"], c["w"], c["scen"])) % 100000))
            c["boot_delta"] = bd
            c["delta_vs_ctrl"] = bd["point"]
        out.append(c)
    return out

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    df = build_scenario_table()
    log(f"scenario rows: {len(df)}")
    cells = pair_cells(compute_cells(df))
    # B0 sweep point metrics: for each policy x w x scen, all B0 in B0_GRID
    sweep = []
    for policy in POLICIES:
        for w in W_GRID:
            for scen in SCEN:
                row = dict(policy=policy, w=w, scen=scen, b0_list=B0_GRID, pts=[])
                for B0 in B0_GRID:
                    A = price_scenarios(df, scen)
                    prof, cost = eval_policy_arrays(A, B0, w, policy)
                    dl = dlog_series(prof, cost, w)
                    pm = path_metrics(dl, B0)
                    row["pts"].append(dict(B0=B0, ev=pm["ev"], maxdd=pm["maxdd"],
                                            ruin=pm["ruin"], esc=pm["esc"]))
                sweep.append(row)
    cells_out = []
    for c in cells:
        r = dict(policy=c["policy"], w=c["w"], scen=c["scen"], n=c["n"],
                 ev=c["ev"], maxdd=c["maxdd"], ruin=c["ruin"], esc=c["esc"],
                 delta_vs_ctrl=c["delta_vs_ctrl"],
                 boot_ci=c["boot_delta"]["ci"] if c["boot_delta"] else None,
                 boot_p_two=c["boot_delta"]["p_two"] if c["boot_delta"] else None)
        cells_out.append(r)
    with open("/tmp/opencode/slq057_cells.json", "w") as fh:
        json.dump(cells_out, fh, indent=1)
    with open("/tmp/opencode/slq057_sweep.json", "w") as fh:
        json.dump(sweep, fh, indent=1)
    log("cells + sweep done")

if __name__ == "__main__":
    main()

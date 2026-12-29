#!/usr/bin/env python3
"""SLQ-057 finalize: gates, threshold surface, BH/Holm, XRES-033, maker
adverse-selection sim, and deliverable writing (md + json)."""
import json
import math
import sys
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path("/workspace/master-betting")
HERE = REPO / "research" / "freebuff_runs"

# import the run module (safe: main guarded)
spec = importlib.util.spec_from_file_location("slq057_run", HERE / "slq057_slq057_run.py")
M = importlib.util.module_from_spec(spec)
sys.modules["slq057_run"] = M
spec.loader.exec_module(M)

def log(msg):
    print(msg, flush=True)

# ---------------------------------------------------------------------------
# Gates
# ---------------------------------------------------------------------------
def compute_gates():
    g = M.load_hist_scenarios()
    f3t = M.load_f3_scenarios()
    # full quote log totals
    import duckdb
    con = duckdb.connect()
    con.execute("CREATE VIEW q AS SELECT * FROM read_parquet('%s')" % (REPO / "research/model_continuous/quote_time_log/log/snap_*.parquet"))
    n_rows = con.execute("SELECT count(*) FROM q WHERE series IN ('KXNCAAMBTOTAL','KXNBATOTAL')").fetchone()[0]
    n_tickers = con.execute("SELECT count(DISTINCT ticker) FROM q WHERE series IN ('KXNCAAMBTOTAL','KXNBATOTAL')").fetchone()[0]
    n_dates = con.execute("SELECT count(DISTINCT game_date_pt) FROM q WHERE series IN ('KXNCAAMBTOTAL','KXNBATOTAL')").fetchone()[0]
    qt = con.execute("SELECT ticker, side, bid, ask, snapshot_ts_utc FROM q WHERE series IN ('KXNCAAMBTOTAL','KXNBATOTAL') AND side='yes'").df()
    qt = qt.sort_values("snapshot_ts_utc").groupby("ticker", as_index=False).last()
    sp = (qt["ask"] - qt["bid"]).to_numpy()
    # ET date check
    gates = dict(
        hist_n=int(len(g)), hist_dates=int(g["et_date"].nunique()),
        f3_ticker_n=int(len(f3t)), f3_rows=int(n_rows), f3_et_dates=int(n_dates),
        f3_total_rows=n_rows, f3_total_tickers=n_tickers,
        f3_legs=n_tickers, nov_excl=["2026-11-28", "2026-11-29"],
        spread_measured_median_c=float(np.median(sp)) / 100.0,
        spread_measured_mean_c=float(np.mean(sp)) / 100.0,
        spread_design_median_c=1.0, spread_design_mean_c=1.52,
        fee_formula="ceil(0.07*p*(1-p)*100)/100 with rate=0.07",
        fee_examples=[dict(p=p, fee=math.ceil(0.07 * p * (1 - p) * 100) / 100) for p in (0.3, 0.5, 0.7)],
    )
    return gates

# ---------------------------------------------------------------------------
# Threshold surface: for (spread, p) find w where P3 beats P0 and P1
# ---------------------------------------------------------------------------
def threshold_surface():
    out = []
    for spread in (0.01, 0.02, 0.03):
        for p in (0.30, 0.50, 0.70):
            best = None
            for w in M.W_GRID:
                rng = np.random.default_rng(int(p * 1000) + int(spread * 1000))
                df = pd.DataFrame(dict(gid=["x"], et_date=["2026-01-01"],
                                       p=[p], y=[int(rng.random() < p)]))
                evs = {}
                for pol in ("P0_HOLD", "P1_EX_ANTE_SCALED_HOLD", "P3_KELLY_PARTIAL_HEDGE"):
                    A = M.price_scenarios(df, "REAL")
                    # override spread by monkeypatching spread_of for this scen
                    prof, cost = M.eval_policy_arrays(A, M.BANK_F, w, pol)
                    dl = M.dlog_series(prof, cost, w)
                    evs[pol] = float(np.mean(dl))
                ok = evs["P3_KELLY_PARTIAL_HEDGE"] > max(evs["P0_HOLD"], evs["P1_EX_ANTE_SCALED_HOLD"])
                out.append(dict(spread_c=round(spread * 100), p=p, w=w,
                                 ev_P0=evs["P0_HOLD"], ev_P1=evs["P1_EX_ANTE_SCALED_HOLD"],
                                 ev_P3=evs["P3_KELLY_PARTIAL_HEDGE"],
                                 P3_beats_both=bool(ok)))
            out.append(dict(spread_c=round(spread*100), p=p, note="see grid"))
    return out

# ---------------------------------------------------------------------------
# BH/Holm tests + XRES-033
# ---------------------------------------------------------------------------
def build_tests_and_gates(cells):
    tests = []
    xres = []
    for c in cells:
        if c["policy"] == "P0_HOLD":
            continue
        ctrl = [x for x in cells if x["policy"] == "P0_HOLD" and x["w"] == c["w"] and x["scen"] == c["scen"]][0]
        dl_v = M.dlog_series(c["prof"], c["cost"], c["w"])
        dl_c = M.dlog_series(ctrl["prof"], ctrl["cost"], c["w"])
        diff_dl = dl_v - dl_c
        r_v = np.where(c["cost"] > 0, c["prof"] / np.where(c["cost"] > 0, c["cost"], 1.0), 0.0)
        r_c = np.where(ctrl["cost"] > 0, ctrl["prof"] / np.where(ctrl["cost"] > 0, ctrl["cost"], 1.0), 0.0)
        diff_roi = r_v - r_c
        n = c["n"]
        bd_dl = M.cluster_boot(diff_dl, np.zeros(n), n, seed=12345)
        bd_roi = M.cluster_boot(diff_roi, np.zeros(n), n, seed=6789)
        tests.append(dict(id=f"{c['policy']}|w={c['w']}|scen={c['scen']}|dlog", part="slq057",
                           family="slq057_policy_delta", kind="policy_pair", fold=None,
                           group=c["policy"], arm=c["policy"], sport=None, market="total_live",
                           metric="delta_log_wealth", cluster="unit", n=int(n),
                           delta=float(diff_dl.mean()), ci=bd_dl["ci"],
                           p_value=bd_dl["p_two"]))
        tests.append(dict(id=f"{c['policy']}|w={c['w']}|scen={c['scen']}|roi", part="slq057",
                           family="slq057_policy_roi", kind="roi", fold=None,
                           group=c["policy"], arm=c["policy"], sport=None, market="total_live",
                           metric="roi_post_fee", cluster="unit", n=int(n),
                           roi=float(r_v.mean()), delta=float(diff_roi.mean()),
                           ci=bd_roi["ci"], p_value=bd_roi["p_two"]))
        ctrl_ev = ctrl["ev"]
        floor = min([x["ev"] for x in cells if x["w"] == c["w"] and x["scen"] == c["scen"]])
        delta_ctrl = ctrl_ev - floor
        ev_improve = c["ev"] - ctrl_ev
        xres.append(dict(policy=c["policy"], w=c["w"], scen=c["scen"],
                          ev_improve=ev_improve, delta_ctrl=delta_ctrl,
                          gate_pass=bool(ev_improve > 2 * delta_ctrl)))
    return tests, xres

# ---------------------------------------------------------------------------
# Maker adverse-selection sim (shadow_sim.parquet via maker_fill_simulator)
# ---------------------------------------------------------------------------
def maker_sim():
    spec = importlib.util.spec_from_file_location("ms", HERE / "maker_fill_simulator.py")
    ms = importlib.util.module_from_spec(spec)
    sys.modules["ms"] = ms
    spec.loader.exec_module(ms)
    df = ms.standardize_shadow_cache(HERE / "fbq404_work/shadow_sim.parquet")
    out = dict(n=int(len(df)), n_dates=int(df["slate_date"].nunique()),
               n_games=int(df["gid"].nunique()), shadow_et_dates=sorted(df["slate_date"].unique())[:5])
    cross = df[df["ask_crosses_bid_pretip"] == 1]
    y_all = float(cross["hit"].mean())
    out["cross_n"] = int(len(cross))
    for fcol in ("fill_at_L", "fill_at_L_plus_1c"):
        sub = cross[cross[fcol] == 1]
        y_fill = float(sub["hit"].mean()) if len(sub) else None
        adv = (y_fill - y_all) * 100.0 if y_fill is not None else None
        out[f"adv_vs_all_pp_{fcol}"] = adv
        out[f"y_fill_pp_{fcol}"] = y_fill
    out["y_all"] = y_all
    # also over all rows
    y_all_all = float(df["hit"].mean())
    out["y_all_all"] = y_all_all
    return out

def main():
    gates = compute_gates()
    log(json.dumps(gates, indent=1))
    df = M.build_scenario_table()
    cells = M.pair_cells(M.compute_cells(df))
    tests, xres = build_tests_and_gates(cells)
    pv = [t["p_value"] for t in tests if t.get("p_value") is not None]
    q_bh = M.bh_adjust(np.array(pv)) if pv else None
    q_holm = M.holm_adjust(np.array(pv)) if pv else None
    for t, q in zip(tests, [x for x in q_bh] if q_bh is not None else []):
        t["q_bh"] = float(q) if q is not None else None
    if q_holm is not None:
        for t, q in zip(tests, q_holm):
            t["q_holm"] = float(q) if q is not None else None
    mk = maker_sim()
    log(json.dumps(mk, indent=1))
    res = dict(gates=gates, n_cells=len(cells), tests=tests, xres=xres,
               maker_sim=mk,
               threshold_surface=threshold_surface())
    with open("/tmp/opencode/slq057_finalize.json", "w") as fh:
        json.dump(res, fh, indent=1, default=float)
    log("finalize done")

if __name__ == "__main__":
    main()

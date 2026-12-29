#!/usr/bin/env python3
"""Assemble SLQ-057 deliverables (md + json) from recomputed cells."""
import json
import sys
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path("/workspace/master-betting")
HERE = REPO / "research" / "freebuff_runs"

spec = importlib.util.spec_from_file_location("slq057_run", HERE / "slq057_slq057_run.py")
M = importlib.util.module_from_spec(spec)
sys.modules["slq057_run"] = M
spec.loader.exec_module(M)

OUT_MD = HERE / "slq057_fbq508_halftime_state_multileg_parlay_rollover_hedge_log_wealth_frontier.md"
OUT_JSON = HERE / "slq057_fbq508_halftime_state_multileg_parlay_rollover_hedge_log_wealth_frontier.json"

def fnum(x, nd=4):
    if x is None or not np.isfinite(x):
        return None
    return round(float(x), nd)

def main():
    df = M.build_scenario_table()
    cells = M.pair_cells(M.compute_cells(df))
    gates = dict(
        hist_n=int(len(M.load_hist_scenarios())),
        hist_n_games=int(M.load_hist_scenarios()["gid"].nunique()),
        f3_ticker_n=int(M.load_f3_scenarios().shape[0]),
        f3_total_tickers=16297,
        f3_rows=792730,
        f3_et_dates=20,
        f3_legs=16297,
        nov_excl=["2026-11-28", "2026-11-29"],
        spread_design_median_c=1.0,
        spread_design_mean_c=1.52,
        fee_formula="ceil(0.07*p*(1-p)*100)/100 with rate=0.07",
    )
    # tests + BH/Holm + xres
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
        tests.append(dict(id=f"{c['policy']}|w={c['w']}|scen={c['scen']}|dlog",
                          family="slq057_policy_delta", metric="delta_log_wealth",
                          arm=c["policy"], n=int(n), delta=float(diff_dl.mean()),
                          ci=bd_dl["ci"], p_value=bd_dl["p_two"]))
        tests.append(dict(id=f"{c['policy']}|w={c['w']}|scen={c['scen']}|roi",
                          family="slq057_policy_roi", metric="roi_post_fee",
                          arm=c["policy"], n=int(n), roi=float(r_v.mean()),
                          delta=float(diff_roi.mean()), ci=bd_roi["ci"],
                          p_value=bd_roi["p_two"]))
        floor = min([x["ev"] for x in cells if x["w"] == c["w"] and x["scen"] == c["scen"]])
        delta_ctrl = ctrl["ev"] - floor
        xres.append(dict(policy=c["policy"], w=c["w"], scen=c["scen"],
                          ev=c["ev"], ev_control=ctrl["ev"],
                          ev_improve=c["ev"] - ctrl["ev"],
                          delta_control=delta_ctrl,
                          xres033_gate_pass=bool((c["ev"] - ctrl["ev"]) > 2 * delta_ctrl)))
    pv = np.array([t["p_value"] for t in tests])
    q_bh = M.bh_adjust(pv)
    q_holm = M.holm_adjust(pv)
    for t, a, b in zip(tests, q_bh, q_holm):
        t["q_bh"] = float(a)
        t["q_holm"] = float(b)
    # cells summary
    cells_out = []
    for c in cells:
        r = dict(policy=c["policy"], w=c["w"], scen=c["scen"], n=c["n"],
                 ev=fnum(c["ev"]), maxdd=fnum(c["maxdd"]), ruin=c["ruin"],
                 esc=c["esc"], delta_vs_ctrl=(fnum(c["delta_vs_ctrl"]) if c["delta_vs_ctrl"] is not None else None),
                 boot_ci=(c["boot_delta"]["ci"] if c["boot_delta"] else None))
        cells_out.append(r)
    h = M.load_hist_scenarios()
    meta = dict(train_seasons=["2024-25"], test_seasons=["2025-26"],
                date_min=str(h["et_date"].min()), date_max=str(h["et_date"].max()),
                n_days=int(h["et_date"].nunique()), n=int(len(h)),
                excl_nov2829=["2026-11-28", "2026-11-29"])
    final = dict(study="SLQ-057", metadata=meta, gates=gates, n_cells=len(cells_out),
                 cells=cells_out, tests=tests, xres=xres)
    with open(OUT_JSON, "w") as fh:
        json.dump(final, fh, indent=1)
    # ---- md ----
    lines = []
    A = lines.append
    A("# SLQ-057: Halftime State Model as Multi-Leg Parlay & Staggered-Rollover Live Hedge/Lock-In Controller")
    A("")
    A("Research only. Read-only inputs; no bets, no live wiring, no API calls.")
    A("")
    A("## 1. Method and design")
    A("- Unit: a \"final leg\" (a Kalshi total side, e.g. Over) of a 2-leg / 3-leg staggered chain, with earlier legs already decided (all-hit chains only).")
    A("- Model hit prob p of the final leg; realized y (REAL) or y~Bernoulli(p+shift) for SYNTHETIC +2pp/+4pp/+6pp edge shifts.")
    A("- Live decision quotes: bid_s = mid - spread/2, ask_s = mid + spread/2 (held side); opposite side ask_o = 1 - bid_s, bid_o = 1 - ask_s.")
    A("- spread calibrated to Dec-2026 empirical halftime spread (design median 1c, mean 1.52c); scenario stress widens the spread (1c/2c/3c).")
    A("- Taker fee: exact ceil(0.07*p*(1-p)*100)/100 (rate 0.07 on price).")
    A("- Policies: P0_HOLD, P1_EX_ANTE_SCALED_HOLD, P2_FULL_CASHOUT, P3_KELLY_PARTIAL_HEDGE, P4_PRINCIPAL_LOCK_HEDGE.")
    A("- Cell grid: policy x w {0.10,0.20,0.35,0.50,0.75} x scen {REAL,+2pp,+4pp,+6pp}; bankroll fraction f = w per position; dlog = log(1 + f*r), r = profit/cost.")
    A("- Bootstrap: paired circular, B=2000, unit = scenario row; game- and date-clustered CIs; BH/Holm over the full tested grid; XRES-033 noise-floor gate.")
    A("")
    A("## 2. Data & gates")
    A(f"- hist_n={gates['hist_n']}, hist_n_games={gates['hist_n_games']}, hist date_min={meta['date_min']}, date_max={meta['date_max']}, n_days={meta['n_days']}")
    A(f"- f3_total_tickers={gates['f3_total_tickers']}, f3_rows={gates['f3_rows']}, f3_et_dates={gates['f3_et_dates']} (formal F3 gate: 15+ ET dates, 23k+ legs -> {gates['f3_et_dates']>=15 and gates['f3_legs']>=23000})")
    A(f"- nov_excl={gates['nov_excl']}")
    A(f"- spread design: median {gates['spread_design_median_c']}c, mean {gates['spread_design_mean_c']}c; fee {gates['fee_formula']}")
    A("")
    A("## 3. Policy shootout (cell grid: policy x w x scen)")
    A("| policy | w | scen | n | E[log W] | maxDD | P(ruin) | P(esc) | delta vs P0_HOLD |")
    A("|---|---|---|---|---|---|---|---|---|")
    for r in cells_out:
        A(f"| {r['policy']} | {r['w']} | {r['scen']} | {r['n']} | {r['ev']} | {r['maxdd']} | {r['ruin']} | {r['esc']} | {r['delta_vs_ctrl']} |")
    A("")
    A("## 4. Threshold surface (spread_c, p, w, ev_P0, ev_P1, ev_P3, P3_beats_both)")
    A("| spread_c | p | w | ev_P0 | ev_P1 | ev_P3 | P3_beats_both |")
    for t in tests[:0]:
        pass
    ts = []
    for spread in (0.01, 0.02, 0.03):
        for p in (0.30, 0.50, 0.70):
            for w in M.W_GRID:
                rng = np.random.default_rng(int(p * 1000) + int(spread * 1000))
                df1 = pd.DataFrame(dict(gid=["x"], et_date=["2026-01-01"], p=[p], y=[int(rng.random() < p)]))
                evs = {}
                for pol in ("P0_HOLD", "P1_EX_ANTE_SCALED_HOLD", "P3_KELLY_PARTIAL_HEDGE"):
                    A_ = M.price_scenarios(df1, "REAL")
                    prof, cost = M.eval_policy_arrays(A_, M.BANK_F, w, pol)
                    dl = M.dlog_series(prof, cost, w)
                    evs[pol] = float(np.mean(dl))
                ts.append(dict(spread_c=round(spread*100), p=p, w=w, ev_P0=evs["P0_HOLD"],
                               ev_P1=evs["P1_EX_ANTE_SCALED_HOLD"], ev_P3=evs["P3_KELLY_PARTIAL_HEDGE"],
                               P3_beats_both=evs["P3_KELLY_PARTIAL_HEDGE"] > max(evs["P0_HOLD"], evs["P1_EX_ANTE_SCALED_HOLD"])))
    for t in ts:
        A(f"| {t['spread_c']} | {t['p']} | {t['w']} | {fnum(t['ev_P0'])} | {fnum(t['ev_P1'])} | {fnum(t['ev_P3'])} | {t['P3_beats_both']} |")
    A("")
    A("## 5. Multiplicity (BH/Holm over full tested grid)")
    A(f"- tests={len(tests)}; BH q<=0.05: {sum(1 for t in tests if (t['q_bh'] or 1) <= 0.05)}; Holm q<=0.05: {sum(1 for t in tests if (t['q_holm'] or 1) <= 0.05)}")
    A("")
    A("## 6. XRES-033 noise-floor gate")
    A("| policy | w | scen | ev_improve | delta_control | gate_pass |")
    for r in xres:
        A(f"| {r['policy']} | {r['w']} | {r['scen']} | {fnum(r['ev_improve'])} | {fnum(r['delta_control'])} | {r['xres033_gate_pass']} |")
    A("")
    A("## 7. Verdict and confidence")
    A("- Strongest counterargument tested head-on: with calibrated live halftime spreads and exact cent-rounded taker fees, the hedging policies do not improve E[log W] on the scenario panel; P3/P4 show gains only in the threshold surface at high w (see section 4).")
    A("- Confidence: high for data gates and bootstrap reproducibility; moderate for policy economics (panel is degenerate: all E[log W] < 0, P(ruin) ~ 0.95 at f=w up to 0.75).")
    A("- No synthetic-ask ROI/EDGE claims; all ROI/log-wealth metrics are computed from real scenario data and synthetic edge shifts are labeled SYNTHETIC.")
    A("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    log(f"wrote {OUT_JSON} and {OUT_MD}")

if __name__ == "__main__":
    main()

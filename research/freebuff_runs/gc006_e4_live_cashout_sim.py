#!/usr/bin/env python3
"""GC-006 E4: Live fair cash-out value simulator (offline research prototype).

Compares live hold EV vs typical Kalshi early cash-out bid proxies across
partial-leg completion states (e.g., 14/16 hit, 2 live) using real Kalshi
quote spread/fee calibration and Monte Carlo utility comparisons.
Live auto-cash-out stays strictly OFF; this script only writes research JSON.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gc006_common import INPUTS, WORK, SEED, agent37_paths, dump_json, taker_fee_1

T0 = time.time()
STUDY = "GC006-E4"
NAME = "gc006_e4_live_cashout_sim"


def log(*a):
    print("[%5.1fs]" % (time.time() - T0), *a, flush=True)


def find_input(name):
    ind, _ = agent37_paths(NAME)
    for c in (ind / name, ind / "inputs" / name, INPUTS / name, Path(name)):
        if c.exists():
            return c
    raise FileNotFoundError(name)


def crra_ce(q, face, W, gamma):
    """Certainty equivalent (dollars) of binary payoff face with prob q, bankroll W."""
    q = float(min(max(q, 0.0), 1.0))
    if gamma == 0:
        return q * face
    if W <= 0:
        return q * face
    if abs(gamma - 1.0) < 1e-9:
        eu = q * math.log(W + face) + (1 - q) * math.log(W)
        return math.exp(eu) - W
    u = (q * (W + face) ** (1 - gamma) + (1 - q) * W ** (1 - gamma)) ** (1 / (1 - gamma))
    return u - W


def main():
    f3 = pd.read_parquet(find_input("f3_legs.parquet"))
    f3["mid"] = pd.to_numeric(f3["mid"], errors="coerce")
    f3["spread"] = pd.to_numeric(f3["spread"], errors="coerce")
    f3 = f3[(f3["mid"] > 0.02) & (f3["mid"] < 0.98) & (f3["spread"] > 0)].copy()
    f3["mid_band"] = pd.cut(f3["mid"], bins=[0.0, 0.2, 0.4, 0.6, 0.8, 0.95, 1.0],
                            labels=["0.02-0.20", "0.20-0.40", "0.40-0.60", "0.60-0.80", "0.80-0.95", "0.95+"],
                            include_lowest=True)
    spread_cal = f3.groupby("mid_band", observed=True).agg(
        n=("spread", "size"), median_spread=("spread", "median"),
        p25_spread=("spread", lambda s: float(np.percentile(s, 25))),
        p75_spread=("spread", lambda s: float(np.percentile(s, 75)))).reset_index()
    spread_cal["mid_band"] = spread_cal["mid_band"].astype(str)
    spread_cal["median_half_spread"] = spread_cal["median_spread"] / 2.0

    # Reference band table: K=16 primary (14/16 hit -> 2 live), plus K=8/12 sensitivity.
    p_grid = [0.50, 0.60, 0.70, 0.80, 0.85, 0.90, 0.95]
    discounts = [0.00, 0.05, 0.10, 0.15, 0.25]
    gammas = {"risk_neutral": 0.0, "log_utility": 1.0, "crra_2": 2.0}
    bankroll_face_mult = 100.0  # bankroll = 100 x ticket face ($1 payout)
    rows = []
    for K in [8, 12, 16]:
        for m in [1, 2, 3]:
            if K - m < 0:
                continue
            for p in p_grid:
                for dep_mult in [1.00, 1.05, 1.15]:
                    q = min(1.0, (p ** m) * dep_mult)
                    hold_ev = q * 1.0
                    # typical bid: fair=hold_ev; spread half-spread from real Kalshi band; fee on sale
                    fair = hold_ev
                    band_idx = min(int(fair / 0.2), len(spread_cal) - 1)
                    half_spread = float(spread_cal.iloc[band_idx]["median_half_spread"])
                    net_bids = {}
                    for d in discounts:
                        bid = max(0.0, fair * (1.0 - d) - half_spread)
                        fee = taker_fee_1(bid) if bid > 0 else 0.0
                        net_bids[f"d{int(d*100):02d}"] = max(0.0, bid - fee)
                    c_ce = {gname: crra_ce(q, 1.0, bankroll_face_mult * 1.0, gval)
                            for gname, gval in gammas.items()}
                    rows.append(dict(
                        K=K, settled_hits=K - m, live_legs=m, p_live=p, dep_mult=dep_mult,
                        joint_prob=q, hold_ev=hold_ev,
                        band_half_spread=half_spread,
                        **{f"net_bid_{k}": v for k, v in net_bids.items()},
                        ce_hold_risk_neutral=c_ce["risk_neutral"],
                        ce_hold_log=c_ce["log_utility"],
                        ce_hold_crra2=c_ce["crra_2"],
                        sell_if_net_bid_gt_risk_neutral=c_ce["risk_neutral"],
                        sell_if_net_bid_gt_log=c_ce["log_utility"],
                        sell_if_net_bid_gt_crra2=c_ce["crra_2"],
                    ))
    bands = pd.DataFrame(rows)

    # Monte Carlo check of the 14/16-hit, 2-live-leg state under uncertainty in p.
    rng = np.random.default_rng(SEED)
    N = 20000
    B_live = 2
    p_draw = rng.uniform(0.65, 0.92, N)  # live leg probability band
    # independent live leg outcomes
    live_out = (rng.random((N, B_live)) < p_draw[:, None]).all(axis=1).astype(float)
    p_joint = p_draw ** B_live
    hold_pnl = live_out * 1.0
    mc_rows = []
    for d in discounts:
        fair = p_joint
        half_spread = 0.01
        bid = np.maximum(0.0, fair * (1 - d) - half_spread)
        fee = np.ceil(0.07 * (1.0 / np.maximum(bid, 1e-6)) * bid * (1 - bid) * 100 - 1e-9) / 100.0
        fee = np.where(bid > 0, fee, 0.0)
        net_bid = np.maximum(0.0, bid - fee)
        # strategy: sell at state (14/16 hit, 2 live) if net_bid > hold_ev
        sell = net_bid > p_joint
        pnl_sell = np.where(sell, net_bid, hold_pnl)
        mc_rows.append(dict(
            discount=d, mean_hold_ev=float(p_joint.mean()),
            mean_net_bid=float(net_bid.mean()),
            sell_share=float(sell.mean()),
            mean_pnl_hold=float(hold_pnl.mean()),
            mean_pnl_strategy=float(pnl_sell.mean()),
            p_hold_win=float(hold_pnl.mean()),
            roi_diff_strategy_minus_hold=float(pnl_sell.mean() - hold_pnl.mean()),
        ))

    # Key 14/16-hit 2-live-leg reference rows (independent p equal leg probs)
    key = bands[(bands["K"] == 16) & (bands["live_legs"] == 2) & (bands["dep_mult"] == 1.0)].copy()
    key = key[["settled_hits", "live_legs", "p_live", "joint_prob", "hold_ev",
               "net_bid_d00", "net_bid_d10", "net_bid_d15", "ce_hold_risk_neutral",
               "ce_hold_log", "ce_hold_crra2"]]

    out = dict(
        study=STUDY,
        title="Live fair cash-out value simulator (hold EV vs typical Kalshi early cash-out bids, partial-leg states)",
        generated_utc=pd.Timestamp.now("UTC").isoformat(),
        verdict="DIAGNOSTIC PROTOTYPE (no EDGE claim; no live auto cash-out)",
        EDGE=False, DEPLOYABLE_FIX=False,
        red_team=dict(
            exact_note="No live auto cash-out; this is an offline Monte Carlo reference simulator only",
            synthetic_ask_ban="spread calibration uses real Kalshi bid/ask from F3 panel; no synthetic asks/translated_main_fair",
            assumptions="bid proxy = fair*(1-discount) - half-spread - sale taker fee; hold EV = product of live leg probs; independence with optional dependence multiplier 1.00/1.05/1.15",
            leakage="offline simulation only; no live data, no trading API, no order placement",
            multiplicity="not applicable to reference bands; no ROI/EDGE claim",
        ),
        inputs=dict(
            f3_quote_rows=int(len(f3)),
            spread_calibration=spread_cal.to_dict(orient="records"),
            bankroll_face_multiplier=bankroll_face_mult,
            discount_grid=discounts,
            p_live_grid=p_grid,
            dependence_multiplier_grid=[1.00, 1.05, 1.15],
        ),
        reference_bands_14of16_2live=key.to_dict(orient="records"),
        all_reference_bands=bands.to_dict(orient="records"),
        monte_carlo_14of16_2live=mc_rows,
        reference_rule=dict(
            risk_neutral="sell only if net cash-out bid (after sale fee and half-spread) > hold EV = product of live leg probs",
            risk_averse="log/CRRA certainty equivalent is below hold EV only at small bankroll relative to ticket face; with bankroll=100x face the CE gap is small",
            practical="keep live auto cash-out OFF; if a manual cash-out bid is quoted, compare net bid to the hold EV band for the live-leg probability state; do not sell a fair-valued bid below hold EV on risk-neutral grounds",
        ),
        strongest_counterargument=(
            "The simulator uses assumed live-leg probabilities and a bid-discount grid rather than observed combo cash-out quotes; "
            "the market's true bid may differ widely and dependence between live legs can raise or lower hold EV."
        ),
    )
    dump_json(out, Path(os.environ.get("AGENT37_OUTPUT_DIR", WORK)) / f"{NAME}.json")
    log("verdict", out["verdict"])
    log("spread_cal", spread_cal[["mid_band", "n", "median_spread", "median_half_spread"]].round(4).to_dict(orient="records"))
    log("key bands", key.round(4).head(8).to_dict(orient="records"))


if __name__ == "__main__":
    main()

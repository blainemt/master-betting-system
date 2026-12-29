#!/usr/bin/env python3
"""Independent verification for round 534."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from engine import shadow_fixes as sf  # noqa: E402

SEED = 20261234
CHECKS = []


def chk(name, cond, detail=""):
    CHECKS.append({"name": name, "pass": bool(cond), "detail": str(detail)})
    print(("PASS " if cond else "FAIL ") + name + ((" | " + str(detail)) if detail else ""))


def boot_ci(num, den, clusters, n_draws=2000, seed=SEED):
    cl = {}
    for i, c in enumerate(clusters):
        cl.setdefault(str(c), []).append(i)
    keys = list(cl.keys())
    k = len(keys)
    c_num = np.array([float(np.sum(num[cl[g]])) for g in keys])
    c_den = np.array([float(np.sum(den[cl[g]])) for g in keys])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(n_draws, k))
    bn = c_num[idx].sum(axis=1)
    bd = c_den[idx].sum(axis=1)
    draws = bn[bd > 1e-12] / bd[bd > 1e-12]
    lo, hi = np.quantile(draws, [0.025, 0.975])
    return [round(float(lo), 6), round(float(hi), 6)], draws


def main():
    res = json.load(open(OUT / "result.json"))
    ev = pd.read_csv(OUT / "events_testA.csv")
    b = pd.read_csv(OUT / "legs_testB.csv")

    # raw results reload
    results = {}
    for line in open(ROOT / "research/forward_tracker/results.jsonl"):
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get("status") == "finalized" and d.get("result") in ("yes", "no"):
            results[d["ticker"]] = d["result"]
    chk("results_all_yes_no", all(v in ("yes", "no") for v in results.values()),
        len(results))

    # --- Test A recompute ---
    chk("testA_event_rows", len(ev) == 537, len(ev))
    chk("testA_unique_tickers", ev["ticker"].nunique() == len(ev), ev["ticker"].nunique())
    chk("testA_games", ev["game_cluster"].nunique() == 102, ev["game_cluster"].nunique())
    chk("testA_dates5", ev["game_date_pt"].astype(str).nunique() == 5,
        sorted(ev["game_date_pt"].astype(str).unique().tolist()))
    chk("testA_move_ge_003", (ev["move"].abs() >= 0.03 - 1e-12).all(),
        float(ev["move"].abs().min()))
    chk("testA_mtt_bounds", ev["minutes_to_tip"].between(5, 1440).all(),
        (float(ev["minutes_to_tip"].min()), float(ev["minutes_to_tip"].max())))
    chk("testA_ask_bounds", ev["follow_ask"].between(0.02, 0.98).all()
        and ev["fade_ask"].between(0.02, 0.98).all())
    chk("testA_no_ask_complement",
        np.allclose(ev["no_ask"], 1.0 - ev["yes_bid"], atol=1e-9))
    chk("testA_y_matches_result",
        all(abs(float(ry) - (1.0 if rr == "yes" else 0.0)) < 1e-12
            for ry, rr in zip(ev["y_yes"], ev["result"])))
    chk("testA_follow_fade_complement", np.allclose(ev["y_follow"], 1.0 - ev["y_fade"]))

    for name, col_y, col_a, frame in [
        ("sweep_fade_all", "y_fade", "fade_ask", ev),
        ("sweep_follow_all", "y_follow", "follow_ask", ev),
        ("sweep_fade_band35_70", "y_fade", "fade_ask", ev[ev["fade_ask"].between(0.35, 0.70)]),
    ]:
        st = res["testA"]["looks"][name]
        y = frame[col_y].to_numpy(float)
        a = frame[col_a].to_numpy(float)
        fee = sf.kalshi_taker_fee_ceil(a)
        pnl = y - a - fee
        cost = a + fee
        roi = float(np.sum(pnl) / np.sum(cost))
        ci, draws = boot_ci(pnl, cost, frame["game_cluster"].tolist())
        sd = float(np.std(draws, ddof=1))
        p = float(math.erfc(abs(roi) / sd / math.sqrt(2.0))) if sd > 0 else 0.0
        chk(f"{name}_n", st["n"] == len(frame), (st["n"], len(frame)))
        chk(f"{name}_roi", abs(st["roi_ceil"] - round(roi, 6)) < 1e-6, (st["roi_ceil"], round(roi, 6)))
        chk(f"{name}_ci", st["roi_ceil_game_ci"] == ci, (st["roi_ceil_game_ci"], ci))
        chk(f"{name}_p", abs(st["p_raw"] - p) < 1e-9, (st["p_raw"], p))
        chk(f"{name}_fee_formula",
            np.allclose(fee, np.ceil(7.0 * a * (1 - a) - 1e-12) / 100.0))

    # Holm across the 3 looks recompute
    ps = [res["testA"]["looks"][k]["p_raw"] for k in
          ["sweep_fade_all", "sweep_follow_all", "sweep_fade_band35_70"]]
    order = np.argsort(ps)
    holm = [1.0] * 3
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (3 - rank) * ps[i]))
        holm[i] = run
    vals = [res["testA"]["looks"][k]["holm_p"] for k in
            ["sweep_fade_all", "sweep_follow_all", "sweep_fade_band35_70"]]
    chk("testA_holm_values", all(abs(a - b) < 1e-9 for a, b in zip(holm, vals)), (holm, vals))

    # --- Test B recompute ---
    chk("testB_n38", len(b) == 38, len(b))
    chk("testB_games17", b["game_cluster"].nunique() == 17, b["game_cluster"].nunique())
    chk("testB_dates4", b["game_date_pt"].astype(str).nunique() == 4,
        sorted(b["game_date_pt"].astype(str).unique().tolist()))
    chk("testB_filters", (b["sport"] == "NBA").all() and (b["proj_minutes"] <= 18).all()
        and (b["yes_ask"] >= 0.75).all() and (b["minutes_to_tip"].between(5, 240)).all())
    chk("testB_no_ask_complement", np.allclose(b["no_ask"], 1.0 - b["yes_bid"], atol=1e-9))
    y = b["y_no"].to_numpy(float)
    a = b["no_ask"].to_numpy(float)
    fee = sf.kalshi_taker_fee_ceil(a)
    pnl = y - a - fee
    cost = a + fee
    roi = float(np.sum(pnl) / np.sum(cost))
    ci, draws = boot_ci(pnl, cost, b["game_cluster"].tolist())
    sd = float(np.std(draws, ddof=1))
    p = float(math.erfc(abs(roi) / sd / math.sqrt(2.0))) if sd > 0 else 0.0
    st = res["testB"]["registered_look"]["mr80_pm_le18_yesask_ge75_buy_no"]
    chk("testB_roi", abs(st["roi_ceil"] - round(roi, 6)) < 1e-6, (st["roi_ceil"], round(roi, 6)))
    chk("testB_ci", st["roi_ceil_game_ci"] == ci, (st["roi_ceil_game_ci"], ci))
    chk("testB_p", abs(st["p_raw"] - p) < 1e-9, (st["p_raw"], p))

    # --- exposed counts ---
    ec = res["exposed_counts"]
    a_tickers = set(ev["ticker"])
    b_tickers = set(b["ticker"])
    sides = {(t, s) for t in a_tickers for s in ("yes", "no")} | {(t, "no") for t in b_tickers}
    chk("exposed_unique_tickers", ec["unique_tickers_union"] == len(a_tickers | b_tickers),
        ec["unique_tickers_union"])
    chk("exposed_unique_sides", ec["unique_ticker_sides_scored_union"] == len(sides),
        (ec["unique_ticker_sides_scored_union"], len(sides)))
    chk("exposed_overlap", ec["overlap_tickers"] == len(a_tickers & b_tickers),
        ec["overlap_tickers"])
    chk("no_promotions", ec["promotions"] == 0 and ec["held_out_oos_nov29"] == 0
        and ec["newly_scored_prospective_real_kalshi_comparisons"] == 0)

    # --- ledger check ---
    les = []
    for line in open(ROOT / "research/model_continuous/LOOK_LEDGER.jsonl"):
        d = json.loads(line)
        if d.get("round") == "534":
            les.append(d)
    chk("ledger_rows_4", len(les) == 4, len(les))
    led = {(x["sample_id"], x["variant"]): x for x in les}
    for name in ["sweep_fade_all", "sweep_follow_all", "sweep_fade_band35_70"]:
        row = led.get(("sweep_follow_fade_post_dec18_2026", name))
        stl = res["testA"]["looks"][name]
        chk(f"ledger_{name}", row is not None and abs(row["effect"] - stl["roi_ceil"]) < 1e-9
            and row["ci"] == stl["roi_ceil_game_ci"] and row["n"] == stl["n"])
    rowb = led.get(("mr80_lowminutes_no_side_dec19_25_2026", "mr80_pm_le18_yesask_ge75_buy_no"))
    chk("ledger_testB", rowb is not None and abs(rowb["effect"] - st["roi_ceil"]) < 1e-9
        and rowb["ci"] == st["roi_ceil_game_ci"] and rowb["n"] == st["n"])

    # --- no-lookahead snapshot time check on event + testB tickers from raw quote log ---
    # reload only event/TestB snapshots, verify snapshot before tip via minutes_to_tip >= 5 already checked;
    # also verify no event ticker appears twice and event move matches raw consecutive mid difference.
    parts = []
    logdir = ROOT / "research/model_continuous/quote_time_log/log"
    need = set(ev["ticker"]) | set(b["ticker"])
    for f in sorted(logdir.glob("snap_*.parquet")):
        if f.name < "snap_20261219":
            continue
        df = pd.read_parquet(f, columns=["snapshot_id", "snapshot_ts_utc", "ticker", "side",
                                         "yes_bid", "yes_ask", "ask_valid", "pregame",
                                         "minutes_to_tip", "game_date_pt"])
        df = df[df["ticker"].isin(need)]
        if len(df):
            parts.append(df)
    raw = pd.concat(parts, ignore_index=True)
    raw["yes_bid"] = pd.to_numeric(raw["yes_bid"], errors="coerce")
    raw["yes_ask"] = pd.to_numeric(raw["yes_ask"], errors="coerce")
    raw["minutes_to_tip"] = pd.to_numeric(raw["minutes_to_tip"], errors="coerce")
    raw["snapshot_ts_utc"] = pd.to_datetime(raw["snapshot_ts_utc"], utc=True)
    raw = raw[(raw["side"] == "yes") & (raw["ask_valid"] == True) & (raw["pregame"] == True)]  # noqa: E712
    raw["spread"] = raw["yes_ask"] - raw["yes_bid"]
    raw["mid_yes"] = (raw["yes_bid"] + raw["yes_ask"]) / 2.0
    ok = 0
    missing = 0
    for _, r in ev.iterrows():
        rr = raw[(raw["ticker"] == r["ticker"]) & (raw["snapshot_id"] == r["snapshot_id"])]
        if len(rr) != 1:
            missing += 1
            continue
        if abs(float(rr["mid_yes"].iloc[0]) - float(r["mid_yes"])) < 1e-9:
            ok += 1
    chk("testA_event_quotes_match_raw", missing == 0 and ok == len(ev), (ok, len(ev), missing))

    okb = 0
    for _, r in b.iterrows():
        rr = raw[(raw["ticker"] == r["ticker"]) & (raw["snapshot_id"] == r["snapshot_id"])]
        if len(rr) == 1 and abs(float(rr["yes_ask"].iloc[0]) - float(r["yes_ask"])) < 1e-9:
            okb += 1
    chk("testB_quotes_match_raw", okb == len(b), (okb, len(b)))

    # Test B near-tip closest to 30 rule: verify selected row is minimal |mtt-30|
    # (check on raw for each ticker: selected mtt distance <= min distance among valid rows)
    bad = 0
    for _, r in b.iterrows():
        sub = raw[raw["ticker"] == r["ticker"]].copy()
        sub = sub[(sub["yes_bid"] > 0) & (sub["yes_ask"] > sub["yes_bid"]) & (sub["yes_ask"] < 1)
                  & (sub["spread"] <= 0.05) & sub["minutes_to_tip"].between(5, 240)]
        d_sel = abs(float(r["minutes_to_tip"]) - 30.0)
        d_min = float((sub["minutes_to_tip"] - 30.0).abs().min())
        if abs(d_sel - d_min) > 1e-9:
            bad += 1
    chk("testB_nearest30_rule", bad == 0, bad)

    npass = sum(1 for c in CHECKS if c["pass"])
    summary = {"n_checks": len(CHECKS), "n_pass": npass, "all_pass": npass == len(CHECKS),
               "checks": CHECKS}
    json.dump(summary, open(OUT / "verification.json", "w"), indent=2)
    print(f"VERIFY {npass}/{len(CHECKS)} PASS")
    if npass != len(CHECKS):
        raise SystemExit(1)


if __name__ == "__main__":
    main()

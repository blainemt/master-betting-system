#!/usr/bin/env python3
"""Round 545 verification: recompute cohort, fees, looks, CIs, ledger and margins."""
from __future__ import annotations

import collections
import glob
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from engine.shadow_fixes import kalshi_taker_fee_ceil

SAMPLE_ID = "nba_ml_vs_1p5_onepoint_band_qtl_dec3_25_exposed_2026"
ROUND_ID = "545"
SEED = 2026545
N_BOOT = 2000

checks = []


def chk(name, cond, detail=""):
    checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})
    if not cond:
        print("FAIL", name, detail)


def cluster_boot_mean(values, clusters, n_draws=N_BOOT, seed=SEED):
    values = np.asarray(values, dtype=float)
    n = len(values)
    cl_map = collections.defaultdict(list)
    for i, c in enumerate(clusters):
        cl_map[str(c)].append(i)
    keys = list(cl_map.keys())
    k = len(keys)
    c_sum = np.array([float(np.sum(values[cl_map[g]])) for g in keys], dtype=float)
    c_n = np.array([float(len(cl_map[g])) for g in keys], dtype=float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(n_draws, k))
    boot = c_sum[idx].sum(axis=1) / c_n[idx].sum(axis=1)
    lo, hi = np.quantile(boot, [0.025, 0.975])
    effect = float(np.mean(values))
    sd = float(np.std(boot, ddof=1))
    p = 0.0 if (sd == 0.0 and effect != 0.0) else (1.0 if sd == 0.0 else float(math.erfc(abs(effect) / sd / math.sqrt(2.0))))
    return effect, [float(lo), float(hi)], p, sd, int(n), int(k)


def holm(pvals, alpha=0.05):
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [1.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvals[i]))
        adj[i] = running
    return adj


def main():
    res = json.load(open(ROUND / "result.json"))
    df = pd.read_csv(ROUND / "legs_onepoint.csv")
    ledger = [json.loads(l) for l in open(ROOT / "research/model_continuous/LOOK_LEDGER.jsonl") if l.strip()]
    my_ledger = [r for r in ledger if r["sample_id"] == SAMPLE_ID]

    # ---- cohort ----
    chk("cohort_team_sides_218", len(df) == 218, len(df))
    chk("cohort_games_109", df["game_id"].nunique() == 109, df["game_id"].nunique())
    chk("cohort_dates_17", df["game_date_pt"].nunique() == 17, df["game_date_pt"].nunique())
    chk("cohort_two_teams_per_game", (df.groupby("game_id").size() == 2).all())
    chk("cohort_436_tickers", df["ticker_ml"].nunique() + df["ticker_sp"].nunique() == 436,
        (df["ticker_ml"].nunique(), df["ticker_sp"].nunique()))
    chk("cohort_no_dup_team_game", not df.duplicated(["game_id", "team_abbr"]).any())
    chk("cohort_date_max_dec25", str(df["game_date_pt"].max()) == "2026-12-25", df["game_date_pt"].max())
    chk("cohort_result_counts", res["counts"] == {
        "exposed_team_sides": 218, "exposed_games": 109, "exposed_dates": 17,
        "prospective_n": 0, "held_out_oos": 0, "clock_snapshots": 0, "promotions": 0})

    # ---- arithmetic on legs ----
    chk("q_win1_identity", np.allclose(df["q_win1"], df["mid_ml"] - df["mid_sp"], atol=1e-12))
    chk("y_win1_identity", ((df["margin"] == 1).astype(float) == df["y_win1"]).all())
    chk("y_lose1_identity", ((df["margin"] == -1).astype(float) == df["y_lose1"]).all())
    chk("edge_implied_identity", np.allclose(df["edge_realized_minus_implied"], df["y_win1"] - df["q_win1"], atol=1e-12))
    chk("cost_quoted_identity", np.allclose(df["cost_quoted"], df["ask_ml"] - df["yes_bid_sp"], atol=1e-12))
    chk("fee_ml_identity", np.allclose(df["fee_ml"], kalshi_taker_fee_ceil(df["ask_ml"].to_numpy()), atol=1e-12))
    chk("fee_no_identity", np.allclose(df["fee_no"], kalshi_taker_fee_ceil(df["no_ask_sp"].to_numpy()), atol=1e-12))
    chk("no_ask_identity", df["no_ask_diff"].max() < 1e-12, df["no_ask_diff"].max())
    chk("total_cost_identity", np.allclose(df["total_cost"], df["ask_ml"] + df["no_ask_sp"] + df["fee_ml"] + df["fee_no"], atol=1e-12))
    chk("cost_fee_identity", np.allclose(df["cost_fee"], df["total_cost"] - 1.0, atol=1e-12))
    chk("edge_exec_identity", np.allclose(df["edge_exec_fee"], df["y_win1"] - df["cost_fee"], atol=1e-12))
    chk("fees_nonnegative", (df[["fee_ml", "fee_no"]] >= 0).all().all())
    chk("quotes_bid_le_ask", ((df["bid_ml"] <= df["ask_ml"]) & (df["bid_sp"] <= df["ask_sp"])).all())
    chk("band_35_65_n_115_games_58", (int(df["mid_ml"].between(0.35, 0.65).sum()) == 115)
        and (df.loc[df["mid_ml"].between(0.35, 0.65), "game_id"].nunique() == 58))
    chk("band_45_55_n_49_games_25", (int(df["mid_ml"].between(0.45, 0.55).sum()) == 49)
        and (df.loc[df["mid_ml"].between(0.45, 0.55), "game_id"].nunique() == 25))
    chk("q_win1_negative_count_1", int((df["q_win1"] < 0).sum()) == 1,
        df.loc[df["q_win1"] < 0, ["game_id", "team_abbr", "q_win1"]].to_dict("records"))
    chk("q_win1_negative_is_mil", set(df.loc[df["q_win1"] < 0, "team_abbr"]) == {"MIL"})
    chk("y_win1_total_6", int(df["y_win1"].sum()) == 6)
    chk("y_lose1_total_6", int(df["y_lose1"].sum()) == 6)
    chk("one_point_games_6", int(df.groupby("game_id")["margin"].first().abs().eq(1).sum()) == 6)
    chk("no_game_both_win1_and_lose1", int((df.groupby("game_id")["y_win1"].sum() > 1).sum()) == 0)

    # cross-check all margins against updates files directly
    settled = {}
    for f in sorted(glob.glob(str(ROOT / "data/raw/nba_v2/updates/2026-12-26/*.json"))):
        d = json.load(open(f))
        for e in d.get("events", []):
            comp = (e.get("competitions") or [{}])[0]
            st = comp.get("status", {})
            if not st.get("type", {}).get("completed"):
                continue
            cs = {c.get("homeAway"): c for c in comp.get("competitors", [])}
            settled[str(e.get("id"))] = (cs["home"]["team"]["abbreviation"], int(cs["home"]["score"]),
                                         cs["away"]["team"]["abbreviation"], int(cs["away"]["score"]))
    kmap = {"GSW": "GS", "NYK": "NY", "NOP": "NO", "SAS": "SA", "WAS": "WSH", "UTA": "UTAH"}
    bad = 0
    for _, r in df.iterrows():
        h, hs, a, as_ = settled[str(r["game_id"])]
        t = kmap.get(r["team_abbr"], r["team_abbr"])
        m = hs - as_ if t == h else as_ - hs
        if m != r["margin"]:
            bad += 1
    chk("all_margins_match_settlement", bad == 0, bad)

    # ---- registered looks recomputation ----
    masks = {
        "onepoint_35_65_realized_minus_implied": (df["mid_ml"].between(0.35, 0.65).to_numpy(), "edge_realized_minus_implied"),
        "onepoint_45_55_realized_minus_implied": (df["mid_ml"].between(0.45, 0.55).to_numpy(), "edge_realized_minus_implied"),
        "onepoint_35_65_execution_profit_fee": (df["mid_ml"].between(0.35, 0.65).to_numpy(), "edge_exec_fee"),
    }
    looks_res = {r["variant"]: r for r in res["registered_looks"]}
    pvals = []
    for v, (mask, metric) in masks.items():
        sub = df[mask]
        eff, ci, p, sd, n, k = cluster_boot_mean(sub[metric].to_numpy(), sub["game_id"].to_numpy())
        pvals.append(p)
        lr = looks_res[v]
        chk(f"look_effect_{v}", abs(lr["effect"] - eff) < 1e-12, (lr["effect"], eff))
        chk(f"look_ci_{v}", all(abs(a - b) < 1e-9 for a, b in zip(lr["ci"], ci)), (lr["ci"], ci))
        chk(f"look_n_games_{v}", lr["n"] == n and lr["games"] == k, (lr["n"], lr["games"], n, k))
        chk(f"look_rawp_{v}", abs(lr["raw_p"] - p) < 1e-12, (lr["raw_p"], p))
        chk(f"look_metric_{v}", lr["metric"] == metric)
    adj = holm(pvals)
    for v, a in zip(masks.keys(), adj):
        chk(f"look_holm_{v}", abs(looks_res[v]["holm_p"] - a) < 1e-12, (looks_res[v]["holm_p"], a))

    # ---- ledger ----
    chk("ledger_3_looks", len(my_ledger) == 3, len(my_ledger))
    chk("ledger_variants_match", set(r["variant"] for r in my_ledger) == set(masks.keys()))
    for r in my_ledger:
        lr = looks_res[r["variant"]]
        chk(f"ledger_effect_{r['variant']}", abs(r["effect"] - lr["effect"]) < 1e-12)
        chk(f"ledger_ci_{r['variant']}", all(abs(a - b) < 1e-9 for a, b in zip(r["ci"], lr["ci"])))
        chk(f"ledger_n_{r['variant']}", r["n"] == lr["n"])
        chk(f"ledger_round_{r['variant']}", r["round"] == ROUND_ID)
    chk("ledger_no_other_sample_looks", len([r for r in ledger if "onepoint_band" in r["sample_id"]]) == 3)

    # ---- descriptive consistency ----
    d = res["descriptive"]
    chk("desc_all_counts", d["band_breakdown"]["all"]["team_sides"] == 218
        and d["band_breakdown"]["all"]["realized_win1_count"] == 6
        and d["band_breakdown"]["all"]["realized_lose1_count"] == 6)
    chk("desc_band_35_65_counts", d["band_breakdown"]["ml_35_45"]["team_sides"] == 33
        and d["band_breakdown"]["ml_45_55"]["team_sides"] == 49
        and d["band_breakdown"]["ml_55_65"]["team_sides"] == 34)
    chk("desc_exact_cis_contain_implied", all(d["band_breakdown"][k]["implied_mean_inside_exact_ci"] for k in
        ["all", "ml_35_45", "ml_45_55", "ml_55_65"]))
    chk("desc_45_55_zero_events_ci", d["band_breakdown"]["ml_45_55"]["realized_win1_count"] == 0
        and 0.0 <= d["band_breakdown"]["ml_45_55"]["realized_win1_exact_binom_ci95"][0] <= 0.0001
        and 0.06 < d["band_breakdown"]["ml_45_55"]["realized_win1_exact_binom_ci95"][1] < 0.08)
    chk("desc_bound_negative_mil", d["bound_checks"]["q_win1_negative_count"] == 1
        and d["bound_checks"]["q_win1_negative_rows"][0]["team_abbr"] == "MIL")
    chk("desc_no_ask_violation", d["bound_checks"]["ml_ask_lt_bid_count"] == 0
        and d["bound_checks"]["spread_ask_lt_bid_count"] == 0)
    chk("desc_exec_upper_below_cost", d["execution_caveat"]["band_35_65_realized_win1_exact_upper95"]
        < d["execution_caveat"]["band_35_65_mean_cost_fee"],
        (d["execution_caveat"]["band_35_65_realized_win1_exact_upper95"],
         d["execution_caveat"]["band_35_65_mean_cost_fee"]))
    chk("desc_no_promotion", res["no_promotion"] is True and res["counts"]["promotions"] == 0)

    out = {"round": ROUND_ID, "sample_id": SAMPLE_ID, "n_checks": len(checks),
           "n_pass": sum(c["pass"] for c in checks), "all_pass": all(c["pass"] for c in checks),
           "checks": checks}
    with open(ROUND / "verification.json", "w") as fh:
        json.dump(out, fh, indent=2)
    print(f"verification: {out['n_pass']}/{out['n_checks']} PASS")
    if not out["all_pass"]:
        sys.exit(1)


if __name__ == "__main__":
    main()

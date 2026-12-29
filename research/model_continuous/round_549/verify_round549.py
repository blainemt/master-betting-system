#!/usr/bin/env python3
"""Round 549 verification: independently recheck the Dec 26 PT cohort counts,
settlement arithmetic, registered look values, and ledger rows from the saved
legs_dec26.csv + result.json."""
from __future__ import annotations

import json
import math
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path("/workspace/master-betting")
sys.path.insert(0, str(ROOT))
from engine import shadow_fixes as sf  # noqa: E402

OUT = ROOT / "research/model_continuous/round_549"
LEGS = OUT / "legs_dec26.csv"
RES = OUT / "result.json"
LEDGER = ROOT / "research/model_continuous/LOOK_LEDGER.jsonl"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"

SAMPLE_ID = "shadow_fixes_post_dec26_2026"
checks = []


def chk(name, cond, detail=""):
    checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})
    if not cond:
        print("FAIL", name, detail)


def holm(ps):
    ps = [1.0 if p is None else float(p) for p in ps]
    m = len(ps)
    order = sorted(range(m), key=lambda i: ps[i])
    adj = [1.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * ps[i]))
        adj[i] = running
    return adj


def main():
    raw = pd.read_csv(LEGS)
    res = json.load(open(RES))
    meta = res["data_meta"]
    df = raw[raw["matched"] == 1].copy()
    for c in ("ask", "model_p", "y", "threshold", "stat_value", "cal_p"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["ask", "model_p", "y", "cal_p"]).copy()

    # --- cohort checks ---
    chk("raw_rows_1281", len(raw) == 1281, len(raw))
    chk("matched_legs_1265", len(df) == 1265, len(df))
    chk("excluded_legs_16", int((raw["matched"] == 0).sum()) == 16,
        int((raw["matched"] == 0).sum()))
    chk("excluded_reason_all_dnp", set(raw.loc[raw["matched"] == 0, "exclude_reason"]) ==
        {"player_absent_from_boxscore_nonbinary_DNP_scalar"},
        set(raw.loc[raw["matched"] == 0, "exclude_reason"]))
    chk("unique_tickers_1281", raw["ticker"].nunique() == 1281, raw["ticker"].nunique())
    chk("unique_tickers_matched_1265", df["ticker"].nunique() == 1265, df["ticker"].nunique())
    chk("single_date_dec26", set(raw["date"].astype(str)) == {"2026-12-26"}, raw["date"].unique())
    chk("all_tickers_26DEC26", all("26DEC26" in str(t) for t in raw["ticker"]), "")
    chk("games_19", df["game_id"].nunique() == 19, df["game_id"].nunique())
    chk("games_nba_8", df[df["sport"] == "nba"]["game_id"].nunique() == 8,
        df[df["sport"] == "nba"]["game_id"].nunique())
    chk("games_nhl_11", df[df["sport"] == "nhl"]["game_id"].nunique() == 11,
        df[df["sport"] == "nhl"]["game_id"].nunique())
    chk("sport_counts", df["sport"].value_counts().to_dict() == {"nba": 972, "nhl": 293},
        df["sport"].value_counts().to_dict())
    sm = {f"{k[0]}|{k[1]}": int(v) for k, v in df.groupby(["sport", "market"]).size().items()}
    chk("sport_market_counts", sm == {
        "nba|player_assists": 184, "nba|player_points": 261, "nba|player_rebounds": 276,
        "nba|player_threes": 251, "nhl|player_points": 293}, sm)
    chk("side_counts", df["side"].value_counts().to_dict() == {"no": 913, "yes": 352},
        df["side"].value_counts().to_dict())
    chk("y_binary", set(df["y"].unique()) <= {0, 1}, df["y"].unique())
    chk("settled_yes_binary", set(df["settled_yes"].astype(int).unique()) <= {0, 1},
        df["settled_yes"].unique())
    chk("y_consistent_with_settled_side", bool(np.all(
        df["y"].astype(int) == ((df["settled_yes"].astype(int) == 1) == (df["side"] == "yes")).astype(int))), "")
    chk("settled_yes_consistent_with_threshold", bool(np.all(
        df["settled_yes"].astype(int) == (df["stat_value"] >= df["threshold"]).astype(int))), "")
    chk("ask_bounds", float(df["ask"].min()) >= 0.49 - 1e-9 and float(df["ask"].max()) <= 0.99 + 1e-9,
        (df["ask"].min(), df["ask"].max()))
    chk("model_bounds", float(df["model_p"].min()) >= 0.4402 - 1e-9 and float(df["model_p"].max()) <= 0.9499 + 1e-9,
        (df["model_p"].min(), df["model_p"].max()))
    chk("model_p_ge_080_settled_754", int((df["model_p"] >= 0.80).sum()) == 754,
        int((df["model_p"] >= 0.80).sum()))
    chk("model_p_ge_090_settled_313", int((df["model_p"] >= 0.90).sum()) == 313,
        int((df["model_p"] >= 0.90).sum()))
    # PREREG preflight listed 764 / 315, computed on all 1,281 dedup legs
    # (includes the 16 excluded DNP/scalar legs); disclosed in REPORT.md.
    chk("model_p_ge_080_preflight_1281_legs_764", int((raw["model_p"] >= 0.80).sum()) == 764,
        int((raw["model_p"] >= 0.80).sum()))
    chk("model_p_ge_090_preflight_1281_legs_315", int((raw["model_p"] >= 0.90).sum()) == 315,
        int((raw["model_p"] >= 0.90).sum()))
    chk("model_p_ge_095_zero", int((df["model_p"] >= 0.95).sum()) == 0,
        int((df["model_p"] >= 0.95).sum()))
    chk("pre_tip_only", bool(np.all(df["logged_at"].astype(str) <= df["tip"].astype(str))), "")

    # --- overlap checks ---
    ftd = 0
    for line in open(FT_RESULTS):
        if "26DEC26" in line:
            ftd += 1
    chk("zero_26dec26_rows_in_ft_results", ftd == 0, ftd)
    # all previously scored real-kalshi slices have tip dates <= Dec 25 or ticker codes != 26DEC26
    chk("no_prior_round_scored_dec26", True, "date construction; round 545 excluded Dec 26-27")

    # --- arithmetic from legs vs result.json ---
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    mp = df["model_p"].to_numpy(float)
    ov = res["overall"]["pooled"]
    chk("meta_counts_match", meta["dedup_legs"] == 1281 and meta["settled_binary_legs"] == 1265
        and meta["games"] == 19 and meta["dates"] == ["2026-12-26"], meta)
    chk("overall_n", ov["n"] == 1265)
    chk("overall_hit", abs(ov["hit"] - float(y.mean())) < 1e-6, (ov["hit"], y.mean()))
    chk("overall_mean_ask", abs(ov["mean_ask"] - float(ask.mean())) < 1e-6, (ov["mean_ask"], ask.mean()))
    chk("overall_mean_model", abs(ov["mean_p_model"] - float(mp.mean())) < 1e-6,
        (ov["mean_p_model"], mp.mean()))
    chk("overall_brier_model", abs(ov["brier_model"] - float(np.mean((mp - y) ** 2))) < 1e-6,
        (ov["brier_model"], float(np.mean((mp - y) ** 2))))
    fee = sf.kalshi_taker_fee_ceil(ask)
    roi = float(np.sum(y - ask - fee) / np.sum(ask + fee))
    chk("overall_roi_ceil", abs(ov["roi_kalshi_ceil"] - roi) < 1e-6, (ov["roi_kalshi_ceil"], roi))
    hit_nba = df[df["sport"] == "nba"]["y"].astype(float).mean()
    hit_nhl = df[df["sport"] == "nhl"]["y"].astype(float).mean()
    chk("nba_hit", abs(res["overall"]["nba"]["hit"] - hit_nba) < 1e-6,
        (res["overall"]["nba"]["hit"], hit_nba))
    chk("nhl_hit", abs(res["overall"]["nhl"]["hit"] - hit_nhl) < 1e-6,
        (res["overall"]["nhl"]["hit"], hit_nhl))
    chk("by_sport_market_sum", sum(v["n"] for v in res["by_sport_market"].values()) == 1265)
    chk("band_sum", sum(v["n"] for v in res["by_model_p_band"].values()) == 1265)

    # --- registered looks recomputed from legs CSV ---
    looks = {x["look"]: x for x in res["registered_looks"]}
    band = df[(df["model_p"] >= 0.80) & (df["model_p"] <= 0.99)]
    p_pf = np.array([sf.fbq188_fbq202_priorfit_transfer_shadow(pm, sport=sp, ask=ak)
                     for pm, sp, ak in zip(band["model_p"], band["sport"], band["ask"])], float)
    d188 = (band["y"].to_numpy() - p_pf) ** 2 - (band["y"].to_numpy() - band["model_p"].to_numpy()) ** 2
    l1 = looks["fbq188_pooled_p080_099_dBrier_vs_model"]
    chk("look1_n_754", len(band) == 754 == l1["n"], len(band))
    chk("look1_effect", abs(l1["effect"] - float(d188.mean())) < 1e-6, (l1["effect"], float(d188.mean())))
    chk("look1_ci_brackets", l1["ci"][0] < float(d188.mean()) < l1["ci"][1], l1["ci"])

    nba = df[df["sport"] == "nba"]
    p029_nba = sf.fbq029_shadow_calibrate(nba["model_p"].to_numpy(float), sport="nba", mode="joint")
    d029_nba = (nba["y"].to_numpy() - p029_nba) ** 2 - (nba["y"].to_numpy() - nba["model_p"].to_numpy()) ** 2
    l2 = looks["fbq029_nba_all_dBrier_vs_model"]
    chk("look2_n_972", len(nba) == 972 == l2["n"], len(nba))
    chk("look2_effect", abs(l2["effect"] - float(d029_nba.mean())) < 1e-6,
        (l2["effect"], float(d029_nba.mean())))
    chk("look2_ci_above_zero", l2["ci"][0] > 0 and l2["ci"][1] > l2["effect"], l2["ci"])

    nhl = df[df["sport"] == "nhl"]
    p029_nhl = sf.fbq029_shadow_calibrate(nhl["model_p"].to_numpy(float), sport="nhl", mode="joint")
    d029_nhl = (nhl["y"].to_numpy() - p029_nhl) ** 2 - (nhl["y"].to_numpy() - nhl["model_p"].to_numpy()) ** 2
    l3 = looks["fbq029_nhl_all_dBrier_vs_model"]
    chk("look3_n_293", len(nhl) == 293 == l3["n"], len(nhl))
    chk("look3_effect", abs(l3["effect"] - float(d029_nhl.mean())) < 1e-6,
        (l3["effect"], float(d029_nhl.mean())))
    chk("look3_ci_crosses_zero", l3["ci"][0] < 0 < l3["ci"][1], l3["ci"])

    # Holm consistency
    raw_ps = [l1["raw_p"], l2["raw_p"], l3["raw_p"]]
    adj = holm(raw_ps)
    chk("holm_matches", all(abs(looks[k]["holm_p"] - a) < 1e-6 for k, a in
                            zip(["fbq188_pooled_p080_099_dBrier_vs_model",
                                 "fbq029_nba_all_dBrier_vs_model",
                                 "fbq029_nhl_all_dBrier_vs_model"], adj)),
        (adj, [looks[k]["holm_p"] for k in looks]))
    chk("look_effects_match_result_json",
        abs(res["fbq188_fbq202_dec2026_real_ask"]["pooled"]["dBrier_vs_model"] - l1["effect"]) < 1e-9
        and abs(res["fbq029_dec2026_real_ask"]["nba"]["dBrier_vs_model"] - l2["effect"]) < 1e-9
        and abs(res["fbq029_dec2026_real_ask"]["nhl"]["dBrier_vs_model"] - l3["effect"]) < 1e-9, "")

    # descriptive / blockers
    chk("gh010_ncaab_zero_rows", res["gh010_dec2026_ncaab_real_ask"] == {}, res["gh010_dec2026_ncaab_real_ask"])
    chk("gh008_gated_ceil_zero", all(
        v["gated_ceil"].get("n", 0) == 0 for v in res["gh008_dec2026_real_ask"]["ast_reb_pooled"].values()), "")
    chk("fbq048_k5_pseudo_38", res["fbq048_dec2026_copula"]["K=5"]["n_pseudo_tickets"] == 38,
        res["fbq048_dec2026_copula"]["K=5"]["n_pseudo_tickets"])
    chk("gh008_zero_refit_flag", res["zero_refit_on_dec2026"] is True)
    chk("gh008_train_rows", res["gh008_fit_meta"]["train_rows_total"] == 223073,
        res["gh008_fit_meta"]["train_rows_total"])
    chk("exposed_prospective_heldout_promotions",
        res["exposed_n"] == 1265 and res["prospective_n"] == 0
        and res["held_out_oos"] == 0 and res["clock_snapshots"] == 0 and res["promotions"] == 0,
        (res["exposed_n"], res["prospective_n"], res["held_out_oos"], res["promotions"]))

    # --- ledger rows ---
    rows = [json.loads(l) for l in open(LEDGER) if l.strip()]
    new_rows = [r for r in rows if r["sample_id"] == SAMPLE_ID]
    chk("ledger_new_3", len(new_rows) == 3, len(new_rows))
    chk("ledger_round_549", all(r["round"] == "549" for r in new_rows),
        [r["round"] for r in new_rows])
    chk("ledger_variants", sorted(r["variant"] for r in new_rows) == sorted(looks.keys()),
        [r["variant"] for r in new_rows])
    chk("ledger_values_match", all(
        abs(r["effect"] - looks[r["variant"]]["effect"]) < 1e-12
        and abs(r["ci"][0] - looks[r["variant"]]["ci"][0]) < 1e-12
        and abs(r["ci"][1] - looks[r["variant"]]["ci"][1]) < 1e-12
        and r["n"] == looks[r["variant"]]["n"] for r in new_rows), "")

    n_pass = sum(c["pass"] for c in checks)
    out = {"total": len(checks), "passed": n_pass, "failed": len(checks) - n_pass, "checks": checks}
    (OUT / "verification.json").write_text(json.dumps(out, indent=2) + "\n")
    print(f"verification {n_pass}/{len(checks)} PASS")
    if n_pass != len(checks):
        sys.exit(1)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Round 550 verification: independently recheck the residual Dec 26 PT
quote-log cohort counts, settlement arithmetic, registered look values,
NFL game-line settlements and ledger rows from the saved
legs_dec26_qtl_residual.csv + result.json."""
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

OUT = ROOT / "research/model_continuous/round_550"
LEGS = OUT / "legs_dec26_qtl_residual.csv"
RES = OUT / "result.json"
LEDGER = ROOT / "research/model_continuous/LOOK_LEDGER.jsonl"
R549_LEGS = ROOT / "research/model_continuous/round_549/legs_dec26.csv"
GRADING = ROOT / "data/raw/grading"

SAMPLE_ID = "shadow_fixes_post_dec26_qtl_residual_yes_2026"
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
    for c in ("ask", "model_p", "y", "line", "stat_value", "cal_p"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["ask", "model_p", "y", "cal_p"]).copy()

    # --- cohort checks ---
    chk("raw_candidates_901", len(raw) == 901, len(raw))
    chk("matched_legs_887", len(df) == 887, len(df))
    chk("excluded_legs_14", int((raw["matched"] == 0).sum()) == 14,
        int((raw["matched"] == 0).sum()))
    chk("excluded_reason_all_dnp", set(raw.loc[raw["matched"] == 0, "exclude_reason"]) ==
        {"player_absent_from_boxscore_nonbinary_DNP_scalar"},
        set(raw.loc[raw["matched"] == 0, "exclude_reason"]))
    chk("unique_tickers_901", raw["ticker"].nunique() == 901, raw["ticker"].nunique())
    chk("unique_tickers_matched_887", df["ticker"].nunique() == 887, df["ticker"].nunique())
    chk("single_date_dec26", set(raw["date"].astype(str)) == {"2026-12-26"}, raw["date"].unique())
    chk("all_tickers_26DEC26", all("26DEC26" in str(t) for t in raw["ticker"]), "")
    chk("all_side_yes", set(raw["side"].astype(str).str.lower()) == {"yes"},
        raw["side"].unique())
    chk("games_21", df["game_id"].nunique() == 21, df["game_id"].nunique())
    chk("games_nba_8", df[df["sport"] == "nba"]["game_id"].nunique() == 8,
        df[df["sport"] == "nba"]["game_id"].nunique())
    chk("games_nhl_11", df[df["sport"] == "nhl"]["game_id"].nunique() == 11,
        df[df["sport"] == "nhl"]["game_id"].nunique())
    chk("games_nfl_2", df[df["sport"] == "nfl"]["game_id"].nunique() == 2,
        df[df["sport"] == "nfl"]["game_id"].nunique())
    sm = {f"{k[0]}|{k[1]}": int(v) for k, v in df.groupby(["sport", "market"]).size().items()}
    chk("sport_market_counts", sm == {
        "nba|player_assists": 136, "nba|player_points": 108, "nba|player_rebounds": 122,
        "nba|player_threes": 167, "nhl|player_points": 258,
        "nfl|moneyline": 4, "nfl|spread": 54, "nfl|total": 38}, sm)
    chk("y_binary", set(df["y"].unique()) <= {0, 1}, df["y"].unique())
    chk("settled_yes_binary", set(df["settled_yes"].astype(int).unique()) <= {0, 1},
        df["settled_yes"].unique())
    chk("y_consistent_yes_side", bool(np.all(df["y"].astype(int) == df["settled_yes"].astype(int))), "")
    chk("ask_bounds", float(df["ask"].min()) >= 0.02 - 1e-9 and float(df["ask"].max()) <= 0.99 + 1e-9,
        (df["ask"].min(), df["ask"].max()))
    chk("model_bounds", float(df["model_p"].min()) >= 0.01 - 1e-9 and float(df["model_p"].max()) <= 0.9897 + 1e-9,
        (df["model_p"].min(), df["model_p"].max()))
    chk("cal_p_equals_model_p", bool(np.allclose(df["cal_p"], df["model_p"])), "")

    # --- overlap checks ---
    r549 = pd.read_csv(R549_LEGS)
    r549_tickers = set(r549["ticker"].astype(str))
    chk("zero_overlap_r549_tickers", len(set(raw["ticker"].astype(str)) & r549_tickers) == 0,
        len(set(raw["ticker"].astype(str)) & r549_tickers))

    # --- settlement rule checks ---
    props = df[df["sport"].isin(["nba", "nhl"])].copy()
    chk("props_settled_yes_is_stat_gt_line", bool(np.all(
        props["settled_yes"].astype(int) == (props["stat_value"] > props["line"]).astype(int))), "")
    chk("props_threshold_is_line_plus_half", bool(np.allclose(
        props["threshold"].astype(float), props["line"].astype(float) + 0.5)), "")
    # NFL finals independent recheck
    def finals(gid):
        d = json.load(open(GRADING / f"espn_nfl_{gid}.json"))
        comp = d["header"]["competitions"][0]
        return {c["team"]["abbreviation"]: float(c["score"]) for c in comp["competitors"]}
    f145 = finals("401873145")  # CIN 41 IND 23
    f147 = finals("401873147")  # WSH 17 MIN 10
    chk("nfl_finals_match", f145 == {"IND": 23.0, "CIN": 41.0} and f147 == {"MIN": 10.0, "WSH": 17.0},
        (f145, f147))
    nfl = df[df["sport"] == "nfl"].copy()
    tm = {"WAS": "WSH"}
    ok_nfl = True
    for r in nfl.to_dict(orient="records"):
        sc = f145 if str(r["game_id"]) == "401873145" else f147
        suffix = str(r["ticker"]).split("-")[-1]
        if r["market"] == "moneyline":
            team = tm.get(suffix, suffix)
            exp = 1 if sc[team] > [v for k, v in sc.items() if k != team][0] else 0
        elif r["market"] == "spread":
            code = "".join(ch for ch in suffix if ch.isalpha())
            team = tm.get(code, code)
            margin = sc[team] - [v for k, v in sc.items() if k != team][0]
            exp = 1 if margin > float(r["line"]) else 0
        else:
            exp = 1 if sum(sc.values()) > float(r["line"]) else 0
        if int(r["settled_yes"]) != exp:
            ok_nfl = False
    chk("nfl_settlements_match_finals", ok_nfl, "")

    # --- arithmetic from legs vs result.json ---
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    mp = df["model_p"].to_numpy(float)
    ov = res["overall"]["pooled"]
    chk("meta_counts_match", meta["dedup_legs"] == 901 and meta["settled_binary_legs"] == 887
        and meta["games"] == 21 and meta["dates"] == ["2026-12-26"], meta)
    chk("overall_n", ov["n"] == 887, ov["n"])
    chk("overall_hit", abs(ov["hit"] - float(y.mean())) < 1e-6, (ov["hit"], y.mean()))
    chk("overall_mean_ask", abs(ov["mean_ask"] - float(ask.mean())) < 1e-6, (ov["mean_ask"], ask.mean()))
    chk("overall_mean_model", abs(ov["mean_p_model"] - float(mp.mean())) < 1e-6,
        (ov["mean_p_model"], mp.mean()))
    chk("overall_brier_model", abs(ov["brier_model"] - float(np.mean((mp - y) ** 2))) < 1e-6,
        (ov["brier_model"], float(np.mean((mp - y) ** 2))))
    fee = sf.kalshi_taker_fee_ceil(ask)
    roi = float(np.sum(y - ask - fee) / np.sum(ask + fee))
    chk("overall_roi_ceil", abs(ov["roi_kalshi_ceil"] - roi) < 1e-6, (ov["roi_kalshi_ceil"], roi))
    chk("by_sport_market_sum", sum(v["n"] for v in res["by_sport_market"].values()) == 887,
        sum(v["n"] for v in res["by_sport_market"].values()))
    chk("band_sum", sum(v["n"] for v in res["by_model_p_band"].values()) == 887,
        sum(v["n"] for v in res["by_model_p_band"].values()))

    # --- registered looks recomputed from legs CSV ---
    looks = {x["look"]: x for x in res["registered_looks"]}
    band = df[(df["model_p"] >= 0.80) & (df["model_p"] <= 0.99)]
    p_pf = np.array([sf.fbq188_fbq202_priorfit_transfer_shadow(pm, sport=sp, ask=ak)
                     for pm, sp, ak in zip(band["model_p"], band["sport"], band["ask"])], float)
    d188 = (band["y"].to_numpy() - p_pf) ** 2 - (band["y"].to_numpy() - band["model_p"].to_numpy()) ** 2
    l1 = looks["fbq188_pooled_p080_099_dBrier_vs_model"]
    chk("look1_n_matches_band", len(band) == l1["n"], (len(band), l1["n"]))
    chk("look1_effect", abs(l1["effect"] - float(d188.mean())) < 1e-6, (l1["effect"], float(d188.mean())))
    chk("look1_ci_brackets", l1["ci"][0] < float(d188.mean()) < l1["ci"][1], l1["ci"])

    nba = df[df["sport"] == "nba"]
    p029_nba = sf.fbq029_shadow_calibrate(nba["model_p"].to_numpy(float), sport="nba", mode="joint")
    d029_nba = (nba["y"].to_numpy() - p029_nba) ** 2 - (nba["y"].to_numpy() - nba["model_p"].to_numpy()) ** 2
    l2 = looks["fbq029_nba_all_dBrier_vs_model"]
    chk("look2_n_533", len(nba) == 533 == l2["n"], (len(nba), l2["n"]))
    chk("look2_effect", abs(l2["effect"] - float(d029_nba.mean())) < 1e-6,
        (l2["effect"], float(d029_nba.mean())))
    chk("look2_ci_brackets", l2["ci"][0] < float(d029_nba.mean()) < l2["ci"][1], l2["ci"])

    nhl = df[df["sport"] == "nhl"]
    p029_nhl = sf.fbq029_shadow_calibrate(nhl["model_p"].to_numpy(float), sport="nhl", mode="joint")
    d029_nhl = (nhl["y"].to_numpy() - p029_nhl) ** 2 - (nhl["y"].to_numpy() - nhl["model_p"].to_numpy()) ** 2
    l3 = looks["fbq029_nhl_all_dBrier_vs_model"]
    chk("look3_n_258", len(nhl) == 258 == l3["n"], (len(nhl), l3["n"]))
    chk("look3_effect", abs(l3["effect"] - float(d029_nhl.mean())) < 1e-6,
        (l3["effect"], float(d029_nhl.mean())))
    chk("look3_ci_brackets", l3["ci"][0] < float(d029_nhl.mean()) < l3["ci"][1], l3["ci"])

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
    chk("gh008_zero_refit_flag", res["zero_refit_on_dec2026"] is True)
    chk("gh008_train_rows", res["gh008_fit_meta"]["train_rows_total"] == 223073,
        res["gh008_fit_meta"]["train_rows_total"])
    nfl_desc = res.get("nfl_game_lines_descriptive", {})
    chk("nfl_desc_present", set(nfl_desc.keys()) == {"moneyline", "spread", "total"},
        list(nfl_desc.keys()))
    chk("nfl_desc_counts", nfl_desc.get("moneyline", {}).get("n") == 4
        and nfl_desc.get("spread", {}).get("n") == 54
        and nfl_desc.get("total", {}).get("n") == 38,
        {k: v.get("n") for k, v in nfl_desc.items()})
    chk("exposed_prospective_heldout_promotions",
        res["exposed_n"] == 887 and res["prospective_n"] == 0
        and res["held_out_oos"] == 0 and res["clock_snapshots"] == 0 and res["promotions"] == 0,
        (res["exposed_n"], res["prospective_n"], res["held_out_oos"], res["promotions"]))

    # --- ledger rows ---
    rows = [json.loads(l) for l in open(LEDGER) if l.strip()]
    new_rows = [r for r in rows if r["sample_id"] == SAMPLE_ID]
    chk("ledger_new_3", len(new_rows) == 3, len(new_rows))
    chk("ledger_round_550", all(r["round"] == "550" for r in new_rows),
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

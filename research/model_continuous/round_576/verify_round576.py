#!/usr/bin/env python3
"""Round 576 verification: independently recheck the Dec 27 PT cohort counts,
settlement arithmetic, registered look values and ledger rows from the saved
legs_dec27.csv + result.json. Runs off-box on Agent37 (CoS-108)."""
from __future__ import annotations

import json
import os
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
IN = pathlib.Path(os.environ["AGENT37_INPUT_DIR"]) if os.environ.get("AGENT37_INPUT_DIR") else HERE
OUT = pathlib.Path(os.environ["AGENT37_OUTPUT_DIR"]) if os.environ.get("AGENT37_OUTPUT_DIR") else HERE
CLOUD = bool(os.environ.get("AGENT37_INPUT_DIR"))

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
try:
    import shadow_fixes as sf  # noqa: E402
except ImportError:
    from engine import shadow_fixes as sf  # noqa: E402

LEGS = IN / "legs_dec27.csv"
META = IN / "legs_dec27_meta.json"
RES = IN / "result.json" if CLOUD else IN / "result.json"
LEDGER = HERE.parent / "LOOK_LEDGER.jsonl"
SAMPLE_ID = "shadow_fixes_post_dec27_2026"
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
    emeta = json.load(open(META))
    df = raw[raw["matched"] == 1].copy()
    for c in ("ask", "model_p", "y", "threshold", "stat_value", "cal_p"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["ask", "model_p", "y", "cal_p"]).copy()

    # --- cohort checks ---
    chk("raw_rows_1583", len(raw) == 1583, len(raw))
    chk("matched_legs_1512", len(df) == 1512, len(df))
    chk("excluded_legs_71", int((raw["matched"] == 0).sum()) == 71,
        int((raw["matched"] == 0).sum()))
    chk("excluded_reason_all_void_scalar",
        set(raw.loc[raw["matched"] == 0, "exclude_reason"]) ==
        {"void_scalar_nonbinary_settlement"},
        set(raw.loc[raw["matched"] == 0, "exclude_reason"]))
    chk("unique_tickers_1578", raw["ticker"].nunique() == 1578, raw["ticker"].nunique())
    chk("unique_tickers_matched_1507", df["ticker"].nunique() == 1507, df["ticker"].nunique())
    chk("single_date_dec27", set(raw["date"].astype(str)) == {"2026-12-27"}, raw["date"].unique())
    chk("all_tickers_26DEC27", all("26DEC27" in str(t) for t in raw["ticker"]), "")
    chk("games_19", df["game_id"].nunique() == 19, df["game_id"].nunique())
    chk("games_nba_12", df[df["sport"] == "nba"]["game_id"].nunique() == 12,
        df[df["sport"] == "nba"]["game_id"].nunique())
    chk("games_nhl_7", df[df["sport"] == "nhl"]["game_id"].nunique() == 7,
        df[df["sport"] == "nhl"]["game_id"].nunique())
    chk("sport_counts", df["sport"].value_counts().to_dict() == {"nba": 1349, "nhl": 163},
        df["sport"].value_counts().to_dict())
    sm = {f"{k[0]}|{k[1]}": int(v) for k, v in df.groupby(["sport", "market"]).size().items()}
    chk("sport_market_counts", sm == {
        "nba|player_assists": 275, "nba|player_points": 353, "nba|player_rebounds": 387,
        "nba|player_threes": 334, "nhl|player_points": 163}, sm)
    chk("side_counts", df["side"].value_counts().to_dict() == {"no": 1008, "yes": 504},
        df["side"].value_counts().to_dict())
    chk("y_binary", set(df["y"].unique()) <= {0, 1}, df["y"].unique())
    chk("settled_yes_binary", set(df["settled_yes"].astype(int).unique()) <= {0, 1},
        df["settled_yes"].unique())
    chk("y_consistent_with_settled_side", bool(np.all(
        df["y"].astype(int) == ((df["settled_yes"].astype(int) == 1) == (df["side"] == "yes")).astype(int))), "")
    chk("ask_bounds", float(df["ask"].min()) >= 0.43 - 1e-9 and float(df["ask"].max()) <= 0.99 + 1e-9,
        (df["ask"].min(), df["ask"].max()))
    chk("model_bounds", float(df["model_p"].min()) >= 0.0681 - 1e-9 and float(df["model_p"].max()) <= 0.9499 + 1e-9,
        (df["model_p"].min(), df["model_p"].max()))
    chk("model_p_ge_080_settled_865", int((df["model_p"] >= 0.80).sum()) == 865,
        int((df["model_p"] >= 0.80).sum()))
    chk("model_p_ge_090_settled_299", int((df["model_p"] >= 0.90).sum()) == 299,
        int((df["model_p"] >= 0.90).sum()))
    chk("model_p_ge_080_preflight_1583_legs_905", int((raw["model_p"] >= 0.80).sum()) == 905,
        int((raw["model_p"] >= 0.80).sum()))
    chk("model_p_ge_090_preflight_1583_legs_308", int((raw["model_p"] >= 0.90).sum()) == 308,
        int((raw["model_p"] >= 0.90).sum()))
    chk("model_p_ge_095_zero", int((df["model_p"] >= 0.95).sum()) == 0,
        int((df["model_p"] >= 0.95).sum()))
    chk("pre_tip_only", bool(np.all(df["logged_at"].astype(str) <= df["tip"].astype(str))), "")
    chk("double_sided_tickers_5", int((raw.groupby("ticker")["side"].nunique() > 1).sum()) == 5,
        int((raw.groupby("ticker")["side"].nunique() > 1).sum()))

    # --- extraction meta / box validation ---
    chk("meta_counts", emeta["dedup_legs"] == 1583 and emeta["settled_binary_legs"] == 1512
        and emeta["excluded_legs"] == 71 and emeta["games"] == 19
        and emeta["unique_tickers"] == 1578 and emeta["unique_tickers_settled_binary"] == 1507, emeta)
    chk("meta_box_validation",
        emeta["box_score_cross_validation"]["tickers_checked"] == 860
        and emeta["box_score_cross_validation"]["matches"] == 860
        and emeta["box_score_cross_validation"]["mismatches"] == {}, emeta["box_score_cross_validation"])
    chk("meta_excluded_reasons", emeta["excluded_reasons"] ==
        {"void_scalar_nonbinary_settlement": 71}, emeta["excluded_reasons"])

    # --- arithmetic from legs vs result.json ---
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    mp = df["model_p"].to_numpy(float)
    ov = res["overall"]["pooled"]
    chk("meta_counts_match", meta["dedup_legs"] == 1583 and meta["settled_binary_legs"] == 1512
        and meta["games"] == 19 and meta["dates"] == ["2026-12-27"], meta)
    chk("overall_n", ov["n"] == 1512)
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
    chk("by_sport_market_sum", sum(v["n"] for v in res["by_sport_market"].values()) == 1512)
    chk("band_sum", sum(v["n"] for v in res["by_model_p_band"].values()) == 1512)

    # --- registered looks recomputed from legs CSV ---
    looks = {x["look"]: x for x in res["registered_looks"]}
    band = df[(df["model_p"] >= 0.80) & (df["model_p"] <= 0.99)]
    p_pf = np.array([sf.fbq188_fbq202_priorfit_transfer_shadow(pm, sport=sp, ask=ak)
                     for pm, sp, ak in zip(band["model_p"], band["sport"], band["ask"])], float)
    d188 = (band["y"].to_numpy() - p_pf) ** 2 - (band["y"].to_numpy() - band["model_p"].to_numpy()) ** 2
    l1 = looks["fbq188_pooled_p080_099_dBrier_vs_model"]
    chk("look1_n_865", len(band) == 865 == l1["n"], len(band))
    chk("look1_effect", abs(l1["effect"] - float(d188.mean())) < 1e-6, (l1["effect"], float(d188.mean())))
    chk("look1_ci_crosses_zero", l1["ci"][0] < 0 < l1["ci"][1] and l1["ci"][0] < l1["effect"] < l1["ci"][1], l1["ci"])

    nba = df[df["sport"] == "nba"]
    p029_nba = sf.fbq029_shadow_calibrate(nba["model_p"].to_numpy(float), sport="nba", mode="joint")
    d029_nba = (nba["y"].to_numpy() - p029_nba) ** 2 - (nba["y"].to_numpy() - nba["model_p"].to_numpy()) ** 2
    l2 = looks["fbq029_nba_all_dBrier_vs_model"]
    chk("look2_n_1349", len(nba) == 1349 == l2["n"], len(nba))
    chk("look2_effect", abs(l2["effect"] - float(d029_nba.mean())) < 1e-6,
        (l2["effect"], float(d029_nba.mean())))
    chk("look2_ci_above_zero", l2["ci"][0] > 0 and l2["ci"][1] > l2["effect"] and l2["effect"] > 0, l2["ci"])

    nhl = df[df["sport"] == "nhl"]
    p029_nhl = sf.fbq029_shadow_calibrate(nhl["model_p"].to_numpy(float), sport="nhl", mode="joint")
    d029_nhl = (nhl["y"].to_numpy() - p029_nhl) ** 2 - (nhl["y"].to_numpy() - nhl["model_p"].to_numpy()) ** 2
    l3 = looks["fbq029_nhl_all_dBrier_vs_model"]
    chk("look3_n_163", len(nhl) == 163 == l3["n"], len(nhl))
    chk("look3_effect", abs(l3["effect"] - float(d029_nhl.mean())) < 1e-6,
        (l3["effect"], float(d029_nhl.mean())))
    chk("look3_ci_crosses_zero", l3["ci"][0] < 0 < l3["ci"][1] and l3["ci"][0] < l3["effect"] < l3["ci"][1], l3["ci"])

    # Holm consistency
    raw_ps = [l1["raw_p"], l2["raw_p"], l3["raw_p"]]
    adj = holm(raw_ps)
    names = ["fbq188_pooled_p080_099_dBrier_vs_model",
             "fbq029_nba_all_dBrier_vs_model",
             "fbq029_nhl_all_dBrier_vs_model"]
    chk("holm_matches", all(abs(looks[k]["holm_p"] - a) < 1e-6 for k, a in zip(names, adj)),
        (adj, [looks[k]["holm_p"] for k in names]))
    chk("look_effects_match_result_json",
        abs(res["fbq188_fbq202_dec2026_real_ask"]["pooled"]["dBrier_vs_model"] - l1["effect"]) < 1e-9
        and abs(res["fbq029_dec2026_real_ask"]["nba"]["dBrier_vs_model"] - l2["effect"]) < 1e-9
        and abs(res["fbq029_dec2026_real_ask"]["nhl"]["dBrier_vs_model"] - l3["effect"]) < 1e-9, "")
    chk("look2_holm_ge_005", l2["holm_p"] >= 0.05, l2["holm_p"])

    # descriptive / blockers
    chk("gh010_ncaab_zero_rows", res["gh010_dec2026_ncaab_real_ask"] == {}, res["gh010_dec2026_ncaab_real_ask"])
    gh = res["gh008_dec2026_real_ask"]["ast_reb_pooled"]
    chk("gh008_p095_all_zero", gh["p_0.95_1.00"]["all"]["n"] == 0
        and gh["p_0.95_1.00"]["gated_ceil"]["n"] == 0
        and gh["p_0.95_1.00"]["gated_cont"]["n"] == 0, gh["p_0.95_1.00"])
    chk("gh008_ast_reb_all_120", gh["p_0.90_0.95"]["all"]["n"] == 120, gh["p_0.90_0.95"]["all"]["n"])
    chk("gh008_gated_ceil_2_cont_3",
        gh["p_0.90_0.95"]["gated_ceil"]["n"] == 2
        and gh["p_0.90_0.95"]["gated_cont"]["n"] == 3, gh["p_0.90_0.95"])
    chk("gh008_gated_equals_model", all(
        v["gated_ceil"].get("dBrier_vs_model", 0.0) == 0.0
        and v["gated_cont"].get("dBrier_vs_model", 0.0) == 0.0
        for v in res["gh008_dec2026_real_ask"]["ast_reb_pooled"].values()), "")
    chk("fbq048_k5_pseudo_38", res["fbq048_dec2026_copula"]["K=5"]["n_pseudo_tickets"] == 38,
        res["fbq048_dec2026_copula"]["K=5"]["n_pseudo_tickets"])
    chk("gh008_zero_refit_flag", res["zero_refit_on_dec2026"] is True)
    chk("gh008_train_rows", res["gh008_fit_meta"]["train_rows_total"] == 223073,
        res["gh008_fit_meta"]["train_rows_total"])
    chk("exposed_prospective_heldout_promotions",
        res["exposed_n"] == 1512 and res["prospective_n"] == 0
        and res["held_out_oos"] == 0 and res["clock_snapshots"] == 0 and res["promotions"] == 0,
        (res["exposed_n"], res["prospective_n"], res["held_out_oos"], res["promotions"]))

    # --- ledger rows ---
    if CLOUD:
        snap = (IN / "ledger_rows_576.json").read_text().splitlines()
        new_rows = [json.loads(L) for L in snap if L.strip()]
    else:
        rows = [json.loads(L) for L in open(LEDGER) if L.strip()]
        new_rows = [r for r in rows if r["sample_id"] == SAMPLE_ID]
    chk("ledger_new_3", len(new_rows) == 3, len(new_rows))
    chk("ledger_round_576", all(r["round"] == "576" for r in new_rows),
        [r["round"] for r in new_rows])
    chk("ledger_variants", sorted(r["variant"] for r in new_rows) == sorted(looks.keys()),
        [r["variant"] for r in new_rows])
    chk("ledger_values_match", all(
        abs(r["effect"] - looks[r["variant"]]["effect"]) < 1e-12
        and abs(r["ci"][0] - looks[r["variant"]]["ci"][0]) < 1e-12
        and abs(r["ci"][1] - looks[r["variant"]]["ci"][1]) < 1e-12
        and r["n"] == looks[r["variant"]]["n"] for r in new_rows), "")

    n_pass = sum(c["pass"] for c in checks)
    summary = {
        "checks_total": len(checks),
        "checks_pass": int(n_pass),
        "checks_fail": int(len(checks) - n_pass),
        "failed": [c for c in checks if not c["pass"]],
    }
    (OUT / "verification.json").write_text(json.dumps({"summary": summary, "checks": checks}, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    assert n_pass == len(checks), "verification failed"
    print(f"ALL {len(checks)} VERIFICATION CHECKS PASS")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Round 554 verification: independently recheck the never-scored settled
quote-log residual cohort counts (Dec 18/21/22 NBA player props, box-score
settled), settlement arithmetic, overlap exclusions, validation counts,
registered look values (FBQ-188 pooled, FBQ-029 NBA, round-552 delta shift) and
ledger rows from the saved legs CSV + meta + result.json."""
from __future__ import annotations

import glob
import json
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path("/workspace/master-betting")
sys.path.insert(0, str(ROOT))
from engine import shadow_fixes as sf  # noqa: E402

OUT = ROOT / "research/model_continuous/round_554"
LEGS = OUT / "legs_dec18_21_22_qtl_box_residual.csv"
META = OUT / "legs_dec18_21_22_qtl_box_residual_meta.json"
RES = OUT / "result.json"
LEDGER = ROOT / "research/model_continuous/LOOK_LEDGER.jsonl"
SAMPLE_ID = "shadow_and_obshift_post_dec18_qtl_box_residual_yes_2026"
DELTA = -0.0750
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


def ticker_set(path, cols):
    if cols is None:
        s = set()
        with open(path) as fh:
            for line in fh:
                if '"ticker"' in line:
                    try:
                        s.add(str(json.loads(line)["ticker"]))
                    except Exception:
                        pass
        return s
    d = pd.read_csv(path)
    s = set()
    for c in cols:
        if c in d.columns:
            s |= set(d[c].dropna().astype(str))
    return s


def main():
    raw = pd.read_csv(LEGS)
    meta = json.load(open(META))
    res = json.load(open(RES))
    dm = res["data_meta"]
    df = raw[raw["matched"] == 1].copy()
    for c in ("ask", "model_p", "y", "line", "stat_value", "cal_p"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["ask", "model_p", "y", "cal_p"]).copy()

    # --- cohort checks ---
    chk("raw_candidates_1379", len(raw) == 1379, len(raw))
    chk("matched_legs_1346", len(df) == 1346, len(df))
    chk("excluded_legs_33", int((raw["matched"] == 0).sum()) == 33,
        int((raw["matched"] == 0).sum()))
    er = raw.loc[raw["matched"] == 0, "exclude_reason"].value_counts().to_dict()
    chk("excluded_reasons", er == {
        "player_absent_from_boxscore_nonbinary_DNP_scalar": 17,
        "ambiguous_or_dnp_flag_or_empty_stats": 16}, er)
    chk("unique_tickers_1379", raw["ticker"].nunique() == 1379, raw["ticker"].nunique())
    chk("unique_tickers_matched_1346", df["ticker"].nunique() == 1346, df["ticker"].nunique())
    chk("three_dates", set(raw["date"].astype(str)) == {"2026-12-18", "2026-12-21", "2026-12-22"},
        raw["date"].unique())
    pref = raw["ticker"].astype(str).str.extract(r"-(26DEC\d\d)")[0].value_counts().to_dict()
    chk("ticker_dates", pref == {"26DEC18": 712, "26DEC21": 458, "26DEC22": 209}, pref)
    chk("all_side_yes", set(raw["side"].astype(str).str.lower()) == {"yes"}, raw["side"].unique())
    chk("all_sport_nba", set(df["sport"].astype(str).str.lower()) == {"nba"}, df["sport"].unique())
    chk("games_25", df["game_id"].nunique() == 25, df["game_id"].nunique())
    sm = {f"{k[0]}|{k[1]}": int(v) for k, v in df.groupby(["sport", "market"]).size().items()}
    chk("sport_market_counts", sm == {
        "nba|player_assists": 310, "nba|player_points": 318,
        "nba|player_rebounds": 350, "nba|player_threes": 368}, sm)
    chk("y_binary", set(df["y"].unique()) <= {0, 1}, df["y"].unique())
    chk("y_consistent_yes_side", bool(np.all(df["y"].astype(int) == df["settled_yes"].astype(int))), "")
    chk("ask_bounds", float(df["ask"].min()) >= 0.02 - 1e-9 and float(df["ask"].max()) <= 0.99 + 1e-9,
        (df["ask"].min(), df["ask"].max()))
    chk("model_bounds", float(df["model_p"].min()) >= 0.01 - 1e-9
        and float(df["model_p"].max()) <= 0.982807 + 1e-6,
        (df["model_p"].min(), df["model_p"].max()))
    chk("cal_p_equals_model_p", bool(np.allclose(df["cal_p"], df["model_p"])), "")

    # --- overlap checks ---
    raw_t = set(raw["ticker"].astype(str))
    excl_files = {}
    for pat in ["research/model_continuous/round_*/legs*.csv",
                "research/model_continuous/round_*/events*.csv"]:
        for p in sorted(glob.glob(str(ROOT / pat))):
            excl_files[p] = ["ticker", "ticker_ml", "ticker_sp"]
    for p, cols in excl_files.items():
        if "/round_554/" in p:
            continue
        s = ticker_set(p, cols)
        chk(f"zero_overlap_{p.split('/round_')[-1]}", len(raw_t & s) == 0, len(raw_t & s))
    for name, path, cols in [
        ("ft_log", ROOT / "research/forward_tracker/log.jsonl", None),
        ("ft_results", ROOT / "research/forward_tracker/results.jsonl", None),
        ("chalk", ROOT / "research/strategy_lab/chalk_capture/data/settled.csv", ["ticker"]),
    ]:
        if not path.exists():
            continue
        s = ticker_set(path, cols)
        chk(f"zero_overlap_{name}", len(raw_t & s) == 0, len(raw_t & s))
    # chalk settled.jsonl (jsonl)
    chalk = set()
    with open(ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl") as fh:
        for line in fh:
            try: chalk.add(str(json.loads(line)["ticker"]))
            except Exception: pass
    chk("zero_overlap_chalk_jsonl", len(raw_t & chalk) == 0, len(raw_t & chalk))

    # --- settlement rule checks ---
    props = df[df["sport"] == "nba"].copy()
    chk("props_settled_yes_is_stat_gt_line", bool(np.all(
        props["settled_yes"].astype(int) == (props["stat_value"] > props["line"]).astype(int))), "")
    chk("props_threshold_is_line_plus_half", bool(np.allclose(
        props["threshold"].astype(float), props["line"].astype(float) + 0.5)), "")
    chk("box_sources_counts", meta.get("box_sources") == {"nba_v2_box": 1137, "nba_box": 209},
        meta.get("box_sources"))
    val544 = meta.get("settlement_rule_validation_r544_nba", {})
    chk("r544_validation", val544.get("rows") == 1130 and val544.get("box_settleable") == 1126
        and val544.get("matches_y") == 1126
        and val544.get("details") == {"player_absent_from_boxscore_nonbinary_DNP_scalar": 4}, val544)
    val553 = meta.get("settlement_rule_validation_r553_nba", {})
    chk("r553_validation", val553.get("rows") == 443 and val553.get("box_settleable") == 443
        and val553.get("matches_y") == 442 and val553.get("details") == {"mismatch": 1}, val553)
    chk("meta_counts", meta.get("eligible_candidates") == 1379
        and meta.get("settled_binary_legs") == 1346 and meta.get("excluded_legs") == 33
        and meta.get("games") == 25, {k: meta.get(k) for k in
                                      ("eligible_candidates", "settled_binary_legs", "excluded_legs", "games")})

    # --- arithmetic from legs vs result.json ---
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    mp = df["model_p"].to_numpy(float)
    ov = res["overall"]["pooled"]
    chk("dm_counts", dm["dedup_legs"] == 1379 and dm["settled_binary_legs"] == 1346
        and dm["games"] == 25 and dm["dates"] == ["2026-12-18", "2026-12-21", "2026-12-22"], dm)
    chk("overall_n", ov["n"] == 1346, ov["n"])
    chk("overall_hit", abs(ov["hit"] - float(y.mean())) < 1e-6, (ov["hit"], y.mean()))
    chk("overall_mean_ask", abs(ov["mean_ask"] - float(ask.mean())) < 1e-6, (ov["mean_ask"], ask.mean()))
    chk("overall_mean_model", abs(ov["mean_p_model"] - float(mp.mean())) < 1e-6,
        (ov["mean_p_model"], mp.mean()))
    chk("overall_brier_model", abs(ov["brier_model"] - float(np.mean((mp - y) ** 2))) < 1e-6,
        (ov["brier_model"], float(np.mean((mp - y) ** 2))))
    fee = sf.kalshi_taker_fee_ceil(ask)
    roi = float(np.sum(y - ask - fee) / np.sum(ask + fee))
    chk("overall_roi_ceil", abs(ov["roi_kalshi_ceil"] - roi) < 1e-6, (ov["roi_kalshi_ceil"], roi))
    chk("by_sport_market_sum", sum(v["n"] for v in res["by_sport_market"].values()) == 1346,
        sum(v["n"] for v in res["by_sport_market"].values()))
    chk("band_sum", sum(v["n"] for v in res["by_model_p_band"].values()) == 1346,
        sum(v["n"] for v in res["by_model_p_band"].values()))

    # --- registered looks recomputed from legs CSV ---
    looks = {x["look"]: x for x in res["registered_looks"]}
    band = df[(df["model_p"] >= 0.80) & (df["model_p"] <= 0.99)]
    p_pf = np.array([sf.fbq188_fbq202_priorfit_transfer_shadow(pm, sport=sp, ask=ak)
                     for pm, sp, ak in zip(band["model_p"], band["sport"], band["ask"])], float)
    d188 = (band["y"].to_numpy() - p_pf) ** 2 - (band["y"].to_numpy() - band["model_p"].to_numpy()) ** 2
    l1 = looks["fbq188_pooled_p080_099_dBrier_vs_model"]
    chk("look1_n_equals_band", len(band) == l1["n"] == 9, (len(band), l1["n"]))
    chk("look1_effect", abs(l1["effect"] - float(d188.mean())) < 1e-6,
        (l1["effect"], float(d188.mean())))
    chk("look1_ci_brackets", l1["ci"] is not None and l1["ci"][0] < l1["effect"] < l1["ci"][1], l1["ci"])

    nba = df[df["sport"] == "nba"]
    p029_nba = sf.fbq029_shadow_calibrate(nba["model_p"].to_numpy(float), sport="nba", mode="joint")
    d029_nba = (nba["y"].to_numpy() - p029_nba) ** 2 - (nba["y"].to_numpy() - nba["model_p"].to_numpy()) ** 2
    l2 = looks["fbq029_nba_all_dBrier_vs_model"]
    chk("look2_n_1346", len(nba) == 1346 == l2["n"], (len(nba), l2["n"]))
    chk("look2_effect", abs(l2["effect"] - float(d029_nba.mean())) < 1e-6,
        (l2["effect"], float(d029_nba.mean())))
    chk("look2_ci_brackets", l2["ci"][0] < float(d029_nba.mean()) < l2["ci"][1], l2["ci"])

    p_shift = sf._sigmoid(sf._logit(nba["model_p"].to_numpy(float)) + DELTA)
    d_shift = (nba["y"].to_numpy() - p_shift) ** 2 - (nba["y"].to_numpy() - nba["model_p"].to_numpy()) ** 2
    l3 = looks["round552_nba_delta075_dBrier_vs_model"]
    chk("look3_n_1346", len(nba) == 1346 == l3["n"], (len(nba), l3["n"]))
    chk("look3_effect", abs(l3["effect"] - float(d_shift.mean())) < 1e-6,
        (l3["effect"], float(d_shift.mean())))
    chk("look3_ci_brackets", l3["ci"][0] < float(d_shift.mean()) < l3["ci"][1], l3["ci"])
    sh = res["round552_shift_dec2026_real_ask"]
    chk("shift_delta_minus_0075", sh["delta"] == DELTA, sh["delta"])
    chk("shift_overall_matches_look3",
        abs(sh["overall"]["dBrier_vs_model"] - l3["effect"]) < 1e-9, "")
    chk("shift_p_range", 0.0 < sh["p_shift_min"] < sh["p_shift_max"] < 1.0,
        (sh["p_shift_min"], sh["p_shift_max"]))

    raw_ps = [l1["raw_p"], l2["raw_p"], l3["raw_p"]]
    adj = holm(raw_ps)
    look_order = ["fbq188_pooled_p080_099_dBrier_vs_model",
                  "fbq029_nba_all_dBrier_vs_model",
                  "round552_nba_delta075_dBrier_vs_model"]
    chk("holm_matches", all(abs(looks[k]["holm_p"] - a) < 1e-6 for k, a in zip(look_order, adj)),
        (adj, [looks[k]["holm_p"] for k in look_order]))
    chk("look_effects_match_result_json",
        abs(res["fbq188_fbq202_dec2026_real_ask"]["pooled"]["dBrier_vs_model"] - l1["effect"]) < 1e-9
        and abs(res["fbq029_dec2026_real_ask"]["nba"]["dBrier_vs_model"] - l2["effect"]) < 1e-9, "")

    # descriptive / blockers
    chk("gh010_ncaab_zero_rows", res["gh010_dec2026_ncaab_real_ask"] == {},
        res["gh010_dec2026_ncaab_real_ask"])
    chk("gh008_zero_refit_flag", res["zero_refit_on_dec2026"] is True)
    chk("gh008_train_rows", res["gh008_fit_meta"]["train_rows_total"] == 223073,
        res["gh008_fit_meta"]["train_rows_total"])
    chk("nfl_desc_zero", res.get("nfl_game_lines_descriptive", {}) == {"n": 0},
        res.get("nfl_game_lines_descriptive"))
    chk("exposed_prospective_heldout_promotions",
        res["exposed_n"] == 1346 and res["prospective_n"] == 0
        and res["held_out_oos"] == 0 and res["clock_snapshots"] == 0 and res["promotions"] == 0,
        (res["exposed_n"], res["prospective_n"], res["held_out_oos"], res["promotions"]))

    # --- ledger rows ---
    rows = [json.loads(l) for l in open(LEDGER) if l.strip()]
    new_rows = [r for r in rows if r["sample_id"] == SAMPLE_ID]
    chk("ledger_new_3", len(new_rows) == 3, len(new_rows))
    chk("ledger_round_554", all(r["round"] == "554" for r in new_rows),
        [r["round"] for r in new_rows])
    chk("ledger_variants", sorted(r["variant"] for r in new_rows) == sorted(looks.keys()),
        [r["variant"] for r in new_rows])

    def ci_eq(a, b):
        if a is None or b is None:
            return a is None and b is None
        return abs(a[0] - b[0]) < 1e-12 and abs(a[1] - b[1]) < 1e-12

    def ledger_ok(r):
        lk = looks[r["variant"]]
        if lk["ci"] is None:
            return r["effect"] is None and r["ci"] is None and r["n"] == lk["n"]
        return (abs(r["effect"] - lk["effect"]) < 1e-12
                and ci_eq(r["ci"], lk["ci"]) and r["n"] == lk["n"])
    chk("ledger_values_match", all(ledger_ok(r) for r in new_rows), "")

    n_pass = sum(c["pass"] for c in checks)
    out = {"total": len(checks), "passed": n_pass, "failed": len(checks) - n_pass, "checks": checks}
    (OUT / "verification.json").write_text(json.dumps(out, indent=2) + "\n")
    print(f"verification {n_pass}/{len(checks)} PASS")
    if n_pass != len(checks):
        sys.exit(1)


if __name__ == "__main__":
    main()

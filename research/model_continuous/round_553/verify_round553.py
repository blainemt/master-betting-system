#!/usr/bin/env python3
"""Round 553 verification: independently recheck the never-scored settled
quote-log residual cohort counts (Dec 23 NBA props + Dec 24 NFL game lines),
settlement arithmetic, overlap exclusions, validation counts, registered look
values (FBQ-188 pooled, FBQ-029 NBA, round-552 delta shift) and ledger rows
from the saved legs_dec23_24_qtl_espn_residual.csv + meta + result.json."""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path("/workspace/master-betting")
sys.path.insert(0, str(ROOT))
from engine import shadow_fixes as sf  # noqa: E402

OUT = ROOT / "research/model_continuous/round_553"
LEGS = OUT / "legs_dec23_24_qtl_espn_residual.csv"
META = OUT / "legs_dec23_24_qtl_espn_residual_meta.json"
RES = OUT / "result.json"
LEDGER = ROOT / "research/model_continuous/LOOK_LEDGER.jsonl"
GRADING = ROOT / "data/raw/grading"
EXCL = {
    "r534a": (ROOT / "research/model_continuous/round_534/events_testA.csv", ["ticker"]),
    "r534b": (ROOT / "research/model_continuous/round_534/legs_testB.csv", ["ticker"]),
    "r539": (ROOT / "research/model_continuous/round_539/legs.csv", ["ticker"]),
    "r540": (ROOT / "research/model_continuous/round_540/legs_dec24.csv", ["ticker"]),
    "r544": (ROOT / "research/model_continuous/round_544/legs_residual.csv", ["ticker"]),
    "r545": (ROOT / "research/model_continuous/round_545/legs_onepoint.csv", ["ticker_ml", "ticker_sp"]),
    "r549": (ROOT / "research/model_continuous/round_549/legs_dec26.csv", ["ticker"]),
    "r550": (ROOT / "research/model_continuous/round_550/legs_dec26_qtl_residual.csv", ["ticker"]),
    "r551": (ROOT / "research/model_continuous/round_551/legs_dec25_qtl_espn_residual.csv", ["ticker"]),
    "ft_log": (ROOT / "research/forward_tracker/log.jsonl", None),
    "ft_results": (ROOT / "research/forward_tracker/results.jsonl", None),
}

SAMPLE_ID = "shadow_and_obshift_post_dec23_qtl_espn_residual_yes_2026"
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
    chk("raw_candidates_498", len(raw) == 498, len(raw))
    chk("matched_legs_459", len(df) == 459, len(df))
    chk("excluded_legs_39", int((raw["matched"] == 0).sum()) == 39,
        int((raw["matched"] == 0).sum()))
    er = raw.loc[raw["matched"] == 0, "exclude_reason"].value_counts().to_dict()
    chk("excluded_reasons", er == {
        "player_absent_from_boxscore_nonbinary_DNP_scalar": 27,
        "ambiguous_or_dnp_flag_or_empty_stats": 12}, er)
    chk("unique_tickers_498", raw["ticker"].nunique() == 498, raw["ticker"].nunique())
    chk("unique_tickers_matched_459", df["ticker"].nunique() == 459, df["ticker"].nunique())
    chk("two_dates", set(raw["date"].astype(str)) == {"2026-12-23", "2026-12-24"},
        raw["date"].unique())
    chk("all_tickers_dec23_or_dec24", all(("26DEC23" in str(t) or "26DEC24" in str(t))
                                          for t in raw["ticker"]), "")
    chk("all_side_yes", set(raw["side"].astype(str).str.lower()) == {"yes"}, raw["side"].unique())
    chk("games_16", df["game_id"].nunique() == 16, df["game_id"].nunique())
    chk("games_nba_15", df[df["sport"] == "nba"]["game_id"].nunique() == 15,
        df[df["sport"] == "nba"]["game_id"].nunique())
    chk("games_nfl_1", df[df["sport"] == "nfl"]["game_id"].nunique() == 1,
        df[df["sport"] == "nfl"]["game_id"].nunique())
    sm = {f"{k[0]}|{k[1]}": int(v) for k, v in df.groupby(["sport", "market"]).size().items()}
    chk("sport_market_counts", sm == {
        "nba|player_assists": 86, "nba|player_points": 118, "nba|player_rebounds": 105,
        "nba|player_threes": 134, "nfl|moneyline": 2, "nfl|spread": 11, "nfl|total": 3}, sm)
    chk("y_binary", set(df["y"].unique()) <= {0, 1}, df["y"].unique())
    chk("y_consistent_yes_side", bool(np.all(df["y"].astype(int) == df["settled_yes"].astype(int))), "")
    chk("ask_bounds", float(df["ask"].min()) >= 0.01 - 1e-9 and float(df["ask"].max()) <= 0.97 + 1e-9,
        (df["ask"].min(), df["ask"].max()))
    chk("model_bounds", float(df["model_p"].min()) >= 0.01 - 1e-9
        and float(df["model_p"].max()) <= 0.969994 + 1e-9,
        (df["model_p"].min(), df["model_p"].max()))
    chk("cal_p_equals_model_p", bool(np.allclose(df["cal_p"], df["model_p"])), "")

    # --- overlap checks ---
    raw_t = set(raw["ticker"].astype(str))
    for name, (path, cols) in EXCL.items():
        s = ticker_set(path, cols)
        chk(f"zero_overlap_{name}", len(raw_t & s) == 0, len(raw_t & s))

    # --- settlement rule checks ---
    props = df[df["sport"] == "nba"].copy()
    chk("props_settled_yes_is_stat_gt_line", bool(np.all(
        props["settled_yes"].astype(int) == (props["stat_value"] > props["line"]).astype(int))), "")
    chk("props_threshold_is_line_plus_half", bool(np.allclose(
        props["threshold"].astype(float), props["line"].astype(float) + 0.5)), "")
    d_nfl = json.load(open(GRADING / "espn_nfl_401873140.json"))
    comp = d_nfl["header"]["competitions"][0]
    sc = {c["team"]["abbreviation"]: float(c["score"]) for c in comp["competitors"]}
    chk("nfl_final_two_teams", set(sc.keys()) == {"PHI", "HOU"}, sc)
    nfl = df[df["sport"] == "nfl"].copy()
    ok_nfl = True
    for r in nfl.to_dict(orient="records"):
        suffix = str(r["ticker"]).split("-")[-1]
        if r["market"] == "moneyline":
            team = suffix
            exp = 1 if sc[team] > [v for k, v in sc.items() if k != team][0] else 0
        elif r["market"] == "spread":
            code = "".join(ch for ch in suffix if ch.isalpha())
            margin = sc[code] - [v for k, v in sc.items() if k != code][0]
            exp = 1 if margin > float(r["line"]) else 0
        else:
            exp = 1 if sum(sc.values()) > float(r["line"]) else 0
        if int(r["settled_yes"]) != exp:
            ok_nfl = False
    chk("nfl_settlements_match_final", ok_nfl, sc)

    val544 = meta.get("settlement_rule_validation_r544_dec23_nba", {})
    chk("r544_validation", val544.get("rows") == 634 and val544.get("espn_settleable") == 632
        and val544.get("matches_y") == 632
        and val544.get("details") == {"player_absent_from_boxscore_nonbinary_DNP_scalar": 2}, val544)
    val540 = meta.get("settlement_rule_validation_r540_dec24_nfl", {})
    chk("r540_validation", val540.get("rows") == 32 and val540.get("espn_settleable") == 32
        and val540.get("matches_y") == 32 and val540.get("details") == {}, val540)
    chk("meta_counts", meta.get("yes_candidates_eligible") == 498
        and meta.get("settled_binary_legs") == 459 and meta.get("excluded_legs") == 39
        and meta.get("games") == 16, {k: meta.get(k) for k in
                                      ("yes_candidates_eligible", "settled_binary_legs", "excluded_legs", "games")})

    # --- arithmetic from legs vs result.json ---
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    mp = df["model_p"].to_numpy(float)
    ov = res["overall"]["pooled"]
    chk("dm_counts", dm["dedup_legs"] == 498 and dm["settled_binary_legs"] == 459
        and dm["games"] == 16 and dm["dates"] == ["2026-12-23", "2026-12-24"], dm)
    chk("overall_n", ov["n"] == 459, ov["n"])
    chk("overall_hit", abs(ov["hit"] - float(y.mean())) < 1e-6, (ov["hit"], y.mean()))
    chk("overall_mean_ask", abs(ov["mean_ask"] - float(ask.mean())) < 1e-6, (ov["mean_ask"], ask.mean()))
    chk("overall_mean_model", abs(ov["mean_p_model"] - float(mp.mean())) < 1e-6,
        (ov["mean_p_model"], mp.mean()))
    chk("overall_brier_model", abs(ov["brier_model"] - float(np.mean((mp - y) ** 2))) < 1e-6,
        (ov["brier_model"], float(np.mean((mp - y) ** 2))))
    fee = sf.kalshi_taker_fee_ceil(ask)
    roi = float(np.sum(y - ask - fee) / np.sum(ask + fee))
    chk("overall_roi_ceil", abs(ov["roi_kalshi_ceil"] - roi) < 1e-6, (ov["roi_kalshi_ceil"], roi))
    chk("by_sport_market_sum", sum(v["n"] for v in res["by_sport_market"].values()) == 459,
        sum(v["n"] for v in res["by_sport_market"].values()))
    chk("band_sum", sum(v["n"] for v in res["by_model_p_band"].values()) == 459,
        sum(v["n"] for v in res["by_model_p_band"].values()))

    # --- registered looks recomputed from legs CSV ---
    looks = {x["look"]: x for x in res["registered_looks"]}
    band = df[(df["model_p"] >= 0.80) & (df["model_p"] <= 0.99)]
    p_pf = np.array([sf.fbq188_fbq202_priorfit_transfer_shadow(pm, sport=sp, ask=ak)
                     for pm, sp, ak in zip(band["model_p"], band["sport"], band["ask"])], float)
    d188 = (band["y"].to_numpy() - p_pf) ** 2 - (band["y"].to_numpy() - band["model_p"].to_numpy()) ** 2
    l1 = looks["fbq188_pooled_p080_099_dBrier_vs_model"]
    chk("look1_n_equals_band", len(band) == l1["n"] and len(band) <= 5, (len(band), l1["n"]))
    if len(band) > 0:
        chk("look1_effect", abs(l1["effect"] - float(d188.mean())) < 1e-6,
            (l1["effect"], float(d188.mean())))
    else:
        chk("look1_null", l1["effect"] is None and l1["ci"] is None, l1)
    if l1["ci"] is None:
        chk("look1_ci_rawp_null", l1["raw_p"] is None, l1["raw_p"])
    else:
        chk("look1_ci_brackets", l1["ci"][0] < l1["effect"] < l1["ci"][1], l1["ci"])

    nba = df[df["sport"] == "nba"]
    p029_nba = sf.fbq029_shadow_calibrate(nba["model_p"].to_numpy(float), sport="nba", mode="joint")
    d029_nba = (nba["y"].to_numpy() - p029_nba) ** 2 - (nba["y"].to_numpy() - nba["model_p"].to_numpy()) ** 2
    l2 = looks["fbq029_nba_all_dBrier_vs_model"]
    chk("look2_n_443", len(nba) == 443 == l2["n"], (len(nba), l2["n"]))
    chk("look2_effect", abs(l2["effect"] - float(d029_nba.mean())) < 1e-6,
        (l2["effect"], float(d029_nba.mean())))
    chk("look2_ci_brackets", l2["ci"][0] < float(d029_nba.mean()) < l2["ci"][1], l2["ci"])

    p_shift = sf._sigmoid(sf._logit(nba["model_p"].to_numpy(float)) + DELTA)
    d_shift = (nba["y"].to_numpy() - p_shift) ** 2 - (nba["y"].to_numpy() - nba["model_p"].to_numpy()) ** 2
    l3 = looks["round552_nba_delta075_dBrier_vs_model"]
    chk("look3_n_443", len(nba) == 443 == l3["n"], (len(nba), l3["n"]))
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
        (len(band) == 0 or abs(res["fbq188_fbq202_dec2026_real_ask"]["pooled"]["dBrier_vs_model"] - l1["effect"]) < 1e-9)
        and abs(res["fbq029_dec2026_real_ask"]["nba"]["dBrier_vs_model"] - l2["effect"]) < 1e-9, "")

    # descriptive / blockers
    chk("gh010_ncaab_zero_rows", res["gh010_dec2026_ncaab_real_ask"] == {},
        res["gh010_dec2026_ncaab_real_ask"])
    chk("gh008_zero_refit_flag", res["zero_refit_on_dec2026"] is True)
    chk("gh008_train_rows", res["gh008_fit_meta"]["train_rows_total"] == 223073,
        res["gh008_fit_meta"]["train_rows_total"])
    nfl_desc = res.get("nfl_game_lines_descriptive", {})
    chk("nfl_desc_present", set(nfl_desc.keys()) == {"moneyline", "spread", "total"},
        list(nfl_desc.keys()))
    chk("nfl_desc_counts", nfl_desc.get("moneyline", {}).get("n") == 2
        and nfl_desc.get("spread", {}).get("n") == 11
        and nfl_desc.get("total", {}).get("n") == 3,
        {k: v.get("n") for k, v in nfl_desc.items()})
    chk("exposed_prospective_heldout_promotions",
        res["exposed_n"] == 459 and res["prospective_n"] == 0
        and res["held_out_oos"] == 0 and res["clock_snapshots"] == 0 and res["promotions"] == 0,
        (res["exposed_n"], res["prospective_n"], res["held_out_oos"], res["promotions"]))

    # --- ledger rows ---
    rows = [json.loads(l) for l in open(LEDGER) if l.strip()]
    new_rows = [r for r in rows if r["sample_id"] == SAMPLE_ID]
    chk("ledger_new_3", len(new_rows) == 3, len(new_rows))
    chk("ledger_round_553", all(r["round"] == "553" for r in new_rows),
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

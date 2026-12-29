#!/usr/bin/env python3
"""Round 551 verification: independently recheck the residual Dec 25 PT
quote-log ESPN-settled cohort counts, settlement arithmetic, registered look
values, NFL game-line settlements, overlap exclusions and ledger rows from the
saved legs_dec25_qtl_espn_residual.csv + result.json."""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path("/workspace/master-betting")
sys.path.insert(0, str(ROOT))
from engine import shadow_fixes as sf  # noqa: E402

OUT = ROOT / "research/model_continuous/round_551"
LEGS = OUT / "legs_dec25_qtl_espn_residual.csv"
META = OUT / "legs_dec25_qtl_espn_residual_meta.json"
RES = OUT / "result.json"
LEDGER = ROOT / "research/model_continuous/LOOK_LEDGER.jsonl"
R539_LEGS = ROOT / "research/model_continuous/round_539/legs.csv"
R534A = ROOT / "research/model_continuous/round_534/events_testA.csv"
R534B = ROOT / "research/model_continuous/round_534/legs_testB.csv"
R544 = ROOT / "research/model_continuous/round_544/legs_residual.csv"
R545 = ROOT / "research/model_continuous/round_545/legs_onepoint.csv"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
GRADING = ROOT / "data/raw/grading"

SAMPLE_ID = "shadow_fixes_post_dec25_qtl_espn_residual_yes_2026"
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
    meta = json.load(open(META))
    res = json.load(open(RES))
    dm = res["data_meta"]
    df = raw[raw["matched"] == 1].copy()
    for c in ("ask", "model_p", "y", "line", "stat_value", "cal_p"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["ask", "model_p", "y", "cal_p"]).copy()

    # --- cohort checks ---
    chk("raw_candidates_211", len(raw) == 211, len(raw))
    chk("matched_legs_201", len(df) == 201, len(df))
    chk("excluded_legs_10", int((raw["matched"] == 0).sum()) == 10,
        int((raw["matched"] == 0).sum()))
    er = raw.loc[raw["matched"] == 0, "exclude_reason"].value_counts().to_dict()
    chk("excluded_reasons", er == {
        "player_absent_from_boxscore_nonbinary_DNP_scalar": 6,
        "ambiguous_or_dnp_flag_or_empty_stats": 4}, er)
    chk("unique_tickers_211", raw["ticker"].nunique() == 211, raw["ticker"].nunique())
    chk("unique_tickers_matched_201", df["ticker"].nunique() == 201, df["ticker"].nunique())
    chk("single_date_dec25", set(raw["date"].astype(str)) == {"2026-12-25"}, raw["date"].unique())
    chk("all_tickers_26DEC25", all("26DEC25" in str(t) for t in raw["ticker"]), "")
    chk("all_side_yes", set(raw["side"].astype(str).str.lower()) == {"yes"}, raw["side"].unique())
    chk("games_8", df["game_id"].nunique() == 8, df["game_id"].nunique())
    chk("games_nba_5", df[df["sport"] == "nba"]["game_id"].nunique() == 5,
        df[df["sport"] == "nba"]["game_id"].nunique())
    chk("games_nfl_3", df[df["sport"] == "nfl"]["game_id"].nunique() == 3,
        df[df["sport"] == "nfl"]["game_id"].nunique())
    sm = {f"{k[0]}|{k[1]}": int(v) for k, v in df.groupby(["sport", "market"]).size().items()}
    chk("sport_market_counts", sm == {
        "nba|player_assists": 27, "nba|player_points": 42, "nba|player_rebounds": 36,
        "nba|player_threes": 43, "nfl|moneyline": 6, "nfl|spread": 32, "nfl|total": 15}, sm)
    chk("y_binary", set(df["y"].unique()) <= {0, 1}, df["y"].unique())
    chk("settled_yes_binary", set(df["settled_yes"].astype(int).unique()) <= {0, 1},
        df["settled_yes"].unique())
    chk("y_consistent_yes_side", bool(np.all(df["y"].astype(int) == df["settled_yes"].astype(int))), "")
    chk("ask_bounds", float(df["ask"].min()) >= 0.02 - 1e-9 and float(df["ask"].max()) <= 0.98 + 1e-9,
        (df["ask"].min(), df["ask"].max()))
    chk("model_bounds", float(df["model_p"].min()) >= 0.01 - 1e-9 and float(df["model_p"].max()) <= 0.971925 + 1e-9,
        (df["model_p"].min(), df["model_p"].max()))
    chk("cal_p_equals_model_p", bool(np.allclose(df["cal_p"], df["model_p"])), "")

    # --- overlap checks ---
    raw_t = set(raw["ticker"].astype(str))
    r539 = pd.read_csv(R539_LEGS)
    chk("zero_overlap_r539", len(raw_t & set(r539["ticker"].astype(str))) == 0,
        len(raw_t & set(r539["ticker"].astype(str))))
    chk("zero_overlap_r534a", len(raw_t & set(pd.read_csv(R534A, usecols=["ticker"])["ticker"].astype(str))) == 0, "")
    chk("zero_overlap_r534b", len(raw_t & set(pd.read_csv(R534B, usecols=["ticker"])["ticker"].astype(str))) == 0, "")
    chk("zero_overlap_r544", len(raw_t & set(pd.read_csv(R544, usecols=["ticker"])["ticker"].astype(str))) == 0, "")
    r545_raw = pd.read_csv(R545)
    r545 = set()
    for col in ("ticker_ml", "ticker_sp"):
        if col in r545_raw.columns:
            r545 |= set(r545_raw[col].dropna().astype(str))
    chk("zero_overlap_r545", len(raw_t & r545) == 0, len(raw_t & r545))
    ft = set()
    with open(FT_RESULTS) as fh:
        for line in fh:
            if "26DEC25" in line:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if o.get("ticker"):
                    ft.add(str(o["ticker"]))
    chk("zero_overlap_ft_26dec25", len(raw_t & ft) == 0, len(raw_t & ft))
    chk("ft_tickers_741", len(ft) == 741, len(ft))

    # --- settlement rule checks ---
    props = df[df["sport"] == "nba"].copy()
    chk("props_settled_yes_is_stat_gt_line", bool(np.all(
        props["settled_yes"].astype(int) == (props["stat_value"] > props["line"]).astype(int))), "")
    chk("props_threshold_is_line_plus_half", bool(np.allclose(
        props["threshold"].astype(float), props["line"].astype(float) + 0.5)), "")
    def finals(gid):
        d = json.load(open(GRADING / f"espn_nfl_{gid}.json"))
        comp = d["header"]["competitions"][0]
        return {c["team"]["abbreviation"]: float(c["score"]) for c in comp["competitors"]}
    f141, f142, f143 = finals("401873141"), finals("401873142"), finals("401873143")
    chk("nfl_finals_match",
        f141 == {"CHI": 21.0, "GB": 19.0} and f142 == {"DEN": 20.0, "BUF": 24.0}
        and f143 == {"SEA": 20.0, "LAR": 13.0}, (f141, f142, f143))
    nfl = df[df["sport"] == "nfl"].copy()
    tm = {"WAS": "WSH"}
    ok_nfl = True
    for r in nfl.to_dict(orient="records"):
        sc = {"401873141": f141, "401873142": f142, "401873143": f143}[str(r["game_id"])]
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
    val = meta.get("settlement_rule_validation_r539", {})
    chk("r539_validation_269_269",
        val.get("r539_rows") == 269 and val.get("espn_settleable") == 269
        and val.get("matches_r539_y") == 269 and val.get("details") == {}, val)

    # --- arithmetic from legs vs result.json ---
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    mp = df["model_p"].to_numpy(float)
    ov = res["overall"]["pooled"]
    chk("meta_counts_match",
        dm["dedup_legs"] == 211 and dm["settled_binary_legs"] == 201
        and dm["games"] == 8 and dm["dates"] == ["2026-12-25"], dm)
    chk("overall_n", ov["n"] == 201, ov["n"])
    chk("overall_hit", abs(ov["hit"] - float(y.mean())) < 1e-6, (ov["hit"], y.mean()))
    chk("overall_mean_ask", abs(ov["mean_ask"] - float(ask.mean())) < 1e-6, (ov["mean_ask"], ask.mean()))
    chk("overall_mean_model", abs(ov["mean_p_model"] - float(mp.mean())) < 1e-6,
        (ov["mean_p_model"], mp.mean()))
    chk("overall_brier_model", abs(ov["brier_model"] - float(np.mean((mp - y) ** 2))) < 1e-6,
        (ov["brier_model"], float(np.mean((mp - y) ** 2))))
    fee = sf.kalshi_taker_fee_ceil(ask)
    roi = float(np.sum(y - ask - fee) / np.sum(ask + fee))
    chk("overall_roi_ceil", abs(ov["roi_kalshi_ceil"] - roi) < 1e-6, (ov["roi_kalshi_ceil"], roi))
    chk("by_sport_market_sum", sum(v["n"] for v in res["by_sport_market"].values()) == 201,
        sum(v["n"] for v in res["by_sport_market"].values()))
    chk("band_sum", sum(v["n"] for v in res["by_model_p_band"].values()) == 201,
        sum(v["n"] for v in res["by_model_p_band"].values()))

    # --- registered looks recomputed from legs CSV ---
    looks = {x["look"]: x for x in res["registered_looks"]}
    band = df[(df["model_p"] >= 0.80) & (df["model_p"] <= 0.99)]
    p_pf = np.array([sf.fbq188_fbq202_priorfit_transfer_shadow(pm, sport=sp, ask=ak)
                     for pm, sp, ak in zip(band["model_p"], band["sport"], band["ask"])], float)
    d188 = (band["y"].to_numpy() - p_pf) ** 2 - (band["y"].to_numpy() - band["model_p"].to_numpy()) ** 2
    l1 = looks["fbq188_pooled_p080_099_dBrier_vs_model"]
    chk("look1_n_1", len(band) == 1 == l1["n"], (len(band), l1["n"]))
    chk("look1_effect", abs(l1["effect"] - float(d188.mean())) < 1e-6, (l1["effect"], float(d188.mean())))
    chk("look1_ci_rawp_null", l1["ci"] is None and l1["raw_p"] is None, (l1["ci"], l1["raw_p"]))

    nba = df[df["sport"] == "nba"]
    p029_nba = sf.fbq029_shadow_calibrate(nba["model_p"].to_numpy(float), sport="nba", mode="joint")
    d029_nba = (nba["y"].to_numpy() - p029_nba) ** 2 - (nba["y"].to_numpy() - nba["model_p"].to_numpy()) ** 2
    l2 = looks["fbq029_nba_all_dBrier_vs_model"]
    chk("look2_n_148", len(nba) == 148 == l2["n"], (len(nba), l2["n"]))
    chk("look2_effect", abs(l2["effect"] - float(d029_nba.mean())) < 1e-6,
        (l2["effect"], float(d029_nba.mean())))
    chk("look2_ci_brackets", l2["ci"][0] < float(d029_nba.mean()) < l2["ci"][1], l2["ci"])

    nfl_s = df[df["sport"] == "nfl"]
    p029_nfl = sf.fbq029_shadow_calibrate(nfl_s["model_p"].to_numpy(float), sport="nfl", mode="joint")
    d029_nfl = (nfl_s["y"].to_numpy() - p029_nfl) ** 2 - (nfl_s["y"].to_numpy() - nfl_s["model_p"].to_numpy()) ** 2
    l3 = looks["fbq029_nfl_all_dBrier_vs_model"]
    chk("look3_n_53", len(nfl_s) == 53 == l3["n"], (len(nfl_s), l3["n"]))
    chk("look3_effect", abs(l3["effect"] - float(d029_nfl.mean())) < 1e-6,
        (l3["effect"], float(d029_nfl.mean())))
    chk("look3_ci_rawp_null_3clusters", l3["ci"] is None and l3["raw_p"] is None, (l3["ci"], l3["raw_p"]))

    # Holm consistency
    raw_ps = [l1["raw_p"], l2["raw_p"], l3["raw_p"]]
    adj = holm(raw_ps)
    look_order = ["fbq188_pooled_p080_099_dBrier_vs_model", "fbq029_nba_all_dBrier_vs_model",
                  "fbq029_nfl_all_dBrier_vs_model"]
    chk("holm_matches", all(abs(looks[k]["holm_p"] - a) < 1e-6 for k, a in zip(look_order, adj)),
        (adj, [looks[k]["holm_p"] for k in look_order]))
    chk("look_effects_match_result_json",
        abs(res["fbq188_fbq202_dec2026_real_ask"]["pooled"]["dBrier_vs_model"] - l1["effect"]) < 1e-9
        and abs(res["fbq029_dec2026_real_ask"]["nba"]["dBrier_vs_model"] - l2["effect"]) < 1e-9
        and abs(res["fbq029_dec2026_real_ask"]["nfl"]["dBrier_vs_model"] - l3["effect"]) < 1e-9, "")

    # descriptive / blockers
    chk("gh010_ncaab_zero_rows", res["gh010_dec2026_ncaab_real_ask"] == {}, res["gh010_dec2026_ncaab_real_ask"])
    chk("gh008_zero_refit_flag", res["zero_refit_on_dec2026"] is True)
    chk("gh008_train_rows", res["gh008_fit_meta"]["train_rows_total"] == 223073,
        res["gh008_fit_meta"]["train_rows_total"])
    nfl_desc = res.get("nfl_game_lines_descriptive", {})
    chk("nfl_desc_present", set(nfl_desc.keys()) == {"moneyline", "spread", "total"},
        list(nfl_desc.keys()))
    chk("nfl_desc_counts", nfl_desc.get("moneyline", {}).get("n") == 6
        and nfl_desc.get("spread", {}).get("n") == 32
        and nfl_desc.get("total", {}).get("n") == 15,
        {k: v.get("n") for k, v in nfl_desc.items()})
    chk("exposed_prospective_heldout_promotions",
        res["exposed_n"] == 201 and res["prospective_n"] == 0
        and res["held_out_oos"] == 0 and res["clock_snapshots"] == 0 and res["promotions"] == 0,
        (res["exposed_n"], res["prospective_n"], res["held_out_oos"], res["promotions"]))

    # --- ledger rows ---
    rows = [json.loads(l) for l in open(LEDGER) if l.strip()]
    new_rows = [r for r in rows if r["sample_id"] == SAMPLE_ID]
    chk("ledger_new_3", len(new_rows) == 3, len(new_rows))
    chk("ledger_round_551", all(r["round"] == "551" for r in new_rows),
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

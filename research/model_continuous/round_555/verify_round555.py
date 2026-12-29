#!/usr/bin/env python3
"""Round 555 verification: independently recheck the never-scored settled
quote-log residual cohort counts (Dec 18/19/21/22/23 2026 PT NCAAB + NFL game
lines), settlement arithmetic, overlap exclusions, validation counts,
registered look values (GH-010 NCAAB, FBQ-029 NCAAB, FBQ-188 pooled 80-99%)
and ledger rows from the saved legs CSV + meta + result.json."""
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

OUT = ROOT / "research/model_continuous/round_555"
LEGS = OUT / "legs_dec18_19_21_22_23_qtl_ncaab_nfl_residual.csv"
META = OUT / "legs_dec18_19_21_22_23_qtl_ncaab_nfl_residual_meta.json"
RES = OUT / "result.json"
LEDGER = ROOT / "research/model_continuous/LOOK_LEDGER.jsonl"
SAMPLE_ID = "shadow_fixes_post_dec18_qtl_ncaab_nfl_residual_yes_2026"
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
    chk("raw_candidates_1354", len(raw) == 1354, len(raw))
    chk("matched_legs_1255", len(df) == 1255, len(df))
    chk("excluded_legs_99", int((raw["matched"] == 0).sum()) == 99, int((raw["matched"] == 0).sum()))
    er = raw.loc[raw["matched"] == 0, "exclude_reason"].value_counts().to_dict()
    chk("excluded_reasons", er == {"nhl_no_player_box_source_on_disk": 99}, er)
    chk("unique_tickers_1354", raw["ticker"].nunique() == 1354, raw["ticker"].nunique())
    chk("unique_tickers_matched_1255", df["ticker"].nunique() == 1255, df["ticker"].nunique())
    chk("five_dates", set(df["date"].astype(str)) == {
        "2026-12-18", "2026-12-19", "2026-12-21", "2026-12-22", "2026-12-23"},
        df["date"].unique())
    chk("all_side_yes", set(raw["side"].astype(str).str.lower()) == {"yes"}, raw["side"].unique())
    chk("sports_ncaab_nfl", set(df["sport"].astype(str).str.lower()) == {"ncaab", "nfl"}, df["sport"].unique())
    chk("games_202", df["game_id"].nunique() == 202, df["game_id"].nunique())
    chk("ncaab_games_199", df[df["sport"] == "ncaab"]["game_id"].nunique() == 199,
        df[df["sport"] == "ncaab"]["game_id"].nunique())
    chk("nfl_games_3", df[df["sport"] == "nfl"]["game_id"].nunique() == 3,
        df[df["sport"] == "nfl"]["game_id"].nunique())
    sm = {f"{k[0]}|{k[1]}": int(v) for k, v in df.groupby(["sport", "market"]).size().items()}
    chk("sport_market_counts", sm == {
        "ncaab|moneyline": 233, "ncaab|spread": 333, "ncaab|total": 565,
        "nfl|moneyline": 6, "nfl|spread": 68, "nfl|total": 50}, sm)
    chk("y_binary", set(df["y"].unique()) <= {0, 1}, df["y"].unique())
    chk("y_consistent_yes_side", bool(np.all(df["y"].astype(int) == df["settled_yes"].astype(int))), "")
    chk("ask_bounds", float(df["ask"].min()) >= 0.01 - 1e-9 and float(df["ask"].max()) <= 0.99 + 1e-9,
        (df["ask"].min(), df["ask"].max()))
    chk("model_bounds", float(df["model_p"].min()) >= 0.01 - 1e-9
        and float(df["model_p"].max()) <= 0.99 + 1e-6,
        (df["model_p"].min(), df["model_p"].max()))
    chk("cal_p_equals_model_p", bool(np.allclose(df["cal_p"], df["model_p"])), "")

    # --- settlement arithmetic per market ---
    nc = df[df["sport"] == "ncaab"].copy()
    chk("ncaab_spread_gt_line", bool(np.all(
        nc[nc["market"] == "spread"]["settled_yes"].astype(int) ==
        (nc[nc["market"] == "spread"]["stat_value"] > nc[nc["market"] == "spread"]["line"]).astype(int))), "")
    chk("ncaab_total_gt_line", bool(np.all(
        nc[nc["market"] == "total"]["settled_yes"].astype(int) ==
        (nc[nc["market"] == "total"]["stat_value"] > nc[nc["market"] == "total"]["line"]).astype(int))), "")
    nf = df[df["sport"] == "nfl"].copy()
    chk("nfl_spread_gt_line", bool(np.all(
        nf[nf["market"] == "spread"]["settled_yes"].astype(int) ==
        (nf[nf["market"] == "spread"]["stat_value"] > nf[nf["market"] == "spread"]["line"]).astype(int))), "")
    chk("nfl_total_gt_line", bool(np.all(
        nf[nf["market"] == "total"]["settled_yes"].astype(int) ==
        (nf[nf["market"] == "total"]["stat_value"] > nf[nf["market"] == "total"]["line"]).astype(int))), "")

    # --- overlap checks ---
    raw_t = set(raw["ticker"].astype(str))
    for pat in ["research/model_continuous/round_*/legs*.csv",
                "research/model_continuous/round_*/events*.csv"]:
        for p in sorted(glob.glob(str(ROOT / pat))):
            if "/round_555/" in p:
                continue
            d = pd.read_csv(p)
            s = set()
            for c in ("ticker", "ticker_ml", "ticker_sp"):
                if c in d.columns:
                    s |= set(d[c].dropna().astype(str))
            chk(f"zero_overlap_{p.split('/round_')[-1]}", len(raw_t & s) == 0, len(raw_t & s))
    for name, path in [("ft_log", ROOT / "research/forward_tracker/log.jsonl"),
                       ("ft_results", ROOT / "research/forward_tracker/results.jsonl"),
                       ("chalk", ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl")]:
        s = set()
        with open(path) as fh:
            for line in fh:
                if '"ticker"' in line:
                    try:
                        s.add(str(json.loads(line)["ticker"]))
                    except Exception:
                        pass
        chk(f"zero_overlap_{name}", len(raw_t & s) == 0, len(raw_t & s))

    # --- validation counts ---
    val = meta["settlement_rule_validation"]
    chk("val_r544_ncaab", val["r544_ncaab"]["rows"] == 153 and val["r544_ncaab"]["settleable"] == 153
        and val["r544_ncaab"]["matches_y"] == 153 and val["r544_ncaab"]["details"] == {},
        val["r544_ncaab"])
    chk("val_r544_nfl", val["r544_nfl"]["rows"] == 16 and val["r544_nfl"]["matches_y"] == 16
        and val["r544_nfl"]["details"] == {}, val["r544_nfl"])
    chk("val_r540_nfl", val["r540_nfl"]["rows"] == 32 and val["r540_nfl"]["matches_y"] == 32
        and val["r540_nfl"]["details"] == {}, val["r540_nfl"])
    chk("val_r551_nfl", val["r551_nfl"]["rows"] == 53 and val["r551_nfl"]["matches_y"] == 53
        and val["r551_nfl"]["details"] == {}, val["r551_nfl"])
    chk("val_r553_nfl", val["r553_nfl"]["rows"] == 16 and val["r553_nfl"]["matches_y"] == 16
        and val["r553_nfl"]["details"] == {}, val["r553_nfl"])
    chk("meta_counts", meta.get("candidates_all_sports") == 1354
        and meta.get("settled_binary_legs") == 1255 and meta.get("excluded_legs") == 99
        and meta.get("games") == 202 and meta.get("overlap_with_scored_union") == 0,
        {k: meta.get(k) for k in ("candidates_all_sports", "settled_binary_legs",
                                  "excluded_legs", "games", "overlap_with_scored_union")})

    # --- arithmetic from legs vs result.json ---
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    mp = df["model_p"].to_numpy(float)
    ov = res["overall"]["pooled"]
    chk("dm_counts", dm["dedup_legs"] == 1354 and dm["settled_binary_legs"] == 1255
        and dm["games"] == 202 and dm["dates"] == [
            "2026-12-18", "2026-12-19", "2026-12-21", "2026-12-22", "2026-12-23"], dm)
    chk("overall_n", ov["n"] == 1255, ov["n"])
    chk("overall_hit", abs(ov["hit"] - float(y.mean())) < 1e-6, (ov["hit"], y.mean()))
    chk("overall_mean_ask", abs(ov["mean_ask"] - float(ask.mean())) < 1e-6, (ov["mean_ask"], ask.mean()))
    chk("overall_mean_model", abs(ov["mean_p_model"] - float(mp.mean())) < 1e-6,
        (ov["mean_p_model"], mp.mean()))
    chk("overall_brier_model", abs(ov["brier_model"] - float(np.mean((mp - y) ** 2))) < 1e-6,
        (ov["brier_model"], float(np.mean((mp - y) ** 2))))
    fee = sf.kalshi_taker_fee_ceil(ask)
    roi = float(np.sum(y - ask - fee) / np.sum(ask + fee))
    chk("overall_roi_ceil", abs(ov["roi_kalshi_ceil"] - roi) < 1e-6, (ov["roi_kalshi_ceil"], roi))
    chk("by_sport_market_sum", sum(v["n"] for v in res["by_sport_market"].values()) == 1255,
        sum(v["n"] for v in res["by_sport_market"].values()))
    chk("band_sum", sum(v["n"] for v in res["by_model_p_band"].values()) == 1255,
        sum(v["n"] for v in res["by_model_p_band"].values()))
    chk("by_date_sum", sum(v["n"] for v in res["by_date"].values()) == 1255,
        sum(v["n"] for v in res["by_date"].values()))
    chk("nfl_desc_sum", sum(v.get("n", 0) for v in res["nfl_game_lines_descriptive"].values()) == 124,
        sum(v.get("n", 0) for v in res["nfl_game_lines_descriptive"].values()))

    # --- registered looks recomputed from legs CSV ---
    looks = {x["look"]: x for x in res["registered_looks"]}
    p_gh010 = np.array([sf.gh010_ncaab_zero_refit_shadow(pm, market=mk, ask=ak)
                        for pm, mk, ak in zip(nc["model_p"], nc["market"], nc["ask"])], float)
    d010 = (nc["y"].to_numpy() - p_gh010) ** 2 - (nc["y"].to_numpy() - nc["model_p"].to_numpy()) ** 2
    l1 = looks["gh010_ncaab_all_dBrier_vs_model"]
    chk("look1_n_1131", len(nc) == 1131 == l1["n"], (len(nc), l1["n"]))
    chk("look1_effect", abs(l1["effect"] - float(d010.mean())) < 1e-6,
        (l1["effect"], float(d010.mean())))
    chk("look1_ci_brackets", l1["ci"] is not None and l1["ci"][0] < l1["effect"] < l1["ci"][1], l1["ci"])

    p029 = sf.fbq029_shadow_calibrate(nc["model_p"].to_numpy(float), sport="ncaab", mode="joint")
    d029 = (nc["y"].to_numpy() - p029) ** 2 - (nc["y"].to_numpy() - nc["model_p"].to_numpy()) ** 2
    l2 = looks["fbq029_ncaab_all_dBrier_vs_model"]
    chk("look2_n_1131", len(nc) == 1131 == l2["n"], (len(nc), l2["n"]))
    chk("look2_effect", abs(l2["effect"] - float(d029.mean())) < 1e-6,
        (l2["effect"], float(d029.mean())))
    chk("look2_ci_brackets", l2["ci"] is not None and l2["ci"][0] < l2["effect"] < l2["ci"][1], l2["ci"])

    band = df[(df["model_p"] >= 0.80) & (df["model_p"] <= 0.99)]
    p_pf = np.array([sf.fbq188_fbq202_priorfit_transfer_shadow(pm, sport=sp, ask=ak)
                     for pm, sp, ak in zip(band["model_p"], band["sport"], band["ask"])], float)
    d188 = (band["y"].to_numpy() - p_pf) ** 2 - (band["y"].to_numpy() - band["model_p"].to_numpy()) ** 2
    l3 = looks["fbq188_pooled_p080_099_dBrier_vs_model"]
    chk("look3_n_10", len(band) == 10 == l3["n"], (len(band), l3["n"]))
    chk("look3_band_games_lt5", band["game_id"].nunique() < 5, band["game_id"].nunique())
    chk("look3_effect", abs(l3["effect"] - float(d188.mean())) < 1e-6,
        (l3["effect"], float(d188.mean())))
    chk("look3_ci_undefined_as_registered", l3["ci"] is None and l3["raw_p"] is None, (l3["ci"], l3["raw_p"]))

    raw_ps = [l1["raw_p"], l2["raw_p"], l3["raw_p"]]
    adj = holm(raw_ps)
    look_order = ["gh010_ncaab_all_dBrier_vs_model",
                  "fbq029_ncaab_all_dBrier_vs_model",
                  "fbq188_pooled_p080_099_dBrier_vs_model"]
    chk("holm_matches", all(abs(looks[k]["holm_p"] - a) < 1e-6 for k, a in zip(look_order, adj)),
        (adj, [looks[k]["holm_p"] for k in look_order]))
    chk("look_effects_match_result_json",
        abs(res["gh010_ncaab_real_ask"]["all"]["dBrier_vs_model"] - l1["effect"]) < 1e-9
        and abs(res["fbq029_real_ask"]["ncaab"]["dBrier_vs_model"] - l2["effect"]) < 1e-9
        and abs(res["fbq188_fbq202_real_ask"]["pooled"]["dBrier_vs_model"] - l3["effect"]) < 1e-9, "")

    f191 = res["fbq191_adverse_selection_veto"]
    chk("fbq191_partition", all(f191[sp]["n_kept"] + f191[sp]["n_vetoed"] == f191[sp]["n_total"]
                                for sp in f191) and f191["pooled"]["n_total"] == 1255, "")
    chk("gh010_zero_refit_flag", res["zero_refit_on_dec2026"] is True)
    chk("exposed_prospective_heldout_promotions",
        res["exposed_n"] == 1255 and res["prospective_n"] == 0
        and res["held_out_oos"] == 0 and res["clock_snapshots"] == 0 and res["promotions"] == 0,
        (res["exposed_n"], res["prospective_n"], res["held_out_oos"], res["promotions"]))

    # --- ledger rows ---
    rows = [json.loads(l) for l in open(LEDGER) if l.strip()]
    new_rows = [r for r in rows if r["sample_id"] == SAMPLE_ID]
    chk("ledger_new_3", len(new_rows) == 3, len(new_rows))
    chk("ledger_round_555", all(r["round"] == "555" for r in new_rows), [r["round"] for r in new_rows])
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

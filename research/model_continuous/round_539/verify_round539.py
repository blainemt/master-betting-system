#!/usr/bin/env python3
"""Round 539 verification: independently recheck cohort counts, exclusions, arithmetic,
registered look values, and ledger rows from saved legs.csv + result.json."""
from __future__ import annotations
import json
import pathlib
import sys
import numpy as np
import pandas as pd

ROOT = pathlib.Path("/workspace/master-betting")
sys.path.insert(0, str(ROOT))
from engine import shadow_fixes as sf  # noqa: E402

OUT = ROOT / "research/model_continuous/round_539"
LEGS = OUT / "legs.csv"
RES = OUT / "result.json"
LEDGER = ROOT / "research/model_continuous/LOOK_LEDGER.jsonl"
NBA_BASE = ROOT / "research/freebuff_runs/fs_nba_base.parquet"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
R534_A = ROOT / "research/model_continuous/round_534/events_testA.csv"
R534_B = ROOT / "research/model_continuous/round_534/legs_testB.csv"

checks = []


def chk(name, cond, detail=""):
    checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})
    if not cond:
        print("FAIL", name, detail)


def main():
    df = pd.read_csv(LEGS)
    res = json.load(open(RES))
    void_res = json.load(open(OUT / "result_bothsides_void.json"))
    meta = res["data_meta"]

    # cohort checks
    chk("n_legs_269", len(df) == 269, len(df))
    chk("unique_tickers_269", df["ticker"].nunique() == 269, df["ticker"].nunique())
    chk("games_8", df["group"].nunique() == 8, df["group"].nunique())
    chk("single_date", set(df["date"].astype(str)) == {"2026-12-25"}, df["date"].unique())
    chk("all_yes_side", set(df["side"].astype(str)) == {"yes"}, df["side"].unique())
    chk("sport_counts", df["sport"].value_counts().to_dict() == {"nba": 184, "nfl": 85},
        df["sport"].value_counts().to_dict())
    chk("market_counts", df["market"].value_counts().to_dict() ==
        {"player_threes": 66, "player_assists": 48, "spread": 43, "total": 42,
         "player_rebounds": 41, "player_points": 29}, df["market"].value_counts().to_dict())
    chk("y_binary", set(df["y"].unique()) <= {0, 1}, df["y"].unique())
    chk("asks_bounds", float(df["ask"].min()) >= 0.02 and float(df["ask"].max()) <= 0.99,
        (df["ask"].min(), df["ask"].max()))
    chk("model_bounds", float(df["model_p"].min()) >= 0.01 and float(df["model_p"].max()) <= 0.99,
        (df["model_p"].min(), df["model_p"].max()))
    chk("minutes_positive", float(df["minutes_to_tip"].min()) > 0, df["minutes_to_tip"].min())

    # overlap / exclusion checks
    ft = set()
    for line in open(FT_RESULTS):
        if "26DEC25" in line:
            try:
                r = json.loads(line)
                if r.get("ticker"):
                    ft.add(str(r["ticker"]))
            except Exception:
                pass
    e = pd.read_csv(R534_A)
    b = pd.read_csv(R534_B)
    r534 = set(e["ticker"].astype(str)) | set(b["ticker"].astype(str))
    tick = set(df["ticker"].astype(str))
    chk("zero_overlap_ft_dec25", len(tick & ft) == 0, len(tick & ft))
    chk("zero_overlap_r534", len(tick & r534) == 0, len(tick & r534))
    chk("all_tickers_26DEC25", all("26DEC25" in t for t in tick), len(tick))

    # arithmetic from legs.csv vs result.json
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    mp = df["model_p"].to_numpy(float)
    ov = res["overall"]
    chk("overall_n", ov["n"] == 269)
    chk("overall_hit", abs(ov["hit"] - float(y.mean())) < 1e-6, (ov["hit"], y.mean()))
    chk("overall_mean_ask", abs(ov["mean_ask"] - float(ask.mean())) < 1e-6, (ov["mean_ask"], ask.mean()))
    chk("overall_mean_p", abs(ov["mean_p_model"] - float(mp.mean())) < 1e-6, (ov["mean_p_model"], mp.mean()))
    chk("overall_brier_model", abs(ov["brier_model"] - float(np.mean((mp - y) ** 2))) < 1e-6)
    fee = sf.kalshi_taker_fee_ceil(ask)
    roi = float(np.sum(y - ask - fee) / np.sum(ask + fee))
    chk("overall_roi_ceil", abs(ov["roi_kalshi_ceil"] - roi) < 1e-6, (ov["roi_kalshi_ceil"], roi))
    chk("by_sport_sum", sum(v["n"] for v in res["by_sport"].values()) == 269)
    chk("by_market_sum", sum(v["n"] for v in res["by_market"].values()) == 269)

    # looks recomputed from legs.csv
    looks = res["registered_looks"]
    # 1) FBQ-188 pooled 0.80-0.99
    band = df[(df["model_p"] >= 0.80) & (df["model_p"] <= 0.99)]
    p_pf = np.array([sf.fbq188_fbq202_priorfit_transfer_shadow(pm, sport=sp, ask=ak)
                     for pm, sp, ak in zip(band["model_p"], band["sport"], band["ask"])], float)
    d188 = (band["y"].to_numpy() - p_pf) ** 2 - (band["y"].to_numpy() - band["model_p"].to_numpy()) ** 2
    chk("look1_n_11", len(band) == 11 == looks["fbq188_pooled_p080_099_dBrier_vs_model"]["n"], len(band))
    chk("look1_effect", abs(looks["fbq188_pooled_p080_099_dBrier_vs_model"]["delta_brier_vs_model"] - float(d188.mean())) < 1e-9)
    ci1 = looks["fbq188_pooled_p080_099_dBrier_vs_model"]["delta_brier_ci"]
    chk("look1_ci_brackets", ci1[0] < float(d188.mean()) < ci1[1], ci1)
    # 2) FBQ-029 NBA all
    nba = df[df["sport"] == "nba"]
    p029 = sf.fbq029_shadow_calibrate(nba["model_p"].to_numpy(float), sport="nba", mode="joint")
    d029 = (nba["y"].to_numpy() - p029) ** 2 - (nba["y"].to_numpy() - nba["model_p"].to_numpy()) ** 2
    chk("look2_n_184", len(nba) == 184 == looks["fbq029_nba_all_dBrier_vs_model"]["n"], len(nba))
    chk("look2_effect", abs(looks["fbq029_nba_all_dBrier_vs_model"]["delta_brier_vs_model"] - float(d029.mean())) < 1e-9)
    ci2 = looks["fbq029_nba_all_dBrier_vs_model"]["delta_brier_ci"]
    chk("look2_ci_crosses_zero", ci2[0] < 0 < ci2[1], ci2)
    # 3) GH-008 ast+reb p>=0.95 (refit gate on historical fs_nba_base)
    base = pd.read_parquet(NBA_BASE)
    parts = []
    for k in range(1, 7):
        parts.append(pd.DataFrame({"date": base["date_et"].astype(str).str[:10].values,
                                   "stat": base["stat"].astype(str).values,
                                   "p_model": base[f"prior_hit_yes_{k}"].astype(float).values,
                                   "hit": base[f"hit_yes_{k}"].astype(float).values}))
    panel = pd.concat(parts, ignore_index=True).dropna(subset=["p_model", "hit", "date", "stat"])
    panel = panel[(panel["p_model"] > 1e-6) & (panel["p_model"] < 1 - 1e-6) & (panel["hit"].isin([0.0, 1.0]))].sort_values("date")
    gate = sf.GH008ShadowGate(alpha=0.10, min_cal=100)
    for stat in ("ast", "reb", "pts", "tpm"):
        ss = panel[panel["stat"] == stat]
        for bname, lo, hi in sf.GH008ShadowGate.BANDS:
            sub = ss[(ss["p_model"] >= lo) & (ss["p_model"] < hi)]
            if len(sub) >= 100:
                gate.fit_cell(stat, bname, sub["p_model"].to_numpy(float), sub["hit"].to_numpy(float))
    ar = nba[nba["market"].isin(["player_assists", "player_rebounds"]) & (nba["model_p"] >= 0.95)].copy()
    ar["stat"] = ar["market"].map({"player_assists": "ast", "player_rebounds": "reb"})
    dgh = []
    for stat, sub in ar.groupby("stat"):
        sc = gate.score(stat, sub["model_p"].to_numpy(float), sub["ask"].to_numpy(float), fee_mode="kalshi_ceil")
        pva = sc["p_va"]
        dgh.append((sub["y"].to_numpy() - pva) ** 2 - (sub["y"].to_numpy() - sub["model_p"].to_numpy()) ** 2)
    dgh = np.concatenate(dgh)
    chk("look3_n_11", len(ar) == 11 == looks["gh008_astreb_p095_100_dBrier_vs_model"]["n"], len(ar))
    chk("look3_effect", abs(looks["gh008_astreb_p095_100_dBrier_vs_model"]["delta_brier_vs_model"] - float(dgh.mean())) < 1e-9)
    ci3 = looks["gh008_astreb_p095_100_dBrier_vs_model"]["delta_brier_ci"]
    chk("look3_ci_brackets", ci3[0] < float(dgh.mean()) < ci3[1], ci3)

    # ledger rows
    rows = [json.loads(l) for l in open(LEDGER) if l.strip()]
    new_rows = [r for r in rows if r["sample_id"] == "shadow_fixes_post_dec25_residual_yes_2026"]
    void_rows = [r for r in rows if r["sample_id"] == "shadow_fixes_post_dec25_residual_2026"]
    chk("ledger_new_3", len(new_rows) == 3, len(new_rows))
    chk("ledger_new_round_539", all(r["round"] == "539" for r in new_rows))
    chk("ledger_void_3", len(void_rows) == 3, len(void_rows))
    void_looks = void_res["registered_looks"]
    chk("ledger_void_matches_void_result", all(
        abs(r["effect"] - void_looks[r["variant"]]["delta_brier_vs_model"]) < 1e-12
        and r["n"] == void_looks[r["variant"]]["n"] for r in void_rows),
        [(r["variant"], r["n"]) for r in void_rows])
    names = sorted(r["variant"] for r in new_rows)
    chk("ledger_variants", names == ["fbq029_nba_all_dBrier_vs_model",
                                     "fbq188_pooled_p080_099_dBrier_vs_model",
                                     "gh008_astreb_p095_100_dBrier_vs_model"], names)

    # void artifact and counts
    chk("void_artifact_n537", void_res["data_meta"]["eligible_ticker_sides"] == 537)
    chk("void_artifact_hit_half", abs(void_res["overall"]["hit"] - 0.5) < 0.002,
        void_res["overall"]["hit"])
    chk("exposed_n_zero_prospective_zero_heldout", res["exposed_n"] == 269 and res["prospective_n"] == 0
        and res["held_out_oos"] == 0 and res["promotions"] == 0)
    chk("meta_counts", meta["eligible_ticker_sides"] == 269 and meta["unique_tickers"] == 269
        and meta["games"] == 8 and meta["dates"] == 1)
    chk("gh010_ncaab_zero", res["gh010_ncaab_real_ask"]["all"]["n"] == 0)

    n_pass = sum(c["pass"] for c in checks)
    out = {"total": len(checks), "passed": n_pass, "failed": len(checks) - n_pass, "checks": checks}
    (OUT / "verification.json").write_text(json.dumps(out, indent=2) + "\n")
    print(f"verification {n_pass}/{len(checks)} PASS")
    if n_pass != len(checks):
        sys.exit(1)


if __name__ == "__main__":
    main()

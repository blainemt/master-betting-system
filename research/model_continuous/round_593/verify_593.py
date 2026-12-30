#!/usr/bin/env python3
"""Round 593 independent verification (run on Agent37 per CoS-108).

Reads legs_dec28_qtl_nfl_yes.csv, result.json, preflight_593.json,
extract_593_meta.json, shadow_fixes.py from AGENT37_INPUT_DIR; re-derives the
settlement outcome for all 13 NFL residual legs from the frozen final score
in the CSV meta, re-computes the FBQ-029 / FBQ-188 formulas, model-vs-ask
Brier/LL/ROI arithmetic, band counts, Holm p values and ledger consistency.
Writes verification.json and prints PASS/FAIL summary.
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", str(HERE)))
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(HERE)))
sys.path.insert(0, str(IN_DIR))
sys.path.insert(0, str(HERE))
import shadow_fixes as sf  # noqa: E402

CHECKS = []


def chk(name, cond, detail=None):
    CHECKS.append({"check": name, "ok": bool(cond), "detail": detail})


def sigmoid(x):
    return 1.0 / (1.0 + math.exp(-x))


def logit(p):
    return math.log(p / (1.0 - p))


def close(a, b, tol=1e-5):
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) <= tol


def main():
    df = pd.read_csv(IN_DIR / "legs_dec28_qtl_nfl_yes.csv")
    res = json.load(open(IN_DIR / "result.json"))
    pre = json.load(open(IN_DIR / "preflight_593.json"))
    meta = json.load(open(IN_DIR / "extract_593_meta.json"))

    # 1. Cohort counts
    chk("rows_13", len(df) == 13, len(df))
    chk("unique_tickers_13", df["ticker"].nunique() == 13, int(df["ticker"].nunique()))
    chk("all_yes_side", (df["side"].astype(str).str.lower() == "yes").all())
    chk("one_game", df["game_id"].nunique() == 1, int(df["game_id"].nunique()))
    chk("one_date_dec28", set(df["date"].astype(str)) == {"2026-12-28"}, sorted(set(df["date"].astype(str))))
    chk("all_sport_nfl", set(df["sport"].astype(str).str.upper()) == {"NFL"})
    chk("all_matched", (df["matched"] == True).all())
    chk("no_exclusion_reasons", df["exclude_reason"].isna().all() or (df["exclude_reason"].astype(str) == "").all())
    chk("y_nonna_13", df["y"].notna().sum() == 13)
    chk("y_ones_3", int(df["y"].sum()) == 3, int(df["y"].sum()))
    chk("y_mean", close(df["y"].mean(), 0.230769, 1e-6), float(df["y"].mean()))
    chk("market_counts_11_2", int((df["market"] == "spread").sum()) == 11 and int((df["market"] == "total").sum()) == 2)
    chk("model_p_range", close(df["model_p"].min(), 0.156795, 1e-5) and close(df["model_p"].max(), 0.813702, 1e-5))
    chk("ask_range", close(df["ask"].min(), 0.18, 1e-5) and close(df["ask"].max(), 0.85, 1e-5))
    chk("in_tracker_0", int(df["in_tracker"].sum()) == 0)

    # 2. Settlement re-derivation from final score (NYG 10 at DET 17, total 27)
    away, home, total = 10.0, 17.0, 27.0
    scores = {"NYG": away, "DET": home}
    ys = []
    for _, r in df.iterrows():
        tk = str(r["ticker"])
        parts = tk.split("-")
        sfx = parts[-1]
        code = "".join(ch for ch in sfx if ch.isalpha())
        mk = str(r["market"]).lower()
        line = float(r["line"])
        if mk == "spread":
            margin = scores[code] - (home if code == "NYG" else away)
            ys.append(1 if margin > line else 0)
        elif mk == "total":
            ys.append(1 if total > line else 0)
        elif mk == "moneyline":
            ys.append(1 if scores[code] > scores["NYG" if code == "DET" else "DET"] else 0)
    chk("settlement_rederived", list(ys) == df["y"].astype(int).tolist(), ys)

    # 3. Preflight/union arithmetic
    chk("preflight_48_yes", pre["eligible_yes_side_tickers"] == 48, pre["eligible_yes_side_tickers"])
    chk("preflight_35_union", pre["qtl_yes_in_scored_union"] == 35, pre["qtl_yes_in_scored_union"])
    chk("preflight_13_candidate", pre["candidates_unscored_yes"] == 13, pre["candidates_unscored_yes"])
    chk("preflight_sum_48", pre["qtl_yes_in_scored_union"] + pre["candidates_unscored_yes"] == 48)
    chk("extract_settled_13", meta["settled_binary_legs"] == 13, meta["settled_binary_legs"])
    chk("extract_validation_117", meta["settlement_validation_prior"]["total"] == {"mapped": 117, "agree": 117, "mismatches": 0},
        meta["settlement_validation_prior"]["total"])
    chk("extract_band_080_099_1", meta["band_080_099"] == 1, meta["band_080_099"])

    # 4. FBQ-029 NFL formula (Platt 0.90, -0.05) direct re-computation
    p = df["model_p"].to_numpy(float)
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    p029 = np.array([sigmoid(0.90 * logit(x) - 0.05) for x in p])
    r029 = res["fbq029_dec2026_real_ask"]["nfl"]
    chk("fbq029_mean_shadow", close(p029.mean(), r029["mean_p_shadow"]), [float(p029.mean()), r029["mean_p_shadow"]])
    chk("fbq029_brier_shadow", close(((y - p029) ** 2).mean(), r029["brier_shadow"]),
        [float(((y - p029) ** 2).mean()), r029["brier_shadow"]])
    db029 = (y - p029) ** 2 - (y - p) ** 2
    chk("fbq029_dBrier", close(db029.mean(), r029["dBrier_vs_model"]), [float(db029.mean()), r029["dBrier_vs_model"]])
    p_sf029 = sf.fbq029_shadow_calibrate(p, "nfl", mode="joint")
    chk("fbq029_func_match", np.allclose(p_sf029, p029, atol=1e-12))

    # 5. FBQ-188 formula on the single 0.80-0.99 band leg
    band = df[(df["model_p"] >= 0.80) & (df["model_p"] <= 0.99)]
    chk("band_n_1", len(band) == 1, len(band))
    r = band.iloc[0]
    z = 0.85 * logit(float(r["model_p"])) - 0.09
    z = 0.80 * z + 0.20 * logit(float(r["ask"]))
    p_pf = sigmoid(z)
    p_sh = 0.79 * p_pf + 0.21 * float(r["model_p"])
    r188 = res["fbq188_fbq202_dec2026_real_ask"]["pooled"]
    chk("fbq188_mean_shadow", close(p_sh, r188["mean_p_shadow"]), [p_sh, r188["mean_p_shadow"]])
    db188 = (float(r["y"]) - p_sh) ** 2 - (float(r["y"]) - float(r["model_p"])) ** 2
    chk("fbq188_dBrier", close(db188, r188["dBrier_vs_model"]), [db188, r188["dBrier_vs_model"]])
    p_sf188 = float(sf.fbq188_fbq202_priorfit_transfer_shadow(np.array([float(r["model_p"])]), "nfl", ask=np.array([float(r["ask"])]))[0])
    chk("fbq188_func_match", abs(p_sf188 - p_sh) < 1e-12, [p_sf188, p_sh])

    # 6. Model vs ask direct re-computation
    bm = float(((y - p) ** 2).mean())
    ba = float(((y - ask) ** 2).mean())
    dbma = float((((y - p) ** 2) - ((y - ask) ** 2)).mean())
    pc_m = np.clip(p, 1e-6, 1 - 1e-6)
    pc_a = np.clip(ask, 1e-6, 1 - 1e-6)
    llm = float(-(y * np.log(pc_m) + (1 - y) * np.log(1 - pc_m)).mean())
    lla = float(-(y * np.log(pc_a) + (1 - y) * np.log(1 - pc_a)).mean())
    mv = res["model_vs_ask_new_nfl_serve"]
    chk("mvask_brier_model", close(bm, mv["brier_model"]), [bm, mv["brier_model"]])
    chk("mvask_brier_ask", close(ba, mv["brier_ask"]), [ba, mv["brier_ask"]])
    chk("mvask_dBrier", close(dbma, mv["dBrier_model_minus_ask"]), [dbma, mv["dBrier_model_minus_ask"]])
    chk("mvask_ll_model", close(llm, mv["ll_model"]), [llm, mv["ll_model"]])
    chk("mvask_ll_ask", close(lla, mv["ll_ask"]), [lla, mv["ll_ask"]])
    chk("mvask_dLL", close(llm - lla, mv["dLL_model_minus_ask"]), [llm - lla, mv["dLL_model_minus_ask"]])
    chk("mvask_mean_model", close(p.mean(), mv["mean_model"]), [float(p.mean()), mv["mean_model"]])
    chk("mvask_mean_ask", close(ask.mean(), mv["mean_ask"]), [float(ask.mean()), mv["mean_ask"]])
    chk("mvask_mean_abs", close(np.abs(p - ask).mean(), mv["mean_abs_model_minus_ask"]),
        [float(np.abs(p - ask).mean()), mv["mean_abs_model_minus_ask"]])
    chk("mvask_max_abs", close(np.abs(p - ask).max(), mv["max_abs_model_minus_ask"]),
        [float(np.abs(p - ask).max()), mv["max_abs_model_minus_ask"]])

    # 7. ROI arithmetic (Kalshi ceil fee)
    fee_ceil = sf.kalshi_taker_fee_ceil(ask)
    fee_cont = sf.kalshi_taker_fee_continuous(ask)
    roi_ceil = float(np.sum(y - ask - fee_ceil) / np.sum(ask + fee_ceil))
    roi_cont = float(np.sum(y - ask - fee_cont) / np.sum(ask + fee_cont))
    ov = res["overall"]["nfl"]
    chk("roi_ceil", close(roi_ceil, ov["roi_kalshi_ceil"]), [roi_ceil, ov["roi_kalshi_ceil"]])
    chk("roi_cont", close(roi_cont, ov["roi_continuous"]), [roi_cont, ov["roi_continuous"]])
    chk("hit_overall", close(y.mean(), ov["hit"]), [float(y.mean()), ov["hit"]])
    chk("roi_ceil_is_neg_516129", close(ov["roi_kalshi_ceil"], -0.516129, 1e-5))

    # 8. Registered looks, Holm, shape, null-by-construction under k<5
    looks = {x["look"]: x for x in res["registered_looks"]}
    chk("three_looks", len(looks) == 3, len(looks))
    exp = {
        "fbq029_nfl_all_dBrier_vs_model": (13, round(float(db029.mean()), 6)),
        "fbq188_pooled_p080_099_dBrier_vs_model": (1, round(float(db188), 6)),
        "nfl_altdist_v1_model_vs_ask_dBrier": (13, round(float(dbma), 6)),
    }
    for name, (n_exp, eff_exp) in exp.items():
        lk = looks[name]
        chk(f"look_{name}_n", lk["n"] == n_exp, lk["n"])
        chk(f"look_{name}_effect", close(lk["effect"], eff_exp), [lk["effect"], eff_exp])
        chk(f"look_{name}_ci_null_1cluster", lk["ci"] is None, lk["ci"])
        chk(f"look_{name}_rawp_null", lk["raw_p"] is None, lk["raw_p"])
        chk(f"look_{name}_holm_1", close(lk["holm_p"], 1.0), lk["holm_p"])
        chk(f"look_{name}_not_winner", lk["confirmed_shadow_fix_winner"] is False)
    chk("all_effects_negative", all(looks[k]["effect"] < 0 for k in exp))

    # 9. Detail tables / descriptive consistency
    chk("fbq029_shadow_brier_0204854", close(r029["brier_shadow"], 0.204854), r029["brier_shadow"])
    chk("fbq029_model_brier_0208602", close(r029["brier_model"], 0.208602), r029["brier_model"])
    chk("fbq188_shadow_0788664", close(r188["mean_p_shadow"], 0.788664), r188["mean_p_shadow"])
    chk("mvask_neg_006298", close(mv["dBrier_model_minus_ask"], -0.006298), mv["dBrier_model_minus_ask"])
    chk("mvask_dll_neg_025097", close(mv["dLL_model_minus_ask"], -0.025097), mv["dLL_model_minus_ask"])
    chk("band_0560_hit", close(res["by_model_p_band"]["0.50<p<=0.80"]["hit"], 0.6))
    chk("band_p_le_050_n7", res["by_model_p_band"]["p<=0.50"]["n"] == 7)
    chk("band_p_gt_090_n0", res["by_model_p_band"]["p>0.90"]["n"] == 0)
    chk("spread_n11", res["by_sport_market"]["nfl|spread"]["n"] == 11)
    chk("total_n2", res["by_sport_market"]["nfl|total"]["n"] == 2)
    chk("fbq191_kept12_vetoed1", res["fbq191_dec2026_adverse_selection_veto"]["nfl"]["n_kept"] == 12
        and res["fbq191_dec2026_adverse_selection_veto"]["nfl"]["n_vetoed"] == 1)
    chk("fbq048_zero", res["fbq048_dec2026_copula"]["K=5"]["n_pseudo_tickets"] == 0
        and res["fbq048_dec2026_copula"]["K=10"]["n_pseudo_tickets"] == 0)
    chk("fbq190_zero", res["fbq190_dec2026_nba_cores"]["n_pairs"] == 0)
    chk("gh010_zero", res["gh010_dec2026_ncaab_real_ask"]["n"] == 0)
    chk("zero_prospective", res["prospective_n"] == 0)
    chk("zero_heldout", res["held_out_oos"] == 0)
    chk("zero_clock", res["clock_snapshots"] == 0)
    chk("zero_promotions", res["promotions"] == 0)
    chk("exposed_13", res["exposed_n"] == 13)
    chk("data_meta_legs_13", res["data_meta"]["settled_binary_legs"] == 13)
    chk("data_meta_y_ones_3", res["data_meta"]["y_ones"] == 3)
    chk("data_meta_games_1", res["data_meta"]["games"] == 1)
    chk("sample_id", res["sample_id"] == "shadow_fixes_post_dec28_qtl_nfl_yes_2026")
    chk("seed", res["bootstrap_draws"] == 2000 and res["bootstrap_seed"] == 20261303)

    n_pass = sum(1 for c in CHECKS if c["ok"])
    out = {"n_checks": len(CHECKS), "n_pass": n_pass, "n_fail": len(CHECKS) - n_pass,
           "all_pass": n_pass == len(CHECKS), "checks": CHECKS}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "verification.json").write_text(json.dumps(out, indent=2) + "\n")
    print(f"VERIFY {n_pass}/{len(CHECKS)} PASS")
    if n_pass != len(CHECKS):
        for c in CHECKS:
            if not c["ok"]:
                print("FAIL", c)
        sys.exit(1)


if __name__ == "__main__":
    main()

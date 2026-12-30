#!/usr/bin/env python3
"""GB-210 Round 2 Verification & Shared Scoreboard Builder."""
import json, math
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
BASE = ROOT / "research/bettor_society"
DATA_R1 = BASE / "data"
DATA_R2 = BASE / "data_r2"
OUT_R1 = BASE / "out"
OUT_R2 = BASE / "out_r2"
ML75 = ROOT / "research/main_line_75"

def pct(x): return f"{x*100:.2f}%"
def dpct(x): return f"{x*100:+.2f}%"

def verify_real_oddsapi_alts() -> dict:
    alt_path = DATA_R2 / "real_oddsapi_alts.parquet"
    if not alt_path.exists(): return {}
    alts = pd.read_parquet(alt_path)
    results = {}
    for soc in ["NBA_SPREAD_R2", "NBA_TOTAL_R2", "NCAAB_SPREAD_R2", "NCAAB_TOTAL_R2", "NFL_SPREAD_R2", "NFL_TOTAL_R2"]:
        oos_p = OUT_R2 / f"oos_{soc}.parquet"
        if not oos_p.exists(): continue
        oos = pd.read_parquet(oos_p)
        oos["game_id"] = oos["game_id"].astype(str)
        oos["side"] = np.where(oos["p_parl"] >= 0.5, "pos", "neg")
        oos["conf"] = np.abs(oos["p_parl"] - 0.5)
        sub_a = alts[alts["society"] == soc].copy()
        sub_a["game_id"] = sub_a["game_id"].astype(str)
        j = oos.merge(sub_a, on=["game_id", "side"], how="inner")
        if len(j) < 20: continue
        j = j.sort_values("conf", ascending=False).reset_index(drop=True)
        tiers = {}
        for cov in [1.00, 0.50, 0.35, 0.20, 0.10]:
            k = min(len(j), max(15, int(round(len(j) * cov))))
            sl = j.iloc[:k]
            hit = float(sl["actual_hit"].mean())
            ask = float(sl["implied_ask"].mean())
            roi = float(np.mean(np.where(sl["actual_hit"] > 0.5, (1.0 / sl["implied_ask"]) - 1.0, -1.0)))
            tiers[f"{int(cov*100)}%"] = {
                "n": int(k), "hit_rate": hit, "avg_ask": ask, "edge_vs_ask": hit - ask, "flat_roi": roi,
                "parlay_4leg": hit ** 4, "parlay_8leg": hit ** 8, "parlay_12leg": hit ** 12,
            }
        results[soc] = {"n_matched": int(len(j)), "tiers": tiers}
        t20 = tiers["20%"]
        print(f"[REAL_ALT] {soc:16s} N={len(j):4d} | 100%={pct(tiers['100%']['hit_rate'])} (ask {pct(tiers['100%']['avg_ask'])}) | 20%={pct(t20['hit_rate'])} (ask {pct(t20['avg_ask'])}, edge {dpct(t20['edge_vs_ask'])}, 8-leg={pct(t20['parlay_8leg'])})")

    for soc in ["NBA_PROP_PTS", "NBA_PROP_REB", "NBA_PROP_AST", "NBA_PROP_3PM"]:
        sub_a = alts[alts["society"] == soc].copy()
        if len(sub_a) < 10: continue
        hit_all = float(sub_a["actual_hit"].mean())
        ask_all = float(sub_a["implied_ask"].mean())
        roi_all = float(np.mean(np.where(sub_a["actual_hit"] > 0.5, (1.0 / sub_a["implied_ask"]) - 1.0, -1.0)))
        results[f"{soc}_REAL_ALT"] = {
            "n_matched": int(len(sub_a)),
            "tiers": {"100%": {"n": int(len(sub_a)), "hit_rate": hit_all, "avg_ask": ask_all, "edge_vs_ask": hit_all - ask_all, "flat_roi": roi_all, "parlay_4leg": hit_all**4, "parlay_8leg": hit_all**8, "parlay_12leg": hit_all**12}},
        }
        print(f"[REAL_ALT] {soc+'_REAL_ALT':16s} N={len(sub_a):4d} | 100%={pct(hit_all)} (ask {pct(ask_all)}, edge {dpct(hit_all-ask_all)}, 8-leg={pct(hit_all**8)})")
    return results

def compute_ml_vs_market_fav(r1_summary: dict) -> list[dict]:
    rows = []
    for soc in ["NBA_ML", "NFL_ML", "NHL_ML", "NCAAB_ML", "NCAAF_ML", "MLB_ML"]:
        if soc not in r1_summary: continue
        r = r1_summary[soc]
        pt = r["parliament"]["tiers"]
        rows.append({
            "society": soc, "n_oos": r["n_oos_games"],
            "parl_100": pt["100%"]["acc"], "mkt_100": pt["100%"]["mkt_acc"], "delta_100": pt["100%"]["acc"] - pt["100%"]["mkt_acc"],
            "parl_35": pt["35%"]["acc"], "mkt_35": pt["35%"]["mkt_acc"], "delta_35": pt["35%"]["acc"] - pt["35%"]["mkt_acc"],
            "parl_10": pt["10%"]["acc"], "mkt_10": pt["10%"]["mkt_acc"], "delta_10": pt["10%"]["acc"] - pt["10%"]["mkt_acc"],
        })
    return rows

def main():
    with open(OUT_R1 / "summary.json") as f: r1 = json.load(f)
    with open(OUT_R2 / "summary_r2.json") as f: r2 = json.load(f)
    senate = {}
    sen_p = OUT_R2 / "llm_senate_results.json"
    if sen_p.exists():
        with open(sen_p) as f: senate = json.load(f)
    real_alts = verify_real_oddsapi_alts()
    ml_vs_mkt = compute_ml_vs_market_fav(r1)

    r2_ledger = []
    for name, r in r2.items():
        z_b = r["z_vs_base_100"]
        p_b = math.erfc(abs(z_b) / math.sqrt(2.0))
        z_m = r["z_vs_mkt_100"]
        p_m = math.erfc(abs(z_m) / math.sqrt(2.0))
        p35, b35, n35 = r["parliament"]["tiers"]["35%"]["acc"], r["baseline"]["tiers"]["35%"]["acc"], r["parliament"]["tiers"]["35%"]["n"]
        z35 = (p35 - b35) / math.sqrt(max(1e-6, 2 * 0.25 / n35))
        p35_val = math.erfc(abs(z35) / math.sqrt(2.0))
        r2_ledger.append({
            "experiment": "GB-210_round2_hybrid_gpu_gbdt_catboost", "society": name,
            "n_test_eras": r["n_test_eras"], "n_oos": r["n_oos_games"],
            "parl_100": r["parliament"]["tiers"]["100%"]["acc"], "base_100": r["baseline"]["tiers"]["100%"]["acc"],
            "parl_35": p35, "base_35": b35, "z_35_vs_base": z35, "p_35_vs_base": p35_val,
            "parl_10": r["parliament"]["tiers"]["10%"]["acc"],
            "lgb_100": r["lgb_guild"]["tiers"]["100%"]["acc"], "cb_100": r["catboost_guild"]["tiers"]["100%"]["acc"],
            "tree_vote_share": r["mean_tree_vote_share"], "era_beat_rate": r["era_beat_rate"],
            "z_vs_base": z_b, "p_vs_base": p_b, "z_vs_mkt": z_m, "p_vs_mkt": p_m, "holdout_touched": False,
        })
    m = len(r2_ledger)
    for col_p, col_bh in [("p_vs_base", "bh_fdr_100"), ("p_35_vs_base", "bh_fdr_35")]:
        order = sorted(range(m), key=lambda i: r2_ledger[i][col_p])
        for rank, idx in enumerate(order, 1):
            r2_ledger[idx][col_bh] = min(1.0, r2_ledger[idx][col_p] * m / rank)
    for row in r2_ledger:
        row["promote_gate_pass"] = bool(
            (row["parl_100"] > row["base_100"] and row["era_beat_rate"] >= 0.60 and row["bh_fdr_100"] < 0.10)
            or (row["parl_35"] > row["base_35"] and row["era_beat_rate"] >= 0.60 and row["bh_fdr_35"] < 0.10)
        )

    led_path = BASE / "multiple_testing_ledger.jsonl"
    existing_lines = [ln for ln in led_path.read_text().splitlines() if ln.strip() and "GB-210_round2_hybrid_gpu_gbdt_catboost" not in ln] if led_path.exists() else []
    for row in r2_ledger: existing_lines.append(json.dumps(row))
    led_path.write_text("\n".join(existing_lines) + "\n")

    md = [
        "# GB-210 Round 2 Results: Enriched Spreads/Totals, GBDT/CatBoost Parliaments, Real 0.87-0.92 OddsAPI Alts & LLM Senate",
        "",
        "**Compute:** NVIDIA A40 GPU (tnxn88y9pb1y45, PyTorch CUDA + LightGBM + CatBoost) + DeepSeek Chat 3-Senator Panel  ",
        "**Integrity:** Strictly nested walk-forward (train < val election < unseen test). Holdout (>= 2026-12-28) untouched. Multiple-testing ledger updated with BH-FDR.",
        "",
        "## 1. Enriched Spread/Total & Hybrid NBA Prop Parliaments (10 Parties: 8 CUDA + LightGBM + CatBoost)",
        "",
        "| Society | OOS N | Parl 100% | Base 100% | Delta 100% | Parl 35% | Base 35% | Delta 35% | Parl 10% | LGB 100% | CB 100% | Tree Vote% | Parl Brier | Base Brier | Era Beat% | Gate |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    led_map = {x["society"]: x for x in r2_ledger}
    for name, r in r2.items():
        pt, bt = r["parliament"]["tiers"], r["baseline"]["tiers"]
        d100, d35 = pt["100%"]["acc"] - bt["100%"]["acc"], pt["35%"]["acc"] - bt["35%"]["acc"]
        gate = "PASS" if led_map[name]["promote_gate_pass"] else "HOLD"
        md.append(
            f"| **{name}** | {r['n_oos_games']:,} | {pct(pt['100%']['acc'])} | {pct(bt['100%']['acc'])} | **{dpct(d100)}** | "
            f"{pct(pt['35%']['acc'])} | {pct(bt['35%']['acc'])} | **{dpct(d35)}** | {pct(pt['10%']['acc'])} | "
            f"{pct(r['lgb_guild']['tiers']['100%']['acc'])} | {pct(r['catboost_guild']['tiers']['100%']['acc'])} | "
            f"{r['mean_tree_vote_share']*100:.1f}% | {r['parliament']['brier']:.5f} | {r['baseline']['brier']:.5f} | "
            f"{r['era_beat_rate']*100:.0f}% | **{gate}** |"
        )
    md += ["", "## 2. Round 1 vs Round 2 Lift on Spreads & Totals (Porting Winning Feature Families)", "", "| Market | R1 Parl 100% | R2 Parl 100% | Lift 100% | R1 Parl 35% | R2 Parl 35% | Lift 35% | R1 Parl 10% | R2 Parl 10% | Lift 10% |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r1k, r2k in [("NBA_SPREAD","NBA_SPREAD_R2"),("NBA_TOTAL","NBA_TOTAL_R2"),("NCAAB_SPREAD","NCAAB_SPREAD_R2"),("NCAAB_TOTAL","NCAAB_TOTAL_R2"),("NFL_SPREAD","NFL_SPREAD_R2"),("NFL_TOTAL","NFL_TOTAL_R2")]:
        if r1k in r1 and r2k in r2:
            a, b = r1[r1k]["parliament"]["tiers"], r2[r2k]["parliament"]["tiers"]
            md.append(f"| **{r1k}** | {pct(a['100%']['acc'])} | {pct(b['100%']['acc'])} | **{dpct(b['100%']['acc']-a['100%']['acc'])}** | {pct(a['35%']['acc'])} | {pct(b['35%']['acc'])} | **{dpct(b['35%']['acc']-a['35%']['acc'])}** | {pct(a['10%']['acc'])} | {pct(b['10%']['acc'])} | **{dpct(b['10%']['acc']-a['10%']['acc'])}** |")
    md += ["", "## 3. Real OddsAPI 0.87-0.92 Alternate-Line Verification (Side-First Parliament Leans)", "", "| Society / Market | Matched N | 100% Hit | Avg Ask | Edge vs Ask | 20% Cov Hit | 20% Ask | 20% Edge | 20% Flat ROI | 4-Leg Surv | 8-Leg Surv | 12-Leg Surv |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for k, v in real_alts.items():
        t100 = v["tiers"]["100%"]
        t20 = v["tiers"].get("20%", t100)
        md.append(f"| **{k}** | {v['n_matched']:,} | {pct(t100['hit_rate'])} | {pct(t100['avg_ask'])} | {dpct(t100['edge_vs_ask'])} | **{pct(t20['hit_rate'])}** | {pct(t20['avg_ask'])} | **{dpct(t20['edge_vs_ask'])}** | {dpct(t20['flat_roi'])} | {pct(t20['parlay_4leg'])} | {pct(t20['parlay_8leg'])} | {pct(t20['parlay_12leg'])} |")
    md += ["", "## 4. Moneyline Accuracy Strictly Relative to Market-Favorite Baseline (No Favorite Inflation)", "", "| Moneyline Society | OOS N | Parl 100% | Mkt Fav 100% | Delta 100% | Parl 35% | Mkt Fav 35% | Delta 35% | Parl 10% | Mkt Fav 10% | Delta 10% |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for row in ml_vs_mkt:
        md.append(f"| **{row['society']}** | {row['n_oos']:,} | {pct(row['parl_100'])} | {pct(row['mkt_100'])} | **{dpct(row['delta_100'])}** | {pct(row['parl_35'])} | {pct(row['mkt_35'])} | **{dpct(row['delta_35'])}** | {pct(row['parl_10'])} | {pct(row['mkt_10'])} | **{dpct(row['delta_10'])}** |")
    if senate:
        md += ["", "## 5. LLM-Persona Advisory Senators (DeepSeek 3-Senator Panel, 80/20 Blend with GPU Parliament)", "", "| Society | Eval N | GPU Parliament | LLM Senate Only | 80/20 Blend | Delta Acc | Parl Brier | Blend Brier |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
        for k, v in senate.items():
            md.append(f"| **{k}** | {v['n_evaluated']} | {pct(v['parl_acc'])} | {pct(v['senate_only_acc'])} | **{pct(v['blend_80_20_acc'])}** | **{dpct(v['delta_acc'])}** | {v['parl_brier']:.5f} | {v['blend_brier']:.5f} |")

    (BASE / "ROUND2_RESULTS.md").write_text("\n".join(md) + "\n")
    shared = {"source": "GB-210 GPU Evolutionary Bettor Society (Rounds 1 + 2)", "holdout_touched": False, "round2_hybrid_societies": r2_ledger, "real_oddsapi_087_092_alts": real_alts, "moneyline_vs_market_fav": ml_vs_mkt, "llm_advisory_senate": senate}
    with open(ML75 / "bettor_society_scoreboard.json", "w") as f: json.dump(shared, f, indent=2)
    (ML75 / "BETTOR_SOCIETY_SCOREBOARD.md").write_text("\n".join(md) + "\n")
    print("Wrote ROUND2_RESULTS.md + shared scoreboard in research/main_line_75/!")

if __name__ == "__main__": main()

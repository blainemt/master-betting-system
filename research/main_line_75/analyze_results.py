#!/usr/bin/env python3
"""Analyze baseline vs GPU results, BH-FDR survivors, cross-season stability, and generate SCOREBOARD.md & FINDINGS.md."""
import json
from pathlib import Path

OUT_DIR = Path("/workspace/master-betting/research/main_line_75")
base = json.loads((OUT_DIR / "baseline_results.json").read_text())
gpu = json.loads((OUT_DIR / "gpu_results.json").read_text())
ledger = [json.loads(line) for line in (OUT_DIR / "gpu_ledger_rows.jsonl").read_text().splitlines() if line.strip()]
b22 = json.loads(Path("/workspace/master-betting/research/runpod_gpu/batch22_nba_prop_model_report.json").read_text())

base_map = {(r["sport"], r["market"]): r for r in base}
gpu_map = {(r["sport"], r["market"]): r for r in gpu}

print("=== TOP SIGNIFICANT IMPROVEMENTS OVER MARKET FAVORITE (delta_pp > 0, p < 0.05) ===")
sig = [r for r in ledger if r.get("delta_pp") is not None and r["delta_pp"] > 0 and r.get("p_val") is not None and r["p_val"] < 0.05]
sig.sort(key=lambda r: (r.get("bh_q", 1.0), r["p_val"]))
for r in sig[:25]:
    print(f"  {r['sport'].upper():5s} {r['market']:9s} {r['model']:9s} @{r['coverage']:4s} | acc={r['acc']*100:5.1f}% vs mkt={r['mkt_acc']*100:5.1f}% ({r['delta_pp']:+5.2f}pp) | n={r['n']:5d} | p={r['p_val']:.4f} q={r.get('bh_q',1.0):.4f} | beat={r['seasons_beat_mkt']}/{r['n_seasons']} seasons [{r['season_min']*100:.1f}-{r['season_max']*100:.1f}%]")

print("\n=== LOG-LOSS IMPROVEMENTS OVER MARKET ===")
for r in gpu:
    mll = r["mkt_logloss"]
    if mll is None: continue
    best_m, best_ll = min(((k, v["logloss"]) for k, v in r["models"].items()), key=lambda x: x[1])
    if best_ll < mll:
        print(f"  {r['sport'].upper():5s} {r['market']:9s}: mkt_ll={mll:.5f} -> {best_m}={best_ll:.5f} (delta={best_ll-mll:+.5f})")

print("\n=== CELLS HITTING >= 75% (POOLED) ===")
for r in gpu:
    sp, mk = r["sport"], r["market"]
    br = base_map[(sp, mk)]
    # Check market_fav, baseline_logit, and all GPU models
    cands = []
    if br["has_mkt_prob"]:
        cands.append(("market_fav", br["market_fav"]))
    cands.append(("baseline_logit", br["baseline_logit"]))
    for mn, mv in r["models"].items():
        cands.append((mn, mv["coverages"]))
    hits = []
    for cov in ["100%", "50%", "35%", "20%", "10%", "5%"]:
        best_c = max(cands, key=lambda x: x[1][cov]["acc"])
        if best_c[1][cov]["acc"] >= 0.75:
            ev = best_c[1][cov]
            hits.append(f"{cov}:{ev['acc']*100:.1f}%({best_c[0]}, n={ev['n']}, s={ev['season_min']*100:.0f}-{ev['season_max']*100:.0f}%)")
    if hits:
        print(f"  {sp.upper():5s} {mk:9s}: " + " | ".join(hits[:4]))

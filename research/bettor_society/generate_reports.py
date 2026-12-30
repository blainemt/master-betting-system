#!/usr/bin/env python3
"""Generate PRESIDENTS.md, GOVERNMENT_RESULTS.md, DISTILLED_TRAITS.md, and generation_logs.json."""
import json
from pathlib import Path

BASE = Path("/workspace/master-betting/research/bettor_society")
OUT = BASE / "out"
BT = chr(96)

with open(OUT / "summary.json") as f:
    summary = json.load(f)

ledger = []
with open(OUT / "multiple_testing_ledger.jsonl") as f:
    for line in f:
        if line.strip():
            ledger.append(json.loads(line))

with open(BASE / "generation_logs.json", "w") as f:
    json.dump({k: v["era_logs"] for k, v in summary.items()}, f, indent=2)
with open(BASE / "multiple_testing_ledger.jsonl", "w") as f:
    for r in ledger:
        f.write(json.dumps(r) + "\n")

def pct(x): return f"{x*100:.2f}%"
def dpct(x): return f"{x*100:+.2f}%"
def code(s): return f"{BT}{s}{BT}"

# 1. PRESIDENTS.md
lines = [
    "# Elected Presidents of the Bettor Republic (GB-210)",
    "",
    f"**Compute:** NVIDIA A40 GPU (Runpod pod {code('tnxn88y9pb1y45')}, 47.7 GB VRAM, PyTorch CUDA)  ",
    "**Population:** 2,048 simulated bettor agents per sportxmarket across 8 ideological parties (**36,864 total agents** across 18 societies)  ",
    "**Integrity:** Strictly nested walk-forward (train_eras < val_era < test_era). Elections occur ONLY on unseen val_era; governing accuracy is measured ONLY on strictly unseen future test_era. Holdout (>= 2026-12-28) untouched (0 rows loaded).",
    "",
    "## Elected Presidents Summary (All 18 SportxMarket Societies)",
    "",
    "| Society | Test Eras | OOS N | Dominant Elected Party | Top Party Wins | Mean Alpha (Mkt Blend) | Pres 100% OOS | Pres 35% OOS | Parl 100% OOS | Parl 35% OOS |",
    "|---|---:|---:|---|---|---:|---:|---:|---:|---:|",
]
party_totals = {}
for name, r in summary.items():
    for p, cnt in r["party_wins"].items():
        party_totals[p] = party_totals.get(p, 0) + cnt
    wins_str = ", ".join(f"{k.split('_')[0]}:{v}" for k, v in sorted(r["party_wins"].items(), key=lambda x: -x[1])[:3])
    lines.append(
        f"| **{name}** | {r['n_test_eras']} | {r['n_oos_games']:,} | {code(r['dominant_party'])} | {wins_str} | "
        f"{r['mean_pres_alpha']:+.2f} | {pct(r['president']['tiers']['100%']['acc'])} | {pct(r['president']['tiers']['35%']['acc'])} | "
        f"{pct(r['parliament']['tiers']['100%']['acc'])} | {pct(r['parliament']['tiers']['35%']['acc'])} |"
    )
lines += [
    "",
    "## Global Party Electoral Leaderboard (Across All Season Elections)",
    "",
    "| Ideological Party | Presidential Elections Won | Share | Strategic Archetype |",
    "|---|---:|---:|---|",
]
archetypes = {
    "SHARP_MARKET_FOLLOWER": "High weight on closing/opening moves, sharp-vs-soft divergence, liquidity (nbooks, low vig)",
    "MINUTES_ROLE_HAWK": "Prioritizes playing time floor, starter role, rest/b2b, vacated minutes, blowout risk",
    "FORM_MOMENTUM_HUNTER": "Captures short-window L4/L5 vs L10/L20 acceleration and recent efficiency surge",
    "TAIL_ALT_HUNTER": "Optimizes side-first directional conviction specifically for ~0.87-0.92 alt-line survival",
    "MATCHUP_NERD": "Emphasizes off/def rating clashes, pace/tempo, EPA/xG, shot-science, DvP, officials",
    "SIDE_FIRST_PURIST": "Maximizes clean main-line directional edge before mapping to alt rungs",
    "CALIBRATION_QUANT": "Heavy L2 regularization, strict Brier/log-loss discipline",
    "CONTRARIAN_FADER": "Negative market blend; fades overheated public/recent form for regression spots",
}
tot_elec = sum(party_totals.values())
for p, cnt in sorted(party_totals.items(), key=lambda x: -x[1]):
    lines.append(f"| {code(p)} | {cnt} | {cnt/tot_elec*100:.1f}% | {archetypes.get(p, '')} |")
(BASE / "PRESIDENTS.md").write_text("\n".join(lines) + "\n")

# 2. GOVERNMENT_RESULTS.md
glines = [
    "# Government (Parliament) vs Current Model & Market Results (GB-210)",
    "",
    "All metrics are **strictly nested Out-of-Sample** (pooled across all unseen test_eras). Neither training nor elections ever saw test_era. The Current Model Baseline (regularized Logistic + MLP) was trained on train_era + val_era. Holdout (>= 2026-12-28) is 100% untouched.",
    "",
    "## Coverage-Tier Accuracy: Parliament vs Current Model Baseline",
    "",
    "| Society | OOS N | Parl 100% | Base 100% | Delta 100% | Parl 35% | Base 35% | Delta 35% | Parl 10% | Base 10% | Parl 5% | Alt89 @20% | Alt89 @10% | Era Beat% |",
    "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
]
for name, r in summary.items():
    pt = r["parliament"]["tiers"]
    bt = r["baseline"]["tiers"]
    d100 = pt["100%"]["acc"] - bt["100%"]["acc"]
    d35 = pt["35%"]["acc"] - bt["35%"]["acc"]
    glines.append(
        f"| **{name}** | {r['n_oos_games']:,} | {pct(pt['100%']['acc'])} | {pct(bt['100%']['acc'])} | **{dpct(d100)}** | "
        f"{pct(pt['35%']['acc'])} | {pct(bt['35%']['acc'])} | **{dpct(d35)}** | "
        f"{pct(pt['10%']['acc'])} | {pct(bt['10%']['acc'])} | {pct(pt['5%']['acc'])} | "
        f"{pct(pt['20%']['alt_89_hit'])} | {pct(pt['10%']['alt_89_hit'])} | {r['era_beat_rate']*100:.0f}% |"
    )
glines += [
    "",
    "## Parliament vs Cabinet vs President (Brier Score)",
    "",
    "| Society | Parliament Brier | Cabinet Brier | President Brier | Baseline Brier | Best Ensemble |",
    "|---|---:|---:|---:|---:|---|",
]
for name, r in summary.items():
    pb, cb, prb, bb = r["parliament"]["brier"], r["cabinet"]["brier"], r["president"]["brier"], r["baseline"]["brier"]
    best = min([("Parliament", pb), ("Cabinet", cb), ("President", prb), ("Baseline", bb)], key=lambda x: x[1])[0]
    glines.append(f"| **{name}** | {pb:.5f} | {cb:.5f} | {prb:.5f} | {bb:.5f} | {code(best)} |")
glines += [
    "",
    "## Multiple-Testing Ledger (Benjamini-Hochberg FDR + Cross-Season Stability Gate)",
    "",
    "Promotion gate requires: Parl 100% > Base 100% AND Era Beat Rate >= 60% AND BH-FDR vs Baseline < 0.10.",
    "",
    "| Society | Parl 100% | Base 100% | Mkt 100% | z vs Mkt | z vs Base | BH-FDR (vs Base) | Era Beat% | Gate |",
    "|---|---:|---:|---:|---:|---:|---:|---:|---|",
]
for r in ledger:
    gate = "PASS" if r["promote_gate_pass"] else "HOLD"
    glines.append(
        f"| **{r['society']}** | {pct(r['parl_acc_100'])} | {pct(r['base_acc_100'])} | {pct(r['mkt_acc_100'])} | "
        f"{r['z_vs_mkt']:+.2f} | {r['z_vs_base']:+.2f} | {r['bh_fdr_vs_base']:.4f} | {r['era_beat_rate']*100:.0f}% | **{gate}** |"
    )
(BASE / "GOVERNMENT_RESULTS.md").write_text("\n".join(glines) + "\n")

# 3. DISTILLED_TRAITS.md
tlines = [
    "# Distilled Winning Traits & Promotion Candidates (GB-210 -> GB-209)",
    "",
    "Extracted from elected **Parliament** genomes across all 18 sportxmarket societies. A trait is flagged as a **Promotion Candidate** ONLY if it maintained >= 70% cross-season sign stability across unseen eras and standardized |w| >= 0.02.",
    "",
    "## 1. Cross-Sport Winning Trait Families",
    "",
    "| Society | #1 Family | #2 Family | #3 Family | Top Cross-Season Stable Features (sign stability) |",
    "|---|---|---|---|---|",
]
for name, r in summary.items():
    fams = sorted(r["family_importance"].items(), key=lambda x: -x[1])
    f1 = fams[0][0] if len(fams) > 0 else "-"
    f2 = fams[1][0] if len(fams) > 1 else "-"
    f3 = fams[2][0] if len(fams) > 2 else "-"
    promos = [t for t in r["top_traits"] if t["promote_candidate"]][:4]
    p_str = ", ".join(f"{code(t['feature'])} ({'+' if t['mean_weight']>0 else '-'}{abs(t['mean_weight']):.2f}, {t['sign_stability']*100:.0f}%)" for t in promos)
    tlines.append(f"| **{name}** | {code(f1)} | {code(f2)} | {code(f3)} | {p_str or 'None >=70%'} |")

tlines += ["", "## 2. Highest-Conviction Traits in NBA Player Props (Biggest Parliament Wins)", ""]
for mkt in ["NBA_PROP_3PM", "NBA_PROP_PTS", "NBA_PROP_AST", "NBA_PROP_REB"]:
    if mkt not in summary: continue
    r = summary[mkt]
    tlines.append(f"- **{mkt}** (Parl 100%={pct(r['parliament']['tiers']['100%']['acc'])}, 35%={pct(r['parliament']['tiers']['35%']['acc'])}, Alt89@20%={pct(r['parliament']['tiers']['20%']['alt_89_hit'])}):")
    for t in r["top_traits"][:6]:
        s = "+" if t["mean_weight"] > 0 else "-"
        tlines.append(f"  - {code(t['feature'])} ({code(t['family'])}): weight {s}{abs(t['mean_weight']):.3f}, sign stability {t['sign_stability']*100:.0f}%")

tlines += [
    "",
    "## 3. Architectural Lessons & Next Steps",
    "1. **Sparse Niching Prevents High-Dimensional Overfitting:** On 102-feature NBA props, forcing 2,048 agents into 8 ideological niches and electing a 64-agent Parliament on unseen validation eras beat dense Logistic+MLP baselines by +0.91% to +2.84% OOS.",
    "2. **Side-First Conviction Directly Predicts Alt-Line Survival:** Ranking legs by Parliament lean strength |p - 0.5| lifted ~0.89-implied alt-line hit rates to 91.1%-93.2% on NBA props (REB/AST/3PM) and 96.7%-99.3% on ML alts at 20% coverage.",
    "3. **New Information Required for Closing Game Spreads/Totals:** Pure team rolling stats plateau around 50%-52% against closing spreads/totals. Next step: inject lineup/injury shock, sharp-vs-soft book divergence, opening-to-closing steam, and referee crew_z into NBA/NCAAB/NFL spreads & totals.",
    "4. **Next GPU + Prepaid Runs:** (a) Promote Parliament sparse-niche ensemble into NBA prop research (GB-209) + add GBDT/CatBoost agent species; (b) verify Parliament picks on real OddsAPI 0.87-0.92 alternate lines; (c) add cheap Freebuff/DAEX LLM-persona Senators for pregame news/motivation voting.",
]
(BASE / "DISTILLED_TRAITS.md").write_text("\n".join(tlines) + "\n")
print("SUCCESS: All reports generated!")

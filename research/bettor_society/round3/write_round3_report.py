#!/usr/bin/env python3
import json
from pathlib import Path
import pandas as pd

BS = Path("/workspace/master-betting/research/bettor_society")
R3 = BS / "round3"
LIVE = BS.parent / "live_snipe"
V = json.load(open(R3 / "promotion_verdicts.json"))
L = json.load(open(R3 / "llm_text_senate_results.json"))
P = json.load(open(LIVE / "alt_legtype_edge.json"))
pct = lambda x: f"{x*100:.2f}%"
dp = lambda x: f"{x*100:+.2f}%"

md = ["# GB-210 Round 3: Preregistered Promotion Tests, Real-Alt Leg-Type Scorecard, LLM Senators on Injury Text", "",
      "Preregistration committed before results: round3/PREREGISTRATION_R3.md (commit 30c418f23). Holdout (>= 2026-12-28) untouched. Fresh runs on Runpod A40.", "",
      "## 1. Promotion verdicts (fresh eras never scored as test in Round 2)", "",
      "| Candidate | Fresh test eras | N | Parl 100% | Base 100% | Market 100% | Delta vs Base | McNemar p (1-sided) | BH-FDR | Era beat | Parl 35% | Base 35% | Parl 10% | Verdict |",
      "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
for r in V["fresh"]:
    md.append(f"| {r['candidate']} | {', '.join(map(str, r['fresh_eras']))} | {r['n']:,} | {pct(r['parl_100'])} | {pct(r['base_100'])} | {pct(r['market_100'])} | {dp(r['parl_100']-r['base_100'])} | {r['p_one_sided_mcnemar']:.4f} | {r['bh_fdr']:.4f} | {pct(r['era_beat_rate'])} | {pct(r['parl_35'])} | {pct(r['base_35'])} | {pct(r['parl_10'])} | **{r['verdict']}** |")
md += ["", "Per-era detail:", ""]
for r in V["fresh"]:
    for e in r["eras"]:
        md.append(f"- {r['candidate']} era {e['era']}: n={e['n']}, Parl {pct(e['parl'])}, Base {pct(e['base'])}, Market {pct(e['market'])}")
a = V["ncaab_real_alt_20pct_replication"]
md += ["", "## 2. NCAAB_SPREAD_R2 real-book 0.87-0.92 alt edge at 20% coverage (replication; no fresh real-alt sample exists, alts start 2024-11-07)", "",
       f"- n={a['n']} rungs, hit {pct(a['hit'])} vs ask {pct(a['ask'])}, edge {dp(a['edge'])}, game-clustered bootstrap 95% CI [{dp(a['boot_ci95'][0])}, {dp(a['boot_ci95'][1])}], one-sided p={a['p_one_sided_edge_le_0']:.3f}.",
       "- Per era: " + "; ".join(f"{e['era']}: n={e['n']}, hit {pct(e['hit'])}, edge {dp(e['edge'])}" for e in a["per_era"]),
       "- Verdict: edge not distinguishable from zero and flips sign across eras. Not confirmed.", "",
       "## 3. Real-alt leg-type scorecard (Parliament side-first, both sides pooled)", "",
       "| Sport | Market | Coverage | N | Hit | Ask | Edge | Wilson 95% | Proposal | Adj |", "|---|---|---|---:|---:|---:|---:|---|---|---:|"]
for t in P["leg_types"]:
    md.append(f"| {t['sport']} | {t['market']} | {t['coverage']} | {t['n']} | {pct(t['hit_rate'])} | {pct(t['avg_ask'])} | {dp(t['edge_vs_ask'])} | [{pct(t['wilson_lo'])}, {pct(t['wilson_hi'])}] | {t['label']} | {t['ranking_adjustment']:+.4f} |")
md += ["", "Unfiltered NBA prop Over alt rungs (Dec 16-27 2026; no model lean available because prop OOS ends Apr 12 2026 and rungs are Over-only):", ""]
for t in P["prop_book_baseline_unfiltered"]:
    md.append(f"- {t['market']}: n={t['n']}, hit {pct(t['hit_rate'])}, ask {pct(t['avg_ask'])}, edge {dp(t['edge_vs_ask'])}")
md += ["", "Side split and book baselines: round3/alt_legtype_scorecard.csv. Proposal file: research/live_snipe/alt_legtype_edge.json (not wired into live code).", "",
       "## 4. LLM senators with unstructured pregame injury text (NBA spreads, Dec 2026 pre-holdout)", "",
       f"- n={L.get('n')} games with ESPN injury text captured before tip. Parliament {pct(L['parl_acc'])}, Senate {pct(L['senate_acc'])}, 80/20 blend {pct(L['blend_acc'])}.",
       f"- Brier: Parliament {L['parl_brier']:.4f}, blend {L['blend_brier']:.4f}, Senate {L['senate_brier']:.4f}. Disagreements {L.get('n_disagree')}, senate right {pct(L.get('senate_right_when_disagree', float('nan')))}.",
       "- Verdict: injury-text senators did not help; do not add to the government.", ""]
(R3 / "ROUND3_RESULTS.md").write_text("\n".join(md))
print("\n".join(md))

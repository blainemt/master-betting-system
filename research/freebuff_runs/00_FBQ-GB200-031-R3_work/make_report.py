"""Build GB200-031-R3 lane report from compact JSON outputs."""
from __future__ import annotations
import json
import os

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-031-R3_work")
OUT = os.path.join(ROOT, "research", "gb200_zero_miss", "lane_reports",
                   "00_FBQ-GB200-031-R3_nfl_G_minute.md")

S = json.load(open(os.path.join(HERE, "refill3_summary.json")))
H = json.load(open(os.path.join(HERE, "refill3_holdout_eval.json")))
R2 = json.load(open(os.path.join(HERE, "redteam_r2_audit.json")))
RL = json.load(open(os.path.join(HERE, "redteam_ledgers_audit.json")))
R3 = json.load(open(os.path.join(HERE, "redteam_r3_own.json")))

u = S["universes"]
c = S["new_variant_counts"]
bh = S["bh_pass"]
vc = H["verdict_counts"]


def pct(x, d=4):
    if x is None:
        return "n/a"
    return f"{float(x):.{d}f}"


def signed_c(x):
    if x is None:
        return "n/a"
    return f"{float(x)*100:+.2f}c"

def signed_pp(x):
    if x is None:
        return "n/a"
    return f"{float(x)*100:+.2f}pp"


lines = []
lines.append("# 00_FBQ-GB200-031-R3 — NFL G_minutes_rest (refill pass 3): NEW venue/trailing-form/player-density variants + red-team of R2\n")
lines.append("**Lane:** GB200-031 (`G_minutes_rest`, **NFL only**, never pooled with other sports) · **Refill pass 3** · **Date:** 2026-12-30 PT · **Research only:** no bets, no orders, no database writes, no live-system edits, no git commit/push.\n")
lines.append("New versioned report (`00_FBQ-GB200-031-R3_nfl_G_minute.md`); prior lane reports/ledgers were read only and not modified. Work dir: `research/freebuff_runs/00_FBQ-GB200-031-R3_work/` (scripts + compact ledgers + JSON summaries; no raw prediction dumps).\n")

lines.append("## Summary\n")
lines.append("- **Refill scope — NEW variants only, no repeated tests:** Prior GB200-031 passes tested 242 (pass 0) + 303 defined / 301 non-empty (R1) + 309 defined / 282 non-empty (R2) variants. This R3 pass adds only new pregame-knowable feature families and new masks: **2026 venue/context** (dome/indoor roof, neutral site, division game, grass surface, kickoff window), **trailing team form from strictly prior 2026 games** (previous-game margin/blowout, win/loss streak, trailing 3-game combined total, offense/defense points), **player-level recent game density from strictly prior dates** (three-in-twelve, 2+ games in 14 days), **new rest/family/side refinements of the R2 BH candidate**, **2026 entry timing/model/cal/protected/live extensions**, and on `fs_parlay_legs` **reconstructed strictly-prior player/family hit-rate and line-relation features** plus new role/usage/rest/weather/implied-total combinations.\n")
lines.append(f"- **Variant count:** **{c['total_defined']} defined / {c['total_nonempty']} non-empty** (A {c['A_defined']}/{c['A_nonempty']}, B {c['B_defined']}/{c['B_nonempty']}, C {c['C_defined']}/{c['C_nonempty']}, D {c['D_defined']}/{c['D_nonempty']}). Excluded 17 masks identical to R1/R2 definitions ({c['skipped_identical_to_prior']['A']} A, {c['skipped_identical_to_prior']['B']} B), {c['r3_duplicate_masks']} duplicate masks inside R3, and {c['C_duplicate_of_prior_nonempty']} C rows with results identical to prior C ledgers. **Unique new evaluations = {c['total_unique_new']}** (A {c['A_unique_new']}, B {c['B_unique_new']}, C {c['C_unique_new']}, D {c['D_nonempty']}). **Confirmatory family M = {S['confirmatory_M']}** (A+B unique new masks).\n")
lines.append(f"- **Multiple testing (conservative p = max(game-cluster p, exact one-sided binomial p) for A/B; max(game-cluster two-sample p, two-proportion z p) for C/D):**\n")
lines.append(f"  - **A/B confirmatory (M={S['confirmatory_M']}):** BH q=0.10 — **A 0 pass**, **B family 3 / combined 2 pass**, **combined A+B 2 pass**; **Bonferroni (0.05/{S['confirmatory_M']} = {S['bonf_threshold']:.6f}) 2 pass** (same two B masks).\n")
lines.append(f"  - **C/D descriptive:** C 0 BH pass; D 2 BH pass (historical `book_contract` descriptive only; no holdout).\n")
lines.append(f"- **This pass's two BH/Bonferroni survivors are both subsets of the R2 candidate and are NOT CONFIRMED.** `r3_prior_low_spread_ge7_Receiving` (B: n=177, hit 97.18% vs ask 89.94%, **+7.24c**) and `r3_prior_low_spread_ge7_side_no` (B: n=186, hit 97.31% vs ask 90.29%, **+7.02c**) are 177/222 (Jaccard 0.797) and 186/222 (Jaccard 0.838) overlaps of `r2_prior_hit_low_spread_ge7`. In the real-ticket universe A the same rules are **still negative** (Receiving A n=29, 86.21% vs 88.66%, **−2.45c**; side_no A n=34, 88.24% vs 89.06%, **−0.82c**, LOO sign flips both ways, top-game/date share 47%), and the historical `fs_parlay_legs` analog (`r3_fs_prior_low_spread_ge7`) does **not** replicate: C n=436, hit 73.62%, **−0.65pp** vs complement, p_cons 0.784, folds F1 +2.01pp / F2 −3.79pp; D n=20008, 0.00pp. Both have **0-2 holdout legs** -> **INCONCLUSIVE** on holdout. Treat as a recurring Kalshi-props-only lead with a cross-universe sign flip, not a proven 80%+ ladder rule.\n")
lines.append(f"- **Frozen rules scored once on the untouched holdout:** {S['frozen_n']} rules (12 A + 12 B); verdicts: **INCONCLUSIVE {vc.get('INCONCLUSIVE',0)}, NOT CONFIRMED {vc.get('NOT CONFIRMED',0)}, CONFIRMED {vc.get('CONFIRMED',0)}.** The holdout is still **{H['holdout_rows']} band legs / {H['holdout_games']} game / {H['holdout_dates']} date (2026-12-28 NYG-DET)**, baseline hit {pct(H['holdout_baseline']['hit'])} vs price {pct(H['holdout_baseline']['price'])} ({signed_c(H['holdout_baseline']['edge'])}), so the n>=10 confirmation bar is met only by broad rules covering most of the 24 legs.\n")
lines.append("- **Consistent negative descriptive cell (not an edge, not certified):** `r3_off_cold_Rushing` (team scored <=17 points/game over its prior 3 games, Rushing family) is negative in both 2026 universes: A n=12, hit 75.00% vs 87.67% (**−12.67c**, 8 games, bootstrap CI [−40.37c, +6.14c]), B n=118, hit 79.66% vs 90.32% (**−10.66c**, 16 games / 13 dates, LOO −11.89c..−9.30c, bootstrap CI [−15.93c, −2.78c], p_cons 0.0097). It did **not** pass combined BH (q=0.198 > 0.10) and has **0 holdout legs** -> INCONCLUSIVE. It is the only new cell with a same-sign direction in both universes; an 'avoid' signal to monitor, not a positive keep rule.\n")
lines.append("- **Red-team of R2 (pass 2):** R2 ledger has 179 non-empty variants, 1 combined BH/Bonferroni pass, 16 frozen rules scored on the same 1-game holdout -> 12 INCONCLUSIVE, 4 NOT CONFIRMED, 0 CONFIRMED. R2's top fold-stable A cells fail cross-universe replication or are date-concentrated: `r2_lead_ge12` has 70.7% of legs on one date and has n=0 in B; `r2_week_ge15_side_yes` is negative in A (−12.61c) but positive in B (+5.68c); `r2_implied_le19_Rushing` is −8.00c in A but +3.34c in B; `r2_protected_prop` is A-only (n=0 in B). **No R1 or R2 rule is CONFIRMED for NFL 80-95% legs.**\n")
lines.append("- **80-95% target progress (plain):** still **0 CONFIRMED positive edge** in the NFL 80-95% band from minutes/role/rest/three-in-four/blowout/venue/trailing-form filters. New venue, trailing team-form, and player recent-density features did not beat the ~−2c to −5c baseline gap vs real asks in A. Measured progress: the R3 red-team adds an independent historical-season check (`fs_parlay_legs`) that rejects the R2 props lead; the only statistically certified cells remain a Kalshi-props-only pattern with opposite sign in the real-ticket universe. More real 2026 ticket games and post-2026-12-28 holdout dates are needed before any 80%+ leg can be called 'right side' from these filters.\n")

lines.append("## Data and method\n")
lines.append(f"- Read-only derived inputs: `inputs/real_distinct_legs.parquet`, `inputs/kalshi_legs_85_95.csv.gz`, `inputs/fs_parlay_legs.parquet`, and `data/raw/nfl_games.csv` (schedule/venue/scores only). No database opened or modified.\n")
lines.append(f"- Universes (NFL only): **A** real distinct legs 0.80-0.95 discovery: n={u['A_real_band_discovery']['n']}, hit {pct(u['A_real_band_discovery']['hit'])}, price {pct(u['A_real_band_discovery']['price'])}, {u['A_real_band_discovery']['games']} games / {u['A_real_band_discovery']['dates']} dates. **B** Kalshi 85-95c real asks: n={u['B_kalshi85_95']['n']}, hit {pct(u['B_kalshi85_95']['hit'])}, ask {pct(u['B_kalshi85_95']['price'])}, {u['B_kalshi85_95']['games']} games / {u['B_kalshi85_95']['dates']} dates. **C** fs_parlay_legs NFL 0.80-0.95 historical: n={u['C_fs_hi']['n']}, hit {pct(u['C_fs_hi']['hit'])}, book ask {pct(u['C_fs_hi']['price'])}, {u['C_fs_hi']['games']} games (descriptive only; `price_source=book_contract`, no synthetic-ask/fair rows). **D** fs_parlay_legs NFL all: n={u['D_fs_all']['n']} (descriptive only). **HOLD** untouched real band on/after 2026-12-28: {H['holdout_rows']} legs / {H['holdout_games']} game / {H['holdout_dates']} date.\n")
lines.append("- New R3 pregame features: `indoor` (roof dome/closed), `neutral_site`, `div_game`, `grass`, kickoff window from 2026 schedule `gametime`; strictly-prior team form (previous-game margin/blowout win/loss, win/loss streak, trailing 3-game combined total, offense/defense points); player-level prior game counts in 12/14 days from strictly earlier pre-holdout player dates; `fs_parlay_legs` strictly-prior player/family hit-rate and line-relation, plus `player_dense14`. All filters use pregame-knowable fields; post-game fields (`game_margin`, `blowout20`) are never used as filters.\n")
lines.append("- P-values: A/B `p_cons = max(cluster p vs price, exact one-sided binomial p)`; BH q=0.10 within family and combined A+B confirmatory family (M={} unique new masks); Bonferroni alpha 0.05/M = {:.6f}. Folds: 3 chronological folds for A/B (by ET game date); 3 seasons for C/D. Masks deduped against R1/R2 definitions and prior result signatures. Holdout scored once after rules were frozen; never used to choose/tune rules.\n".format(S["confirmatory_M"], S["bonf_threshold"]))
lines.append("- No synthetic-ask/fair ROI claim: A uses real Kalshi ask (`real_distinct_legs.price`), B uses real Kalshi `ask`; C/D use `book_contract` asks and are labeled descriptive (`edge_vs_comp` is a hit-rate difference vs complement, not an ROI/EDGE claim). No maker-priced claim, so no maker adverse-selection simulation needed.\n")

lines.append("## Candidate filter table — R3 frozen rules scored once on holdout\n")
lines.append("All are **NFL**. Verdict rule: CONFIRMED requires combined BH q<=0.10, fold-stable discovery, same sign, |holdout edge|>=0.5c, not a negative control, and holdout n>=10; n<10 -> INCONCLUSIVE; otherwise NOT CONFIRMED.\n")
lines.append("| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |")
lines.append("|---|---|---|---|---|---|")
for r in H["candidates"]:
    fs = "yes" if r["fold_stable"] else "no"
    if r["folds"]:
        fs += f" ({r['folds']})"
    if r["holdout_n"] == 0:
        ho = "0 / n/a / n/a"
    else:
        ho = f"{r['holdout_n']} / {pct(r['holdout_hit'])} / {pct(r['holdout_price'])}"
    lines.append(f"| NFL | `{r['variant']}` ({'A' if r['family']=='A_real_band' else 'B'}) | {r['discovery_n']} / {pct(r['discovery_hit'])} / {pct(r['discovery_price'])} | {fs} | {ho} | **{r['verdict']}** |")
lines.append("")
lines.append(f"Verdict counts: **{vc}**. No A rule passed BH/Bonferroni. The two B combined BH/Bonferroni survivors are both subsets of the earlier R2 Kalshi-props candidate and have holdout n<=1, so they are INCONCLUSIVE on holdout and fail cross-universe A replication (see red-team below).\n")

lines.append("## Discovery top cells (NFL, unique new masks; descriptive)\n")
lines.append("### A — real 2026 band 0.80-0.95 (real asks, top |edge|)\n")
lines.append("| Rule | n | hit | price | edge (c) | games | dates | BH q combined | fold stable |")
lines.append("|---|---|---|---|---|---|---|---|---|")
for r in S["top_A"][:12]:
    lines.append(f"| `{r['variant']}` | {r['n']} | {pct(r['hit'])} | {pct(r['price'])} | {signed_c(r['edge'])} | {r['games']} | {r['dates']} | {r['bh_q_combined']} | {'yes' if r['fold_stable'] else 'no'} |")
lines.append("\n### B — Kalshi 85-95c (real asks, top |edge|)\n")
lines.append("| Rule | n | hit | price | edge (c) | games | dates | p_cons | BH q comb | fold stable |")
lines.append("|---|---|---|---|---|---|---|---|---|---|")
for r in S["top_B"][:14]:
    lines.append(f"| `{r['variant']}` | {r['n']} | {pct(r['hit'])} | {pct(r['price'])} | {signed_c(r['edge'])} | {r['games']} | {r['dates']} | {r['p_cons']} | {r['bh_q_combined']} | {'yes' if r['fold_stable'] else 'no'} |")
lines.append("\n### C — fs_parlay_legs NFL historical 0.80-0.95 (book_contract descriptive; no holdout)\n")
lines.append("| Rule | n | hit | price | diff vs comp (pp) | games | p_cons | BH q | fold stable |")
lines.append("|---|---|---|---|---|---|---|---|---|")
for r in S["top_C"][:12]:
    lines.append(f"| `{r['variant']}` | {r['n']} | {pct(r['hit'])} | {pct(r['price'])} | {signed_pp(r['edge_vs_comp'])} | {r['games']} | {r['p_cons']} | {r['bh_q_family']} | {'yes' if r['fold_stable'] else 'no'} |")
lines.append("\nC BH pass 0. C/D are historical descriptive support only and are not scored on the 2026 holdout.\n")
lines.append("### D — fs all rows (descriptive; BH pass 2 of 28, no holdout)\n")
lines.append("| Rule | n | hit | price | diff vs comp (pp) | games | p_cons | BH q | fold stable |")
lines.append("|---|---|---|---|---|---|---|---|---|")
for r in S["top_D"][:4]:
    lines.append(f"| `{r['variant']}` | {r['n']} | {pct(r['hit'])} | {pct(r['price'])} | {signed_pp(r['edge_vs_comp'])} | {r['games']} | {r['p_cons']} | {r['bh_q_family']} | {'yes' if r['fold_stable'] else 'no'} |")
lines.append("\nThese D rows are `book_contract` descriptive hit-rate differences vs complement (side-conditioned; not a real-ask ROI/EDGE claim) and have no 2026 holdout coverage. Unconditioned D rules have hit=0.50 by construction (both sides present) and are uninformative.\n")

lines.append("## Red-team of R2 (pass 2) candidate and ledgers\n")
cand = R2["r2_prior_hit_low_spread_ge7"]
lines.append("| Check | B (Kalshi 85-95) | A (real 0.80-0.95) |")
lines.append("|---|---|---|")
b = cand["B_kalshi85_95"]; a = cand["A_real_band"]
lines.append(f"| n / games / dates | {b['n']} / {b['games']} / {b['dates']} | {a['n']} / {a['games']} / {a['dates']} |")
lines.append(f"| hit / price / edge | {pct(b['hit'])} / {pct(b['price'])} / **{signed_c(b['edge'])}** | {pct(a['hit'])} / {pct(a['price'])} / **{signed_c(a['edge'])}** |")
lines.append(f"| top game / date share | {b['top_game_share']:.3f} / {b['top_date_share']:.3f} | {a['top_game_share']:.3f} / {a['top_date_share']:.3f} |")
lines.append(f"| leave-one-game-out edge | {b['loo_game_edge']} | {a['loo_game_edge']} |")
lines.append(f"| leave-one-date-out edge | {b['lodo_date_edge']} | {a['lodo_date_edge']} |")
lines.append(f"| same sign all LOO / LODO | {b['same_sign_all_loo']} / {b['same_sign_all_lodo']} | {a['same_sign_all_loo']} / {a['same_sign_all_lodo']} |")
lines.append(f"| game-bootstrap 95% CI | {b['boot_ci95_game']} | {a['boot_ci95_game']} |")
lines.append(f"| families | " + "; ".join(f"{k} n={v['n']} {signed_c(v['edge'])}" for k, v in b['family'].items()) + " | " + "; ".join(f"{k} n={v['n']} {signed_c(v['edge'])}" for k, v in a['family'].items()) + " |")
lines.append("")
lines.append("- **R3 refinements (BH/Bonferroni survivors) remain B-only and A-negative:**\n")
for nm in ["r3_prior_low_spread_ge7_Receiving", "r3_prior_low_spread_ge7_side_no"]:
    x = R3[nm]
    ba = x["B_kalshi85_95"]; aa = x["A_real_band"]
    ov = x.get("overlap_with_r2_candidate_B", {})
    lines.append(f"  - `{nm}`: B n={ba['n']}, {pct(ba['hit'])} vs {pct(ba['price'])} (**{signed_c(ba['edge'])}**), LOO {ba['loo_game_edge']}, CI {ba['boot_ci95_game']}, overlap with R2 candidate {ov.get('overlap_n')}/{ov.get('r2_n')} (Jaccard {ov.get('jaccard')}); A n={aa['n']}, {pct(aa['hit'])} vs {pct(aa['price'])} (**{signed_c(aa['edge'])}**), top-date share {aa['top_date_share']:.3f}, LOO {aa['loo_game_edge']} (sign flips).\n")
lines.append("- **Historical-season analog does not replicate:** `r3_fs_prior_low_spread_ge7` on `fs_parlay_legs` 0.80-0.95 (C): n=436, hit 73.62%, book ask 83.77%, **−0.65pp vs complement**, p_cons=0.784, BH q=0.984, fold stable **no** (F1 +2.01pp, F2 −3.79pp). D all rows: n=20008, 0.00pp. Strictly-prior hit rate `r3_fs_prior_hit_low` (C n=1812) is −3.04pp vs complement, p_cons=0.474. The reconstructed `fs_prior_hit>=0.95` has n=0 in the C band.\n")
lines.append("- **R2 top fold-stable A cells:** audit (discovery only) shows date concentration or cross-universe sign flip:\n")
lines.append("| Rule | A n | A edge | A top-date share | A bootstrap 95% CI | B n | B edge |")
lines.append("|---|---|---|---|---|---|---|")
for x in R2["r2_top_A_audit"]:
    lines.append(f"| `{x['variant']}` | {x['A']['n']} | {signed_c(x['A']['edge'])} | {x['A']['top_date_share']} | {x['A']['boot_ci95']} | {x['B']['n']} | {signed_c(x['B']['edge'])} |")
lines.append("")
lines.append(f"- **R2 ledger audit:** R2 defined {RL['r2_variants_defined']} / non-empty {RL['r2_variants_nonempty']} A+B variants; BH family pass {RL['r2_bh_family_pass']}, combined pass {RL['r2_bh_combined_pass']}, Bonferroni pass {RL['r2_bonf_pass']}; frozen {RL['r2_frozen_n']}; holdout verdicts {RL['r2_holdout_verdicts']} on {RL['r2_holdout_rows']} legs / {RL['r2_holdout_games']} game. R2 had no CONFIRMED rule.\n")
lines.append("- **R3 consistent negative signal (`r3_off_cold_Rushing`)**: A n=12, −12.67c (8 games, CI [−40.37c, +6.14c]); B n=118, −10.66c (16 games, LOO −11.89c..−9.30c, CI [−15.93c, −2.78c], p_cons 0.0097, combined BH q=0.198). Not BH-certified and 0 holdout legs -> **INCONCLUSIVE / not confirmed**. `r3_off_hot_Rushing` is negative in A (−25.83c, n=23, CI [−41.47c, −10.97c]) but positive in B (+2.60c, n=496), so it is a cross-universe sign flip, not a reliable avoid rule. `r3_indoor_Passing` is −19.30c in A (n=23, CI [−33.50c, −6.39c]) but −0.35c in B (n=125), so NOT cross-universe.\n")

lines.append("## Variant count\n")
lines.append(f"- **Prior GB200-031:** pass 0 = 242 variants (169 A+B confirmatory, 52 fs_hi, 21 fs_all); R1 = 303 defined / 301 non-empty (190 A+B confirmatory, M=190); R2 = 309 defined / 282 non-empty (150 A+B unique new, M=150).\n")
lines.append(f"- **This R3 refill (NEW only):** {c['total_defined']} defined / {c['total_nonempty']} non-empty: A {c['A_defined']}/{c['A_nonempty']}, B {c['B_defined']}/{c['B_nonempty']}, C {c['C_defined']}/{c['C_nonempty']}, D {c['D_defined']}/{c['D_nonempty']}. Excluded 17 masks identical to R1/R2 definitions ({c['skipped_identical_to_prior']['A']} A, {c['skipped_identical_to_prior']['B']} B), {c['r3_duplicate_masks']} duplicate masks inside R3, {c['C_duplicate_of_prior_nonempty']} C signature matches to prior C ledgers. **Unique new evaluations = {c['total_unique_new']}** (A {c['A_unique_new']}, B {c['B_unique_new']}, C {c['C_unique_new']}, D {c['D_nonempty']}).\n")
lines.append(f"- **Confirmatory family M = {S['confirmatory_M']}** (A+B unique new masks); BH q=0.10 pass: A 0, B 3 family / 2 combined, combined 2; Bonferroni 0.05/{S['confirmatory_M']} pass: 2 (same B subsets). C/D BH passes: C 0, D 2 (descriptive).\n")
lines.append(f"- **Newly frozen and scored once on holdout:** {S['frozen_n']} rules; verdicts {vc}.\n")

lines.append("## Guardrails\n")
lines.append("- Read-only on all inputs and databases (none opened/modified); no recorder, watchdog, port 8787, live model, running process, or other agents' processes touched; no bets/trading APIs; no git commit/push; no credential files read or printed.\n")
lines.append("- No synthetic-ask ROI/EDGE claim (`translated_main_fair` zero-vig rows not used); A/B use real Kalshi asks only; C/D labeled descriptive `book_contract`; no maker-priced ROI/EDGE claim so maker simulator not needed.\n")
lines.append("- Holdout rows (2026-12-28, 24 band legs / 1 game) scored only once after R3 rules were frozen; never used to choose/tune variants. Prior R2 holdout results are reported from R2's saved JSON, not re-scored.\n")
lines.append("- ET slate dates from game keys/`gameday` as stored; no raw UTC `[:10]` slicing on box-score JSONs. No recursive grep over `data/` or `*.db`.\n")
lines.append("- Disk hygiene: no raw prediction CSV/parquet dumps created; only compact ledgers (CSV), summary/eval JSONs, scripts, and this report remain.\n")

lines.append("## Files\n")
lines.append("- Script: `research/freebuff_runs/00_FBQ-GB200-031-R3_work/gb200_031_r3_refill3.py`\n- Red-team script: `research/freebuff_runs/00_FBQ-GB200-031-R3_work/redteam_r3_own.py`\n- Report builder: `research/freebuff_runs/00_FBQ-GB200-031-R3_work/make_report.py`\n- Outputs: `refill3_summary.json`, `refill3_frozen_rules.json`, `refill3_holdout_eval.json`, `redteam_r2_audit.json`, `redteam_ledgers_audit.json`, `redteam_r3_own.json`, `variant_ledger_ab.csv`, `variant_ledger_c.csv`, `variant_ledger_d.csv`, `refill3_run.log` in the same work dir.\n- Ledger: one summary record `GB200-031-R3_refill3` in `research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl`.\n")

with open(OUT, "w") as f:
    f.write("\n".join(lines))
print("wrote", OUT, len("\n".join(lines)), "chars")

#!/usr/bin/env python3
"""Generate the GB200-013 refill-2 markdown report from the work-dir outputs."""
import json, csv, os, collections, hashlib

OUT = os.path.dirname(os.path.abspath(__file__))
BASE = '/workspace/master-betting/research'
DEST_DIR = f'{BASE}/gb200_zero_miss/lane_reports'
DEST = f'{DEST_DIR}/00_FBQ-GB200-013-R2.md'

disc_sum = json.load(open(f'{OUT}/discovery_summary.json'))
disc_rows = list(csv.DictReader(open(f'{OUT}/refill2_variant_ledger.csv')))
pbp_rows = {r['name']: r for r in csv.DictReader(open(f'{OUT}/pbp_refill2_ledger.csv'))}
frozen = json.load(open(f'{OUT}/frozen_rules_refill2.json'))
fsha = open(f'{OUT}/frozen_rules_refill2.sha256').read().strip()
hold = json.load(open(f'{OUT}/holdout_eval_refill2.json'))
hold_by_id = {r['id']: r for r in hold['results']}
post = json.load(open(f'{OUT}/post_holdout_checks.json'))
post_by_id = {r['id']: r for r in post['rules']}
rt = json.load(open(f'{OUT}/redteam_discovery_r2.json'))
price_prior = list(csv.DictReader(open(
    f'{BASE}/freebuff_runs/gb200_013_refill1_nhl_live_state_work/live_price_comparison_refill.csv')))

# pre-holdout strict screen count
def minseason(r):
    ss = json.loads(r['season_stats']) if r.get('season_stats') else {}
    hs = [v['hit'] for v in ss.values() if v.get('games', 0) >= 10]
    return min(hs) if hs else None

strict = 0
for r in disc_rows:
    if not r.get('n_snap') or int(r['n_snap']) == 0:
        continue
    p = pbp_rows.get(r['name'], {})
    ph = float(p['hit']) if p and p.get('hit') else None
    ms = minseason(p) if p else None
    if (float(r['hit']) >= 0.97 and r['fold_stable'] == 'True' and int(r['n_games']) >= 8
            and ph is not None and ph >= 0.97 and ms is not None and ms >= 0.97):
        strict += 1

# family summary
fams = collections.OrderedDict()
for r in disc_rows:
    f = r['family']
    if f not in fams:
        fams[f] = {'n': 0, 'nonempty': 0, 'pass97': 0, 'stable': 0, 'bh': 0,
                   'strict': 0, 'best': None}
    fm = fams[f]
    fm['n'] += 1
    if r.get('n_snap') and int(r['n_snap']) > 0:
        fm['nonempty'] += 1
    if r['pass97'] == 'True':
        fm['pass97'] += 1
    if r['fold_stable'] == 'True':
        fm['stable'] += 1
    if r['bh_pass'] == 'True':
        fm['bh'] += 1
    p = pbp_rows.get(r['name'], {})
    ph = float(p['hit']) if p and p.get('hit') else None
    ms = minseason(p) if p else None
    ok = (r.get('n_snap') and int(r['n_snap']) > 0 and float(r['hit']) >= 0.97
          and r['fold_stable'] == 'True' and int(r['n_games']) >= 8
          and ph is not None and ph >= 0.97 and ms is not None and ms >= 0.97)
    if ok:
        fm['strict'] += 1
    if r.get('n_snap') and int(r['n_snap']) > 0:
        # prefer strict pre-holdout candidates; rank by games, hit, PBP
        key = (1 if ok else 0, int(r['n_games']) if ok else float(r['hit']),
               float(r['hit']), ph or 0, int(r['n_games']))
        if fm['best'] is None or key > fm['best'][0]:
            fm['best'] = (key, r['name'], int(r['n_snap']), int(r['n_games']),
                          float(r['hit']), ph)

# MR table rows
lines = []
def pct(x):
    return 'n/a' if x in (None, '') else f"{float(x) * 100:.2f}%"

lines.append('# 00_FBQ-GB200-013-R2 — GB-200 zero-miss refill pass 2: NHL E_live_state\n')
lines.append('**Lane:** 00_FBQ-GB200-013-R2 (GB200-013 refill 2, E_live_state, **NHL only**) · '
             '**Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, '
             'no live-service edits, no git operations.**\n')
lines.append('This is a new versioned report. Existing `GB200-013.md`, `00_FBQ-GB200-013-R1.md` '
             'and all other lane reports were read only and are unchanged. This pass read prior '
             'lane reports and the prior `outputs/` sweep ledgers (`leg_filter_scan_nhl.csv`, '
             '`leg_filter_stability_discovery.csv`, `leg_filter_eval.json`; pregame ticket-leg '
             'filters, no live-state overlap) and tested NEW variants / red-team checks only.\n')

lines.append('## Summary\n')
lines.append(f"- **Refill scope (new variants only):** **{disc_sum['variant_count']} new discovery variants** in 12 families "
             f"(F new time cells, G next-snapshot confirmation, H repeated-observation count, I clock-boundary safety, "
             f"J any-goal quiet time, K lead history, L capture coverage, M momentum/no-shrink on new bases, N composites, "
             f"O total-goal context, P sustain thresholds, Q negative controls). **0 name collisions** with the prior "
             f"121 pass-0 + 138 refill-1 variants (259 prior names). **{disc_sum['m_nonempty']}/{disc_sum['variant_count']}** "
             f"non-empty; **{disc_sum['pass97_count']}** hit >=97% in discovery; **{disc_sum['bh_pass_count']}** pass BH "
             f"q=0.10 and **{disc_sum['bonf_pass_count']}** pass Bonferroni within this pass; **{strict}** pass the strict "
             f"pre-holdout screen (discovery hit>=97%, fold-stable, discovery games>=8, PBP overall>=97%, PBP min-season>=97%).")
lines.append('- **Universe (real derived captures, read-only):** discovery = **15,726 raw NHL in-states -> 10,045 dedup states '
             '(6,637 with a leader and final result), 97 games, 16 ET dates (2026-12-09..2026-12-27)**. '
             'Holdout = **3,263 raw -> 2,100 dedup states, 18 games, 2 ET dates (2026-12-28, 2026-12-29)**. '
             'All dates come from `start_utc` converted to America/New_York ET (0 mismatches vs supplied `date` in discovery). '
             'Holdout was not read for selection; the 28 frozen rules + sha256 were written first '
             f'(`frozen_rules_refill2.json`, sha256 `{fsha[:16]}...`) and then scored ONCE.')
lines.append(f"- **Holdout verdicts (28 frozen rules, strict R2 criteria):** **CONFIRMED = {post['summary']['confirmed_count']}**, "
             f"**NOT CONFIRMED = {post['summary']['not_confirmed_count']}**, "
             f"**INCONCLUSIVE = {post['summary']['inconclusive_count']}**. "
             "CONFIRMED: `F4 P3>=3 <=6:00`, `G3 P3>=2 <=5:00 next-snapshot confirm` (97.17%, marginal), "
             "`M1 P3>=2 <=3:00 no-shrink`, `M2 P3>=2 <=3:00 trailing no goal 300s`, `M3 P3 exact 2 <=5:00 no-shrink`, "
             "`M4 P3>=1 <=3:00 no-shrink`, `N1 P3>=2 <=5:00 no-shrink & no recent trailing goal`, "
             "`N2 P3>=2 <=5:00 no-shrink & next-snapshot confirm`, `O1 P3>=2 <=3:00 total>=6`, "
             "`P1 P3>=2 <=3:00 2+ margin held >=120s`, `P2 P3>=3 <=5:00 3+ margin held >=60s`.")
lines.append('- **Every holdout miss (all 17 NOT CONFIRMED rules) comes from ONE game: NSH @ TB on 2026-12-29** '
             '(TB led 4-2 in P3, NSH tied in regulation, NSH won in shootout 5-4). This includes the broad late 2-goal states. '
             'Simple new filters do NOT rescue them: `next_confirm` at <=10:00 (94.24%) and <=5:00 (97.17% marginal), '
             '`sec>=10` (94.00%/96.46%), `quiet` (92.98-94.94%), `lead_changes=0` (96.69%), `was_behind=False` (95.00%), '
             '`led_since_p2` (95.88%), `cov30_600` (96.69%), `obs>=2` (94.44%), new cells `P3>=2 <=8:00` (95.43%) and '
             '`<=6:00` (96.40%), and exact-2 `<=8:00` (89.61%) all fail holdout. Only `lead_shrank=False` '
             '(current margin = game peak, i.e. the lead has not shrunk) or `trailing_recent=False` (at <=3:00) '
             'exclude the comeback states and pass holdout.')
lines.append('- **Key red-team catch — prior pass-0 PBP scan bug:** the pass-0 PBP script reset the score at the start of each '
             'period, so P3 states were evaluated from 0-0 instead of the cumulative score. Its stored PBP support overstated '
             'P3 rules (e.g. `P3 lead>=3 any` stored 99.55% vs corrected 99.32%; `P3 exact 3` 99.40% vs 98.92%; '
             '`P3 lead>=2 any` 98.33% vs 97.49%). The refill-1 and refill-2 trackers stream cumulative scores and reproduce the '
             'refill-1 stored PBP exactly (14/14 rules, 0 mismatches); all R2 PBP numbers use the corrected tracker.')
lines.append('- **Prior rule re-verdict under stricter R2 criteria** (requires PBP min-season >=97% and holdout games >=5; '
             'all holdout numbers are stored prior results, not a new holdout read): refill-1 CONFIRMED drops 8 -> 5: '
             '`R4 late2_noshrank`, `R5 P3 2+ 1:00-3:00`, `R6 late1_norecent`, `R8 P3>=3 total>=6` remain CONFIRMED; '
             '`R7`, `R10` become INCONCLUSIVE (only 3-4 holdout games); `R11` (PBP min-season 96.54%) and `R14` '
             '(PBP min-season 95.19%) become NOT CONFIRMED. Pass-0: `P3>=3 any` and `P3 exact 3 any` remain CONFIRMED '
             '(corrected PBP 99.32%/98.92%, holdout 9g/7g 100%); `P3>=4 any` becomes INCONCLUSIVE (4 holdout games); '
             '`P3>=2 <=5:00`, `<=10:00`, `1-goal <=1:00/<=2:00`, `P3>=2 any`, `P2>=3 any` remain NOT CONFIRMED.')
lines.append('- **Multiple testing across all passes:** **392 testable variants** (121 pass-0 + 130 non-empty refill-1 + 141 refill-2). '
             'Combined BH q=0.10: **11 pass** (2 pass-0, 1 refill-1, 8 refill-2); combined Bonferroni: **7 pass**. '
             'All passing variants are P3 lead>=2/late or P3 3+ states; no P1/P2 variant passes. '
             'Within refill-2 alone 9 BH passes; one (`P3>=1 <=5:00 lead_shrank=False`) drops out after combined correction.')
lines.append('- **Live prices:** the derived `joined_ladder` raw files (Dec 9-13 SPREAD ladders used in pass 1) are no longer '
             'present on disk (only `coverage_ladder_latest.json` and `mapping.json` remain), so no new price join is possible '
             'for the new rules. Discovery/holdout price = **n/a** for all new R2 rules. Prior pass-1 proxy table (leading-team '
             '-1.5 spread yes-ask, win-by-2+ proxy, NOT live moneyline) remains the only real live-ladder price evidence '
             '(examples: R4 noshrank ask 0.9321 n=77; R5 0.9221 n=28; R6 0.8641 n=41; R8 0.9833 n=86). '
             'The 9 live KXNHLGAME ticket legs in `real_distinct_legs` (Oct 28-Dec 26, 8/9 hit, mean price ~0.94) are not '
             'joined to game-state snapshots. **No ROI/EDGE claim is made.** No synthetic-ask (`fair==ask`) rows used; '
             'no maker-priced claim, so maker fill simulation is not applicable.')
lines.append('- **Bottom line for the NHL ladder:** treat **3+ goal P3 leads** (any time, <=6:00, exact 3/4) as the 97%+ anchors. '
             'For 2-goal P3 leads, require **`lead_shrank=False` (current margin = game peak)** or `trailing_recent=False`, '
             'preferably at <=3:00 (M1/M2/N1/N2), and do not treat a 2-goal lead that has shrunk from an earlier 3-goal lead as '
             'a lock. A 1-goal lead is not a zero-miss state even at <=3:00 with no shrink (M4 holdout 100% on 13g but '
             'PBP 98.14%, one season 97.46%; risk remains). Holdout is only 18 games and all failures are one game, so these are '
             'directionally confirmed, not proven edges.\n')

# Candidate table
lines.append('## Candidate table (28 frozen refill-2 rules; NHL only)\n')
lines.append('| Sport | Rule | Discovery n / games / hit | Fold stable | Discovery price | PBP hit / min season | Holdout n / games / hit | Holdout price | Verdict |')
lines.append('|---|---|---|---|---|---|---|---|---|')
for rule in frozen['rules']:
    rid = rule['id']
    h = hold_by_id[rid]
    d = h['discovery']
    pp = h['pbp_effective']
    ho = h['holdout']
    pbp_txt = 'n/a'
    if pp['hit'] is not None:
        pbp_txt = f"{pct(pp['hit'])} / {pct(pp['min_season'])}"
    elif rule['pbp_support'].get('pbp_na'):
        pbp_txt = 'n/a (PBP not applicable)'
    lines.append(f"| NHL | `{rid}`: {rule['label']} | {d['n_snap']} / {d['n_games']}g / {pct(d['hit'])} | "
                 f"{'yes' if d['fold_stable'] else 'no'} | n/a | {pbp_txt} | "
                 f"{ho['n']} / {ho['games']}g / {pct(ho['hit'])} | n/a | **{h['verdict']}** |")

lines.append('\n**Verdict criteria (predeclared):** CONFIRMED requires discovery hit>=97%, fold-stable, discovery games>=8, '
             'PBP overall>=97% and PBP min-season>=97% (seasons with >=10 games; coverage rule uses its base-rule PBP proxy), '
             'holdout games>=5 and holdout hit>=97%. NOT CONFIRMED if holdout games>=3 and (holdout hit<97% or PBP<97%). '
             'Otherwise INCONCLUSIVE. PBP-n/a rule without proxy (`H1 obs>=2`) cannot be CONFIRMED on historical support alone. '
             'Fold stability = >=2 folds with >=5 games and fold hit>=97% (F1 Dec 9-12, F2 Dec 13-18, F3 Dec 19-27).\n')

# Family table
lines.append('## New-variant family scan (141 variants, discovery + PBP)\n')
lines.append('| Family | Variants | Non-empty | Hit>=97% | Fold-stable | BH pass | Strict candidates | Best discovery rule (n / games / hit / PBP) |')
lines.append('|---|---|---|---|---|---|---|---|')
for f, fm in fams.items():
    best = fm['best']
    btxt = 'n/a'
    if best:
        _, bn, bn_snap, bn_g, bhit, bpbp = best
        btxt = f"`{bn}` ({bn_snap} / {bn_g}g / {pct(bhit)} / {pct(bpbp) if bpbp is not None else 'n/a'})"
    lines.append(f"| {f} | {fm['n']} | {fm['nonempty']} | {fm['pass97']} | {fm['stable']} | {fm['bh']} | {fm['strict']} | {btxt} |")

lines.append('\nFamily notes:\n')
lines.append('- **G_next_snapshot (16):** next-snapshot confirmation is feasible at ~45s capture cadence and improves broad '
             'windows, and passes BH for `P3>=1 <=3:00`, `P3>=1 <=2:00`, `P3>=2 <=10:00`, but fails holdout at those broad '
             'windows because of NSH@TB; only `P3>=2 <=5:00 next_confirm` (97.17%, 15g, marginal) passes holdout. '
             'PBP supports a 30s-tick proxy (next tick same leader >= margin).')
lines.append('- **H_obs_count (10) and L_coverage (8):** all discovery cells hit 100% (fold-stable for most) but cannot be '
             'tested in PBP (no repeated capture observations / all PBP games fully covered). H1 holdout 94.44%; L1 holdout '
             '96.69% (both lose only in NSH@TB). Not confirmed.')
lines.append('- **I_clock_safety / J_goal_quiet / K_lead_history / O_total_new / P_sustain_new:** these filters do not by '
             'themselves make a 2-goal P3 lead a 97% lock on holdout; their 2-goal <=5:00 forms fail at 93-97%, while the '
             'shorter <=3:00 windows combined with no-shrink/no-recent filters pass (M1/M2/O1/P1).')
lines.append('- **M_momentum_newbase / N_combo:** the no-shrink (`lead_shrank=False`) and no-recent-trailing-goal '
             '(`trailing_recent=False`) filters are the only ones that reliably remove the NSH@TB comeback states; '
             'M1/M2/M3/M4/N1/N2 all pass holdout at 98.3-100%.')
lines.append('- **Q_neg_control:** Q1 (`P2>=3 obs>=2`) discovery 100% (20g) and holdout 100% (4g) but base PBP 95.75% -> '
             'NOT CONFIRMED; Q2 (`P1>=2 sec>=10`) discovery 94.66%, PBP 83.20%, holdout 100% (7g) -> NOT CONFIRMED. '
             'This is the standing demonstration that an 18-game holdout alone cannot confirm a state.\n')

# Prior red-team table (compact)
lines.append('## Red-team: prior rules re-verdict under stricter R2 criteria\n')
lines.append('Holdout values are stored prior results (pass-0 `holdout_eval.json`, refill-1 `holdout_eval_refill.json`); '
             'PBP is recomputed with the corrected cumulative-score tracker (refill-1 14/14 exact match).\n')
lines.append('| Pass | Rule | Disc hit / games | Fold stable | PBP (corrected) / min season | Holdout n / games / hit | Prior verdict | R2 verdict |')
lines.append('|---|---|---|---|---|---|---|---|')
for r in rt['prior_rules']:
    d = r['discovery']
    p = r['pbp_recomputed']
    ho = r['holdout']
    lines.append(f"| {r['pass']} | `{r['id']}`: {r['label']} | {pct(d['hit'])} / {d['games']}g | "
                 f"{'yes' if d['fold_stable'] else 'no'} | {pct(p['hit'])} / {pct(p['min_season'])} | "
                 f"{ho['n']} / {ho['games']}g / {pct(ho['hit'])} | {r['prior_verdict']} | **{r['r2_verdict']}** |")

lines.append('\n- **Pass-0 PBP discrepancy detail:** 8 of 10 pass-0 rules differed materially from recomputed PBP; '
             'the two P2 rules matched (P2 was not affected by the P3 score reset in the same way). '
             '`redteam_discovery_r2.json` stores both recomputed and stored values plus the full PBP validation ledger '
             '(`pbp_prior_ledger.csv`, `pbp_prior_validation.json`).')
lines.append('- **Corrected PBP supports the P3>=3 anchors but not 2-goal or 1-goal broad states:** corrected PBP for '
             '`P3>=3 any` 99.32% (min season 97.95%), `P3 exact 3` 98.92% (97.56%), `P3>=4 any` 99.80% (98.46%); '
             '`P3>=2 any` 97.49% (min season 96.56%), `P3>=2 <=10:00` 99.00% (min season 98.16%), `P3>=2 <=5:00` 99.57% '
             '(98.88%), `P3>=1 <=1:00` 98.97% (98.80%), `P3>=1 <=2:00` 98.08% (97.58%).')
lines.append('- **Multiple-testing ledger:** every variant in this pass is logged in `refill2_variant_ledger.csv` with '
             'p_cons (one-sided cluster test vs 97%, or 0.97^games for all-win) and BH/Bonferroni flags; '
             'combined 392-variant BH/Bonferroni is in `redteam_discovery_r2.json`. Combined BH passes (11): '
             + ', '.join(f'`{n}`' for n in rt['combined_multiple_testing']['combined_bh_passing_names']) + '.\n')

lines.append('## Live price comparison\n')
lines.append('- **New R2 rules:** price = **n/a**. The derived `research/live_game/capture/joined_ladder/2026-12-*.jsonl` '
             'spread-ladder files and `batches_2026-12-*.jsonl` used by pass 1 are absent now (directory has only '
             '`coverage_ladder_latest.json` and `mapping.json`), so no new matched price can be computed. Holdout (Dec 28-29) '
             'has no joined live ladder either.')
lines.append('- **Prior pass-1 proxy table (for reference only; leading-team -1.5 spread yes-ask, win-by-2+, Dec 9-13, age<=600s, NOT live moneyline):**\n')
lines.append('| Prior rule | Priced rows | Mean -1.5 ask | Observed win by 2+ | Edge (by2-ask) | Observed outright hit |')
lines.append('|---|---|---|---|---|---|')
keep = {'R1_sustained2_600', 'R3_late2_norecent', 'R4_late2_noshrank', 'R5_p3_2_60to180',
        'R6_late1_norecent', 'R7_p3_3_sustain300', 'R8_p3_3_totalge6', 'R10_p3_exact4', 'R14_mom_p3_2_recent'}
for row in price_prior:
    if row['rule_id'] in keep:
        lines.append(f"| `{row['rule_id']}` | {row['price_rows_age<=600']} | {row['mean_spread_minus1_5_ask']} | "
                     f"{row['observed_win_by2']} | {row['edge_win_by2_minus_ask']} | {row['observed_outright_hit']} |")
lines.append('\n- **Caveats:** spread ask pays only if leader wins by 2+; outright hit is not directly comparable to the ask. '
             'Do not use these proxies to claim ROI or EDGE. No synthetic-ask (`fair==ask`) rows; no maker-priced claim; '
             'no live KXNHLGAME moneyline quote log exists for state-matched comparison. The 9 live KXNHLGAME ticket legs '
             'found in `real_distinct_legs` (8/9 hit, mean price ~0.94) are not matched to snapshots.\n')

lines.append('## Validation guardrails\n')
lines.append('- **Synthetic-ask ban:** no `fs_parlay_legs` or `fair==ask` rows used; all outcomes are real game results; '
             'no ROI/EDGE claim.')
lines.append('- **ET slate-date joins:** all captures use America/New_York ET derived from `start_utc` (0 mismatches in '
             'discovery); holdout uses `start_utc` -> America/New_York; no raw UTC `[:10]` slicing.')
lines.append('- **Game/date clustering:** cluster-robust SE by game; folds by ET date; holdout reported separately; '
             'loss events attributed by game.')
lines.append('- **Maker fill simulation:** not applicable (no maker-priced claim, no live order book data).')
lines.append('- **Holdout caution / contamination disclosure:** holdout is only 18 games and every loss is NSH@TB '
             '(2026-12-29). The refill-1 report had already disclosed that game and the fact that `lead_shrank=False` / '
             '`trailing_recent=False` exclude it; R2 thresholds were selected on discovery + PBP before reading holdout raw '
             'states, but the choice to include no-shrink filters is informed by prior pass-1 holdout reporting. '
             'Treat the 11 CONFIRMED verdicts as directional, not independent replications.\n')

lines.append('## Evidence / files\n')
lines.append('Work directory: `research/freebuff_runs/gb200_013_refill2_nhl_live_state_work/`\n')
lines.append('| File | Content |')
lines.append('|---|---|')
lines.append('| `live_features_r2.py`, `variants_r2.py` | R2 tracker/feature matcher + 141 new variant definitions |')
lines.append('| `discover_refill2.py`, `refill2_variant_ledger.csv`, `discovery_summary.json`, `discover_refill2.out` | Discovery scan, folds, BH/Bonferroni, feature coverage |')
lines.append('| `pbp_refill2_scan.py`, `pbp_refill2_ledger.csv`, `pbp_refill2_summary.json` | 4-season PBP support for 141 new variants (4,395 games; 3 seasons full + 2026-27 YTD 459g) |')
lines.append('| `pbp_prior_scan.py`, `pbp_prior_ledger.csv`, `pbp_prior_validation.json` | Corrected PBP validation for 24 prior rules (14/14 refill-1 exact match; pass-0 discrepancy) |')
lines.append('| `redteam_discovery_r2.py`, `redteam_discovery_r2.json`, `redteam_discovery_r2.out` | Prior-rule re-verdict + combined 392-variant BH/Bonferroni |')
lines.append('| `freeze_refill2.py`, `frozen_rules_refill2.json`, `frozen_rules_refill2.sha256`, `freeze_refill2.out` | 28 frozen rules selected before holdout |')
lines.append('| `holdout_eval_refill2.py`, `holdout_eval_refill2.json`, `holdout_eval_refill2.out` | Single holdout scoring pass (Dec 28-29) |')
lines.append('| `post_holdout_checks.py`, `post_holdout_checks.json`, `post_holdout_checks.out` | LOO-date, raw/coverage robustness, loss attribution, union diagnostic |')
lines.append('| `00_FBQ-GB200-013-R2.md` | This report (new versioned file) |\n')
lines.append('Inputs read (read-only): `research/gb200_zero_miss/inputs/live_states_preholdout.jsonl` (NHL only), '
             'prior `lane_reports/GB200-013.md`, `00_FBQ-GB200-013-R1.md`, `GB200-010.md` (live-state section), '
             'prior work-dir ledgers/frozen rules, `research/gb200_zero_miss/outputs/leg_filter_*.csv|json`, '
             '`research/live_game/capture/2026-12-28.jsonl` and `2026-12-29.jsonl` (NHL only, holdout, scored once), '
             '`research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz`. No `.db` opened.\n')

lines.append('## Recommended next steps\n')
lines.append('1. For the NHL ladder: anchor 97%+ legs on **P3 lead>=3** (any time / <=6:00 / exact 3 / exact 4). '
             'Do not use 1-2 goal P3 leads without the no-shrink filter.')
lines.append('2. For 2-goal P3 leads: require `lead_shrank=False` (current margin = game peak) or `trailing_recent=False` '
             'at <=3:00; N1/N2 combos gave 100% holdout (11-12g) and 99.75-99.77% PBP with strong season consistency.')
lines.append('3. For 1-goal late leads: only M4 (`<=3:00`, no shrink) passed holdout 100% (13g) but PBP is 98.14% with one '
             'season 97.46%; forward-test before treating as 97%+.')
lines.append('4. Restore/collect a multi-date live KXNHLGAME moneyline quote log and re-run the price comparison; '
             'the Dec 9-13 joined spread files needed for a price join are gone.')
lines.append('5. Treat the 18-game holdout as a smoke test, not proof: forward-test confirmed rules on >=15 NHL dates with '
             'real live ML prices and keep the NSH@TB collapse as a standing red-team case.')

os.makedirs(DEST_DIR, exist_ok=True)
text = '\n'.join(lines) + '\n'
with open(DEST, 'w') as f:
    f.write(text)
with open(f'{OUT}/00_FBQ-GB200-013-R2.md', 'w') as f:
    f.write(text)
print('wrote', DEST, len(text), 'chars')

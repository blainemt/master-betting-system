#!/usr/bin/env python3
"""Write the GB200-013 refill pass 3 lane report from frozen/eval ledgers."""
import csv, json, os, collections

OUT = os.path.dirname(os.path.abspath(__file__))
LANE = '/workspace/master-betting/research/gb200_zero_miss/lane_reports/00_FBQ-GB200-013-R3_nhl_E_live_s.md'

disc = list(csv.DictReader(open(f'{OUT}/refill3_variant_ledger.csv')))
joined = {r['name']: r for r in csv.DictReader(open(f'{OUT}/joined_ledger_r3.csv'))}
frozen = json.load(open(f'{OUT}/frozen_rules_refill3.json'))
hold = json.load(open(f'{OUT}/holdout_eval_refill3.json'))
rt = json.load(open(f'{OUT}/redteam_r3.json'))
post = json.load(open(f'{OUT}/post_holdout_checks.json'))
dsum = json.load(open(f'{OUT}/discovery_summary.json'))
ps = json.load(open(f'{OUT}/pbp_refill3_summary.json'))
loss_an = json.load(open(f'{OUT}/pbp_loss_analysis.json'))
comb = rt['combined_multiple_testing']
h_by_id = {r['id']: r for r in hold['results']}
chk_by_id = {r['id']: r for r in post['rules']}
psha = open(f'{OUT}/frozen_rules_refill3.sha256').read().strip()

lines = []
def w(s=''):
    lines.append(s)

w('# 00_FBQ-GB200-013-R3 — GB-200 zero-miss refill pass 3: NHL E_live_state')
w()
w('**Lane:** 00_FBQ-GB200-013-R3 (GB200-013 refill 3, E_live_state, **NHL only**) · '
  '**Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no live-service edits, no git operations.**')
w()
w('This is a new versioned report. Existing `GB200-013.md`, `00_FBQ-GB200-013-R1.md`, '
  '`00_FBQ-GB200-013-R2.md` and all other lane reports were read only and are unchanged. '
  'This pass read the prior lane reports and `outputs/` sweep ledgers '
  '(`leg_filter_scan_nhl.csv`, `leg_filter_stability_discovery.csv`, `leg_filter_eval.json`; '
  'pregame ticket-leg filters, no live-state overlap) and tested NEW live-state variants and red-team checks only.')
w()
w('## Summary')
w()
m_nonempty = int(dsum['m_nonempty'])
w(f"- **Refill scope (new variants only):** **{dsum['variant_count']} new discovery variants** in 10 families "
  f"(A peak-margin history; B trailing-goal age/count/last-goal side; C 300s margin trajectory and "
  f"time since lead decrease; D P3 history; E score context; F two-snapshot/prior-snapshot confirmation; "
  f"G composites; H red-team anchors/prior failed rules; I negative controls; J loss-analysis follow-ups). "
  f"**0 name collisions** with the prior 400 variants (121 pass-0 + 138 refill-1 + 141 refill-2). "
  f"**{m_nonempty}/{dsum['variant_count']}** non-empty; **{dsum['pass97_count']}** hit >=97% in discovery; "
  f"**{dsum['bh_pass_count']}** pass BH q=0.10 and **{dsum['bonf_pass_count']}** pass Bonferroni within this pass; "
  f"**113** pass the strict pre-holdout screen (discovery hit>=97%, fold-stable, discovery games>=8, "
  f"PBP overall>=97%, PBP min-season>=97%).")
w(f"- **Universe (real derived captures, read-only):** discovery = **{dsum['universe']['raw_state_rows']} raw NHL in-states -> "
  f"{dsum['universe']['dedup_state_rows']} dedup states (6,637 with a leader and final result), 97 games, 16 ET dates "
  f"(2026-12-09..2026-12-27)**. Holdout scoring input = **3,331 raw -> 2,139 dedup states, 19 events**; "
  f"**18 final games scored on ET dates 2026-12-28 and 2026-12-29** (event 401893030 on 2026-12-30 had no final score at scoring time "
  f"and was excluded). All dates come from `start_utc` converted to America/New_York ET (0 mismatches vs supplied `date` in discovery). "
  f"Holdout was not read for selection; 35 frozen rules + sha256 `{psha[:16]}...` were written first, then scored ONCE.")
w(f"- **Holdout verdicts (35 frozen rules):** **CONFIRMED = {post['summary']['confirmed_count']}**, "
  f"**NOT CONFIRMED = {post['summary']['not_confirmed_count']}**, "
  f"**INCONCLUSIVE = {post['summary']['inconclusive_count']}**. "
  f"CONFIRMED: A1 `P3>=2 <=3:00 next2_confirm` (100% holdout), A2 `margin_change300>=1` (100%), "
  f"A3 `trail_no_goal_600s` (98.25%), A4 `P3 min_abs>=2` (97.67%), A5 `P3>=2 <=5:00 next2_confirm` (97.78%), "
  f"A9 `margin0+next2` (97.37%), A10 `noshrank+minabs2` (100%, 6g), A16 `peak_eq2` (100%, 8g), "
  f"all seven 3+ anchors B1-B7 (100% holdout), and C2 `1-goal <=2:00 no trailing goal 600s` (100%, 11g).")
w('- **Best new 2-goal P3 rule:** `P3|margin>=2|t[0,180]|next2_confirm` — discovery 100% (49g), '
  f"PBP {hold['results'][0]['pbp_support']['hit']*100:.2f}% ({hold['results'][0]['pbp_support']['n_games']}g, "
  f"min season {hold['results'][0]['pbp_support']['min_season']*100:.2f}%), holdout 100% (47 states / 11 games). "
  'This is the strongest new state in the whole pass: two consecutive follow-up snapshots must still confirm the same leader.')
w('- **5:00 2-goal rule split:** `next2_confirm` (A5), `margin0+next2` (A9), `noshrank+minabs2` (A10) and `peak_eq2` (A16) '
  'pass holdout 97-100%; the simpler `margin_change300>=0` (A6), `trail_no_goal_600s` (A7) and `min_abs_p3>=2` (A8) '
  'fail holdout (96.15%, 95.79%, 94.81%) because they still include the NSH@TB comeback states. '
  'At <=3:00 the base filters A1-A4 all pass holdout (97.67-100%).')
w('- **3+ goal P3 anchors are the most reliable:** B1-B7 (P3 lead>=3 <=5:00 with next2 confirm, margin growth, total>=7, '
  'peak==3; P3 lead>=3 any time with total>=7 or no trailing goal 600s; P3 exact 3 any time with next2 confirm) '
  'are all 100% on holdout (5-9 games) and 99.01-99.97% on 4-season PBP with 1-20 loss games. '
  'B8 (`P3>=2 <=10:00 min_abs_p3>=3`) is 3 holdout games -> INCONCLUSIVE.')
w('- **1-goal late leads remain weak:** C1 (`P3>=1 <=2:00 next2_confirm`) and C3 (`<=3:00 next2_confirm`) fail holdout '
  '(92.45%, 90.36%); only C2 (`<=2:00 & trailing team no goal in 600s`) passes holdout 100% (11g), '
  'but PBP is 98.27% (min season 97.85%, 89 loss games) so treat it as marginal.')
w('- **Red-team peak-history result:** exact 2-goal P3 lead after an earlier 3+ lead (`peak_eq3`) has PBP 98.19% '
  '(min season 96.31%) and holdout 76.47% (3g) -> NOT CONFIRMED; a 2-goal lead that never reached 3 (`peak_eq2`) has '
  'PBP 99.38% and holdout 100% (8g) -> CONFIRMED. The danger is not "a 2-goal lead" alone: it is a lead that has **shrunk from 3+ to 2**. '
  'Caveat: `peak_ge3` (A15) includes 3+ current leads and has higher PBP (99.64%) than peak_eq2, but fails holdout (95.51%) because it includes NSH@TB.')
w('- **Red-team last-goal side:** `P3>=2 <=5:00 & last observed goal by trailing team` fails holdout at 83.33% (4g), '
  'though PBP alone is 99.07% (>97%). Do not rely on last-goal side alone; use it only as a warning flag.')
w('- **Negative controls behave correctly:** P2 lead>=3 with next2 confirm (E1) / no trailing goal 600s (E2) fail both '
  'PBP (96.04%, 96.14%) and holdout (92.76%, 88.81%) -> NOT CONFIRMED; P1 lead>=2 rules fail PBP (83.7%, 83.3%) -> NOT CONFIRMED '
  '(holdout 100% on only 6-7 games shows why the holdout alone is not enough). '
  'P2 lead>=3 total>=7 (E3) has PBP 98.79% (min season 97.59%) but discovery only 7 games and not fold-stable -> INCONCLUSIVE.')
w(f"- **Prior-rule revalidation:** all 17 prior CONFIRMED rules (pass-0 2, refill-1 4, refill-2 11) re-scored on discovery with the R3 tracker: "
  f"**0 mismatches**; PBP validation of 18 prior variants: **0 mismatches** ({ps['validation_count']} validation rules checked). "
  f"Combined multiple testing across all passes: **{comb['testable_variants_total']} testable variants** "
  f"({comb['by_pass']}), **{comb['bh_q10_pass_count']} pass combined BH q=0.10** "
  f"({comb['bh_pass_by_pass']}), **{comb['bonferroni_pass_count']} pass combined Bonferroni**.")
w('- **Live prices:** the derived `joined_ladder` raw files are still absent (only `coverage_ladder_latest.json` and '
  '`mapping.json` remain), so no new live price join is possible; discovery/holdout price = **n/a** for all new rules. '
  'No ROI/EDGE claim is made. No synthetic-ask (`fair==ask`) rows used; no maker-priced claim, so maker fill simulation is not applicable.')
w('- **Holdout disclosure:** holdout dates 2026-12-28/29 were already read by refill passes 1 and 2, and the NSH@TB '
  '(2026-12-29) collapse was already disclosed. R3 rules were frozen before this pass read holdout raw states, but '
  'the choice of filters is informed by prior pass reports. Treat the 16 CONFIRMED verdicts as directional replication, '
  'not independent proof. Every holdout loss of every R3 rule still comes from one game: 401893021 (NSH @ TB, 2026-12-29).')
w()

w('## Candidate table (35 frozen R3 rules; NHL only)')
w()
w('Prices are **n/a** everywhere (no joined live moneyline ladder available). PBP columns are 4-season historical '
  'PBP support (periods 1-3, 30s ticks; 4,395 files, 3,395 regular-season games with scores). '
  'Verdict criteria are predeclared in `frozen_rules_refill3.json`.')
w()
w('| Sport | Rule | Discovery n / hit / price | Fold stable | PBP hit / min season | Holdout n / games / hit / price | Verdict |')
w('|---|---|---|---|---|---|---|')
for rule in frozen['rules']:
    rid = rule['id']
    h = h_by_id[rid]
    d = h['discovery']
    pp = h['pbp_support']
    ho = h['holdout']
    mn = pp.get('min_season')
    mn_s = f"{mn*100:.2f}%" if isinstance(mn, (int, float)) else 'n/a'
    w(f"| NHL | `{rid}`: {rule['label']} (`{rule['variant_name']}`) | "
      f"{d['n_snap']} / {d['hit']*100:.2f}% / n/a | {'yes' if d['fold_stable'] else 'no'} | "
      f"{pp['hit']*100:.2f}% / {mn_s} | "
      f"{ho['n']} / {ho['games']}g / {ho['hit']*100:.2f}% / n/a | **{h['verdict']}** |")
w()

w('## New-variant family scan (170 variants, discovery + PBP)')
w()
fam = collections.defaultdict(lambda: {'n': 0, 'nonempty': 0, 'pass97': 0, 'stable': 0,
                                       'bh': 0, 'strict': 0, 'best': ''})
for d in disc:
    f = fam[d['family']]
    f['n'] += 1
    if d['n_snap'] == '0':
        continue
    f['nonempty'] += 1
    if d['hit'] and float(d['hit']) >= 0.97:
        f['pass97'] += 1
    if d['fold_stable'] == 'True':
        f['stable'] += 1
    if d['bh_pass'] == 'True':
        f['bh'] += 1
    j = joined[d['name']]
    ph = float(j['pbp_hit']) if j['pbp_hit'] else None
    pms = float(j['pbp_min_season']) if j['pbp_min_season'] else None
    strict = (d['hit'] and float(d['hit']) >= 0.97 and d['fold_stable'] == 'True'
              and int(d['n_games']) >= 8 and ph is not None and ph >= 0.97
              and (pms is None or pms >= 0.97))
    if strict:
        f['strict'] += 1
    key = (float(j['pbp_hit']) if j['pbp_hit'] else 0, int(d['n_games']))
    if strict:
        cur = f.get('best_key')
        if cur is None or key > cur:
            f['best_key'] = key
            f['best'] = d['name']
w('| Family | Variants | Non-empty | Hit>=97% | Fold-stable | BH pass | Strict candidates | Best strict rule (discovery n / games / hit / PBP) |')
w('|---|---|---|---|---|---|---|---|')
for k in sorted(fam):
    f = fam[k]
    best_s = ''
    if f['best']:
        d0 = next(x for x in disc if x['name'] == f['best'])
        j0 = joined[f['best']]
        best_s = (f"`{f['best']}` ({d0['n_snap']} / {d0['n_games']}g / "
                  f"{float(d0['hit'])*100:.2f}% / {float(j0['pbp_hit'])*100:.2f}%)")
    w(f"| {k} | {f['n']} | {f['nonempty']} | {f['pass97']} | {f['stable']} | "
      f"{f['bh']} | {f['strict']} | {best_s} |")
w()

w('## Red-team and multiple-testing ledger')
w()
w(f"- **Per-pass multiple testing (R3):** {dsum['variant_count']} variants ({m_nonempty} non-empty); "
  f"**BH q=0.10 = {dsum['bh_pass_count']}**, **Bonferroni = {dsum['bonf_pass_count']}**; every variant is logged in "
  f"`refill3_variant_ledger.csv` with cluster SE (clustered by game), p_cons, q_bh, BH/Bonferroni flags, fold stats and losses. "
  f"Folds: F1 Dec 9-12, F2 Dec 13-18, F3 Dec 19-27.")
w(f"- **Combined across all passes:** {comb['testable_variants_total']} testable variants; combined BH q=0.10 passes "
  f"**{comb['bh_q10_pass_count']}** ({comb['bh_pass_by_pass']}); combined Bonferroni **{comb['bonferroni_pass_count']}**. "
  f"R3 contributes {comb['bh_pass_by_pass'].get('refill3', 0)} combined BH passes. Full list in `combined_multiple_testing_r3.csv`.")
w(f"- **Prior confirmed rules:** 17 prior confirmed rules re-scored with R3 tracker had 0 discovery mismatches; "
  f"18 prior PBP validation variants had 0 mismatches ({ps['validation_mismatches']} mismatches). "
  f"Prior R2 verdicts therefore stand unchanged.")
w('- **PBP loss-event analysis (4-season, 4,395 files, 30s ticks):**')
anchor_note = []
for nm in ['P3|margin>=2|t[0,300]', 'P3|margin>=2|t[0,600]', 'P3|margin>=2|t[0,180]',
           'P3|margin>=3|t[0,1200]', 'P3|margin==3|t[0,1200]', 'P3|margin>=3|t[0,300]',
           'P3|margin==2|t[0,300]', 'P3|margin>=1|t[0,120]', 'P2|margin>=3|t[1200,2400]',
           'P1|margin>=2|t[2400,3600]']:
    b = loss_an['bases'][nm]
    anchor_note.append(f"`{nm}` PBP {b['hit']*100:.2f}% ({b['n_games']}g, {b['loss_games']} loss games)")
w('  - Base-rule loss profile: ' + '; '.join(anchor_note) + '.')
w('- **2-goal shrink nuance from PBP loss events:** base `P3 exact2 <=5:00` (PBP 99.03%, 26 loss games): '
  '`lead_shrank=False`/`peak_eq2` raises PBP to 99.38% (12 loss games); `peak_eq3` (shrunk from 3) is 98.19% '
  '(12 loss games, min season 96.31%); `min_abs_p3>=2` is 99.67-99.85% at <=3:00-5:00; '
  '`next2_confirm` is 99.70-99.90%; `margin_change300>=1` is 99.78-99.89%. '
  'Filter rescue percentages and winner-drop costs are in `pbp_loss_analysis.json`.')
w('- **Anchor rescue:** base `P3>=3 any` (PBP 99.32%, 25 loss games): `total>=7` -> 99.74% (6 loss games), '
  '`next2_confirm` -> 99.37% (20), `leader_score>=4` -> 99.37% (17). '
  'Base `P3>=2 <=3:00` (PBP 99.57%, 26 loss games): `min_abs_p3>=3` -> 99.87% (2 loss games), '
  '`next2_confirm` -> 99.70% (16), `margin_change300>=1` -> 99.78% (8).')
w('- **Counterintuitive / INCONCLUSIVE results:** `P3>=2 <=5:00 & tied_in_p3=True` (D1) passed holdout 100% (5g) and PBP 99.72%, '
  'but discovery only 6 games and not fold-stable -> INCONCLUSIVE; '
  '`margin_change300<=-1` at <=5:00 (F1) passed holdout 7 states/1 game but PBP min season 95.05% -> INCONCLUSIVE; '
  'P2>=3 total>=7 (E3) PBP 98.79% but discovery 7 games/not fold-stable and 1 holdout state -> INCONCLUSIVE.')
w()

w('## Live price comparison')
w()
w('- **New R3 rules:** price = **n/a** for all. The derived `research/live_game/capture/joined_ladder/` directory still '
  'contains only `coverage_ladder_latest.json` and `mapping.json`; the Dec 9-13 raw joined spread-ladder files used in pass 1 are absent. '
  'Holdout (Dec 28-29) has no joined live ladder either.')
w('- Prior pass-1 proxy table (leading-team -1.5 spread yes-ask, win-by-2+ proxy, Dec 9-13, NOT live moneyline) remains the only '
  'real live-ladder price evidence; it is carried in `00_FBQ-GB200-013-R2.md` and is not re-used as an outright ask. '
  '**No ROI/EDGE claim is made.** No synthetic-ask (`fair==ask`) rows used. Maker fill simulation is not applicable because no maker-priced claim is made.')
w()

w('## Post-holdout diagnostics')
w()
sm = post['summary']
w(f"- Union of the 16 CONFIRMED rules: discovery {sm['union_confirmed_disc']['n']} states / "
  f"{sm['union_confirmed_disc']['games']}g / {sm['union_confirmed_disc']['hit']*100:.2f}%; "
  f"holdout {sm['union_confirmed_holdout']['n']} states / {sm['union_confirmed_holdout']['games']}g / "
  f"{sm['union_confirmed_holdout']['hit']*100:.2f}% (losses {sm['union_confirmed_holdout']['losses']}, "
  f"all in game 401893021).")
w(f"- Union of 3+ anchors B rules: holdout {sm['union_anchors_holdout']['n']} states / "
  f"{sm['union_anchors_holdout']['games']}g / {sm['union_anchors_holdout']['hit']*100:.2f}% (0 losses). "
  f"Union of 2-goal A rules: holdout {sm['union_two_goal_holdout']['hit']*100:.2f}% "
  f"({sm['union_two_goal_holdout']['losses']} losses, all NSH@TB). "
  f"Union of 1-goal C rules: holdout {sm['union_one_goal_holdout']['hit']*100:.2f}% (8 losses, all NSH@TB).")
w(f"- Every loss event across all 35 rules is in one game (`{sm['loss_games_all_rules']}`); "
  f"{sm['n_rules_with_loss_in_nshtb']} rules include NSH@TB loss states, 18 rules exclude them. "
  f"Discovery LOO-date and coverage-restricted checks: only the two P1 negative controls fall below 97% on LOO; "
  f"all strict candidates are >=97% on discovery LOO-date and coverage-restricted discovery.")
w()

w('## Evidence / files')
w()
w(f"Work directory: `research/freebuff_runs/gb200_013_refill3_nhl_live_state_work/`")
w()
w('| File | Content |')
w('|---|---|')
w('| `live_features_r3.py`, `variants_r3.py` | R3 tracker/feature matcher (extends R2 fields) + 170 new variant definitions |')
w('| `discover_refill3.py`, `refill3_variant_ledger.csv`, `discovery_summary.json`, `discover_refill3.out` | Discovery scan, folds, BH/Bonferroni, coverage |')
w('| `pbp_refill3_scan.py`, `pbp_refill3_ledger.csv`, `pbp_refill3_validation.csv`, `pbp_refill3_summary.json` | 4-season PBP support for 170 new variants + 18-rule R2 compatibility check (0 mismatches) |')
w('| `pbp_loss_analysis.py`, `pbp_loss_analysis.json`, `pbp_loss_analysis.out` | PBP loss-event deep dive and filter-rescue table |')
w('| `redteam_r3.py`, `redteam_r3.json`, `redteam_r3.out`, `combined_multiple_testing_r3.csv` | Combined 561-variant BH/Bonferroni, prior confirmed revalidation, anchor rescue |')
w('| `freeze_refill3.py`, `frozen_rules_refill3.json`, `frozen_rules_refill3.sha256`, `freeze_refill3.out` | 35 frozen rules selected before holdout |')
w('| `holdout_eval_refill3.py`, `holdout_eval_refill3.json`, `holdout_eval_refill3.out` | Single holdout scoring pass (Dec 28-29) |')
w('| `post_holdout_checks.py`, `post_holdout_checks.json`, `post_holdout_checks.out` | LOO-date, coverage, unions, loss attribution |')
w('| `joined_ledger_r3.csv` | Compact discovery+PBP joined ledger (170 rows) |')
w('| `00_FBQ-GB200-013-R3_nhl_E_live_s.md` | This report (new versioned file) |')
w()
w('Inputs read (read-only): `research/gb200_zero_miss/inputs/live_states_preholdout.jsonl` (NHL only), '
  'prior `lane_reports/GB200-013.md`, `00_FBQ-GB200-013-R1.md`, `00_FBQ-GB200-013-R2.md`, '
  'prior work-dir ledgers/frozen rules, `research/gb200_zero_miss/outputs/leg_filter_*`, '
  '`research/live_game/capture/2026-12-28.jsonl`, `2026-12-29.jsonl`, `2026-12-30.jsonl` (NHL only, holdout, scored once), '
  '`research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz`. No `.db` opened.')
w()
w('## Recommended next steps')
w()
w('1. **Anchor the NHL live ladder with 3+ P3 leads**: B1-B7 are 100% holdout and 99.0-99.97% PBP. '
  'Prefer `P3 lead>=3 <=5:00` plus `next2_confirm`, `margin_change300>=1`, `total>=7`, or `peak_eq3`; '
  '`P3 lead>=3 any time` plus `total>=7` or trailing team no goal 600s is the broad anchor.')
w('2. **For 2-goal P3 leads at <=3:00 use `next2_confirm`** (A1, best new rule: discovery 100%/49g, '
  'PBP 99.90%/2380g, holdout 100%/11g); `margin_change300>=1`, `trail_no_goal_600s` and `min_abs_p3>=2` also pass holdout at <=3:00.')
w('3. **At 5:00, require two-snapshot confirmation** (A5/A9) or `noshrank+minabs2` (A10) / `peak_eq2` (A16); '
  'do NOT use simple `margin_change>=0`, `trail_no_goal_600s` or `min_abs_p3>=2` alone at <=5:00 — they fail holdout on NSH@TB.')
w('4. **Reject exact 2-goal leads that shrank from a 3+ lead** (`peak_eq3` holdout 76.47%, PBP 98.19%): '
  'a current 2-goal margin equals the game peak is the safer state.')
w('5. **For 1-goal late leads**, only C2 (`<=2:00` and trailing team no goal 600s) passed holdout (100%/11g), '
  'but PBP 98.27% leaves real risk; keep it out of 97%+ anchor use and forward-test it.')
w('6. Restore/collect a multi-date live KXNHLGAME moneyline quote log and re-run price comparison; the Dec 9-13 joined files are gone.')
w('7. Treat the 18-game holdout as a smoke test, not proof: forward-test confirmed rules on >=15 NHL dates with real live ML asks, '
  'and keep NSH@TB (2026-12-29) as a standing red-team case.')

text = '\n'.join(lines) + '\n'
work_path = f'{OUT}/00_FBQ-GB200-013-R3_nhl_E_live_s.md'
with open(work_path, 'w') as f:
    f.write(text)
print('wrote', work_path, len(text), 'chars')
print('LANE_TARGET', LANE)

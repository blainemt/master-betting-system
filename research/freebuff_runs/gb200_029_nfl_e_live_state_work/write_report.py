#!/usr/bin/env python3
"""GB200-029 NFL E_live_state: write lane report + supporting checks + shared ledger record."""
import json, os
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = '/workspace/master-betting'
REPORT = f'{ROOT}/research/gb200_zero_miss/lane_reports/GB200-029.md'

scan = json.load(open(f'{HERE}/results/state_rule_scan_discovery.json'))
frozen = json.load(open(f'{HERE}/results/frozen_rules.json'))
hold = json.load(open(f'{HERE}/results/holdout_results.json'))
cov = json.load(open(f'{HERE}/results/quote_coverage.json'))

# supporting descriptive 80-95 band context from real_distinct_legs NFL live-tagged legs
df = pd.read_parquet(f'{ROOT}/research/gb200_zero_miss/inputs/real_distinct_legs.parquet')
lv = df[(df['sport'] == 'nfl') & (df['live'] == True)].copy()
band = lv[(lv['price'] >= 0.80) & (lv['price'] <= 0.95)]
sup = dict(n_live_rows=int(len(lv)), n_band=int(len(band)),
           band_hit=round(float(band['hit'].mean()), 4),
           band_price=round(float(band['price'].mean()), 4),
           band_edge_pp=round(100 * float(band['hit'].mean() - band['price'].mean()), 2),
           band_dates=int(band['placed_date'].nunique()))
for name, sub in [('discovery', band[band['is_holdout'] == 0]),
                  ('holdout', band[band['is_holdout'] == 1])]:
    if len(sub):
        sup[name] = dict(n=int(len(sub)), hit=round(float(sub['hit'].mean()), 4),
                         price=round(float(sub['price'].mean()), 4),
                         edge_pp=round(100 * float(sub['hit'].mean() - sub['price'].mean()), 2),
                         dates=int(sub['placed_date'].nunique()))
    else:
        sup[name] = dict(n=0)
json.dump(sup, open(f'{HERE}/results/supporting_checks.json', 'w'), indent=1)

n_var = len(scan)
n_empty = 1239 - n_var
n_bh97 = sum(1 for r in scan if r['bh_pass97'])
n_bonf97 = sum(1 for r in scan if r['bonf_pass97'])
n_bh80 = sum(1 for r in scan if r['bh_pass80'])
n_bonf80 = sum(1 for r in scan if r['bonf_pass80'])
n_elig97 = sum(1 for r in scan if r['elig97'])
n_elig_band = sum(1 for r in scan if r['elig_band'])
unique_97_masks = set((r['margin_min'], r['sec_max'])
                      for r in scan if r['elig97'])  # 7 distinct margin/clock masks (Q4/Q4_OT/H2 equivalent)

res_by_rule = {x['rule']: x for x in hold['frozen_rule_results']}

lines = []
lines.append('# GB200-029 — NFL E_live_state')
lines.append('')
lines.append('**Lane:** GB200-029 (NFL only) — live game state (score margin, time remaining, period) '
             'states where the leading side wins 97%+, compared with available live Kalshi prices. '
             '**Date:** 2026-12-29/30 (PT). **Research only:** no bets, no orders, no database writes, '
             'no live-system edits, no git commit/push.')
lines.append('**Work dir:** `research/freebuff_runs/gb200_029_nfl_e_live_state_work/` '
             '(scripts, compact result JSONs, discovery ledger `results/gb200_029_variant_ledger.jsonl`).')
lines.append('')
lines.append('## Summary')
lines.append('')
lines.append('- **Discovery universe:** 3,499 deduplicated NFL snapshots / 32 games / 9 ET dates '
             '(2026-12-10..2026-12-27) from `inputs/live_states_preholdout.jsonl`; 2,860 non-tied '
             'leader states (639 tied snapshots excluded). All 32 events have finals (incl. 2 OT games). '
             'ET slate date converted from `start_utc` on every row (0 mismatches vs the supplied date field).')
lines.append('- **Holdout universe (untouched for tuning):** 106 deduplicated states / **1 NFL game** '
             '(2026-12-28: DET 17-10 NYG, event `401873155`; no NFL game on 2026-12-29) from '
             '`research/live_game/capture/2026-12-28.jsonl`; 74 non-tied leader states. The leading side '
             'won all 74 holdout states (DET led throughout).')
lines.append(f'- **Variant count:** **{n_var} state-rule variants** tested on discovery '
             f'({n_empty} empty grid parameterizations; grid = 7 period scopes x clock thresholds x 21 lead '
             f'margins + 21 GAME margin-only rules). **0 price variants** (no matched live NFL leader quotes — '
             f'see price coverage below). BH q=0.10: {n_bh97} pass H0 hit<=0.97 and {n_bh80} pass H0 hit<=0.80; '
             f'Bonferroni (alpha=0.10/{n_var}): {n_bonf97} and {n_bonf80}. **{n_elig97} variants** passed all '
             f'discovery near-lock gates ({len(unique_97_masks)} distinct margin/clock masks; Q4/Q4_OT/H2 equivalents) and **{n_elig_band} variants** '
             f'passed the 80-95% band gates. 14 representative rules were frozen before holdout scoring '
             f'(3 near-lock + 11 band).')
lines.append('- **97%+ states (discovery):** the leader wins 100% of states in several simple regions: '
             '**Q4/OT lead>=11 at any Q4 clock** (n=423 states / 17 games, hit 1.000, BH q=0.0004, passes '
             'Bonferroni), Q4/OT **lead>=10 with <=300 s left** (n=187 / 19 games, 1.000), lead>=11 with '
             '<=600 s left (n=287 / 17 games, 1.000), and lead>=8 with <=240 s left (n=181 / 19 games, 1.000). '
             'All folds are 100%. The boundary is sharp: lead>=10 at any second-half state is 96.84% '
             '(n=824 / 21 games), just below the 97% bar.')
lines.append('- **80-95% band (Blaine priority):** 41 variants pass the discovery band gates. Examples: '
             'Q4 lead>=5 & <=300 s left: n=293, hit 0.904; Q3 lead>=5 (whole Q3): n=521, hit 0.918; '
             'Q3 lead>=4 & <=60 s left: n=58, hit 0.948; Q4 lead>=7 & <=600 s left: n=438, hit 0.895. '
             'Discovery hit buckets for variants with n>=50: 79 in 0.80-0.85, 161 in 0.85-0.90, '
             '99 in 0.90-0.95, 31 in 0.95-0.97, 322 at >=0.97.')
lines.append('- **Holdout verdicts:** **0 CONFIRMED, 0 NOT CONFIRMED, 14 INCONCLUSIVE** '
             '(3 near-lock + 11 band). The holdout window contains only 1 NFL game, far below the '
             'pre-registered >=5-game confirmation bar; the 3 near-lock rules had 0 matching holdout states '
             '(final margin 7), and the 11 band rules matched 1-17 states in that one game (all hit 1.000). '
             '**No state rule is confirmed on holdout in this lane; discovery results are not confirmed without '
             'a multi-game holdout.**')
lines.append('- **Live price coverage (real Kalshi quotes only):** `data/snapshots.db` '
             '`kalshi_ladder_snapshot` contains **no KXNFLGAME (moneyline) series at all** (NFL series are '
             'props + KXNFLSPREAD/KXNFLTOTAL), and only **46 post-start NFL game-line rows** exist for the '
             '33 panel events: one game (CIN@IND, event `401873145`, Dec 26), one quote batch ~4 min after '
             'kickoff at 0-0 (27 spread rungs + 19 total rungs). 19 total rows matched a state in time '
             '(all tied 0-0); **0 quote rows matched a leading side**, and 0 holdout live quotes exist. '
             '**Live-price comparison is therefore not possible; no price edge/ROI claim is made.** '
             'No synthetic/fair `translated_main_fair` rows and no maker-fill claims were used.')
lines.append(f'- **Supporting descriptive 80-95 band context (real asks on live-tagged NFL ticket legs, '
             f'`real_distinct_legs.parquet`, not a state-rule variant):** {sup["n_band"]} live-tagged NFL legs '
             f'with real ask 0.80-0.95: hit **{100*sup["band_hit"]:.2f}%** vs mean ask **{100*sup["band_price"]:.2f}%** '
             f'({sup["band_edge_pp"]:+.2f}pp pre-fee); discovery-side {sup["discovery"]["n"]} legs: '
             f'{100*sup["discovery"]["hit"]:.2f}% vs {100*sup["discovery"]["price"]:.2f}% '
             f'({sup["discovery"]["edge_pp"]:+.2f}pp); holdout-side {sup["holdout"]["n"]} legs: '
             f'{100*sup["holdout"]["hit"]:.2f}% vs {100*sup["holdout"]["price"]:.2f}% '
             f'({sup["holdout"]["edge_pp"]:+.2f}pp). Tiny n (4 placement dates, mostly props), 1 holdout date; '
             f'**descriptive only, NOT a confirmed edge, no maker/ROI claim.**')
lines.append('- **Plain progress toward the 80%+ ladder target:** for NFL live states, the "right side" is '
             'solved in discovery for late large leads (lead>=10 in the last 5 min / lead>=11 in Q4 = 100% in '
             '17-19 games), and the 80-95 band states are 85-92% in discovery but cannot be confirmed on a '
             'single-game holdout. Live NFL price data is missing from the recorders, so whether the market '
             'already prices these states cannot be measured with current extracts.')
lines.append('')
lines.append('## Data and method')
lines.append('- **Sport:** NFL only; no sport pooling. No databases were modified; only derived extracts and a '
             'read-only (`file:data/snapshots.db?mode=ro`) query of `kalshi_ladder_snapshot`.')
lines.append('- **States:** discovery = NFL rows in `inputs/live_states_preholdout.jsonl` with `status=in`, '
             'not final, `period>=1`, non-null scores and `sec_remaining`, ET slate date <= 2026-12-27; '
             'holdout = same filter on `research/live_game/capture/2026-12-28..29.jsonl`, ET date >= 2026-12-28. '
             'Dedupe key = (event_id, period, sec_remaining, home_score, away_score). Time axis: NFL quarters '
             'are 900 s (Q1-Q4, regulation 3600 s; `sec_remaining` is total regulation clock remaining, and '
             'remaining in OT for period>=5). `period_clock` = seconds left in the current quarter '
             '(`sec_remaining - 900*(4-period)` for Q1-Q4, OT clock in OT); `rem_half` = `sec_remaining - 1800` '
             'for period<=2; `reg_clock` = `sec_remaining` for period<=4 and 0 in OT.')
lines.append('- **Outcome:** leader = side with the larger score; tied states excluded. Hit = leader wins the '
             'final (including OT). Game-level hit = earliest qualifying state per game (first entry).')
lines.append('- **Discovery scan grid:** scopes Q1, Q2, Q3, Q4, Q4_OT (period>=4), H1 (period<=2), '
             'H2 (period>=3), plus GAME margin-only; margins 1,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,20,21,24,28; '
             'clock thresholds 60-900 s for quarters / 60-1800 s for halves.')
lines.append('- **Multiple testing:** every variant logged (`results/gb200_029_variant_ledger.jsonl`). '
             'Conservative p = max(exact binomial on states, game-clustered one-sided p, date-clustered '
             'one-sided p). BH q=0.10 within the 1,084-variant family for H0 hit<=0.97 and H0 hit<=0.80; '
             'Bonferroni alpha=0.10/1084. Folds: F1 = Dec 10-14, F2 = Dec 17-26, F3 = Dec 27-27. '
             'Freeze gates as declared in `scan_state_rules.py` (near-lock: hit>=0.97, game_hit>=0.97, n>=50, '
             'games>=8, dates>=5, BH pass, fold gates; band: 0.80<=hit<0.95, n>=50, games>=8, dates>=5, BH pass '
             'on H0<=0.80, fold gates). Holdout scored once in `score_holdout.py`.')
lines.append('- **Verdict rule:** CONFIRMED needs >=5 holdout games plus hit>=0.97 (near-lock) or hit>=0.80 '
             '(band) and game-level hit above the bar; with <5 holdout games the verdict is INCONCLUSIVE unless '
             'the state hit clearly fails (near-lock <0.90; band <0.70 -> NOT CONFIRMED). Holdout has 1 game, '
             'so no rule can be CONFIRMED here.')
lines.append('')
lines.append('## Candidate filter table — frozen rules scored once on holdout')
lines.append('')
lines.append('Columns: Sport | Rule | Discovery n / hit / live price | Fold stability '
             '(first-entry game hit, games) | Holdout n / hit / live price | Verdict.')
lines.append('')
lines.append('| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |')
lines.append('|---|---|---|---|---|---|')
order = [('state_97', r['rule']) for r in frozen['rules_97']] + \
        [('band_80_95', r['rule']) for r in frozen['rules_band']]
for fam, rule in order:
    x = res_by_rule[rule]
    fr = x['discovery_folds']
    fold_str = '; '.join(
        f"{fn} {fr[fn][1]:.3f} ({fr[fn][0]}g)" if fr.get(fn) and fr[fn][1] is not None else f"{fn} n/a"
        for fn in ['F1', 'F2', 'F3'])
    dcell = f"{x['discovery_n']} / {x['discovery_hit']:.4f} / no live quote"
    hcell = (f"{x['holdout_n']} / {x['holdout_hit']:.4f} / no live quote"
             if x['holdout_hit'] is not None else
             f"{x['holdout_n']} / n/a / no live quote")
    verdict = x['verdict'] + (' (1 holdout game; 0 matching states)' if fam == 'state_97'
                              else ' (1 holdout game)')
    lines.append(f"| NFL | `{rule}` | {dcell} | {fold_str} | {hcell} | **{verdict}** |")
lines.append('')
lines.append('Fold stability cell: F1/F2/F3 = discovery fold game-level first-entry hit with games matching the rule. '
             'For band rules, held-out hit 1.000 in 1 game is a single-game sample.')
lines.append('')
lines.append('## Discovery-qualified 97%+ masks (unique state rules)')
lines.append('')
lines.append('All 20 eligible variants collapse to 8 distinct state masks (7 Q4_OT masks, each equivalent to Q4 '
             'and H2 for the same margin/clock window, plus H2 lead>=11 with reg_clock<=1200 s which also '
             'covers late Q3). Only the representative margin>=10 / <=300 s rule was frozen and holdout-scored '
             'before holdout was opened (pre-set representative margins did not include 8, 9, 11); the other '
             'masks are discovery-only and were NOT scored on holdout.')
lines.append('')
lines.append('| Rule (Q4_OT / H2 equivalents) | Discovery n | Hit | Games | Game hit | BH q (H0<=0.97) | Bonferroni | Folds |')
lines.append('|---|---|---|---|---|---|---|---|')
def show_row(r):
    fr = r['folds']
    fs = '/'.join(f"{fr[fn]['hit']:.3f}" for fn in ['F1', 'F2', 'F3'] if fr.get(fn) and fr[fn]['hit'] is not None)
    lines.append(f"| `{r['rule']}` | {r['n']} | {r['hit']:.4f} | {r['games']} | {r['game_hit']:.4f} | "
                 f"{r['q097']:.4g} | {'yes' if r['bonf_pass97'] else 'no'} | {fs} |")
seen = set()
for r in scan:
    if not r['elig97'] or r['scope'] != 'Q4_OT':
        continue
    key = (r['margin_min'], r['sec_max'])
    if key in seen:
        continue
    seen.add(key)
    show_row(r)
for r in scan:
    if r['elig97'] and r['scope'] == 'H2' and r['margin_min'] == 11 and r['sec_max'] == 1200:
        show_row(r)
lines.append('')
lines.append('## Live price coverage and comparison')
lines.append('')
lines.append(f"- `data/snapshots.db` `kalshi_ladder_snapshot` (read-only): {cov['nfl_series_db_note']}")
lines.append(f"- Post-start NFL game-line quote rows for the 33 panel events: **{cov['poststart_game_line_rows']}** "
             f"(event 401873145, 46 rows); "
             f"as-of matched rows (state within 180 s): **{cov['asof_matched_quote_rows']}**; "
             f"leader-side matched quotes: **{cov['leader_side_matched_quotes']}**; "
             f"holdout leader-side quotes: **{cov['holdout_leader_side_matched_quotes']}**. "
             f"Pregame game-line ladder rows for the same events (not live, not used for live comparison): "
             f"{cov['pregame_game_line_rows_for_panel_events']}.")
lines.append('- The 46 post-start rows are 27 KXNFLSPREAD rungs at 2026-12-26T21:34:11.6Z and 19 KXNFLTOTAL '
             'rungs at 2026-12-26T21:34:13.5Z for CIN@IND (kickoff 21:30Z); the matched state is 0-0, period 1, '
             '3600 s (tied), so no leading side exists to price. There are no KXNFLGAME moneyline live quotes '
             'anywhere in the extract, and no live NFL quote files exist in `research/live_game/forward/` '
             '(those are NBA only).')
lines.append('- Therefore the live price columns are `no live quote` (0 matched) for every rule, and **no price '
             'variant was tested or claimed**. No synthetic-ask ROI, no maker-fill simulation, no EDGE/ROI claims.')
lines.append('')
lines.append('## Multiple-testing ledger and variant count')
lines.append('')
lines.append(f'- **Variant count: {n_var}** discovery variants (plus 0 price variants). '
             f'BH q=0.10: {n_bh97} pass H0 hit<=0.97, {n_bh80} pass H0 hit<=0.80; '
             f'Bonferroni: {n_bonf97} pass 97% gate, {n_bonf80} pass 80% gate.')
lines.append(f'- Discovery eligibility: {n_elig97} near-lock variants ({len(unique_97_masks)} distinct margin/clock masks, '
             f'equivalent across Q4/Q4_OT/H2), {n_elig_band} band variants. Frozen for holdout: 3 near-lock + 11 band = 14 rules scored once.')
lines.append(f'- Holdout verdicts: 0 CONFIRMED, 0 NOT CONFIRMED, 14 INCONCLUSIVE. '
             f'Reason: holdout window contains 1 NFL game (74 non-tied states); near-lock rules matched 0 states; '
             f'no rule can clear the >=5-game confirmation bar. This lane is **not confirmed on holdout**; '
             f'discovery results replicate across all 3 discovery time folds but need a multi-game holdout.')
lines.append('- Ledger files: `research/freebuff_runs/gb200_029_nfl_e_live_state_work/results/gb200_029_variant_ledger.jsonl` '
             '(every variant, 1,084 rows) and one summary record appended to '
             '`research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl`.')
lines.append('')
lines.append('## Guardrails and files')
lines.append('- No `fs_parlay_legs.parquet` synthetic-ask rows used (no ROI/EDGE claim); real Kalshi asks only in '
             'the descriptive supporting check; no maker-priced claim.')
lines.append('- ET slate-date joins throughout; no raw UTC `[:10]` slicing; full multi-date discovery '
             '(9 ET dates, 32 games, 3,499 snapshots); holdout is only 1 date / 1 game and is reported separately '
             'as INCONCLUSIVE.')
lines.append('- Read-only database access (`file:data/snapshots.db?mode=ro`); no writes/vacuums; no processes, '
             'recorders, models or live files touched; no git commit/push; no secrets read or printed.')
lines.append('- Files written: `research/freebuff_runs/gb200_029_nfl_e_live_state_work/` '
             '(`build_panel.py`, `scan_state_rules.py`, `score_holdout.py`, `write_report.py`, '
             '`results/state_rule_scan_discovery.json`, `results/frozen_rules.json`, '
             '`results/holdout_results.json`, `results/quote_coverage.json`, `results/supporting_checks.json`, '
             '`results/gb200_029_variant_ledger.jsonl`, logs) and this report.')
lines.append('')

md = '\n'.join(lines)
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
with open(REPORT, 'w') as f:
    f.write(md)
print('wrote report', REPORT, len(md), 'chars')

# append summary record to shared GB200 ledger (append-only, not git-tracked)
rec = dict(recorded_pt='2026-12-29 23:55', lane='freebuff', key='GB200-029:NFL_E_live_state',
           theme='E_live_state', sport='NFL', variants_tested=n_var, state_variants=n_var,
           price_variants=0, bh_pass_state_097=n_bh97, bh_pass_state_080=n_bh80,
           bonf_pass_state_097=n_bonf97, frozen_state_rules=14,
           confirmed=0, not_confirmed=0, inconclusive=14,
           holdout_dates=['2026-12-28'], holdout_games=1, holdout_states=74,
           live_leader_quotes=0, research_only=True)
shared = f'{ROOT}/research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl'
existing = set()
if os.path.exists(shared):
    for line in open(shared):
        try:
            d = json.loads(line)
            if isinstance(d, dict) and 'key' in d:
                existing.add(d['key'])
        except Exception:
            pass
if rec['key'] not in existing:
    with open(shared, 'a') as f:
        f.write(json.dumps(rec) + '\n')
    print('appended shared ledger record:', rec['key'])
else:
    print('shared ledger record already present:', rec['key'])

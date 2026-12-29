#!/usr/bin/env python3
"""Render the report deterministically from independently verified results.json."""
import json
from pathlib import Path
P=Path('research/model_continuous/live_clock_pmf_fill_2026-11-29')
def render():
 r=json.loads((P/'results.json').read_text()); s=r['slices']; c=r['counts']; ci=r['game_clustered_bootstrap']; g=r['pregame_moments_vs_pmf_tail_mean_absolute_gap']; a=s['all']; u=s['unresolved']; f=s['fox_current_zero_ignore_ge_080']; dates=len({x['date'] for x in r['pregame_custody']})
 def n(x):return f'{x:,}'
 def x(v):return f'{v:.4f}'
 def interval(cell,key):
  low,high=ci[cell][key]; return f'[{x(low)}, {x(high)}]'
 def line(label,cell):
  v=s[cell]; return f"| {label} | {n(v['n'])} | {x(v['hit_rate'])} | {x(v['mean_p_ignore'])} | {x(v['mean_p_clock'])} | {x(v['brier_ignore'])} | {x(v['brier_clock'])} | {x(v['brier_clock_minus_ignore'])} | {x(v['log_loss_ignore'])} | {x(v['log_loss_clock'])} | {x(v['log_loss_clock_minus_ignore'])} |"
 lines=[
 '# Live clock PMF historical diagnostic', '',
 f"**VERDICT_SUMMARY:** On {n(a['n'])} snapshot rows, {n(a['n_games'])} games and {n(a['n_dates'])} dates, the clock rule had Brier {x(a['brier_clock'])} versus {x(a['brier_ignore'])} and clipped log loss {x(a['log_loss_clock'])} versus {x(a['log_loss_ignore'])} for the ignore-clock rule. Clock minus ignore was {x(a['brier_clock_minus_ignore'])} Brier and {x(a['log_loss_clock_minus_ignore'])} log loss. These are exposed historical diagnostic comparisons, not a production or held-out result.", '',
 f"**Confidence: low.** This is an exposed historical diagnostic, not held-out OOS, and it does not close CURRENT 4. Multiple rungs and snapshots share player and game outcomes; dates are few and the available raw summaries cover only part of the candidate universe. Game-clustered intervals address game dependence but do not remove selection or exposure bias.", '',
 f"Rows are conditioned on a later positive-minute box appearance. This is not a test of whether the player plays. The NBA live build also skips didNotPlay or MIN<=0 on the live box; this historical prefix cannot test that live filter.", '',
 f"There are {n(a['n_ask'])} eligible timestamped snapshot asks. With n_ask=0, this test cannot show that either model beats an ask. The candidate asks are pregame, not snapshot asks. A search of saved candidate and supplemental-ladder captures, the NBA quote file and the raw market archive found no eligible matching Kalshi snapshot quote; the NBA quote file contains bookmaker odds without Kalshi ticker, and the raw market directory holds an archive marker. Snapshot wallclock was not required for model scoring.", '',
 'This is not the production live p until it is this PMF formula. No on-floor adjustment is made: remaining mean scales the pregame mean by remaining regulation time over 48, representing a pro-rated share of remaining minutes rather than assuming every remaining team minute. Overtime is counted only when already in overtime; these four requested snapshots are in regulation.', '',
 '## Scores', '',
 'Each row is a recorded rung at one snapshot; Brier and log loss are averaged over rows. Loss differences are clock minus ignore, so negative favors clock. Log loss clips probabilities to [0.001, 0.999].', '',
 '| Slice | n | Hit rate | Mean ignore | Mean clock | Brier ignore | Brier clock | Δ Brier | LL ignore | LL clock | Δ LL |',
 '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|',
 line('All','all'),line('Current ≥ k','current_ge_k'),line('Unresolved','unresolved'),line('Fox: current = 0, ignore ≥ 0.80','fox_current_zero_ignore_ge_080'),
 line('Unresolved Q1 end','unresolved_Q1'),line('Unresolved Q2 end','unresolved_Q2'),line('Unresolved Q3 end','unresolved_Q3'),line('Unresolved Q4 last 6','unresolved_Q4_last6'),
 line('Points','market_player_points'),line('Rebounds','market_player_rebounds'),line('Assists','market_player_assists'),line('Threes','market_player_threes'),'',
 f"The Fox cell contains {n(f['n'])} rows across {n(f['n_games'])} games; hit rate {x(f['hit_rate'])}, mean ignore {x(f['mean_p_ignore'])} and mean clock {x(f['mean_p_clock'])}. Q1/Q2/Q3 end snapshots have 36/24/12 regulation minutes remaining; Q4 last 6 is the first play with clock in (0, 360] seconds, using its recorded clock.", '',
 'Game-clustered percentile 95% bootstrap intervals (2,000 draws, seed 20261129):', '',
 '| Slice | Δ Brier 95% interval | Δ log loss 95% interval |', '|---|---:|---:|',
 *[f"| {label} | {interval(key,'brier_clock_minus_ignore_95')} | {interval(key,'log_loss_clock_minus_ignore_95')} |" for label,key in [('All','all'),('Unresolved','unresolved'),('Fox','fox_current_zero_ignore_ge_080')]], '',
 '## Custody and exclusions', '',
 f"The candidate source contained {n(c['candidate_sides'])} NBA candidate sides in {n(c['candidate_game_dates'])} game-date groups. {n(c['game_excluded_missing_raw_summary'])} groups lacked the required raw NBA v2 summary; {n(c['eligible_games'])} games passed the game-level gates. The CSV has {n(c['scored_unique_rungs'])} distinct game-player-market-k rungs, each at four snapshots. YES and NO duplicates were collapsed ({n(c['duplicate_candidate_side'])} duplicate candidate sides); ticker-floor disagreements: {n(c['rung_ticker_k_mismatch'])}; conflicting duplicate rungs: {n(c['rung_duplicate_conflict'])}.", '',
 f"At the rung level, {n(c['rung_no_positive_minute_box'])} had no positive-minute final box appearance. PBP-to-box mismatches excluded {n(c.get('rung_pbp_box_mismatch_player_points',0))} points, {n(c.get('rung_pbp_box_mismatch_player_rebounds',0))} rebounds, {n(c.get('rung_pbp_box_mismatch_player_assists',0))} assists, and {n(c.get('rung_pbp_box_mismatch_player_threes',0))} threes rungs. Mean/SD consistency excluded {n(c['rung_any_moment_mismatch'])} rungs. The full counts and every excluded game are in results.json.", '',
 f"All {n(a['n_games'])} scored games used their pregame frozen forecast. results.json records per-game source, file hash, generation, model version, feature as-of and training cutoff; verification.json independently checks custody. Date-only metadata is accepted only if its entire UTC date precedes the game start date. No event beginning on or after the specified Los Angeles cutoff, event 401910059, or Nov 29 event is included. Final PBP counting stats had to equal the final player box for the relevant stat.", '',
 f"The pregame PMF versus moments-family tail mean absolute difference on included rungs is {x(g)}. It is a representation limitation, especially for empirical PMFs: the remaining distribution follows the frozen moments rule, not a newly fitted game-specific process. Among scored rows, v3_glm accounts for {n(r['family_rows'].get('v3_glm',0))} and v3_glm_empirical for {n(r['family_rows'].get('v3_glm_empirical',0))}; no different empirical remaining process was fitted.", '',
 'The independent verification recomputes every score and game-cluster interval from the CSV and checks the forecast source and timestamps, rung membership and ticker floor, PBP prefixes, positive-minute final box, and both probability formulas. See verification.json for the checks and full unrounded metrics.','']
 return '\n'.join(lines)
if __name__=='__main__': (P/'REPORT.md').write_text(render())

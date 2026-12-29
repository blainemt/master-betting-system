#!/usr/bin/env python3
import json, csv
ROOT = '/workspace/master-betting/research/agent37_fleet/outputs/afl5_kalshi_bust_prediction'
led = list(csv.DictReader(open(ROOT + '/multiple_testing_ledger.csv')))
def fnum(x):
    try: return float(x)
    except: return None
for x in led:
    for k in ('effect','t_game','t_date','bh_q','bonferroni_p','p_conservative'):
        x[k] = fnum(x[k])
elig = [x for x in led if x['eligible_family'] == 'True']
promoted = [x for x in led if x['promoted'] == 'True']
near = sorted([x for x in elig if x['p_conservative'] is not None], key=lambda x: x['p_conservative'])[:10]
def brief(x):
    return {k: x[k] for k in ('ledger_id','track','family','hypothesis','effect','t_game','t_date','p_conservative','bh_q','bonferroni_p','games','dates','promoted','fail_reasons')}

main = json.load(open(ROOT + '/batch_main/summary.json'))
retry = json.load(open(ROOT + '/batch_retry/summary.json'))
def cost(s): return round(sum(j.get('estimated_cost_usd') or 0 for j in s['jobs']), 5)
telemetry = {
  'batches': [
    {'label': 'batch_main (first launch)', 'batch_id': main['batch_id'], 'shards': len(main['jobs']),
     'succeeded': sum(j['status']=='succeeded' for j in main['jobs']), 'failed': sum(j['status']!='succeeded' for j in main['jobs']),
     'failure_cause': 'ModuleNotFoundError: pandas (pandas/pyarrow not in --pip list); failed in ~7 s per shard',
     'parallel_sandboxes': 43, 'sandbox': '2 vCPU / 4 GB RAM / 4 GB disk', 'wall_seconds': round(main['runtime_seconds'],1),
     'estimated_cost_usd': cost(main), 'all_deleted': all(j.get('deleted') for j in main['jobs']), 'cleanup_errors': main['cleanup_errors'],
     'finished_pt': '2026-12-26 23:45 PT'},
    {'label': 'batch_retry (rerun with pandas + pyarrow)', 'batch_id': retry['batch_id'], 'shards': len(retry['jobs']),
     'succeeded': sum(j['status']=='succeeded' for j in retry['jobs']), 'failed': sum(j['status']!='succeeded' for j in retry['jobs']),
     'parallel_sandboxes': 43, 'sandbox': '2 vCPU / 4 GB RAM / 4 GB disk', 'wall_seconds': round(retry['runtime_seconds'],1),
     'max_shard_job_seconds': round(max(j['job_seconds'] or 0 for j in retry['jobs']),1),
     'estimated_cost_usd': cost(retry), 'all_deleted': all(j.get('deleted') for j in retry['jobs']), 'cleanup_errors': retry['cleanup_errors'],
     'finished_pt': '2026-12-26 23:59 PT'}],
  'combined_estimated_cost_usd': round(cost(main) + cost(retry), 5),
  'shard_results_ok': '43/43',
  'balance_usd_at_check': 55.655738,
  'balance_checked_pt': '2026-12-27 00:12 PT',
  'other_active_sandboxes_not_afl5': ['1g0w1mv1bk (a37fleet-615266e2d4da-0)', 'bg99ph5poh (a37fleet-086dc9ca0e18-0)'],
  'note_other_sandboxes': 'Two running sandboxes belong to other fleet batches and were not touched. No AFL-5 sandbox remains.'
}
meta = json.load(open('/workspace/master-betting/research/agent37_fleet/jobs/afl5_inputs/inputs_meta.json'))
data = {
  'sources': {k: v.get('path') for k, v in meta['sources'].items()},
  'staged_inputs': 'jobs/afl5_inputs (safe exports only; no master.db, pm.db, snapshots.db, -wal/-shm, :8787, or live models opened)',
  'ticket_legs': {'rows': meta['ticket_legs']['rows'], 'tickets': meta['ticket_legs']['tickets'], 'min_date': meta['ticket_legs']['min_date'], 'max_date': meta['ticket_legs']['max_date'], 'by_sport_rows': meta['ticket_legs']['by_sport']},
  'dropped_rows_dated_ge_2026_12_27_or_undated_at_staging': meta['dropped_rows_dated_ge_2026_12_27_or_undated'],
  'historical_proxy_legs': meta['hist_highprob_legs'],
  'forward_kalshi_legs': meta['forward_kalshi_legs'],
  'nba_pregame_max_date': meta['nba_pregame']['max_date'], 'nhl_pregame_max_date': meta['nhl_pregame']['max_date'],
  'max_date_overall': '2026-12-26',
  'rows_dated_ge_2026_12_27_in_shard_outputs': 0,
  'final_holdout': 'Dec 28 2026 - Feb 25 2027 (per AFL-3 convention): 0 rows. Dec 26 is inside the user cutoff max_date <= 2026-12-26 and is included.',
  'gid_overlap': 'Walk-forward trains on dates < d and predicts date d. No (sport, game) spans more than one game_date (0 of 1,273), so train/test gid overlap is zero.',
  'leakage': 'Model and rule features are pregame rolling stats (prior games only), ask, side, market type, line, cushion, rest, and closing spread where available. Postgame minutes/margin classes are reported only as diagnostic bust anatomy and are excluded from the promotion family. In-game placements are diagnostic only.',
  'sports': 'Core 6 only; NCAAB treated as shadow-only and excluded from promotion. MLB has only 9 ticket-leg rows.'
}
mt = {
  'ledger_rows': len(led), 'eligible_unique_hypotheses': len(elig),
  'duplicates_removed_from_family': sum(1 for x in led if x['duplicate_of']),
  'p_value': 'two-sided from cluster-robust t; conservative p = max(p_game, p_date) when both exist',
  'bh_q_threshold': 0.05, 'bonferroni': 'p * eligible_unique_hypotheses <= 0.05',
  'bar': 'eligible family, not degenerate, >= 30 games and >= 5 dates, |t_game| >= 3 and |t_date| >= 3 with same sign, BH q <= 0.05, Bonferroni <= 0.05; veto families also need ROI kept minus all > 0',
  'promoted_count': len(promoted),
  'eligible_clearing_t3_both_clusters': sum(1 for x in elig if x['clears_t3_both_clusters'] == 'True'),
  'eligible_bh_pass': sum(1 for x in elig if x['bh_q'] is not None and x['bh_q'] <= 0.05),
  'eligible_bonferroni_pass': sum(1 for x in elig if x['bonferroni_p'] is not None and x['bonferroni_p'] <= 0.05),
}
findings = {
 'track1_bust_anatomy': {
  'distinct_high_prob_legs_ask_ge_0.80': {'ALL': {'n': 6560, 'games': 708, 'dates': 44, 'bust_rate': 0.116, 'mean_ask': 0.890, 'gap_hit_minus_ask': -0.0065, 'roi_net': -0.0152, 't_game': -1.38, 't_date': -1.58},
    'NBA': {'n': 4346, 'bust_rate': 0.112, 'gap': -0.0047, 'roi_net': -0.0129, 't_game': -0.82},
    'NHL': {'n': 1063, 'bust_rate': 0.106, 'gap': 0.0121, 'roi_net': 0.0053, 't_game': 1.07},
    'NFL': {'n': 578, 'bust_rate': 0.152, 'gap': -0.0350, 'roi_net': -0.0494, 't_game': -2.09, 't_date': -2.30},
    'NCAAB_shadow': {'n': 522, 'bust_rate': 0.130, 'gap': -0.0244, 'roi_net': -0.0356, 't_game': -1.33},
    'NCAAF': {'n': 51, 'games': 25, 'dates': 4, 'bust_rate': 0.137, 'note': 'too small'}},
  'weakest_slices': [
    'ALL ask 0.80-0.85: n 1274, bust 20.6%, gap -0.028, ROI -4.7%, t_game -2.20',
    'NFL ask 0.80-0.85: n 178, bust 25.3%, gap -0.072, ROI -10.0%, t_game -2.49, t_date -3.55',
    'ALL yes side: n 2704, bust 12.9%, gap -0.018, t_game -2.22; no side gap +0.001',
    'NBA protected (PROT) yes: n 669, 42 games, 7 dates, bust 14.5%, gap -0.041, t_game -2.78, t_date -7.46',
    'NBA PTS yes: n 341, bust 17.3%, gap -0.054, ROI -7.0%, t_game -2.28, t_date -2.91',
    'NFL PROT yes: n 75, 7 games, 4 dates, bust 25.3%, gap -0.130 (below size bar)'],
  'timing': 'In-game placed legs (diagnostic): n 690, bust 14.9%, gap -0.044, ROI -5.8%, t_game -3.01, t_date -3.70. Pregame-timed legs: gap -0.0004. In-game placement is the clearest bust pocket, but it is not a pregame feature.',
  'occurrence_weighted': 'Counting ticket occurrences: bust 12.0% vs 11.6% distinct, gap -0.012, t_game -1.98. Reused legs amplify busts at ticket level.',
  'bust_classes_diagnostic_postgame': {'normal_minutes_variance': 0.433, 'other_or_unknown': 0.244, 'normal_minutes_blowout_game': 0.096, 'no_postgame_minutes': 0.054, 'blowout_game': 0.050, 'minutes_drop_other': 0.035, 'near_line_0_1': 0.029, 'minutes_drop_in_blowout': 0.017},
  'nba_bust_classes': 'NBA: 54% normal-minutes variance, 15% normal minutes in a blowout, ~8% minutes drops. Most NBA busts are ordinary variance, not DNPs or minute collapses.',
  'minutes_ratio_diagnostic': 'Legs where actual minutes <= 70% of normal bust 18.1% (gap -0.077, t_game -3.09) - postgame, not usable pregame.',
  'pregame_factors': 'Thin cushion (bottom quartile) raises bust rate by +4.4 pts pooled (t_game 3.09, t_date 3.63) but only +1.4 pts after adjusting for ask (excess t 1.01): the market already prices most of it. No pregame factor shows an ask-adjusted excess bust with |t| >= 3.',
  'reuse': 'Top 10 reused bust legs account for 7.4% of bust occurrences; 8 of those top 12 are dated Dec 26 (e.g., LAC B. Ingram AST/REB prot, CHI N. Claxton REB no, WAS S. Diggs REC prot).'},
 'track2_models_and_rules': {
  'oos_quality_real_kalshi': {
    'NBA logit': 'AUC model 0.602 vs ask 0.647; Brier worse by 0.0068',
    'NBA hgb': 'AUC 0.571 vs 0.647',
    'NBA rf': 'AUC 0.611 vs 0.647',
    'NBA logit_l1': 'AUC 0.621 vs 0.647',
    'NHL logit/hgb': 'AUC 0.497 / 0.549 vs ask 0.599',
    'NFL logit': 'AUC 0.594 vs ask 0.714',
    'NCAAB logit (shadow)': 'AUC 0.577 vs ask 0.598',
    'POOLED hgb': 'AUC 0.580 vs ask 0.645'},
  'conclusion': 'On real Kalshi asks, every walk-forward bust model ranks worse than the ask itself. Permutation importance is dominated by ask, with cushion second.',
  'best_model_vetoes': [
    'NBA rf veto 20%: ROI kept -0.0002 vs all -0.0078 (dROI +0.027, t_game 1.61, t_date 1.79); vetoed legs bust 16.0% vs 10.7% overall',
    'NBA NO-side hgb veto 5%: dROI +0.104, t_game 1.67, t_date 2.29',
    'NBA thin-cushion rule veto: dROI +0.037, t_game 1.97, t_date 2.43; flagged bust 15.5% vs 9.4%',
    'Pooled ask 0.80-0.85 band veto: dROI +0.037, t_game 2.31, t_date 2.13',
    'Baseline veto lowest-ask 5% pooled: dROI +0.107, t_game 2.75, t_date 2.75 (best single veto, still < 3)'],
  'harmful': 'NHL model vetoes remove winners: NHL hgb veto 5-10% dROI -0.129/-0.133, t_game -3.04/-3.24. NHL rule R_prior_side_lt_0.8 veto dROI -0.089, t_game -3.06, t_date -4.18.',
  'historical_proxy_transfer': 'Historical NBA proxy-priced legs (translated_main_fair, 2023-12 to 2026-04) show veto dROI +0.02 to +0.04 with t ~10-12, but prices are not Kalshi asks and the signal does not transfer to real Kalshi asks. Historical NFL/NHL book-contract vetoes do not help. Not eligible for promotion.',
  'forward_transfer': 'Forward NBA legs where model_p <= ask - 0.05: hit 68.5% vs ask 92.0% (n 124, t_game -2.26). NBA disagreement veto (model <= ask - 0.03) dROI +0.148 on the kept share? reported roi_kept_minus_all +0.148, t_game 2.04, t_date 1.01. NHL disagreement veto hurt (t_game -5.06).'},
 'track3_correlated_busts': {
  'same_player_pairs': 'Same-player leg pairs co-bust more than independence: pregame all asks excess +0.038 (phi 0.30, lift 2.66, t_game 3.68, t_date 4.26, BH q 0.040, Bonferroni 0.079); high-prob ask>=0.80 excess +0.030 (t_game 3.10, t_date 3.80, BH q 0.121). Same player, different stat, same side is the driver (all asks excess +0.044, t_game 3.76, t_date 4.33, BH q 0.040, Bonferroni 0.059).',
  'same_slate': 'Same sport, same slate, different game: game-clustered t 7.37 on all asks, but date-clustered t only 1.90 - a slate-level effect that is not significant once dates are the cluster.',
  'other_relations': 'Cross-sport, same-game opponent, and same-game same-team pairs show small excess (|t| < 2.4) on high-prob legs.',
  'tickets_high_prob_pregame': '368 tickets, 40 dates: realized win 12.8% vs independence-implied 14.1% (ratio 0.91, t_date -0.85). 68% of tickets have multiple busts; 18.8% lost by exactly one leg.',
  'tickets_dec1_26': '236 tickets, 16 dates: realized win 0.42% vs implied 3.44% (ratio 0.12, t_date -5.02); mean 37 legs; 92% multi-bust. These are very large tickets, so leg-count, not correlation alone, drives losses.',
  'caps_high_prob': 'Uncapped: win 12.8%, EV after RFQ haircut -0.559. Max 1 leg per game: win ~39-43%, retains 20-29% of legs, EV after haircut -0.17 to -0.22. Keep highest ask per same-game cluster: win 48.3% vs implied 47.4% (ratio 1.02), retains 28.6%, EV posted -0.067, EV after haircut -0.198. Best cap by EV after haircut: max 2/game, 2/team, no player cap: win 29.6%, EV posted +0.131, EV after haircut -0.064.',
  'caps_dec1_26': 'Uncapped win 0.4%, ratio 0.12. Keep highest ask per game cluster: win 41.1% vs implied 35.3% (ratio 1.17), EV after haircut -0.138.',
  'rfq_haircut': 'Median fill/posted ratio 0.585 over 182 RFQ rows; caps that look fine at posted prices are negative after the haircut.',
  'slate_systemic': 'Worst sport-dates by bust minus expected: NFL 2026-12-26 (24.2% vs 11.6%), NCAAB 2026-12-11 (18.5% vs 9.9%), NFL 2026-12-21 (16.4% vs 8.9%).'},
 'track4_dec26_stress': {
  'dec26_distinct_high_prob_legs': 'Pooled hgb trained expanding on earlier dates: 294 legs, 34 busts, bust 11.6%, ROI -2.0%, AUC 0.603. Mean risk percentile of busts 0.59 vs hits 0.49.',
  'dec26_model_veto': 'Top 5% risk veto caught 6/34 busts (18%); top 10% caught 7/34 (21%); top 20% caught 13/34 (38%). ROI kept improved from -2.0% to -1.1%/-1.7%/-1.4%. NBA-only hgb top 5% caught 1/26.',
  'dec26_rule_checklist': 'Rules catching Dec 26 busts: yes side 24/34 (flagged 198 of 294 legs), long rest 26/34 (flagged 251), thin cushion 12/34, ask 0.80-0.85 9/34, minutes trend down 9/34. High-catch rules flag most of the slate, so they are not selective. Injury flag and b2b flagged 0.',
  'dec26_tickets': '36 tickets, realized win 8.3% vs implied 10.0%; 41 distinct bust legs caused 177 bust occurrences; 27 tickets lost by multiple legs, 6 by exactly one, 3 won. Model veto 20% saved 2 tickets (win 9.1% -> 15.2%). Keep highest ask per game cluster: win 80% vs implied 61%, retains 16% of legs, EV after haircut +0.198 on one date only.',
  'expanding_dec8_26': 'Pooled: 3247 OOS legs, AUC model 0.589 (hgb) / 0.615 (logit) / 0.606 (rf) vs ask 0.629. Vetoes cut bust rate slightly but ROI gains are <= 0.7 pts.',
  'postmortem_root_causes': {'variance': 28, 'model_market_disagreement': 12, 'ref_goalie_pace': 5},
  'dec26_bust_mix': '34 distinct bust legs: NBA 26, NFL 7, NCAAF 1; yes 24, no 10.'}
}
afl6 = {
 'name': 'AFL-6: same-player exposure caps + leg-count/ticket-structure economics on real Kalshi tickets, with RFQ haircut',
 'why': 'No pregame bust-risk model or veto beat the ask after multiple-testing correction. The only correlation that clears |t| >= 3 on both game and date clusters is same-player co-bust (all-asks BH q 0.040, Bonferroni 0.059-0.079, just short). Ticket losses are dominated by leg count and by repeated exposure to the same player/game, and every cap is negative after the RFQ haircut except narrow slices.',
 'design': [
   'Track A: same-player cap (max 1 leg per player per ticket) vs keep-highest-ask-per-player, evaluated walk-forward by date on real tickets, with ticket-level date-clustered tests and the empirical RFQ haircut by multiplier band.',
   'Track B: joint cap grid of legs-per-ticket (e.g., <= 5, 8, 12) x max 1 per game x max 1 per player, measuring realized vs independence win rate, EV after haircut, and share of legs retained; require >= 30 tickets and >= 5 dates per cell.',
   'Track C: in-game vs pregame placement split as a pre-placement gate (in-game high-prob legs gap -0.044, t_game -3.01), tested as a placement-timing rule with clustered t and BH/Bonferroni.',
   'Track D: ask band 0.80-0.85 and NBA PROT yes / NBA PTS yes slices as exclusion rules, walk-forward, same bar.',
   'Keep NCAAB shadow-only; same cutoff max_date <= 2026-12-26 unless Blaine extends it; 4 GB sandboxes; auto-delete.'],
 'launch': 'Not launched by this aggregation step; recommend launching after review.'
}
summary = {'batch': 'AFL-5 Kalshi high-probability leg bust prediction', 'telemetry': telemetry, 'data': data,
           'multiple_testing': mt, 'promoted_candidates': [brief(x) for x in promoted],
           'nearest_misses': [brief(x) for x in near], 'findings': findings, 'afl6_recommendation': afl6,
           'guardrails': {'research_only': True, 'live_model_edits': 0, 'git_push': False, 'real_bets': 0, 'protected_dbs_opened': False}}
json.dump(summary, open(ROOT + '/summary.json', 'w'), indent=1, default=str)
cand = {'promotion_bar': mt['bar'], 'promoted': [brief(x) for x in promoted],
        'verdict': 'No candidate cleared the full promotion bar. 0 promoted.',
        'watchlist_not_promoted': [
          {'item': 'Same-player (different stat, same side) co-bust excess', 'evidence': 'all asks: excess +0.044, t_game 3.76, t_date 4.33, BH q 0.040, Bonferroni 0.059; high-prob ask>=0.80: excess +0.036, t_game 3.28, t_date 4.40, BH q 0.116', 'status': 'fails Bonferroni; structural risk finding, use for AFL-6 cap test'},
          {'item': 'Same-player co-bust excess (any stat)', 'evidence': 'all asks excess +0.038, t_game 3.68, t_date 4.26, BH q 0.040, Bonferroni 0.079; high-prob excess +0.030, t_game 3.10, t_date 3.80, BH q 0.121', 'status': 'fails Bonferroni'},
          {'item': 'Baseline veto of lowest-ask 5% (pooled)', 'evidence': 'dROI +0.107, t_game 2.75, t_date 2.75', 'status': 'fails t >= 3'},
          {'item': 'NBA thin-cushion rule veto', 'evidence': 'dROI +0.037, t_game 1.97, t_date 2.43', 'status': 'fails t >= 3'},
          {'item': 'In-game placement underperformance', 'evidence': 'gap -0.044, t_game -3.01, t_date -3.70, 86 games, 11 dates', 'status': 'diagnostic; placement timing, not a pregame leg feature; not in promotion family'},
          {'item': 'Keep highest-ask leg per same-game cluster', 'evidence': 'high-prob tickets win 48.3% vs implied 47.4%; Dec 1-26 win 41.1% vs implied 35.3%; EV after RFQ haircut -0.198 / -0.138', 'status': 'descriptive; negative EV after haircut'}],
        'nearest_misses_by_p': [brief(x) for x in near]}
json.dump(cand, open(ROOT + '/candidates.json', 'w'), indent=1, default=str)
print('ok', len(led), len(elig), len(promoted))

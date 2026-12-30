import json, os, sys
from pathlib import Path
sys.path.insert(0, '/workspace/master-betting/research/freebuff_runs')
import queue_lock
B = Path('/workspace/master-betting/research/gb200_zero_miss')
P = B / 'prompts'; P.mkdir(exist_ok=True)
sports = ['NBA', 'NHL', 'NCAAB', 'NFL', 'NCAAF']
themes = {
 'A_band_situations': 'Within the 80-95% price band, find situations (market type, side, price sub-band, role/minutes, rest, back-to-back, spread size, time before start, live vs pregame, protected flag, model-minus-price gap) where legs reliably HIT more than their price and situations that MISS more than their price. Turn each into a concrete keep/avoid leg filter.',
 'B_nearlocks': 'Find legs that are truly 97-99%+ (near-locks) by market and situation, and check whether the price already reflects it. Report how many such legs exist per slate.',
 'C_frontier': 'Map the legs-vs-payout frontier: for each per-leg floor and leg count, the chance a ticket has zero misses and the payout. Identify the ticket shape with the highest P(zero misses) at a meaningful payout.',
 'D_correlation': 'Measure same-game and same-player combo correlation versus independence, and whether combo pricing treats correlated legs as independent.',
 'E_live_state': 'From live game state (score margin, time remaining, period), find states where the leading side wins 97%+ and compare with any live prices available.',
 'F_submarkets': 'Look for inefficient sub-markets: small-conference/non-conference NCAAB, obscure props, wide-spread or low-liquidity contracts, early lines vs late lines.',
 'G_minutes_rest': 'Quantify minutes/role, rest, back-to-back, three-in-four and blowout effects on 80-95% legs. Use only pregame-knowable features for filters.',
 'H_calibration': 'Test calibration upgrades (isotonic, Platt, beta, shrinkage, per-market) and whether the recalibrated model beats the price on Brier/log loss out of sample.',
}
common = '''
PRIORITY (Blaine, Dec 29 8:37 PM PT): by 4:00 AM PT Dec 30 the system must be as bulletproof as possible for the 4:30 AM ladder; he wants the right side of every 80%+ leg. Focus on per-leg accuracy in the 80-95% band.

DATA (derived research extracts, read-only): research/gb200_zero_miss/inputs/
- real_distinct_legs.parquet: distinct real Kalshi ticket legs Oct 21 - Dec 29 2026 with price, model_p, cal_p, live, prot, lead_h, rest_days, b2b, base_l5_min, base_start_rate_l10, hit, is_holdout.
- fs_parlay_legs.parquet: multi-season historical legs (NBA 3 seasons, NFL 3, NHL 3, NCAAB 2) with pregame features.
- kalshi_legs_85_95.csv.gz: Kalshi 85-95c pregame universe Nov 2025 - Dec 26 2026, all sports incl. NCAAF.
- live_states_preholdout.jsonl: live game-state snapshots Dec 9-27.
- Prior GB-200 results: research/gb200_zero_miss/outputs/ (leg_filter_scan_*.csv, leg_filter_stability_discovery.csv, leg_filter_eval.json) and sweep ledgers as they land.

RULES: Analyze only {sport}; never pool sports. HOLDOUT: rows placed/dated on or after 2026-12-28 are the untouched holdout. Do NOT use them to choose or tune anything; score a frozen rule on them once at the end and report it separately. Keep a multiple-testing ledger of every variant you test and apply BH (q=0.10) or Bonferroni. Cluster by game/date. A finding that does not replicate across time folds or on the holdout is NOT confirmed; say so. Research only: no bets, no orders, never edit master.db, pm.db, snapshots.db, game_model.py, picks.py or anything on :8787, no git push, never print secrets.

OUTPUT: write research/gb200_zero_miss/lane_reports/<id>.md with: summary, table of candidate filters (sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict CONFIRMED / NOT CONFIRMED / INCONCLUSIVE), and the variant count.
'''
items = []
n = 0
for sp in sports:
    for tk, td in themes.items():
        n += 1
        pid = f'GB200-{n:03d}'
        txt = f'{pid} — GB-200 zero-miss research: {tk} — {sp}\n\n{td}\n' + common.format(sport=sp)
        fn = f'00_FBQ-{pid}_{sp.lower()}_{tk}.txt'
        (P / fn).write_text(txt)
        items.append((pid, sp, tk, fn))
# Freebuff/OpenCode queue: copy prompt files into queue and register in queue.json
qdir = Path('/workspace/master-betting/research/freebuff_runs/queue')
added = 0
with queue_lock.locked() as q:
    ids = {i.get('id') for i in q['items']}
    for pid, sp, tk, fn in items:
        fid = f'00_FBQ-{pid}'
        if fid in ids:
            continue
        (qdir / fn).write_text((P / fn).read_text())
        q['items'].append({'priority': 60, 'source': 'gb200_zero_miss', 'id': fid, 'status': 'queued', 'title': f'GB-200 {tk} {sp}',
                           'prompt_file': f'research/freebuff_runs/queue/{fn}', 'domain': sp.lower(), 'pillar': 'model',
                           'created_pt': '2026-12-29 20:55 PT', 'authored_by': 'gb200', 'output_report': f'research/gb200_zero_miss/lane_reports/<id>.md'})
        added += 1
    queue_lock.save(q)
print('freebuff added', added)
# DAEX: first 20 prompts, names sort before auto-*
dq = Path('/workspace/master-betting/research/daex_cloud/queue')
k = 0
for pid, sp, tk, fn in items[:20]:
    (dq / f'00-gb200-{pid}-{sp.lower()}-{tk}.md').write_text((P / fn).read_text()); k += 1
print('daex added', k)
# DeepSeek pending: 6 prompts
dp = Path('/workspace/master-betting/research/ops/llm_routine_dispatcher/deepseek_pending'); dp.mkdir(exist_ok=True)
k = 0
for pid, sp, tk, fn in items:
    if tk == 'A_band_situations' or (tk == 'G_minutes_rest' and sp == 'NBA'):
        (dp / f'{pid}_{sp.lower()}_{tk}.md').write_text((P / fn).read_text()); k += 1
print('deepseek staged', k)
json.dump([{'id': p, 'sport': s, 'theme': t, 'file': f} for p, s, t, f in items], open(P / 'index.json', 'w'), indent=1)

#!/usr/bin/env python3
"""Inventory of in-game NCAAB Kalshi prices readable on disk (read-only). Paper only.
Sources: research/ncaab/capture/quotes.jsonl (NCAAB specialist pre-tip capture; markets stay 'active' after tip, so it
also records in-game prices ~every 30 min), event_game_map.json (Kalshi code -> ESPN game_id + start_utc),
research/live_game/capture/*.jsonl (ESPN scoreboard state, to label each observation live/final).
'master.db' and 'snapshots.db' checks are done separately (see inventory output notes).
Writes ncaab_forward/price_source_inventory.json."""
import json, glob, collections, statistics
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
PT = ZoneInfo('America/Los_Angeles')
ROOT = Path('/workspace/master-betting')
QC = ROOT / 'research/ncaab/capture'
LG = ROOT / 'research/live_game'
FREEZE = datetime(2026, 12, 11, 11, 26, 47, tzinfo=timezone.utc)
def p(s):
    s = s.replace(' ', 'T')
    return datetime.fromisoformat(s.replace('Z', '+00:00'))
def pt(d): return d.astimezone(PT).strftime('%Y-%m-%d %H:%M')
m = json.load(open(QC / 'event_game_map.json'))
starts = {k: p(v['start_utc']) for k, v in m.items() if v.get('start_utc')}
gid = {k: str(v.get('game_id')) for k, v in m.items()}
S = collections.defaultdict(list)
for f in sorted(glob.glob(str(LG / 'capture/*.jsonl'))):
    for l in open(f):
        try: d = json.loads(l)
        except Exception: continue
        if d.get('league') != 'ncaab': continue
        S[d['event_id']].append((p(d['fetched_at']), d.get('status'), bool(d.get('is_final')), d.get('period'), d.get('sec_remaining')))
for k in S: S[k].sort()
obs = collections.defaultdict(lambda: collections.defaultdict(lambda: {'series': collections.Counter(), 'two_sided': collections.Counter()}))
nrows = 0; first = last = None; runs = set()
for line in open(QC / 'quotes.jsonl'):
    if not line.strip(): continue
    d = json.loads(line); nrows += 1
    o = p(d['observed_at']); runs.add(d['observed_at'])
    first = o if first is None or o < first else first; last = o if last is None or o > last else last
    et = d.get('event_ticker') or ''
    code = et.split('-', 1)[1] if '-' in et else ''
    st = starts.get(code)
    if st is None or not (st <= o < st + timedelta(hours=3)): continue
    e = obs[code][d['observed_at']]
    e['series'][d['series']] += 1
    yb, ya = d.get('yb'), d.get('ya')
    if yb is not None and ya is not None and 0 < yb <= ya < 1: e['two_sided'][d['series']] += 1
labels = collections.Counter()
day = collections.defaultdict(lambda: {'events_post_start_window': set(), 'games_live_obs': set(), 'live_obs': 0, 'live_times': set(),
                                       'live_obs_per_game': collections.Counter(), 'series_games_live': collections.defaultdict(set)})
live_per_game = collections.Counter()
for code, od in obs.items():
    g = gid[code]; st = starts[code]
    d = st.astimezone(PT).strftime('%Y-%m-%d')
    day[d]['events_post_start_window'].add(code)
    for o, info in od.items():
        ot = p(o)
        if g not in S:
            labels['no_live_game_state_capture'] += 1; continue
        prev = [x for x in S[g] if x[0] <= ot]
        if not prev:
            labels['obs_before_first_state_row'] += 1; continue
        x = prev[-1]; age = (ot - x[0]).total_seconds()
        if x[2] or x[1] == 'post':
            labels['final_at_obs'] += 1; continue
        if x[1] != 'in':
            labels['status_' + str(x[1])] += 1; continue
        if age > 180:
            labels['live_but_state_older_than_180s'] += 1; continue
        labels['live_at_obs_state_within_180s'] += 1
        day[d]['games_live_obs'].add(g); day[d]['live_obs'] += 1; day[d]['live_times'].add(o)
        live_per_game[g] += 1
        for s in info['series']: day[d]['series_games_live'][s].add(g)
out = {'generated_note': 'read-only inventory; counts are (event, observation) pairs unless stated',
       'quotes_jsonl': {'rows': nrows, 'distinct_observed_at': len(runs), 'first_observed_pt': pt(first), 'last_observed_pt': pt(last)},
       'freeze_utc': FREEZE.isoformat(), 'labels_of_post_start_window_observations': dict(labels), 'by_pt_start_date': {}}
for d in sorted(day):
    v = day[d]
    out['by_pt_start_date'][d] = {'events_with_obs_in_start_to_start+3h': len(v['events_post_start_window']),
        'games_with_live_obs': len(v['games_live_obs']), 'live_obs': v['live_obs'], 'distinct_live_observation_times': len(v['live_times']),
        'first_live_obs_pt': pt(p(min(v['live_times']))) if v['live_times'] else None,
        'last_live_obs_pt': pt(p(max(v['live_times']))) if v['live_times'] else None,
        'series_games_live': {s: len(gs) for s, gs in sorted(v['series_games_live'].items())},
        'start_after_freeze': None}
# post-freeze summary
pf_games = set(); pf_live = set()
for code, st in starts.items():
    if st > FREEZE:
        pf_games.add(gid[code])
cap_pf = {g for g, rows in S.items()}
for d, v in day.items():
    for g in v['games_live_obs']:
        pass
post = [g for g in live_per_game]
out['live_obs_per_game_distribution'] = dict(sorted(collections.Counter(live_per_game.values()).items()))
Path(LG / 'ncaab_forward/price_source_inventory.json').write_text(json.dumps(out, indent=1) + '\n')
print(json.dumps(out, indent=1))

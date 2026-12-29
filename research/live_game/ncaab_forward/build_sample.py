#!/usr/bin/env python3
"""Step 1 of the forward score of frozen live_gauss_ncaab_v1 (PREREG_live_gauss_ncaab_v1_forward.md, frozen a8810de08).
Read-only. Builds the sample: NCAAB games seen by the live-game logger with scheduled tip strictly after the model freeze and
before the prereg commit, mapped to a Kalshi event code via research/ncaab/capture/event_game_map.json, with an ESPN summary.
Also extracts the stored in-game observations from research/ncaab/capture/quotes.jsonl (read-only; never written) for the 4 gate
series, labelled live per prereg section 1 (latest logger state row at/before observed_at: status 'in', not final, age <= 180 s).
Writes sample_games.json and stored_live_obs.jsonl.gz under ncaab_forward/. Paper only."""
import json, glob, gzip, collections
from datetime import datetime, timezone, timedelta
from pathlib import Path
ROOT = Path('/workspace/master-betting')
QC = ROOT / 'research/ncaab/capture'; LG = ROOT / 'research/live_game'; OUT = LG / 'ncaab_forward'
FREEZE = datetime(2026, 12, 11, 11, 26, 47, tzinfo=timezone.utc)
PREREG_COMMIT = datetime(2026, 12, 16, 16, 17, 31, tzinfo=timezone.utc)   # a8810de08 author date 08:17:31 -0800
SERIES = ('KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL', 'KXNCAAMBTEAMTOTAL')
def p(s): return datetime.fromisoformat(s.replace(' ', 'T').replace('Z', '+00:00'))
m = json.load(open(QC / 'event_game_map.json'))
code_by_gid = collections.defaultdict(list)
for k, v in m.items():
    if v.get('game_id') is not None: code_by_gid[str(v['game_id'])].append(k)
S = collections.defaultdict(list); cap_start = {}
for f in sorted(glob.glob(str(LG / 'capture/*.jsonl'))):
    for l in open(f):
        try: d = json.loads(l)
        except Exception: continue
        if d.get('league') != 'ncaab': continue
        S[d['event_id']].append((p(d['fetched_at']), d.get('status'), bool(d.get('is_final'))))
        if d.get('start_utc'): cap_start[d['event_id']] = d['start_utc']
for k in S: S[k].sort()
drops = collections.Counter(); games = {}
for gid, st in cap_start.items():
    st = p(st)
    if not (st > FREEZE): continue
    if st >= PREREG_COMMIT: drops['tip_after_prereg_commit_(prospective,_not_final_yet)'] += 1; continue
    codes = code_by_gid.get(gid, [])
    if not codes: drops['unmapped_event_map_codes_0'] += 1; continue
    if len(codes) > 1: drops['event_map_codes_2_resolved_by_stored_quotes_or_kalshi_event'] += 1
    sp = ROOT / f'data/cbb/summaries/{gid}.json'
    if not sp.exists(): drops['no_summary'] += 1; continue
    games[gid] = {'espn_id': gid, 'code': codes[0], 'candidate_codes': codes, 'start_utc_capture': st.isoformat(), 'map': m[codes[0]]}
print('games', len(games), dict(drops), flush=True)
code2gid = {c: k for k, g in games.items() for c in g['candidate_codes']}
starts = {c: p(g['start_utc_capture']) for g in games.values() for c in g['candidate_codes']}
seen_codes = collections.defaultdict(set)
def live_label(gid, ot):
    prev = None
    for x in S.get(gid, []):
        if x[0] <= ot: prev = x
        else: break
    if prev is None: return 'no_state_before'
    if prev[2] or prev[1] == 'post': return 'final'
    if prev[1] != 'in': return 'status_' + str(prev[1])
    if (ot - prev[0]).total_seconds() > 180: return 'state_older_180s'
    return 'live'
labels = collections.Counter(); n = 0
cache = {}
with gzip.open(OUT / 'stored_live_obs.jsonl.gz', 'wt') as fo:
    for line in open(QC / 'quotes.jsonl'):
        if '"observed_at": "2026-12-1' not in line: continue
        d = json.loads(line)
        if d.get('series') not in SERIES: continue
        et = d.get('event_ticker') or ''
        code = et.split('-', 1)[1] if '-' in et else ''
        if code not in code2gid: continue
        o = p(d['observed_at']); st = starts[code]
        if not (st <= o < st + timedelta(hours=4)): continue
        gid = code2gid[code]; seen_codes[gid].add(code)
        key = (gid, d['observed_at'])
        if key not in cache: cache[key] = live_label(gid, o)
        lab = cache[key]; labels[lab] += 1
        if lab != 'live': continue
        fo.write(json.dumps({'espn_id': gid, 'code': code, 'series': d['series'], 'ticker': d['ticker'], 'floor_strike': d.get('floor_strike'),
                             'observed_at': d['observed_at'], 'yb': d.get('yb'), 'ya': d.get('ya')}) + '\n'); n += 1
live_games = sorted({k[0] for k, v in cache.items() if v == 'live'})
for g in games:
    games[g]['stored_live'] = g in live_games
    if len(games[g]['candidate_codes']) > 1:
        sc = sorted(seen_codes.get(g, ()))
        games[g]['code'] = sc[0] if len(sc) == 1 else None   # None -> resolve via Kalshi events endpoint in fetch step
        games[g]['code_resolution'] = {'stored_quote_codes': sc}
out = {'freeze_utc': FREEZE.isoformat(), 'prereg_commit_utc': PREREG_COMMIT.isoformat(), 'n_games': len(games),
       'n_games_with_stored_live_obs': len(live_games), 'drops': dict(drops), 'stored_row_labels': dict(labels), 'stored_live_rows': n, 'games': games}
(OUT / 'sample_games.json').write_text(json.dumps(out, indent=1) + '\n')
print(json.dumps({k: v for k, v in out.items() if k != 'games'}, indent=1))

#!/usr/bin/env python3
"""Build a compact per-player-game box table WITH shot attempts (FGA, 3PA, FTA) for the AST/3PT floor-screen study.

Sources (targeted directory listings + per-file reads, read-only; no DB, no recursive grep):
  data/raw/nba_v2/summary/<eid>.json        (ESPN summaries cached by the model pipeline)
  research/nba_specialist/blowout_mixture/cache/summary/<eid>.json
  research/nba_specialist/forward_logger/data/box/<eid>.json (compact: no attempts) -> refetch attempts from ESPN if missing
  public ESPN summary endpoint for any final game in forward_logger/data/hist_box.jsonl not found locally
Output: box_attempts.jsonl (one row per final game) in this folder. Paper research only.
"""
import json, sys, time, datetime as dt, zoneinfo
from pathlib import Path
import urllib.request

ROOT = Path('/workspace/master-betting')
HERE = Path(__file__).resolve().parent
PT = zoneinfo.ZoneInfo('America/Los_Angeles')
SRC_DIRS = [ROOT/'data/raw/nba_v2/summary', ROOT/'research/nba_specialist/blowout_mixture/cache/summary']
HIST = ROOT/'research/nba_specialist/forward_logger/data/hist_box.jsonl'

def parse(s, eid):
    try:
        comp = s['header']['competitions'][0]
    except Exception:
        return None
    st = (comp.get('status') or {}).get('type', {}).get('name')
    if st != 'STATUS_FINAL': return None
    tip = comp.get('date')
    if not tip: return None
    t = dt.datetime.fromisoformat(tip.replace('Z', '+00:00')).astimezone(PT)
    teams = {c['homeAway']: c['team']['abbreviation'] for c in comp.get('competitors', [])}
    score = {c['team']['abbreviation']: c.get('score') for c in comp.get('competitors', [])}
    players = []
    for tb in s.get('boxscore', {}).get('players', []):
        team = tb['team']['abbreviation']
        for stat in tb.get('statistics', []):
            labels = stat.get('labels', [])
            for a in stat.get('athletes', []):
                if a.get('didNotPlay'): continue
                v = dict(zip(labels, a.get('stats', [])))
                try: mins = float(v.get('MIN') or 0)
                except: mins = 0
                if mins <= 0: continue
                def mk(x):
                    try:
                        m, att = str(x).split('-'); return int(m), int(att)
                    except: return None, None
                fgm, fga = mk(v.get('FG')); tpm, tpa = mk(v.get('3PT')); ftm, fta = mk(v.get('FT'))
                def num(x):
                    try: return int(x)
                    except: return None
                players.append(dict(pid=str(a['athlete'].get('id')), name=a['athlete'].get('displayName'), team=team,
                    starter=bool(a.get('starter')), min=mins, PTS=num(v.get('PTS')), REB=num(v.get('REB')), AST=num(v.get('AST')),
                    TPM=tpm, TPA=tpa, FGM=fgm, FGA=fga, FTM=ftm, FTA=fta, TO=num(v.get('TO')), PF=num(v.get('PF'))))
    if not players: return None
    return dict(eid=str(eid), date=t.date().isoformat(), tip=t.isoformat(), home=teams.get('home'), away=teams.get('away'), score=score, players=players)

def fetch(eid):
    url = f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={eid}'
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

out = {}; stats = dict(local=0, fetched=0, failed=0)
for d in SRC_DIRS:
    if not d.exists(): continue
    for p in sorted(d.iterdir()):
        if p.suffix != '.json': continue
        try: r = parse(json.load(open(p)), p.stem)
        except Exception: r = None
        if r and r['eid'] not in out:
            out[r['eid']] = r; stats['local'] += 1
want = [json.loads(l)['eid'] for l in open(HIST)]
missing = [e for e in want if e not in out]
print('hist games', len(want), 'missing locally', len(missing), file=sys.stderr)
for e in missing:
    try:
        r = parse(fetch(e), e)
        if r: out[e] = r; stats['fetched'] += 1
        else: stats['failed'] += 1
    except Exception as ex:
        stats['failed'] += 1; print('fail', e, ex, file=sys.stderr)
    time.sleep(0.2)
still = [e for e in want if e not in out]
rows = sorted(out.values(), key=lambda r: r['tip'])
with open(HERE/'box_attempts.jsonl', 'w') as fh:
    for r in rows: fh.write(json.dumps(r, separators=(',', ':')) + '\n')
import collections
ds = collections.Counter(r['date'] for r in rows)
print(json.dumps(dict(stats, games=len(rows), first=rows[0]['date'], last=rows[-1]['date'], hist_missing_after=still)))
print(sorted((k, v) for k, v in ds.items() if k >= '2026-10-15'))

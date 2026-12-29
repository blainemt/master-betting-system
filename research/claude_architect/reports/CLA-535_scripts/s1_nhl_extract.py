"""CLA-535 S1: NHL possession-type (rush / rebound / turnover-rush / forecheck / settled) extract
from ESPN NHL summaries in data/raw/grading/espn_nhl_*.json (read-only JSON, no database).

Holdout: games whose Pacific date is 2026-12-27 or later are skipped before any outcome is read.

Definitions (shooting-team attack frame, x' = x * dir, dir = sign of the median x of the team's
unblocked attempts with |x| > 25 in that period; blue line at x' = 25):
  attempt      = Shot (506), Missed (507), Goal (505); blocked shots (508) only used as "previous events"
  rebound      = previous play is an attempt (505-508) by the same shooting team, dt <= 3 s
  rush         = not rebound; previous play (any type) dt <= 4 s and located at x' < 25 (neutral or own zone)
  to_rush      = rush whose previous play within 6 s window is a Takeaway by the shooting team or a Giveaway by
                 the opponent (turnover transition, the NBA/NCAAB 'steal transition' analog)
  forecheck    = not rebound/rush; Takeaway by shooting team / Giveaway by opponent at x' >= 25 within 6 s
  settled      = everything else (the 'half-court' analog: cycle / point shots / set play)
Shootout (period 5 in regular season with no clock) excluded.
"""
import json, glob, statistics, datetime, sys

OUT = '/workspace/master-betting/research/claude_architect/reports/CLA-535_scripts/nhl_types_games.jsonl'
HOLD = '2026-12-27'
ATT = {'505', '506', '507'}
SHOTLIKE = {'505', '506', '507', '508'}


def secs(c):
    try:
        m, s = c.split(':')
        return int(m) * 60 + int(s)
    except Exception:
        return None


def pt_date(iso):
    dt = datetime.datetime.strptime(iso[:16], '%Y-%m-%dT%H:%M') - datetime.timedelta(hours=8)
    return dt.strftime('%Y-%m-%d')


def main():
    n_out = n_skip = 0
    with open(OUT, 'w') as fo:
        for f in sorted(glob.glob('/workspace/master-betting/data/raw/grading/espn_nhl_*.json')):
            try:
                d = json.load(open(f))
            except Exception:
                continue
            comp = d['header']['competitions'][0]
            dpt = pt_date(comp['date'])
            if dpt >= HOLD:
                n_skip += 1
                continue
            teams = {c['team']['id']: {'ab': c['team'].get('abbreviation'), 'ha': c['homeAway'],
                                       'sc': float(c.get('score') or 0)} for c in comp['competitors']}
            if len(teams) != 2:
                continue
            tids = list(teams)
            other = {tids[0]: tids[1], tids[1]: tids[0]}
            # roster: athlete -> team, box line
            box = {}
            for tb in d.get('boxscore', {}).get('players', []):
                tid = tb['team']['id']
                for st in tb.get('statistics', []):
                    if st.get('name') == 'goalies':
                        continue
                    keys = st.get('keys', [])
                    for a in st.get('athletes', []):
                        if not a.get('stats'):
                            continue
                        s = dict(zip(keys, a['stats']))
                        try:
                            box[a['athlete']['id']] = {'id': a['athlete']['id'], 'nm': a['athlete']['displayName'],
                                                       'pos': a['athlete'].get('position', {}).get('abbreviation'),
                                                       't': tid, 'toi': secs(s.get('timeOnIce', '0:00')) or 0,
                                                       'g': int(s.get('goals', 0)), 'a': int(s.get('assists', 0)),
                                                       's': int(s.get('shotsTotal', 0))}
                        except Exception:
                            pass
            plays = []
            for p in d.get('plays', []):
                per = p.get('period', {}).get('number')
                t = secs(p.get('clock', {}).get('displayValue', ''))
                ty = p.get('type', {}).get('id')
                if per is None or t is None or ty is None:
                    continue
                parts = p.get('participants') or []
                a0 = parts[0]['athlete']['id'] if parts and 'athlete' in parts[0] else None
                tm = p.get('team', {}).get('id')
                if ty in SHOTLIKE and a0 in box:
                    tm = box[a0]['t']  # shooting team from roster (ESPN blocked-shot team field is the blocker)
                co = p.get('coordinate') or {}
                plays.append({'per': per, 't': t, 'ty': ty, 'tm': tm, 'a0': a0, 'x': co.get('x'), 'y': co.get('y'),
                              'ev': (p.get('strength', {}) or {}).get('abbreviation') == 'even-strength'})
            if not plays:
                continue
            maxper = max(p['per'] for p in plays)
            # attack direction per team-period
            dirs = {}
            for per in set(p['per'] for p in plays):
                for tid in tids:
                    xs = [p['x'] for p in plays if p['per'] == per and p['tm'] == tid and p['ty'] in ATT
                          and p['x'] is not None and abs(p['x']) > 25]
                    if len(xs) >= 2:
                        dirs[(per, tid)] = 1 if statistics.median(xs) > 0 else -1
            for (per, tid), v in list(dirs.items()):
                o = other[tid]
                if (per, o) not in dirs:
                    dirs[(per, o)] = -v
            T = {tid: {'att': 0, 'sog': 0, 'g': 0, 'rush': 0, 'rush_sog': 0, 'rush_g': 0, 'to_rush': 0, 'reb': 0,
                       'reb_sog': 0, 'fc': 0, 'set': 0, 'set_sog': 0, 'set_g': 0, 'ev_att': 0, 'ev_rush': 0, 'nodir': 0}
                 for tid in tids}
            P = {}
            for i, p in enumerate(plays):
                if p['ty'] not in ATT or p['tm'] not in T:
                    continue
                if p['per'] >= 5 and maxper >= 5 and p['t'] == 0:
                    continue
                tid = p['tm']
                dr = dirs.get((p['per'], tid))
                prev = None
                for j in range(i - 1, -1, -1):
                    q = plays[j]
                    if q['per'] != p['per']:
                        break
                    prev = q
                    break
                cls = 'set'
                if dr is None:
                    T[tid]['nodir'] += 1
                if prev is not None:
                    dt = p['t'] - prev['t']
                    xr = prev['x'] * dr if (prev['x'] is not None and dr is not None) else None
                    if prev['ty'] in SHOTLIKE and prev['tm'] == tid and dt <= 3:
                        cls = 'reb'
                    elif dt <= 4 and xr is not None and xr < 25:
                        cls = 'rush'
                    # turnover window
                    to_x = None
                    for j in range(i - 1, -1, -1):
                        q = plays[j]
                        if q['per'] != p['per'] or p['t'] - q['t'] > 6:
                            break
                        if (q['ty'] == '1401' and q['tm'] == tid) or (q['ty'] == '1402' and q['tm'] == other[tid]):
                            to_x = q['x'] * dr if (q['x'] is not None and dr is not None) else None
                            break
                    if cls == 'rush' and to_x is not None and to_x < 25:
                        T[tid]['to_rush'] += 1
                        cls_to = True
                    if cls == 'set' and to_x is not None and to_x >= 25:
                        cls = 'fc'
                r8 = False
                if prev is not None and cls != 'reb':
                    xr8 = prev['x'] * dr if (prev['x'] is not None and dr is not None) else None
                    r8 = (p['t'] - prev['t']) <= 8 and xr8 is not None and xr8 < 25
                is_sog = p['ty'] in ('505', '506')
                is_g = p['ty'] == '505'
                tt = T[tid]
                tt['rush8'] = tt.get('rush8', 0) + r8
                tt['rush8_g'] = tt.get('rush8_g', 0) + (r8 and is_g)
                tt['att'] += 1
                tt['sog'] += is_sog
                tt['g'] += is_g
                tt['ev_att'] += p['ev']
                if cls == 'rush':
                    tt['rush'] += 1; tt['rush_sog'] += is_sog; tt['rush_g'] += is_g; tt['ev_rush'] += p['ev']
                elif cls == 'reb':
                    tt['reb'] += 1; tt['reb_sog'] += is_sog
                elif cls == 'fc':
                    tt['fc'] += 1
                else:
                    tt['set'] += 1; tt['set_sog'] += is_sog; tt['set_g'] += is_g
                if p['a0']:
                    pp = P.setdefault(p['a0'], {'att': 0, 'sog': 0, 'rush': 0, 'rush_sog': 0, 'reb': 0, 'fc': 0, 'set': 0})
                    pp['att'] += 1; pp['sog'] += is_sog
                    pp[cls] += 1
                    pp['rush8'] = pp.get('rush8', 0) + r8
                    if cls == 'rush':
                        pp['rush_sog'] += is_sog
            pc = (d.get('pickcenter') or [{}])[0]
            row = {'gid': d['header']['id'], 'd': dpt, 'ts': comp['date'],
                   'ou': pc.get('overUnder'), 'spread': pc.get('spread'), 'fav': pc.get('details'),
                   'teams': [{'tid': tid, **teams[tid], **T[tid]} for tid in tids],
                   'P': [{**b, **P.get(aid, {'att': 0, 'sog': 0, 'rush': 0, 'rush_sog': 0, 'reb': 0, 'fc': 0, 'set': 0, 'rush8': 0})}
                         for aid, b in box.items()]}
            fo.write(json.dumps(row) + '\n')
            n_out += 1
    print('games written', n_out, 'skipped holdout', n_skip)


if __name__ == '__main__':
    main()

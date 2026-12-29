"""Offline 89% calibration refresh. Run python3 research/cal89/update.py.

Writes RESULTS.md, results.json and the dated summary; no network or venue calls
in the main refresh. Legacy helper functions remain for import compatibility.
"""
import glob, json, math, os, sqlite3, sys, urllib.request
from datetime import datetime, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
STAT = {'points': 'points', 'rebounds': 'rebounds', 'assists': 'assists', 'threes': 'threePointFieldGoalsMade-threePointFieldGoalsAttempted'}
FILL_UTC = {'kalshi_combo_2026-10-21_legs.json': '2026-10-21T23:37:24+00:00'}  # research/cal89/RESULTS.md provenance


def wilson(k, n, z=1.96):
    if not n: return (None, None)
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def summary(rows, key, lo=.89):
    sel = [r for r in rows if r.get(key) is not None and r[key] >= lo]
    k = sum(r['y'] for r in sel); lo_ci, hi_ci = wilson(k, len(sel))
    return dict(n=len(sel), hits=k, hit_rate=k / len(sel) if sel else None, mean_p=sum(r[key] for r in sel) / len(sel) if sel else None,
                wilson95=[lo_ci, hi_ci])


def pick_log_rows(c):
    out = {}
    q = """SELECT p.*, coalesce(p.start_utc, e.start_utc) AS st FROM pick_log p LEFT JOIN events e USING(event_id)
           WHERE p.result IN ('win','loss') ORDER BY p.shown_at, p.id"""
    for r in c.execute(q):
        r = dict(r)
        if 'placed_in_game' in (r['flags'] or '') or not r['st'] or not r['shown_at'] < r['st']: continue
        key = (r['league'], r['event_id'], r['player'] or '', r['market'], r['selection'], r['line'])
        out.setdefault(key, dict(source='pick_log', id=r['id'], league=r['league'], market=r['market'], venue=r['venue'],
                                 model_p=r['model_prob'], price=r['venue_implied'] if r['venue'] == 'Kalshi' else None,
                                 y=int(r['result'] == 'win'), captured_at=r['shown_at'], start_utc=r['st']))
    return list(out.values())


def official_list_rows(c):
    """Official graded list legs (daily_top50.official: v1 + first model-only version), earliest per contract."""
    sys.path.insert(0, ROOT)
    import daily_top50
    out = {}
    for snap in sorted(daily_top50.official(c, '*'), key=lambda s: s['created_at']):
        grades = dict(c.execute("SELECT idx, result FROM list_grades WHERE snapshot_id=?", (snap['id'],)).fetchall())
        for i, r in enumerate(snap['rows']):
            res = grades.get(i)
            if res not in ('win', 'loss'): continue
            p = r.get('hit_prob') if r.get('prob_source', 'model') == 'model' else None
            cap = r.get('frozen_at') or r.get('shown_at') or snap['created_at']
            if p is None or not r.get('start_utc') or not cap < r['start_utc']: continue
            price = r.get('yes_ask') / 100 if r.get('yes_ask') is not None else (r.get('venue_price') if r.get('venue') == 'Kalshi' else None)
            key = (r.get('league'), r.get('event_id'), r.get('player') or '', r.get('market'), r.get('selection'), r.get('line'))
            out.setdefault(key, dict(source='official_list', list=snap['tag'], league=r.get('league'), market=r.get('market'), venue=r.get('venue'),
                                     who=r.get('who'), line=r.get('line'), selection=r.get('selection'), model_p=p, price=price,
                                     y=int(res == 'win'), captured_at=cap, start_utc=r['start_utc']))
    return list(out.values())


def espn_box(eid, cache):
    if eid in cache: return cache[eid]
    j = json.load(urllib.request.urlopen(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={eid}', timeout=20))
    if not j['header']['competitions'][0]['status']['type'].get('completed'): cache[eid] = None; return None
    box = {}
    for t in j.get('boxscore', {}).get('players', []):
        s = t['statistics'][0]
        for a in s['athletes']:
            d = dict(zip(s['keys'], a.get('stats') or []))
            if d: box[a['athlete']['displayName']] = {k: int(str(d.get(v, '0')).split('-')[0]) if str(d.get(v, '0')).split('-')[0].isdigit() else None for k, v in STAT.items()}
    cache[eid] = box; return box


def real_rows(c):
    out, cache, unresolved = [], {}, 0
    for path in sorted(glob.glob(os.path.join(ROOT, 'data/real_bets/*_legs.json'))):
        legs = json.load(open(path)); name = os.path.basename(path)
        if not isinstance(legs, list): continue
        for l in legs:
            if not isinstance(l, dict) or l.get('hit_prob') is None or l.get('placed_in_game'): continue
            fill = FILL_UTC.get(name)
            if not fill or not fill < l['start_utc']: continue  # unknown or post-start capture is not pregame
            n, stat = l['strike'].split('+')[0], l['strike'].split()[-1].lower()
            ev = c.execute("SELECT event_id FROM events WHERE league='nba' AND start_utc=? AND (? LIKE '%'||home||'%')", (l['start_utc'], l['game'])).fetchone()
            box = espn_box(ev[0], cache) if ev else None
            v = (box or {}).get(l['who'], {}).get(stat)
            if v is None: unresolved += 1; continue
            out.append(dict(source='real_kalshi', file=name, who=l['who'], strike=l['strike'], model_p=l['hit_prob'], price=l['yes_ask'] / 100,
                            y=int(v >= int(n)), actual=v, captured_at=fill, start_utc=l['start_utc']))
    return out, unresolved


def main():
    # The complete refresh preserves earliest captures and separates timing/venue cohorts.
    sys.path.insert(0, ROOT)
    from research.cal89.refresh import main as refresh
    return refresh()


if __name__ == '__main__':
    main()

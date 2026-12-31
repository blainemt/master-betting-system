#!/usr/bin/env python3
"""Dec 30 2026 run: paper-grade held Dabble slips Dec 17-28 (latest non-superseded per date) from ESPN final boxes,
write grade + miss breakdown + cumulative leg-type check into slips json/md. ESPN summaries cached in boxes/."""
import json, math, sys, time, urllib.request, unicodedata, re, collections, pathlib
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
D = pathlib.Path('/workspace/master-betting/research/dabble_tracking'); S = D/'slips'; B = D/'boxes'
SP = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl'}
NOW = datetime.now(ZoneInfo('America/Los_Angeles'))
def get(url, cache=None):
    if cache and cache.exists(): return json.loads(cache.read_text())
    for i in range(3):
        try:
            d = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30).read())
            if cache and d.get('header', {}).get('competitions', [{}])[0].get('status', {}).get('type', {}).get('completed'):
                cache.parent.mkdir(parents=True, exist_ok=True); cache.write_text(json.dumps(d))
            return d
        except Exception as e: err = e; time.sleep(1 + i)
    raise RuntimeError(f'{url}: {err}')
def norm(n): return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode().lower().replace(' jr', '').replace(' iii', '').replace(' ii', ''))
_sb = {}
def events(lg, date):
    k = (lg, date)
    if k not in _sb:
        ids = []
        for dd in (date, (datetime.strptime(date, '%Y%m%d') + timedelta(days=1)).strftime('%Y%m%d')):
            j = get(f'https://site.api.espn.com/apis/site/v2/sports/{SP[lg]}/scoreboard?dates={dd}&limit=100')
            ids += [e['id'] for e in j.get('events', [])]
        _sb[k] = ids
    return _sb[k]
_box = {}
def box(lg, eid):
    if eid not in _box: _box[eid] = get(f'https://site.api.espn.com/apis/site/v2/sports/{SP[lg]}/summary?event={eid}', B/lg/f'{eid}.json')
    return _box[eid]
def row(bx, player):
    for t in bx.get('boxscore', {}).get('players', []):
        for st in t.get('statistics', []):
            labels = st.get('labels') or st.get('names') or []
            for a in st.get('athletes', []):
                if norm(a['athlete']['displayName']) == norm(player):
                    return dict(zip(labels, a.get('stats', []))), a
    return None
def num(r, *ks):
    for k in ks:
        if k in r:
            v = r[k]
            if isinstance(v, str) and '-' in v and not v.startswith('-'): v = v.split('-')[0]
            try: return float(v)
            except: return None
    return None
def statval(lg, r, stat):
    if lg == 'nhl':
        g, a, s = num(r, 'G'), num(r, 'A'), num(r, 'S', 'SOG')
        return {'points': (g or 0) + (a or 0) if g is not None else None, 'assists': a, 'goals': g, 'shots_on_goal': s}.get(stat)
    p, rb, a, st, bl, t3 = num(r, 'PTS'), num(r, 'REB'), num(r, 'AST'), num(r, 'STL'), num(r, 'BLK'), num(r, '3PT')
    if p is None: return None
    m = {'points': p, 'rebounds': rb, 'assists': a, 'threes': t3, 'steals': st, 'blocks': bl,
         'points_rebounds_assists': p + rb + a, 'points_rebounds': p + rb, 'points_assists': p + a, 'rebounds_assists': rb + a}
    if stat in ('double_double', 'triple_double'):
        c = sum(1 for x in (p, rb, a, st, bl) if x >= 10); return 1.0 if c >= (2 if stat == 'double_double' else 3) else 0.0
    return m.get(stat)
def grade_leg(leg, date):
    lg = leg['league']; stat = leg.get('stat') or leg.get('market')
    eids = [str(leg[k]) for k in ('espn_event', 'event_id') if leg.get(k)] or events(lg, date.replace('-', ''))
    for eid in eids:
        try: bx = box(lg, eid)
        except Exception as e: continue
        f = row(bx, leg['player'])
        if not f: continue
        r, a = f
        done = bx.get('header', {}).get('competitions', [{}])[0].get('status', {}).get('type', {}).get('completed')
        if not done: return 'pending', None
        if a.get('didNotPlay') or not r: return 'void', None
        v = statval(lg, r, stat)
        if v is None: return 'unresolved', None
        if v == leg['line']: return 'void', v
        return ('hit' if (v > leg['line'] if leg['side'] == 'more' else v < leg['line']) else 'miss'), v
    return 'unresolved', None
def lt(l): return f"{l['league']} {l.get('stat') or l.get('market')} {l['side']} {float(l['line']):g}"
TARGETS = {'2026-12-17': ['2026-12-17_dabble16_1523'], '2026-12-25': ['2026-12-25_dabble16_main_1131'],
           '2026-12-26': ['2026-12-26_dabble16_1506_A', '2026-12-26_dabble16_1506_B', '2026-12-26_dabble16_1506_C'],
           '2026-12-28': ['2026-12-28_dabble16_1521']}
base = {r['leg_type']: r for r in json.load(open(S/'2026-12-16_dabble16_1531.json'))['grade']['leg_type_check']['cumulative']}
cum = {k: dict(graded=v['graded'], win=v['win'], psum=v['mean_p_est'] * v['p_est_count'], pn=v['p_est_count']) for k, v in base.items()}
out = {}
for date, sids in TARGETS.items():
    seen = set()
    for sid in sids:
        p = S/f'{sid}.json'; d = json.load(open(p))
        if d.get('status') == 'superseded': continue
        bd = collections.OrderedDict(); rec = collections.Counter(); hits = 0
        for l in d['legs']:
            res, v = grade_leg(l, date); l['result'] = res; l['actual'] = v
            k = lt(l); b = bd.setdefault(k, dict(leg_type=k, legs=0, win=0, loss=0, unresolved=0, misses=[], unresolved_players=[]))
            b['legs'] += 1
            if res == 'hit': b['win'] += 1; rec['win'] += 1
            elif res == 'miss': b['loss'] += 1; rec['loss'] += 1; b['misses'].append(f"{l['player']} ({l.get('team','')}) actual {v:g}")
            else: b['unresolved'] += 1; rec['unresolved'] += 1; b['unresolved_players'].append(f"{l['player']} ({res})")
            key = (l['player'], k)
            if res in ('hit', 'miss') and key not in seen:
                seen.add(key); c = cum.setdefault(k, dict(graded=0, win=0, psum=0.0, pn=0))
                c['graded'] += 1; c['win'] += res == 'hit'
                pe = l.get('p_est') or l.get('model_p')
                if pe: c['psum'] += pe; c['pn'] += 1
        d['grade'] = dict(status='final' if rec['unresolved'] == 0 else 'partial', recorded_at=NOW.isoformat(),
                          grader='builders/2026-12-30_dabble/grade_held_1217_1228.py (ESPN final boxes; held paper slip, never delivered/placed)',
                          record=dict(win=rec['win'], loss=rec['loss'], unresolved=rec['unresolved']),
                          slip_result=f"{'won' if rec['loss']==0 and rec['unresolved']==0 else 'lost'} ({rec['win']} of {len(d['legs'])} hit)",
                          miss_breakdown_by_leg_type=list(bd.values()))
        out[sid] = (d, p)
rows = []
for k, c in cum.items():
    obs = c['win'] / c['graded'] if c['graded'] else None; mp = c['psum'] / c['pn'] if c['pn'] else None
    z = None
    if obs is not None and mp and 0 < mp < 1: z = round((obs - mp) / math.sqrt(mp * (1 - mp) / c['graded']), 2)
    rows.append(dict(leg_type=k, graded=c['graded'], win=c['win'], observed=round(obs, 4) if obs is not None else None,
                     mean_p_est=round(mp, 4) if mp else None, z=z, flagged=bool(c['graded'] >= 30 and z is not None and z < -1.5),
                     cap2_small_n=bool(c['graded'] < 30 and z is not None and z < -1.5)))
rows.sort(key=lambda r: -r['graded'])
check = dict(rule='flag for cap (max 4) only if n>=30 graded and observed more than 1.5 SE below mean p_est; coaching cap 2 when z<-1.5 with n<30',
             scope='Dec 16 cumulative (Nov 28-Dec 16) + held paper slips Dec 17 1523, Dec 25 main_1131, Dec 26 1506 A/B/C, Dec 28 1521 (distinct legs once per date)',
             cumulative=rows, flagged=[r['leg_type'] for r in rows if r['flagged']], cap2_small_n=[r['leg_type'] for r in rows if r['cap2_small_n']])
for sid, (d, p) in out.items():
    g = d['grade']; g['leg_type_check'] = check
    types = collections.Counter(lt(l).rsplit(' ', 2)[0] for l in d['legs']); top = types.most_common(1)[0]
    g['correlation_note'] = f"{top[0]} is {top[1]} of 16 legs" + (' (mostly one market type: treat as one correlated bet)' if top[1] >= 9 else '')
    p.write_text(json.dumps(d, indent=1))
    md = p.with_suffix('.md'); txt = md.read_text() if md.exists() else ''
    txt = txt.split('\n## Grade')[0].rstrip() + f"\n\n## Grade ({g['status']}, {NOW:%b %d %I:%M %p} PT)\nResult: {g['slip_result']} (W {g['record']['win']} / L {g['record']['loss']} / unresolved {g['record']['unresolved']}). Held paper slip, never placed.\n\n| Leg type | Legs | W | L | U | Missed |\n|---|---|---|---|---|---|\n"
    txt += ''.join(f"| {b['leg_type']} | {b['legs']} | {b['win']} | {b['loss']} | {b['unresolved']} | {'; '.join(b['misses'] + b['unresolved_players'])} |\n" for b in g['miss_breakdown_by_leg_type'])
    txt += f"\n{g['correlation_note']}.\nLeg-type flags (n>=30, z<-1.5): {', '.join(check['flagged']) or 'none'}; small-n cap-2: {', '.join(check['cap2_small_n']) or 'none'}.\n"
    md.write_text(txt)
    print(sid, g['slip_result'], 'unresolved:', [u for b in g['miss_breakdown_by_leg_type'] for u in b['unresolved_players']])
print('FLAGGED', check['flagged'], 'CAP2', check['cap2_small_n'])
print(json.dumps([r for r in rows if r['leg_type'].split(' ')[1] in ('double_double','triple_double','points','threes')][:12]))

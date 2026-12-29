#!/usr/bin/env python3
"""Drill-down of model-selected Dabble legs: composition (stat, side, line), price-capture status, book no-vig for the same side,
and hit rates split by whether the Dabble price was captured. Read-only (master.db pick_log)."""
import sqlite3, collections, unicodedata, re
from common import *
def nm(s): s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower(); return re.sub(r'[^a-z]', '', s)
c = sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro', uri=True)
D = {}
for (lg, pl, mk, line, st, sel, vp, mp, fp, act, sh, nb) in c.execute("""select league,player,market,line,start_utc,selection,venue_price,model_prob,fair_prob,actual,shown_at,n_books
        from pick_log where venue='Dabble' and actual is not null and shown_at < start_utc order by shown_at"""):
    if line is None or st is None: continue
    k = (lg, mk, nm(pl), line, st); d = D.setdefault(k, dict(lg=lg, mk=mk.replace('PROP:player_', ''), line=line, start=st[:10], act=act, vps=set(), p_over=None, f_over=None, nb=0))
    d['vps'].add(vp)
    if mp is not None: d['p_over'] = mp if sel == 'over' else 1 - mp
    if fp is not None: d['f_over'] = fp if sel == 'over' else 1 - fp
    d['nb'] = max(d['nb'], nb or 0)
legs = []
for d in D.values():
    if d['act'] == d['line'] or d['p_over'] is None: continue
    vps = {v for v in d['vps'] if v is not None}
    status = 'noprice' if not vps else ('std' if all(abs(v) <= 115 for v in vps) else 'adjusted')
    for side in ('more', 'less'):
        pm = d['p_over'] if side == 'more' else 1 - d['p_over']
        fpv = None if d['f_over'] is None else (d['f_over'] if side == 'more' else 1 - d['f_over'])
        hit = int(d['act'] > d['line']) if side == 'more' else int(d['act'] < d['line'])
        legs.append(dict(d, side=side, pm=pm, fp=fpv, hit=hit, status=status, game=(d['lg'], d['start'])))
for lg in ('nhl', 'nba', 'nfl'):
    xs = [l for l in legs if l['lg'] == lg and l['pm'] >= 0.60]
    print(f'\n== {lg} model p>=0.60: n={len(xs)}')
    g = collections.defaultdict(list)
    for l in xs: g[(l['status'], l['mk'], l['side'], l['line'] if l['line'] <= 2.5 else '>2.5')].append(l)
    for k, v in sorted(g.items(), key=lambda kv: -len(kv[1]))[:14]:
        fps = [l['fp'] for l in v if l['fp'] is not None]
        s = cluster_stats(v, lambda l: l['hit'])
        print(f"  {k}: n={len(v)} hit {100*s['mean']:.1f}% [{100*s['lo']:.1f},{100*s['hi']:.1f}] model {100*sum(l['pm'] for l in v)/len(v):.1f}% book-novig {100*sum(fps)/len(fps) if fps else float('nan'):.1f}% (n_fp={len(fps)})")
    for stt in ('std', 'noprice', 'adjusted'):
        v = [l for l in xs if l['status'] == stt]
        if len(v) < 30: continue
        for nmn, z in (('disc', [l for l in v if l['start'] < SPLIT]), ('conf', [l for l in v if l['start'] >= SPLIT])):
            s = cluster_stats(z, lambda l: l['hit'])
            if s: print(f"  status={stt} {nmn}: n={s['n']} hit {100*s['mean']:.1f}% [{100*s['lo']:.1f},{100*s['hi']:.1f}]")
    # legs where model and book both favour the side vs model-only
    for lab, f in (('book no-vig also >=0.577', lambda l: l['fp'] is not None and l['fp'] >= 0.577), ('book no-vig <0.55 (model-only disagreement)', lambda l: l['fp'] is not None and l['fp'] < 0.55)):
        v = [l for l in xs if f(l) and l['status'] == 'std']
        if len(v) >= 30:
            s = cluster_stats(v, lambda l: l['hit']); print(f"  std, {lab}: n={len(v)} hit {100*s['mean']:.1f}% [{100*s['lo']:.1f},{100*s['hi']:.1f}]")

print('\n== Verified standard-price Dabble legs only (price captured, |price|<=115), ALL lines (not only model-selected)')
allL = []
for d in D.values():
    if d['act'] == d['line']: continue
    vps = {v for v in d['vps'] if v is not None}
    if not vps or not all(abs(v) <= 115 for v in vps): continue
    for side in ('more', 'less'):
        allL.append(dict(d, side=side, hit=int(d['act'] > d['line']) if side == 'more' else int(d['act'] < d['line']), game=(d['lg'], d['start'])))
for lg in ('nba', 'nhl', 'nfl'):
    for mk in sorted({l['mk'] for l in allL if l['lg'] == lg}) + ['ALL']:
        for side in ('more', 'less'):
            v = [l for l in allL if l['lg'] == lg and (mk == 'ALL' or l['mk'] == mk) and l['side'] == side]
            if len(v) < 80: continue
            S = [cluster_stats(z, lambda l: l['hit']) for z in (v, [l for l in v if l['start'] < SPLIT], [l for l in v if l['start'] >= SPLIT])]
            f = lambda s: '—' if not s else f"n={s['n']} {100*s['mean']:.1f}% [{100*s['lo']:.1f},{100*s['hi']:.1f}]"
            print(f"  {lg} {mk} {side.upper()}: ALL {f(S[0])} | DISC {f(S[1])} | CONF {f(S[2])}")

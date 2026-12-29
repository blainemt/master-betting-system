#!/usr/bin/env python3
"""(b) Our model's edge, measured only on forward-locked forecasts (locked before kickoff/tip, graded after) = games the model had not seen.
 1. master.db forecasts x Kalshi last-pregame ladder rung at the SAME line (legs_*.json): log-loss model vs Kalshi mid; ROI at Kalshi ask+fee
    when model edge (p - ask - fee) exceeds 0/3/5/10c, side picked by the model. Disc/conf split at 2026-11-13.
 2. forecasts vs sportsbook no-vig (nv_prob) and best book price (best_over/best_under) on all graded forecasts.
 3. Dabble More/Less: every Dabble line logged pre-start in pick_log (dedup per player-stat-line-game), both sides graded from `actual`;
    hit rate vs per-leg break-even (2-pick 3x = 57.7%, 6-pick 40x = 54.1%); and model-selected legs (pick_log model_prob, logged pre-start).
Read-only."""
import sqlite3, json, collections, math, unicodedata, re, os
from common import *
ROOT = '/workspace/master-betting'
def nm(s): s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower(); s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', s); return re.sub(r'[^a-z]', '', s)
c = sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True)
lines = []; P = lambda s: (print(s), lines.append(s))
fm = lambda s: '—' if not s else f"n={s['n']} g={s['games']} ROI {100*s['roi']:+.1f}% [{100*s['roi_lo']:+.1f},{100*s['roi_hi']:+.1f}]"
LL = lambda p, y: -math.log(min(max(p if y else 1 - p, 1e-6), 1))
# Kalshi rung index
K = {}
for lg in ('nfl', 'nba', 'nhl'):
    by = collections.defaultdict(dict)
    for x in json.load(open(LEGS % lg)):
        if x['mins_before'] <= 360 and x['market'].startswith('PROP'): by[x['ticker']][x['side']] = x
    for tk, s in by.items():
        if 'YES' in s and 'NO' in s:
            y = s['YES']; K[(lg, y['market'].replace('PROP:', ''), nm(y['player']), round(y['line'], 1), y['start'][:10])] = (y['ask'], s['NO']['ask'], y['hit'], game_of(y['event']))
F = list(c.execute("select model,league,event_id,player,market,line,prob,nv_prob,best_over,best_under,start_utc,locked_at,y from forecasts where y is not null and locked_at < start_utc"))
P(f'# 1. Forecasts (locked pre-start, graded) matched to a Kalshi rung at the same line; total graded forecasts {len(F)}')
byM = collections.defaultdict(list)
for (mo, lg, ev, pl, mk, line, p, nv, bo, bu, st, la, y) in F:
    k = (lg, mk, nm(pl), round(line, 1), st[:10])
    if k in K:
        ya, na, hit, g = K[k]
        if hit != y: continue           # settlement disagreement (rare); skip
        byM[mo].append(dict(p=p, ya=ya, na=na, y=y, game=g, start=st[:10], mid=(ya + 1 - na) / 2))
for mo, rs in sorted(byM.items()):
    if len(rs) < 40: continue
    llm = sum(LL(r['p'], r['y']) for r in rs) / len(rs); llk = sum(LL(r['mid'], r['y']) for r in rs) / len(rs)
    d = cluster_stats(rs, lambda r: LL(r['p'], r['y']) - LL(r['mid'], r['y']))
    P(f"- {mo}: matched n={len(rs)} games={d['games']}  logloss model {llm:.4f} vs Kalshi mid {llk:.4f}  diff {d['mean']:+.4f} [{d['lo']:+.4f},{d['hi']:+.4f}] (negative = model better)")
    for thr in (0.0, 0.03, 0.05, 0.10):
        bets = []
        for r in rs:
            ey = r['p'] - r['ya'] - FEE(r['ya']); en = (1 - r['p']) - r['na'] - FEE(r['na'])
            if max(ey, en) > thr:
                side_y = ey >= en; a = r['ya'] if side_y else r['na']
                bets.append(dict(game=r['game'], start=r['start'], ask=a, hit=r['y'] if side_y else 1 - r['y'], yes=side_y, e=max(ey, en)))
        if len(bets) < 15: continue
        pnl = lambda b: b['hit'] - b['ask'] - FEE(b['ask']); cost = lambda b: b['ask'] + FEE(b['ask'])
        S = {n: cluster_stats(z, pnl, cost) for n, z in (('all', bets), ('disc', [b for b in bets if b['start'] < SPLIT]), ('conf', [b for b in bets if b['start'] >= SPLIT]))}
        P(f"    edge>{thr:.2f}: bets {len(bets)} (YES {sum(b['yes'] for b in bets)}), claimed edge {100*sum(b['e'] for b in bets)/len(bets):+.1f}c | DISC {fm(S['disc'])} | CONF {fm(S['conf'])} | ALL {fm(S['all'])}")
P('\n# 2. Forecasts vs sportsbook no-vig (all graded forecasts with nv_prob); ROI at best book price when model edge > threshold')
def dec(a): return None if a is None or a == 0 else 1 + (a / 100 if a > 0 else 100 / -a)
G = collections.defaultdict(list)
for (mo, lg, ev, pl, mk, line, p, nv, bo, bu, st, la, y) in F:
    if nv is None: continue
    G[mo].append(dict(p=p, nv=nv, y=y, game=ev, start=st[:10], do=dec(bo), du=dec(bu)))
for mo, rs in sorted(G.items()):
    if len(rs) < 40: continue
    d = cluster_stats(rs, lambda r: LL(r['p'], r['y']) - LL(r['nv'], r['y']))
    P(f"- {mo}: n={len(rs)} games={d['games']} logloss diff model-minus-book {d['mean']:+.4f} [{d['lo']:+.4f},{d['hi']:+.4f}]")
    for thr in (0.03, 0.05, 0.10):
        bets = []
        for r in rs:
            if r['do'] and r['p'] * r['do'] - 1 > thr: bets.append(dict(game=r['game'], start=r['start'], pnl=(r['do'] - 1) if r['y'] else -1, side='over'))
            elif r['du'] and (1 - r['p']) * r['du'] - 1 > thr: bets.append(dict(game=r['game'], start=r['start'], pnl=(r['du'] - 1) if not r['y'] else -1, side='under'))
        if len(bets) < 15: continue
        S = {n: cluster_stats(z, lambda b: b['pnl'], lambda b: 1) for n, z in (('all', bets), ('disc', [b for b in bets if b['start'] < SPLIT]), ('conf', [b for b in bets if b['start'] >= SPLIT]))}
        P(f"    EV>{thr:.2f} at best book price: bets {len(bets)} (over {sum(b['side']=='over' for b in bets)}) | DISC {fm(S['disc'])} | CONF {fm(S['conf'])} | ALL {fm(S['all'])}")
P('\n# 3. Dabble More/Less (standard-price legs: no adjusted price or |price|<=115). Hit rate vs break-even 57.7% (2-pick) / 54.1% (6-pick)')
D = {}
for (lg, pl, mk, line, st, sel, vp, mp, cp, fp, act, sh) in c.execute("""select league,player,market,line,start_utc,selection,venue_price,model_prob,cal_p,fair_prob,actual,shown_at
        from pick_log where venue='Dabble' and actual is not null and shown_at < start_utc order by shown_at"""):
    if line is None or st is None: continue
    k = (lg, mk, nm(pl), line, st)
    po = None
    if mp is not None: po = mp if sel == 'over' else 1 - mp
    prev = D.get(k)
    D[k] = dict(lg=lg, mk=mk.replace('PROP:player_', ''), line=line, start=st[:10], game=(lg, st[:10], 'x'), act=act,
                std=(vp is None or abs(vp) <= 115), p_over=po if po is not None else (prev or {}).get('p_over'))
BE2, BE6 = 0.5774, 0.5409
legs = []
for k, d in D.items():
    if not d['std'] or d['act'] == d['line']: continue
    for side in ('more', 'less'):
        hit = int(d['act'] > d['line']) if side == 'more' else int(d['act'] < d['line'])
        pm = None if d['p_over'] is None else (d['p_over'] if side == 'more' else 1 - d['p_over'])
        legs.append(dict(d, side=side, hit=hit, pm=pm, game=(d['lg'], d['start'])))
P(f'graded Dabble lines {len(legs)//2}')
fam = []
for (lg, mk) in sorted({(l['lg'], l['mk']) for l in legs}) + [(lg, 'ALL') for lg in ('nba', 'nfl', 'nhl')]:
    for side in ('more', 'less'):
        xs = [l for l in legs if l['lg'] == lg and (mk == 'ALL' or l['mk'] == mk) and l['side'] == side]
        if len(xs) < 100: continue
        S = {n: cluster_stats(z, lambda l: l['hit'] - BE2) for n, z in (('all', xs), ('disc', [l for l in xs if l['start'] < SPLIT]), ('conf', [l for l in xs if l['start'] >= SPLIT]))}
        fam.append(((lg, mk, side), S, xs))
rej = bh([S['disc']['p'] if S['disc'] else 1 for _, S, _ in fam])
for ((lg, mk, side), S, xs), rj in zip(fam, rej):
    h = sum(l['hit'] for l in xs) / len(xs)
    f2 = lambda s: '—' if not s else f"n={s['n']} hit {100*(s['mean']+BE2):.1f}% [{100*(s['lo']+BE2):.1f},{100*(s['hi']+BE2):.1f}]"
    P(f"{'BH ' if rj else ''}{lg} {mk} {side.upper()}: hit {100*h:.1f}% (vs 57.7%/54.1%) | DISC {f2(S['disc'])} | CONF {f2(S['conf'])} | ALL {f2(S['all'])}")
P('\n  Model-selected Dabble legs (model prob for that side >= threshold), hit rate with game-clustered CI')
for lg in ('nba', 'nhl', 'nfl', 'ALL'):
    for thr in (0.55, 0.58, 0.60, 0.65):
        xs = [l for l in legs if l['pm'] is not None and l['pm'] >= thr and (lg == 'ALL' or l['lg'] == lg)]
        if len(xs) < 50: continue
        S = {n: cluster_stats(z, lambda l: l['hit']) for n, z in (('all', xs), ('disc', [l for l in xs if l['start'] < SPLIT]), ('conf', [l for l in xs if l['start'] >= SPLIT]))}
        f3 = lambda s: '—' if not s else f"n={s['n']} hit {100*s['mean']:.1f}% [{100*s['lo']:.1f},{100*s['hi']:.1f}]"
        P(f"  {lg} model p>={thr:.2f} (mean model p {100*sum(l['pm'] for l in xs)/len(xs):.1f}%): DISC {f3(S['disc'])} | CONF {f3(S['conf'])} | ALL {f3(S['all'])}")
open(os.path.join(HERE, 'model_edge_scan.md'), 'w').write('\n'.join(lines) + '\n')

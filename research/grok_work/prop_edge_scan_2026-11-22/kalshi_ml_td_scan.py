#!/usr/bin/env python3
"""(1) Kalshi game moneylines (master.db quotes, book=Kalshi, market=ML, last quote with an ask before start), both sides, by price band.
(2) NFL anytime-TD YES vs NO at Underdog (master.db quotes, last pregame two-sided quote), graded with nflverse weekly stats
(data/raw/nfl_week_2026.csv; rushing_tds + receiving_tds). Read-only."""
import sqlite3, collections, csv, unicodedata, re, math, json, os
from common import *
ROOT = '/workspace/master-betting'
c = sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True)
ev = {e: (lg, st, hs, as_) for e, lg, st, hs, as_ in c.execute("select event_id,league,start_utc,home_score,away_score from events where completed=1")}
lines = []; P = lambda s: (print(s), lines.append(s))
P('# Kalshi game moneylines (taker at ask + 0.07P(1-P) fee), last pregame quote, both sides')
rows = []
for e, lg, sel, ask, fa in c.execute("""select q.event_id,q.league,q.selection,q.ask,q.fetched_at from quotes q join
        (select event_id e, selection s, max(fetched_at) f from quotes where book='Kalshi' and market='ML' and ask is not null and ask>0 and ask<1
         and event_id in (select event_id from events where completed=1) and fetched_at < (select start_utc from events where events.event_id=quotes.event_id) group by 1,2) m
        on q.event_id=m.e and q.selection=m.s and q.fetched_at=m.f where q.book='Kalshi' and q.market='ML' and q.ask is not null"""):
    if e not in ev: continue
    _, st, hs, as_ = ev[e]
    if hs is None or hs == as_: continue
    win = (hs > as_) if sel == 'home' else (as_ > hs)
    rows.append(dict(lg=lg, game=e, side=sel, ask=ask, hit=int(win), start=st[:10], band=band(ask), role='fav' if ask >= .5 else 'dog'))
P(f'n legs {len(rows)} games {len({r["game"] for r in rows})} by league ' + str(collections.Counter(r['lg'] for r in rows)))
pnl = lambda r: r['hit'] - r['ask'] - FEE(r['ask']); cost = lambda r: r['ask'] + FEE(r['ask'])
fam = []
for lg in sorted({r['lg'] for r in rows}):
    for key, f in (('ALL', lambda r: True), ('fav', lambda r: r['role'] == 'fav'), ('dog', lambda r: r['role'] == 'dog'), ('home', lambda r: r['side'] == 'home'), ('away', lambda r: r['side'] == 'away')) + tuple(
            (b, (lambda b: lambda r: r['band'] == b)(b)) for b in ('5-15', '15-40', '40-60', '60-85', '85-98')):
        xs = [r for r in rows if r['lg'] == lg and f(r)]
        if len(xs) < 40: continue
        S = {nm: cluster_stats(z, pnl, cost) for nm, z in (('all', xs), ('disc', [z for z in xs if z['start'] < SPLIT]), ('conf', [z for z in xs if z['start'] >= SPLIT]))}
        fam.append(((lg, key), S, sum(x['hit'] for x in xs) / len(xs), sum(x['ask'] for x in xs) / len(xs)))
rej = bh([S['disc']['p'] if S['disc'] else 1 for _, S, _, _ in fam])
fm = lambda s: '—' if not s else f"n={s['n']} ROI {100*s['roi']:+.1f}% [{100*s['roi_lo']:+.1f},{100*s['roi_hi']:+.1f}]"
for (k, S, h, a), rj in zip(fam, rej):
    P(f"{'BH ' if rj else ''}{k} ask {a:.2f} hit {h:.3f} | DISC {fm(S['disc'])} | CONF {fm(S['conf'])} | ALL {fm(S['all'])}")

P('\n# NFL anytime TD (Underdog prices), YES vs NO, de-vigged two-sided last pregame quote; graded with nflverse weekly TDs')
def nm(s): s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower(); s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', s); return re.sub(r'[^a-z]', '', s)
st = collections.defaultdict(dict)
for r in csv.DictReader(open(f'{ROOT}/data/raw/nfl_week_2026.csv')):
    try: td = int(float(r.get('rushing_tds') or 0)) + int(float(r.get('receiving_tds') or 0))
    except ValueError: continue
    st[(nm(r['player_display_name']), r['team'])] = st.get((nm(r['player_display_name']), r['team']), {})
    st[nm(r['player_display_name'])][int(r['week'])] = td
q = collections.defaultdict(dict)
for e, pl, sel, price, fa in c.execute("""select event_id,player,selection,price,fetched_at from quotes where book='Underdog' and market='PROP:player_anytime_td' and league='nfl'
        and event_id in (select event_id from events where completed=1 and league='nfl') order by fetched_at"""):
    if e in ev and fa < ev[e][1]: q[(e, pl)][sel] = (price, fa)
# map event -> nfl week via start date (2026 season week 1 = Sep 10 2026 Thursday)
import datetime as dt
def week(s):
    t = dt.datetime.fromisoformat(s.replace('Z', '+00:00')) - dt.timedelta(hours=8)   # PT game date; NFL weeks run Tue-Mon
    return (t.date() - dt.date(2026, 9, 8)).days // 7 + 1
td_rows = []
for (e, pl), s in q.items():
    if 'over' not in s or 'under' not in s: continue
    o, u = am2 = s['over'][0], s['under'][0]
    po = 1 / (1 + (o / 100 if o > 0 else 100 / -o)); pu = 1 / (1 + (u / 100 if u > 0 else 100 / -u))
    k = nm(pl); w = week(ev[e][1]) if ev[e][1][11:13] >= '12' or True else None
    wk = st.get(k, {})
    tdv = wk.get(w) if wk else None
    if tdv is None: continue
    hit = int(tdv >= 1); fair = po / (po + pu)
    for side, p_imp, fp, h in (('YES', po, fair, hit), ('NO', pu, 1 - fair, 1 - hit)):
        dec = 1 / p_imp
        td_rows.append(dict(game=e, start=ev[e][1][:10], side=side, fair=fp, pimp=p_imp, hit=h, pnl=h * dec - 1, band=band(fp)))
P(f'graded player-games {len(td_rows)//2}, games {len({r["game"] for r in td_rows})}')
for side in ('YES', 'NO'):
    for b in ('ALL', '5-15', '15-40', '40-60', '60-85', '85-98'):
        xs = [r for r in td_rows if r['side'] == side and (b == 'ALL' or r['band'] == b)]
        if len(xs) < 40: continue
        cal = cluster_stats(xs, lambda r: r['hit'] - r['fair'])
        S = {nmn: cluster_stats(z, lambda r: r['pnl'], lambda r: 1.0) for nmn, z in (('all', xs), ('disc', [z for z in xs if z['start'] < SPLIT]), ('conf', [z for z in xs if z['start'] >= SPLIT]))}
        P(f"TD {side} fair-band {b}: n={len(xs)} g={cal['games']} hit {sum(r['hit'] for r in xs)/len(xs):.3f} vs no-vig fair {sum(r['fair'] for r in xs)/len(xs):.3f} -> calib {100*cal['mean']:+.1f} [{100*cal['lo']:+.1f},{100*cal['hi']:+.1f}] pts | ROI at Underdog price DISC {fm(S['disc'])} CONF {fm(S['conf'])} ALL {fm(S['all'])}")
open(os.path.join(HERE, 'kalshi_ml_td_scan.md'), 'w').write('\n'.join(lines) + '\n')

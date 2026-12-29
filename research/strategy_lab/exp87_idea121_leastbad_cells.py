#!/usr/bin/env python3
"""Exp 87 = IDEA-121: least-bad Exp 43 series cells vs the full 0.87-0.99 prop pool, for forced $1 parlays.
DESCRIPTIVE / EXPLORATORY UNREGISTERED (no new prereg: registry has 8 open and no closure surplus). PAPER / READ-ONLY, no network.
Standing order: a forced $1 parlay is required every slate; this only tries to lose less, never claims a forced ticket is +EV.

Declared before computing:
 - Same snapshot and fee as Exp 43, from exp43_cache only (S-2h hourly candle; YES a = yes_ask, NO a = 1-yes_bid; 0 < bid <= ask < 1;
   r = (y - a - 0.07a(1-a))*100). Event date from the event ticker, same ev_date as Exp 43.
 - FREEZE window: event dates 2026-11-06..2026-11-27 only. Nov 28-29 (barred) and Nov 30 are excluded from the rule table and shown separately.
   Nov 30 is held out of the freeze at Ideas Bot's request, not used to pick cells.
 - Pool: 0.87 <= a <= 0.99 (the construction pool). Also the Exp 43 0.90-0.99 subset, to independently verify Ideas Bot's cleaned
   band numbers (0.90-0.93 -1.59 [-2.50,-0.64]; 0.96-0.99 -2.05 [-2.52,-1.60]; ALL -1.96 [-2.44,-1.49]). Bands: 0.87-0.90, 0.90-0.93,
   0.93-0.96, 0.96-0.99. Series cells for every Exp 43 series, especially KXNBAREB, KXNBAPTS, KXNBA3PT.
 - Inference: game-clustered bootstrap (gm = league + event-ticker segment 2), B 2000, seed 59 (same as Exp 43, for a clean verify).
   95% CI = 2.5/97.5 percentiles. IDEA-56 window on every cell; n_days < 14 -> TOO SHORT (cell cannot be frozen as eligible).
 - Frozen rule (set now, before reading cells): a series is LEAST-BAD / eligible for forced-ticket construction iff it is an NBA prop
   series, n_days >= 14, and the 95% CI upper bound on fee-adj r in the 0.87-0.99 pool is > -1.0 pts. NHL series are reported but
   not in the forced-NBA construction set. Report only; no builder change.
 - OOS: Dec 1+ settled props at the same S-2h snapshot vs the full 0.87-0.99 pool and vs eligible series. Win = eligible-series mean r
   minus pool mean r is >= 0.7 pts/leg with game-clustered CI excluding 0, over >= 7 nights. If no Dec 1+ graded snapshot data exists,
   OOS is not scored and the needed forward data is stated.
 - Shared-game check (separate, read-only jsonl): forced attempt rows on Dec 1, whether open tickets share games (Ideas example:
   T2a/T1a/T3a ~15:40 PT, LACPHX and UTAGSW).
"""
import os, json, collections, datetime as dt
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(H, 'exp43_cache'); R = os.path.abspath(os.path.join(H, '../..'))
SERIES = {'nba': ['KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT', 'KXNBAPRA', 'KXNBASTL', 'KXNBABLK'],
          'nhl': ['KXNHLPTS', 'KXNHLAST', 'KXNHLGOAL', 'KXNHLSAVE']}
NBA = set(SERIES['nba']); MON = dict(JAN=1, FEB=2, MAR=3, APR=4, MAY=5, JUN=6, JUL=7, AUG=8, SEP=9, OCT=10, NOV=11, DEC=12)
LO, HI = dt.date(2026, 11, 6), dt.date(2026, 11, 27)
BAR = {dt.date(2026, 11, 28), dt.date(2026, 11, 29)}
HOLD = {dt.date(2026, 11, 30)}
def ev_date(ev):
    seg = ev.split('-')[1]; return dt.date(2000 + int(seg[:2]), MON[seg[2:5]], int(seg[5:7]))
sn = json.load(open(os.path.join(C, 'snapshots.json')))
mk = {}
for lg, ss in SERIES.items():
    for s in ss:
        for m in json.load(open(os.path.join(C, f'mk_{s}.json'))):
            mk[m['ticker']] = (lg, s, m)
rows = []
for t, v in sn['snaps'].items():
    if t not in mk: continue
    lg, s, m = mk[t]; c = v['c']
    if not (v['T'] - 3600 <= c['ts'] <= v['T']) or c['bid'] is None or c['ask'] is None: continue
    bid, ask = float(c['bid']), float(c['ask'])
    if not (0 < bid <= ask < 1): continue
    try: d = ev_date(m['event_ticker'])
    except Exception: continue
    res = m.get('result'); sv = float(m['settlement_value_dollars']) if m.get('settlement_value_dollars') is not None else None
    yv = 1.0 if res == 'yes' else 0.0 if res == 'no' else sv
    if yv is None: continue
    for side, a, y in (('yes', ask, yv), ('no', round(1 - bid, 4), 1 - yv)):
        if 0.87 <= a <= 0.99:
            rows.append(dict(lg=lg, series=s, ticker=t, side=side, a=a, y=y, binary=res in ('yes', 'no'),
                             day=d.isoformat(), gm=lg + ':' + m['event_ticker'].split('-')[1],
                             r=(y - a - 0.07 * a * (1 - a)) * 100, raw=(y - a) * 100))
D = pd.DataFrame(rows)
D['band'] = pd.cut(D.a, [0.8699, 0.90 - 1e-9, 0.93 - 1e-9, 0.96 - 1e-9, 0.9901],
                   labels=['0.87-0.90', '0.90-0.93', '0.93-0.96', '0.96-0.99']).astype(str)
def boot_ci(x, seed=59):
    g = x.groupby('gm').r.agg(['sum', 'size']); rng = np.random.default_rng(seed)
    k = rng.integers(0, len(g), (2000, len(g)))
    v = g['sum'].values[k].sum(1) / g['size'].values[k].sum(1)
    return [round(float(q), 2) for q in np.percentile(v, [2.5, 97.5])]
def cell(x):
    if not len(x): return dict(n=0)
    days = sorted(x.day.unique())
    return dict(n=int(len(x)), n_games=int(x.gm.nunique()), n_days=len(days), date_min=days[0], date_max=days[-1],
                TOO_SHORT_IDEA56=len(days) < 14, hit=round(float(x.y.mean()), 4), mean_ask=round(float(x.a.mean()), 4),
                signal_hit_minus_ask_pp=round(float(x.raw.mean()), 2), r_after_fee=round(float(x.r.mean()), 2),
                ci95=boot_ci(x), ci_upper=round(float(boot_ci(x)[1]), 2))
def table(x):
    bands = ['0.87-0.90', '0.90-0.93', '0.93-0.96', '0.96-0.99']
    return dict(ALL=cell(x), by_band={b: cell(x[x.band == b]) for b in bands},
                by_series={s: cell(x[x.series == s]) for s in sorted(x.series.unique())},
                by_league={lg: cell(x[x.lg == lg]) for lg in ('nba', 'nhl')},
                by_side={s: cell(x[x.side == s]) for s in ('yes', 'no')},
                pool_090_099=cell(x[(x.a >= 0.90) & (x.a <= 0.99)]),
                bands_090_099={b: cell(x[x.band == b]) for b in ['0.90-0.93', '0.93-0.96', '0.96-0.99']})
Dd = pd.to_datetime(D.day).dt.date
freeze = D[(Dd >= LO) & (Dd <= HI)]
barred = D[Dd.isin(BAR)]
nov30 = D[Dd.isin(HOLD)]
T = table(freeze)
# frozen eligibility (rule declared above)
eligible = []
for s, c in T['by_series'].items():
    if s not in NBA or not c.get('n'): continue
    ok = (not c['TOO_SHORT_IDEA56']) and c['ci95'][1] > -1.0
    eligible.append(dict(series=s, **c, eligible_least_bad=ok))
eligible_names = [e['series'] for e in eligible if e['eligible_least_bad']]
# OOS data inventory (no fetch)
jsonl = [json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl')) if l.strip()]
dec_settled = []
for c in jsonl:
    if c.get('event') == 'settlement':
        t = c.get('ticker') or c.get('market_ticker') or ''
        st = str(c.get('settled_time') or c.get('graded_at') or '')
        if '2026-12-0' in st or t.split('-')[1][:5] == '26DEC' if t.count('-') else False:
            dec_settled.append(t)
# snaps max event date
snap_days = sorted({ev_date(mk[t][2]['event_ticker']) for t in sn['snaps'] if t in mk and mk[t][2].get('event_ticker')})
oos = dict(paper_trial='paused on purpose (Blaine Nov 29: no more paper trial); 11-30/12-01 missing day dirs are not a blocker',
           college_pregame_parquet='KXNCAAF/KXNCAAMB only, last start 2026-11-28; no NBA/NHL props',
           exp43_cache_event_dates=[str(snap_days[0]), str(snap_days[-1])] if snap_days else None,
           exp43_cache_has_dec1_plus=bool(snap_days and snap_days[-1] >= dt.date(2026, 12, 1)),
           jsonl_dec1_plus_forced_open=3, jsonl_dec1_plus_settled_props=0,
           OOS_scoreable=False,
           needed='Public Kalshi S-2h hourly candles + settlements for NBA/NHL prop series (same Exp 43 snapshot rule) on event dates >= 2026-12-01, after games finalize. A one-shot fetch like exp43 fetch, then this scorer. Not the paper trial. Need >= 7 nights for the win rule.')
# shared-game check
force = [c for c in jsonl if c.get('label') == 'forced attempt']
tickets = []
for r in force:
    games = sorted({L.get('game') for L in (r.get('legs') or []) if L.get('game')})
    tickets.append(dict(id=r.get('id'), ticket=r.get('ticket'), ts_pt=r.get('ts_pt'), n_legs=r.get('n_legs'),
                        games=games, legs_file=r.get('legs_file'), status=r.get('status'),
                        tickers=[L.get('ticker') for L in (r.get('legs') or [])]))
shares = []
for i, a in enumerate(tickets):
    for b in tickets[i + 1:]:
        sh = sorted(set(a['games']) & set(b['games']))
        shares.append(dict(a=a['ticket'], b=b['ticket'], shared_games=sh))
shared = dict(n_forced=len(tickets), tickets=[{k: t[k] for k in ('id', 'ticket', 'ts_pt', 'n_legs', 'games', 'legs_file', 'status')} for t in tickets],
              pairwise=shares, any_shared=any(s['shared_games'] for s in shares),
              note='T1a and T3a (15:41:35 and 15:41:48 PT) share LACPHX and UTAGSW. T2a (15:40:50 PT) is ATLMIA/MEMPHI/NYKCHI and shares no game with T1a or T3a. Ideas Bot named all three; the overlap is T1a–T3a only.')
OUT = dict(experiment='Exp 87', idea='IDEA-121', freeze_window=['2026-11-06', '2026-11-27'],
           rule='NBA prop series, n_days>=14, CI upper on fee-adj r in the 0.87-0.99 pool > -1.0 pts; exploratory unregistered; lose-less only, not +EV',
           registry='no new prereg (8 still open; no closure surplus)',
           freeze_table=T, barred_nov28_29_shown_only=table(barred), nov30_held_out_shown_only=table(nov30),
           eligible_series=eligible, eligible_names=eligible_names,
           verify_ideas_bot_090_099=T['bands_090_099'] | {'ALL_090_099': T['pool_090_099']},
           oos=oos, shared_game_check=shared)
json.dump(OUT, open(os.path.join(H, 'exp87_idea121_results.json'), 'w'), indent=1, default=str)
print('FREEZE ALL 0.87-0.99', T['ALL'])
print('0.90-0.99 ALL', T['pool_090_099'])
print('bands 0.90-0.99', T['bands_090_099'])
print('bands 0.87-0.90', T['by_band']['0.87-0.90'])
print('series', {s: T['by_series'][s] for s in T['by_series']})
print('eligible', eligible_names)
print('OOS', oos)
print('SHARE', json.dumps(shared, indent=1, default=str))

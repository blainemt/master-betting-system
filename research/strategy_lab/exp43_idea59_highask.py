#!/usr/bin/env python3
"""Exp 43 = Ideas Bot IDEA-59 (run 26). Nov 30 2026 ~20:15 PT. PAPER ONLY. READ-ONLY public, unauthenticated Kalshi GETs (paced, 429 backoff);
cache in exp43_cache/. No orders, no RFQs, no auth, no live DB. ESPN start times come from the exp37_cache scoreboards (already on disk).

WHY k_legs CAPS AT 0.90: research/mass_search/build_data.py builds k_legs only from the paper trial's candidates_included
(build_k: `for r in c['candidates_included']`). The paper-trial builder sets ASK_MIN, ASK_MAX = 0.05, 0.90 at
data/paper_trial_2026-11-06_to_2026-12-05/_build_day1.py line 21 and includes a side only if ASK_MIN <= ask <= ASK_MAX (line 264,
inclusion_rule "ask in [0.05,0.90]"). Later builders inherit it (_build_day_v15.py line 177: reason 'ask_outside_assembly_band').

PREREG (written before any outcome below was computed). ONE declared look.
 Universe: settled (finalized) Kalshi markets in series NBA {KXNBAPTS, KXNBAREB, KXNBAAST, KXNBA3PT, KXNBAPRA, KXNBASTL, KXNBABLK},
   NHL {KXNHLPTS, KXNHLAST, KXNHLGOAL, KXNHLSAVE}, with event date (from the event ticker) 2026-11-06..2026-11-30.
 Start S = ESPN scheduled start for the game (event ticker suffix = away+home codes, matched to ESPN with a fixed code map). Unmatched -> dropped (count reported).
 ONE FIXED SNAPSHOT: T = S - 2 h. Hourly candles (period_interval=60); the snapshot candle is the one with the largest end_period_ts <= T,
   and it must end within [T - 60 min, T]. Market open_time must be < T. Quote valid: yes_bid and yes_ask present, 0 < bid <= ask < 1.
 Side asks at T: YES a = yes_ask close; NO a = 1 - yes_bid close. A side is in the set iff 0.90 <= a <= 0.99.
 Outcome: y = settlement value for that side (result yes/no -> 1/0; fair-price settlement -> settlement_value_dollars, or 1 - it for NO).
 r = y - a - fee(a), with fee = 0.07 a (1 - a) (engine/alt_ladder.py fee). No look-ahead: only the T candle and the final settlement are used.
 Bands: B1 [0.90, 0.93), B2 [0.93, 0.96), B3 [0.96, 0.99]. Also by stat series (category) and league.
 Inference: game-cluster bootstrap (game = league + event-ticker segment), B=2000, seed 59. Report the 95% CI and the one-sided 90% LCB (10th pct).
 IDEA-56: date_min, date_max, n_days, n_games per cell; n_days < 14 -> TOO SHORT (no verdict).
 Decision: a band is REPORTED as positive only if its fee-adjusted 90% LCB > 0 and its window is >= 14 days. Even then: report only, no construction change.
Usage: python3 exp43_idea59_highask.py fetch   then   python3 exp43_idea59_highask.py analyze
"""
import os, sys, json, time, glob, datetime as dt, urllib.request, urllib.error
H = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(H, 'exp43_cache'); os.makedirs(C, exist_ok=True)
B = 'https://api.elections.kalshi.com/trade-api/v2'
SERIES = {'nba': ['KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT', 'KXNBAPRA', 'KXNBASTL', 'KXNBABLK'], 'nhl': ['KXNHLPTS', 'KXNHLAST', 'KXNHLGOAL', 'KXNHLSAVE']}
MAP = {'GS': 'GSW', 'NO': 'NOP', 'SA': 'SAS', 'NY': 'NYK', 'UTAH': 'UTA', 'WSH': 'WAS', 'LA': 'LAK', 'NJ': 'NJD', 'SJ': 'SJS', 'TB': 'TBL'}
MON = dict(JAN=1, FEB=2, MAR=3, APR=4, MAY=5, JUN=6, JUL=7, AUG=8, SEP=9, OCT=10, NOV=11, DEC=12)
def get(u):
    for i in range(8):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=40))
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(3 * (i + 1)); continue
            if i >= 3: raise
            time.sleep(2 * (i + 1))
        except Exception:
            if i >= 3: raise
            time.sleep(2 * (i + 1))
    raise RuntimeError('429 persisted: ' + u)
def markets(s):
    f = os.path.join(C, f'mk_{s}.json')
    if os.path.exists(f): return json.load(open(f))
    a = int(dt.datetime(2026, 11, 5, tzinfo=dt.timezone.utc).timestamp()); out = []; cur = ''
    while True:
        d = get(f'{B}/markets?series_ticker={s}&status=settled&limit=1000&min_close_ts={a}' + (f'&cursor={cur}' if cur else ''))
        out += [{k: m.get(k) for k in ('ticker', 'event_ticker', 'open_time', 'close_time', 'result', 'settlement_value_dollars', 'status', 'floor_strike')} for m in d['markets']]
        cur = d.get('cursor'); time.sleep(0.35)
        if not cur or not d['markets']: break
    json.dump(out, open(f, 'w')); return out
def ev_date(ev):
    seg = ev.split('-')[1]; return dt.date(2000 + int(seg[:2]), MON[seg[2:5]], int(seg[5:7])), seg[7:]
def espn_games(lg, d):
    out = []
    for dd in (d - dt.timedelta(days=1), d, d + dt.timedelta(days=1)):
        f = os.path.join(H, 'exp37_cache', f'espn_{lg.upper()}_{dd:%Y%m%d}.json')
        if os.path.exists(f): out += json.load(open(f))
    return out
def start_of(lg, ev):
    d, suf = ev_date(ev); best = None
    for g in espn_games(lg, d):
        aw = {g['away'], MAP.get(g['away'], g['away'])}; hm = {g['home'], MAP.get(g['home'], g['home'])}
        if any(suf == a + h for a in aw for h in hm):
            S = dt.datetime.fromisoformat(g['date'].replace('Z', '+00:00'))
            loc = (S - dt.timedelta(hours=8)).date()  # PT date
            if abs((loc - d).days) <= 1 and (best is None or abs((loc - d).days) < abs((best[1] - d).days)): best = (S, loc)
    return best[0] if best else None
def candles_batch(tickers, a, b):
    key = f'cb_{a}_{b}_{abs(hash(tuple(tickers))) % 10**12}.json'; f = os.path.join(C, key)
    if os.path.exists(f): return json.load(open(f))
    d = get(f'{B}/markets/candlesticks?market_tickers={",".join(tickers)}&start_ts={a}&end_ts={b}&period_interval=60'); time.sleep(0.4)
    out = {m['market_ticker']: [{'ts': c['end_period_ts'], 'bid': (c.get('yes_bid') or {}).get('close_dollars'), 'ask': (c.get('yes_ask') or {}).get('close_dollars')}
                                 for c in m.get('candlesticks', [])] for m in d.get('markets', [])}
    json.dump(out, open(f, 'w')); return out
def fetch():
    plan = {}
    for lg, ss in SERIES.items():
        for s in ss:
            ms = markets(s); print(s, len(ms), file=sys.stderr)
            for m in ms:
                try: d, _ = ev_date(m['event_ticker'])
                except Exception: continue
                if not (dt.date(2026, 11, 6) <= d <= dt.date(2026, 11, 30)) or m.get('status') != 'finalized': continue
                plan.setdefault((lg, m['event_ticker'].split('-')[1]), []).append((s, m))
    unmatched = 0; snaps = {}
    for (lg, seg), lst in sorted(plan.items()):
        S = start_of(lg, lst[0][1]['event_ticker'])
        if S is None: unmatched += 1; continue
        T = int((S - dt.timedelta(hours=2)).timestamp()); a = T - 3 * 3600
        tick = sorted(m['ticker'] for _, m in lst if m.get('open_time') and dt.datetime.fromisoformat(m['open_time'].replace('Z', '+00:00')).timestamp() < T)
        for i in range(0, len(tick), 100):
            cb = candles_batch(tick[i:i + 100], a, T)
            for t, cs in cb.items():
                cs = [c for c in cs if c['ts'] <= T]
                if cs: snaps[t] = dict(T=T, S=int(S.timestamp()), c=max(cs, key=lambda c: c['ts']))
    json.dump(dict(snaps=snaps, unmatched_games=unmatched, n_games_planned=len(plan)), open(os.path.join(C, 'snapshots.json'), 'w'))
    print('snaps', len(snaps), 'unmatched games', unmatched, 'planned', len(plan), file=sys.stderr)
def analyze():
    import numpy as np, pandas as pd
    sn = json.load(open(os.path.join(C, 'snapshots.json'))); rows = []
    mk = {}
    for lg, ss in SERIES.items():
        for s in ss:
            for m in markets(s): mk[m['ticker']] = (lg, s, m)
    for t, v in sn['snaps'].items():
        lg, s, m = mk[t]; c = v['c']
        if not (v['T'] - 3600 <= c['ts'] <= v['T']) or c['bid'] is None or c['ask'] is None: continue
        bid, ask = float(c['bid']), float(c['ask'])
        if not (0 < bid <= ask < 1): continue
        res = m.get('result'); sv = float(m['settlement_value_dollars']) if m.get('settlement_value_dollars') is not None else None
        yv = 1.0 if res == 'yes' else 0.0 if res == 'no' else sv
        if yv is None: continue
        d, _ = ev_date(m['event_ticker'])
        for side, a, y in (('yes', ask, yv), ('no', round(1 - bid, 4), 1 - yv)):
            if 0.90 <= a <= 0.99:
                rows.append(dict(lg=lg, series=s, ticker=t, side=side, a=a, y=y, binary=res in ('yes', 'no'), day=str(d), gm=lg + ':' + m['event_ticker'].split('-')[1],
                                 r=(y - a - 0.07 * a * (1 - a)) * 100, raw=(y - a) * 100))
    D = pd.DataFrame(rows)
    D['band'] = pd.cut(D.a, [0.8999, 0.93 - 1e-9, 0.96 - 1e-9, 0.9901], labels=['0.90-0.93', '0.93-0.96', '0.96-0.99']).astype(str)
    def cell(x):
        if len(x) == 0: return dict(n=0)
        g = x.groupby('gm').r.agg(['sum', 'count']); S, N = g['sum'].values, g['count'].values; rng = np.random.default_rng(59)
        o = np.sort([(lambda i: S[i].sum() / N[i].sum())(rng.integers(0, len(S), len(S))) for _ in range(2000)])
        dd = pd.to_datetime(x.day); nd = int(dd.dt.date.nunique()); lcb = float(o[200])
        return dict(n=len(x), n_games=int(x.gm.nunique()), hits=round(float(x.y.sum()), 2), mean_ask=round(float(x.a.mean()), 4), hit_rate=round(float(x.y.mean()), 4),
                    raw_hit_minus_ask_pts=round(float(x.raw.mean()), 2), fee_adj_pts=round(float(x.r.mean()), 2), ci95=[round(float(o[50]), 2), round(float(o[1949]), 2)],
                    lcb90=round(lcb, 2), date_min=str(dd.min().date()), date_max=str(dd.max().date()), n_days=nd,
                    flag='TOO SHORT (n_days<14)' if nd < 14 else 'ok', reported_positive=bool(lcb > 0 and nd >= 14), nonbinary=int((~x.binary).sum()))
    OUT = dict(n_snapshots=len(sn['snaps']), unmatched_games=sn['unmatched_games'], n_games_planned=sn['n_games_planned'], n_sides=len(D),
               ALL=cell(D), by_band={b: cell(D[D.band == b]) for b in ['0.90-0.93', '0.93-0.96', '0.96-0.99']},
               by_league_band={f'{l}|{b}': cell(D[(D.lg == l) & (D.band == b)]) for l in ('nba', 'nhl') for b in ['0.90-0.93', '0.93-0.96', '0.96-0.99']},
               by_series={s: cell(D[D.series == s]) for s in sorted(D.series.unique())},
               by_side={s: cell(D[D.side == s]) for s in ('yes', 'no')},
               binary_only=cell(D[D.binary]))
    json.dump(OUT, open(os.path.join(H, 'exp43_idea59_results.json'), 'w'), indent=1, default=str)
    D.to_csv(os.path.join(C, 'graded_sides.csv'), index=False)
    print(json.dumps(OUT, indent=1, default=str))
if __name__ == '__main__':
    fetch() if sys.argv[1:] == ['fetch'] else analyze()

#!/usr/bin/env python3
"""Exp 56: forward catch-up grader for Kalshi NBA/NHL player-prop sides (IDEA-96 scoring; also the IDEA-97 prop benchmark). ONE-SHOT script,
no daemon, no scheduling. PAPER / READ-ONLY on repo data. Network: public unauthenticated GETs only (Kalshi settled market lists +
hourly candlesticks; ESPN public scoreboards for start times), paced, 429 backoff (Exp 43 get()). Writes only research/strategy_lab/
exp56_cache/ (not committed) and exp56_forward_graded.csv.

Snapshot rule = Exp 43, unchanged: S = ESPN scheduled start (event-ticker suffix = away+home, Exp 43 code map); T = S - 2h; the hourly candle
with the largest end <= T, which must end in [T-60min, T]; market open before T; valid 0 < bid <= ask < 1. Sides: YES a = yes_ask, NO a = 1 - yes_bid.
y = settlement value of the side (yes/no -> 1/0; scalar settlement -> settlement_value_dollars). r = (y - a - 0.07a(1-a))*100.

Usage:
  python3 exp56_forward_prop_grader.py fetch  --start 2026-12-01 [--end YYYY-MM-DD]   # builds exp56_forward_graded.csv
  python3 exp56_forward_prop_grader.py count                                           # IDEA-56 window + n only, NO outcomes printed
  python3 exp56_forward_prop_grader.py score96                                         # the ONE IDEA-96 look; refuses if n_days < 14
Default --end = yesterday (PT). Only markets with status 'finalized' are graded.
"""
import os, sys, json, time, argparse, hashlib, datetime as dt
import numpy as np, pandas as pd
import exp43_idea59_highask as E
H = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(H, 'exp56_cache'); os.makedirs(C, exist_ok=True); OUTF = os.path.join(H, 'exp56_forward_graded.csv')
ESPN = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl'}
def cached(name, fn):
    f = os.path.join(C, name)
    if os.path.exists(f): return json.load(open(f))
    o = fn(); json.dump(o, open(f, 'w')); return o
def espn(lg, d):
    def fn():
        j = E.get(f'https://site.api.espn.com/apis/site/v2/sports/{ESPN[lg]}/scoreboard?dates={d:%Y%m%d}&limit=200'); out = []
        for e in j.get('events', []):
            cs = e['competitions'][0]['competitors']
            out.append(dict(id=e['id'], date=e['date'], home=[c['team']['abbreviation'] for c in cs if c['homeAway'] == 'home'][0],
                            away=[c['team']['abbreviation'] for c in cs if c['homeAway'] == 'away'][0]))
        time.sleep(0.2); return out
    return cached(f'espn_{lg}_{d:%Y%m%d}.json', fn)
def start_of(lg, ev):
    d, suf = E.ev_date(ev); best = None
    for dd in (d - dt.timedelta(days=1), d, d + dt.timedelta(days=1)):
        for g in espn(lg, dd):
            aw = {g['away'], E.MAP.get(g['away'], g['away'])}; hm = {g['home'], E.MAP.get(g['home'], g['home'])}
            if any(suf == a + h for a in aw for h in hm):
                S = dt.datetime.fromisoformat(g['date'].replace('Z', '+00:00')); loc = (S - dt.timedelta(hours=8)).date()
                if abs((loc - d).days) <= 1 and (best is None or abs((loc - d).days) < abs((best[1] - d).days)): best = (S, loc)
    return best[0] if best else None
def markets(s, start):
    a = int(dt.datetime.combine(start - dt.timedelta(days=1), dt.time(), tzinfo=dt.timezone.utc).timestamp()); out = []; cur = ''
    while True:  # not cached: settlements accrue; one listing per run
        d = E.get(f'{E.B}/markets?series_ticker={s}&status=settled&limit=1000&min_close_ts={a}' + (f'&cursor={cur}' if cur else ''))
        out += [{k: m.get(k) for k in ('ticker', 'event_ticker', 'open_time', 'result', 'settlement_value_dollars', 'status')} for m in d['markets']]
        cur = d.get('cursor'); time.sleep(0.4)
        if not cur or not d['markets']: break
    return out
def candles(tickers, a, b):
    return cached(f'cb_{a}_{b}_{hashlib.sha1(",".join(tickers).encode()).hexdigest()[:16]}.json', lambda: (time.sleep(0.4), {m['market_ticker']: [
        {'ts': c['end_period_ts'], 'bid': (c.get('yes_bid') or {}).get('close_dollars'), 'ask': (c.get('yes_ask') or {}).get('close_dollars')} for c in m.get('candlesticks', [])]
        for m in E.get(f'{E.B}/markets/candlesticks?market_tickers={",".join(tickers)}&start_ts={a}&end_ts={b}&period_interval=60').get('markets', [])})[1])
def fetch(start, end):
    plan = {}
    for lg, ss in E.SERIES.items():
        for s in ss:
            for m in markets(s, start):
                try: d, _ = E.ev_date(m['event_ticker'])
                except Exception: continue
                if start <= d <= end and m.get('status') == 'finalized': plan.setdefault((lg, m['event_ticker'].split('-')[1]), []).append((s, m))
    rows, unmatched = [], 0
    for (lg, seg), lst in sorted(plan.items()):
        S = start_of(lg, lst[0][1]['event_ticker'])
        if S is None: unmatched += 1; continue
        T = int((S - dt.timedelta(hours=2)).timestamp())
        ok = [(s, m) for s, m in lst if m.get('open_time') and dt.datetime.fromisoformat(m['open_time'].replace('Z', '+00:00')).timestamp() < T]
        tick = sorted(m['ticker'] for _, m in ok); got = {}
        for i in range(0, len(tick), 100): got.update(candles(tick[i:i + 100], T - 3 * 3600, T))
        for s, m in ok:
            cs = [c for c in got.get(m['ticker'], []) if c['ts'] <= T]
            if not cs: continue
            c = max(cs, key=lambda c: c['ts'])
            if not (T - 3600 <= c['ts'] <= T) or c['bid'] is None or c['ask'] is None: continue
            bid, ask = float(c['bid']), float(c['ask'])
            if not (0 < bid <= ask < 1): continue
            res = m.get('result'); sv = m.get('settlement_value_dollars'); yv = 1.0 if res == 'yes' else 0.0 if res == 'no' else (float(sv) if sv is not None else None)
            if yv is None: continue
            d, _ = E.ev_date(m['event_ticker']); sg = m['ticker'].split('-')
            for side, a, y in (('yes', ask, yv), ('no', round(1 - bid, 4), 1 - yv)):
                rows.append(dict(lg=lg, series=s, ticker=m['ticker'], player=sg[2] if len(sg) > 3 else '', side=side, a=a, y=y, binary=res in ('yes', 'no'),
                                 day=str(d), gm=lg + ':' + seg, start_utc=S.isoformat(), r=(y - a - 0.07 * a * (1 - a)) * 100))
    D = pd.DataFrame(rows); D.to_csv(OUTF, index=False)
    print(json.dumps(dict(rows=len(D), games_planned=len(plan), unmatched_games=unmatched, start=str(start), end=str(end)), indent=1))
def idea96_sets(D):
    x = D[(D.lg == 'nba') & (D.side == 'yes') & (D.a >= 0.70) & (D.a < 0.80) & (D.day >= '2026-12-01')].copy()
    x['grp'] = np.where(x.series.isin(['KXNBAREB', 'KXNBASTL', 'KXNBABLK']), 'excluded', 'kept'); return x
def window(x):
    nd = int(x.day.nunique()) if len(x) else 0
    return dict(date_min=x.day.min() if len(x) else None, date_max=x.day.max() if len(x) else None, n_days=nd, n_games=int(x.gm.nunique()) if len(x) else 0,
                n_legs=len(x), flag='TOO SHORT (n_days<14)' if nd < 14 else 'ok')
def boot(x, seed, col='r'):
    g = x.groupby('gm')[col].agg(['sum', 'count']); S, N = g['sum'].values, g['count'].values; rng = np.random.default_rng(seed)
    o = np.sort([(lambda i: S[i].sum() / N[i].sum())(rng.integers(0, len(S), len(S))) for _ in range(2000)])
    return dict(mean=round(float(x[col].mean()), 2), ci95=[round(float(o[50]), 2), round(float(o[1949]), 2)], lcb90=round(float(o[200]), 2))
def score96(D):
    x = idea96_sets(D); ex, kp = x[x.grp == 'excluded'], x[x.grp == 'kept']
    if window(ex)['n_days'] < 14: sys.exit('REFUSED: excluded set has n_days < 14; IDEA-96 look not due. Use `count`.')
    x['raw'] = (x.y - x.a) * 100; ex, kp = x[x.grp == 'excluded'], x[x.grp == 'kept']
    ids = sorted(set(ex.gm) | set(kp.gm)); A = ex.groupby('gm').r.agg(['sum', 'count']).reindex(ids).fillna(0).values; Bm = kp.groupby('gm').r.agg(['sum', 'count']).reindex(ids).fillna(0).values
    rng = np.random.default_rng(96); o = []
    for _ in range(2000):
        i = rng.integers(0, len(ids), len(ids)); a, b = A[i].sum(0), Bm[i].sum(0)
        if a[1] and b[1]: o.append(a[0] / a[1] - b[0] / b[1])
    lo, hi = np.percentile(o, [2.5, 97.5]); delta = dict(delta=round(float(ex.r.mean() - kp.r.mean()), 2), ci95=[round(float(lo), 2), round(float(hi), 2)])
    out = dict(window_excluded=window(ex), window_kept=window(kp), beats_price=dict(excluded=boot(ex, 961), kept=boot(kp, 962), delta_excluded_minus_kept=delta,
               verdict='SUPPORTED (exclusion helps)' if hi < 0 else 'SIGN FLIP = LOSS' if lo > 0 else 'NOT CONFIRMED'),
               signal_vs_actual_raw_hit_minus_ask=dict(excluded=boot(ex, 963, 'raw'), kept=boot(kp, 964, 'raw')),
               by_series={s: boot(x[x.series == s], 965) | window(x[x.series == s]) for s in sorted(x.series.unique())})
    json.dump(out, open(os.path.join(H, 'exp56_idea96_look.json'), 'w'), indent=1, default=str); print(json.dumps(out, indent=1, default=str))
if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('mode', choices=['fetch', 'count', 'score96']); p.add_argument('--start', default='2026-12-01'); p.add_argument('--end')
    a = p.parse_args()
    if a.mode == 'fetch':
        end = dt.date.fromisoformat(a.end) if a.end else (dt.datetime.now(dt.timezone(dt.timedelta(hours=-8))).date() - dt.timedelta(days=1))
        fetch(dt.date.fromisoformat(a.start), end)
    else:
        D = pd.read_csv(OUTF, dtype={'day': str})
        if a.mode == 'count':
            x = idea96_sets(D); p90 = D[(D.a >= 0.90) & (D.a <= 0.99) & (D.day >= '2026-12-01')]
            print(json.dumps(dict(idea96_excluded=window(x[x.grp == 'excluded']), idea96_kept=window(x[x.grp == 'kept']), idea97_prop_benchmark_090_099=window(p90)), indent=1, default=str))
        else: score96(D)

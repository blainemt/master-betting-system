"""Sweep 15 / Edge Scout E1 scorer. Prereg: prereg_2026-12-08_sweep15_E1_wide_spread.md (commit 6581d7d3f).
Read-only: forward_tracker log/results + public Kalshi GET for missing results. Paper only."""
import json, math, sys, urllib.request, datetime as dt
import numpy as np, pandas as pd
ROOT = '/workspace/master-betting'
OUT = ROOT + '/research/edge_scout/e1/e1_interim_2026-12-15_results.json'
IS = ('2026-12-03', '2026-12-07'); OOS = ('2026-12-08', '2026-12-21')

def fee(p):
    return math.ceil(round((p + 0.07 * p * (1 - p)) * 10000, 6)) / 10000 - p

rows = []
with open(ROOT + '/research/forward_tracker/log.jsonl') as f:
    for l in f:
        r = json.loads(l)
        if r.get('sport') == 'nba': rows.append(r)
d = pd.DataFrame(rows)
d['logged'] = pd.to_datetime(d.logged_at, utc=True); d['tip_t'] = pd.to_datetime(d.tip, utc=True)
d = d[d.logged < d.tip_t].sort_values('logged').groupby('leg').last().reset_index()
d['tip_date'] = d.tip_t.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
res = {}
for l in open(ROOT + '/research/forward_tracker/results.jsonl'):
    r = json.loads(l)
    if r.get('result') in ('yes', 'no'): res[r['ticker']] = r['result']
now = pd.Timestamp.now(tz='UTC')
miss = sorted(set(d.ticker[(~d.ticker.isin(res)) & (d.tip_t < now - pd.Timedelta(hours=4))]))
fetched = 0
for t in miss:
    try:
        m = json.load(urllib.request.urlopen(f'https://api.elections.kalshi.com/trade-api/v2/markets/{t}', timeout=15))['market']
        if m.get('result') in ('yes', 'no'): res[t] = m['result']; fetched += 1
    except Exception as e:
        print('fetch fail', t, e, file=sys.stderr)
d['result'] = d.ticker.map(res)
n_unsettled = int(d.result.isna().sum())
d = d[d.result.notna()].copy()
d['y'] = (d.result == d.side).astype(int)
d['fee_c'] = d.ask.apply(fee)
d['sp'] = ((d.ask - d.bid) * 100).round().astype(int)
d['game'] = d.event.str.split('-').str[1]
d['sp_b'] = pd.cut(d.sp, [0, 1, 2, 3, 9, 100], labels=['1c', '2c', '3c', '4-9c', '>=10c'])
d['mp_b'] = pd.cut(d.model_p, [0, .70, .80, 1.0], right=False, labels=['<.70', '.70-.80', '>=.80'])

def summ(x, B=5000, seed=20261208):
    if len(x) == 0: return dict(n=0)
    pnl = x.y - x.ask - x.fee_c; cost = x.ask + x.fee_c
    g = pd.DataFrame({'p': pnl, 'c': cost, 'game': x.game}).groupby('game').sum()
    out = dict(n=int(len(x)), games=int(len(g)), games_with_miss=int(x[x.y == 0].game.nunique()),
               hit=round(x.y.mean(), 4), mean_model_p=round(x.model_p.mean(), 4), mean_cal_p=round(x.cal_p.mean(), 4),
               mean_ask=round(x.ask.mean(), 4), hit_minus_model=round(x.y.mean() - x.model_p.mean(), 4),
               hit_minus_ask=round(x.y.mean() - x.ask.mean(), 4), roi=round(pnl.sum() / cost.sum(), 4),
               dates=[x.tip_date.min(), x.tip_date.max()])
    if len(g) >= 5:
        rng = np.random.default_rng(seed); P = g.p.values; C = g.c.values; k = len(g)
        idx = rng.integers(0, k, (B, k)); r = P[idx].sum(1) / C[idx].sum(1)
        out['roi_ci95'] = [round(float(np.percentile(r, 2.5)), 4), round(float(np.percentile(r, 97.5)), 4)]
    else:
        out['roi_ci95'] = 'n/a (<5 games)'
    return out

def verdict(s):
    if s.get('n', 0) == 0 or not isinstance(s.get('roi_ci95'), list): return 'not shown (no/too few data)'
    if s['games'] < 30 or s['games_with_miss'] < 5: return 'not shown (below size bar)'
    lo, hi = s['roi_ci95']
    return '+EV shown' if lo > 0 else ('-EV shown' if hi < 0 else 'not shown (CI spans 0)')

out = dict(prereg='research/market_scout/prereg_2026-12-08_sweep15_E1_wide_spread.md', run_pt=dt.datetime.now().strftime('%Y-%m-%d %H:%M PT'),
           n_unsettled_dropped=n_unsettled, results_fetched_from_api=fetched)
for name, (a, b) in (('in_sample', IS), ('oos', OOS)):
    x = d[(d.tip_date >= a) & (d.tip_date <= b)]
    S = x[(x.sp >= 4) & (x.model_p < 0.80)]
    blk = dict(window=[a, b], all=summ(x), primary_S=summ(S), primary_verdict=verdict(summ(S)),
               S_4to9c=summ(S[S.sp <= 9]), S_ge10c=summ(S[S.sp >= 10]),
               S_yes=summ(S[S.side == 'yes']), S_no=summ(S[S.side == 'no']),
               by_spread={str(k): summ(v) for k, v in x.groupby('sp_b', observed=True)},
               by_spread_modelp={f'{k[0]}|{k[1]}': summ(v) for k, v in x.groupby(['sp_b', 'mp_b'], observed=True)})
    out[name] = blk
json.dump(out, open(OUT, 'w'), indent=1, default=str)
print(json.dumps({k: out[k] for k in ('run_pt', 'n_unsettled_dropped', 'results_fetched_from_api')}))
for name in ('in_sample', 'oos'):
    o = out[name]; print('==', name, o['primary_verdict']); print(' S*', o['primary_S']); print(' all', o['all'])
    for k in ('S_4to9c', 'S_ge10c', 'S_yes', 'S_no'): print(' ', k, o[k])
    for k, v in o['by_spread'].items(): print('  sp', k, v)
    for k, v in o['by_spread_modelp'].items(): print('  spmp', k, v)

#!/usr/bin/env python3
"""Exp 74 = IDEA-108 cash-out counterfactual (DESCRIPTIVE; also the only possible look at IDEA-06). PAPER / READ-ONLY.
Network: public unauthenticated Kalshi GET /markets/{t} (falls back to /historical/markets/{t}) for status/result only; cached in exp74_cache/.
Declared before computing:
 - Cohort: the 14 tickets Exp 67 marked closed_early (exp67_idea104_tickets.json): 8 window (jsonl 'close' rows) + 6 historical (sell fills in
   research/risk/raw_historical/hist_fills.json).
 - Cash-out proceeds: window = close-row revenue (contracts * yes_price - fee, as recorded); historical = sum over sell fills of count * yes_price - fee.
 - Held payout = contracts held * 1{market result == side} (Kalshi $1 per contract). Delta = proceeds - held payout (positive = selling helped).
   Partial sells: none expected (checked: contracts sold == contracts bought); any mismatch is reported.
 - A/E with them included: add the 14 (won = held outcome, p_fill from Exp 67) to Exp 67's 703-ticket A/E sample (excl. barred nights
   2026-11-28/29; barred shown separately). Same A/E method as Exp 67: night-clustered bootstrap B 2000 seed 104 + exact Poisson CI. Bands by 1/p_fill.
 - Signal vs actual: held-outcome wins vs sum p_fill (signal = did the tickets win as priced) is separate from cash-out $ vs hold $ (the decision).
 - IDEA-06 (sell when bid > fair value of remaining legs) needs bid + remaining-leg mid snapshots; none exist, so only 'cash-out as actually done vs
   hold' is scored; this is NOT a test of IDEA-06's bid/fair rule and is not one of its >= 20 snapshot-paired tickets.
"""
import os, json, time, urllib.request, urllib.error, collections
import numpy as np
from scipy.stats import chi2
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..')); C = os.path.join(H, 'exp74_cache'); os.makedirs(C, exist_ok=True)
BASE = 'https://api.elections.kalshi.com/trade-api/v2'
def get(path):
    fp = os.path.join(C, path.strip('/').replace('/', '_') + '.json')
    if os.path.exists(fp): return json.load(open(fp))
    for a in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(BASE + path, headers={'User-Agent': 'strategy-lab-readonly'}), timeout=20) as r:
                d = json.load(r); time.sleep(0.25)
                if (d.get('market') or {}).get('status') in ('finalized', 'settled'): json.dump(d, open(fp, 'w'))
                return d
        except urllib.error.HTTPError as e:
            if e.code == 404: return {}
            time.sleep(2 * (a + 1))
        except Exception: time.sleep(1 + a)
    return {}
def market(t): return (get('/markets/' + t).get('market') or get('/historical/markets/' + t).get('market') or {})
T = json.load(open(os.path.join(H, 'exp67_idea104_tickets.json')))
rows = [json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl')) if l.strip()]
close = {r['ticker']: r for r in rows if r.get('event') == 'close'}
HF = json.load(open(os.path.join(R, 'research/risk/raw_historical/hist_fills.json')))
per = []
for x in [t for t in T if t['status'] == 'closed_early']:
    m = market(x['ticker']); side = x.get('side', 'yes')
    if x['tier'] == 'window':
        c = close[x['ticker']]; ct = float(c['contracts']); proceeds = float(c['revenue']); ct_bought = ct; when = c['closed_time']
    else:
        f = [f for f in HF if f['market_ticker'] == x['ticker']]
        ct_bought = sum(float(v['count_fp']) for v in f if v['action'] == 'buy'); s = [v for v in f if v['action'] == 'sell']
        ct = sum(float(v['count_fp']) for v in s); proceeds = sum(float(v['count_fp']) * float(v['yes_price_dollars']) - float(v['fee_cost']) for v in s)
        when = max(v['created_time'] for v in s)
    won = (m.get('result') == side) if m.get('result') in ('yes', 'no') else None
    held = ct * (1.0 if won else 0.0) if won is not None else None
    per.append(dict(ticker=x['ticker'], tier=x['tier'], night=x['night'], barred=x['night'] in ('2026-11-28', '2026-11-29'), type=x['type'], stake=round(x['stake'], 4),
                    p_fill=x['p_fill'], mult=round(1 / x['p_fill'], 1), contracts_bought=ct_bought, contracts_sold=ct, partial=abs(ct - ct_bought) > 1e-6,
                    sold_at=when, market_status=m.get('status'), result=m.get('result'), held_won=won, cashout_proceeds=round(proceeds, 2),
                    held_payout=held, delta_cashout_minus_held=None if held is None else round(proceeds - held, 2),
                    pnl_cashout=round(proceeds - x['stake'], 2), pnl_held=None if held is None else round(held - x['stake'], 2)))
def summ(p):
    q = [r for r in p if r['held_payout'] is not None]
    return dict(n=len(q), stake=round(sum(r['stake'] for r in q), 2), cashout_proceeds=round(sum(r['cashout_proceeds'] for r in q), 2),
                held_payout=round(sum(r['held_payout'] for r in q), 2), delta=round(sum(r['delta_cashout_minus_held'] for r in q), 2),
                held_wins=sum(bool(r['held_won']) for r in q), expected_wins_p_fill=round(sum(r['p_fill'] for r in q), 3),
                sold_then_won=sum(bool(r['held_won']) for r in q), nights=sorted({r['night'] for r in q}))
def ae(x, seed=104):
    if not x: return dict(n=0)
    A = sum(int(bool(t['won'])) for t in x); E = sum(t['p_fill'] for t in x); g = collections.defaultdict(list)
    for t in x: g[t['night']].append(t)
    G = list(g.values()); rng = np.random.default_rng(seed); v = []
    for _ in range(2000):
        s = [t for i in rng.integers(0, len(G), len(G)) for t in G[i]]; e = sum(t['p_fill'] for t in s); v.append(sum(int(bool(t['won'])) for t in s) / e if e else np.nan)
    lo = chi2.ppf(.025, 2 * A) / 2 if A else 0.0; hi = chi2.ppf(.975, 2 * A + 2) / 2; nts = sorted(g)
    return dict(n=len(x), nights=len(nts), date_min=nts[0], date_max=nts[-1], TOO_SHORT_IDEA56=len(nts) < 14, wins=A, expected=round(E, 2), AE=round(A / E, 3),
                night_ci=[round(float(q), 2) for q in np.nanpercentile(v, [2.5, 97.5])], poisson_ci=[round(lo / E, 2), round(hi / E, 2)])
band = lambda p: '<5x' if 1 / p < 5 else ('5-50x' if 1 / p < 50 else ('50-300x' if 1 / p < 300 else '300x+'))
base = [t for t in T if t['status'] == 'settled' and t.get('p_fill') and t.get('won') is not None and t.get('band')]
add = [dict(night=r['night'], p_fill=r['p_fill'], won=r['held_won'], band=band(r['p_fill']), barred=r['barred']) for r in per if r['held_won'] is not None]
X = [t for t in base if not t['barred']] + [a for a in add if not a['barred']]
OUT = dict(per_ticket=per, summary_all=summ(per), summary_excl_barred=summ([r for r in per if not r['barred']]), summary_barred_shown_only=summ([r for r in per if r['barred']]),
           AE_exp67_base_excl_barred=ae([t for t in base if not t['barred']]), AE_with_cashouts_excl_barred=ae(X),
           AE_with_cashouts_bands={b: ae([t for t in X if t['band'] == b]) for b in ('<5x', '5-50x', '50-300x', '300x+')},
           AE_cashouts_only_excl_barred=ae([a for a in add if not a['barred']]))
json.dump(OUT, open(os.path.join(H, 'exp74_idea108_results.json'), 'w'), indent=1, default=str)
for r in per: print(r['tier'], r['night'], r['ticker'][:48], r['mult'], 'won' if r['held_won'] else r['result'], r['cashout_proceeds'], r['held_payout'], r['delta_cashout_minus_held'], 'PARTIAL' if r['partial'] else '')
print(json.dumps({k: v for k, v in OUT.items() if k != 'per_ticket'}, indent=1, default=str))

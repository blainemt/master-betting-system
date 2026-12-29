#!/usr/bin/env python3
"""Exp 101 (IDEA-134 DNP/void legs). PAPER / READ-ONLY. Public unauthenticated GETs of settled markets only.
(1) scalar-settlement rate on OUR placed legs (scripts/real_kalshi_leg_loader.iter_real_ticket_legs + result caches + public GET for legs the loaders leave ungraded)
    vs the pool rate from exp43 (NBA/NHL props, Nov 6-27, side table).  (2) product-of-values rule on every settled combo with a scalar leg."""
import os, sys, json, time, urllib.request, collections, numpy as np
R = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')); sys.path.insert(0, os.path.join(R, 'scripts')); sys.path.insert(0, os.path.dirname(__file__))
import real_kalshi_leg_loader as L, lpe2_load; from lpe_common import holdout_line
H = os.path.dirname(os.path.abspath(__file__)); CACHE = '/tmp/exp101_market_cache.json'
mc = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
def get(t):
    if t in mc: return mc[t]
    try: m = json.load(urllib.request.urlopen(f'https://api.elections.kalshi.com/trade-api/v2/markets/{t}', timeout=20))['market']
    except Exception as e: m = {'err': str(e)[:80]}
    mc[t] = {k: m.get(k) for k in ('result', 'status', 'settlement_value_dollars', 'err')}; time.sleep(0.08); return mc[t]
recs, excl = L.iter_real_ticket_legs()
placed = [r for r in recs if r['ask'] is not None or r['price_used'] is not None]
tick = sorted({r['ticker'] for r in recs}); res = L.load_result_caches()
unk = [t for t in tick if res.get(t, {}).get('result') not in ('yes', 'no', 'scalar')]
print('legs', len(recs), 'tickers', len(tick), 'unknown-result tickers', len(unk), flush=True)
for i, t in enumerate(unk): get(t)
json.dump(mc, open(CACHE, 'w'))
def final(t):
    r = res.get(t, {}).get('result')
    if r in ('yes', 'no', 'scalar'): return r
    g = mc.get(t, {}); return g.get('result') if g.get('status') in ('finalized', 'settled') and g.get('result') in ('yes', 'no', 'scalar') else None
out = {}
def tally(rows, name):
    tk = {}
    for r in rows: tk.setdefault(r['ticker'], r)
    fin = {t: final(t) for t in tk}; settled = [t for t, v in fin.items() if v]
    sc = [t for t in settled if fin[t] == 'scalar']
    legfin = [final(r['ticker']) for r in rows]; lset = [x for x in legfin if x]; lsc = sum(1 for x in lset if x == 'scalar')
    cl = {}
    for r in rows:
        if final(r['ticker']): cl.setdefault(r['game'] or r['ticker'], []).append(1 if final(r['ticker']) == 'scalar' else 0)
    gm = list(cl); rng = np.random.default_rng(134); S = np.array([sum(cl[g]) for g in gm]); N = np.array([len(cl[g]) for g in gm])
    idx = rng.integers(0, len(gm), (2000, len(gm))); b = S[idx].sum(1) / N[idx].sum(1)
    out[name] = dict(tickers=len(tk), settled_tickers=len(settled), scalar_tickers=len(sc), ticket_legs_settled=len(lset), ticket_legs_scalar=lsc,
                     rate_ticket_legs=round(lsc / max(1, len(lset)), 4), rate_ci95_game_cluster=[round(float(np.percentile(b, 2.5)), 4), round(float(np.percentile(b, 97.5)), 4)], n_games=len(gm),
                     scalar_examples=sc[:12], **{k: v for k, v in holdout_line([r['day'] for r in rows if r['day']], gm, '').items() if k not in ('label', 'n_games')})
tally(recs, 'OUR_ALL_legs')
tally([r for r in recs if r['sport'] in ('nba', 'nhl')], 'OUR_nba_nhl')
tally([r for r in recs if r['sport'] in ('nba', 'nhl') and (r['ask'] or r['price_used'] or 0) >= 0.90], 'OUR_nba_nhl_ask_ge_.90')
tally([r for r in recs if r['sport'] in ('nba', 'nhl') and r['day'] and '2026-11-06' <= r['day'] <= '2026-11-27'], 'OUR_nba_nhl_nov06_27')
tally([r for r in recs if r['sport'] in ('nba', 'nhl') and (r['placed_date'] or '') >= '2026-11-28'], 'OUR_nba_nhl_placed_nov28plus_barred')
# pool
D = lpe2_load.load(); P = D[(D.day >= '2026-11-06') & (D.day <= '2026-11-27')]
def prate(x):
    t = x.drop_duplicates('ticker'); x = x.assign(sc=(~x.binary).astype(int)); g = x.groupby('gm').agg(S=('sc', 'sum'), N=('sc', 'size'))
    S = g.S.values; N = g.N.values; rng = np.random.default_rng(1340); idx = rng.integers(0, len(g), (2000, len(g))); b = S[idx].sum(1) / N[idx].sum(1)
    return dict(sides=len(x), scalar_sides=int((~x.binary).sum()), rate=round(float((~x.binary).mean()), 4), ci95_game_cluster=[round(float(np.percentile(b, 2.5)), 4), round(float(np.percentile(b, 97.5)), 4)],
                markets=len(t), scalar_markets=int((~t.binary).sum()), market_rate=round(float((~t.binary).mean()), 4))
out['POOL_exp43_all_sides_nov06_27'] = prate(P)
out['POOL_exp43_sides_ask_ge_.90_nov06_27'] = prate(P[P.a >= 0.90])
out['POOL_exp43_sides_ask_ge_.90_by_league'] = {lg: prate(P[(P.a >= 0.90) & (P.lg == lg)]) for lg in ('nba', 'nhl')}
out['POOL_exp43_sides_ask_ge_.90_by_series'] = {s: prate(P[(P.a >= 0.90) & (P.series == s)]) for s in sorted(P.series.unique())}
# (2) product-of-values rule on every settled combo with a scalar leg
fills = json.load(open(os.path.join(R, 'research/risk/raw/settlements.json')))
sc_comb = [x for x in fills if x.get('market_result') == 'scalar']
rows = [json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl'))]
a2 = json.load(open('/tmp/a2_legs.json')); prod = 1.0; legvals = []
for t, side, rs, sv, *_ in a2:
    v = float(sv) if rs == 'scalar' else (1.0 if rs == 'yes' else 0.0); legvals.append((t, rs, v)); prod *= v
s = sc_comb[0]; contracts = float(s['yes_count_fp'])
out['PRODUCT_RULE_checks'] = dict(n_settled_combos_with_scalar_market_result_in_API_settlements=len(sc_comb), n_api_settlements_total=len(fills),
    A2_ticker=s['ticker'], A2_legs=len(a2), A2_scalar_legs=sum(1 for x in legvals if x[1] == 'scalar'), A2_leg_values=[(t.split('-')[0] + '-' + t.split('-')[-1], rs, v) for t, rs, v in legvals if rs == 'scalar'], product_of_leg_values=round(prod, 6),
    contracts=contracts, predicted_revenue_cents=int(np.floor(round(contracts * prod * 100, 6))), predicted_revenue_cents_unrounded=round(contracts * prod * 100, 3), API_revenue_cents=s['revenue'], API_value_field=s['value'],
    rule_matches=bool(int(np.floor(round(contracts * prod * 100, 6))) == s['revenue']), IDEA56=holdout_line(['2026-10-29'], ['A2'], 'single combo'))
# other combos where a leg was reported scalar/cancelled (lost on another leg): rule requires payout 0 whenever any other leg is a miss; consistent but UNINFORMATIVE about the void value
nov = [r for r in rows if r.get('event') == 'settlement' and 'scalar' in (r.get('leg_hits', '') + r.get('note', ''))]
out['PRODUCT_RULE_other_combos_with_scalar_leg_but_lost_on_a_miss'] = [dict(ref_id=r['ref_id'], payout=r['payout'], leg_hits=r.get('leg_hits')) for r in nov if r['result'] != 'scalar']
out['JSONL_scalar_rows'] = [r['ref_id'] for r in rows if r.get('result') == 'scalar']
json.dump(out, open(os.path.join(H, 'exp101_idea134_void_legs_results.json'), 'w'), indent=1)
print(json.dumps(out, indent=1)[:6000])

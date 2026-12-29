#!/usr/bin/env python3
"""Exp 41 = Ideas Bot IDEA-58 (run 25). Nov 30 2026, ~18:20 PT. PAPER ONLY, read-only, no network.
Never writes data/real_kalshi_combos.jsonl or data/real_bets/* (read only). Output: exp41_idea58_results.json.

PART A (offline EV recompute). For every row of data/real_kalshi_combos.jsonl and every data/real_bets/*.json receipt that has legs
(inline `legs`, else `legs_file` / `receipt`): per leg, fill-time ask = first present of entry_ask, live_ask, ask, yes_ask, ask_drafted
(ONLY these; values in (1, 100] are cents and divided by 100); raw model p = model_p (no other model field used;
for in-game legs this is the pregame model_p, so ev_model is not comparable there). leg_prob = engine/alt_ladder.py cal_prob rule with data/engine/alt_ladder_v1.json leg_prob params
(nba|prop w=.13, nhl|prop w=.35, others w=0 -> ask; model >= .95 or missing -> ask), re-implemented here, read-only.
mult = filled_allin_mult, else payout_if_win/stake_allin, else max_payout/stake, else multiplier.
ev_ask = prod(asks) x mult; ev_model = prod(model_p) x mult; ev_legprob = prod(leg_prob) x mult (only when every leg has the field).

PART B PREREG (written before any Part B number was computed). ONE declared look, now.
 Data: research/mass_search/data/k_legs.parquet NBA rows (days 2026-11-06..11-28) + research/strategy_lab/exp39_cache/leg_grades_2026-11-29.json.gz
   NBA rows (grade win/loss; void dropped). All of it is season 2026-27 = the holdout; there is no pre-2026-27 Kalshi ask history, so there is
   no TRAIN and nothing is fitted. Filters: 0.03 < ask < 0.97, model_p present, y in {0,1}.
 d = (model_p - ask) in pts. Buckets: D1 d <= -2; D2 -2 < d < +2; D3 +2 <= d < +5; D4 +5 <= d < +10; D5 d >= +10.
 Statistic: hit - ask (pts) per bucket, game-cluster bootstrap (game = ticker event segment), B=2000, seed 58, 95% percentile CI.
 PRIMARY (fade): pooled D3+D4+D5 (model above ask by >= 2 pts), model_p < 0.95. FADE SUPPORTED iff n_games >= 40 AND CI upper < 0.
   MODEL SUPPORTED iff n_games >= 40 AND CI lower > 0. Else NOT CONFIRMED. If n_games < 40: descriptive only, no verdict.
 SECONDARY (descriptive, same rule, no verdict weight): (s1) primary restricted to ask >= 0.85; (s2) primary restricted to KXNBAREB;
   (s3) model_p >= 0.95 with ask >= 0.03 (the engine sends these to ask).
 This is a statement about the model signal (does model-above-ask predict hit above ask). A tradeable fade would buy the other side at its
 ask, which is not costed here (no opposite-side asks joined).
 Known overlap: alt_ladder_v1 leg_prob was fit on paper-trial data overlapping these days; that fit is not used here.
"""
import os, json, glob, gzip, math, collections
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
LP = json.load(open(os.path.join(R, 'data/engine/alt_ladder_v1.json')))['leg_prob']
ASKF = ('entry_ask', 'live_ask', 'ask', 'yes_ask', 'ask_drafted')
GAMEP = ('KXNBAGAME', 'KXNBASPREAD', 'KXNBATOTAL', 'KXNHLGAME', 'KXNHLSPREAD', 'KXNHLTOTAL', 'KXNFLGAME', 'KXNFLSPREAD', 'KXNFLTOTAL')
def sport_fam(t):
    s = 'nba' if t.startswith('KXNBA') else 'nhl' if t.startswith('KXNHL') else 'nfl' if t.startswith('KXNFL') else 'other'
    return s, ('game' if t.startswith(GAMEP) else 'prop')
def legprob(m, a, t):
    s, f = sport_fam(t); k = f'{s}|{f}'
    if a is None: return None
    if k not in LP: return None
    w = LP[k]['w']; cap = LP[k].get('model_cap', .95)
    if m is None or m >= cap or w <= 0: return a
    return w * m + (1 - w) * a
def legs_of(row):
    lg = row.get('legs')
    if isinstance(lg, list) and lg and isinstance(lg[0], dict): return lg, 'inline'
    for k in ('legs_file', 'receipt'):
        f = row.get(k)
        if f:
            p = f if os.path.isabs(f) else os.path.join(R, f)
            if os.path.exists(p):
                d = json.load(open(p)); d = d.get('legs') if isinstance(d, dict) else d
                if isinstance(d, list) and d and isinstance(d[0], dict): return d, k
    return None, None
def mult_of(r):
    if r.get('filled_allin_mult'): return float(r['filled_allin_mult']), 'filled_allin_mult'
    if r.get('payout_if_win') and r.get('stake_allin'): return r['payout_if_win'] / r['stake_allin'], 'payout_if_win/stake_allin'
    if r.get('max_payout') and r.get('stake'): return r['max_payout'] / r['stake'], 'max_payout/stake'
    if r.get('multiplier'): return float(r['multiplier']), 'multiplier'
    return None, None
def ev_row(r, legs, src):
    asks, mods, lps, tick = [], [], [], []; cents = [0]
    for l in legs:
        t = l.get('ticker') or l.get('market_ticker') or ''; a = next((float(l[k]) for k in ASKF if isinstance(l.get(k), (int, float))), None)
        if a is not None and 1 < a <= 100: a = a / 100.0; cents[0] += 1  # old legs files store yes_ask in cents (e.g. 91.0)
        m = float(l['model_p']) if isinstance(l.get('model_p'), (int, float)) else None
        asks.append(a); mods.append(m); lps.append(legprob(m, a, t)); tick.append(t)
    mult, msrc = mult_of(r); full = lambda v: all(x is not None for x in v)
    pa = float(np.prod(asks)) if full(asks) else None; pm = float(np.prod(mods)) if full(mods) else None; pl = float(np.prod(lps)) if full(lps) else None
    return dict(src=src, tag=r.get('tag') or r.get('ticket') or r.get('label'), ts=r.get('ts_pt') or r.get('placed_at'), n_legs=len(legs),
                n_ask=sum(a is not None for a in asks), n_ask_cents_rescaled=cents[0], n_model=sum(m is not None for m in mods), mult=mult, mult_src=msrc,
                ask_joint=pa, ask_joint_stored=r.get('ask_joint'), model_joint=pm, model_joint_stored=r.get('model_joint'), legprob_joint=pl,
                ev_ask=None if pa is None or mult is None else round(pa * mult, 4), ev_model=None if pm is None or mult is None else round(pm * mult, 4),
                ev_legprob=None if pl is None or mult is None else round(pl * mult, 4), model_EV_filled_stored=r.get('model_EV_filled'),
                won=r.get('won'), result=r.get('result'),
                legs=[dict(t=t, a=a, m=m, lp=lp) for t, a, m, lp in zip(tick, asks, mods, lps)])
OUT = dict(A_rows=[])
for i, l in enumerate(open(os.path.join(R, 'data/real_kalshi_combos.jsonl'))):
    r = json.loads(l); legs, how = legs_of(r)
    if legs: OUT['A_rows'].append(ev_row(r, legs, f'combos#{i}({how})'))
for f in sorted(glob.glob(os.path.join(R, 'data/real_bets/*.json'))):
    try: d = json.load(open(f))
    except Exception: continue
    if isinstance(d, dict) and isinstance(d.get('legs'), list) and d['legs'] and isinstance(d['legs'][0], dict):
        OUT['A_rows'].append(ev_row(d, d['legs'], 'receipt:' + os.path.relpath(f, R)))
A = OUT['A_rows']
OUT['A_summary'] = dict(rows_with_legs=len(A), rows_all_asks=sum(x['ask_joint'] is not None for x in A), rows_all_model=sum(x['model_joint'] is not None for x in A),
                        rows_ev_ask=sum(x['ev_ask'] is not None for x in A), rows_ev_model=sum(x['ev_model'] is not None for x in A),
                        rows_ev_model_gt1=sum((x['ev_model'] or 0) > 1 for x in A), rows_ev_ask_gt1=sum((x['ev_ask'] or 0) > 1 for x in A),
                        rows_ev_legprob_gt1=sum((x['ev_legprob'] or 0) > 1 for x in A))
# A14 / BIG44 check (receipts)
chk = {}
for x in A:
    if x['src'].startswith('receipt:') and x['tag'] in ('A14', 'BIG44'):
        lg = x['legs']; dd = [(l['m'] - l['a']) * 100 for l in lg]
        chk[x['tag']] = dict(n_legs=x['n_legs'], mult=x['mult'], ask_joint=x['ask_joint'], ask_joint_stored=x['ask_joint_stored'], model_joint=x['model_joint'],
                             model_joint_stored=x['model_joint_stored'], ev_ask=x['ev_ask'], ev_model=x['ev_model'], ev_legprob=x['ev_legprob'],
                             model_EV_filled_stored=x['model_EV_filled_stored'], model_above=sum(d > 1e-9 for d in dd), model_equal=sum(abs(d) <= 1e-9 for d in dd),
                             model_below=sum(d < -1e-9 for d in dd), mean_model_minus_ask_pts=round(float(np.mean(dd)), 3),
                             n_KXNBAREB=sum(l['t'].startswith('KXNBAREB') for l in lg),
                             equal_legs=[l['t'] for l, d in zip(lg, dd) if abs(d) <= 1e-9], below_legs=[(l['t'], l['a'], l['m']) for l, d in zip(lg, dd) if d < -1e-9],
                             min_ask=min(l['a'] for l in lg), max_ask=max(l['a'] for l in lg), max_model=max(l['m'] for l in lg))
OUT['A_check_A14_BIG44'] = chk
# PART B
k = pd.read_parquet(os.path.join(R, 'research/mass_search/data/k_legs.parquet'))
k = k[k.league == 'nba'][['day', 'ticker', 'side', 'ask', 'model_p', 'y']].copy()
g = json.load(gzip.open(os.path.join(H, 'exp39_cache/leg_grades_2026-11-29.json.gz')))
g = pd.DataFrame([dict(day='2026-11-29', ticker=x['ticker'], side=x['side'], ask=x['ask'], model_p=x['model_p'], y={'win': 1, 'loss': 0}.get(x['grade']))
                  for x in g if x.get('league') == 'nba'])
D = pd.concat([k, g], ignore_index=True)
D = D[D.ask.between(0.0300001, 0.9699999) & D.model_p.notna() & D.y.isin([0, 1])].copy()
D['y'] = D.y.astype(float); D['d'] = (D.model_p - D.ask) * 100; D['gm'] = D.ticker.str.split('-').str[1]; D['r'] = (D.y - D.ask) * 100
D['bk'] = pd.cut(D.d, [-1e9, -2, 2 - 1e-12, 5 - 1e-12, 10 - 1e-12, 1e9], labels=['D1', 'D2', 'D3', 'D4', 'D5'], right=True).astype(str)
def cb(x):
    df = x.groupby('gm').r.agg(['sum', 'count']); S, N = df['sum'].values, df['count'].values; rng = np.random.default_rng(58)
    o = np.sort([(lambda i: S[i].sum() / N[i].sum())(rng.integers(0, len(S), len(S))) for _ in range(2000)])
    return [round(float(o[50]), 2), round(float(o[1949]), 2)]
def win(x):
    dd = pd.to_datetime(x.day); nd = int(dd.dt.date.nunique())
    return dict(date_min=str(dd.min().date()), date_max=str(dd.max().date()), n_days=nd, n_games=int(x.gm.nunique()), flag='TOO SHORT (n_days<14)' if nd < 14 else 'ok')
def cell(x):
    if not len(x): return dict(n=0)
    return dict(n=len(x), hits=int(x.y.sum()), mean_ask=round(float(x.ask.mean()), 4), mean_model=round(float(x.model_p.mean()), 4),
                hit_minus_ask_pts=round(float(x.r.mean()), 2), ci=cb(x), **win(x))
OUT['B_data'] = dict(n=len(D), from_k_legs=int((D.day != '2026-11-29').sum()), from_1129=int((D.day == '2026-11-29').sum()), ask_max=float(D.ask.max()), **win(D))
OUT['B_buckets_all'] = {b: cell(D[D.bk == b]) for b in ['D1', 'D2', 'D3', 'D4', 'D5']}
P = D[(D.d >= 2 - 1e-12) & (D.model_p < 0.95)]
OUT['B_primary'] = cell(P)
pr = OUT['B_primary']
OUT['B_verdict'] = ('NO VERDICT (n_games<40)' if pr['n_games'] < 40 else 'FADE SUPPORTED' if pr['ci'][1] < 0 else 'MODEL SUPPORTED' if pr['ci'][0] > 0 else 'NOT CONFIRMED')
OUT['B_secondary'] = dict(s1_ask_ge_085=cell(P[P.ask >= .85]), s2_KXNBAREB=cell(P[P.ticker.str.startswith('KXNBAREB')]), s3_model_ge_095=cell(D[D.model_p >= .95]),
                          primary_by_bucket={b: cell(P[P.bk == b]) for b in ['D3', 'D4', 'D5']})
json.dump(OUT, open(os.path.join(H, 'exp41_idea58_results.json'), 'w'), indent=1, default=str)
print(json.dumps({k: v for k, v in OUT.items() if k != 'A_rows'}, indent=1, default=str))
for x in A: print(x['src'][:70], x['tag'], x['n_legs'], x['n_ask'], x['n_model'], x['mult'] and round(x['mult'], 2), x['ev_ask'], x['ev_model'], x['ev_legprob'], x['model_EV_filled_stored'], x['won'])

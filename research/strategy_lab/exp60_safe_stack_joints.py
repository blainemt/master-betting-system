#!/usr/bin/env python3
"""Exp 60: the 8 scored small 'safe' stacks (Blindspots 2026-12-01: research/risk/typed_tickets.json, type == small_safe_stacks with a
stored model_joint; all 8 lost). Joint recomputed per ticket under (a) independence (product of stored leg model probs), (b) Exp 47
one-factor Gaussian copula within each game (rho = 0.0325 frozen, Gauss-Hermite 60; games independent; the same factor sign for every leg,
as in Exp 47 Task A), (c) honest/conservative: the ticket's stored honest/conservative joint where one exists (HAK3LIMOW conservative,
C4/C5 honest), else the product of per-leg cons_p/honest/cal if present, else falls back to (a) (flagged). Plus fill-implied 1/allin_mult.
READ-ONLY; uses only probabilities stored on the tickets/legs files. Leg prob priority: model_p > p > model > model_live.
Game key = ticker segment 2. Expected wins = sum of joints; P(0 wins) assumes tickets independent (they are not: T6/T7 and C4/C5 share games).
"""
import os, json, math, numpy as np
from scipy.stats import norm
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
GX, GW = np.polynomial.hermite_e.hermegauss(60); GW = GW / GW.sum(); RHO = 0.0325
T = [t for t in json.load(open(os.path.join(R, 'research/risk/typed_tickets.json'))) if t.get('type') == 'small_safe_stacks' and t.get('model_joint') is not None]
C = [json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl')) if l.strip()]
LF = {'A14': 'data/real_bets/kalshi_nov30_safe90stack_14leg_2AGXALVUO.json'}
def legs_of(t):
    f = LF.get(t['ticket_name']) or next((c['legs_file'] for c in C if c.get('market_ticker') == t['ticker'] and c.get('legs_file')), None)
    d = json.load(open(os.path.join(R, f))); L = d.get('legs') if isinstance(d, dict) else d; return f, L
def p_of(l):
    for k in ('model_p', 'p', 'model', 'model_live'):
        if isinstance(l.get(k), (int, float)): return float(l[k]), k
    return None, None
def hon_of(l):
    for k in ('cons_p', 'honest', 'cal'):
        if isinstance(l.get(k), (int, float)): return float(l[k])
    return None
def cop(groups):
    out = 1.0
    for qs in groups.values():
        z = norm.ppf(np.clip(qs, 1e-9, 1 - 1e-9))[:, None]; out *= float((np.prod(norm.cdf((z - math.sqrt(RHO) * GX[None, :]) / math.sqrt(1 - RHO)), 0) * GW).sum())
    return out
rows = []
for t in T:
    f, L = legs_of(t); ps, hs, g, src = [], [], {}, set()
    for l in L:
        p, k = p_of(l); src.add(k); ps.append(p); hs.append(hon_of(l)); g.setdefault(l['ticker'].split('-')[1], []).append(p)
    c = next((c for c in C if c.get('market_ticker') == t['ticker']), {}); stored_h = c.get('conservative_joint') or c.get('joint_honest')
    if stored_h: hj, hsrc = float(stored_h), 'stored ticket honest/conservative joint'
    elif all(h is not None for h in hs): hj, hsrc = float(np.prod(hs)), 'product of leg honest/cons p'
    else: hj, hsrc = float(np.prod(ps)), 'FALLBACK = independence (no honest p stored)'
    rows.append(dict(ticket=t['ticket_name'], first=t['first'], legs_file=f, n_legs=len(L), n_games=len(g), legs_per_game=sorted([len(v) for v in g.values()], reverse=True),
                     prob_field=sorted(s for s in src if s), stored_model_joint=round(t['model_joint'], 5), a_independence=round(float(np.prod(ps)), 5), b_copula=round(cop(g), 5),
                     c_honest=round(hj, 5), c_source=hsrc, fill_implied=round(1 / t['allin_mult'], 5), stake=t['stake'], won=t['won']))
S = lambda k: sum(r[k] for r in rows)
P0 = lambda k: float(np.prod([1 - r[k] for r in rows]))
OUT = dict(n=len(rows), wins=sum(bool(r['won']) for r in rows), window=dict(date_min=min(r['first'][:10] for r in rows), date_max=max(r['first'][:10] for r in rows)),
           expected_wins={k: round(S(k), 4) for k in ('stored_model_joint', 'a_independence', 'b_copula', 'c_honest', 'fill_implied')},
           p_zero_wins_if_independent_tickets={k: round(P0(k), 4) for k in ('stored_model_joint', 'a_independence', 'b_copula', 'c_honest', 'fill_implied')}, tickets=rows)
json.dump(OUT, open(os.path.join(H, 'exp60_safe_stack_joints.json'), 'w'), indent=1, default=str)
for r in rows: print({k: r[k] for k in ('ticket', 'n_legs', 'legs_per_game', 'prob_field', 'stored_model_joint', 'a_independence', 'b_copula', 'c_honest', 'c_source', 'fill_implied')})
print(OUT['expected_wins'], OUT['p_zero_wins_if_independent_tickets'], OUT['wins'], OUT['window'])

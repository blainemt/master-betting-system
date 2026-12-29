#!/usr/bin/env python3
"""Exp 36 = scout-2026-11-30-80 (Gu, Kagan, Sun, Wu & Xu 2026, arXiv:2607.06166): proper-scoring-rule stake allocation
vs Kelly / max-margin / flat on our model probabilities vs Kalshi asks. PAPER / RESEARCH ONLY. No network, no orders.

PREREG (written before first run, Cycle 22, 2026-11-30 ~10:13 PST):
- Data: research/mass_search/data/k_legs.parquet (paper-trial legs, frozen pregame model_p per side, side ask, Kalshi settlement y).
  Both sides of each ticker present, model_p(yes)+model_p(no)=1. Days 2026-11-06..2026-11-28 (19 graded days).
- Fee: Kalshi taker fee approximated as 0.07*q*(1-q) per contract (no cent rounding -> optimistic for us).
- Candidate bet: side with p - q - fee > 0, 0.05<=q<=0.95 (at most one side per ticker can qualify since asks sum >= 1.01).
- Daily budget $1, fully allocated across that day's candidates by weights w (dollars):
    flat w=1 | brier w=(p-q) | log w=log p - log q | kelly_alike w=(p-q)/(1-q) | inverse_margin w=1/(p-q)
    maxmargin_grouped: one bet per game (largest p-q), equal $ per game.
  kelly_true: stake f=(p-q)/(1-q) of $1 per bet, scaled down pro rata if sum f > 1 (may leave cash idle).
  Profit per $ staked on a bet = (y - q - fee)/q.
- Split (chronological): TRAIN days <= 2026-11-20 (11 days), HOLDOUT days >= 2026-11-21 (8 days). No parameters are fit.
- Primary: HOLDOUT ROI (P&L / $ staked) of brier; PASS if its 95% day-cluster bootstrap CI lower bound > 0 AND
  brier - kelly_alike HOLDOUT ROI diff CI excludes 0 on the positive side. Game-cluster CI reported as secondary.
- Precondition check (paper's theorem needs p to beat q): Brier/log-loss of model_p vs ask (both sides, renormalized ask) per split.
- Sensitivity: quote_age_min <= 30 only; per-league.
"""
import json, os, numpy as np, pandas as pd
SL = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(SL, '../..'))
K = pd.read_parquet(os.path.join(R, 'research/mass_search/data/k_legs.parquet'))
K = K[K.model_p.notna() & K.ask.notna()].copy()
K['fee'] = 0.07 * K.ask * (1 - K.ask)
TR_END = '2026-11-20'
K['split'] = np.where(K.day <= TR_END, 'train', 'holdout')
B = 2000

def precond(D):
    # per ticker YES side: model p vs renormalized ask (devig) and raw ask
    Y = D[D.side == 'yes'].set_index('ticker'); N = D[D.side == 'no'].set_index('ticker')
    j = Y.join(N[['ask']], rsuffix='_no', how='inner')
    q = j.ask / (j.ask + j.ask_no); p = j.model_p.clip(1e-4, 1 - 1e-4); y = j.y.astype(float)
    bm = ((p - y) ** 2 - (q - y) ** 2); lm = -(y * np.log(p) + (1 - y) * np.log(1 - p)) + (y * np.log(q) + (1 - y) * np.log(1 - q))
    def ci(v, cl):
        g = pd.DataFrame(dict(v=v.values, c=cl.values)).groupby('c')['v'].agg(['sum', 'count']); S, n = g['sum'].values, g['count'].values
        r = np.random.default_rng(80); o = np.sort([S[i].sum() / n[i].sum() for i in (r.integers(0, len(S), len(S)) for _ in range(B))])
        return [round(float(o[int(.025 * B)]), 5), round(float(o[int(.975 * B)]), 5)]
    return dict(n_tickers=int(len(j)), games=int(j.game.nunique()),
                brier_model_minus_devig_ask=[round(float(bm.mean()), 5), ci(bm, j.game)],
                logloss_model_minus_devig_ask=[round(float(lm.mean()), 5), ci(lm, j.game)])

def alloc(C):
    """C = candidate rows for one day. returns dict rule -> stake array (dollars)."""
    e = (C.model_p - C.ask).values; q = C.ask.values; p = C.model_p.values
    W = dict(flat=np.ones(len(C)), brier=e, log=np.log(p) - np.log(q), kelly_alike=e / (1 - q), inverse_margin=1 / e)
    out = {k: v / v.sum() for k, v in W.items()}
    mm = np.zeros(len(C)); idx = C.reset_index(drop=True).groupby('game')['edge'].idxmax().values; mm[idx] = 1 / len(idx); out['maxmargin_grouped'] = mm
    f = e / (1 - q); out['kelly_true'] = f / max(1.0, f.sum())
    return out

def run(D):
    C = D[(D.model_p - D.ask - D.fee > 0) & D.ask.between(.05, .95)].copy(); C['edge'] = C.model_p - C.ask
    C['pnl_per_dollar'] = (C.y - C.ask - C.fee) / C.ask
    rows = []
    for d, g in C.groupby('day'):
        g = g.reset_index(drop=True)
        for rule, s in alloc(g).items():
            rows.append(pd.DataFrame(dict(day=d, game=g.game, rule=rule, stake=s, pnl=s * g.pnl_per_dollar.values, split=g.split)))
    return C, pd.concat(rows)

def roi_ci(T, cl_col):
    g = T.groupby(cl_col)[['pnl', 'stake']].sum(); P, S = g.pnl.values, g.stake.values
    r = np.random.default_rng(36); o = np.sort([P[i].sum() / S[i].sum() for i in (r.integers(0, len(P), len(P)) for _ in range(B))])
    return round(float(P.sum() / S.sum()), 4), [round(float(o[int(.025 * B)]), 4), round(float(o[int(.975 * B)]), 4)]

def diff_ci(T, a, b, cl_col):
    A = T[T.rule == a].groupby(cl_col)[['pnl', 'stake']].sum(); Bb = T[T.rule == b].groupby(cl_col)[['pnl', 'stake']].sum().reindex(A.index).fillna(0)
    r = np.random.default_rng(37); n = len(A); o = []
    for _ in range(B):
        i = r.integers(0, n, n); o.append(A.pnl.values[i].sum() / A.stake.values[i].sum() - Bb.pnl.values[i].sum() / max(Bb.stake.values[i].sum(), 1e-12))
    o = np.sort(o); pt = A.pnl.sum() / A.stake.sum() - Bb.pnl.sum() / Bb.stake.sum()
    return round(float(pt), 4), [round(float(o[int(.025 * B)]), 4), round(float(o[int(.975 * B)]), 4)]

def summarize(D, tag):
    C, T = run(D); res = dict(tag=tag)
    for sp in ('train', 'holdout'):
        Ts = T[T.split == sp]; Cs = C[C.split == sp]; o = dict(n_candidates=int(len(Cs)), games=int(Cs.game.nunique()), days=int(Cs.day.nunique()),
            cand_mean_edge_pts=round(float(Cs.edge.mean() * 100), 2), cand_hit=round(float(Cs.y.mean()), 4), cand_mean_ask=round(float(Cs.ask.mean()), 4),
            cand_hit_minus_ask_pts=round(float((Cs.y - Cs.ask).mean() * 100), 2), rules={})
        for rule, g in Ts.groupby('rule'):
            roi, cid = roi_ci(g, 'day'); _, cig = roi_ci(g, 'game'); daily = g.groupby('day').pnl.sum()
            eq = np.cumsum(daily.values); dd = float(np.max(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]))
            o['rules'][rule] = dict(roi=roi, ci_day=cid, ci_game=cig, staked=round(float(g.stake.sum()), 3), pnl=round(float(g.pnl.sum()), 4),
                                   days_pos=int((daily > 0).sum()), max_drawdown_units=round(dd, 4))
        o['brier_minus_kelly_alike'] = dict(day=diff_ci(Ts, 'brier', 'kelly_alike', 'day'), game=diff_ci(Ts, 'brier', 'kelly_alike', 'game'))
        o['brier_minus_flat'] = dict(day=diff_ci(Ts, 'brier', 'flat', 'day'), game=diff_ci(Ts, 'brier', 'flat', 'game'))
        o['brier_minus_kelly_true'] = dict(day=diff_ci(Ts, 'brier', 'kelly_true', 'day'))
        o['precondition'] = precond(D[D.split == sp])
        res[sp] = o
    H = res['holdout']; res['PASS'] = bool(H['rules']['brier']['ci_day'][0] > 0 and H['brier_minus_kelly_alike']['day'][1][0] > 0)
    return res

out = dict(exp='exp36_scout80', prereg='docstring', data_max_day=str(K.day.max()), n_rows=int(len(K)),
           main=summarize(K, 'all'), q30=summarize(K[K.quote_age_min <= 30], 'quote_age<=30'),
           by_league={lg: summarize(K[K.league == lg], lg) for lg in ('nba', 'nhl', 'nfl')})
json.dump(out, open(os.path.join(SL, 'exp36_scout80_results.json'), 'w'), indent=1)
m = out['main']
for sp in ('train', 'holdout'):
    print(sp, {k: v for k, v in m[sp].items() if k not in ('rules',)})
    for r, v in m[sp]['rules'].items(): print('  ', r, v)
print('PASS', m['PASS'], 'q30 PASS', out['q30']['PASS'])
for lg, v in out['by_league'].items(): print(lg, 'HO brier', v['holdout']['rules']['brier'], 'HO kelly_alike', v['holdout']['rules']['kelly_alike']['roi'], 'prec', v['holdout']['precondition'])
for sp in ('train','holdout'): print('q30', sp, {r: (v['roi'], v['ci_day']) for r, v in out['q30'][sp]['rules'].items()})

#!/usr/bin/env python3
"""Exp 90 = scout-2026-12-01-125 (SSRN 7597549): risk parity vs Kelly vs flat under a daily exposure cap,
small bankroll, $1 minimum stake. PAPER / RESEARCH ONLY. No network, no orders, no live DBs.

PREREG (written before first run, 2026-12-01 ~18:15 PT):
- Data: research/mass_search/data/k_legs.parquet (paper-trial legs Nov 6-28, frozen pregame model_p, side ask, settlement y).
- Fee: 0.07*q*(1-q) per contract (optimistic, no rounding). Cost per contract c = q + fee; win pays $1/contract.
- Candidates (same as Exp 36): p - q - fee > 0, 0.05<=q<=0.95. Per day keep the best edge per game (one leg per game),
  then the top N=5 by edge (p-q-fee). Bets resolve same day (sequential daily compounding).
- Bankroll start B0 = $6.34 (Blaine's Dec 1 Kalshi cash). Daily cap = 25% of bankroll. $1 minimum stake per bet:
  if a rule's stake on a bet < $1 it is raised to $1 only if total stays <= max(cap, $1); otherwise lowest-edge bets
  are dropped until it fits. If bankroll < $1 -> ruined (no more bets).
- Rules (dollar stakes before the $1-min step):
    flat:   cap split equally across the N bets.
    kelly4 / kelly8: f_i=(p-c)/(1-c) * {1/4,1/8} * bankroll, scaled pro rata if sum > cap (may leave cash idle).
    rp (risk parity): cap split with weights 1/sd_i, sd_i = sqrt((1-c)/c) (per-$ payoff sd at the market price),
                      i.e. equal risk contribution assuming independence.
  Sensitivity: kelly with p shrunk 50% to the ask (p_s = (p+q)/2).
- Split: TRAIN days <= 2026-11-20, HOLDOUT >= 2026-11-21 (Exp 36 split). Each split simulated from B0. No fit params.
- Metrics: final bankroll, mean daily log growth, max drawdown (peak-to-trough %), ruin; plus ROI per $ staked.
- Bootstrap: day order resampled with replacement (moving blocks of 2 days), B=2000, seed 0, over ALL 19 days
  run as a 19-day path from B0: median final $, P(final < B0), P(ruin), median maxDD; paired rp - kelly4 and rp - flat
  differences in maxDD and log growth.
- Hypothesis CONFIRMED only if: rp paired maxDD lower than kelly4 AND flat by >= 5 pts with 95% CI excluding 0,
  and rp - kelly4 log-growth CI includes 0 (similar growth). Otherwise NOT CONFIRMED.
- Caveat stated up front: model has no proven edge vs the ask (Exp 36 precondition fail), so this ranks how fast
  each rule loses; it cannot show a sizing edge.
"""
import json, os, numpy as np, pandas as pd
SL = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(SL, '../..'))
K = pd.read_parquet(os.path.join(R, 'research/mass_search/data/k_legs.parquet'))
K['fee'] = 0.07 * K.ask * (1 - K.ask); K['c'] = K.ask + K.fee
C = K[(K.model_p - K.c > 0) & K.ask.between(.05, .95)].copy(); C['edge'] = C.model_p - C.c
C = C.sort_values('edge', ascending=False).drop_duplicates(['day', 'game'])
N = 5; B0 = 6.34; CAP = 0.25
days = sorted(K.day.unique())
DAY = {d: C[C.day == d].head(N)[['model_p', 'ask', 'c', 'y', 'edge']].to_numpy() for d in days}

def stakes(rule, bets, B, shrink=False):
    cap = CAP * B
    if len(bets) == 0: return np.zeros(0)
    p, q, c = bets[:, 0], bets[:, 1], bets[:, 2]
    if shrink: p = (p + q) / 2
    if rule == 'flat': s = np.full(len(bets), cap / len(bets))
    elif rule.startswith('kelly'):
        fr = 0.25 if rule == 'kelly4' else 0.125
        s = np.clip((p - c) / (1 - c), 0, None) * fr * B
        if s.sum() > cap: s *= cap / s.sum()
    elif rule == 'rp':
        w = 1 / np.sqrt((1 - c) / c); s = cap * w / w.sum()
    s = s.copy(); lim = max(cap, 1.0)
    order = list(range(len(bets)))  # already sorted by edge desc
    while True:
        t = np.where((s > 0) & (s < 1), 1.0, s)
        if t.sum() <= lim + 1e-9 or not any(t[order] > 0): break
        live = [i for i in order if t[i] > 0]; s[live[-1]] = 0  # drop lowest-edge
    t = np.where((s > 0) & (s < 1), 1.0, s)
    return t

def run(rule, seq, shrink=False):
    B = B0; path = [B]; staked = 0.0; pnl = 0.0; ruin = False; logs = []
    for d in seq:
        if B < 1: ruin = True; path.append(B); logs.append(0.0); continue
        bets = DAY[d]; s = stakes(rule, bets, B, shrink)
        if len(s) and s.sum() > B: s *= B / s.sum()
        if len(s):
            win = s / bets[:, 2] * bets[:, 3]; g = win.sum() - s.sum()
        else: g = 0.0
        staked += s.sum() if len(s) else 0; pnl += g
        nb = B + g; logs.append(np.log(max(nb, 1e-9) / B)); B = nb; path.append(B)
    path = np.array(path); peak = np.maximum.accumulate(path); dd = ((peak - path) / peak).max()
    return dict(final=round(B, 4), mean_log=float(np.mean(logs)), maxdd=float(dd), ruin=bool(ruin or B < 1),
                staked=round(staked, 2), roi=(pnl / staked if staked else None))

RULES = ['flat', 'kelly4', 'kelly8', 'rp']
out = {'n_candidates_per_day': {d: int(len(DAY[d])) for d in days}}
tr = [d for d in days if d <= '2026-11-20']; ho = [d for d in days if d >= '2026-11-21']
for nm, seq in [('TRAIN', tr), ('HOLDOUT', ho), ('ALL', days)]:
    out[nm] = {r: run(r, seq) for r in RULES}
    out[nm].update({r + '_shrunk': run(r, seq, True) for r in ['kelly4', 'kelly8']})
rng = np.random.default_rng(0); Bn = 2000; nd = len(days)
res = {r: [] for r in RULES}
for b in range(Bn):
    seq = []
    while len(seq) < nd:
        i = rng.integers(0, nd - 1); seq += [days[i], days[i + 1]]
    seq = seq[:nd]
    for r in RULES: res[r].append(run(r, seq))
def q(a): a = np.array(a, float); return [round(float(np.percentile(a, 2.5)), 4), round(float(np.median(a)), 4), round(float(np.percentile(a, 97.5)), 4)]
bs = {}
for r in RULES:
    bs[r] = dict(final=q([x['final'] for x in res[r]]), maxdd=q([x['maxdd'] for x in res[r]]),
                 mean_log=q([x['mean_log'] for x in res[r]]),
                 p_below_B0=float(np.mean([x['final'] < B0 for x in res[r]])), p_ruin=float(np.mean([x['ruin'] for x in res[r]])))
for o in ['kelly4', 'flat']:
    bs['rp_minus_' + o] = dict(maxdd=q([a['maxdd'] - b['maxdd'] for a, b in zip(res['rp'], res[o])]),
                               mean_log=q([a['mean_log'] - b['mean_log'] for a, b in zip(res['rp'], res[o])]))
out['bootstrap_ALL19'] = bs
d1, d2 = bs['rp_minus_kelly4'], bs['rp_minus_flat']
conf = d1['maxdd'][2] <= -0.05 and d2['maxdd'][2] <= -0.05 and d1['mean_log'][0] <= 0 <= d1['mean_log'][2]
out['verdict'] = 'CONFIRMED' if conf else 'NOT CONFIRMED'
json.dump(out, open(os.path.join(SL, 'exp90_scout125_results.json'), 'w'), indent=1, default=float)
print(json.dumps({k: v for k, v in out.items() if k != 'n_candidates_per_day'}, indent=0, default=float)[:6000])
print('cands/day', list(out['n_candidates_per_day'].values()))

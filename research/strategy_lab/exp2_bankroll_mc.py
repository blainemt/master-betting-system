#!/usr/bin/env python3
"""Strategy Lab Exp 2: bankroll Monte Carlo, $6 start toward $1M.  EXTRAPOLATION / PAPER ONLY.
Bet = binary ticket paying M x stake (all-in multiplier, net of fees) with win prob p = (1+EV)/M.
Scenarios: M in {4.3 (short NO-side builder, like Nov 22 T2/T3), 100, 750}; EV in a sensitivity range (no edge is proven);
plus 'empirical': resampling the realized per-ticket returns of real placed tickets (exp1 realized set).
Staking: flat $1 (min(1, bankroll)), Kelly fractions 0.05/0.10/0.25 of f*=EV/(M-1) (no bet if EV<=0), and Kelly 0.25 with a $100/ticket cap
(liquidity sensitivity).  Horizon 1500 tickets; ruin = bankroll < $0.10; $1M is absorbing.
Output: research/strategy_lab/exp2_results.json
"""
import json, os, math
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'research/strategy_lab/exp2_results.json')
rng = np.random.default_rng(20261128)
B0, N, P, RUIN = 6.0, 1500, 20000, 0.10
TARGETS = (100.0, 1000.0, 1e6)

def run(M, p, staking, frac=None, cap=None, emp=None):
    bank = np.full(P, B0); alive = np.ones(P, bool); done = np.zeros(P, bool)
    hit_t = {t: np.full(P, -1) for t in TARGETS}; ruin_t = np.full(P, -1)
    fstar = None if emp is not None else ((p * M - 1) / (M - 1))
    for i in range(N):
        act = alive & ~done
        if not act.any(): break
        if staking == 'flat': st = np.minimum(1.0, bank)
        else:
            if fstar is None or fstar <= 0: st = np.zeros(P)
            else: st = frac * fstar * bank
            if cap: st = np.minimum(st, cap)
        st = np.where(act, st, 0.0)
        if emp is not None:
            r = emp[rng.integers(0, len(emp), P)]            # per-$ net return
            bank = bank + st * r
        else:
            win = rng.random(P) < p
            bank = bank + np.where(win, st * (M - 1), -st)
        for t in TARGETS:
            newly = (bank >= t) & (hit_t[t] < 0); hit_t[t][newly] = i + 1
        done |= bank >= 1e6
        newr = (bank < RUIN) & alive & ~done; ruin_t[newr] = i + 1; alive &= ~newr
    q = lambda v: round(float(np.percentile(bank, v)), 2)
    res = dict(median=q(50), p05=q(5), p95=q(95), mean=round(float(bank.mean()), 2), p_ruin=round(float((ruin_t > 0).mean()), 4))
    for t in TARGETS:
        h = hit_t[t] > 0
        res[f'p_reach_{int(t)}'] = round(float(h.mean()), 4)
        res[f'median_tickets_to_{int(t)}'] = int(np.median(hit_t[t][h])) if h.any() else None
    return res

def main():
    out = dict(assumptions=dict(start=B0, horizon_tickets=N, paths=P, ruin_below=RUIN, note='EXTRAPOLATION. No edge has been proven OOS; EV values are hypothetical except the empirical row.'))
    ex1 = json.load(open(os.path.join(ROOT, 'research/strategy_lab/exp1_results.json')))
    out['scenarios'] = []
    for M in (4.3, 100.0, 750.0):
        for ev in (-0.60, -0.30, -0.10, 0.0, 0.05, 0.10, 0.25):
            p = (1 + ev) / M
            if p >= 1: continue
            for staking, frac, cap in (('flat', None, None), ('kelly', 0.05, None), ('kelly', 0.10, None), ('kelly', 0.25, None), ('kelly', 0.25, 100.0)):
                if staking == 'kelly' and ev <= 0 and not (frac == 0.05 and cap is None):
                    continue   # Kelly bets nothing at EV<=0: identical rows; keep one
                r = run(M, p, staking, frac, cap)
                g = None
                if staking == 'kelly' and ev > 0:
                    f = frac * ev / (M - 1)
                    g = p * math.log(1 + f * (M - 1)) + (1 - p) * math.log(1 - f)
                r['log_growth_per_ticket'] = round(g, 6) if g else None
                r['analytic_tickets_to_1M_uncapped'] = int(math.log(1e6 / B0) / g) if g and g > 0 else None
                out['scenarios'].append(dict(M=M, ev=ev, p_win=round(p, 6), staking=staking, kelly_frac=frac, cap=cap, **r))
                print(M, ev, staking, frac, cap, r)
    # empirical: realized real-ticket returns (exp1 realized set) -> flat $1 only
    rt = ex1['realized_tickets']
    emp = np.array([t['won'] * t['allin'] - 1 for t in rt['tickets'] if t.get('allin')])
    r = run(None, None, 'flat', emp=emp)
    out['empirical_flat'] = dict(n_tickets=int(len(emp)), wins=int(sum(t['won'] for t in rt['tickets'] if t.get('allin'))), mean_return_per_dollar=round(float(emp.mean()), 4), **r)
    print('empirical', out['empirical_flat'])
    json.dump(out, open(OUT, 'w'), indent=1)

if __name__ == '__main__':
    main()

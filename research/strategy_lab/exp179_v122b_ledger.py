#!/usr/bin/env python3
"""Exp 179 V-122b: running Poisson-binomial ledger of settled forced/ladder tickets. Run ONCE per cycle. READ-ONLY on receipts/settlements; no network, no RFQ, no order.
Prereg: exp179_PREREG_idea229_v229a_v122b.md section 5 (hashed). Data/engine definitions from the prefix of exp177_mc_cap_v122a_v227a.py (hashed), with the date filter widened to PT date >= 2026-12-01.
Appends one line per run to exp179_v122b_ledger.jsonl. ONE LOOK ONLY: the first run with >= 100 settled high-payout (H) tickets prints VERDICT and writes exp179_v122b_LOOK_DONE.json."""
import os, json, math, datetime, collections
import numpy as np
SD = '/workspace/master-betting/research/strategy_lab'; LOOK = f'{SD}/exp179_v122b_LOOK_DONE.json'; LEDGER = f'{SD}/exp179_v122b_ledger.jsonl'
N_LOOK = 100; ALPHA = .05; NSIM = 20000; SEED = 122
src = open(f'{SD}/exp177_mc_cap_v122a_v227a.py').read(); pre = src[:src.index('# ---------------- assignments')]
assert "in ('2026-12-01', '2026-12-02', '2026-12-03')" in pre
pre = pre.replace("in ('2026-12-01', '2026-12-02', '2026-12-03')", ">= '2026-12-01'")
ns = {'__name__': 'e177prefix'}; exec(compile(pre, 'e177prefix', 'exec'), ns)
TM, VARS, make_pool, sim, tickets_hit = (ns[k] for k in ('TM', 'VARS', 'make_pool', 'sim', 'tickets_hit')); RHO = VARS['primary_R1.005'][0]
def pb(ps):
    d = np.zeros(len(ps) + 1); d[0] = 1.0
    for p in ps: d[1:] = d[1:] * (1 - p) + d[:-1] * p; d[0] *= (1 - p)
    return d
def block(S):
    obs = sum(1 for x in S if x['won']); out = dict(n_tickets=len(S), observed_hits=obs)
    if not S: return out
    days = sorted({x['night'] for x in S}); games = {g for x in S for g in x['games']}
    out |= dict(date_min=days[0], date_max=days[-1], n_days=len(days), n_games=len(games), label=('TOO SHORT (n_days < 14)' if len(days) < 14 else 'ok'))
    for nm, key in (('ask_joint', 'p_ask_t'), ('cal_cap', 'p_cap_t'), ('cal_joint_receipt', 'p_cal_receipt')):
        ps = [x[key] for x in S]; d = pb(ps); out[nm] = dict(expected_hits=round(sum(ps), 4), P_X_eq_0=round(float(d[0]), 4), P_X_le_obs=round(float(d[:obs + 1].sum()), 4), P_X_ge_obs=round(float(d[obs:].sum()), 4))
    legs = sorted({l for x in S for l in x['legs'] if l[0] in ns['ASK'] and l[0] in ns['CAP']}); pool = make_pool(legs); cl = {}
    for nm, probs in (('ask', ns['ASK']), ('cal_cap', ns['CAP'])):
        hits = sim(pool, probs, RHO, True, NSIM, np.random.default_rng([SEED, len(S)])); th = tickets_hit(hits, pool, [x['legs'] for x in S]); X = th.sum(1)
        cl[nm] = dict(expected_hits=round(float(X.mean()), 4), P_X_eq_0=round(float((X == 0).mean()), 4), P_X_le_obs=round(float((X <= obs).mean()), 4))
    out['clustered_primary_rho'] = round(RHO, 4); out['clustered_sim'] = cl
    return out
Hs = [x for x in TM if x['high'] and x['won'] is not None]; As = [x for x in TM if x['won'] is not None]
run = dict(run_pt=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), H=block(Hs), all_settled=block(As), unsettled_H=sum(1 for x in TM if x['high'] and x['won'] is None))
print(json.dumps(run, indent=1))
with open(LEDGER, 'a') as f: f.write(json.dumps(run) + '\n')
if len(Hs) >= N_LOOK and not os.path.exists(LOOK):
    p = run['H']['clustered_sim']['cal_cap']['P_X_le_obs']; v = dict(look_pt=run['run_pt'], n_H_settled=len(Hs), observed_hits=run['H']['observed_hits'], primary_P_X_le_obs_clustered_cal_cap=p, reject_calibrated=bool(p < ALPHA),
        secondary=dict(ask_clustered=run['H']['clustered_sim']['ask']['P_X_le_obs'], cal_cap_independent=run['H']['cal_cap']['P_X_le_obs']), date_min=run['H']['date_min'], date_max=run['H']['date_max'], n_days=run['H']['n_days'], n_games=run['H']['n_games'], label=run['H']['label'])
    json.dump(v, open(LOOK, 'w'), indent=1); print('VERDICT (one look):', 'REJECT cal_cap calibrated' if v['reject_calibrated'] else 'cannot reject', json.dumps(v))
elif len(Hs) >= N_LOOK: print('look already done; ledger only')
else: print(f'settled H tickets {len(Hs)} < {N_LOOK}: ledger only, no verdict')

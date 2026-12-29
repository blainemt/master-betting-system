#!/usr/bin/env python3
"""Exp 179 V-122b ADDENDUM 1 (Dec 9 2026): same ledger as the FROZEN exp179_v122b_ledger.py (sha256 ed4a54eb...d4a26), which is NOT edited.
Only change: tickets whose latest placement row has no 'cal_joint' (Dec 8 FW1-3 / FX1-3) are SKIPPED from the whole pipeline (T is pruned before ASK/CAP
and TM are built), and counted as skipped_missing_cal_joint. Rule = SKIP, not fill: cal_joint on receipts == product of leg cal_use (71/71 receipts with it),
but the FW/FX legs log no cal_use at all (mostly market_fallback / live_ingame legs with p and p_cal null), so it cannot be recomputed faithfully.
Pruning happens BEFORE ASK/CAP so the leg-ask means are exactly those of the receipts the frozen script handles (11 FW/FX leg tickers also appear on other tickets).
Appends one line per run to exp179_v122b_ledger_addendum1.jsonl (the frozen exp179_v122b_ledger.jsonl is never written).
ONE LOOK ONLY (unchanged): shares the frozen exp179_v122b_LOOK_DONE.json marker, so the verdict can be printed only once across both scripts.
READ-ONLY on receipts/settlements; no network, no RFQ, no order. Paper analysis only."""
import os, json, math, datetime, collections
import numpy as np
SD = '/workspace/master-betting/research/strategy_lab'; LOOK = f'{SD}/exp179_v122b_LOOK_DONE.json'; LEDGER = f'{SD}/exp179_v122b_ledger_addendum1.jsonl'
N_LOOK = 100; ALPHA = .05; NSIM = 20000; SEED = 122
src = open(f'{SD}/exp177_mc_cap_v122a_v227a.py').read(); pre = src[:src.index('# ---------------- assignments')]
assert "in ('2026-12-01', '2026-12-02', '2026-12-03')" in pre
pre = pre.replace("in ('2026-12-01', '2026-12-02', '2026-12-03')", ">= '2026-12-01'")
# ---- ADDENDUM 1: prune tickets missing cal_joint right after T/SET are built (before ASK/CAP) ----
ANCHOR = "out = dict(prereg_sha256=open(f'{SD}/exp177_PREREG_SHA256_parts23.txt').read().split()[0], seed=SEED, nsim=NSIM, n_assign=NA)\n"
assert pre.count(ANCHOR) == 1
SKIP_CODE = ("SKIPPED_MISSING_CAL_JOINT = []\n"
             "for _k in list(T):\n"
             "    if T[_k].get('cal_joint') is None:\n"
             "        _r = T.pop(_k); SKIPPED_MISSING_CAL_JOINT.append(dict(key=_k, tag=_r.get('tag'), night=str(_r.get('ts_pt') or _r.get('placed_at') or '')[:10], n_legs=len(_r['legs']), label=_r.get('label'),\n"
             "            high=('high-payout' in str(_r.get('label'))) and len(_r['legs']) >= 3, settled=(_k in SET), legs_with_cal_use=sum(1 for l in _r['legs'] if l.get('cal_use') is not None)))\n")
# ---- CoS-099: newer receipts use several names for the actual all-in stake ----
def stake_allin_of(r):
    """Actual dollars paid including fees; None if the receipt has no usable amount."""
    def amount(v):
        if v is None or isinstance(v, bool): return None
        try: x = float(v)
        except (TypeError, ValueError, OverflowError): return None
        return x if math.isfinite(x) and x >= 0 else None
    # Prefer explicit all-in fields: newer rows sometimes store gross cost in 'stake'.
    for key in ('stake_allin', 'actual_allin_cost', 'all_in', 'allin', 'stake_dollars', 'cost_dollars'):
        x = amount(r.get(key))
        if x is not None: return x
    fee = amount(r.get('fee'))
    stake = amount(r.get('stake'))
    gross = amount(r.get('gross_cost'))
    cost = amount(r.get('cost'))
    if stake is not None:
        # Add the fee only when the receipt identifies stake as a gross amount.
        if fee is not None and ((gross is not None and abs(stake - gross) < 1e-6) or (cost is not None and abs(stake - cost) < 1e-6)):
            return stake + fee
        return stake
    base = cost if cost is not None else gross
    if base is not None:
        return base + fee if fee is not None else base
    return None


STAKE_OLD = "s=float(r['stake_allin'])"
assert pre.count(STAKE_OLD) == 1
pre = pre.replace(STAKE_OLD, 's=stake_allin_of(r)')
SKIP_STAKE_CODE = "SKIPPED_MISSING_STAKE = []\nfor _k in list(T):\n    if stake_allin_of(T[_k]) is None:\n        _r = T.pop(_k); SKIPPED_MISSING_STAKE.append(dict(key=_k, tag=_r.get('tag'), night=str(_r.get('ts_pt') or _r.get('placed_at') or '')[:10]))\n"
# Reconstructed receipts may lack per-leg asks; skip and report them rather than inventing prices.
SKIP_ASK_CODE = "SKIPPED_MISSING_ASK = []\nfor _k in list(T):\n    _missing = sum(1 for _l in T[_k]['legs'] if v2.ask_of(_l) is None)\n    if _missing:\n        _r = T.pop(_k); SKIPPED_MISSING_ASK.append(dict(key=_k, tag=_r.get('tag'), night=str(_r.get('ts_pt') or _r.get('placed_at') or '')[:10], legs_missing_ask=_missing))\n"
# Preserve the preregistered cal_use definition; do not substitute other probability fields.
SKIP_CAL_USE_CODE = "SKIPPED_MISSING_CAL_USE = []\n_CAL_TICKERS = {_l['ticker'] for _r in T.values() for _l in _r['legs'] if _l.get('cal_use') is not None}\nfor _k in list(T):\n    _missing = sum(1 for _l in T[_k]['legs'] if _l['ticker'] not in _CAL_TICKERS)\n    if _missing:\n        _r = T.pop(_k); SKIPPED_MISSING_CAL_USE.append(dict(key=_k, tag=_r.get('tag'), night=str(_r.get('ts_pt') or _r.get('placed_at') or '')[:10], legs_missing_cal_use=_missing))\n"
pre = pre.replace(ANCHOR, ANCHOR + SKIP_CODE + SKIP_STAKE_CODE + SKIP_ASK_CODE + SKIP_CAL_USE_CODE)
# Team-total tickers encode the team and line together, e.g. KXNBATEAMTOTAL-...-SAC94.
TEAM_OLD = "    if kind == 'total': return"
assert pre.count(TEAM_OLD) == 1
TEAM_NEW = "    if kind == 'total' and 'TEAMTOTAL' in ser: m = re.match(r'^(.*?)([0-9]+)$', p[2]); return dict(ser=ser, game=game, kind=kind, subj=m.group(1), line=float(m.group(2)))"
pre = pre.replace(TEAM_OLD, TEAM_NEW + chr(10) + TEAM_OLD)
ns = {'__name__': 'e177prefix', 'stake_allin_of': stake_allin_of}; exec(compile(pre, 'e177prefix', 'exec'), ns)
TM, VARS, make_pool, sim, tickets_hit = (ns[k] for k in ('TM', 'VARS', 'make_pool', 'sim', 'tickets_hit')); RHO = VARS['primary_R1.005'][0]
SKIPPED = ns['SKIPPED_MISSING_CAL_JOINT']
SKIPPED_STAKE = ns['SKIPPED_MISSING_STAKE']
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
run['addendum1'] = dict(rule='skip_missing_cal_joint', skipped_missing_cal_joint=len(SKIPPED), skipped_settled=sum(1 for s in SKIPPED if s['settled']), skipped_H=sum(1 for s in SKIPPED if s['high']),
                        skipped=[dict(tag=s['tag'], night=s['night'], n_legs=s['n_legs'], settled=s['settled'], high=s['high'], legs_with_cal_use=s['legs_with_cal_use']) for s in SKIPPED])
run['addendum1'].update(skipped_missing_stake=len(SKIPPED_STAKE), skipped_missing_stake_tickets=SKIPPED_STAKE)
run['addendum1'].update(skipped_missing_ask=len(ns['SKIPPED_MISSING_ASK']), skipped_missing_ask_tickets=ns['SKIPPED_MISSING_ASK'])
run['addendum1'].update(skipped_missing_cal_use=len(ns['SKIPPED_MISSING_CAL_USE']), skipped_missing_cal_use_tickets=ns['SKIPPED_MISSING_CAL_USE'])
print(json.dumps(run, indent=1))
with open(LEDGER, 'a') as f: f.write(json.dumps(run) + '\n')
if len(Hs) >= N_LOOK and not os.path.exists(LOOK):
    p = run['H']['clustered_sim']['cal_cap']['P_X_le_obs']; v = dict(look_pt=run['run_pt'], n_H_settled=len(Hs), observed_hits=run['H']['observed_hits'], primary_P_X_le_obs_clustered_cal_cap=p, reject_calibrated=bool(p < ALPHA),
        secondary=dict(ask_clustered=run['H']['clustered_sim']['ask']['P_X_le_obs'], cal_cap_independent=run['H']['cal_cap']['P_X_le_obs']), date_min=run['H']['date_min'], date_max=run['H']['date_max'], n_days=run['H']['n_days'], n_games=run['H']['n_games'], label=run['H']['label'])
    json.dump(v, open(LOOK, 'w'), indent=1); print('VERDICT (one look):', 'REJECT cal_cap calibrated' if v['reject_calibrated'] else 'cannot reject', json.dumps(v))
elif len(Hs) >= N_LOOK: print('look already done; ledger only')
else: print(f'settled H tickets {len(Hs)} < {N_LOOK}: ledger only, no verdict')

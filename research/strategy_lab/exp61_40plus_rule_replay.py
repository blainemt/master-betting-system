#!/usr/bin/env python3
"""Exp 61: replay the Blindspots rule 'place a 40+ leg ticket only if model EV at fill >= 1.0 AND expected misses < 1' on the 28
historical 40+-leg alt parlays (research/risk/typed_tickets.json, type == 40plus_leg_alt_parlays). READ-ONLY. Uses ONLY model_EV / exp_miss /
model_joint stored on the tickets; nothing is imputed. A missing field is counted as 'not stored' (cannot pass that condition).
Also flags stored joints that are internally inconsistent with the fill (model EV = model_joint * allin_mult differing from stored model_EV).
"""
import os, json
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
T = [t for t in json.load(open(os.path.join(R, 'research/risk/typed_tickets.json'))) if t.get('type') == '40plus_leg_alt_parlays']
num = lambda v: isinstance(v, (int, float))
rows = [dict(ticket=t.get('ticket_name'), first=t.get('first'), n_legs=t.get('n_legs'), stake=t.get('stake'), pnl=t.get('pnl'), won=t.get('won'), allin_mult=t.get('allin_mult'),
             model_EV=t.get('model_EV'), exp_miss=t.get('exp_miss'), model_joint=t.get('model_joint'),
             ev_from_joint=round(t['model_joint'] * t['allin_mult'], 4) if num(t.get('model_joint')) and num(t.get('allin_mult')) else None) for t in T]
for r in rows:
    r['pass_ev'] = num(r['model_EV']) and r['model_EV'] >= 1.0; r['pass_miss'] = num(r['exp_miss']) and r['exp_miss'] < 1.0; r['pass_both'] = r['pass_ev'] and r['pass_miss']
OUT = dict(n=len(rows), wins=sum(bool(r['won']) for r in rows), stake=round(sum(r['stake'] or 0 for r in rows), 4), pnl=round(sum(r['pnl'] or 0 for r in rows), 4),
           window=dict(date_min=min(r['first'][:10] for r in rows), date_max=max(r['first'][:10] for r in rows), n_days=len({r['first'][:10] for r in rows})),
           stored=dict(model_EV=sum(num(r['model_EV']) for r in rows), exp_miss=sum(num(r['exp_miss']) for r in rows), model_joint=sum(num(r['model_joint']) for r in rows)),
           pass_ev=sum(r['pass_ev'] for r in rows), pass_miss=sum(r['pass_miss'] for r in rows), pass_both=sum(r['pass_both'] for r in rows),
           fill_implied_expected_wins=round(sum(1 / r['allin_mult'] for r in rows if num(r['allin_mult'])), 4), tickets=rows)
json.dump(OUT, open(os.path.join(H, 'exp61_40plus_rule_replay.json'), 'w'), indent=1, default=str)
print({k: v for k, v in OUT.items() if k != 'tickets'})
for r in rows: print(r['ticket'], r['n_legs'], r['model_EV'], r['exp_miss'], r['model_joint'], r['ev_from_joint'], r['allin_mult'])
# Secondary (derived only from STORED per-leg model probs in each ticket's legs file; no imputation): exp_miss = sum(1 - p_i),
# joint = prod p_i, EV = joint * allin_mult. Leg prob priority model_p > p > model > model_live > est. Tickets with any leg lacking a stored prob: 'incomplete'.
C = [json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl')) if l.strip()]
def legp(l):
    for k in ('model_p', 'p', 'model', 'model_live', 'est'):
        if num(l.get(k)): return float(l[k])
    return None
import math
for t, r in zip(T, rows):
    f = next((c.get('legs_file') for c in C if c.get('market_ticker') == t['ticker'] and c.get('legs_file')), None); r['legs_file'] = f
    if not f or not os.path.exists(os.path.join(R, f)): r['derived'] = 'no legs file'; continue
    d = json.load(open(os.path.join(R, f))); L = d.get('legs') if isinstance(d, dict) else d
    if isinstance(L, dict): L = list(L.values())
    ps = [legp(l) for l in L if isinstance(l, dict)]
    if not ps or any(p is None for p in ps): r['derived'] = f'incomplete ({sum(p is None for p in ps)} of {len(ps)} legs lack a stored prob)'; continue
    j = math.prod(ps); r['derived'] = dict(n_legs_file=len(ps), joint=j, exp_miss=round(sum(1 - p for p in ps), 3), ev=round(j * t['allin_mult'], 4))
    r['d_pass_ev'] = r['derived']['ev'] >= 1.0; r['d_pass_miss'] = r['derived']['exp_miss'] < 1.0
D = [r for r in rows if isinstance(r.get('derived'), dict)]
OUT['derived_from_leg_probs'] = dict(n_complete=len(D), pass_ev=sum(r['d_pass_ev'] for r in D), pass_miss=sum(r['d_pass_miss'] for r in D),
                                     pass_both=sum(r['d_pass_ev'] and r['d_pass_miss'] for r in D),
                                     min_exp_miss=min((r['derived']['exp_miss'] for r in D), default=None),
                                     not_evaluable=dict(__import__('collections').Counter(r['derived'] if isinstance(r['derived'], str) else 'ok' for r in rows)))
json.dump(OUT, open(os.path.join(H, 'exp61_40plus_rule_replay.json'), 'w'), indent=1, default=str)
print(OUT['derived_from_leg_probs'])
for r in D: print(r['ticket'], r['derived'])

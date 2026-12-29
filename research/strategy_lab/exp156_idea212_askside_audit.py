#!/usr/bin/env python3
"""Exp 156 / IDEA-212: NO-side ask audit. PAPER / OFFLINE, read-only. Writes exp156_idea212_audit_results.json.
Root cause: research/live_snipe/dec02_hp/place2.py line 113 (and place.py line 95) store the market's YES ask/bid in leg['ask_at_place'] / ['bid_at_place'] for EVERY leg, NO legs included.
Fields that are side-correct on the same legs: 'ask', 'bid', 'live_ask', 'live_bid'.  No frozen script or old result is edited; reruns of exp132/exp152 are done in memory with a text patch and written to /tmp (see rerun.py in the results JSON)."""
import json, glob, os, math, collections, importlib.util, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '..')); ROOT = os.path.abspath(os.path.join(R, '..'))
OUT = collections.OrderedDict(exp=156, idea='IDEA-212')
# ---- 1. field sidedness
rows = [json.loads(l) for l in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl')) if l.strip()]
E, Y = [], []
for r in rows:
    for z in r.get('legs') or []:
        if isinstance(z, dict) and z.get('ask_at_place') is not None:
            (E if z['side'] == 'no' else Y).append((r['tag'], r['ticker'], z))
f = lambda z, k: z.get(k)
no = [z for _, _, z in E]
OUT['jsonl_legs_with_ask_at_place'] = dict(no_legs=len(no), yes_legs=len(Y), no_tickets=len({t for t, _, _ in E}), tags=sorted({t for t, _, _ in E}),
    other_receipt_formats='all earlier receipts (Nov 29-Dec 1, list/str legs or dict legs without ask_at_place) carry no ask_at_place; the problem is confined to the Dec 2 dec02_hp tickets')
A = np.array([[z['ask_at_place'], z['bid_at_place'], z['live_ask'], z['live_bid'], z['ask'], z['bid']] for z in no])
OUT['no_legs_field_check'] = dict(
    mean_abs_err_ask_at_place_vs_live_ask=round(float(np.abs(A[:, 0] - A[:, 2]).mean()), 4), n_ask_at_place_within_1c_of_live_ask=int((np.abs(A[:, 0] - A[:, 2]) <= .011).sum()),
    mean_ask_at_place=round(float(A[:, 0].mean()), 4), mean_live_ask=round(float(A[:, 2].mean()), 4),
    mean_abs_err_1_minus_bid_at_place_vs_live_ask=round(float(np.abs(1 - A[:, 1] - A[:, 2]).mean()), 5), n_within_1c=int((np.abs(1 - A[:, 1] - A[:, 2]) <= .011).sum()),
    n_1_minus_bid_off_by_more_than_1c=int((np.abs(1 - A[:, 1] - A[:, 2]) > .011).sum()), max_abs_err_1_minus_bid=round(float(np.abs(1 - A[:, 1] - A[:, 2]).max()), 4),
    mean_abs_err_ask_vs_live_ask=round(float(np.abs(A[:, 4] - A[:, 2]).mean()), 6), n_ask_eq_live_ask=int((np.abs(A[:, 4] - A[:, 2]) < 1e-9).sum()),
    n_no_legs_with_ask_field=int(sum(1 for z in no if z.get('ask') is not None)))
yv = np.array([[z['ask_at_place'], z['live_ask']] for _, _, z in Y])
OUT['yes_legs_field_check'] = dict(n=len(Y), mean_abs_err_ask_at_place_vs_live_ask=round(float(np.abs(yv[:, 0] - yv[:, 1]).mean()), 5), max=round(float(np.abs(yv[:, 0] - yv[:, 1]).max()), 3))
# placed_*.json mirror (same legs, plus the 96 YES legs that lack 'ask')
pf = collections.Counter()
for p in glob.glob(os.path.join(R, 'live_snipe/dec02_hp/placed_*.json')):
    for z in json.load(open(p))['legs']: pf[(z['side'], 'ask' in z)] += 1
OUT['placed_json_ask_field_presence'] = {f'{k[0]}|has_ask={k[1]}': v for k, v in pf.items()}
OUT['mismatch_legs_1_minus_bid'] = [dict(tag=t, ticker=z['ticker'], ask=z['ask'], ask_at_place=z['ask_at_place'], bid_at_place=z['bid_at_place'], live_bid=z['live_bid'], one_minus_bid_at_place=round(1 - z['bid_at_place'], 3)) for t, _, z in E if abs(1 - z['bid_at_place'] - z['live_ask']) > .011]
# ---- 2. Exp 135: old vs new on every placed_*.json
spec = importlib.util.spec_from_file_location('e135', os.path.join(H, 'exp135_idea171_offset_ev_receipts.py')); e135 = importlib.util.module_from_spec(spec); spec.loader.exec_module(e135)
offs, _ = e135.load_offsets()
def fixed_legs(legs):
    out = []
    for z in legs:
        z = dict(z)
        if str(z.get('side') or 'yes').lower() == 'no' and z.get('ask') is not None: z['ask_at_place'] = z['ask']
        out.append(z)
    return out
E135 = []
for p in sorted(glob.glob(os.path.join(R, 'live_snipe/dec02_hp/placed_*.json'))):
    a = json.load(open(p)); legs = a['legs']; stake = a.get('stake_allin') or a.get('stake'); pay = a.get('payout_if_win') or a.get('payout')
    old = e135.ev_from_legs(legs, offs, pay, stake); new = e135.ev_from_legs(fixed_legs(legs), offs, pay, stake)
    nno = sum(1 for z in legs if z['side'] == 'no')
    E135.append(dict(file=os.path.basename(p), tag=a.get('tag'), n_legs=len(legs), n_no=nno, old_ask_EV=old['ask_EV_raw'], new_ask_EV=new['ask_EV_raw'], old_offset_EV=old['offset_EV_all_family_raw'], new_offset_EV=new['offset_EV_all_family_raw'], changed=abs(old['ask_EV_raw'] - new['ask_EV_raw']) > 1e-12))
OUT['exp135_old_vs_new'] = E135
# sanity: corrected Exp 135 ask EV = prod(asks) x payout / all-in stake should equal the receipt's after-fee fill share of the posted multiple
fp = {}
for r in rows:
    if isinstance(r.get('filled_pct_of_posted'), (int, float)) and r.get('tag'): fp[(r['tag'], round(float(r.get('payout_if_win') or 0), 2))] = r['filled_pct_of_posted']
chk = []
for e in E135:
    a = json.load(open(os.path.join(R, 'live_snipe/dec02_hp', e['file']))); k = (a.get('tag'), round(float(a.get('payout_if_win') or 0), 2))
    if k in fp: chk.append(dict(file=e['file'], new_ask_EV=round(e['new_ask_EV'], 4), receipt_filled_pct_of_posted=fp[k], abs_diff=round(abs(e['new_ask_EV'] - fp[k]), 4), old_ask_EV=e['old_ask_EV']))
OUT['exp135_fixed_ask_EV_vs_receipt_fill_share'] = chk
# ---- 3. Exp 151 frozen scorer: tier classification on the 18 Dec 2 tickets, frozen ask_of vs 'ask'
spec = importlib.util.spec_from_file_location('e151', os.path.join(H, 'exp151_floor_tier_score.py')); e151 = importlib.util.module_from_spec(spec); spec.loader.exec_module(e151)
def ask_correct(z):
    return e151.fnum(z.get('ask'), z.get('live_ask')) if str(z.get('side') or 'yes').lower() == 'no' else e151.ask_of(z)
T151 = []
for p in sorted(glob.glob(os.path.join(R, 'live_snipe/dec02_hp/placed_*.json'))):
    a = json.load(open(p)); legs = a['legs']
    cals = [e151.cal_of(z) for z in legs]; ao = [e151.ask_of(z) for z in legs]; an = [ask_correct(z) for z in legs]
    ab = [(1 - z['bid_at_place']) if (str(z.get('side')).lower() == 'no' and z.get('bid_at_place') is not None) else e151.ask_of(z) for z in legs]   # place-time NO ask = 1 - YES bid_at_place
    T151.append(dict(file=os.path.basename(p), n_legs=len(legs), n_no=sum(1 for z in legs if z['side'] == 'no'),
        old_min_ask=round(min(ao), 3), new_min_ask=round(min(an), 3), old_joint_ask=float(np.prod(ao)), new_joint_ask=float(np.prod(an)),
        old_tier=e151.implied_floor_and(cals, ao), new_tier=e151.implied_floor_and(cals, an), new_tier_place_time=e151.implied_floor_and(cals, ab), new_min_ask_place_time=round(min(ab), 3), new_joint_ask_place_time=float(np.prod(ab)), old_floor_only=e151.implied_floor(cals)))
OUT['exp151_old_vs_new_on_dec02_tickets'] = T151
OUT['exp151_tier_changes'] = sum(1 for t in T151 if t['old_tier'] != t['new_tier'])
OUT['exp151_tier_changes_place_time_rule'] = sum(1 for t in T151 if t['old_tier'] != t['new_tier_place_time'])
OUT['exp151_tier_differs_ask_vs_place_time'] = sum(1 for t in T151 if t['new_tier'] != t['new_tier_place_time'])
json.dump(OUT, open(os.path.join(H, 'exp156_idea212_audit_results.json'), 'w'), indent=1, default=str)
print(OUT['exp151_tier_changes'], OUT['exp151_tier_changes_place_time_rule'], OUT['exp151_tier_differs_ask_vs_place_time'])
for r in E135: print(r['tag'], r['n_legs'], r['n_no'], f"{r['old_ask_EV']:.4g} -> {r['new_ask_EV']:.4g} | offset {r['old_offset_EV']:.4g} -> {r['new_offset_EV']:.4g}")
for t in T151: print(t['file'], t['n_no'], t['old_min_ask'], t['new_min_ask'], t['old_tier'], '->', t['new_tier'])

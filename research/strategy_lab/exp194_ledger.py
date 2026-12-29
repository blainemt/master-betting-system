"""Exp 194 forward ledger (IDEA-253). READ-ONLY on chalk_capture/data; no API calls; writes only exp194_ledger_log.jsonl and (once) exp194_LOOK1.json next to this file.
Run any time (idempotent). Each run appends one state row. Takes exactly ONE look when n_test_days >= 3 (game dates >= 2026-12-04, fully settled, with wide NBA/NHL legs) and n_test_wide_legs >= 500; refuses afterwards (LOOK1 exists).
c and the rule are frozen in exp194_FROZEN_PARAMS.json (SHA checked against exp194_SHA256_scripts.txt). Not scheduled by anything; whoever owns the cycle may call it (python3 research/strategy_lab/exp194_ledger.py)."""
import sys, os, json, hashlib, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import exp194_lib as L
HERE = L.HERE; SELF = '--selftest' in sys.argv
OUTDIR = '/tmp/exp194_selftest' if SELF else HERE; os.makedirs(OUTDIR, exist_ok=True)
fp = os.path.join(HERE, 'exp194_FROZEN_PARAMS.json'); sha = hashlib.sha256(open(fp, 'rb').read()).hexdigest()
assert sha in open(os.path.join(HERE, 'exp194_SHA256_scripts.txt')).read(), 'frozen params hash mismatch: refuse to run'
P = json.load(open(fp)); c = P['c_pooled']
TEST_MIN = '2026-12-02' if SELF else L.TEST_MIN; MIN_DAYS = 2 if SELF else 3; MIN_N = 500
df = L.load_legs(); comp = L.settled_complete_dates(); prim = df[df.sport.isin(['NBA', 'NHL'])]; W = prim[prim.wide]
okd = [d for d, v in comp.items() if d >= TEST_MIN and v['unsettled'] == 0]; te = W[W.gdate.isin(okd)]
state = dict(ts=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), frozen_params_sha=sha[:16], c=c, game_dates_in_capture=comp, complete_test_dates=okd, n_test_days=int(te.gdate.nunique()), n_test_wide_legs=int(len(te)), by_date={d: int((te.gdate == d).sum()) for d in sorted(te.gdate.unique())}, selftest=SELF)
look = os.path.join(OUTDIR, 'exp194_LOOK1.json'); state['conditions_met'] = state['n_test_days'] >= MIN_DAYS and state['n_test_wide_legs'] >= MIN_N; state['look_already_taken'] = os.path.exists(look)
def views(sub): return {'ask': L.gap(sub, sub.ask.values), 'mid': L.gap(sub, (sub.ask + sub.bid).values / 2), 'cap(c_frozen)': L.gap(sub, L.p_cap(sub, c)), 'bid': L.gap(sub, sub.bid.values)}
if state['conditions_met'] and not state['look_already_taken']:
    R = {'spec_sha256': P['spec_sha256'], 'frozen_c': c, 'taken_at': state['ts'], 'test_dates': okd, 'pooled': views(te), 'NBA': views(te[te.sport == 'NBA']), 'NHL': views(te[te.sport == 'NHL'])}
    cp = R['pooled']['cap(c_frozen)']; md = R['pooled']['mid']
    R['PASS'] = bool(abs(cp['gap_pp']) <= 3 and cp['n_legs'] >= MIN_N and cp['n_days'] >= MIN_DAYS); R['cap_closer_than_mid'] = bool(abs(cp['gap_pp']) < abs(md['gap_pp']))
    drop = te[(te.sport == 'NHL') & (te.side == 'yes')]; rest = te.drop(drop.index)
    R['V253a'] = dict(n_dropped=int(len(drop)), share_of_wide_shortfall=round(float((drop.y - drop.ask).sum() / (te.y - te.ask).sum()), 4), remaining_vs_ask=L.gap(rest, rest.ask.values), remaining_vs_cap=L.gap(rest, L.p_cap(rest, c)))
    cb = df[(df.sport == 'CBB') & df.wide & df.gdate.isin(okd)]
    R['V253b_CBB'] = {'ask': L.gap(cb, cb.ask.values), 'mid': L.gap(cb, (cb.ask + cb.bid).values / 2), 'cap(c_frozen)': L.gap(cb, L.p_cap(cb, c))} if len(cb) else 'no CBB wide test legs'
    R['not_included'] = 'rung-distance and model-p views on TEST need a follow-up run (new exp number)'
    json.dump(R, open(look, 'w'), indent=1, default=str); state['look_taken_now'] = True
with open(os.path.join(OUTDIR, 'exp194_ledger_log.jsonl'), 'a') as f: f.write(json.dumps(state, default=str) + '\n')
print(json.dumps({k: v for k, v in state.items() if k != 'game_dates_in_capture'}, default=str))

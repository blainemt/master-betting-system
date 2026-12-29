"""Exp 195 forward ledger V-253c (separate addendum ledger; exp194 ledger untouched). Frozen per-sport c (NBA, NHL) from Dec 3 only: exp195_FROZEN_PARAMS_V253c.json (SHA checked).
READ-ONLY on chalk_capture/data; writes only exp195_ledger_V253c_log.jsonl and (once) exp195_LOOK_V253c.json. Trigger = exp194's: >= 3 fully settled TEST game dates (>= 2026-12-04) and >= 500 pooled NBA+NHL wide legs. PASS = pooled |gap(p_cap_sport)| <= 3pp AND n>=500 AND days>=3."""
import sys, os, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import exp195_lib2 as H; L = H.L
SELF = '--selftest' in sys.argv; OD = H.outdir(SELF); TEST_MIN = '2026-12-02' if SELF else L.TEST_MIN; MIN_DAYS = 2 if SELF else 3; MIN_N = 500
fp = os.path.join(L.HERE, 'exp195_FROZEN_PARAMS_V253c.json'); sha = hashlib.sha256(open(fp, 'rb').read()).hexdigest(); assert sha in open(os.path.join(L.HERE, 'exp195_SHA256_scripts.txt')).read(), 'frozen params hash mismatch'
P = json.load(open(fp)); c = {'NBA': P['c_NBA'], 'NHL': P['c_NHL']}
df = L.load_legs(0.90); comp = L.settled_complete_dates(); okd = [d for d, v in comp.items() if d >= TEST_MIN and v['unsettled'] == 0]
W = df[df.sport.isin(['NBA', 'NHL']) & df.wide & df.gdate.isin(okd)].copy()
def pc(s): return np.concatenate([L.p_cap(s[s.sport == sp], c[sp]) for sp in ('NBA', 'NHL')]) if len(s) else np.array([])
state = dict(ts=H.now(), frozen_params_sha=sha[:16], c=c, capture_dates=comp, complete_test_dates=okd, n_test_days=int(W.gdate.nunique()), n_test_wide_legs=int(len(W)), by_date={d: int((W.gdate == d).sum()) for d in sorted(W.gdate.unique())}, selftest=SELF)
state['conditions_met'] = state['n_test_days'] >= MIN_DAYS and len(W) >= MIN_N; look = None
if state['conditions_met']:
    W = pd_sorted = W.sort_values('sport', key=lambda x: x.map({'NBA': 0, 'NHL': 1})); p = pc(W); mid = ((W.ask + W.bid) / 2).values
    pooled = L.gap(W, p); look = dict(spec_sha256=open(os.path.join(L.HERE, 'exp195_SHA256_spec.txt')).read().split()[0], taken_at=state['ts'], test_dates=okd, pooled_cap_sport=pooled, mid=L.gap(W, mid), pooled_c_exp194=L.gap(W, L.p_cap(W, P['exp194_c_pooled_read_only'])),
                                      NBA=L.gap(W[W.sport == 'NBA'], L.p_cap(W[W.sport == 'NBA'], c['NBA'])), NHL=L.gap(W[W.sport == 'NHL'], L.p_cap(W[W.sport == 'NHL'], c['NHL'])), PASS=bool(abs(pooled['gap_pp']) <= 3 and pooled['n_legs'] >= 500 and pooled['n_days'] >= 3), selftest=SELF)
H.finish('V253c', state, OD, look)

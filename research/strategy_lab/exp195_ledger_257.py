"""Exp 195 forward ledger IDEA-257 (CBB wide SPREAD/TOTAL). READ-ONLY on chalk_capture/data; writes only exp195_ledger_257_log.jsonl and (once) exp195_LOOK_257.json.
Rule: CBB mtype SPREAD/TOTAL, report-rule leg (nearest hto 5, settled) at ask >= .88 (capture floor; .80 is not capturable). wide >.05, tight <=.02. D = (wide hit-ask) - (tight hit-ask) in pp.
ONE look when >= 5 TEST game dates (>= 2026-12-04, fully settled) carry wide legs and pooled wide n >= 300. PASS = |D| <= 3pp."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exp195_lib2 as H; L = H.L
SELF = '--selftest' in sys.argv; OD = H.outdir(SELF); TEST_MIN = '2026-12-02' if SELF else L.TEST_MIN; MIN_DAYS = 2 if SELF else 5; MIN_N = 100 if SELF else 300
df = L.load_legs(0.88); comp = L.settled_complete_dates(); okd = [d for d, v in comp.items() if d >= TEST_MIN and v['unsettled'] == 0]
cb = df[(df.sport == 'CBB') & df.mtype.isin(['SPREAD', 'TOTAL']) & df.gdate.isin(okd)]; W = cb[cb.wide]; T = cb[cb.tight]
state = dict(ts=H.now(), capture_dates=comp, complete_test_dates=okd, n_test_days_with_wide=int(W.gdate.nunique()), n_test_wide_legs=int(len(W)), n_test_tight_legs=int(len(T)), by_date_wide={d: int((W.gdate == d).sum()) for d in sorted(W.gdate.unique())}, selftest=SELF)
state['conditions_met'] = state['n_test_days_with_wide'] >= MIN_DAYS and len(W) >= MIN_N; look = None
if state['conditions_met']:
    r = H.dgap(W, T); look = dict(spec_sha256=open(os.path.join(L.HERE, 'exp195_SHA256_spec.txt')).read().split()[0], taken_at=state['ts'], test_dates=okd, result=r, PASS=bool(abs(r['D_wide_minus_tight_pp']) <= 3 and len(W) >= 300 and W.gdate.nunique() >= 5), by_mtype={mt: H.dgap(W[W.mtype == mt], T[T.mtype == mt]) for mt in ('SPREAD', 'TOTAL') if len(W[W.mtype == mt]) > 5 and len(T[T.mtype == mt]) > 5}, selftest=SELF)
H.finish('257', state, OD, look)

"""Exp 195 forward ledger IDEA-255 / V-255a. READ-ONLY on chalk_capture/data and data/predictions; writes only exp195_ledger_255_log.jsonl and (once) exp195_LOOK_255.json.
Rule (frozen in the spec exp195_SPEC_exploratory.md): NBA PROP wide (>.05) legs, report-rule leg (nearest hto 5, ask>=.90, settled), p_model from the latest forecast issuance generated strictly before the snapshot fetch_ts, p_model>=.80.
ONE look when TEST game dates (>= 2026-12-04, fully settled) number >= 3 and pooled wide legs n >= 300. PASS = lower 95% CI bound of (hit - p_model) > -2pp. V-255a (tight, p>=.80) reported at the same look."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exp195_lib2 as H; L = H.L
SELF = '--selftest' in sys.argv; OD = H.outdir(SELF); TEST_MIN = '2026-12-02' if SELF else L.TEST_MIN; MIN_DAYS = 2 if SELF else 3; MIN_N = 100 if SELF else 300
df = L.load_legs(0.90); comp = L.settled_complete_dates(); okd = [d for d, v in comp.items() if d >= TEST_MIN and v['unsettled'] == 0]
nb = df[(df.sport == 'NBA') & (df.mtype == 'PROP') & df.gdate.isin(okd)].copy(); res = [L.p_model(r, True) for r in nb.itertuples()]; nb['p'] = [x[0] for x in res]; nb['why'] = [x[1] for x in res]
W = nb[nb.wide & (nb.p >= .8)]; T = nb[nb.tight & (nb.p >= .8)]
state = dict(ts=H.now(), capture_dates=comp, complete_test_dates=okd, n_test_days=int(W.gdate.nunique()), n_test_wide_p80_legs=int(len(W)), n_test_tight_p80_legs=int(len(T)), by_date_wide={d: int((W.gdate == d).sum()) for d in sorted(W.gdate.unique())}, p_status=dict(nb.why.value_counts()), selftest=SELF)
state['conditions_met'] = state['n_test_days'] >= MIN_DAYS and len(W) >= MIN_N; look = None
if state['conditions_met']:
    g = L.gap(W, W.p.values); g['gap_vs_ask_pp'] = L.gap(W, W.ask.values).get('gap_pp')
    look = dict(spec_sha256=open(os.path.join(L.HERE, 'exp195_SHA256_spec.txt')).read().split()[0], taken_at=state['ts'], test_dates=okd, IDEA255_wide=g, PASS=bool(g['CI95'][0] is not None and g['CI95'][0] > -2 and g['n_legs'] >= 300 and g['n_days'] >= 3), V255a_tight=(L.gap(T, T.p.values) if len(T) else 'none'), selftest=SELF)
H.finish('255', state, OD, look)

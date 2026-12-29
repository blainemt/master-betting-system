"""Exp 186 Part C2 (post-hoc, labelled): do cal_cap p's on NHL NO legs already sit below ask by the scout-173 gap? Avoids double counting V-217b. Read-only."""
import sys, json, numpy as np
sys.path.insert(0, '/workspace/master-betting/research/strategy_lab')
import exp186_lib as L
out = {}
for nt in ('2026-12-02', '2026-12-03'):
    P = L.Pool(nt); ix = [i for i in range(P.n) if P.fam[i] == 'NHL' and P.L[i][1] == 'no' and P.L[i][0].startswith('KXNHL')]
    d = [(float(P.ask[i]), float(P.cu[i]), float(P.p['cal_cap'][i])) for i in ix]
    ask = np.array([a for a, _, _ in d]); cu = np.array([c for _, c, _ in d]); cc = np.array([c for _, _, c in d])
    el = cu >= .80
    out[nt] = dict(n_nhl_no_pool=len(ix), n_eligible=int(el.sum()), mean_ask_eligible=round(float(ask[el].mean()), 4), mean_cal_use_eligible=round(float(cu[el].mean()), 4), mean_ask_minus_calcap_eligible=round(float((ask[el] - cc[el]).mean()), 4), mean_ask_minus_cal_use_eligible=round(float((ask[el] - cu[el]).mean()), 4), share_cal_below_ask=round(float((cu[el] < ask[el]).mean()), 3))
print(json.dumps(out, indent=1)); json.dump(out, open('/workspace/master-betting/research/strategy_lab/exp186_partC2_overlap_results.json', 'w'), indent=1)

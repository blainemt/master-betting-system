"""Freeze (preregister) each term's coefficients, fit on ALL settled rows through 2026-12-07 (PT game date).
Forward/shadow scoring uses ONLY games after the freeze commit (2026-12-08 onward)."""
import json, numpy as np, pandas as pd
from p2_core import fit
from p3_terms import TERMS
from p3_data import DATA
D = '/workspace/master-betting/research/matchup_features'
out = {}
for term, fn in DATA.items():
    x = fn(); x = x[x.pt_date <= '2026-12-07']
    X = TERMS[term](x); cols = list(X.columns)
    A = np.column_stack([np.ones(len(x)), x.lp.values] + [X[c].values.astype(float) for c in cols])
    w = fit(A, x.y.values.astype(float)); wb = fit(A[:, :2], x.y.values.astype(float))
    out[term] = dict(params=dict(zip(['icpt', 'logit_model'] + cols, [float(v) for v in w])),
                     b1_params=dict(icpt=float(wb[0]), logit_model=float(wb[1])), n_fit=int(len(x)), fit_dates=[x.pt_date.min(), x.pt_date.max()])
    print(term, out[term])
json.dump(out, open(f'{D}/phase3_frozen_terms.json', 'w'), indent=1)

"""Exp 195 V-253c freeze: separate NBA and NHL c fitted on Dec 3 (game date) wide legs only (Exp 194 leg rule, ask >= .90). Writes exp195_FROZEN_PARAMS_V253c.json (hash it before any test date exists)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import exp195_lib as L
import exp194_lib as L0
df = L.load_legs(0.90); tr = df[df.sport.isin(['NBA', 'NHL']) & df.wide & (df.gdate == '2026-12-03')]; out = {'spec_sha256': open(os.path.join(L.HERE, 'exp195_SHA256_spec.txt')).read().split()[0], 'fit_date': '2026-12-03', 'wide_threshold': 0.05, 'ask_min': 0.90, 'hours_to_occ_target': 5.0, 'bootstrap': dict(B=L.B, seed=L.SEED)}
for sp in ('NBA', 'NHL'):
    s = tr[tr.sport == sp]; out[f'c_{sp}'] = L.fit_c(s); out[f'c_{sp}_CI95'] = L0.boot_c(s); out[f'fit_n_{sp}'] = int(len(s)); out[f'fit_games_{sp}'] = int(s.game.nunique())
out['exp194_c_pooled_read_only'] = json.load(open(os.path.join(L.HERE, 'exp194_FROZEN_PARAMS.json')))['c_pooled']
out['rule'] = 'p_cap_s = clip(bid + c_s*(ask-bid), 0, 1) per sport s; PASS = pooled NBA+NHL wide TEST legs |mean(y-p_cap_s)| <= 3pp AND n>=500 AND n_test_days>=3 (game dates >= 2026-12-04 fully settled); one look'
json.dump(out, open(os.path.join(L.HERE, 'exp195_FROZEN_PARAMS_V253c.json'), 'w'), indent=1); print(json.dumps(out, indent=1))

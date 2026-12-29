"""Exp 195 ledger helpers (shared by the forward ledgers). Read-only on capture; each ledger writes only its own state/look files."""
import os, sys, json, hashlib, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import exp195_lib as L
def dgap(w, t):
    gw = L.gap(w, w.ask.values); gt = L.gap(t, t.ask.values); allg = pd.concat([w.assign(g=1), t.assign(g=0)])
    tb = pd.DataFrame(dict(game=allg.game.values, a=np.where(allg.g == 1, allg.y - allg.ask, 0.0), b=np.where(allg.g == 0, allg.y - allg.ask, 0.0), nw=(allg.g == 1).astype(float).values, nt=(allg.g == 0).astype(float).values)).groupby('game').sum().values
    pt = tb[:, 0].sum() / tb[:, 2].sum() - tb[:, 1].sum() / tb[:, 3].sum(); rng = np.random.default_rng(L.SEED); ix = rng.integers(0, len(tb), size=(L.B, len(tb))); s = tb[ix]; ok = (s[:, :, 2].sum(1) > 0) & (s[:, :, 3].sum(1) > 0)
    d = s[:, :, 0].sum(1)[ok] / s[:, :, 2].sum(1)[ok] - s[:, :, 1].sum(1)[ok] / s[:, :, 3].sum(1)[ok]
    return dict(wide=gw, tight=gt, D_wide_minus_tight_pp=round(pt * 100, 2), D_CI95=[round(float(np.percentile(d, 2.5)) * 100, 2), round(float(np.percentile(d, 97.5)) * 100, 2)])
def outdir(selftest):
    d = '/tmp/exp195_selftest' if selftest else L.HERE; os.makedirs(d, exist_ok=True); return d
def finish(name, state, outdir_, look_obj=None):
    lk = os.path.join(outdir_, f'exp195_LOOK_{name}.json'); state['look_already_taken'] = os.path.exists(lk)
    if look_obj is not None and state['conditions_met'] and not state['look_already_taken']:
        json.dump(look_obj, open(lk, 'w'), indent=1, default=str); state['look_taken_now'] = True
    with open(os.path.join(outdir_, f'exp195_ledger_{name}_log.jsonl'), 'a') as f: f.write(json.dumps(state, default=str) + '\n')
    print(json.dumps({k: v for k, v in state.items() if k != 'capture_dates'}, default=str))
def now(): return datetime.datetime.now().astimezone().isoformat(timespec='seconds')

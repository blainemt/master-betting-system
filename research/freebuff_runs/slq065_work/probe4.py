#!/usr/bin/env python3
"""SLQ-065 probe 4: time FBQ-568 event builders + one joint count-head fit (read-only)."""
from __future__ import annotations
import importlib.util, time
from pathlib import Path
import numpy as np

T0 = time.time()
HERE = Path("/workspace/master-betting/research/freebuff_runs")


def log(m):
    print(f"[probe4 {time.time()-T0:7.1f}s] {m}", flush=True)


spec = importlib.util.spec_from_file_location(
    "fbq568_p4", str(HERE / "fbq568_ml_discrete_count_hurdle_kelly_low_count_props.py"))
fbq = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fbq)
log("import fbq568")

creative = fbq.load_creative_tables()
log("creative loaded")
ev = fbq.build_lowcount_events()
log(f"events rows={len(ev):,} groups={ev.group.value_counts().to_dict()} "
    f"seasons={ev.season_label.value_counts().to_dict()} dates={ev.date.nunique()}")

mkt, full, disp_mkt, disp_full = fbq.choose_features(ev)
log(f"mkt_feats={len(mkt)} full={len(full)} disp_mkt={len(disp_mkt)}")

fold = fbq.FOLDS[0]
log(f"FOLDS={[ (f['name'], f['train'], f['test']) for f in fbq.FOLDS ]}")
ev_tr = ev[ev["season_label"].astype(str).isin(fold["train"])].reset_index(drop=True).copy()
ev_te = ev[ev["season_label"].astype(str) == fold["test"]].reset_index(drop=True).copy()
ev_tr["ev_idx"] = np.arange(len(ev_tr))
log(f"train={len(ev_tr):,} test={len(ev_te):,}")

t1 = time.time()
sides_tr = fbq.make_sides(ev_tr)
log(f"sides={len(sides_tr):,} in {time.time()-t1:.1f}s")

t2 = time.time()
store = fbq.fit_joint(ev_tr, None, mkt, disp_mkt, "NB2", "BCE", 12345,
                      joint_binary=False, max_iter=25)
log(f"count-only NB2 fit {time.time()-t2:.1f}s nll={store['meta']['train_count_nll']}")

t3 = time.time()
store2 = fbq.fit_joint(ev_tr, sides_tr, mkt, disp_mkt, "HURDLE", "BCE", 12345,
                       joint_binary=True, max_iter=25)
log(f"joint HURDLE fit {time.time()-t3:.1f}s meta={store2['meta']}")

t4 = time.time()
p = fbq.predict_count_prob(store2, ev_te, 1.5)
log(f"predict {time.time()-t4:.1f}s mean_surv1.5={p.mean():.4f}")
y = ev_te["y_yes"].to_numpy(float)
mask = np.isfinite(y)
log(f"brier vs realized={float(np.mean((p[mask]-y[mask])**2)):.5f} base_mkt={float(np.mean((ev_te['p_yes_mkt'].to_numpy(float)[mask]-y[mask])**2)):.5f}")

t5 = time.time()
ps = fbq.predict_side_probs(store2, ev_te, ev_idx=np.arange(len(ev_te)))
log(f"predict_side_probs {time.time()-t5:.1f}s mean={ps[0].mean():.4f}")
log("done")

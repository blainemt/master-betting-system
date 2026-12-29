
p='run_gpu_batch.py'
s=open(p).read()

sweep = '''
# ----------------------------------------------------------------------------- hyperparameter sweep
XGB_GRID = [
    dict(max_depth=d, learning_rate=lr, min_child_weight=mcw, subsample=ss, colsample_bytree=cs, reg_lambda=rl)
    for d in (4, 6, 8)
    for lr in (0.02, 0.05)
    for mcw in (5, 20, 80)
    for (ss, cs) in ((0.8, 0.8), (0.7, 0.6))
    for rl in (1.0, 5.0)
]  # 72 configs
LGB_GRID = [
    dict(num_leaves=nl, learning_rate=lr, min_child_samples=mcs, colsample_bytree=cs, reg_lambda=rl)
    for nl in (31, 63, 127)
    for lr in (0.02, 0.05)
    for mcs in (50, 200)
    for cs in (0.6, 0.9)
    for rl in (1.0, 5.0)
]  # 48 configs
CAT_GRID = [
    dict(depth=d, learning_rate=lr, l2_leaf_reg=l2)
    for d in (6, 7, 8, 9)
    for lr in (0.03, 0.06)
    for l2 in (3, 7, 12)
]  # 24 configs

def sweep_xgb(Xtr, ytr, Xva, yva, gpu, grid):
    import xgboost as xgb
    rows, best = [], None
    for i, g in enumerate(grid):
        params = dict(n_estimators=4000, objective="binary:logistic", eval_metric="logloss", tree_method="hist",
                      early_stopping_rounds=120, n_jobs=8, **g)
        if gpu:
            params["device"] = "cuda"
        m = xgb.XGBClassifier(**params)
        m.fit(Xtr, ytr, eval_set=[(Xva, yva)], verbose=False)
        pv = m.predict_proba(Xva)[:, 1]
        ll = logloss(yva, pv)
        rows.append({"model": "xgb", "cfg": i, **g, "best_iter": int(m.best_iteration), "val_logloss": round(ll, 6),
                     "val_brier": round(brier(yva, pv), 6)})
        if best is None or ll < best[0]:
            best = (ll, m, i, int(m.best_iteration))
    return best, rows

def sweep_lgb(Xtr, ytr, Xva, yva, gpu, grid):
    import lightgbm as lgb
    rows, best = [], None
    dev_used = None
    for i, g in enumerate(grid):
        base = dict(n_estimators=4000, subsample=0.8, subsample_freq=1, n_jobs=8, verbose=-1, **g)
        order = ([dev_used] if dev_used else ((["cuda", "gpu"] if gpu else []) + ["cpu"]))
        m = None
        for dev in order:
            try:
                mm = lgb.LGBMClassifier(device_type=dev, **base)
                mm.fit(Xtr, ytr, eval_set=[(Xva, yva)], eval_metric="binary_logloss",
                       callbacks=[lgb.early_stopping(120, verbose=False)])
                m, dev_used = mm, dev
                break
            except Exception:
                continue
        if m is None:
            continue
        pv = m.predict_proba(Xva)[:, 1]
        ll = logloss(yva, pv)
        rows.append({"model": "lgbm", "cfg": i, **g, "device": dev_used, "best_iter": int(m.best_iteration_ or 0),
                     "val_logloss": round(ll, 6), "val_brier": round(brier(yva, pv), 6)})
        if best is None or ll < best[0]:
            best = (ll, m, i, int(m.best_iteration_ or 0))
    return best, rows, dev_used

def sweep_cat(Xtr, ytr, Xva, yva, gpu, grid):
    from catboost import CatBoostClassifier
    rows, best = [], None
    use_gpu = gpu
    for i, g in enumerate(grid):
        params = dict(iterations=4000, loss_function="Logloss", od_type="Iter", od_wait=120, verbose=False,
                      allow_writing_files=False, **g)
        if use_gpu:
            params.update(task_type="GPU", devices="0")
        try:
            m = CatBoostClassifier(**params).fit(Xtr.fillna(-999), ytr, eval_set=(Xva.fillna(-999), yva))
        except Exception:
            use_gpu = False
            params.pop("task_type", None); params.pop("devices", None)
            m = CatBoostClassifier(**params).fit(Xtr.fillna(-999), ytr, eval_set=(Xva.fillna(-999), yva))
        pv = m.predict_proba(Xva.fillna(-999))[:, 1]
        ll = logloss(yva, pv)
        rows.append({"model": "catboost", "cfg": i, **g, "device": "GPU" if use_gpu else "CPU",
                     "best_iter": int(m.get_best_iteration() or 0), "val_logloss": round(ll, 6), "val_brier": round(brier(yva, pv), 6)})
        if best is None or ll < best[0]:
            best = (ll, m, i, int(m.get_best_iteration() or 0))
    return best, rows, ("GPU" if use_gpu else "CPU")
'''
s = s.replace("# ----------------------------------------------------------------------------- part A", sweep + "\n# ----------------------------------------------------------------------------- part A", 1)

old = '''    folds = [
        ("F1", "2025-07-01", "2025-11-01"),
        ("F2", "2025-11-01", "2026-01-15"),
        ("F3", "2026-01-15", "2026-04-30"),
    ]'''
new = '''    if monthly:
        # monthly expanding walk-forward: test month m, train on everything before m
        starts = pd.date_range("2025-05-01", "2026-04-01", freq="MS")
        folds = [(f"M{d.strftime('%Y%m')}", str(d.date()), str((d + pd.offsets.MonthBegin(1)).date())) for d in starts]
    else:
        folds = [
            ("F1", "2025-07-01", "2025-11-01"),
            ("F2", "2025-11-01", "2026-01-15"),
            ("F3", "2026-01-15", "2026-04-30"),
        ]'''
assert old in s
s = s.replace(old, new)
s = s.replace("def part_a(df, feat, outdir, gpu, device):", "def part_a(df, feat, outdir, gpu, device, sweep=False, monthly=False):")

old = '''        t = time.time(); mx, bi = fit_xgb(Xtr, ytr, Xva, yva, gpu); log(f"  xgb best_iter {bi} in {time.time()-t:.1f}s")'''
new = '''        sweep_rows = []
        if sweep:
            t = time.time(); (bll, mx, bcfg, bi), rows = sweep_xgb(Xtr, ytr, Xva, yva, gpu, XGB_GRID); sweep_rows += rows
            log(f"  xgb sweep {len(rows)} cfgs best cfg {bcfg} val_ll {bll:.5f} iter {bi} in {time.time()-t:.1f}s")
        else:
            t = time.time(); mx, bi = fit_xgb(Xtr, ytr, Xva, yva, gpu); log(f"  xgb best_iter {bi} in {time.time()-t:.1f}s")'''
assert old in s; s = s.replace(old, new)
old = '''        t = time.time(); ml, dev = fit_lgb(Xtr, ytr, Xva, yva, gpu); log(f"  lgbm device {dev} best_iter {ml.best_iteration_} in {time.time()-t:.1f}s")'''
new = '''        if sweep:
            t = time.time(); (bll, ml, bcfg, _), rows, dev = sweep_lgb(Xtr, ytr, Xva, yva, gpu, LGB_GRID); sweep_rows += rows
            log(f"  lgbm sweep {len(rows)} cfgs device {dev} best cfg {bcfg} val_ll {bll:.5f} in {time.time()-t:.1f}s")
        else:
            t = time.time(); ml, dev = fit_lgb(Xtr, ytr, Xva, yva, gpu); log(f"  lgbm device {dev} best_iter {ml.best_iteration_} in {time.time()-t:.1f}s")'''
assert old in s; s = s.replace(old, new)
old = '''        t = time.time(); mc, cdev = fit_cat(Xtr, ytr, Xva, yva, gpu); log(f"  catboost {cdev} best_iter {mc.get_best_iteration()} in {time.time()-t:.1f}s")'''
new = '''        if sweep:
            t = time.time(); (bll, mc, bcfg, _), rows, cdev = sweep_cat(Xtr, ytr, Xva, yva, gpu, CAT_GRID); sweep_rows += rows
            log(f"  catboost sweep {len(rows)} cfgs {cdev} best cfg {bcfg} val_ll {bll:.5f} in {time.time()-t:.1f}s")
        else:
            t = time.time(); mc, cdev = fit_cat(Xtr, ytr, Xva, yva, gpu); log(f"  catboost {cdev} best_iter {mc.get_best_iteration()} in {time.time()-t:.1f}s")
        if sweep_rows:
            for rr in sweep_rows:
                rr["fold"] = name
            ALL_SWEEP.extend(sweep_rows)'''
assert old in s; s = s.replace(old, new)

s = s.replace("        qn = QuantileNet(device)", "        qn = QuantileNet(device, epochs_q=24 if sweep else 12, epochs_h=20 if sweep else 10)")

s = s.replace("CORE = [", "ALL_SWEEP = []\nCORE = [", 1)
s = s.replace('    ap.add_argument("--cpu", action="store_true")', '    ap.add_argument("--cpu", action="store_true")\n    ap.add_argument("--sweep", action="store_true", help="full hyperparameter sweep (72 XGB + 48 LGBM + 24 CatBoost configs per fold)")\n    ap.add_argument("--monthly", action="store_true", help="monthly expanding walk-forward folds (May 2025 - Apr 2026)")')
s = s.replace("oos, info = part_a(df, feat, a.out, gpu, device)", "oos, info = part_a(df, feat, a.out, gpu, device, sweep=a.sweep, monthly=a.monthly)\n    if ALL_SWEEP:\n        pd.DataFrame(ALL_SWEEP).to_csv(os.path.join(a.out, \"hyperparameter_sweep.csv\"), index=False)")
s = s.replace('"oos_rows": int(len(oos))}', '"oos_rows": int(len(oos)), "sweep": bool(a.sweep), "monthly": bool(a.monthly), "sweep_fits": len(ALL_SWEEP)}')
open(p,'w').write(s)
print("patched")

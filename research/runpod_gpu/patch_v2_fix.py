#!/usr/bin/env python3
"""Apply surgical bugfixes + fold checkpointing/resume to run_gpu_batch.py."""
import pathlib, sys

p = pathlib.Path(sys.argv[1])
src = p.read_text()

replacements = [
    # 1. Add QuantileNet.load_state classmethod
    (
        '''    def state(self):
        return {"qnet": self.qnet.state_dict(), "hnet": self.hnet.state_dict(), "med": self.med, "mu": self.mu, "sd": self.sd, "qs": self.QS}''',
        '''    def state(self):
        return {"qnet": self.qnet.state_dict(), "hnet": self.hnet.state_dict(), "med": self.med, "mu": self.mu, "sd": self.sd, "qs": self.QS}

    @classmethod
    def from_state(cls, state, device, d_in):
        obj = cls(device)
        obj.med = state["med"]; obj.mu = state["mu"]; obj.sd = state["sd"]
        obj.qnet = obj._mlp(d_in, len(cls.QS))
        obj.qnet.load_state_dict(state["qnet"])
        obj.hnet = obj._mlp(d_in + len(cls.QS) + 5, 1, width=256)
        obj.hnet.load_state_dict(state["hnet"])
        obj.qnet.eval(); obj.hnet.eval()
        return obj''',
    ),
    # 2. Skip unsupported LightGBM 'cuda' build to avoid fatal stderr spam
    (
        '''        order = ([dev_used] if dev_used else ((["cuda", "gpu"] if gpu else []) + ["cpu"]))''',
        '''        order = ([dev_used] if dev_used else ((["gpu"] if gpu else []) + ["cpu"]))''',
    ),
    # 3. Fix iso_e.predict bug + add per-fold checkpointing & model reload
    (
        '''        sweep_rows = []
        if sweep:
            t = time.time(); (bll, mx, bcfg, bi), rows = sweep_xgb(Xtr, ytr, Xva, yva, gpu, XGB_GRID); sweep_rows += rows
            log(f"  xgb sweep {len(rows)} cfgs best cfg {bcfg} val_ll {bll:.5f} iter {bi} in {time.time()-t:.1f}s")
        else:
            t = time.time(); mx, bi = fit_xgb(Xtr, ytr, Xva, yva, gpu); log(f"  xgb best_iter {bi} in {time.time()-t:.1f}s")
        preds_va["xgb"] = mx.predict_proba(Xva)[:, 1]; preds_te["xgb"] = mx.predict_proba(Xte)[:, 1]
        mx.save_model(os.path.join(outdir, f"xgb_{name}.json"))
        if sweep:
            t = time.time(); (bll, ml, bcfg, _), rows, dev = sweep_lgb(Xtr, ytr, Xva, yva, gpu, LGB_GRID); sweep_rows += rows
            log(f"  lgbm sweep {len(rows)} cfgs device {dev} best cfg {bcfg} val_ll {bll:.5f} in {time.time()-t:.1f}s")
        else:
            t = time.time(); ml, dev = fit_lgb(Xtr, ytr, Xva, yva, gpu); log(f"  lgbm device {dev} best_iter {ml.best_iteration_} in {time.time()-t:.1f}s")
        preds_va["lgbm"] = ml.predict_proba(Xva)[:, 1]; preds_te["lgbm"] = ml.predict_proba(Xte)[:, 1]
        ml.booster_.save_model(os.path.join(outdir, f"lgbm_{name}.txt"))
        if sweep:
            t = time.time(); (bll, mc, bcfg, _), rows, cdev = sweep_cat(Xtr, ytr, Xva, yva, gpu, CAT_GRID); sweep_rows += rows
            log(f"  catboost sweep {len(rows)} cfgs {cdev} best cfg {bcfg} val_ll {bll:.5f} in {time.time()-t:.1f}s")
        else:
            t = time.time(); mc, cdev = fit_cat(Xtr, ytr, Xva, yva, gpu); log(f"  catboost {cdev} best_iter {mc.get_best_iteration()} in {time.time()-t:.1f}s")
        if sweep_rows:
            for rr in sweep_rows:
                rr["fold"] = name
            ALL_SWEEP.extend(sweep_rows)
        preds_va["catboost"] = mc.predict_proba(Xva.fillna(-999))[:, 1]; preds_te["catboost"] = mc.predict_proba(Xte.fillna(-999))[:, 1]
        mc.save_model(os.path.join(outdir, f"catboost_{name}.cbm"))
        t = time.time()
        qn = QuantileNet(device, epochs_q=24 if sweep else 12, epochs_h=20 if sweep else 10)
        prop_tr = tr.market.isin(PROP_MARKETS).values & np.isfinite(tr.actual.values.astype(float))
        qn.set_eval_context(va.line.values, va.is_yes.values, va.market.isin(PROP_MARKETS).values)
        qn.fit(Xtr.values, ytr, tr.actual.values.astype(float), prop_tr, tr.line.values, tr.is_yes.values, Xva.values, yva)
        preds_va["qnet"] = qn.predict(Xva.values, va.line.values, va.is_yes.values, va.market.isin(PROP_MARKETS).values)
        preds_te["qnet"] = qn.predict(Xte.values, test.line.values, test.is_yes.values, test.market.isin(PROP_MARKETS).values)
        torch.save(qn.state(), os.path.join(outdir, f"qnet_{name}.pt"))
        log(f"  quantile net trained in {time.time()-t:.1f}s")
        # stacked ensemble: logistic stack on validation predictions (incl. market)
        from sklearn.linear_model import LogisticRegression
        members = ["market_ask", "xgb", "lgbm", "catboost", "qnet"]
        def lg(p): p = _clip(p); return np.log(p / (1 - p))
        Sva = np.column_stack([lg(preds_va[m]) for m in members]); Ste = np.column_stack([lg(preds_te[m]) for m in members])
        st = LogisticRegression(C=1.0, max_iter=2000).fit(Sva, yva)
        preds_va["ensemble"] = st.predict_proba(Sva)[:, 1]; preds_te["ensemble"] = st.predict_proba(Ste)[:, 1]
        # ensemble recalibrated with isotonic on validation
        iso_e = fit_iso(preds_va["ensemble"], yva)
        preds_te["ensemble_iso"] = iso_e(preds_te["ensemble"])
        model_info[name] = {"xgb_best_iter": bi, "lgbm_device": dev, "lgbm_best_iter": int(ml.best_iteration_ or 0),
                            "catboost_device": cdev, "stack_members": members,
                            "stack_coef": dict(zip(members, [round(float(c), 4) for c in st.coef_[0]])),
                            "stack_intercept": round(float(st.intercept_[0]), 4),
                            "train_rows": int(len(tr)), "val_rows": int(len(va)), "test_rows": int(len(test)),
                            "test_window": [str(t0.date()), str((t1 - pd.Timedelta(days=1)).date())]}
        o = test[["sport", "season", "date", "gid", "player_key", "market", "side", "line", "alt_dist", "ask", "fair", "hit",
                  "f_mean", "f_sd", "is_yes"]].copy()
        o["fold"] = name
        for k, v in preds_te.items():
            o["p_" + k] = np.asarray(v, dtype=np.float32)
        oos.append(o)''',
        '''        oos_path = os.path.join(outdir, f"oos_{name}.parquet")
        info_path = os.path.join(outdir, f"info_{name}.json")
        sweep_path = os.path.join(outdir, f"sweep_{name}.csv")
        if os.path.exists(oos_path) and os.path.exists(info_path):
            log(f"  {name}: resuming from checkpoint {oos_path}")
            oos.append(pd.read_parquet(oos_path))
            model_info[name] = json.load(open(info_path))
            if os.path.exists(sweep_path):
                ALL_SWEEP.extend(pd.read_csv(sweep_path).to_dict("records"))
            continue
        xgb_p = os.path.join(outdir, f"xgb_{name}.json")
        lgb_p = os.path.join(outdir, f"lgbm_{name}.txt")
        cat_p = os.path.join(outdir, f"catboost_{name}.cbm")
        qnet_p = os.path.join(outdir, f"qnet_{name}.pt")
        sweep_rows = []
        if os.path.exists(xgb_p):
            import xgboost as xgb
            mx = xgb.XGBClassifier(); mx.load_model(xgb_p); bi = int(getattr(mx, "best_iteration", -1) or -1)
            log(f"  xgb loaded cached {xgb_p}")
        elif sweep:
            t = time.time(); (bll, mx, bcfg, bi), rows = sweep_xgb(Xtr, ytr, Xva, yva, gpu, XGB_GRID); sweep_rows += rows
            log(f"  xgb sweep {len(rows)} cfgs best cfg {bcfg} val_ll {bll:.5f} iter {bi} in {time.time()-t:.1f}s")
            mx.save_model(xgb_p)
        else:
            t = time.time(); mx, bi = fit_xgb(Xtr, ytr, Xva, yva, gpu); log(f"  xgb best_iter {bi} in {time.time()-t:.1f}s")
            mx.save_model(xgb_p)
        preds_va["xgb"] = mx.predict_proba(Xva)[:, 1]; preds_te["xgb"] = mx.predict_proba(Xte)[:, 1]
        if os.path.exists(lgb_p):
            import lightgbm as lgb
            bl = lgb.Booster(model_file=lgb_p); dev = "cached"; lgb_bi = int(bl.best_iteration or 0)
            preds_va["lgbm"] = bl.predict(Xva); preds_te["lgbm"] = bl.predict(Xte)
            log(f"  lgbm loaded cached {lgb_p}")
        else:
            if sweep:
                t = time.time(); (bll, ml, bcfg, _), rows, dev = sweep_lgb(Xtr, ytr, Xva, yva, gpu, LGB_GRID); sweep_rows += rows
                log(f"  lgbm sweep {len(rows)} cfgs device {dev} best cfg {bcfg} val_ll {bll:.5f} in {time.time()-t:.1f}s")
            else:
                t = time.time(); ml, dev = fit_lgb(Xtr, ytr, Xva, yva, gpu); log(f"  lgbm device {dev} best_iter {ml.best_iteration_} in {time.time()-t:.1f}s")
            preds_va["lgbm"] = ml.predict_proba(Xva)[:, 1]; preds_te["lgbm"] = ml.predict_proba(Xte)[:, 1]
            lgb_bi = int(ml.best_iteration_ or 0)
            ml.booster_.save_model(lgb_p)
        if os.path.exists(cat_p):
            from catboost import CatBoostClassifier
            mc = CatBoostClassifier(); mc.load_model(cat_p); cdev = "cached"
            log(f"  catboost loaded cached {cat_p}")
        else:
            if sweep:
                t = time.time(); (bll, mc, bcfg, _), rows, cdev = sweep_cat(Xtr, ytr, Xva, yva, gpu, CAT_GRID); sweep_rows += rows
                log(f"  catboost sweep {len(rows)} cfgs {cdev} best cfg {bcfg} val_ll {bll:.5f} in {time.time()-t:.1f}s")
            else:
                t = time.time(); mc, cdev = fit_cat(Xtr, ytr, Xva, yva, gpu); log(f"  catboost {cdev} best_iter {mc.get_best_iteration()} in {time.time()-t:.1f}s")
            mc.save_model(cat_p)
        if sweep_rows:
            for rr in sweep_rows:
                rr["fold"] = name
            ALL_SWEEP.extend(sweep_rows)
            pd.DataFrame(sweep_rows).to_csv(sweep_path, index=False)
        preds_va["catboost"] = mc.predict_proba(Xva.fillna(-999))[:, 1]; preds_te["catboost"] = mc.predict_proba(Xte.fillna(-999))[:, 1]
        if os.path.exists(qnet_p):
            st_q = torch.load(qnet_p, map_location=device, weights_only=False)
            qn = QuantileNet.from_state(st_q, device, Xtr.shape[1])
            log(f"  quantile net loaded cached {qnet_p}")
        else:
            t = time.time()
            qn = QuantileNet(device, epochs_q=24 if sweep else 12, epochs_h=20 if sweep else 10)
            prop_tr = tr.market.isin(PROP_MARKETS).values & np.isfinite(tr.actual.values.astype(float))
            qn.set_eval_context(va.line.values, va.is_yes.values, va.market.isin(PROP_MARKETS).values)
            qn.fit(Xtr.values, ytr, tr.actual.values.astype(float), prop_tr, tr.line.values, tr.is_yes.values, Xva.values, yva)
            torch.save(qn.state(), qnet_p)
            log(f"  quantile net trained in {time.time()-t:.1f}s")
        preds_va["qnet"] = qn.predict(Xva.values, va.line.values, va.is_yes.values, va.market.isin(PROP_MARKETS).values)
        preds_te["qnet"] = qn.predict(Xte.values, test.line.values, test.is_yes.values, test.market.isin(PROP_MARKETS).values)
        # stacked ensemble: logistic stack on validation predictions (incl. market)
        from sklearn.linear_model import LogisticRegression
        members = ["market_ask", "xgb", "lgbm", "catboost", "qnet"]
        def lg(p): p = _clip(p); return np.log(p / (1 - p))
        Sva = np.column_stack([lg(preds_va[m]) for m in members]); Ste = np.column_stack([lg(preds_te[m]) for m in members])
        st = LogisticRegression(C=1.0, max_iter=2000).fit(Sva, yva)
        preds_va["ensemble"] = st.predict_proba(Sva)[:, 1]; preds_te["ensemble"] = st.predict_proba(Ste)[:, 1]
        # ensemble recalibrated with isotonic on validation
        iso_e = fit_iso(preds_va["ensemble"], yva)
        preds_te["ensemble_iso"] = iso_e(preds_te["ensemble"])
        model_info[name] = {"xgb_best_iter": bi, "lgbm_device": dev, "lgbm_best_iter": lgb_bi,
                            "catboost_device": cdev, "stack_members": members,
                            "stack_coef": dict(zip(members, [round(float(c), 4) for c in st.coef_[0]])),
                            "stack_intercept": round(float(st.intercept_[0]), 4),
                            "train_rows": int(len(tr)), "val_rows": int(len(va)), "test_rows": int(len(test)),
                            "test_window": [str(t0.date()), str((t1 - pd.Timedelta(days=1)).date())]}
        o = test[["sport", "season", "date", "gid", "player_key", "market", "side", "line", "alt_dist", "ask", "fair", "hit",
                  "f_mean", "f_sd", "is_yes"]].copy()
        o["fold"] = name
        for k, v in preds_te.items():
            o["p_" + k] = np.asarray(v, dtype=np.float32)
        o.to_parquet(oos_path, index=False)
        json.dump(model_info[name], open(info_path, "w"), indent=1, default=str)
        log(f"  {name}: checkpointed oos={len(o)} rows stack_val_ll={logloss(yva, preds_va['ensemble']):.5f}")
        oos.append(o)''',
    ),
    # 4. Hoist scipy.stats.t + thr_t out of the MC chunk loop
    (
        '''    for kind in ["gaussian", "t"]:
        counts = torch.zeros(n + 1, dtype=torch.float64, device=device)
        done = 0
        while done < trials:
            b = min(chunk, trials - done)
            z = torch.randn(b, n, generator=gen, device=device) @ L.T
            if kind == "t":
                g = torch.distributions.Chi2(torch.tensor(float(df_t), device=device)).sample((b,)).to(device)
                z = z / torch.sqrt(g / df_t)[:, None]
                # t-copula threshold: use t quantile
                from scipy.stats import t as tdist
                thr_k = torch.tensor(tdist.ppf(np.clip(p, 1e-5, 1 - 1e-5), df_t), dtype=torch.float32, device=device)
            else:
                thr_k = thr
            hits = (z <= thr_k[None, :]).sum(1)
            counts += torch.bincount(hits, minlength=n + 1).double()
            done += b
        res[kind] = (counts / trials).cpu().numpy()''',
        '''    from scipy.stats import t as tdist
    thr_t = torch.tensor(tdist.ppf(np.clip(p, 1e-5, 1 - 1e-5), df_t), dtype=torch.float32, device=device)
    chi2_dist = torch.distributions.Chi2(torch.tensor(float(df_t), device=device))
    for kind in ["gaussian", "t"]:
        counts = torch.zeros(n + 1, dtype=torch.float64, device=device)
        thr_k = thr_t if kind == "t" else thr
        done = 0
        while done < trials:
            b = min(chunk, trials - done)
            z = torch.randn(b, n, generator=gen, device=device) @ L.T
            if kind == "t":
                g = chi2_dist.sample((b,)).to(device)
                z = z / torch.sqrt(g / df_t)[:, None]
            hits = (z <= thr_k[None, :]).sum(1)
            counts += torch.bincount(hits, minlength=n + 1).double()
            done += b
        res[kind] = (counts / trials).cpu().numpy()''',
    ),
]

for idx, (old, new) in enumerate(replacements, 1):
    cnt = src.count(old)
    if cnt != 1:
        raise SystemExit(f"replacement {idx} matched {cnt} times (expected 1)")
    src = src.replace(old, new, 1)

p.write_text(src)
print(f"Patched {p} cleanly ({len(replacements)} replacements)")

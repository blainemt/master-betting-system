
# -----------------------------------------------------------------------------
# Real graded Kalshi legs (legs_all.jsonl): true PROT tickers, realized margins (ex-post
# diagnostics only), real Kalshi asks. Used as an additional 2026-27 forward evaluation set.
# -----------------------------------------------------------------------------
SPORT_MAP = {"nba": "NBA", "nfl": "NFL", "nhl": "NHL", "cbb": "NCAAB", "ncaab": "NCAAB",
             "ncaaf": "NCAAF", "cfb": "NCAAF", "mlb": "MLB"}

def load_legs_all(dd):
    fp = os.path.join(dd, "legs_all.jsonl")
    if not os.path.exists(fp): return pd.DataFrame()
    rows = []
    with open(fp) as f:
        for line in f:
            try: rows.append(json.loads(line))
            except Exception: pass
    d = pd.DataFrame(rows)
    d = d[d.result.isin(["hit", "miss"])].copy()
    d["sport"] = d.sport.astype(str).str.lower().map(SPORT_MAP)
    d = d[d.sport.isin(CORE)]
    series = d["market"].astype(str)
    side = d["side"].astype(str).str.upper()
    ask = pd.to_numeric(d["ask"], errors="coerce")
    out = pd.DataFrame({
        "sport": d["sport"].values, "date": pd.to_datetime(d["slate_date"].fillna(d["date"]), errors="coerce").values,
        "gid": d["sport"].values + "|L|" + d["event_id"].astype(str).where(d["event_id"].notna(), d["ticker"].astype(str).str.split("-").str[1]).values,
        "entity": d["player"].astype(str).values, "player_key": d["player"].astype(str).str.lower().values,
        "market": series.str.replace("KX", "").str.lower().values, "side": side.values,
        "line": pd.to_numeric(d["thr"], errors="coerce").values, "alt_dist": np.nan,
        "ask": ask.values, "fair": ask.values, "hit": (d["result"] == "hit").astype(float).values,
        "f_p_model": pd.to_numeric(d["cal_p"], errors="coerce").fillna(pd.to_numeric(d["model_p"], errors="coerce")).values,
        "season": "2026-27", "price_source": "kalshi_ask", "source": "legs_all_real_kalshi", "real_ask": True,
        "prot_known": series.str.contains("PROT").astype(float).values,
        "realized_margin_abs": pd.to_numeric(d["game_margin_abs"], errors="coerce").values,
        "realized_team_margin": pd.to_numeric(d["team_margin"], errors="coerce").values,
        "l5_min": pd.to_numeric(d["l5_min"], errors="coerce").values,
        "season_min": pd.to_numeric(d["season_min"], errors="coerce").values,
        "starter_known": d["starter"].map({True: 1.0, False: 0.0}).astype(float).values,
        "ticket": d["combo"].astype(str).values,
    })
    out = out[out.ask.notna() & out.date.notna()].copy()
    # de-duplicate repeated legs across tickets (same market graded once)
    out = out.drop_duplicates(["sport", "gid", "entity", "market", "side", "line", "ask"]).reset_index(drop=True)
    log("legs_all real Kalshi legs", out.shape, out.sport.value_counts().to_dict(), "prot", int(out.prot_known.sum()))
    return out

# ----------------------------------------------------------------------------- models
class Feat:
    def __init__(self, cols_num, cols_cat):
        self.cols_num = cols_num; self.cols_cat = cols_cat; self.maps = {}; self.med = None; self.mu = None; self.sd = None
    def fit(self, df):
        for c in self.cols_cat:
            vals = df[c].astype(str).unique().tolist()
            self.maps[c] = {v: i + 1 for i, v in enumerate(sorted(vals))}
        X = self._num(df)
        self.med = np.nanmedian(np.where(np.isfinite(X), X, np.nan), axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Xi = np.where(np.isfinite(X), X, self.med)
        self.mu = Xi.mean(0); self.sd = Xi.std(0) + 1e-6
        return self
    def _num(self, df):
        return np.column_stack([pd.to_numeric(df[c], errors="coerce").astype(np.float64).values if c in df else np.full(len(df), np.nan) for c in self.cols_num])
    def num(self, df):
        X = self._num(df)
        X = np.where(np.isfinite(X), X, self.med)
        return X.astype(np.float32)
    def num_std(self, df):
        return ((self.num(df) - self.mu) / self.sd).astype(np.float32)
    def cat(self, df):
        return np.column_stack([df[c].astype(str).map(self.maps[c]).fillna(0).astype(np.int64).values for c in self.cols_cat])
    def cards(self):
        return [len(self.maps[c]) + 1 for c in self.cols_cat]
    def tab(self, df):
        return np.hstack([self.num(df), self.cat(df).astype(np.float32)])

def train_resid_torch(F, tr, device, epochs, seed=0, va=None):
    """Residual net: probability = sigmoid(logit_ask + r(x)). Cosine-annealed LR + dropout."""
    import torch, torch.nn as nn
    torch.manual_seed(seed)
    cards = F.cards()
    class ResMLP(nn.Module):
        def __init__(self):
            super().__init__()
            self.embs = nn.ModuleList([nn.Embedding(c, min(8, int(c ** 0.5) + 1)) for c in cards])
            d = len(F.cols_num) + sum(e.embedding_dim for e in self.embs)
            self.net = nn.Sequential(nn.Linear(d, 384), nn.SiLU(), nn.BatchNorm1d(384), nn.Dropout(0.25),
                                     nn.Linear(384, 192), nn.SiLU(), nn.BatchNorm1d(192), nn.Dropout(0.20),
                                     nn.Linear(192, 96), nn.SiLU(), nn.Dropout(0.10),
                                     nn.Linear(96, 1))
            nn.init.zeros_(self.net[-1].weight); nn.init.zeros_(self.net[-1].bias)
        def forward(self, xn, xc):
            e = [emb(xc[:, i]) for i, emb in enumerate(self.embs)]
            return self.net(torch.cat([xn] + e, 1)).squeeze(1)
    model = ResMLP().to(device)
    Xn = torch.tensor(F.num_std(tr), device=device); Xc = torch.tensor(F.cat(tr), device=device)
    LA = torch.tensor(tr["logit_ask"].values.astype(np.float32), device=device)
    Y = torch.tensor(tr["hit"].values.astype(np.float32), device=device)
    opt = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=3e-4)
    n = len(Y); bs = 16384 if n > 50000 else 4096
    steps = max(1, epochs * math.ceil(n / bs))
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=steps, eta_min=1e-5)
    lossf = nn.BCEWithLogitsLoss()
    best = None; best_ll = float("inf"); bad = 0
    for ep in range(epochs):
        model.train()
        perm = torch.randperm(n, device=device)
        for i in range(0, n, bs):
            idx = perm[i:i + bs]
            if len(idx) < 2: continue
            opt.zero_grad()
            r = model(Xn[idx], Xc[idx])
            loss = lossf(LA[idx] + r, Y[idx]) + 1e-3 * (r ** 2).mean()
            loss.backward(); opt.step()
            if sched.last_epoch < sched.total_steps - 1: sched.step()
        if va is not None and len(va) > 0:
            pv = predict_resid_torch(model, F, va, device)
            ll = logloss(va["hit"].values, pv)
            if ll < best_ll - 1e-5:
                best_ll = ll; bad = 0
                best = {k: v.detach().clone() for k, v in model.state_dict().items()}
            else:
                bad += 1
                if bad >= 3: break
    if best is not None: model.load_state_dict(best)
    return model

def predict_resid_torch(model, F, df, device):
    import torch
    model.eval()
    out = []
    with torch.no_grad():
        Xn = F.num_std(df); Xc = F.cat(df); LA = df["logit_ask"].values.astype(np.float32)
        for i in range(0, len(df), 200000):
            xn = torch.tensor(Xn[i:i + 200000], device=device); xc = torch.tensor(Xc[i:i + 200000], device=device)
            la = torch.tensor(LA[i:i + 200000], device=device)
            out.append(torch.sigmoid(la + model(xn, xc)).float().cpu().numpy())
    return np.concatenate(out) if out else np.zeros(0)

def train_xgb(F, tr, gpu, va=None, rounds=900, seed=0):
    import xgboost as xgb
    params = dict(objective="binary:logistic", eval_metric="logloss", tree_method="hist", max_depth=7,
                  learning_rate=0.04, subsample=0.8, colsample_bytree=0.8, min_child_weight=30, reg_lambda=3.0,
                  seed=seed, nthread=os.cpu_count())
    if gpu: params["device"] = "cuda"
    dtr = xgb.DMatrix(F.tab(tr), label=tr["hit"].values.astype(float))
    dtr.set_base_margin(tr["logit_ask"].values.astype(np.float32))
    if va is not None and len(va) > 50:
        dva = xgb.DMatrix(F.tab(va), label=va["hit"].values.astype(float))
        dva.set_base_margin(va["logit_ask"].values.astype(np.float32))
        return xgb.train(params, dtr, rounds, evals=[(dva, "va")], early_stopping_rounds=50, verbose_eval=False)
    return xgb.train(params, dtr, max(50, rounds // 3), verbose_eval=False)

def predict_xgb(bst, F, df):
    import xgboost as xgb
    if len(df) == 0: return np.zeros(0)
    dm = xgb.DMatrix(F.tab(df)); dm.set_base_margin(df["logit_ask"].values.astype(np.float32))
    bi = getattr(bst, "best_iteration", None)
    if bi is not None:
        return bst.predict(dm, iteration_range=(0, bi + 1))
    return bst.predict(dm)

def train_cat(F, tr, gpu, va=None, iters=1200, seed=0):
    from catboost import CatBoostClassifier, Pool
    kw = dict(iterations=iters, depth=7, learning_rate=0.05, loss_function="Logloss", random_seed=seed,
              verbose=False, allow_writing_files=False, l2_leaf_reg=5.0)
    if gpu: kw.update(task_type="GPU", devices="0")
    else: kw.update(thread_count=os.cpu_count())
    m = CatBoostClassifier(**kw)
    ptr = Pool(F.tab(tr), tr["hit"].values.astype(int), baseline=tr["logit_ask"].values.astype(float))
    if va is not None and len(va) > 50:
        pva = Pool(F.tab(va), va["hit"].values.astype(int), baseline=va["logit_ask"].values.astype(float))
        m.fit(ptr, eval_set=pva, early_stopping_rounds=60)
    else:
        m.set_params(iterations=max(60, iters // 3)); m.fit(ptr)
    return m

def predict_cat(m, F, df):
    from catboost import Pool
    if len(df) == 0: return np.zeros(0)
    return m.predict_proba(Pool(F.tab(df), baseline=df["logit_ask"].values.astype(float)))[:, 1]

def train_lgb_cpu(F, tr, va=None, rounds=900, seed=0):
    """LightGBM on CPU ONLY -- never probes LightGBM CUDA/GPU."""
    import lightgbm as lgb
    params = dict(objective="binary", metric="binary_logloss", learning_rate=0.04, num_leaves=96,
                  feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, min_data_in_leaf=60,
                  lambda_l2=3.0, seed=seed, num_threads=max(4, (os.cpu_count() or 8) // 2), verbose=-1,
                  device_type="cpu")
    dtr = lgb.Dataset(F.tab(tr), label=tr["hit"].values.astype(float), init_score=tr["logit_ask"].values.astype(float))
    if va is not None and len(va) > 50:
        dva = lgb.Dataset(F.tab(va), label=va["hit"].values.astype(float), init_score=va["logit_ask"].values.astype(float), reference=dtr)
        return lgb.train(params, dtr, rounds, valid_sets=[dva], callbacks=[lgb.early_stopping(50, verbose=False)])
    return lgb.train(params, dtr, max(50, rounds // 3))

def predict_lgb(bst, F, df):
    if len(df) == 0: return np.zeros(0)
    raw = bst.predict(F.tab(df), raw_score=True, num_iteration=bst.best_iteration or None)
    return sigmoid(raw + df["logit_ask"].values.astype(float))

BASE_MODELS = ["torch_resid", "xgboost_cuda", "catboost_gpu", "lightgbm_cpu"]
MODELS = ["ask"] + BASE_MODELS + ["ensemble", "ens_shrink"]

def fit_predict_all(F, tr, te, device, gpu, epochs, seed=0):
    tr = tr.sort_values("date")
    cut = tr["date"].quantile(0.9)
    trn = tr[tr.date < cut]; va = tr[tr.date >= cut]
    if len(trn) < 500 or len(va) < 100:
        trn = tr; va = None
    preds = {}; timing = {}
    t = time.time()
    try:
        m = train_resid_torch(F, trn, device, epochs, seed, va)
        preds["torch_resid"] = predict_resid_torch(m, F, te, device)
    except Exception as e:
        log("torch failed", repr(e)); traceback.print_exc(); preds["torch_resid"] = te["ask"].values.astype(float)
    timing["torch_s"] = round(time.time() - t, 1); t = time.time()
    try:
        b = train_xgb(F, trn, gpu, va, seed=seed); preds["xgboost_cuda"] = predict_xgb(b, F, te)
    except Exception as e:
        log("xgb failed", repr(e)); preds["xgboost_cuda"] = preds["torch_resid"]
    timing["xgb_s"] = round(time.time() - t, 1); t = time.time()
    try:
        c = train_cat(F, trn, gpu, va, seed=seed); preds["catboost_gpu"] = predict_cat(c, F, te)
    except Exception as e:
        log("catboost failed", repr(e)); preds["catboost_gpu"] = preds["torch_resid"]
    timing["cat_s"] = round(time.time() - t, 1); t = time.time()
    try:
        l = train_lgb_cpu(F, trn, va, seed=seed); preds["lightgbm_cpu"] = predict_lgb(l, F, te)
    except Exception as e:
        log("lightgbm failed", repr(e)); preds["lightgbm_cpu"] = preds["torch_resid"]
    timing["lgb_cpu_s"] = round(time.time() - t, 1)
    stack = np.mean([np.asarray(preds[k], float) for k in BASE_MODELS], axis=0)
    preds["ensemble"] = stack
    la = te["logit_ask"].values.astype(float)
    preds["ens_shrink"] = sigmoid(la + 0.5 * (logit(stack) - la))
    return preds, timing

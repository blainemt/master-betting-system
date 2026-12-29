
# -----------------------------------------------------------------------------
# Real Kalshi legs / tickets
# -----------------------------------------------------------------------------
def load_real(dd):
    frames = []
    c = pd.read_csv(os.path.join(dd, "claude_handoff/real_ticket_legs_export.csv"))
    c = c[c["platform"].astype(str).str.lower() == "kalshi"].copy()
    placed = pd.to_datetime(c["time_placed_utc"], utc=True, errors="coerce")
    frames.append(pd.DataFrame({"src": "ticket_export", "ticket": c["ticket_id"].values, "ticker": c["market_or_ticker"].values,
                                "side": c["side"].astype(str).str.lower().replace({"more": "yes", "less": "no"}).values,
                                "sport": c["sport"].map(norm_sport).values, "price": num(c["fill_price"]).values,
                                "result": c["leg_result"].astype(str).str.lower().values,
                                "prot_flag": (c["is_protected"].astype(str).str.lower() == "yes").values,
                                "placed_date": placed.dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d").values}))
    l = pd.read_json(os.path.join(dd, "loss_autopsy/legs_all.jsonl"), lines=True)
    frames.append(pd.DataFrame({"src": "legs_all", "ticket": l["combo"].values, "ticker": l["ticker"].values,
                                "side": l["side"].astype(str).str.lower().values, "sport": l["sport"].map(norm_sport).values,
                                "price": num(l["ask"]).values, "result": l["result"].astype(str).str.lower().values,
                                "prot_flag": False, "placed_date": pd.to_datetime(l["date"]).dt.strftime("%Y-%m-%d").values,
                                "player_name": l["player"].values}))
    k = pd.read_parquet(os.path.join(dd, "combo/kalshi_combo_legs.parquet"))
    frames.append(pd.DataFrame({"src": "combo_legs", "ticket": k["ticker"].values, "ticker": k["market_ticker"].values,
                                "side": k["side"].astype(str).str.lower().values, "sport": k["sport"].map(norm_sport).values,
                                "price": num(k["side_ask"]).values, "result": k["outcome"].astype(str).str.lower().values,
                                "prot_flag": False, "placed_date": None}))
    raw = pd.concat(frames, ignore_index=True)
    parsed = [parse_ticker(t) for t in raw["ticker"]]
    raw["series"] = [x[0] for x in parsed]; raw["ev_date"] = [x[1] for x in parsed]
    raw["game_code"] = [x[2] for x in parsed]; raw["subj"] = [x[3] for x in parsed]; raw["thr"] = [x[4] for x in parsed]
    raw["date"] = raw["ev_date"].fillna(raw["placed_date"])
    raw = raw[raw["date"].notna() & (raw["date"] < CUTOFF) & raw["sport"].isin(CORE)].copy()
    raw["protected"] = (raw["series"].astype(str).str.contains("PROT") | raw["prot_flag"].astype(bool)).astype(int)
    raw["leg_key"] = raw["ticker"].astype(str) + "|" + raw["side"].astype(str)
    raw["price"] = num(raw["price"])
    pm = raw[raw["price"].notna() & (raw["price"] > 0) & (raw["price"] < 1)].groupby("leg_key")["price"].median().to_dict()
    names = {}
    if "player_name" in raw:
        for t, pnm in zip(raw["ticker"], raw["player_name"]):
            if isinstance(pnm, str) and pnm.strip():
                names.setdefault(t, pnm.split(":")[0].strip())
    g = raw[raw["result"].isin(["hit", "miss", "void"])].copy()
    legs = g.groupby("leg_key").agg(ticker=("ticker", "first"), side=("side", "first"), sport=("sport", "first"), date=("date", "min"),
                                    series=("series", "first"), game_code=("game_code", "first"), subj=("subj", "first"), thr=("thr", "first"),
                                    protected=("protected", "max"), result=("result", "first")).reset_index()
    legs["ask"] = legs["leg_key"].map(pm)
    legs["hit"] = np.where(legs["result"] == "hit", 1.0, np.where(legs["result"] == "miss", 0.0, np.nan))
    legs["player_name"] = legs["ticker"].map(names)
    legs["stat"] = [prop_stat(s) for s in legs["series"]]
    legs["game"] = legs["sport"] + ":" + legs["game_code"].fillna(legs["date"]).astype(str)
    return raw, legs, pm, names

def map_legs_to_players(legs, panels):
    """Map Kalshi player-prop legs to box-score / panel player ids by date + team + jersey (+ name when known)."""
    legs = legs.copy()
    legs["pid"] = None; legs["map_method"] = None
    for sport in ["NBA", "NHL"]:
        p = panels[sport]
        box = p[p["src"].isin(["nba_box", "nhl_box"])].copy()
        idx = {}
        for r in box.itertuples(index=False):
            idx.setdefault((r.date, str(r.jersey).replace(".0", "")), []).append(r)
        name_idx = {}
        for r in p.itertuples(index=False):
            nm = str(r.player)
            if sport == "NHL" and ". " in nm:
                nm = nm.split(". ", 1)[1]
            name_idx.setdefault((r.date, norm_name(nm)), []).append(r)
        sel = legs.index[(legs["sport"] == sport) & legs["stat"].notna() & legs["subj"].notna()]
        for i in sel:
            r = legs.loc[i]
            subj = str(r["subj"])
            m = re.search(r"(\d+)$", subj)
            jd = m.group(1) if m else None
            cands = [x for x in idx.get((r["date"], jd), []) if subj.startswith(str(x.team))] if jd is not None else []
            chosen, meth = None, None
            nm = r["player_name"]
            if isinstance(nm, str) and nm:
                nn = norm_name(nm)
                c2 = [x for x in cands if norm_name(x.player) == nn or norm_name(str(x.player).split(". ", 1)[-1]) == nn]
                if c2:
                    chosen, meth = c2[0], "box_jersey_name"
                else:
                    c4 = name_idx.get((r["date"], nn), [])
                    if len({x.pid for x in c4}) == 1:
                        chosen, meth = c4[0], "panel_name"
            if chosen is None and len(cands) == 1:
                chosen, meth = cands[0], "box_team_jersey"
            if chosen is None and len(cands) > 1:
                c3 = [x for x in cands if subj[len(str(x.team)):len(str(x.team)) + 1].lower() == norm_name(str(x.player).split(". ")[0].split()[0])[:1]]
                if len(c3) == 1:
                    chosen, meth = c3[0], "box_team_jersey_initial"
            if chosen is not None:
                legs.at[i, "pid"] = str(chosen.pid); legs.at[i, "map_method"] = meth
    return legs

# -----------------------------------------------------------------------------
# Hierarchical models
# -----------------------------------------------------------------------------
class TorchMLP:
    def __init__(self, device, out_dim=1, seed=0, epochs=8, hidden=(128, 64), lr=2e-3, batch=4096, loss="bce"):
        self.device = device; self.out_dim = out_dim; self.seed = seed; self.epochs = epochs
        self.hidden = hidden; self.lr = lr; self.batch = batch; self.loss = loss

    def _prep(self, X, fit=False):
        A = np.asarray(X, np.float32)
        if fit:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                self.med = np.nanmedian(A, axis=0)
            self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        M = (~np.isfinite(A)).astype(np.float32)
        A = np.where(np.isfinite(A), A, self.med)
        if fit:
            self.mu = A.mean(0); self.sd = A.std(0) + 1e-6
        return np.concatenate([np.clip((A - self.mu) / self.sd, -8, 8), M], 1).astype(np.float32)

    def fit(self, X, Y):
        import torch, torch.nn as nn
        torch.manual_seed(self.seed)
        A = self._prep(X, True); dev = self.device
        dims = [A.shape[1]] + list(self.hidden)
        layers = []
        for i in range(len(dims) - 1):
            layers += [nn.Linear(dims[i], dims[i + 1]), nn.LayerNorm(dims[i + 1]), nn.SiLU(), nn.Dropout(0.1)]
        layers += [nn.Linear(dims[-1], self.out_dim)]
        net = nn.Sequential(*layers).to(dev)
        opt = torch.optim.AdamW(net.parameters(), lr=self.lr, weight_decay=1e-4)
        Xt = torch.from_numpy(A).to(dev)
        Yt = torch.from_numpy(np.asarray(Y, np.float32)).to(dev)
        if Yt.dim() == 1: Yt = Yt[:, None]
        n = len(A); steps = max(1, math.ceil(n / self.batch))
        g = torch.Generator(device="cpu"); g.manual_seed(self.seed)
        net.train()
        for ep in range(self.epochs):
            perm = torch.randperm(n, generator=g).to(dev)
            for s in range(steps):
                idx = perm[s * self.batch:(s + 1) * self.batch]
                o = net(Xt[idx])
                if self.loss == "bce":
                    loss = nn.functional.binary_cross_entropy_with_logits(o, Yt[idx])
                elif self.loss == "quantile":
                    taus = torch.tensor(self.taus, device=dev)[None, :]
                    e = Yt[idx] - o
                    loss = torch.maximum(taus * e, (taus - 1) * e).mean()
                else:
                    loss = nn.functional.mse_loss(o, Yt[idx])
                opt.zero_grad(); loss.backward(); opt.step()
        self.net = net
        return self

    def predict(self, X):
        import torch
        A = self._prep(X); self.net.eval(); out = []
        with torch.no_grad():
            for s in range(0, len(A), 65536):
                o = self.net(torch.from_numpy(A[s:s + 65536]).to(self.device))
                if self.loss == "bce":
                    o = torch.sigmoid(o)
                out.append(o.cpu().numpy())
        r = np.concatenate(out) if out else np.zeros((0, self.out_dim))
        return r[:, 0] if self.out_dim == 1 else r

TAUS = [0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95]

def xgb_train_predict(Xtr, ytr, Xte, gpu, objective="reg:squarederror", rounds=400, **kw):
    import xgboost as xgb
    params = {"objective": objective, "max_depth": 5, "eta": 0.05, "subsample": 0.8, "colsample_bytree": 0.8,
              "min_child_weight": 10, "lambda": 2.0, "tree_method": "hist", "device": "cuda" if gpu else "cpu", "seed": 7}
    params.update(kw)
    bst = xgb.train(params, xgb.DMatrix(Xtr, label=ytr), num_boost_round=rounds)
    return bst.predict(xgb.DMatrix(Xte)), bst

def fit_hierarchy(train, test, sport, gpu, device, smoke):
    """Returns predictions for test rows: p_play, minute quantiles, per-minute rates, dispersion."""
    rounds = 60 if smoke else 400
    Xtr = train[FEATS].astype(np.float32); Xte = test[FEATS].astype(np.float32)
    res = pd.DataFrame(index=test.index)
    # 1) availability
    if train["played"].nunique() > 1:
        px, _ = xgb_train_predict(Xtr, train["played"].values, Xte, gpu, objective="binary:logistic", rounds=rounds)
        m = TorchMLP(device, 1, epochs=2 if smoke else 8, loss="bce").fit(Xtr.values, train["played"].values)
        res["p_play"] = 0.5 * px + 0.5 * m.predict(Xte.values)
    else:
        res["p_play"] = 1.0
    trp = train[train["played"] == 1]
    Xp = trp[FEATS].astype(np.float32)
    # 2) minutes quantiles (PyTorch) + mean (XGBoost)
    qm = TorchMLP(device, len(TAUS), epochs=3 if smoke else 15, loss="quantile")
    qm.taus = TAUS
    qm.fit(Xp.values, trp["minutes"].values.astype(float))
    Q = qm.predict(Xte.values)
    Q = np.sort(Q, axis=1)
    for j, t in enumerate(TAUS):
        res[f"min_q{int(t*100):02d}"] = Q[:, j]
    pm_mean, _ = xgb_train_predict(Xp, trp["minutes"].values, Xte, gpu, rounds=rounds)
    res["min_mean_pred"] = pm_mean
    # CatBoost GPU minutes mean as second view
    try:
        from catboost import CatBoostRegressor
        cb = CatBoostRegressor(iterations=60 if smoke else 500, depth=6, learning_rate=0.05, task_type="GPU" if gpu else "CPU",
                               devices="0", verbose=False, allow_writing_files=False, random_seed=3)
        cb.fit(Xp.fillna(-999), trp["minutes"].values)
        res["min_mean_pred"] = 0.5 * pm_mean + 0.5 * cb.predict(Xte.fillna(-999))
    except Exception as e:
        log("catboost minutes failed", repr(e))
    # 3) per-minute rates and dispersion per stat
    disp = {}
    mins = trp["minutes"].values.astype(float)
    for st in STATS[sport]:
        y = trp[st].values.astype(float)
        ok = np.isfinite(y) & np.isfinite(mins) & (mins > 0)
        if ok.sum() < 200:
            continue
        rate_pred, _ = xgb_train_predict(Xp[ok], y[ok], Xte, gpu, objective="count:poisson", rounds=rounds,
                                         base_margin=None) if False else (None, None)
        # rate model: predict stat count with exposure via log minutes offset
        import xgboost as xgb
        d = xgb.DMatrix(Xp[ok], label=y[ok], base_margin=np.log(mins[ok]))
        params = {"objective": "count:poisson", "max_depth": 4, "eta": 0.05, "subsample": 0.8, "colsample_bytree": 0.8,
                  "min_child_weight": 20, "tree_method": "hist", "device": "cuda" if gpu else "cpu", "seed": 7}
        bst = xgb.train(params, d, num_boost_round=rounds)
        rate = bst.predict(xgb.DMatrix(Xte, base_margin=np.zeros(len(Xte))))  # per-minute rate
        res[f"rate_pred_{st}"] = np.clip(rate, 1e-4, None)
        # dispersion: variance / mean of counts conditional on prediction (Pearson)
        fit_rate = bst.predict(xgb.DMatrix(Xp[ok], base_margin=np.log(mins[ok])))
        pear = np.sum((y[ok] - fit_rate) ** 2 / np.clip(fit_rate, 1e-3, None)) / max(1, ok.sum() - 1)
        disp[st] = float(pear)
    return res, disp

# -----------------------------------------------------------------------------
# Stats helpers
# -----------------------------------------------------------------------------
def logloss(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 1e-5, 1 - 1e-5)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))) if len(y) else float("nan")

def brier(y, p):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2)) if len(y) else float("nan")

def auc(y, s):
    y = np.asarray(y); s = np.asarray(s)
    n1 = y.sum(); n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = pd.Series(s).rank().values
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))

def clustered_t(x, clusters):
    x = np.asarray(x, float); n = len(x)
    if n < 3:
        return float("nan"), 0
    e = pd.Series(x - x.mean()).groupby(np.asarray(clusters)).sum().values
    G = len(e)
    if G < 2:
        return float("nan"), G
    var = (e ** 2).sum() / n ** 2 * G / (G - 1)
    return (float(x.mean() / math.sqrt(var)) if var > 0 else float("nan")), G

def min_cluster_t(x, g1, g2):
    t1, n1 = clustered_t(x, g1); t2, n2 = clustered_t(x, g2)
    ts = [t for t in (t1, t2) if np.isfinite(t)]
    return (float(min(ts)) if ts else float("nan")), max(1, min(n1, n2) - 1)

def p_one_sided(t, df=None):
    from scipy import stats
    if t is None or not np.isfinite(t):
        return float("nan")
    return float(1 - stats.t.cdf(t, df)) if df is not None and df >= 1 else float(1 - stats.norm.cdf(t))

def bh(pvals):
    p = np.asarray(pvals, float); q = np.full(len(p), np.nan)
    idx = np.where(np.isfinite(p))[0]
    if len(idx) == 0:
        return q
    order = idx[np.argsort(p[idx])]
    m = len(order); prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * m / rank)
        q[i] = prev
    return q

def fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        if isinstance(x, (int, np.integer)):
            return str(int(x))
        xf = float(x)
        return f"{xf:.{nd}f}" if np.isfinite(xf) else "NA"
    except Exception:
        return str(x)

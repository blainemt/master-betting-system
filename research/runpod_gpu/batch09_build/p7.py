
# -----------------------------------------------------------------------------
def build_forward_legs(fwd, desc):
    """Map fs_parlay_forward_legs real Kalshi legs into the combo-leg schema where the Kalshi ticker is recoverable."""
    rows = []
    for r in fwd.itertuples():
        ent = str(r.entity) if isinstance(r.entity, str) else ""
        gid = str(r.gid)
        mt = None
        if re.match(r"^\d{2}[A-Z]{3}\d{2}", gid) and re.match(r"^[A-Z]+[A-Z]+\d+$", ent):
            mk = {("NBA", "points"): "KXNBAPTS", ("NBA", "rebounds"): "KXNBAREB", ("NBA", "assists"): "KXNBAAST", ("NBA", "threes"): "KXNBA3PT",
                  ("NHL", "points"): "KXNHLPTS", ("NHL", "goals"): "KXNHLGOAL", ("NHL", "assists"): "KXNHLAST"}.get((r.sport, r.market))
            if mk and pd.notna(r.line):
                mt = f"{mk}-{gid}-{ent}-{int(r.line)}"
        if mt is None:
            continue
        d, ev, teams, sel, thr = parse_ticker(mt)
        rows.append({"market_ticker": mt, "sport": r.sport, "side": r.side, "series": mt.split("-")[0], "event_date": d, "event": ev,
                     "teams": teams, "sel": sel, "thr_s": thr, "ask": float(r.ask), "hit": int(r.hit), "kind": "player",
                     "prot": 0, "src": "fs_forward"})
    return pd.DataFrame(rows)

LEG_FEATS = ["ask", "logit_ask", "sharp_matched", "p_sharp_fill", "p_mult_fill", "sharp_minus_kalshi_fill", "kalshi_overprice_ratio_fill",
             "book_dispersion_std_fill", "n_books_fill", "sharp_book_present_fill", "move_fill", "has_move", "two_way",
             "prot", "is_no", "line_fill", "fee", "ev_at_sharp"] + [f"sp_{s}" for s in CORE] + [f"kd_{k}" for k in ["player", "spread", "total", "moneyline", "team_total", "period"]]

def leg_features(df):
    X = pd.DataFrame(index=df.index)
    ask = df.ask.astype(float)
    X["ask"] = ask
    X["logit_ask"] = logit(ask)
    m = df.sharp_matched.astype(float)
    X["sharp_matched"] = m
    X["p_sharp_fill"] = df.p_sharp_novig.fillna(ask)
    X["p_mult_fill"] = df.p_mult.fillna(ask)
    X["sharp_minus_kalshi_fill"] = (df.p_sharp_novig - ask).fillna(0.0)
    X["kalshi_overprice_ratio_fill"] = (ask / df.p_sharp_novig).replace([np.inf, -np.inf], np.nan).fillna(1.0)
    X["book_dispersion_std_fill"] = df.book_dispersion_std.fillna(0.0)
    X["n_books_fill"] = df.n_books.fillna(0.0)
    X["sharp_book_present_fill"] = df.sharp_book_present.fillna(0.0)
    X["move_fill"] = df.move_open_to_close.fillna(0.0)
    X["has_move"] = df.move_open_to_close.notna().astype(float)
    X["two_way"] = (df.devig.astype(str) == "two_way").astype(float)
    X["prot"] = df.prot.astype(float)
    X["is_no"] = (df.side == "NO").astype(float)
    thr = pd.to_numeric(df.thr_s, errors="coerce")
    X["line_fill"] = thr.fillna(pd.to_numeric(df.sel.astype(str).str.extract(r"(\d+)$")[0], errors="coerce")).fillna(0.0)
    X["fee"] = fee_of(ask)
    X["ev_at_sharp"] = df.p_sharp_novig.fillna(ask) - ask - fee_of(ask)
    for s in CORE: X[f"sp_{s}"] = (df.sport == s).astype(float)
    for k in ["player", "spread", "total", "moneyline", "team_total", "period"]: X[f"kd_{k}"] = (df.kind == k).astype(float)
    X = X.replace([np.inf, -np.inf], np.nan).fillna(0.0).astype(np.float32)
    X.columns = sanitize(X.columns)
    return X

def train_xgb(X, y, offset, gpu, rounds=400, seed=0, depth=4):
    import xgboost as xgb
    d = xgb.DMatrix(X.values, label=y, base_margin=offset, feature_names=list(X.columns))
    params = {"objective": "binary:logistic", "max_depth": depth, "eta": 0.05, "subsample": 0.8, "colsample_bytree": 0.8,
              "min_child_weight": 5, "lambda": 2.0, "tree_method": "hist", "device": "cuda" if gpu else "cpu", "seed": seed,
              "verbosity": 0}
    return xgb.train(params, d, num_boost_round=rounds)

def pred_xgb(bst, X, offset):
    import xgboost as xgb
    d = xgb.DMatrix(X.values, base_margin=offset, feature_names=list(X.columns))
    return bst.predict(d)

def train_cat(X, y, offset, gpu, iters=500, seed=0):
    from catboost import CatBoostClassifier, Pool
    m = CatBoostClassifier(iterations=iters, depth=5, learning_rate=0.05, l2_leaf_reg=5.0, loss_function="Logloss",
                           task_type="GPU" if gpu else "CPU", devices="0", random_seed=seed, verbose=False, allow_writing_files=False)
    pool = Pool(X.values, label=np.asarray(y).astype(int), baseline=np.asarray(offset, float), feature_names=list(X.columns))
    m.fit(pool)
    return m

def pred_cat(m, X, offset):
    from catboost import Pool
    pool = Pool(X.values, baseline=np.asarray(offset, float), feature_names=list(X.columns))
    p = m.predict_proba(pool)
    assert p.ndim == 2 and p.shape[1] == 2, f"catboost proba shape {p.shape}"
    return p[:, 1]

class ResidNet:
    pass

def train_torch(X, y, offset, device, epochs=60, seed=0, hidden=48, wd=1e-3):
    import torch
    torch.manual_seed(seed)
    mu = X.values.mean(0); sd = X.values.std(0) + 1e-6
    Xt = torch.tensor((X.values - mu) / sd, dtype=torch.float32, device=device)
    yt = torch.tensor(np.asarray(y, float), dtype=torch.float32, device=device)
    ot = torch.tensor(np.asarray(offset, float), dtype=torch.float32, device=device)
    net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], hidden), torch.nn.ReLU(), torch.nn.Dropout(0.1),
                              torch.nn.Linear(hidden, hidden // 2), torch.nn.ReLU(), torch.nn.Linear(hidden // 2, 1)).to(device)
    torch.nn.init.zeros_(net[-1].weight); torch.nn.init.zeros_(net[-1].bias)
    opt = torch.optim.Adam(net.parameters(), lr=3e-3, weight_decay=wd)
    lossf = torch.nn.BCEWithLogitsLoss()
    net.train()
    for e in range(epochs):
        opt.zero_grad()
        z = ot + net(Xt).squeeze(-1)
        loss = lossf(z, yt)
        loss.backward(); opt.step()
    net.eval()
    return {"net": net, "mu": mu, "sd": sd}

def pred_torch(m, X, offset, device):
    import torch
    with torch.no_grad():
        Xt = torch.tensor((X.values - m["mu"]) / m["sd"], dtype=torch.float32, device=device)
        z = np.asarray(offset, float) + m["net"](Xt).squeeze(-1).cpu().numpy()
    return sigmoid(z)

def fit_offset_recal(y, offset):
    """walk-forward intercept-only recalibration of the market logit (baseline 'ask_recal')."""
    from scipy.optimize import minimize
    y = np.asarray(y, float); o = np.asarray(offset, float)
    def nll(a):
        p = clip(sigmoid(o + a[0]), 1e-6, 1 - 1e-6)
        return -np.sum(y * np.log(p) + (1 - y) * np.log(1 - p))
    r = minimize(nll, [0.0], method="Nelder-Mead")
    return float(r.x[0])

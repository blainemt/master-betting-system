
# ----------------------------------------------------------------------------- models
def train_xgb(X, y, offset, gpu, rounds=400, seed=0, depth=4):
    import xgboost as xgb
    d = xgb.DMatrix(X.values, label=y, base_margin=offset, feature_names=list(X.columns))
    params = {"objective": "binary:logistic", "max_depth": depth, "eta": 0.05, "subsample": 0.8, "colsample_bytree": 0.8,
              "min_child_weight": 5, "lambda": 2.0, "tree_method": "hist", "device": "cuda" if gpu else "cpu", "seed": seed, "verbosity": 0}
    return xgb.train(params, d, num_boost_round=rounds)

def pred_xgb(bst, X, offset):
    import xgboost as xgb
    return bst.predict(xgb.DMatrix(X.values, base_margin=offset, feature_names=list(X.columns)))

def train_cat(X, y, offset, gpu, iters=500, seed=0):
    from catboost import CatBoostClassifier, Pool
    m = CatBoostClassifier(iterations=iters, depth=5, learning_rate=0.05, l2_leaf_reg=5.0, loss_function="Logloss",
                           task_type="GPU" if gpu else "CPU", devices="0", random_seed=seed, verbose=False, allow_writing_files=False)
    m.fit(Pool(X.values, label=np.asarray(y).astype(int), baseline=np.asarray(offset, float), feature_names=list(X.columns)))
    return m

def pred_cat(m, X, offset):
    from catboost import Pool
    p = m.predict_proba(Pool(X.values, baseline=np.asarray(offset, float), feature_names=list(X.columns)))
    assert p.ndim == 2 and p.shape[1] == 2, f"catboost proba shape {p.shape}"
    return p[:, 1]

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
    for e in range(epochs):
        opt.zero_grad()
        loss = lossf(ot + net(Xt).squeeze(-1), yt)
        loss.backward(); opt.step()
    net.eval()
    return {"net": net, "mu": mu, "sd": sd}

def pred_torch(m, X, offset, device):
    import torch
    with torch.no_grad():
        Xt = torch.tensor((X.values - m["mu"]) / m["sd"], dtype=torch.float32, device=device)
        z = np.asarray(offset, float) + m["net"](Xt).squeeze(-1).cpu().numpy()
    return sigmoid(z)

FEATS = ["ask", "logit_ask", "lead_h_fill", "has_lead", "in_game_fill", "prot", "is_no", "snap_found", "snap_proxy",
         "entry_snap_ask_fill", "snap_minus_entry_ask", "snap_spread_fill", "move_first_to_entry_fill", "has_path",
         "b08_bust_fill", "has_b08"] + [f"sp_{s}" for s in CORE]

def features(df):
    X = pd.DataFrame(index=df.index)
    ask = df.ask.astype(float)
    X["ask"] = ask
    X["logit_ask"] = logit(ask)
    X["lead_h_fill"] = df.lead_h_use.clip(-6, 72).fillna(0.0)
    X["has_lead"] = df.lead_h_use.notna().astype(float)
    X["in_game_fill"] = df.in_game.fillna(0.0)
    X["prot"] = df.prot.astype(float)
    X["is_no"] = (df.side == "no").astype(float)
    X["snap_found"] = df.snap_found.astype(float)
    X["snap_proxy"] = df.snap_proxy.astype(float)
    X["entry_snap_ask_fill"] = df.entry_snap_ask.fillna(ask)
    X["snap_minus_entry_ask"] = (df.entry_snap_ask - ask).fillna(0.0)
    X["snap_spread_fill"] = df.snap_spread.fillna(0.0)
    X["move_first_to_entry_fill"] = df.move_first_to_entry.fillna(0.0)
    X["has_path"] = df.entry_snap_ask.notna().astype(float)
    X["b08_bust_fill"] = df.b08_bust.fillna(1 - ask) if "b08_bust" in df else (1 - ask)
    X["has_b08"] = df.b08_bust.notna().astype(float) if "b08_bust" in df else 0.0
    for s in CORE: X[f"sp_{s}"] = (df.sport == s).astype(float)
    X = X.replace([np.inf, -np.inf], np.nan).fillna(0.0).astype(np.float32)
    X.columns = sanitize(X.columns)
    return X

def walk_forward_models(df, target, offset_col, device, gpu, smoke, n_blocks, prefix):
    """Strict chronological WF by event_date; test rows whose game is in training are dropped."""
    df = df.sort_values(["event_date", "event"]).reset_index(drop=True)
    blocks = walk_forward_blocks(df.event_date.values, n_blocks, 0.35)
    outs, folds = [], []
    for fi, (d0, d1) in enumerate(blocks):
        tr = df[df.event_date < d0]
        te = df[(df.event_date >= d0) & (df.event_date <= d1)]
        te = te[~te.event.isin(set(tr.event))]
        if len(tr) < 200 or len(te) < 20 or tr[target].nunique() < 2: continue
        assert not (set(tr.event) & set(te.event))
        Xtr, Xte = features(tr), features(te)
        ytr = tr[target].values.astype(float)
        otr = df_off(tr, offset_col); ote = df_off(te, offset_col)
        o = te.copy(); o["fold"] = fi
        o[f"{prefix}_xgb"] = pred_xgb(train_xgb(Xtr, ytr, otr, gpu, rounds=120 if smoke else 400), Xte, ote)
        o[f"{prefix}_cat"] = pred_cat(train_cat(Xtr, ytr, otr, gpu, iters=150 if smoke else 600), Xte, ote)
        o[f"{prefix}_torch"] = pred_torch(train_torch(Xtr, ytr, otr, device, epochs=20 if smoke else 80), Xte, ote, device)
        o[f"{prefix}_ens"] = o[[f"{prefix}_xgb", f"{prefix}_cat", f"{prefix}_torch"]].mean(axis=1)
        outs.append(o)
        folds.append({"fold": fi, "train": int(len(tr)), "test": int(len(te)), "start": str(d0.date()), "end": str(d1.date()),
                      "test_target_rate": float(te[target].mean())})
        log(f"{prefix} fold {fi}: train {len(tr)} test {len(te)} {d0.date()}..{d1.date()}")
    return (pd.concat(outs, ignore_index=True) if outs else pd.DataFrame()), folds

def df_off(d, col):
    if col is None:
        return np.zeros(len(d))
    return logit(d[col].values)

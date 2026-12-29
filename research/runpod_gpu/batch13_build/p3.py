
# -----------------------------------------------------------------------------
# Stage A: joint team-score models
# -----------------------------------------------------------------------------
FEATS = ["h_pf", "h_pa", "a_pf", "a_pa", "h_pf5", "h_pa5", "a_pf5", "a_pa5", "h_win", "a_win", "h_rest", "a_rest",
         "h_b2b", "a_b2b", "h_gp", "a_gp", "pace_sum", "margin_prior", "total_prior", "season_frac"]

def team_game_rows(H):
    rows = []
    for r in H.itertuples():
        d = pd.Timestamp(r.date).normalize()
        rows.append((r.sport, d, r.home_k, r.away_k, float(r.home_score), float(r.away_score), 1))
        rows.append((r.sport, d, r.away_k, r.home_k, float(r.away_score), float(r.home_score), 0))
    t = pd.DataFrame(rows, columns=["sport", "date", "team", "opp", "pf", "pa", "home"])
    return t.sort_values(["sport", "team", "date"]).reset_index(drop=True)

def team_state_before(tg, sport, team, date):
    g = tg[(tg.sport == sport) & (tg.team == team) & (tg.date < date)]
    if len(g) == 0:
        return None
    pf = g.pf.values; pa = g.pa.values
    w = np.exp(-np.arange(len(g))[::-1] / 12.0)
    ewm = lambda v: float(np.sum(w * v) / np.sum(w))
    rest = (date - g.date.iloc[-1]).days
    return {"pf": ewm(pf), "pa": ewm(pa), "pf5": float(np.mean(pf[-5:])), "pa5": float(np.mean(pa[-5:])),
            "win": float(np.mean(pf > pa)), "rest": float(min(rest, 7)), "b2b": float(rest <= 1), "gp": float(len(g)),
            "last": g.date.iloc[-1]}

def make_features(tg, sport, home, away, date):
    hs = team_state_before(tg, sport, home, date); as_ = team_state_before(tg, sport, away, date)
    if hs is None or as_ is None or hs["gp"] < 3 or as_["gp"] < 3:
        return None
    f = {"h_pf": hs["pf"], "h_pa": hs["pa"], "a_pf": as_["pf"], "a_pa": as_["pa"],
         "h_pf5": hs["pf5"], "h_pa5": hs["pa5"], "a_pf5": as_["pf5"], "a_pa5": as_["pa5"],
         "h_win": hs["win"], "a_win": as_["win"], "h_rest": hs["rest"], "a_rest": as_["rest"],
         "h_b2b": hs["b2b"], "a_b2b": as_["b2b"], "h_gp": hs["gp"], "a_gp": as_["gp"]}
    f["pace_sum"] = (hs["pf"] + hs["pa"] + as_["pf"] + as_["pa"]) / 2
    f["margin_prior"] = (hs["pf"] - hs["pa"]) - (as_["pf"] - as_["pa"])
    f["total_prior"] = (hs["pf"] + as_["pa"] + as_["pf"] + hs["pa"]) / 2
    f["season_frac"] = min(hs["gp"], as_["gp"]) / 82.0
    return f

def build_training_table(H, tg, sport, before_date, max_games=6000):
    g = H[(H.sport == sport) & (H.date < before_date)].sort_values("date")
    g = g.tail(max_games)
    rows = []
    for r in g.itertuples():
        d = pd.Timestamp(r.date).normalize()
        f = make_features(tg, sport, r.home_k, r.away_k, d)
        if f is None: continue
        f.update({"date": d, "home_score": float(r.home_score), "away_score": float(r.away_score), "gid": r.gid})
        rows.append(f)
    return pd.DataFrame(rows)

def fit_predict_scores(train, test, device, gpu, smoke, seed=0):
    """Returns dict model -> (pred_home, pred_away) on test, and train residual stats per model."""
    import xgboost as xgb
    from catboost import CatBoostRegressor
    import torch, torch.nn as nn
    Xtr = train[FEATS].astype(float).values; Xte = test[FEATS].astype(float).values
    out = {}; resid = {}
    rounds = 60 if smoke else 350
    for tgt_i, tgt in enumerate(["home_score", "away_score"]):
        y = train[tgt].astype(float).values
        bst = xgb.train({"device": "cuda" if gpu else "cpu", "max_depth": 4, "eta": 0.04, "subsample": 0.8,
                         "colsample_bytree": 0.8, "objective": "reg:squarederror", "seed": seed, "verbosity": 0},
                        xgb.DMatrix(Xtr, label=y), num_boost_round=rounds)
        out.setdefault("xgb", [None, None])[tgt_i] = bst.predict(xgb.DMatrix(Xte))
        resid.setdefault("xgb", [None, None])[tgt_i] = y - bst.predict(xgb.DMatrix(Xtr))
        cb = CatBoostRegressor(iterations=rounds, depth=5, learning_rate=0.05, loss_function="RMSE", random_seed=seed,
                               task_type="GPU" if gpu else "CPU", verbose=False, allow_writing_files=False)
        cb.fit(Xtr, y)
        out.setdefault("cat", [None, None])[tgt_i] = cb.predict(Xte)
        resid.setdefault("cat", [None, None])[tgt_i] = y - cb.predict(Xtr)
    # torch multi-output MLP
    torch.manual_seed(seed)
    mu = Xtr.mean(0); sd = Xtr.std(0) + 1e-6
    Xt = torch.tensor((Xtr - mu) / sd, dtype=torch.float32, device=device)
    Y = train[["home_score", "away_score"]].astype(float).values
    ym = Y.mean(0); ys = Y.std(0) + 1e-6
    Yt = torch.tensor((Y - ym) / ys, dtype=torch.float32, device=device)
    net = nn.Sequential(nn.Linear(len(FEATS), 64), nn.ReLU(), nn.Dropout(0.1), nn.Linear(64, 32), nn.ReLU(), nn.Linear(32, 2)).to(device)
    opt = torch.optim.Adam(net.parameters(), lr=2e-3, weight_decay=1e-4)
    epochs = 30 if smoke else 250
    n = len(Xt); bs = 256
    for ep in range(epochs):
        perm = torch.randperm(n, device=device)
        net.train()
        for i in range(0, n, bs):
            idx = perm[i:i + bs]
            opt.zero_grad()
            loss = ((net(Xt[idx]) - Yt[idx]) ** 2).mean()
            loss.backward(); opt.step()
    net.eval()
    with torch.no_grad():
        pte = net(torch.tensor((Xte - mu) / sd, dtype=torch.float32, device=device)).cpu().numpy() * ys + ym
        ptr = net(Xt).cpu().numpy() * ys + ym
    out["torch"] = [pte[:, 0], pte[:, 1]]
    resid["torch"] = [Y[:, 0] - ptr[:, 0], Y[:, 1] - ptr[:, 1]]
    out["ens"] = [(out[m][0] + out["cat"][0] + out["torch"][0]) / 3 for m in ["xgb"]] + [(out["xgb"][1] + out["cat"][1] + out["torch"][1]) / 3]
    resid["ens"] = [(resid["xgb"][0] + resid["cat"][0] + resid["torch"][0]) / 3, (resid["xgb"][1] + resid["cat"][1] + resid["torch"][1]) / 3]
    stats = {}
    for m in resid:
        rh, ra = np.asarray(resid[m][0]), np.asarray(resid[m][1])
        # in-sample residuals are optimistic; inflate by sqrt(n/(n-p))
        infl = math.sqrt(len(rh) / max(len(rh) - len(FEATS) - 1, 1))
        stats[m] = {"sd_home": float(np.std(rh) * infl), "sd_away": float(np.std(ra) * infl),
                    "cov": float(np.cov(rh, ra)[0, 1] * infl ** 2)}
    return out, stats

def nb_pmf_matrix(mu, disp, kmax):
    """Negative binomial pmf (mean mu, var = disp*mu) for k=0..kmax; Poisson if disp<=1."""
    from scipy.stats import nbinom, poisson
    mu = np.maximum(np.asarray(mu, float), 0.05)
    ks = np.arange(kmax + 1)
    if disp <= 1.02:
        return poisson.pmf(ks[None, :], mu[:, None])
    p = 1.0 / disp
    n = mu * p / (1 - p)
    return nbinom.pmf(ks[None, :], n[:, None], p)

def joint_probs_discrete(mu_h, mu_a, sd_h, sd_a, cov, kind, team_is_home, thr, kmax):
    """Independent NB margins with correlation adjustment via Gaussian copula-free approximation:
    use bivariate normal for correlated cases; discrete convolution when |corr| small."""
    pass

from scipy.stats import norm

def prob_contract(mu_h, mu_a, st, kind, team_is_home, thr, sport):
    """P(YES) for a team-market contract from predicted means and residual stats (bivariate normal, continuity corrected)."""
    sd_h, sd_a, cov = st["sd_home"], st["sd_away"], st["cov"]
    mu_h = np.asarray(mu_h, float); mu_a = np.asarray(mu_a, float)
    if kind == "total":
        mu = mu_h + mu_a; sd = math.sqrt(max(sd_h ** 2 + sd_a ** 2 + 2 * cov, 1e-6))
        return 1 - norm.cdf((thr - 0.5 - mu) / sd)
    # team-specific
    mu_t = np.where(team_is_home, mu_h, mu_a); mu_o = np.where(team_is_home, mu_a, mu_h)
    if kind == "team_total":
        sd_t = np.where(team_is_home, sd_h, sd_a)
        return 1 - norm.cdf((thr - 0.5 - mu_t) / sd_t)
    mu_m = mu_t - mu_o; sd_m = math.sqrt(max(sd_h ** 2 + sd_a ** 2 - 2 * cov, 1e-6))
    if kind == "moneyline":
        # P(margin >= 1) ; ties resolved in OT -> treat as continuous split at 0
        return 1 - norm.cdf((0.5 - mu_m) / sd_m) if sport not in ("NFL",) else 1 - norm.cdf((0.0 - mu_m) / sd_m)
    if kind == "spread":
        return 1 - norm.cdf((thr - 0.5 - mu_m) / sd_m)
    return np.full(len(mu_h), np.nan)



# -----------------------------------------------------------------------------
# Recorded graded outcomes (fallback only; box-score settlement preferred)
# -----------------------------------------------------------------------------
def load_graded(dd):
    graded = {}
    def put(t, s, r):
        s = str(s).lower(); r = str(r).lower()
        if r in ("hit", "miss", "void"):
            graded.setdefault((t, s), r)
    try:
        rl = pd.read_csv(os.path.join(dd, "real_ticket_legs_export.csv"))
        rl = rl[rl["platform"] == "kalshi"]
        for r in rl.itertuples(index=False):
            put(r.market_or_ticker, r.side, r.leg_result)
    except Exception as e:
        log("real_ticket_legs read failed", e)
    try:
        cl = pd.read_parquet(os.path.join(dd, "kalshi_combo_legs.parquet"))
        for r in cl.itertuples(index=False):
            put(r.market_ticker, r.side, r.outcome)
    except Exception as e:
        log("combo legs read failed", e)
    try:
        for line in open(os.path.join(dd, "legs_all.jsonl")):
            c = json.loads(line)
            put(c.get("ticker"), c.get("side"), c.get("result"))
    except Exception as e:
        log("legs_all read failed", e)
    return graded

PROP_SERIES = None

def load_prop_snapshots(dd):
    s = pd.read_parquet(os.path.join(dd, "kalshi_pregame_snapshots.parquet"))
    s = s[s["pregame"].astype(bool)].copy()
    s["kind"] = s["series"].map(market_kind)
    s = s[s["kind"] == "prop"]
    s["sport_s"] = s["series"].map(series_sport)
    s = s[s["sport_s"].isin(CORE6)]
    parts = s["ticker"].str.split("-")
    s = s[parts.str.len() == 4].copy()
    parts = s["ticker"].str.split("-")
    s["ev"] = parts.str[1]; s["subj"] = parts.str[2]
    s["thr"] = pd.to_numeric(parts.str[3], errors="coerce")
    s = s[s["thr"].notna()]
    s["stat"] = s["series"].map(prop_stat)
    s = s[s["stat"].notna()]
    ev_dates = {e: parse_event(e)[0] for e in s["ev"].unique()}
    s["date"] = s["ev"].map(ev_dates)
    s = s[s["date"].notna()]
    gs = pd.to_datetime(s["game_start_utc"], utc=True, errors="coerce")
    s = s[(s["date"] < CUTOFF) & ~(gs >= pd.Timestamp("2026-12-27T08:00:00Z"))]
    s["side"] = s["side"].str.lower()
    w = s.pivot_table(index=["snapshot_id", "ticker", "series", "sport_s", "stat", "ev", "subj", "thr", "date", "minutes_to_tip"],
                      columns="side", values=["bid", "ask"], aggfunc="first").reset_index()
    w.columns = ["_".join([c for c in col if c]) if isinstance(col, tuple) else col for col in w.columns]
    w = w.rename(columns={"sport_s": "sport", "ask_yes": "yes_ask", "bid_yes": "yes_bid", "ask_no": "no_ask", "bid_no": "no_bid"})
    for c in ["yes_ask", "yes_bid", "no_ask", "no_bid"]:
        if c not in w:
            w[c] = np.nan
    w["ladder"] = w["sport"] + "|" + w["series"] + "|" + w["ev"] + "|" + w["subj"]
    w["game"] = w["sport"] + ":" + w["ev"]
    w = w.sort_values(["ladder", "snapshot_id", "thr"]).reset_index(drop=True)
    return w

def grade_contracts(w, boxes, boxidx, graded):
    """Per ticker: yes outcome (1 if stat >= thr), pid, played flag. DNP -> void."""
    T = w.drop_duplicates("ticker")[["ticker", "series", "sport", "stat", "ev", "subj", "thr", "date"]].copy()
    rows = []
    for r in T.itertuples(index=False):
        m = {"series": r.series, "sport": r.sport, "kind": "prop", "date": r.date, "teams": parse_event(r.ev)[1],
             "subj": r.subj, "thr": r.thr, "sel_team": None, "ticker": r.ticker}
        codes = PRO_TEAMS.get(r.sport, [])
        for c in sorted(codes, key=len, reverse=True):
            if r.subj.startswith(c):
                m["sel_team"] = c; break
        hit, src, pid, pteam = grade_leg(m, "yes", {}, boxidx, graded)
        actual = np.nan; mins = np.nan; margin = np.nan
        if pid is not None and src != "dnp_void":
            row = boxidx.find(r.sport, r.date, r.subj)
            if row is not None:
                actual = float(getattr(row, r.stat)) if pd.notna(getattr(row, r.stat, np.nan)) else np.nan
                mins = float(row.minutes) if pd.notna(row.minutes) else np.nan
                margin = float(getattr(row, "margin", np.nan)) if r.sport == "NBA" else float(row.team_score - row.opp_score)
        if src == "dnp_void":
            hit = None
        rows.append(dict(ticker=r.ticker, yes_hit=hit, grade_src=src, pid=pid, pteam=pteam or m["sel_team"], actual=actual,
                         minutes=mins, margin=margin, void=(src == "dnp_void" or graded.get((r.ticker, "yes")) == "void")))
    G = pd.DataFrame(rows)
    return G

# -----------------------------------------------------------------------------
# Historical player features (strictly earlier games only)
# -----------------------------------------------------------------------------
def build_history(dd, boxes):
    H = {}
    home_map = {}
    for sp, f in (("NBA", "nba_games.parquet"), ("NHL", "nhl_games.parquet")):
        g = pd.read_parquet(os.path.join(dd, f))
        g = g[g["date"].astype(str).str[:10] < CUTOFF]
        for r in g.itertuples(index=False):
            d = str(r.date)[:10]
            home_map[(sp, d, kcode(sp, r.home))] = 1
            home_map[(sp, d, kcode(sp, r.away))] = 0
    for sp, b in boxes.items():
        b = b.copy()
        b["pid"] = b["pid"].astype(str)
        if sp == "NBA":
            b["margin_t"] = pd.to_numeric(b["margin"], errors="coerce")
            b["total_pts"] = pd.to_numeric(b["team_pts"], errors="coerce") + pd.to_numeric(b["opp_pts"], errors="coerce")
            b["blow"] = (b["margin_t"].abs() >= 15).astype(float)
        else:
            b["margin_t"] = pd.to_numeric(b["team_score"], errors="coerce") - pd.to_numeric(b["opp_score"], errors="coerce")
            b["total_pts"] = pd.to_numeric(b["team_score"], errors="coerce") + pd.to_numeric(b["opp_score"], errors="coerce")
            b["blow"] = (b["margin_t"].abs() >= 3).astype(float)
        b["played"] = b["played"].astype(bool)
        H[sp] = b.sort_values(["pid", "date"])
    team_dates = {}
    for sp, b in H.items():
        for t, d in zip(b["team_k"], b["date"]):
            team_dates.setdefault((sp, t), set()).add(d)
    team_dates = {k: sorted(v) for k, v in team_dates.items()}
    return H, home_map, team_dates

STAT_COLS = {"pts", "reb", "ast", "tpm", "stl", "blk", "pra", "goals", "sog"}

def hist_features(H, home_map, team_dates, sp, pid, team, date, stat):
    out = {"n_prior": 0}
    b = H.get(sp)
    if b is None or pid is None or stat not in b.columns:
        return out
    g = b[(b["pid"] == str(pid)) & (b["date"] < date) & (b["played"])]
    n = len(g)
    out["n_prior"] = n
    # rest / b2b from team schedule strictly before date
    td = team_dates.get((sp, team), [])
    prev = [d for d in td if d < date]
    if prev:
        rest = (pd.Timestamp(date) - pd.Timestamp(prev[-1])).days
        out["rest_days"] = float(min(rest, 7)); out["b2b"] = float(rest == 1)
    hv = home_map.get((sp, date, team))
    if hv is not None:
        out["home"] = float(hv)
    if n == 0:
        return out
    x = pd.to_numeric(g[stat], errors="coerce").dropna().values.astype(float)
    mins = pd.to_numeric(g["minutes"], errors="coerce").values.astype(float)
    if len(x):
        mu = float(np.mean(x)); out["prior_mean"] = mu
        var = float(np.var(x, ddof=1)) if len(x) > 1 else np.nan
        out["prior_vmr"] = var / mu if mu > 0 and np.isfinite(var) else np.nan
        out["prior_sd"] = math.sqrt(var) if np.isfinite(var) else np.nan
        p90 = float(np.percentile(x, 90))
        out["prior_p90_rate"] = float(np.mean(x >= max(p90, 1.0)))
        out["prior_breakout_rate"] = float(np.mean(x >= 1.5 * mu)) if mu > 0 else np.nan
        out["prior_dud_rate"] = float(np.mean(x <= 0.5 * mu)) if mu > 0 else np.nan
        out["prior_zero_rate"] = float(np.mean(x <= 0))
        out["prior_skew"] = float(pd.Series(x).skew()) if len(x) > 2 else np.nan
        l5 = x[-5:]
        out["l5_mean"] = float(np.mean(l5))
        out["l5_vs_season"] = float(np.mean(l5) - mu)
    if len(mins):
        out["prior_min_mean"] = float(np.nanmean(mins)); out["prior_min_sd"] = float(np.nanstd(mins, ddof=1)) if len(mins) > 1 else np.nan
        out["l5_min"] = float(np.nanmean(mins[-5:]))
        out["min_trend"] = out["l5_min"] - out["prior_min_mean"]
    bl = g["blow"].values.astype(float)
    out["prior_blowout_rate"] = float(np.nanmean(bl)) if len(bl) else np.nan
    if len(x) == len(bl) and np.nansum(bl) > 0:
        out["stat_in_blowouts"] = float(np.nanmean(x[bl > 0])) - float(np.nanmean(x))
    mg = g["margin_t"].values.astype(float)
    out["prior_margin_mean"] = float(np.nanmean(mg)) if len(mg) else np.nan
    tp = g["total_pts"].values.astype(float)
    out["prior_team_pace"] = float(np.nanmean(tp)) if len(tp) else np.nan
    out["dnp_rate_prior"] = float(1 - b[(b["pid"] == str(pid)) & (b["date"] < date)]["played"].mean())
    return out

# -----------------------------------------------------------------------------
# Ladder-implied survival curves (leave-one-rung-out)
# -----------------------------------------------------------------------------
KMAX = 60
_KG = np.arange(0, KMAX + 1)

def _nb_surv(mu, alpha):
    from scipy.stats import nbinom
    mu = max(mu, 1e-3); alpha = max(alpha, 1e-6)
    n = 1.0 / alpha; p = n / (n + mu)
    # S[k] = P(X >= k) = sf(k-1)
    S = np.ones(KMAX + 1)
    S[1:] = nbinom.sf(_KG[1:] - 1, n, p)
    return S

def _pois_surv(mu):
    from scipy.stats import poisson
    S = np.ones(KMAX + 1); S[1:] = poisson.sf(_KG[1:] - 1, max(mu, 1e-3))
    return S

def _zip_surv(mu, pi):
    from scipy.stats import poisson
    S = np.ones(KMAX + 1)
    S[1:] = (1 - pi) * poisson.sf(_KG[1:] - 1, max(mu, 1e-3))
    return S

def _gamma_pois_surv(shape, scale):
    # Gamma-Poisson mixture == NB
    mu = shape * scale
    alpha = 1.0 / max(shape, 1e-6)
    return _nb_surv(mu, alpha)

_MU_GRID = np.exp(np.linspace(np.log(0.05), np.log(50), 70))
_AL_GRID = np.concatenate([[1e-6], np.exp(np.linspace(np.log(0.01), np.log(5), 22))])
_PI_GRID = np.linspace(0, 0.6, 13)
_NB_TABLE = None
_POIS_TABLE = None
_ZIP_TABLE = None

def _tables():
    global _NB_TABLE, _POIS_TABLE, _ZIP_TABLE
    if _NB_TABLE is None:
        _NB_TABLE = np.stack([np.stack([_nb_surv(m, a) for a in _AL_GRID]) for m in _MU_GRID])  # [mu, al, k]
        _POIS_TABLE = np.stack([_pois_surv(m) for m in _MU_GRID])
        _ZIP_TABLE = np.stack([np.stack([_zip_surv(m, pi) for pi in _PI_GRID]) for m in _MU_GRID])
    return _NB_TABLE, _POIS_TABLE, _ZIP_TABLE

def _fit_family(ks, ps, fam):
    NB, PO, ZP = _tables()
    y = logit(ps)
    ks = np.asarray(ks, int)
    if fam == "nb":
        pred = NB[:, :, ks]  # [mu, al, rungs]
        err = ((logit(pred) - y) ** 2).mean(-1)
        i, j = np.unravel_index(np.argmin(err), err.shape)
        return float(err[i, j]), ("nb", float(_MU_GRID[i]), float(_AL_GRID[j]))
    if fam == "pois":
        pred = PO[:, ks]
        err = ((logit(pred) - y) ** 2).mean(-1)
        i = int(np.argmin(err))
        return float(err[i]), ("pois", float(_MU_GRID[i]), 0.0)
    pred = ZP[:, :, ks]
    err = ((logit(pred) - y) ** 2).mean(-1)
    i, j = np.unravel_index(np.argmin(err), err.shape)
    return float(err[i, j]), ("zip", float(_MU_GRID[i]), float(_PI_GRID[j]))

def _surv_of(params, k):
    fam, a, b = params
    if fam == "nb":
        S = _nb_surv(a, b)
    elif fam == "pois":
        S = _pois_surv(a)
    else:
        S = _zip_surv(a, b)
    k = int(min(max(k, 0), KMAX))
    return float(S[k])

def ladder_loo(ks, mids):
    """Leave-one-rung-out implied survival probability for each rung of a ladder (>=3 rungs)."""
    ks = np.asarray(ks, int); mids = np.asarray(mids, float)
    n = len(ks)
    out = np.full(n, np.nan); fams = [None] * n; disp = np.full(n, np.nan)
    if n < 3:
        return out, fams, disp
    for j in range(n):
        o = [i for i in range(n) if i != j]
        kk = ks[o]; pp = np.clip(mids[o], 0.005, 0.995)
        ok = np.isfinite(pp)
        kk, pp = kk[ok], pp[ok]
        if len(kk) < 2:
            continue
        best = None
        for fam in ("pois", "nb", "zip"):
            e, prm = _fit_family(kk, pp, fam)
            # small complexity penalty for 2-parameter families when only 2 other rungs
            pen = 0.0 if fam == "pois" else (0.02 if len(kk) <= 2 else 0.005)
            if best is None or e + pen < best[0]:
                best = (e + pen, prm)
        prm = best[1]
        out[j] = _surv_of(prm, ks[j]); fams[j] = prm[0]
        disp[j] = prm[2] if prm[0] != "pois" else 0.0
    return out, fams, disp

def ladder_full_fit(ks, mids):
    ks = np.asarray(ks, int); mids = np.clip(np.asarray(mids, float), 0.005, 0.995)
    ok = np.isfinite(mids)
    if ok.sum() < 2:
        return None, np.nan
    best = None
    for fam in ("pois", "nb", "zip"):
        e, prm = _fit_family(ks[ok], mids[ok], fam)
        if best is None or e < best[0]:
            best = (e, prm)
    return best[1], best[0]

def mid_prob(ya, yb):
    ya = np.asarray(ya, float); yb = np.asarray(yb, float)
    m = (ya + yb) / 2
    bad = ~(yb > 0) | ~(ya < 1)
    m = np.where(bad, ya, m)
    return m

def rung_bucket(a):
    a = np.asarray(a, float)
    return np.select([a >= 0.80, a >= 0.60, a >= 0.35, a >= 0.10], ["safe_ge80", "upper_mid_60_79", "core_mid_35_59", "right_tail_10_34"], "longshot_lt10")

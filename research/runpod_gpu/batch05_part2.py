

# ============================================================================= stage A
def smoke_sample(df, per_sport):
    parts = []
    for sp, g in df.groupby("sport"):
        gids = pd.Series(g.gid.unique())
        if len(g) > per_sport:
            frac = per_sport / len(g)
            keep = set(gids.sample(max(1, int(len(gids) * frac)), random_state=3))
            g = g[g.gid.isin(keep)]
        parts.append(g)
    return pd.concat(parts, ignore_index=True)

def prepare(paths, smoke):
    hist = load_history(paths)
    fwd = load_forward(paths)
    aux = load_aux(paths)
    lut, finals = prior_player_stats(hist)
    hist = attach_prior(hist, lut, finals, use_finals=False)
    fwd = attach_prior(fwd, lut, finals, use_finals=True)
    if len(aux):
        aux["bf_mean"] = np.nan; aux["bf_sd"] = np.nan
    if smoke:
        hist = smoke_sample(hist, 6000)
        fwd = smoke_sample(fwd, 3000)
        if len(aux):
            aux = smoke_sample(aux, 2000)
    hist = build_model_prob(hist)
    fwd = build_model_prob(fwd)
    if len(aux):
        aux = build_model_prob(aux)
    hist = add_features(hist)
    fwd = add_features(fwd)
    if len(aux):
        aux = add_features(aux)
    train_all = pd.concat([hist, aux], ignore_index=True) if len(aux) else hist
    train_all["gid"] = train_all.gid.astype(str)
    return hist, fwd, aux, train_all

def stage_a(train_all, fwd, cols, ckpt, smoke, force=False):
    folds = make_folds(train_all.date, smoke)
    log("folds:", [(f[0], str(f[1].date()), str(f[2].date())) for f in folds])
    oos_parts = []
    for name, t0, t1 in folds:
        fp = os.path.join(ckpt, f"oos_{name}.parquet")
        if os.path.exists(fp) and not force:
            oos_parts.append(pd.read_parquet(fp)); log(f"  {name}: resumed from checkpoint"); continue
        tr, te, ov = split_fold(train_all, t0, t1)
        te_eval = te[te.real_ask.astype(bool)]
        if len(tr) < 500 or len(te_eval) < 50:
            log(f"  {name}: skipped (train {len(tr)}, test {len(te_eval)})"); continue
        log(f"  {name}: train {len(tr)} test {len(te_eval)} (gid overlap removed {ov})")
        out, info = train_ensemble(tr, {"te": te_eval}, cols, name)
        res = out["te"]; res["fold"] = name
        atomic_save_df(res, fp)
        atomic_save_json(dict(info, train_n=len(tr), test_n=len(te_eval), gid_overlap_removed=ov),
                         os.path.join(ckpt, f"oos_{name}.json"))
        oos_parts.append(res)
    oos = pd.concat(oos_parts, ignore_index=True) if oos_parts else pd.DataFrame()
    fp = os.path.join(ckpt, "forward_final.parquet")
    if os.path.exists(fp) and not force:
        fw = pd.read_parquet(fp); log("  final/forward: resumed from checkpoint")
    else:
        fstart = fwd.date.min()
        tr = train_all[(train_all.date < fstart) & ~train_all.gid.isin(set(fwd.gid))]
        log(f"  final model: train {len(tr)} -> forward {len(fwd)}")
        out, info = train_ensemble(tr, {"fwd": fwd}, cols, "FINAL")
        fw = out["fwd"]; fw["fold"] = "FINAL"
        atomic_save_df(fw, fp)
        atomic_save_json(dict(info, train_n=len(tr), forward_n=len(fwd)), os.path.join(ckpt, "forward_final.json"))
    return oos, fw, folds

# ============================================================================= stage B
def load_real_kalshi(paths):
    frames = []
    if "loss_legs" in paths:
        rows = [json.loads(l) for l in open(safe_path(paths["loss_legs"]))]
        L = pd.DataFrame(rows)
        d = pd.DataFrame({
            "src": "loss_autopsy", "sport": norm_sport(L.sport), "side": L.side.astype(str).str.upper(),
            "ticker": L.ticker.astype(str), "market_raw": L.market.astype(str),
            "date": pd.to_datetime(L.date, errors="coerce"), "gid": L.event_id.astype(str),
            "ask": pd.to_numeric(L.ask, errors="coerce"), "fill": pd.to_numeric(L.ask, errors="coerce"),
            "model": pd.to_numeric(L.model_p, errors="coerce"), "cal": pd.to_numeric(L.cal_p, errors="coerce"),
            "close": np.nan, "result": L.result.astype(str).str.lower(),
            "prot": L.market.astype(str).str.contains("PROT"),
        })
        frames.append(d)
    if "tickets_csv" in paths:
        T = pd.read_csv(safe_path(paths["tickets_csv"]))
        T = T[T.platform.astype(str).str.lower() == "kalshi"]
        side = T.side.astype(str).str.lower().map({"yes": "YES", "more": "YES", "no": "NO", "less": "NO"})
        ts = pd.to_datetime(T.time_placed_utc, errors="coerce", utc=True).dt.tz_convert("America/Los_Angeles").dt.tz_localize(None)
        fill = pd.to_numeric(T.fill_price, errors="coerce"); close = pd.to_numeric(T.closing_market_price, errors="coerce")
        d = pd.DataFrame({
            "src": "real_ticket_export", "sport": norm_sport(T.sport), "side": side,
            "ticker": T.market_or_ticker.astype(str), "market_raw": T.market_or_ticker.astype(str).str.split("-").str[0],
            "date": ts.dt.normalize(), "gid": T.game_or_event.astype(str) + "|" + ts.dt.strftime("%Y-%m-%d").fillna(""),
            "ask": fill.fillna(close), "fill": fill, "model": pd.to_numeric(T.model_prob, errors="coerce"),
            "cal": np.nan, "close": close, "result": T.leg_result.astype(str).str.lower(),
            "prot": T.is_protected.astype(str).str.lower().eq("yes") | T.market_or_ticker.astype(str).str.contains("PROT"),
        })
        frames.append(d)
    if not frames:
        return pd.DataFrame()
    R = pd.concat(frames, ignore_index=True)
    R = R[R.sport.isin(CORE) & R.side.isin(["YES", "NO"]) & R.result.isin(["hit", "miss"]) & R.date.notna()].copy()
    R["hit"] = (R.result == "hit").astype(int)
    R = R.sort_values("date").drop_duplicates(["src", "ticker", "side"], keep="first").reset_index(drop=True)
    R["price"] = R.fill.fillna(R.ask)
    R = R[R.price.notna() & (R.price > 0.01) & (R.price < 0.995)].reset_index(drop=True)
    fair = R.close.where(R.close.notna(), R.cal.where(R.cal.notna(), R.model))
    R["fair_ref"] = fair
    R["fill_over_fair_real"] = R.price / fair
    R["p_model"] = R.model.where(R.model.notna(), R.cal)
    R["band"] = band_of(R.price.values)
    return R

TICKER_MARKET = {"PTS": "pts", "REB": "reb", "AST": "ast", "3PT": "tpm", "RECYDS": "player_reception_yds",
                 "RSHYDS": "player_rush_yds", "REC": "player_receptions", "NHLPTS": "player_points",
                 "NHLGOAL": "player_goals", "NHLAST": "player_assists"}

def real_market_name(sport, raw):
    raw = str(raw).upper()
    if sport == "NHL":
        for k in ("NHLPTS", "NHLGOAL", "NHLAST"):
            if k in raw:
                return TICKER_MARKET[k]
    for k in ("RECYDS", "RSHYDS"):
        if k in raw:
            return TICKER_MARKET[k]
    for k in ("PTS", "REB", "AST", "3PT"):
        if raw.endswith(k) or raw.endswith(k + "PROT"):
            return TICKER_MARKET[k]
    if "TOTAL" in raw:
        return "total"
    if "SPREAD" in raw:
        return "spread"
    if "GAME" in raw:
        return "moneyline" if sport == "NCAAB" else "game"
    return raw.lower()

def score_real_with_final(R, train_all, fwd, cols, ckpt, force=False):
    fp = os.path.join(ckpt, "real_kalshi_scored.parquet")
    if os.path.exists(fp) and not force:
        log("  real Kalshi scoring: resumed from checkpoint"); return pd.read_parquet(fp)
    if len(R) == 0:
        return R
    X = pd.DataFrame(index=R.index)
    X["sport"] = R.sport.values; X["side"] = R.side.values
    X["market"] = [real_market_name(s, m) for s, m in zip(R.sport, R.market_raw)]
    X["date"] = R.date.values; X["gid"] = "REAL|" + R.gid.astype(str)
    X["ask"] = R.price.values
    X["fair"] = R.fair_ref.fillna(R.price).values
    X["hit"] = R.hit.values
    X["line"] = np.nan; X["line_eff"] = np.nan
    X["f_p_model"] = R.p_model.values
    X["price_source"] = "kalshi_real"
    X["source"] = "fs_parlay_forward_legs"
    X["real_ask"] = True
    X["player_key"] = ""
    X = build_model_prob(X)
    X = add_features(X)
    fstart = fwd.date.min()
    tr = train_all[(train_all.date < fstart) & ~train_all.gid.isin(set(fwd.gid))]
    out, info = train_ensemble(tr, {"real": X}, cols, "FINAL(real)")
    S = out["real"]
    for c in ["src", "ticker", "price", "fair_ref", "fill_over_fair_real", "model", "cal", "close", "prot"]:
        S[c] = R[c].values
    S["gid"] = R.gid.astype(str).values
    atomic_save_df(S, fp)
    return S

def fit_floors(train_df):
    d = train_df[train_df.real_ask.astype(bool)]
    if len(d) == 0:
        return {}
    gap = d.hit.values.astype(float) - d.ask.values.astype(float)
    tmp = pd.DataFrame({"sport": d.sport.astype(str).values, "side": d.side.astype(str).str.upper().values,
                        "band": d.band.astype(str).values, "gap": gap})
    ss = tmp.groupby(["sport", "side"]).gap.agg(["sum", "size"])
    ssb = tmp.groupby(["sport", "side", "band"]).gap.agg(["sum", "size"])
    out_ss = {k: float(r["sum"] / (r["size"] + 200.0)) for k, r in ss.iterrows()}
    out = {}
    for k, r in ssb.iterrows():
        prior = out_ss.get((k[0], k[1]), 0.0)
        out[k] = float((r["sum"] + 100.0 * prior) / (r["size"] + 100.0))
    return out

def attach_floor_gap_wf(oos, train_all, folds):
    gaps = np.full(len(oos), np.nan)
    fmap = {f[0]: f[1] for f in folds}
    for name, idx in oos.groupby("fold").indices.items():
        t0 = fmap.get(name)
        if t0 is None:
            continue
        fl = fit_floors(train_all[train_all.date < t0])
        sub = oos.iloc[idx]
        gaps[idx] = [fl.get((s, d, b), 0.0) for s, d, b in zip(sub.sport.astype(str), sub.side.astype(str).str.upper(),
                                                             sub.band.astype(str))]
    oos = oos.copy(); oos["floor_gap"] = gaps
    return oos

def attach_floor_gap_final(df, train_all, fwd):
    fstart = fwd.date.min()
    fl = fit_floors(train_all[train_all.date < fstart])
    df = df.copy()
    df["floor_gap"] = [fl.get((s, d, b), 0.0) for s, d, b in zip(df.sport.astype(str), df.side.astype(str).str.upper(),
                                                              df.band.astype(str))]
    return df, fl

def unc_thresholds(oos, folds):
    order = [f[0] for f in folds]
    thr = {}
    for i, name in enumerate(order):
        prev = oos[oos.fold.isin(order[:i])] if i > 0 else oos[oos.fold == name]
        if len(prev) < 50:
            prev = oos
        thr[name] = {str(q): float(prev.unc_all.quantile(1 - q)) for q in (0.10, 0.20, 0.30)}
    return thr

def apply_unc_wf(oos, thr):
    oos = oos.copy()
    for q in (0.10, 0.20, 0.30):
        t = oos.fold.map(lambda f: thr.get(f, {}).get(str(q), np.inf)).values.astype(float)
        oos[f"keep_unc{int(q*100)}"] = oos.unc_all.values <= t
    return oos

def apply_unc_final(df, oos):
    df = df.copy()
    for q in (0.10, 0.20, 0.30):
        t = float(oos.unc_all.quantile(1 - q)) if len(oos) else np.inf
        df[f"keep_unc{int(q*100)}"] = df.unc_all.values <= t
    return df

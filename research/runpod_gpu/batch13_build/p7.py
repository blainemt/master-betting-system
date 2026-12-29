
# -----------------------------------------------------------------------------
# main
# -----------------------------------------------------------------------------
def choose_decision_snapshots(W):
    """Per event choose the snapshot whose minutes_to_tip is closest to 60 (prefer 15..360)."""
    e = W[["sport", "event", "snapshot_id", "snap_ts", "minutes_to_tip"]].drop_duplicates(["event", "snapshot_id"]).copy()
    e["ok"] = (e.minutes_to_tip >= 15) & (e.minutes_to_tip <= 360)
    e["dist"] = (e.minutes_to_tip - DEC_TARGET_MIN).abs() + np.where(e.ok, 0, 1e6)
    e = e.sort_values(["event", "dist", "snap_ts"]).drop_duplicates("event", keep="first")
    return e[["sport", "event", "snapshot_id", "snap_ts", "minutes_to_tip"]]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch13/data")
    ap.add_argument("--out-dir", default="/root/batch13/out")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--mc-trials", type=int, default=6000000)
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    dd = args.data_dir
    import torch
    gpu = torch.cuda.is_available() and not args.cpu
    device = torch.device("cuda" if gpu else "cpu")
    env = {"torch": torch.__version__, "cuda_available": bool(torch.cuda.is_available()), "device_used": str(device),
           "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None}
    try:
        import xgboost; env["xgboost"] = xgboost.__version__
    except Exception: pass
    try:
        import catboost; env["catboost"] = catboost.__version__
    except Exception: pass
    env["numpy"] = np.__version__; env["pandas"] = pd.__version__
    log("env", env)
    if not gpu: log("WARNING: CUDA not available")
    script_sha = sha256_file(os.path.abspath(__file__))
    manifest = []
    for fn in sorted(os.listdir(dd)):
        p = os.path.join(dd, fn)
        if os.path.isfile(p):
            manifest.append({"file": fn, "bytes": os.path.getsize(p), "sha256": sha256_file(p)})

    graded, n_conflict, rec_px, legs_all, combo_legs, rt_export = load_graded(dd)
    log("graded tickers", len(graded), "conflicts", n_conflict)
    H, fin = load_scores(dd, legs_all)
    log("history games", H.groupby("sport").size().to_dict(), "finals", len(fin))
    W = load_snapshots(dd)
    log("snapshot market rows", len(W), "snapshots", W.snapshot_id.nunique())

    team_meta = {}
    all_t = set(W.ticker.unique()) | set(rec_px.t.astype(str).unique()) | set(graded.keys())
    for t in all_t:
        m = parse_market(t)
        if m and m["kind"] in ("moneyline", "spread", "total", "team_total") and m["sport"] in CORE:
            team_meta[t] = m
    Wt = W[W.ticker.isin(team_meta.keys())].copy()
    ev = Wt[["sport", "event", "gdate"]].drop_duplicates("event").copy()
    ev["tdate"] = [parse_event(e)[0] for e in ev.event]
    ev["teams"] = [parse_event(e)[1] for e in ev.event]
    ev = ev[ev.tdate.notna() & (ev.tdate < CUTOFF)]
    Wt = Wt[Wt.event.isin(set(ev.event))]
    ev_scores, score_stats = build_event_scores(ev, H, fin)
    log("snapshot team events", len(ev), ev.groupby("sport").size().to_dict(), "score match", score_stats)

    settle = {}; settle_src = {}
    agree = {"score_agrees_graded": 0, "score_conflicts_graded": 0}
    for t, m in team_meta.items():
        y, src = settle_yes(m, ev_scores, graded, t)
        if src in agree: agree[src] += 1
        if y is not None:
            settle[t] = y; settle_src[t] = src
    log("settled team tickers", len(settle), agree)

    dec = choose_decision_snapshots(Wt)
    D = Wt.merge(dec[["event", "snapshot_id"]], on=["event", "snapshot_id"])
    D = D[D.yes_ask.notna() & D.no_ask.notna() & (D.yes_ask > 0) & (D.yes_ask < 1) & (D.no_ask > 0) & (D.no_ask < 1)]
    log("decision rows", len(D), "events", D.event.nunique(), "median minutes_to_tip", float(D.minutes_to_tip.median()))

    # ---------------- Stage A: models
    tg = team_game_rows(H)
    model_events = []
    for r in ev.itertuples():
        if r.sport not in ("NBA", "NHL"): continue
        sc = ev_scores.get((r.sport, r.event))
        a, b = split_teams(r.teams, r.sport)
        if not a or not b: continue
        home = sc["home"] if sc and sc.get("home") else None
        away = sc["away"] if sc and sc.get("away") else None
        model_events.append({"sport": r.sport, "event": r.event, "tdate": r.tdate, "team_a": a, "team_b": b, "home": home, "away": away})
    ME = pd.DataFrame(model_events)
    ME["home_assumed"] = ME.home.isna()
    ME["home"] = ME.home.fillna(ME.team_b); ME["away"] = ME.away.fillna(ME.team_a)
    log("model events", len(ME), "home assumed from ticker order", int(ME.home_assumed.sum()))

    preds = {}
    fold_logs = []
    for sport in ["NBA", "NHL"]:
        ms = ME[ME.sport == sport]
        if not len(ms): continue
        dates = sorted(ms.tdate.unique())
        n_blocks = 2 if args.smoke else 4
        blocks = np.array_split(np.array(dates), n_blocks)
        for bi, blk in enumerate(blocks):
            if not len(blk): continue
            bstart = pd.Timestamp(blk[0]); bend = pd.Timestamp(blk[-1])
            train = build_training_table(H, tg, sport, bstart)
            test_rows = []
            for r in ms[(ms.tdate >= bstart) & (ms.tdate <= bend)].itertuples():
                f = make_features(tg, sport, r.home, r.away, r.tdate)
                if f is None: continue
                f["event"] = r.event; test_rows.append(f)
            if not test_rows or len(train) < 100: continue
            test = pd.DataFrame(test_rows)
            out, stats = fit_predict_scores(train, test, device, gpu, args.smoke)
            for i, e_ in enumerate(test.event.values):
                preds[(sport, e_)] = {m: (float(out[m][0][i]), float(out[m][1][i])) for m in out}
                preds[(sport, e_)]["stats"] = stats
                preds[(sport, e_)]["fold"] = bi
            acc = {}
            for m in out:
                errs_h, errs_a = [], []
                for i, e_ in enumerate(test.event.values):
                    sc = ev_scores.get((sport, e_))
                    if sc and sc.get("home"):
                        errs_h.append(sc["scores"][sc["home"]] - out[m][0][i]); errs_a.append(sc["scores"][sc["away"]] - out[m][1][i])
                if errs_h:
                    acc[m] = {"rmse_home": float(np.sqrt(np.mean(np.square(errs_h)))), "rmse_away": float(np.sqrt(np.mean(np.square(errs_a)))), "n": len(errs_h)}
            fold_logs.append({"sport": sport, "fold": bi, "test_start": str(bstart.date()), "test_end": str(bend.date()),
                              "train_games": int(len(train)), "train_max_date": str(train.date.max().date()), "test_events": int(len(test)),
                              "score_rmse": acc, "resid_stats": stats["ens"]})
            assert train.date.max() < bstart, "walk-forward leak"
            log(f"{sport} fold {bi} {bstart.date()}..{bend.date()} train {len(train)} test {len(test)}")

    # ---------------- candidate rows (side-level) at decision snapshot
    books = BookLadders(dd)
    home_of = {(r.sport, r.event): (r.home, r.away, r.team_a, r.team_b) for r in ME.itertuples()}
    cand = []
    for r in D.itertuples():
        m = team_meta.get(r.ticker)
        if m is None: continue
        y = settle.get(r.ticker)
        pr = preds.get((r.sport, r.event))
        hk = home_of.get((r.sport, r.event))
        base = {"sport": r.sport, "event": r.event, "ticker": r.ticker, "kind": m["kind"], "sel_team": m["sel_team"], "thr": m["thr"],
                "gdate": r.gdate, "snapshot_id": r.snapshot_id, "snap_ts": r.snap_ts, "minutes_to_tip": r.minutes_to_tip,
                "yes_ask": float(r.yes_ask), "no_ask": float(r.no_ask), "yes_bid": float(r.yes_bid) if np.isfinite(r.yes_bid) else np.nan,
                "yes_won": y, "settle_src": settle_src.get(r.ticker)}
        team_is_home = None
        if hk and m["sel_team"] is not None:
            team_is_home = int(m["sel_team"] == hk[0])
        base["sel_is_home"] = team_is_home
        for mdl in ["ens", "xgb", "cat", "torch"]:
            p = np.nan
            if pr is not None and hk is not None and (m["kind"] == "total" or team_is_home is not None):
                mu_h, mu_a = pr[mdl]
                p = float(prob_contract(np.array([mu_h]), np.array([mu_a]), pr["stats"][mdl], m["kind"],
                                        np.array([bool(team_is_home)]) if team_is_home is not None else np.array([True]),
                                        m["thr"] if m["thr"] is not None else 0, r.sport)[0])
            base[f"p_{mdl}"] = p
        pb, bkind = np.nan, None
        if hk and r.sport in PRO_TEAMS and (m["kind"] == "total" or m["sel_team"] is not None):
            try:
                pb, bkind = books.prob(r.sport, parse_event(r.event)[0], hk[2], hk[3], r.snap_ts,
                                       m["kind"], m["sel_team"], m["thr"] if m["thr"] is not None else 0, hk[0])
            except Exception:
                pb = np.nan
        base["p_book"] = pb; base["book_kind"] = bkind
        cand.append(base)
    C = pd.DataFrame(cand)
    log("candidate markets", len(C), "with model", int(C.p_ens.notna().sum()), "with book", int(C.p_book.notna().sum()),
        "settled", int(C.yes_won.notna().sum()))

    tt_rows = []
    rp = rec_px.copy()
    rp["meta"] = rp.t.map(lambda t: team_meta.get(t))
    rp = rp[[m is not None and m["kind"] == "team_total" for m in rp.meta]]
    rp = rp.groupby(["t", "side"]).ask.median().reset_index()
    for r in rp.itertuples():
        m = team_meta[r.t]
        if m["sport"] not in ("NBA", "NHL"):
            continue
        y = settle.get(r.t)
        pr = preds.get((m["sport"], m["event"])); hk = home_of.get((m["sport"], m["event"]))
        if y is None or pr is None or hk is None or m["sel_team"] is None: continue
        team_is_home = int(m["sel_team"] == hk[0])
        row = {"sport": m["sport"], "event": m["event"], "ticker": r.t, "kind": "team_total", "sel_team": m["sel_team"], "thr": m["thr"],
               "gdate": m["tdate"], "snapshot_id": None, "snap_ts": None, "minutes_to_tip": np.nan, "sel_is_home": team_is_home,
               "yes_won": y, "settle_src": settle_src.get(r.t), "p_book": np.nan}
        for mdl in ["ens", "xgb", "cat", "torch"]:
            mu_h, mu_a = pr[mdl]
            row[f"p_{mdl}"] = float(prob_contract(np.array([mu_h]), np.array([mu_a]), pr["stats"][mdl], "team_total", np.array([bool(team_is_home)]),
                                                m["thr"], m["sport"])[0])
        row["yes_ask"] = float(r.ask) if r.side == "yes" else np.nan
        row["no_ask"] = float(r.ask) if r.side == "no" else np.nan
        tt_rows.append(row)
    TT = pd.DataFrame(tt_rows)
    log("team total recorded rows", len(TT))

    def side_rows(df):
        out = []
        for r in df.itertuples():
            for side in ["yes", "no"]:
                ask = r.yes_ask if side == "yes" else r.no_ask
                if not (np.isfinite(ask) and 0 < ask < 1): continue
                if r.yes_won is None or (isinstance(r.yes_won, float) and not np.isfinite(r.yes_won)): continue
                win = int(r.yes_won) if side == "yes" else 1 - int(r.yes_won)
                d = {"sport": r.sport, "event": r.event, "ticker": r.ticker, "kind": r.kind, "side": side, "ask": float(ask),
                     "win": win, "gdate": pd.Timestamp(r.gdate), "sel_is_home": r.sel_is_home if r.sel_is_home is not None else np.nan,
                     "thr": r.thr}
                for mdl in ["ens", "xgb", "cat", "torch"]:
                    py = getattr(r, f"p_{mdl}")
                    d[f"p_{mdl}"] = py if side == "yes" else (1 - py if np.isfinite(py) else np.nan)
                pb = r.p_book
                d["p_book"] = pb if side == "yes" else (1 - pb if np.isfinite(pb) else np.nan)
                out.append(d)
        return pd.DataFrame(out)
    S = side_rows(C)
    ST = side_rows(TT) if len(TT) else pd.DataFrame()
    S_all = pd.concat([S, ST], ignore_index=True) if len(ST) else S
    fee = fee_of(S_all.ask.values)
    S_all["edge_model"] = S_all.p_ens - S_all.ask - fee
    S_all["edge_xgb"] = S_all.p_xgb - S_all.ask - fee
    S_all["edge_cat"] = S_all.p_cat - S_all.ask - fee
    S_all["edge_torch"] = S_all.p_torch - S_all.ask - fee
    S_all["edge_book"] = S_all.p_book - S_all.ask - fee
    S_all["edge_blend"] = np.where(S_all.p_book.notna() & S_all.p_ens.notna(), 0.5 * S_all.p_ens + 0.5 * S_all.p_book,
                                  np.where(S_all.p_ens.notna(), S_all.p_ens, np.nan)) - S_all.ask - fee
    S_all["event_key"] = S_all.sport + ":" + S_all.event
    log("side-level settled candidates", len(S_all), S_all.groupby(["sport", "kind"]).size().to_dict())

    acc_rows = []
    mm = S_all[S_all.p_ens.notna() & (S_all.side == "yes")]
    for (sport, kind), g in mm.groupby(["sport", "kind"]):
        for part, gg in [("wf", g[g.gdate < FWD_START]), ("forward", g[g.gdate >= FWD_START]), ("all", g)]:
            if len(gg) < 5: continue
            row = {"sport": sport, "kind": kind, "part": part, "n": int(len(gg)), "events": int(gg.event.nunique()),
                   "logloss_kalshi_ask": logloss(gg.win, gg.ask), "brier_kalshi_ask": brier(gg.win, gg.ask)}
            for mdl in ["ens", "xgb", "cat", "torch"]:
                ok = gg[f"p_{mdl}"].notna()
                row[f"logloss_{mdl}"] = logloss(gg.win[ok], gg[f"p_{mdl}"][ok]) if ok.sum() >= 5 else None
            okb = gg.p_book.notna()
            row["n_book"] = int(okb.sum())
            row["logloss_book_open"] = logloss(gg.win[okb], gg.p_book[okb]) if okb.sum() >= 5 else None
            row["logloss_kalshi_ask_on_book_subset"] = logloss(gg.win[okb], gg.ask[okb]) if okb.sum() >= 5 else None
            acc_rows.append(row)
    log("accuracy rows", len(acc_rows))

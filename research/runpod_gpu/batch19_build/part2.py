
# =============================================================================
# Affected contracts: quote path around each flip (pre-flip quote, post-flip quotes, final pregame quote)
# =============================================================================
LAT_BUCKETS = [(0, 30, "0-30m"), (30, 60, "30-60m"), (60, 120, "60-120m"), (120, 240, "120-240m"), (240, 1e9, "240m+")]
def lat_bucket(m):
    for a, b, n in LAT_BUCKETS:
        if a <= m < b:
            return n
    return "240m+"

def build_events(W, F, G, mapper, BS, ev2book, cov, tag):
    """One row per (flip, ticker, post-flip snapshot). Beneficiary side defined by shock direction."""
    if F is None or not len(F):
        return pd.DataFrame()
    gi = G.set_index("ticker")
    by_ev = {ev: g for ev, g in W.groupby("ev")}
    out = []
    n_pairs = 0; n_no_post = 0; n_no_pre = 0
    for f in F.itertuples(index=False):
        g = by_ev.get(f.ev)
        if g is None:
            continue
        for tk, q in g.groupby("ticker", sort=False):
            ts = q.ts_ns.values
            j_post = int(np.searchsorted(ts, f.flip_ns, side="left"))  # first snapshot with ts >= flip
            if j_post >= len(q):
                n_no_post += 1; continue
            j_pre = j_post - 1
            has_pre = j_pre >= 0
            if not has_pre:
                n_no_pre += 1
            meta = q.iloc[0]
            kind = meta.kind
            # beneficiary YES direction
            ben = None; role = None
            if f.shock_type == "injury":
                hurt_is_team = (f.direction == "neg")  # negative shock hurts f.team
                if kind in ("moneyline", "spread"):
                    if meta.sel_team == f.team: ben = -1 if hurt_is_team else +1; role = "team_hurt" if hurt_is_team else "team_benefit"
                    elif meta.sel_team == f.opp: ben = +1 if hurt_is_team else -1; role = "opp_benefit" if hurt_is_team else "opp_hurt"
                elif kind == "total":
                    ben = -1 if hurt_is_team else +1; role = "total"
                elif kind == "prop":
                    pid, pteam = mapper.pid_of(meta.sport, meta.date, meta.subj)
                    if pteam is None:
                        pteam = meta.sel_team
                    if pid is not None and pid == f.pid:
                        ben = -1 if hurt_is_team else +1; role = "own_prop"
                    elif pteam == f.team:
                        ben = +1 if hurt_is_team else -1; role = "teammate_prop"
                    elif pteam == f.opp:
                        ben = None; role = "opp_prop"
            else:  # book shock: f.team = team whose book win prob rose
                if kind in ("moneyline", "spread"):
                    if meta.sel_team == f.team: ben = +1; role = "team_benefit"
                    elif meta.sel_team == f.opp: ben = -1; role = "opp_hurt"
                elif kind == "prop":
                    pid, pteam = mapper.pid_of(meta.sport, meta.date, meta.subj)
                    if pteam is None:
                        pteam = meta.sel_team
                    if pteam == f.team: ben = +1; role = "prop_benefit_team"
                    elif pteam == f.opp: ben = -1; role = "prop_hurt_team"
            if ben is None:
                continue
            side = "yes" if ben > 0 else "no"
            yes_mid = q.mid.values
            side_mid = yes_mid if side == "yes" else 1 - yes_mid
            side_ask = q.yes_ask.values if side == "yes" else q.no_ask.values
            side_bid = q.yes_bid.values if side == "yes" else q.no_bid.values
            pre_mid = float(side_mid[j_pre]) if has_pre else np.nan
            pre_ts = int(ts[j_pre]) if has_pre else None
            fin_mid = float(side_mid[-1]); fin_ts = int(ts[-1])
            gr = gi.loc[tk] if tk in gi.index else None
            yes_hit = float(gr.yes_hit) if gr is not None and pd.notna(gr.yes_hit) else np.nan
            void = bool(gr.void) if gr is not None and pd.notna(gr.void) else False
            hit = (yes_hit if side == "yes" else 1 - yes_hit) if np.isfinite(yes_hit) else np.nan
            n_pairs += 1
            eid = ev2book.get(f.ev)
            for j in range(j_post, len(q)):
                t_j = int(ts[j])
                if t_j >= int(f.tip_ns):
                    continue
                ask = float(side_ask[j])
                fee = float(kalshi_fee(ask))
                bk_now = np.nan; bk_pre = np.nan
                if eid is not None and meta.sport in ("NBA", "NHL", "NFL"):
                    bh_now = book_home_prob_asof(BS, eid, t_j, side_before=False)
                    bh_pre = book_home_prob_asof(BS, eid, f.flip_ns, side_before=True)
                    if np.isfinite(bh_now) and np.isfinite(bh_pre):
                        # book move in beneficiary direction, expressed for the contract's YES-team
                        sgn = 1.0
                        if kind in ("moneyline", "spread"):
                            team_yes = meta.sel_team
                            sgn = 1.0 if team_yes == meta.home_team_ev else -1.0
                            if side == "no": sgn = -sgn
                            bk_now = sgn * (bh_now - bh_pre)
                        else:
                            bk_now = np.nan
                lat = (t_j - int(f.flip_ns)) / 60e9
                out.append(dict(
                    flip_id=f.flip_id, shock_type=f.shock_type, sport=meta.sport, kind=kind, role=role, ticker=tk, ev=f.ev, game=meta.game,
                    date=meta.date, team=f.team, opp=f.opp, pid=f.pid, direction=f.direction, prev_status=f.prev_status, new_status=f.new_status,
                    severity=float(f.severity), imp_rank=f.imp_rank, imp_share=f.imp_share, top1=int(f.top1), top2=int(f.top2), top4=int(f.top4),
                    book_jump_ge4=int(getattr(f, "book_jump_ge4", 0) or 0), obs_gap_h=float(f.obs_gap_h),
                    flip_ns=int(f.flip_ns), tip_ns=int(f.tip_ns), snap_ns=t_j, pre_ns=pre_ts, side=side, is_first_post=int(j == j_post),
                    post_idx=int(j - j_post), latency_min=lat, latency_bucket=lat_bucket(lat), ttt_min=(int(f.tip_ns) - t_j) / 60e9,
                    entry_ask=ask, entry_bid=float(side_bid[j]), spread_w=float(side_ask[j] - side_bid[j]) if np.isfinite(side_bid[j]) else np.nan,
                    entry_mid=float(side_mid[j]), pre_mid=pre_mid, has_pre=int(has_pre), final_mid=fin_mid, final_ns=fin_ts,
                    yes_ask=float(q.yes_ask.values[j]), no_ask=float(q.no_ask.values[j]),
                    hit=hit, void=void, fee=fee,
                    book_move_benef=bk_now,
                ))
    E = pd.DataFrame(out)
    cov[f"{tag}_flip_contract_pairs"] = int(n_pairs)
    cov[f"{tag}_pairs_without_postflip_snapshot"] = int(n_no_post)
    cov[f"{tag}_pairs_without_preflip_snapshot"] = int(n_no_pre)
    if not len(E):
        return E
    E["kalshi_move_since_pre"] = E.entry_mid - E.pre_mid
    E["clv"] = E.final_mid - E.entry_ask
    E["clv_mid"] = E.final_mid - E.entry_mid
    E["pnl"] = E.hit - E.entry_ask - E.fee
    E["pnl_maker"] = E.hit - E.entry_ask - 0.25 * E.fee
    E["stale_label"] = (E.final_mid > E.entry_ask + E.fee).astype(float)
    E["graded"] = E.hit.notna() & ~E.void
    E["price"] = E.entry_ask; E["cost_allin"] = E.entry_ask + E.fee; E["win"] = E.hit
    # ANTI-LOOKAHEAD ASSERTIONS (UTC ns)
    v1 = int((E.flip_ns > E.snap_ns).sum()); v2 = int((E.snap_ns >= E.tip_ns).sum())
    v3 = int(((E.pre_ns.notna()) & (E.pre_ns >= E.flip_ns)).sum())
    cov[f"{tag}_lookahead_violations_flip_after_decision"] = v1
    cov[f"{tag}_lookahead_violations_decision_ge_tip"] = v2
    cov[f"{tag}_lookahead_violations_pre_snapshot_ge_flip"] = v3
    assert v1 == 0 and v2 == 0 and v3 == 0, f"lookahead violation in {tag}"
    assert (E.date < CUTOFF).all()
    return E

# =============================================================================
# Stage A: latency curves, CLV, realized EV
# =============================================================================
def _agg(d):
    g = d[d.graded]
    r = {"n_rows": int(len(d)), "n_settled": int(len(g)), "n_games": int(d.game.nunique()), "n_flips": int(d.flip_id.nunique())}
    if len(d):
        r["mean_clv_final_mid_minus_ask"] = float(d.clv.mean())
        r["mean_clv_mid_to_final_mid"] = float(d.clv_mid.mean())
        r["mean_kalshi_move_since_pre"] = float(d.kalshi_move_since_pre.mean()) if d.kalshi_move_since_pre.notna().any() else None
        r["share_stale_label"] = float(d.stale_label.mean())
        r["mean_entry_ask"] = float(d.entry_ask.mean())
    if len(g):
        r["hit"] = float(g.hit.mean())
        r["ev_after_fee"] = float(g.pnl.mean())
        r["ev_maker_fee"] = float(g.pnl_maker.mean())
        t, _ = min_cluster_t(g.pnl.values, g.game.values, g.date.values)
        r["t_min_cluster"] = t
    return r

def stage_a(E, tag):
    res = {"tag": tag}
    if E is None or not len(E):
        res["empty"] = True
        return res
    first = E[E.is_first_post == 1]
    res["first_post_flip_all"] = _agg(first)
    res["all_post_flip_snapshots"] = _agg(E)
    # latency curve over ALL post-flip snapshots by latency bucket
    res["latency_curve_all_post_snapshots"] = {b: _agg(E[E.latency_bucket == b]) for _, _, b in LAT_BUCKETS}
    res["latency_curve_first_post_snapshot"] = {b: _agg(first[first.latency_bucket == b]) for _, _, b in LAT_BUCKETS}
    # by role
    res["first_post_by_role"] = {str(k): _agg(g) for k, g in first.groupby("role")}
    res["first_post_by_kind"] = {str(k): _agg(g) for k, g in first.groupby("kind")}
    if tag == "injury":
        res["first_post_by_direction"] = {str(k): _agg(g) for k, g in first.groupby("direction")}
        res["first_post_by_importance"] = {"top1": _agg(first[first.top1 == 1]), "top2": _agg(first[first.top2 == 1]),
                                           "top4": _agg(first[first.top4 == 1]), "rank_gt4": _agg(first[first.top4 == 0])}
        res["first_post_by_transition"] = {f"{a}->{b}": _agg(g) for (a, b), g in first.groupby(["prev_status", "new_status"])}
    else:
        res["first_post_by_sport"] = {str(k): _agg(g) for k, g in first.groupby("sport")}
        res["first_post_ge4c"] = _agg(first[first.book_jump_ge4 == 1])
    # stale-quote filtering
    hp = first[first.has_pre == 1]
    res["stale_filter_first_post"] = {
        "moved_lt_1c": _agg(hp[hp.kalshi_move_since_pre < 0.01]),
        "moved_lt_2c": _agg(hp[hp.kalshi_move_since_pre < 0.02]),
        "moved_ge_2c": _agg(hp[hp.kalshi_move_since_pre >= 0.02]),
        "moved_negative": _agg(hp[hp.kalshi_move_since_pre < -0.005]),
    }
    hpa = E[E.has_pre == 1]
    res["stale_filter_all_post_snapshots"] = {
        "moved_lt_1c": _agg(hpa[hpa.kalshi_move_since_pre < 0.01]),
        "moved_lt_2c": _agg(hpa[hpa.kalshi_move_since_pre < 0.02]),
    }
    # repricing speed: mean beneficiary-side mid change from pre-flip to snapshots in each latency bucket
    res["reprice_path_mid_change_from_pre"] = {b: (float(hpa[hpa.latency_bucket == b].kalshi_move_since_pre.mean()) if (hpa.latency_bucket == b).any() else None)
                                               for _, _, b in LAT_BUCKETS}
    return res

# =============================================================================
# Stage B: walk-forward GPU models
# =============================================================================
FEATS = ["imp_share", "imp_rank_c", "severity", "top2", "top4", "dir_neg", "to_out", "from_dtd_to_out", "latency_min", "ttt_min",
         "kalshi_move_since_pre", "has_pre", "spread_w", "book_move_benef", "entry_ask", "is_first_post", "obs_gap_h",
         "k_moneyline", "k_spread", "k_total", "k_prop", "r_teammate", "r_own", "book_jump_ge4", "shock_book"]

def prep(E):
    E = E.copy()
    E["imp_rank_c"] = np.where(E.imp_rank.notna(), np.minimum(E.imp_rank.fillna(99), 15), np.nan)
    E["dir_neg"] = (E.direction == "neg").astype(float)
    E["to_out"] = (E.new_status == "Out").astype(float)
    E["from_dtd_to_out"] = ((E.prev_status == "Day-To-Day") & (E.new_status == "Out")).astype(float)
    for k in ("moneyline", "spread", "total", "prop"):
        E[f"k_{k}"] = (E.kind == k).astype(float)
    E["r_teammate"] = (E.role == "teammate_prop").astype(float)
    E["r_own"] = (E.role == "own_prop").astype(float)
    E["shock_book"] = (E.shock_type == "book").astype(float)
    return E

def X_of(E):
    return E[FEATS].astype(float).values

def fit_predict_all(Xtr, ytr, btr, Xte, bte, device, gpu, smoke):
    preds = {}
    try:
        preds["xgb"] = xgb_fit_predict(Xtr, ytr, btr, Xte, bte, gpu, 100 if smoke else 300)
    except Exception as e:
        log("xgb failed", repr(e)[:200])
    try:
        preds["cat"] = cat_fit_predict(Xtr, ytr, btr, Xte, bte, gpu, 120 if smoke else 400)
    except Exception as e:
        log("cat failed", repr(e)[:200])
    try:
        net = ResidualNet(device, seed=19, epochs=25 if smoke else 80).fit(Xtr, ytr, btr)
        preds["nn"] = net.predict(Xte, bte)
    except Exception as e:
        log("nn failed", repr(e)[:200])
    if preds:
        preds["ensemble"] = np.mean(np.vstack(list(preds.values())), axis=0)
    return preds

def walk_forward(E, device, gpu, smoke=False):
    E = E.reset_index(drop=True)
    dates = sorted(E.date.unique())
    start_idx = max(2, int(len(dates) * 0.3))
    n_blocks = 3 if smoke else 6
    blocks = [b for b in np.array_split(np.array(dates[start_idx:]), n_blocks) if len(b)]
    models = ["xgb", "cat", "nn", "ensemble"]
    for tgt in ("settle", "stale"):
        for m in models:
            E[f"p_{tgt}_{m}"] = np.nan
    E["fold"] = np.nan
    folds = []
    X = X_of(E)
    for bi, b in enumerate(blocks):
        c = str(b[0])
        te = E.date.isin(set(b)).values
        tr_all = (E.date < c).values
        if te.sum() == 0:
            continue
        info = {"fold": bi, "cutoff": c, "test_dates": [str(b[0]), str(b[-1])], "n_test": int(te.sum())}
        for tgt, ycol, base in (("settle", "hit", logit(E.entry_ask.values)), ("stale", "stale_label", np.zeros(len(E)))):
            tr = tr_all & E[ycol].notna().values & (~E.void.values if tgt == "settle" else True)
            if tgt == "settle":
                tr = tr_all & E.graded.values
            if tr.sum() < 150 or len(np.unique(E[ycol].values[tr])) < 2:
                continue
            y = E[ycol].values.astype(float)
            preds = fit_predict_all(X[tr], y[tr], base[tr], X[te], base[te], device, gpu, smoke)
            for m, p in preds.items():
                E.loc[te, f"p_{tgt}_{m}"] = p
            info[f"n_train_{tgt}"] = int(tr.sum())
        info["train_max_date"] = str(E.date[tr_all].max()) if tr_all.any() else None
        assert info["train_max_date"] is None or info["train_max_date"] < c
        E.loc[te, "fold"] = bi
        folds.append(info)
        log("fold", bi, c, "test", int(te.sum()))
    return E, folds

def stage_b_metrics(E):
    out = {}
    oos = E[E.fold.notna()]
    slices = {"all_post_flip_oos": oos, "first_post_flip_oos": oos[oos.is_first_post == 1],
              "stale_lt1c_oos": oos[(oos.has_pre == 1) & (oos.kalshi_move_since_pre < 0.01)],
              "stale_lt2c_oos": oos[(oos.has_pre == 1) & (oos.kalshi_move_since_pre < 0.02)],
              "injury_oos": oos[oos.shock_type == "injury"], "book_oos": oos[oos.shock_type == "book"]}
    for nm, d in slices.items():
        r = {}
        g = d[d.graded & d.p_settle_ensemble.notna()]
        r["n_settle"] = int(len(g))
        if len(g):
            r["settle_brier_entry_ask"] = brier(g.hit, g.entry_ask); r["settle_logloss_entry_ask"] = logloss(g.hit, g.entry_ask)
            r["settle_brier_entry_mid"] = brier(g.hit, g.entry_mid)
            for m in ("xgb", "cat", "nn", "ensemble"):
                gg = g[g[f"p_settle_{m}"].notna()]
                if len(gg):
                    r[f"settle_brier_{m}"] = brier(gg.hit, gg[f"p_settle_{m}"]); r[f"settle_logloss_{m}"] = logloss(gg.hit, gg[f"p_settle_{m}"])
            if "settle_logloss_ensemble" in r:
                r["ensemble_beats_ask_logloss"] = bool(r["settle_logloss_ensemble"] < r["settle_logloss_entry_ask"])
        s = d[d.p_stale_ensemble.notna()]
        r["n_stale"] = int(len(s))
        if len(s):
            base_rate = float(s.stale_label.mean())
            r["stale_base_rate"] = base_rate
            r["stale_brier_baserate"] = brier(s.stale_label, np.full(len(s), base_rate))
            for m in ("xgb", "cat", "nn", "ensemble"):
                ss = s[s[f"p_stale_{m}"].notna()]
                if len(ss):
                    r[f"stale_brier_{m}"] = brier(ss.stale_label, ss[f"p_stale_{m}"]); r[f"stale_logloss_{m}"] = logloss(ss.stale_label, ss[f"p_stale_{m}"])
        out[nm] = r
    return out

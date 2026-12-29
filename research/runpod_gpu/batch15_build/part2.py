
# ----------------------------------------------------------------------------- assembly
def assemble(dd, smoke=False):
    audit = {}
    graded, ginfo, la = load_graded(dd)
    audit["graded"] = ginfo
    W, pinfo = load_paths(dd)
    audit["snapshots"] = pinfo
    log("paths", pinfo)
    tick = W.drop_duplicates("ticker")[["ticker", "sport", "series", "event", "tdate", "start"]].copy()
    metas = {t: dict(parse_market(t), ticker=t) for t in tick.ticker}
    for t, m in metas.items():
        m["sport"] = m["sport"]
    H, fin = load_scores(dd, la)
    team_ev = tick[tick.series.map(market_kind).isin(["moneyline", "spread", "total"])][["sport", "event", "tdate"]].drop_duplicates()
    team_ev["teams"] = [parse_event(e)[1] for e in team_ev.event]
    ev_scores, sstats = build_event_scores(team_ev, H, fin)
    audit["event_scores"] = dict(sstats, team_events=int(len(team_ev)))
    prop_settle, pstats = build_prop_settlement(dd, metas)
    audit["prop_box_settlement"] = pstats
    settle = {}; src = {}; agree = {"agree": 0, "conflict": 0}
    for t, m in metas.items():
        y = None; s_ = None
        if m["kind"] in ("moneyline", "spread", "total"):
            y = settle_team(m, ev_scores); s_ = "score"
        elif m["kind"] == "prop":
            y = prop_settle.get(t); s_ = "box"
        g = graded.get(t)
        if y is not None and g is not None:
            if int(y) == int(g): agree["agree"] += 1
            else:
                agree["conflict"] += 1; y = None; s_ = "conflict_excluded"
        if y is None and g is not None and s_ != "conflict_excluded":
            y = int(g); s_ = "graded"
        if y is not None:
            settle[t] = int(y); src[t] = s_
    audit["settlement_vs_graded"] = agree
    tick["yes_won"] = tick.ticker.map(settle)
    tick["settle_src"] = tick.ticker.map(src)
    nsn = W.groupby("ticker").size()
    tick["n_snaps"] = tick.ticker.map(nsn)
    settled = tick[tick.yes_won.notna() & (tick.n_snaps >= 2)].copy()
    audit["coverage"] = {
        "snapshot_tickers": int(len(tick)),
        "snapshot_tickers_settled": int(tick.yes_won.notna().sum()),
        "settled_with_ge2_snaps": int(len(settled)),
        "settle_src_counts": {str(k): int(v) for k, v in settled.settle_src.value_counts().items()},
        "settled_by_sport_kind": {f"{a}|{b}": int(v) for (a, b), v in settled.groupby(["sport", settled.series.map(market_kind)]).size().items()},
        "graded_tickers_in_snapshots": int(tick.ticker.isin(list(graded.keys())).sum()),
    }
    log("coverage", audit["coverage"])
    W = W[W.ticker.isin(set(settled.ticker))].copy()
    W = W.merge(settled[["ticker", "yes_won", "settle_src"]], on="ticker", how="left")
    return W, tick, metas, audit, la

def college_code_map(la):
    rows = la.copy()
    rows["sport"] = rows.sport.astype(str).str.upper().replace({"CBB": "NCAAB", "CFB": "NCAAF"})
    pm = {t: b9.parse_ticker(t) for t in rows.ticker.astype(str).unique()}
    rows["teams"] = rows.ticker.astype(str).map(lambda t: pm[t][2])
    rows["sel"] = rows.ticker.astype(str).map(lambda t: pm[t][3])
    rows["series"] = rows.ticker.astype(str).str.split("-").str[0]
    rows["kind"] = rows.series.map(b9.leg_kind)
    desc_col = None
    for c in ["desc", "selection_desc", "description", "leg_desc", "title"]:
        if c in rows.columns: desc_col = c; break
    if desc_col is None:
        return {}, None
    rows["desc"] = rows[desc_col]
    return b9.build_college_code_map(rows), desc_col

def attach_books(W, metas, books, code_map, la):
    """Attach as-of sportsbook probabilities to every Kalshi snapshot row."""
    cov = {"reasons": {}}
    tick = W.drop_duplicates("ticker")
    # player mapping for props via batch09 index on event odds
    od = books.od.copy()
    od["home_c"] = od.home_team.map(b9.canon_team); od["away_c"] = od.away_team.map(b9.canon_team)
    od["is_open"] = od.kind.astype(str).eq("open")
    idx = b9.OddsIndex(od)
    tinfo = {}
    for r in tick.itertuples():
        m = metas[r.ticker]
        sport = r.sport; kind = m["kind"]
        info = {"eid": None, "reason": None, "player": None, "sel_name": None}
        if kind in ("moneyline", "spread", "total", "prop"):
            if sport in b9.PRO_TEAMS:
                a, b = b9.split_teams(m["teams"], sport)
                if kind == "prop":
                    fp, why = idx.find_player(sport, m["tdate"], m["psubj"] or "")
                    if fp is None:
                        # fallback: team-based event lookup
                        info["eid"] = books.find_event_pro(sport, m["tdate"], a, b); info["reason"] = "player_" + why
                    else:
                        info["player"], info["eid"] = fp
                else:
                    info["eid"] = books.find_event_pro(sport, m["tdate"], a, b)
                    if info["eid"] is None: info["reason"] = "no_book_event"
            elif sport in ("NCAAB", "NCAAF") and kind != "prop":
                codes = []
                if kind in ("moneyline", "spread") and m["sel_team"]:
                    code = m["sel_team"]; codes.append(code)
                    tm = m["teams"] or ""
                    if tm.startswith(code): codes.append(tm[len(code):])
                    elif tm.endswith(code): codes.append(tm[:-len(code)])
                else:
                    tm = m["teams"] or ""
                    known = sorted(set(c for (sp_, c) in code_map if sp_ == sport), key=len, reverse=True)
                    for c1 in known:
                        if tm.startswith(c1) and tm[len(c1):] in known:
                            codes = [c1, tm[len(c1):]]; break
                    if not codes:
                        for c2 in known:
                            if tm.endswith(c2) and tm[:len(tm) - len(c2)] in known:
                                codes = [tm[:len(tm) - len(c2)], c2]; break
                info["eid"] = books.find_event_college(sport, m["tdate"], codes, code_map)
                if m["sel_team"]:
                    nm = code_map.get((sport, m["sel_team"]))
                    info["sel_name"] = b9.canon_team(nm) if nm else None
                if info["eid"] is None: info["reason"] = "college_event_unmapped"
        tinfo[r.ticker] = info
    # per ticker compute arrays
    cols = {k: np.full(len(W), np.nan) for k in ["p_book_yes", "p_book_prev", "book_age_min", "book_nobs_before",
                                                  "ml_team_p", "ml_team_move", "main_line", "main_line_move", "main_p", "main_p_move"]}
    srcs = np.array(["none"] * len(W), dtype=object)
    lookahead_viol = 0
    W = W.reset_index(drop=True)
    grp = W.groupby("ticker").indices
    for t, ii in grp.items():
        m = metas[t]; info = tinfo[t]; eid = info["eid"]
        kind = m["kind"]; sport = W.sport.values[ii][0]
        ts_arr = W.snap_ts.values[ii]
        if eid is None:
            cov["reasons"][info["reason"] or "no_event"] = cov["reasons"].get(info["reason"] or "no_event", 0) + 1
            continue
        gs = books.gs_series(eid)
        lad = None; prop = None
        if kind in ("moneyline", "spread", "total"):
            mm = dict(m); mm["sel_name"] = info["sel_name"]
            lad = books.ladder_prob(eid, mm)
        elif kind == "prop" and m["series"] in b9.PLAYER_MARKETS and m["thr"] is not None:
            prop = books.prop_prob(eid, info["player"], b9.PLAYER_MARKETS[m["series"]], m["thr"] - 0.5)
        # selected team home?
        home_sel = None
        if gs is not None and kind in ("moneyline", "spread"):
            if sport in b9.PRO_TEAMS and m["sel_team"] in b9.PRO_TEAMS[sport]:
                home_sel = b9.canon_team(b9.PRO_TEAMS[sport][m["sel_team"]]) == gs["home_n"]
            elif info["sel_name"]:
                home_sel = info["sel_name"] == gs["home_n"] or gs["home_n"].startswith(info["sel_name"])
        got = False
        for j, ix in enumerate(ii):
            ts = pd.Timestamp(ts_arr[j]).tz_localize("UTC") if pd.Timestamp(ts_arr[j]).tzinfo is None else pd.Timestamp(ts_arr[j])
            # contract probability: ladder/prop first, moneyline h2h fallback
            p, pt = (np.nan, pd.NaT)
            s_ = "none"
            if lad is not None:
                p, pt = asof(lad, ts, "p")
                if np.isfinite(p): s_ = "ladder"
            if not np.isfinite(p) and prop is not None:
                p, pt = asof(prop, ts, "p")
                if np.isfinite(p): s_ = "prop"
            if not np.isfinite(p) and kind == "moneyline" and gs is not None and home_sel is not None:
                ph, pt = asof(gs["df"], ts, "ml_home")
                if np.isfinite(ph):
                    p = ph if home_sel else 1 - ph; s_ = "h2h"
            if np.isfinite(p):
                got = True
                cols["p_book_yes"][ix] = p; srcs[ix] = s_
                cols["book_age_min"][ix] = (ts - pt).total_seconds() / 60.0
                if pt > ts: lookahead_viol += 1
                sdf = lad if s_ == "ladder" else (prop if s_ == "prop" else None)
                if sdf is not None:
                    pv = prev_before(sdf, pt + pd.Timedelta(seconds=1), "p")
                    cols["p_book_prev"][ix] = pv
                    cols["book_nobs_before"][ix] = int((sdf.index <= ts).sum())
                elif gs is not None:
                    pv = prev_before(gs["df"], pt + pd.Timedelta(seconds=1), "ml_home")
                    if np.isfinite(pv): cols["p_book_prev"][ix] = pv if home_sel else 1 - pv
                    cols["book_nobs_before"][ix] = int((gs["df"]["ml_home"].dropna().index <= ts).sum()) if "ml_home" in gs["df"] else np.nan
            # game-level context series (main lines) for every kind
            if gs is not None:
                df = gs["df"]
                if kind in ("moneyline", "spread", "prop") or True:
                    if "ml_home" in df:
                        ph, ptm = asof(df, ts, "ml_home")
                        if np.isfinite(ph):
                            if ptm > ts: lookahead_viol += 1
                            if home_sel is None:
                                cols["ml_team_p"][ix] = ph  # home prob for totals/props (context only)
                            else:
                                cols["ml_team_p"][ix] = ph if home_sel else 1 - ph
                            pp = prev_before(df, ptm + pd.Timedelta(seconds=1), "ml_home")
                            if np.isfinite(pp):
                                cols["ml_team_move"][ix] = (ph - pp) if (home_sel is None or home_sel) else -(ph - pp)
                if kind == "spread" and "spread_home_line" in df:
                    ln, ptl = asof(df, ts, "spread_home_line")
                    if np.isfinite(ln):
                        cols["main_line"][ix] = ln if (home_sel is None or home_sel) else -ln
                        pl = prev_before(df, ptl + pd.Timedelta(seconds=1), "spread_home_line")
                        if np.isfinite(pl): cols["main_line_move"][ix] = (ln - pl) if (home_sel is None or home_sel) else -(ln - pl)
                if kind == "total" and "total_line" in df:
                    ln, ptl = asof(df, ts, "total_line")
                    if np.isfinite(ln):
                        cols["main_line"][ix] = ln
                        pl = prev_before(df, ptl + pd.Timedelta(seconds=1), "total_line")
                        if np.isfinite(pl): cols["main_line_move"][ix] = ln - pl
                    po, _ = asof(df, ts, "total_over_p")
                    cols["main_p"][ix] = po
        cov["reasons"]["matched" if got else "event_found_no_contract_quote_asof"] = cov["reasons"].get("matched" if got else "event_found_no_contract_quote_asof", 0) + 1
    for k, v in cols.items():
        W[k] = v
    W["book_src"] = srcs
    cov["lookahead_violations"] = int(lookahead_viol)
    assert lookahead_viol == 0, "lookahead in sportsbook as-of join"
    cov["rows_with_book_contract_p"] = int(np.isfinite(W.p_book_yes).sum())
    cov["tickers_with_book_contract_p"] = int(W[W.p_book_yes.notna()].ticker.nunique())
    cov["book_src_rows"] = {str(k): int(v) for k, v in W.book_src.value_counts().items()}
    cov["rows_with_prev_book_obs"] = int(W.p_book_prev.notna().sum())
    cov["college_code_map_size"] = int(len(code_map))
    return W, cov

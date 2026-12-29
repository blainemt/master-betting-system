
# -----------------------------------------------------------------------------
# outcomes: scores + graded contracts
# -----------------------------------------------------------------------------
FINAL_AT = re.compile(r"^\s*(\S+)\s+(\d+(?:\.\d+)?)\s*@\s*(\S+)\s+(\d+(?:\.\d+)?)\s*$")
FINAL_SP = re.compile(r"^\s*(\S+)\s+(\d+(?:\.\d+)?)\s+(\S+)\s+(\d+(?:\.\d+)?)\s*$")

def load_scores(dd, legs_all):
    """Game scores keyed by (sport, event). NBA/NHL from box/history tables matched by date + team codes;
    NFL/NCAAB/NCAAF from legs_all 'final' strings keyed by event."""
    games = {}
    hist = []
    for sport, fn in [("NBA", "nba_games.parquet"), ("NHL", "nhl_games.parquet")]:
        g = pd.read_parquet(os.path.join(dd, fn))
        n0 = len(g)
        g["date"] = pd.to_datetime(g.date, errors="coerce")
        g = g[g.date.notna() & (g.date < CUTOFF)].copy()
        _audit(fn, g, "date", n0)
        g["home_k"] = g.home.map(lambda c: kalshi_code(sport, c))
        g["away_k"] = g.away.map(lambda c: kalshi_code(sport, c))
        g["sport"] = sport
        hist.append(g[["sport", "gid", "date", "home_k", "away_k", "home_score", "away_score", "src"]])
    H = pd.concat(hist, ignore_index=True)
    # finals from legs_all
    la = legs_all[legs_all.final.notna()].copy()
    la["event"] = la.ticker.astype(str).str.split("-").str[1]
    fin = {}
    for r in la.drop_duplicates("event").itertuples():
        sport = {"nba": "NBA", "nhl": "NHL", "nfl": "NFL", "cbb": "NCAAB", "cfb": "NCAAF", "mlb": "MLB"}.get(str(r.sport).lower())
        if sport is None: continue
        s = str(r.final)
        m = FINAL_AT.match(s)
        if m:
            a, asc, h, hsc = m.groups()
            fin[(sport, r.event)] = (kalshi_code(sport, h), float(hsc), kalshi_code(sport, a), float(asc), True)
            continue
        m = FINAL_SP.match(s)
        if m:
            t1, s1, t2, s2 = m.groups()
            fin[(sport, r.event)] = (kalshi_code(sport, t1), float(s1), kalshi_code(sport, t2), float(s2), False)
    return H, fin

def load_graded(dd):
    cl = pd.read_parquet(os.path.join(dd, "kalshi_combo_legs.parquet"))
    rt = pd.read_csv(os.path.join(dd, "real_ticket_legs_export.csv"))
    rows = []
    with open(os.path.join(dd, "legs_all.jsonl")) as f:
        for line in f:
            try: rows.append(json.loads(line))
            except Exception: pass
    la = pd.DataFrame(rows)
    parts = [cl[["market_ticker", "side", "outcome"]].rename(columns={"market_ticker": "t", "outcome": "res"}),
             rt[["market_or_ticker", "side", "leg_result"]].rename(columns={"market_or_ticker": "t", "leg_result": "res"}),
             la[["ticker", "side", "result"]].rename(columns={"ticker": "t", "result": "res"})]
    a = pd.concat(parts, ignore_index=True)
    a["side"] = a.side.astype(str).str.lower()
    a = a[a.res.isin(["hit", "miss"]) & a.side.isin(["yes", "no"])].copy()
    pt = a.t.astype(str).str.split("-")
    a["event"] = pt.str[1]
    a["tdate"] = [parse_event(e)[0] for e in a.event]
    n0 = len(a)
    a = a[a.tdate.notna() & (a.tdate < CUTOFF)]
    _audit("graded_legs_union", a, "tdate", n0)
    a["yes_won"] = (((a.side == "yes") & (a.res == "hit")) | ((a.side == "no") & (a.res == "miss"))).astype(int)
    conf = a.groupby("t").yes_won.nunique()
    bad = set(conf[conf > 1].index)
    a = a[~a.t.isin(bad)].drop_duplicates("t")
    graded = dict(zip(a.t, a.yes_won))
    # recorded prices for team totals / combo legs
    px = []
    c2 = cl[["market_ticker", "side", "side_ask"]].rename(columns={"market_ticker": "t", "side_ask": "ask"})
    r2 = rt[["market_or_ticker", "side", "fill_price"]].rename(columns={"market_or_ticker": "t", "fill_price": "ask"})
    l2 = la[["ticker", "side", "ask"]].rename(columns={"ticker": "t"})
    px = pd.concat([c2, r2, l2], ignore_index=True)
    px["side"] = px.side.astype(str).str.lower()
    px["ask"] = pd.to_numeric(px.ask, errors="coerce")
    px = px[px.ask.notna() & (px.ask > 0) & (px.ask < 1)]
    return graded, len(bad), px, la, cl, rt

def load_snapshots(dd):
    s = pd.read_parquet(os.path.join(dd, "kalshi_pregame_snapshots.parquet"))
    n0 = len(s)
    s["snap_ts"] = pd.to_datetime(s.snapshot_id, format="%Y%m%dT%H%MZ", utc=True, errors="coerce")
    s["start"] = pd.to_datetime(s.game_start_utc, utc=True, errors="coerce")
    s["side"] = s.side.astype(str).str.lower()
    s["sport"] = s.sport.astype(str).str.upper().replace({"CBB": "NCAAB", "CFB": "NCAAF"})
    s = s[s.snap_ts.notna() & s.start.notna() & (s.start < CUTOFF_UTC) & (s.snap_ts <= s.start) & (s.pregame == True)].copy()
    s["gdate"] = s.start.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
    s = s[s.sport.isin(CORE)]
    _audit("kalshi_pregame_snapshots", s, "gdate", n0)
    s["event"] = s.ticker.str.split("-").str[1]
    s = s.sort_values(["ticker", "side", "snap_ts"]).drop_duplicates(["snapshot_id", "ticker", "side"], keep="last")
    w = s.pivot_table(index=["snapshot_id", "snap_ts", "sport", "series", "ticker", "event", "start", "gdate", "minutes_to_tip"],
                      columns="side", values=["bid", "ask"], aggfunc="last").reset_index()
    w.columns = ["_".join([c for c in col if c]) if isinstance(col, tuple) else col for col in w.columns]
    w = w.rename(columns={"ask_yes": "yes_ask", "ask_no": "no_ask", "bid_yes": "yes_bid", "bid_no": "no_bid"})
    for c in ["yes_ask", "no_ask", "yes_bid", "no_bid"]:
        if c not in w: w[c] = np.nan
    return w

def build_event_scores(events, H, fin):
    """events: DataFrame sport,event,tdate. Returns dict (sport,event) -> (home_code or None, home_score, away_code or None, away_score, oriented)
    plus mapping event -> {team_code: score} when orientation unknown."""
    out = {}
    idx = {}
    for r in H.itertuples():
        idx.setdefault((r.sport, pd.Timestamp(r.date).normalize()), []).append(r)
    stats = {"box_match": 0, "final_oriented": 0, "final_unoriented": 0, "unmatched": 0}
    for r in events.itertuples():
        key = (r.sport, r.event)
        if r.sport in ("NBA", "NHL") and r.sport in PRO_TEAMS:
            a, b = split_teams(r.teams, r.sport)
            hit = None
            for dd_ in ([0, -1, 1] if r.sport == "NHL" else [0]):
                for g in idx.get((r.sport, r.tdate + pd.Timedelta(days=dd_)), []):
                    if a and b and {g.home_k, g.away_k} == {a, b}:
                        hit = g; break
                if hit is not None: break
            if hit is not None:
                out[key] = {"scores": {hit.home_k: float(hit.home_score), hit.away_k: float(hit.away_score)},
                            "home": hit.home_k, "away": hit.away_k, "src": "box"}
                stats["box_match"] += 1
                continue
        if key in fin:
            t1, s1, t2, s2, oriented = fin[key]
            if oriented:
                out[key] = {"scores": {t1: s1, t2: s2}, "home": t1, "away": t2, "src": "final_oriented"}
                stats["final_oriented"] += 1
            else:
                out[key] = {"scores": {t1: s1, t2: s2}, "home": None, "away": None, "src": "final_unoriented"}
                stats["final_unoriented"] += 1
            continue
        stats["unmatched"] += 1
    return out, stats

def settle_yes(meta, ev_scores, graded, ticker):
    """Outcome of YES on a team-market ticker: from score if available, else from graded legs. Returns (y, source)."""
    kind = meta["kind"]; thr = meta["thr"]; team = meta["sel_team"]
    sc = ev_scores.get((meta["sport"], meta["event"]))
    y = None
    if sc is not None and kind in ("moneyline", "spread", "total", "team_total"):
        scores = sc["scores"]
        vals = list(scores.values())
        if len(vals) == 2:
            if kind == "total" and thr is not None:
                y = int(sum(vals) >= thr)
            elif team is not None:
                tk = team
                if tk not in scores:
                    # try alias-insensitive match
                    cand = [k for k in scores if kalshi_code(meta["sport"], k) == tk]
                    tk = cand[0] if cand else None
                if tk is None and meta["sport"] in ("NCAAB", "NCAAF") and meta["teams"]:
                    # college: identify by prefix/suffix of concatenated codes
                    ks = list(scores)
                    pass
                if tk is not None:
                    ts = scores[tk]; os_ = [v for k, v in scores.items() if k != tk][0]
                    if kind == "moneyline": y = int(ts > os_)
                    elif kind == "spread" and thr is not None: y = int(ts - os_ >= thr)
                    elif kind == "team_total" and thr is not None: y = int(ts >= thr)
    if y is not None:
        g = graded.get(ticker)
        return y, ("score" if g is None else ("score_agrees_graded" if g == y else "score_conflicts_graded"))
    g = graded.get(ticker)
    if g is not None:
        return int(g), "graded"
    return None, None

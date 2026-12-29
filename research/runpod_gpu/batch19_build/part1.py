
# =============================================================================
# batch19: timestamped quote panel (every pregame Kalshi snapshot, paired YES/NO)
# =============================================================================
HARD_TS = pd.Timestamp("2026-12-27T08:00:00Z")  # 2026-12-27 00:00 PT
TEAM_KINDS = {"moneyline", "spread", "total", "team_total"}
NS = 1_000_000_000

def ns_utc(s):
    """Normalize to UTC nanoseconds (int64)."""
    t = pd.to_datetime(s, utc=True, errors="coerce")
    if isinstance(t, pd.Series):
        return t.dt.as_unit("ns").astype("int64").where(t.notna(), np.iinfo(np.int64).min // 2)
    return t.as_unit("ns").value

def load_quote_panel(dd):
    s = pd.read_parquet(os.path.join(dd, "kalshi_pregame_snapshots.parquet"))
    n0 = len(s)
    s = s[s["pregame"].astype(bool) & (s["minutes_to_tip"] > 0)].copy()
    for c in ["snapshot_id", "sport", "series", "ticker", "side"]:
        s[c] = s[c].astype(str)
    s["kind"] = s["series"].map(market_kind)
    s["sport_s"] = s["series"].map(series_sport)
    s = s[s["sport_s"].isin(CORE6) & (s["kind"] != "period")]
    s["ev"] = s["ticker"].str.split("-").str[1]
    ev_dates = {e: parse_event(e)[0] for e in s["ev"].unique()}
    s["date"] = s["ev"].map(ev_dates)
    s["start"] = pd.to_datetime(s["game_start_utc"], utc=True, errors="coerce")
    late = s["date"].isna() | (s["date"] >= CUTOFF) | (s["start"] >= HARD_TS) | s["start"].isna()
    info = {"snapshot_rows_raw": int(n0), "rows_dropped_cutoff_or_unparsed": int(late.sum())}
    s = s[~late].copy()
    s["snap_ts"] = s["start"] - pd.to_timedelta(s["minutes_to_tip"].astype(float), unit="m")
    s["side"] = s["side"].str.lower()
    keys = ["snapshot_id", "ticker"]
    meta = s.drop_duplicates(keys)[keys + ["series", "sport_s", "kind", "ev", "date", "start", "snap_ts", "minutes_to_tip"]]
    y = s[s.side == "yes"][keys + ["bid", "ask"]].rename(columns={"bid": "yes_bid", "ask": "yes_ask"}).drop_duplicates(keys)
    n = s[s.side == "no"][keys + ["bid", "ask"]].rename(columns={"bid": "no_bid", "ask": "no_ask"}).drop_duplicates(keys)
    w = meta.merge(y, on=keys, how="inner").merge(n, on=keys, how="inner").rename(columns={"sport_s": "sport"})
    w = w[(w.yes_ask > 0) & (w.yes_ask < 1) & (w.no_ask > 0) & (w.no_ask < 1)].copy()
    w["mid"] = mid_prob(w.yes_ask.values, w.yes_bid.values)
    w["game"] = w.sport + ":" + w.ev
    metas = {t: parse_ticker(t) for t in w.ticker.unique()}
    w["sel_team"] = w.ticker.map(lambda t: (metas[t] or {}).get("sel_team"))
    w["subj"] = w.ticker.map(lambda t: (metas[t] or {}).get("subj"))
    w["thr"] = w.ticker.map(lambda t: (metas[t] or {}).get("thr"))
    w["teams"] = w.ev.map(lambda e: parse_event(e)[1])
    ah = [split_teams(t, sp) if sp in PRO_TEAMS else (None, None) for t, sp in zip(w.teams, w.sport)]
    w["away_team_ev"] = [x[0] for x in ah]; w["home_team_ev"] = [x[1] for x in ah]
    w["ts_ns"] = ns_utc(w.snap_ts); w["tip_ns"] = ns_utc(w.start)
    w = w[w.ts_ns < w.tip_ns].copy()
    w = w.sort_values(["ticker", "ts_ns"]).reset_index(drop=True)
    info["paired_quotes"] = int(len(w)); info["tickers"] = int(w.ticker.nunique())
    info["kalshi_snapshots"] = int(w.snapshot_id.nunique())
    info["by_sport_quotes"] = w.sport.value_counts().to_dict()
    return w, info

def grade_tickers(T, dd, boxes, boxidx, scores, graded):
    rows = []
    for r in T.itertuples(index=False):
        m = {"series": r.series, "sport": r.sport, "kind": r.kind, "date": r.date, "teams": r.teams,
             "subj": r.subj, "thr": r.thr, "sel_team": r.sel_team, "ticker": r.ticker}
        if r.kind == "prop" and m["sel_team"] is None and isinstance(r.subj, str):
            for c in sorted(PRO_TEAMS.get(r.sport, []), key=len, reverse=True):
                if r.subj.startswith(c):
                    m["sel_team"] = c; break
        if r.kind == "prop" and r.sport not in ("NBA", "NHL"):
            g = graded.get((r.ticker, "yes"))
            hit = (1 if g == "hit" else 0) if g in ("hit", "miss") else None
            rows.append(dict(ticker=r.ticker, yes_hit=hit, grade_src="graded" if hit is not None else None, pid=None, pteam=m["sel_team"],
                             void=(g == "void")))
            continue
        hit, src, pid, pteam = grade_leg(m, "yes", scores, boxidx, graded)
        void = (src == "dnp_void") or (graded.get((r.ticker, "yes")) == "void")
        if src == "dnp_void":
            hit = None
        if src and "conflicts" in src:
            hit = None
        rows.append(dict(ticker=r.ticker, yes_hit=hit, grade_src=src, pid=pid, pteam=pteam or m["sel_team"], void=void))
    return pd.DataFrame(rows)

# =============================================================================
# Player importance (strictly prior games) and prop subject -> pid mapping
# =============================================================================
def build_player_hist(boxes):
    P = {}
    for sp, b in boxes.items():
        b = b.copy(); b["pid"] = b["pid"].astype(str)
        b["minutes"] = pd.to_numeric(b["minutes"], errors="coerce").fillna(0.0)
        b["played"] = b["played"].astype(bool)
        team_games = {tm: sorted(g.date.unique()) for tm, g in b.groupby("team_k")}
        P[sp] = {"box": b, "team_games": team_games}
    return P

def usage_table(P, sp, team, date, k=15):
    ds = [d for d in P[sp]["team_games"].get(team, []) if d < date][-k:]
    if not ds:
        return pd.DataFrame(columns=["pid", "usage", "rank", "share"])
    b = P[sp]["box"]
    x = b[(b.team_k == team) & (b.date.isin(ds))]
    if not len(x):
        return pd.DataFrame(columns=["pid", "usage", "rank", "share"])
    agg = {"minutes": "sum", "pts": "sum"}
    if sp == "NHL":
        agg["sog"] = "sum"
    g = x.groupby("pid").agg(agg).reset_index()
    g["mpg"] = g["minutes"] / len(ds); g["ppg"] = g["pts"] / len(ds)
    g["usage"] = g["mpg"] + 0.5 * g["ppg"] if sp == "NBA" else g["mpg"] + 0.3 * g["ppg"] + 0.2 * g["sog"] / len(ds)
    g = g.sort_values("usage", ascending=False).reset_index(drop=True)
    g["rank"] = np.arange(1, len(g) + 1)
    tot = g.usage.sum()
    g["share"] = g.usage / tot if tot > 0 else 0.0
    return g

class PropMapper:
    """Map prop ticker subject (e.g. WASTJOHNSON12) to a box-score pid via team+jersey (+first initial)."""
    def __init__(self, boxes):
        self.idx = {}
        for sp, b in boxes.items():
            for r in b.itertuples(index=False):
                self.idx.setdefault((sp, r.date, r.jersey_s), []).append(r)
        self.cache = {}
    def pid_of(self, sport, date, subj):
        key = (sport, date, subj)
        if key in self.cache:
            return self.cache[key]
        res = (None, None)
        if sport in ("NBA", "NHL") and isinstance(subj, str):
            m = re.search(r"(\d+)$", subj)
            if m:
                cands = [c for c in self.idx.get((sport, date, m.group(1)), []) if subj.startswith(str(c.team_k))]
                if len(cands) > 1:
                    c2 = [c for c in cands if subj[len(str(c.team_k)):len(str(c.team_k)) + 1].lower() in
                          (str(c.player).replace(". ", " ").split()[0][:1].lower(), str(c.player)[:1].lower())]
                    if len(c2) == 1:
                        cands = c2
                if len(cands) == 1:
                    res = (str(cands[0].pid), str(cands[0].team_k))
                elif len(cands) > 1 and len({str(c.pid) for c in cands}) == 1:
                    res = (str(cands[0].pid), str(cands[0].team_k))
        self.cache[key] = res
        return res

# =============================================================================
# ESPN NBA injury snapshots -> timestamped status transitions (flip observed at snapshot ts)
# =============================================================================
NBA_TEAM_NAME = {
 'Atlanta Hawks': 'ATL', 'Boston Celtics': 'BOS', 'Brooklyn Nets': 'BKN', 'Charlotte Hornets': 'CHA', 'Chicago Bulls': 'CHI',
 'Cleveland Cavaliers': 'CLE', 'Dallas Mavericks': 'DAL', 'Denver Nuggets': 'DEN', 'Detroit Pistons': 'DET', 'Golden State Warriors': 'GSW',
 'Houston Rockets': 'HOU', 'Indiana Pacers': 'IND', 'LA Clippers': 'LAC', 'Los Angeles Lakers': 'LAL', 'Memphis Grizzlies': 'MEM',
 'Miami Heat': 'MIA', 'Milwaukee Bucks': 'MIL', 'Minnesota Timberwolves': 'MIN', 'New Orleans Pelicans': 'NOP', 'New York Knicks': 'NYK',
 'Oklahoma City Thunder': 'OKC', 'Orlando Magic': 'ORL', 'Philadelphia 76ers': 'PHI', 'Phoenix Suns': 'PHX', 'Portland Trail Blazers': 'POR',
 'Sacramento Kings': 'SAC', 'San Antonio Spurs': 'SAS', 'Toronto Raptors': 'TOR', 'Utah Jazz': 'UTA', 'Washington Wizards': 'WAS'}
SEV = {"Healthy": 0, "Probable": 0, "Available": 0, "Day-To-Day": 1, "Questionable": 1, "Doubtful": 2, "Out": 3, "Suspension": 3}

def injury_flips(dd, W, P, cov):
    r = pd.read_parquet(os.path.join(dd, "nba_injury_snapshots.parquet"))
    r["ts"] = pd.to_datetime(r.snap_ts, utc=True, errors="coerce")
    r = r[r.ts.notna() & (r.ts < HARD_TS)].copy()
    r["team_k"] = r.team.map(NBA_TEAM_NAME); r["pid"] = r.pid.astype(str)
    snaps = sorted(r.ts.unique())
    cov["injury_reports"] = {"injury_rows": int(len(r)), "injury_snapshots": int(len(snaps)),
                             "injury_ts_min": str(min(snaps)) if snaps else None, "injury_ts_max": str(max(snaps)) if snaps else None,
                             "status_counts": {str(k): int(v) for k, v in r.status.value_counts().items()},
                             "unmapped_team_rows": int(r.team_k.isna().sum())}
    by = {t: g for t, g in r.groupby("ts")}
    trans = []
    for i in range(1, len(snaps)):
        tp, tc = snaps[i - 1], snaps[i]
        a, b = by[tp], by[tc]
        gap_h = (pd.Timestamp(tc) - pd.Timestamp(tp)).total_seconds() / 3600
        for team in set(a.team_k.dropna()) | set(b.team_k.dropna()):
            pa = dict(zip(a[a.team_k == team].pid, a[a.team_k == team].status))
            pb = dict(zip(b[b.team_k == team].pid, b[b.team_k == team].status))
            for p in set(pa) | set(pb):
                sa = str(pa.get(p, "Healthy")); sb = str(pb.get(p, "Healthy"))
                if sa == sb:
                    continue
                va, vb = SEV.get(sa, 1), SEV.get(sb, 1)
                if va == vb:
                    continue
                trans.append(dict(team=team, pid=p, prev_status=sa, new_status=sb, direction="neg" if vb > va else "pos",
                                  flip_ts=pd.Timestamp(tc), prev_snap_ts=pd.Timestamp(tp), obs_gap_h=gap_h,
                                  severity=abs(vb - va)))
    T = pd.DataFrame(trans)
    cov["injury_transitions_total"] = int(len(T))
    if not len(T):
        return T
    cov["injury_transition_types"] = {f"{a}->{b}": int(n) for (a, b), n in T.groupby(["prev_status", "new_status"]).size().items()}
    # upcoming NBA game for the team: earliest tip strictly after the flip
    ev = W[W.sport == "NBA"].drop_duplicates("ev")[["ev", "date", "start", "away_team_ev", "home_team_ev", "game"]]
    rows = []
    for t in T.itertuples(index=False):
        g = ev[((ev.away_team_ev == t.team) | (ev.home_team_ev == t.team)) & (ev.start > t.flip_ts)].sort_values("start")
        if not len(g):
            continue
        e = g.iloc[0]
        hrs = (e.start - t.flip_ts).total_seconds() / 3600
        if hrs > 36:
            continue  # not a pregame flip for that game (team idle / report far ahead)
        opp = e.home_team_ev if e.away_team_ev == t.team else e.away_team_ev
        rows.append(dict(t._asdict(), ev=e.ev, game=e.game, date=e.date, tip=e.start, opp=opp, hours_flip_to_tip=hrs))
    F = pd.DataFrame(rows)
    cov["injury_flips_pregame_matched"] = int(len(F))
    if not len(F):
        return F
    # importance from strictly prior games
    cache = {}
    imp = []
    for f in F.itertuples(index=False):
        k = (f.team, f.date)
        if k not in cache:
            cache[k] = usage_table(P, "NBA", f.team, f.date)
        u = cache[k]
        m = u[u.pid == f.pid]
        if len(m):
            imp.append((int(m["rank"].iloc[0]), float(m.share.iloc[0]), float(m.mpg.iloc[0])))
        else:
            imp.append((99, 0.0, 0.0))
    F["imp_rank"] = [x[0] for x in imp]; F["imp_share"] = [x[1] for x in imp]; F["imp_mpg"] = [x[2] for x in imp]
    F["top1"] = (F.imp_rank <= 1).astype(int); F["top2"] = (F.imp_rank <= 2).astype(int); F["top4"] = (F.imp_rank <= 4).astype(int)
    F["flip_ns"] = ns_utc(F.flip_ts); F["tip_ns"] = ns_utc(F.tip)
    F["shock_type"] = "injury"
    F["sport"] = "NBA"
    F["flip_id"] = ["INJ%04d" % i for i in range(len(F))]
    cov["injury_flips_by_direction"] = F.direction.value_counts().to_dict()
    cov["injury_flips_top2"] = int(F.top2.sum()); cov["injury_flips_top4"] = int(F.top4.sum())
    cov["injury_flip_games"] = int(F.game.nunique())
    cov["injury_flip_obs_gap_h_median"] = float(F.obs_gap_h.median())
    return F

# =============================================================================
# Sportsbook line shocks (secondary news-arrival proxy): consensus no-vig h2h prob jumps
# =============================================================================
FULL_TEAM = {
 "NBA": NBA_TEAM_NAME | {"Los Angeles Clippers": "LAC"},
 "NHL": {'Anaheim Ducks': 'ANA', 'Boston Bruins': 'BOS', 'Buffalo Sabres': 'BUF', 'Calgary Flames': 'CGY', 'Carolina Hurricanes': 'CAR',
         'Chicago Blackhawks': 'CHI', 'Colorado Avalanche': 'COL', 'Columbus Blue Jackets': 'CBJ', 'Dallas Stars': 'DAL', 'Detroit Red Wings': 'DET',
         'Edmonton Oilers': 'EDM', 'Florida Panthers': 'FLA', 'Los Angeles Kings': 'LA', 'Minnesota Wild': 'MIN', 'Montreal Canadiens': 'MTL',
         'Nashville Predators': 'NSH', 'New Jersey Devils': 'NJ', 'New York Islanders': 'NYI', 'New York Rangers': 'NYR', 'Ottawa Senators': 'OTT',
         'Philadelphia Flyers': 'PHI', 'Pittsburgh Penguins': 'PIT', 'San Jose Sharks': 'SJ', 'Seattle Kraken': 'SEA', 'St Louis Blues': 'STL',
         'St. Louis Blues': 'STL', 'Tampa Bay Lightning': 'TB', 'Toronto Maple Leafs': 'TOR', 'Utah Hockey Club': 'UTA', 'Utah Mammoth': 'UTA',
         'Vancouver Canucks': 'VAN', 'Vegas Golden Knights': 'VGK', 'Washington Capitals': 'WSH', 'Winnipeg Jets': 'WPG'},
 "NFL": {'Arizona Cardinals': 'ARI', 'Atlanta Falcons': 'ATL', 'Baltimore Ravens': 'BAL', 'Buffalo Bills': 'BUF', 'Carolina Panthers': 'CAR',
         'Chicago Bears': 'CHI', 'Cincinnati Bengals': 'CIN', 'Cleveland Browns': 'CLE', 'Dallas Cowboys': 'DAL', 'Denver Broncos': 'DEN',
         'Detroit Lions': 'DET', 'Green Bay Packers': 'GB', 'Houston Texans': 'HOU', 'Indianapolis Colts': 'IND', 'Jacksonville Jaguars': 'JAC',
         'Kansas City Chiefs': 'KC', 'Las Vegas Raiders': 'LV', 'Los Angeles Chargers': 'LAC', 'Los Angeles Rams': 'LAR', 'Miami Dolphins': 'MIA',
         'Minnesota Vikings': 'MIN', 'New England Patriots': 'NE', 'New Orleans Saints': 'NO', 'New York Giants': 'NYG', 'New York Jets': 'NYJ',
         'Philadelphia Eagles': 'PHI', 'Pittsburgh Steelers': 'PIT', 'San Francisco 49ers': 'SF', 'Seattle Seahawks': 'SEA',
         'Tampa Bay Buccaneers': 'TB', 'Tennessee Titans': 'TEN', 'Washington Commanders': 'WAS'},
}
def amer_imp(x):
    x = np.asarray(x, float)
    return np.where(x < 0, -x / (-x + 100.0), 100.0 / (x + 100.0))

def book_series(dd):
    gs = pd.read_parquet(os.path.join(dd, "book_game_snapshots_dec.parquet"))
    gs["snap"] = pd.to_datetime(gs.snapshot_ts, utc=True, errors="coerce")
    gs["com"] = pd.to_datetime(gs.commence_time, utc=True, errors="coerce")
    gs = gs[gs.snap.notna() & gs.com.notna() & (gs.snap < gs.com) & (gs.com < HARD_TS)].copy()
    gs["sport_u"] = gs.sport.astype(str).str.upper()
    gs = gs[gs.sport_u.isin(["NBA", "NHL", "NFL", "NCAAB", "NCAAF"])]
    gs["imp"] = amer_imp(gs.price)
    gs["home_k"] = [FULL_TEAM.get(s, {}).get(h) for s, h in zip(gs.sport_u, gs.home_team)]
    gs["away_k"] = [FULL_TEAM.get(s, {}).get(a) for s, a in zip(gs.sport_u, gs.away_team)]
    gs["ldate"] = gs.com.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    h = gs[gs.market == "h2h"].copy()
    h["oc"] = np.where(h.outcome == h.home_team, "home", np.where(h.outcome == h.away_team, "away", None))
    p = h.pivot_table(index=["event_id", "snap", "bookmaker"], columns="oc", values="imp", aggfunc="median")
    if "home" not in p or "away" not in p:
        return {}, gs
    p = p.dropna(subset=["home", "away"])
    p["ph"] = p["home"] / (p["home"] + p["away"])
    cons = p.groupby(["event_id", "snap"]).ph.median().reset_index()
    meta = gs.drop_duplicates("event_id").set_index("event_id")[["sport_u", "home_k", "away_k", "ldate", "com", "home_team", "away_team"]]
    out = {}
    for eid, g in cons.groupby("event_id"):
        if eid not in meta.index:
            continue
        m = meta.loc[eid]
        out[eid] = {"sport": m.sport_u, "home": m.home_k, "away": m.away_k, "ldate": m.ldate, "com": m.com,
                    "series": g.set_index("snap").ph.sort_index()}
    return out, gs

def book_shocks(dd, W, cov, thr=0.02):
    BS, gs = book_series(dd)
    # map Kalshi events (pro sports) to book events
    idx = {}
    for eid, m in BS.items():
        if m["home"] and m["away"]:
            idx.setdefault((m["sport"], frozenset([m["home"], m["away"]])), []).append((m["ldate"], eid))
    kev = W[W.sport.isin(["NBA", "NHL", "NFL"])].drop_duplicates("ev")[["sport", "ev", "date", "start", "away_team_ev", "home_team_ev", "game"]]
    ev2book = {}
    for r in kev.itertuples(index=False):
        if r.away_team_ev is None or r.home_team_ev is None:
            continue
        lst = idx.get((r.sport, frozenset([r.away_team_ev, r.home_team_ev])), [])
        for dd_ in (0, 1, -1):
            d0 = (pd.Timestamp(r.date) + pd.Timedelta(days=dd_)).strftime("%Y-%m-%d")
            hit = [eid for ld, eid in lst if ld == d0]
            if hit:
                ev2book[r.ev] = hit[0]; break
    cov["kalshi_events_pro"] = int(len(kev)); cov["kalshi_events_matched_to_books"] = int(len(ev2book))
    cov["book_events_with_h2h"] = int(len(BS))
    rows = []
    for r in kev.itertuples(index=False):
        eid = ev2book.get(r.ev)
        if eid is None:
            continue
        s = BS[eid]["series"]
        s = s[s.index < r.start]
        if len(s) < 2:
            continue
        v = s.values; ts = s.index
        for i in range(1, len(s)):
            dp = float(v[i] - v[i - 1])
            gap_h = (ts[i] - ts[i - 1]).total_seconds() / 3600
            if abs(dp) >= thr and gap_h <= 6.0:
                # team = home if home prob rose else away; direction pos for that team
                team = r.home_team_ev if dp > 0 else r.away_team_ev
                opp = r.away_team_ev if dp > 0 else r.home_team_ev
                rows.append(dict(team=team, opp=opp, pid=None, prev_status=None, new_status=None, direction="pos",
                                 flip_ts=pd.Timestamp(ts[i]), prev_snap_ts=pd.Timestamp(ts[i - 1]), obs_gap_h=gap_h,
                                 severity=abs(dp), book_jump=abs(dp), book_jump_ge4=int(abs(dp) >= 0.04),
                                 ev=r.ev, game=r.game, date=r.date, tip=r.start, sport=r.sport,
                                 hours_flip_to_tip=(r.start - pd.Timestamp(ts[i])).total_seconds() / 3600,
                                 imp_rank=np.nan, imp_share=np.nan, imp_mpg=np.nan, top1=0, top2=0, top4=0,
                                 shock_type="book", eid=eid))
    F = pd.DataFrame(rows)
    cov["book_shocks_ge2c"] = int(len(F))
    if len(F):
        F["flip_ns"] = ns_utc(F.flip_ts); F["tip_ns"] = ns_utc(F.tip)
        F["flip_id"] = ["BK%05d" % i for i in range(len(F))]
        cov["book_shocks_ge4c"] = int(F.book_jump_ge4.sum())
        cov["book_shocks_by_sport"] = F.sport.value_counts().to_dict()
    return F, BS, ev2book

def book_home_prob_asof(BS, eid, ts_ns, side_before=True):
    m = BS.get(eid)
    if m is None:
        return np.nan
    s = m["series"]
    arr = s.index.as_unit("ns").astype("int64").values
    i = np.searchsorted(arr, ts_ns, side="left" if side_before else "right") - 1
    return float(s.values[i]) if i >= 0 else np.nan


# =============================================================================
# batch18: contract universe (props + team markets), decision snapshot per ticker
# =============================================================================
TEAM_KINDS = {"moneyline", "spread", "total", "team_total"}

def load_all_snapshots(dd):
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
    late = s["date"].isna() | (s["date"] >= CUTOFF) | (s["start"] >= pd.Timestamp("2026-12-27T08:00:00Z"))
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
    info["paired_quotes"] = int(len(w)); info["tickers"] = int(w.ticker.nunique())
    # decision snapshot per ticker: latest with >= 30 min to tip, else latest available
    w = w.sort_values(["ticker", "snap_ts"])
    late_ = w[w.minutes_to_tip >= 30].groupby("ticker").tail(1).assign(decision_rule="latest_snapshot_ge30min_to_tip")
    rest = w[~w.ticker.isin(set(late_.ticker))].groupby("ticker").tail(1).assign(decision_rule="latest_snapshot_available")
    D = pd.concat([late_, rest]).reset_index(drop=True)
    info["decision_rule_counts"] = D.decision_rule.value_counts().to_dict()
    info["decision_median_minutes_to_tip"] = float(D.minutes_to_tip.median())
    # parse tickers
    metas = {t: parse_ticker(t) for t in D.ticker.unique()}
    D["sel_team"] = D.ticker.map(lambda t: (metas[t] or {}).get("sel_team"))
    D["subj"] = D.ticker.map(lambda t: (metas[t] or {}).get("subj"))
    D["thr"] = D.ticker.map(lambda t: (metas[t] or {}).get("thr"))
    D["teams"] = D.ev.map(lambda e: parse_event(e)[1])
    D["protected"] = D.series.str.contains("PROT")
    D["stat"] = np.where(D.kind == "prop", D.series.map(prop_stat), None)
    D["game"] = D.sport + ":" + D.ev
    D["mid"] = mid_prob(D.yes_ask.values, D.yes_bid.values)
    D["spread_yes"] = D.yes_ask - D.yes_bid
    return D, info

def grade_all(D, dd, boxes, boxidx, scores, graded):
    rows = []
    for r in D.itertuples(index=False):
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
    G = pd.DataFrame(rows)
    return D.merge(G, on="ticker", how="left")

def load_nfl_scores(dd, scores):
    p = os.path.join(dd, "nfl_games.parquet")
    if not os.path.exists(p):
        return scores
    g = pd.read_parquet(p)
    g = g[g["gameday"].astype(str).str[:10] < CUTOFF]
    for r in g.itertuples(index=False):
        if pd.isna(r.home_score) or pd.isna(r.away_score):
            continue
        h, a = kcode("NFL", r.home_team), kcode("NFL", r.away_team)
        scores[("NFL", str(r.gameday)[:10], frozenset([h, a]))] = {h: float(r.home_score), a: float(r.away_score)}
    return scores

# =============================================================================
# Team schedule / fatigue features from game logs strictly before game date
# =============================================================================
ALT_HOME = {"NBA": {"DEN", "UTA"}, "NHL": {"COL", "UTA"}, "NFL": {"DEN"}}

def build_team_schedule(dd):
    rows = []
    for sp, f in (("NBA", "nba_games.parquet"), ("NHL", "nhl_games.parquet")):
        g = pd.read_parquet(os.path.join(dd, f))
        g = g[g["date"].astype(str).str[:10] < CUTOFF]
        for r in g.itertuples(index=False):
            if pd.isna(r.home_score) or pd.isna(r.away_score):
                continue
            d = str(r.date)[:10]; h = kcode(sp, r.home); a = kcode(sp, r.away)
            rows.append((sp, d, h, a, 1)); rows.append((sp, d, a, h, 0))
    p = os.path.join(dd, "nfl_games.parquet")
    if os.path.exists(p):
        g = pd.read_parquet(p); g = g[g["gameday"].astype(str).str[:10] < CUTOFF]
        for r in g.itertuples(index=False):
            d = str(r.gameday)[:10]; h = kcode("NFL", r.home_team); a = kcode("NFL", r.away_team)
            rows.append(("NFL", d, h, a, 1)); rows.append(("NFL", d, a, h, 0))
    T = pd.DataFrame(rows, columns=["sport", "date", "team", "opp", "home"]).drop_duplicates(["sport", "date", "team"])
    T["dt"] = pd.to_datetime(T.date)
    sched = {}
    for (sp, tm), g in T.groupby(["sport", "team"]):
        sched[(sp, tm)] = g.sort_values("dt").reset_index(drop=True)
    return sched

def team_sched_feats(sched, sp, team, opp, date, home_hint=None):
    out = {}
    g = sched.get((sp, team))
    d0 = pd.Timestamp(date)
    if g is None:
        return out
    prior = g[g.dt < d0]
    cur = g[g.dt == d0]
    home = int(cur.home.iloc[0]) if len(cur) else home_hint
    out["home_away"] = home
    if len(prior):
        rest = (d0 - prior.dt.iloc[-1]).days
        out["rest_days"] = float(min(rest, 7))
        out["is_b2b"] = int(rest == 1)
        out["games_in_last_4d"] = int(1 + ((d0 - prior.dt).dt.days <= 3).sum())
        out["games_in_last_6d"] = int(1 + ((d0 - prior.dt).dt.days <= 5).sum())
        out["three_in_four"] = int(out["games_in_last_4d"] >= 3)
        out["four_in_six"] = int(out["games_in_last_6d"] >= 4)
        # road trip: consecutive away games immediately preceding + current if away
        streak = 0
        for h in prior.home.values[::-1]:
            if h == 0: streak += 1
            else: break
        out["away_streak_len"] = int(streak + 1) if home == 0 else 0
        out["prev_away_streak"] = int(streak)
    venue_home = team if home == 1 else opp
    out["altitude_venue"] = int(venue_home in ALT_HOME.get(sp, set())) if venue_home else 0
    out["altitude_visitor"] = int(out["altitude_venue"] == 1 and home == 0)
    go = sched.get((sp, opp))
    if go is not None:
        po = go[go.dt < d0]
        if len(po):
            ro = (d0 - po.dt.iloc[-1]).days
            out["opp_rest_days"] = float(min(ro, 7)); out["opp_is_b2b"] = int(ro == 1)
            out["opp_games_in_last_4d"] = int(1 + ((d0 - po.dt).dt.days <= 3).sum())
            if "rest_days" in out:
                out["rest_diff_days"] = out["rest_days"] - out["opp_rest_days"]
    return out

# =============================================================================
# Player histories, prior-game absence streaks, teammate usage (strictly earlier games)
# =============================================================================
def build_player_hist(boxes):
    P = {}
    for sp, b in boxes.items():
        b = b.copy(); b["pid"] = b["pid"].astype(str)
        b["minutes"] = pd.to_numeric(b["minutes"], errors="coerce").fillna(0.0)
        b["played"] = b["played"].astype(bool)
        b["dt"] = pd.to_datetime(b["date"])
        team_games = {}
        for (tm), g in b.groupby("team_k"):
            team_games[tm] = sorted(g.date.unique())
        # appearance sets
        appear = {}
        played = {}
        for r in b.itertuples(index=False):
            appear.setdefault((r.team_k, r.date), set()).add(r.pid)
            if r.played:
                played.setdefault((r.team_k, r.date), set()).add(r.pid)
        by_pid = {pid: g.sort_values("dt") for pid, g in b.groupby("pid")}
        P[sp] = {"box": b, "team_games": team_games, "appear": appear, "played": played, "by_pid": by_pid,
                 "names": b.drop_duplicates("pid").set_index("pid")["player"].to_dict(),
                 "pid_team_last": {}}
    return P

def team_prior_games(P, sp, team, date, k=None):
    ds = [d for d in P[sp]["team_games"].get(team, []) if d < date]
    return ds[-k:] if k else ds

def usage_table(P, sp, team, date, k=15):
    """Per-pid usage from the team's last k games strictly before date: minutes per team game, pts/shots per game."""
    ds = team_prior_games(P, sp, team, date, k)
    if not ds:
        return pd.DataFrame(columns=["pid", "mpg", "ppg", "usage"])
    b = P[sp]["box"]
    x = b[(b.team_k == team) & (b.date.isin(ds))]
    if not len(x):
        return pd.DataFrame(columns=["pid", "mpg", "ppg", "usage"])
    agg = {"minutes": "sum", "pts": "sum"}
    if sp == "NHL":
        agg["sog"] = "sum"
    g = x.groupby("pid").agg(agg).reset_index()
    g["mpg"] = g["minutes"] / len(ds)
    g["ppg"] = g["pts"] / len(ds)
    if sp == "NBA":
        g["usage"] = g["mpg"] + 0.5 * g["ppg"]
    else:
        g["usage"] = g["mpg"] + 0.3 * g["ppg"] + 0.2 * g["sog"] / len(ds)
    return g

def absence_flags(P, sp, team, date):
    """Players absent in the team's previous game(s) (strictly earlier dates). Returns dict pid -> (missed_last_1, missed_last_2)."""
    ds = team_prior_games(P, sp, team, date, 6)
    if len(ds) < 2:
        return {}, ds
    last1 = ds[-1]; last2 = ds[-2]
    pool_dates = ds[:-1]
    pool = set()
    cnt = {}
    for d in pool_dates:
        for pid in P[sp]["played"].get((team, d), set()):
            cnt[pid] = cnt.get(pid, 0) + 1
    regulars = {pid for pid, c in cnt.items() if c >= 2 or (len(pool_dates) <= 2 and c >= 1)}
    pl1 = P[sp]["played"].get((team, last1), set())
    pl2 = P[sp]["played"].get((team, last2), set())
    out = {}
    for pid in regulars:
        m1 = pid not in pl1; m2 = pid not in pl2
        if m1:
            out[pid] = (1, int(m2))
    return out, ds

def player_workload(P, sp, pid, date):
    out = {"minutes_last_3g": np.nan, "minutes_last_7d": np.nan, "player_games_prior": 0, "player_mpg_prior": np.nan}
    g = P.get(sp, {}).get("by_pid", {}).get(str(pid))
    if g is None:
        return out
    pr = g[(g.date < date) & g.played]
    if not len(pr):
        return out
    out["player_games_prior"] = int(len(pr))
    out["minutes_last_3g"] = float(pr.minutes.tail(3).sum())
    d0 = pd.Timestamp(date)
    out["minutes_last_7d"] = float(pr[pr.dt >= d0 - pd.Timedelta(days=7)].minutes.sum())
    out["player_mpg_prior"] = float(pr.minutes.tail(10).mean())
    return out

# =============================================================================
# Pregame NBA injury reports (ESPN snapshots with internal timestamps)
# =============================================================================
NBA_TEAM_NAME = {
 'Atlanta Hawks': 'ATL', 'Boston Celtics': 'BOS', 'Brooklyn Nets': 'BKN', 'Charlotte Hornets': 'CHA', 'Chicago Bulls': 'CHI',
 'Cleveland Cavaliers': 'CLE', 'Dallas Mavericks': 'DAL', 'Denver Nuggets': 'DEN', 'Detroit Pistons': 'DET', 'Golden State Warriors': 'GSW',
 'Houston Rockets': 'HOU', 'Indiana Pacers': 'IND', 'LA Clippers': 'LAC', 'Los Angeles Lakers': 'LAL', 'Memphis Grizzlies': 'MEM',
 'Miami Heat': 'MIA', 'Milwaukee Bucks': 'MIL', 'Minnesota Timberwolves': 'MIN', 'New Orleans Pelicans': 'NOP', 'New York Knicks': 'NYK',
 'Oklahoma City Thunder': 'OKC', 'Orlando Magic': 'ORL', 'Philadelphia 76ers': 'PHI', 'Phoenix Suns': 'PHX', 'Portland Trail Blazers': 'POR',
 'Sacramento Kings': 'SAC', 'San Antonio Spurs': 'SAS', 'Toronto Raptors': 'TOR', 'Utah Jazz': 'UTA', 'Washington Wizards': 'WAS'}

class InjuryReports:
    def __init__(self, dd):
        p = os.path.join(dd, "nba_injury_snapshots.parquet")
        self.ok = os.path.exists(p)
        if not self.ok:
            return
        r = pd.read_parquet(p)
        r["ts"] = pd.to_datetime(r.snap_ts, utc=True, errors="coerce")
        r = r[r.ts.notna()].copy()
        r["team_k"] = r.team.map(NBA_TEAM_NAME)
        r["pid"] = r.pid.astype(str)
        self.snaps = np.array(sorted(r.ts.unique()))
        self.by_snap = {ts: g for ts, g in r.groupby("ts")}
        self.info = {"injury_rows": int(len(r)), "injury_snapshots": int(len(self.snaps)),
                     "injury_ts_min": str(r.ts.min()), "injury_ts_max": str(r.ts.max()),
                     "status_counts": {str(k): int(v) for k, v in r.status.value_counts().items()},
                     "unmapped_team_rows": int(r.team_k.isna().sum())}

    def as_of(self, ts, max_age_h=36.0):
        """Latest injury snapshot strictly before ts. Returns (snap_ts, {team: {pid: status}}) or (None, None)."""
        if not self.ok or pd.isna(ts):
            return None, None
        i = np.searchsorted(self.snaps, np.datetime64(pd.Timestamp(ts).tz_convert("UTC").tz_localize(None)), side="left") - 1
        if i < 0:
            return None, None
        st = pd.Timestamp(self.snaps[i]).tz_localize("UTC")
        if (pd.Timestamp(ts) - st).total_seconds() > max_age_h * 3600:
            return st, None
        g = self.by_snap[self.snaps[i]]
        out = {}
        for r in g.itertuples(index=False):
            out.setdefault(r.team_k, {})[r.pid] = str(r.status)
        return st, out

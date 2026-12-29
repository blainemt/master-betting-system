
# =============================================================================
# Pregame sportsbook-vs-Kalshi discrepancy, strictly as-of <= snap_ts
# =============================================================================
def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", "", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return " ".join(s.split())

FULL_TEAM = {
 "NBA": {'Atlanta Hawks': 'ATL', 'Boston Celtics': 'BOS', 'Brooklyn Nets': 'BKN', 'Charlotte Hornets': 'CHA', 'Chicago Bulls': 'CHI',
         'Cleveland Cavaliers': 'CLE', 'Dallas Mavericks': 'DAL', 'Denver Nuggets': 'DEN', 'Detroit Pistons': 'DET', 'Golden State Warriors': 'GSW',
         'Houston Rockets': 'HOU', 'Indiana Pacers': 'IND', 'LA Clippers': 'LAC', 'Los Angeles Clippers': 'LAC', 'Los Angeles Lakers': 'LAL',
         'Memphis Grizzlies': 'MEM', 'Miami Heat': 'MIA', 'Milwaukee Bucks': 'MIL', 'Minnesota Timberwolves': 'MIN', 'New Orleans Pelicans': 'NOP',
         'New York Knicks': 'NYK', 'Oklahoma City Thunder': 'OKC', 'Orlando Magic': 'ORL', 'Philadelphia 76ers': 'PHI', 'Phoenix Suns': 'PHX',
         'Portland Trail Blazers': 'POR', 'Sacramento Kings': 'SAC', 'San Antonio Spurs': 'SAS', 'Toronto Raptors': 'TOR', 'Utah Jazz': 'UTA',
         'Washington Wizards': 'WAS'},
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
         'Kansas City Chiefs': 'KC', 'Las Vegas Raiders': 'LV', 'Los Angeles Chargers': 'LAC', 'Los Angeles Rams': 'LA', 'Miami Dolphins': 'MIA',
         'Minnesota Vikings': 'MIN', 'New England Patriots': 'NE', 'New Orleans Saints': 'NO', 'New York Giants': 'NYG', 'New York Jets': 'NYJ',
         'Philadelphia Eagles': 'PHI', 'Pittsburgh Steelers': 'PIT', 'San Francisco 49ers': 'SF', 'Seattle Seahawks': 'SEA',
         'Tampa Bay Buccaneers': 'TB', 'Tennessee Titans': 'TEN', 'Washington Commanders': 'WAS'},
}

def amer_imp(x):
    x = np.asarray(x, float)
    return np.where(x < 0, -x / (-x + 100.0), 100.0 / (x + 100.0))

PROP_MKT = {"pts": "player_points", "reb": "player_rebounds", "ast": "player_assists", "tpm": "player_threes",
            "pts_nhl": "player_points", "sog": "player_shots_on_goal", "goals": "player_goals"}

def add_sportsbook(D, dd, boxes, cov):
    D = D.copy()
    D["p_book_yes"] = np.nan; D["book_age_min"] = np.nan; D["book_src"] = None
    # ---- game lines timeline
    gs = pd.read_parquet(os.path.join(dd, "book_game_snapshots_dec.parquet"))
    gs["snap"] = pd.to_datetime(gs.snapshot_ts, utc=True, errors="coerce")
    gs["com"] = pd.to_datetime(gs.commence_time, utc=True, errors="coerce")
    gs = gs[gs.snap.notna() & gs.com.notna() & (gs.snap < gs.com) & (gs.com < pd.Timestamp("2026-12-27T08:00:00Z"))].copy()
    gs["sport_u"] = gs.sport.astype(str).str.upper()
    gs["imp"] = amer_imp(gs.price)
    gs["home_k"] = [FULL_TEAM.get(s, {}).get(h) for s, h in zip(gs.sport_u, gs.home_team)]
    gs["away_k"] = [FULL_TEAM.get(s, {}).get(a) for s, a in zip(gs.sport_u, gs.away_team)]
    gs["ldate"] = gs.com.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    ev_index = {}
    for r in gs.drop_duplicates("event_id").itertuples(index=False):
        if r.home_k and r.away_k:
            ev_index.setdefault((r.sport_u, frozenset([r.home_k, r.away_k])), []).append((r.ldate, r.event_id, r.home_k))
    gs_by_event = dict(tuple(gs.groupby("event_id")))
    # ---- player prop odds (open/close)
    od = pd.read_parquet(os.path.join(dd, "sharp_event_odds.parquet"))
    for c in od.columns:
        if str(od[c].dtype) == "category":
            od[c] = od[c].astype(str)
    od = od[od.market.str.startswith("player") & od.player.notna()].copy()
    od["snap"] = pd.to_datetime(od.snapshot_ts, utc=True, errors="coerce")
    od["com"] = pd.to_datetime(od.commence_time, utc=True, errors="coerce")
    od = od[od.snap.notna() & od.com.notna() & (od.snap <= od.com) & (od.com < pd.Timestamp("2026-12-27T08:00:00Z"))]
    od["sport_u"] = od.sport.astype(str).str.upper()
    od["imp"] = amer_imp(od.price)
    od["ldate"] = od.com.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    od["home_k"] = [FULL_TEAM.get(s, {}).get(h) for s, h in zip(od.sport_u, od.home_team)]
    od["away_k"] = [FULL_TEAM.get(s, {}).get(a) for s, a in zip(od.sport_u, od.away_team)]
    od["pname"] = od.player.map(norm_name)
    for r in od.drop_duplicates("event_id").itertuples(index=False):
        if r.home_k and r.away_k:
            lst = ev_index.setdefault((r.sport_u, frozenset([r.home_k, r.away_k])), [])
            if not any(e[1] == r.event_id for e in lst):
                lst.append((r.ldate, r.event_id, r.home_k))
    od_by_event = dict(tuple(od.groupby("event_id")))
    # player names from box
    pname = {}
    for sp, b in boxes.items():
        for pid, nm in zip(b.pid.astype(str), b.player):
            pname[(sp, pid)] = norm_name(str(nm).replace(". ", " "))
    # NHL box names are abbreviated "A. Kempe": match on last name + first initial
    def find_event(sp, date, a, b):
        lst = ev_index.get((sp, frozenset([a, b])), [])
        for dd_ in (0, 1, -1):
            d0 = (pd.Timestamp(date) + pd.Timedelta(days=dd_)).strftime("%Y-%m-%d")
            for ld, eid, hk in lst:
                if ld == d0:
                    return eid, hk
        return None, None

    line_cache = {}
    def game_lines(eid):
        if eid in line_cache:
            return line_cache[eid]
        g = gs_by_event.get(eid)
        res = None
        if g is not None and len(g):
            hk = g.home_k.iloc[0]
            out = {}
            h = g[g.market == "h2h"].copy()
            if len(h):
                h["oc"] = np.where(h.outcome == h.home_team, "home", np.where(h.outcome == h.away_team, "away", None))
                p = h.pivot_table(index=["snap", "bookmaker"], columns="oc", values="imp", aggfunc="median")
                if "home" in p and "away" in p:
                    p = p.dropna(subset=["home", "away"])
                    p["ph"] = p["home"] / (p["home"] + p["away"])
                    out["ml_home"] = p.groupby("snap").ph.median().sort_index()
            for mk, key in (("spreads", "spread"), ("totals", "total")):
                x = g[g.market == mk].copy()
                if not len(x):
                    continue
                if mk == "spreads":
                    x = x[x.outcome == x.home_team]
                    x["line"] = -x.point  # home margin threshold: home wins by > -point
                else:
                    x = x[x.outcome == "Over"]
                    x["line"] = x.point
                if len(x):
                    out[key] = x.groupby("snap").line.median().sort_index()
            res = out
        line_cache[eid] = res
        return res

    def asof(series, ts):
        if series is None or not len(series):
            return None, None
        s = series[series.index <= ts]
        if not len(s):
            return None, None
        return float(s.iloc[-1]), (ts - s.index[-1]).total_seconds() / 60.0

    from scipy.stats import norm
    MARGIN_SD = {"NBA": 12.0, "NHL": 2.3, "NFL": 13.5}
    TOTAL_SD = {"NBA": 18.0, "NHL": 2.2, "NFL": 13.5}
    n_ev_found = 0
    for i, r in D.iterrows():
        sp = r.sport
        if sp not in ("NBA", "NHL", "NFL"):
            continue
        a, b = r.away_team_ev, r.home_team_ev
        if a is None or b is None:
            continue
        eid, hk = find_event(sp, r.date, a, b)
        if eid is None:
            continue
        n_ev_found += 1
        ts = r.snap_ts
        if r.kind == "prop":
            if r.pid is None or r.stat is None or pd.isna(r.thr):
                continue
            o = od_by_event.get(eid)
            if o is None:
                continue
            mk = PROP_MKT.get(r.stat if sp == "NBA" else ("sog" if r.stat == "sog" else r.stat))
            if sp == "NHL" and r.stat == "pts":
                mk = "player_points"
            nm = pname.get((sp, str(r.pid)))
            if nm is None or mk is None:
                continue
            x = o[o.market.str.startswith(mk)]
            if sp == "NHL":
                last = nm.split()[-1] if nm else ""
                fi = nm[:1]
                x = x[[ (p.split()[-1] == last and p[:1] == fi) for p in x.pname]]
            else:
                x = x[x.pname == nm]
                if not len(x):
                    last = nm.split()[-1]
                    x = o[o.market.str.startswith(mk)]
                    x = x[[p.split()[-1] == last for p in x.pname]]
            x = x[x.snap <= ts]
            if not len(x):
                continue
            x = x[x.snap == x.snap.max()]
            line_k = float(r.thr) - 0.5  # Kalshi thr+ means stat >= thr, i.e. over thr-0.5
            # exact line first
            xe = x[np.isclose(x.point.astype(float), line_k)]
            p_over = None
            if len(xe):
                ov = xe[xe.outcome == "Over"].imp.median(); un = xe[xe.outcome == "Under"].imp.median()
                if np.isfinite(ov) and np.isfinite(un):
                    p_over = ov / (ov + un)
                elif np.isfinite(ov):
                    p_over = ov / 1.06
            if p_over is None:
                # nearest line within 2.5, shift with Poisson-like approximation using normal on sqrt scale
                ov = x[x.outcome == "Over"].groupby("point").imp.median()
                un = x[x.outcome == "Under"].groupby("point").imp.median()
                common = ov.index.intersection(un.index)
                if len(common):
                    pts = np.array(sorted(common), float)
                    j = int(np.argmin(np.abs(pts - line_k)))
                    if abs(pts[j] - line_k) <= 2.5:
                        po = ov.loc[pts[j]] / (ov.loc[pts[j]] + un.loc[pts[j]])
                        # shift by ~ slope: use logit shift proportional to line diff scaled by stat
                        scale = {"pts": 6.0, "reb": 3.0, "ast": 2.5, "tpm": 1.3, "sog": 1.5}.get(r.stat, 3.0)
                        z = norm.ppf(np.clip(po, 0.01, 0.99)) - (line_k - pts[j]) / scale
                        p_over = float(norm.cdf(z))
            if p_over is not None and np.isfinite(p_over):
                D.at[i, "p_book_yes"] = float(p_over)
                D.at[i, "book_age_min"] = (ts - x.snap.iloc[0]).total_seconds() / 60.0
                D.at[i, "book_src"] = "prop_odds_asof"
            continue
        gl = game_lines(eid)
        if gl is None:
            continue
        if r.kind == "moneyline":
            v, age = asof(gl.get("ml_home"), ts)
            if v is None:
                continue
            sel_home = (r.sel_team == b)
            D.at[i, "p_book_yes"] = v if sel_home else 1 - v
            D.at[i, "book_src"] = "book_h2h_asof"
        elif r.kind == "spread" and r.thr is not None and pd.notna(r.thr):
            v, age = asof(gl.get("spread"), ts)  # expected home margin
            ml, _ = asof(gl.get("ml_home"), ts)
            if v is None:
                continue
            # home covers thr if margin >= thr; P = 1 - Phi((thr - 0.5 - v)/sd)
            sd = MARGIN_SD.get(sp, 12.0)
            p_home = 1 - norm.cdf((float(r.thr) - 0.5 - v) / sd)
            sel_home = (r.sel_team == b)
            # selected team margin threshold thr: if away selected, away margin = -home margin; P(away margin >= thr)
            if sel_home:
                p = p_home
            else:
                p = norm.cdf((-float(r.thr) + 0.5 - v) / sd)
            D.at[i, "p_book_yes"] = float(p)
            D.at[i, "book_src"] = "book_spread_normal_approx"
        elif r.kind == "total" and r.thr is not None and pd.notna(r.thr):
            v, age = asof(gl.get("total"), ts)
            if v is None:
                continue
            sd = TOTAL_SD.get(sp, 18.0)
            D.at[i, "p_book_yes"] = float(1 - norm.cdf((float(r.thr) - 0.5 - v) / sd))
            D.at[i, "book_src"] = "book_total_normal_approx"
        else:
            continue
        D.at[i, "book_age_min"] = age
    D["book_gap_yes"] = D.p_book_yes - D.mid
    cov["rows_event_matched_to_books"] = int(n_ev_found)
    cov["rows_with_book_prob_asof"] = int(D.p_book_yes.notna().sum())
    cov["book_src_counts"] = {str(k): int(v) for k, v in D.book_src.value_counts().items()}
    cov["book_by_kind"] = {str(k): int(v) for k, v in D[D.p_book_yes.notna()].kind.value_counts().items()}
    return D

#!/usr/bin/env python3
"""Runpod GPU Batch 13 (batch13_v1): Team-level Kalshi markets (moneylines, spreads, game totals, team totals),
joint team-score models, cross-market consistency / executable arbitrage, and short team+prop parlays.

Research / paper only. Reads ONLY safe exported research files from --data-dir. Never opens production databases
or live models. Core 6 sports only (NCAAB shadow-only). All game dates < 2026-12-27 (asserted).

Stage A  Joint team-score models (XGBoost CUDA, CatBoost GPU, PyTorch) trained on strictly earlier games using
         past team strength (scoring for/against EWMs), pace, rest and home advantage. Derive ML / spread /
         total / team-total probabilities from a bivariate-normal joint score distribution; compare with real
         Kalshi asks (decision snapshot ~60 min pregame). Small predeclared combination with Batch 09 sportsbook
         OPEN alternate ladders (closing books are ~5 min pre-tip, after the decision time).
Stage B  Cross-market consistency at the same pregame snapshot: alternate spread/total ladder monotonicity,
         YES vs NO quotes, mutually exclusive game winners, ML vs spread equivalence, team totals vs game
         totals / spreads. Executable = buy every leg at its recorded ask, fees 0.07*P*(1-P) per leg.
Stage C  <= 40 predeclared paper strategies: single team-market bets and short parlays (team+team, team+prop).
Stage D  >= 5M CUDA Monte Carlo trials: game-level bootstrap of realized PnL + correlated bivariate-normal
         outcome simulation on real settled legs. No dummy trials.
"""
import argparse, hashlib, json, math, os, re, sys, time, warnings, unicodedata
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

T0 = time.time()
VERSION = "batch13_v1"
CUTOFF = pd.Timestamp("2026-12-27")
CUTOFF_UTC = pd.Timestamp("2026-12-27T05:00:00Z")   # 2026-12-27 00:00 ET
CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
FEE_K = 0.07
FWD_START = pd.Timestamp("2026-12-18")
DEC_TARGET_MIN = 60.0
GATE = {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_clustered_t_min": 2.0,
        "forward_clustered_t_min": 3.0, "bonferroni_p_max": 0.05, "bh_q_max": 0.05,
        "positive_ev_after_fee": True, "real_market_asks_only": True, "ncaab_never_promote": True}

def rss():
    try:
        with open("/proc/self/status") as f:
            for l in f:
                if l.startswith("VmRSS"):
                    return int(l.split()[1]) // 1024
    except Exception:
        return -1

def log(*a):
    print(f"[{time.time() - T0:8.1f}s] [rss {rss()}MB]", *a, flush=True)

def clip(p, lo=1e-4, hi=1 - 1e-4):
    return np.clip(np.asarray(p, float), lo, hi)

def logit(p):
    p = clip(p); return np.log(p / (1 - p))

def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.asarray(x, float)))

def brier(y, p):
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))

def logloss(y, p):
    p = clip(p, 1e-6, 1 - 1e-6); y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def fee_of(P):
    P = np.asarray(P, float); return FEE_K * P * (1 - P)

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def _jd(o):
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.floating,)): return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.bool_,)): return bool(o)
    if isinstance(o, (pd.Timestamp,)): return str(o)
    if isinstance(o, float) and not np.isfinite(o): return None
    if isinstance(o, np.ndarray): return o.tolist()
    if isinstance(o, set): return sorted(o)
    return str(o)

def jdump(obj, path):
    with open(path, "w") as f:
        json.dump(obj, f, indent=1, default=_jd)

def bh_qvalues(p):
    p = np.asarray(p, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0: return q
    idx = np.where(ok)[0]; pp = p[idx]; m = len(pp)
    order = np.argsort(pp)
    ranked = pp[order] * m / (np.arange(m) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m); out[order] = np.minimum(ranked, 1.0)
    q[idx] = out
    return q

def clustered_t(v, groups):
    v = np.asarray(v, float); groups = np.asarray(groups)
    ok = np.isfinite(v)
    v, groups = v[ok], groups[ok]
    n = len(v)
    if n < 3:
        return {"n": int(n), "clusters": 0, "mean": None, "t": None, "p_one": None}
    m = v.mean()
    s = pd.Series(v - m).groupby(pd.Series(groups).astype(str).values).sum().values
    G = len(s)
    if G < 2:
        return {"n": int(n), "clusters": int(G), "mean": round(float(m), 6), "t": None, "p_one": None}
    var = (s ** 2).sum() * (G / (G - 1.0)) / (n ** 2)
    se = math.sqrt(var) if var > 0 else float("nan")
    t = m / se if se and np.isfinite(se) and se > 0 else float("nan")
    from scipy.stats import t as tdist
    p_one = float(tdist.sf(t, G - 1)) if np.isfinite(t) else None
    return {"n": int(n), "clusters": int(G), "mean": round(float(m), 6),
            "se": round(float(se), 6) if np.isfinite(se) else None,
            "t": round(float(t), 3) if np.isfinite(t) else None, "p_one": p_one}

def min_cluster_t(v, g1, g2):
    a = clustered_t(v, g1); b = clustered_t(v, g2)
    ta, tb = a["t"], b["t"]
    if ta is None and tb is None: return None, None
    if ta is None: return tb, b["p_one"]
    if tb is None: return ta, a["p_one"]
    return (ta, a["p_one"]) if ta <= tb else (tb, b["p_one"])

def sanitize(cols):
    return [re.sub(r"[\[\]<>]", "_", str(c)) for c in cols]

AUDIT = {}

def _audit(name, df, datecol, before):
    d = pd.to_datetime(df[datecol], errors="coerce")
    AUDIT[name] = {"rows_before_filter": int(before), "rows_after_filter": int(len(df)),
                   "min_date": str(d.min().date()) if len(df) and pd.notna(d.min()) else None,
                   "max_date": str(d.max().date()) if len(df) and pd.notna(d.max()) else None}
    if len(df):
        assert d.notna().all(), f"{name}: unparsed dates"
        assert (d < CUTOFF).all(), f"{name}: holdout violation"

MONTHS = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
EV_RE = re.compile(r"^(\d{2})([A-Z]{3})(\d{2})(\d{4})?([A-Z0-9]+)$")

def parse_event(ev):
    m = EV_RE.match(str(ev))
    if not m: return pd.NaT, None
    yy, mon, dd, hhmm, teams = m.groups()
    try:
        d = pd.Timestamp(2000 + int(yy), MONTHS[mon], int(dd))
    except Exception:
        d = pd.NaT
    return d, teams

PRO_TEAMS = {
 "NBA": {"ATL": "Atlanta Hawks", "BOS": "Boston Celtics", "BKN": "Brooklyn Nets", "CHA": "Charlotte Hornets", "CHI": "Chicago Bulls",
         "CLE": "Cleveland Cavaliers", "DAL": "Dallas Mavericks", "DEN": "Denver Nuggets", "DET": "Detroit Pistons", "GSW": "Golden State Warriors",
         "HOU": "Houston Rockets", "IND": "Indiana Pacers", "LAC": "Los Angeles Clippers", "LAL": "Los Angeles Lakers", "MEM": "Memphis Grizzlies",
         "MIA": "Miami Heat", "MIL": "Milwaukee Bucks", "MIN": "Minnesota Timberwolves", "NOP": "New Orleans Pelicans", "NYK": "New York Knicks",
         "OKC": "Oklahoma City Thunder", "ORL": "Orlando Magic", "PHI": "Philadelphia 76ers", "PHX": "Phoenix Suns", "POR": "Portland Trail Blazers",
         "SAC": "Sacramento Kings", "SAS": "San Antonio Spurs", "TOR": "Toronto Raptors", "UTA": "Utah Jazz", "WAS": "Washington Wizards"},
 "NHL": {"ANA": "Anaheim Ducks", "BOS": "Boston Bruins", "BUF": "Buffalo Sabres", "CGY": "Calgary Flames", "CAR": "Carolina Hurricanes",
         "CHI": "Chicago Blackhawks", "COL": "Colorado Avalanche", "CBJ": "Columbus Blue Jackets", "DAL": "Dallas Stars", "DET": "Detroit Red Wings",
         "EDM": "Edmonton Oilers", "FLA": "Florida Panthers", "LA": "Los Angeles Kings", "MIN": "Minnesota Wild",
         "MTL": "Montreal Canadiens", "NSH": "Nashville Predators", "NJ": "New Jersey Devils", "NYI": "New York Islanders",
         "NYR": "New York Rangers", "OTT": "Ottawa Senators", "PHI": "Philadelphia Flyers", "PIT": "Pittsburgh Penguins", "SJ": "San Jose Sharks",
         "SEA": "Seattle Kraken", "STL": "St Louis Blues", "TB": "Tampa Bay Lightning",
         "TOR": "Toronto Maple Leafs", "UTA": "Utah Mammoth", "VAN": "Vancouver Canucks", "VGK": "Vegas Golden Knights", "WSH": "Washington Capitals",
         "WPG": "Winnipeg Jets"},
 "NFL": {"ARI": "Arizona Cardinals", "ATL": "Atlanta Falcons", "BAL": "Baltimore Ravens", "BUF": "Buffalo Bills", "CAR": "Carolina Panthers",
         "CHI": "Chicago Bears", "CIN": "Cincinnati Bengals", "CLE": "Cleveland Browns", "DAL": "Dallas Cowboys", "DEN": "Denver Broncos",
         "DET": "Detroit Lions", "GB": "Green Bay Packers", "HOU": "Houston Texans", "IND": "Indianapolis Colts",
         "JAC": "Jacksonville Jaguars", "KC": "Kansas City Chiefs", "LV": "Las Vegas Raiders", "LAC": "Los Angeles Chargers", "LAR": "Los Angeles Rams",
         "MIA": "Miami Dolphins", "MIN": "Minnesota Vikings", "NE": "New England Patriots", "NO": "New Orleans Saints", "NYG": "New York Giants",
         "NYJ": "New York Jets", "PHI": "Philadelphia Eagles", "PIT": "Pittsburgh Steelers", "SF": "San Francisco 49ers", "SEA": "Seattle Seahawks",
         "TB": "Tampa Bay Buccaneers", "TEN": "Tennessee Titans", "WAS": "Washington Commanders"},
}
# score-source team codes -> Kalshi codes
SCORE_ALIAS = {"NBA": {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"},
               "NHL": {"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB"},
               "NFL": {"JAX": "JAC", "WSH": "WAS", "LA": "LAR"},
               "NCAAB": {}, "NCAAF": {}}

def kalshi_code(sport, c):
    c = str(c).strip().upper()
    return SCORE_ALIAS.get(sport, {}).get(c, c)

def split_teams(teams, sport):
    if not teams or sport not in PRO_TEAMS: return None, None
    codes = PRO_TEAMS[sport]
    for k in range(2, len(teams) - 1):
        a, b = teams[:k], teams[k:]
        if a in codes and b in codes:
            return a, b
    return None, None

def series_sport(series):
    s = str(series)
    if s.startswith("KXNCAAMB"): return "NCAAB"
    if s.startswith("KXNCAAF"): return "NCAAF"
    if s.startswith("KXNBA"): return "NBA"
    if s.startswith("KXNHL"): return "NHL"
    if s.startswith("KXNFL"): return "NFL"
    if s.startswith("KXMLB"): return "MLB"
    return None

def market_kind(series):
    s = str(series).replace("PROT", "")
    if re.search(r"1H|1Q|2H|2Q|3Q|4Q", s): return "period"
    if s.endswith("TEAMTOTAL"): return "team_total"
    if s.endswith("SPREAD"): return "spread"
    if s.endswith("TOTAL"): return "total"
    if s.endswith("GAME") or s.endswith("ML"): return "moneyline"
    return "prop"

def parse_market(ticker):
    """Return dict(series, sport, kind, event, tdate, sel_team, thr) for team markets; thr = integer suffix."""
    p = str(ticker).split("-")
    if len(p) < 3: return None
    series, ev, sel = p[0], p[1], p[2]
    sport = series_sport(series); kind = market_kind(series)
    d, teams = parse_event(ev)
    out = {"series": series, "sport": sport, "kind": kind, "event": ev, "tdate": d, "teams": teams, "sel_team": None, "thr": None}
    if kind == "total":
        m = re.match(r"^(\d+)$", sel)
        if m: out["thr"] = int(m.group(1))
    elif kind in ("spread", "team_total"):
        m = re.match(r"^([A-Z]+?)(\d+)$", sel)
        if m: out["sel_team"], out["thr"] = m.group(1), int(m.group(2))
    elif kind == "moneyline":
        if re.match(r"^[A-Z]+$", sel): out["sel_team"] = sel
    elif kind == "prop":
        m = re.match(r"^(.*)-(\d+)$", "-".join(p[2:]))
        if m: out["thr"] = int(m.group(2))
    return out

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
    s = pd.read_parquet(os.path.join(dd, "kalshi_pregame_snapshots.parquet"),
                        columns=["snapshot_id", "sport", "series", "ticker", "game_start_utc", "minutes_to_tip", "pregame", "side", "bid", "ask"])
    n0 = len(s)
    for c in ["snapshot_id", "sport", "series", "ticker", "side"]:
        s[c] = s[c].astype("category")
    s["bid"] = s.bid.astype("float32"); s["ask"] = s.ask.astype("float32")
    s["snap_ts"] = pd.to_datetime(s.snapshot_id.astype(str), format="%Y%m%dT%H%MZ", utc=True, errors="coerce")
    s["start"] = pd.to_datetime(s.game_start_utc.astype(str), utc=True, errors="coerce")
    s["side"] = s.side.astype(str).str.lower()
    s["sport"] = s.sport.astype(str).str.upper().replace({"CBB": "NCAAB", "CFB": "NCAAF"})
    s = s[s.snap_ts.notna() & s.start.notna() & (s.start < CUTOFF_UTC) & (s.snap_ts <= s.start) & (s.pregame == True)].copy()
    s["gdate"] = s.start.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
    s = s[s.sport.isin(CORE)]
    _audit("kalshi_pregame_snapshots", s, "gdate", n0)
    s["event"] = s.ticker.str.split("-").str[1]
    s = s.sort_values(["ticker", "side", "snap_ts"]).drop_duplicates(["snapshot_id", "ticker", "side"], keep="last")
    keys = ["snapshot_id", "ticker"]
    meta = s.drop_duplicates(keys)[["snapshot_id", "snap_ts", "sport", "series", "ticker", "event", "start", "gdate", "minutes_to_tip"]]
    y = s[s.side == "yes"][keys + ["bid", "ask"]].rename(columns={"bid": "yes_bid", "ask": "yes_ask"}).drop_duplicates(keys)
    n = s[s.side == "no"][keys + ["bid", "ask"]].rename(columns={"bid": "no_bid", "ask": "no_ask"}).drop_duplicates(keys)
    del s
    w = meta.merge(y, on=keys, how="left").merge(n, on=keys, how="left")
    del meta, y, n
    for c in ["snapshot_id", "sport", "series", "ticker", "event"]:
        w[c] = w[c].astype(str)
    for c in ["yes_bid", "yes_ask", "no_bid", "no_ask"]:
        w[c] = w[c].astype("float32")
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

# -----------------------------------------------------------------------------
# Stage A: joint team-score models
# -----------------------------------------------------------------------------
FEATS = ["h_pf", "h_pa", "a_pf", "a_pa", "h_pf5", "h_pa5", "a_pf5", "a_pa5", "h_win", "a_win", "h_rest", "a_rest",
         "h_b2b", "a_b2b", "h_gp", "a_gp", "pace_sum", "margin_prior", "total_prior", "season_frac"]

TEAM_HIST = {}

def build_team_hist(tg):
    TEAM_HIST.clear()
    for (sp, tm), g in tg.groupby(["sport", "team"], sort=False):
        TEAM_HIST[(sp, tm)] = (g.date.values.astype("datetime64[ns]"), g.pf.values.astype(float), g.pa.values.astype(float))

def team_game_rows(H):
    rows = []
    for r in H.itertuples():
        d = pd.Timestamp(r.date).normalize()
        rows.append((r.sport, d, r.home_k, r.away_k, float(r.home_score), float(r.away_score), 1))
        rows.append((r.sport, d, r.away_k, r.home_k, float(r.away_score), float(r.home_score), 0))
    t = pd.DataFrame(rows, columns=["sport", "date", "team", "opp", "pf", "pa", "home"])
    return t.sort_values(["sport", "team", "date"]).reset_index(drop=True)

def team_state_before(tg, sport, team, date):
    h = TEAM_HIST.get((sport, team))
    if h is None:
        return None
    dts, pfs, pas = h
    k = int(np.searchsorted(dts, np.datetime64(pd.Timestamp(date)), side="left"))
    if k == 0:
        return None
    pf = pfs[:k]; pa = pas[:k]
    w = np.exp(-np.arange(k)[::-1] / 12.0)
    ewm = lambda v: float(np.sum(w * v) / np.sum(w))
    rest = int((np.datetime64(pd.Timestamp(date)) - dts[k - 1]) / np.timedelta64(1, "D"))
    class _G: pass
    g = _G(); g.date = [pd.Timestamp(dts[k - 1])]
    return {"pf": ewm(pf), "pa": ewm(pa), "pf5": float(np.mean(pf[-5:])), "pa5": float(np.mean(pa[-5:])),
            "win": float(np.mean(pf > pa)), "rest": float(min(rest, 7)), "b2b": float(rest <= 1), "gp": float(k),
            }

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

# -----------------------------------------------------------------------------
# sportsbook OPEN ladders (Batch 09 extract)
# -----------------------------------------------------------------------------
def norm_team(n):
    s = unicodedata.normalize("NFKD", str(n)).encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ").replace("'", "").replace(".", " ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def amer_prob(price):
    price = np.asarray(price, float)
    return np.where(price < 0, -price / (-price + 100.0), 100.0 / (price + 100.0))

class BookLadders:
    """Pregame sportsbook alternate spread/total ladders. Uses OPEN snapshots when taken before the decision time,
    otherwise the CLOSE snapshot only if it precedes the decision time. Devig: two-way power/multiplicative median across books."""
    def __init__(self, dd):
        import pyarrow.parquet as pq
        od = pq.read_table(os.path.join(dd, "sharp_event_odds.parquet"),
                           filters=[("market", "in", ["alternate_spreads", "alternate_totals"]), ("commence_time", ">=", "2026-11-25")]).to_pandas()
        n0 = len(od)
        od = od[od.market.isin(["alternate_spreads", "alternate_totals"])].copy()
        od["commence"] = pd.to_datetime(od.commence_time, utc=True, errors="coerce")
        od["snap"] = pd.to_datetime(od.snapshot_ts, utc=True, errors="coerce")
        od = od[od.commence.notna() & od.snap.notna() & (od.commence < CUTOFF_UTC) & (od.snap <= od.commence)]
        od["ldate"] = od.commence.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
        _audit("sharp_event_odds_team_ladders", od, "ldate", n0)
        od["sport_u"] = od.sport.astype(str).str.upper()
        od["imp"] = amer_prob(od.price)
        name2code = {}
        for sp, mp in PRO_TEAMS.items():
            for c, nm in mp.items():
                name2code[(sp, norm_team(nm))] = c
        name2code[("NHL", "utah hockey club")] = "UTA"
        od["home_c"] = [name2code.get((s, norm_team(h))) for s, h in zip(od.sport_u, od.home_team)]
        od["away_c"] = [name2code.get((s, norm_team(a))) for s, a in zip(od.sport_u, od.away_team)]
        self.od = od
        self.events = {}
        ev = od[["sport_u", "event_id", "ldate", "home_c", "away_c"]].drop_duplicates()
        for r in ev.itertuples():
            if r.home_c and r.away_c:
                self.events.setdefault((r.sport_u, r.ldate, frozenset([r.home_c, r.away_c])), []).append((r.event_id, r.home_c))
        self.by_event = dict(tuple(od.groupby("event_id")))
        self.cache = {}

    def find(self, sport, date, a, b):
        for dd_ in [0, -1, 1]:
            k = (sport, date + pd.Timedelta(days=dd_), frozenset([a, b]))
            if k in self.events:
                return self.events[k][0]
        return None

    def ladder(self, event_id, decision_ts):
        key = (event_id, decision_ts)
        if key in self.cache: return self.cache[key]
        g = self.by_event.get(event_id)
        res = None
        if g is not None:
            gg = g[g.snap <= decision_ts]
            if len(gg):
                # latest snapshot per kind, prefer the most recent snapshot overall
                last = gg.snap.max()
                gg = gg[gg.snap == last]
                res = {"snap": last, "kind": str(gg.kind.iloc[0]), "rows": gg}
        self.cache[key] = res
        return res

    def prob(self, sport, date, team_a, team_b, decision_ts, kind, sel_team, thr, home_code):
        """Book no-vig P(YES) for a Kalshi team contract."""
        f = self.find(sport, date, team_a, team_b)
        if f is None: return np.nan, None
        eid, book_home = f
        lad = self.ladder(eid, decision_ts)
        if lad is None: return np.nan, None
        rows = lad["rows"]
        code_of = lambda nm: None
        name2code = {(sp, norm_team(n)): c for sp, mp in PRO_TEAMS.items() for c, n in mp.items()}
        name2code[("NHL", "utah hockey club")] = "UTA"
        if kind in ("spread", "moneyline"):
            sp = rows[rows.market == "alternate_spreads"].copy()
            if not len(sp): return np.nan, lad["kind"]
            sp["oc"] = [name2code.get((sport, norm_team(o))) for o in sp.outcome]
            if kind == "moneyline":
                line = -0.5   # team -0.5 == team wins (spread of 0.5)
                want = sel_team
            else:
                line = -(thr - 0.5)  # team wins by >= thr <=> team spread -(thr-0.5)
                want = sel_team
            a = sp[(sp.oc == want) & (np.isclose(sp.point, line))]
            b = sp[(sp.oc != want) & (sp.oc.notna()) & (np.isclose(sp.point, -line))]
            if not len(a): return np.nan, lad["kind"]
            pa = a.groupby("bookmaker").imp.median()
            pb = b.groupby("bookmaker").imp.median() if len(b) else pd.Series(dtype=float)
            vals = []
            for bk, v in pa.items():
                if bk in pb.index: vals.append(v / (v + pb[bk]))
                else: vals.append(v / 1.05)
            return float(np.median(vals)), lad["kind"]
        if kind == "total":
            tt = rows[rows.market == "alternate_totals"].copy()
            if not len(tt): return np.nan, lad["kind"]
            line = thr - 0.5
            o = tt[(tt.outcome.str.lower() == "over") & (np.isclose(tt.point, line))]
            u = tt[(tt.outcome.str.lower() == "under") & (np.isclose(tt.point, line))]
            if not len(o): return np.nan, lad["kind"]
            po = o.groupby("bookmaker").imp.median(); pu = u.groupby("bookmaker").imp.median() if len(u) else pd.Series(dtype=float)
            vals = []
            for bk, v in po.items():
                vals.append(v / (v + pu[bk]) if bk in pu.index else v / 1.05)
            return float(np.median(vals)), lad["kind"]
        return np.nan, lad["kind"]

# -----------------------------------------------------------------------------
# Stage B: cross-market consistency at the same pregame snapshot
# -----------------------------------------------------------------------------
ARB_EPS = 1e-9

def _ok_ask(x):
    return x is not None and np.isfinite(x) and 0 < x < 1

def consistency_scan(W, team_meta, ev_scores, graded, max_examples=25):
    """W: wide snapshot quotes for team markets. Returns summary + examples + executable portfolio rows."""
    res = {"snapshots_scanned": 0, "event_snapshots_scanned": 0,
           "yes_no": {"pairs": 0, "crossed_book": 0, "sum_asks_lt_1": 0, "executable_after_fee": 0, "complement_identity_violations": 0},
           "winners": {"pairs": 0, "yes_sum_asks_lt_1": 0, "yes_executable_after_fee": 0, "no_sum_asks_lt_1": 0, "no_executable_after_fee": 0,
                       "mid_sum_dev_gt_3c": 0},
           "spread_ladder": {"adjacent_pairs": 0, "mid_monotonicity_violations": 0, "executable_after_fee": 0, "asks_inconsistent_before_fee": 0},
           "total_ladder": {"adjacent_pairs": 0, "mid_monotonicity_violations": 0, "executable_after_fee": 0, "asks_inconsistent_before_fee": 0},
           "ml_vs_spread": {"pairs": 0, "executable_after_fee": 0, "mid_inconsistent_gt_3c": 0},
           "team_total_vs_related": {"note": "team-total markets are not present in the pregame snapshot export; evaluated from recorded combo-leg asks only where timestamps coincide (see team_total_recorded)"}}
    by_sport = {}
    examples = {"executable": [], "inconsistent_not_executable": []}
    port = []   # executable portfolios: list of legs
    W = W[W.series.map(market_kind).isin(["moneyline", "spread", "total"])].copy()
    meta_cols = W.ticker.map(lambda t: team_meta.get(t))
    W["kind"] = [m["kind"] if m else None for m in meta_cols]
    W["sel_team"] = [m["sel_team"] if m else None for m in meta_cols]
    W["thr"] = [m["thr"] if m else None for m in meta_cols]
    for c in ["snapshot_id", "event", "sport", "series", "ticker", "kind", "sel_team"]:
        W[c] = W[c].astype(object)
    res["snapshots_scanned"] = int(W.snapshot_id.nunique())
    for (sid, ev), g in W.groupby(["snapshot_id", "event"], sort=False):
        res["event_snapshots_scanned"] += 1
        sport = g.sport.iloc[0]
        bs = by_sport.setdefault(sport, {"event_snapshots": 0, "executable": 0, "inconsistent": 0})
        bs["event_snapshots"] += 1
        snap_ts = g.snap_ts.iloc[0]
        # YES vs NO
        for r in g.itertuples():
            if _ok_ask(r.yes_ask) and _ok_ask(r.no_ask):
                res["yes_no"]["pairs"] += 1
                if np.isfinite(r.yes_bid) and np.isfinite(r.no_bid) and abs((r.yes_ask + r.no_bid) - 1) > 1e-6:
                    res["yes_no"]["complement_identity_violations"] += 1
                if np.isfinite(r.yes_bid) and r.yes_bid > r.yes_ask + 1e-9:
                    res["yes_no"]["crossed_book"] += 1
                c = r.yes_ask + r.no_ask
                if c < 1 - ARB_EPS:
                    res["yes_no"]["sum_asks_lt_1"] += 1
                    if c + fee_of(r.yes_ask) + fee_of(r.no_ask) < 1 - ARB_EPS:
                        res["yes_no"]["executable_after_fee"] += 1; bs["executable"] += 1
                        port.append({"type": "yes_no", "snapshot_id": sid, "snap_ts": snap_ts, "sport": sport, "event": ev,
                                     "legs": [(r.ticker, "yes", r.yes_ask), (r.ticker, "no", r.no_ask)], "min_payout": 1.0})
        # mutually exclusive winners
        ml = g[(g.kind == "moneyline") & g.sel_team.notna()]
        if ml.sel_team.nunique() == 2 and len(ml) >= 2:
            a, b = ml.drop_duplicates("sel_team").iloc[0], ml.drop_duplicates("sel_team").iloc[1]
            if _ok_ask(a.yes_ask) and _ok_ask(b.yes_ask):
                res["winners"]["pairs"] += 1
                c = a.yes_ask + b.yes_ask
                if c < 1 - ARB_EPS:
                    res["winners"]["yes_sum_asks_lt_1"] += 1
                    if c + fee_of(a.yes_ask) + fee_of(b.yes_ask) < 1 - ARB_EPS and sport != "NFL":
                        res["winners"]["yes_executable_after_fee"] += 1; bs["executable"] += 1
                        port.append({"type": "winners_yes", "snapshot_id": sid, "snap_ts": snap_ts, "sport": sport, "event": ev,
                                     "legs": [(a.ticker, "yes", a.yes_ask), (b.ticker, "yes", b.yes_ask)], "min_payout": 1.0})
                if _ok_ask(a.no_ask) and _ok_ask(b.no_ask):
                    cn = a.no_ask + b.no_ask
                    if cn < 1 - ARB_EPS:
                        res["winners"]["no_sum_asks_lt_1"] += 1
                        if cn + fee_of(a.no_ask) + fee_of(b.no_ask) < 1 - ARB_EPS:
                            res["winners"]["no_executable_after_fee"] += 1; bs["executable"] += 1
                            port.append({"type": "winners_no", "snapshot_id": sid, "snap_ts": snap_ts, "sport": sport, "event": ev,
                                         "legs": [(a.ticker, "no", a.no_ask), (b.ticker, "no", b.no_ask)], "min_payout": 1.0})
                if all(np.isfinite(x) for x in [a.yes_bid, b.yes_bid]):
                    mid_sum = (a.yes_ask + a.yes_bid) / 2 + (b.yes_ask + b.yes_bid) / 2
                    if abs(mid_sum - 1) > 0.03:
                        res["winners"]["mid_sum_dev_gt_3c"] += 1; bs["inconsistent"] += 1
                        if len(examples["inconsistent_not_executable"]) < max_examples:
                            examples["inconsistent_not_executable"].append({"type": "winners_mid_sum", "snapshot_id": sid, "event": ev,
                                "a": a.ticker, "b": b.ticker, "mid_sum": round(float(mid_sum), 4)})
        # spread ladders per team: YES(team wins by >= k) easier for smaller k
        sp = g[(g.kind == "spread") & g.thr.notna() & g.sel_team.notna()]
        for team, gg in sp.groupby("sel_team"):
            gg = gg.sort_values("thr")
            thrs = gg.thr.values; ya = gg.yes_ask.values; na = gg.no_ask.values; yb = gg.yes_bid.values; tks = gg.ticker.values
            for i in range(len(gg) - 1):
                j = i + 1
                res["spread_ladder"]["adjacent_pairs"] += 1
                if np.isfinite(yb[i]) and np.isfinite(yb[j]):
                    mi, mj = (ya[i] + yb[i]) / 2, (ya[j] + yb[j]) / 2
                    if mj > mi + 0.005:
                        res["spread_ladder"]["mid_monotonicity_violations"] += 1; bs["inconsistent"] += 1
                        if len(examples["inconsistent_not_executable"]) < max_examples:
                            examples["inconsistent_not_executable"].append({"type": "spread_mid_nonmono", "snapshot_id": sid,
                                "easier": tks[i], "harder": tks[j], "mid_easier": round(float(mi), 4), "mid_harder": round(float(mj), 4)})
                # executable: buy YES easier + NO harder (pays >= 1)
                if _ok_ask(ya[i]) and _ok_ask(na[j]):
                    c = ya[i] + na[j]
                    if c < 1 - ARB_EPS:
                        res["spread_ladder"]["asks_inconsistent_before_fee"] += 1
                        if c + fee_of(ya[i]) + fee_of(na[j]) < 1 - ARB_EPS:
                            res["spread_ladder"]["executable_after_fee"] += 1; bs["executable"] += 1
                            port.append({"type": "spread_ladder", "snapshot_id": sid, "snap_ts": snap_ts, "sport": sport, "event": ev,
                                         "legs": [(tks[i], "yes", ya[i]), (tks[j], "no", na[j])], "min_payout": 1.0})
                # non-adjacent: compare easiest vs hardest too (covered partly by adjacency; add full pair check)
            for i in range(len(gg)):
                for j in range(i + 2, len(gg)):
                    if _ok_ask(ya[i]) and _ok_ask(na[j]):
                        c = ya[i] + na[j]
                        if c + fee_of(ya[i]) + fee_of(na[j]) < 1 - ARB_EPS:
                            res["spread_ladder"]["executable_after_fee"] += 1; bs["executable"] += 1
                            port.append({"type": "spread_ladder_nonadj", "snapshot_id": sid, "snap_ts": snap_ts, "sport": sport, "event": ev,
                                         "legs": [(tks[i], "yes", ya[i]), (tks[j], "no", na[j])], "min_payout": 1.0})
        # total ladders: YES(total >= N) easier for smaller N
        tt = g[(g.kind == "total") & g.thr.notna()].sort_values("thr")
        thrs = tt.thr.values; ya = tt.yes_ask.values; na = tt.no_ask.values; yb = tt.yes_bid.values; tks = tt.ticker.values
        for i in range(len(tt) - 1):
            j = i + 1
            res["total_ladder"]["adjacent_pairs"] += 1
            if np.isfinite(yb[i]) and np.isfinite(yb[j]):
                mi, mj = (ya[i] + yb[i]) / 2, (ya[j] + yb[j]) / 2
                if mj > mi + 0.005:
                    res["total_ladder"]["mid_monotonicity_violations"] += 1; bs["inconsistent"] += 1
                    if len(examples["inconsistent_not_executable"]) < max_examples:
                        examples["inconsistent_not_executable"].append({"type": "total_mid_nonmono", "snapshot_id": sid,
                            "easier": tks[i], "harder": tks[j], "mid_easier": round(float(mi), 4), "mid_harder": round(float(mj), 4)})
            if _ok_ask(ya[i]) and _ok_ask(na[j]):
                c = ya[i] + na[j]
                if c < 1 - ARB_EPS:
                    res["total_ladder"]["asks_inconsistent_before_fee"] += 1
                    if c + fee_of(ya[i]) + fee_of(na[j]) < 1 - ARB_EPS:
                        res["total_ladder"]["executable_after_fee"] += 1; bs["executable"] += 1
                        port.append({"type": "total_ladder", "snapshot_id": sid, "snap_ts": snap_ts, "sport": sport, "event": ev,
                                     "legs": [(tks[i], "yes", ya[i]), (tks[j], "no", na[j])], "min_payout": 1.0})
        for i in range(len(tt)):
            for j in range(i + 2, len(tt)):
                if _ok_ask(ya[i]) and _ok_ask(na[j]):
                    c = ya[i] + na[j]
                    if c + fee_of(ya[i]) + fee_of(na[j]) < 1 - ARB_EPS:
                        res["total_ladder"]["executable_after_fee"] += 1; bs["executable"] += 1
                        port.append({"type": "total_ladder_nonadj", "snapshot_id": sid, "snap_ts": snap_ts, "sport": sport, "event": ev,
                                     "legs": [(tks[i], "yes", ya[i]), (tks[j], "no", na[j])], "min_payout": 1.0})
        # ML vs spread: ML(team) == spread(team, thr=1) when no ties; spread thr>=2 is harder than ML
        for r in ml.drop_duplicates("sel_team").itertuples():
            spt = sp[sp.sel_team == r.sel_team]
            for s2 in spt.itertuples():
                if not (_ok_ask(r.yes_ask) and _ok_ask(r.no_ask) and _ok_ask(s2.yes_ask) and _ok_ask(s2.no_ask)):
                    continue
                res["ml_vs_spread"]["pairs"] += 1
                if s2.thr >= 2 or sport in ("NBA", "NCAAB", "NHL"):
                    # ML easier (or equal if thr==1): YES ML + NO spread
                    c = r.yes_ask + s2.no_ask
                    if c + fee_of(r.yes_ask) + fee_of(s2.no_ask) < 1 - ARB_EPS:
                        res["ml_vs_spread"]["executable_after_fee"] += 1; bs["executable"] += 1
                        port.append({"type": "ml_vs_spread", "snapshot_id": sid, "snap_ts": snap_ts, "sport": sport, "event": ev,
                                     "legs": [(r.ticker, "yes", r.yes_ask), (s2.ticker, "no", s2.no_ask)], "min_payout": 1.0})
                if s2.thr <= 1:
                    # spread thr<=1 easier or equal: YES spread + NO ML
                    c = s2.yes_ask + r.no_ask
                    if c + fee_of(s2.yes_ask) + fee_of(r.no_ask) < 1 - ARB_EPS and sport != "NFL":
                        res["ml_vs_spread"]["executable_after_fee"] += 1; bs["executable"] += 1
                        port.append({"type": "spread_vs_ml", "snapshot_id": sid, "snap_ts": snap_ts, "sport": sport, "event": ev,
                                     "legs": [(s2.ticker, "yes", s2.yes_ask), (r.ticker, "no", r.no_ask)], "min_payout": 1.0})
                if s2.thr == 1 and np.isfinite(r.yes_bid) and np.isfinite(s2.yes_bid):
                    d = abs((r.yes_ask + r.yes_bid) / 2 - (s2.yes_ask + s2.yes_bid) / 2)
                    if d > 0.03:
                        res["ml_vs_spread"]["mid_inconsistent_gt_3c"] += 1; bs["inconsistent"] += 1
    # dedupe portfolios: keep first snapshot per (type, legs)
    seen = set(); ded = []
    for p in sorted(port, key=lambda p: p["snap_ts"]):
        k = (p["type"], tuple(sorted(p["legs"])))
        if k in seen: continue
        seen.add(k); ded.append(p)
    for p in ded[:max_examples]:
        examples["executable"].append({"type": p["type"], "snapshot_id": p["snapshot_id"], "sport": p["sport"], "event": p["event"],
                                       "legs": [(t, s, float(a)) for t, s, a in p["legs"]]})
    res["by_sport"] = by_sport
    res["executable_portfolios_distinct"] = len(ded)
    res["executable_portfolios_raw"] = len(port)
    return res, examples, ded

def settle_portfolios(ded, team_meta, ev_scores, graded):
    rows = []
    for p in ded:
        cost = sum(a + fee_of(a) for _, _, a in p["legs"])
        pay = 0.0; ok = True
        for t, s, a in p["legs"]:
            y, src = settle_yes(team_meta[t], ev_scores, graded, t)
            if y is None: ok = False; break
            pay += y if s == "yes" else (1 - y)
        rows.append({"type": p["type"], "sport": p["sport"], "event": p["event"], "snapshot_id": p["snapshot_id"],
                     "cost_with_fee": float(cost), "locked_profit_expected": float(p["min_payout"] - cost),
                     "settled": ok, "payout": float(pay) if ok else None, "realized_profit": float(pay - cost) if ok else None,
                     "gdate": p.get("gdate")})
    return rows

# -----------------------------------------------------------------------------
# Stage C: predeclared paper strategies
# -----------------------------------------------------------------------------
SINGLE_STRATS = [
    # name, predicate on candidate rows (side-level), description
    ("S01_model_edge_ge3c_all", lambda d: d.edge_model >= 0.03, "any team market/side, ensemble model p - ask - fee >= 3c"),
    ("S02_model_edge_ge6c_all", lambda d: d.edge_model >= 0.06, "any team market/side, model edge >= 6c"),
    ("S03_model_edge_ge3c_moneyline", lambda d: (d.edge_model >= 0.03) & (d.kind == "moneyline"), "moneyline model edge >= 3c"),
    ("S04_model_edge_ge3c_spread", lambda d: (d.edge_model >= 0.03) & (d.kind == "spread"), "spread model edge >= 3c"),
    ("S05_model_edge_ge3c_total", lambda d: (d.edge_model >= 0.03) & (d.kind == "total"), "game total model edge >= 3c"),
    ("S06_model_edge_ge3c_yes", lambda d: (d.edge_model >= 0.03) & (d.side == "yes"), "YES side model edge >= 3c"),
    ("S07_model_edge_ge3c_no", lambda d: (d.edge_model >= 0.03) & (d.side == "no"), "NO side model edge >= 3c"),
    ("S08_model_edge_ge3c_ask_20_60", lambda d: (d.edge_model >= 0.03) & (d.ask >= 0.20) & (d.ask < 0.60), "model edge >= 3c, ask 20-60c"),
    ("S09_model_edge_ge3c_ask_60_90", lambda d: (d.edge_model >= 0.03) & (d.ask >= 0.60) & (d.ask < 0.90), "model edge >= 3c, ask 60-90c"),
    ("S10_xgb_edge_ge4c", lambda d: d.edge_xgb >= 0.04, "XGBoost-only model edge >= 4c"),
    ("S11_cat_edge_ge4c", lambda d: d.edge_cat >= 0.04, "CatBoost-only model edge >= 4c"),
    ("S12_torch_edge_ge4c", lambda d: d.edge_torch >= 0.04, "PyTorch-only model edge >= 4c"),
    ("S13_all_models_agree_edge_ge2c", lambda d: (d.edge_xgb >= 0.02) & (d.edge_cat >= 0.02) & (d.edge_torch >= 0.02), "all three models edge >= 2c"),
    ("S14_book_open_edge_ge3c", lambda d: d.edge_book >= 0.03, "sportsbook OPEN no-vig p - ask - fee >= 3c"),
    ("S15_book_open_edge_ge5c", lambda d: d.edge_book >= 0.05, "sportsbook OPEN no-vig edge >= 5c"),
    ("S16_model_book_blend_edge_ge3c", lambda d: d.edge_blend >= 0.03, "predeclared blend 0.5*model + 0.5*book edge >= 3c"),
    ("S17_model_and_book_agree_edge_ge2c", lambda d: (d.edge_model >= 0.02) & (d.edge_book >= 0.02), "model and book both edge >= 2c"),
    ("S18_model_edge_ge3c_NBA", lambda d: (d.edge_model >= 0.03) & (d.sport == "NBA"), "NBA model edge >= 3c"),
    ("S19_model_edge_ge3c_NHL", lambda d: (d.edge_model >= 0.03) & (d.sport == "NHL"), "NHL model edge >= 3c"),
    ("S20_fade_model_disagrees_big", lambda d: (d.edge_model >= 0.08) & (d.ask >= 0.35) & (d.ask <= 0.65), "model edge >= 8c near coin-flip asks"),
    ("S21_home_ml_model_edge_ge3c", lambda d: (d.edge_model >= 0.03) & (d.kind == "moneyline") & (d.sel_is_home == 1), "home moneyline model edge >= 3c"),
    ("S22_under_total_model_edge_ge3c", lambda d: (d.edge_model >= 0.03) & (d.kind == "total") & (d.side == "no"), "under (NO on total) model edge >= 3c"),
    ("S23_team_total_model_edge_ge3c", lambda d: (d.edge_model >= 0.03) & (d.kind == "team_total"), "team total (recorded combo-leg asks) model edge >= 3c"),
    ("S24_market_baseline_all_yes_mid", lambda d: (d.side == "yes") & (d.ask >= 0.40) & (d.ask <= 0.60), "baseline: buy YES on team markets priced 40-60c"),
]
PARLAY_STRATS = [
    ("P01_2leg_team_team_diff_game_model_edge", "2 legs, team markets from different games, each model edge >= 2c, product-of-asks"),
    ("P02_2leg_team_team_diff_game_market_fav", "2 legs, team markets different games, each ask 55-80c, product-of-asks"),
    ("P03_2leg_same_game_ml_total_joint_edge", "same-game ML + total, joint bivariate model edge >= 2c, product-of-asks"),
    ("P04_2leg_same_game_spread_total_joint_edge", "same-game spread + total, joint model edge >= 2c, product-of-asks"),
    ("P05_2leg_team_prop_model_team", "team market (model edge >= 2c) + same-game player prop ask 60-85c, independence approx"),
    ("P06_2leg_team_prop_fav_team", "team market ask 55-85c + same-game player prop ask 60-85c, independence approx"),
    ("P07_3leg_team_diff_games_model_edge", "3 team-market legs from 3 different games, each model edge >= 1c"),
    ("P08_2leg_team_prop_book_team", "team market (book OPEN edge >= 2c) + same-game player prop ask 60-85c"),
    ("P09_real_combos_with_team_legs", "REAL Kalshi combos containing >= 1 team-market leg, actual combo price (1/multiplier)"),
    ("P10_2leg_same_game_ml_spread_joint", "same-game ML + spread (same team), joint model edge >= 2c"),
]

def contract_pnl(win, price):
    win = np.asarray(win, float); price = np.asarray(price, float)
    return win - price - fee_of(price)

def eval_rows(S, n_tests):
    out = []
    for nm in S.strategy.unique():
        g = S[S.strategy == nm]
        pnl = contract_pnl(g.win, g.price)
        cost = g.price + fee_of(g.price)
        wf = g.gdate < FWD_START; fw = ~wf
        t_wf, p_wf = min_cluster_t(pnl[wf.values], g.event_key[wf].values, g.gdate[wf].astype(str).values) if wf.sum() else (None, None)
        t_fw, p_fw = min_cluster_t(pnl[fw.values], g.event_key[fw].values, g.gdate[fw].astype(str).values) if fw.sum() else (None, None)
        out.append({"strategy": nm, "n": int(len(g)), "wins": int(g.win.sum()), "losses": int((1 - g.win).sum()),
                    "hit": float(g.win.mean()), "mean_price": float(g.price.mean()),
                    "pnl_per_contract": float(np.mean(pnl)), "roi_on_cost": float(np.sum(pnl) / np.sum(cost)) if np.sum(cost) > 0 else None,
                    "real_price": bool(g.real_price.all()), "price_basis": str(g.price_basis.iloc[0]),
                    "has_ncaab": bool((g.sport == "NCAAB").any()) if "sport" in g else False,
                    "wf_n": int(wf.sum()), "wf_pnl": float(np.mean(pnl[wf.values])) if wf.sum() else None, "wf_clustered_t": t_wf,
                    "forward_n": int(fw.sum()), "forward_wins": int(g.win[fw].sum()), "forward_losses": int((1 - g.win[fw]).sum()),
                    "forward_pnl": float(np.mean(pnl[fw.values])) if fw.sum() else None, "forward_clustered_t": t_fw, "forward_p_one": p_fw})
    return out

def apply_gate(cands, n_tests):
    praw = np.array([c["forward_p_one"] if c.get("forward_p_one") is not None else np.nan for c in cands])
    q = bh_qvalues(praw)
    for c, qq in zip(cands, q):
        pb = c.get("forward_p_one")
        c["bonferroni_p"] = min(1.0, pb * max(1, n_tests)) if pb is not None else None
        c["bh_q"] = float(qq) if np.isfinite(qq) else None
        fails = []
        if c["forward_n"] < GATE["forward_n_min"]: fails.append("forward_n<50")
        if c["forward_wins"] < GATE["forward_wins_min"]: fails.append("forward_wins<3")
        if c["forward_losses"] < GATE["forward_losses_min"]: fails.append("forward_losses<3")
        if c["wf_clustered_t"] is None or c["wf_clustered_t"] < 2.0: fails.append("wf_clustered_t<2")
        if c["forward_clustered_t"] is None or c["forward_clustered_t"] < 3.0: fails.append("forward_clustered_t<3")
        if c["bonferroni_p"] is None or c["bonferroni_p"] >= 0.05: fails.append("bonferroni")
        if c["bh_q"] is None or c["bh_q"] >= 0.05: fails.append("bh_q")
        fp = c.get("forward_pnl")
        if fp is None or fp <= 0: fails.append("forward_ev<=0")
        if not c.get("real_price", False): fails.append("not_real_market_price")
        if c.get("has_ncaab", False): fails.append("ncaab")
        c["gate_failures"] = fails
        allroi = c.get("pnl_per_contract")
        if not fails: c["status"] = "PROMOTE"
        elif fp is not None and fp > 0 and allroi is not None and allroi > 0 and "ncaab" not in fails and "not_real_market_price" not in fails:
            c["status"] = "PAPER"
        else: c["status"] = "REJECT"
    return cands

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
    build_team_hist(tg)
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

    # ---------------- Stage B: consistency
    cons, cons_examples, ded = consistency_scan(Wt, team_meta, ev_scores, graded)
    port_rows = settle_portfolios(ded, team_meta, ev_scores, graded)
    settled_ports = [p for p in port_rows if p["settled"]]
    cons["executable_settlement"] = {"n_distinct": len(port_rows), "n_settled": len(settled_ports),
                                     "mean_realized_profit": float(np.mean([p["realized_profit"] for p in settled_ports])) if settled_ports else None,
                                     "n_realized_loss": int(sum(p["realized_profit"] < -1e-9 for p in settled_ports)),
                                     "mean_locked_profit_expected": float(np.mean([p["locked_profit_expected"] for p in port_rows])) if port_rows else None}
    cons["executable_by_type"] = {k: int(v) for k, v in pd.Series([p["type"] for p in port_rows]).value_counts().items()} if port_rows else {}
    log("consistency", json.dumps({k: cons[k] for k in ["yes_no", "winners", "spread_ladder", "total_ladder", "ml_vs_spread"]}, default=_jd)[:1500])

    tt_check = {"recorded_team_total_rows": int(len(TT)), "note": "team totals absent from snapshot export; no same-time comparison possible"}

    # ---------------- Stage C: strategies
    strat_rows = []
    core_mask = S_all.sport != "NCAAB"
    for nm, fn, desc in SINGLE_STRATS:
        pool = S_all[core_mask]
        try:
            sel = fn(pool).fillna(False).astype(bool)
        except Exception as e:
            log("strategy error", nm, e); continue
        g = pool[sel].copy()
        g = g.drop_duplicates(["ticker", "side"])
        if not len(g):
            continue
        g["strategy"] = nm; g["price"] = g.ask; g["real_price"] = True
        g["price_basis"] = "recorded_combo_leg_ask" if nm.startswith("S23") else "snapshot_decision_ask"
        strat_rows.append(g[["strategy", "sport", "event", "event_key", "gdate", "ticker", "side", "kind", "price", "win", "real_price", "price_basis"]])
    shadow_ncaab = {"settled_side_rows": int((S_all.sport == "NCAAB").sum()), "events": int(S_all[S_all.sport == "NCAAB"].event.nunique()),
                    "note": "NCAAB shadow-only; no team-score model (no NCAAB score history matched); excluded from promotion"}

    # parlays
    parlays = []
    def add_parlay(name, legs, price, win, gdate, event_key, basis, sport):
        parlays.append({"strategy": name, "sport": sport, "event": event_key, "event_key": event_key, "gdate": gdate, "ticker": "+".join(legs),
                        "side": "combo", "kind": "parlay", "price": price, "win": win, "real_price": True, "price_basis": basis})
    team_yes = S_all[(S_all.sport != "NCAAB") & S_all.kind.isin(["moneyline", "spread", "total"])].copy()
    pool = team_yes[(team_yes.edge_model >= 0.02)].sort_values(["gdate", "event", "ticker", "side"])
    pool = pool.drop_duplicates(["event", "kind"])
    for gd, g in pool.groupby("gdate"):
        g = g.reset_index(drop=True)
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                if g.event[i] == g.event[j]: continue
                if (i + j) % 3 != 0: continue
                price = g.ask[i] * g.ask[j]
                if price < 0.02: continue
                add_parlay("P01_2leg_team_team_diff_game_model_edge", [g.ticker[i] + ":" + g.side[i], g.ticker[j] + ":" + g.side[j]], price,
                           int(g.win[i] * g.win[j]), gd, g.event_key[i] + "|" + g.event_key[j], "product_of_asks_APPROX", g.sport[i])
    pool2 = team_yes[(team_yes.ask >= 0.55) & (team_yes.ask <= 0.80)].drop_duplicates(["event", "kind"]).sort_values(["gdate", "event", "ticker", "side"])
    for gd, g in pool2.groupby("gdate"):
        g = g.reset_index(drop=True)
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                if g.event[i] == g.event[j]: continue
                if (i * 7 + j) % 5 != 0: continue
                add_parlay("P02_2leg_team_team_diff_game_market_fav", [g.ticker[i] + ":" + g.side[i], g.ticker[j] + ":" + g.side[j]], g.ask[i] * g.ask[j],
                           int(g.win[i] * g.win[j]), gd, g.event_key[i] + "|" + g.event_key[j], "product_of_asks_APPROX", g.sport[i])

    def joint_hit_prob(sport, event, legs, n_sims=20000, seed=1):
        pr = preds.get((sport, event)); hk = home_of.get((sport, event))
        if pr is None or hk is None: return np.nan
        mu_h, mu_a = pr["ens"]; st = pr["stats"]["ens"]
        cov = np.array([[st["sd_home"] ** 2, st["cov"]], [st["cov"], st["sd_away"] ** 2]]) + np.eye(2) * 1e-6
        rs = np.random.default_rng(seed)
        try:
            sims = rs.multivariate_normal([mu_h, mu_a], cov, size=n_sims)
        except Exception:
            return np.nan
        hs = np.round(sims[:, 0]); as_ = np.round(sims[:, 1])
        ok = np.ones(n_sims, bool)
        for (ticker, side) in legs:
            m = team_meta[ticker]
            if m["kind"] == "total":
                y = (hs + as_) >= m["thr"]
            else:
                team_home = (m["sel_team"] == hk[0])
                ts, os_ = (hs, as_) if team_home else (as_, hs)
                if m["kind"] == "moneyline": y = ts > os_
                elif m["kind"] == "spread": y = (ts - os_) >= m["thr"]
                else: y = ts >= m["thr"]
            if side == "no": y = ~y
            ok &= y
        return float(ok.mean())
    for nm, kinds in [("P03_2leg_same_game_ml_total_joint_edge", ("moneyline", "total")), ("P04_2leg_same_game_spread_total_joint_edge", ("spread", "total")),
                      ("P10_2leg_same_game_ml_spread_joint", ("moneyline", "spread"))]:
        for (sport, event), g in team_yes[team_yes.kind.isin(kinds)].groupby(["sport", "event"]):
            a = g[g.kind == kinds[0]]; b = g[g.kind == kinds[1]]
            if not len(a) or not len(b): continue
            ra = a.iloc[(a.ask - 0.5).abs().argsort().values[:1]]
            rb = b.iloc[(b.ask - 0.5).abs().argsort().values[:1]]
            for _, x in ra.iterrows():
                for _, z in rb.iterrows():
                    if kinds == ("moneyline", "spread") and x.sel_is_home != z.sel_is_home:
                        continue
                    jp = joint_hit_prob(sport, event, [(x.ticker, x.side), (z.ticker, z.side)])
                    if not np.isfinite(jp): continue
                    price = float(x.ask * z.ask)
                    if jp - price - fee_of(price) < 0.02: continue
                    add_parlay(nm, [x.ticker + ":" + x.side, z.ticker + ":" + z.side], price, int(x.win * z.win), x.gdate, x.event_key, "product_of_asks_APPROX", sport)
    Wp = W[W.series.map(market_kind) == "prop"].copy()
    Wp = Wp.merge(dec[["event", "snapshot_id"]], on=["event", "snapshot_id"])
    prop_rows = []
    for r in Wp.itertuples():
        y = graded.get(r.ticker)
        if y is None: continue
        for side in ["yes", "no"]:
            ask = r.yes_ask if side == "yes" else r.no_ask
            if not (np.isfinite(ask) and 0.60 <= ask <= 0.85): continue
            prop_rows.append({"sport": r.sport, "event": r.event, "ticker": r.ticker, "side": side, "ask": float(ask),
                              "win": int(y) if side == "yes" else 1 - int(y)})
    PR = pd.DataFrame(prop_rows)
    log("graded prop side rows at decision snapshots", len(PR))
    if len(PR):
        for nm, cond in [("P05_2leg_team_prop_model_team", "model"), ("P06_2leg_team_prop_fav_team", "fav"), ("P08_2leg_team_prop_book_team", "book")]:
            if cond == "model": tp = team_yes[team_yes.edge_model >= 0.02]
            elif cond == "book": tp = team_yes[team_yes.edge_book >= 0.02]
            else: tp = team_yes[(team_yes.ask >= 0.55) & (team_yes.ask <= 0.85)]
            tp = tp.drop_duplicates(["event", "kind"])
            for x in tp.itertuples():
                pp = PR[PR.event == x.event]
                if not len(pp): continue
                pp = pp.iloc[(pp.ask - 0.72).abs().argsort().values[:2]]
                for z in pp.itertuples():
                    add_parlay(nm, [x.ticker + ":" + x.side, z.ticker + ":" + z.side], float(x.ask * z.ask), int(x.win * z.win), x.gdate, x.event_key,
                               "product_of_asks_APPROX_independence", x.sport)
    pool3 = team_yes[(team_yes.edge_model >= 0.01)].drop_duplicates(["event", "kind"]).sort_values(["gdate", "event", "ticker", "side"])
    for gd, g in pool3.groupby("gdate"):
        g = g.reset_index(drop=True)
        cnt = 0
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                for k in range(j + 1, len(g)):
                    if len({g.event[i], g.event[j], g.event[k]}) < 3: continue
                    cnt += 1
                    if cnt % 11 != 0: continue
                    add_parlay("P07_3leg_team_diff_games_model_edge", [g.ticker[i] + ":" + g.side[i], g.ticker[j] + ":" + g.side[j], g.ticker[k] + ":" + g.side[k]],
                               float(g.ask[i] * g.ask[j] * g.ask[k]), int(g.win[i] * g.win[j] * g.win[k]), gd,
                               g.event_key[i] + "|" + g.event_key[j], "product_of_asks_APPROX", g.sport[i])
    tk_export = pd.read_csv(os.path.join(dd, "real_tickets_export.csv"))
    tk_export = tk_export[tk_export.platform == "kalshi"].copy()
    tk_export["key"] = tk_export.ticket_id.astype(str).str.replace("KXMVECROSSCATEGORY0-", "KXMVECROSSCATEGORY-", regex=False)
    mult = dict(zip(tk_export.key, pd.to_numeric(tk_export.fill_price_or_mult, errors="coerce")))
    tks = pd.read_parquet(os.path.join(dd, "kalshi_combo_tickets.parquet"))
    cl = combo_legs.copy()
    cl["sport_u"] = cl.sport.astype(str).str.upper().replace({"CBB": "NCAAB", "CFB": "NCAAF"})
    cl["kind"] = cl.series.map(market_kind)
    cl["event"] = cl.market_ticker.str.split("-").str[1]
    cl["tdate"] = [parse_event(e)[0] for e in cl.event]
    for t, g in cl.groupby("ticker"):
        if not g.kind.isin(["moneyline", "spread", "total", "team_total"]).any(): continue
        if g.tdate.isna().any() or (g.tdate >= CUTOFF).any() or (~g.sport_u.isin(CORE)).any(): continue
        if (g.sport_u == "NCAAB").any(): continue
        res = tks[tks.ticker == t]
        if not len(res): continue
        tr = str(res.ticket_result.iloc[0])
        if tr not in ("yes", "no"): continue
        m = mult.get(t)
        if m is None or not np.isfinite(m) or m <= 1.0: continue
        price = 1.0 / m
        if not (0 < price < 1): continue
        add_parlay("P09_real_combos_with_team_legs", [t], float(price), int(tr == "yes"), pd.Timestamp(g.tdate.max()),
                   "|".join(sorted(set(g.sport_u + ":" + g.event))[:3]), "actual_combo_price", str(g.sport_u.iloc[0]))
    P = pd.DataFrame(parlays)
    log("parlay rows", len(P), P.strategy.value_counts().to_dict() if len(P) else {})

    SS = pd.concat([r for r in strat_rows if len(r)] + ([P] if len(P) else []), ignore_index=True)
    n_declared = len(SINGLE_STRATS) + len(PARLAY_STRATS)
    assert n_declared <= 40
    cands = eval_rows(SS, n_declared) if len(SS) else []
    present = {c["strategy"] for c in cands}
    for nm in [s[0] for s in SINGLE_STRATS] + [s[0] for s in PARLAY_STRATS]:
        if nm not in present:
            cands.append({"strategy": nm, "n": 0, "wins": 0, "losses": 0, "forward_n": 0, "forward_wins": 0, "forward_losses": 0, "forward_pnl": None,
                          "wf_clustered_t": None, "forward_clustered_t": None, "forward_p_one": None, "real_price": True, "pnl_per_contract": None, "price_basis": "none"})
    cands = apply_gate(cands, n_declared)
    desc_map = {nm: d for nm, fn, d in SINGLE_STRATS}; desc_map.update({nm: d for nm, d in PARLAY_STRATS})
    for c in cands: c["description"] = desc_map.get(c["strategy"])
    status_counts = {k: int(v) for k, v in pd.Series([c["status"] for c in cands]).value_counts().items()}
    log("strategy status", status_counts)

    # ---------------- Stage D: MC
    target = 20000 if args.smoke else int(args.mc_trials)
    mc = {}
    total_trials = 0
    gen = torch.Generator(device=device); gen.manual_seed(13)
    strat_sets = {}
    if len(SS):
        for nm, g in SS.groupby("strategy"):
            if len(g) >= 5:
                strat_sets[nm] = g
    per_set = int(math.ceil(target * 0.6 / max(len(strat_sets), 1)))
    for nm, g in strat_sets.items():
        pnl = contract_pnl(g.win, g.price)
        dfc = pd.DataFrame({"pnl": pnl, "k": g.event_key.values})
        agg = dfc.groupby("k").pnl.agg(["sum", "count"])
        sums = torch.tensor(agg["sum"].values, dtype=torch.float32, device=device)
        cnts = torch.tensor(agg["count"].values, dtype=torch.float32, device=device)
        G = len(agg)
        means = []
        done = 0
        while done < per_set:
            B = min(2000, per_set - done)
            idx = torch.randint(0, G, (B, G), generator=gen, device=device)
            m = sums[idx].sum(1) / cnts[idx].sum(1)
            means.append(m)
            done += B
        mm_ = torch.cat(means)
        total_trials += int(len(mm_))
        mc[nm] = {"type": "game_cluster_bootstrap_realized_pnl", "trials": int(len(mm_)), "clusters": int(G),
                  "mean": float(mm_.mean()), "p05": float(torch.quantile(mm_, 0.05)), "p95": float(torch.quantile(mm_, 0.95)),
                  "prob_positive": float((mm_ > 0).float().mean())}
    sim_trials_target = target - total_trials
    sim_res = {}
    model_rows = S_all[S_all.p_ens.notna() & S_all.kind.isin(["moneyline", "spread", "total", "team_total"])].reset_index(drop=True)
    if len(model_rows) and sim_trials_target > 0:
        ev_keys = model_rows.event_key.unique()
        n_sims = int(max(1, sim_trials_target // max(len(ev_keys), 1)))
        n_sims = min(n_sims, 200000)
        hits_sim = np.full(len(model_rows), np.nan); sims_done = 0
        for ek in ev_keys:
            sport, event = ek.split(":", 1)
            pr = preds.get((sport, event)); hk = home_of.get((sport, event))
            if pr is None or hk is None: continue
            mu_h, mu_a = pr["ens"]; st = pr["stats"]["ens"]
            mean = torch.tensor([mu_h, mu_a], dtype=torch.float32, device=device)
            cov = torch.tensor([[st["sd_home"] ** 2, st["cov"]], [st["cov"], st["sd_away"] ** 2]], dtype=torch.float32, device=device) + torch.eye(2, device=device) * 1e-6
            L = torch.linalg.cholesky(cov)
            z = torch.randn((n_sims, 2), generator=gen, device=device)
            sims = torch.round(mean + z @ L.T)
            hs, as_ = sims[:, 0], sims[:, 1]
            idx = np.where(model_rows.event_key.values == ek)[0]
            for i in idx:
                r = model_rows.iloc[i]
                m = team_meta[r.ticker]
                if m["kind"] == "total":
                    y = (hs + as_) >= m["thr"]
                else:
                    team_home = (m["sel_team"] == hk[0])
                    ts, os_ = (hs, as_) if team_home else (as_, hs)
                    if m["kind"] == "moneyline": y = ts > os_
                    elif m["kind"] == "spread": y = (ts - os_) >= m["thr"]
                    else: y = ts >= m["thr"]
                if r.side == "no": y = ~y
                hits_sim[i] = float(y.float().mean())
            sims_done += n_sims
        total_trials += int(sims_done)
        model_rows["p_sim"] = hits_sim
        mr_ok = model_rows[model_rows.p_sim.notna()]
        if len(mr_ok):
            sim_res = {"type": "correlated_bivariate_normal_score_simulation_real_settled_legs", "events": int(len(ev_keys)), "sims_per_event": int(n_sims),
                       "trials": int(sims_done), "legs": int(len(mr_ok)),
                       "mean_sim_p": float(mr_ok.p_sim.mean()), "realized_hit": float(mr_ok.win.mean()),
                       "mean_kalshi_ask": float(mr_ok.ask.mean()),
                       "logloss_sim": logloss(mr_ok.win, mr_ok.p_sim), "logloss_kalshi_ask": logloss(mr_ok.win, mr_ok.ask)}
            e_sim = mr_ok.p_sim - mr_ok.ask - fee_of(mr_ok.ask)
            sel = mr_ok[e_sim >= 0.03]
            if len(sel):
                pnl = contract_pnl(sel.win, sel.ask)
                sim_res["sim_edge_ge3c_informational"] = {"n": int(len(sel)), "pnl_per_contract": float(np.mean(pnl)), "hit": float(sel.win.mean())}
    log("MC trials", total_trials)

    coverage = {
        "snapshot_team_events_by_sport": {k: int(v) for k, v in ev.groupby("sport").size().items()},
        "score_match": score_stats, "settled_team_tickers": len(settle),
        "settle_source_counts": {k: int(v) for k, v in pd.Series(list(settle_src.values())).value_counts().items()},
        "score_vs_graded": agree, "graded_conflicts": int(n_conflict),
        "decision_rows": int(len(D)), "decision_median_minutes_to_tip": float(D.minutes_to_tip.median()),
        "candidate_markets": int(len(C)), "candidates_with_model": int(C.p_ens.notna().sum()), "candidates_with_book_open": int(C.p_book.notna().sum()),
        "candidates_settled": int(C.yes_won.notna().sum()), "team_total_recorded_rows": int(len(TT)),
        "side_level_settled": int(len(S_all)), "book_snapshot_kinds": {str(k): int(v) for k, v in C.book_kind.value_counts(dropna=False).items()},
        "history_games": {k: int(v) for k, v in H.groupby("sport").size().items()},
        "history_date_ranges": {sp: [str(g.date.min().date()), str(g.date.max().date())] for sp, g in H.groupby("sport")},
        "graded_prop_side_rows_decision": int(len(PR)),
        "nfl_note": "No NFL/NCAAF historical score table in safe exports; NFL/NCAAF/NCAAB evaluated via settlement + consistency only (no score model).",
    }
    notes = [
        "Decision snapshot per event: snapshot with minutes_to_tip closest to 60 (prefer 15..360 min pregame).",
        "Sportsbook combination uses book ladders only when the book snapshot precedes the Kalshi decision snapshot; closing book snapshots are ~5 min pre-tip (after decision) and are not used.",
        "Model probabilities from bivariate normal joint scores with continuity correction; residual sd/cov from in-sample residuals inflated by sqrt(n/(n-p)).",
        "Constructed parlays priced at product of leg asks: APPROXIMATION (no combo quote exists). Real combos with team legs use actual combo price 1/multiplier.",
        "Executable arbitrage requires buying every leg at its recorded ask with fee 0.07*P*(1-P) per leg; midpoint monotonicity violations are reported as inconsistent-but-not-executable.",
        "NCAAB shadow-only. Forward window: game date >= 2026-12-18 and < 2026-12-27. Walk-forward strictly chronological; training games strictly earlier than test block start.",
        "MC: game-cluster bootstrap of realized PnL per strategy plus correlated bivariate-normal score simulation on real settled legs; no dummy trials.",
        "Home/away for NBA/NHL from box scores; when a snapshot event has no box match, ticker order away-then-home is assumed (verified on finals).",
    ]
    rep = {"version": VERSION, "generated_local": time.strftime("%Y-%m-%d %H:%M:%S"), "script_sha256": script_sha, "env": env, "args": vars(args),
           "inputs": manifest, "holdout": {"cutoff": str(CUTOFF.date()), "audit": AUDIT}, "coverage": coverage,
           "stageA": {"folds": fold_logs, "features": FEATS, "accuracy": acc_rows},
           "stageB": {"consistency": cons, "examples": cons_examples, "portfolios": port_rows[:60], "team_totals": tt_check},
           "stageC": {"n_predeclared": n_declared, "strategies": cands, "shadow_ncaab": shadow_ncaab,
                      "predeclared": {"singles": [s[0] for s in SINGLE_STRATS], "parlays": [s[0] for s in PARLAY_STRATS]}},
           "stageD": {"bootstrap": mc, "simulation": sim_res, "mc_trials_total": int(total_trials), "mc_trials_target": int(target), "dummy_trials": 0},
           "status_counts": status_counts, "gate": GATE, "notes": notes, "runtime_sec": round(time.time() - T0, 1)}
    jdump(rep, os.path.join(args.out_dir, "batch13_game_markets_report.json"))
    write_md(rep, os.path.join(args.out_dir, "batch13_game_markets_report.md"))
    try:
        C.to_parquet(os.path.join(args.out_dir, "batch13_decision_markets.parquet"), index=False)
    except Exception as e:
        log("parquet write failed", e)
    with open(os.path.join(args.out_dir, "batch13.done"), "w") as f:
        f.write("ok\n")
    log("DONE status", status_counts, "mc", total_trials)

def fmt(x, nd=4):
    if x is None: return "-"
    try:
        if not np.isfinite(x): return "-"
        return f"{x:.{nd}f}"
    except Exception:
        return str(x)

def write_md(rep, path):
    L = []
    L.append(f"# Runpod GPU Batch 13 ({rep['version']}): team-level Kalshi markets, joint score models, cross-market consistency\n")
    L.append(f"Generated {rep['generated_local']} PT. Script SHA-256 {rep['script_sha256']}. Device: {rep['env'].get('device_used')} ({rep['env'].get('gpu_name')}). Runtime {rep['runtime_sec']}s.\n")
    L.append("Research / paper only. Core 6 sports; NCAAB shadow-only. All dates < 2026-12-27.\n")
    L.append("## Holdout audit\n")
    for k, v in rep["holdout"]["audit"].items():
        L.append(f"- {k}: rows {v['rows_before_filter']} -> {v['rows_after_filter']}, dates {v['min_date']} .. {v['max_date']}")
    L.append("\n## Coverage\n")
    for k, v in rep["coverage"].items():
        L.append(f"- {k}: {json.dumps(v, default=_jd)}")
    L.append("\n## Stage A: joint team-score models (walk-forward)\n")
    L.append(f"Features: {', '.join(rep['stageA']['features'])}\n")
    for f in rep["stageA"]["folds"]:
        L.append(f"- {f['sport']} fold {f['fold']} test {f['test_start']}..{f['test_end']}: train games {f['train_games']} (max {f['train_max_date']}), test events {f['test_events']}, RMSE {json.dumps(f['score_rmse'], default=_jd)}")
    L.append("\n| sport | kind | part | n | events | LL Kalshi ask | LL ens | LL xgb | LL cat | LL torch | n book | LL book open | LL Kalshi (book subset) |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rep["stageA"]["accuracy"]:
        L.append(f"| {r['sport']} | {r['kind']} | {r['part']} | {r['n']} | {r['events']} | {fmt(r['logloss_kalshi_ask'])} | {fmt(r.get('logloss_ens'))} | {fmt(r.get('logloss_xgb'))} | {fmt(r.get('logloss_cat'))} | {fmt(r.get('logloss_torch'))} | {r['n_book']} | {fmt(r.get('logloss_book_open'))} | {fmt(r.get('logloss_kalshi_ask_on_book_subset'))} |")
    L.append("\n## Stage B: cross-market consistency\n")
    c = rep["stageB"]["consistency"]
    for k in ["snapshots_scanned", "event_snapshots_scanned", "yes_no", "winners", "spread_ladder", "total_ladder", "ml_vs_spread", "team_total_vs_related", "by_sport", "executable_portfolios_distinct", "executable_portfolios_raw", "executable_settlement", "executable_by_type"]:
        L.append(f"- {k}: {json.dumps(c.get(k), default=_jd)}")
    L.append("\nExecutable examples:")
    for e in rep["stageB"]["examples"]["executable"][:15]:
        L.append(f"- {json.dumps(e, default=_jd)}")
    L.append("\nInconsistent but not executable examples:")
    for e in rep["stageB"]["examples"]["inconsistent_not_executable"][:15]:
        L.append(f"- {json.dumps(e, default=_jd)}")
    L.append("\n## Stage C: predeclared paper strategies\n")
    L.append(f"Predeclared strategies: {rep['stageC']['n_predeclared']}. Status counts: {json.dumps(rep['status_counts'])}\n")
    L.append("| strategy | n | hit | mean price | pnl/contract | WF n | WF t | fwd n | fwd W/L | fwd pnl | fwd t | bonf p | BH q | basis | status | failures |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for s in rep["stageC"]["strategies"]:
        L.append(f"| {s['strategy']} | {s['n']} | {fmt(s.get('hit'),3)} | {fmt(s.get('mean_price'),3)} | {fmt(s.get('pnl_per_contract'))} | {s.get('wf_n')} | {fmt(s.get('wf_clustered_t'),2)} | {s.get('forward_n')} | {s.get('forward_wins')}/{s.get('forward_losses')} | {fmt(s.get('forward_pnl'))} | {fmt(s.get('forward_clustered_t'),2)} | {fmt(s.get('bonferroni_p'),3)} | {fmt(s.get('bh_q'),3)} | {s.get('price_basis')} | {s.get('status')} | {','.join(s.get('gate_failures', []))} |")
    L.append(f"\nNCAAB shadow: {json.dumps(rep['stageC']['shadow_ncaab'])}\n")
    L.append("## Stage D: Monte Carlo\n")
    d = rep["stageD"]
    L.append(f"Total trials {d['mc_trials_total']} (target {d['mc_trials_target']}), dummy trials {d['dummy_trials']}.\n")
    for k, v in d["bootstrap"].items():
        L.append(f"- {k}: {json.dumps(v, default=_jd)}")
    L.append(f"- simulation: {json.dumps(d['simulation'], default=_jd)}")
    L.append("\n## Notes\n")
    for n in rep["notes"]:
        L.append(f"- {n}")
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")

if __name__ == "__main__":
    try:
        main()
    except Exception:
        print(__import__("traceback").format_exc(), flush=True)
        sys.exit(1)

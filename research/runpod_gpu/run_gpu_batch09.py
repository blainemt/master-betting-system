#!/usr/bin/env python3
"""Runpod GPU Batch 09 (batch09_v1): Sharp Sportsbook vs Kalshi Price Discrepancy, Vig-Free Consensus & Joint Parlay Edge.

Research / paper only. Reads ONLY safe exported research files from --data-dir. Never opens production
databases or live models. Core 6 sports only (NCAAB shadow-only). Every Kalshi leg date and every sportsbook
commence time is < 2026-12-27 (asserted). Sportsbook rows are pregame only (snapshot_ts <= commence_time).
"""
import argparse, hashlib, json, math, os, re, sys, time, warnings, unicodedata
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

T0 = time.time()
VERSION = "batch09_v1"
CUTOFF = pd.Timestamp("2026-12-27")
CUTOFF_UTC = pd.Timestamp("2026-12-27T08:00:00Z")
CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
FEE_K = 0.07
SHARP_BOOKS = ["pinnacle", "betonlineag", "lowvig", "circasports"]
GATE = {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_clustered_t_min": 2.0,
        "forward_clustered_t_min": 3.0, "bonferroni_p_max": 0.05, "bh_q_max": 0.05,
        "positive_ev_after_fee": True, "real_market_asks_only": True, "ncaab_never_promote": True}

def rss():
    try:
        for l in open("/proc/self/status"):
            if l.startswith("VmRSS"): return int(l.split()[1]) // 1024
    except Exception:
        return -1
    return -1

def log(*a):
    print(f"[{time.time()-T0:8.1f}s] [rss {rss()}MB]", *a, flush=True)

def clip(p, lo=1e-4, hi=1 - 1e-4):
    return np.clip(np.asarray(p, dtype=np.float64), lo, hi)

def logit(p):
    p = clip(p); return np.log(p / (1 - p))

def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.asarray(x, float)))

def brier(y, p):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))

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

def walk_forward_blocks(dates, n_blocks, min_train_frac=0.35):
    ud = np.array(sorted(pd.unique(dates)))
    start = max(1, int(len(ud) * min_train_frac))
    rest = ud[start:]
    blocks = np.array_split(rest, n_blocks) if len(rest) else []
    return [(pd.Timestamp(b[0]), pd.Timestamp(b[-1])) for b in blocks if len(b)]

# -----------------------------------------------------------------------------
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

def parse_ticker(mt):
    """-> (event_date, event_code, teams_code, selection, threshold_str)"""
    parts = str(mt).split("-")
    if len(parts) < 2:
        return pd.NaT, None, None, "", None
    sel = parts[2] if len(parts) > 2 else ""
    thr = parts[3] if len(parts) > 3 else None
    m = EV_RE.match(parts[1])
    if not m:
        return pd.NaT, parts[1], None, sel, thr
    yy, mon, dd, hhmm, teams = m.groups()
    try:
        d = pd.Timestamp(2000 + int(yy), MONTHS[mon], int(dd))
    except Exception:
        d = pd.NaT
    return d, parts[1], teams, sel, thr

def leg_kind(series):
    s = str(series).upper()
    if "1H" in s or "1Q" in s or "2H" in s or "3Q" in s or "4Q" in s: return "period"
    if "TEAMTOTAL" in s: return "team_total"
    if "SPREAD" in s: return "spread"
    if "TOTAL" in s: return "total"
    if s.endswith("GAME") or s.endswith("ML"): return "moneyline"
    if "1H" in s or "1Q" in s or "2H" in s: return "period"
    return "player"

def name_tokens(n):
    s = unicodedata.normalize("NFKD", str(n)).encode("ascii", "ignore").decode().lower()
    s = s.replace("-", " ").replace(".", " ").replace("'", "")
    return [t for t in re.sub(r"[^a-z ]", " ", s).split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]

def player_key(n):
    t = name_tokens(n)
    if len(t) < 2: return None
    return t[0][0] + "".join(t[1:])

def norm_team(n):
    s = unicodedata.normalize("NFKD", str(n)).encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ").replace("'", "").replace(".", " ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\bst\b", "state", s)
    s = re.sub(r"\buniv\b", "university", s)
    return re.sub(r"\s+", " ", s).strip()

PRO_TEAMS = {
 "NBA": {"ATL": "Atlanta Hawks", "BOS": "Boston Celtics", "BKN": "Brooklyn Nets", "CHA": "Charlotte Hornets", "CHI": "Chicago Bulls",
         "CLE": "Cleveland Cavaliers", "DAL": "Dallas Mavericks", "DEN": "Denver Nuggets", "DET": "Detroit Pistons", "GSW": "Golden State Warriors",
         "HOU": "Houston Rockets", "IND": "Indiana Pacers", "LAC": "Los Angeles Clippers", "LAL": "Los Angeles Lakers", "MEM": "Memphis Grizzlies",
         "MIA": "Miami Heat", "MIL": "Milwaukee Bucks", "MIN": "Minnesota Timberwolves", "NOP": "New Orleans Pelicans", "NYK": "New York Knicks",
         "OKC": "Oklahoma City Thunder", "ORL": "Orlando Magic", "PHI": "Philadelphia 76ers", "PHX": "Phoenix Suns", "POR": "Portland Trail Blazers",
         "SAC": "Sacramento Kings", "SAS": "San Antonio Spurs", "TOR": "Toronto Raptors", "UTA": "Utah Jazz", "WAS": "Washington Wizards"},
 "NHL": {"ANA": "Anaheim Ducks", "BOS": "Boston Bruins", "BUF": "Buffalo Sabres", "CGY": "Calgary Flames", "CAR": "Carolina Hurricanes",
         "CHI": "Chicago Blackhawks", "COL": "Colorado Avalanche", "CBJ": "Columbus Blue Jackets", "DAL": "Dallas Stars", "DET": "Detroit Red Wings",
         "EDM": "Edmonton Oilers", "FLA": "Florida Panthers", "LA": "Los Angeles Kings", "LAK": "Los Angeles Kings", "MIN": "Minnesota Wild",
         "MTL": "Montreal Canadiens", "NSH": "Nashville Predators", "NJ": "New Jersey Devils", "NJD": "New Jersey Devils", "NYI": "New York Islanders",
         "NYR": "New York Rangers", "OTT": "Ottawa Senators", "PHI": "Philadelphia Flyers", "PIT": "Pittsburgh Penguins", "SJ": "San Jose Sharks",
         "SJS": "San Jose Sharks", "SEA": "Seattle Kraken", "STL": "St Louis Blues", "TB": "Tampa Bay Lightning", "TBL": "Tampa Bay Lightning",
         "TOR": "Toronto Maple Leafs", "UTA": "Utah Mammoth", "VAN": "Vancouver Canucks", "VGK": "Vegas Golden Knights", "WSH": "Washington Capitals",
         "WPG": "Winnipeg Jets"},
 "NFL": {"ARI": "Arizona Cardinals", "ATL": "Atlanta Falcons", "BAL": "Baltimore Ravens", "BUF": "Buffalo Bills", "CAR": "Carolina Panthers",
         "CHI": "Chicago Bears", "CIN": "Cincinnati Bengals", "CLE": "Cleveland Browns", "DAL": "Dallas Cowboys", "DEN": "Denver Broncos",
         "DET": "Detroit Lions", "GB": "Green Bay Packers", "HOU": "Houston Texans", "IND": "Indianapolis Colts", "JAX": "Jacksonville Jaguars",
         "JAC": "Jacksonville Jaguars", "KC": "Kansas City Chiefs", "LV": "Las Vegas Raiders", "LAC": "Los Angeles Chargers", "LAR": "Los Angeles Rams",
         "MIA": "Miami Dolphins", "MIN": "Minnesota Vikings", "NE": "New England Patriots", "NO": "New Orleans Saints", "NYG": "New York Giants",
         "NYJ": "New York Jets", "PHI": "Philadelphia Eagles", "PIT": "Pittsburgh Steelers", "SF": "San Francisco 49ers", "SEA": "Seattle Seahawks",
         "TB": "Tampa Bay Buccaneers", "TEN": "Tennessee Titans", "WAS": "Washington Commanders"},
}
TEAM_ALIAS = {"utah hockey club": "utah mammoth"}

def canon_team(n):
    t = norm_team(n)
    return TEAM_ALIAS.get(t, t)

PLAYER_MARKETS = {
 "KXNBAPTS": "player_points", "KXNBAPTSPROT": "player_points", "KXNBAREB": "player_rebounds", "KXNBAREBPROT": "player_rebounds",
 "KXNBAAST": "player_assists", "KXNBAASTPROT": "player_assists", "KXNBA3PT": "player_threes", "KXNBA3PTPROT": "player_threes",
 "KXNHLPTS": "player_points", "KXNHLGOAL": "player_goals", "KXNHLAST": "player_assists",
 "KXNFLRECYDS": "player_reception_yds", "KXNFLRECYDSPROT": "player_reception_yds", "KXNFLREC": "player_receptions", "KXNFLRECPROT": "player_receptions",
 "KXNFLRSHYDS": "player_rush_yds", "KXNFLRSHYDSPROT": "player_rush_yds", "KXNFLPASSYDS": "player_pass_yds", "KXNFLPASSYDSPROT": "player_pass_yds",
 "KXNFLPASSTDS": "player_pass_tds", "KXNFLPASSTDSPROT": "player_pass_tds", "KXNFLTD": "player_anytime_td", "KXNFLTDPROT": "player_anytime_td",
}
FWD_PLAYER_MARKETS = {("NBA", "points"): "player_points", ("NBA", "rebounds"): "player_rebounds", ("NBA", "assists"): "player_assists",
                      ("NBA", "threes"): "player_threes", ("NHL", "points"): "player_points", ("NHL", "goals"): "player_goals",
                      ("NHL", "assists"): "player_assists"}

def split_teams(teams, sport):
    """Split concatenated Kalshi team codes into (code_a, code_b)."""
    if not teams: return None, None
    if sport in PRO_TEAMS:
        codes = PRO_TEAMS[sport]
        for k in range(2, len(teams) - 1):
            a, b = teams[:k], teams[k:]
            if a in codes and b in codes:
                return a, b
    return None, None

def selection_team_code(sel, teams, sport):
    a, b = split_teams(teams, sport)
    if a and (sel.startswith(a) or sel.startswith(b)):
        cands = [c for c in (a, b) if sel.startswith(c)]
        return max(cands, key=len)
    m = re.match(r"([A-Z]+)", sel or "")
    return m.group(1) if m else None

# ----------------------------------------------------------------------------- loading Kalshi
def load_kalshi(dd):
    tk = pd.read_parquet(os.path.join(dd, "kalshi_combo_tickets.parquet"))
    lg = pd.read_parquet(os.path.join(dd, "kalshi_combo_legs.parquet"))
    n0 = len(lg)
    pt = lg.market_ticker.map(parse_ticker)
    lg["event_date"] = [x[0] for x in pt]
    lg["event"] = [x[1] for x in pt]
    lg["teams"] = [x[2] for x in pt]
    lg["sel"] = [x[3] for x in pt]
    lg["thr_s"] = [x[4] for x in pt]
    lg["sport"] = lg.sport.astype(str).str.upper().replace({"CBB": "NCAAB", "CFB": "NCAAF"})
    bad = lg.groupby("ticker").apply(lambda g: bool(g.event_date.isna().any() or (g.event_date >= CUTOFF).any() or (~g.sport.isin(CORE)).any()))
    bad_t = set(bad[bad].index)
    excl = {"tickets_total": int(lg.ticker.nunique()), "tickets_excluded_holdout_or_noncore_or_unparsed": len(bad_t)}
    lg = lg[~lg.ticker.isin(bad_t)].copy()
    tk = tk[~tk.ticker.isin(bad_t)].copy()
    _audit("kalshi_combo_legs", lg, "event_date", n0)
    # descriptions / protected flags
    desc, prot = {}, {}
    la_rows = []
    fp = os.path.join(dd, "legs_all.jsonl")
    if os.path.exists(fp):
        with open(fp) as f:
            for line in f:
                try: la_rows.append(json.loads(line))
                except Exception: pass
    la = pd.DataFrame(la_rows)
    if len(la):
        la["slate"] = pd.to_datetime(la["slate_date"].fillna(la["date"]), errors="coerce")
        n_la = len(la)
        la = la[la.slate < CUTOFF]
        _audit("legs_all_jsonl", la, "slate", n_la)
        for t, p in zip(la.ticker, la.player):
            if isinstance(p, str): desc.setdefault(t, p)
        for t, p in zip(la.ticker, la.player):
            if isinstance(p, str) and "PROTECTED" in p.upper(): prot[t] = True
    rt = pd.read_csv(os.path.join(dd, "real_ticket_legs_export.csv"))
    rt = rt[rt.platform == "kalshi"].copy()
    rt["key"] = rt.ticket_id.astype(str).str.replace("KXMVECROSSCATEGORY0-", "KXMVECROSSCATEGORY-", regex=False)
    pe = rt.market_or_ticker.map(parse_ticker)
    rt["event_date"] = [x[0] for x in pe]
    n_rt = len(rt)
    rt = rt[rt.event_date.notna() & (rt.event_date < CUTOFF)]
    _audit("real_ticket_legs_export", rt, "event_date", n_rt)
    for t, p in zip(rt.market_or_ticker, rt.selection_desc):
        if isinstance(p, str): desc.setdefault(t, p)
    for t, p in zip(rt.market_or_ticker, rt.is_protected):
        if str(p).lower() in ("yes", "true", "1"): prot[t] = True
    rt2 = rt[["key", "leg_index", "fill_price", "closing_market_price"]].drop_duplicates(["key", "leg_index"])
    lg = lg.merge(rt2, left_on=["ticker", "leg_idx"], right_on=["key", "leg_index"], how="left")
    lg["ask"] = pd.to_numeric(lg.side_ask, errors="coerce")
    lg["ask_source"] = np.where(lg.ask.notna(), "side_ask", None)
    m = lg.ask.isna() & lg.fill_price.notna()
    lg.loc[m, "ask"] = lg.loc[m, "fill_price"]; lg.loc[m, "ask_source"] = "export_fill_price"
    px = lg[lg.ask.notna()].groupby(["market_ticker", "side"]).ask.median()
    m = lg.ask.isna()
    if m.any():
        lg.loc[m, "ask"] = [px.get((a, b), np.nan) for a, b in zip(lg.market_ticker[m], lg.side[m])]
        lg.loc[m & lg.ask.notna(), "ask_source"] = "same_market_other_ticket"
    lg["cal_any"] = pd.to_numeric(lg.cal_p, errors="coerce")
    for c in ["model_p", "placement_p_alt"]:
        lg["cal_any"] = lg["cal_any"].fillna(pd.to_numeric(lg[c], errors="coerce"))
    lg["side"] = lg.side.astype(str).str.upper()
    lg["series"] = lg.series.astype(str).str.upper()
    lg["desc"] = lg.market_ticker.map(desc)
    lg["prot"] = (lg.series.str.contains("PROT") | lg.market_ticker.map(lambda t: prot.get(t, False))).astype(int)
    lg["kind"] = lg.series.map(leg_kind)
    lg["outcome"] = lg.outcome.astype(str)
    excl["leg_ask_sources"] = {str(k): int(v) for k, v in lg.ask_source.value_counts(dropna=False).items()}
    return tk, lg, excl, desc

def load_forward(dd, desc):
    fp = os.path.join(dd, "fs_parlay_forward_legs.parquet")
    f = pd.read_parquet(fp)
    n0 = len(f)
    f["date"] = pd.to_datetime(f.date, errors="coerce")
    f["sport"] = f.sport.astype(str).str.upper().replace({"CBB": "NCAAB"})
    f = f[(f.date < CUTOFF) & f.sport.isin(CORE) & (f.price_source == "kalshi_ask")].copy()
    f = f[f.ask.notna() & f.hit.isin([0, 1])]
    _audit("fs_parlay_forward_legs", f, "date", n0)
    f["side"] = f.side.astype(str).str.upper()
    return f

def input_manifest(dd):
    out = []
    for fn in sorted(os.listdir(dd)):
        p = os.path.join(dd, fn)
        if os.path.isfile(p) and not fn.endswith((".db", ".sqlite", "-wal", "-shm")):
            st = os.stat(p)
            out.append({"file": fn, "bytes": st.st_size, "sha256": sha256_file(p)})
    return out

# ----------------------------------------------------------------------------- sportsbook odds
def amer_prob(price):
    price = np.asarray(price, float)
    return np.where(price < 0, -price / (-price + 100.0), 100.0 / (price + 100.0))

def power_devig(pa, pb):
    """Power devig of two implied probs; returns fair prob of side a."""
    pa = float(np.clip(pa, 1e-6, 1 - 1e-6)); pb = float(np.clip(pb, 1e-6, 1 - 1e-6))
    if pa + pb <= 1.0:
        return pa / (pa + pb)
    lo, hi = 1.0, 10.0
    for _ in range(40):
        k = 0.5 * (lo + hi)
        if pa ** k + pb ** k > 1.0: lo = k
        else: hi = k
    k = 0.5 * (lo + hi)
    a = pa ** k
    return a / (a + pb ** k)

def load_odds(dd):
    od = pd.read_parquet(os.path.join(dd, "sharp_event_odds.parquet"))
    n0 = len(od)
    od["commence"] = pd.to_datetime(od.commence_time, utc=True, errors="coerce")
    od["snap"] = pd.to_datetime(od.snapshot_ts, utc=True, errors="coerce")
    od = od[od.commence.notna() & (od.commence < CUTOFF_UTC) & (od.snap <= od.commence)].copy()
    od["ldate"] = od.commence.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
    _audit("sharp_event_odds_pregame", od, "ldate", n0)
    assert (od.snap <= od.commence).all(), "post-commence sportsbook snapshot"
    od["sport_u"] = od.sport.astype(str).str.upper()
    od["imp"] = amer_prob(od.price)
    od["home_c"] = od.home_team.map(canon_team)
    od["away_c"] = od.away_team.map(canon_team)
    od["is_open"] = od.kind.astype(str).eq("open")
    # latest pregame snapshot per event x kind-group (open vs close)
    return od

def _latest(df):
    """keep, for each event and open/close group, rows from the latest snapshot."""
    key = ["event_id", "is_open"]
    last = df.groupby(key).snap.transform("max")
    return df[df.snap == last]

class OddsIndex:
    def __init__(self, od):
        self.od = od
        ev = od[["sport_u", "event_id", "ldate", "home_c", "away_c"]].drop_duplicates()
        self.events = ev
        self.team_events = {}
        for r in ev.itertuples():
            for t in (r.home_c, r.away_c):
                self.team_events.setdefault((r.sport_u, r.ldate, t), set()).add(r.event_id)
        self.ev_teams = {r.event_id: (r.home_c, r.away_c) for r in ev.itertuples()}
        pl = od[od.player.notna()][["sport_u", "event_id", "player"]].drop_duplicates()
        pl["pk"] = pl.player.map(player_key)
        pl = pl[pl.pk.notna()].merge(ev[["event_id", "ldate"]], on="event_id")
        self.players = {}
        for r in pl.itertuples():
            self.players.setdefault((r.sport_u, r.ldate), []).append((r.pk, r.player, r.event_id))
        self.by_event = dict(tuple(od.groupby("event_id")))
        # overround estimates for one-sided markets: median overround of two-way quotes by (sport, book, family)
        self.overround = {}

    def find_event_by_team(self, sport, ldate, team_c):
        s = self.team_events.get((sport, ldate, team_c))
        if s and len(s) == 1: return next(iter(s))
        return None

    def find_player(self, sport, ldate, sel):
        lst = self.players.get((sport, ldate))
        if not lst: return None, "no_event_or_players_on_date"
        s = str(sel).lower()
        c = [(pk, p, e) for pk, p, e in lst if pk in s]
        if not c: return None, "player_not_in_book_props"
        L = max(len(x[0]) for x in c)
        c = [x for x in c if len(x[0]) == L]
        names = set(x[1] for x in c)
        if len(names) > 1: return None, "ambiguous_player"
        return (c[0][1], c[0][2]), "ok"

def _book_quotes(rows_a, rows_b):
    """rows_a/rows_b: DataFrame with bookmaker, imp for side a and side b (same book). Returns per-book dict."""
    out = {}
    a = rows_a.groupby("bookmaker").imp.median()
    b = rows_b.groupby("bookmaker").imp.median() if rows_b is not None and len(rows_b) else pd.Series(dtype=float)
    for bk, pa in a.items():
        if bk in b.index:
            pb = float(b[bk])
            out[bk] = {"p_mult": float(pa / (pa + pb)), "p_pow": power_devig(pa, pb), "two_way": True, "overround": float(pa + pb - 1)}
        else:
            out[bk] = {"p_raw": float(pa), "two_way": False}
    return out

def summarize_books(bq, fallback_overround):
    if not bq:
        return None
    two = {k: v for k, v in bq.items() if v["two_way"]}
    res = {"n_books": len(bq), "n_books_two_way": len(two)}
    if two:
        pm = np.array([v["p_mult"] for v in two.values()]); pp = np.array([v["p_pow"] for v in two.values()])
        res.update({"p_mult": float(np.median(pm)), "p_pow": float(np.median(pp)), "p_book_median": float(np.median(pp)),
                    "book_dispersion_std": float(np.std(pp)) if len(pp) > 1 else 0.0,
                    "overround": float(np.median([v["overround"] for v in two.values()])), "devig": "two_way"})
        sharp = [v["p_pow"] for k, v in two.items() if k in SHARP_BOOKS]
    else:
        pr = np.array([v["p_raw"] for v in bq.values()])
        ovr = fallback_overround if fallback_overround is not None and np.isfinite(fallback_overround) else 0.06
        adj = np.clip(pr / (1.0 + max(ovr, 0.0)), 1e-4, 1 - 1e-4)
        res.update({"p_mult": float(np.median(adj)), "p_pow": float(np.median(adj)), "p_book_median": float(np.median(adj)),
                    "book_dispersion_std": float(np.std(adj)) if len(adj) > 1 else 0.0, "overround": float(ovr),
                    "devig": "one_sided_overround_adjusted"})
        sharp = [float(np.clip(v["p_raw"] / (1.0 + max(ovr, 0.0)), 1e-4, 1 - 1e-4)) for k, v in bq.items() if k in SHARP_BOOKS]
    res["p_sharp_novig"] = float(np.median(sharp)) if sharp else res["p_pow"]
    res["sharp_book_present"] = int(len(sharp) > 0)
    pin = [v.get("p_pow") for k, v in two.items() if k == "pinnacle"]
    res["p_pinnacle_novig"] = float(pin[0]) if pin else np.nan
    return res

def estimate_overrounds(od):
    """median two-way overround by (sport, market family) from main two-way markets."""
    out = {}
    d = _latest(od[~od.is_open])
    fam = d.market.astype(str).str.replace("_alternate", "", regex=False)
    d = d.assign(fam=fam)
    for (sp, mk), g in d.groupby(["sport_u", "fam"]):
        if mk == "alternate_spreads":
            a = g[["event_id", "bookmaker", "outcome", "point", "imp"]].copy()
            a["opp_point"] = -a.point
            b = g[["event_id", "bookmaker", "outcome", "point", "imp"]].rename(columns={"outcome": "opp", "point": "opp_point", "imp": "imp_b"})
            m = a.merge(b, on=["event_id", "bookmaker", "opp_point"])
            m = m[m.outcome != m.opp]
            if len(m): out[(sp, mk)] = float((m.imp + m.imp_b - 1).median())
        elif mk == "player_anytime_td":
            continue
        else:
            piv = g.pivot_table(index=["event_id", "bookmaker", "player", "point"], columns="outcome", values="imp", aggfunc="median")
            if "Over" in piv and "Under" in piv:
                s = (piv["Over"] + piv["Under"] - 1).dropna()
                if len(s): out[(sp, mk)] = float(s.median())
    return out

def _close_open(g):
    return g[~g.is_open], g[g.is_open]

def quote_player(idx, event_id, player, market_base, point, want_over, anytime=False):
    g = idx.by_event.get(event_id)
    if g is None: return None
    g = g[g.player == player]
    if not len(g): return None
    close, opn = _close_open(_latest(g))
    ovr_key = (g.sport_u.iloc[0], market_base)
    fb = idx.overround.get(ovr_key)
    def calc(df):
        if anytime:
            a = df[df.market == "player_anytime_td"]
            if not len(a): return None
            bq = _book_quotes(a, None)
            return summarize_books(bq, fb if fb is not None else 0.08)
        main = df[(df.market == market_base) & (df.point == point)]
        alt = df[(df.market == market_base + "_alternate") & (df.point == point)]
        side_a, side_b = ("Over", "Under") if want_over else ("Under", "Over")
        if len(main):
            a = main[main.outcome == side_a]; b = main[main.outcome == side_b]
            if len(a):
                return summarize_books(_book_quotes(a, b), fb)
        if len(alt):
            a = alt[alt.outcome == "Over"]
            if len(a):
                r = summarize_books(_book_quotes(a, None), fb)
                if r is not None and not want_over:
                    for k in ["p_mult", "p_pow", "p_book_median", "p_sharp_novig", "p_pinnacle_novig"]:
                        r[k] = 1 - r[k] if np.isfinite(r[k]) else r[k]
                if r is not None: r["devig"] = "alternate_ladder_one_sided"
                return r
        return None
    rc = calc(close) if len(close) else None
    src = "close"
    if rc is None and len(opn):
        rc = calc(opn); src = "open_only"
    if rc is None: return None
    ro = calc(opn) if len(opn) else None
    rc["snapshot_used"] = src
    rc["move_open_to_close"] = (rc["p_sharp_novig"] - ro["p_sharp_novig"]) if (ro is not None and src == "close") else np.nan
    return rc

def quote_spread(idx, event_id, team_c, point_team):
    """prob that team covers point_team (team handicap, e.g. -5.5)."""
    g = idx.by_event.get(event_id)
    if g is None: return None
    g = g[g.market == "alternate_spreads"].copy()
    if not len(g): return None
    g["oc"] = g.outcome.map(canon_team)
    close, opn = _close_open(_latest(g))
    fb = idx.overround.get((g.sport_u.iloc[0], "alternate_spreads"))
    def calc(df):
        a = df[(df.oc == team_c) & (np.isclose(df.point, point_team))]
        if not len(a): return None
        b = df[(df.oc != team_c) & (np.isclose(df.point, -point_team))]
        return summarize_books(_book_quotes(a, b), fb)
    rc = calc(close) if len(close) else None
    src = "close"
    if rc is None and len(opn):
        rc = calc(opn); src = "open_only"
    if rc is None: return None
    ro = calc(opn) if len(opn) else None
    rc["snapshot_used"] = src
    rc["move_open_to_close"] = (rc["p_sharp_novig"] - ro["p_sharp_novig"]) if (ro is not None and src == "close") else np.nan
    return rc

def quote_total(idx, event_id, point, want_over):
    g = idx.by_event.get(event_id)
    if g is None: return None
    g = g[(g.market == "alternate_totals") & np.isclose(g.point, point)]
    if not len(g): return None
    close, opn = _close_open(_latest(g))
    fb = idx.overround.get((g.sport_u.iloc[0], "alternate_totals"))
    sa, sb = ("Over", "Under") if want_over else ("Under", "Over")
    def calc(df):
        a = df[df.outcome == sa]
        if not len(a): return None
        return summarize_books(_book_quotes(a, df[df.outcome == sb]), fb)
    rc = calc(close) if len(close) else None
    src = "close"
    if rc is None and len(opn):
        rc = calc(opn); src = "open_only"
    if rc is None: return None
    ro = calc(opn) if len(opn) else None
    rc["snapshot_used"] = src
    rc["move_open_to_close"] = (rc["p_sharp_novig"] - ro["p_sharp_novig"]) if (ro is not None and src == "close") else np.nan
    return rc

# ----------------------------------------------------------------------------- college team-code map
def build_college_code_map(legs):
    """Learn Kalshi college team code -> sportsbook-style name from leg descriptions ('A@B ...', 'X wins')."""
    votes = {}
    col = legs[legs.sport.isin(["NCAAB", "NCAAF"])]
    for r in col[["sport", "teams", "sel", "desc", "kind"]].drop_duplicates().itertuples():
        d = r.desc if isinstance(r.desc, str) else ""
        selcode = re.match(r"([A-Z]+)", r.sel or "")
        selcode = selcode.group(1) if selcode else None
        if not selcode or not r.teams: continue
        m = re.match(r"\s*([^@]+?)@([^@]+?)\s+(SPREAD|TOTAL|ML)", d)
        if m and r.kind in ("spread",):
            a_name, b_name = m.group(1).strip(), m.group(2).strip()
            mm = re.search(r"\((.+?) wins by", d)
            if mm:
                sel_name = mm.group(1).strip()
                votes.setdefault((r.sport, selcode), {}).setdefault(sel_name, 0)
                votes[(r.sport, selcode)][sel_name] += 1
        m2 = re.match(r"\s*(.+?) wins", d)
        if m2 and r.kind in ("moneyline", "spread"):
            nm = m2.group(1).strip()
            if " by " not in nm and len(nm) < 40:
                votes.setdefault((r.sport, selcode), {}).setdefault(nm, 0)
                votes[(r.sport, selcode)][nm] += 1
        if r.kind == "moneyline" and d and "@" not in d and "wins" not in d and len(d) < 40:
            nm = re.sub(r"\s*\(.*\)\s*", "", d).strip()
            votes.setdefault((r.sport, selcode), {}).setdefault(nm, 0)
            votes[(r.sport, selcode)][nm] += 1
    return {k: max(v.items(), key=lambda x: x[1])[0] for k, v in votes.items()}

def college_event_lookup(idx, sport, ldate, code_map, codes):
    """Find event whose two teams match the learned names for the two Kalshi codes (fuzzy prefix match)."""
    names = [code_map.get((sport, c)) for c in codes if c]
    names = [n for n in names if n]
    if not names: return None, "college_code_unmapped"
    evs = idx.events[(idx.events.sport_u == sport) & (idx.events.ldate == ldate)]
    if not len(evs): return None, "no_book_events_on_date"
    hits = []
    for r in evs.itertuples():
        teams = [r.home_c, r.away_c]
        ok = 0
        for n in names:
            nn = norm_team(n).replace(" state", " st")
            for t in teams:
                tt = t.replace(" state", " st")
                if tt.startswith(nn + " ") or tt == nn or nn.startswith(tt):
                    ok += 1; break
        if ok == len(names) and ok > 0:
            hits.append(r.event_id)
    hits = list(set(hits))
    if len(hits) == 1: return hits[0], "ok"
    return None, ("college_event_ambiguous" if hits else "college_event_not_found")

SHARP_COLS = ["p_sharp_novig", "p_pinnacle_novig", "p_book_median", "p_mult", "p_pow", "book_dispersion_std", "n_books",
              "n_books_two_way", "sharp_book_present", "move_open_to_close"]

def _thr_point(thr_s):
    try:
        v = float(thr_s)
    except Exception:
        return None
    return v - 0.5

def match_leg(idx, code_map, sport, ldate, series, teams, sel, thr_s, side, kind):
    """Return (quote dict or None, reason). Quote probabilities are for the LEG side."""
    yes = side == "YES"
    if kind == "period":
        return None, "period_market_not_in_books"
    if kind == "team_total":
        return None, "team_total_not_in_books"
    if kind == "player":
        mk = PLAYER_MARKETS.get(series)
        if mk is None:
            return None, "player_market_not_in_books"
        fp_ = idx.find_player(sport, ldate, sel)
        if fp_[0] is None:
            return None, fp_[1]
        pl, eid = fp_[0]
        why = fp_[1]
        if pl is None:
            return None, why
        if mk == "player_anytime_td":
            q = quote_player(idx, eid, pl, mk, None, True, anytime=True)
        else:
            pt = _thr_point(thr_s)
            if pt is None: return None, "no_threshold"
            q = quote_player(idx, eid, pl, mk, pt, want_over=yes)
        if q is None: return None, "line_not_quoted"
        if mk == "player_anytime_td" and not yes:
            for k in ["p_mult", "p_pow", "p_book_median", "p_sharp_novig", "p_pinnacle_novig"]:
                q[k] = 1 - q[k] if np.isfinite(q[k]) else q[k]
            if np.isfinite(q.get("move_open_to_close", np.nan)): q["move_open_to_close"] = -q["move_open_to_close"]
        q["book_event"] = eid; q["book_entity"] = pl
        return q, "ok"
    # team markets
    code = selection_team_code(sel, teams, sport) if kind in ("spread", "moneyline") else None
    eid = None; why = ""
    if sport in PRO_TEAMS:
        a, b = split_teams(teams, sport)
        if a is None: return None, "team_codes_unparsed"
        eid = idx.find_event_by_team(sport, ldate, canon_team(PRO_TEAMS[sport][a]))
        if eid is None:
            eid = idx.find_event_by_team(sport, ldate, canon_team(PRO_TEAMS[sport][b]))
        if eid is None: return None, "no_book_event_on_date"
    elif sport not in ("NCAAB", "NCAAF"):
        return None, "sport_not_in_book_extract"
    else:
        codes = []
        if kind == "total" and teams:
            known = sorted(set(c for (sp_, c) in code_map if sp_ == sport), key=len, reverse=True)
            for c1 in known:
                if teams.startswith(c1) and teams[len(c1):] in known:
                    codes = [c1, teams[len(c1):]]; break
            if not codes:
                for c2 in known:
                    if teams.endswith(c2) and teams[:len(teams) - len(c2)] in known:
                        codes = [teams[:len(teams) - len(c2)], c2]; break
        if code and kind != "total": codes.append(code)
        # other code
        if code and teams and teams.startswith(code): codes.append(teams[len(code):])
        elif code and teams and teams.endswith(code): codes.append(teams[:len(teams) - len(code)])
        eid, why = college_event_lookup(idx, sport, ldate, code_map, codes if codes else [teams])
        if eid is None: return None, why
    home, away = idx.ev_teams[eid]
    if kind == "total":
        pt = _thr_point(sel) if (thr_s is None or (isinstance(thr_s, float) and np.isnan(thr_s))) else _thr_point(thr_s)
        # totals ticker: KXNBATOTAL-..-223 -> selection holds the number
        if pt is None:
            m = re.search(r"(\d+)", sel or "")
            pt = float(m.group(1)) - 0.5 if m else None
        if pt is None: return None, "no_threshold"
        q = quote_total(idx, eid, pt, want_over=yes)
        if q is None: return None, "line_not_quoted"
        q["book_event"] = eid; q["book_entity"] = "total"
        return q, "ok"
    # resolve selected team name
    if sport in PRO_TEAMS:
        nm = PRO_TEAMS[sport].get(code)
        team_c = canon_team(nm) if nm else None
    else:
        nm = code_map.get((sport, code))
        team_c = None
        if nm:
            nn = norm_team(nm).replace(" state", " st")
            for t in (home, away):
                tt = t.replace(" state", " st")
                if tt.startswith(nn + " ") or tt == nn or nn.startswith(tt):
                    team_c = t; break
    if team_c is None or team_c not in (home, away):
        return None, "selected_team_unresolved"
    opp_c = away if team_c == home else home
    if kind == "moneyline":
        if yes:
            q = quote_spread(idx, eid, team_c, -0.5)
        else:
            q = quote_spread(idx, eid, opp_c, -0.5)
        if q is None: return None, "moneyline_proxy_spread_-0.5_not_quoted"
        q["devig"] = q.get("devig", "") + "|ml_via_alt_spread_-0.5"
        q["book_event"] = eid; q["book_entity"] = team_c
        return q, "ok"
    if kind == "spread":
        m = re.search(r"(\d+)$", sel or "")
        n = float(thr_s) if thr_s is not None and str(thr_s).isdigit() else (float(m.group(1)) if m else None)
        if n is None: return None, "no_threshold"
        line = n - 0.5
        if yes:
            q = quote_spread(idx, eid, team_c, -line)
        else:
            q = quote_spread(idx, eid, opp_c, line)
        if q is None: return None, "line_not_quoted"
        q["book_event"] = eid; q["book_entity"] = team_c
        return q, "ok"
    return None, "unsupported_kind"

def attach_sharp(legs, idx, code_map, datecol="event_date"):
    rows = []
    cache = {}
    for r in legs.itertuples():
        key = (r.sport, getattr(r, datecol), r.series, r.teams, r.sel, r.thr_s, r.side, r.kind)
        if key not in cache:
            try:
                cache[key] = match_leg(idx, code_map, r.sport, getattr(r, datecol), r.series, r.teams, r.sel, r.thr_s, r.side, r.kind)
            except Exception as e:
                cache[key] = (None, "match_error:" + type(e).__name__)
        q, why = cache[key]
        d = {c: np.nan for c in SHARP_COLS}
        d["match_reason"] = why
        d["devig"] = None; d["snapshot_used"] = None
        if q is not None:
            for c in SHARP_COLS:
                d[c] = q.get(c, np.nan)
            d["devig"] = q.get("devig"); d["snapshot_used"] = q.get("snapshot_used")
        rows.append(d)
    add = pd.DataFrame(rows, index=legs.index)
    out = pd.concat([legs, add], axis=1)
    out["sharp_matched"] = out.p_sharp_novig.notna().astype(int)
    out["sharp_minus_kalshi"] = out.p_sharp_novig - out.ask
    out["kalshi_overprice_ratio"] = out.ask / out.p_sharp_novig
    return out

def coverage_table(legs, label):
    g = legs.groupby(["sport", "series"]).agg(legs=("ask", "size"), with_real_ask=("ask", lambda s: int(s.notna().sum())),
                                             matched=("sharp_matched", "sum"),
                                             matched_two_way=("devig", lambda s: int((s == "two_way").sum())))
    g = g.reset_index()
    g["match_rate"] = (g.matched / g.legs).round(4)
    reasons = legs[legs.sharp_matched == 0].groupby(["sport", "series"]).match_reason.agg(lambda s: s.value_counts().index[0])
    g = g.merge(reasons.rename("top_unmatched_reason").reset_index(), on=["sport", "series"], how="left")
    g["universe"] = label
    return g

# -----------------------------------------------------------------------------
def build_forward_legs(fwd, desc):
    """Map fs_parlay_forward_legs real Kalshi legs into the combo-leg schema where the Kalshi ticker is recoverable."""
    rows = []
    for r in fwd.itertuples():
        ent = str(r.entity) if isinstance(r.entity, str) else ""
        gid = str(r.gid)
        mt = None
        if re.match(r"^\d{2}[A-Z]{3}\d{2}", gid) and re.match(r"^[A-Z]+[A-Z]+\d+$", ent):
            mk = {("NBA", "points"): "KXNBAPTS", ("NBA", "rebounds"): "KXNBAREB", ("NBA", "assists"): "KXNBAAST", ("NBA", "threes"): "KXNBA3PT",
                  ("NHL", "points"): "KXNHLPTS", ("NHL", "goals"): "KXNHLGOAL", ("NHL", "assists"): "KXNHLAST"}.get((r.sport, r.market))
            if mk and pd.notna(r.line):
                mt = f"{mk}-{gid}-{ent}-{int(r.line)}"
        if mt is None:
            continue
        d, ev, teams, sel, thr = parse_ticker(mt)
        rows.append({"market_ticker": mt, "sport": r.sport, "side": r.side, "series": mt.split("-")[0], "event_date": d, "event": ev,
                     "teams": teams, "sel": sel, "thr_s": thr, "ask": float(r.ask), "hit": int(r.hit), "kind": "player",
                     "prot": 0, "src": "fs_forward"})
    return pd.DataFrame(rows)

LEG_FEATS = ["ask", "logit_ask", "sharp_matched", "p_sharp_fill", "p_mult_fill", "sharp_minus_kalshi_fill", "kalshi_overprice_ratio_fill",
             "book_dispersion_std_fill", "n_books_fill", "sharp_book_present_fill", "move_fill", "has_move", "two_way",
             "prot", "is_no", "line_fill", "fee", "ev_at_sharp"] + [f"sp_{s}" for s in CORE] + [f"kd_{k}" for k in ["player", "spread", "total", "moneyline", "team_total", "period"]]

def leg_features(df):
    X = pd.DataFrame(index=df.index)
    ask = df.ask.astype(float)
    X["ask"] = ask
    X["logit_ask"] = logit(ask)
    m = df.sharp_matched.astype(float)
    X["sharp_matched"] = m
    X["p_sharp_fill"] = df.p_sharp_novig.fillna(ask)
    X["p_mult_fill"] = df.p_mult.fillna(ask)
    X["sharp_minus_kalshi_fill"] = (df.p_sharp_novig - ask).fillna(0.0)
    X["kalshi_overprice_ratio_fill"] = (ask / df.p_sharp_novig).replace([np.inf, -np.inf], np.nan).fillna(1.0)
    X["book_dispersion_std_fill"] = df.book_dispersion_std.fillna(0.0)
    X["n_books_fill"] = df.n_books.fillna(0.0)
    X["sharp_book_present_fill"] = df.sharp_book_present.fillna(0.0)
    X["move_fill"] = df.move_open_to_close.fillna(0.0)
    X["has_move"] = df.move_open_to_close.notna().astype(float)
    X["two_way"] = (df.devig.astype(str) == "two_way").astype(float)
    X["prot"] = df.prot.astype(float)
    X["is_no"] = (df.side == "NO").astype(float)
    thr = pd.to_numeric(df.thr_s, errors="coerce")
    X["line_fill"] = thr.fillna(pd.to_numeric(df.sel.astype(str).str.extract(r"(\d+)$")[0], errors="coerce")).fillna(0.0)
    X["fee"] = fee_of(ask)
    X["ev_at_sharp"] = df.p_sharp_novig.fillna(ask) - ask - fee_of(ask)
    for s in CORE: X[f"sp_{s}"] = (df.sport == s).astype(float)
    for k in ["player", "spread", "total", "moneyline", "team_total", "period"]: X[f"kd_{k}"] = (df.kind == k).astype(float)
    X = X.replace([np.inf, -np.inf], np.nan).fillna(0.0).astype(np.float32)
    X.columns = sanitize(X.columns)
    return X

def train_xgb(X, y, offset, gpu, rounds=400, seed=0, depth=4):
    import xgboost as xgb
    d = xgb.DMatrix(X.values, label=y, base_margin=offset, feature_names=list(X.columns))
    params = {"objective": "binary:logistic", "max_depth": depth, "eta": 0.05, "subsample": 0.8, "colsample_bytree": 0.8,
              "min_child_weight": 5, "lambda": 2.0, "tree_method": "hist", "device": "cuda" if gpu else "cpu", "seed": seed,
              "verbosity": 0}
    return xgb.train(params, d, num_boost_round=rounds)

def pred_xgb(bst, X, offset):
    import xgboost as xgb
    d = xgb.DMatrix(X.values, base_margin=offset, feature_names=list(X.columns))
    return bst.predict(d)

def train_cat(X, y, offset, gpu, iters=500, seed=0):
    from catboost import CatBoostClassifier, Pool
    m = CatBoostClassifier(iterations=iters, depth=5, learning_rate=0.05, l2_leaf_reg=5.0, loss_function="Logloss",
                           task_type="GPU" if gpu else "CPU", devices="0", random_seed=seed, verbose=False, allow_writing_files=False)
    pool = Pool(X.values, label=np.asarray(y).astype(int), baseline=np.asarray(offset, float), feature_names=list(X.columns))
    m.fit(pool)
    return m

def pred_cat(m, X, offset):
    from catboost import Pool
    pool = Pool(X.values, baseline=np.asarray(offset, float), feature_names=list(X.columns))
    p = m.predict_proba(pool)
    assert p.ndim == 2 and p.shape[1] == 2, f"catboost proba shape {p.shape}"
    return p[:, 1]

class ResidNet:
    pass

def train_torch(X, y, offset, device, epochs=60, seed=0, hidden=48, wd=1e-3):
    import torch
    torch.manual_seed(seed)
    mu = X.values.mean(0); sd = X.values.std(0) + 1e-6
    Xt = torch.tensor((X.values - mu) / sd, dtype=torch.float32, device=device)
    yt = torch.tensor(np.asarray(y, float), dtype=torch.float32, device=device)
    ot = torch.tensor(np.asarray(offset, float), dtype=torch.float32, device=device)
    net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], hidden), torch.nn.ReLU(), torch.nn.Dropout(0.1),
                              torch.nn.Linear(hidden, hidden // 2), torch.nn.ReLU(), torch.nn.Linear(hidden // 2, 1)).to(device)
    torch.nn.init.zeros_(net[-1].weight); torch.nn.init.zeros_(net[-1].bias)
    opt = torch.optim.Adam(net.parameters(), lr=3e-3, weight_decay=wd)
    lossf = torch.nn.BCEWithLogitsLoss()
    net.train()
    for e in range(epochs):
        opt.zero_grad()
        z = ot + net(Xt).squeeze(-1)
        loss = lossf(z, yt)
        loss.backward(); opt.step()
    net.eval()
    return {"net": net, "mu": mu, "sd": sd}

def pred_torch(m, X, offset, device):
    import torch
    with torch.no_grad():
        Xt = torch.tensor((X.values - m["mu"]) / m["sd"], dtype=torch.float32, device=device)
        z = np.asarray(offset, float) + m["net"](Xt).squeeze(-1).cpu().numpy()
    return sigmoid(z)

def fit_offset_recal(y, offset):
    """walk-forward intercept-only recalibration of the market logit (baseline 'ask_recal')."""
    from scipy.optimize import minimize
    y = np.asarray(y, float); o = np.asarray(offset, float)
    def nll(a):
        p = clip(sigmoid(o + a[0]), 1e-6, 1 - 1e-6)
        return -np.sum(y * np.log(p) + (1 - y) * np.log(1 - p))
    r = minimize(nll, [0.0], method="Nelder-Mead")
    return float(r.x[0])

# ----------------------------------------------------------------------------- stage A
LEG_MODELS = ["ask", "ask_recal", "sharp_blend", "xgb_cuda", "cat_gpu", "torch_resid"]

def stage_a(legs, device, gpu, smoke, n_blocks):
    df = legs.sort_values(["event_date", "event"]).reset_index(drop=True)
    blocks = walk_forward_blocks(df.event_date.values, n_blocks, 0.35)
    oos = []
    folds = []
    rounds = 120 if smoke else 400
    iters = 150 if smoke else 600
    epochs = 20 if smoke else 80
    for fi, (d0, d1) in enumerate(blocks):
        tr = df[df.event_date < d0]
        te = df[(df.event_date >= d0) & (df.event_date <= d1)]
        # zero game overlap
        te = te[~te.event.isin(set(tr.event))]
        if len(tr) < 200 or len(te) < 20: continue
        assert not (set(tr.event) & set(te.event)), "game overlap"
        Xtr, Xte = leg_features(tr), leg_features(te)
        ytr = tr.hit.values.astype(float)
        otr, ote = logit(tr.ask.values), logit(te.ask.values)
        out = te.copy()
        out["fold"] = fi
        out["p_ask"] = te.ask.values
        a = fit_offset_recal(ytr, otr)
        out["p_ask_recal"] = sigmoid(ote + a)
        # sharp blend: logit(ask) + b*(logit(sharp)-logit(ask)) fitted on matched train rows
        mtr = tr.sharp_matched.values == 1
        b = 0.0
        if mtr.sum() >= 100:
            from scipy.optimize import minimize_scalar
            dd = logit(tr.p_sharp_novig.values[mtr]) - otr[mtr]
            yy = ytr[mtr]
            def nll(bb):
                p = clip(sigmoid(otr[mtr] + bb * dd), 1e-6, 1 - 1e-6)
                return -np.sum(yy * np.log(p) + (1 - yy) * np.log(1 - p))
            b = float(minimize_scalar(nll, bounds=(-1.0, 2.0), method="bounded").x)
        dte = np.where(te.sharp_matched.values == 1, logit(te.p_sharp_novig.fillna(te.ask).values) - ote, 0.0)
        out["p_sharp_blend"] = sigmoid(ote + a + b * dte)
        bx = train_xgb(Xtr, ytr, otr, gpu, rounds=rounds)
        out["p_xgb_cuda"] = pred_xgb(bx, Xte, ote)
        bc = train_cat(Xtr, ytr, otr, gpu, iters=iters)
        out["p_cat_gpu"] = pred_cat(bc, Xte, ote)
        bt = train_torch(Xtr, ytr, otr, device, epochs=epochs)
        out["p_torch_resid"] = pred_torch(bt, Xte, ote, device)
        oos.append(out)
        folds.append({"fold": fi, "train_legs": int(len(tr)), "test_legs": int(len(te)), "test_start": str(d0.date()),
                      "test_end": str(d1.date()), "train_matched": int(tr.sharp_matched.sum()), "test_matched": int(te.sharp_matched.sum()),
                      "recal_intercept": a, "sharp_blend_weight": b})
        log(f"stageA fold {fi}: train {len(tr)} test {len(te)} {d0.date()}..{d1.date()} matched_test {int(te.sharp_matched.sum())}")
    oos = pd.concat(oos, ignore_index=True) if oos else pd.DataFrame()
    # final models on all data (for stage C construction scoring of pool legs: use OOS preds where available)
    return oos, folds

def score_slice(d, label):
    res = {"slice": label, "n": int(len(d))}
    if not len(d):
        return res
    y = d.hit.values
    res.update({"hit_rate": float(y.mean()), "mean_ask": float(d.ask.mean()), "bust_rate": float(1 - y.mean()),
                "n_dates": int(d.event_date.nunique()), "n_games": int(d.event.nunique())})
    for m in LEG_MODELS:
        c = f"p_{m}"
        if c in d:
            res[f"brier_{m}"] = brier(y, d[c])
            res[f"logloss_{m}"] = logloss(y, d[c])
    if d.sharp_matched.sum() > 0:
        mm = d[d.sharp_matched == 1]
        res["matched_n"] = int(len(mm))
        res["matched_mean_p_sharp"] = float(mm.p_sharp_novig.mean())
        res["matched_mean_ask"] = float(mm.ask.mean())
        res["matched_hit_rate"] = float(mm.hit.mean())
        res["matched_brier_sharp_novig"] = brier(mm.hit, mm.p_sharp_novig)
        res["matched_brier_ask"] = brier(mm.hit, mm.ask)
        res["matched_logloss_sharp_novig"] = logloss(mm.hit, mm.p_sharp_novig)
        res["matched_logloss_ask"] = logloss(mm.hit, mm.ask)
    # realized EV after fee at ask (buy leg at ask)
    res["realized_ev_after_fee_all"] = float((d.hit - d.ask - fee_of(d.ask)).mean())
    return res

def stage_a_eval(oos, fwd_start):
    res = []
    if not len(oos): return res
    main = oos[oos.sport != "NCAAB"]
    res.append(score_slice(main, "main_ex_ncaab_all_oos"))
    res.append(score_slice(main[main.sharp_matched == 1], "main_ex_ncaab_sharp_matched"))
    res.append(score_slice(main[main.sharp_matched == 0], "main_ex_ncaab_unmatched"))
    hp = main[(main.ask >= 0.80) & (main.ask <= 0.95)]
    res.append(score_slice(hp, "main_high_prob_80_95"))
    res.append(score_slice(hp[hp.prot == 1], "main_protected_series_80_95"))
    res.append(score_slice(hp[hp.sharp_matched == 1], "main_high_prob_80_95_sharp_matched"))
    res.append(score_slice(main[main.event_date >= fwd_start], "main_forward"))
    res.append(score_slice(oos[oos.sport == "NCAAB"], "ncaab_shadow_only"))
    return res

def bust_filter_tests(oos, fwd_start):
    """Simple sharp-discrepancy filters on high-prob legs: remove legs where sharp says Kalshi is overpriced."""
    out = []
    main = oos[(oos.sport != "NCAAB") & (oos.ask >= 0.80) & (oos.ask <= 0.95)]
    for prot_only in [False, True]:
        base = main[main.prot == 1] if prot_only else main
        for thr in [-0.04, -0.02, 0.0, 0.02]:
            keep = base[(base.sharp_matched == 0) | (base.sharp_minus_kalshi >= thr)]
            veto = base[(base.sharp_matched == 1) & (base.sharp_minus_kalshi < thr)]
            row = {"protected_only": prot_only, "keep_if_sharp_minus_kalshi_ge": thr, "n_base": int(len(base)),
                   "base_hit": float(base.hit.mean()) if len(base) else None, "base_mean_ask": float(base.ask.mean()) if len(base) else None,
                   "n_kept": int(len(keep)), "kept_hit": float(keep.hit.mean()) if len(keep) else None,
                   "n_vetoed": int(len(veto)), "vetoed_hit": float(veto.hit.mean()) if len(veto) else None,
                   "vetoed_mean_ask": float(veto.ask.mean()) if len(veto) else None,
                   "kept_ev_after_fee": float((keep.hit - keep.ask - fee_of(keep.ask)).mean()) if len(keep) else None,
                   "base_ev_after_fee": float((base.hit - base.ask - fee_of(base.ask)).mean()) if len(base) else None}
            fw = keep[keep.event_date >= fwd_start]
            row["forward_kept_n"] = int(len(fw))
            row["forward_kept_ev_after_fee"] = float((fw.hit - fw.ask - fee_of(fw.ask)).mean()) if len(fw) else None
            out.append(row)
    # model-based veto: remove worst 10%/20% by predicted bust (1 - p_model)
    for m in ["xgb_cuda", "cat_gpu", "torch_resid"]:
        c = f"p_{m}"
        if c not in main: continue
        for frac in [0.10, 0.20]:
            if not len(main): continue
            cut = main[c].quantile(frac)
            keep = main[main[c] > cut]
            out.append({"model_veto": m, "veto_bottom_frac": frac, "n_base": int(len(main)), "base_hit": float(main.hit.mean()),
                        "n_kept": int(len(keep)), "kept_hit": float(keep.hit.mean()) if len(keep) else None,
                        "kept_ev_after_fee": float((keep.hit - keep.ask - fee_of(keep.ask)).mean()) if len(keep) else None,
                        "base_ev_after_fee": float((main.hit - main.ask - fee_of(main.ask)).mean())})
    return out

def positive_ev_selection(oos, fwd_start):
    out = []
    main = oos[oos.sport != "NCAAB"]
    sels = {
        "all_legs": main,
        "sharp_edge_gt_0": main[(main.sharp_matched == 1) & (main.sharp_minus_kalshi - fee_of(main.ask) > 0)],
        "sharp_edge_gt_0.02": main[(main.sharp_matched == 1) & (main.sharp_minus_kalshi - fee_of(main.ask) > 0.02)],
        "sharp_edge_lt_-0.02": main[(main.sharp_matched == 1) & (main.sharp_minus_kalshi < -0.02)],
    }
    for m in ["xgb_cuda", "cat_gpu", "torch_resid", "sharp_blend"]:
        c = f"p_{m}"
        if c in main:
            sels[f"{m}_ev_gt_0"] = main[main[c] - main.ask - fee_of(main.ask) > 0]
            sels[f"{m}_ev_gt_0.02"] = main[main[c] - main.ask - fee_of(main.ask) > 0.02]
    for k, d in sels.items():
        if not len(d):
            out.append({"selection": k, "n": 0}); continue
        ev = d.hit - d.ask - fee_of(d.ask)
        t, p = min_cluster_t(ev.values, d.event.values, d.event_date.astype(str).values)
        fw = d[d.event_date >= fwd_start]
        evf = fw.hit - fw.ask - fee_of(fw.ask)
        tf, pf = min_cluster_t(evf.values, fw.event.values, fw.event_date.astype(str).values) if len(fw) else (None, None)
        out.append({"selection": k, "n": int(len(d)), "hit": float(d.hit.mean()), "mean_ask": float(d.ask.mean()),
                    "realized_ev_after_fee": float(ev.mean()), "clustered_t": t, "p_one": p,
                    "forward_n": int(len(fw)), "forward_ev_after_fee": float(evf.mean()) if len(fw) else None, "forward_clustered_t": tf})
    return out

# ----------------------------------------------------------------------------- tickets
def build_tickets(tk, lg):
    lg = lg[lg.outcome.isin(["hit", "miss"])].copy()
    lg["hit"] = (lg.outcome == "hit").astype(int)
    g = lg.groupby("ticker")
    agg = pd.DataFrame({
        "n_legs": g.size(), "n_hit": g.hit.sum(), "ask_cov": g.ask.apply(lambda s: float(s.notna().mean())),
        "slate_date": g.event_date.min(), "last_date": g.event_date.max(),
    })
    agg["all_hit"] = (agg.n_hit == agg.n_legs).astype(int)
    u = agg[(agg.ask_cov == 1.0) & (agg.n_legs >= 2)].copy()
    legs_u = lg[lg.ticker.isin(u.index)].copy()
    return agg, u, legs_u

def sharp_leg_prob(legs, leg_oos):
    """Attach OOS leg model probability (fallback ask) and sharp-adjusted probability to ticket legs."""
    legs = legs.copy()
    if len(leg_oos):
        key = leg_oos.drop_duplicates(["market_ticker", "side"]).set_index(["market_ticker", "side"])
        for c in ["p_xgb_cuda", "p_cat_gpu", "p_torch_resid", "p_sharp_blend"]:
            if c in key:
                mp = key[c]
                legs[c] = [mp.get((a, b), np.nan) for a, b in zip(legs.market_ticker, legs.side)]
    for c in ["p_xgb_cuda", "p_cat_gpu", "p_torch_resid", "p_sharp_blend"]:
        if c not in legs: legs[c] = np.nan
        legs[c] = legs[c].fillna(legs.ask)
    legs["p_sharp_adj"] = np.where(legs.sharp_matched == 1, 0.5 * legs.p_sharp_novig.fillna(legs.ask) + 0.5 * legs.ask, legs.ask)
    legs["p_leg_model"] = legs[["p_xgb_cuda", "p_cat_gpu", "p_torch_resid"]].mean(axis=1)
    return legs

def ticket_features(legs_u):
    rows = []
    for t, g in legs_u.groupby("ticker"):
        n = len(g)
        asks = g.ask.values.astype(float)
        gc = g.event.value_counts()
        team_pairs = 0
        gg = g[g.kind == "player"]
        if len(gg):
            tc = gg.assign(_tc=gg.sel.astype(str).str.extract(r"^([A-Z]+)")[0].values).groupby(["event", "_tc"]).size()
            team_pairs = float((tc * (tc - 1) / 2).sum())
        sg_pairs = float((gc * (gc - 1) / 2).sum())
        tot_pairs = max(1.0, n * (n - 1) / 2)
        sports = g.sport.value_counts(normalize=True)
        smk = g.sharp_minus_kalshi
        bust = 1 - g.p_leg_model.values
        rows.append({
            "ticker": t, "n_legs": n, "log_n": math.log(n),
            "log_prod_ask": float(np.log(clip(asks, 1e-3, 1)).sum()),
            "log_prod_cal": float(np.log(clip(g.cal_any.fillna(g.ask).values, 1e-3, 1)).sum()),
            "log_prod_sharp_adj": float(np.log(clip(g.p_sharp_adj.values, 1e-3, 1)).sum()),
            "log_prod_leg_model": float(np.log(clip(g.p_leg_model.values, 1e-3, 1)).sum()),
            "mean_ask": float(asks.mean()), "min_ask": float(asks.min()),
            "share_sharp_matched": float(g.sharp_matched.mean()),
            "sharp_disc_mean": float(smk.mean()) if smk.notna().any() else 0.0,
            "sharp_disc_min": float(smk.min()) if smk.notna().any() else 0.0,
            "sharp_disc_max": float(smk.max()) if smk.notna().any() else 0.0,
            "n_sharp_overpriced": int((smk < -0.02).sum()),
            "disp_mean": float(g.book_dispersion_std.mean()) if g.book_dispersion_std.notna().any() else 0.0,
            "worst_leg_bust_risk": float(np.max(bust)), "mean_leg_bust_risk": float(np.mean(bust)),
            "same_game_pair_share": sg_pairs / tot_pairs, "same_team_prop_pair_share": team_pairs / tot_pairs,
            "max_legs_game": int(gc.max()), "n_games": int(g.event.nunique()), "n_sports": int(g.sport.nunique()),
            "sport_entropy": float(-(sports * np.log(sports)).sum()),
            "share_prot": float(g.prot.mean()), "share_no": float((g.side == "NO").mean()),
            "share_ncaab": float((g.sport == "NCAAB").mean()),
            **{f"share_{s}": float((g.sport == s).mean()) for s in CORE},
        })
    F = pd.DataFrame(rows).set_index("ticker")
    F.columns = sanitize(F.columns)
    return F

def stage_b(u, F, device, gpu, smoke, n_blocks):
    df = u.join(F.drop(columns=[c for c in F.columns if c in u.columns]), how="inner").sort_values(["slate_date"]).reset_index()
    blocks = walk_forward_blocks(df.slate_date.values, n_blocks, 0.35)
    feats = [c for c in F.columns if c not in ("log_prod_ask",)]
    outs = []
    folds = []
    for fi, (d0, d1) in enumerate(blocks):
        # purge: training tickets must have their LAST leg date before test block start
        tr = df[df.last_date < d0]
        te = df[(df.slate_date >= d0) & (df.slate_date <= d1)]
        if len(tr) < 30 or len(te) < 5: continue
        Xtr = tr[feats].astype(np.float32).fillna(0.0); Xte = te[feats].astype(np.float32).fillna(0.0)
        ytr = tr.all_hit.values.astype(float)
        otr = tr.log_prod_ask.values; ote = te.log_prod_ask.values
        out = te[["ticker", "slate_date", "last_date", "n_legs", "all_hit", "share_ncaab", "log_prod_ask", "log_prod_cal",
                  "log_prod_sharp_adj", "log_prod_leg_model", "share_sharp_matched"]].copy()
        out["fold"] = fi
        out["p_prod_ask"] = np.exp(out.log_prod_ask)
        out["p_prod_cal"] = np.exp(out.log_prod_cal)
        out["p_prod_sharp_adj"] = np.exp(out.log_prod_sharp_adj)
        out["p_prod_leg_model"] = np.exp(out.log_prod_leg_model)
        bx = train_xgb(Xtr, ytr, otr, gpu, rounds=80 if smoke else 200, depth=3)
        out["p_xgb_joint"] = pred_xgb(bx, Xte, ote)
        bc = train_cat(Xtr, ytr, otr, gpu, iters=100 if smoke else 400)
        out["p_cat_joint"] = pred_cat(bc, Xte, ote)
        bt = train_torch(Xtr, ytr, otr, device, epochs=100 if smoke else 400, hidden=24, wd=3e-2)
        out["p_torch_joint"] = pred_torch(bt, Xte, ote, device)
        outs.append(out)
        folds.append({"fold": fi, "train_tickets": int(len(tr)), "test_tickets": int(len(te)), "test_start": str(d0.date()),
                      "test_end": str(d1.date()), "test_wins": int(te.all_hit.sum())})
        log(f"stageB fold {fi}: train {len(tr)} test {len(te)} {d0.date()}..{d1.date()}")
    J = pd.concat(outs, ignore_index=True) if outs else pd.DataFrame()
    return J, folds, feats

JOINT_MODELS = ["prod_ask", "prod_cal", "prod_sharp_adj", "prod_leg_model", "xgb_joint", "cat_joint", "torch_joint"]

def joint_scores(J, fwd_start):
    res = []
    if not len(J): return res
    for label, d in [("wf_oos_all", J), ("wf_oos_ex_ncaab", J[J.share_ncaab == 0]), ("forward", J[J.slate_date >= fwd_start]),
                     ("ncaab_shadow_only", J[J.share_ncaab > 0]), ("sharp_covered_tickets", J[J.share_sharp_matched > 0])]:
        row = {"slice": label, "tickets": int(len(d)), "wins": int(d.all_hit.sum()) if len(d) else 0}
        if len(d):
            row["realized_all_hit"] = float(d.all_hit.mean())
            for m in JOINT_MODELS:
                row[f"mean_{m}"] = float(d[f"p_{m}"].mean())
                row[f"brier_{m}"] = brier(d.all_hit, d[f"p_{m}"])
                row[f"logloss_{m}"] = logloss(d.all_hit, d[f"p_{m}"])
        res.append(row)
    return res

# ----------------------------------------------------------------------------- stage C
def build_pool(lg, fwd_legs, leg_oos):
    a = lg[lg.outcome.isin(["hit", "miss"]) & lg.ask.notna()].copy()
    a["hit"] = (a.outcome == "hit").astype(int)
    a["src"] = "combo"
    cols = ["market_ticker", "sport", "side", "series", "event_date", "event", "teams", "sel", "thr_s", "ask", "hit", "kind", "prot", "src"]
    pool = a[cols]
    if len(fwd_legs):
        pool = pd.concat([pool, fwd_legs[cols]], ignore_index=True)
    pool = pool[(pool.ask > 0.01) & (pool.ask < 0.995)]
    pool = pool.sort_values("src").drop_duplicates(["market_ticker", "side"], keep="first").reset_index(drop=True)
    # sharp features from combo legs (already matched) or compute later: merge by market+side
    sh = lg.drop_duplicates(["market_ticker", "side"])[["market_ticker", "side"] + SHARP_COLS + ["sharp_matched", "devig", "sharp_minus_kalshi"]]
    pool = pool.merge(sh, on=["market_ticker", "side"], how="left")
    return pool

def attach_pool_sharp_and_model(pool, idx, code_map, leg_oos):
    need = pool.sharp_matched.isna()
    if need.any():
        sub = attach_sharp(pool[need].drop(columns=SHARP_COLS + ["sharp_matched", "devig", "sharp_minus_kalshi"]), idx, code_map)
        for c in SHARP_COLS + ["sharp_matched", "devig", "sharp_minus_kalshi"]:
            pool.loc[need, c] = sub[c].values
    pool["sharp_matched"] = pool.sharp_matched.fillna(0).astype(int)
    if len(leg_oos):
        key = leg_oos.drop_duplicates(["market_ticker", "side"]).set_index(["market_ticker", "side"])
        pm = key[["p_xgb_cuda", "p_cat_gpu", "p_torch_resid"]].mean(axis=1)
        pool["p_leg_model"] = [pm.get((a, b), np.nan) for a, b in zip(pool.market_ticker, pool.side)]
        pool["model_oos"] = pool.p_leg_model.notna().astype(int)
    else:
        pool["p_leg_model"] = np.nan; pool["model_oos"] = 0
    pool["p_leg_model"] = pool.p_leg_model.fillna(pool.ask)
    pool["p_sharp_adj"] = np.where(pool.sharp_matched == 1, 0.5 * pool.p_sharp_novig.fillna(pool.ask) + 0.5 * pool.ask, pool.ask)
    return pool

def make_rules(smoke):
    rules = []
    legs_opts = [2, 3, 4, 6] if smoke else [2, 3, 4, 5, 6, 8, 10, 12]
    maxg = [1, 2] if smoke else [1, 2, 3]
    sports = ["ex_ncaab", "NBA", "NHL"] if smoke else ["ex_ncaab", "NBA", "NHL", "NFL", "with_ncaab"]
    filters = ["none", "sharp_edge_ge_0", "sharp_veto_overpriced", "model_veto_bust", "sharp_or_model_veto", "high_prob_only",
               "protected_only", "protected_sharp_veto"]
    if smoke: filters = ["none", "sharp_veto_overpriced", "model_veto_bust"]
    for n in legs_opts:
        for mg in maxg:
            for sp in sports:
                for fl in filters:
                    rules.append({"n_legs": n, "max_legs_game": mg, "sport_filter": sp, "leg_filter": fl})
    return rules

def filter_pool(pool, rule, bust_cut):
    d = pool
    sp = rule["sport_filter"]
    if sp == "ex_ncaab": d = d[d.sport != "NCAAB"]
    elif sp == "with_ncaab": pass
    else: d = d[d.sport == sp]
    fl = rule["leg_filter"]
    if fl == "sharp_edge_ge_0":
        d = d[(d.sharp_matched == 1) & (d.sharp_minus_kalshi - fee_of(d.ask) >= 0)]
    elif fl in ("sharp_veto_overpriced", "protected_sharp_veto"):
        d = d[~((d.sharp_matched == 1) & (d.sharp_minus_kalshi < -0.02))]
    if fl in ("model_veto_bust", "sharp_or_model_veto"):
        d = d[d.p_leg_model >= bust_cut]
    if fl == "sharp_or_model_veto":
        d = d[~((d.sharp_matched == 1) & (d.sharp_minus_kalshi < -0.02))]
    if fl == "high_prob_only":
        d = d[d.ask >= 0.80]
    if fl in ("protected_only", "protected_sharp_veto"):
        d = d[(d.prot == 1) | (d.ask >= 0.85)]
    return d

def construct_for_rule(pool, rule, rng, per_slate):
    n = rule["n_legs"]; mg = rule["max_legs_game"]
    tickets = []
    for dt, g in pool.groupby("event_date"):
        if len(g) < n: continue
        idx = g.index.values
        ev = g.event.values
        tries = 0
        made = 0
        seen = set()
        while made < per_slate and tries < per_slate * 30:
            tries += 1
            pick = rng.choice(idx, size=min(len(idx), n * 3), replace=False)
            chosen = []
            cnt = {}
            for i in pick:
                e = ev[np.where(idx == i)[0][0]]
                if cnt.get(e, 0) >= mg: continue
                chosen.append(i); cnt[e] = cnt.get(e, 0) + 1
                if len(chosen) == n: break
            if len(chosen) < n: continue
            key = tuple(sorted(chosen))
            if key in seen: continue
            seen.add(key); made += 1
            tickets.append((dt, chosen))
    return tickets

def mc_independent(P, trials, device, seed):
    """P: (T, L) leg probs padded with 1. returns hit prob per ticket."""
    import torch
    g = torch.Generator(device=device); g.manual_seed(seed)
    Pt = torch.tensor(P, dtype=torch.float32, device=device)
    T, L = Pt.shape
    hits = torch.zeros(T, device=device)
    done = 0
    chunk = max(1, min(trials, int(2e7 // max(1, T * L))))
    while done < trials:
        c = min(chunk, trials - done)
        u = torch.rand((c, T, L), generator=g, device=device)
        ok = (u < Pt.unsqueeze(0)).all(dim=2)
        hits += ok.sum(dim=0).float()
        done += c
    return (hits / trials).cpu().numpy()

def stage_c(pool, device, smoke, target, fwd_start, seed=7):
    rng = np.random.default_rng(seed)
    rules = make_rules(smoke)
    per_slate = 3 if smoke else 12
    all_t = []
    for ri, rule in enumerate(rules):
        # bust cut computed per rule from pool distribution (pre-outcome? uses model preds only)
        bust_cut = float(pool.p_leg_model.quantile(0.15))
        d = filter_pool(pool, rule, bust_cut)
        tks = construct_for_rule(d, rule, rng, per_slate)
        for dt, chosen in tks:
            all_t.append((ri, dt, chosen))
    if not all_t:
        return pd.DataFrame(), [], 0, rules
    Lmax = max(r["n_legs"] for r in rules)
    T = len(all_t)
    P_model = np.ones((T, Lmax)); P_ask = np.ones((T, Lmax)); P_sharp = np.ones((T, Lmax))
    recs = []
    for i, (ri, dt, chosen) in enumerate(all_t):
        g = pool.loc[chosen]
        L = len(chosen)
        P_model[i, :L] = g.p_leg_model.values
        P_ask[i, :L] = g.ask.values
        P_sharp[i, :L] = g.p_sharp_adj.values
        price = float(np.prod(g.ask.values))
        fee = float(fee_of(price))
        cost = price + fee
        win = int(g.hit.min() == 1)
        recs.append({"rule": ri, **rules[ri], "slate_date": dt, "n": L, "price": price, "fee": fee, "cost": cost,
                     "net_multiple": 1.0 / cost, "win": win, "pnl": (1.0 / cost - 1.0) if win else -1.0,
                     "prod_ask": price, "has_ncaab": int((g.sport == "NCAAB").any()),
                     "share_sharp_matched": float(g.sharp_matched.mean()), "n_games": int(g.event.nunique()),
                     "real_asks": int(g.ask.notna().all())})
    R = pd.DataFrame(recs)
    per_ticket = max(1, int(math.ceil(target / (3.0 * T))))
    if smoke: per_ticket = min(per_ticket, 200)
    R["mc_p_model"] = mc_independent(P_model, per_ticket, device, seed)
    R["mc_p_ask"] = mc_independent(P_ask, per_ticket, device, seed + 1)
    R["mc_p_sharp"] = mc_independent(P_sharp, per_ticket, device, seed + 2)
    trials = 3 * per_ticket * T
    R["mc_trials_per_ticket_per_model"] = per_ticket
    log(f"stageC constructed tickets {T} rules {len(rules)} mc trials {trials}")
    return R, rules, trials, rules

def evaluate_rules(R, rules, fwd_start):
    cands = []
    if not len(R): return cands, 0
    groups = R.groupby("rule")
    n_tests = len(groups)
    for ri, g in groups:
        rule = rules[ri]
        wf = g[g.slate_date < fwd_start]
        fw = g[g.slate_date >= fwd_start]
        t_wf, p_wf = min_cluster_t(wf.pnl.values, wf.slate_date.astype(str).values, wf.n_games.values) if len(wf) else (None, None)
        t_fw, p_fw = min_cluster_t(fw.pnl.values, fw.slate_date.astype(str).values, fw.n_games.values) if len(fw) else (None, None)
        c = {"rule": ri, **rule, "n_tickets": int(len(g)), "wins": int(g.win.sum()), "losses": int((1 - g.win).sum()),
             "realized_hit": float(g.win.mean()), "mean_prod_ask": float(g.prod_ask.mean()),
             "mean_mc_p_model": float(g.mc_p_model.mean()), "mean_mc_p_ask": float(g.mc_p_ask.mean()), "mean_mc_p_sharp": float(g.mc_p_sharp.mean()),
             "roi_after_fee": float(g.pnl.mean()), "wf_n": int(len(wf)), "wf_roi": float(wf.pnl.mean()) if len(wf) else None,
             "wf_clustered_t": t_wf, "wf_p_one": p_wf,
             "forward_n": int(len(fw)), "forward_wins": int(fw.win.sum()), "forward_losses": int((1 - fw.win).sum()),
             "forward_roi": float(fw.pnl.mean()) if len(fw) else None, "forward_clustered_t": t_fw, "forward_p_one": p_fw,
             "has_ncaab": bool(g.has_ncaab.any()), "real_asks_only": bool(g.real_asks.all()),
             "share_sharp_matched": float(g.share_sharp_matched.mean())}
        cands.append(c)
    praw = np.array([c["forward_p_one"] if c["forward_p_one"] is not None else np.nan for c in cands])
    q = bh_qvalues(praw)
    for c, qq in zip(cands, q):
        pb = c["forward_p_one"]
        c["bonferroni_p"] = min(1.0, pb * n_tests) if pb is not None else None
        c["bh_q"] = float(qq) if np.isfinite(qq) else None
        fails = []
        if c["forward_n"] < GATE["forward_n_min"]: fails.append("forward_n<50")
        if c["forward_wins"] < GATE["forward_wins_min"]: fails.append("forward_wins<3")
        if c["forward_losses"] < GATE["forward_losses_min"]: fails.append("forward_losses<3")
        if c["wf_clustered_t"] is None or c["wf_clustered_t"] < GATE["wf_clustered_t_min"]: fails.append("wf_clustered_t<2")
        if c["forward_clustered_t"] is None or c["forward_clustered_t"] < GATE["forward_clustered_t_min"]: fails.append("forward_clustered_t<3")
        if c["bonferroni_p"] is None or c["bonferroni_p"] >= 0.05: fails.append("bonferroni")
        if c["bh_q"] is None or c["bh_q"] >= 0.05: fails.append("bh_q")
        if c["forward_roi"] is None or c["forward_roi"] <= 0: fails.append("forward_ev<=0")
        if not c["real_asks_only"]: fails.append("non_real_asks")
        if c["has_ncaab"] or c["sport_filter"] == "with_ncaab": fails.append("ncaab")
        c["gate_failures"] = fails
        if not fails: c["status"] = "PROMOTE"
        elif c["forward_roi"] is not None and c["forward_roi"] > 0 and c["roi_after_fee"] > 0 and "ncaab" not in fails: c["status"] = "SHADOW"
        else: c["status"] = "REJECT"
    return cands, n_tests

# ----------------------------------------------------------------------------- bonus audit
def nhl_breakout_audit(dd):
    fp = os.path.join(dd, "fs_nhl_dataset.parquet")
    res = {"file": "fs_nhl_dataset.parquet", "segment": "nhl_player_breakout (Batch 03: src == 'fs_nhl_dataset')"}
    if not os.path.exists(fp):
        res["status"] = "missing"
        return res
    import pyarrow.parquet as pq
    names = pq.ParquetFile(fp).schema.names
    res["columns_price_like"] = [c for c in names if any(k in c.lower() for k in ["ask", "price", "odds", "kalshi", "bid"])]
    h = pd.read_parquet(fp, columns=[c for c in ["date", "n_prior", "y_points", "y_sog", "toi_prior", "point_rate60_prior", "sog_rate60_prior"] if c in names])
    h["date"] = pd.to_datetime(h.date, errors="coerce")
    n0 = len(h)
    h = h[h.date < CUTOFF]
    _audit("fs_nhl_dataset", h, "date", n0)
    h = h[h.n_prior.fillna(0) >= 5]
    from scipy.stats import poisson
    toi = pd.to_numeric(h.toi_prior, errors="coerce").fillna(0).values / 60.0
    rows = []
    for mk, yc, thr, rc in [("nhl_points_2plus", "y_points", 2, "point_rate60_prior"), ("nhl_sog_4plus", "y_sog", 4, "sog_rate60_prior")]:
        lam = pd.to_numeric(h[rc], errors="coerce").fillna(0).values * toi
        p = 1 - poisson.cdf(thr - 1, lam)
        y = (pd.to_numeric(h[yc], errors="coerce") >= thr).astype(float).values
        rows.append({"market": mk, "n": int(len(h)), "poisson_prior_mean": float(np.mean(p)), "hit_rate": float(np.nanmean(y))})
    res["rows"] = rows
    res["has_market_price_column"] = len(res["columns_price_like"]) > 0
    res["conclusion"] = ("SYNTHETIC/DERIVED: fs_nhl_dataset has no ask/price/odds column. Batch 03 built nhl_player_breakout rows with "
                         "price_source='nhl_dataset_baserate' and set the baseline 'ask' to a prior-only Poisson right-tail probability "
                         "(rate per 60 x prior TOI). These are NOT real tradable Kalshi (or sportsbook) asks; any ROI computed on them is not realizable.")
    return res

# ----------------------------------------------------------------------------- reporting
def fmt(x, nd=4):
    if x is None: return "-"
    try:
        if not np.isfinite(x): return "-"
    except Exception:
        return str(x)
    return f"{x:.{nd}f}"

def write_md(rep, path):
    L = []
    L.append(f"# Batch 09 ({rep['version']}): Sharp Sportsbook vs Kalshi Price Discrepancy, Vig-Free Consensus & Joint Parlay Edge")
    L.append("")
    L.append(f"Generated {rep['generated']} PT. Script SHA-256 `{rep['script_sha256']}`. Research/paper only. Smoke={rep['args']['smoke']}.")
    L.append(f"Runtime {rep['runtime_sec']} s. GPU: {rep['env'].get('gpu_name')} device={rep['env'].get('device_used')}.")
    L.append("")
    L.append("## Holdout audit (all inputs < 2026-12-27)")
    L.append("")
    L.append("| input | rows before | rows after | min date | max date |")
    L.append("|---|---|---|---|---|")
    for k, v in rep["holdout"]["audit"].items():
        L.append(f"| {k} | {v['rows_before_filter']} | {v['rows_after_filter']} | {v['min_date']} | {v['max_date']} |")
    L.append("")
    L.append("## Stage 0: sharp-book match coverage by sport x market")
    L.append("")
    L.append(rep["stage0"]["books_note"])
    L.append("")
    L.append("| universe | sport | series | legs | real ask | matched | two-way devig | match rate | top unmatched reason |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for r in rep["stage0"]["coverage"]:
        L.append(f"| {r['universe']} | {r['sport']} | {r['series']} | {r['legs']} | {r['with_real_ask']} | {r['matched']} | {r['matched_two_way']} | {fmt(r['match_rate'])} | {r.get('top_unmatched_reason') or '-'} |")
    L.append("")
    L.append("Match reasons overall: " + json.dumps(rep["stage0"]["match_reasons"], default=_jd))
    L.append("")
    L.append("Devig methods among matched: " + json.dumps(rep["stage0"]["devig_methods"], default=_jd))
    L.append("")
    L.append("## Stage A: single-leg models (walk-forward OOS)")
    L.append("")
    L.append("Folds: " + json.dumps(rep["stageA"]["folds"], default=_jd))
    L.append("")
    L.append("| slice | n | hit | mean ask | " + " | ".join(f"Brier {m}" for m in LEG_MODELS) + " | EV after fee |")
    L.append("|" + "---|" * (5 + len(LEG_MODELS)))
    for r in rep["stageA"]["slices"]:
        L.append(f"| {r['slice']} | {r['n']} | {fmt(r.get('hit_rate'))} | {fmt(r.get('mean_ask'))} | " + " | ".join(fmt(r.get(f'brier_{m}'), 5) for m in LEG_MODELS) + f" | {fmt(r.get('realized_ev_after_fee_all'))} |")
    L.append("")
    L.append("Matched-only sharp vs ask:")
    L.append("")
    for r in rep["stageA"]["slices"]:
        if r.get("matched_n"):
            L.append(f"- {r['slice']}: matched n={r['matched_n']}, mean p_sharp={fmt(r['matched_mean_p_sharp'])}, mean ask={fmt(r['matched_mean_ask'])}, hit={fmt(r['matched_hit_rate'])}, Brier sharp={fmt(r['matched_brier_sharp_novig'],5)} vs ask={fmt(r['matched_brier_ask'],5)}, logloss sharp={fmt(r['matched_logloss_sharp_novig'],5)} vs ask={fmt(r['matched_logloss_ask'],5)}")
    L.append("")
    L.append("### High-probability bust filters")
    L.append("")
    for r in rep["stageA"]["bust_filters"]:
        L.append("- " + json.dumps(r, default=_jd))
    L.append("")
    L.append("### Positive-EV leg selection (realized, after Kalshi fee)")
    L.append("")
    L.append("| selection | n | hit | mean ask | EV after fee | clustered t | fwd n | fwd EV | fwd t |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for r in rep["stageA"]["positive_ev"]:
        L.append(f"| {r['selection']} | {r['n']} | {fmt(r.get('hit'))} | {fmt(r.get('mean_ask'))} | {fmt(r.get('realized_ev_after_fee'))} | {fmt(r.get('clustered_t'),2)} | {r.get('forward_n','-')} | {fmt(r.get('forward_ev_after_fee'))} | {fmt(r.get('forward_clustered_t'),2)} |")
    L.append("")
    L.append("## Stage B: ticket joint hit probability")
    L.append("")
    L.append("Folds: " + json.dumps(rep["stageB"]["folds"], default=_jd))
    L.append("")
    L.append("| slice | tickets | wins | realized | " + " | ".join(f"Brier {m}" for m in JOINT_MODELS) + " | " + " | ".join(f"LL {m}" for m in JOINT_MODELS) + " |")
    L.append("|" + "---|" * (4 + 2 * len(JOINT_MODELS)))
    for r in rep["stageB"]["scores"]:
        L.append(f"| {r['slice']} | {r['tickets']} | {r['wins']} | {fmt(r.get('realized_all_hit'))} | " + " | ".join(fmt(r.get(f'brier_{m}'), 5) for m in JOINT_MODELS) + " | " + " | ".join(fmt(r.get(f'logloss_{m}'), 5) for m in JOINT_MODELS) + " |")
    L.append("")
    L.append("## Stage C: CUDA Monte Carlo on real constructed tickets")
    L.append("")
    s = rep["stageC"]
    L.append(f"Constructed tickets: {s['n_constructed_tickets']}; rules: {s['n_rules']}; CUDA MC trials: {s['mc_trials_total']} (target {s['mc_trials_target']}); dummy top-up: 0. Status: {json.dumps(s['status_counts'])}.")
    L.append("")
    L.append("| rule | legs | max/game | sports | filter | tickets | wins | realized hit | prod ask | MC p(model) | ROI after fee | fwd n | fwd W/L | fwd ROI | fwd t | status |")
    L.append("|" + "---|" * 16)
    for c in s["top_rules"]:
        L.append(f"| {c['rule']} | {c['n_legs']} | {c['max_legs_game']} | {c['sport_filter']} | {c['leg_filter']} | {c['n_tickets']} | {c['wins']} | {fmt(c['realized_hit'])} | {fmt(c['mean_prod_ask'])} | {fmt(c['mean_mc_p_model'])} | {fmt(c['roi_after_fee'])} | {c['forward_n']} | {c['forward_wins']}/{c['forward_losses']} | {fmt(c['forward_roi'])} | {fmt(c['forward_clustered_t'],2)} | {c['status']} |")
    L.append("")
    L.append("Gate: " + json.dumps(rep["gate"]))
    L.append("")
    L.append("## Bonus audit: nhl_player_breakout asks")
    L.append("")
    L.append(rep["bonus_nhl_player_breakout"].get("conclusion", ""))
    L.append("")
    L.append("Rows: " + json.dumps(rep["bonus_nhl_player_breakout"].get("rows"), default=_jd))
    L.append("")
    L.append("## Notes")
    L.append("")
    for n in rep["notes"]:
        L.append(f"- {n}")
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")

# -----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch09/data")
    ap.add_argument("--out-dir", default="/root/batch09/out")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--mc-trials", type=int, default=6000000)
    ap.add_argument("--forward-start", default="2026-12-20")
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    import torch
    gpu = torch.cuda.is_available() and not args.cpu
    device = "cuda" if gpu else "cpu"
    env = {"torch": torch.__version__, "cuda_available": torch.cuda.is_available(), "device_used": device,
           "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None}
    for mod in ["xgboost", "catboost", "numpy", "pandas", "scipy", "sklearn", "pyarrow"]:
        try: env[mod] = __import__(mod).__version__
        except Exception as e: env[mod] = f"missing: {e}"
    log("env", json.dumps(env))
    assert "lightgbm" not in sys.modules
    if gpu: torch.zeros(8, device=device)
    else: log("WARNING: CUDA not available")
    smoke = args.smoke
    script_sha = sha256_file(os.path.abspath(__file__))
    manifest = input_manifest(args.data_dir)
    fwd_start = pd.Timestamp(args.forward_start)
    dd = args.data_dir

    tk, lg, excl, desc = load_kalshi(dd)
    fwd = load_forward(dd, desc)
    od = load_odds(dd)
    idx = OddsIndex(od)
    idx.overround = estimate_overrounds(od)
    code_map = build_college_code_map(lg)
    log("odds rows", len(od), "events", len(idx.events), "college codes mapped", len(code_map), "overrounds", {f"{a}|{b}": round(v, 4) for (a, b), v in idx.overround.items()})
    books = od.bookmaker.value_counts().to_dict()

    # Stage 0 matching
    lg = attach_sharp(lg, idx, code_map)
    fwd_legs = build_forward_legs(fwd, desc)
    if len(fwd_legs):
        fwd_legs = attach_sharp(fwd_legs, idx, code_map)
    cov = [coverage_table(lg, "combo_legs")]
    if len(fwd_legs):
        cov.append(coverage_table(fwd_legs, "fs_forward_ticker_legs"))
    cov = pd.concat(cov, ignore_index=True)
    cov.to_csv(os.path.join(args.out_dir, "batch09_match_coverage.csv"), index=False)
    log("coverage combo matched", int(lg.sharp_matched.sum()), "/", len(lg))

    # unique graded real-ask legs for stage A
    a = lg[lg.outcome.isin(["hit", "miss"]) & lg.ask.notna()].copy()
    a["hit"] = (a.outcome == "hit").astype(int)
    a["src"] = "combo"
    legsA = a.sort_values("event_date").drop_duplicates(["market_ticker", "side"], keep="first")
    if len(fwd_legs):
        fl = fwd_legs[~fwd_legs.set_index(["market_ticker", "side"]).index.isin(legsA.set_index(["market_ticker", "side"]).index)]
        legsA = pd.concat([legsA, fl], ignore_index=True)
    legsA = legsA[(legsA.ask > 0.01) & (legsA.ask < 0.995)].reset_index(drop=True)
    assert (legsA.event_date < CUTOFF).all()
    log("stageA legs", len(legsA), "matched", int(legsA.sharp_matched.sum()), legsA.groupby("sport").size().to_dict())

    leg_oos, foldsA = stage_a(legsA, device, gpu, smoke, 2 if smoke else 6)
    if len(leg_oos):
        leg_oos.to_parquet(os.path.join(args.out_dir, "batch09_stageA_leg_oos.parquet"), index=False)
    slicesA = stage_a_eval(leg_oos, fwd_start)
    bust = bust_filter_tests(leg_oos, fwd_start) if len(leg_oos) else []
    pev = positive_ev_selection(leg_oos, fwd_start) if len(leg_oos) else []

    # Stage B
    agg, u, legs_u = build_tickets(tk, lg)
    legs_u = sharp_leg_prob(legs_u, leg_oos)
    F = ticket_features(legs_u)
    J, foldsB, jfeats = stage_b(u, F, device, gpu, smoke, 2 if smoke else 5)
    if len(J):
        J.to_csv(os.path.join(args.out_dir, "batch09_stageB_ticket_joint_oos.csv"), index=False)
    scoresB = joint_scores(J, fwd_start)
    hl = agg[(agg.ask_cov == 1.0) & (agg.n_legs >= 2)]
    headline = {"tickets_full_real_ask": int(len(hl)), "wins": int(hl.all_hit.sum()),
                "realized_all_hit": float(hl.all_hit.mean()) if len(hl) else None,
                "model_universe_tickets": int(len(u)), "exclusions": excl}
    log("stageB", headline)

    # Stage C
    pool = build_pool(lg, fwd_legs, leg_oos)
    pool = attach_pool_sharp_and_model(pool, idx, code_map, leg_oos)
    target = 60000 if smoke else args.mc_trials
    R, rules, trials, _ = stage_c(pool, device, smoke, target, fwd_start)
    if len(R):
        R.to_csv(os.path.join(args.out_dir, "batch09_stageC_constructed_tickets.csv"), index=False)
    cands, n_tests = evaluate_rules(R, rules, fwd_start)
    status_counts = {s: sum(c["status"] == s for c in cands) for s in ["PROMOTE", "SHADOW", "REJECT"]}
    order = {"PROMOTE": 0, "SHADOW": 1, "REJECT": 2}
    top = sorted(cands, key=lambda c: (order[c["status"]], -(c["forward_roi"] if c["forward_roi"] is not None else -9)))[:40]

    bonus = nhl_breakout_audit(dd)
    for v in AUDIT.values():
        if v["max_date"]: assert pd.Timestamp(v["max_date"]) < CUTOFF

    notes = [
        "LightGBM not imported. GPU models: XGBoost device=cuda, CatBoost task_type=GPU (binary; predict_proba shape checked == (n,2)), PyTorch residual nets with market-logit offset/base_margin.",
        "Sportsbook source: pre-extracted pregame subset of data/odds_api_historical/event_odds (snapshot_ts <= commence_time; commence < 2026-12-27 00:00 PT). Books present: " + ", ".join(sorted(map(str, books))) + ". Pinnacle is NOT present in this dataset, so p_pinnacle_novig is null; 'sharp' subset = betonlineag/lowvig/circasports when quoted, otherwise the consensus median.",
        "Sportsbook coverage: alternate spreads/totals for NBA/NFL/NHL span 2024-2026; player props exist only for games from ~2026-12-15/16 onward; NCAAB close_alts covers Nov-Dec 2024 plus Dec 15-24 2026; no MLB odds at all. Unmatched legs keep sharp features missing (never imputed as odds); models use ask fallbacks plus a sharp_matched flag.",
        "Devig: multiplicative and power devig on two-way quotes (both sides at the same line). One-sided alternate ladders (Over-only) and anytime-TD are adjusted by the median two-way overround of the same sport/market family and flagged in 'devig'.",
        "Kalshi player 'k+' maps to sportsbook Over (k-0.5); spread 'wins by over n-0.5' maps to team handicap -(n-0.5); totals ticker number n maps to Over n-0.5; moneyline uses alternate spread -0.5 where quoted (not available for NHL). NO sides take the opposite book side.",
        "Player identity: Kalshi selection encodes team code + first initial + last name + jersey; matched to sportsbook player names on the same sport and US/Eastern game date; ambiguous matches are left unmatched.",
        "Pregame only: closing snapshots are ~5 minutes before commence; open snapshots (where present) give the open-to-close move feature.",
        "Stage A/B walk-forward is strictly chronological by event/slate date; Stage A test legs whose game appears in training are dropped; Stage B training tickets are purged unless their last leg date precedes the test block.",
        "Stage C: every MC trial is a simulation of a REAL constructed ticket (real Kalshi legs and asks); independent leg draws under three probability sets (OOS leg model, ask, sharp-adjusted). No dummy top-up. Pricing P=prod(leg asks), fee=0.07*P*(1-P), pnl=1/(P+fee)-1 if all hit else -1. Counterfactual tickets replayed on realized outcomes.",
        "Stage C clustered t clusters by slate date and by n_games; min of the two. Promotion uses the hardened gate; NCAAB never promotes.",
        f"Forward segment = date >= {fwd_start.date()} and < 2026-12-27.",
        "NCAAB is excluded from main Stage A evaluation and reported separately as shadow-only.",
    ]
    rep = {
        "version": VERSION, "generated": time.strftime("%Y-%m-%d %H:%M:%S"), "script_sha256": script_sha, "env": env, "args": vars(args),
        "inputs": manifest,
        "holdout": {"cutoff": str(CUTOFF.date()), "audit": AUDIT},
        "headline": headline,
        "stage0": {"coverage": cov.to_dict("records"),
                   "match_reasons": {str(k): int(v) for k, v in lg.match_reason.value_counts().items()},
                   "devig_methods": {str(k): int(v) for k, v in lg[lg.sharp_matched == 1].devig.value_counts().items()},
                   "books": {str(k): int(v) for k, v in books.items()},
                   "overrounds": {f"{a}|{b}": v for (a, b), v in idx.overround.items()},
                   "college_codes_mapped": len(code_map),
                   "books_note": "Books in extract: " + ", ".join(f"{k} ({v})" for k, v in sorted(books.items(), key=lambda x: -x[1])) + ". Pinnacle absent."},
        "stageA": {"legs": int(len(legsA)), "legs_matched": int(legsA.sharp_matched.sum()), "folds": foldsA, "slices": slicesA,
                   "bust_filters": bust, "positive_ev": pev, "features": sanitize(LEG_FEATS), "models": LEG_MODELS},
        "stageB": {"folds": foldsB, "scores": scoresB, "features": jfeats, "models": JOINT_MODELS},
        "stageC": {"mc_trials_total": int(trials), "mc_trials_target": int(target), "mc_topup_trials": 0, "n_rules": len(cands),
                   "n_constructed_tickets": int(len(R)), "status_counts": status_counts, "pool_rows": int(len(pool)),
                   "pool_matched": int(pool.sharp_matched.sum()), "candidates": cands, "top_rules": top, "n_tests": n_tests},
        "bonus_nhl_player_breakout": bonus,
        "gate": GATE, "notes": notes, "runtime_sec": round(time.time() - T0, 1),
    }
    jdump(rep, os.path.join(args.out_dir, "batch09_sharp_vs_kalshi_report.json"))
    write_md(rep, os.path.join(args.out_dir, "batch09_sharp_vs_kalshi_report.md"))
    with open(os.path.join(args.out_dir, "batch09.done"), "w") as f:
        f.write("ok\n")
    log("DONE status", status_counts, "headline", headline, "mc", trials)

if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback_str = __import__("traceback").format_exc()
        print(traceback_str, flush=True)
        sys.exit(1)

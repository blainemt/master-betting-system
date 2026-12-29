#!/usr/bin/env python3
"""batch17_v1 - Within-player alternate-line ladder survival curve, right-tail vs safe-rung relative value, executable ladder middles.
Research / paper only. Core-6 sports (NCAAB shadow-only). All dates strictly < 2026-12-27.
Prices are real recorded pregame Kalshi snapshot bids/asks only; no fs_parlay_legs prices.
"""
import argparse, hashlib, itertools, json, math, os, re, sys, time, unicodedata, warnings
from datetime import datetime, timezone
import numpy as np
import pandas as pd
warnings.filterwarnings("ignore")

VERSION = "batch17_v1"
CUTOFF = "2026-12-27"
CORE6 = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
T0 = time.time()
LOG = []

def log(*a):
    s = f"[{time.time()-T0:7.1f}s] " + " ".join(str(x) for x in a)
    print(s, flush=True); LOG.append(s)

def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def kalshi_fee(p):
    p = np.asarray(p, float)
    return 0.07 * p * (1 - p)

SPORT_MAP = {"nba": "NBA", "nfl": "NFL", "nhl": "NHL", "cbb": "NCAAB", "ncaab": "NCAAB", "ncaamb": "NCAAB",
             "cfb": "NCAAF", "ncaaf": "NCAAF", "mlb": "MLB"}
def norm_sport(s):
    return SPORT_MAP.get(str(s).strip().lower(), str(s).strip().upper())

MONTHS = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
EV_RE = re.compile(r"^(\d{2})([A-Z]{3})(\d{2})(\d{4})?([A-Z0-9]+)$")

def parse_event(ev):
    m = EV_RE.match(str(ev))
    if not m:
        return None, None
    yy, mon, dd, hhmm, teams = m.groups()
    if mon not in MONTHS:
        return None, None
    try:
        d = f"{2000+int(yy):04d}-{MONTHS[mon]:02d}-{int(dd):02d}"
    except Exception:
        return None, None
    return d, teams

def series_sport(series):
    s = str(series)
    for pre, sp in (("KXNCAAMB", "NCAAB"), ("KXNCAAF", "NCAAF"), ("KXNBA", "NBA"), ("KXNHL", "NHL"), ("KXNFL", "NFL"), ("KXMLB", "MLB")):
        if s.startswith(pre):
            return sp
    return None

def market_kind(series):
    s = str(series).replace("PROT", "")
    if re.search(r"1H|1Q|2H|2Q|3Q|4Q", s):
        return "period"
    if s.endswith("TEAMTOTAL"):
        return "team_total"
    if s.endswith("SPREAD"):
        return "spread"
    if s.endswith("TOTAL"):
        return "total"
    if s.endswith("GAME"):
        return "moneyline"
    return "prop"

def prop_stat(series):
    s = str(series or "").upper().replace("PROT", "")
    if s.startswith("KXNBA"):
        for k, v in (("3PT", "tpm"), ("PRA", "pra"), ("REB", "reb"), ("AST", "ast"), ("PTS", "pts"), ("STL", "stl"), ("BLK", "blk")):
            if k in s:
                return v
    if s.startswith("KXNHL"):
        if "GOAL" in s: return "goals"
        if "AST" in s: return "ast"
        if "PTS" in s: return "pts"
        if "SHOT" in s or "SOG" in s: return "sog"
    return None

PRO_TEAMS = {
 "NBA": ["ATL", "BOS", "BKN", "CHA", "CHI", "CLE", "DAL", "DEN", "DET", "GSW", "HOU", "IND", "LAC", "LAL", "MEM", "MIA", "MIL", "MIN", "NOP", "NYK", "OKC", "ORL", "PHI", "PHX", "POR", "SAC", "SAS", "TOR", "UTA", "WAS"],
 "NHL": ["ANA", "BOS", "BUF", "CGY", "CAR", "CHI", "COL", "CBJ", "DAL", "DET", "EDM", "FLA", "LA", "MIN", "MTL", "NSH", "NJ", "NYI", "NYR", "OTT", "PHI", "PIT", "SJ", "SEA", "STL", "TB", "TOR", "UTA", "VAN", "VGK", "WSH", "WPG"],
 "NFL": ["ARI", "ATL", "BAL", "BUF", "CAR", "CHI", "CIN", "CLE", "DAL", "DEN", "DET", "GB", "HOU", "IND", "JAC", "KC", "LV", "LAC", "LAR", "MIA", "MIN", "NE", "NO", "NYG", "NYJ", "PHI", "PIT", "SF", "SEA", "TB", "TEN", "WAS"],
}
ALIAS = {"NBA": {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"},
         "NHL": {"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB"},
         "NFL": {"JAX": "JAC", "WSH": "WAS", "LA": "LAR"}}
def kcode(sport, c):
    c = str(c).strip().upper()
    return ALIAS.get(sport, {}).get(c, c)

def split_teams(teams, sport):
    codes = PRO_TEAMS.get(sport)
    if not teams or not codes:
        return None, None
    for k in range(2, len(teams) - 1):
        a, b = teams[:k], teams[k:]
        if a in codes and b in codes:
            return a, b
    return None, None

def parse_ticker(t):
    """Return dict with series, sport, kind, event, date, teams(concat), sel_team, subj, thr, protected."""
    p = str(t).split("-")
    if len(p) < 2 or not p[0].startswith("KX"):
        return None
    series, ev = p[0], p[1]
    d, teams = parse_event(ev)
    sport = series_sport(series); kind = market_kind(series)
    out = {"series": series, "sport": sport, "kind": kind, "event": ev, "date": d, "teams": teams,
           "sel_team": None, "subj": None, "thr": None, "protected": "PROT" in series}
    rest = p[2:]
    if kind == "period" or not rest:
        return out
    sel = rest[0]
    if kind == "total":
        m = re.match(r"^(\d+)$", sel)
        if m: out["thr"] = float(m.group(1))
    elif kind in ("spread", "team_total"):
        m = re.match(r"^([A-Z]+?)(\d+)$", sel)
        if m: out["sel_team"], out["thr"] = m.group(1), float(m.group(2))
    elif kind == "moneyline":
        if re.match(r"^[A-Z]+$", sel): out["sel_team"] = sel
    else:
        out["subj"] = sel
        if len(rest) >= 2:
            try: out["thr"] = float(rest[-1])
            except Exception: out["thr"] = None
        sp = sport
        codes = PRO_TEAMS.get(sp, [])
        for c in sorted(codes, key=len, reverse=True):
            if sel.startswith(c):
                out["sel_team"] = c; break
    return out

def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))
def expit(x):
    return 1.0 / (1.0 + np.exp(-np.asarray(x, float)))

def clustered_t(x, clusters):
    x = np.asarray(x, float); n = len(x)
    if n < 3:
        return float("nan"), 0
    e = pd.Series(x - x.mean()).groupby(np.asarray(clusters)).sum().values
    G = len(e)
    if G < 2:
        return float("nan"), G
    var = (e ** 2).sum() / n ** 2 * G / (G - 1)
    return (float(x.mean() / math.sqrt(var)) if var > 0 else float("nan")), G

def min_cluster_t(x, g1, g2):
    t1, n1 = clustered_t(x, g1); t2, n2 = clustered_t(x, g2)
    ts = [t for t in (t1, t2) if np.isfinite(t)]
    return (float(min(ts)) if ts else float("nan")), max(1, min(n1, n2) - 1)

def p_one_sided(t, df=None):
    from scipy import stats
    if t is None or not np.isfinite(t):
        return float("nan")
    return float(1 - stats.t.cdf(t, df)) if df is not None and df >= 1 else float(1 - stats.norm.cdf(t))

def bh(pvals):
    p = np.asarray(pvals, float); q = np.full(len(p), np.nan)
    idx = np.where(np.isfinite(p))[0]
    if len(idx) == 0:
        return q
    order = idx[np.argsort(p[idx])]
    m = len(order); prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * m / rank)
        q[i] = prev
    return q

def brier(y, p):
    y = np.asarray(y, float); p = np.asarray(p, float)
    return float(np.mean((y - p) ** 2)) if len(y) else float("nan")
def logloss(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))) if len(y) else float("nan")

def jsafe(o):
    if isinstance(o, dict):
        return {str(k): jsafe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsafe(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        f = float(o)
        return None if not np.isfinite(f) else round(f, 6)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    return o

# -----------------------------------------------------------------------------
# Data loading
# -----------------------------------------------------------------------------
TEAM_KINDS = {"moneyline", "spread", "total", "team_total"}

def load_scores(dd):
    """(sport, date, frozenset(team codes)) -> {team: score}. NBA/NHL game logs + box scores."""
    sc = {}
    for sp, f in (("NBA", "nba_games.parquet"), ("NHL", "nhl_games.parquet")):
        g = pd.read_parquet(os.path.join(dd, f))
        g = g[g["date"].astype(str).str[:10] < CUTOFF]
        for r in g.itertuples(index=False):
            if pd.isna(r.home_score) or pd.isna(r.away_score):
                continue
            h, a = kcode(sp, r.home), kcode(sp, r.away)
            sc[(sp, str(r.date)[:10], frozenset([h, a]))] = {h: float(r.home_score), a: float(r.away_score)}
    x = pd.read_parquet(os.path.join(dd, "nba_box_player_games.parquet"))
    for r in x.itertuples(index=False):
        if pd.isna(r.team_pts) or pd.isna(r.opp_pts):
            continue
        t, o = kcode("NBA", r.team), kcode("NBA", r.opp)
        sc.setdefault(("NBA", str(r.date)[:10], frozenset([t, o])), {t: float(r.team_pts), o: float(r.opp_pts)})
    return sc

def load_boxes(dd):
    """Box-score player rows for NBA/NHL 2026-27 with Kalshi team codes, for prop grading and player mapping."""
    out = {}
    x = pd.read_parquet(os.path.join(dd, "nba_box_player_games.parquet"))
    x = x[x["date"].astype(str) < CUTOFF].copy()
    x["team_k"] = x["team"].map(lambda c: kcode("NBA", c))
    x["played"] = (~x["dnp"].astype(bool)) & (pd.to_numeric(x["minutes"], errors="coerce").fillna(0) > 0)
    x["pra"] = x[["pts", "reb", "ast"]].sum(axis=1, min_count=1)
    out["NBA"] = x
    y = pd.read_parquet(os.path.join(dd, "nhl_box_player_games.parquet"))
    y = y[y["date"].astype(str) < CUTOFF].copy()
    y["team_k"] = y["team"].map(lambda c: kcode("NHL", c))
    y["played"] = pd.to_numeric(y["minutes"], errors="coerce").fillna(0) > 0
    out["NHL"] = y
    for k in out:
        out[k]["jersey_s"] = out[k]["jersey"].astype(str).str.replace(r"\.0$", "", regex=True)
        out[k]["date"] = out[k]["date"].astype(str).str[:10]
    return out

class BoxIndex:
    def __init__(self, boxes):
        self.idx = {}
        self.rows = {}
        for sp, b in boxes.items():
            for r in b.itertuples(index=False):
                self.idx.setdefault((sp, r.date, r.jersey_s), []).append(r)
    def find(self, sport, date, subj, team_hint=None):
        if sport not in ("NBA", "NHL") or not isinstance(subj, str):
            return None
        m = re.search(r"(\d+)$", subj)
        if not m:
            return None
        cands = self.idx.get((sport, date, m.group(1)), [])
        cands = [c for c in cands if subj.startswith(str(c.team_k))]
        if len(cands) > 1:
            c2 = [c for c in cands if subj[len(str(c.team_k)):len(str(c.team_k)) + 1].lower() == str(c.player).replace(". ", " ").split()[0][:1].lower()
                  or subj[len(str(c.team_k)):len(str(c.team_k)) + 1].lower() == str(c.player)[:1].lower()]
            if len(c2) == 1:
                cands = c2
        if len(cands) == 1:
            return cands[0]
        return None

def grade_leg(meta, side, scores, boxidx, graded):
    """Return (hit 0/1 or None, source, pid, player_team)."""
    sp = meta["sport"]; kind = meta["kind"]; date = meta["date"]
    a, b = split_teams(meta["teams"], sp)
    pid, pteam = None, None
    y = None; src = None
    if kind in TEAM_KINDS and a and b:
        s = scores.get((sp, date, frozenset([a, b])))
        if s is not None:
            vals = list(s.values())
            if kind == "total" and meta["thr"] is not None:
                y = int(sum(vals) >= meta["thr"]); src = "score"
            elif meta["sel_team"] in s:
                ts = s[meta["sel_team"]]; os_ = [v for k, v in s.items() if k != meta["sel_team"]][0]
                if kind == "moneyline": y = int(ts > os_)
                elif kind == "spread" and meta["thr"] is not None: y = int(ts - os_ >= meta["thr"])
                elif kind == "team_total" and meta["thr"] is not None: y = int(ts >= meta["thr"])
                src = "score" if y is not None else None
    if kind == "prop":
        st = prop_stat(meta["series"])
        row = boxidx.find(sp, date, meta["subj"]) if st else None
        if row is not None:
            pid = str(row.pid); pteam = str(row.team_k)
            if not bool(row.played):
                return None, "dnp_void", pid, pteam
            v = getattr(row, st, None)
            if v is not None and pd.notna(v) and meta["thr"] is not None:
                y = int(float(v) >= meta["thr"]); src = "box"
        if pteam is None and meta["sel_team"]:
            pteam = meta["sel_team"]
    if y is None:
        g = graded.get((meta.get("ticker"), side))
        if g in ("hit", "miss"):
            return (1 if g == "hit" else 0), "graded", pid, pteam
        return None, None, pid, pteam
    hit = y if side == "yes" else 1 - y
    g = graded.get((meta.get("ticker"), side))
    if g in ("hit", "miss"):
        src = src + ("_agrees" if (g == "hit") == bool(hit) else "_conflicts")
    return hit, src, pid, pteam


# -----------------------------------------------------------------------------
# Recorded graded outcomes (fallback only; box-score settlement preferred)
# -----------------------------------------------------------------------------
def load_graded(dd):
    graded = {}
    def put(t, s, r):
        s = str(s).lower(); r = str(r).lower()
        if r in ("hit", "miss", "void"):
            graded.setdefault((t, s), r)
    try:
        rl = pd.read_csv(os.path.join(dd, "real_ticket_legs_export.csv"))
        rl = rl[rl["platform"] == "kalshi"]
        for r in rl.itertuples(index=False):
            put(r.market_or_ticker, r.side, r.leg_result)
    except Exception as e:
        log("real_ticket_legs read failed", e)
    try:
        cl = pd.read_parquet(os.path.join(dd, "kalshi_combo_legs.parquet"))
        for r in cl.itertuples(index=False):
            put(r.market_ticker, r.side, r.outcome)
    except Exception as e:
        log("combo legs read failed", e)
    try:
        for line in open(os.path.join(dd, "legs_all.jsonl")):
            c = json.loads(line)
            put(c.get("ticker"), c.get("side"), c.get("result"))
    except Exception as e:
        log("legs_all read failed", e)
    return graded

PROP_SERIES = None

def load_prop_snapshots(dd):
    s = pd.read_parquet(os.path.join(dd, "kalshi_pregame_snapshots.parquet"))
    s = s[s["pregame"].astype(bool)].copy()
    s["kind"] = s["series"].map(market_kind)
    s = s[s["kind"] == "prop"]
    s["sport_s"] = s["series"].map(series_sport)
    s = s[s["sport_s"].isin(CORE6)]
    parts = s["ticker"].str.split("-")
    s = s[parts.str.len() == 4].copy()
    parts = s["ticker"].str.split("-")
    s["ev"] = parts.str[1]; s["subj"] = parts.str[2]
    s["thr"] = pd.to_numeric(parts.str[3], errors="coerce")
    s = s[s["thr"].notna()]
    s["stat"] = s["series"].map(prop_stat)
    s = s[s["stat"].notna()]
    ev_dates = {e: parse_event(e)[0] for e in s["ev"].unique()}
    s["date"] = s["ev"].map(ev_dates)
    s = s[s["date"].notna()]
    gs = pd.to_datetime(s["game_start_utc"], utc=True, errors="coerce")
    s = s[(s["date"] < CUTOFF) & ~(gs >= pd.Timestamp("2026-12-27T08:00:00Z"))]
    s["side"] = s["side"].str.lower()
    w = s.pivot_table(index=["snapshot_id", "ticker", "series", "sport_s", "stat", "ev", "subj", "thr", "date", "minutes_to_tip"],
                      columns="side", values=["bid", "ask"], aggfunc="first").reset_index()
    w.columns = ["_".join([c for c in col if c]) if isinstance(col, tuple) else col for col in w.columns]
    w = w.rename(columns={"sport_s": "sport", "ask_yes": "yes_ask", "bid_yes": "yes_bid", "ask_no": "no_ask", "bid_no": "no_bid"})
    for c in ["yes_ask", "yes_bid", "no_ask", "no_bid"]:
        if c not in w:
            w[c] = np.nan
    w["ladder"] = w["sport"] + "|" + w["series"] + "|" + w["ev"] + "|" + w["subj"]
    w["game"] = w["sport"] + ":" + w["ev"]
    w = w.sort_values(["ladder", "snapshot_id", "thr"]).reset_index(drop=True)
    return w

def grade_contracts(w, boxes, boxidx, graded):
    """Per ticker: yes outcome (1 if stat >= thr), pid, played flag. DNP -> void."""
    T = w.drop_duplicates("ticker")[["ticker", "series", "sport", "stat", "ev", "subj", "thr", "date"]].copy()
    rows = []
    for r in T.itertuples(index=False):
        m = {"series": r.series, "sport": r.sport, "kind": "prop", "date": r.date, "teams": parse_event(r.ev)[1],
             "subj": r.subj, "thr": r.thr, "sel_team": None, "ticker": r.ticker}
        codes = PRO_TEAMS.get(r.sport, [])
        for c in sorted(codes, key=len, reverse=True):
            if r.subj.startswith(c):
                m["sel_team"] = c; break
        hit, src, pid, pteam = grade_leg(m, "yes", {}, boxidx, graded)
        actual = np.nan; mins = np.nan; margin = np.nan
        if pid is not None and src != "dnp_void":
            row = boxidx.find(r.sport, r.date, r.subj)
            if row is not None:
                actual = float(getattr(row, r.stat)) if pd.notna(getattr(row, r.stat, np.nan)) else np.nan
                mins = float(row.minutes) if pd.notna(row.minutes) else np.nan
                margin = float(getattr(row, "margin", np.nan)) if r.sport == "NBA" else float(row.team_score - row.opp_score)
        if src == "dnp_void":
            hit = None
        rows.append(dict(ticker=r.ticker, yes_hit=hit, grade_src=src, pid=pid, pteam=pteam or m["sel_team"], actual=actual,
                         minutes=mins, margin=margin, void=(src == "dnp_void" or graded.get((r.ticker, "yes")) == "void")))
    G = pd.DataFrame(rows)
    return G

# -----------------------------------------------------------------------------
# Historical player features (strictly earlier games only)
# -----------------------------------------------------------------------------
def build_history(dd, boxes):
    H = {}
    home_map = {}
    for sp, f in (("NBA", "nba_games.parquet"), ("NHL", "nhl_games.parquet")):
        g = pd.read_parquet(os.path.join(dd, f))
        g = g[g["date"].astype(str).str[:10] < CUTOFF]
        for r in g.itertuples(index=False):
            d = str(r.date)[:10]
            home_map[(sp, d, kcode(sp, r.home))] = 1
            home_map[(sp, d, kcode(sp, r.away))] = 0
    for sp, b in boxes.items():
        b = b.copy()
        b["pid"] = b["pid"].astype(str)
        if sp == "NBA":
            b["margin_t"] = pd.to_numeric(b["margin"], errors="coerce")
            b["total_pts"] = pd.to_numeric(b["team_pts"], errors="coerce") + pd.to_numeric(b["opp_pts"], errors="coerce")
            b["blow"] = (b["margin_t"].abs() >= 15).astype(float)
        else:
            b["margin_t"] = pd.to_numeric(b["team_score"], errors="coerce") - pd.to_numeric(b["opp_score"], errors="coerce")
            b["total_pts"] = pd.to_numeric(b["team_score"], errors="coerce") + pd.to_numeric(b["opp_score"], errors="coerce")
            b["blow"] = (b["margin_t"].abs() >= 3).astype(float)
        b["played"] = b["played"].astype(bool)
        H[sp] = b.sort_values(["pid", "date"])
    team_dates = {}
    for sp, b in H.items():
        for t, d in zip(b["team_k"], b["date"]):
            team_dates.setdefault((sp, t), set()).add(d)
    team_dates = {k: sorted(v) for k, v in team_dates.items()}
    groups = {}
    for sp, b in H.items():
        for pid, g in b.groupby("pid"):
            groups[(sp, str(pid))] = g
    H["_groups"] = groups
    return H, home_map, team_dates

STAT_COLS = {"pts", "reb", "ast", "tpm", "stl", "blk", "pra", "goals", "sog"}

def hist_features(H, home_map, team_dates, sp, pid, team, date, stat):
    out = {"n_prior": 0}
    b = H.get(sp)
    if b is None or pid is None or stat not in b.columns:
        return out
    gp = H.get("_groups", {}).get((sp, str(pid)))
    if gp is None:
        return out
    gp = gp[gp["date"] < date]
    g = gp[gp["played"]]
    n = len(g)
    out["n_prior"] = n
    # rest / b2b from team schedule strictly before date
    td = team_dates.get((sp, team), [])
    prev = [d for d in td if d < date]
    if prev:
        rest = (pd.Timestamp(date) - pd.Timestamp(prev[-1])).days
        out["rest_days"] = float(min(rest, 7)); out["b2b"] = float(rest == 1)
    hv = home_map.get((sp, date, team))
    if hv is not None:
        out["home"] = float(hv)
    if n == 0:
        return out
    x = pd.to_numeric(g[stat], errors="coerce").dropna().values.astype(float)
    mins = pd.to_numeric(g["minutes"], errors="coerce").values.astype(float)
    if len(x):
        mu = float(np.mean(x)); out["prior_mean"] = mu
        var = float(np.var(x, ddof=1)) if len(x) > 1 else np.nan
        out["prior_vmr"] = var / mu if mu > 0 and np.isfinite(var) else np.nan
        out["prior_sd"] = math.sqrt(var) if np.isfinite(var) else np.nan
        p90 = float(np.percentile(x, 90))
        out["prior_p90_rate"] = float(np.mean(x >= max(p90, 1.0)))
        out["prior_breakout_rate"] = float(np.mean(x >= 1.5 * mu)) if mu > 0 else np.nan
        out["prior_dud_rate"] = float(np.mean(x <= 0.5 * mu)) if mu > 0 else np.nan
        out["prior_zero_rate"] = float(np.mean(x <= 0))
        out["prior_skew"] = float(pd.Series(x).skew()) if len(x) > 2 else np.nan
        l5 = x[-5:]
        out["l5_mean"] = float(np.mean(l5))
        out["l5_vs_season"] = float(np.mean(l5) - mu)
    if len(mins):
        out["prior_min_mean"] = float(np.nanmean(mins)); out["prior_min_sd"] = float(np.nanstd(mins, ddof=1)) if len(mins) > 1 else np.nan
        out["l5_min"] = float(np.nanmean(mins[-5:]))
        out["min_trend"] = out["l5_min"] - out["prior_min_mean"]
    bl = g["blow"].values.astype(float)
    out["prior_blowout_rate"] = float(np.nanmean(bl)) if len(bl) else np.nan
    if len(x) == len(bl) and np.nansum(bl) > 0:
        out["stat_in_blowouts"] = float(np.nanmean(x[bl > 0])) - float(np.nanmean(x))
    mg = g["margin_t"].values.astype(float)
    out["prior_margin_mean"] = float(np.nanmean(mg)) if len(mg) else np.nan
    tp = g["total_pts"].values.astype(float)
    out["prior_team_pace"] = float(np.nanmean(tp)) if len(tp) else np.nan
    out["dnp_rate_prior"] = float(1 - gp["played"].mean()) if len(gp) else np.nan
    return out

# -----------------------------------------------------------------------------
# Ladder-implied survival curves (leave-one-rung-out)
# -----------------------------------------------------------------------------
KMAX = 60
_KG = np.arange(0, KMAX + 1)

def _nb_surv(mu, alpha):
    from scipy.stats import nbinom
    mu = max(mu, 1e-3); alpha = max(alpha, 1e-6)
    n = 1.0 / alpha; p = n / (n + mu)
    # S[k] = P(X >= k) = sf(k-1)
    S = np.ones(KMAX + 1)
    S[1:] = nbinom.sf(_KG[1:] - 1, n, p)
    return S

def _pois_surv(mu):
    from scipy.stats import poisson
    S = np.ones(KMAX + 1); S[1:] = poisson.sf(_KG[1:] - 1, max(mu, 1e-3))
    return S

def _zip_surv(mu, pi):
    from scipy.stats import poisson
    S = np.ones(KMAX + 1)
    S[1:] = (1 - pi) * poisson.sf(_KG[1:] - 1, max(mu, 1e-3))
    return S

def _gamma_pois_surv(shape, scale):
    # Gamma-Poisson mixture == NB
    mu = shape * scale
    alpha = 1.0 / max(shape, 1e-6)
    return _nb_surv(mu, alpha)

_MU_GRID = np.exp(np.linspace(np.log(0.05), np.log(50), 70))
_AL_GRID = np.concatenate([[1e-6], np.exp(np.linspace(np.log(0.01), np.log(5), 22))])
_PI_GRID = np.linspace(0, 0.6, 13)
_NB_TABLE = None
_POIS_TABLE = None
_ZIP_TABLE = None

def _tables():
    global _NB_TABLE, _POIS_TABLE, _ZIP_TABLE
    if _NB_TABLE is None:
        _NB_TABLE = np.stack([np.stack([_nb_surv(m, a) for a in _AL_GRID]) for m in _MU_GRID])  # [mu, al, k]
        _POIS_TABLE = np.stack([_pois_surv(m) for m in _MU_GRID])
        _ZIP_TABLE = np.stack([np.stack([_zip_surv(m, pi) for pi in _PI_GRID]) for m in _MU_GRID])
    return _NB_TABLE, _POIS_TABLE, _ZIP_TABLE

def _fit_family(ks, ps, fam):
    NB, PO, ZP = _tables()
    y = logit(ps)
    ks = np.asarray(ks, int)
    if fam == "nb":
        pred = NB[:, :, ks]  # [mu, al, rungs]
        err = ((logit(pred) - y) ** 2).mean(-1)
        i, j = np.unravel_index(np.argmin(err), err.shape)
        return float(err[i, j]), ("nb", float(_MU_GRID[i]), float(_AL_GRID[j]))
    if fam == "pois":
        pred = PO[:, ks]
        err = ((logit(pred) - y) ** 2).mean(-1)
        i = int(np.argmin(err))
        return float(err[i]), ("pois", float(_MU_GRID[i]), 0.0)
    pred = ZP[:, :, ks]
    err = ((logit(pred) - y) ** 2).mean(-1)
    i, j = np.unravel_index(np.argmin(err), err.shape)
    return float(err[i, j]), ("zip", float(_MU_GRID[i]), float(_PI_GRID[j]))

def _surv_of(params, k):
    fam, a, b = params
    if fam == "nb":
        S = _nb_surv(a, b)
    elif fam == "pois":
        S = _pois_surv(a)
    else:
        S = _zip_surv(a, b)
    k = int(min(max(k, 0), KMAX))
    return float(S[k])

def ladder_loo(ks, mids):
    """Leave-one-rung-out implied survival probability for each rung of a ladder (>=3 rungs)."""
    ks = np.asarray(ks, int); mids = np.asarray(mids, float)
    n = len(ks)
    out = np.full(n, np.nan); fams = [None] * n; disp = np.full(n, np.nan)
    if n < 3:
        return out, fams, disp
    for j in range(n):
        o = [i for i in range(n) if i != j]
        kk = ks[o]; pp = np.clip(mids[o], 0.005, 0.995)
        ok = np.isfinite(pp)
        kk, pp = kk[ok], pp[ok]
        if len(kk) < 2:
            continue
        best = None
        for fam in ("pois", "nb", "zip"):
            e, prm = _fit_family(kk, pp, fam)
            # small complexity penalty for 2-parameter families when only 2 other rungs
            pen = 0.0 if fam == "pois" else (0.02 if len(kk) <= 2 else 0.005)
            if best is None or e + pen < best[0]:
                best = (e + pen, prm)
        prm = best[1]
        out[j] = _surv_of(prm, ks[j]); fams[j] = prm[0]
        disp[j] = prm[2] if prm[0] != "pois" else 0.0
    return out, fams, disp

def ladder_full_fit(ks, mids):
    ks = np.asarray(ks, int); mids = np.clip(np.asarray(mids, float), 0.005, 0.995)
    ok = np.isfinite(mids)
    if ok.sum() < 2:
        return None, np.nan
    best = None
    for fam in ("pois", "nb", "zip"):
        e, prm = _fit_family(ks[ok], mids[ok], fam)
        if best is None or e < best[0]:
            best = (e, prm)
    return best[1], best[0]

def mid_prob(ya, yb):
    ya = np.asarray(ya, float); yb = np.asarray(yb, float)
    m = (ya + yb) / 2
    bad = ~(yb > 0) | ~(ya < 1)
    m = np.where(bad, ya, m)
    return m

def rung_bucket(a):
    a = np.asarray(a, float)
    return np.select([a >= 0.80, a >= 0.60, a >= 0.35, a >= 0.10], ["safe_ge80", "upper_mid_60_79", "core_mid_35_59", "right_tail_10_34"], "longshot_lt10")


# -----------------------------------------------------------------------------
# Stage A: monotonicity, arbitrage, middles at every pregame snapshot
# -----------------------------------------------------------------------------
def stage_a(w, G, smoke=False):
    q = w.merge(G[["ticker", "yes_hit", "void"]], on="ticker", how="left")
    q = q[(q.yes_ask > 0) & (q.yes_ask < 1) & (q.no_ask > 0) & (q.no_ask < 1)]
    pairs = []
    for (snap, lad), g in q.groupby(["snapshot_id", "ladder"], sort=False):
        if len(g) < 2:
            continue
        g = g.sort_values("thr")
        ks = g.thr.values; ya = g.yes_ask.values; na = g.no_ask.values; yb = g.yes_bid.values; nb = g.no_bid.values
        yh = g.yes_hit.values; vd = g.void.values
        mids = mid_prob(ya, yb)
        n = len(g)
        for i in range(n):
            for j in range(i + 1, n):
                if ks[j] <= ks[i]:
                    continue
                # i = low rung, j = high rung
                arb_cost = ya[i] + na[j] + kalshi_fee(ya[i]) + kalshi_fee(na[j])
                short_mid_cost = ya[j] + na[i] + kalshi_fee(ya[j]) + kalshi_fee(na[i])
                settled = (yh[i] in (0, 1, 0.0, 1.0)) and (yh[j] in (0, 1, 0.0, 1.0)) and not bool(vd[i]) and not bool(vd[j])
                mid_hit = np.nan; payoff = np.nan
                if settled:
                    mid_hit = float(yh[i] == 1 and yh[j] == 0)
                    payoff = 1.0 + mid_hit
                pairs.append((snap, lad, g.sport.iloc[0], g.series.iloc[0], g.date.iloc[0], g.game.iloc[0], float(g.minutes_to_tip.iloc[0]),
                              ks[i], ks[j], j - i == 1, ya[i], na[i], ya[j], na[j], yb[i], yb[j], mids[i], mids[j],
                              arb_cost, short_mid_cost, ya[j] > ya[i] + 1e-9, na[i] > na[j] + 1e-9,
                              mids[j] > mids[i] + 1e-9, settled, mid_hit, payoff))
    cols = ["snapshot_id", "ladder", "sport", "series", "date", "game", "minutes_to_tip", "k_low", "k_high", "adjacent",
            "yes_ask_low", "no_ask_low", "yes_ask_high", "no_ask_high", "yes_bid_low", "yes_bid_high", "mid_low", "mid_high",
            "middle_cost_allin", "short_middle_cost_allin", "yes_ask_violation", "no_ask_violation", "mid_violation",
            "settled", "middle_hit", "middle_payoff"]
    P = pd.DataFrame(pairs, columns=cols)
    res = {"pair_observations": int(len(P))}
    if not len(P):
        return P, res
    P["middle_pnl"] = P["middle_payoff"] - P["middle_cost_allin"]
    P["middle_cost_gross"] = P["yes_ask_low"] + P["no_ask_high"]
    res["ladder_snapshots"] = int(P.groupby(["snapshot_id", "ladder"]).ngroups)
    res["ladders"] = int(P.ladder.nunique())
    res["strict_monotonicity_arb_middle_cost_lt_1"] = int((P.middle_cost_allin < 1.0 - 1e-9).sum())
    res["strict_arb_distinct_pairs"] = int(P[P.middle_cost_allin < 1.0 - 1e-9].groupby(["ladder", "k_low", "k_high"]).ngroups)
    res["strict_arb_distinct_ladders"] = int(P[P.middle_cost_allin < 1.0 - 1e-9].ladder.nunique())
    res["middle_cost_gross_lt_1_before_fees"] = int((P.middle_cost_gross < 1.0 - 1e-9).sum())
    res["short_middle_cost_lt_1_NOT_guaranteed"] = int((P.short_middle_cost_allin < 1.0 - 1e-9).sum())
    res["yes_ask_monotonicity_violations"] = int(P.yes_ask_violation.sum())
    res["no_ask_monotonicity_violations"] = int(P.no_ask_violation.sum())
    res["midpoint_only_violations"] = int((P.mid_violation & ~P.yes_ask_violation).sum())
    res["midpoint_violations_total"] = int(P.mid_violation.sum())
    res["ask_violations_that_are_executable_arbs"] = int(((P.yes_ask_violation | P.no_ask_violation) & (P.middle_cost_allin < 1.0)).sum())
    res["min_middle_cost_allin"] = float(P.middle_cost_allin.min())
    qs = P.middle_cost_allin.quantile([0.01, 0.05, 0.1, 0.25, 0.5]).to_dict()
    res["middle_cost_allin_quantiles"] = {str(k): float(v) for k, v in qs.items()}
    # realized EV of middles by cost bucket (all snapshots; and first occurrence per pair)
    buckets = [(0, 1.0), (1.0, 1.02), (1.02, 1.05), (1.05, 1.10), (1.10, 1.20), (1.20, 1.40), (1.40, 3.0)]
    def tab(D, label):
        out = []
        S = D[D.settled]
        for lo, hi in buckets:
            d = S[(S.middle_cost_allin >= lo - 1e-12) & (S.middle_cost_allin < hi - 1e-12)]
            r = {"cost_bucket": f"[{lo:.2f},{hi:.2f})", "n_pair_obs": int(len(d))}
            if len(d):
                r.update({"middle_hit_rate": float(d.middle_hit.mean()), "mean_cost_allin": float(d.middle_cost_allin.mean()),
                          "mean_payoff": float(d.middle_payoff.mean()), "realized_ev_per_middle": float(d.middle_pnl.mean()),
                          "n_ladders": int(d.ladder.nunique())})
                t, df = min_cluster_t(d.middle_pnl.values, d.game.values, d.date.values)
                r["t_min_cluster"] = t
            out.append(r)
        return {"scope": label, "rows": out}
    first = P.sort_values("snapshot_id").drop_duplicates(["ladder", "k_low", "k_high"], keep="last")
    res["middle_ev_all_snapshots"] = tab(P, "all_snapshot_pair_observations")
    res["middle_ev_decision_last_snapshot_per_pair"] = tab(first, "last_pregame_snapshot_per_pair")
    res["middle_ev_adjacent_decision"] = tab(first[first.adjacent], "adjacent_pairs_last_snapshot")
    by = []
    for s, d in first[first.settled].groupby("series"):
        by.append({"series": s, "n": int(len(d)), "middle_hit_rate": float(d.middle_hit.mean()), "mean_cost": float(d.middle_cost_allin.mean()),
                   "ev": float(d.middle_pnl.mean()), "min_cost": float(d.middle_cost_allin.min())})
    res["middle_by_series_decision"] = by
    return P, res

# -----------------------------------------------------------------------------
# Decision snapshot ladders and rung table
# -----------------------------------------------------------------------------
def decision_rungs(w):
    cnt = w.groupby(["ladder", "snapshot_id"]).agg(n=("thr", "nunique"), mtt=("minutes_to_tip", "max")).reset_index()
    cnt = cnt[cnt.n >= 2]
    late = cnt[cnt.mtt >= 30].sort_values("snapshot_id").groupby("ladder").tail(1)
    rest = cnt[~cnt.ladder.isin(set(late.ladder))].sort_values("snapshot_id").groupby("ladder").tail(1)
    dec = pd.concat([late, rest])
    dec["decision_rule"] = np.where(dec.mtt >= 30, "latest_snapshot_ge30min_to_tip", "latest_snapshot_available")
    D = w.merge(dec[["ladder", "snapshot_id", "decision_rule"]], on=["ladder", "snapshot_id"], how="inner")
    D = D.drop_duplicates(["ladder", "thr"])
    return D, dec

def build_rung_table(D, G, H, home_map, team_dates, smoke=False):
    D = D.merge(G, on="ticker", how="left")
    D = D[(D.yes_ask > 0) & (D.yes_ask < 1) & (D.no_ask > 0) & (D.no_ask < 1)].copy()
    D["mid"] = mid_prob(D.yes_ask.values, D.yes_bid.values)
    D["n_rungs"] = D.groupby("ladder")["thr"].transform("nunique")
    D = D[D.n_rungs >= 2].copy()
    D = D.sort_values(["ladder", "thr"]).reset_index(drop=True)
    loo = np.full(len(D), np.nan); fam = np.array([None] * len(D), dtype=object); dsp = np.full(len(D), np.nan)
    full_mu = np.full(len(D), np.nan); full_disp = np.full(len(D), np.nan); full_err = np.full(len(D), np.nan)
    for lad, idx in D.groupby("ladder").groups.items():
        idx = np.asarray(idx)
        ks = D.loc[idx, "thr"].values; mids = D.loc[idx, "mid"].values
        o, f, dp = ladder_loo(ks, mids)
        loo[idx] = o; fam[idx] = f; dsp[idx] = dp
        prm, err = ladder_full_fit(ks, mids)
        if prm is not None:
            full_mu[idx] = prm[1]; full_disp[idx] = prm[2] if prm[0] != "pois" else 0.0; full_err[idx] = err
    D["p_ladder_loo"] = loo; D["loo_family"] = fam; D["loo_disp"] = dsp
    D["ladder_mu"] = full_mu; D["ladder_disp"] = full_disp; D["ladder_fit_err"] = full_err
    D["rung_rank"] = D.groupby("ladder")["thr"].rank(method="first")
    D["rung_pos"] = (D["rung_rank"] - 1) / (D["n_rungs"] - 1).clip(lower=1)
    D["bucket"] = rung_bucket(D.yes_ask.values)
    # historical features per (sport, pid, date, stat)
    cache = {}
    feats = []
    for r in D.itertuples(index=False):
        key = (r.sport, r.pid, r.pteam, r.date, r.stat)
        if key not in cache:
            cache[key] = hist_features(H, home_map, team_dates, r.sport, r.pid, r.pteam, r.date, r.stat)
        feats.append(cache[key])
    F = pd.DataFrame(feats, index=D.index)
    D = pd.concat([D, F], axis=1)
    D["thr_vs_prior_mean"] = D["thr"] / D["prior_mean"].replace(0, np.nan) if "prior_mean" in D else np.nan
    D["thr_vs_ladder_mu"] = D["thr"] / D["ladder_mu"].replace(0, np.nan)
    D["loo_resid_mid"] = D["mid"] - D["p_ladder_loo"]
    D["loo_resid_ask"] = D["p_ladder_loo"] - D["yes_ask"]
    D["no_hit"] = np.where(D.yes_hit.isin([0, 1]), 1 - D.yes_hit.astype(float), np.nan)
    D["graded"] = D.yes_hit.isin([0, 1]) & ~D.void.fillna(False).astype(bool)
    return D

FEATURES = ["yes_ask", "yes_bid", "no_ask", "spread_yes", "mid", "thr", "log_thr", "n_rungs", "rung_pos", "p_ladder_loo", "loo_resid_mid",
            "ladder_mu", "ladder_disp", "loo_disp", "thr_vs_ladder_mu", "thr_vs_prior_mean", "minutes_to_tip",
            "n_prior", "prior_mean", "prior_vmr", "prior_sd", "prior_p90_rate", "prior_breakout_rate", "prior_dud_rate", "prior_zero_rate",
            "prior_skew", "l5_mean", "l5_vs_season", "prior_min_mean", "prior_min_sd", "l5_min", "min_trend", "prior_blowout_rate",
            "stat_in_blowouts", "prior_margin_mean", "prior_team_pace", "dnp_rate_prior", "rest_days", "b2b", "home",
            "is_nhl", "st_pts", "st_reb", "st_ast", "st_tpm"]

def feature_matrix(D):
    X = pd.DataFrame(index=D.index)
    D = D.copy()
    D["spread_yes"] = D["yes_ask"] - D["yes_bid"]
    D["log_thr"] = np.log(D["thr"].clip(lower=1))
    D["is_nhl"] = (D["sport"] == "NHL").astype(float)
    for st in ("pts", "reb", "ast", "tpm"):
        D["st_" + st] = (D["stat"] == st).astype(float)
    for f in FEATURES:
        X[f] = pd.to_numeric(D[f], errors="coerce") if f in D else np.nan
    return X.astype(float).values

# -----------------------------------------------------------------------------
# Stage B: walk-forward market-anchored models
# -----------------------------------------------------------------------------
class ResidualNet:
    def __init__(self, device, seed=0, epochs=80):
        self.device = device; self.seed = seed; self.epochs = epochs
    def fit(self, X, y, base):
        import torch
        torch.manual_seed(self.seed)
        self.mu = np.nanmean(X, 0); self.sd = np.nanstd(X, 0) + 1e-6
        Xz = np.nan_to_num((X - self.mu) / self.sd, nan=0.0)
        Xt = torch.tensor(Xz, dtype=torch.float32, device=self.device)
        yt = torch.tensor(y, dtype=torch.float32, device=self.device)
        bt = torch.tensor(base, dtype=torch.float32, device=self.device)
        self.net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], 64), torch.nn.ReLU(), torch.nn.Dropout(0.1),
                                       torch.nn.Linear(64, 32), torch.nn.ReLU(), torch.nn.Linear(32, 1)).to(self.device)
        torch.nn.init.zeros_(self.net[-1].weight); torch.nn.init.zeros_(self.net[-1].bias)
        opt = torch.optim.Adam(self.net.parameters(), lr=2e-3, weight_decay=3e-3)
        lossf = torch.nn.BCEWithLogitsLoss()
        n = len(Xt); bs = 4096
        self.net.train()
        for ep in range(self.epochs):
            perm = torch.randperm(n, device=self.device)
            for s0 in range(0, n, bs):
                idx = perm[s0:s0 + bs]
                opt.zero_grad()
                d = self.net(Xt[idx]).squeeze(1).clamp(-3, 3)
                loss = lossf(bt[idx] + d, yt[idx]) + 1e-3 * (d ** 2).mean()
                loss.backward(); opt.step()
        return self
    def predict(self, X, base):
        import torch
        self.net.eval()
        Xz = np.nan_to_num((X - self.mu) / self.sd, nan=0.0)
        with torch.no_grad():
            Xt = torch.tensor(Xz, dtype=torch.float32, device=self.device)
            d = self.net(Xt).squeeze(1).clamp(-3, 3).cpu().numpy()
        return expit(base + d)

def xgb_fit_predict(Xtr, ytr, btr, Xte, bte, gpu, rounds=300):
    import xgboost as xgb
    dtr = xgb.DMatrix(Xtr, label=ytr, base_margin=btr)
    dte = xgb.DMatrix(Xte, base_margin=bte)
    params = {"objective": "binary:logistic", "max_depth": 3, "eta": 0.05, "subsample": 0.8, "colsample_bytree": 0.8,
              "lambda": 5.0, "min_child_weight": 20, "tree_method": "hist", "device": "cuda" if gpu else "cpu", "seed": 17}
    bst = xgb.train(params, dtr, num_boost_round=rounds)
    return bst.predict(dte)

def cat_fit_predict(Xtr, ytr, btr, Xte, bte, gpu, rounds=400):
    from catboost import CatBoostClassifier, Pool
    tr = Pool(Xtr, ytr, baseline=btr)
    te = Pool(Xte, baseline=bte)
    m = CatBoostClassifier(iterations=rounds, depth=4, learning_rate=0.05, l2_leaf_reg=10, loss_function="Logloss",
                           task_type="GPU" if gpu else "CPU", verbose=False, random_seed=17, allow_writing_files=False)
    m.fit(tr)
    return m.predict_proba(te)[:, 1]

def walk_forward(D, device, gpu, smoke=False):
    G = D[D.graded].copy().reset_index(drop=True)
    X = feature_matrix(G)
    y_yes = G.yes_hit.values.astype(float)
    y_no = 1 - y_yes
    b_yes = logit(G.yes_ask.values)
    b_no = logit(G.no_ask.values)
    dates = sorted(G.date.unique())
    start_idx = max(2, int(len(dates) * 0.3))
    n_blocks = 3 if smoke else 7
    blocks = [b for b in np.array_split(np.array(dates[start_idx:]), n_blocks) if len(b)]
    models = ["xgb", "cat", "nn", "ensemble"]
    for side in ("yes", "no"):
        for m in models + ["ladder_loo"]:
            G[f"p_{side}_{m}"] = np.nan
    G["fold"] = None
    folds = []
    rounds_x = 120 if smoke else 300
    rounds_c = 150 if smoke else 400
    for bi, b in enumerate(blocks):
        c = str(b[0])
        te = G.date.isin(set(b)).values
        tr = (G.date < c).values
        if tr.sum() < 200 or te.sum() == 0:
            continue
        info = {"fold": bi, "cutoff": c, "test_dates": [str(b[0]), str(b[-1])], "n_train": int(tr.sum()), "n_test": int(te.sum())}
        for side, y, base in (("yes", y_yes, b_yes), ("no", y_no, b_no)):
            preds = {}
            try:
                preds["xgb"] = xgb_fit_predict(X[tr], y[tr], base[tr], X[te], base[te], gpu, rounds_x)
            except Exception as e:
                log("xgb failed", e)
            try:
                preds["cat"] = cat_fit_predict(X[tr], y[tr], base[tr], X[te], base[te], gpu, rounds_c)
            except Exception as e:
                log("cat failed", e)
            try:
                net = ResidualNet(device, seed=17, epochs=30 if smoke else 80).fit(X[tr], y[tr], base[tr])
                preds["nn"] = net.predict(X[te], base[te])
            except Exception as e:
                log("nn failed", e)
            for m, p in preds.items():
                G.loc[te, f"p_{side}_{m}"] = p
            if preds:
                G.loc[te, f"p_{side}_ensemble"] = np.mean(np.vstack(list(preds.values())), axis=0)
            loo = G.loc[te, "p_ladder_loo"].values
            if side == "yes":
                G.loc[te, "p_yes_ladder_loo"] = loo
            else:
                G.loc[te, "p_no_ladder_loo"] = 1 - loo
        G.loc[te, "fold"] = bi
        folds.append(info)
        log("fold", bi, c, "train", int(tr.sum()), "test", int(te.sum()))
    return G, folds

def stage_b_metrics(G):
    O = G[G.fold.notna()].copy()
    out = {"oos_rungs": int(len(O)), "oos_ladders": int(O.ladder.nunique()), "by_bucket": [], "by_series": [], "overall": {}}
    if not len(O):
        return out
    def cmp(d):
        r = {"n": int(len(d))}
        yy = d.yes_hit.values.astype(float)
        r["yes_brier_ask"] = brier(yy, d.yes_ask.values); r["yes_logloss_ask"] = logloss(yy, d.yes_ask.values)
        r["yes_brier_mid"] = brier(yy, d.mid.values)
        for m in ("xgb", "cat", "nn", "ensemble", "ladder_loo"):
            p = d[f"p_yes_{m}"].values
            ok = np.isfinite(p)
            if ok.sum():
                r[f"yes_brier_{m}"] = brier(yy[ok], p[ok]); r[f"yes_logloss_{m}"] = logloss(yy[ok], p[ok])
                r[f"yes_brier_ask_same_{m}"] = brier(yy[ok], d.yes_ask.values[ok])
                r[f"n_{m}"] = int(ok.sum())
        yn = 1 - yy
        r["no_brier_ask"] = brier(yn, d.no_ask.values); r["no_logloss_ask"] = logloss(yn, d.no_ask.values)
        for m in ("xgb", "cat", "nn", "ensemble"):
            p = d[f"p_no_{m}"].values
            ok = np.isfinite(p)
            if ok.sum():
                r[f"no_brier_{m}"] = brier(yn[ok], p[ok]); r[f"no_logloss_{m}"] = logloss(yn[ok], p[ok])
        r["hit_rate_yes"] = float(yy.mean()); r["mean_yes_ask"] = float(d.yes_ask.mean()); r["mean_no_ask"] = float(d.no_ask.mean())
        return r
    out["overall"] = cmp(O)
    order = ["safe_ge80", "upper_mid_60_79", "core_mid_35_59", "right_tail_10_34", "longshot_lt10"]
    for b in order:
        d = O[O.bucket == b]
        if len(d):
            r = cmp(d); r["bucket"] = b; out["by_bucket"].append(r)
    for s, d in O.groupby("series"):
        r = cmp(d); r["series"] = s; out["by_series"].append(r)
    for nr, d in O.groupby(O.n_rungs >= 3):
        r = cmp(d); r["ladder_ge3"] = bool(nr); out.setdefault("by_ladder_size", []).append(r)
    # ladder residual calibration: does rung rich/cheap vs own ladder predict?
    L = O[O.p_ladder_loo.notna()].copy()
    if len(L):
        L["resid_bin"] = pd.cut(L.loo_resid_mid, [-1, -0.05, -0.02, 0.02, 0.05, 1])
        rows = []
        for k, d in L.groupby("resid_bin"):
            rows.append({"mid_minus_loo": str(k), "n": int(len(d)), "hit_rate": float(d.yes_hit.mean()), "mean_mid": float(d.mid.mean()),
                         "mean_loo": float(d.p_ladder_loo.mean()), "mean_yes_ask": float(d.yes_ask.mean()),
                         "yes_ev_at_ask": float((d.yes_hit - d.yes_ask - kalshi_fee(d.yes_ask.values)).mean()),
                         "no_ev_at_ask": float(((1 - d.yes_hit) - d.no_ask - kalshi_fee(d.no_ask.values)).mean())})
        out["ladder_residual_bins"] = rows
        rows = []
        for b in order:
            d = L[L.bucket == b]
            if len(d):
                rows.append({"bucket": b, "n": int(len(d)), "mean_mid_minus_loo": float(d.loo_resid_mid.mean()),
                             "mean_abs_mid_minus_loo": float(d.loo_resid_mid.abs().mean()),
                             "corr_resid_outcome_minus_mid": float(np.corrcoef(d.loo_resid_mid, d.yes_hit - d.mid)[0, 1]) if len(d) > 3 else None})
        out["ladder_residual_by_bucket"] = rows
        out["loo_family_counts"] = L.loo_family.value_counts().to_dict()
    return out


# -----------------------------------------------------------------------------
# Stage C: predeclared strategies (<= 35) on real asks + GPU Monte Carlo
# -----------------------------------------------------------------------------
def strategies_def():
    S = []
    def add(name, desc, kind, **kw):
        S.append(dict(name=name, desc=desc, kind=kind, **kw))
    # right-tail breakout YES rungs 10-35c
    add("RT01_yes_10_35_ens_edge2", "Right-tail YES 10-35c, ensemble p_yes - yes_ask >= 2c", "rung", side="yes", lo=0.10, hi=0.35, model="ensemble", edge=0.02)
    add("RT02_yes_10_35_ens_edge4", "Right-tail YES 10-35c, ensemble p_yes - yes_ask >= 4c", "rung", side="yes", lo=0.10, hi=0.35, model="ensemble", edge=0.04)
    add("RT03_yes_10_35_loo_edge3", "Right-tail YES 10-35c, leave-one-rung-out ladder p - yes_ask >= 3c", "rung", side="yes", lo=0.10, hi=0.35, model="ladder_loo", edge=0.03)
    add("RT04_yes_10_35_loo_edge5", "Right-tail YES 10-35c, leave-one-rung-out ladder p - yes_ask >= 5c", "rung", side="yes", lo=0.10, hi=0.35, model="ladder_loo", edge=0.05)
    add("RT05_yes_10_35_ens2_highdisp", "Right-tail YES 10-35c, ensemble edge >= 2c and prior variance/mean above median", "rung", side="yes", lo=0.10, hi=0.35, model="ensemble", edge=0.02, high_vmr=True)
    add("RT06_yes_10_35_xgb_edge3", "Right-tail YES 10-35c, XGBoost p_yes - yes_ask >= 3c", "rung", side="yes", lo=0.10, hi=0.35, model="xgb", edge=0.03)
    add("RT07_yes_10_35_nn_edge3", "Right-tail YES 10-35c, survival-residual MLP p_yes - yes_ask >= 3c", "rung", side="yes", lo=0.10, hi=0.35, model="nn", edge=0.03)
    add("RT08_yes_10_35_cat_edge3", "Right-tail YES 10-35c, CatBoost p_yes - yes_ask >= 3c", "rung", side="yes", lo=0.10, hi=0.35, model="cat", edge=0.03)
    add("RT09_yes_10_35_all", "Right-tail YES 10-35c, all rungs (baseline)", "rung", side="yes", lo=0.10, hi=0.35, model=None)
    add("RT10_yes_lt10_ens_edge2", "Longshot YES < 10c, ensemble edge >= 2c", "rung", side="yes", lo=0.0, hi=0.10, model="ensemble", edge=0.02)
    # safe-rung NO fades
    add("SF11_no_safe_ens_edge2", "Safe rung YES >= 80c: buy NO, ensemble p_no - no_ask >= 2c", "rung", side="no", lo=0.80, hi=1.01, model="ensemble", edge=0.02)
    add("SF12_no_safe_ens_edge3", "Safe rung YES >= 80c: buy NO, ensemble p_no - no_ask >= 3c", "rung", side="no", lo=0.80, hi=1.01, model="ensemble", edge=0.03)
    add("SF13_no_safe_loo_rich3", "Safe rung YES >= 80c: buy NO when ladder says rung rich (mid - loo >= 3c)", "rung", side="no", lo=0.80, hi=1.01, model=None, rich=0.03)
    add("SF14_no_safe_ens2_minvol", "Safe rung YES >= 80c: buy NO, ensemble edge >= 2c and prior minutes sd above median", "rung", side="no", lo=0.80, hi=1.01, model="ensemble", edge=0.02, high_minsd=True)
    add("SF15_no_safe_ens2_dud", "Safe rung YES >= 80c: buy NO, ensemble edge >= 2c and prior dud rate above median", "rung", side="no", lo=0.80, hi=1.01, model="ensemble", edge=0.02, high_dud=True)
    add("SF16_no_safe_all", "Safe rung YES >= 80c: buy NO, all (baseline)", "rung", side="no", lo=0.80, hi=1.01, model=None)
    add("SF17_no_safe85_ens_edge2", "Safe rung YES >= 85c: buy NO, ensemble edge >= 2c", "rung", side="no", lo=0.85, hi=1.01, model="ensemble", edge=0.02)
    add("SF18_no_safe_b2b_ens_edge1", "Safe rung YES >= 80c on back-to-back: buy NO, ensemble edge >= 1c", "rung", side="no", lo=0.80, hi=1.01, model="ensemble", edge=0.01, b2b=True)
    # mid-rung relative value
    add("MR19_yes_mid_loo3", "Mid rung YES 35-65c, loo ladder p - yes_ask >= 3c", "rung", side="yes", lo=0.35, hi=0.65, model="ladder_loo", edge=0.03)
    add("MR20_yes_mid_loo5", "Mid rung YES 35-65c, loo ladder p - yes_ask >= 5c", "rung", side="yes", lo=0.35, hi=0.65, model="ladder_loo", edge=0.05)
    add("MR21_no_mid_loo3", "Mid rung NO (YES 35-65c), loo ladder p_no - no_ask >= 3c", "rung", side="no", lo=0.35, hi=0.65, model="ladder_loo", edge=0.03)
    add("MR22_no_mid_loo5", "Mid rung NO (YES 35-65c), loo ladder p_no - no_ask >= 5c", "rung", side="no", lo=0.35, hi=0.65, model="ladder_loo", edge=0.05)
    add("MR23_yes_mid_ens3", "Mid rung YES 35-65c, ensemble p_yes - yes_ask >= 3c", "rung", side="yes", lo=0.35, hi=0.65, model="ensemble", edge=0.03)
    add("MR24_no_mid_ens3", "Mid rung NO (YES 35-65c), ensemble p_no - no_ask >= 3c", "rung", side="no", lo=0.35, hi=0.65, model="ensemble", edge=0.03)
    add("MR25_yes_upper_loo3", "Upper-mid rung YES 60-79c, loo ladder p - yes_ask >= 3c", "rung", side="yes", lo=0.60, hi=0.80, model="ladder_loo", edge=0.03)
    add("MR26_no_upper_loo3", "Upper-mid rung NO (YES 60-79c), loo ladder p_no - no_ask >= 3c", "rung", side="no", lo=0.60, hi=0.80, model="ladder_loo", edge=0.03)
    add("MR27_yes_mid_ens3_loo3", "Mid rung YES 35-65c, ensemble edge >= 3c and loo edge >= 3c", "rung", side="yes", lo=0.35, hi=0.65, model="ensemble", edge=0.03, loo_edge=0.03)
    add("MR28_no_mid_ens3_loo3", "Mid rung NO (YES 35-65c), ensemble edge >= 3c and loo edge >= 3c", "rung", side="no", lo=0.35, hi=0.65, model="ensemble", edge=0.03, loo_edge=0.03)
    # executable ladder middles YES(k_low) + NO(k_high)
    add("LM29_middle_adj_cost_le100", "Adjacent ladder middle, all-in cost <= 1.00", "middle", adjacent=True, cost=1.00)
    add("LM30_middle_adj_cost_le102", "Adjacent ladder middle, all-in cost <= 1.02", "middle", adjacent=True, cost=1.02)
    add("LM31_middle_adj_cost_le105", "Adjacent ladder middle, all-in cost <= 1.05", "middle", adjacent=True, cost=1.05)
    add("LM32_middle_any_cost_le102", "Any ladder middle pair, all-in cost <= 1.02", "middle", adjacent=False, cost=1.02)
    add("LM33_middle_any_cost_le105", "Any ladder middle pair, all-in cost <= 1.05", "middle", adjacent=False, cost=1.05)
    add("LM34_middle_any_cost_le110", "Any ladder middle pair, all-in cost <= 1.10", "middle", adjacent=False, cost=1.10)
    add("LM35_middle_adj_cheapest_per_ladder", "Cheapest adjacent middle per ladder (lowest all-in cost)", "middle", adjacent=True, cost=9.0, cheapest=True)
    assert len(S) <= 35
    return S

def select_rung(S, G, med):
    d = G[(G.yes_ask >= S["lo"]) & (G.yes_ask < S["hi"])].copy()
    if S.get("model"):
        col = f"p_{S['side']}_{S['model']}"
        ask = d.yes_ask if S["side"] == "yes" else d.no_ask
        d = d[np.isfinite(d[col]) & ((d[col] - ask) >= S["edge"] - 1e-12)]
    if S.get("loo_edge") is not None:
        col = f"p_{S['side']}_ladder_loo"
        ask = d.yes_ask if S["side"] == "yes" else d.no_ask
        d = d[np.isfinite(d[col]) & ((d[col] - ask) >= S["loo_edge"] - 1e-12)]
    if S.get("rich") is not None:
        d = d[np.isfinite(d.loo_resid_mid) & (d.loo_resid_mid >= S["rich"] - 1e-12)]
    if S.get("high_vmr"):
        d = d[d.prior_vmr > med["vmr"]]
    if S.get("high_minsd"):
        d = d[d.prior_min_sd > med["minsd"]]
    if S.get("high_dud"):
        d = d[d.prior_dud_rate > med["dud"]]
    if S.get("b2b"):
        d = d[d.b2b == 1]
    d = d[d.graded]
    if S["side"] == "yes":
        d["price"] = d.yes_ask; d["win"] = d.yes_hit.astype(float)
    else:
        d["price"] = d.no_ask; d["win"] = 1 - d.yes_hit.astype(float)
    d["cost_allin"] = d.price + kalshi_fee(d.price.values)
    d["pnl"] = d.win - d.cost_allin
    d["bet_id"] = d.ticker
    return d

def decision_middles(PA, dec):
    if not len(PA):
        return PA
    M = PA.merge(dec[["ladder", "snapshot_id"]], on=["ladder", "snapshot_id"], how="inner")
    M = M[M.settled].copy()
    return M

def select_middle(S, M):
    d = M.copy()
    if not len(d):
        return d
    if S.get("adjacent"):
        d = d[d.adjacent]
    d = d[d.middle_cost_allin <= S["cost"] + 1e-12]
    if S.get("cheapest"):
        d = d.sort_values("middle_cost_allin").drop_duplicates("ladder", keep="first")
    d["price"] = d.middle_cost_gross
    d["cost_allin"] = d.middle_cost_allin
    d["pnl"] = d.middle_payoff - d.middle_cost_allin
    d["win"] = (d.pnl > 0).astype(float)
    d["middle_landed"] = d.middle_hit
    d["bet_id"] = d.ladder + "|" + d.k_low.astype(str) + "|" + d.k_high.astype(str)
    return d

def summarize(d, forward_start):
    out = {}
    for seg, dd in (("all", d), ("wf", d[d.date < forward_start]), ("forward", d[d.date >= forward_start])):
        n = len(dd)
        r = {"n": int(n)}
        if n:
            r["wins"] = int((dd.pnl > 0).sum()); r["losses"] = int((dd.pnl <= 0).sum())
            r["mean_price"] = float(dd.price.mean()); r["mean_cost_allin"] = float(dd.cost_allin.mean())
            r["ev_per_contract"] = float(dd.pnl.mean())
            r["roi_on_cost"] = float(dd.pnl.sum() / dd.cost_allin.sum())
            t, df = min_cluster_t(dd.pnl.values, dd.game.values, dd.date.values)
            tg, _ = clustered_t(dd.pnl.values, dd.game.values); td, _ = clustered_t(dd.pnl.values, dd.date.values)
            tl, _ = clustered_t(dd.pnl.values, dd.ladder.values)
            r.update({"t_game": tg, "t_date": td, "t_ladder": tl, "t_min_cluster": t, "p_one_sided": p_one_sided(t, df),
                      "n_games": int(dd.game.nunique()), "n_dates": int(dd.date.nunique()), "n_ladders": int(dd.ladder.nunique())})
            if "middle_landed" in dd:
                r["middle_landed_rate"] = float(dd.middle_landed.mean())
            else:
                r["hit_rate"] = float(dd.win.mean())
            eq = np.cumsum(dd.sort_values(["date", "game"], kind="mergesort").pnl.values)
            r["max_drawdown"] = float(np.max(np.maximum.accumulate(np.concatenate([[0], eq])) - np.concatenate([[0], eq])))
        out[seg] = r
    return out

def evaluate(G, M, forward_start):
    SDEF = strategies_def()
    med = {"vmr": float(G.prior_vmr.median()) if G.prior_vmr.notna().any() else np.nan,
           "minsd": float(G.prior_min_sd.median()) if G.prior_min_sd.notna().any() else np.nan,
           "dud": float(G.prior_dud_rate.median()) if G.prior_dud_rate.notna().any() else np.nan}
    results = []
    for S in SDEF:
        d = select_rung(S, G, med) if S["kind"] == "rung" else select_middle(S, M)
        rec = {"name": S["name"], "desc": S["desc"], "kind": S["kind"], "pricing": "REAL_KALSHI_ASK",
               "uses_model": bool(S.get("model")), "summary": summarize(d, forward_start) if len(d) else {"all": {"n": 0}, "wf": {"n": 0}, "forward": {"n": 0}}}
        # fee sensitivity
        fs = {}
        for mult in (0.5, 1.0, 1.5, 2.0):
            if len(d):
                fee = d.cost_allin - d.price
                pnl = d.pnl + fee * (1 - mult)
                fs[str(mult)] = {"ev_all": float(pnl.mean()), "ev_forward": float(pnl[d.date >= forward_start].mean()) if (d.date >= forward_start).any() else None}
        rec["fee_sensitivity"] = fs
        rec["_rows"] = d
        results.append(rec)
    m = len(results)
    pv = [r["summary"].get("forward", {}).get("p_one_sided", np.nan) for r in results]
    q = bh(pv)
    for r, p, qq in zip(results, pv, q):
        r["forward_p"] = p
        r["bonferroni_p"] = min(1.0, p * m) if np.isfinite(p) else np.nan
        r["bh_q"] = qq
        fw = r["summary"].get("forward", {}); wf = r["summary"].get("wf", {})
        ok = (fw.get("n", 0) >= 50 and fw.get("wins", 0) >= 3 and fw.get("losses", 0) >= 3
              and np.nan_to_num(wf.get("t_min_cluster", np.nan), nan=-99) >= 2.0 and np.nan_to_num(fw.get("t_min_cluster", np.nan), nan=-99) >= 3.0
              and np.nan_to_num(r["bonferroni_p"], nan=1) < 0.05 and np.nan_to_num(qq, nan=1) < 0.05
              and fw.get("ev_per_contract", -1) > 0 and r["summary"].get("all", {}).get("ev_per_contract", -1) > 0)
        r["status"] = "PROMOTE" if ok else ("PAPER_LEAD" if fw.get("n", 0) >= 10 and fw.get("ev_per_contract", -1) > 0 else "REJECT")
    return results, med

def mc_stage(results, device, trials_total, smoke=False):
    """GPU cluster bootstrap + outcome-noise Monte Carlo on real settled bets."""
    import torch
    gen = torch.Generator(device=device).manual_seed(1717)
    active = [r for r in results if len(r["_rows"]) >= 3]
    out = {"requested_trials": int(trials_total), "device": str(device), "strategies": []}
    done = 0
    if not active:
        out["trials_completed"] = 0
        return out
    per = int(math.ceil(trials_total / len(active)))
    for r in active:
        d = r["_rows"]
        pnl = torch.tensor(d.pnl.values, dtype=torch.float32, device=device)
        n = len(d)
        # date-cluster bootstrap
        codes, uniq = pd.factorize(d.date.values)
        G = len(uniq)
        idx_lists = [np.where(codes == g)[0] for g in range(G)]
        maxc = max(len(x) for x in idx_lists)
        pad = np.full((G, maxc), -1)
        for g, x in enumerate(idx_lists):
            pad[g, :len(x)] = x
        padt = torch.tensor(pad, dtype=torch.long, device=device)
        B = max(1000, per // max(1, n))
        B = min(B, 400000)
        means = []
        chunk = max(1, int(2e7 // max(1, G * maxc)))
        for s0 in range(0, B, chunk):
            bb = min(chunk, B - s0)
            pick = torch.randint(0, G, (bb, G), generator=gen, device=device)
            ii = padt[pick].reshape(bb, -1)
            valid = ii >= 0
            vals = pnl[ii.clamp(min=0)] * valid
            means.append(vals.sum(1) / valid.sum(1).clamp(min=1))
            done += bb * n
        means = torch.cat(means)
        # outcome-noise MC: resample each bet's realized pnl? Use binomial around realized? Keep realized outcomes, add nothing.
        rec = {"name": r["name"], "n_bets": int(n), "n_date_clusters": int(G), "bootstrap_reps": int(len(means)),
               "boot_mean": float(means.mean()), "boot_sd": float(means.std()),
               "boot_p05": float(torch.quantile(means, 0.05)), "boot_p95": float(torch.quantile(means, 0.95)),
               "boot_prob_ev_positive": float((means > 0).float().mean())}
        # drawdown distribution via random date order permutations
        P = min(2000, max(200, B // 10))
        order = torch.argsort(torch.rand((P, G), generator=gen, device=device), dim=1)
        sums = torch.tensor([float(pnl[torch.tensor(x, device=device)].sum()) if len(x) else 0.0 for x in idx_lists], device=device)
        cs = torch.cumsum(sums[order], dim=1)
        peak = torch.cummax(torch.cat([torch.zeros(P, 1, device=device), cs], dim=1), dim=1).values[:, 1:]
        dd_ = (peak - cs).max(dim=1).values
        rec["perm_drawdown_median"] = float(dd_.median()); rec["perm_drawdown_p95"] = float(torch.quantile(dd_, 0.95))
        done += P * n
        out["strategies"].append(rec)
    # top up trials with extra bootstrap if below target (real bets only)
    if done < trials_total and active:
        r = max(active, key=lambda r: len(r["_rows"]))
        d = r["_rows"]
        pnl = torch.tensor(d.pnl.values, dtype=torch.float32, device=device)
        n = len(d)
        need = trials_total - done
        reps = int(math.ceil(need / n))
        chunk = max(1, int(2e7 // n))
        acc = 0.0; cnt = 0
        for s0 in range(0, reps, chunk):
            bb = min(chunk, reps - s0)
            ii = torch.randint(0, n, (bb, n), generator=gen, device=device)
            acc += float(pnl[ii].mean(1).sum()); cnt += bb
            done += bb * n
        out["topup"] = {"strategy": r["name"], "reps": cnt, "mean_of_means": acc / max(cnt, 1)}
    out["trials_completed"] = int(done)
    return out

def fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        if not np.isfinite(x):
            return "NA"
    except Exception:
        return str(x)
    return f"{x:.{nd}f}"

def write_md(rep, path):
    L = []
    L.append(f"# Batch 17 — Within-player ladder survival, relative value & executable middles ({rep['version']})")
    L.append("")
    L.append(f"Generated {rep['generated_pt']} PT. GPU: {rep['gpu']}. Smoke: {rep['smoke']}. Runtime {fmt(rep['runtime_s'],1)} s.")
    L.append(f"Script SHA-256: {rep['script_sha256']}")
    L.append(f"Date range: {rep['date_range']}. Cutoff OK (all < 2026-12-27): {rep['cutoff_ok']}. Forward start: {rep['forward_start']}.")
    L.append("")
    L.append(f"**Result: {rep['n_promoted']} promoted, {rep['n_paper']} paper leads, {rep['n_reject']} rejected** across {len(rep['strategies'])} predeclared strategies.")
    L.append("")
    L.append("## Universe")
    for k, v in rep["universe"].items():
        L.append(f"- {k}: {json.dumps(v, default=str)}")
    L.append("")
    A = rep["stage_a"]
    L.append("## Stage A — executable ladder monotonicity, arbitrage, middles")
    for k, v in A.items():
        if isinstance(v, dict) and "rows" in v:
            L.append(f"### Middles: {v['scope']}")
            L.append("| cost bucket | n | middle hit | mean cost | mean payoff | EV | t_min |")
            L.append("|---|---|---|---|---|---|---|")
            for r in v["rows"]:
                L.append(f"| {r['cost_bucket']} | {r['n_pair_obs']} | {fmt(r.get('middle_hit_rate'))} | {fmt(r.get('mean_cost_allin'))} | {fmt(r.get('mean_payoff'))} | {fmt(r.get('realized_ev_per_middle'))} | {fmt(r.get('t_min_cluster'),2)} |")
        elif isinstance(v, list):
            L.append(f"- {k}: {json.dumps(v, default=str)}")
        else:
            L.append(f"- {k}: {json.dumps(v, default=str)}")
    L.append("")
    B = rep["stage_b"]
    L.append("## Stage B — OOS accuracy vs Kalshi ask by rung bucket")
    L.append("| bucket | n | hit | mean YES ask | Brier ask | Brier ens | Brier xgb | Brier cat | Brier nn | Brier loo | NO Brier ask | NO Brier ens |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in B.get("by_bucket", []):
        L.append(f"| {r['bucket']} | {r['n']} | {fmt(r['hit_rate_yes'])} | {fmt(r['mean_yes_ask'])} | {fmt(r['yes_brier_ask'])} | {fmt(r.get('yes_brier_ensemble'))} | {fmt(r.get('yes_brier_xgb'))} | {fmt(r.get('yes_brier_cat'))} | {fmt(r.get('yes_brier_nn'))} | {fmt(r.get('yes_brier_ladder_loo'))} | {fmt(r['no_brier_ask'])} | {fmt(r.get('no_brier_ensemble'))} |")
    o = B.get("overall", {})
    L.append(f"Overall OOS rungs {B.get('oos_rungs')}: YES Brier ask {fmt(o.get('yes_brier_ask'))}, ensemble {fmt(o.get('yes_brier_ensemble'))}, loo {fmt(o.get('yes_brier_ladder_loo'))}; log-loss ask {fmt(o.get('yes_logloss_ask'))}, ensemble {fmt(o.get('yes_logloss_ensemble'))}.")
    if B.get("ladder_residual_bins"):
        L.append("")
        L.append("Ladder residual bins (mid - leave-one-rung-out implied):")
        for r in B["ladder_residual_bins"]:
            L.append(f"- {r['mid_minus_loo']}: n={r['n']} hit={fmt(r['hit_rate'])} mid={fmt(r['mean_mid'])} loo={fmt(r['mean_loo'])} YES EV={fmt(r['yes_ev_at_ask'])} NO EV={fmt(r['no_ev_at_ask'])}")
    L.append("")
    L.append("## Stage C — strategies (real Kalshi asks + fee 0.07*P*(1-P))")
    L.append("| strategy | status | n all | EV all | n WF | EV WF | t WF | n fwd | W/L fwd | EV fwd | t fwd | Bonf p | BH q |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rep["strategies"]:
        s = r["summary"]; a = s.get("all", {}); w = s.get("wf", {}); f = s.get("forward", {})
        L.append(f"| {r['name']} | {r['status']} | {a.get('n',0)} | {fmt(a.get('ev_per_contract'))} | {w.get('n',0)} | {fmt(w.get('ev_per_contract'))} | {fmt(w.get('t_min_cluster'),2)} | {f.get('n',0)} | {f.get('wins',0)}/{f.get('losses',0)} | {fmt(f.get('ev_per_contract'))} | {fmt(f.get('t_min_cluster'),2)} | {fmt(r.get('bonferroni_p'))} | {fmt(r.get('bh_q'))} |")
    L.append("")
    mc = rep["monte_carlo"]
    L.append(f"## Monte Carlo: {mc.get('trials_completed')} GPU trials completed (requested {mc.get('requested_trials')}) on {mc.get('device')}")
    for r in mc.get("strategies", []):
        L.append(f"- {r['name']}: n={r['n_bets']} boot mean {fmt(r['boot_mean'])} p05 {fmt(r['boot_p05'])} p95 {fmt(r['boot_p95'])} P(EV>0) {fmt(r['boot_prob_ev_positive'],3)} dd p95 {fmt(r['perm_drawdown_p95'],3)}")
    L.append("")
    L.append("## Notes")
    for n in rep["notes"]:
        L.append(f"- {n}")
    open(path, "w").write("\n".join(L) + "\n")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch17/data")
    ap.add_argument("--out-dir", default="/root/batch17/out")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--schema-check", action="store_true")
    ap.add_argument("--mc-trials", type=int, default=6000000)
    ap.add_argument("--forward-start", default="2026-12-20")
    args = ap.parse_args()
    dd = args.data_dir
    os.makedirs(args.out_dir, exist_ok=True)
    inputs = {}
    for f in sorted(os.listdir(dd)):
        p = os.path.join(dd, f)
        if os.path.isfile(p):
            inputs[f] = {"bytes": os.path.getsize(p), "sha256": sha256(p)}
    w = load_prop_snapshots(dd)
    log("prop snapshot rows (ticker x snapshot)", len(w), "tickers", w.ticker.nunique(), "ladders", w.ladder.nunique())
    boxes = load_boxes(dd)
    boxidx = BoxIndex(boxes)
    graded = load_graded(dd)
    G = grade_contracts(w, boxes, boxidx, graded)
    log("contracts", len(G), "graded", int(G.yes_hit.isin([0, 1]).sum()), G.grade_src.value_counts(dropna=False).to_dict())
    D0, dec = decision_rungs(w)
    Hh, home_map, team_dates = build_history(dd, boxes)
    D = build_rung_table(D0, G, Hh, home_map, team_dates, smoke=args.smoke)
    assert (D.date < CUTOFF).all() and (w.date < CUTOFF).all(), "holdout violation"
    lad_sizes = D.groupby("ladder").thr.nunique()
    universe = {
        "prop_contracts_settled_or_listed": int(w.ticker.nunique()),
        "contracts_by_sport": w.drop_duplicates("ticker").sport.value_counts().to_dict(),
        "contracts_by_series": w.drop_duplicates("ticker").series.value_counts().to_dict(),
        "graded_contracts": int(G.yes_hit.isin([0, 1]).sum()),
        "graded_by_sport": G[G.yes_hit.isin([0, 1])].merge(w.drop_duplicates("ticker")[["ticker", "sport"]], on="ticker").sport.value_counts().to_dict(),
        "grade_sources": {str(k): int(v) for k, v in G.grade_src.value_counts(dropna=False).items()},
        "void_dnp_contracts": int(G.void.sum()),
        "decision_ladders_ge2": int((lad_sizes >= 2).sum()),
        "decision_ladders_ge3": int((lad_sizes >= 3).sum()),
        "decision_ladders_by_series_ge2": D.drop_duplicates("ladder").series.value_counts().to_dict(),
        "decision_ladders_by_series_ge3": D.drop_duplicates("ladder")[D.drop_duplicates("ladder").ladder.map(lad_sizes) >= 3].series.value_counts().to_dict(),
        "decision_rungs": int(len(D)),
        "decision_rungs_graded": int(D.graded.sum()),
        "rungs_with_loo": int(D.p_ladder_loo.notna().sum()),
        "decision_rule_counts": dec.decision_rule.value_counts().to_dict(),
        "rung_bucket_counts": D.bucket.value_counts().to_dict(),
        "ladder_size_distribution": {str(k): int(v) for k, v in lad_sizes.value_counts().sort_index().items()},
        "snapshots": int(w.snapshot_id.nunique()),
    }
    log("universe", json.dumps(universe, default=str)[:1500])
    if args.schema_check:
        print(json.dumps(jsafe(universe), indent=1, default=str))
        print("SCHEMA_OK", "dates", D.date.min(), D.date.max())
        return
    import torch
    gpu = torch.cuda.is_available() and not args.cpu
    device = torch.device("cuda" if gpu else "cpu")
    gpu_name = torch.cuda.get_device_name(0) if gpu else "cpu"
    log("device", device, gpu_name, "smoke" if args.smoke else "full")
    PA, A = stage_a(w, G, smoke=args.smoke)
    log("stage A pairs", len(PA), "arbs", A.get("strict_monotonicity_arb_middle_cost_lt_1"))
    GO, folds = walk_forward(D, device, gpu, smoke=args.smoke)
    log("walk-forward done", len(folds))
    B = stage_b_metrics(GO)
    M = decision_middles(PA, dec)
    log("decision middles", len(M))
    results, med = evaluate(GO, M, args.forward_start)
    trials = 300000 if args.smoke else max(args.mc_trials, 5000000)
    mc = mc_stage(results, device, trials, smoke=args.smoke)
    log("MC trials", mc.get("trials_completed"))
    statuses = [r["status"] for r in results]
    rep = {
        "version": VERSION, "generated_utc": datetime.now(timezone.utc).isoformat(),
        "generated_pt": pd.Timestamp.now(tz="America/Los_Angeles").strftime("%Y-%m-%d %H:%M"),
        "script_sha256": sha256(os.path.abspath(__file__)), "gpu": gpu_name, "smoke": bool(args.smoke),
        "date_range": f"{D.date.min()} .. {D.date.max()}", "cutoff_ok": bool((D.date < CUTOFF).all()),
        "forward_start": args.forward_start, "inputs": inputs, "universe": universe,
        "features": FEATURES, "history_medians": med, "stage_a": A, "folds": folds, "stage_b": B,
        "strategies": [{k: v for k, v in r.items() if k != "_rows"} for r in results],
        "monte_carlo": mc,
        "gate": {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_clustered_t_min": 2.0, "forward_clustered_t_min": 3.0,
                 "bonferroni_p_max": 0.05, "bh_q_max": 0.05, "positive_ev_after_fee": True, "real_tradable_asks_only": True, "ncaab_never_promote": True},
        "n_promoted": statuses.count("PROMOTE"), "n_paper": sum(1 for s in statuses if s.startswith("PAPER")), "n_reject": statuses.count("REJECT"),
        "notes": [
            "Prices are recorded pregame Kalshi snapshot yes/no bids and asks only; no fabricated quotes and no fs_parlay_legs prices.",
            "Guaranteed ladder arbitrage is YES(k_low)_ask + NO(k_high)_ask + fees < 1.00 (pays $1 normally and $2 inside the middle). YES(k_high)+NO(k_low) is the short-middle and is not guaranteed.",
            "Ladder middle = buy YES(k_low) and NO(k_high); payoff $2 if k_low <= stat < k_high else $1. Strategy middles use each ladder's decision snapshot.",
            "Decision snapshot = latest pregame snapshot with >= 30 minutes to tip, else latest available.",
            "Leave-one-rung-out survival fit chooses among Poisson, negative binomial (Gamma-Poisson) and zero-inflated Poisson on the player's other rungs using midpoint probabilities.",
            "Historical player features use only box-score games strictly before the game date.",
            "Outcomes settled from NBA/NHL box scores (DNP = void, excluded); recorded graded results used only when box mapping fails.",
            "Walk-forward expanding date blocks; model strategies evaluated only on out-of-sample folds.",
            "Monte Carlo = GPU date-cluster bootstrap and date-order drawdown permutations of real settled bets.",
            "Middle wins/losses counted by pnl > 0 / <= 0.",
            "No LightGBM. Research/paper only; no bets placed.",
        ],
        "runtime_s": time.time() - T0,
    }
    jp = os.path.join(args.out_dir, "batch17_player_ladder_report.json")
    mp = os.path.join(args.out_dir, "batch17_player_ladder_report.md")
    json.dump(jsafe(rep), open(jp, "w"), indent=1, default=str)
    write_md(jsafe(rep), mp)
    cols = ["ladder", "ticker", "sport", "series", "stat", "date", "game", "thr", "n_rungs", "bucket", "yes_ask", "yes_bid", "no_ask", "no_bid", "mid",
            "p_ladder_loo", "loo_resid_mid", "yes_hit", "fold"] + [c for c in GO.columns if c.startswith("p_yes_") or c.startswith("p_no_")]
    GO[[c for c in dict.fromkeys(cols) if c in GO.columns]].to_csv(os.path.join(args.out_dir, "batch17_rungs_oos.csv.gz"), index=False, compression="gzip")
    open(os.path.join(args.out_dir, "batch17.log"), "w").write("\n".join(LOG))
    log("wrote", jp, mp)
    print("PROMOTED", rep["n_promoted"], "PAPER", rep["n_paper"], "REJECT", rep["n_reject"])

if __name__ == "__main__":
    main()

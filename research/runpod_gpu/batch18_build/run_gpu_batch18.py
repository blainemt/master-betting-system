#!/usr/bin/env python3
"""batch18_v1 - Teammate usage spillover, schedule/fatigue asymmetry & orthogonal signal-stack study.
Research / paper only. Core-6 sports (NCAAB shadow-only). All dates strictly < 2026-12-27.
Prices are real recorded pregame Kalshi snapshot bids/asks only; no fs_parlay_legs prices. No LightGBM.
"""

import argparse, hashlib, itertools, json, math, os, re, sys, time, unicodedata, warnings
from datetime import datetime, timezone
import numpy as np
import pandas as pd
warnings.filterwarnings("ignore")

VERSION = "batch18_v1"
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
        self.snaps = pd.DatetimeIndex(sorted(r.ts.unique())).tz_convert("UTC")
        self.by_snap = {ts: g for ts, g in r.groupby("ts")}
        self.info = {"injury_rows": int(len(r)), "injury_snapshots": int(len(self.snaps)),
                     "injury_ts_min": str(r.ts.min()), "injury_ts_max": str(r.ts.max()),
                     "status_counts": {str(k): int(v) for k, v in r.status.value_counts().items()},
                     "unmapped_team_rows": int(r.team_k.isna().sum())}

    def as_of(self, ts, max_age_h=36.0):
        """Latest injury snapshot strictly before ts. Returns (snap_ts, {team: {pid: status}}) or (None, None)."""
        if not self.ok or pd.isna(ts):
            return None, None
        tq = pd.Timestamp(ts)
        tq = tq.tz_localize("UTC") if tq.tzinfo is None else tq.tz_convert("UTC")
        i = int(np.searchsorted(self.snaps.as_unit("ns").astype("int64"), tq.value, side="left")) - 1
        if i < 0:
            return None, None
        st = pd.Timestamp(self.snaps[i]).tz_convert("UTC")
        if (pd.Timestamp(ts) - st).total_seconds() > max_age_h * 3600:
            return st, None
        g = self.by_snap[self.snaps[i]]
        out = {}
        for r in g.itertuples(index=False):
            out.setdefault(r.team_k, {})[r.pid] = str(r.status)
        return st, out

# =============================================================================
# Feature assembly per decision contract
# =============================================================================
def home_away_from_event(sp, teams, team):
    a, b = split_teams(teams, sp)
    if a is None or team is None:
        return None, None, None
    # Kalshi event team order is AWAY then HOME (verified against game logs below)
    return a, b, None

def verify_event_order(D, sched):
    res = {}
    for sp in ("NBA", "NHL", "NFL"):
        ok = 0; rev = 0
        for ev, g in D[D.sport == sp].drop_duplicates("ev").groupby("ev"):
            d = g.date.iloc[0]; teams = g.teams.iloc[0]
            a, b = split_teams(teams, sp)
            if a is None:
                continue
            gb = sched.get((sp, b))
            if gb is None:
                continue
            cur = gb[gb.date == d]
            if not len(cur):
                continue
            if int(cur.home.iloc[0]) == 1: ok += 1
            else: rev += 1
        res[sp] = {"second_team_is_home": ok, "second_team_is_away": rev}
    return res

def add_features(D, dd, boxes, cov):
    sched = build_team_schedule(dd)
    cov["event_order_check"] = verify_event_order(D, sched)
    P = build_player_hist(boxes)
    IR = InjuryReports(dd)
    cov["injury_reports"] = getattr(IR, "info", {"available": False})
    feats = []
    cache_team = {}; cache_abs = {}; cache_use = {}; cache_inj = {}
    for r in D.itertuples(index=False):
        sp = r.sport; date = r.date
        f = {}
        a, b = split_teams(r.teams, sp) if sp in PRO_TEAMS else (None, None)
        away_team, home_team = a, b
        # subject team
        if r.kind == "prop":
            team = r.pteam if isinstance(r.pteam, str) else r.sel_team
        elif r.kind == "total":
            team = home_team
        else:
            team = r.sel_team
        opp = None
        if team is not None and away_team is not None:
            opp = home_team if team == away_team else (away_team if team == home_team else None)
        f["subj_team"] = team; f["opp_team"] = opp
        f["away_team_ev"] = away_team; f["home_team_ev"] = home_team
        if sp in ("NBA", "NHL", "NFL") and team is not None and opp is not None:
            k = (sp, team, opp, date)
            if k not in cache_team:
                cache_team[k] = team_sched_feats(sched, sp, team, opp, date)
            f.update(cache_team[k])
            if r.kind == "total":
                # totals: both teams; expose home/away specific fatigue
                kh = (sp, home_team, away_team, date); ka = (sp, away_team, home_team, date)
                if kh not in cache_team: cache_team[kh] = team_sched_feats(sched, sp, home_team, away_team, date)
                if ka not in cache_team: cache_team[ka] = team_sched_feats(sched, sp, away_team, home_team, date)
                fh, fa = cache_team[kh], cache_team[ka]
                f["home_is_b2b"] = fh.get("is_b2b"); f["away_is_b2b"] = fa.get("is_b2b")
                f["both_b2b"] = int(fh.get("is_b2b", 0) == 1 and fa.get("is_b2b", 0) == 1) if ("is_b2b" in fh and "is_b2b" in fa) else np.nan
                f["any_b2b"] = int(fh.get("is_b2b", 0) == 1 or fa.get("is_b2b", 0) == 1) if ("is_b2b" in fh and "is_b2b" in fa) else np.nan
                f["either_3in4"] = int(fh.get("three_in_four", 0) == 1 or fa.get("three_in_four", 0) == 1) if "three_in_four" in fh else np.nan
                f["away_road_trip_len"] = fa.get("away_streak_len")
        # player workload
        if r.kind == "prop" and sp in ("NBA", "NHL") and r.pid is not None:
            f.update(player_workload(P, sp, r.pid, date))
        # spillover: prior-game absence proxy + pregame injury report
        if sp in ("NBA", "NHL") and team is not None and r.kind in ("prop", "moneyline", "spread", "team_total", "total"):
            teams_for_spill = [team] if r.kind != "total" else [home_team, away_team]
            agg = {"absent_last1_usage": 0.0, "absent_last2_usage": 0.0, "absent_last1_n": 0, "top2_absent_last1": 0,
                   "inj_report_available": 0, "inj_out_usage": 0.0, "inj_dtd_usage": 0.0, "inj_out_n": 0, "top2_out_pregame": 0,
                   "top2_dtd_pregame": 0, "inj_out_usage_opp": 0.0, "top2_out_opp": 0, "self_listed_status": None}
            avail_any = False
            inj_ts, inj = (None, None)
            if sp == "NBA":
                kk = r.snap_ts
                if kk not in cache_inj:
                    cache_inj[kk] = IR.as_of(kk)
                inj_ts, inj = cache_inj[kk]
            for ti, tm in enumerate(teams_for_spill):
                if tm is None:
                    continue
                ka = (sp, tm, date)
                if ka not in cache_abs:
                    cache_abs[ka] = absence_flags(P, sp, tm, date)[0]
                if ka not in cache_use:
                    cache_use[ka] = usage_table(P, sp, tm, date)
                absf = cache_abs[ka]; U = cache_use[ka]
                if not len(U):
                    continue
                tot = float(U.usage.sum()) or np.nan
                U = U.assign(share=U.usage / tot).sort_values("usage", ascending=False)
                top2 = list(U.pid.head(2))
                share = dict(zip(U.pid, U.share))
                self_pid = str(r.pid) if (r.kind == "prop" and r.pid is not None) else None
                for pid, (m1, m2) in absf.items():
                    if pid == self_pid:
                        continue
                    if pid in share:
                        agg["absent_last1_usage"] += share[pid]; agg["absent_last1_n"] += 1
                        if m2: agg["absent_last2_usage"] += share[pid]
                        if pid in top2: agg["top2_absent_last1"] = 1
                if inj is not None and tm in inj:
                    avail_any = True
                    for pid, stt in inj[tm].items():
                        if pid == self_pid:
                            agg["self_listed_status"] = stt
                            continue
                        sh = share.get(pid, 0.0)
                        if stt in ("Out", "Suspension"):
                            agg["inj_out_usage"] += sh; agg["inj_out_n"] += 1
                            if pid in top2: agg["top2_out_pregame"] = 1
                        elif stt == "Day-To-Day":
                            agg["inj_dtd_usage"] += sh
                            if pid in top2: agg["top2_dtd_pregame"] = 1
            # opponent injuries for team markets
            if inj is not None and r.kind in ("moneyline", "spread", "team_total") and opp is not None and opp in inj:
                ka = (sp, opp, date)
                if ka not in cache_use: cache_use[ka] = usage_table(P, sp, opp, date)
                U = cache_use[ka]
                if len(U):
                    tot = float(U.usage.sum()) or np.nan
                    U = U.assign(share=U.usage / tot).sort_values("usage", ascending=False)
                    top2 = list(U.pid.head(2)); share = dict(zip(U.pid, U.share))
                    for pid, stt in inj[opp].items():
                        if stt in ("Out", "Suspension"):
                            agg["inj_out_usage_opp"] += share.get(pid, 0.0)
                            if pid in top2: agg["top2_out_opp"] = 1
            agg["inj_report_available"] = int(avail_any)
            agg["inj_snapshot_ts"] = str(inj_ts) if inj_ts is not None else None
            f.update(agg)
        feats.append(f)
    F = pd.DataFrame(feats, index=D.index)
    D = pd.concat([D, F], axis=1)
    D["team_missing_usage_share"] = D[["inj_out_usage", "absent_last1_usage"]].max(axis=1) if "inj_out_usage" in D else np.nan
    D["top2_missing"] = ((D.get("top2_out_pregame", 0) == 1) | (D.get("top2_absent_last1", 0) == 1)).astype(int)
    # coverage
    props = D[D.kind == "prop"]
    cov["prop_rows"] = int(len(props))
    for sp in ("NBA", "NHL"):
        x = props[props.sport == sp]
        cov[f"{sp}_prop_rows"] = int(len(x))
        cov[f"{sp}_prop_with_absence_proxy"] = int(x.absent_last1_usage.notna().sum()) if "absent_last1_usage" in x else 0
        cov[f"{sp}_prop_with_pregame_injury_report"] = int((x.inj_report_available == 1).sum()) if "inj_report_available" in x else 0
        cov[f"{sp}_prop_top2_absent_last1"] = int((x.top2_absent_last1 == 1).sum()) if "top2_absent_last1" in x else 0
        cov[f"{sp}_prop_top2_out_pregame"] = int((x.top2_out_pregame == 1).sum()) if "top2_out_pregame" in x else 0
    tm = D[D.kind != "prop"]
    cov["team_rows"] = int(len(tm))
    cov["team_rows_with_schedule"] = int(tm.is_b2b.notna().sum()) if "is_b2b" in tm else 0
    cov["prop_rows_with_schedule"] = int(props.is_b2b.notna().sum()) if "is_b2b" in props else 0
    if "inj_snapshot_ts" in D:
        xi = D[D.inj_snapshot_ts.notna() & (D.inj_snapshot_ts != "None")]
        it = pd.to_datetime(xi.inj_snapshot_ts, utc=True, errors="coerce")
        cov["injury_asof_rows"] = int(len(xi))
        cov["injury_lookahead_violations_ts_ge_decision_snap"] = int((it >= xi.snap_ts).sum())
        cov["injury_lookahead_violations_ts_ge_tip"] = int((it >= xi.start).sum())
        cov["injury_asof_median_age_h"] = float(((xi.snap_ts - it).dt.total_seconds() / 3600).median()) if len(xi) else None
    cov["nba_rows_with_pregame_injury_report"] = int((D.inj_report_available == 1).sum()) if "inj_report_available" in D else 0
    return D

# =============================================================================
# Within-player ladder skew (leave-one-rung-out) at the decision snapshot
# =============================================================================
def add_ladder(D):
    D = D.copy()
    D["ladder"] = np.where(D.kind == "prop", D.sport + "|" + D.series + "|" + D.ev + "|" + D.subj.astype(str), D.sport + "|" + D.series + "|" + D.ev)
    D["p_ladder_loo"] = np.nan; D["n_rungs"] = 1
    pr = D[(D.kind == "prop") & D.thr.notna()]
    loo = {}
    for lad, g in pr.groupby("ladder"):
        # ladder rungs must come from the same snapshot; decision snapshots can differ per ticker -> use each ticker's own decision quote
        gg = g.drop_duplicates("thr").sort_values("thr")
        n = len(gg)
        for t in g.ticker:
            D.loc[D.ticker == t, "n_rungs"] = n
        if n >= 3:
            o, fams, dsp = ladder_loo(gg.thr.astype(int).values, gg.mid.values)
            for t, thr in zip(gg.ticker, gg.thr):
                pass
            m = dict(zip(gg.thr, o))
            for t, thr in zip(g.ticker, g.thr):
                loo[t] = m.get(thr, np.nan)
    D["p_ladder_loo"] = D.ticker.map(loo)
    D["loo_resid_mid"] = D.mid - D.p_ladder_loo
    return D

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

# =============================================================================
# Stage A: direct spillover & fatigue market-mispricing audit
# =============================================================================
def slice_stats(d, side):
    n = len(d)
    r = {"n": int(n)}
    if n == 0:
        return r
    if side == "yes":
        win = d.yes_hit.astype(float).values; ask = d.yes_ask.values
    else:
        win = 1 - d.yes_hit.astype(float).values; ask = d.no_ask.values
    pnl = win - ask - kalshi_fee(ask)
    t, df = min_cluster_t(pnl, d.game.values, d.date.values)
    r.update({"hit_rate": float(win.mean()), "mean_ask": float(ask.mean()), "hit_minus_ask": float(win.mean() - ask.mean()),
              "ev_after_fee": float(pnl.mean()), "t_min_cluster": t, "p_one_sided": p_one_sided(t, df),
              "n_games": int(d.game.nunique()), "n_dates": int(d.date.nunique())})
    return r

def stage_a(D):
    G = D[D.graded].copy()
    out = []
    def add(label, d, side):
        r = slice_stats(d, side); r["slice"] = label; r["side"] = side.upper(); out.append(r)
    props = G[G.kind == "prop"]
    nba = props[props.sport == "NBA"]; nhl = props[props.sport == "NHL"]
    add("ALL props", props, "yes"); add("ALL props", props, "no")
    for sp, x in (("NBA", nba), ("NHL", nhl)):
        add(f"{sp} props teammate top-2 absent last game (prior-game proxy)", x[x.top2_absent_last1 == 1], "yes")
        add(f"{sp} props teammate top-2 absent last game (prior-game proxy)", x[x.top2_absent_last1 == 1], "no")
        add(f"{sp} props no top-2 teammate absent last game", x[x.top2_absent_last1 == 0], "yes")
        add(f"{sp} props absent-teammate usage share >= 15%", x[x.absent_last1_usage >= 0.15], "yes")
    add("NBA props teammate top-2 OUT on pregame injury report", nba[nba.top2_out_pregame == 1], "yes")
    add("NBA props teammate top-2 OUT on pregame injury report", nba[nba.top2_out_pregame == 1], "no")
    add("NBA props teammate top-2 OUT or Day-To-Day pregame", nba[(nba.top2_out_pregame == 1) | (nba.top2_dtd_pregame == 1)], "yes")
    add("NBA props no teammate OUT pregame (report available)", nba[(nba.inj_report_available == 1) & (nba.inj_out_n == 0)], "yes")
    add("NBA props pregame OUT usage share >= 15%", nba[nba.inj_out_usage >= 0.15], "yes")
    for sp, x in (("NBA", nba), ("NHL", nhl)):
        add(f"{sp} props player on B2B", x[x.is_b2b == 1], "no")
        add(f"{sp} props player on 3-in-4", x[x.three_in_four == 1], "no")
        add(f"{sp} props player on 4-in-6", x[x.four_in_six == 1], "no")
        add(f"{sp} props player rested >= 2 days", x[x.rest_days >= 3], "yes")
        add(f"{sp} heavy favorite props (YES>=80c) on B2B", x[(x.yes_ask >= 0.80) & (x.is_b2b == 1)], "no")
        add(f"{sp} heavy favorite props (YES>=80c) not B2B", x[(x.yes_ask >= 0.80) & (x.is_b2b == 0)], "no")
        add(f"{sp} props altitude visitor", x[x.altitude_visitor == 1], "no")
        add(f"{sp} props road trip length >= 3", x[x.away_streak_len >= 3], "no")
    if "minutes_last_7d" in props:
        for sp, x in (("NBA", nba), ("NHL", nhl)):
            q = x.minutes_last_7d.quantile(0.8)
            add(f"{sp} props high workload (minutes_last_7d top quintile >= {q:.0f})", x[x.minutes_last_7d >= q], "no")
    team = G[G.kind != "prop"]
    mlsp = team[team.kind.isin(["moneyline", "spread"])]
    add("Team ML/spread: rested (rest>=2d) vs B2B opponent", mlsp[(mlsp.opp_is_b2b == 1) & (mlsp.rest_days >= 2)], "yes")
    add("Team ML/spread: B2B team vs rested opponent", mlsp[(mlsp.is_b2b == 1) & (mlsp.opp_rest_days >= 2)], "yes")
    add("Team ML/spread: B2B team vs rested opponent", mlsp[(mlsp.is_b2b == 1) & (mlsp.opp_rest_days >= 2)], "no")
    add("Team ML: rested vs B2B opponent", mlsp[(mlsp.kind == "moneyline") & (mlsp.opp_is_b2b == 1) & (mlsp.rest_days >= 2)], "yes")
    add("Team ML/spread: rest_diff >= +2 days", mlsp[mlsp.rest_diff_days >= 2], "yes")
    add("Team ML/spread: rest_diff <= -2 days", mlsp[mlsp.rest_diff_days <= -2], "no")
    tot = team[team.kind == "total"]
    add("Game total: both teams B2B -> Under (NO)", tot[tot.both_b2b == 1], "no")
    add("Game total: any team B2B -> Under (NO)", tot[tot.any_b2b == 1], "no")
    add("Game total: either team 3-in-4 -> Under (NO)", tot[tot.either_3in4 == 1], "no")
    add("Game total: no team B2B", tot[tot.any_b2b == 0], "no")
    add("Game total: altitude venue", tot[tot.altitude_venue == 1], "yes")
    add("Team ML/spread: altitude visitor", mlsp[mlsp.altitude_visitor == 1], "yes")
    add("Team ML/spread: road trip length >= 3", mlsp[mlsp.away_streak_len >= 3], "yes")
    add("Team ML/spread: road trip length >= 3", mlsp[mlsp.away_streak_len >= 3], "no")
    add("NBA team markets: own top-2 OUT pregame", team[(team.sport == "NBA") & (team.top2_out_pregame == 1)], "no")
    add("NBA team markets: opponent top-2 OUT pregame", team[(team.sport == "NBA") & (team.top2_out_opp == 1)], "yes")
    add("Team markets: own top-2 absent last game", team[team.top2_absent_last1 == 1], "no")
    # sportsbook gap slices
    bk = G[G.p_book_yes.notna()]
    add("Sportsbook p_yes - Kalshi mid >= 3c", bk[bk.book_gap_yes >= 0.03], "yes")
    add("Sportsbook p_yes - Kalshi mid <= -3c", bk[bk.book_gap_yes <= -0.03], "no")
    lad = G[G.p_ladder_loo.notna()]
    add("Ladder: leave-one-out p - mid >= 3c", lad[(lad.p_ladder_loo - lad.mid) >= 0.03], "yes")
    add("Ladder: mid - leave-one-out p >= 3c", lad[(lad.mid - lad.p_ladder_loo) >= 0.03], "no")
    return out

# =============================================================================
# Stage B: market-anchored walk-forward models + ablation
# =============================================================================
GROUPS = {
    "fatigue": ["is_b2b", "opp_is_b2b", "rest_days", "opp_rest_days", "rest_diff_days", "games_in_last_4d", "games_in_last_6d",
                "three_in_four", "four_in_six", "away_streak_len", "home_away", "altitude_venue", "altitude_visitor",
                "both_b2b", "any_b2b", "either_3in4", "minutes_last_3g", "minutes_last_7d", "player_mpg_prior", "workload_rel"],
    "spillover": ["absent_last1_usage", "absent_last2_usage", "absent_last1_n", "top2_absent_last1", "inj_report_available",
                  "inj_out_usage", "inj_dtd_usage", "inj_out_n", "top2_out_pregame", "top2_dtd_pregame", "inj_out_usage_opp",
                  "top2_out_opp", "team_missing_usage_share", "top2_missing"],
    "ladder": ["p_ladder_loo", "loo_resid_mid", "n_rungs", "loo_available"],
    "sportsbook": ["p_book_yes", "book_gap_yes", "book_available", "book_age_min"],
}
BASE_FEATS = ["logit_yes_ask", "spread_yes", "thr", "minutes_to_tip", "is_prop", "is_nba", "is_nhl", "is_nfl", "is_ncaab",
              "k_moneyline", "k_spread", "k_total", "k_team_total"]
ABLATIONS = {
    "market_only": [],
    "market+fatigue": ["fatigue"],
    "market+spillover": ["spillover"],
    "market+ladder": ["ladder"],
    "market+sportsbook": ["sportsbook"],
    "full_stack": ["fatigue", "spillover", "ladder", "sportsbook"],
}

def prep_features(D):
    D = D.copy()
    for g, cols in GROUPS.items():
        for c in cols:
            if c not in D:
                D[c] = np.nan
    D["logit_yes_ask"] = logit(D.yes_ask.values)
    D["is_prop"] = (D.kind == "prop").astype(int)
    for sp in ("nba", "nhl", "nfl", "ncaab"):
        D[f"is_{sp}"] = (D.sport == sp.upper()).astype(int)
    for k in ("moneyline", "spread", "total", "team_total"):
        D[f"k_{k}"] = (D.kind == k).astype(int)
    D["loo_available"] = D.p_ladder_loo.notna().astype(int)
    D["book_available"] = D.p_book_yes.notna().astype(int)
    D["workload_rel"] = D.minutes_last_7d / (D.player_mpg_prior * 3.5).replace(0, np.nan)
    D["graded"] = D.yes_hit.isin([0, 1]) & ~D.void.fillna(False).astype(bool)
    return D

def feat_cols(groups):
    cols = list(BASE_FEATS)
    for g in groups:
        cols += GROUPS[g]
    return cols

def X_of(D, cols):
    return D[cols].apply(pd.to_numeric, errors="coerce").astype(float).values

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
        net = ResidualNet(device, seed=18, epochs=25 if smoke else 80).fit(Xtr, ytr, btr)
        preds["nn"] = net.predict(Xte, bte)
    except Exception as e:
        log("nn failed", repr(e)[:200])
    if preds:
        preds["ensemble"] = np.mean(np.vstack(list(preds.values())), axis=0)
    return preds

def walk_forward(D, device, gpu, smoke=False):
    G = D[D.graded].copy().reset_index(drop=True)
    y = G.yes_hit.values.astype(float)
    base = logit(G.yes_ask.values)
    dates = sorted(G.date.unique())
    start_idx = max(2, int(len(dates) * 0.3))
    n_blocks = 3 if smoke else 6
    blocks = [b for b in np.array_split(np.array(dates[start_idx:]), n_blocks) if len(b)]
    models = ["xgb", "cat", "nn", "ensemble"]
    for ab in ABLATIONS:
        if ab == "market_only":
            continue
        for m in models:
            G[f"p_{ab}_{m}"] = np.nan
    G["fold"] = np.nan
    folds = []
    for bi, b in enumerate(blocks):
        c = str(b[0])
        te = G.date.isin(set(b)).values
        tr = (G.date < c).values
        if tr.sum() < 200 or te.sum() == 0:
            continue
        info = {"fold": bi, "cutoff": c, "test_dates": [str(b[0]), str(b[-1])], "n_train": int(tr.sum()), "n_test": int(te.sum()),
                "train_max_date": str(G.date[tr].max())}
        assert info["train_max_date"] < c
        for ab, groups in ABLATIONS.items():
            if ab == "market_only":
                continue
            cols = feat_cols(groups)
            X = X_of(G, cols)
            preds = fit_predict_all(X[tr], y[tr], base[tr], X[te], base[te], device, gpu, smoke)
            for m, p in preds.items():
                G.loc[te, f"p_{ab}_{m}"] = p
        G.loc[te, "fold"] = bi
        folds.append(info)
        log("fold", bi, c, "train", int(tr.sum()), "test", int(te.sum()))
    return G, folds

def stage_b_metrics(G):
    O = G[G.fold.notna()].copy()
    models = ["xgb", "cat", "nn", "ensemble"]
    def cmp(d):
        r = {"n": int(len(d))}
        if not len(d):
            return r
        yy = d.yes_hit.values.astype(float)
        r["brier_ask"] = brier(yy, d.yes_ask.values); r["logloss_ask"] = logloss(yy, d.yes_ask.values)
        r["brier_mid"] = brier(yy, d.mid.values); r["logloss_mid"] = logloss(yy, d.mid.values)
        for ab in ABLATIONS:
            if ab == "market_only":
                continue
            for m in models:
                p = d[f"p_{ab}_{m}"].values; ok = np.isfinite(p)
                if ok.sum():
                    r[f"logloss_{ab}_{m}"] = logloss(yy[ok], p[ok])
                    r[f"brier_{ab}_{m}"] = brier(yy[ok], p[ok])
            p = d[f"p_{ab}_ensemble"].values; ok = np.isfinite(p)
            if ok.sum() > 5:
                dl = (-(yy * np.log(np.clip(p, 1e-6, 1)) + (1 - yy) * np.log(np.clip(1 - p, 1e-6, 1)))) - \
                     (-(yy * np.log(np.clip(d.yes_ask.values, 1e-6, 1)) + (1 - yy) * np.log(np.clip(1 - d.yes_ask.values, 1e-6, 1))))
                t, df = min_cluster_t(dl[ok], d.game.values[ok], d.date.values[ok])
                r[f"dll_ens_minus_ask_{ab}"] = float(np.mean(dl[ok]))
                r[f"dll_t_{ab}"] = t
        return r
    out = {"oos_contracts": int(len(O)), "overall": cmp(O), "segments": {}}
    segs = {
        "NBA_props": (O.sport == "NBA") & (O.kind == "prop"),
        "NHL_props": (O.sport == "NHL") & (O.kind == "prop"),
        "team_markets": O.kind != "prop",
        "mid_range_25_75c": (O.yes_ask >= 0.25) & (O.yes_ask <= 0.75),
        "NBA_team_markets": (O.sport == "NBA") & (O.kind != "prop"),
        "NHL_team_markets": (O.sport == "NHL") & (O.kind != "prop"),
        "NFL_team_markets": (O.sport == "NFL"),
        "NCAAB_shadow": (O.sport == "NCAAB"),
        "top2_missing_props": (O.kind == "prop") & (O.top2_missing == 1),
        "b2b_any": (O.is_b2b == 1),
    }
    for k, m in segs.items():
        out["segments"][k] = cmp(O[m])
    # ablation table (ensemble)
    tab = []
    for ab in ABLATIONS:
        row = {"ablation": ab, "features": feat_cols(ABLATIONS[ab])}
        for seg, r in [("overall", out["overall"])] + list(out["segments"].items()):
            if ab == "market_only":
                row[f"{seg}_logloss"] = r.get("logloss_ask"); row[f"{seg}_brier"] = r.get("brier_ask")
            else:
                row[f"{seg}_logloss"] = r.get(f"logloss_{ab}_ensemble"); row[f"{seg}_brier"] = r.get(f"brier_{ab}_ensemble")
                row[f"{seg}_dll_vs_ask"] = r.get(f"dll_ens_minus_ask_{ab}"); row[f"{seg}_dll_t"] = r.get(f"dll_t_{ab}")
        tab.append(row)
    out["ablation_table"] = tab
    return out

# =============================================================================
# Stage C: predeclared strategies (<= 35) on real Kalshi asks + GPU Monte Carlo
# =============================================================================
def strategies_def():
    S = []
    def add(name, desc, side, **kw):
        S.append(dict(name=name, desc=desc, side=side, **kw))
    add("SP01_yes_prop_top2_absent_last1", "Prop YES when a top-2 usage teammate missed the team's previous game (prior-game proxy)", "yes", scope="prop", f="top2_absent_last1")
    add("SP02_yes_prop_top2_out_pregame", "NBA prop YES when a top-2 usage teammate is OUT on the pregame injury report", "yes", scope="prop", f="top2_out_pregame")
    add("SP03_yes_prop_absent_usage15", "Prop YES when absent-last-game teammates hold >= 15% usage share", "yes", scope="prop", usage_abs=0.15)
    add("SP04_yes_prop_inj_out_usage15", "NBA prop YES when pregame-OUT teammates hold >= 15% usage share", "yes", scope="prop", usage_inj=0.15)
    add("SP05_yes_prop_top2_missing_mid", "Prop YES 25-75c when top-2 teammate missing (pregame OUT or absent last game)", "yes", scope="prop", f="top2_missing", lo=0.25, hi=0.75)
    add("SP06_no_prop_top2_missing", "Prop NO when top-2 teammate missing (market overreaction check)", "no", scope="prop", f="top2_missing")
    add("SP07_yes_nba_prop_top2_dtd", "NBA prop YES when top-2 teammate Day-To-Day pregame", "yes", scope="prop", f="top2_dtd_pregame", sport="NBA")
    add("SP08_yes_prop_top2_absent_stack_book", "Prop YES, top-2 teammate missing, sportsbook p_yes >= Kalshi mid", "yes", scope="prop", f="top2_missing", book_ge=0.0)
    add("FT09_no_prop_b2b", "Prop NO when player's team is on a back-to-back", "no", scope="prop", f="is_b2b")
    add("FT10_no_prop_3in4", "Prop NO when player's team plays 3rd game in 4 nights", "no", scope="prop", f="three_in_four")
    add("FT11_no_prop_4in6", "Prop NO when player's team plays 4th game in 6 nights", "no", scope="prop", f="four_in_six")
    add("FT12_no_fav80_prop_b2b", "Heavy favorite prop (YES>=80c) on B2B: buy NO", "no", scope="prop", f="is_b2b", lo=0.80, hi=1.0)
    add("FT13_no_fav80_prop_3in4", "Heavy favorite prop (YES>=80c) on 3-in-4: buy NO", "no", scope="prop", f="three_in_four", lo=0.80, hi=1.0)
    add("FT14_no_prop_high_workload7d", "Prop NO when player minutes_last_7d in top quintile (history median threshold from WF)", "no", scope="prop", workload=True)
    add("FT15_yes_prop_rested", "Prop YES when player's team rested >= 2 days (rest_days>=3)", "yes", scope="prop", rest_ge=3)
    add("FT16_no_prop_roadtrip3", "Prop NO when team on road trip of >= 3 consecutive away games", "no", scope="prop", road_ge=3)
    add("FT17_no_prop_altitude_visitor", "Prop NO when visiting an altitude venue (DEN/UTA/COL)", "no", scope="prop", f="altitude_visitor")
    add("TM18_yes_mlspread_rested_vs_b2b", "Team ML/spread YES: rested team (rest>=2d) vs B2B opponent", "yes", scope="mlspread", rested_vs_b2b=True)
    add("TM19_no_mlspread_b2b_vs_rested", "Team ML/spread NO: B2B team vs rested opponent", "no", scope="mlspread", b2b_vs_rested=True)
    add("TM20_yes_ml_rest_diff2", "Team ML/spread YES when rest_diff >= +2 days", "yes", scope="mlspread", rdiff_ge=2)
    add("TM21_no_total_both_b2b", "Game total NO (Under) when both teams on B2B", "no", scope="total", f="both_b2b")
    add("TM22_no_total_any_b2b", "Game total NO (Under) when either team on B2B", "no", scope="total", f="any_b2b")
    add("TM23_no_total_either_3in4", "Game total NO (Under) when either team on 3-in-4", "no", scope="total", f="either_3in4")
    add("TM24_no_mlspread_altitude_visitor", "Team ML/spread NO for altitude visitor", "no", scope="mlspread", f="altitude_visitor")
    add("TM25_no_team_own_top2_out", "NBA team ML/spread NO when own top-2 OUT pregame", "no", scope="mlspread", f="top2_out_pregame", sport="NBA")
    add("TM26_yes_team_opp_top2_out", "NBA team ML/spread YES when opponent top-2 OUT pregame", "yes", scope="mlspread", f="top2_out_opp", sport="NBA")
    add("MD27_yes_full_edge2", "Full-stack ensemble YES edge >= 2c (OOS folds)", "yes", model="full_stack", edge=0.02, oos=True)
    add("MD28_no_full_edge2", "Full-stack ensemble NO edge >= 2c (OOS folds)", "no", model="full_stack", edge=0.02, oos=True)
    add("MD29_yes_full_edge4", "Full-stack ensemble YES edge >= 4c (OOS folds)", "yes", model="full_stack", edge=0.04, oos=True)
    add("MD30_no_full_edge4", "Full-stack ensemble NO edge >= 4c (OOS folds)", "no", model="full_stack", edge=0.04, oos=True)
    add("MD31_yes_fatigue_edge3", "Market+fatigue ensemble YES edge >= 3c (OOS folds)", "yes", model="market+fatigue", edge=0.03, oos=True)
    add("MD32_no_spillover_edge3", "Market+spillover ensemble NO edge >= 3c (OOS folds)", "no", model="market+spillover", edge=0.03, oos=True)
    add("MD33_yes_full_edge2_mid", "Full-stack ensemble YES edge >= 2c, mid-range 25-75c (OOS folds)", "yes", model="full_stack", edge=0.02, lo=0.25, hi=0.75, oos=True)
    add("BK34_yes_book_gap3", "Sportsbook as-of p_yes - Kalshi mid >= 3c: buy YES", "yes", book_ge=0.03)
    add("CB35_2leg_crossgame_spill_fatigue_APPROX", "APPROX 2-leg cross-game combo: SP01-type leg + FT09-type leg same date, priced at product of asks", "combo")
    return S

def select(S, G, wl_thr):
    side = S["side"]
    if side == "combo":
        return combo_rows(G)
    d = G[G.graded].copy()
    if S.get("oos"):
        d = d[d.fold.notna()]
    sc = S.get("scope")
    if sc == "prop": d = d[d.kind == "prop"]
    elif sc == "mlspread": d = d[d.kind.isin(["moneyline", "spread"])]
    elif sc == "total": d = d[d.kind == "total"]
    if S.get("sport"): d = d[d.sport == S["sport"]]
    if "f" in S: d = d[d[S["f"]] == 1]
    if "usage_abs" in S: d = d[d.absent_last1_usage >= S["usage_abs"]]
    if "usage_inj" in S: d = d[d.inj_out_usage >= S["usage_inj"]]
    if "lo" in S: d = d[(d.yes_ask >= S["lo"]) & (d.yes_ask <= S["hi"])]
    if "rest_ge" in S: d = d[d.rest_days >= S["rest_ge"]]
    if "road_ge" in S: d = d[d.away_streak_len >= S["road_ge"]]
    if S.get("workload"): d = d[d.minutes_last_7d >= wl_thr]
    if S.get("rested_vs_b2b"): d = d[(d.opp_is_b2b == 1) & (d.rest_days >= 2)]
    if S.get("b2b_vs_rested"): d = d[(d.is_b2b == 1) & (d.opp_rest_days >= 2)]
    if "rdiff_ge" in S: d = d[d.rest_diff_days >= S["rdiff_ge"]]
    if "book_ge" in S: d = d[d.book_gap_yes.notna() & (d.book_gap_yes >= S["book_ge"])]
    if S.get("model"):
        col = f"p_{S['model']}_ensemble"
        p = d[col]
        if side == "yes":
            d = d[p.notna() & ((p - d.yes_ask) >= S["edge"])]
        else:
            d = d[p.notna() & (((1 - p) - d.no_ask) >= S["edge"])]
    d = d.copy()
    if side == "yes":
        d["price"] = d.yes_ask; d["win"] = d.yes_hit.astype(float)
    else:
        d["price"] = d.no_ask; d["win"] = 1 - d.yes_hit.astype(float)
    d["cost_allin"] = d.price + kalshi_fee(d.price.values)
    d["pnl"] = d.win - d.cost_allin
    d["ladder"] = d.ticker
    return d

def combo_rows(G):
    a = G[G.graded & (G.kind == "prop") & (G.top2_missing == 1)].copy()
    b = G[G.graded & (G.kind == "prop") & (G.is_b2b == 1)].copy()
    rows = []
    for dt, ga in a.groupby("date"):
        gb = b[(b.date == dt)]
        if not len(gb):
            continue
        ga = ga.sort_values("yes_ask", ascending=False).drop_duplicates("game").head(3)
        gb = gb.sort_values("no_ask", ascending=False).drop_duplicates("game").head(3)
        for ra in ga.itertuples(index=False):
            for rb in gb.itertuples(index=False):
                if ra.game == rb.game:
                    continue
                price = ra.yes_ask * rb.no_ask
                win = float(ra.yes_hit) * (1 - float(rb.yes_hit))
                rows.append(dict(date=dt, game=ra.game + "+" + rb.game, ladder=ra.ticker + "+" + rb.ticker, price=price,
                                 cost_allin=price + float(kalshi_fee(price)), win=win, pnl=win - price - float(kalshi_fee(price))))
    return pd.DataFrame(rows, columns=["date", "game", "ladder", "price", "cost_allin", "win", "pnl"])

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
            r.update({"t_game": tg, "t_date": td, "t_min_cluster": t, "p_one_sided": p_one_sided(t, df),
                      "n_games": int(dd.game.nunique()), "n_dates": int(dd.date.nunique()), "hit_rate": float(dd.win.mean())})
            eq = np.cumsum(dd.sort_values(["date", "game"], kind="mergesort").pnl.values)
            r["max_drawdown"] = float(np.max(np.maximum.accumulate(np.concatenate([[0], eq])) - np.concatenate([[0], eq])))
        out[seg] = r
    return out

def evaluate(G, forward_start):
    SDEF = strategies_def()
    assert len(SDEF) <= 35
    props = G[G.graded & (G.kind == "prop") & (G.date < forward_start)]
    wl_thr = float(props.minutes_last_7d.quantile(0.8)) if props.minutes_last_7d.notna().any() else np.inf
    results = []
    for S in SDEF:
        d = select(S, G, wl_thr)
        rec = {"name": S["name"], "desc": S["desc"], "side": S["side"],
               "pricing": "APPROX_PRODUCT_OF_ASKS" if S["side"] == "combo" else "REAL_KALSHI_ASK",
               "uses_model": bool(S.get("model")), "summary": summarize(d, forward_start) if len(d) else {"all": {"n": 0}, "wf": {"n": 0}, "forward": {"n": 0}}}
        fs = {}
        for mult in (0.5, 1.0, 1.5, 2.0):
            if len(d):
                fee = d.cost_allin - d.price
                pnl = d.pnl + fee * (1 - mult)
                fs[str(mult)] = {"ev_all": float(pnl.mean()), "ev_forward": float(pnl[d.date >= forward_start].mean()) if (d.date >= forward_start).any() else None}
        rec["fee_sensitivity"] = fs
        rec["ncaab_share"] = float((d.sport == "NCAAB").mean()) if (len(d) and "sport" in d) else 0.0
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
              and fw.get("ev_per_contract", -1) > 0 and r["summary"].get("all", {}).get("ev_per_contract", -1) > 0
              and r["pricing"] == "REAL_KALSHI_ASK" and r["ncaab_share"] < 0.5)
        r["status"] = "PROMOTE" if ok else ("PAPER_LEAD" if fw.get("n", 0) >= 10 and fw.get("ev_per_contract", -1) > 0 else "REJECT")
    return results, {"workload_top_quintile_minutes_last_7d": wl_thr}

def mc_stage(results, device, trials_total):
    """GPU date-cluster bootstrap + date-order drawdown permutations on real settled bets."""
    import torch
    gen = torch.Generator(device=device).manual_seed(1818)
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
        codes, uniq = pd.factorize(d.date.values)
        Gd = len(uniq)
        idx_lists = [np.where(codes == g)[0] for g in range(Gd)]
        maxc = max(len(x) for x in idx_lists)
        pad = np.full((Gd, maxc), -1)
        for g, x in enumerate(idx_lists):
            pad[g, :len(x)] = x
        padt = torch.tensor(pad, dtype=torch.long, device=device)
        B = max(1000, per // max(1, n))
        B = min(B, 400000)
        means = []
        chunk = max(1, int(2e7 // max(1, Gd * maxc)))
        for s0 in range(0, B, chunk):
            bb = min(chunk, B - s0)
            pick = torch.randint(0, Gd, (bb, Gd), generator=gen, device=device)
            ii = padt[pick].reshape(bb, -1)
            valid = ii >= 0
            vals = pnl[ii.clamp(min=0)] * valid
            means.append(vals.sum(1) / valid.sum(1).clamp(min=1))
            done += bb * n
        means = torch.cat(means)
        rec = {"name": r["name"], "n_bets": int(n), "n_date_clusters": int(Gd), "bootstrap_reps": int(len(means)),
               "boot_mean": float(means.mean()), "boot_sd": float(means.std()),
               "boot_p05": float(torch.quantile(means, 0.05)), "boot_p95": float(torch.quantile(means, 0.95)),
               "boot_prob_ev_positive": float((means > 0).float().mean())}
        P = min(2000, max(200, B // 10))
        order = torch.argsort(torch.rand((P, Gd), generator=gen, device=device), dim=1)
        sums = torch.tensor([float(pnl[torch.tensor(x, device=device)].sum()) for x in idx_lists], device=device)
        cs = torch.cumsum(sums[order], dim=1)
        peak = torch.cummax(torch.cat([torch.zeros(P, 1, device=device), cs], dim=1), dim=1).values[:, 1:]
        dd_ = (peak - cs).max(dim=1).values
        rec["perm_drawdown_median"] = float(dd_.median()); rec["perm_drawdown_p95"] = float(torch.quantile(dd_, 0.95))
        done += P * n
        # fee sensitivity MC: pnl at 1.5x fees
        fee = torch.tensor((d.cost_allin - d.price).values, dtype=torch.float32, device=device)
        rec["boot_mean_fee_x1_5"] = float(means.mean() - 0.5 * fee.mean())
        out["strategies"].append(rec)
    if done < trials_total and active:
        r = max(active, key=lambda r: len(r["_rows"]))
        d = r["_rows"]
        pnl = torch.tensor(d.pnl.values, dtype=torch.float32, device=device)
        n = len(d)
        reps = int(math.ceil((trials_total - done) / n))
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
    L.append(f"# Batch 18 — Teammate usage spillover, schedule/fatigue asymmetry & orthogonal signal stack ({rep['version']})")
    L.append("")
    L.append(f"Generated {rep['generated_pt']} PT. GPU: {rep['gpu']}. Smoke: {rep['smoke']}. Runtime {fmt(rep['runtime_s'],1)} s.")
    L.append(f"Script SHA-256: {rep['script_sha256']}")
    L.append(f"Date range: {rep['date_range']}. Cutoff OK (all < 2026-12-27): {rep['cutoff_ok']}. Forward start: {rep['forward_start']}.")
    L.append("")
    L.append(f"**Result: {rep['n_promoted']} promoted, {rep['n_paper']} paper leads, {rep['n_reject']} rejected** across {len(rep['strategies'])} predeclared strategies.")
    L.append("")
    L.append("## Universe & coverage")
    for k, v in rep["universe"].items():
        L.append(f"- {k}: {json.dumps(v, default=str)}")
    L.append("")
    L.append("## Injury / spillover coverage (pregame reports vs prior-game absence proxies)")
    for k, v in rep["coverage"].items():
        L.append(f"- {k}: {json.dumps(v, default=str)}")
    L.append("")
    L.append("## Stage A — spillover & fatigue mispricing audit (real asks, fee 0.07*P*(1-P))")
    L.append("| slice | side | n | games | hit | mean ask | hit - ask | EV after fee | t_min |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for r in rep["stage_a"]:
        L.append(f"| {r['slice']} | {r['side']} | {r['n']} | {r.get('n_games','')} | {fmt(r.get('hit_rate'))} | {fmt(r.get('mean_ask'))} | {fmt(r.get('hit_minus_ask'))} | {fmt(r.get('ev_after_fee'))} | {fmt(r.get('t_min_cluster'),2)} |")
    L.append("")
    B = rep["stage_b"]
    L.append(f"## Stage B — walk-forward OOS accuracy vs Kalshi ask ({B.get('oos_contracts')} OOS contracts)")
    L.append("Ablation table (ensemble of XGBoost CUDA base_margin, CatBoost GPU baseline, zero-init residual MLP). dll = log-loss(model) - log-loss(ask); negative = better than ask.")
    segs = ["overall", "NBA_props", "NHL_props", "team_markets", "mid_range_25_75c"]
    L.append("| ablation | " + " | ".join(f"{s} LL" for s in segs) + " | overall Brier | overall dll t |")
    L.append("|---|" + "---|" * (len(segs) + 2))
    for r in B.get("ablation_table", []):
        L.append(f"| {r['ablation']} | " + " | ".join(fmt(r.get(f"{s}_logloss")) for s in segs) + f" | {fmt(r.get('overall_brier'))} | {fmt(r.get('overall_dll_t'),2)} |")
    L.append("")
    L.append("Per-model overall OOS log-loss:")
    o = B.get("overall", {})
    for ab in ["market+fatigue", "market+spillover", "market+ladder", "market+sportsbook", "full_stack"]:
        L.append(f"- {ab}: " + ", ".join(f"{m} {fmt(o.get(f'logloss_{ab}_{m}'))}" for m in ["xgb", "cat", "nn", "ensemble"]))
    L.append("")
    L.append("Other segments (ensemble log-loss):")
    for s, r in B.get("segments", {}).items():
        L.append(f"- {s}: n={r.get('n')} ask LL {fmt(r.get('logloss_ask'))}, full_stack {fmt(r.get('logloss_full_stack_ensemble'))}, fatigue {fmt(r.get('logloss_market+fatigue_ensemble'))}, spillover {fmt(r.get('logloss_market+spillover_ensemble'))}, ladder {fmt(r.get('logloss_market+ladder_ensemble'))}, sportsbook {fmt(r.get('logloss_market+sportsbook_ensemble'))}")
    L.append("")
    L.append("## Stage C — strategies (real Kalshi asks + fee 0.07*P*(1-P))")
    L.append("| strategy | status | pricing | n all | EV all | n WF | EV WF | t WF | n fwd | W/L fwd | EV fwd | t fwd | Bonf p | BH q |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rep["strategies"]:
        s = r["summary"]; a = s.get("all", {}); w = s.get("wf", {}); f = s.get("forward", {})
        L.append(f"| {r['name']} | {r['status']} | {r['pricing']} | {a.get('n',0)} | {fmt(a.get('ev_per_contract'))} | {w.get('n',0)} | {fmt(w.get('ev_per_contract'))} | {fmt(w.get('t_min_cluster'),2)} | {f.get('n',0)} | {f.get('wins',0)}/{f.get('losses',0)} | {fmt(f.get('ev_per_contract'))} | {fmt(f.get('t_min_cluster'),2)} | {fmt(r.get('bonferroni_p'))} | {fmt(r.get('bh_q'))} |")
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

def build_dataset(dd, schema=False):
    cov = {}
    D, info = load_all_snapshots(dd)
    log("decision contracts", len(D), D.kind.value_counts().to_dict(), D.sport.value_counts().to_dict())
    boxes = load_boxes(dd)
    boxidx = BoxIndex(boxes)
    scores = load_scores(dd)
    scores = load_nfl_scores(dd, scores)
    graded = load_graded(dd)
    D = grade_all(D, dd, boxes, boxidx, scores, graded)
    log("graded", int(D.yes_hit.isin([0, 1]).sum()), D.grade_src.value_counts(dropna=False).to_dict())
    D = add_features(D, dd, boxes, cov)
    log("features added")
    D = add_ladder(D)
    log("ladder done", int(D.p_ladder_loo.notna().sum()))
    D = add_sportsbook(D, dd, boxes, cov)
    log("sportsbook done", int(D.p_book_yes.notna().sum()))
    D = prep_features(D)
    assert (D.date < CUTOFF).all(), "holdout violation"
    return D, info, cov

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch18/data")
    ap.add_argument("--out-dir", default="/root/batch18/out")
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
    D, info, cov = build_dataset(dd)
    universe = dict(info)
    universe.update({
        "decision_contracts": int(len(D)),
        "by_sport": D.sport.value_counts().to_dict(),
        "by_kind": D.kind.value_counts().to_dict(),
        "graded_contracts": int(D.graded.sum()),
        "graded_by_sport": D[D.graded].sport.value_counts().to_dict(),
        "graded_by_kind": D[D.graded].kind.value_counts().to_dict(),
        "grade_sources": {str(k): int(v) for k, v in D.grade_src.value_counts(dropna=False).items()},
        "void_contracts": int(D.void.fillna(False).astype(bool).sum()),
        "date_min": str(D.date.min()), "date_max": str(D.date.max()),
        "ladder_loo_available": int(D.p_ladder_loo.notna().sum()),
        "protected_contracts": int(D.protected.sum()),
    })
    log("universe", json.dumps(universe, default=str)[:1200])
    log("coverage", json.dumps(cov, default=str)[:1500])
    if args.schema_check:
        print(json.dumps(jsafe({"universe": universe, "coverage": cov}), indent=1, default=str))
        cols = ["ticker", "sport", "kind", "date", "yes_ask", "no_ask", "yes_hit", "subj_team", "opp_team", "is_b2b", "opp_is_b2b", "rest_diff_days",
                "top2_absent_last1", "top2_out_pregame", "inj_report_available", "p_ladder_loo", "p_book_yes"]
        print(D[[c for c in cols if c in D]].sample(min(12, len(D)), random_state=1).to_string())
        print("SCHEMA_OK", "dates", D.date.min(), D.date.max())
        return
    import torch
    gpu = torch.cuda.is_available() and not args.cpu
    device = torch.device("cuda" if gpu else "cpu")
    gpu_name = torch.cuda.get_device_name(0) if gpu else "cpu"
    log("device", device, gpu_name, "smoke" if args.smoke else "full")
    A = stage_a(D)
    log("stage A slices", len(A))
    GO, folds = walk_forward(D, device, gpu, smoke=args.smoke)
    log("walk-forward done", len(folds))
    B = stage_b_metrics(GO)
    results, thr = evaluate(GO, args.forward_start)
    trials = 300000 if args.smoke else max(args.mc_trials, 5000000)
    mc = mc_stage(results, device, trials)
    log("MC trials", mc.get("trials_completed"))
    statuses = [r["status"] for r in results]
    rep = {
        "version": VERSION, "generated_utc": datetime.now(timezone.utc).isoformat(),
        "generated_pt": pd.Timestamp.now(tz="America/Los_Angeles").strftime("%Y-%m-%d %H:%M"),
        "script_sha256": sha256(os.path.abspath(__file__)), "gpu": gpu_name, "smoke": bool(args.smoke),
        "date_range": f"{D.date.min()} .. {D.date.max()}", "cutoff_ok": bool((D.date < CUTOFF).all()),
        "forward_start": args.forward_start, "inputs": inputs, "universe": universe, "coverage": cov,
        "features": {"base": BASE_FEATS, "groups": GROUPS, "ablations": ABLATIONS}, "thresholds": thr,
        "stage_a": A, "folds": folds, "stage_b": B,
        "strategies": [{k: v for k, v in r.items() if k != "_rows"} for r in results],
        "monte_carlo": mc,
        "gate": {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_clustered_t_min": 2.0, "forward_clustered_t_min": 3.0,
                 "bonferroni_p_max": 0.05, "bh_q_max": 0.05, "positive_ev_after_fee": True, "real_tradable_asks_only": True, "ncaab_never_promote": True},
        "n_promoted": statuses.count("PROMOTE"), "n_paper": sum(1 for s in statuses if s.startswith("PAPER")), "n_reject": statuses.count("REJECT"),
        "notes": [
            "Prices are recorded pregame Kalshi snapshot yes/no bids and asks only; no fabricated quotes and no fs_parlay_legs prices.",
            "Decision snapshot = latest pregame snapshot with >= 30 minutes to tip, else latest available pregame snapshot.",
            "Pregame injury reports: ESPN NBA injury snapshots with internal timestamps strictly earlier than the decision snapshot timestamp (and therefore before tip); latest snapshot must be <= 36h old. Statuses: Out/Suspension = OUT, Day-To-Day = questionable-like. No NHL pregame injury files were available, so NHL spillover uses only the prior-game absence proxy.",
            "Prior-game absence proxy: a regular teammate (>=2 appearances in the team's prior games) who did not play in the team's previous game; only games with date strictly < game_date are used. Current-game DNP/minutes are never used to define teammate absence.",
            "Usage shares come from the team's last 15 games strictly before game_date (minutes per team game + scoring/shots).",
            "Schedule features use team game logs with dates strictly < game_date; home/away and venue are known pregame.",
            "Sportsbook features use only sportsbook snapshots with timestamp <= the Kalshi decision snapshot timestamp (as-of). Spread/total book probabilities are normal approximations around the consensus main line; prop probabilities use the matching line or nearest line within 2.5.",
            "Ladder skew = leave-one-rung-out survival fit on the same player's other rungs at their decision quotes (>= 3 rungs).",
            "Walk-forward expanding date blocks; model strategies evaluated only on out-of-sample folds.",
            "CB35 combo is APPROXIMATE (product of leg asks); real Kalshi combo prices carry a markup.",
            "Monte Carlo = GPU date-cluster bootstrap and date-order drawdown permutations of real settled bets.",
            "No LightGBM. Research/paper only; no bets placed.",
        ],
        "runtime_s": time.time() - T0,
    }
    suffix = "_smoke" if args.smoke else ""
    jp = os.path.join(args.out_dir, f"batch18_spillover_fatigue_report{suffix}.json")
    mp = os.path.join(args.out_dir, f"batch18_spillover_fatigue_report{suffix}.md")
    json.dump(jsafe(rep), open(jp, "w"), indent=1, default=str)
    write_md(jsafe(rep), mp)
    cols = ["ticker", "sport", "kind", "series", "date", "game", "yes_ask", "yes_bid", "no_ask", "mid", "yes_hit", "fold", "is_b2b", "opp_is_b2b",
            "rest_diff_days", "top2_absent_last1", "top2_out_pregame", "inj_out_usage", "absent_last1_usage", "p_ladder_loo", "p_book_yes"] + \
           [c for c in GO.columns if c.startswith("p_") and c.endswith("_ensemble")]
    GO[[c for c in dict.fromkeys(cols) if c in GO.columns]].to_csv(os.path.join(args.out_dir, f"batch18_contracts_oos{suffix}.csv.gz"), index=False, compression="gzip")
    open(os.path.join(args.out_dir, f"batch18{suffix}.log"), "w").write("\n".join(LOG))
    log("wrote", jp, mp)
    print("PROMOTED", rep["n_promoted"], "PAPER", rep["n_paper"], "REJECT", rep["n_reject"])

if __name__ == "__main__":
    main()

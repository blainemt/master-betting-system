#!/usr/bin/env python3
"""batch19_v1 - Pregame injury-flip information arrival, Kalshi repricing latency & stale-quote execution study.
Research / paper only. Core-6 sports (NCAAB shadow-only). All dates strictly < 2026-12-27.
Prices are real recorded pregame Kalshi snapshot bids/asks only. No LightGBM.
"""
Prices are real recorded pregame Kalshi snapshot bids/asks only; no fs_parlay_legs prices. No LightGBM.
"""

import argparse, hashlib, itertools, json, math, os, re, sys, time, unicodedata, warnings
from datetime import datetime, timezone
import numpy as np
import pandas as pd
warnings.filterwarnings("ignore")

VERSION = "batch19_v1"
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

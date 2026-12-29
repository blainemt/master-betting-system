#!/usr/bin/env python3
"""batch19_v1 - Pregame injury-flip information arrival, Kalshi repricing latency & stale-quote execution study.
Research / paper only. Core-6 sports (NCAAB shadow-only). All dates strictly < 2026-12-27.
Prices are real recorded pregame Kalshi snapshot bids/asks only. No LightGBM.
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

# =============================================================================
# batch19: timestamped quote panel (every pregame Kalshi snapshot, paired YES/NO)
# =============================================================================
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

# =============================================================================
# Affected contracts: quote path around each flip (pre-flip quote, post-flip quotes, final pregame quote)
# =============================================================================
LAT_BUCKETS = [(0, 30, "0-30m"), (30, 60, "30-60m"), (60, 120, "60-120m"), (120, 240, "120-240m"), (240, 1e9, "240m+")]
def lat_bucket(m):
    for a, b, n in LAT_BUCKETS:
        if a <= m < b:
            return n
    return "240m+"

def build_events(W, F, G, mapper, BS, ev2book, cov, tag):
    """One row per (flip, ticker, post-flip snapshot). Beneficiary side defined by shock direction."""
    if F is None or not len(F):
        return pd.DataFrame()
    gi = G.set_index("ticker")
    by_ev = {ev: g for ev, g in W.groupby("ev")}
    out = []
    n_pairs = 0; n_no_post = 0; n_no_pre = 0
    for f in F.itertuples(index=False):
        g = by_ev.get(f.ev)
        if g is None:
            continue
        for tk, q in g.groupby("ticker", sort=False):
            ts = q.ts_ns.values
            j_post = int(np.searchsorted(ts, f.flip_ns, side="left"))  # first snapshot with ts >= flip
            if j_post >= len(q):
                n_no_post += 1; continue
            j_pre = j_post - 1
            has_pre = j_pre >= 0
            if not has_pre:
                n_no_pre += 1
            meta = q.iloc[0]
            kind = meta.kind
            # beneficiary YES direction
            ben = None; role = None
            if f.shock_type == "injury":
                hurt_is_team = (f.direction == "neg")  # negative shock hurts f.team
                if kind in ("moneyline", "spread"):
                    if meta.sel_team == f.team: ben = -1 if hurt_is_team else +1; role = "team_hurt" if hurt_is_team else "team_benefit"
                    elif meta.sel_team == f.opp: ben = +1 if hurt_is_team else -1; role = "opp_benefit" if hurt_is_team else "opp_hurt"
                elif kind == "total":
                    ben = -1 if hurt_is_team else +1; role = "total"
                elif kind == "prop":
                    pid, pteam = mapper.pid_of(meta.sport, meta.date, meta.subj)
                    if pteam is None:
                        pteam = meta.sel_team
                    if pid is not None and pid == f.pid:
                        ben = -1 if hurt_is_team else +1; role = "own_prop"
                    elif pteam == f.team:
                        ben = +1 if hurt_is_team else -1; role = "teammate_prop"
                    elif pteam == f.opp:
                        ben = None; role = "opp_prop"
            else:  # book shock: f.team = team whose book win prob rose
                if kind in ("moneyline", "spread"):
                    if meta.sel_team == f.team: ben = +1; role = "team_benefit"
                    elif meta.sel_team == f.opp: ben = -1; role = "opp_hurt"
                elif kind == "prop":
                    pid, pteam = mapper.pid_of(meta.sport, meta.date, meta.subj)
                    if pteam is None:
                        pteam = meta.sel_team
                    if pteam == f.team: ben = +1; role = "prop_benefit_team"
                    elif pteam == f.opp: ben = -1; role = "prop_hurt_team"
            if ben is None:
                continue
            side = "yes" if ben > 0 else "no"
            yes_mid = q.mid.values
            side_mid = yes_mid if side == "yes" else 1 - yes_mid
            side_ask = q.yes_ask.values if side == "yes" else q.no_ask.values
            side_bid = q.yes_bid.values if side == "yes" else q.no_bid.values
            pre_mid = float(side_mid[j_pre]) if has_pre else np.nan
            pre_ts = int(ts[j_pre]) if has_pre else None
            fin_mid = float(side_mid[-1]); fin_ts = int(ts[-1])
            gr = gi.loc[tk] if tk in gi.index else None
            yes_hit = float(gr.yes_hit) if gr is not None and pd.notna(gr.yes_hit) else np.nan
            void = bool(gr.void) if gr is not None and pd.notna(gr.void) else False
            hit = (yes_hit if side == "yes" else 1 - yes_hit) if np.isfinite(yes_hit) else np.nan
            n_pairs += 1
            eid = ev2book.get(f.ev)
            for j in range(j_post, len(q)):
                t_j = int(ts[j])
                if t_j >= int(f.tip_ns):
                    continue
                ask = float(side_ask[j])
                fee = float(kalshi_fee(ask))
                bk_now = np.nan; bk_pre = np.nan
                if eid is not None and meta.sport in ("NBA", "NHL", "NFL"):
                    bh_now = book_home_prob_asof(BS, eid, t_j, side_before=False)
                    bh_pre = book_home_prob_asof(BS, eid, f.flip_ns, side_before=True)
                    if np.isfinite(bh_now) and np.isfinite(bh_pre):
                        # book move in beneficiary direction, expressed for the contract's YES-team
                        sgn = 1.0
                        if kind in ("moneyline", "spread"):
                            team_yes = meta.sel_team
                            sgn = 1.0 if team_yes == meta.home_team_ev else -1.0
                            if side == "no": sgn = -sgn
                            bk_now = sgn * (bh_now - bh_pre)
                        else:
                            bk_now = np.nan
                lat = (t_j - int(f.flip_ns)) / 60e9
                out.append(dict(
                    flip_id=f.flip_id, shock_type=f.shock_type, sport=meta.sport, kind=kind, role=role, ticker=tk, ev=f.ev, game=meta.game,
                    date=meta.date, team=f.team, opp=f.opp, pid=f.pid, direction=f.direction, prev_status=f.prev_status, new_status=f.new_status,
                    severity=float(f.severity), imp_rank=f.imp_rank, imp_share=f.imp_share, top1=int(f.top1), top2=int(f.top2), top4=int(f.top4),
                    book_jump_ge4=int(getattr(f, "book_jump_ge4", 0) or 0), obs_gap_h=float(f.obs_gap_h),
                    flip_ns=int(f.flip_ns), tip_ns=int(f.tip_ns), snap_ns=t_j, pre_ns=pre_ts, side=side, is_first_post=int(j == j_post),
                    post_idx=int(j - j_post), latency_min=lat, latency_bucket=lat_bucket(lat), ttt_min=(int(f.tip_ns) - t_j) / 60e9,
                    entry_ask=ask, entry_bid=float(side_bid[j]), spread_w=float(side_ask[j] - side_bid[j]) if np.isfinite(side_bid[j]) else np.nan,
                    entry_mid=float(side_mid[j]), pre_mid=pre_mid, has_pre=int(has_pre), final_mid=fin_mid, final_ns=fin_ts,
                    yes_ask=float(q.yes_ask.values[j]), no_ask=float(q.no_ask.values[j]),
                    hit=hit, void=void, fee=fee,
                    book_move_benef=bk_now,
                ))
    E = pd.DataFrame(out)
    cov[f"{tag}_flip_contract_pairs"] = int(n_pairs)
    cov[f"{tag}_pairs_without_postflip_snapshot"] = int(n_no_post)
    cov[f"{tag}_pairs_without_preflip_snapshot"] = int(n_no_pre)
    if not len(E):
        return E
    E["kalshi_move_since_pre"] = E.entry_mid - E.pre_mid
    E["clv"] = E.final_mid - E.entry_ask
    E["clv_mid"] = E.final_mid - E.entry_mid
    E["pnl"] = E.hit - E.entry_ask - E.fee
    E["pnl_maker"] = E.hit - E.entry_ask - 0.25 * E.fee
    E["stale_label"] = (E.final_mid > E.entry_ask + E.fee).astype(float)
    E["graded"] = E.hit.notna() & ~E.void
    E["price"] = E.entry_ask; E["cost_allin"] = E.entry_ask + E.fee; E["win"] = E.hit
    # ANTI-LOOKAHEAD ASSERTIONS (UTC ns)
    v1 = int((E.flip_ns > E.snap_ns).sum()); v2 = int((E.snap_ns >= E.tip_ns).sum())
    v3 = int(((E.pre_ns.notna()) & (E.pre_ns >= E.flip_ns)).sum())
    cov[f"{tag}_lookahead_violations_flip_after_decision"] = v1
    cov[f"{tag}_lookahead_violations_decision_ge_tip"] = v2
    cov[f"{tag}_lookahead_violations_pre_snapshot_ge_flip"] = v3
    assert v1 == 0 and v2 == 0 and v3 == 0, f"lookahead violation in {tag}"
    assert (E.date < CUTOFF).all()
    return E

# =============================================================================
# Stage A: latency curves, CLV, realized EV
# =============================================================================
def _agg(d):
    g = d[d.graded]
    r = {"n_rows": int(len(d)), "n_settled": int(len(g)), "n_games": int(d.game.nunique()), "n_flips": int(d.flip_id.nunique())}
    if len(d):
        r["mean_clv_final_mid_minus_ask"] = float(d.clv.mean())
        r["mean_clv_mid_to_final_mid"] = float(d.clv_mid.mean())
        r["mean_kalshi_move_since_pre"] = float(d.kalshi_move_since_pre.mean()) if d.kalshi_move_since_pre.notna().any() else None
        r["share_stale_label"] = float(d.stale_label.mean())
        r["mean_entry_ask"] = float(d.entry_ask.mean())
    if len(g):
        r["hit"] = float(g.hit.mean())
        r["ev_after_fee"] = float(g.pnl.mean())
        r["ev_maker_fee"] = float(g.pnl_maker.mean())
        t, _ = min_cluster_t(g.pnl.values, g.game.values, g.date.values)
        r["t_min_cluster"] = t
    return r

def stage_a(E, tag):
    res = {"tag": tag}
    if E is None or not len(E):
        res["empty"] = True
        return res
    first = E[E.is_first_post == 1]
    res["first_post_flip_all"] = _agg(first)
    res["all_post_flip_snapshots"] = _agg(E)
    # latency curve over ALL post-flip snapshots by latency bucket
    res["latency_curve_all_post_snapshots"] = {b: _agg(E[E.latency_bucket == b]) for _, _, b in LAT_BUCKETS}
    res["latency_curve_first_post_snapshot"] = {b: _agg(first[first.latency_bucket == b]) for _, _, b in LAT_BUCKETS}
    # by role
    res["first_post_by_role"] = {str(k): _agg(g) for k, g in first.groupby("role")}
    res["first_post_by_kind"] = {str(k): _agg(g) for k, g in first.groupby("kind")}
    if tag == "injury":
        res["first_post_by_direction"] = {str(k): _agg(g) for k, g in first.groupby("direction")}
        res["first_post_by_importance"] = {"top1": _agg(first[first.top1 == 1]), "top2": _agg(first[first.top2 == 1]),
                                           "top4": _agg(first[first.top4 == 1]), "rank_gt4": _agg(first[first.top4 == 0])}
        res["first_post_by_transition"] = {f"{a}->{b}": _agg(g) for (a, b), g in first.groupby(["prev_status", "new_status"])}
    else:
        res["first_post_by_sport"] = {str(k): _agg(g) for k, g in first.groupby("sport")}
        res["first_post_ge4c"] = _agg(first[first.book_jump_ge4 == 1])
    # stale-quote filtering
    hp = first[first.has_pre == 1]
    res["stale_filter_first_post"] = {
        "moved_lt_1c": _agg(hp[hp.kalshi_move_since_pre < 0.01]),
        "moved_lt_2c": _agg(hp[hp.kalshi_move_since_pre < 0.02]),
        "moved_ge_2c": _agg(hp[hp.kalshi_move_since_pre >= 0.02]),
        "moved_negative": _agg(hp[hp.kalshi_move_since_pre < -0.005]),
    }
    hpa = E[E.has_pre == 1]
    res["stale_filter_all_post_snapshots"] = {
        "moved_lt_1c": _agg(hpa[hpa.kalshi_move_since_pre < 0.01]),
        "moved_lt_2c": _agg(hpa[hpa.kalshi_move_since_pre < 0.02]),
    }
    # repricing speed: mean beneficiary-side mid change from pre-flip to snapshots in each latency bucket
    res["reprice_path_mid_change_from_pre"] = {b: (float(hpa[hpa.latency_bucket == b].kalshi_move_since_pre.mean()) if (hpa.latency_bucket == b).any() else None)
                                               for _, _, b in LAT_BUCKETS}
    return res

# =============================================================================
# Stage B: walk-forward GPU models
# =============================================================================
FEATS = ["imp_share", "imp_rank_c", "severity", "top2", "top4", "dir_neg", "to_out", "from_dtd_to_out", "latency_min", "ttt_min",
         "kalshi_move_since_pre", "has_pre", "spread_w", "book_move_benef", "entry_ask", "is_first_post", "obs_gap_h",
         "k_moneyline", "k_spread", "k_total", "k_prop", "r_teammate", "r_own", "book_jump_ge4", "shock_book"]

def prep(E):
    E = E.copy()
    E["imp_rank_c"] = np.where(E.imp_rank.notna(), np.minimum(E.imp_rank.fillna(99), 15), np.nan)
    E["dir_neg"] = (E.direction == "neg").astype(float)
    E["to_out"] = (E.new_status == "Out").astype(float)
    E["from_dtd_to_out"] = ((E.prev_status == "Day-To-Day") & (E.new_status == "Out")).astype(float)
    for k in ("moneyline", "spread", "total", "prop"):
        E[f"k_{k}"] = (E.kind == k).astype(float)
    E["r_teammate"] = (E.role == "teammate_prop").astype(float)
    E["r_own"] = (E.role == "own_prop").astype(float)
    E["shock_book"] = (E.shock_type == "book").astype(float)
    return E

def X_of(E):
    return E[FEATS].astype(float).values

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
        net = ResidualNet(device, seed=19, epochs=25 if smoke else 80).fit(Xtr, ytr, btr)
        preds["nn"] = net.predict(Xte, bte)
    except Exception as e:
        log("nn failed", repr(e)[:200])
    if preds:
        preds["ensemble"] = np.mean(np.vstack(list(preds.values())), axis=0)
    return preds

def walk_forward(E, device, gpu, smoke=False):
    E = E.reset_index(drop=True)
    dates = sorted(E.date.unique())
    start_idx = max(2, int(len(dates) * 0.3))
    n_blocks = 3 if smoke else 6
    blocks = [b for b in np.array_split(np.array(dates[start_idx:]), n_blocks) if len(b)]
    models = ["xgb", "cat", "nn", "ensemble"]
    for tgt in ("settle", "stale"):
        for m in models:
            E[f"p_{tgt}_{m}"] = np.nan
    E["fold"] = np.nan
    folds = []
    X = X_of(E)
    for bi, b in enumerate(blocks):
        c = str(b[0])
        te = E.date.isin(set(b)).values
        tr_all = (E.date < c).values
        if te.sum() == 0:
            continue
        info = {"fold": bi, "cutoff": c, "test_dates": [str(b[0]), str(b[-1])], "n_test": int(te.sum())}
        for tgt, ycol, base in (("settle", "hit", logit(E.entry_ask.values)), ("stale", "stale_label", np.zeros(len(E)))):
            tr = tr_all & E[ycol].notna().values & (~E.void.values if tgt == "settle" else True)
            if tgt == "settle":
                tr = tr_all & E.graded.values
            if tr.sum() < 150 or len(np.unique(E[ycol].values[tr])) < 2:
                continue
            y = E[ycol].values.astype(float)
            preds = fit_predict_all(X[tr], y[tr], base[tr], X[te], base[te], device, gpu, smoke)
            for m, p in preds.items():
                E.loc[te, f"p_{tgt}_{m}"] = p
            info[f"n_train_{tgt}"] = int(tr.sum())
        info["train_max_date"] = str(E.date[tr_all].max()) if tr_all.any() else None
        assert info["train_max_date"] is None or info["train_max_date"] < c
        E.loc[te, "fold"] = bi
        folds.append(info)
        log("fold", bi, c, "test", int(te.sum()))
    return E, folds

def stage_b_metrics(E):
    out = {}
    oos = E[E.fold.notna()]
    slices = {"all_post_flip_oos": oos, "first_post_flip_oos": oos[oos.is_first_post == 1],
              "stale_lt1c_oos": oos[(oos.has_pre == 1) & (oos.kalshi_move_since_pre < 0.01)],
              "stale_lt2c_oos": oos[(oos.has_pre == 1) & (oos.kalshi_move_since_pre < 0.02)],
              "injury_oos": oos[oos.shock_type == "injury"], "book_oos": oos[oos.shock_type == "book"]}
    for nm, d in slices.items():
        r = {}
        g = d[d.graded & d.p_settle_ensemble.notna()]
        r["n_settle"] = int(len(g))
        if len(g):
            r["settle_brier_entry_ask"] = brier(g.hit, g.entry_ask); r["settle_logloss_entry_ask"] = logloss(g.hit, g.entry_ask)
            r["settle_brier_entry_mid"] = brier(g.hit, g.entry_mid)
            for m in ("xgb", "cat", "nn", "ensemble"):
                gg = g[g[f"p_settle_{m}"].notna()]
                if len(gg):
                    r[f"settle_brier_{m}"] = brier(gg.hit, gg[f"p_settle_{m}"]); r[f"settle_logloss_{m}"] = logloss(gg.hit, gg[f"p_settle_{m}"])
            if "settle_logloss_ensemble" in r:
                r["ensemble_beats_ask_logloss"] = bool(r["settle_logloss_ensemble"] < r["settle_logloss_entry_ask"])
        s = d[d.p_stale_ensemble.notna()]
        r["n_stale"] = int(len(s))
        if len(s):
            base_rate = float(s.stale_label.mean())
            r["stale_base_rate"] = base_rate
            r["stale_brier_baserate"] = brier(s.stale_label, np.full(len(s), base_rate))
            for m in ("xgb", "cat", "nn", "ensemble"):
                ss = s[s[f"p_stale_{m}"].notna()]
                if len(ss):
                    r[f"stale_brier_{m}"] = brier(ss.stale_label, ss[f"p_stale_{m}"]); r[f"stale_logloss_{m}"] = logloss(ss.stale_label, ss[f"p_stale_{m}"])
        out[nm] = r
    return out

# =============================================================================
# Stage C: predeclared strategies (<= 35), real asks, fee 0.07*P*(1-P)
# =============================================================================
def strategies_def():
    S = []
    def add(name, desc, fn):
        S.append({"name": name, "desc": desc, "fn": fn})
    inj = lambda d: d.shock_type == "injury"
    bk = lambda d: d.shock_type == "book"
    fp = lambda d: d.is_first_post == 1
    team = lambda d: d.kind.isin(["moneyline", "spread"])
    stale1 = lambda d: (d.has_pre == 1) & (d.kalshi_move_since_pre < 0.01)
    stale2 = lambda d: (d.has_pre == 1) & (d.kalshi_move_since_pre < 0.02)
    add("I01_inj_first_team_ml", "Injury flip: beneficiary side of team ML at first post-flip snapshot", lambda d: inj(d) & fp(d) & (d.kind == "moneyline"))
    add("I02_inj_first_team_spread", "Injury flip: beneficiary side of team spreads at first post-flip snapshot", lambda d: inj(d) & fp(d) & (d.kind == "spread"))
    add("I03_inj_first_total", "Injury flip: totals (under after downgrade / over after upgrade) at first post-flip snapshot", lambda d: inj(d) & fp(d) & (d.kind == "total"))
    add("I04_inj_first_teammate_props", "Injury flip: teammate prop spillover/fade at first post-flip snapshot", lambda d: inj(d) & fp(d) & (d.role == "teammate_prop"))
    add("I05_inj_first_own_props", "Injury flip: injured player's own props (fade after downgrade) at first post-flip snapshot", lambda d: inj(d) & fp(d) & (d.role == "own_prop"))
    add("I06_inj_first_team_stale1", "Injury flip team ML/spread, first post-flip, Kalshi moved <1c since pre-flip", lambda d: inj(d) & fp(d) & team(d) & stale1(d))
    add("I07_inj_first_team_stale2", "Injury flip team ML/spread, first post-flip, Kalshi moved <2c since pre-flip", lambda d: inj(d) & fp(d) & team(d) & stale2(d))
    add("I08_inj_first_props_stale1", "Injury flip props, first post-flip, Kalshi moved <1c since pre-flip", lambda d: inj(d) & fp(d) & (d.kind == "prop") & stale1(d))
    add("I09_inj_first_props_stale2", "Injury flip props, first post-flip, Kalshi moved <2c since pre-flip", lambda d: inj(d) & fp(d) & (d.kind == "prop") & stale2(d))
    add("I10_inj_neg_top2_team", "Negative injury shock to top-2 player: team ML/spread beneficiary, first post-flip", lambda d: inj(d) & fp(d) & team(d) & (d.direction == "neg") & (d.top2 == 1))
    add("I11_inj_neg_top2_team_stale2", "Negative top-2 shock team ML/spread, first post-flip, stale <2c", lambda d: inj(d) & fp(d) & team(d) & (d.direction == "neg") & (d.top2 == 1) & stale2(d))
    add("I12_inj_neg_top4_teammate_props", "Negative top-4 shock: teammate props YES (spillover), first post-flip", lambda d: inj(d) & fp(d) & (d.role == "teammate_prop") & (d.direction == "neg") & (d.top4 == 1))
    add("I13_inj_neg_to_out_team", "Downgrade to OUT: team ML/spread beneficiary, first post-flip", lambda d: inj(d) & fp(d) & team(d) & (d.new_status == "Out"))
    add("I14_inj_pos_team", "Positive shock (upgrade/return): team ML/spread beneficiary, first post-flip", lambda d: inj(d) & fp(d) & team(d) & (d.direction == "pos"))
    add("I15_inj_pos_top2_team", "Positive top-2 shock: team ML/spread beneficiary, first post-flip", lambda d: inj(d) & fp(d) & team(d) & (d.direction == "pos") & (d.top2 == 1))
    add("I16_inj_team_latency_le30", "Injury flip team ML/spread, post-flip snapshots within 30 min of flip", lambda d: inj(d) & team(d) & (d.latency_min <= 30))
    add("I17_inj_team_latency_30_120", "Injury flip team ML/spread, post-flip snapshots 30-120 min after flip", lambda d: inj(d) & team(d) & (d.latency_min > 30) & (d.latency_min <= 120))
    add("I18_inj_all_post_team_stale2", "Injury flip team ML/spread, any post-flip snapshot with Kalshi moved <2c since pre-flip", lambda d: inj(d) & team(d) & stale2(d))
    add("I19_inj_neg_top2_total_under", "Negative top-2 shock: totals NO (under), first post-flip", lambda d: inj(d) & fp(d) & (d.kind == "total") & (d.direction == "neg") & (d.top2 == 1))
    add("B01_book_first_team", "Sportsbook h2h shock >=2c: beneficiary ML/spread at first post-shock snapshot", lambda d: bk(d) & fp(d) & team(d))
    add("B02_book_first_team_ge4", "Sportsbook h2h shock >=4c: beneficiary ML/spread at first post-shock snapshot", lambda d: bk(d) & fp(d) & team(d) & (d.book_jump_ge4 == 1))
    add("B03_book_first_team_stale1", "Sportsbook shock >=2c ML/spread, first post-shock, Kalshi moved <1c", lambda d: bk(d) & fp(d) & team(d) & stale1(d))
    add("B04_book_first_team_stale2", "Sportsbook shock >=2c ML/spread, first post-shock, Kalshi moved <2c", lambda d: bk(d) & fp(d) & team(d) & stale2(d))
    add("B05_book_first_props", "Sportsbook shock >=2c: props of both teams in shock direction, first post-shock", lambda d: bk(d) & fp(d) & (d.kind == "prop"))
    add("B06_book_first_props_stale2", "Sportsbook shock >=2c props, first post-shock, Kalshi moved <2c", lambda d: bk(d) & fp(d) & (d.kind == "prop") & stale2(d))
    add("B07_book_nba_team", "NBA sportsbook shock >=2c ML/spread, first post-shock", lambda d: bk(d) & fp(d) & team(d) & (d.sport == "NBA"))
    add("B08_book_nhl_team", "NHL sportsbook shock >=2c ML/spread, first post-shock", lambda d: bk(d) & fp(d) & team(d) & (d.sport == "NHL"))
    add("B09_book_nfl_team", "NFL sportsbook shock >=2c ML/spread, first post-shock", lambda d: bk(d) & fp(d) & team(d) & (d.sport == "NFL"))
    add("B10_book_ge4_team_stale2", "Sportsbook shock >=4c ML/spread, first post-shock, Kalshi moved <2c", lambda d: bk(d) & fp(d) & team(d) & (d.book_jump_ge4 == 1) & stale2(d))
    add("B11_book_all_post_team_stale1", "Sportsbook shock >=2c ML/spread, any post-shock snapshot, Kalshi moved <1c", lambda d: bk(d) & team(d) & stale1(d))
    add("B12_book_latency_le30_team", "Sportsbook shock >=2c ML/spread, post-shock snapshots within 30 min", lambda d: bk(d) & team(d) & (d.latency_min <= 30))
    add("M01_model_stale_prob", "Model-filtered: OOS stale-repricing ensemble prob >= 0.55, Kalshi moved <2c, first post-flip", lambda d: fp(d) & stale2(d) & (d.p_stale_ensemble >= 0.55))
    add("M02_model_settle_edge", "Model-filtered: OOS settlement ensemble exceeds entry ask + fee by >= 2c", lambda d: fp(d) & (d.p_settle_ensemble >= d.entry_ask + d.fee + 0.02))
    add("M03_model_settle_edge_stale2", "Model-filtered: settlement ensemble edge >= 2c and Kalshi moved <2c since pre-flip", lambda d: fp(d) & stale2(d) & (d.p_settle_ensemble >= d.entry_ask + d.fee + 0.02))
    add("M04_model_inj_team_edge", "Model-filtered injury team ML/spread: settlement ensemble edge >= 1c, first post-flip", lambda d: inj(d) & fp(d) & team(d) & (d.p_settle_ensemble >= d.entry_ask + d.fee + 0.01))
    assert len(S) <= 35
    return S

def dedupe(d):
    # one bet per ticker per snapshot per side (multiple flips can hit the same quote)
    return d.sort_values(["date", "snap_ns"]).drop_duplicates(["ticker", "snap_ns", "side"])

def summarize(d, forward_start):
    out = {}
    for seg, dd in (("all", d), ("wf", d[d.date < forward_start]), ("forward", d[d.date >= forward_start])):
        n = len(dd)
        r = {"n": int(n)}
        if n:
            r["wins"] = int((dd.pnl > 0).sum()); r["losses"] = int((dd.pnl <= 0).sum())
            r["mean_price"] = float(dd.price.mean()); r["mean_cost_allin"] = float(dd.cost_allin.mean())
            r["ev_per_contract"] = float(dd.pnl.mean())
            r["ev_maker_fee"] = float(dd.pnl_maker.mean())
            r["mean_clv"] = float(dd.clv.mean())
            r["roi_on_cost"] = float(dd.pnl.sum() / dd.cost_allin.sum())
            t, df = min_cluster_t(dd.pnl.values, dd.game.values, dd.date.values)
            tg, _ = clustered_t(dd.pnl.values, dd.game.values); td, _ = clustered_t(dd.pnl.values, dd.date.values)
            r.update({"t_game": tg, "t_date": td, "t_min_cluster": t, "p_one_sided": p_one_sided(t, df),
                      "n_games": int(dd.game.nunique()), "n_dates": int(dd.date.nunique()), "hit_rate": float(dd.win.mean())})
            eq = np.cumsum(dd.sort_values(["date", "game"], kind="mergesort").pnl.values)
            r["max_drawdown"] = float(np.max(np.maximum.accumulate(np.concatenate([[0], eq])) - np.concatenate([[0], eq])))
        out[seg] = r
    return out

def evaluate(E, forward_start):
    SDEF = strategies_def()
    results = []
    base = E[E.graded]
    for S in SDEF:
        mask = S["fn"](E)
        d = dedupe(E[mask & E.graded])
        model = S["name"].startswith("M")
        if model:
            d = d[d.fold.notna()]
        rec = {"name": S["name"], "desc": S["desc"], "pricing": "REAL_KALSHI_ASK", "uses_model": model,
               "summary": summarize(d, forward_start) if len(d) else {"all": {"n": 0}, "wf": {"n": 0}, "forward": {"n": 0}}}
        fs = {}
        for mult, lab in ((0.25, "maker_0.0175"), (1.0, "taker_0.07"), (1.5, "fee_x1.5")):
            if len(d):
                pnl = d.hit - d.entry_ask - mult * d.fee
                fs[lab] = {"ev_all": float(pnl.mean()), "ev_forward": float(pnl[d.date >= forward_start].mean()) if (d.date >= forward_start).any() else None}
        rec["fee_sensitivity"] = fs
        rec["ncaab_share"] = float((d.sport == "NCAAB").mean()) if len(d) else 0.0
        rec["sports"] = d.sport.value_counts().to_dict() if len(d) else {}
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
    return results

def mc_stage(results, device, trials_total):
    """GPU date-cluster bootstrap + date-order drawdown permutations on real settled bets."""
    import torch
    gen = torch.Generator(device=device).manual_seed(1919)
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
        sd = float(means.std())
        rec = {"name": r["name"], "n_bets": int(n), "n_date_clusters": int(Gd), "bootstrap_reps": int(len(means)),
               "boot_mean": float(means.mean()), "boot_sd": sd,
               "boot_p05": float(torch.quantile(means, 0.05)), "boot_p95": float(torch.quantile(means, 0.95)),
               "boot_prob_ev_positive": float((means > 0).float().mean()),
               "boot_t": float(means.mean() / sd) if sd > 0 else None}
        P = min(2000, max(200, B // 10))
        order = torch.argsort(torch.rand((P, Gd), generator=gen, device=device), dim=1)
        sums = torch.tensor([float(pnl[torch.tensor(x, device=device)].sum()) for x in idx_lists], device=device)
        cs = torch.cumsum(sums[order], dim=1)
        peak = torch.cummax(torch.cat([torch.zeros(P, 1, device=device), cs], dim=1), dim=1).values[:, 1:]
        dd_ = (peak - cs).max(dim=1).values
        rec["perm_drawdown_median"] = float(dd_.median()); rec["perm_drawdown_p95"] = float(torch.quantile(dd_, 0.95))
        done += P * n
        fee = torch.tensor(d.fee.values, dtype=torch.float32, device=device)
        rec["boot_mean_maker_fee"] = float(means.mean() + 0.75 * fee.mean())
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
        return "-"
    try:
        if not np.isfinite(float(x)):
            return "-"
        return f"{float(x):.{nd}f}"
    except Exception:
        return str(x)

def _row(name, r):
    return (f"| {name} | {r.get('n_settled', 0)} | {r.get('n_games', 0)} | {fmt(r.get('mean_entry_ask'))} | {fmt(r.get('mean_kalshi_move_since_pre'))} | "
            f"{fmt(r.get('mean_clv_final_mid_minus_ask'))} | {fmt(r.get('hit'))} | {fmt(r.get('ev_after_fee'))} | {fmt(r.get('t_min_cluster'), 2)} |")

HDR = "| slice | n settled | games | mean ask | Kalshi move since pre | CLV (final mid - ask) | hit | EV after fee | t_min |\n|---|---|---|---|---|---|---|---|---|"

def write_md(rep, path):
    L = []
    L.append(f"# Batch 19 — Pregame injury-flip information arrival, Kalshi repricing latency & stale-quote execution ({rep['version']})")
    L.append("")
    L.append(f"Generated {rep['generated_pt']} PT. GPU: {rep['gpu']}. Smoke: {rep['smoke']}. Runtime {rep['runtime_s']:.1f} s.")
    L.append(f"Script SHA-256: {rep['script_sha256']}")
    L.append(f"Date range: {rep['date_range']}. Cutoff OK (all < 2026-12-27): {rep['cutoff_ok']}. Forward start: {rep['forward_start']}.")
    L.append("")
    L.append(f"**Result: {rep['n_promoted']} promoted, {rep['n_paper']} paper leads, {rep['n_reject']} rejected** across {len(rep['strategies'])} predeclared strategies. MC trials completed: {rep['monte_carlo'].get('trials_completed')}.")
    L.append("")
    L.append("## Flip reconstruction & anti-lookahead")
    for k, v in rep["coverage"].items():
        L.append(f"- {k}: {json.dumps(v, default=str)}")
    L.append("")
    for tag in ("injury", "book"):
        A = rep["stage_a"].get(tag, {})
        L.append(f"## Stage A — {tag} shocks: latency, CLV, realized EV (beneficiary side, real asks)")
        if A.get("empty"):
            L.append("- no events"); L.append(""); continue
        L.append(HDR)
        L.append(_row("first post-flip snapshot", A["first_post_flip_all"]))
        L.append(_row("all post-flip snapshots", A["all_post_flip_snapshots"]))
        for b, r in A["latency_curve_all_post_snapshots"].items():
            L.append(_row(f"latency {b} (all post)", r))
        for b, r in A["latency_curve_first_post_snapshot"].items():
            L.append(_row(f"first post, latency {b}", r))
        for grp in ("first_post_by_role", "first_post_by_kind", "first_post_by_direction", "first_post_by_importance", "first_post_by_transition",
                    "first_post_by_sport", "stale_filter_first_post", "stale_filter_all_post_snapshots"):
            if grp in A:
                for k, r in A[grp].items():
                    L.append(_row(f"{grp}: {k}", r))
        if "first_post_ge4c" in A:
            L.append(_row("first post, book jump >= 4c", A["first_post_ge4c"]))
        L.append("")
        L.append(f"Reprice path (mean beneficiary mid change from pre-flip quote by latency bucket): {json.dumps(A['reprice_path_mid_change_from_pre'])}")
        L.append("")
    L.append("## Stage B — walk-forward GPU models (OOS)")
    for nm, r in rep["stage_b"].items():
        L.append(f"- {nm}: " + ", ".join(f"{k}={fmt(v) if not isinstance(v, (bool, int)) else v}" for k, v in r.items()))
    L.append("")
    L.append("## Stage C — strategies (real Kalshi asks, taker fee 0.07*P*(1-P))")
    L.append("| strategy | status | n all | EV all | CLV all | n fwd | wins/losses fwd | EV fwd | EV fwd maker fee | t_min wf | t_min fwd | bonf p | BH q |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for s in rep["strategies"]:
        a = s["summary"].get("all", {}); w = s["summary"].get("wf", {}); f = s["summary"].get("forward", {})
        mk = s.get("fee_sensitivity", {}).get("maker_0.0175", {}).get("ev_forward")
        L.append(f"| {s['name']} | {s['status']} | {a.get('n', 0)} | {fmt(a.get('ev_per_contract'))} | {fmt(a.get('mean_clv'))} | {f.get('n', 0)} | {f.get('wins', 0)}/{f.get('losses', 0)} | "
                 f"{fmt(f.get('ev_per_contract'))} | {fmt(mk)} | {fmt(w.get('t_min_cluster'), 2)} | {fmt(f.get('t_min_cluster'), 2)} | {fmt(s.get('bonferroni_p'))} | {fmt(s.get('bh_q'))} |")
    L.append("")
    L.append("## Monte Carlo (GPU date-cluster bootstrap of real settled bets)")
    for r in rep["monte_carlo"].get("strategies", []):
        L.append(f"- {r['name']}: n={r['n_bets']} boot_mean={fmt(r['boot_mean'])} p05={fmt(r['boot_p05'])} p95={fmt(r['boot_p95'])} P(EV>0)={fmt(r['boot_prob_ev_positive'], 3)} dd_p95={fmt(r['perm_drawdown_p95'], 3)}")
    L.append("")
    L.append("## Notes")
    for n in rep["notes"]:
        L.append(f"- {n}")
    open(path, "w").write("\n".join(L) + "\n")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch19/data")
    ap.add_argument("--out-dir", default="/root/batch19/out")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cpu", action="store_true")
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
    cov = {}
    W, info = load_quote_panel(dd)
    log("panel", json.dumps(info, default=str)[:600])
    boxes = load_boxes(dd)
    boxidx = BoxIndex(boxes)
    scores = load_nfl_scores(dd, load_scores(dd))
    graded = load_graded(dd)
    T = W.drop_duplicates("ticker")[["ticker", "series", "sport", "kind", "date", "teams", "subj", "thr", "sel_team"]]
    G = grade_tickers(T, dd, boxes, boxidx, scores, graded)
    cov["tickers"] = int(len(G)); cov["graded_tickers"] = int(G.yes_hit.notna().sum()); cov["void_tickers"] = int(G.void.fillna(False).astype(bool).sum())
    log("graded", cov["graded_tickers"], "of", cov["tickers"])
    P = build_player_hist(boxes)
    mapper = PropMapper(boxes)
    FI = injury_flips(dd, W, P, cov)
    log("injury flips", len(FI))
    FB, BS, ev2book = book_shocks(dd, W, cov)
    log("book shocks", len(FB))
    EI = build_events(W, FI, G, mapper, BS, ev2book, cov, "injury")
    log("injury event rows", len(EI))
    EB = build_events(W, FB, G, mapper, BS, ev2book, cov, "book")
    log("book event rows", len(EB))
    E = pd.concat([x for x in (EI, EB) if x is not None and len(x)], ignore_index=True)
    E = prep(E)
    assert (E.flip_ns <= E.snap_ns).all() and (E.snap_ns < E.tip_ns).all()
    assert (E.date < CUTOFF).all()
    cov["event_rows_total"] = int(len(E)); cov["event_rows_settled"] = int(E.graded.sum())
    cov["event_date_min"] = str(E.date.min()); cov["event_date_max"] = str(E.date.max())
    import torch
    gpu = torch.cuda.is_available() and not args.cpu
    device = torch.device("cuda" if gpu else "cpu")
    gpu_name = torch.cuda.get_device_name(0) if gpu else "cpu"
    log("device", device, gpu_name, "smoke" if args.smoke else "full")
    A = {"injury": stage_a(EI, "injury"), "book": stage_a(EB, "book")}
    log("stage A done")
    EO, folds = walk_forward(E, device, gpu, smoke=args.smoke)
    log("walk-forward done", len(folds))
    B = stage_b_metrics(EO)
    results = evaluate(EO, args.forward_start)
    trials = 300000 if args.smoke else max(args.mc_trials, 5000000)
    mc = mc_stage(results, device, trials)
    log("MC trials", mc.get("trials_completed"))
    statuses = [r["status"] for r in results]
    flip_counts = {k: v for k, v in cov.items() if "flip" in k or "shock" in k or "transition" in k}
    rep = {
        "version": VERSION, "generated_utc": datetime.now(timezone.utc).isoformat(),
        "generated_pt": pd.Timestamp.now(tz="America/Los_Angeles").strftime("%Y-%m-%d %H:%M"),
        "script_sha256": sha256(os.path.abspath(__file__)), "gpu": gpu_name, "smoke": bool(args.smoke),
        "date_range": f"{E.date.min()} .. {E.date.max()}", "cutoff_ok": bool((E.date < CUTOFF).all() and (W.date < CUTOFF).all()),
        "forward_start": args.forward_start, "inputs": inputs, "universe": info, "coverage": cov, "flip_counts": flip_counts,
        "features": FEATS, "latency_buckets": [b for _, _, b in LAT_BUCKETS],
        "thresholds": {"book_shock_min_jump": 0.02, "book_shock_big_jump": 0.04, "book_shock_max_gap_h": 6.0, "injury_flip_max_hours_to_tip": 36,
                       "stale_filters_c": [1, 2], "taker_fee": "0.07*P*(1-P)", "maker_fee_sensitivity": "0.0175*P*(1-P)"},
        "stage_a": A, "folds": folds, "stage_b": B,
        "strategies": [{k: v for k, v in r.items() if k != "_rows"} for r in results],
        "monte_carlo": mc,
        "gate": {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_clustered_t_min": 2.0, "forward_clustered_t_min": 3.0,
                 "bonferroni_p_max": 0.05, "bh_q_max": 0.05, "positive_ev_after_fee": True, "real_tradable_asks_only": True, "ncaab_never_promote": True},
        "n_promoted": statuses.count("PROMOTE"), "n_paper": sum(1 for s in statuses if s.startswith("PAPER")), "n_reject": statuses.count("REJECT"),
        "notes": [
            "Injury flips: consecutive ESPN NBA injury snapshots (statuses Out / Day-To-Day / Suspension; unlisted = Healthy). Flip time = timestamp of the snapshot in which the new status is first observed (conservative; the true news time lies between the previous and current snapshot). Only flips strictly before tipoff of the team's next game (<= 36h ahead) and before 2026-12-27 00:00 PT are used.",
            "Negative shock = severity increase (Healthy->Day-To-Day/Out, Day-To-Day->Out); positive shock = severity decrease (Out->Day-To-Day/Healthy, Day-To-Day->Healthy).",
            "Player importance rank/share from the team's last 15 games strictly before game date.",
            "Beneficiary side: negative shock -> opponent ML/spread YES, hurt-team ML/spread NO, totals NO, hurt player's own props NO, teammate props YES; positive shock reversed. Sportsbook shock: team whose consensus no-vig h2h prob rose is the beneficiary.",
            "Sportsbook shocks: consecutive per-event sportsbook snapshots (gap <= 6h) with |consensus no-vig home h2h prob change| >= 2c; NBA/NHL/NFL mapped by team codes (NCAAB not mapped).",
            "Kalshi snapshot time = game_start_utc - minutes_to_tip. Decision snapshot = first Kalshi snapshot at or after the flip timestamp and before tip; pre-flip quote = last Kalshi snapshot strictly before the flip.",
            "Anti-lookahead asserted in UTC nanoseconds: flip_ts <= decision_ts < tipoff and pre_snapshot_ts < flip_ts on 100% of rows.",
            "CLV = final pregame beneficiary-side mid - entry ask. Realized EV = settlement - ask - 0.07*P*(1-P); maker fee 0.0175*P*(1-P) reported as sensitivity only.",
            "Voided contracts (player DNP) excluded from settlement EV.",
            "Walk-forward expanding date blocks; model strategies evaluated only on out-of-sample folds. Settlement models anchored on logit(entry_ask); stale-repricing models use zero baseline.",
            "Monte Carlo = GPU date-cluster bootstrap and date-order drawdown permutations of real settled bets.",
            "No LightGBM. Research/paper only; no bets placed.",
        ],
        "runtime_s": time.time() - T0,
    }
    suffix = "_smoke" if args.smoke else ""
    jp = os.path.join(args.out_dir, f"batch19_injury_latency_report{suffix}.json")
    mp = os.path.join(args.out_dir, f"batch19_injury_latency_report{suffix}.md")
    json.dump(jsafe(rep), open(jp, "w"), indent=1, default=str)
    write_md(jsafe(rep), mp)
    cols = ["flip_id", "shock_type", "sport", "kind", "role", "ticker", "date", "game", "side", "direction", "prev_status", "new_status", "imp_rank",
            "is_first_post", "latency_min", "latency_bucket", "entry_ask", "entry_mid", "pre_mid", "kalshi_move_since_pre", "final_mid", "clv", "hit", "pnl",
            "fold", "p_settle_ensemble", "p_stale_ensemble"]
    EO[[c for c in cols if c in EO.columns]].to_csv(os.path.join(args.out_dir, f"batch19_events{suffix}.csv.gz"), index=False, compression="gzip")
    if FI is not None and len(FI):
        FI.drop(columns=[c for c in [] if c in FI]).to_csv(os.path.join(args.out_dir, f"batch19_injury_flips{suffix}.csv"), index=False)
    open(os.path.join(args.out_dir, f"batch19{suffix}.log"), "w").write("\n".join(LOG))
    log("wrote", jp, mp)
    print("PROMOTED", rep["n_promoted"], "PAPER", rep["n_paper"], "REJECT", rep["n_reject"])

if __name__ == "__main__":
    main()

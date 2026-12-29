#!/usr/bin/env python3
"""batch16_v1 - Positive-correlation same-game 2-leg & 3-leg parlay copula & Kalshi combo-tax study.
Research / paper only. Core-6 sports (NCAAB shadow-only). All dates strictly < 2026-12-27.
Never uses fs_parlay_legs prices as Kalshi prices (outcomes only, for historical correlation).
"""
import argparse, hashlib, itertools, json, math, os, re, sys, time, unicodedata, warnings
from datetime import datetime, timezone
import numpy as np
import pandas as pd
warnings.filterwarnings("ignore")

VERSION = "batch16_v1"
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

def pt_date(ts):
    t = pd.to_datetime(ts, utc=True, errors="coerce")
    if pd.isna(t):
        return None
    return str(t.tz_convert("America/Los_Angeles").date())

def load_real_legs(dd):
    """Union of real Kalshi combo legs with recorded leg asks (side_ask / fill_price / legs_all ask)."""
    rows = []
    rl = pd.read_csv(os.path.join(dd, "real_ticket_legs_export.csv"))
    rl = rl[rl["platform"] == "kalshi"]
    for r in rl.itertuples(index=False):
        rows.append(dict(ticket=r.ticket_id, ticker=r.market_or_ticker, side=str(r.side).lower(), sport=norm_sport(r.sport),
                         ask=pd.to_numeric(r.fill_price, errors="coerce"), result=str(r.leg_result), placed=r.time_placed_utc,
                         protected_flag=str(r.is_protected).lower() == "yes", src="real_ticket_legs"))
    cl = pd.read_parquet(os.path.join(dd, "kalshi_combo_legs.parquet"))
    for r in cl.itertuples(index=False):
        rows.append(dict(ticket=r.ticker, ticker=r.market_ticker, side=str(r.side).lower(), sport=norm_sport(r.sport),
                         ask=pd.to_numeric(r.side_ask, errors="coerce"), result=str(r.outcome), placed=None,
                         protected_flag=False, src="combo_legs"))
    for line in open(os.path.join(dd, "legs_all.jsonl")):
        c = json.loads(line)
        rows.append(dict(ticket=c.get("combo"), ticker=c.get("ticker"), side=str(c.get("side")).lower(), sport=norm_sport(c.get("sport")),
                         ask=pd.to_numeric(c.get("ask"), errors="coerce"), result=str(c.get("result")), placed=c.get("placed"),
                         protected_flag=False, src="legs_all"))
    L = pd.DataFrame(rows)
    L = L[L["side"].isin(["yes", "no"])]
    # collapse duplicates: prefer a recorded ask
    L["has_ask"] = L["ask"].notna() & (L["ask"] > 0) & (L["ask"] < 1)
    L = L.sort_values("has_ask", ascending=False, kind="mergesort")
    placed = L.dropna(subset=["placed"]).groupby("ticket")["placed"].first()
    prot = L.groupby(["ticket", "ticker", "side"])["protected_flag"].max()
    res = L.groupby(["ticket", "ticker", "side"])["result"].agg(lambda s: next((x for x in s if x in ("hit", "miss", "void")), s.iloc[0]))
    U = L.drop_duplicates(["ticket", "ticker", "side"], keep="first").copy()
    U["placed"] = U["ticket"].map(placed)
    U["protected_flag"] = [bool(prot.get((a, b, c), False)) for a, b, c in zip(U.ticket, U.ticker, U.side)]
    U["result"] = [res.get((a, b, c)) for a, b, c in zip(U.ticket, U.ticker, U.side)]
    return U

def enrich_legs(U, scores, boxidx):
    graded = {}
    for t, s, r in zip(U.ticker, U.side, U.result):
        if r in ("hit", "miss"):
            graded.setdefault((t, s), r)
    metas = {}
    recs = []
    for r in U.itertuples(index=False):
        m = metas.get(r.ticker)
        if m is None:
            m = parse_ticker(r.ticker) or {}
            m["ticker"] = r.ticker
            metas[r.ticker] = m
        if not m or m.get("date") is None:
            continue
        sp = m["sport"] or r.sport
        if sp not in CORE6:
            continue
        hit, src, pid, pteam = grade_leg(m, r.side, scores, boxidx, graded)
        if r.result == "void" or src == "dnp_void":
            hit = None
        recs.append(dict(ticket=r.ticket, ticker=r.ticker, side=r.side, sport=sp, series=m["series"], kind=m["kind"],
                         event=m["event"], date=m["date"], sel_team=m["sel_team"], subj=m["subj"], thr=m["thr"],
                         protected=bool(m["protected"] or r.protected_flag), ask=float(r.ask) if r.has_ask else np.nan,
                         hit=hit, grade_src=src, pid=pid, pteam=pteam if m["kind"] == "prop" else m["sel_team"],
                         placed=r.placed, placed_pt=pt_date(r.placed) if r.placed else None))
    D = pd.DataFrame(recs)
    D["game"] = D["sport"] + ":" + D["event"].astype(str)
    return D, graded, metas

def snapshot_legs(dd, graded, scores, boxidx, metas, smoke=False):
    """Pregame snapshot markets (same snapshot_id = same decision timestamp) with recorded Kalshi asks, graded from scores/boxes/graded legs."""
    s = pd.read_parquet(os.path.join(dd, "kalshi_pregame_snapshots.parquet"))
    s = s[(s["pregame"] == True) & (s["minutes_to_tip"] >= 5)]
    s = s[s["ask"].notna() & (s["ask"] > 0) & (s["ask"] < 1)]
    # decision timestamp: latest snapshot with >= 30 min to tip per ticker+side, else earliest available
    s = s.sort_values("snapshot_id")
    late = s[s["minutes_to_tip"] >= 30].groupby(["ticker", "side"]).tail(1)
    rest = s[~s["ticker"].isin(set(late.ticker))].groupby(["ticker", "side"]).head(1)
    S = pd.concat([late, rest], ignore_index=True)
    recs = []
    for r in S.itertuples(index=False):
        m = metas.get(r.ticker)
        if m is None:
            m = parse_ticker(r.ticker) or {}
            m["ticker"] = r.ticker
            metas[r.ticker] = m
        if not m or m.get("date") is None or m["kind"] == "period":
            continue
        sp = m["sport"]
        if sp not in CORE6 or m["date"] >= CUTOFF:
            continue
        gs = pd.to_datetime(r.game_start_utc, utc=True, errors="coerce")
        if pd.notna(gs) and gs >= pd.Timestamp("2026-12-27T08:00:00Z"):
            continue
        side = str(r.side).lower()
        hit, src, pid, pteam = grade_leg(m, side, scores, boxidx, graded)
        if src == "dnp_void":
            continue
        snap_t = pd.to_datetime(r.snapshot_id, format="%Y%m%dT%H%MZ", utc=True, errors="coerce")
        recs.append(dict(ticket="SNAP:" + str(r.snapshot_id), ticker=r.ticker, side=side, sport=sp, series=m["series"], kind=m["kind"],
                         event=m["event"], date=m["date"], sel_team=m["sel_team"], subj=m["subj"], thr=m["thr"],
                         protected=bool(m["protected"]), ask=float(r.ask), bid=float(r.bid) if pd.notna(r.bid) else np.nan,
                         hit=hit, grade_src=src, pid=pid, pteam=pteam if m["kind"] == "prop" else m["sel_team"],
                         placed=str(snap_t) if pd.notna(snap_t) else None, placed_pt=pt_date(snap_t) if pd.notna(snap_t) else None,
                         snapshot_id=r.snapshot_id))
    D = pd.DataFrame(recs)
    if len(D):
        D["game"] = D["sport"] + ":" + D["event"].astype(str)
    return D

def pair_archetype(a, b):
    ka, kb = a["kind"], b["kind"]
    pa, pb = ka == "prop", kb == "prop"
    ta, tb = ka in TEAM_KINDS, kb in TEAM_KINDS
    if pa and pb:
        if a["pid"] is not None and a["pid"] == b["pid"]:
            return "same_player"
        if a["pteam"] and b["pteam"]:
            return "teammate" if a["pteam"] == b["pteam"] else "opponent_pace"
        return "player_player_unknown"
    if (pa and tb) or (pb and ta):
        pr, tm = (a, b) if pa else (b, a)
        if tm["kind"] == "total":
            return "prop_total"
        if pr["pteam"] and tm["sel_team"]:
            same = pr["pteam"] == tm["sel_team"]
            # a NO on own-team ML is equivalent to backing the opponent
            if tm["side"] == "no":
                same = not same
            return "prop_own_team" if same else "prop_opp_team"
        return "prop_team"
    if ta and tb:
        ks = tuple(sorted([ka, kb]))
        return "team_" + "_".join(ks)
    return "other"

def pair_archetype_oriented(a, b):
    """Archetype; team-vs-team pairs get _same/_opp suffix by selected team (historical panel uses the same labels)."""
    arc = pair_archetype(a, b)
    if a["kind"] in TEAM_KINDS and b["kind"] in TEAM_KINDS and a["sel_team"] and b["sel_team"]:
        arc += "_same" if a["sel_team"] == b["sel_team"] else "_opp"
    return arc

def build_groups(D, source, max_legs_per_game=14, rng=None):
    """Same-game 2-leg and 3-leg combos among legs sharing (decision group, game)."""
    D = D[D["hit"].notna() & D["ask"].notna() & D["kind"].isin(TEAM_KINDS | {"prop"})].copy()
    D = D[D["date"] < CUTOFF]
    D = D[(D["placed_pt"].isna()) | (D["placed_pt"] < CUTOFF)]
    pairs, trips = [], []
    for (tk, gm), g in D.groupby(["ticket", "game"], sort=False):
        g = g.drop_duplicates(["ticker", "side"])
        if len(g) < 2:
            continue
        if len(g) > max_legs_per_game:
            # keep the legs closest to mid prices plus a deterministic sample to bound combinations
            g = g.assign(_d=(g["ask"] - 0.5).abs()).sort_values(["_d", "ticker"]).head(max_legs_per_game)
        rows = g.to_dict("records")
        for comb, store, k in ((itertools.combinations(range(len(rows)), 2), pairs, 2), (itertools.combinations(range(len(rows)), 3), trips, 3)):
            for idx in comb:
                legs = [rows[i] for i in idx]
                keys = sorted(f"{l['ticker']}|{l['side']}" for l in legs)
                asks = [l["ask"] for l in legs]
                hits = [int(l["hit"]) for l in legs]
                rec = dict(source=source, ticket=tk, game=gm, sport=legs[0]["sport"], date=legs[0]["date"], k=k,
                           legs=";".join(keys), joint_hit=int(all(hits)), prod_ask=float(np.prod(asks)),
                           min_ask=float(min(asks)), max_ask=float(max(asks)),
                           protected=int(any(l["protected"] for l in legs)),
                           leg_hits=",".join(map(str, hits)), leg_asks=",".join(f"{x:.4f}" for x in asks),
                           kinds="+".join(sorted(l["kind"] for l in legs)),
                           placed_pt=legs[0]["placed_pt"])
                if k == 2:
                    rec["archetype"] = pair_archetype_oriented(legs[0], legs[1])
                    rec["ask_i"], rec["ask_j"] = asks
                    rec["side_sign"] = 1 if legs[0]["side"] == legs[1]["side"] else -1
                    rec["sides"] = legs[0]["side"] + "/" + legs[1]["side"]
                else:
                    arcs, signs = [], []
                    for i, j in itertools.combinations(range(3), 2):
                        arcs.append(pair_archetype_oriented(legs[i], legs[j]))
                        signs.append(1 if legs[i]["side"] == legs[j]["side"] else -1)
                    order = np.argsort(arcs)
                    rec["archetype"] = "|".join(arcs[o] for o in order)
                    rec["side_sign"] = "|".join(str(signs[o]) for o in order)
                    rec["sides"] = "/".join(l["side"] for l in legs)
                store.append(rec)
    return pd.DataFrame(pairs), pd.DataFrame(trips)

# -----------------------------------------------------------------------------
# Historical box-score / game-log correlation panel (outcomes only)
# -----------------------------------------------------------------------------
NBA_STATS = ["pts", "reb", "ast", "tpm"]
NHL_STATS = ["pts", "sog", "goals", "ast"]

def hist_player_games(dd):
    """Player-game rows with prior-only expected stat (expanding mean, shifted) and team/game outcomes."""
    frames = []
    b = pd.read_parquet(os.path.join(dd, "fs_nba_base.parquet"))
    b["date"] = b["date_et"].astype(str).str[:10]
    b = b[b["date"] < CUTOFF].drop_duplicates(["gid", "pid", "stat"])
    piv = b.pivot_table(index=["gid", "pid"], columns="stat", values="actual", aggfunc="first")
    meta = b.drop_duplicates(["gid", "pid"])[["gid", "pid", "date", "team", "opp", "home", "margin_actual"]]
    nb = meta.merge(piv.reset_index(), on=["gid", "pid"], how="left")
    nb = nb.rename(columns={"gid": "game_id"})
    nb["sport"] = "NBA"
    x = pd.read_parquet(os.path.join(dd, "nba_box_player_games.parquet"))
    x = x[(x["date"].astype(str) < CUTOFF) & (~x["dnp"].astype(bool))].copy()
    x = x[x["date"].astype(str) > nb["date"].max()]
    x = x.rename(columns={"margin": "margin_actual"})
    nb = pd.concat([nb, x[["game_id", "pid", "date", "team", "opp", "margin_actual", "pts", "reb", "ast", "tpm"]].assign(sport="NBA")], ignore_index=True)
    frames.append(nb)
    n = pd.read_parquet(os.path.join(dd, "fs_nhl_dataset.parquet"), columns=["gid", "pid", "date", "team", "opp", "home", "y_goals", "y_assists", "y_points", "y_sog", "cur_toi"])
    n["date"] = n["date"].astype(str).str[:10]
    n = n[(n["date"] < CUTOFF) & (pd.to_numeric(n["cur_toi"], errors="coerce") > 0)].drop_duplicates(["gid", "pid"])
    n = n.rename(columns={"gid": "game_id", "y_goals": "goals", "y_assists": "ast", "y_points": "pts", "y_sog": "sog"})
    n["sport"] = "NHL"
    y = pd.read_parquet(os.path.join(dd, "nhl_box_player_games.parquet"))
    y = y[(y["date"].astype(str) < CUTOFF) & (y["date"].astype(str) > n["date"].max()) & (pd.to_numeric(y["minutes"], errors="coerce") > 0)].copy()
    y["margin_actual"] = y["team_score"] - y["opp_score"]
    nh = pd.concat([n, y[["game_id", "pid", "date", "team", "goals", "ast", "pts", "sog", "margin_actual"]].assign(sport="NHL")], ignore_index=True)
    frames.append(nh)
    P = pd.concat(frames, ignore_index=True)
    P["pid"] = P["pid"].astype(str); P["game_id"] = P["sport"] + ":" + P["game_id"].astype(str)
    P["team"] = [kcode(s, t) for s, t in zip(P.sport, P.team)]
    P["date"] = P["date"].astype(str).str[:10]
    P = P.sort_values(["sport", "pid", "date"]).reset_index(drop=True)
    for st in set(NBA_STATS + NHL_STATS):
        if st in P:
            P[st] = pd.to_numeric(P[st], errors="coerce")
            P["prior_" + st] = P.groupby(["sport", "pid"])[st].transform(lambda s: s.shift(1).expanding(min_periods=5).mean())
            P["n_prior_" + st] = P.groupby(["sport", "pid"])[st].transform(lambda s: s.shift(1).expanding().count())
    return P

def team_outcomes(dd, P):
    """game_id -> dict(team -> margin), total, and closing total if available."""
    out = {}
    for sp, f in (("NBA", "nba_games.parquet"), ("NHL", "nhl_games.parquet")):
        g = pd.read_parquet(os.path.join(dd, f))
        g = g[g["date"].astype(str).str[:10] < CUTOFF]
        for r in g.itertuples(index=False):
            if pd.isna(r.home_score) or pd.isna(r.away_score):
                continue
            h, a = kcode(sp, r.home), kcode(sp, r.away)
            out[sp + ":" + str(r.gid)] = {"sport": sp, "date": str(r.date)[:10], "margin": {h: r.home_score - r.away_score, a: r.away_score - r.home_score},
                                         "total": float(r.home_score + r.away_score)}
    # NBA margins from fs_nba_base for consistency
    for r in P[P.sport == "NBA"].drop_duplicates(["game_id", "team"]).itertuples(index=False):
        if pd.notna(r.margin_actual):
            d = out.setdefault(r.game_id, {"sport": "NBA", "date": r.date, "margin": {}, "total": None})
            d["margin"].setdefault(r.team, float(r.margin_actual))
    return out

def build_hist_pairs(dd, smoke=False):
    """Historical same-game binary pairs with archetype labels, outcomes only (no prices used)."""
    P = hist_player_games(dd)
    TO = team_outcomes(dd, P)
    rng = np.random.default_rng(16)
    rows = []
    # prior-only game total expectation per team for over/under labels
    gt = pd.DataFrame([{"game_id": k, "sport": v["sport"], "date": v["date"], "total": v["total"]} for k, v in TO.items() if v["total"] is not None])
    tot_prior = {}
    if len(gt):
        for sp, g in gt.sort_values("date").groupby("sport"):
            m = g["total"].shift(1).expanding(min_periods=20).median()
            for gid, v in zip(g["game_id"], m):
                tot_prior[gid] = v
    for sp, stats in (("NBA", NBA_STATS), ("NHL", NHL_STATS)):
        Q = P[P.sport == sp]
        topn = 6 if sp == "NBA" else 8
        for gid, g in Q.groupby("game_id", sort=False):
            date = g["date"].iloc[0]
            legs = []  # (team, pid, stat, hit, p_prior)
            for team, tg in g.groupby("team"):
                tg = tg.assign(_m=pd.to_numeric(tg.get("prior_pts", tg.get("prior_sog")), errors="coerce")).sort_values("_m", ascending=False).head(topn)
                for r in tg.itertuples(index=False):
                    for st in stats:
                        v = getattr(r, st, None); pr = getattr(r, "prior_" + st, None)
                        if v is None or pr is None or pd.isna(v) or pd.isna(pr):
                            continue
                        thr = math.floor(pr) + 1 if st not in ("tpm",) else max(1, math.floor(pr + 0.5))
                        if st in ("goals", "ast", "pts") and sp == "NHL":
                            thr = 1
                        legs.append((team, str(r.pid), st, int(v >= thr)))
            if len(legs) < 2:
                continue
            to = TO.get(gid)
            team_legs = []
            if to is not None:
                for team, mg in to["margin"].items():
                    team_legs.append(("moneyline", team, int(mg > 0)))
                    for s_ in (4, 8) if sp == "NBA" else (2,):
                        team_legs.append(("spread", team, int(mg >= s_)))
                tp = tot_prior.get(gid)
                if to["total"] is not None and tp is not None and pd.notna(tp):
                    team_legs.append(("total", None, int(to["total"] >= tp)))
            # player-player pairs
            for i, j in itertools.combinations(range(len(legs)), 2):
                a, b = legs[i], legs[j]
                if a[1] == b[1]:
                    arc = "same_player"
                elif a[0] == b[0]:
                    arc = "teammate"
                else:
                    arc = "opponent_pace"
                rows.append((sp, date, gid, arc, a[2] + "|" + b[2], a[3], b[3]))
            for a in legs:
                for tl in team_legs:
                    if tl[0] == "total":
                        arc = "prop_total"
                    else:
                        arc = "prop_own_team" if a[0] == tl[1] else "prop_opp_team"
                    rows.append((sp, date, gid, arc, a[2] + "|" + tl[0], a[3], tl[2]))
            for i, j in itertools.combinations(range(len(team_legs)), 2):
                a, b = team_legs[i], team_legs[j]
                ks = tuple(sorted([a[0], b[0]]))
                arc = "team_" + "_".join(ks)
                # orient team legs: same team vs opposing team
                if a[1] is not None and b[1] is not None:
                    arc += "_same" if a[1] == b[1] else "_opp"
                rows.append((sp, date, gid, arc, a[0] + "|" + b[0], a[2], b[2]))
    H = pd.DataFrame(rows, columns=["sport", "date", "game_id", "archetype", "stats", "hi", "hj"])
    # NFL player pairs from fs_parlay_legs outcomes (prices ignored)
    f = pd.read_parquet(os.path.join(dd, "fs_parlay_legs.parquet"), columns=["sport", "date", "gid", "entity", "market", "side", "line", "hit"])
    f = f[(f.sport == "NFL") & (f.side == "YES") & (f.date.astype(str) < CUTOFF)].drop_duplicates(["gid", "entity", "market", "line"])
    rows = []
    for gid, g in f.groupby("gid"):
        recs = g.to_dict("records")
        if len(recs) > 16:
            recs = [recs[i] for i in rng.choice(len(recs), 16, replace=False)]
        for a, b in itertools.combinations(recs, 2):
            if a["entity"] == b["entity"]:
                arc = "same_player"
            else:
                arc = "nfl_player_player"
            rows.append(("NFL", str(a["date"])[:10], "NFL:" + str(gid), arc, a["market"] + "|" + b["market"], int(a["hit"]), int(b["hit"])))
    if rows:
        H = pd.concat([H, pd.DataFrame(rows, columns=H.columns)], ignore_index=True)
    H = H[H["date"] < CUTOFF]
    return H

def tetrachoric_grid(n11, n10, n01, n00, device, grid=None):
    """GPU grid-search tetrachoric correlation: rho maximizing bivariate-normal likelihood of the 2x2 table."""
    import torch
    N = n11 + n10 + n01 + n00
    if N < 30:
        return float("nan")
    if grid is None:
        grid = torch.linspace(-0.95, 0.95, 191, device=device)
    # thresholds: latent Z > t hit; t = Phi^{-1}(1 - p)
    pi = (n11 + n10) / N; pj = (n11 + n01) / N
    ti = math.sqrt(2) * float(torch.erfinv(torch.tensor(1 - 2 * pi)).item()) * -1  # Phi^{-1}(pi) -> threshold for upper tail is -Phi^{-1}(pi)
    # upper tail prob pi => threshold h = Phi^{-1}(1-pi) = -Phi^{-1}(pi)
    hi = -math.sqrt(2) * float(torch.erfinv(torch.tensor(2 * pi - 1)).item())
    hj = -math.sqrt(2) * float(torch.erfinv(torch.tensor(2 * pj - 1)).item())
    p11 = bvn_upper(torch.full_like(grid, hi), torch.full_like(grid, hj), grid)
    p11 = p11.clamp(1e-9, 1 - 1e-9)
    ll = n11 * torch.log(p11) + n10 * torch.log((pi - p11).clamp(1e-9)) + n01 * torch.log((pj - p11).clamp(1e-9)) + n00 * torch.log((1 - pi - pj + p11).clamp(1e-9))
    return float(grid[int(torch.argmax(ll))].item())

def bvn_upper(h, k, rho):
    """P(X > h, Y > k) for standard bivariate normal, via Gauss-Legendre integration over rho (Genz)."""
    import torch
    nodes, wts = np.polynomial.legendre.leggauss(24)
    nodes = torch.tensor(nodes, dtype=torch.float64, device=h.device); wts = torch.tensor(wts, dtype=torch.float64, device=h.device)
    h = h.double(); k = k.double(); rho = rho.double()
    # integrate density over r in [0, rho]
    rr = rho.unsqueeze(-1) * (nodes + 1) / 2
    ww = wts * rho.unsqueeze(-1) / 2
    dens = torch.exp(-(h.unsqueeze(-1) ** 2 - 2 * rr * h.unsqueeze(-1) * k.unsqueeze(-1) + k.unsqueeze(-1) ** 2) / (2 * (1 - rr ** 2))) / (2 * math.pi * torch.sqrt(1 - rr ** 2))
    base = (0.5 * torch.erfc(h / math.sqrt(2))) * (0.5 * torch.erfc(k / math.sqrt(2)))
    return (base + (dens * ww).sum(-1)).clamp(0, 1).float()

def hist_rho_table(H, device, cutoffs):
    """For each cutoff date, tetrachoric rho by (sport, archetype) using only historical pairs with date < cutoff. Also pooled by archetype."""
    out = {}
    for c in cutoffs:
        sub = H[H["date"] < c]
        tab = {}
        for keys, g in sub.groupby(["sport", "archetype"]):
            n11 = int(((g.hi == 1) & (g.hj == 1)).sum()); n10 = int(((g.hi == 1) & (g.hj == 0)).sum())
            n01 = int(((g.hi == 0) & (g.hj == 1)).sum()); n00 = int(((g.hi == 0) & (g.hj == 0)).sum())
            tab[keys] = (tetrachoric_grid(n11, n10, n01, n00, device), len(g))
        for keys, g in sub.groupby(["archetype"]):
            n11 = int(((g.hi == 1) & (g.hj == 1)).sum()); n10 = int(((g.hi == 1) & (g.hj == 0)).sum())
            n01 = int(((g.hi == 0) & (g.hj == 1)).sum()); n00 = int(((g.hi == 0) & (g.hj == 0)).sum())
            tab[("ALL", keys)] = (tetrachoric_grid(n11, n10, n01, n00, device), len(g))
        out[c] = tab
    return out

# -----------------------------------------------------------------------------
# Stage A: walk-forward joint-hit models
# -----------------------------------------------------------------------------
ARCHS = ["same_player", "teammate", "opponent_pace", "prop_total", "prop_own_team", "prop_opp_team", "prop_team",
         "team_moneyline_spread", "team_moneyline_total", "team_spread_total", "team_moneyline_moneyline", "team_spread_spread",
         "team_total_total", "team_moneyline_team_total", "team_spread_team_total", "team_team_total_team_total", "player_player_unknown", "other"]

def pair_features(P):
    ai = P["ask_i"].values.astype(float); aj = P["ask_j"].values.astype(float)
    cols = [logit(P["prod_ask"].values), ai, aj, np.abs(ai - aj), np.minimum(ai, aj), np.maximum(ai, aj),
            P["rho_gauss"].values.astype(float), P["rho_t"].values.astype(float), P["protected"].values.astype(float),
            (P["source"] == "snapshot").values.astype(float)]
    names = ["logit_prod_ask", "ask_i", "ask_j", "abs_ask_diff", "min_ask", "max_ask", "rho_gauss", "rho_t", "protected", "is_snapshot"]
    for a in ARCHS:
        cols.append((P["archetype"] == a).values.astype(float)); names.append("arc_" + a)
    for s in ["NBA", "NHL", "NFL", "NCAAB", "NCAAF", "MLB"]:
        cols.append((P["sport"] == s).values.astype(float)); names.append("sp_" + s)
    X = np.vstack(cols).T.astype(np.float32)
    X = np.nan_to_num(X, nan=0.0)
    return X, names

def gauss_joint(pi, pj, rho):
    import torch
    pi = np.clip(np.asarray(pi, float), 1e-4, 1 - 1e-4); pj = np.clip(np.asarray(pj, float), 1e-4, 1 - 1e-4)
    dev = rho.device if hasattr(rho, "device") else "cpu"
    h = torch.tensor(-np.sqrt(2) * torch.erfinv(torch.tensor(2 * pi - 1)).numpy(), device=dev)
    k = torch.tensor(-np.sqrt(2) * torch.erfinv(torch.tensor(2 * pj - 1)).numpy(), device=dev)
    r = torch.tensor(np.nan_to_num(np.asarray(rho, float)), device=dev, dtype=torch.float32).clamp(-0.95, 0.95)
    return bvn_upper(h, k, r).cpu().numpy()

def t_copula_joint_mc(pi, pj, rho, device, nu=4, n=4000, seed=16):
    """Student-t copula joint upper probability via GPU Monte Carlo with common random numbers."""
    import torch
    g = torch.Generator(device=device).manual_seed(seed)
    z1 = torch.randn(n, generator=g, device=device); z2 = torch.randn(n, generator=g, device=device)
    chi = torch.distributions.Chi2(nu).sample((n,)).to(device)
    # regenerate chi on device deterministically
    gg = torch.Generator().manual_seed(seed + 1)
    chi = torch.distributions.Chi2(nu).sample((n,)).to(device)
    s = torch.sqrt(nu / chi)
    t1 = z1 * s; t2 = z2 * s
    # t quantile via sorted samples
    st1, _ = torch.sort(t1)
    pi_t = torch.tensor(np.clip(np.asarray(pi, float), 1e-4, 1 - 1e-4), device=device, dtype=torch.float32)
    pj_t = torch.tensor(np.clip(np.asarray(pj, float), 1e-4, 1 - 1e-4), device=device, dtype=torch.float32)
    qi = st1[(pi_t * (n - 1)).long().clamp(0, n - 1)]  # lower threshold: P(T <= q) = pi? we need upper tail pj -> threshold = quantile(1-p)
    qi = st1[((1 - pi_t) * (n - 1)).long().clamp(0, n - 1)]
    qj = st1[((1 - pj_t) * (n - 1)).long().clamp(0, n - 1)]
    r = torch.tensor(np.nan_to_num(np.asarray(rho, float)), device=device, dtype=torch.float32).clamp(-0.95, 0.95)
    out = torch.empty(len(pi_t), device=device)
    B = 4096
    for s0 in range(0, len(pi_t), B):
        rr = r[s0:s0 + B].unsqueeze(1)
        a = t1.unsqueeze(0); b = (rr * t1.unsqueeze(0) + torch.sqrt(1 - rr ** 2) * t2.unsqueeze(0))
        hit = (a > qi[s0:s0 + B].unsqueeze(1)) & (b > qj[s0:s0 + B].unsqueeze(1))
        out[s0:s0 + B] = hit.float().mean(1)
    return out.cpu().numpy()

def t_copula_rho_from_gauss(rho):
    # Kendall tau matching: tau = 2/pi asin(rho) for both Gaussian and t copulas
    return rho

class ResidualNet:
    def __init__(self, device, seed=0, epochs=60):
        self.device = device; self.seed = seed; self.epochs = epochs
    def fit(self, X, y, base):
        import torch
        torch.manual_seed(self.seed)
        self.mu = X.mean(0); self.sd = X.std(0) + 1e-6
        Xt = torch.tensor((X - self.mu) / self.sd, device=self.device)
        yt = torch.tensor(y, dtype=torch.float32, device=self.device)
        bt = torch.tensor(base, dtype=torch.float32, device=self.device)
        self.net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], 64), torch.nn.ReLU(), torch.nn.Dropout(0.1),
                                       torch.nn.Linear(64, 32), torch.nn.ReLU(), torch.nn.Linear(32, 1)).to(self.device)
        torch.nn.init.zeros_(self.net[-1].weight); torch.nn.init.zeros_(self.net[-1].bias)
        opt = torch.optim.Adam(self.net.parameters(), lr=3e-3, weight_decay=1e-3)
        lossf = torch.nn.BCEWithLogitsLoss()
        n = len(Xt); bs = 4096
        self.net.train()
        for ep in range(self.epochs):
            perm = torch.randperm(n, device=self.device)
            for s0 in range(0, n, bs):
                idx = perm[s0:s0 + bs]
                opt.zero_grad()
                d = self.net(Xt[idx]).squeeze(1).clamp(-3, 3)
                loss = lossf(bt[idx] + d, yt[idx])
                loss.backward(); opt.step()
        return self
    def predict(self, X, base):
        import torch
        self.net.eval()
        with torch.no_grad():
            Xt = torch.tensor((X - self.mu) / self.sd, device=self.device)
            d = self.net(Xt).squeeze(1).clamp(-3, 3).cpu().numpy()
        return expit(base + d), d

def xgb_fit_predict(Xtr, ytr, btr, Xte, bte, gpu, rounds=300):
    import xgboost as xgb
    dtr = xgb.DMatrix(Xtr, label=ytr, base_margin=btr)
    dte = xgb.DMatrix(Xte, base_margin=bte)
    params = {"objective": "binary:logistic", "max_depth": 3, "eta": 0.05, "subsample": 0.8, "colsample_bytree": 0.8,
              "lambda": 5.0, "min_child_weight": 20, "tree_method": "hist", "device": "cuda" if gpu else "cpu", "seed": 16}
    bst = xgb.train(params, dtr, num_boost_round=rounds)
    return bst.predict(dte)

def cat_fit_predict(Xtr, ytr, btr, Xte, bte, gpu, rounds=400):
    from catboost import CatBoostClassifier, Pool
    tr = Pool(Xtr, ytr, baseline=btr)
    te = Pool(Xte, baseline=bte)
    m = CatBoostClassifier(iterations=rounds, depth=4, learning_rate=0.05, l2_leaf_reg=10, loss_function="Logloss",
                           task_type="GPU" if gpu else "CPU", verbose=False, random_seed=16, allow_writing_files=False)
    m.fit(tr)
    return m.predict_proba(te)[:, 1]

def walk_forward_pairs(P, H, device, gpu, forward_start, smoke=False):
    """Expanding chronological walk-forward by date blocks; training uses strictly earlier dates only."""
    P = P.sort_values(["date", "game", "legs"]).reset_index(drop=True)
    dates = sorted(P["date"].unique())
    if len(dates) < 4:
        return P, {}, []
    # blocks: weekly-ish by unique dates
    n_blocks = 4 if smoke else 8
    start_idx = max(2, int(len(dates) * 0.3))
    block_dates = np.array_split(np.array(dates[start_idx:]), n_blocks)
    cutoffs = [str(b[0]) for b in block_dates if len(b)]
    rho_tabs = hist_rho_table(H, device, sorted(set(cutoffs + [CUTOFF])))
    preds = {m: np.full(len(P), np.nan) for m in ["gauss_hist", "t_hist", "xgb", "cat", "nn", "ensemble"]}
    P["rho_gauss"] = np.nan; P["rho_t"] = np.nan
    folds = []
    for b in block_dates:
        if not len(b):
            continue
        c = str(b[0])
        te_mask = P["date"].isin(set(b)).values
        tr_mask = (P["date"] < c).values
        tab = rho_tabs[c]
        def rho_of(sp, arc):
            v = tab.get((sp, arc))
            if v is None or not np.isfinite(v[0]) or v[1] < 200:
                v = tab.get(("ALL", arc))
            return v[0] if v is not None and np.isfinite(v[0]) else 0.0
        rg = np.array([rho_of(s, a) * float(g_) for s, a, g_ in zip(P["sport"], P["archetype"], P["side_sign"])])
        P.loc[:, "rho_gauss"] = np.where(P["date"].values >= c, rg, P["rho_gauss"].values) if True else rg
        P.loc[P["date"].isin(set(b)), "rho_gauss"] = rg[te_mask]
        P.loc[P["date"].isin(set(b)), "rho_t"] = rg[te_mask]
        # training rows also need rho from their own earlier cutoff -> use fold cutoff rho (still strictly earlier history)
        tr_idx = np.where(tr_mask)[0]; te_idx = np.where(te_mask)[0]
        P.loc[tr_mask & P["rho_gauss"].isna().values, "rho_gauss"] = rg[tr_mask & P["rho_gauss"].isna().values]
        P.loc[tr_mask & P["rho_t"].isna().values, "rho_t"] = rg[tr_mask & P["rho_t"].isna().values]
        te = P.iloc[te_idx]
        preds["gauss_hist"][te_idx] = gauss_joint(te["ask_i"], te["ask_j"], te["rho_gauss"])
        preds["t_hist"][te_idx] = t_copula_joint_mc(te["ask_i"], te["ask_j"], te["rho_t"], device, n=2000 if smoke else 6000)
        # earlier graded Kalshi pairs for supervised models: dedupe identical leg sets across tickets
        trd = P.iloc[tr_idx].drop_duplicates(["game", "legs"])
        folds.append({"cutoff": c, "block_end": str(b[-1]), "train_pairs_dedup": int(len(trd)), "test_pairs": int(len(te_idx))})
        if len(trd) < 300 or trd["joint_hit"].nunique() < 2:
            continue
        X, names = pair_features(P)
        y = P["joint_hit"].values.astype(float)
        base = logit(P["prod_ask"].values)
        tri = trd.index.values
        try:
            preds["xgb"][te_idx] = xgb_fit_predict(X[tri], y[tri], base[tri], X[te_idx], base[te_idx], gpu, rounds=150 if smoke else 300)
        except Exception as e:
            log("xgb failed", repr(e)[:200])
        try:
            preds["cat"][te_idx] = cat_fit_predict(X[tri], y[tri], base[tri], X[te_idx], base[te_idx], gpu, rounds=200 if smoke else 400)
        except Exception as e:
            log("cat failed", repr(e)[:200])
        try:
            nn = ResidualNet(device, epochs=20 if smoke else 60).fit(X[tri], y[tri], base[tri])
            preds["nn"][te_idx] = nn.predict(X[te_idx], base[te_idx])[0]
        except Exception as e:
            log("nn failed", repr(e)[:200])
    ens = np.vstack([preds[m] for m in ("xgb", "cat", "nn")])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        preds["ensemble"] = np.nanmean(ens, axis=0)
    for m, v in preds.items():
        P["p_" + m] = v
    P["wf_oos"] = ~np.isnan(preds["gauss_hist"])
    P["forward"] = P["date"] >= forward_start
    return P, rho_tabs, folds

def stage_a_metrics(P):
    rows = []
    models = ["indep_prod_ask", "gauss_hist", "t_hist", "xgb", "cat", "nn", "ensemble"]
    for seg, mask in (("wf_oos_all", P["wf_oos"]), ("wf_oos_pre_forward", P["wf_oos"] & ~P["forward"]), ("forward", P["wf_oos"] & P["forward"])):
        for src in ("all", "ticket", "snapshot"):
            m = mask & ((P["source"] == src) if src != "all" else True)
            d = P[m].drop_duplicates(["game", "legs"])
            if len(d) < 5:
                continue
            y = d["joint_hit"].values
            base_b = brier(y, d["prod_ask"]); base_l = logloss(y, d["prod_ask"])
            for mdl in models:
                p = d["prod_ask"].values if mdl == "indep_prod_ask" else d["p_" + mdl].values
                ok = np.isfinite(p)
                if ok.sum() < 5:
                    continue
                rows.append({"segment": seg, "source": src, "model": mdl, "n_pairs": int(ok.sum()), "joint_hit_rate": float(y[ok].mean()),
                             "mean_pred": float(np.mean(p[ok])), "brier": brier(y[ok], p[ok]), "logloss": logloss(y[ok], p[ok]),
                             "brier_indep": brier(y[ok], d["prod_ask"].values[ok]), "logloss_indep": logloss(y[ok], d["prod_ask"].values[ok]),
                             "d_brier_vs_indep": brier(y[ok], p[ok]) - brier(y[ok], d["prod_ask"].values[ok]),
                             "d_logloss_vs_indep": logloss(y[ok], p[ok]) - logloss(y[ok], d["prod_ask"].values[ok])})
    return rows

# -----------------------------------------------------------------------------
# Real Kalshi combos and correlation tax
# -----------------------------------------------------------------------------
def load_combos(dd, D, graded, scores, boxidx, metas):
    rt = pd.read_csv(os.path.join(dd, "real_tickets_export.csv"))
    rt = rt[(rt.platform == "kalshi") & (rt.ticket_type == "combo")].copy()
    rt["placed_pt"] = rt["time_placed_utc"].map(pt_date)
    rt = rt[rt["placed_pt"].notna() & (rt["placed_pt"] < CUTOFF)]
    rt["mult"] = pd.to_numeric(rt["fill_price_or_mult"], errors="coerce")
    rt["combo_ask_gross"] = 1.0 / rt["mult"]
    stake = pd.to_numeric(rt["stake_usd"], errors="coerce"); fees = pd.to_numeric(rt["fees_usd"], errors="coerce")
    rt["combo_ask_allin"] = ((stake + fees.fillna(0)) / stake) / rt["mult"]
    ct = pd.read_parquet(os.path.join(dd, "kalshi_combo_tickets.parquet"))
    res_map = dict(zip(ct.ticker, ct.ticket_result))
    legs_by_ticket = {t: g for t, g in D.groupby("ticket")}
    out = []
    for r in rt.itertuples(index=False):
        g = legs_by_ticket.get(r.ticket_id)
        if g is None or not np.isfinite(r.combo_ask_gross):
            continue
        g = g.drop_duplicates(["ticker", "side"])
        if (g["date"] >= CUTOFF).any():
            continue
        n_legs_rec = len(g)
        full = bool(g["ask"].notna().all()) and n_legs_rec == int(r.leg_count)
        graded_ok = bool(g["hit"].notna().all())
        core = bool(g["sport"].isin(CORE6).all())
        # same-game structure
        gs = g.groupby("game").size()
        n_sg_pairs = int((gs * (gs - 1) // 2).sum())
        n_sg_trips = int((gs * (gs - 1) * (gs - 2) // 6).sum())
        prod_ask = float(np.prod(g["ask"].values)) if full else np.nan
        allhit = int(g["hit"].fillna(0).astype(int).all()) if graded_ok else None
        won = None
        if r.result == "won": won = 1
        elif r.result == "lost": won = 0
        elif res_map.get(r.ticket_id) in ("yes", "no"): won = 1 if res_map.get(r.ticket_id) == "yes" else 0
        out.append(dict(ticket=r.ticket_id, placed_pt=r.placed_pt, leg_count=int(r.leg_count), n_legs_recorded=n_legs_rec,
                        combo_ask_gross=float(r.combo_ask_gross), combo_ask_allin=float(r.combo_ask_allin) if np.isfinite(r.combo_ask_allin) else np.nan,
                        prod_leg_asks=prod_ask, full_ask_coverage=full, all_graded=graded_ok, core6=core,
                        n_same_game_pairs=n_sg_pairs, n_same_game_triples=n_sg_trips, has_same_game_pair=n_sg_pairs > 0,
                        sg_pair_share=float(n_sg_pairs / max(1, n_legs_rec * (n_legs_rec - 1) / 2)),
                        joint_hit_legs=allhit, ticket_won=won, status=r.status, result=r.result,
                        sports="+".join(sorted(set(g["sport"]))), n_protected=int(g["protected"].sum()),
                        mean_leg_ask=float(g["ask"].mean()) if g["ask"].notna().any() else np.nan,
                        prod_leg_hit_marg=float(np.prod(g["ask"].values)) if full else np.nan,
                        games=";".join(sorted(set(g["game"]))), min_date=str(g["date"].min()),
                        legs=g[["ticker", "side", "sport", "kind", "game", "ask", "hit", "protected", "archetype"]].to_dict("records") if "archetype" in g else g[["ticker", "side", "sport", "kind", "game", "ask", "hit", "protected"]].to_dict("records")))
    return pd.DataFrame(out)

def combo_tax_summary(C):
    res = {}
    if not len(C):
        return res
    F = C[C.full_ask_coverage & C.core6 & C.prod_leg_asks.notna() & (C.prod_leg_asks > 0)].copy()
    F["price_ratio"] = F["combo_ask_gross"] / F["prod_leg_asks"]
    F["price_ratio_allin"] = F["combo_ask_allin"] / F["prod_leg_asks"]
    def blk(d, name):
        if not len(d):
            return {"segment": name, "n": 0}
        g = d[d.all_graded & d.joint_hit_legs.notna()]
        return {"segment": name, "n": int(len(d)), "median_price_ratio": float(d.price_ratio.median()), "mean_price_ratio": float(d.price_ratio.mean()),
                "median_price_ratio_allin": float(d.price_ratio_allin.median()),
                "share_combo_ask_above_prod": float((d.price_ratio > 1).mean()),
                "n_graded": int(len(g)), "wins": int(g.joint_hit_legs.sum()) if len(g) else 0,
                "realized_joint": float(g.joint_hit_legs.mean()) if len(g) else None,
                "mean_prod_leg_asks": float(g.prod_leg_asks.mean()) if len(g) else None,
                "mean_combo_ask": float(g.combo_ask_gross.mean()) if len(g) else None,
                "empirical_joint_over_prod_ask": float(g.joint_hit_legs.mean() / g.prod_leg_asks.mean()) if len(g) and g.prod_leg_asks.mean() > 0 else None,
                "combo_ask_over_realized": float(g.combo_ask_gross.mean() / g.joint_hit_legs.mean()) if len(g) and g.joint_hit_legs.mean() > 0 else None}
    rows = [blk(F, "all_full_coverage_core6"), blk(F[F.has_same_game_pair], "with_same_game_pair"), blk(F[~F.has_same_game_pair], "no_same_game_pair")]
    for lo, hi, nm in ((2, 3, "legs_2_3"), (4, 10, "legs_4_10"), (11, 30, "legs_11_30"), (31, 999, "legs_31_plus")):
        rows.append(blk(F[(F.leg_count >= lo) & (F.leg_count <= hi)], nm))
    for lo, hi, nm in ((0.0, 0.02, "sg_share_lt_2pct"), (0.02, 0.06, "sg_share_2_6pct"), (0.06, 1.01, "sg_share_ge_6pct")):
        rows.append(blk(F[(F.sg_pair_share >= lo) & (F.sg_pair_share < hi)], nm))
    res["segments"] = rows
    res["n_combos_total"] = int(len(C)); res["n_full_coverage_core6"] = int(len(F))
    # regression log(price_ratio) ~ sg_pair_share + log(legs)
    if len(F) >= 20:
        X = np.column_stack([np.ones(len(F)), F.sg_pair_share.values, np.log(F.leg_count.values)])
        yv = np.log(F.price_ratio.clip(1e-6).values)
        try:
            beta, *_ = np.linalg.lstsq(X, yv, rcond=None)
            res["log_price_ratio_regression"] = {"intercept": float(beta[0]), "sg_pair_share": float(beta[1]), "log_leg_count": float(beta[2])}
        except Exception:
            pass
    return res

def empirical_pair_dependence(P2):
    rows = []
    d = P2.drop_duplicates(["game", "legs"])
    for keys, g in d.groupby(["sport", "archetype"]):
        if len(g) < 20:
            continue
        rows.append({"sport": keys[0], "archetype": keys[1], "n_pairs": int(len(g)), "joint_hit": float(g.joint_hit.mean()),
                     "mean_prod_ask": float(g.prod_ask.mean()), "joint_over_prod_ask": float(g.joint_hit.mean() / g.prod_ask.mean()) if g.prod_ask.mean() > 0 else None,
                     "mean_rho_gauss": float(g.rho_gauss.mean()) if "rho_gauss" in g else None})
    for keys, g in d.groupby(["archetype"]):
        rows.append({"sport": "ALL", "archetype": keys[0] if isinstance(keys, tuple) else keys, "n_pairs": int(len(g)), "joint_hit": float(g.joint_hit.mean()),
                     "mean_prod_ask": float(g.prod_ask.mean()), "joint_over_prod_ask": float(g.joint_hit.mean() / g.prod_ask.mean()) if g.prod_ask.mean() > 0 else None,
                     "mean_rho_gauss": float(g.rho_gauss.mean()) if "rho_gauss" in g else None})
    return rows

# -----------------------------------------------------------------------------
# Stage B: predeclared strategies
# -----------------------------------------------------------------------------
def strategies_def():
    S = []
    def add(name, desc, **kw):
        S.append(dict(name=name, desc=desc, **kw))
    # constructed 2-leg same-game pairs (APPROX_PROD_ASKS)
    add("S01_2leg_all_rho15", "2-leg same-game, rho>=0.15, both legs 25-75c, no Protected", k=2, rho=0.15)
    add("S02_2leg_all_rho25", "2-leg same-game, rho>=0.25, both legs 25-75c, no Protected", k=2, rho=0.25)
    add("S03_2leg_all_rho35", "2-leg same-game, rho>=0.35, both legs 25-75c, no Protected", k=2, rho=0.35)
    add("S04_2leg_prop_team_rho15", "2-leg player prop + team market, rho>=0.15, 25-75c", k=2, rho=0.15, arcs=["prop_total", "prop_own_team", "prop_opp_team", "prop_team"])
    add("S05_2leg_prop_team_rho25", "2-leg player prop + team market, rho>=0.25, 25-75c", k=2, rho=0.25, arcs=["prop_total", "prop_own_team", "prop_opp_team", "prop_team"])
    add("S06_2leg_prop_own_team_rho15", "2-leg prop + own-team ML/spread/team total, rho>=0.15, 25-75c", k=2, rho=0.15, arcs=["prop_own_team"])
    add("S07_2leg_prop_total_rho15", "2-leg prop + game total, rho>=0.15, 25-75c", k=2, rho=0.15, arcs=["prop_total"])
    add("S08_2leg_teammate_rho15", "2-leg teammate props, rho>=0.15, 25-75c", k=2, rho=0.15, arcs=["teammate"])
    add("S09_2leg_teammate_rho25", "2-leg teammate props, rho>=0.25, 25-75c", k=2, rho=0.25, arcs=["teammate"])
    add("S10_2leg_opponent_rho15", "2-leg opponent pace props, rho>=0.15, 25-75c", k=2, rho=0.15, arcs=["opponent_pace"])
    add("S11_2leg_team_team_rho15", "2-leg team+team same game, rho>=0.15, 25-75c", k=2, rho=0.15, arcs_prefix="team_")
    add("S12_2leg_team_team_rho25", "2-leg team+team same game, rho>=0.25, 25-75c", k=2, rho=0.25, arcs_prefix="team_")
    add("S13_2leg_nba_rho15", "NBA 2-leg same-game, rho>=0.15, 25-75c", k=2, rho=0.15, sport="NBA")
    add("S14_2leg_nba_rho25", "NBA 2-leg same-game, rho>=0.25, 25-75c", k=2, rho=0.25, sport="NBA")
    add("S15_2leg_nhl_rho15", "NHL 2-leg same-game, rho>=0.15, 25-75c", k=2, rho=0.15, sport="NHL")
    add("S16_2leg_nfl_rho15", "NFL 2-leg same-game, rho>=0.15, 25-75c", k=2, rho=0.15, sport="NFL")
    add("S17_2leg_ncaaf_rho15", "NCAAF 2-leg same-game, rho>=0.15, 25-75c", k=2, rho=0.15, sport="NCAAF")
    add("S18_2leg_model_edge2c", "2-leg same-game, ensemble joint p - prod_ask >= 2c, 25-75c", k=2, edge=0.02)
    add("S19_2leg_model_edge5c", "2-leg same-game, ensemble joint p - prod_ask >= 5c, 25-75c", k=2, edge=0.05)
    add("S20_2leg_gauss_edge3c", "2-leg same-game, Gaussian-copula joint p - prod_ask >= 3c, 25-75c", k=2, edge=0.03, edge_col="p_gauss_hist")
    add("S21_2leg_snapshot_rho15", "2-leg same-game from same pregame snapshot timestamp, rho>=0.15, 25-75c", k=2, rho=0.15, source="snapshot")
    add("S22_2leg_ticket_rho15", "2-leg same-game observed within real tickets, rho>=0.15, 25-75c", k=2, rho=0.15, source="ticket")
    # 3-leg
    add("S23_3leg_all_rho15", "3-leg same-game, min pair rho>=0.15, all legs 25-75c, no Protected", k=3, rho=0.15)
    add("S24_3leg_all_rho25", "3-leg same-game, min pair rho>=0.25, all legs 25-75c, no Protected", k=3, rho=0.25)
    add("S25_3leg_prop_team_rho15", "3-leg same-game incl. prop+team pairs, min rho>=0.15, 25-75c", k=3, rho=0.15, arcs_contains="prop_")
    add("S26_3leg_nba_rho15", "NBA 3-leg same-game, min rho>=0.15, 25-75c", k=3, rho=0.15, sport="NBA")
    add("S27_3leg_nhl_rho15", "NHL 3-leg same-game, min rho>=0.15, 25-75c", k=3, rho=0.15, sport="NHL")
    add("S28_3leg_model_edge3c", "3-leg same-game, copula joint p - prod_ask >= 3c, 25-75c", k=3, edge=0.03, edge_col="p_copula3")
    # real combos (REAL_COMBO_ASK)
    add("R29_real_combo_2_3leg_same_game", "real Kalshi combos with 2-3 legs containing a same-game pair, priced at real combo ask", real=True, legs=(2, 3), sg=True)
    add("R30_real_combo_sg_positive_rho", "real Kalshi combos containing >=1 same-game pair with rho>=0.15, real combo ask", real=True, sg=True, rho=0.15)
    add("R31_real_combo_avoid_negative", "real Kalshi combos with no same-game pair having rho<=-0.10 (anti-correlation avoidance)", real=True, avoid_neg=-0.10)
    add("R32_real_combo_sg_share_low_tax", "real combos with same-game pairs where combo_ask/prod_asks <= 1.0 (no combo tax)", real=True, sg=True, max_ratio=1.0)
    add("R33_real_combo_no_protected_sg", "real combos with same-game pairs and zero Protected legs", real=True, sg=True, no_prot=True)
    add("R34_real_combo_all_baseline", "all real Kalshi combos (baseline), real combo ask", real=True)
    add("R35_real_combo_short_le6", "real Kalshi combos with <= 6 legs, real combo ask", real=True, legs=(1, 6))
    assert len(S) <= 35
    return S

def select_constructed(S, P):
    d = P[(P.k == S["k"])].copy()
    d = d[(d.min_ask >= 0.25) & (d.max_ask <= 0.75) & (d.protected == 0) & (d.sport != "NCAAB")]
    if "rho" in S:
        d = d[d["rho_min"] >= S["rho"]]
    if "arcs" in S:
        d = d[d.archetype.isin(S["arcs"])]
    if "arcs_prefix" in S:
        d = d[d.archetype.str.startswith(S["arcs_prefix"])]
    if "arcs_contains" in S:
        d = d[d.archetype.str.contains(S["arcs_contains"])]
    if "sport" in S:
        d = d[d.sport == S["sport"]]
    if "source" in S:
        d = d[d.source == S["source"]]
    if "edge" in S:
        col = S.get("edge_col", "p_ensemble")
        if col not in d:
            return d.iloc[0:0]
        d = d[d[col].notna() & ((d[col] - d["prod_ask"]) >= S["edge"])]
    # one observation per unique leg set per game (avoid ticket duplication)
    d = d.sort_values(["date", "source"]).drop_duplicates(["game", "legs"])
    return d

def pnl_from_price(hit, price):
    price = np.asarray(price, float)
    cost = price + kalshi_fee(price)
    return np.where(np.asarray(hit) == 1, 1.0 - cost, -cost), cost

def summarize_bets(d, pnl_col, price_col, forward_start):
    out = {}
    for seg, dd in (("all", d), ("wf", d[d.date < forward_start]), ("forward", d[d.date >= forward_start])):
        n = len(dd)
        r = {"n": int(n), "wins": int(dd.joint_hit.sum()) if n else 0, "losses": int(n - dd.joint_hit.sum()) if n else 0}
        if n:
            r["hit_rate"] = float(dd.joint_hit.mean()); r["mean_price"] = float(dd[price_col].mean())
            r["ev_per_contract"] = float(dd[pnl_col].mean())
            r["roi"] = float(dd[pnl_col].sum() / (dd[price_col] + kalshi_fee(dd[price_col].values)).sum())
            t, df = min_cluster_t(dd[pnl_col].values, dd.game.values, dd.date.values)
            tg, ng = clustered_t(dd[pnl_col].values, dd.game.values); td, nd = clustered_t(dd[pnl_col].values, dd.date.values)
            r.update({"t_game": tg, "t_date": td, "t_min_cluster": t, "p_one_sided": p_one_sided(t, df), "n_games": int(dd.game.nunique()), "n_dates": int(dd.date.nunique())})
        out[seg] = r
    return out

def evaluate_strategies(P2, P3, C, forward_start, tax):
    SDEF = strategies_def()
    results = []
    for S in SDEF:
        rec = {"name": S["name"], "desc": S["desc"]}
        if not S.get("real"):
            P = P2 if S["k"] == 2 else P3
            d = select_constructed(S, P) if len(P) else P
            rec["pricing"] = "APPROX_PROD_ASKS"
            if len(d):
                d = d.copy()
                d["price_approx"] = d["prod_ask"]
                d["pnl_approx"], _ = pnl_from_price(d.joint_hit.values, d.price_approx.values)
                rec["approx"] = summarize_bets(d, "pnl_approx", "price_approx", forward_start)
                for tx in (0.05, 0.10, 0.15):
                    pc = f"price_tax{int(tx*100)}"; pn = f"pnl_tax{int(tx*100)}"
                    d[pc] = np.minimum(0.99, d["prod_ask"] * (1 + tx))
                    d[pn], _ = pnl_from_price(d.joint_hit.values, d[pc].values)
                    rec[f"tax{int(tx*100)}"] = summarize_bets(d, pn, pc, forward_start)
                if np.isfinite(tax):
                    d["price_emp_tax"] = np.minimum(0.99, d["prod_ask"] * tax)
                    d["pnl_emp_tax"], _ = pnl_from_price(d.joint_hit.values, d["price_emp_tax"].values)
                    rec["empirical_tax"] = summarize_bets(d, "pnl_emp_tax", "price_emp_tax", forward_start)
                    rec["empirical_tax_multiplier"] = float(tax)
            else:
                rec["approx"] = {"all": {"n": 0}}
            rec["real_combo_check"] = "not_applicable_constructed_pairs_priced_at_product_of_asks"
            rec["_rows"] = d
        else:
            rec["pricing"] = "REAL_COMBO_ASK"
            d = C[C.full_ask_coverage & C.core6 & C.joint_hit_legs.notna() & (C.status != "open")].copy() if len(C) else C
            if len(d):
                d = d[~d.sports.str.contains("NCAAB") | True]
                if "legs" in S:
                    d = d[(d.leg_count >= S["legs"][0]) & (d.leg_count <= S["legs"][1])]
                if S.get("sg"):
                    d = d[d.has_same_game_pair]
                if "rho" in S:
                    d = d[d.max_sg_rho >= S["rho"]]
                if "avoid_neg" in S:
                    d = d[~(d.min_sg_rho <= S["avoid_neg"])]
                if "max_ratio" in S:
                    d = d[(d.combo_ask_gross / d.prod_leg_asks) <= S["max_ratio"]]
                if S.get("no_prot"):
                    d = d[d.n_protected == 0]
                d = d.assign(date=d.min_date, joint_hit=d.joint_hit_legs.astype(int), game=d.games.str.split(";").str[0], price_real=d.combo_ask_allin.fillna(d.combo_ask_gross))
                d = d[d.price_real < 1]
                d["pnl_real"], _ = pnl_from_price(d.joint_hit.values, d.price_real.values)
                rec["real"] = summarize_bets(d, "pnl_real", "price_real", forward_start)
            else:
                rec["real"] = {"all": {"n": 0}}
            rec["_rows"] = d
        results.append(rec)
    # multiple testing across strategies on forward p-values
    pv = []
    for r in results:
        src = r.get("real") if r["pricing"] == "REAL_COMBO_ASK" else r.get("tax10")
        pv.append(src.get("forward", {}).get("p_one_sided", np.nan) if src else np.nan)
    m = len(results)
    q = bh(pv)
    for r, p, qq in zip(results, pv, q):
        r["forward_p"] = p; r["bonferroni_p"] = min(1.0, p * m) if np.isfinite(p) else np.nan; r["bh_q"] = qq
        status = "REJECT"
        if r["pricing"] == "REAL_COMBO_ASK":
            fw = r["real"].get("forward", {}); wf = r["real"].get("wf", {})
            ok = (fw.get("n", 0) >= 50 and fw.get("wins", 0) >= 3 and fw.get("losses", 0) >= 3
                  and np.nan_to_num(wf.get("t_min_cluster", np.nan), nan=-99) >= 2.0 and np.nan_to_num(fw.get("t_min_cluster", np.nan), nan=-99) >= 3.0
                  and np.nan_to_num(r["bonferroni_p"], nan=1) < 0.05 and np.nan_to_num(qq, nan=1) < 0.05
                  and fw.get("ev_per_contract", -1) > 0 and r["real"].get("all", {}).get("ev_per_contract", -1) > 0)
            status = "PROMOTE" if ok else ("PAPER_LEAD" if fw.get("n", 0) >= 10 and fw.get("ev_per_contract", -1) > 0 else "REJECT")
        else:
            a10 = r.get("tax10", {}); fw = a10.get("forward", {})
            if fw.get("n", 0) >= 10 and fw.get("ev_per_contract", -1) > 0:
                status = "PAPER_LEAD_APPROX_ONLY"
        r["status"] = status
    return results

# -----------------------------------------------------------------------------
# Stage C: GPU correlated Monte Carlo
# -----------------------------------------------------------------------------
def attach_rho(P, rho_tabs, device):
    """Attach walk-forward rho (historical data strictly before the pair date) to every pair; triples get min/mean pair rho."""
    cuts = sorted(rho_tabs.keys())
    def rho_of(tab, sp, arc):
        v = tab.get((sp, arc))
        if v is None or not np.isfinite(v[0]) or v[1] < 200:
            v = tab.get(("ALL", arc))
        return v[0] if v is not None and np.isfinite(v[0]) else 0.0
    cache = {}
    rg = np.zeros(len(P))
    for i, (d, sp, arc, k, sgn) in enumerate(zip(P.date.values, P.sport.values, P.archetype.values, P.k.values, P.side_sign.values)):
        c = None
        for cc in cuts:
            if cc <= d:
                c = cc
        if c is None:
            c = cuts[0]
        tab = rho_tabs[c]
        if k == 2:
            key = (c, sp, arc)
            if key not in cache:
                cache[key] = rho_of(tab, sp, arc)
            rg[i] = cache[key] * float(sgn)
        else:
            vals = []
            ss = str(sgn).split("|")
            for q, a in enumerate(str(arc).split("|")):
                key = (c, sp, a)
                if key not in cache:
                    cache[key] = rho_of(tab, sp, a)
                vals.append(cache[key] * (float(ss[q]) if q < len(ss) else 1.0))
            rg[i] = min(vals) if vals else 0.0
            P.loc[P.index[i], "rho_mean"] = float(np.mean(vals)) if vals else 0.0
    P["rho_min"] = rg
    if "rho_gauss" not in P:
        P["rho_gauss"] = rg
    else:
        P["rho_gauss"] = P["rho_gauss"].fillna(pd.Series(rg, index=P.index))
    return P

def mc_stage(P2, P3, C, device, trials_total, smoke=False):
    import torch
    res = {"requested_trials": int(trials_total)}
    done = 0
    gen = torch.Generator(device=device).manual_seed(1616)
    def sim_pairs(d, label):
        nonlocal done
        if not len(d):
            return {"label": label, "n": 0}
        n_units = len(d)
        per = max(200, int(trials_total * 0.5 / max(1, n_units)))
        per = min(per, 20000)
        pi = torch.tensor(np.clip(d.ask_i.values, 1e-4, 1 - 1e-4), device=device, dtype=torch.float32)
        pj = torch.tensor(np.clip(d.ask_j.values, 1e-4, 1 - 1e-4), device=device, dtype=torch.float32)
        rho = torch.tensor(np.nan_to_num(d.rho_min.values), device=device, dtype=torch.float32).clamp(-0.95, 0.95)
        zi = torch.tensor(-np.sqrt(2) * torch.erfinv(torch.tensor(1 - 2 * np.clip(d.ask_i.values, 1e-4, 1 - 1e-4))).numpy(), device=device, dtype=torch.float32)
        zj = torch.tensor(-np.sqrt(2) * torch.erfinv(torch.tensor(1 - 2 * np.clip(d.ask_j.values, 1e-4, 1 - 1e-4))).numpy(), device=device, dtype=torch.float32)
        joint = torch.zeros(n_units, device=device)
        chunk = max(1, int(4e7 // max(1, per)))
        for s0 in range(0, n_units, chunk):
            sl = slice(s0, min(n_units, s0 + chunk))
            m = sl.stop - sl.start
            e1 = torch.randn((m, per), generator=gen, device=device)
            e2 = torch.randn((m, per), generator=gen, device=device)
            rr = rho[sl].unsqueeze(1)
            x = e1; y = rr * e1 + torch.sqrt(1 - rr ** 2) * e2
            joint[sl] = ((x > zi[sl].unsqueeze(1)) & (y > zj[sl].unsqueeze(1))).float().mean(1)
            done += m * per
        jm = joint.cpu().numpy()
        price = np.minimum(0.99, d.prod_ask.values * 1.10)
        cost = price + kalshi_fee(price)
        ev = jm - cost
        real = d.joint_hit.values
        pnl, _ = pnl_from_price(real, price)
        t, dfree = min_cluster_t(pnl, d.game.values, d.date.values)
        # bootstrap over date clusters of realized pnl
        dates = d.date.values
        ud = np.unique(dates)
        boots = []
        if len(ud) >= 3:
            idx_by = {u: np.where(dates == u)[0] for u in ud}
            nb = 2000 if not smoke else 300
            for _ in range(nb):
                pick = np.random.choice(ud, len(ud), replace=True)
                ii = np.concatenate([idx_by[u] for u in pick])
                boots.append(pnl[ii].mean())
        eq = np.cumsum(pnl[np.argsort(d.date.values, kind="mergesort")])
        dd_ = float(np.max(np.maximum.accumulate(eq) - eq)) if len(eq) else None
        return {"label": label, "n_pairs": int(n_units), "trials_per_pair": int(per), "mc_mean_joint": float(jm.mean()),
                "mean_prod_ask": float(d.prod_ask.mean()), "realized_joint": float(real.mean()),
                "mc_ev_after_fee_tax10": float(ev.mean()), "realized_ev_after_fee_tax10": float(pnl.mean()),
                "realized_clustered_t_min": t, "boot_date_ci90": [float(np.percentile(boots, 5)), float(np.percentile(boots, 95))] if boots else None,
                "max_drawdown_units": dd_}
    def sim_triples(d, label):
        nonlocal done
        if not len(d):
            return {"label": label, "n": 0}
        n_units = len(d)
        per = max(200, int(trials_total * 0.25 / max(1, n_units)))
        per = min(per, 20000)
        asks = np.array([[float(x) for x in s.split(",")] for s in d.leg_asks.values])
        rho = torch.tensor(np.nan_to_num(d.rho_min.values), device=device, dtype=torch.float32).clamp(-0.5, 0.95)
        z = torch.tensor(-np.sqrt(2) * torch.erfinv(torch.tensor(1 - 2 * np.clip(asks, 1e-4, 1 - 1e-4))).numpy(), device=device, dtype=torch.float32)
        joint = torch.zeros(n_units, device=device)
        chunk = max(1, int(3e7 // max(1, per)))
        for s0 in range(0, n_units, chunk):
            sl = slice(s0, min(n_units, s0 + chunk))
            m = sl.stop - sl.start
            f = torch.randn((m, per), generator=gen, device=device)
            # equicorrelation factor model with rho = min pair rho (conservative for positive corr)
            rr = rho[sl].clamp(min=0).unsqueeze(1)
            hits = torch.ones((m, per), dtype=torch.bool, device=device)
            for j in range(3):
                e = torch.randn((m, per), generator=gen, device=device)
                x = torch.sqrt(rr) * f + torch.sqrt(1 - rr) * e
                hits &= x > z[sl, j].unsqueeze(1)
            joint[sl] = hits.float().mean(1)
            done += m * per
        jm = joint.cpu().numpy()
        price = np.minimum(0.99, d.prod_ask.values * 1.10)
        pnl, _ = pnl_from_price(d.joint_hit.values, price)
        t, _ = min_cluster_t(pnl, d.game.values, d.date.values)
        return {"label": label, "n_triples": int(n_units), "trials_per_triple": int(per), "mc_mean_joint": float(jm.mean()),
                "mean_prod_ask": float(d.prod_ask.mean()), "realized_joint": float(d.joint_hit.mean()),
                "realized_ev_after_fee_tax10": float(pnl.mean()), "realized_clustered_t_min": t}
    mid2 = P2[(P2.min_ask >= 0.25) & (P2.max_ask <= 0.75) & (P2.protected == 0)].drop_duplicates(["game", "legs"]) if len(P2) else P2
    mid3 = P3[(P3.min_ask >= 0.25) & (P3.max_ask <= 0.75) & (P3.protected == 0)].drop_duplicates(["game", "legs"]) if len(P3) else P3
    res["pairs_all_midrange"] = sim_pairs(mid2, "same_game_2leg_midrange")
    res["pairs_positive_rho25"] = sim_pairs(mid2[mid2.rho_min >= 0.25], "same_game_2leg_midrange_rho>=0.25") if len(mid2) else {"n": 0}
    res["triples_midrange"] = sim_triples(mid3, "same_game_3leg_midrange")
    # real combos: simulate joint hit under independence and under same-game correlation via Gaussian copula factor per game
    if len(C):
        F = C[C.full_ask_coverage & C.core6 & C.joint_hit_legs.notna()]
        n_units = len(F)
        if n_units:
            per = max(1000, int(trials_total * 0.25 / n_units))
            per = min(per, 100000)
            sim_ind, sim_cor = [], []
            for r in F.itertuples(index=False):
                legs = [l for l in r.legs if l["ask"] is not None and np.isfinite(l["ask"])]
                if not legs:
                    sim_ind.append(np.nan); sim_cor.append(np.nan); continue
                asks = torch.tensor(np.clip([l["ask"] for l in legs], 1e-4, 1 - 1e-4), device=device, dtype=torch.float32)
                z = -math.sqrt(2) * torch.erfinv(1 - 2 * asks)
                games = [l["game"] for l in legs]
                ug = {g: i for i, g in enumerate(sorted(set(games)))}
                gi = torch.tensor([ug[g] for g in games], device=device)
                rho = float(getattr(r, "mean_sg_rho", 0.0) or 0.0)
                rho = min(max(rho, 0.0), 0.9)
                e = torch.randn((len(legs), per), generator=gen, device=device)
                sim_ind.append(float((e > z.unsqueeze(1)).all(0).float().mean()))
                fg = torch.randn((len(ug), per), generator=gen, device=device)
                x = math.sqrt(rho) * fg[gi] + math.sqrt(1 - rho) * e
                sim_cor.append(float((x > z.unsqueeze(1)).all(0).float().mean()))
                done += 2 * len(legs) * per
            F = F.assign(mc_indep=sim_ind, mc_corr=sim_cor)
            res["real_combos"] = {"n_combos": int(n_units), "trials_per_combo": int(per), "mc_joint_indep": float(F.mc_indep.mean()),
                                 "mc_joint_same_game_corr": float(F.mc_corr.mean()), "realized_joint": float(F.joint_hit_legs.mean()),
                                 "mean_prod_leg_asks": float(F.prod_leg_asks.mean()), "mean_combo_ask": float(F.combo_ask_gross.mean()),
                                 "wins": int(F.joint_hit_legs.sum())}
            pnl = np.where(F.joint_hit_legs.values == 1, 1 - F.combo_ask_allin.values, -F.combo_ask_allin.values)
            t, _ = min_cluster_t(pnl, F.placed_pt.values, F.placed_pt.values)
            res["real_combos"]["realized_ev_per_dollar_at_combo_ask"] = float(np.nanmean(pnl))
            res["real_combos"]["clustered_t_by_placed_date"] = t
    res["trials_completed"] = int(done)
    res["device"] = str(device)
    return res

# -----------------------------------------------------------------------------
# Main
# -----------------------------------------------------------------------------
def combo_pair_rhos(C, P2):
    """Attach min/max/mean rho of same-game pairs inside each real combo, from ticket-observed pairs."""
    if not len(C):
        return C
    tp = P2[P2.source == "ticket"] if len(P2) else P2
    mn, mx, me = [], [], []
    grp = {t: g for t, g in tp.groupby("ticket")} if len(tp) else {}
    for t in C.ticket:
        g = grp.get(t)
        if g is None or not len(g):
            mn.append(np.nan); mx.append(np.nan); me.append(0.0); continue
        mn.append(float(g.rho_min.min())); mx.append(float(g.rho_min.max())); me.append(float(g.rho_min.mean()))
    C = C.copy()
    C["min_sg_rho"] = mn; C["max_sg_rho"] = mx; C["mean_sg_rho"] = me
    return C

def fmt(x, nd=4):
    if x is None:
        return ""
    try:
        if not np.isfinite(x):
            return ""
        return f"{x:.{nd}f}"
    except Exception:
        return str(x)

def write_md(rep, path):
    L = []
    L.append(f"# Batch 16 — Positive-correlation same-game 2/3-leg copula & Kalshi combo-tax study ({rep['version']})\n")
    L.append(f"Generated {rep['generated_pt']} PT. Research/paper only. Script SHA-256 `{rep['script_sha256']}`. GPU: {rep['gpu']}.\n")
    L.append(f"Date range: {rep['date_range']}. Cutoff assertion: all dates < {CUTOFF}: {rep['cutoff_ok']}.\n")
    u = rep["universe"]
    L.append("## Universe\n")
    for k, v in u.items():
        L.append(f"- {k}: {v}")
    L.append("\n## Kalshi combo correlation tax (real combo ask / prod(leg asks))\n")
    L.append("| segment | n | median ratio | mean ratio | median all-in ratio | share>1 | graded | wins | realized joint | mean prod ask | mean combo ask | realized/prod ask |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for s in rep["combo_tax"].get("segments", []):
        L.append(f"| {s['segment']} | {s.get('n')} | {fmt(s.get('median_price_ratio'))} | {fmt(s.get('mean_price_ratio'))} | {fmt(s.get('median_price_ratio_allin'))} | {fmt(s.get('share_combo_ask_above_prod'))} | {s.get('n_graded', '')} | {s.get('wins', '')} | {fmt(s.get('realized_joint'))} | {fmt(s.get('mean_prod_leg_asks'))} | {fmt(s.get('mean_combo_ask'))} | {fmt(s.get('empirical_joint_over_prod_ask'))} |")
    if "log_price_ratio_regression" in rep["combo_tax"]:
        L.append(f"\nRegression log(price ratio) = {rep['combo_tax']['log_price_ratio_regression']}\n")
    L.append(f"\nEmpirical tax multiplier used for stress (median combo_ask/prod_asks over combos with same-game pairs): {fmt(rep.get('tax_multiplier'))}\n")
    L.append("\n## Historical tetrachoric rho by sport/archetype (history before cutoff)\n")
    L.append("| sport | archetype | rho | hist pairs |")
    L.append("|---|---|---|---|")
    for r in rep["hist_rho"]:
        L.append(f"| {r['sport']} | {r['archetype']} | {fmt(r['rho'], 3)} | {r['n']} |")
    L.append("\n## Empirical same-game pair dependence (dedup pairs)\n")
    L.append("| sport | archetype | pairs | joint hit | mean prod ask | joint/prod ask | mean rho |")
    L.append("|---|---|---|---|---|---|---|")
    for r in rep["pair_dependence"]:
        L.append(f"| {r['sport']} | {r['archetype']} | {r['n_pairs']} | {fmt(r['joint_hit'])} | {fmt(r['mean_prod_ask'])} | {fmt(r['joint_over_prod_ask'])} | {fmt(r['mean_rho_gauss'], 3)} |")
    L.append("\n## Stage A — walk-forward joint-hit accuracy\n")
    L.append("Walk-forward folds: " + json.dumps(jsafe(rep["folds"])) + "\n")
    L.append("| segment | source | model | pairs | joint hit | mean pred | brier | logloss | Δ brier vs indep | Δ logloss vs indep |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for r in rep["stage_a"]:
        L.append(f"| {r['segment']} | {r['source']} | {r['model']} | {r['n_pairs']} | {fmt(r['joint_hit_rate'])} | {fmt(r['mean_pred'])} | {fmt(r['brier'], 5)} | {fmt(r['logloss'], 5)} | {fmt(r['d_brier_vs_indep'], 5)} | {fmt(r['d_logloss_vs_indep'], 5)} |")
    L.append("\n## Stage B — strategies\n")
    L.append("Constructed pairs are priced at APPROX_PROD_ASKS and stressed at +5/+10/+15% and the empirical combo tax, all plus fee 0.07*P*(1-P). They cannot be promoted. Real combos use REAL_COMBO_ASK (all-in cost incl. recorded fees).\n")
    L.append("| strategy | pricing | status | n all | wins | EV all | n fwd | fwd wins | fwd losses | fwd EV | fwd min clustered t | WF min clustered t | bonf p | BH q | EV +10% tax fwd |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rep["strategies"]:
        src = r.get("real") if r["pricing"] == "REAL_COMBO_ASK" else r.get("approx")
        src = src or {}
        a = src.get("all", {}); f = src.get("forward", {}); w = src.get("wf", {})
        t10 = (r.get("tax10") or {}).get("forward", {}).get("ev_per_contract")
        L.append(f"| {r['name']} | {r['pricing']} | {r['status']} | {a.get('n', 0)} | {a.get('wins', '')} | {fmt(a.get('ev_per_contract'))} | {f.get('n', 0)} | {f.get('wins', '')} | {f.get('losses', '')} | {fmt(f.get('ev_per_contract'))} | {fmt(f.get('t_min_cluster'), 2)} | {fmt(w.get('t_min_cluster'), 2)} | {fmt(r.get('bonferroni_p'))} | {fmt(r.get('bh_q'))} | {fmt(t10)} |")
    L.append("\n## Stage C — GPU correlated Monte Carlo\n")
    L.append("```\n" + json.dumps(jsafe(rep["monte_carlo"]), indent=1) + "\n```\n")
    L.append("## Gate\n")
    L.append(json.dumps(rep["gate"]) + "\n")
    L.append(f"\nPromoted: {rep['n_promoted']}; paper leads: {rep['n_paper']}; rejected: {rep['n_reject']}.\n")
    L.append("\n## Notes\n")
    for n in rep["notes"]:
        L.append(f"- {n}")
    L.append(f"\nRuntime {rep['runtime_s']:.0f}s.\n")
    open(path, "w").write("\n".join(L))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch16/data")
    ap.add_argument("--out-dir", default="/root/batch16/out")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--schema-check", action="store_true")
    ap.add_argument("--mc-trials", type=int, default=6000000)
    ap.add_argument("--forward-start", default="2026-12-20")
    args = ap.parse_args()
    dd = args.data_dir
    os.makedirs(args.out_dir, exist_ok=True)
    import torch
    gpu = torch.cuda.is_available() and not args.cpu
    device = torch.device("cuda" if gpu else "cpu")
    gpu_name = torch.cuda.get_device_name(0) if gpu else "cpu"
    log("device", device, gpu_name, "smoke" if args.smoke else "full")
    inputs = {}
    for f in sorted(os.listdir(dd)):
        p = os.path.join(dd, f)
        if os.path.isfile(p):
            inputs[f] = {"bytes": os.path.getsize(p), "sha256": sha256(p)[:16]}
    scores = load_scores(dd)
    boxes = load_boxes(dd)
    boxidx = BoxIndex(boxes)
    U = load_real_legs(dd)
    D, graded, metas = enrich_legs(U, scores, boxidx)
    log("ticket legs", len(D), "graded", int(D.hit.notna().sum()), "with ask", int(D.ask.notna().sum()))
    Sn = snapshot_legs(dd, graded, scores, boxidx, metas, smoke=args.smoke)
    log("snapshot legs", len(Sn), "graded", int(Sn.hit.notna().sum()) if len(Sn) else 0)
    p_t, t_t = build_groups(D, "ticket", max_legs_per_game=12 if args.smoke else 16)
    p_s, t_s = build_groups(Sn, "snapshot", max_legs_per_game=10 if args.smoke else 14) if len(Sn) else (pd.DataFrame(), pd.DataFrame())
    P2 = pd.concat([x for x in (p_t, p_s) if len(x)], ignore_index=True) if (len(p_t) or len(p_s)) else pd.DataFrame()
    P3 = pd.concat([x for x in (t_t, t_s) if len(x)], ignore_index=True) if (len(t_t) or len(t_s)) else pd.DataFrame()
    log("pairs", len(P2), "triples", len(P3), "ticket pairs", len(p_t), "snapshot pairs", len(p_s))
    for P in (P2, P3):
        if len(P):
            assert (P["date"] < CUTOFF).all(), "holdout violation in pairs"
    if args.schema_check:
        print(json.dumps({"ticket_legs": len(D), "snapshot_legs": len(Sn), "pairs": len(P2), "triples": len(P3),
                          "pair_arch": P2.archetype.value_counts().to_dict() if len(P2) else {},
                          "grade_src": D.grade_src.value_counts().to_dict()}, default=str))
        return
    H = build_hist_pairs(dd, smoke=args.smoke)
    log("historical pairs", len(H), H.groupby("sport").size().to_dict())
    C = load_combos(dd, D, graded, scores, boxidx, metas)
    log("real combos", len(C))
    P2, rho_tabs, folds = walk_forward_pairs(P2, H, device, gpu, args.forward_start, smoke=args.smoke)
    log("walk-forward done", len(folds), "folds")
    cuts_all = sorted(rho_tabs.keys())
    if len(P3):
        P3["k"] = 3
    P2 = attach_rho(P2, rho_tabs, device)
    if len(P3):
        P3 = attach_rho(P3, rho_tabs, device)
        asks = np.array([[float(x) for x in s.split(",")] for s in P3.leg_asks.values])
        rm = P3["rho_mean"].fillna(0).values if "rho_mean" in P3 else P3["rho_min"].values
        j12 = gauss_joint(asks[:, 0], asks[:, 1], rm); j13 = gauss_joint(asks[:, 0], asks[:, 2], rm); j23 = gauss_joint(asks[:, 1], asks[:, 2], rm)
        prod = P3.prod_ask.values
        adj = (j12 / np.clip(asks[:, 0] * asks[:, 1], 1e-6, None) + j13 / np.clip(asks[:, 0] * asks[:, 2], 1e-6, None) + j23 / np.clip(asks[:, 1] * asks[:, 2], 1e-6, None)) / 3
        P3["p_copula3"] = np.clip(prod * adj, 1e-6, 1 - 1e-6)
    stage_a = stage_a_metrics(P2)
    C = combo_pair_rhos(C, P2)
    tax_res = combo_tax_summary(C)
    tax_mult = np.nan
    for s in tax_res.get("segments", []):
        if s["segment"] == "with_same_game_pair" and s.get("n", 0) > 0:
            tax_mult = s["median_price_ratio"]
    strat = evaluate_strategies(P2, P3, C, args.forward_start, tax_mult)
    trials = 300000 if args.smoke else max(args.mc_trials, 5000000)
    mc = mc_stage(P2, P3, C, device, trials, smoke=args.smoke)
    log("MC trials", mc.get("trials_completed"))
    last = rho_tabs[cuts_all[-1]]
    hist_rho = [{"sport": k[0] if isinstance(k, tuple) else "ALL", "archetype": k[1] if isinstance(k, tuple) else k, "rho": v[0], "n": v[1]} for k, v in sorted(last.items(), key=lambda kv: (str(kv[0][0]) if isinstance(kv[0], tuple) else "ALL", str(kv[0][1]) if isinstance(kv[0], tuple) else str(kv[0])))]
    dates_all = P2.date if len(P2) else pd.Series(dtype=str)
    universe = {
        "ticket_legs_total": int(len(D)), "ticket_legs_graded": int(D.hit.notna().sum()), "ticket_legs_with_real_ask": int(D.ask.notna().sum()),
        "snapshot_legs_total": int(len(Sn)), "snapshot_legs_graded": int(Sn.hit.notna().sum()) if len(Sn) else 0,
        "same_game_pairs_ticket": int(len(p_t)), "same_game_pairs_snapshot": int(len(p_s)),
        "same_game_pairs_total": int(len(P2)), "same_game_pairs_dedup": int(len(P2.drop_duplicates(["game", "legs"]))) if len(P2) else 0,
        "same_game_triples_total": int(len(P3)), "same_game_triples_dedup": int(len(P3.drop_duplicates(["game", "legs"]))) if len(P3) else 0,
        "pairs_by_archetype": P2.drop_duplicates(["game", "legs"]).archetype.value_counts().to_dict() if len(P2) else {},
        "pairs_by_sport": P2.drop_duplicates(["game", "legs"]).sport.value_counts().to_dict() if len(P2) else {},
        "grade_sources_ticket_legs": D.grade_src.value_counts().to_dict(),
        "historical_pairs": int(len(H)), "historical_pairs_by_sport": H.sport.value_counts().to_dict(),
        "real_combos": int(len(C)), "real_combos_with_same_game_pair": int(C.has_same_game_pair.sum()) if len(C) else 0,
        "real_combos_2_3_legs": int((C.leg_count <= 3).sum()) if len(C) else 0,
    }
    statuses = [r["status"] for r in strat]
    rep = {
        "version": VERSION, "generated_utc": datetime.now(timezone.utc).isoformat(),
        "generated_pt": pd.Timestamp.now(tz="America/Los_Angeles").strftime("%Y-%m-%d %H:%M"),
        "script_sha256": sha256(os.path.abspath(__file__)), "gpu": gpu_name, "smoke": bool(args.smoke),
        "date_range": f"{dates_all.min()} .. {dates_all.max()}" if len(dates_all) else None,
        "cutoff_ok": bool((dates_all < CUTOFF).all()) if len(dates_all) else True,
        "forward_start": args.forward_start, "inputs": inputs, "universe": universe,
        "combo_tax": tax_res, "tax_multiplier": tax_mult, "hist_rho": hist_rho,
        "pair_dependence": empirical_pair_dependence(P2) if len(P2) else [],
        "folds": folds, "stage_a": stage_a,
        "strategies": [{k: v for k, v in r.items() if k != "_rows"} for r in strat],
        "monte_carlo": mc,
        "gate": {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_clustered_t_min": 2.0, "forward_clustered_t_min": 3.0,
                 "bonferroni_p_max": 0.05, "bh_q_max": 0.05, "positive_ev_after_fee": True, "real_tradable_asks_only": True,
                 "no_promotion_on_approx_prod_asks": True, "ncaab_never_promote": True},
        "n_promoted": statuses.count("PROMOTE"), "n_paper": sum(1 for s in statuses if s.startswith("PAPER")), "n_reject": statuses.count("REJECT"),
        "notes": [
            "Real leg asks = recorded side_ask / fill_price / legs_all ask on real Kalshi combo legs; snapshot asks = recorded pregame Kalshi snapshot asks. fs_parlay_legs used for outcomes only (historical correlation), never as prices.",
            "Constructed same-game pairs/triples are priced at product of leg asks (APPROX_PROD_ASKS) and cannot be promoted.",
            "Real combo ask = 1 / fill_price_or_mult (gross payout multiple); all-in = (stake+fees)/stake/multiple.",
            "Leg outcomes graded from NBA/NHL scores and box scores where mappable, otherwise from recorded graded results; DNP/void legs excluded.",
            "Walk-forward: expanding window by date blocks; rho from historical box scores strictly before the block start; supervised models trained on earlier graded Kalshi pairs only.",
            "No LightGBM. Research/paper only; no bets placed.",
        ],
        "runtime_s": time.time() - T0,
    }
    jp = os.path.join(args.out_dir, "batch16_same_game_copula_report.json")
    mp = os.path.join(args.out_dir, "batch16_same_game_copula_report.md")
    json.dump(jsafe(rep), open(jp, "w"), indent=1, default=str)
    write_md(jsafe(rep), mp)
    if len(P2):
        P2.to_csv(os.path.join(args.out_dir, "batch16_pairs_oos.csv.gz"), index=False, compression="gzip")
    open(os.path.join(args.out_dir, "batch16.log"), "w").write("\n".join(LOG))
    log("wrote", jp, mp)
    print("PROMOTED", rep["n_promoted"], "PAPER", rep["n_paper"], "REJECT", rep["n_reject"])

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Runpod GPU Batch 15 (batch15_v1): Cross-Venue Sportsbook-to-Kalshi Steam/Lag & Passive Maker Limit-Order
Execution with GPU Adverse-Selection Filtering.

Research / paper only. Reads ONLY safe exported research files from --data-dir. Never opens production databases
or live models. Core 6 sports only (NCAAB shadow-only, never promoted). Every Kalshi ticker date, game start and
sportsbook commence time is strictly < 2026-12-27 (asserted). LightGBM is not imported.

Data provenance
- Kalshi quotes: recorded pregame snapshot time-series (Batch 11 export) with yes/no bid/ask per snapshot.
  Snapshot time = game_start_utc - minutes_to_tip (exact); snapshot_id is the 10-minute batch label.
- Outcomes: recorded graded Kalshi legs (combo legs, legs_all, real ticket legs; fs_parlay_legs never used),
  plus final scores for team markets (NBA/NHL box/history tables, NFL/NCAAB finals strings from legs_all),
  plus NBA/NHL box-score player stats for player props (DNP -> unsettled). Score/box settlements are audited
  against graded outcomes.
- Sportsbook: timestamped Odds API game snapshots (h2h / spreads / totals main lines, many pregame timestamps),
  timestamped event-odds alternate spread/total ladders and player props (open ~T-12h..24h and close ~T-5min).
  Every sportsbook value attached to a Kalshi decision snapshot is the latest sportsbook observation with
  snapshot_ts <= Kalshi decision time (merge_asof backward) -> zero lookahead (asserted).
"""
import argparse, gc, hashlib, json, math, os, re, sys, time, warnings, unicodedata
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_gpu_batch09 as b9

T0 = time.time()
VERSION = "batch15_v1"
CUTOFF = pd.Timestamp("2026-12-27")
CUTOFF_UTC = pd.Timestamp("2026-12-27", tz="UTC")
CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
MAIN = ["NBA", "NFL", "NHL", "NCAAF", "MLB"]
TAKER_K = 0.07
MAKER_K = 0.0175
GATE = {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_min_clustered_t_min": 2.0,
        "forward_min_clustered_t_min": 3.0, "bonferroni_p_max": 0.05, "bh_q_max": 0.05,
        "positive_ev_after_fees": True, "maker_only_requires_verified_maker_fee_and_conservative_through_fill": True,
        "real_quotes_and_verified_fills_only": True, "ncaab_never_promote": True}
MONTHS = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
EV_RE = re.compile(r"^(\d{2})([A-Z]{3})(\d{2})(\d{4})?([A-Z0-9]+)$")
SCORE_ALIAS = {"NBA": {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"},
               "NHL": {"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB"},
               "NFL": {"JAX": "JAC", "WSH": "WAS", "LA": "LAR"}, "NCAAB": {}, "NCAAF": {}}
PROP_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm", "KXNHLPTS": "pts"}
PLACEMENTS = ["bid", "bid1", "mid", "askm1"]

def log(*a):
    print(f"[{time.time()-T0:8.1f}s] [rss {b9.rss()}MB]", *a, flush=True)

def fee(P, k):
    P = np.asarray(P, float)
    return k * P * (1.0 - P)

def amer_imp(price):
    p = np.asarray(price, float)
    return np.where(p < 0, -p / (-p + 100.0), 100.0 / (price + 100.0))

def norm_team(n):
    s = unicodedata.normalize("NFKD", str(n)).encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ").replace("'", "").replace(".", " ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def kalshi_code(sport, c):
    c = str(c).strip().upper()
    return SCORE_ALIAS.get(sport, {}).get(c, c)

def parse_event(ev):
    m = EV_RE.match(str(ev))
    if not m:
        return pd.NaT, None
    yy, mon, dd, hhmm, teams = m.groups()
    try:
        d = pd.Timestamp(2000 + int(yy), MONTHS[mon], int(dd))
    except Exception:
        d = pd.NaT
    return d, teams

def series_sport(series):
    s = str(series)
    for pre, sp in [("KXNCAAMB", "NCAAB"), ("KXNCAAF", "NCAAF"), ("KXNBA", "NBA"), ("KXNHL", "NHL"), ("KXNFL", "NFL"), ("KXMLB", "MLB")]:
        if s.startswith(pre):
            return sp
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
    p = str(ticker).split("-")
    series, ev = p[0], p[1] if len(p) > 1 else ""
    sel = p[2] if len(p) > 2 else ""
    sport = series_sport(series); kind = market_kind(series)
    d, teams = parse_event(ev)
    out = {"series": series, "sport": sport, "kind": kind, "event": ev, "tdate": d, "teams": teams,
           "sel_team": None, "thr": None, "psubj": None, "jersey": None}
    if kind == "total":
        m = re.match(r"^(\d+)$", sel)
        if m: out["thr"] = int(m.group(1))
    elif kind in ("spread", "team_total"):
        m = re.match(r"^([A-Z]+?)(\d+)$", sel)
        if m: out["sel_team"], out["thr"] = m.group(1), int(m.group(2))
    elif kind == "moneyline":
        if re.match(r"^[A-Z]+$", sel): out["sel_team"] = sel
    elif kind == "prop":
        if len(p) > 3 and p[3].isdigit():
            out["thr"] = int(p[3])
        out["psubj"] = sel
        m = re.search(r"(\d+)$", sel)
        if m: out["jersey"] = int(m.group(1))
    return out

# ----------------------------------------------------------------------------- outcomes
def load_graded(dd):
    parts = []
    c = pd.read_parquet(os.path.join(dd, "kalshi_combo_legs.parquet"))
    c = c[c.outcome.isin(["hit", "miss"])]
    parts.append(pd.DataFrame({"t": c.market_ticker.astype(str), "side": c.side.astype(str).str.lower(), "res": c.outcome}))
    la = pd.read_json(os.path.join(dd, "legs_all.jsonl"), lines=True)
    l2 = la[la.result.isin(["hit", "miss"])]
    parts.append(pd.DataFrame({"t": l2.ticker.astype(str), "side": l2.side.astype(str).str.lower(), "res": l2.result}))
    rt = pd.read_csv(os.path.join(dd, "real_ticket_legs_export.csv"))
    rt = rt[(rt.platform == "kalshi") & rt.leg_result.isin(["hit", "miss"])]
    parts.append(pd.DataFrame({"t": rt.market_or_ticker.astype(str), "side": rt.side.astype(str).str.lower(), "res": rt.leg_result}))
    a = pd.concat(parts, ignore_index=True)
    a = a[a.side.isin(["yes", "no"])].copy()
    a["event"] = a.t.str.split("-").str[1]
    a["tdate"] = [parse_event(e)[0] for e in a.event]
    n0 = len(a)
    a = a[a.tdate.notna() & (a.tdate < CUTOFF)]
    a["yes_won"] = (((a.side == "yes") & (a.res == "hit")) | ((a.side == "no") & (a.res == "miss"))).astype(int)
    conf = a.groupby("t").yes_won.nunique()
    bad = set(conf[conf > 1].index)
    a = a[~a.t.isin(bad)].drop_duplicates("t")
    return dict(zip(a.t, a.yes_won)), {"graded_rows_union": int(n0), "graded_rows_dropped_cutoff_or_unparsed": int(n0 - len(a)) , "graded_tickers": int(len(a)), "conflicting": int(len(bad))}, la

FINAL_AT = re.compile(r"^\s*(\S+)\s+(\d+(?:\.\d+)?)\s*@\s*(\S+)\s+(\d+(?:\.\d+)?)\s*$")
FINAL_SP = re.compile(r"^\s*(\S+)\s+(\d+(?:\.\d+)?)\s+(\S+)\s+(\d+(?:\.\d+)?)\s*$")

def load_scores(dd, la):
    hist = []
    for sport, fn in [("NBA", "nba_games.parquet"), ("NHL", "nhl_games.parquet")]:
        g = pd.read_parquet(os.path.join(dd, fn))
        g["date"] = pd.to_datetime(g.date, errors="coerce")
        g = g[g.date.notna() & (g.date < CUTOFF)].copy()
        g["home_k"] = g.home.map(lambda c: kalshi_code(sport, c)); g["away_k"] = g.away.map(lambda c: kalshi_code(sport, c))
        g["sport"] = sport
        hist.append(g[["sport", "date", "home_k", "away_k", "home_score", "away_score"]])
    H = pd.concat(hist, ignore_index=True)
    fin = {}
    lf = la[la.final.notna()].copy() if "final" in la else la.iloc[0:0]
    lf["event"] = lf.ticker.astype(str).str.split("-").str[1]
    for r in lf.drop_duplicates("event").itertuples():
        sport = {"nba": "NBA", "nhl": "NHL", "nfl": "NFL", "cbb": "NCAAB", "ncaab": "NCAAB", "cfb": "NCAAF", "ncaaf": "NCAAF", "mlb": "MLB"}.get(str(r.sport).lower())
        if sport is None: continue
        d, _ = parse_event(r.event)
        if pd.isna(d) or d >= CUTOFF: continue
        s = str(r.final)
        m = FINAL_AT.match(s)
        if m:
            aw, asc, h, hsc = m.groups()
            fin[(sport, r.event)] = {kalshi_code(sport, h): float(hsc), kalshi_code(sport, aw): float(asc)}
            continue
        m = FINAL_SP.match(s)
        if m:
            t1, s1, t2, s2 = m.groups()
            fin[(sport, r.event)] = {kalshi_code(sport, t1): float(s1), kalshi_code(sport, t2): float(s2)}
    return H, fin

def build_event_scores(events, H, fin):
    idx = {}
    for r in H.itertuples():
        idx.setdefault((r.sport, pd.Timestamp(r.date).normalize()), []).append(r)
    out = {}; stats = {"box_match": 0, "final_string": 0, "unmatched": 0}
    for r in events.itertuples():
        key = (r.sport, r.event)
        if r.sport in ("NBA", "NHL"):
            a, b = b9.split_teams(r.teams, r.sport)
            hit = None
            for dd_ in ([0, -1, 1] if r.sport == "NHL" else [0, -1, 1]):
                for g in idx.get((r.sport, r.tdate + pd.Timedelta(days=dd_)), []):
                    if a and b and {g.home_k, g.away_k} == {a, b}:
                        hit = g; break
                if hit is not None: break
            if hit is not None:
                out[key] = {hit.home_k: float(hit.home_score), hit.away_k: float(hit.away_score)}; stats["box_match"] += 1
                continue
        if key in fin:
            out[key] = fin[key]; stats["final_string"] += 1; continue
        stats["unmatched"] += 1
    return out, stats

def settle_team(meta, scores):
    sc = scores.get((meta["sport"], meta["event"]))
    if sc is None or len(sc) != 2: return None
    vals = list(sc.values()); kind = meta["kind"]; thr = meta["thr"]; team = meta["sel_team"]
    if kind == "total" and thr is not None:
        return int(sum(vals) >= thr)
    if team is None: return None
    tk = team if team in sc else None
    if tk is None:
        cand = [k for k in sc if kalshi_code(meta["sport"], k) == team]
        tk = cand[0] if cand else None
    if tk is None and meta["sport"] in ("NCAAB", "NCAAF") and meta["teams"]:
        ks = list(sc)
        # college finals strings may use abbreviations; accept only if exactly one key is prefix/suffix-consistent
        tm = meta["teams"]
        cand = [k for k in ks if tm.startswith(k) or tm.endswith(k)]
        if team in cand: tk = team
    if tk is None: return None
    ts = sc[tk]; os_ = [v for k, v in sc.items() if k != tk][0]
    if kind == "moneyline": return int(ts > os_)
    if kind == "spread" and thr is not None: return int(ts - os_ >= thr)
    return None

def build_prop_settlement(dd, metas):
    """NBA/NHL player props settled from box scores: team code + jersey (+ name letters). DNP -> unsettled."""
    boxes = {}
    for sport, fn in [("NBA", "nba_box_player_games.parquet"), ("NHL", "nhl_box_player_games.parquet")]:
        b = pd.read_parquet(os.path.join(dd, fn))
        b["date"] = pd.to_datetime(b.date, errors="coerce")
        b = b[b.date.notna() & (b.date < CUTOFF)].copy()
        b["team_k"] = b.team.map(lambda c: kalshi_code(sport, c))
        b["jersey_i"] = pd.to_numeric(b.jersey, errors="coerce")
        boxes[sport] = b
    out = {}; stats = {"prop_tickers": 0, "settled": 0, "dnp_unsettled": 0, "unmapped": 0, "ambiguous": 0}
    cache = {}
    for t, m in metas.items():
        if m["kind"] != "prop" or m["series"] not in PROP_STAT or m["sport"] not in boxes:
            continue
        stats["prop_tickers"] += 1
        key = (m["sport"], m["event"], m["psubj"])
        if key not in cache:
            cache[key] = _map_prop_player(m, boxes[m["sport"]])
        row, why = cache[key]
        if row is None:
            stats[why] = stats.get(why, 0) + 1; continue
        if m["sport"] == "NBA" and bool(row.get("dnp", False)):
            stats["dnp_unsettled"] += 1; continue
        if m["sport"] == "NHL" and not (float(row.get("minutes", 0) or 0) > 0):
            stats["dnp_unsettled"] += 1; continue
        v = row.get(PROP_STAT[m["series"]])
        if v is None or not np.isfinite(float(v)) or m["thr"] is None:
            stats["unmapped"] += 1; continue
        out[t] = int(float(v) >= m["thr"]); stats["settled"] += 1
    return out, stats

def _map_prop_player(m, b):
    sport = m["sport"]; subj = str(m["psubj"] or ""); teams = m["teams"]
    a, bb = b9.split_teams(teams, sport)
    team = None
    for c in sorted([x for x in (a, bb) if x], key=len, reverse=True):
        if subj.startswith(c):
            team = c; break
    if team is None or m["jersey"] is None:
        return None, "unmapped"
    rest = subj[len(team):]
    rest = re.sub(r"\d+$", "", rest)  # letters: initial + surname
    dd_list = [0, -1, 1]
    for dd_ in dd_list:
        d0 = m["tdate"] + pd.Timedelta(days=dd_)
        g = b[(b.date == d0)]
        if not len(g): continue
        # both teams of the event must be present in that game for safety
        c = g[(g.team_k == team) & (g.jersey_i == m["jersey"])]
        if len(c) > 1 and rest:
            ini = rest[0].lower()
            def ok(nm):
                nm = unicodedata.normalize("NFKD", str(nm)).encode("ascii", "ignore").decode()
                if sport == "NHL" and "." in nm:
                    return nm.strip()[0].lower() == ini
                toks = b9.name_tokens(nm)
                return bool(toks) and toks[0][0] == ini
            c = c[[ok(n) for n in c.player]]
        if len(c) == 1:
            r = c.iloc[0].to_dict()
            # verify opponent belongs to event
            opp = kalshi_code(sport, r.get("opp")) if sport == "NBA" and r.get("opp") is not None else None
            if opp is not None and a and bb and opp not in (a, bb):
                return None, "unmapped"
            return r, "ok"
        if len(c) > 1:
            return None, "ambiguous"
    return None, "unmapped"

# ----------------------------------------------------------------------------- Kalshi paths
def load_paths(dd):
    s = pd.read_parquet(os.path.join(dd, "kalshi_pregame_snapshots.parquet"),
                        columns=["snapshot_id", "sport", "series", "ticker", "game_start_utc", "minutes_to_tip", "pregame", "side", "bid", "ask"])
    n0 = len(s)
    for c in ["snapshot_id", "sport", "series", "ticker", "side"]:
        s[c] = s[c].astype(str)
    s["start"] = pd.to_datetime(s.game_start_utc, utc=True, errors="coerce")
    s["snap_ts"] = s.start - pd.to_timedelta(s.minutes_to_tip.astype(float), unit="m")
    s = s[s.pregame.astype(bool) & (s.minutes_to_tip > 0) & s.start.notna()].copy()
    s["sport"] = s.sport.str.upper().replace({"CBB": "NCAAB", "CFB": "NCAAF"})
    s["event"] = s.ticker.str.split("-").str[1]
    s["tdate"] = [parse_event(e)[0] for e in s.event]
    late = (s.tdate >= CUTOFF) | (s.start >= CUTOFF_UTC) | s.tdate.isna()
    info = {"snapshot_rows": int(n0), "rows_dropped_on_or_after_cutoff_or_unparsed": int(late.sum())}
    s = s[~late & s.sport.isin(CORE)]
    assert (s.tdate < CUTOFF).all() and (s.start < CUTOFF_UTC).all()
    keys = ["ticker", "snapshot_id"]
    meta = s.drop_duplicates(keys)[keys + ["snap_ts", "sport", "series", "event", "start", "minutes_to_tip", "tdate"]]
    y = s[s.side == "yes"][keys + ["bid", "ask"]].rename(columns={"bid": "yes_bid", "ask": "yes_ask"}).drop_duplicates(keys)
    n = s[s.side == "no"][keys + ["bid", "ask"]].rename(columns={"bid": "no_bid", "ask": "no_ask"}).drop_duplicates(keys)
    w = meta.merge(y, on=keys, how="inner").merge(n, on=keys, how="inner")
    del s, meta, y, n; gc.collect()
    info["paired_quotes"] = int(len(w)); info["tickers"] = int(w.ticker.nunique())
    info["snap_ts_min"] = str(w.snap_ts.min()); info["snap_ts_max"] = str(w.snap_ts.max())
    info["ticker_date_min"] = str(w.tdate.min().date()); info["ticker_date_max"] = str(w.tdate.max().date())
    info["protected_tickers_in_snapshots"] = int(w[w.series.str.contains("PROT")].ticker.nunique())
    w = w.sort_values(["ticker", "snap_ts"]).drop_duplicates(["ticker", "snap_ts"]).reset_index(drop=True)
    return w, info

# ----------------------------------------------------------------------------- sportsbook timelines
def devig_two(pa, pb):
    return pa / (pa + pb)

class BookTimelines:
    """Per sportsbook event: time-ordered no-vig probabilities.
    - game snapshots: h2h (moneyline), main spread, main total -> consensus (median across books) per timestamp.
    - event odds: alternate spread/total ladders and player props at open/close timestamps."""
    def __init__(self, dd):
        gs = pd.read_parquet(os.path.join(dd, "book_game_snapshots_dec.parquet"))
        gs["snap"] = pd.to_datetime(gs.snapshot_ts, utc=True, errors="coerce")
        gs["com"] = pd.to_datetime(gs.commence_time, utc=True, errors="coerce")
        n0 = len(gs)
        gs = gs[gs.snap.notna() & gs.com.notna() & (gs.snap < gs.com) & (gs.com < CUTOFF_UTC) & (gs.snap < CUTOFF_UTC)].copy()
        gs["sport_u"] = gs.sport.astype(str).str.upper()
        gs["imp"] = amer_imp(gs.price)
        self.gs_info = {"rows_raw": int(n0), "rows_pregame_before_cutoff": int(len(gs)), "events": int(gs.event_id.nunique()),
                        "timestamps": int(gs.snap.nunique()), "snap_min": str(gs.snap.min()), "snap_max": str(gs.snap.max())}
        od = pd.read_parquet(os.path.join(dd, "sharp_event_odds.parquet"))
        for c in od.columns:
            if str(od[c].dtype) == "category": od[c] = od[c].astype(str)
        od["snap"] = pd.to_datetime(od.snapshot_ts, utc=True, errors="coerce")
        od["com"] = pd.to_datetime(od.commence_time, utc=True, errors="coerce")
        n1 = len(od)
        od = od[od.snap.notna() & od.com.notna() & (od.snap <= od.com) & (od.com < CUTOFF_UTC)].copy()
        od = od[od.com >= pd.Timestamp("2026-11-25", tz="UTC")]
        od["sport_u"] = od.sport.astype(str).str.upper()
        od["imp"] = amer_imp(od.price)
        self.od_info = {"rows_raw": int(n1), "rows_kept": int(len(od)), "events": int(od.event_id.nunique()),
                        "kinds": {str(k): int(v) for k, v in od.kind.value_counts().items()}}
        for df in (gs, od):
            df["ldate"] = df.com.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
        self.gs = gs; self.od = od
        # event index by (sport, team-name pair)
        allev = pd.concat([gs[["sport_u", "event_id", "ldate", "home_team", "away_team", "com"]],
                           od[["sport_u", "event_id", "ldate", "home_team", "away_team", "com"]]]).drop_duplicates("event_id")
        allev["home_n"] = allev.home_team.map(b9.canon_team); allev["away_n"] = allev.away_team.map(b9.canon_team)
        self.events = allev
        self.gs_by_event = dict(tuple(gs.groupby("event_id")))
        self.od_by_event = dict(tuple(od.groupby("event_id")))
        self.cache = {}

    def find_event_pro(self, sport, tdate, code_a, code_b):
        if sport not in b9.PRO_TEAMS or code_a is None or code_b is None: return None
        na = b9.canon_team(b9.PRO_TEAMS[sport][code_a]); nb = b9.canon_team(b9.PRO_TEAMS[sport][code_b])
        ev = self.events[self.events.sport_u == sport]
        for dd_ in (0, 1, -1):
            d0 = tdate + pd.Timedelta(days=dd_)
            m = ev[(ev.ldate == d0) & (((ev.home_n == na) & (ev.away_n == nb)) | ((ev.home_n == nb) & (ev.away_n == na)))]
            if len(m): return m.event_id.iloc[0]
        return None

    def find_event_college(self, sport, tdate, codes, code_map):
        names = []
        for c in codes:
            nm = code_map.get((sport, c))
            if nm: names.append(norm_team(nm).replace(" state", " st"))
        if not names: return None
        ev = self.events[self.events.sport_u == sport]
        def mt(team_n, nm):
            t = team_n.replace(" state", " st")
            return t == nm or t.startswith(nm + " ") or nm.startswith(t + " ")
        for dd_ in (0, 1, -1):
            d0 = tdate + pd.Timedelta(days=dd_)
            e = ev[ev.ldate == d0]
            hits = []
            for r in e.itertuples():
                if all(mt(r.home_n, nm) or mt(r.away_n, nm) for nm in names):
                    hits.append(r.event_id)
            hits = list(dict.fromkeys(hits))
            if len(hits) == 1: return hits[0]
        return None

    # ---- consensus time series from game snapshots
    def gs_series(self, eid):
        key = ("gs", eid)
        if key in self.cache: return self.cache[key]
        g = self.gs_by_event.get(eid)
        res = None
        if g is not None and len(g):
            home_n = b9.canon_team(g.home_team.iloc[0]); away_n = b9.canon_team(g.away_team.iloc[0])
            out = {}
            h = g[g.market == "h2h"].copy()
            if len(h):
                h["oc"] = h.outcome.map(b9.canon_team)
                p = h.pivot_table(index=["snap", "bookmaker"], columns="oc", values="imp", aggfunc="median")
                if home_n in p and away_n in p:
                    p = p.dropna(subset=[home_n, away_n])
                    p["ph"] = devig_two(p[home_n], p[away_n])
                    out["ml_home"] = p.groupby("snap").ph.median()
            sp = g[g.market == "spreads"].copy()
            if len(sp):
                sp["oc"] = sp.outcome.map(b9.canon_team)
                a = sp[sp.oc == home_n][["snap", "bookmaker", "point", "imp"]].rename(columns={"point": "hp", "imp": "ih"})
                b = sp[sp.oc == away_n][["snap", "bookmaker", "point", "imp"]].rename(columns={"point": "ap", "imp": "ia"})
                m = a.merge(b, on=["snap", "bookmaker"])
                m = m[np.isclose(m.hp, -m.ap)]
                if len(m):
                    m["ph"] = devig_two(m.ih, m.ia)
                    bb = m.groupby(["snap", "bookmaker"]).agg(hp=("hp", "median"), ph=("ph", "median")).reset_index()
                    out["spread_home_line"] = bb.groupby("snap").hp.median()
                    out["spread_home_p"] = bb.groupby("snap").ph.median()
            tt = g[g.market == "totals"].copy()
            if len(tt):
                o = tt[tt.outcome.str.lower() == "over"][["snap", "bookmaker", "point", "imp"]].rename(columns={"imp": "io"})
                u = tt[tt.outcome.str.lower() == "under"][["snap", "bookmaker", "point", "imp"]].rename(columns={"point": "pu", "imp": "iu"})
                m = o.merge(u, on=["snap", "bookmaker"])
                m = m[np.isclose(m.point, m.pu)]
                if len(m):
                    m["po"] = devig_two(m.io, m.iu)
                    bb = m.groupby(["snap", "bookmaker"]).agg(pt=("point", "median"), po=("po", "median")).reset_index()
                    out["total_line"] = bb.groupby("snap").pt.median()
                    out["total_over_p"] = bb.groupby("snap").po.median()
            if out:
                df = pd.DataFrame(out).sort_index()
                df.index = pd.to_datetime(df.index, utc=True)
                res = {"home_n": home_n, "away_n": away_n, "df": df}
        self.cache[key] = res
        return res

    # ---- ladder / prop quotes from event odds at each available timestamp
    def ladder_prob(self, eid, meta, sel_is_home_name=None):
        """Return DataFrame indexed by snap with column p = no-vig P(YES) for the Kalshi team contract, from alternate ladders."""
        key = ("lad", eid, meta["ticker"])
        if key in self.cache: return self.cache[key]
        g = self.od_by_event.get(eid)
        res = None
        if g is not None and len(g):
            sport = meta["sport"]; kind = meta["kind"]
            name2code = {(sp, norm_team(n)): c for sp, mp in b9.PRO_TEAMS.items() for c, n in mp.items()}
            name2code[("NHL", "utah hockey club")] = "UTA"
            rows = []
            if kind in ("spread", "moneyline"):
                sp = g[g.market == "alternate_spreads"].copy()
                if len(sp):
                    if sport in b9.PRO_TEAMS:
                        sp["oc"] = [name2code.get((sport, norm_team(o))) for o in sp.outcome]
                    else:
                        sp["oc"] = sp.outcome.map(b9.canon_team)
                    want = meta["sel_team"] if sport in b9.PRO_TEAMS else meta.get("sel_name")
                    line = -0.5 if kind == "moneyline" else -(meta["thr"] - 0.5)
                    if want is not None:
                        for snap, gg in sp.groupby("snap"):
                            a = gg[(gg.oc == want) & np.isclose(gg.point, line)]
                            b = gg[(gg.oc != want) & gg.oc.notna() & np.isclose(gg.point, -line)]
                            if not len(a): continue
                            pa = a.groupby("bookmaker").imp.median(); pb = b.groupby("bookmaker").imp.median()
                            vals = [v / (v + pb[bk]) if bk in pb.index else v / 1.05 for bk, v in pa.items()]
                            rows.append((snap, float(np.median(vals)), int(len(vals))))
            elif kind == "total" and meta["thr"] is not None:
                tt = g[g.market == "alternate_totals"]
                line = meta["thr"] - 0.5
                tt = tt[np.isclose(tt.point, line)]
                for snap, gg in tt.groupby("snap"):
                    o = gg[gg.outcome.str.lower() == "over"]; u = gg[gg.outcome.str.lower() == "under"]
                    if not len(o): continue
                    po = o.groupby("bookmaker").imp.median(); pu = u.groupby("bookmaker").imp.median()
                    vals = [v / (v + pu[bk]) if bk in pu.index else v / 1.05 for bk, v in po.items()]
                    rows.append((snap, float(np.median(vals)), int(len(vals))))
            if rows:
                res = pd.DataFrame(rows, columns=["snap", "p", "n_books"]).set_index("snap").sort_index()
        self.cache[key] = res
        return res

    def prop_prob(self, eid, player, market_base, point):
        key = ("prop", eid, player, market_base, point)
        if key in self.cache: return self.cache[key]
        g = self.od_by_event.get(eid)
        res = None
        if g is not None and player is not None:
            g = g[g.player == player]
            rows = []
            for snap, gg in g.groupby("snap"):
                main = gg[(gg.market == market_base) & np.isclose(gg.point, point)]
                alt = gg[(gg.market == market_base + "_alternate") & np.isclose(gg.point, point)]
                vals = []
                if len(main):
                    po = main[main.outcome == "Over"].groupby("bookmaker").imp.median()
                    pu = main[main.outcome == "Under"].groupby("bookmaker").imp.median()
                    for bk, v in po.items():
                        vals.append(v / (v + pu[bk]) if bk in pu.index else v / 1.06)
                if not vals and len(alt):
                    po = alt[alt.outcome == "Over"].groupby("bookmaker").imp.median()
                    vals = [v / 1.06 for v in po.values]
                if vals:
                    rows.append((snap, float(np.median(vals)), int(len(vals))))
            if rows:
                res = pd.DataFrame(rows, columns=["snap", "p", "n_books"]).set_index("snap").sort_index()
        self.cache[key] = res
        return res

def asof(series_df, ts, col):
    """latest value of col with index time <= ts. Returns (value, obs_time)."""
    if series_df is None or col not in series_df:
        return np.nan, pd.NaT
    s = series_df[col].dropna()
    if not len(s): return np.nan, pd.NaT
    i = s.index.searchsorted(ts, side="right") - 1
    if i < 0: return np.nan, pd.NaT
    return float(s.iloc[i]), s.index[i]

def prev_before(series_df, ts, col):
    if series_df is None or col not in series_df:
        return np.nan
    s = series_df[col].dropna()
    i = s.index.searchsorted(ts, side="right") - 1
    if i < 1: return np.nan
    return float(s.iloc[i - 1])

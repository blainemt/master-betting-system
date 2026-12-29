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

def _ss(index, ts):
    a = index.values.astype("datetime64[ns]")
    t = np.datetime64(pd.Timestamp(ts).tz_convert("UTC").tz_localize(None), "ns")
    return int(np.searchsorted(a, t, side="right"))

def asof(series_df, ts, col):
    """latest value of col with index time <= ts. Returns (value, obs_time)."""
    if series_df is None or col not in series_df:
        return np.nan, pd.NaT
    s = series_df[col].dropna()
    if not len(s): return np.nan, pd.NaT
    i = _ss(s.index, ts) - 1
    if i < 0: return np.nan, pd.NaT
    return float(s.iloc[i]), s.index[i]

def prev_before(series_df, ts, col):
    if series_df is None or col not in series_df:
        return np.nan
    s = series_df[col].dropna()
    i = _ss(s.index, ts) - 1
    if i < 1: return np.nan
    return float(s.iloc[i - 1])

# ----------------------------------------------------------------------------- assembly
def assemble(dd, smoke=False):
    audit = {}
    graded, ginfo, la = load_graded(dd)
    audit["graded"] = ginfo
    W, pinfo = load_paths(dd)
    audit["snapshots"] = pinfo
    log("paths", pinfo)
    tick = W.drop_duplicates("ticker")[["ticker", "sport", "series", "event", "tdate", "start"]].copy()
    metas = {t: dict(parse_market(t), ticker=t) for t in tick.ticker}
    for t, m in metas.items():
        m["sport"] = m["sport"]
    H, fin = load_scores(dd, la)
    team_ev = tick[tick.series.map(market_kind).isin(["moneyline", "spread", "total"])][["sport", "event", "tdate"]].drop_duplicates()
    team_ev["teams"] = [parse_event(e)[1] for e in team_ev.event]
    ev_scores, sstats = build_event_scores(team_ev, H, fin)
    audit["event_scores"] = dict(sstats, team_events=int(len(team_ev)))
    prop_settle, pstats = build_prop_settlement(dd, metas)
    audit["prop_box_settlement"] = pstats
    settle = {}; src = {}; agree = {"agree": 0, "conflict": 0}
    for t, m in metas.items():
        y = None; s_ = None
        if m["kind"] in ("moneyline", "spread", "total"):
            y = settle_team(m, ev_scores); s_ = "score"
        elif m["kind"] == "prop":
            y = prop_settle.get(t); s_ = "box"
        g = graded.get(t)
        if y is not None and g is not None:
            if int(y) == int(g): agree["agree"] += 1
            else:
                agree["conflict"] += 1; y = None; s_ = "conflict_excluded"
        if y is None and g is not None and s_ != "conflict_excluded":
            y = int(g); s_ = "graded"
        if y is not None:
            settle[t] = int(y); src[t] = s_
    audit["settlement_vs_graded"] = agree
    tick["yes_won"] = tick.ticker.map(settle)
    tick["settle_src"] = tick.ticker.map(src)
    nsn = W.groupby("ticker").size()
    tick["n_snaps"] = tick.ticker.map(nsn)
    settled = tick[tick.yes_won.notna() & (tick.n_snaps >= 2)].copy()
    audit["coverage"] = {
        "snapshot_tickers": int(len(tick)),
        "snapshot_tickers_settled": int(tick.yes_won.notna().sum()),
        "settled_with_ge2_snaps": int(len(settled)),
        "settle_src_counts": {str(k): int(v) for k, v in settled.settle_src.value_counts().items()},
        "settled_by_sport_kind": {f"{a}|{b}": int(v) for (a, b), v in settled.groupby(["sport", settled.series.map(market_kind)]).size().items()},
        "graded_tickers_in_snapshots": int(tick.ticker.isin(list(graded.keys())).sum()),
    }
    log("coverage", audit["coverage"])
    W = W[W.ticker.isin(set(settled.ticker))].copy()
    W = W.merge(settled[["ticker", "yes_won", "settle_src"]], on="ticker", how="left")
    return W, tick, metas, audit, la

def college_code_map(la):
    rows = la.copy()
    rows["sport"] = rows.sport.astype(str).str.upper().replace({"CBB": "NCAAB", "CFB": "NCAAF"})
    pm = {t: b9.parse_ticker(t) for t in rows.ticker.astype(str).unique()}
    rows["teams"] = rows.ticker.astype(str).map(lambda t: pm[t][2])
    rows["sel"] = rows.ticker.astype(str).map(lambda t: pm[t][3])
    rows["series"] = rows.ticker.astype(str).str.split("-").str[0]
    rows["kind"] = rows.series.map(b9.leg_kind)
    desc_col = None
    for c in ["desc", "selection_desc", "description", "leg_desc", "title"]:
        if c in rows.columns: desc_col = c; break
    if desc_col is None:
        return {}, None
    rows["desc"] = rows[desc_col]
    return b9.build_college_code_map(rows), desc_col

def attach_books(W, metas, books, code_map, la):
    """Attach as-of sportsbook probabilities to every Kalshi snapshot row."""
    cov = {"reasons": {}}
    tick = W.drop_duplicates("ticker")
    # player mapping for props via batch09 index on event odds
    od = books.od.copy()
    od["home_c"] = od.home_team.map(b9.canon_team); od["away_c"] = od.away_team.map(b9.canon_team)
    od["is_open"] = od.kind.astype(str).eq("open")
    idx = b9.OddsIndex(od)
    tinfo = {}
    for r in tick.itertuples():
        m = metas[r.ticker]
        sport = r.sport; kind = m["kind"]
        info = {"eid": None, "reason": None, "player": None, "sel_name": None}
        if kind in ("moneyline", "spread", "total", "prop"):
            if sport in b9.PRO_TEAMS:
                a, b = b9.split_teams(m["teams"], sport)
                if kind == "prop":
                    fp, why = idx.find_player(sport, m["tdate"], m["psubj"] or "")
                    if fp is None:
                        # fallback: team-based event lookup
                        info["eid"] = books.find_event_pro(sport, m["tdate"], a, b); info["reason"] = "player_" + why
                    else:
                        info["player"], info["eid"] = fp
                else:
                    info["eid"] = books.find_event_pro(sport, m["tdate"], a, b)
                    if info["eid"] is None: info["reason"] = "no_book_event"
            elif sport in ("NCAAB", "NCAAF") and kind != "prop":
                codes = []
                if kind in ("moneyline", "spread") and m["sel_team"]:
                    code = m["sel_team"]; codes.append(code)
                    tm = m["teams"] or ""
                    if tm.startswith(code): codes.append(tm[len(code):])
                    elif tm.endswith(code): codes.append(tm[:-len(code)])
                else:
                    tm = m["teams"] or ""
                    known = sorted(set(c for (sp_, c) in code_map if sp_ == sport), key=len, reverse=True)
                    for c1 in known:
                        if tm.startswith(c1) and tm[len(c1):] in known:
                            codes = [c1, tm[len(c1):]]; break
                    if not codes:
                        for c2 in known:
                            if tm.endswith(c2) and tm[:len(tm) - len(c2)] in known:
                                codes = [tm[:len(tm) - len(c2)], c2]; break
                info["eid"] = books.find_event_college(sport, m["tdate"], codes, code_map)
                if m["sel_team"]:
                    nm = code_map.get((sport, m["sel_team"]))
                    info["sel_name"] = b9.canon_team(nm) if nm else None
                if info["eid"] is None: info["reason"] = "college_event_unmapped"
        tinfo[r.ticker] = info
    # per ticker compute arrays
    cols = {k: np.full(len(W), np.nan) for k in ["p_book_yes", "p_book_prev", "book_age_min", "book_nobs_before",
                                                  "ml_team_p", "ml_team_move", "main_line", "main_line_move", "main_p", "main_p_move"]}
    srcs = np.array(["none"] * len(W), dtype=object)
    lookahead_viol = 0
    W = W.reset_index(drop=True)
    grp = W.groupby("ticker").indices
    for t, ii in grp.items():
        m = metas[t]; info = tinfo[t]; eid = info["eid"]
        kind = m["kind"]; sport = W.sport.values[ii][0]
        ts_arr = W.snap_ts.values[ii]
        if eid is None:
            cov["reasons"][info["reason"] or "no_event"] = cov["reasons"].get(info["reason"] or "no_event", 0) + 1
            continue
        gs = books.gs_series(eid)
        lad = None; prop = None
        if kind in ("moneyline", "spread", "total"):
            mm = dict(m); mm["sel_name"] = info["sel_name"]
            lad = books.ladder_prob(eid, mm)
        elif kind == "prop" and m["series"] in b9.PLAYER_MARKETS and m["thr"] is not None:
            prop = books.prop_prob(eid, info["player"], b9.PLAYER_MARKETS[m["series"]], m["thr"] - 0.5)
        # selected team home?
        home_sel = None
        if gs is not None and kind in ("moneyline", "spread"):
            if sport in b9.PRO_TEAMS and m["sel_team"] in b9.PRO_TEAMS[sport]:
                home_sel = b9.canon_team(b9.PRO_TEAMS[sport][m["sel_team"]]) == gs["home_n"]
            elif info["sel_name"]:
                home_sel = info["sel_name"] == gs["home_n"] or gs["home_n"].startswith(info["sel_name"])
        got = False
        for j, ix in enumerate(ii):
            ts = pd.Timestamp(ts_arr[j]).tz_localize("UTC") if pd.Timestamp(ts_arr[j]).tzinfo is None else pd.Timestamp(ts_arr[j])
            # contract probability: ladder/prop first, moneyline h2h fallback
            p, pt = (np.nan, pd.NaT)
            s_ = "none"
            if lad is not None:
                p, pt = asof(lad, ts, "p")
                if np.isfinite(p): s_ = "ladder"
            if not np.isfinite(p) and prop is not None:
                p, pt = asof(prop, ts, "p")
                if np.isfinite(p): s_ = "prop"
            if not np.isfinite(p) and kind == "moneyline" and gs is not None and home_sel is not None:
                ph, pt = asof(gs["df"], ts, "ml_home")
                if np.isfinite(ph):
                    p = ph if home_sel else 1 - ph; s_ = "h2h"
            if np.isfinite(p):
                got = True
                cols["p_book_yes"][ix] = p; srcs[ix] = s_
                cols["book_age_min"][ix] = (ts - pt).total_seconds() / 60.0
                if pt > ts: lookahead_viol += 1
                sdf = lad if s_ == "ladder" else (prop if s_ == "prop" else None)
                if sdf is not None:
                    pv = prev_before(sdf, pt + pd.Timedelta(seconds=1), "p")
                    cols["p_book_prev"][ix] = pv
                    cols["book_nobs_before"][ix] = int((sdf.index <= ts).sum())
                elif gs is not None:
                    pv = prev_before(gs["df"], pt + pd.Timedelta(seconds=1), "ml_home")
                    if np.isfinite(pv): cols["p_book_prev"][ix] = pv if home_sel else 1 - pv
                    cols["book_nobs_before"][ix] = int((gs["df"]["ml_home"].dropna().index <= ts).sum()) if "ml_home" in gs["df"] else np.nan
            # game-level context series (main lines) for every kind
            if gs is not None:
                df = gs["df"]
                if kind in ("moneyline", "spread", "prop") or True:
                    if "ml_home" in df:
                        ph, ptm = asof(df, ts, "ml_home")
                        if np.isfinite(ph):
                            if ptm > ts: lookahead_viol += 1
                            if home_sel is None:
                                cols["ml_team_p"][ix] = ph  # home prob for totals/props (context only)
                            else:
                                cols["ml_team_p"][ix] = ph if home_sel else 1 - ph
                            pp = prev_before(df, ptm + pd.Timedelta(seconds=1), "ml_home")
                            if np.isfinite(pp):
                                cols["ml_team_move"][ix] = (ph - pp) if (home_sel is None or home_sel) else -(ph - pp)
                if kind == "spread" and "spread_home_line" in df:
                    ln, ptl = asof(df, ts, "spread_home_line")
                    if np.isfinite(ln):
                        cols["main_line"][ix] = ln if (home_sel is None or home_sel) else -ln
                        pl = prev_before(df, ptl + pd.Timedelta(seconds=1), "spread_home_line")
                        if np.isfinite(pl): cols["main_line_move"][ix] = (ln - pl) if (home_sel is None or home_sel) else -(ln - pl)
                if kind == "total" and "total_line" in df:
                    ln, ptl = asof(df, ts, "total_line")
                    if np.isfinite(ln):
                        cols["main_line"][ix] = ln
                        pl = prev_before(df, ptl + pd.Timedelta(seconds=1), "total_line")
                        if np.isfinite(pl): cols["main_line_move"][ix] = ln - pl
                    po, _ = asof(df, ts, "total_over_p")
                    cols["main_p"][ix] = po
        cov["reasons"]["matched" if got else "event_found_no_contract_quote_asof"] = cov["reasons"].get("matched" if got else "event_found_no_contract_quote_asof", 0) + 1
    for k, v in cols.items():
        W[k] = v
    W["book_src"] = srcs
    cov["lookahead_violations"] = int(lookahead_viol)
    assert lookahead_viol == 0, "lookahead in sportsbook as-of join"
    cov["rows_with_book_contract_p"] = int(np.isfinite(W.p_book_yes).sum())
    cov["tickers_with_book_contract_p"] = int(W[W.p_book_yes.notna()].ticker.nunique())
    cov["book_src_rows"] = {str(k): int(v) for k, v in W.book_src.value_counts().items()}
    cov["rows_with_prev_book_obs"] = int(W.p_book_prev.notna().sum())
    cov["college_code_map_size"] = int(len(code_map))
    return W, cov

# ----------------------------------------------------------------------------- decision rows and maker orders
def build_decisions(W):
    W = W.sort_values(["ticker", "snap_ts"]).reset_index(drop=True)
    g = W.groupby("ticker", sort=False)
    W["n_path"] = g.snap_ts.transform("size")
    W["pos"] = g.cumcount()
    W["n_later"] = W.n_path - W.pos - 1
    for c in ["yes_bid", "yes_ask", "no_bid", "no_ask"]:
        W[c] = W[c].astype(float)
    W["yes_mid"] = (W.yes_bid + W.yes_ask) / 2
    W["prev_yes_mid"] = g.yes_mid.shift(1)
    W["prev2_yes_mid"] = g.yes_mid.shift(2)
    W["next_yes_mid"] = g.yes_mid.shift(-1)
    W["last_yes_mid"] = g.yes_mid.transform("last")
    W["k_vel1"] = W.yes_mid - W.prev_yes_mid
    W["k_vel2"] = W.yes_mid - W.prev2_yes_mid
    dt_prev = (W.snap_ts - g.snap_ts.shift(1)).dt.total_seconds() / 60
    W["mins_since_prev"] = dt_prev
    # future extrema over strictly later snapshots (reverse cumulative)
    def rev_cum(col, fn):
        out = np.full(len(W), np.nan)
        vals = W[col].values.astype(float)
        for t, ii in W.groupby("ticker", sort=False).indices.items():
            v = vals[ii]
            fut = np.full(len(v), np.nan)
            run = np.nan
            for j in range(len(v) - 1, -1, -1):
                fut[j] = run
                x = v[j]
                if np.isfinite(x):
                    run = x if not np.isfinite(run) else (min(run, x) if fn == "min" else max(run, x))
            out[ii] = fut
        return out
    for side in ["yes", "no"]:
        W[f"fut_min_{side}_ask"] = rev_cum(f"{side}_ask", "min")
        W[f"fut_min_{side}_bid"] = rev_cum(f"{side}_bid", "min")
    W["kind"] = W.series.map(market_kind)
    W["game"] = W.sport + ":" + W.event
    W["date"] = W.tdate
    return W

def make_orders(D):
    """One passive buy order per (decision snapshot with >=1 later snapshot, side, placement)."""
    D = D[D.n_later >= 1]
    rows = []
    for side in ["yes", "no"]:
        bid = D[f"{side}_bid"].values; ask = D[f"{side}_ask"].values
        spread = ask - bid
        mid = (bid + ask) / 2
        lims = {"bid": bid, "bid1": bid + 0.01, "mid": np.floor(mid * 100 + 1e-6) / 100, "askm1": ask - 0.01}
        for pl in PLACEMENTS:
            L = np.round(lims[pl], 4)
            ok = (bid > 0.005) & (ask < 0.995) & (ask > bid) & (L >= bid - 1e-9) & (L < ask - 1e-9) & (L >= 0.10 - 1e-9) & (L <= 0.90 + 1e-9)
            if pl == "bid1":
                ok &= spread >= 0.02 - 1e-9
            if not ok.any():
                continue
            sub = D[ok]
            Ls = L[ok]
            fa = sub[f"fut_min_{side}_ask"].values; fb = sub[f"fut_min_{side}_bid"].values
            touch = (fa <= Ls + 1e-9) | (fb < Ls - 1e-9)
            through = (fa < Ls - 1e-9) | (fb < Ls - 1e-9)
            win = sub.yes_won.values.astype(int) if side == "yes" else 1 - sub.yes_won.values.astype(int)
            o = pd.DataFrame({
                "ticker": sub.ticker.values, "sport": sub.sport.values, "kind": sub.kind.values, "series": sub.series.values,
                "game": sub.game.values, "date": sub.date.values, "snap_ts": sub.snap_ts.values, "side": side, "placement": pl,
                "limit": Ls, "bid": bid[ok], "ask": ask[ok], "spread": spread[ok], "minutes_to_tip": sub.minutes_to_tip.values,
                "fill_touch": touch.astype(int), "fill_through": through.astype(int), "win": win,
                "taker_ask": ask[ok],
                "p_book_side": (sub.p_book_yes.values if side == "yes" else 1 - sub.p_book_yes.values),
                "p_book_prev_side": (sub.p_book_prev.values if side == "yes" else 1 - sub.p_book_prev.values),
                "book_age_min": sub.book_age_min.values,
                "k_vel_side": (sub.k_vel1.values if side == "yes" else -sub.k_vel1.values),
                "k_vel2_side": (sub.k_vel2.values if side == "yes" else -sub.k_vel2.values),
                "ml_team_move": sub.ml_team_move.values, "main_line_move": sub.main_line_move.values,
                "book_nobs_before": sub.book_nobs_before.values, "settle_src": sub.settle_src.values,
                "decision_ix": sub.index.values,
            })
            rows.append(o)
    O = pd.concat(rows, ignore_index=True)
    O["book_gap_side"] = O.p_book_side - O.limit  # sportsbook no-vig minus our limit
    O["book_gap_vs_ask"] = O.p_book_side - O.taker_ask
    O["book_move_side"] = O.p_book_side - O.p_book_prev_side
    O["price_bucket"] = pd.cut(O.limit, [0.0999, 0.2, 0.4, 0.6, 0.8, 0.9001], labels=["10-20", "20-40", "40-60", "60-80", "80-90"]).astype(str)
    return O

def clustered_summ(d, pnl_col="pnl", cost_col="cost", win_col="win"):
    if len(d) == 0:
        return {"n": 0}
    v = d[pnl_col].values.astype(float)
    t, p = b9.min_cluster_t(v, d.game.values, d.date.values)
    cost = d[cost_col].values.astype(float)
    return {"n": int(len(d)), "wins": int((d[win_col].values == 1).sum()), "losses": int((d[win_col].values == 0).sum()),
            "hit_rate": float(d[win_col].mean()), "mean_price": float(np.nanmean(cost)),
            "ev_per_contract": float(v.mean()), "roi_on_cost": float(v.sum() / np.nansum(cost)) if np.nansum(cost) > 0 else None,
            "min_clustered_t": t, "p_one": p, "n_games": int(d.game.nunique()), "n_dates": int(d.date.nunique()),
            "n_tickers": int(d.ticker.nunique())}

def stage_a(W, fwd_start):
    """Cross-venue steam/lag: does sportsbook-minus-Kalshi gap and sportsbook movement predict Kalshi's subsequent move and settlement?"""
    A = W[W.p_book_yes.notna() & (W.n_later >= 1)].copy()
    A = A[(A.yes_ask > A.yes_bid) & (A.yes_bid > 0) & (A.yes_ask < 1)]
    A["gap"] = A.p_book_yes - A.yes_mid
    A["book_move"] = A.p_book_yes - A.p_book_prev
    A["next_move"] = A.next_yes_mid - A.yes_mid
    A["close_move"] = A.last_yes_mid - A.yes_mid
    A["main"] = A.sport.isin(MAIN)
    res = {"decision_rows_with_book": int(len(A)), "tickers": int(A.ticker.nunique()),
           "by_sport_kind": {f"{a}|{b}": int(v) for (a, b), v in A.groupby(["sport", "kind"]).size().items()},
           "book_src": {str(k): int(v) for k, v in A.book_src.value_counts().items()}}
    def corr_block(d, label):
        out = {"label": label, "n": int(len(d))}
        if len(d) < 10: return out
        for x in ["gap", "book_move", "ml_team_move", "main_line_move"]:
            for y in ["next_move", "close_move"]:
                m = d[x].notna() & d[y].notna()
                if m.sum() > 10 and d.loc[m, x].std() > 0 and d.loc[m, y].std() > 0:
                    out[f"corr_{x}_vs_{y}"] = float(np.corrcoef(d.loc[m, x], d.loc[m, y])[0, 1])
                    # slope of subsequent Kalshi move on signal, date-clustered t
                    xv = d.loc[m, x].values; yv = d.loc[m, y].values
                    beta = float(np.polyfit(xv, yv, 1)[0]) if len(xv) > 2 else None
                    out[f"slope_{y}_on_{x}"] = beta
                    out[f"n_{x}_vs_{y}"] = int(m.sum())
        # direction hit: sign(gap) predicts sign(next move) when |gap| >= 2c
        m = d.gap.abs() >= 0.02
        mm = m & (d.next_move != 0) & d.next_move.notna()
        if mm.sum():
            out["share_next_move_toward_book_when_gap_ge_2c"] = float((np.sign(d.loc[mm, "next_move"]) == np.sign(d.loc[mm, "gap"])).mean())
            out["n_gap_ge_2c_next_nonzero"] = int(mm.sum())
        mc = m & (d.close_move != 0)
        if mc.sum():
            out["share_close_move_toward_book_when_gap_ge_2c"] = float((np.sign(d.loc[mc, "close_move"]) == np.sign(d.loc[mc, "gap"])).mean())
        # settlement accuracy: Brier of book vs Kalshi mid vs ask
        y = d.yes_won.values.astype(float)
        out["brier_kalshi_mid"] = float(np.mean((d.yes_mid.values - y) ** 2))
        out["brier_book"] = float(np.mean((d.p_book_yes.values - y) ** 2))
        out["brier_kalshi_yes_ask"] = float(np.mean((d.yes_ask.values - y) ** 2))
        blend = 0.5 * d.yes_mid.values + 0.5 * d.p_book_yes.values
        out["brier_blend_50_50"] = float(np.mean((blend - y) ** 2))
        dl = -(y * np.log(b9.clip(d.p_book_yes.values)) + (1 - y) * np.log(1 - b9.clip(d.p_book_yes.values))) + \
             (y * np.log(b9.clip(d.yes_mid.values)) + (1 - y) * np.log(1 - b9.clip(d.yes_mid.values)))
        t, p = b9.min_cluster_t(dl, d.game.values, d.date.values)
        out["logloss_book_minus_kalshi_mid"] = float(dl.mean()); out["logloss_diff_min_cluster_t"] = t
        # gap buckets -> realized yes rate vs mid
        gb = pd.cut(d.gap, [-1, -0.06, -0.03, -0.01, 0.01, 0.03, 0.06, 1])
        tab = d.groupby(gb, observed=True).agg(n=("yes_won", "size"), yes_rate=("yes_won", "mean"), mid=("yes_mid", "mean"), book=("p_book_yes", "mean"),
                                               next_move=("next_move", "mean"), close_move=("close_move", "mean"))
        out["gap_buckets"] = {str(k): {kk: (None if pd.isna(vv) else float(vv)) for kk, vv in v.items()} for k, v in tab.iterrows()}
        return out
    res["ALL"] = corr_block(A, "ALL_incl_ncaab")
    res["MAIN"] = corr_block(A[A.main], "MAIN")
    res["MAIN_wf"] = corr_block(A[A.main & (A.date < fwd_start)], "MAIN_wf_segment")
    res["MAIN_forward"] = corr_block(A[A.main & (A.date >= fwd_start)], "MAIN_forward_segment")
    res["NCAAB_shadow"] = corr_block(A[~A.main], "NCAAB_shadow")
    for k in ["moneyline", "spread", "total", "prop"]:
        res[f"MAIN_{k}"] = corr_block(A[A.main & (A.kind == k)], f"MAIN_{k}")
    return res, A

def steam_taker_rows(A):
    """Side-level taker rows: buy YES at yes_ask or NO at no_ask when sportsbook no-vig exceeds that ask by a gap."""
    rows = []
    for side in ["yes", "no"]:
        ask = A[f"{side}_ask"].values
        pb = A.p_book_yes.values if side == "yes" else 1 - A.p_book_yes.values
        pprev = A.p_book_prev.values if side == "yes" else 1 - A.p_book_prev.values
        win = A.yes_won.values.astype(int) if side == "yes" else 1 - A.yes_won.values.astype(int)
        d = pd.DataFrame({"ticker": A.ticker.values, "sport": A.sport.values, "kind": A.kind.values, "game": A.game.values, "date": A.date.values,
                          "snap_ts": A.snap_ts.values, "side": side, "ask": ask, "p_book_side": pb, "win": win,
                          "minutes_to_tip": A.minutes_to_tip.values, "book_move_side": pb - pprev,
                          "k_vel_side": A.k_vel1.values if side == "yes" else -A.k_vel1.values})
        rows.append(d)
    S = pd.concat(rows, ignore_index=True)
    S = S[(S.ask >= 0.10) & (S.ask <= 0.90)]
    S["edge"] = S.p_book_side - S.ask - fee(S.ask, TAKER_K)
    S["gap"] = S.p_book_side - S.ask
    S["cost"] = S.ask + fee(S.ask, TAKER_K)
    S["pnl"] = S.win - S.cost
    return S

def stage_b(O):
    res = {}
    def block(d, label):
        out = {"label": label, "orders": int(len(d))}
        if not len(d): return out
        for fd in ["fill_touch", "fill_through"]:
            f = d[d[fd] == 1]; u = d[d[fd] == 0]
            r = {"fill_rate": float(d[fd].mean()), "n_filled": int(len(f)), "n_unfilled": int(len(u)),
                 "win_rate_filled": float(f.win.mean()) if len(f) else None,
                 "win_rate_unfilled": float(u.win.mean()) if len(u) else None,
                 "mean_limit": float(d.limit.mean()), "mean_limit_filled": float(f.limit.mean()) if len(f) else None}
            if len(f):
                r["adverse_selection_limit_minus_winrate_filled"] = float(f.limit.mean() - f.win.mean())
                r["ev_filled_maker_fee"] = float((f.win - f.limit - fee(f.limit, MAKER_K)).mean())
                r["ev_filled_taker_fee"] = float((f.win - f.limit - fee(f.limit, TAKER_K)).mean())
                r["ev_filled_zero_fee"] = float((f.win - f.limit).mean())
                tk = f.taker_ask.values
                r["taker_ev_same_decisions_taker_fee"] = float((f.win.values - tk - fee(tk, TAKER_K)).mean())
            if len(u):
                r["ev_unfilled_if_filled_at_limit_maker_fee"] = float((u.win - u.limit - fee(u.limit, MAKER_K)).mean())
            if len(f) and len(u):
                r["win_rate_filled_minus_unfilled"] = r["win_rate_filled"] - r["win_rate_unfilled"]
            out[fd] = r
        return out
    M = O[O.sport.isin(MAIN)]
    res["ALL_incl_ncaab"] = block(O, "ALL")
    for pl in PLACEMENTS:
        res[f"MAIN|{pl}"] = block(M[M.placement == pl], f"MAIN|{pl}")
        for side in ["yes", "no"]:
            res[f"MAIN|{pl}|{side}"] = block(M[(M.placement == pl) & (M.side == side)], f"MAIN|{pl}|{side}")
        for pb in ["10-20", "20-40", "40-60", "60-80", "80-90"]:
            res[f"MAIN|{pl}|{pb}"] = block(M[(M.placement == pl) & (M.price_bucket == pb)], f"MAIN|{pl}|{pb}")
    for k in ["moneyline", "spread", "total", "prop"]:
        res[f"MAIN|kind={k}"] = block(M[M.kind == k], f"MAIN|kind={k}")
    for sp in ["NBA", "NHL", "NFL", "NCAAF"]:
        res[f"sport={sp}"] = block(M[M.sport == sp], f"sport={sp}")
    res["NCAAB_shadow"] = block(O[~O.sport.isin(MAIN)], "NCAAB_shadow")
    # book-gap split for adverse selection filtering
    for pl in PLACEMENTS:
        d = M[(M.placement == pl) & M.book_gap_side.notna()]
        res[f"MAIN|{pl}|book_gap_ge_0.02"] = block(d[d.book_gap_side >= 0.02], f"MAIN|{pl}|book_gap_ge_0.02")
        res[f"MAIN|{pl}|book_gap_lt_-0.02"] = block(d[d.book_gap_side < -0.02], f"MAIN|{pl}|book_gap_lt_-0.02")
    return res

# ----------------------------------------------------------------------------- Stage C: GPU adverse-selection filter
FEATS = ["limit", "spread", "minutes_to_tip", "k_vel_side", "k_vel2_side", "mins_since_prev", "book_gap_side", "book_gap_vs_ask",
         "book_move_side", "book_age_min", "ml_team_move", "main_line_move", "book_nobs_before", "side_yes", "pl_bid", "pl_bid1",
         "pl_mid", "pl_askm1", "sp_NBA", "sp_NHL", "sp_NFL", "sp_NCAAB", "sp_NCAAF", "kd_moneyline", "kd_spread", "kd_total", "kd_prop",
         "logit_limit"]

def feat_frame(O, D):
    X = O.copy()
    X["mins_since_prev"] = D.mins_since_prev.values[O.decision_ix.values]
    X["side_yes"] = (X.side == "yes").astype(float)
    for pl in PLACEMENTS:
        X[f"pl_{pl}"] = (X.placement == pl).astype(float)
    for sp in ["NBA", "NHL", "NFL", "NCAAB", "NCAAF"]:
        X[f"sp_{sp}"] = (X.sport == sp).astype(float)
    for k in ["moneyline", "spread", "total", "prop"]:
        X[f"kd_{k}"] = (X.kind == k).astype(float)
    X["logit_limit"] = b9.logit(np.clip(X.limit.values, 1e-3, 1 - 1e-3))
    return X

def train_xgb_bin(X, y, offset, gpu, rounds=300, seed=0):
    import xgboost as xgb
    p = {"objective": "binary:logistic", "max_depth": 4, "eta": 0.05, "subsample": 0.8, "colsample_bytree": 0.8,
         "min_child_weight": 20, "lambda": 5.0, "tree_method": "hist", "device": "cuda" if gpu else "cpu", "seed": seed, "nthread": 8}
    dm = xgb.DMatrix(X, label=y, base_margin=offset)
    return xgb.train(p, dm, num_boost_round=rounds)

def pred_xgb_bin(bst, X, offset):
    import xgboost as xgb
    return bst.predict(xgb.DMatrix(X, base_margin=offset))

def train_cat_bin(X, y, offset, gpu, iters=400, seed=0):
    from catboost import CatBoostClassifier
    m = CatBoostClassifier(iterations=iters, depth=5, learning_rate=0.05, l2_leaf_reg=10, loss_function="Logloss",
                           task_type="GPU" if gpu else "CPU", random_seed=seed, verbose=False, allow_writing_files=False)
    from catboost import Pool
    m.fit(Pool(X, label=y, baseline=np.asarray(offset, float)))
    return m

def pred_cat_bin(m, X, offset):
    from catboost import Pool
    return m.predict(Pool(X, baseline=np.asarray(offset, float)), prediction_type="Probability")[:, 1]

def train_torch_resid(X, y, offset, device, epochs=40, seed=0, hidden=32, wd=5e-2):
    import torch
    torch.manual_seed(seed)
    Xt = torch.tensor(X, dtype=torch.float32, device=device); yt = torch.tensor(y, dtype=torch.float32, device=device)
    ot = torch.tensor(offset, dtype=torch.float32, device=device)
    net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], hidden), torch.nn.ReLU(), torch.nn.Linear(hidden, hidden), torch.nn.ReLU(),
                              torch.nn.Linear(hidden, 1)).to(device)
    torch.nn.init.zeros_(net[-1].weight); torch.nn.init.zeros_(net[-1].bias)
    opt = torch.optim.Adam(net.parameters(), lr=3e-3, weight_decay=wd)
    n = len(y); bs = 8192
    for ep in range(epochs):
        perm = torch.randperm(n, device=device)
        for i in range(0, n, bs):
            j = perm[i:i + bs]
            d = 1.5 * torch.tanh(net(Xt[j]).squeeze(1))
            loss = torch.nn.functional.binary_cross_entropy_with_logits(ot[j] + d, yt[j])
            opt.zero_grad(); loss.backward(); opt.step()
    return net

def pred_torch_resid(net, X, offset, device):
    import torch
    with torch.no_grad():
        d = 1.5 * torch.tanh(net(torch.tensor(X, dtype=torch.float32, device=device)).squeeze(1))
        return torch.sigmoid(torch.tensor(offset, dtype=torch.float32, device=device) + d).cpu().numpy()

def prep_X(df, med=None, mu=None, sd=None):
    X = df[FEATS].astype(float).replace([np.inf, -np.inf], np.nan)
    if med is None:
        med = X.median().fillna(0.0)
    X = X.fillna(med)
    if mu is None:
        mu = X.mean(); sd = X.std().replace(0, 1.0).fillna(1.0)
    return X, med, mu, sd

def wf_models(X, D, device, gpu, smoke, fwd_start):
    dates = np.array(sorted(pd.unique(X.date)))
    blocks = b9.walk_forward_blocks(pd.Series(dates), 2 if smoke else 4, min_train_frac=0.35)
    X = X.copy()
    for c in ["p_fill_xgb", "p_fill_cat", "p_win_xgb", "p_win_cat", "p_win_torch", "p_win_ens", "p_fill_ens"]:
        X[c] = np.nan
    X["fold"] = -1
    folds = []
    for fi, (s, e) in enumerate(blocks):
        tr = X[X.date < s]; te = X[(X.date >= s) & (X.date <= e)]
        # drop train tickers/games overlapping test games
        te_games = set(te.game)
        tr = tr[~tr.game.isin(te_games)]
        if len(tr) < 500 or len(te) == 0:
            continue
        Xtr, med, mu, sd = prep_X(tr)
        Xte, _, _, _ = prep_X(te, med)
        off_tr = tr.logit_limit.values.astype(float); off_te = te.logit_limit.values.astype(float)
        # P(filled) touch
        yf = tr.fill_touch.values.astype(float)
        bx = train_xgb_bin(Xtr.values, yf, np.zeros(len(tr)), gpu, rounds=150 if smoke else 300)
        bc = train_cat_bin(Xtr.values, yf, np.zeros(len(tr)), gpu, iters=200 if smoke else 400)
        pf_x = pred_xgb_bin(bx, Xte.values, np.zeros(len(te))); pf_c = pred_cat_bin(bc, Xte.values, np.zeros(len(te)))
        # P(win | filled)
        fm = tr.fill_touch.values == 1
        info = {"fold": fi, "start": str(s.date()), "end": str(e.date()), "n_train": int(len(tr)), "n_test": int(len(te)),
                "n_train_filled": int(fm.sum()), "train_max_date": str(tr.date.max().date())}
        if fm.sum() >= 200:
            Xf = Xtr.values[fm]; yfw = tr.win.values[fm].astype(float); offf = off_tr[fm]
            wx = train_xgb_bin(Xf, yfw, offf, gpu, rounds=150 if smoke else 300)
            wc = train_cat_bin(Xf, yfw, offf, gpu, iters=200 if smoke else 400)
            Zf = ((Xtr[fm] - mu) / sd).values.astype(np.float32)
            wt = train_torch_resid(Zf, yfw.astype(np.float32), offf.astype(np.float32), device, epochs=15 if smoke else 40)
            pw_x = pred_xgb_bin(wx, Xte.values, off_te); pw_c = pred_cat_bin(wc, Xte.values, off_te)
            Zt = ((Xte - mu) / sd).values.astype(np.float32)
            pw_t = pred_torch_resid(wt, Zt, off_te.astype(np.float32), device)
        else:
            pw_x = pw_c = pw_t = 1 / (1 + np.exp(-off_te))
        idx = te.index
        X.loc[idx, "p_fill_xgb"] = pf_x; X.loc[idx, "p_fill_cat"] = pf_c
        X.loc[idx, "p_fill_ens"] = 0.5 * (pf_x + pf_c)
        X.loc[idx, "p_win_xgb"] = pw_x; X.loc[idx, "p_win_cat"] = pw_c; X.loc[idx, "p_win_torch"] = pw_t
        X.loc[idx, "p_win_ens"] = (pw_x + pw_c + pw_t) / 3
        X.loc[idx, "fold"] = fi
        folds.append(info)
        log("fold", info)
    oos = X[X.fold >= 0].copy()
    # accuracy on OOS
    acc = {}
    if len(oos):
        yf = oos.fill_touch.values.astype(float)
        acc["fill_brier_xgb"] = b9.brier(yf, oos.p_fill_xgb.values); acc["fill_brier_cat"] = b9.brier(yf, oos.p_fill_cat.values)
        acc["fill_brier_baserate"] = float(np.mean((yf.mean() - yf) ** 2))
        f = oos[oos.fill_touch == 1]
        if len(f):
            yw = f.win.values.astype(float)
            base = f.limit.values
            for m in ["p_win_xgb", "p_win_cat", "p_win_torch", "p_win_ens"]:
                acc[f"win_given_fill_brier_{m}"] = b9.brier(yw, f[m].values)
                acc[f"win_given_fill_logloss_{m}"] = b9.logloss(yw, f[m].values)
            acc["win_given_fill_brier_limit"] = b9.brier(yw, base)
            acc["win_given_fill_logloss_limit"] = b9.logloss(yw, base)
            bm = f.book_gap_side.notna()
            if bm.sum() > 20:
                acc["win_given_fill_brier_book_subset"] = b9.brier(yw[bm.values], f.p_book_side.values[bm.values])
                acc["win_given_fill_brier_limit_subset"] = b9.brier(yw[bm.values], base[bm.values])
                acc["win_given_fill_brier_ens_subset"] = b9.brier(yw[bm.values], f.p_win_ens.values[bm.values])
            acc["n_oos_filled_touch"] = int(len(f))
        acc["n_oos_orders"] = int(len(oos))
    return oos, folds, acc

# ----------------------------------------------------------------------------- strategies
def first_per_ticker_side(d):
    return d.sort_values("snap_ts").drop_duplicates(["ticker", "side"])

def build_strategies(oos, S, fwd_start):
    """Predeclared paper strategies (<= 40). Maker strategies use strictly verified fills; one order per ticker x side (first OOS decision)."""
    cands = []
    M = oos[oos.sport.isin(MAIN)].copy()
    M["edge_maker"] = M.p_win_ens - M.limit - fee(M.limit, MAKER_K)
    M["edge_taker_fee"] = M.p_win_ens - M.limit - fee(M.limit, TAKER_K)
    def mk(name, d, fill_col, fee_k, note):
        d = first_per_ticker_side(d)
        f = d[d[fill_col] == 1].copy()
        f["cost"] = f.limit + fee(f.limit, fee_k)
        f["pnl"] = f.win - f.cost
        cands.append({"candidate": name, "type": "maker", "fill_def": fill_col, "fee": "maker_0.0175" if fee_k == MAKER_K else "taker_0.07",
                      "rows": f, "eligible_orders": int(len(d)), "note": note})
    for pl in PLACEMENTS:
        d = M[M.placement == pl]
        mk(f"MAKER|{pl}|all|touch|makerfee", d, "fill_touch", MAKER_K, f"passive {pl} limit, strict-touch fills, maker fee")
        mk(f"MAKER|{pl}|all|through|makerfee", d, "fill_through", MAKER_K, f"passive {pl} limit, conservative-through fills, maker fee")
    for pl in ["bid1", "askm1"]:
        d = M[M.placement == pl]
        mk(f"MAKER|{pl}|model_edge_gt_0|touch|makerfee", d[d.edge_maker > 0], "fill_touch", MAKER_K, "GPU ensemble P(win|filled) - limit - maker fee > 0")
        mk(f"MAKER|{pl}|model_edge_gt_0|through|makerfee", d[d.edge_maker > 0], "fill_through", MAKER_K, "GPU ensemble edge > 0, conservative-through fills")
        mk(f"MAKER|{pl}|model_edge_gt_0.02|touch|makerfee", d[d.edge_maker > 0.02], "fill_touch", MAKER_K, "GPU ensemble edge > 2c")
        mk(f"MAKER|{pl}|book_gap_ge_0.01|touch|makerfee", d[d.book_gap_side >= 0.01], "fill_touch", MAKER_K, "sportsbook no-vig >= limit + 1c (as-of)")
        mk(f"MAKER|{pl}|book_gap_ge_0.03|touch|makerfee", d[d.book_gap_side >= 0.03], "fill_touch", MAKER_K, "sportsbook no-vig >= limit + 3c (as-of)")
        mk(f"MAKER|{pl}|low_fill_prob|touch|makerfee", d[d.p_fill_ens <= d.p_fill_ens.median()], "fill_touch", MAKER_K, "lower predicted fill probability (less adverse?)")
    d = M[(M.placement == "bid1") & (M.limit >= 0.80)]
    mk("MAKER|bid1|limit_ge_80c|touch|makerfee", d, "fill_touch", MAKER_K, "high-probability legs >= 80c, bid+1c")
    d = M[(M.placement == "askm1") & (M.limit >= 0.80)]
    mk("MAKER|askm1|limit_ge_80c|touch|makerfee", d, "fill_touch", MAKER_K, "high-probability legs >= 80c, ask-1c")
    d = M[(M.placement == "bid1") & (M.side == "no")]
    mk("MAKER|bid1|NO_side|touch|makerfee", d, "fill_touch", MAKER_K, "NO side passive bid+1c")
    d = M[(M.placement == "bid1")]
    mk("MAKER|bid1|all|touch|takerfee", d, "fill_touch", TAKER_K, "bid+1c evaluated at conservative taker fee")
    # steam taker
    SM = S[S.sport.isin(MAIN)].copy()
    def tk(name, d, note):
        d = first_per_ticker_side(d).copy()
        cands.append({"candidate": name, "type": "steam_taker", "fill_def": "taker_at_recorded_ask", "fee": "taker_0.07", "rows": d,
                      "eligible_orders": int(len(d)), "note": note})
    for gth in [0.02, 0.04, 0.06]:
        tk(f"STEAM|taker|gap_ge_{gth:.2f}", SM[SM.gap >= gth], f"sportsbook no-vig - Kalshi ask >= {gth}")
    tk("STEAM|taker|edge_after_fee_gt_0", SM[SM.edge > 0], "sportsbook no-vig exceeds ask + taker fee")
    tk("STEAM|taker|gap_ge_0.02_and_book_move_up", SM[(SM.gap >= 0.02) & (SM.book_move_side > 0.005)], "lag plus sportsbook moving toward side")
    tk("STEAM|taker|gap_le_-0.04_fade_other_side_note", SM[(SM.gap <= -0.04)], "side where Kalshi ask exceeds sportsbook by >= 4c (control: expect negative)")
    # 2-leg combos from top maker/steam signals
    rng = np.random.default_rng(15)
    def combos(name, legs, price_col, fee_k, note):
        rows = []
        legs = legs.drop_duplicates(["ticker", "side"])
        for dt, g in legs.groupby("date"):
            if g.game.nunique() < 2: continue
            seen = set(); made = 0; tries = 0
            ix = np.arange(len(g))
            while made < 40 and tries < 400:
                tries += 1
                pick = rng.choice(ix, size=2, replace=False)
                sub = g.iloc[pick]
                if sub.game.nunique() < 2: continue
                key = tuple(sorted(sub.ticker + "|" + sub.side))
                if key in seen: continue
                seen.add(key); made += 1
                P = float(np.prod(sub[price_col].values))
                win = int((sub.win == 1).all())
                rows.append({"date": dt, "game": "|".join(sorted(sub.game)), "ticker": "+".join(sorted(sub.ticker)), "price": P,
                             "cost": P + fee(P, fee_k), "win": win, "pnl": win - P - fee(P, fee_k), "sport": "+".join(sorted(set(sub.sport)))})
        cands.append({"candidate": name, "type": "combo2", "fill_def": "legs_verified", "fee": "maker_0.0175" if fee_k == MAKER_K else "taker_0.07",
                      "rows": pd.DataFrame(rows, columns=["date", "game", "ticker", "price", "cost", "win", "pnl", "sport"]),
                      "eligible_orders": int(len(legs)), "note": note})
    mk_legs = first_per_ticker_side(M[(M.placement == "bid1")])
    mk_legs = mk_legs[mk_legs.fill_touch == 1]
    combos("COMBO2|maker_bid1_filled_legs|makerfee", mk_legs, "limit", MAKER_K, "2-leg combos of verified-filled bid+1c maker legs; price = product of limits (approx, combo quote not recorded)")
    mk_f = first_per_ticker_side(M[(M.placement == "bid1") & (M.edge_maker > 0)])
    mk_f = mk_f[mk_f.fill_touch == 1]
    combos("COMBO2|maker_bid1_model_edge_filled|makerfee", mk_f, "limit", MAKER_K, "2-leg combos of verified-filled model-filtered maker legs (approx price)")
    st_legs = first_per_ticker_side(SM[SM.gap >= 0.02])
    combos("COMBO2|steam_taker_gap_ge_0.02|takerfee", st_legs, "ask", TAKER_K, "2-leg combos of steam-lag taker legs at recorded asks (approx price)")
    assert len(cands) <= 40, len(cands)
    return cands, M

def evaluate_candidates(cands, fwd_start):
    results = []
    for c in cands:
        d = c["rows"]
        r = {"candidate": c["candidate"], "type": c["type"], "fill_def": c["fill_def"], "fee": c["fee"], "note": c["note"],
             "eligible_orders": c["eligible_orders"]}
        if len(d):
            d = d.copy()
            d["date"] = pd.to_datetime(d.date)
        r["all"] = clustered_summ(d) if len(d) else {"n": 0}
        r["wf"] = clustered_summ(d[d.date < fwd_start]) if len(d) else {"n": 0}
        r["forward"] = clustered_summ(d[d.date >= fwd_start]) if len(d) else {"n": 0}
        r["contains_ncaab"] = bool(len(d) and d.sport.astype(str).str.contains("NCAAB").any())
        r["by_sport"] = {str(k): int(v) for k, v in d.sport.value_counts().items()} if len(d) else {}
        results.append(r)
    return results

def gate_eval(results, n_tests):
    praw = []
    for r in results:
        p = r["forward"].get("p_one")
        praw.append(np.nan if p is None else p)
    praw = np.array(praw, float)
    q = b9.bh_qvalues(praw)
    bonf = np.minimum(1.0, praw * max(1, n_tests))
    promoted = []
    for i, r in enumerate(results):
        f = r["forward"]; w = r["wf"]
        r["p_raw_forward"] = None if not np.isfinite(praw[i]) else float(praw[i])
        r["bonferroni_p"] = None if not np.isfinite(bonf[i]) else float(bonf[i])
        r["bh_q"] = None if not np.isfinite(q[i]) else float(q[i])
        maker_ok = True
        if r["type"] in ("maker",) or (r["type"] == "combo2" and "maker" in r["candidate"]):
            # maker-only must use verified maker fee AND conservative-through fills to claim maker edge; taker-fee variant passes on taker fee
            maker_ok = (r["fee"] == "taker_0.07") or (r["fill_def"] == "fill_through")
        checks = {
            "forward_n_ge_50": f.get("n", 0) >= 50,
            "forward_wins_ge_3": f.get("wins", 0) >= 3,
            "forward_losses_ge_3": f.get("losses", 0) >= 3,
            "wf_min_clustered_t_ge_2": w.get("min_clustered_t") is not None and w.get("min_clustered_t") >= 2.0,
            "forward_min_clustered_t_ge_3": f.get("min_clustered_t") is not None and f.get("min_clustered_t") >= 3.0,
            "bonferroni_p_lt_0.05": r["bonferroni_p"] is not None and r["bonferroni_p"] < 0.05,
            "bh_q_lt_0.05": r["bh_q"] is not None and r["bh_q"] < 0.05,
            "forward_ev_positive": (f.get("ev_per_contract") or -1) > 0,
            "wf_ev_positive": (w.get("ev_per_contract") or -1) > 0,
            "maker_fee_fill_requirement": maker_ok,
            "not_ncaab": not r["contains_ncaab"],
        }
        r["gate_checks"] = checks
        if all(checks.values()):
            r["status"] = "PROMOTE"; promoted.append(r["candidate"])
        elif f.get("n", 0) >= 20 and (f.get("ev_per_contract") or -1) > 0 and (w.get("ev_per_contract") or -1) > 0:
            r["status"] = "PAPER"
        else:
            r["status"] = "REJECT"
    return promoted

def mc_bankroll(d, trials, device, seed, fee_mults=(0.0, 0.5, 1.0, 1.5)):
    """GPU date-cluster bootstrap on real orders: ROI distribution, and bankroll paths (1% of bankroll per order, chronological)
    for max drawdown. Fee sensitivity scales the fee component."""
    import torch
    if len(d) < 5:
        return {"n": int(len(d)), "trials": 0}
    g = torch.Generator(device=device); g.manual_seed(seed)
    dates = pd.factorize(d.date)[0]
    nd = int(dates.max()) + 1
    price_col = "limit" if "limit" in d.columns else ("ask" if "ask" in d.columns else "price")
    px = d[price_col].values.astype(np.float32)
    cost = d.cost.values.astype(np.float32)
    feepaid = cost - px
    win = d.win.values.astype(np.float32)
    out = {"n": int(len(d)), "n_dates": nd, "trials": 0, "fee_sensitivity": {}}
    per = max(1, trials)
    D = torch.tensor(dates, device=device)
    for fm in fee_mults:
        pnl = torch.tensor(win - px - feepaid * fm, device=device)
        cst = torch.tensor(px + feepaid * fm, device=device)
        rois = []; left = per
        while left > 0:
            cN = min(4000, left)
            samp = torch.randint(0, nd, (cN, nd), generator=g, device=device)
            Wm = torch.zeros((cN, nd), device=device)
            Wm.scatter_add_(1, samp, torch.ones_like(samp, dtype=torch.float32))
            w = Wm[:, D]
            rois.append(((w * pnl).sum(1) / torch.clamp((w * cst).sum(1), min=1e-6)).cpu().numpy())
            left -= cN
        r = np.concatenate(rois)
        out["fee_sensitivity"][f"fee_x{fm}"] = {"trials": int(len(r)), "median_roi": float(np.median(r)), "p05_roi": float(np.quantile(r, 0.05)),
                                                "p95_roi": float(np.quantile(r, 0.95)), "p_profit": float((r > 0).mean())}
        out["trials"] += int(len(r))
    # bankroll paths: resample dates with replacement, stake 1% of current bankroll per order
    pnl = torch.tensor(win - cost, device=device); cst = torch.tensor(cost, device=device)
    order = np.argsort(dates, kind="stable")
    pnl = pnl[torch.tensor(order, device=device)]; cst = cst[torch.tensor(order, device=device)]
    ds = np.sort(dates)
    starts = torch.tensor(np.searchsorted(ds, np.arange(nd)), device=device)
    ends = torch.tensor(np.searchsorted(ds, np.arange(nd), side="right"), device=device)
    maxdds = []; finals = []; left = per
    while left > 0:
        cN = min(2000, left)
        samp = torch.randint(0, nd, (cN, nd), generator=g, device=device)
        bank = torch.ones(cN, device=device); peak = bank.clone(); mdd = torch.zeros(cN, device=device)
        for k in range(nd):
            sd_ = samp[:, k]
            s0 = starts[sd_]; ln = ends[sd_] - s0
            maxln = int(ln.max().item()) if cN else 0
            for j in range(maxln):
                act = j < ln
                ix = torch.clamp(s0 + j, max=len(pnl) - 1)
                ret = pnl[ix] / torch.clamp(cst[ix], min=1e-6)
                bank = torch.where(act, bank * (1 + 0.01 * ret), bank)
                peak = torch.maximum(peak, bank)
                mdd = torch.maximum(mdd, 1 - bank / peak)
        maxdds.append(mdd.cpu().numpy()); finals.append(bank.cpu().numpy())
        left -= cN
    mdd = np.concatenate(maxdds); fb = np.concatenate(finals)
    out["trials"] += int(len(mdd))
    out["bankroll_1pct_stake"] = {"median_max_drawdown": float(np.median(mdd)), "p95_max_drawdown": float(np.quantile(mdd, 0.95)),
                                  "median_final_bankroll": float(np.median(fb)), "p05_final_bankroll": float(np.quantile(fb, 0.05)),
                                  "p_loss": float((fb < 1).mean())}
    return out

# ----------------------------------------------------------------------------- main
def schema_check(dd):
    need = ["kalshi_pregame_snapshots.parquet", "kalshi_combo_legs.parquet", "legs_all.jsonl", "real_ticket_legs_export.csv",
            "nba_games.parquet", "nhl_games.parquet", "nba_box_player_games.parquet", "nhl_box_player_games.parquet",
            "sharp_event_odds.parquet", "book_game_snapshots_dec.parquet"]
    out = {}
    for fn in need:
        p = os.path.join(dd, fn)
        assert os.path.exists(p), f"missing {fn}"
        out[fn] = os.path.getsize(p)
    import pyarrow.parquet as pq
    sch = pq.ParquetFile(os.path.join(dd, "kalshi_pregame_snapshots.parquet")).schema_arrow.names
    for c in ["snapshot_id", "ticker", "game_start_utc", "minutes_to_tip", "pregame", "side", "bid", "ask"]:
        assert c in sch, c
    sch2 = pq.ParquetFile(os.path.join(dd, "book_game_snapshots_dec.parquet")).schema_arrow.names
    for c in ["snapshot_ts", "commence_time", "event_id", "home_team", "away_team", "bookmaker", "market", "outcome", "point", "price"]:
        assert c in sch2, c
    print(json.dumps({"schema_check": "ok", "files": out}))

def fmt(x, nd=4):
    if x is None: return "-"
    if isinstance(x, (float, np.floating)):
        return "-" if not np.isfinite(x) else f"{x:.{nd}f}"
    return str(x)

def write_md(rep, path):
    L = []
    A = L.append
    A(f"# Runpod GPU Batch 15 ({rep['version']}): Cross-Venue Sportsbook-to-Kalshi Steam/Lag & Passive Maker Limit-Order Execution with GPU Adverse-Selection Filtering")
    A("")
    A(f"Generated {rep['generated_utc']} UTC. Script SHA-256 `{rep['script_sha256']}`. Research / paper only. Runtime {rep['runtime_s']:.1f}s. Device: {rep['env'].get('gpu_name')} ({rep['env'].get('device_used')}). Smoke: {rep['smoke']}.")
    A("")
    au = rep["audit"]
    A("## Holdout, inputs, coverage")
    sn = au["snapshots"]
    A(f"- Kalshi snapshots: {sn['paired_quotes']} paired yes/no quotes, {sn['tickers']} tickers, ticker dates {sn['ticker_date_min']} to {sn['ticker_date_max']} (cutoff 2026-12-27, asserted). Dropped on/after cutoff: {sn['rows_dropped_on_or_after_cutoff_or_unparsed']}. Protected tickers in snapshots: {sn['protected_tickers_in_snapshots']}.")
    cv = au["coverage"]
    A(f"- Settled snapshot tickers with >= 2 pregame snapshots: {cv['settled_with_ge2_snaps']} of {cv['snapshot_tickers']} (settled total {cv['snapshot_tickers_settled']}). Settlement sources: {json.dumps(cv['settle_src_counts'])}.")
    A(f"- Settled by sport|kind: {json.dumps(cv['settled_by_sport_kind'])}")
    A(f"- Score/box settlement vs graded legs: {json.dumps(au['settlement_vs_graded'])}; event score match: {json.dumps(au['event_scores'])}; prop box settlement: {json.dumps(au['prop_box_settlement'])}.")
    bc = rep["book_coverage"]
    A(f"- Sportsbook as-of coverage: rows with contract-level book prob {bc['rows_with_book_contract_p']}, tickers {bc['tickers_with_book_contract_p']}, sources {json.dumps(bc['book_src_rows'])}, rows with a prior book observation {bc['rows_with_prev_book_obs']}. Lookahead violations: {bc['lookahead_violations']} (asserted 0). Match reasons (tickers): {json.dumps(bc['reasons'])}.")
    A(f"- Sportsbook game snapshots: {json.dumps(au['book_game_snapshots'])}; event odds: {json.dumps(au['book_event_odds'])}.")
    A("")
    A("## Stage A: sportsbook-minus-Kalshi gap and sportsbook movement vs subsequent Kalshi move and settlement")
    sa = rep["stage_a"]
    A(f"Decision rows with book prob and a later snapshot: {sa['decision_rows_with_book']} ({sa['tickers']} tickers). By sport|kind: {json.dumps(sa['by_sport_kind'])}.")
    A("")
    A("| slice | n | corr gap~next move | corr gap~close move | share next move toward book (gap>=2c) | Brier Kalshi mid | Brier book | Brier blend | logloss book - mid | min clustered t |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    for k, v in sa.items():
        if not isinstance(v, dict) or "label" not in v: continue
        A(f"| {v['label']} | {v['n']} | {fmt(v.get('corr_gap_vs_next_move'))} | {fmt(v.get('corr_gap_vs_close_move'))} | {fmt(v.get('share_next_move_toward_book_when_gap_ge_2c'))} | {fmt(v.get('brier_kalshi_mid'))} | {fmt(v.get('brier_book'))} | {fmt(v.get('brier_blend_50_50'))} | {fmt(v.get('logloss_book_minus_kalshi_mid'))} | {fmt(v.get('logloss_diff_min_cluster_t'), 2)} |")
    A("")
    gb = sa.get("MAIN", {}).get("gap_buckets", {})
    if gb:
        A("MAIN gap buckets (gap = book no-vig - Kalshi mid):")
        A("")
        A("| gap bucket | n | yes rate | mean mid | mean book | mean next move | mean close move |")
        A("|---|---|---|---|---|---|---|")
        for k, v in gb.items():
            A(f"| {k} | {fmt(v['n'],0)} | {fmt(v['yes_rate'])} | {fmt(v['mid'])} | {fmt(v['book'])} | {fmt(v['next_move'])} | {fmt(v['close_move'])} |")
        A("")
    A("Steam-triggered taker (first decision per ticker x side, recorded ask + taker fee 0.07*P*(1-P)):")
    A("")
    for k, v in rep["steam_taker_summary"].items():
        A(f"- {k}: {json.dumps(v)}")
    A("")
    A("## Stage B: passive maker fills and adverse selection (MAIN sports; all decision snapshots with later paths)")
    A(f"Orders simulated: {rep['orders_summary']}")
    A("")
    A("| slice | fill def | orders | fill rate | filled | win filled | win unfilled | mean limit filled | limit - win filled (adverse) | EV filled maker fee | EV filled taker fee | taker EV same decisions |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for k, v in rep["stage_b"].items():
        for fd in ["fill_touch", "fill_through"]:
            if fd not in v: continue
            r = v[fd]
            A(f"| {k} | {fd} | {v['orders']} | {fmt(r['fill_rate'])} | {r['n_filled']} | {fmt(r['win_rate_filled'])} | {fmt(r['win_rate_unfilled'])} | {fmt(r['mean_limit_filled'])} | {fmt(r.get('adverse_selection_limit_minus_winrate_filled'))} | {fmt(r.get('ev_filled_maker_fee'))} | {fmt(r.get('ev_filled_taker_fee'))} | {fmt(r.get('taker_ev_same_decisions_taker_fee'))} |")
    A("")
    A("## Stage C: GPU walk-forward adverse-selection filter")
    A(f"Folds: {json.dumps(rep['folds'])}")
    A("")
    A(f"OOS accuracy: {json.dumps(rep['model_accuracy'])}")
    A("")
    A(f"Features: {', '.join(rep['features'])}")
    A("")
    A("## Predeclared paper strategies and promotion gate")
    A(f"Gate: {json.dumps(rep['gate'])}. Tests: {rep['n_tests']}. Promoted: {json.dumps(rep['promoted'])}. Status counts: {json.dumps(rep['status_counts'])}.")
    A("")
    A("| candidate | type | fill | fee | status | all n | all EV | WF n | WF EV | WF min t | FWD n | FWD W/L | FWD EV | FWD min t | Bonf p | BH q |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rep["candidates"]:
        a, w, f = r["all"], r["wf"], r["forward"]
        A(f"| {r['candidate']} | {r['type']} | {r['fill_def']} | {r['fee']} | {r['status']} | {a.get('n',0)} | {fmt(a.get('ev_per_contract'))} | {w.get('n',0)} | {fmt(w.get('ev_per_contract'))} | {fmt(w.get('min_clustered_t'),2)} | {f.get('n',0)} | {f.get('wins',0)}/{f.get('losses',0)} | {fmt(f.get('ev_per_contract'))} | {fmt(f.get('min_clustered_t'),2)} | {fmt(r.get('bonferroni_p'))} | {fmt(r.get('bh_q'))} |")
    A("")
    A("## GPU Monte Carlo (date-cluster bootstrap on real orders/tickets)")
    A(f"Total trials: {rep['mc_total_trials']} (target >= {rep['mc_target']}). Device {rep['env'].get('device_used')}.")
    A("")
    for k, v in rep["monte_carlo"].items():
        A(f"- {k}: {json.dumps(v)}")
    A("")
    A("## Notes")
    for n in rep["notes"]:
        A(f"- {n}")
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch15/data")
    ap.add_argument("--out-dir", default="/root/batch15/out")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--schema-check", action="store_true")
    ap.add_argument("--mc-trials", type=int, default=6000000)
    ap.add_argument("--forward-start", default="2026-12-20")
    args = ap.parse_args()
    if args.schema_check:
        schema_check(args.data_dir); return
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
    dd = args.data_dir
    fwd_start = pd.Timestamp(args.forward_start)
    script_sha = b9.sha256_file(os.path.abspath(__file__))
    W, tick, metas, audit, la = assemble(dd, args.smoke)
    books = BookTimelines(dd)
    audit["book_game_snapshots"] = books.gs_info; audit["book_event_odds"] = books.od_info
    code_map, desc_col = college_code_map(la)
    audit["college_desc_col"] = desc_col
    W, bcov = attach_books(W, metas, books, code_map, la)
    log("book coverage", json.dumps(bcov))
    W = build_decisions(W)
    assert (W.tdate < CUTOFF).all()
    sa, A = stage_a(W, fwd_start)
    S = steam_taker_rows(A)
    log("stage A done", sa["decision_rows_with_book"], "steam rows", len(S))
    O = make_orders(W)
    log("orders", len(O))
    sb = stage_b(O)
    orders_summary = {"orders": int(len(O)), "tickers": int(O.ticker.nunique()), "by_placement": {str(k): int(v) for k, v in O.placement.value_counts().items()},
                      "fill_rate_touch": float(O.fill_touch.mean()), "fill_rate_through": float(O.fill_through.mean()),
                      "decision_snapshots_with_later_path": int((W.n_later >= 1).sum())}
    X = feat_frame(O, W)
    oos, folds, acc = wf_models(X, W, device, gpu, args.smoke, fwd_start)
    log("models done", len(oos))
    cands, M = build_strategies(oos, S[S.date.isin(set(oos.date))] if len(oos) else S, fwd_start)
    results = evaluate_candidates(cands, fwd_start)
    promoted = gate_eval(results, len(results))
    status_counts = {s: int(sum(r["status"] == s for r in results)) for s in ["PROMOTE", "PAPER", "REJECT"]}
    steam_summary = {}
    for r in results:
        if r["type"] == "steam_taker":
            steam_summary[r["candidate"]] = {"all": r["all"], "forward": r["forward"]}
    target = args.mc_trials if not args.smoke else min(args.mc_trials, 1000000)
    mc = {}; total = 0
    ranked = sorted([r for r in results if r["all"].get("n", 0) >= 5], key=lambda r: -(r["all"].get("ev_per_contract") or -9))
    pick = ranked[:6]
    per = int(math.ceil(target / max(1, len(pick))))
    cmap = {c["candidate"]: c["rows"] for c in cands}
    for i, r in enumerate(pick):
        d = cmap[r["candidate"]].copy()
        d["date"] = pd.to_datetime(d.date)
        try:
            m = mc_bankroll(d, per, device, 1500 + i)
        except Exception as e:
            m = {"error": f"{type(e).__name__}: {e}"}
        mc[r["candidate"]] = m
        total += int(m.get("trials", 0))
        log("mc", r["candidate"], m.get("trials"))
    if total < target and pick:
        d = cmap[pick[0]["candidate"]].copy(); d["date"] = pd.to_datetime(d.date)
        m = mc_bankroll(d, target - total + 1000, device, 99)
        mc[pick[0]["candidate"] + "|topup"] = m
        total += int(m.get("trials", 0))
    notes = [
        "Snapshot time = game_start_utc - minutes_to_tip; sportsbook values are the latest observation with snapshot_ts <= decision time (zero lookahead, asserted).",
        "Maker fill strict-touch: a strictly later pregame snapshot shows opposing ask <= limit OR same-side bid < limit. Conservative-through: opposing ask < limit OR same-side bid < limit.",
        "Placements: bid, bid+1c (requires spread >= 2c), mid rounded down to the cent (toward bid), ask-1c; limits restricted to 10-90c and strictly below the current ask (passive).",
        "Maker fee 0.0175*P*(1-P) and taker fee 0.07*P*(1-P) reported separately. Maker-only promotion requires conservative-through fills under the maker fee, or positive EV under the taker fee.",
        "Combo prices are products of leg limits/asks (combo quotes not recorded) -> approximate.",
        "Contract-level sportsbook probabilities: alternate ladders / player props from event odds (open ~T-12-24h, close ~T-5min) and h2h moneylines from game snapshots; main-line moves from game snapshots used as steam context.",
        "Protected series are absent from the snapshot export, so Protected maker paths are not observable here.",
        "NCAAB is shadow-only and never promoted. Dec 27+ outcomes and the Dec 28-Feb 25 holdout untouched. fs_parlay_legs never used as Kalshi prices.",
        "Strategy evaluation uses one order per ticker x side (first OOS decision) to limit overlap; Stage B descriptives use all decision snapshots.",
    ]
    rep = {"version": VERSION, "script_sha256": script_sha, "generated_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()),
           "runtime_s": time.time() - T0, "env": env, "smoke": bool(args.smoke), "forward_start": str(fwd_start.date()),
           "audit": audit, "book_coverage": bcov, "stage_a": sa, "steam_taker_summary": steam_summary, "orders_summary": orders_summary,
           "stage_b": sb, "folds": folds, "model_accuracy": acc, "features": FEATS, "gate": GATE, "n_tests": len(results),
           "promoted": promoted, "status_counts": status_counts, "candidates": results, "monte_carlo": mc, "mc_total_trials": total,
           "mc_target": target, "notes": notes}
    b9.jdump(rep, os.path.join(args.out_dir, "batch15_steam_maker_report.json"))
    write_md(rep, os.path.join(args.out_dir, "batch15_steam_maker_report.md"))
    cols = ["ticker", "sport", "kind", "side", "placement", "date", "limit", "fill_touch", "fill_through", "win", "p_fill_ens", "p_win_ens", "book_gap_side", "fold"]
    oos[[c for c in cols if c in oos.columns]].to_parquet(os.path.join(args.out_dir, "batch15_oos_orders.parquet"), index=False)
    pd.DataFrame([{"candidate": r["candidate"], "status": r["status"], "fwd_n": r["forward"].get("n"), "fwd_ev": r["forward"].get("ev_per_contract"),
                   "fwd_t": r["forward"].get("min_clustered_t"), "wf_t": r["wf"].get("min_clustered_t"), "bonf": r.get("bonferroni_p"), "bh_q": r.get("bh_q")}
                  for r in results]).to_csv(os.path.join(args.out_dir, "batch15_candidates.csv"), index=False)
    log("done", "promoted", promoted, status_counts, "mc", total)

if __name__ == "__main__":
    main()

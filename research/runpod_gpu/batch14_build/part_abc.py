#!/usr/bin/env python3
"""Runpod GPU Batch 14 (batch14_v1): Residual Market-Anchored Bust-Hazard Model, Real-Quote
Protected / Heavy-Favorite NO Fades, and Same-Game Correlated Bust Simulation.

Research / paper only. Reads ONLY safe exported research files from --data-dir. Never opens production
databases or live models. Core 6 sports only (NCAAB shadow-only, never promoted). Every date < 2026-12-27 (asserted).
Sharp player-prop matching reuses the audited Batch 09 matcher (run_gpu_batch09.py shipped alongside).
LightGBM is not imported.

Price provenance:
- Non-protected tickers: yes_ask / yes_bid / no_ask from recorded Kalshi pregame snapshots (Batch 11 export).
- Protected tickers (series *PROT) are absent from the snapshot export (Batch 12 n=0 cause). Their quotes come from
  recorded Kalshi candlestick quotes at ~T-60 (research/backtest05_prot_pairs export): prot_ask, prot_bid.
- no_ask = 1 - yes_bid, only when a real recorded yes_bid > 0 exists. Zero synthetic NO asks.
"""
import argparse, hashlib, json, math, os, re, sys, time, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_gpu_batch09 as b9

T0 = time.time()
VERSION = "batch14_v1"
CUTOFF = pd.Timestamp("2026-12-27")
CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
MAIN = ["NBA", "NFL", "NHL", "NCAAF", "MLB"]
FEE_K = 0.07
GATE = {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_min_clustered_t_min": 2.0,
        "forward_min_clustered_t_min": 3.0, "bonferroni_p_max": 0.05, "bh_q_max": 0.05,
        "positive_ev_after_fee": True, "real_market_asks_only": True, "ncaab_never_promote": True}
NBA_FIX = {"NY": "NYK", "NO": "NOP", "UTAH": "UTA", "SA": "SAS", "GS": "GSW", "WSH": "WAS"}

def log(*a):
    print(f"[{time.time()-T0:8.1f}s] [rss {b9.rss()}MB]", *a, flush=True)

fee_of = b9.fee_of
clip = b9.clip
logit = b9.logit
sigmoid = b9.sigmoid

def _sport(s):
    return str(s).upper().replace("CBB", "NCAAB").replace("CFB", "NCAAF")

def num(x):
    return pd.to_numeric(x, errors="coerce")

# -----------------------------------------------------------------------------
# Graded legs -> ticker-level YES outcomes
# -----------------------------------------------------------------------------
def load_graded(dd):
    audit = {}
    parts = []
    c = pd.read_parquet(os.path.join(dd, "kalshi_combo_legs.parquet"))
    audit["kalshi_combo_legs_rows"] = int(len(c))
    c = c[c.outcome.isin(["hit", "miss"])]
    parts.append(pd.DataFrame({"ticker": c.market_ticker.astype(str), "side": c.side.astype(str).str.upper(), "sport": c.sport.map(_sport),
                               "ask": num(c.side_ask), "hit": (c.outcome == "hit").astype(int), "src": "combo_side_ask",
                               "prot": c.series.astype(str).str.contains("PROT")}))
    la = pd.read_json(os.path.join(dd, "legs_all.jsonl"), lines=True)
    audit["legs_all_rows"] = int(len(la))
    la = la[la.result.isin(["hit", "miss"]) & la.side.astype(str).str.lower().isin(["yes", "no"])]
    parts.append(pd.DataFrame({"ticker": la.ticker.astype(str), "side": la.side.astype(str).str.upper(), "sport": la.sport.map(_sport),
                               "ask": num(la.ask), "hit": (la.result == "hit").astype(int), "src": "legs_all_ask",
                               "prot": la.ticker.astype(str).str.split("-").str[0].str.contains("PROT")}))
    rt = pd.read_csv(os.path.join(dd, "real_ticket_legs_export.csv"))
    audit["real_ticket_legs_rows"] = int(len(rt))
    rt = rt[(rt.platform == "kalshi") & rt.leg_result.isin(["hit", "miss"]) & rt.side.astype(str).str.lower().isin(["yes", "no"])]
    parts.append(pd.DataFrame({"ticker": rt.market_or_ticker.astype(str), "side": rt.side.astype(str).str.upper(), "sport": rt.sport.map(_sport),
                               "ask": num(rt.fill_price), "hit": (rt.leg_result == "hit").astype(int), "src": "real_ticket_fill_price",
                               "prot": rt.market_or_ticker.astype(str).str.split("-").str[0].str.contains("PROT")
                               | rt.is_protected.astype(str).str.lower().isin(["yes", "true", "1"])}))
    u = pd.concat(parts, ignore_index=True)
    pm = {t: b9.parse_ticker(t) for t in u.ticker.unique()}
    u["date"] = u.ticker.map(lambda t: pm[t][0])
    u["event"] = u.ticker.map(lambda t: pm[t][1])
    u["teams"] = u.ticker.map(lambda t: pm[t][2])
    u["sel"] = u.ticker.map(lambda t: pm[t][3])
    u["thr_s"] = u.ticker.map(lambda t: pm[t][4])
    audit["rows_stacked"] = int(len(u))
    audit["rows_unparsed_ticker_date"] = int(u.date.isna().sum())
    audit["rows_on_or_after_cutoff_dropped"] = int((u.date >= CUTOFF).sum())
    audit["rows_noncore_dropped"] = int((~u.sport.isin(CORE)).sum())
    u = u[u.date.notna() & (u.date < CUTOFF) & u.sport.isin(CORE)].copy()
    u["yes_hit_rec"] = np.where(u.side == "YES", u.hit, 1 - u.hit)
    conf = u.groupby("ticker").yes_hit_rec.nunique()
    audit["tickers_with_conflicting_outcomes"] = int((conf > 1).sum())
    bad = set(conf[conf > 1].index)
    u = u[~u.ticker.isin(bad)]
    T = u.groupby("ticker").agg(sport=("sport", "first"), yes_hit=("yes_hit_rec", "first"), date=("date", "first"),
                                event=("event", "first"), teams=("teams", "first"), sel=("sel", "first"), thr_s=("thr_s", "first"),
                                prot=("prot", "max"), n_records=("src", "size")).reset_index()
    # recorded YES-side price (real recorded leg price; used only as yes_ask fallback when no quote exists)
    y = u[(u.side == "YES") & u.ask.notna() & (u.ask > 0.005) & (u.ask < 0.995)].copy()
    prio = {"combo_side_ask": 0, "legs_all_ask": 1, "real_ticket_fill_price": 2}
    y["prio"] = y.src.map(prio)
    y = y.sort_values("prio").drop_duplicates("ticker")
    T = T.merge(y[["ticker", "ask", "src"]].rename(columns={"ask": "rec_yes_price", "src": "rec_yes_src"}), on="ticker", how="left")
    T["series"] = T.ticker.str.split("-").str[0].str.upper()
    T["prot"] = (T.prot.astype(bool) | T.series.str.contains("PROT")).astype(int)
    T["kind"] = T.series.map(b9.leg_kind)
    T["game"] = T.sport + ":" + T.event.astype(str)
    T["yes_hit"] = T.yes_hit.astype(int)
    audit["unique_graded_tickers"] = int(len(T))
    audit["unique_graded_protected_tickers"] = int(T.prot.sum())
    audit["date_min"] = str(T.date.min().date()); audit["date_max"] = str(T.date.max().date())
    assert (T.date < CUTOFF).all()
    return T, audit

# -----------------------------------------------------------------------------
# Quotes
# -----------------------------------------------------------------------------
def load_snapshot_paths(dd):
    s = pd.read_parquet(os.path.join(dd, "kalshi_pregame_snapshots.parquet"))
    n0 = len(s)
    s["gs"] = pd.to_datetime(s.game_start_utc, utc=True, errors="coerce")
    s["gdate_pt"] = s.gs.dt.tz_convert("America/Los_Angeles").dt.tz_localize(None).dt.normalize()
    s = s[s.pregame.astype(bool) & (s.minutes_to_tip > 0)].copy()
    pm = {t: b9.parse_ticker(t)[0] for t in s.ticker.unique()}
    s["tdate"] = s.ticker.map(pm)
    n_late = int(((s.tdate >= CUTOFF) | (s.gdate_pt >= CUTOFF)).sum())
    s = s[s.tdate.notna() & (s.tdate < CUTOFF) & (s.gdate_pt < CUTOFF)]
    y = s[s.side == "yes"][["snapshot_id", "ticker", "sport", "series", "minutes_to_tip", "bid", "ask", "tdate"]].rename(columns={"bid": "yes_bid", "ask": "yes_ask"})
    n = s[s.side == "no"][["snapshot_id", "ticker", "bid", "ask"]].rename(columns={"bid": "no_bid", "ask": "no_ask"})
    w = y.merge(n, on=["snapshot_id", "ticker"], how="inner")
    chk = float((w.no_ask - (1 - w.yes_bid)).abs().max()) if len(w) else None
    info = {"snapshot_rows": int(n0), "snapshot_rows_dropped_on_or_after_cutoff": n_late, "paired_yes_no_quotes": int(len(w)),
            "tickers": int(w.ticker.nunique()), "protected_tickers_in_snapshots": int(w[w.series.astype(str).str.contains("PROT")].ticker.nunique()),
            "max_abs_no_ask_minus_1_minus_yes_bid": chk,
            "ticker_date_min": str(w.tdate.min().date()), "ticker_date_max": str(w.tdate.max().date())}
    return w, info

def load_prot_quotes(dd):
    q = pd.read_json(os.path.join(dd, "prot_quotes_bt05.jsonl"), lines=True)
    n0 = len(q)
    q["sdate"] = pd.to_datetime(q.sdate, errors="coerce")
    q = q[q.sdate.notna() & (q.sdate < CUTOFF)].copy()
    q["ticker"] = q.ticker.astype(str)
    q = q.drop_duplicates("ticker")
    info = {"prot_quote_rows": int(n0), "prot_quote_tickers": int(len(q)), "dropped_on_or_after_cutoff": int(n0 - len(q)),
            "date_min": str(q.sdate.min().date()), "date_max": str(q.sdate.max().date()),
            "bid_gt0_share": float((q.prot_bid > 0).mean()), "median_spread_c": float(q.spread_c.median()),
            "median_age_s_before_t60": float(q.age_s.median()),
            "source": "recorded Kalshi candlestick quotes for Protected markets at ~T-60 (bt05 export); Protected series are not in the Batch 11 snapshot export"}
    return q, info

def attach_quotes(T, w, q):
    wc = w.sort_values("minutes_to_tip").drop_duplicates("ticker", keep="first")
    w2 = w.copy(); w2["d60"] = (w2.minutes_to_tip - 60.0).abs()
    w60 = w2.sort_values("d60").drop_duplicates("ticker", keep="first")
    T = T.merge(wc[["ticker", "yes_ask", "yes_bid", "no_ask", "minutes_to_tip"]].rename(
        columns={"yes_ask": "c_yes_ask", "yes_bid": "c_yes_bid", "no_ask": "c_no_ask", "minutes_to_tip": "c_mtt"}), on="ticker", how="left")
    T = T.merge(w60[["ticker", "yes_ask", "yes_bid", "no_ask", "minutes_to_tip"]].rename(
        columns={"yes_ask": "t_yes_ask", "yes_bid": "t_yes_bid", "no_ask": "t_no_ask", "minutes_to_tip": "t_mtt"}), on="ticker", how="left")
    T = T.merge(q[["ticker", "prot_bid", "prot_ask", "age_s"]].rename(columns={"age_s": "prot_quote_age_s"}), on="ticker", how="left")
    # decision quote: prefer ~T-60 snapshot (more paths after it for maker fills), else close snapshot, else prot candle, else recorded YES price
    T["q_yes_ask"] = np.nan; T["q_yes_bid"] = np.nan; T["q_src"] = "none"; T["q_time"] = None
    m = T.t_yes_ask.notna()
    T.loc[m, "q_yes_ask"] = T.loc[m, "t_yes_ask"]; T.loc[m, "q_yes_bid"] = T.loc[m, "t_yes_bid"]; T.loc[m, "q_src"] = "snapshot_t60"; T.loc[m, "q_time"] = "t60"
    m = T.q_yes_ask.isna() & T.c_yes_ask.notna()
    T.loc[m, "q_yes_ask"] = T.loc[m, "c_yes_ask"]; T.loc[m, "q_yes_bid"] = T.loc[m, "c_yes_bid"]; T.loc[m, "q_src"] = "snapshot_close"; T.loc[m, "q_time"] = "close"
    m = T.q_yes_ask.isna() & T.prot_ask.notna() & (T.prot_ask > 0.005) & (T.prot_ask < 0.995)
    T.loc[m, "q_yes_ask"] = T.loc[m, "prot_ask"]; T.loc[m, "q_yes_bid"] = T.loc[m, "prot_bid"]; T.loc[m, "q_src"] = "prot_candle_t60"; T.loc[m, "q_time"] = "t60"
    m = T.q_yes_ask.isna() & T.rec_yes_price.notna()
    T.loc[m, "q_yes_ask"] = T.loc[m, "rec_yes_price"]; T.loc[m, "q_src"] = "recorded_yes_leg_price"; T.loc[m, "q_time"] = "placement"
    T["yes_ask"] = T.q_yes_ask.astype(float)
    # real NO ask: only from a recorded yes_bid > 0 (no_ask = 1 - yes_bid); snapshot no_ask verified identical
    bid = T.q_yes_bid.astype(float)
    T["yes_bid"] = bid
    T["no_ask"] = np.where(bid.notna() & (bid > 0.0) & (bid < 0.995), 1.0 - bid, np.nan)
    T.loc[T.no_ask >= 0.995, "no_ask"] = np.nan
    T.loc[T.no_ask <= 0.005, "no_ask"] = np.nan
    T["yes_spread"] = T.yes_ask - T.yes_bid
    return T

def join_coverage(T):
    P = T[T.prot == 1]
    cov = {
        "graded_tickers": int(len(T)),
        "graded_protected_tickers": int(len(P)),
        "protected_by_series": {str(k): int(v) for k, v in P.series.value_counts().items()},
        "protected_in_snapshot_export": int((P.c_yes_ask.notna()).sum()),
        "protected_with_bt05_candle_quote": int(P.prot_ask.notna().sum()),
        "protected_with_real_yes_bid_gt0": int((P.yes_bid > 0).sum()),
        "protected_with_real_no_ask": int(P.no_ask.notna().sum()),
        "protected_with_real_no_ask_and_yes_ask_ge_075": int((P.no_ask.notna() & (P.yes_ask >= 0.75)).sum()),
        "protected_with_real_no_ask_and_yes_ask_ge_080": int((P.no_ask.notna() & (P.yes_ask >= 0.80)).sum()),
        "protected_quote_source_counts": {str(k): int(v) for k, v in P.q_src.value_counts().items()},
        "protected_no_quote_by_series": {str(k): int(v) for k, v in P[P.no_ask.isna()].series.value_counts().items()},
        "all_with_real_no_ask": int(T.no_ask.notna().sum()),
        "heavy75_tickers": int((T.yes_ask >= 0.75).sum()),
        "heavy75_with_real_no_ask": int(((T.yes_ask >= 0.75) & T.no_ask.notna()).sum()),
        "heavy80_with_real_no_ask": int(((T.yes_ask >= 0.80) & T.no_ask.notna()).sum()),
        "quote_source_counts": {str(k): int(v) for k, v in T.q_src.value_counts().items()},
        "batch12_failure_explanation": ("Batch 12 built fade rows only from kalshi_pregame_snapshots, which contain zero *PROT series tickers, "
                                        "and fade OOS rows carried prot from snapshot-joined legs, so Protected fade tests had n=0. "
                                        "Batch 14 joins Protected quotes by exact Protected ticker from the recorded bt05 candlestick export."),
    }
    return cov

# -----------------------------------------------------------------------------
# Context features: sportsbook game spread / total, rest, minutes, injuries
# -----------------------------------------------------------------------------
def amer_imp(price):
    p = np.asarray(price, float)
    return np.where(p < 0, -p / (-p + 100.0), 100.0 / (p + 100.0))

def game_lines(od):
    """Pregame consensus spread (home perspective, negative = home favoured) and total from sportsbook quotes."""
    rows = []
    sp = od[od.market.astype(str).eq("alternate_spreads") & od.kind.astype(str).isin(["close", "close_alts"])].copy()
    if len(sp):
        last = sp.groupby("event_id").snap.transform("max")
        sp = sp[sp.snap == last]
        sp["is_home"] = sp.outcome.map(b9.canon_team) == sp.home_c
        h = sp[sp.is_home].copy()
        h["imp"] = amer_imp(h.price)
        h["d"] = (h.imp - 0.5).abs()
        # per book: home spread point closest to even money
        hb = h.sort_values("d").drop_duplicates(["event_id", "bookmaker"])
        gs = hb.groupby("event_id").agg(home_spread=("point", "median"), n_books_spread=("bookmaker", "nunique"),
                                        sport_u=("sport_u", "first"), ldate=("ldate", "first"),
                                        home_c=("home_c", "first"), away_c=("away_c", "first")).reset_index()
        rows.append(gs)
    tt = od[od.market.astype(str).eq("alternate_totals") & od.kind.astype(str).isin(["close", "close_alts"])].copy()
    gt = None
    if len(tt):
        last = tt.groupby("event_id").snap.transform("max")
        tt = tt[tt.snap == last]
        o = tt[tt.outcome.astype(str).str.lower() == "over"].copy()
        o["imp"] = amer_imp(o.price)
        o["d"] = (o.imp - 0.5).abs()
        ob = o.sort_values("d").drop_duplicates(["event_id", "bookmaker"])
        gt = ob.groupby("event_id").total_line.median() if "total_line" in ob else ob.groupby("event_id").point.median()
    if not rows:
        return pd.DataFrame(columns=["event_id", "home_spread", "game_total"])
    G = rows[0]
    G["game_total"] = G.event_id.map(gt) if gt is not None else np.nan
    return G

def attach_game_context(T, G, idx):
    T = T.copy()
    eids, spreads, totals, team_spreads, homes = [], [], [], [], []
    lut = G.set_index("event_id") if len(G) else None
    for r in T.itertuples():
        eid = None
        a, b = b9.split_teams(r.teams, r.sport) if r.teams else (None, None)
        if a and b and r.sport in b9.PRO_TEAMS:
            ca = b9.canon_team(b9.PRO_TEAMS[r.sport][a]); cb = b9.canon_team(b9.PRO_TEAMS[r.sport][b])
            ev = idx.events[(idx.events.sport_u == r.sport)]
            # match by team pair within +/-1 day (Kalshi ticker date is the local game date)
            for dd_ in (0, 1, -1):
                d0 = r.date + pd.Timedelta(days=dd_)
                m = ev[(ev.ldate == d0) & (((ev.home_c == ca) & (ev.away_c == cb)) | ((ev.home_c == cb) & (ev.away_c == ca)))]
                if len(m):
                    eid = m.event_id.iloc[0]; break
        eids.append(eid)
        hs = float(lut.home_spread.get(eid, np.nan)) if (lut is not None and eid is not None) else np.nan
        gt = float(lut.game_total.get(eid, np.nan)) if (lut is not None and eid is not None) else np.nan
        spreads.append(abs(hs) if np.isfinite(hs) else np.nan); totals.append(gt)
        # subject team spread (player props): subject starts with team code
        ts = np.nan; hm = np.nan
        if eid is not None and np.isfinite(hs) and lut is not None:
            home_c = lut.home_c.get(eid)
            sel = str(r.sel or "")
            st = None
            if r.kind in ("player", "team_total") and r.sport in b9.PRO_TEAMS:
                for k in (3, 2):
                    if sel[:k] in b9.PRO_TEAMS[r.sport]:
                        st = b9.canon_team(b9.PRO_TEAMS[r.sport][sel[:k]]); break
            elif r.kind in ("spread", "moneyline") and r.sport in b9.PRO_TEAMS and sel in b9.PRO_TEAMS[r.sport]:
                st = b9.canon_team(b9.PRO_TEAMS[r.sport][sel])
            if st is not None:
                hm = 1.0 if st == home_c else 0.0
                ts = hs if hm == 1.0 else -hs
        team_spreads.append(ts); homes.append(hm)
    T["book_event_id"] = eids
    T["game_spread_abs"] = spreads
    T["game_total"] = totals
    T["subj_team_spread"] = team_spreads  # negative = subject's team favoured
    T["subj_home"] = homes
    return T

def build_panels(dd):
    panels = {}
    b = pd.read_parquet(os.path.join(dd, "fs_nba_base.parquet"), columns=["gid", "pid", "date_et", "team", "player", "min", "margin_actual"])
    b["date"] = b.date_et.astype(str).str[:10]
    b = b[b.date < "2026-12-27"].drop_duplicates(["gid", "pid"])
    h = pd.DataFrame({"date": b.date, "team": b.team.astype(str).replace(NBA_FIX), "pid": b.pid.astype(str), "player": b.player.astype(str),
                      "minutes": num(b["min"]), "played": 1.0, "margin": num(b.margin_actual), "jersey": None, "game_id": "H" + b.gid.astype(str)})
    x = pd.read_parquet(os.path.join(dd, "nba_box_player_games.parquet"))
    x = x[x.date.astype(str) < "2026-12-27"]
    c = pd.DataFrame({"date": x.date.astype(str), "team": x.team.astype(str).replace(NBA_FIX), "pid": x.pid.astype(str), "player": x.player.astype(str),
                      "minutes": num(x.minutes).fillna(0.0), "played": ((~x.dnp.astype(bool)) & (num(x.minutes).fillna(0) > 0)).astype(float),
                      "margin": num(x.margin), "jersey": x.jersey.astype(str).str.replace(".0", "", regex=False), "game_id": "B" + x.game_id.astype(str)})
    panels["NBA"] = pd.concat([h, c], ignore_index=True)
    y = pd.read_parquet(os.path.join(dd, "nhl_box_player_games.parquet"))
    y = y[y.date.astype(str) < "2026-12-27"]
    panels["NHL"] = pd.DataFrame({"date": y.date.astype(str), "team": y.team.astype(str), "pid": y.pid.astype(str), "player": y.player.astype(str),
                                  "minutes": num(y.minutes).fillna(0.0), "played": (num(y.minutes).fillna(0) > 0).astype(float),
                                  "margin": num(y.team_score) - num(y.opp_score), "jersey": y.jersey.astype(str).str.replace(".0", "", regex=False),
                                  "game_id": y.game_id.astype(str)})
    for k in panels:
        panels[k]["date"] = pd.to_datetime(panels[k].date)
        panels[k] = panels[k].sort_values("date")
    # team schedules
    sched = {}
    for sp, fn in (("NBA", "nba_games.parquet"), ("NHL", "nhl_games.parquet")):
        g = pd.read_parquet(os.path.join(dd, fn))
        g = g[g.date.astype(str) < "2026-12-27"]
        rec = []
        for r in g.itertuples():
            d = pd.Timestamp(str(r.date)[:10])
            for t in (r.home, r.away):
                tt = NBA_FIX.get(str(t), str(t)) if sp == "NBA" else str(t)
                rec.append((tt, d))
        sched[sp] = pd.DataFrame(rec, columns=["team", "date"]).drop_duplicates()
    return panels, sched

def map_players(T, panels, dd):
    s = pd.read_parquet(os.path.join(dd, "batch10_scored_prop_legs.parquet"), columns=["ticker", "pid", "sport"])
    s = s[s.pid.notna()].drop_duplicates("ticker")
    mp = dict(zip(s.ticker.astype(str), s.pid.astype(str)))
    pids, meth = [], []
    # jersey index from box rows: (sport, team, jersey) -> pid (most frequent)
    jidx = {}
    for sp, p in panels.items():
        q = p[p.jersey.notna()]
        for (team, jer), g in q.groupby(["team", "jersey"]):
            jidx[(sp, team, str(jer))] = g.pid.value_counts().index[0]
    for r in T.itertuples():
        if r.ticker in mp:
            pids.append(mp[r.ticker]); meth.append("batch10_map"); continue
        pid = None
        if r.kind == "player" and r.sport in panels and r.sel:
            sel = str(r.sel)
            m = re.search(r"(\d+)$", sel)
            if m:
                jer = m.group(1)
                for k in (3, 2):
                    team = sel[:k]
                    team2 = NBA_FIX.get(team, team) if r.sport == "NBA" else team
                    if (r.sport, team2, jer) in jidx:
                        pid = jidx[(r.sport, team2, jer)]; break
        pids.append(pid); meth.append("jersey_map" if pid else "unmapped")
    T = T.copy()
    T["pid"] = pids; T["pid_method"] = meth
    return T

def minutes_features(T, panels, sched):
    T = T.copy()
    cols = ["min_mean5", "min_mean10", "min_sd10", "min_trend", "play_rate10", "missed_prev", "prior_games", "rest_days", "b2b", "blowout_rate_prior"]
    for c in cols:
        T[c] = np.nan
    hist = {}
    for sp, p in panels.items():
        for pid, g in p.groupby("pid"):
            hist[(sp, pid)] = g.sort_values("date")
    team_of = {}
    for sp, p in panels.items():
        for pid, g in p.groupby("pid"):
            team_of[(sp, pid)] = g.team.iloc[-1]
    out = {c: [] for c in cols}
    for r in T.itertuples():
        vals = {c: np.nan for c in cols}
        key = (r.sport, r.pid) if r.pid is not None else None
        if key is not None and key in hist:
            g = hist[key]
            prev = g[g.date < r.date]
            if len(prev):
                pl = prev[prev.played > 0]
                m = pl.minutes.values.astype(float)
                vals["prior_games"] = float(len(prev))
                if len(m):
                    vals["min_mean5"] = float(np.mean(m[-5:]))
                    vals["min_mean10"] = float(np.mean(m[-10:]))
                    vals["min_sd10"] = float(np.std(m[-10:])) if len(m) >= 2 else np.nan
                    vals["min_trend"] = float(np.mean(m[-3:]) - np.mean(m[-10:]))
                last10 = prev.tail(10)
                vals["play_rate10"] = float(last10.played.mean())
                vals["missed_prev"] = float(1.0 - prev.played.iloc[-1])
                mg = prev.margin.values.astype(float)
                mg = mg[np.isfinite(mg)]
                if len(mg):
                    thr = 15.0 if r.sport == "NBA" else 3.0
                    vals["blowout_rate_prior"] = float(np.mean(np.abs(mg[-10:]) >= thr))
        # rest days from team schedule
        team = None
        if key is not None and key in team_of:
            team = team_of[key]
        elif r.sel and r.sport in b9.PRO_TEAMS:
            for k in (3, 2):
                tc = str(r.sel)[:k]
                if tc in b9.PRO_TEAMS[r.sport]:
                    team = NBA_FIX.get(tc, tc) if r.sport == "NBA" else tc
                    break
        if team is not None and r.sport in sched:
            sd = sched[r.sport]
            prevd = sd[(sd.team == team) & (sd.date < r.date)].date
            if len(prevd):
                rd = float((r.date - prevd.max()).days)
                vals["rest_days"] = rd
                vals["b2b"] = float(rd <= 1.0)
        for c in cols:
            out[c].append(vals[c])
    for c in cols:
        T[c] = out[c]
    return T

def norm_player(n):
    s = str(n).lower()
    if "," in s:
        a, b = [x.strip() for x in s.split(",", 1)]
        s = b + " " + a
    s = re.sub(r"[^a-z ]", "", s)
    return re.sub(r"\s+", " ", s).strip()

def injury_features(T, dd, panels):
    T = T.copy()
    ev = []
    e = pd.read_csv(os.path.join(dd, "injury_espn_events.csv"))
    for r in e.itertuples():
        ts = pd.to_datetime(r.snapshot_ts, utc=True, errors="coerce")
        ev.append((str(r.sport).upper(), norm_player(r.player), ts, str(r.status_new)))
    o = pd.read_csv(os.path.join(dd, "injury_official_events.csv"))
    for r in o.itertuples():
        ts = pd.to_datetime(r.report_utc, utc=True, errors="coerce")
        ev.append(("NBA", norm_player(r.player), ts, str(r.status_new)))
    E = pd.DataFrame(ev, columns=["sport", "pname", "ts", "status"]).dropna(subset=["ts"]).sort_values("ts")
    names = {}
    for sp, p in panels.items():
        for pid, g in p.groupby("pid"):
            names[(sp, pid)] = norm_player(g.player.iloc[-1])
    by = {k: g for k, g in E.groupby(["sport", "pname"])}
    listed, ques, ret, cov = [], [], [], []
    for r in T.itertuples():
        pn = names.get((r.sport, r.pid)) if r.pid is not None else None
        g = by.get((r.sport, pn)) if pn else None
        # injury timeline coverage window: events exist for the sport around the date
        tip = pd.Timestamp(r.date).tz_localize("America/New_York") + pd.Timedelta(hours=19)
        tip = tip.tz_convert("UTC")
        if g is None:
            listed.append(0.0); ques.append(0.0); ret.append(0.0); cov.append(0.0 if pn is None else 1.0)
            continue
        past = g[(g.ts <= tip) & (g.ts >= tip - pd.Timedelta(days=10))]
        if len(past) == 0:
            listed.append(0.0); ques.append(0.0); ret.append(0.0); cov.append(1.0); continue
        st = past.status.iloc[-1].lower()
        is_listed = float(st not in ("not listed", "available", "probable", "active"))
        listed.append(is_listed)
        ques.append(float("question" in st or "day" in st or "doubt" in st))
        earlier_bad = past.status.str.lower().isin(["out", "injured reserve", "doubtful"]).any()
        ret.append(float(earlier_bad and not is_listed))
        cov.append(1.0)
    T["inj_listed"] = listed; T["inj_questionable"] = ques; T["inj_return"] = ret; T["inj_covered"] = cov
    return T, {"injury_events": int(len(E)), "injury_event_date_min": str(E.ts.min()), "injury_event_date_max": str(E.ts.max())}

# -----------------------------------------------------------------------------
# Stage A: market-anchored residual bust-hazard models
# -----------------------------------------------------------------------------
FEATS = ["logit_yes_ask", "yes_spread_fill", "has_quote_bid", "prot", "thr_fill", "sharp_matched", "sharp_minus_yes_ask_fill",
         "book_dispersion_fill", "n_books_fill", "game_spread_abs_fill", "has_game_spread", "game_total_fill", "has_game_total",
         "subj_team_spread_fill", "abs_subj_team_spread_fill", "subj_home_fill", "rest_days_fill", "b2b_fill",
         "min_mean10_fill", "min_sd10_fill", "min_trend_fill", "play_rate10_fill", "missed_prev_fill", "prior_games_fill",
         "blowout_rate_prior_fill", "has_minutes", "inj_listed", "inj_questionable", "inj_return", "inj_covered",
         "quote_is_prot_candle", "quote_is_recorded"] + [f"sp_{s}" for s in CORE] + \
        [f"kd_{k}" for k in ["player", "spread", "total", "moneyline", "team_total", "period"]]

def feats(df):
    X = pd.DataFrame(index=df.index)
    ya = df.yes_ask.astype(float)
    X["logit_yes_ask"] = logit(ya)
    sp = num(df.yes_spread)
    X["yes_spread_fill"] = sp.fillna(0.0); X["has_quote_bid"] = sp.notna().astype(float)
    X["prot"] = df.prot.astype(float)
    X["thr_fill"] = num(df.thr_s).fillna(0.0)
    X["sharp_matched"] = df.sharp_matched.astype(float)
    X["sharp_minus_yes_ask_fill"] = (df.p_sharp_yes - ya).fillna(0.0)
    X["book_dispersion_fill"] = df.book_dispersion_std.fillna(0.0)
    X["n_books_fill"] = df.n_books.fillna(0.0)
    for c, f in (("game_spread_abs", "game_spread_abs_fill"), ("game_total", "game_total_fill")):
        v = num(df[c]); X[f] = v.fillna(v.median() if v.notna().any() else 0.0); X["has_" + c] = v.notna().astype(float)
    ts = num(df.subj_team_spread)
    X["subj_team_spread_fill"] = ts.fillna(0.0); X["abs_subj_team_spread_fill"] = ts.abs().fillna(0.0)
    X["subj_home_fill"] = num(df.subj_home).fillna(0.5)
    X["rest_days_fill"] = num(df.rest_days).clip(upper=7).fillna(2.0); X["b2b_fill"] = num(df.b2b).fillna(0.0)
    for c in ["min_mean10", "min_sd10", "min_trend", "play_rate10", "missed_prev", "prior_games", "blowout_rate_prior"]:
        X[c + "_fill"] = num(df[c]).fillna(0.0)
    X["has_minutes"] = df.min_mean10.notna().astype(float)
    for c in ["inj_listed", "inj_questionable", "inj_return", "inj_covered"]:
        X[c] = df[c].astype(float)
    X["quote_is_prot_candle"] = (df.q_src == "prot_candle_t60").astype(float)
    X["quote_is_recorded"] = (df.q_src == "recorded_yes_leg_price").astype(float)
    for s in CORE: X[f"sp_{s}"] = (df.sport == s).astype(float)
    for k in ["player", "spread", "total", "moneyline", "team_total", "period"]: X[f"kd_{k}"] = (df.kind == k).astype(float)
    X = X.replace([np.inf, -np.inf], np.nan).fillna(0.0).astype(np.float32)
    X.columns = b9.sanitize(X.columns)
    return X

def train_torch_resid(X, y, offset, device, epochs=60, seed=0, hidden=32, wd=5e-2, l2_out=1e-2):
    """Small L2-regularized residual MLP; output layer zero-initialized so the start equals the market."""
    import torch
    torch.manual_seed(seed)
    mu = X.values.mean(0); sd = X.values.std(0) + 1e-6
    Xt = torch.tensor((X.values - mu) / sd, dtype=torch.float32, device=device)
    yt = torch.tensor(np.asarray(y, float), dtype=torch.float32, device=device)
    ot = torch.tensor(np.asarray(offset, float), dtype=torch.float32, device=device)
    net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], hidden), torch.nn.ReLU(),
                              torch.nn.Linear(hidden, hidden // 2), torch.nn.ReLU(), torch.nn.Linear(hidden // 2, 1)).to(device)
    torch.nn.init.zeros_(net[-1].weight); torch.nn.init.zeros_(net[-1].bias)
    opt = torch.optim.Adam(net.parameters(), lr=2e-3, weight_decay=wd)
    lossf = torch.nn.BCEWithLogitsLoss()
    net.train()
    for e in range(epochs):
        opt.zero_grad()
        d = net(Xt).squeeze(-1)
        loss = lossf(ot + d, yt) + l2_out * (d ** 2).mean()
        loss.backward(); opt.step()
    net.eval()
    return {"net": net, "mu": mu, "sd": sd}

def pred_delta_torch(m, X, device):
    import torch
    with torch.no_grad():
        Xt = torch.tensor((X.values - m["mu"]) / m["sd"], dtype=torch.float32, device=device)
        return m["net"](Xt).squeeze(-1).cpu().numpy()

def wf_stage_a(U, S, device, gpu, smoke, n_blocks):
    """Train residual bust models on heavy-favorite universe U (expanding window by date, zero game overlap);
    score U test rows and scoring universe S (all tickers with a yes_ask, for combo legs)."""
    U = U.sort_values(["date", "ticker"]).reset_index(drop=True)
    blocks = b9.walk_forward_blocks(U.date.values, n_blocks, 0.35)
    XU = feats(U); XS = feats(S)
    yb = (1 - U.yes_hit.values).astype(float)
    offU = logit(clip(1 - U.yes_ask.values))
    offS = logit(clip(1 - S.yes_ask.values))
    rounds = 60 if smoke else 350
    iters = 80 if smoke else 450
    epochs = 20 if smoke else 120
    outsU, outsS, folds = [], [], []
    for fi, (a, b) in enumerate(blocks):
        trm = (U.date < a).values
        tem = ((U.date >= a) & (U.date <= b)).values
        seen = U.game.isin(set(U.game[trm])).values
        overlap = tem & seen
        tem = tem & ~seen
        if trm.sum() < 80 or tem.sum() < 5 or len(np.unique(yb[trm])) < 2:
            folds.append({"fold": fi, "start": str(a.date()), "end": str(b.date()), "skipped": True, "n_train": int(trm.sum()), "n_test": int(tem.sum())})
            continue
        mx = b9.train_xgb(XU[trm], yb[trm], offU[trm], gpu, rounds=rounds, seed=fi, depth=3)
        mc = b9.train_cat(XU[trm], yb[trm], offU[trm], gpu, iters=iters, seed=fi)
        mt = train_torch_resid(XU[trm], yb[trm], offU[trm], device, epochs=epochs, seed=fi)
        recal = b9.fit_offset_recal(yb[trm], offU[trm])
        def score(D, X, off, mask_dates):
            o = D[mask_dates].copy()
            if len(o) == 0:
                return o
            Xm = X[mask_dates]
            o["fold"] = fi
            o["base_margin"] = off[mask_dates]
            o["p_mkt_bust"] = clip(1 - o.yes_ask.values)
            o["p_mkt_recal_bust"] = clip(sigmoid(o.base_margin.values + recal))
            o["d_xgb"] = logit(clip(b9.pred_xgb(mx, Xm, off[mask_dates]))) - o.base_margin.values
            o["d_cat"] = logit(clip(b9.pred_cat(mc, Xm, off[mask_dates]))) - o.base_margin.values
            o["d_torch"] = pred_delta_torch(mt, Xm, device)
            o["d_ens"] = (o.d_xgb + o.d_cat + o.d_torch) / 3.0
            for k in ["xgb", "cat", "torch", "ens"]:
                o[f"p_{k}_bust"] = clip(sigmoid(o.base_margin.values + o[f"d_{k}"].values))
            return o
        outsU.append(score(U, XU, offU, tem))
        sm = ((S.date >= a) & (S.date <= b)).values & ~S.game.isin(set(U.game[trm])).values
        outsS.append(score(S, XS, offS, sm))
        folds.append({"fold": fi, "start": str(a.date()), "end": str(b.date()), "n_train": int(trm.sum()), "n_test": int(tem.sum()),
                      "n_test_dropped_game_overlap": int(overlap.sum()), "train_max_date": str(U.date[trm].max().date()),
                      "market_recal_intercept_bust": float(recal),
                      "torch_mean_abs_delta_test": float(np.mean(np.abs(outsU[-1].d_torch))) if len(outsU[-1]) else None})
        log("stageA fold", fi, str(a.date()), str(b.date()), "train", int(trm.sum()), "test", int(tem.sum()))
    oosU = pd.concat(outsU, ignore_index=True) if outsU else U.iloc[0:0].copy()
    oosS = pd.concat(outsS, ignore_index=True) if outsS else S.iloc[0:0].copy()
    return oosU, oosS, folds

MODELS = ["p_mkt_bust", "p_mkt_recal_bust", "p_xgb_bust", "p_cat_bust", "p_torch_bust", "p_ens_bust"]

def score_slice(d, label):
    r = {"slice": label, "n": int(len(d))}
    if len(d) == 0:
        return r
    y = (1 - d.yes_hit.values).astype(float)
    r.update({"bust_rate": float(y.mean()), "yes_hit_rate": float(1 - y.mean()), "mean_yes_ask": float(d.yes_ask.mean()),
              "mean_market_bust": float(d.p_mkt_bust.mean()), "n_games": int(d.game.nunique()), "n_dates": int(d.date.nunique()),
              "date_min": str(d.date.min().date()), "date_max": str(d.date.max().date()),
              "by_sport": {str(k): int(v) for k, v in d.sport.value_counts().items()}})
    for m in MODELS:
        p = d[m].values.astype(float)
        r[f"brier_{m}"] = b9.brier(y, p); r[f"logloss_{m}"] = b9.logloss(y, p)
    # paired difference vs market (negative = model better), date-clustered t on per-row logloss difference
    from scipy.stats import t as tdist
    for m in MODELS[2:]:
        p = clip(d[m].values.astype(float)); pm = clip(d.p_mkt_bust.values.astype(float))
        dl = -(y * np.log(p) + (1 - y) * np.log(1 - p)) + (y * np.log(pm) + (1 - y) * np.log(1 - pm))
        t, pv = b9.min_cluster_t(dl, d.game.values, d.date.values)
        r[f"logloss_diff_{m}_minus_market"] = float(dl.mean())
        r[f"logloss_diff_{m}_min_cluster_t"] = t
        r[f"brier_diff_{m}_minus_market"] = float(np.mean((p - y) ** 2) - np.mean((pm - y) ** 2))
    return r

# -----------------------------------------------------------------------------
# Stage B: real-quote NO fades, taker vs maker
# -----------------------------------------------------------------------------
def maker_fills(F, paths, k_cents):
    """Maker limit buy of NO at limit = decision no_ask - k cents (must stay strictly inside the spread, i.e. > no_bid).
    Filled only if a LATER pregame snapshot of the same ticker shows no_ask <= limit (offer moved through the limit).
    Only snapshot-quoted tickers have later paths; Protected candle quotes are single T-60 quotes (no path)."""
    res_fill, res_limit, res_elig = [], [], []
    k = k_cents / 100.0
    for r in F.itertuples():
        limit = round(r.no_ask - k, 4)
        elig = False; filled = False
        if r.q_src in ("snapshot_t60", "snapshot_close") and np.isfinite(r.yes_ask) and limit > (1 - r.yes_ask) + 1e-9 and limit > 0.005:
            elig = True
            p = paths.get(r.ticker)
            if p is not None:
                mtt, nask = p
                later = mtt < (r.t_mtt if r.q_src == "snapshot_t60" else r.c_mtt) - 1e-9
                if later.any() and np.nanmin(np.where(later, nask, np.nan)) <= limit + 1e-9:
                    filled = True
        res_fill.append(filled); res_limit.append(limit if elig else np.nan); res_elig.append(elig)
    return np.array(res_fill), np.array(res_limit), np.array(res_elig)

def clustered_summ(d, pnl_col="pnl_eval", cost_col="cost"):
    if len(d) == 0:
        return {"n": 0}
    v = d[pnl_col].values.astype(float)
    t, p = b9.min_cluster_t(v, d.game.values, d.date.values)
    cost = d[cost_col].values.astype(float)
    return {"n": int(len(d)), "wins": int((d.hit_eval.values == 1).sum()), "losses": int((d.hit_eval.values == 0).sum()),
            "hit_rate": float(d.hit_eval.mean()), "mean_price": float(np.nanmean(cost)),
            "ev_per_contract": float(v.mean()), "roi_on_cost": float(v.sum() / np.nansum(cost)) if np.nansum(cost) > 0 else None,
            "min_clustered_t": t, "p_one": p, "n_games": int(d.game.nunique()), "n_dates": int(d.date.nunique())}

def stage_b(oosU, paths, fwd_start):
    F = oosU[oosU.no_ask.notna() & oosU.sport.isin(MAIN)].copy()
    F["no_hit"] = 1 - F.yes_hit
    F["hit_eval"] = F.no_hit
    F["cost"] = F.no_ask + fee_of(F.no_ask)
    F["pnl_eval"] = F.no_hit - F.cost
    F["resid_edge_no"] = F.p_ens_bust - F.no_ask - fee_of(F.no_ask)  # model bust prob minus NO cost
    F["sharp_yes_over"] = np.where(F.sharp_matched == 1, F.yes_ask - F.p_sharp_yes, np.nan)  # >0: Kalshi YES richer than books
    heavy75 = F.yes_ask >= 0.75
    heavy80 = F.yes_ask >= 0.80
    prot = F.prot == 1
    blow = (F.game_spread_abs >= 8.0) | (F.subj_team_spread.abs() >= 8.0)
    shock = (F.inj_listed == 1) | (F.inj_questionable == 1) | (F.missed_prev == 1) | (F.min_trend <= -4.0) | (F.play_rate10 < 0.8)
    redge = F.resid_edge_no >= 0.02
    sdis = F.sharp_yes_over >= 0.03
    rules = [
        ("heavy75_all", heavy75),
        ("heavy80_all", heavy80),
        ("protected_all", prot),
        ("protected_yes80", prot & heavy80),
        ("heavy75_resid_edge_ge_0.02", heavy75 & redge),
        ("protected_resid_edge_ge_0.02", prot & redge),
        ("heavy75_blowout_spread_ge_8", heavy75 & blow),
        ("protected_blowout_spread_ge_8", prot & blow),
        ("heavy75_minutes_or_injury_shock", heavy75 & shock),
        ("protected_minutes_or_injury_shock", prot & shock),
        ("heavy75_sharp_yes_over_ge_0.03", heavy75 & sdis),
        ("protected_sharp_yes_over_ge_0.03", prot & sdis),
        ("heavy80_resid_or_sharp_or_blowout", heavy80 & (redge | sdis | blow)),
    ]
    cands = []
    for nm, m in rules:
        cands.append((f"TAKER|{nm}", "fade_taker", F[m.values].copy(), "real recorded no_ask (1 - recorded yes_bid) + fee"))
    maker_info = {}
    maker_rules = [("heavy80_all", heavy80), ("heavy75_resid_edge_ge_0.02", heavy75 & redge), ("protected_all", prot)]
    for k in (1, 2, 3):
        fill, limit, elig = maker_fills(F, paths, k)
        F[f"mk{k}_fill"] = fill; F[f"mk{k}_limit"] = limit; F[f"mk{k}_elig"] = elig
        for nm, m in maker_rules:
            sub = F[(m.values) & elig].copy()
            filled = sub[sub[f"mk{k}_fill"]].copy()
            filled["cost"] = filled[f"mk{k}_limit"] + fee_of(filled[f"mk{k}_limit"])
            filled["pnl_eval"] = filled.no_hit - filled.cost
            maker_info[f"MAKER{k}c|{nm}"] = {"eligible_with_path": int(len(sub)), "filled": int(len(filled)),
                                             "fill_rate": float(len(filled) / len(sub)) if len(sub) else None,
                                             "rule_rows_total": int(m.sum()),
                                             "rule_rows_without_path_protected_or_recorded": int((m.values & ~elig).sum()),
                                             "taker_ev_on_eligible": float(sub.pnl_eval.mean()) if len(sub) else None,
                                             "taker_ev_on_filled": float(sub[sub[f"mk{k}_fill"]].pnl_eval.mean()) if len(filled) else None,
                                             "taker_ev_on_unfilled": float(sub[~sub[f"mk{k}_fill"]].pnl_eval.mean()) if (len(sub) - len(filled)) else None}
            cands.append((f"MAKER{k}c|{nm}", "fade_maker", filled, f"maker limit = decision no_ask - {k}c, filled only if later pregame snapshot no_ask <= limit; fee on limit"))
    # protected maker sensitivity (no path): assume fill-rate scenarios, fills priced at limit, outcome distribution = taker outcomes
    sens = {}
    for k in (1, 2, 3):
        sub = F[prot.values & F.no_ask.notna()]
        if len(sub):
            lim = sub.no_ask - k / 100.0
            pnl_lim = sub.no_hit - lim - fee_of(lim)
            sens[f"protected_maker_{k}c"] = {"n_protected_real_no_ask": int(len(sub)), "path_available": False,
                                             "ev_if_all_filled_at_limit": float(pnl_lim.mean()),
                                             "note": "fill rate unobservable (single T-60 candle per Protected ticker); EV conditional on fill; adverse selection not measurable"}
    desc = {"fadeable_oos_rows_real_no_ask_main": int(len(F)), "fadeable_protected": int(prot.sum()),
            "fadeable_heavy75": int(heavy75.sum()), "fadeable_heavy80": int(heavy80.sum()),
            "by_quote_source": {str(a): int(b) for a, b in F.q_src.value_counts().items()},
            "protected_by_quote_source": {str(a): int(b) for a, b in F[prot].q_src.value_counts().items()},
            "shock_flag_rows": int(shock.sum()), "blowout_flag_rows": int(blow.sum())}
    return cands, maker_info, sens, desc, F

# -----------------------------------------------------------------------------
# Stage C: same-game correlated bust simulation on real combos
# -----------------------------------------------------------------------------
def load_combos(dd, T):
    c = pd.read_parquet(os.path.join(dd, "kalshi_combo_legs.parquet"))
    c = c[c.outcome.isin(["hit", "miss", "void"])].copy()
    c["market_ticker"] = c.market_ticker.astype(str)
    pm = {t: b9.parse_ticker(t) for t in c.market_ticker.unique()}
    c["date"] = c.market_ticker.map(lambda t: pm[t][0])
    c = c[c.date.notna() & (c.date < CUTOFF)]
    c["sport"] = c.sport.map(_sport)
    c["side"] = c.side.astype(str).str.upper()
    c["series"] = c.market_ticker.str.split("-").str[0]
    c["event"] = c.market_ticker.map(lambda t: pm[t][1])
    c["game"] = c.sport + ":" + c.event.astype(str)
    c["prot"] = c.series.str.contains("PROT").astype(int)
    tk = pd.read_parquet(os.path.join(dd, "kalshi_combo_tickets.parquet"))
    rt = pd.read_csv(os.path.join(dd, "real_tickets_export.csv"))
    rt = rt[rt.platform == "kalshi"][["ticket_id", "fill_price_or_mult", "result", "stake_usd", "fees_usd"]]
    price = rt.drop_duplicates("ticket_id").set_index("ticket_id").fill_price_or_mult
    info = tk.set_index("ticker")
    rows = []
    for tid, g in c.groupby("ticker"):
        if (g.outcome == "void").any() or (~g.sport.isin(CORE)).any():
            continue
        mult = price.get(tid, np.nan)
        rows.append({"ticket": tid, "n_legs": int(len(g)), "date": g.date.min(), "won": int((g.outcome == "hit").all()),
                     "mult": float(mult) if pd.notna(mult) else np.nan, "n_prot": int(g.prot.sum()),
                     "ncaab": int((g.sport == "NCAAB").any()), "result_tbl": info.ticket_result.get(tid) if tid in info.index else None,
                     "prod_leg_ask": float(np.prod(g.side_ask.dropna())) if g.side_ask.notna().all() else np.nan,
                     "games": "|".join(sorted(set(g.game)))})
    K = pd.DataFrame(rows)
    K["price_real"] = np.where(K.mult > 1, 1.0 / K.mult, np.nan)
    K["price_basis"] = np.where(K.price_real.notna(), "real ticket fill multiple (1/mult)", "product of leg asks (approx)")
    K["price"] = K.price_real.fillna(K.prod_leg_ask)
    K = K[K.price.notna() & (K.price > 0) & (K.price < 1)].copy()
    K["fee"] = fee_of(K.price)
    K["cost"] = K.price + K.fee
    assert (K.date < CUTOFF).all()
    return K, c

def same_game_corr(c, T, before):
    """Empirical pairwise correlation of leg outcomes (hit indicators) for legs sharing a game, in-sample only."""
    x = c[(c.date < before) & c.outcome.isin(["hit", "miss"])].copy()
    x["leg_hit"] = (x.outcome == "hit").astype(float)
    # unique (ticket, leg) -> collapse duplicate legs across tickets by (market_ticker, side)
    x = x.drop_duplicates(["ticker", "market_ticker", "side"])
    a, b = [], []
    for (tid, gm), g in x.groupby(["ticker", "game"]):
        if len(g) < 2:
            continue
        h = g.leg_hit.values; p = g.side_ask.values.astype(float)
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                a.append((h[i], h[j], p[i], p[j]))
    if len(a) < 30:
        return {"pairs": len(a), "corr_hit": None, "latent_rho": 0.0}
    A = np.array(a, float)
    corr = float(np.corrcoef(A[:, 0], A[:, 1])[0, 1]) if A[:, 0].std() > 0 and A[:, 1].std() > 0 else 0.0
    # excess joint hit vs independence
    indep = float(np.mean(A[:, 2] * A[:, 3])); joint = float(np.mean(A[:, 0] * A[:, 1]))
    return {"pairs": int(len(A)), "corr_hit": corr, "joint_hit_rate": joint, "independence_expected_joint_hit_from_asks": indep,
            "latent_rho": float(np.clip(corr, 0.0, 0.9)), "in_sample_before": str(pd.Timestamp(before).date())}

def simulate_combos(K, legs, rho, trials_total, device, seed=14):
    """Gaussian-copula Monte Carlo on GPU: leg hit ~ Bernoulli(p_leg) with shared game factor of correlation rho.
    p_leg = Stage A residual-model leg-hit probability when the leg was scored OOS, else the leg's recorded side ask."""
    import torch
    g = torch.Generator(device=device); g.manual_seed(seed)
    tickets = list(K.ticket)
    L = legs[legs.ticker.isin(tickets) & legs.outcome.isin(["hit", "miss"])].copy()
    per = max(1, int(math.ceil(trials_total / max(1, len(tickets)))))
    out = {}
    done = 0
    z = torch.distributions.Normal(0.0, 1.0)
    for tid, gl in L.groupby("ticker"):
        gl = gl.drop_duplicates(["market_ticker", "side"])
        p = torch.tensor(gl.p_leg_hit.values.astype(np.float32), device=device).clamp(1e-4, 1 - 1e-4)
        thr = z.icdf(p)
        games = pd.factorize(gl.game)[0]
        G = int(games.max()) + 1
        gi = torch.tensor(games, device=device)
        n = len(gl)
        hits_joint = 0.0; hits_ind = 0; chunk = 20000
        left = per
        lose_leg = torch.zeros(n, device=device)
        while left > 0:
            cN = min(chunk, left)
            f = torch.randn((cN, G), generator=g, device=device)[:, gi]
            e = torch.randn((cN, n), generator=g, device=device)
            lat = math.sqrt(rho) * f + math.sqrt(1 - rho) * e
            hit = lat <= thr  # lower latent = hit (threshold icdf(p))
            allhit = hit.all(dim=1)
            hits_joint += float(allhit.sum().item())
            e2 = torch.randn((cN, n), generator=g, device=device)
            hits_ind += int((e2 <= thr).all(dim=1).sum().item())
            lose_leg += (~hit).float().sum(dim=0)
            left -= cN
        done += per
        out[tid] = {"sim_p_win_corr": hits_joint / per, "sim_p_win_indep": hits_ind / per, "n_legs_sim": int(n),
                    "n_same_game_legs": int(n - G), "trials": int(per)}
    S = pd.DataFrame.from_dict(out, orient="index")
    S.index.name = "ticket"
    return S.reset_index(), int(done)

def mc_bootstrap(d, trials, device, seed):
    """Date-cluster bootstrap of realized ROI on real graded tickets (GPU)."""
    import torch
    if len(d) < 5:
        return {"n": int(len(d)), "trials": 0}
    g = torch.Generator(device=device); g.manual_seed(seed)
    dates = pd.factorize(d.date)[0]
    nd = int(dates.max()) + 1
    pnl = torch.tensor(d.pnl_eval.values.astype(np.float32), device=device)
    cost = torch.tensor(d.cost.values.astype(np.float32), device=device)
    D = torch.tensor(dates, device=device)
    rois = []
    left = trials
    while left > 0:
        cN = min(2000, left)
        samp = torch.randint(0, nd, (cN, nd), generator=g, device=device)
        W = torch.zeros((cN, nd), device=device)
        W.scatter_add_(1, samp, torch.ones_like(samp, dtype=torch.float32))
        w = W[:, D]
        rois.append(((w * pnl).sum(1) / torch.clamp((w * cost).sum(1), min=1e-6)).cpu().numpy())
        left -= cN
    r = np.concatenate(rois)
    return {"n": int(len(d)), "trials": int(trials), "median_roi": float(np.median(r)), "p05_roi": float(np.quantile(r, 0.05)),
            "p95_roi": float(np.quantile(r, 0.95)), "p_profit": float((r > 0).mean())}

#!/usr/bin/env python3
"""Runpod GPU Batch 12 (batch12_v1): Non-Favorite Value (20c-79c), NO-Side Prop Fades & Sharp-Discrepancy
Single / 2-3 Leg Portfolio Study.

Research / paper only. Reads ONLY safe exported research files from --data-dir. Never opens production databases
or live models. Core 6 sports only (NCAAB shadow-only, never promoted). Every leg date < 2026-12-27 (asserted).
Sharp matching reuses the audited Batch 09 matcher (run_gpu_batch09.py shipped alongside, imported as a library).
LightGBM is not imported.
"""
import argparse, hashlib, json, math, os, sys, time, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_gpu_batch09 as b9

T0 = time.time()
VERSION = "batch12_v1"
CUTOFF = pd.Timestamp("2026-12-27")
CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
MAIN = ["NBA", "NFL", "NHL", "NCAAF", "MLB"]
FEE_K = 0.07
GATE = {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_min_clustered_t_min": 2.0,
        "forward_min_clustered_t_min": 3.0, "bonferroni_p_max": 0.05, "bh_q_max": 0.05,
        "positive_ev_after_fee": True, "real_market_asks_only": True, "ncaab_never_promote": True}

def log(*a):
    print(f"[{time.time()-T0:8.1f}s] [rss {b9.rss()}MB]", *a, flush=True)

fee_of = b9.fee_of
clip = b9.clip
logit = b9.logit

def _sport(s):
    return str(s).upper().replace("CBB", "NCAAB").replace("CFB", "NCAAF")

def load_recorded_legs(dd):
    audit = {}
    parts = []
    c = pd.read_parquet(os.path.join(dd, "kalshi_combo_legs.parquet"))
    audit["kalshi_combo_legs_rows"] = int(len(c))
    c = c[c.outcome.isin(["hit", "miss"])]
    parts.append(pd.DataFrame({"ticker": c.market_ticker.astype(str), "side": c.side.astype(str).str.upper(), "sport": c.sport.map(_sport),
                               "ask": pd.to_numeric(c.side_ask, errors="coerce"), "hit": (c.outcome == "hit").astype(int),
                               "src": "combo_side_ask", "prot": c.series.astype(str).str.contains("PROT"),
                               "model_p": pd.to_numeric(c.model_p, errors="coerce"), "desc": None}))
    la = pd.read_json(os.path.join(dd, "legs_all.jsonl"), lines=True)
    audit["legs_all_rows"] = int(len(la))
    la = la[la.result.isin(["hit", "miss"]) & la.side.astype(str).str.lower().isin(["yes", "no"])]
    parts.append(pd.DataFrame({"ticker": la.ticker.astype(str), "side": la.side.astype(str).str.upper(), "sport": la.sport.map(_sport),
                               "ask": pd.to_numeric(la.ask, errors="coerce"), "hit": (la.result == "hit").astype(int),
                               "src": "legs_all_ask", "prot": la.player.astype(str).str.upper().str.contains("PROTECTED") | la.market.astype(str).str.upper().str.contains("PROT"),
                               "model_p": pd.to_numeric(la.model_p, errors="coerce"), "desc": la.player.where(la.player.map(lambda x: isinstance(x, str)), None)}))
    rt = pd.read_csv(os.path.join(dd, "real_ticket_legs_export.csv"))
    audit["real_ticket_legs_rows"] = int(len(rt))
    rt = rt[(rt.platform == "kalshi") & rt.leg_result.isin(["hit", "miss"]) & rt.side.astype(str).str.lower().isin(["yes", "no"])]
    parts.append(pd.DataFrame({"ticker": rt.market_or_ticker.astype(str), "side": rt.side.astype(str).str.upper(), "sport": rt.sport.map(_sport),
                               "ask": pd.to_numeric(rt.fill_price, errors="coerce"), "hit": (rt.leg_result == "hit").astype(int),
                               "src": "real_ticket_fill_price", "prot": rt.is_protected.astype(str).str.lower().isin(["yes", "true", "1"]),
                               "model_p": pd.to_numeric(rt.model_prob, errors="coerce"),
                               "desc": rt.selection_desc.where(rt.selection_desc.map(lambda x: isinstance(x, str)), None)}))
    u = pd.concat(parts, ignore_index=True)
    pm = {t: b9.parse_ticker(t) for t in u.ticker.unique()}
    u["date"] = u.ticker.map(lambda t: pm[t][0])
    u["event"] = u.ticker.map(lambda t: pm[t][1])
    audit["rows_stacked"] = int(len(u))
    audit["rows_unparsed_ticker_date"] = int(u.date.isna().sum())
    audit["rows_on_or_after_cutoff_dropped"] = int((u.date >= CUTOFF).sum())
    audit["rows_noncore_dropped"] = int((~u.sport.isin(CORE)).sum())
    u = u[u.date.notna() & (u.date < CUTOFF) & u.sport.isin(CORE)].copy()
    conf = u.groupby(["ticker", "side"]).hit.nunique()
    audit["legs_with_conflicting_outcomes"] = int((conf > 1).sum())
    bad = set(conf[conf > 1].index)
    if bad:
        u = u[~u.set_index(["ticker", "side"]).index.isin(bad)]
    prio = {"combo_side_ask": 0, "legs_all_ask": 1, "real_ticket_fill_price": 2}
    up = u[u.ask.notna() & (u.ask > 0.005) & (u.ask < 0.995)].copy()
    up["prio"] = up.src.map(prio)
    up = up.sort_values("prio").drop_duplicates(["ticker", "side"], keep="first")
    desc = {}
    for t, d in zip(u.ticker, u.desc):
        if isinstance(d, str) and t not in desc:
            desc[t] = d
    L = u.groupby(["ticker", "side"]).agg(sport=("sport", "first"), hit=("hit", "first"), date=("date", "first"),
                                          event=("event", "first"), prot=("prot", "max"),
                                          model_p=("model_p", "median"), n_records=("src", "size")).reset_index()
    L = L.merge(up[["ticker", "side", "ask", "src"]].rename(columns={"src": "ask_source"}), on=["ticker", "side"], how="left")
    L["desc"] = L.ticker.map(desc)
    L["series"] = L.ticker.str.split("-").str[0].str.upper()
    L["prot"] = (L.prot.astype(bool) | L.series.str.contains("PROT")).astype(int)
    pt = {t: b9.parse_ticker(t) for t in L.ticker.unique()}
    L["teams"] = L.ticker.map(lambda t: pt[t][2])
    L["sel"] = L.ticker.map(lambda t: pt[t][3])
    L["thr_s"] = L.ticker.map(lambda t: pt[t][4])
    L["kind"] = L.series.map(b9.leg_kind)
    L["game"] = L.sport + ":" + L.event.astype(str)
    audit["unique_graded_legs"] = int(len(L))
    audit["unique_graded_legs_with_recorded_price"] = int(L.ask.notna().sum())
    audit["date_min"] = str(L.date.min().date()); audit["date_max"] = str(L.date.max().date())
    assert (L.date < CUTOFF).all()
    return L, audit

def load_snapshots(dd):
    s = pd.read_parquet(os.path.join(dd, "kalshi_pregame_snapshots.parquet"))
    n0 = len(s)
    s["gs"] = pd.to_datetime(s.game_start_utc, utc=True, errors="coerce")
    s["gdate_pt"] = s.gs.dt.tz_convert("America/Los_Angeles").dt.tz_localize(None).dt.normalize()
    s = s[s.pregame.astype(bool) & (s.minutes_to_tip > 0)].copy()
    pm = {t: b9.parse_ticker(t)[0] for t in s.ticker.unique()}
    s["tdate"] = s.ticker.map(pm)
    n_late = int(((s.tdate >= CUTOFF) | (s.gdate_pt >= CUTOFF)).sum())
    s = s[s.tdate.notna() & (s.tdate < CUTOFF) & (s.gdate_pt < CUTOFF)]
    y = s[s.side == "yes"][["snapshot_id", "ticker", "sport", "series", "minutes_to_tip", "bid", "ask", "tdate"]].rename(columns={"bid": "bid_yes", "ask": "ask_yes"})
    n = s[s.side == "no"][["snapshot_id", "ticker", "bid", "ask"]].rename(columns={"bid": "bid_no", "ask": "ask_no"})
    w = y.merge(n, on=["snapshot_id", "ticker"], how="inner")
    chk = float((w.ask_no - (1 - w.bid_yes)).abs().max()) if len(w) else None
    wc = w.sort_values("minutes_to_tip").drop_duplicates("ticker", keep="first")
    w["d60"] = (w.minutes_to_tip - 60.0).abs()
    w60 = w.sort_values("d60").drop_duplicates("ticker", keep="first")
    info = {"snapshot_rows": int(n0), "snapshot_rows_dropped_on_or_after_cutoff": n_late, "paired_yes_no_quotes": int(len(w)),
            "tickers": int(w.ticker.nunique()), "max_abs_no_ask_minus_1_minus_yes_bid": chk,
            "sports": {str(k): int(v) for k, v in w.drop_duplicates("ticker").sport.value_counts().items()},
            "ticker_date_min": str(w.tdate.min().date()), "ticker_date_max": str(w.tdate.max().date()),
            "median_spread_yes": float((w.ask_yes - w.bid_yes).median())}
    assert (wc.tdate < CUTOFF).all()
    return wc, w60, info

def build_universe(dd):
    L, audit = load_recorded_legs(dd)
    wc, w60, sinfo = load_snapshots(dd)
    cols = ["ticker", "ask_yes", "bid_yes", "ask_no", "bid_no", "minutes_to_tip"]
    L = L.merge(wc[cols].rename(columns={"minutes_to_tip": "close_mtt"}), on="ticker", how="left")
    L = L.merge(w60[["ticker", "ask_yes", "ask_no", "minutes_to_tip"]].rename(
        columns={"ask_yes": "t60_ask_yes", "ask_no": "t60_ask_no", "minutes_to_tip": "t60_mtt"}), on="ticker", how="left")
    L["snap_side_ask"] = pd.to_numeric(pd.Series(np.where(L.side == "YES", L.ask_yes, L.ask_no), index=L.index), errors="coerce")
    ok_snap = L.snap_side_ask.notna() & (L.snap_side_ask > 0.005) & (L.snap_side_ask < 0.995)
    m = L.ask.isna() & ok_snap
    L.loc[m, "ask"] = L.loc[m, "snap_side_ask"]
    L.loc[m, "ask_source"] = "snapshot_close_side_ask"
    audit["unpriced_legs_filled_from_snapshot_close_ask"] = int(m.sum())
    audit["legs_without_any_real_price_dropped"] = int(L.ask.isna().sum())
    mm = L.ask.notna() & ok_snap & (L.ask_source != "snapshot_close_side_ask")
    audit["recorded_vs_snapshot_close_ask_check"] = {
        "n": int(mm.sum()),
        "median_abs_diff": float((L.ask[mm] - L.snap_side_ask[mm]).abs().median()) if mm.any() else None,
        "share_within_3c": float(((L.ask[mm] - L.snap_side_ask[mm]).abs() <= 0.03).mean()) if mm.any() else None}
    L = L[L.ask.notna()].copy()
    L["ask"] = L.ask.astype(float)
    L["fee"] = fee_of(L.ask)
    L["pnl"] = L.hit - L.ask - L.fee
    L["leg_key"] = L.ticker + "|" + L.side
    L["side_spread"] = np.where(L.side == "YES", L.ask_yes - L.bid_yes, L.ask_no - L.bid_no)
    g = L.sort_values("side").drop_duplicates("ticker", keep="first").copy()
    both = L.groupby("ticker").side.nunique()
    audit["tickers_with_both_sides_recorded"] = int((both > 1).sum())
    F = g.copy()
    F["no_hit"] = np.where(F.side == "NO", F.hit, 1 - F.hit)
    F["graded_side_recorded"] = F.side
    cov = {"graded_tickers": int(len(F)), "graded_tickers_with_snapshot": int(F.ask_no.notna().sum())}
    valid_close = F.ask_no.notna() & (F.ask_no > 0.005) & (F.ask_no < 0.995)
    valid_t60 = F.t60_ask_no.notna() & (F.t60_ask_no > 0.005) & (F.t60_ask_no < 0.995)
    cov["graded_tickers_with_valid_close_no_ask"] = int(valid_close.sum())
    cov["graded_tickers_with_valid_t60_no_ask"] = int(valid_t60.sum())
    cov["coverage_close_no_ask"] = float(valid_close.mean())
    cov["by_sport"] = {sp: {"graded_tickers": int((F.sport == sp).sum()), "with_close_no_ask": int((valid_close & (F.sport == sp)).sum()),
                            "with_t60_no_ask": int((valid_t60 & (F.sport == sp)).sum())} for sp in CORE}
    Fc = F[valid_close].copy()
    Fc["ask"] = Fc.ask_no.astype(float); Fc["hit"] = Fc.no_hit.astype(int); Fc["side"] = "NO"
    Fc["yes_ask_ref"] = Fc.ask_yes.astype(float); Fc["quote_time"] = "close"
    Fc["side_spread"] = Fc.ask_no - Fc.bid_no
    F6 = F[valid_t60].copy()
    F6["ask"] = F6.t60_ask_no.astype(float); F6["hit"] = F6.no_hit.astype(int); F6["side"] = "NO"
    F6["yes_ask_ref"] = F6.t60_ask_yes.astype(float); F6["quote_time"] = "t60"
    F6["side_spread"] = np.nan
    for X, lab in ((Fc, "snapshot_close_no_ask"), (F6, "snapshot_t60_no_ask")):
        X["fee"] = fee_of(X.ask); X["pnl"] = X.hit - X.ask - X.fee
        X["ask_source"] = lab
        X["leg_key"] = X.ticker + "|NOFADE_" + X.quote_time
        X["model_p"] = np.nan
    cov["fade_rows_close"] = int(len(Fc)); cov["fade_rows_t60"] = int(len(F6))
    cov["note"] = ("NO fade price = recorded snapshot no_ask (identical to 1 - yes_bid in this export; max abs diff reported). "
                   "No NO ask is fabricated; tickers without a snapshot are excluded from the fade universe. "
                   "close = last pregame snapshot; t60 = snapshot nearest 60 minutes pre-tip. "
                   "sharp_minus_yes_ask = (1 - p_sharp_novig_NO) - yes_ask_ref.")
    return L.reset_index(drop=True), Fc.reset_index(drop=True), F6.reset_index(drop=True), audit, sinfo, cov

def attach_sharp(df, idx, code_map):
    d = df.copy()
    d["event_date"] = d["date"]
    d = b9.attach_sharp(d, idx, code_map, datecol="event_date")
    d["sharp_minus_yes_ask"] = np.where(d.side.eq("NO") & d.get("yes_ask_ref", pd.Series(np.nan, index=d.index)).notna(),
                                        (1 - d.p_sharp_novig) - d.get("yes_ask_ref", pd.Series(np.nan, index=d.index)), np.nan)
    return d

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

# -----------------------------------------------------------------------------
FEATS = ["ask", "logit_ask", "fee", "is_no", "prot", "sharp_matched", "p_sharp_fill", "sharp_minus_kalshi_fill",
         "book_dispersion_std_fill", "n_books_fill", "two_way", "move_fill", "has_move", "line_fill", "side_spread_fill",
         "has_spread", "model_p_fill", "has_model_p", "ev_at_sharp", "is_fade"] + [f"sp_{s}" for s in CORE] + \
        [f"kd_{k}" for k in ["player", "spread", "total", "moneyline", "team_total", "period"]]

def feats(df, is_fade=0):
    X = pd.DataFrame(index=df.index)
    ask = df.ask.astype(float)
    X["ask"] = ask
    X["logit_ask"] = logit(ask)
    X["fee"] = fee_of(ask)
    X["is_no"] = (df.side == "NO").astype(float)
    X["prot"] = df.prot.astype(float)
    X["sharp_matched"] = df.sharp_matched.astype(float)
    X["p_sharp_fill"] = df.p_sharp_novig.fillna(ask)
    X["sharp_minus_kalshi_fill"] = (df.p_sharp_novig - ask).fillna(0.0)
    X["book_dispersion_std_fill"] = df.book_dispersion_std.fillna(0.0)
    X["n_books_fill"] = df.n_books.fillna(0.0)
    X["two_way"] = (df.devig.astype(str) == "two_way").astype(float)
    X["move_fill"] = df.move_open_to_close.fillna(0.0)
    X["has_move"] = df.move_open_to_close.notna().astype(float)
    thr = pd.to_numeric(df.thr_s, errors="coerce")
    X["line_fill"] = thr.fillna(0.0)
    sp = pd.to_numeric(df.side_spread, errors="coerce")
    X["side_spread_fill"] = sp.fillna(0.0)
    X["has_spread"] = sp.notna().astype(float)
    mp = pd.to_numeric(df.model_p, errors="coerce")
    X["model_p_fill"] = mp.fillna(ask)
    X["has_model_p"] = mp.notna().astype(float)
    X["ev_at_sharp"] = df.p_sharp_novig.fillna(ask) - ask - fee_of(ask)
    X["is_fade"] = float(is_fade)
    for s in CORE: X[f"sp_{s}"] = (df.sport == s).astype(float)
    for k in ["player", "spread", "total", "moneyline", "team_total", "period"]: X[f"kd_{k}"] = (df.kind == k).astype(float)
    X = X.replace([np.inf, -np.inf], np.nan).fillna(0.0).astype(np.float32)
    X.columns = b9.sanitize(X.columns)
    return X

def train_xgb_reg(X, y, gpu, rounds=300, seed=0):
    import xgboost as xgb
    d = xgb.DMatrix(X.values, label=y, feature_names=list(X.columns))
    params = {"objective": "reg:squarederror", "max_depth": 3, "eta": 0.05, "subsample": 0.8, "colsample_bytree": 0.8,
              "min_child_weight": 10, "lambda": 3.0, "tree_method": "hist", "device": "cuda" if gpu else "cpu", "seed": seed, "verbosity": 0}
    return xgb.train(params, d, num_boost_round=rounds)

def pred_xgb_reg(bst, X):
    import xgboost as xgb
    return bst.predict(xgb.DMatrix(X.values, feature_names=list(X.columns)))

def wf_models(df, device, gpu, smoke, n_blocks, is_fade, label):
    """Strict chronological walk-forward by date; test rows whose game appears in training are dropped."""
    df = df.sort_values(["date", "leg_key"]).reset_index(drop=True)
    blocks = b9.walk_forward_blocks(df.date.values, n_blocks, 0.35)
    X = feats(df, is_fade)
    y = df.hit.values.astype(float)
    off = logit(df.ask.values)
    outs, folds = [], []
    rounds = 60 if smoke else 400
    iters = 80 if smoke else 500
    epochs = 15 if smoke else 80
    for fi, (a, b) in enumerate(blocks):
        trm = (df.date < a).values
        tem = ((df.date >= a) & (df.date <= b)).values
        seen = df.game.isin(set(df.game[trm])).values
        overlap = tem & seen
        tem = tem & ~seen
        if trm.sum() < 50 or tem.sum() < 5 or len(np.unique(y[trm])) < 2:
            folds.append({"fold": fi, "start": str(a.date()), "end": str(b.date()), "skipped": True, "n_train": int(trm.sum()), "n_test": int(tem.sum())})
            continue
        rec = b9.fit_offset_recal(y[trm], off[trm])
        mx = b9.train_xgb(X[trm], y[trm], off[trm], gpu, rounds=rounds, seed=fi)
        mc = b9.train_cat(X[trm], y[trm], off[trm], gpu, iters=iters, seed=fi)
        mt = b9.train_torch(X[trm], y[trm], off[trm], device, epochs=epochs, seed=fi)
        ev_all = y - df.ask.values - df.fee.values
        mr = train_xgb_reg(X[trm], ev_all[trm], gpu, rounds=max(40, rounds // 2), seed=fi)
        o = df[tem].copy()
        o["fold"] = fi
        o["p_ask"] = o.ask.values
        o["p_ask_recal"] = b9.sigmoid(off[tem] + rec)
        ps = o.p_sharp_novig.values.astype(float)
        o["p_sharp_blend"] = np.where(np.isfinite(ps), 0.5 * ps + 0.5 * o.ask.values, o.ask.values)
        o["p_xgb_cuda"] = b9.pred_xgb(mx, X[tem], off[tem])
        o["p_cat_gpu"] = b9.pred_cat(mc, X[tem], off[tem])
        o["p_torch_resid"] = b9.pred_torch(mt, X[tem], off[tem], device)
        o["p_ens"] = (o.p_xgb_cuda + o.p_cat_gpu + o.p_torch_resid) / 3.0
        o["ev_pred_xgb_reg"] = pred_xgb_reg(mr, X[tem])
        outs.append(o)
        folds.append({"fold": fi, "start": str(a.date()), "end": str(b.date()), "n_train": int(trm.sum()), "n_test": int(tem.sum()),
                      "n_test_dropped_game_overlap": int(overlap.sum()), "ask_recal_intercept": rec})
        log(label, "fold", fi, str(a.date()), str(b.date()), "train", int(trm.sum()), "test", int(tem.sum()))
    oos = pd.concat(outs, ignore_index=True) if outs else df.iloc[0:0].copy()
    return oos, folds

MODELS = ["p_ask", "p_ask_recal", "p_sharp_blend", "p_xgb_cuda", "p_cat_gpu", "p_torch_resid", "p_ens"]

def score_slice(d, label):
    r = {"slice": label, "n": int(len(d))}
    if len(d) == 0:
        return r
    y = d.hit.values
    r.update({"hit_rate": float(y.mean()), "mean_ask": float(d.ask.mean()), "realized_ev_after_fee": float(d.pnl.mean()),
              "n_games": int(d.game.nunique()), "n_dates": int(d.date.nunique()),
              "date_min": str(d.date.min().date()), "date_max": str(d.date.max().date())})
    for m in MODELS:
        p = d[m].values.astype(float)
        r[f"brier_{m}"] = b9.brier(y, p); r[f"logloss_{m}"] = b9.logloss(y, p)
    ms = d.sharp_matched.values == 1
    r["n_sharp_matched"] = int(ms.sum())
    if ms.sum() >= 10:
        yy = y[ms]
        r["matched_brier_sharp_novig"] = b9.brier(yy, d.p_sharp_novig.values[ms])
        r["matched_logloss_sharp_novig"] = b9.logloss(yy, d.p_sharp_novig.values[ms])
        for m in ["p_ask", "p_ens", "p_xgb_cuda", "p_cat_gpu", "p_torch_resid"]:
            r[f"matched_brier_{m}"] = b9.brier(yy, d[m].values[ms])
            r[f"matched_logloss_{m}"] = b9.logloss(yy, d[m].values[ms])
        r["matched_hit_rate"] = float(yy.mean()); r["matched_mean_ask"] = float(d.ask.values[ms].mean())
        r["matched_mean_sharp"] = float(d.p_sharp_novig.values[ms].mean())
    if "ev_pred_xgb_reg" in d:
        r["ev_reg_mse"] = float(np.mean((d.ev_pred_xgb_reg.values - d.pnl.values) ** 2))
        r["ev_const_mse"] = float(np.mean((d.pnl.values.mean() - d.pnl.values) ** 2))
        if len(d) > 10 and d.ev_pred_xgb_reg.std() > 0:
            r["ev_reg_corr_realized"] = float(np.corrcoef(d.ev_pred_xgb_reg.values, d.pnl.values)[0, 1])
        top = d.ev_pred_xgb_reg.values > 0
        r["ev_reg_pred_pos_n"] = int(top.sum())
        r["ev_reg_pred_pos_realized_ev"] = float(d.pnl.values[top].mean()) if top.any() else None
    return r

def clustered(v, g, d):
    return b9.min_cluster_t(np.asarray(v, float), np.asarray(g), np.asarray(d))

def summ(d):
    if len(d) == 0:
        return {"n": 0}
    v = d.pnl_eval.values.astype(float)
    t, p = clustered(v, d.game.values, d.date.values)
    cost = d.cost.values if "cost" in d else (d.ask + d.fee).values
    return {"n": int(len(d)), "wins": int((d.hit.values == 1).sum()), "losses": int((d.hit.values == 0).sum()),
            "hit_rate": float(d.hit.mean()), "mean_price": float(np.mean(cost)),
            "ev_per_contract": float(v.mean()), "roi_on_cost": float(v.sum() / np.sum(cost)) if np.sum(cost) > 0 else None,
            "min_clustered_t": t, "p_one": p, "n_games": int(d.game.nunique()), "n_dates": int(d.date.nunique())}

def build_combos(pool, k, rng, per_day=25, max_tries=400):
    """Cross-game combos of k legs; price = product of real leg asks (approx: combo quote not recorded).
    PnL per $1 staked."""
    rows = []
    for dt, g in pool.groupby("date"):
        g = g.drop_duplicates("leg_key")
        if g.game.nunique() < k or len(g) < k:
            continue
        seen = set(); made = 0; tries = 0
        idx = np.arange(len(g))
        while made < per_day and tries < max_tries:
            tries += 1
            pick = rng.choice(idx, size=k, replace=False)
            sub = g.iloc[pick]
            if sub.game.nunique() < k:
                continue
            key = tuple(sorted(sub.leg_key))
            if key in seen:
                continue
            seen.add(key); made += 1
            P = float(np.prod(sub.ask.values))
            fee = float(fee_of(P))
            hit = int(sub.hit.min() == 1)
            rows.append({"date": dt, "k": k, "legs": ";".join(key), "game": "|".join(sorted(sub.game)),
                         "sports": "+".join(sorted(set(sub.sport))), "price": P, "fee": fee, "cost": P + fee, "hit": hit,
                         "pnl_eval": hit / (P + fee) - 1.0, "pnl_per_contract": hit - P - fee,
                         "ncaab": int((sub.sport == "NCAAB").any())})
    return pd.DataFrame(rows, columns=["date", "k", "legs", "game", "sports", "price", "fee", "cost", "hit", "pnl_eval", "pnl_per_contract", "ncaab"])

def mc_bankroll(payoff, p_est, cost, date_inv, n_dates, trials, device, seed, kelly_enabled=True):
    """Date-cluster bootstrap bankroll simulation on GPU over REAL graded bets. payoff = profit per $1 staked."""
    import torch
    dev = device
    g = torch.Generator(device=dev); g.manual_seed(int(seed))
    payoff_t = torch.tensor(payoff, dtype=torch.float32, device=dev)
    order = np.argsort(date_inv, kind="stable")
    counts = np.bincount(date_inv, minlength=n_dates)
    starts = np.concatenate([[0], np.cumsum(counts)[:-1]])
    maxc = int(counts.max())
    pad_idx = np.zeros((n_dates, maxc), dtype=np.int64)
    pad_mask = np.zeros((n_dates, maxc), dtype=np.float32)
    for dc in range(n_dates):
        ids = order[starts[dc]:starts[dc] + counts[dc]]
        pad_idx[dc, :len(ids)] = ids
        pad_mask[dc, :len(ids)] = 1.0
    PI = torch.tensor(pad_idx, device=dev)
    PM = torch.tensor(pad_mask, device=dev)
    if kelly_enabled:
        b = (1.0 - cost) / cost
        fk = (p_est * (b + 1.0) - 1.0) / b
        fk = np.where(np.isfinite(fk), fk, 0.0)
        fk = np.clip(fk, 0.0, None)
    else:
        fk = np.zeros(len(cost))
    FK = torch.tensor(fk, dtype=torch.float32, device=dev)
    schemes = {"flat": None, "quarter_kelly": 0.25, "eighth_kelly": 0.125} if kelly_enabled else {"flat": None}
    acc = {s: {"roi": [], "dd": []} for s in schemes}
    done = 0
    chunk_paths = int(max(200, min(20000, 3e7 // max(1, n_dates * maxc))))
    while done < trials:
        c = min(chunk_paths, trials - done)
        samp = torch.randint(0, n_dates, (c, n_dates), generator=g, device=dev)
        ids = PI[samp].reshape(c, -1)
        msk = PM[samp].reshape(c, -1)
        pf = payoff_t[ids]
        for s, mult in schemes.items():
            if mult is None:
                pnl = msk * pf
                cum = torch.cumsum(pnl, dim=1)
                staked = torch.clamp(msk.sum(dim=1), min=1.0)
                roi = cum[:, -1] / staked
                equity = 1.0 + cum / staked[:, None]
            else:
                frac = torch.clamp(FK[ids] * mult, max=0.10) * msk
                equity = torch.cumprod(1.0 + frac * pf, dim=1)
                roi = equity[:, -1] - 1.0
            peak = torch.cummax(equity, dim=1).values
            dd = ((peak - equity) / torch.clamp(peak, min=1e-6)).max(dim=1).values
            acc[s]["roi"].append(roi.cpu().numpy()); acc[s]["dd"].append(dd.cpu().numpy())
        done += c
    out = {"trials": int(done), "kelly_enabled": bool(kelly_enabled)}
    for s in schemes:
        roi = np.concatenate(acc[s]["roi"]); dd = np.concatenate(acc[s]["dd"])
        out[s] = {"median_roi": float(np.median(roi)), "mean_roi": float(np.mean(roi)), "p05_roi": float(np.quantile(roi, 0.05)),
                  "p95_roi": float(np.quantile(roi, 0.95)), "p_profit": float((roi > 0).mean()),
                  "median_max_drawdown": float(np.median(dd)), "p95_max_drawdown": float(np.quantile(dd, 0.95))}
    if kelly_enabled:
        out["kelly_bet_share_positive_edge"] = float((fk > 0).mean())
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch12/data")
    ap.add_argument("--out-dir", default="/root/batch12/out")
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
    dd = args.data_dir
    fwd_start = pd.Timestamp(args.forward_start)
    script_sha = b9.sha256_file(os.path.abspath(__file__))
    manifest = []
    for fn in sorted(os.listdir(dd)):
        p = os.path.join(dd, fn)
        if os.path.isfile(p) and not fn.endswith((".db", ".sqlite", "-wal", "-shm")):
            manifest.append({"file": fn, "bytes": os.stat(p).st_size, "sha256": b9.sha256_file(p)})

    L, Fc, F6, audit, sinfo, cov = build_universe(dd)
    log("universe legs", len(L), "fade close", len(Fc), "fade t60", len(F6), json.dumps(audit))
    od = b9.load_odds(dd)
    idx = b9.OddsIndex(od)
    idx.overround = b9.estimate_overrounds(od)
    code_map = b9.build_college_code_map(L)
    L = attach_sharp(L, idx, code_map)
    Fc = attach_sharp(Fc, idx, code_map)
    F6 = attach_sharp(F6, idx, code_map)
    log("sharp matched legs", int(L.sharp_matched.sum()), "/", len(L), "fade close", int(Fc.sharp_matched.sum()), "/", len(Fc),
        "college codes", len(code_map))
    sharp_cov = {"legs": int(len(L)), "legs_sharp_matched": int(L.sharp_matched.sum()),
                 "by_sport_side": [{k: (int(v) if k in ("size", "sum") else str(v)) for k, v in r.items()} for r in
                                   L.groupby(["sport", "side"]).sharp_matched.agg(["size", "sum"]).reset_index().to_dict("records")],
                 "fade_close": int(len(Fc)), "fade_close_sharp_matched": int(Fc.sharp_matched.sum()),
                 "fade_t60": int(len(F6)), "fade_t60_sharp_matched": int(F6.sharp_matched.sum()),
                 "match_reasons": {str(k): int(v) for k, v in L.match_reason.value_counts().items()},
                 "books": {str(k): int(v) for k, v in od.bookmaker.value_counts().items()},
                 "college_codes_mapped": len(code_map)}

    L["mid"] = (L.ask >= 0.20) & (L.ask < 0.80)
    def pmasks(d):
        mid = (d.ask >= 0.20) & (d.ask < 0.80)
        return {"NO_all": d.side == "NO", "NO_NHL": (d.side == "NO") & (d.sport == "NHL"), "NO_NBA": (d.side == "NO") & (d.sport == "NBA"),
                "NO_NFL": (d.side == "NO") & (d.sport == "NFL"), "mid_underdog_20_79": mid,
                "mid_underdog_20_79_YES": mid & (d.side == "YES"), "mid_underdog_20_79_NO": mid & (d.side == "NO")}
    def pdesc(d):
        return {"n": int(len(d)), "n_main_ex_ncaab": int(d.sport.isin(MAIN).sum()), "hit_rate": float(d.hit.mean()) if len(d) else None,
                "mean_ask": float(d.ask.mean()) if len(d) else None, "ev_after_fee": float(d.pnl.mean()) if len(d) else None,
                "by_sport": {str(a): int(b) for a, b in d.sport.value_counts().items()}, "sharp_matched": int(d.sharp_matched.sum())}
    part_desc = {k: pdesc(L[m]) for k, m in pmasks(L).items()}
    part_desc["real_no_fade_of_overpriced_yes_close"] = pdesc(Fc)
    part_desc["real_no_fade_of_overpriced_yes_t60"] = pdesc(F6)
    log("partitions", json.dumps({k: v["n"] for k, v in part_desc.items()}))

    nb = 2 if smoke else 6
    oosL, foldsL = wf_models(L, device, gpu, smoke, nb, 0, "legs")
    oosF, foldsF = wf_models(Fc, device, gpu, smoke, nb, 1, "fade_close") if len(Fc) > 80 else (Fc.iloc[0:0].copy(), [])
    oos6, folds6 = wf_models(F6, device, gpu, smoke, nb, 1, "fade_t60") if len(F6) > 80 else (F6.iloc[0:0].copy(), [])
    slices = []
    if len(oosL):
        slices.append(score_slice(oosL[oosL.sport.isin(MAIN)], "ALL_recorded_legs_main"))
        for k, m in pmasks(oosL).items():
            slices.append(score_slice(oosL[m & oosL.sport.isin(MAIN)], k))
        slices.append(score_slice(oosL[oosL.ask >= 0.80], "favorites_80plus_reference"))
        slices.append(score_slice(oosL[oosL.sport == "NCAAB"], "NCAAB_shadow_all"))
        slices.append(score_slice(oosL[(oosL.sport == "NCAAB") & (oosL.ask >= 0.20) & (oosL.ask < 0.80)], "NCAAB_shadow_mid_20_79"))
        for sp in MAIN:
            slices.append(score_slice(oosL[(oosL.sport == sp) & (oosL.ask >= 0.20) & (oosL.ask < 0.80)], f"mid_20_79_{sp}"))
        for seg, mm in [("wf_segment", oosL.date < fwd_start), ("forward_segment", oosL.date >= fwd_start)]:
            slices.append(score_slice(oosL[mm & oosL.sport.isin(MAIN) & (oosL.side == "NO")], f"NO_all_{seg}"))
            slices.append(score_slice(oosL[mm & oosL.sport.isin(MAIN) & (oosL.ask >= 0.20) & (oosL.ask < 0.80)], f"mid_20_79_{seg}"))
    if len(oosF):
        slices.append(score_slice(oosF[oosF.sport.isin(MAIN)], "real_no_fade_close"))
        slices.append(score_slice(oosF[oosF.sport.isin(MAIN) & (oosF.yes_ask_ref >= 0.80)], "real_no_fade_close_yes_ref_ge_80"))
        slices.append(score_slice(oosF[oosF.sport.isin(MAIN) & (oosF.prot == 1)], "real_no_fade_close_protected"))
        slices.append(score_slice(oosF[oosF.sport == "NCAAB"], "NCAAB_shadow_fade_close"))
    if len(oos6):
        slices.append(score_slice(oos6[oos6.sport.isin(MAIN)], "real_no_fade_t60"))
    log("stage A slices", len(slices))

    for d in (oosL, oosF, oos6):
        if len(d):
            d["model_edge"] = d.p_ens - d.ask
            d["cost"] = d.ask + d.fee
            d["pnl_eval"] = d.pnl
    grid = []
    universes = []
    if len(oosL):
        M = oosL[oosL.sport.isin(MAIN)]
        mid = (M.ask >= 0.20) & (M.ask < 0.80)
        universes = [
            ("U1_NO_all", M[M.side == "NO"]),
            ("U2_NO_NHL", M[(M.side == "NO") & (M.sport == "NHL")]),
            ("U3_NO_NBA", M[(M.side == "NO") & (M.sport == "NBA")]),
            ("U4_NO_NFL", M[(M.side == "NO") & (M.sport == "NFL")]),
            ("U5_band_20_50", M[(M.ask >= 0.20) & (M.ask < 0.50)]),
            ("U6_band_50_79", M[(M.ask >= 0.50) & (M.ask < 0.80)]),
            ("U7_mid_20_79_NO", M[mid & (M.side == "NO")]),
            ("U8_mid_20_79_YES", M[mid & (M.side == "YES")]),
        ]
    filters = [("all", lambda d: np.ones(len(d), bool))]
    for t in (0.02, 0.04, 0.06):
        filters.append((f"sharp_minus_kalshi_ge_{t:.2f}", lambda d, t=t: ((d.sharp_matched == 1) & (d.sharp_minus_kalshi >= t)).values))
    for t in (0.02, 0.04, 0.06):
        filters.append((f"model_minus_ask_ge_{t:.2f}", lambda d, t=t: (d.model_edge >= t).values))
    for un, ud in universes:
        for fn, ff in filters:
            grid.append((f"{un}|{fn}", "single", ud[ff(ud)].copy()))
    if len(oosF):
        Fm = oosF[oosF.sport.isin(MAIN)]
        dis = (Fm.sharp_matched == 1) & (Fm.sharp_minus_yes_ask <= -0.04)
        grid.append(("FADE_close|all_snapshot_no", "fade", Fm))
        grid.append(("FADE_close|yes_ref_ge_80", "fade", Fm[Fm.yes_ask_ref >= 0.80]))
        grid.append(("FADE_close|protected", "fade", Fm[Fm.prot == 1]))
        grid.append(("FADE_close|sharp_minus_yes_ask_le_-0.04", "fade", Fm[dis]))
        grid.append(("FADE_close|protected_and_sharp_minus_yes_ask_le_-0.04", "fade", Fm[dis & (Fm.prot == 1)]))
        grid.append(("FADE_close|yes_ref_ge_80_and_sharp_minus_yes_ask_le_-0.04", "fade", Fm[dis & (Fm.yes_ask_ref >= 0.80)]))
        grid.append(("FADE_close|model_minus_no_ask_ge_0.02", "fade", Fm[Fm.model_edge >= 0.02]))
    if len(oos6):
        F6m = oos6[oos6.sport.isin(MAIN)]
        dis6 = (F6m.sharp_matched == 1) & (F6m.sharp_minus_yes_ask <= -0.04)
        grid.append(("FADE_t60|sharp_minus_yes_ask_le_-0.04", "fade", F6m[dis6]))
        grid.append(("FADE_t60|yes_ref_ge_80_and_sharp_minus_yes_ask_le_-0.04", "fade", F6m[dis6 & (F6m.yes_ask_ref >= 0.80)]))
    rng = np.random.default_rng(12)
    combos = {}
    if len(oosL):
        M = oosL[oosL.sport.isin(MAIN)]
        mid = (M.ask >= 0.20) & (M.ask < 0.80)
        pools = {
            "sharp_edge_ge_0.02": M[(M.sharp_matched == 1) & (M.sharp_minus_kalshi - M.fee >= 0.02)],
            "model_edge_ge_0.02": M[M.model_edge - M.fee >= 0.02],
            "mid_NO_sharp_or_model_edge_gt_0": M[mid & (M.side == "NO") & (((M.sharp_matched == 1) & (M.sharp_minus_kalshi > 0)) | (M.model_edge > 0))],
        }
        if len(oosF):
            Fm = oosF[oosF.sport.isin(MAIN)]
            pools["fade_sharp_disagree"] = Fm[(Fm.sharp_matched == 1) & (Fm.sharp_minus_yes_ask <= -0.04)]
        per_day = 5 if smoke else 25
        for pn, pool in pools.items():
            for k in (2, 3):
                cb = build_combos(pool, k, rng, per_day=per_day)
                nm = f"COMBO{k}|{pn}"
                combos[nm] = cb
                grid.append((nm, "combo", cb))
    n_tests = len(grid)
    log("stage B candidates", n_tests)
    assert n_tests <= 80, f"candidate grid too large: {n_tests}"

    results = []
    for name, typ, d in grid:
        wf = d[d.date < fwd_start] if len(d) else d
        fw = d[d.date >= fwd_start] if len(d) else d
        results.append({"candidate": name, "type": typ, "all": summ(d), "wf": summ(wf), "forward": summ(fw),
                        "price_basis": "product of real leg asks + Kalshi fee (approx; combo quote not recorded)" if typ == "combo" else "real Kalshi ask/fill/snapshot ask + fee",
                        "contains_ncaab": bool(len(d) and ((d.ncaab.max() > 0) if typ == "combo" else (d.sport == "NCAAB").any()))})
    praw = []
    for r in results:
        p = r["forward"].get("p_one")
        if p is None: p = r["all"].get("p_one")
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
            "not_ncaab": not r["contains_ncaab"],
        }
        r["gate_checks"] = checks
        if all(checks.values()):
            r["status"] = "PROMOTE"
        elif f.get("n", 0) >= 20 and (f.get("ev_per_contract") or -1) > 0 and (w.get("ev_per_contract") or -1) > 0:
            r["status"] = "PAPER"
        else:
            r["status"] = "REJECT"
        if r["status"] == "PROMOTE": promoted.append(r["candidate"])
    status_counts = {s: sum(r["status"] == s for r in results) for s in ["PROMOTE", "PAPER", "REJECT"]}
    log("stage B status", status_counts)

    target = 60000 if smoke else args.mc_trials
    mc_sets = [(name, typ, d) for name, typ, d in grid if len(d) >= 20]
    per_set = int(math.ceil(target / max(1, len(mc_sets))))
    mc_rows = []; trials_total = 0
    for name, typ, d in mc_sets:
        d = d.sort_values("date")
        hit = d.hit.values.astype(np.float64)
        if typ == "combo":
            cost = d.cost.values.astype(np.float64)
            payoff = d.pnl_eval.values.astype(np.float64)
            p_est = np.zeros(len(d))
        else:
            cost = (d.ask + d.fee).values.astype(np.float64)
            payoff = np.where(hit == 1, (1.0 - cost) / cost, -1.0)
            p_est = d.p_ens.values.astype(np.float64)
        uniq, inv = np.unique(d.date.values, return_inverse=True)
        seed = int(hashlib.md5(name.encode()).hexdigest()[:8], 16)
        res = mc_bankroll(payoff, p_est, cost, inv, len(uniq), per_set, device, seed, kelly_enabled=(typ != "combo"))
        t, p = clustered(d.pnl_eval.values, d.game.values, d.date.values)
        res.update({"candidate": name, "type": typ, "n_bets": int(len(d)), "n_dates": int(len(uniq)), "realized_min_clustered_t": t,
                    "realized_mean_pnl": float(d.pnl_eval.mean())})
        mc_rows.append(res); trials_total += res["trials"]
    log("stage C trials", trials_total, "sets", len(mc_rows))

    keep_cols = ["leg_key", "ticker", "side", "sport", "date", "game", "series", "kind", "prot", "ask", "ask_source", "hit", "pnl", "fee",
                 "sharp_matched", "p_sharp_novig", "sharp_minus_kalshi", "sharp_minus_yes_ask", "book_dispersion_std", "n_books", "fold", "p_ask",
                 "p_ask_recal", "p_sharp_blend", "p_xgb_cuda", "p_cat_gpu", "p_torch_resid", "p_ens", "ev_pred_xgb_reg", "model_edge",
                 "universe", "yes_ask_ref", "quote_time"]
    oo = []
    for d, lab in [(oosL, "recorded"), (oosF, "fade_close"), (oos6, "fade_t60")]:
        if len(d):
            x = d.copy(); x["universe"] = lab; oo.append(x)
    if oo:
        O = pd.concat(oo, ignore_index=True)
        O["date"] = O.date.astype(str)
        O[[c for c in keep_cols if c in O.columns]].to_parquet(os.path.join(args.out_dir, "batch12_oos_predictions.parquet"), index=False)
    cc = [c.assign(candidate=k) for k, c in combos.items() if len(c)]
    if cc:
        C = pd.concat(cc, ignore_index=True); C["date"] = C.date.astype(str)
        C.to_parquet(os.path.join(args.out_dir, "batch12_constructed_combos.parquet"), index=False)
    pd.DataFrame([{k: v for k, v in r.items() if k not in ("gate_checks", "all", "wf", "forward")}
                  | {f"{seg}_{k}": v for seg in ("all", "wf", "forward") for k, v in r[seg].items()}
                  | {f"gate_{k}": v for k, v in r["gate_checks"].items()} for r in results]).to_csv(
        os.path.join(args.out_dir, "batch12_stageB_candidates.csv"), index=False)

    for v in b9.AUDIT.values():
        if v.get("max_date"): assert pd.Timestamp(v["max_date"]) < CUTOFF
    assert audit["date_max"] < "2026-12-27"
    notes = [
        "LightGBM not imported. GPU models: XGBoost device=cuda (binary logistic with market-logit base_margin, plus squared-error regression of realized post-fee EV), CatBoost task_type=GPU, PyTorch residual MLP with market-logit offset.",
        "Real prices only: combo side_ask, legs_all recorded ask, real-ticket fill_price, or the recorded snapshot close side ask when no recorded leg price exists. fs_parlay_legs historical rows are sportsbook-translated/consensus prices, not Kalshi asks, and were not used as prices; fs_parlay_forward_legs has no Kalshi ticker for most rows and was not merged.",
        "NO-fade universe uses only recorded snapshot no_ask (close and ~T-60 quotes); coverage reported; no fabricated NO asks and no zero-spread assumption. Fade outcome = NO wins on that ticker (graded NO leg hit, or YES leg missed).",
        "Sharp features from the Batch 09 matcher on pre-extracted pregame sportsbook odds (Pinnacle absent in extract). For NO fades p_sharp_novig is the NO-side probability; sharp_minus_yes_ask = (1 - p_sharp_novig) - yes_ask_ref.",
        "Walk-forward is strictly chronological by event date with game-overlap purge. Strategy tests use walk-forward OOS rows only. Forward segment = date >= " + str(fwd_start.date()) + " and < 2026-12-27; WF segment = OOS rows before forward start.",
        "Combo prices are products of real leg asks plus Kalshi fee on the product: APPROXIMATION because combo quotes are not recorded. Combo legs are cross-game (distinct games), sampled per date with a fixed seed. Combo PnL is per $1 staked.",
        "Single/fade PnL is per contract: hit - ask - 0.07*ask*(1-ask).",
        "Monte Carlo: date-cluster bootstrap of REAL graded bets/combos with realized outcomes (no dummy trials). Flat = 1 unit per bet, ROI = total pnl / total staked. Quarter/eighth Kelly use the walk-forward ensemble probability, stake capped at 10% of bankroll, bankroll starts at 1. Combos: Kelly disabled (no joint model probability); flat only.",
        "Clustered t = min of game-clustered and date-clustered t of per-bet PnL. Bonferroni/BH across all predeclared candidates using the forward one-sided p (all-period p if forward p undefined).",
        "NCAAB is shadow-only and excluded from all candidate strategies.",
    ]
    rep = {
        "version": VERSION, "generated_local": time.strftime("%Y-%m-%d %H:%M:%S %Z"), "script_sha256": script_sha,
        "batch09_lib_sha256": b9.sha256_file(b9.__file__), "env": env, "args": vars(args), "inputs": manifest,
        "holdout": {"cutoff": "2026-12-27", "leg_audit": audit, "snapshot_audit": sinfo, "batch09_audit": b9.AUDIT},
        "universe": {"partitions": part_desc, "no_fade_coverage": cov, "sharp_coverage": sharp_cov,
                     "ask_sources": {str(k): int(v) for k, v in L.ask_source.value_counts().items()}},
        "stageA": {"features": b9.sanitize(FEATS), "folds_legs": foldsL, "folds_fade_close": foldsF, "folds_fade_t60": folds6,
                   "oos_legs": int(len(oosL)), "oos_fade_close": int(len(oosF)), "oos_fade_t60": int(len(oos6)), "slices": slices},
        "stageB": {"n_tests": n_tests, "status_counts": status_counts, "promoted": promoted, "candidates": results,
                   "forward_start": str(fwd_start.date())},
        "stageC": {"mc_trials_total": int(trials_total), "mc_trials_target": int(target), "dummy_trials": 0, "sets": mc_rows},
        "gate": GATE, "notes": notes, "runtime_sec": round(time.time() - T0, 1),
    }
    b9.jdump(rep, os.path.join(args.out_dir, "batch12_nonfav_no_value_report.json"))
    write_md(rep, os.path.join(args.out_dir, "batch12_nonfav_no_value_report.md"))
    with open(os.path.join(args.out_dir, "batch12.done"), "w") as f:
        f.write("ok\n")
    log("DONE", status_counts, "mc", trials_total)

def fmt(x, nd=4):
    if x is None: return "-"
    if isinstance(x, (bool, np.bool_)): return str(bool(x))
    if isinstance(x, (int, np.integer)): return str(int(x))
    try:
        if not np.isfinite(x): return "-"
        return f"{x:.{nd}f}"
    except Exception:
        return str(x)

def write_md(rep, path):
    L = []
    A = L.append
    A(f"# Runpod GPU Batch 12 ({rep['version']}): Non-Favorite Value (20c-79c), NO-Side Prop Fades & Sharp-Discrepancy Single / 2-3 Leg Portfolio")
    A("")
    A(f"Generated {rep['generated_local']} (machine clock). Script SHA-256 `{rep['script_sha256']}`. Research / paper only. Runtime {rep['runtime_sec']}s. Device: {rep['env'].get('gpu_name')} ({rep['env'].get('device_used')}).")
    A("")
    la = rep["holdout"]["leg_audit"]
    A("## Holdout and inputs")
    A(f"- Leg dates {la.get('date_min')} to {la.get('date_max')} (cutoff 2026-12-27, asserted). Unique graded legs {la.get('unique_graded_legs')}, with recorded price {la.get('unique_graded_legs_with_recorded_price')}, filled from snapshot close ask {la.get('unpriced_legs_filled_from_snapshot_close_ask')}, dropped without real price {la.get('legs_without_any_real_price_dropped')}.")
    A(f"- Rows dropped on/after cutoff: {la.get('rows_on_or_after_cutoff_dropped')}; non-core dropped: {la.get('rows_noncore_dropped')}; conflicting outcomes: {la.get('legs_with_conflicting_outcomes')}.")
    sa = rep["holdout"]["snapshot_audit"]
    A(f"- Snapshots: {sa.get('snapshot_rows')} rows, tickers {sa.get('tickers')}, dates {sa.get('ticker_date_min')} to {sa.get('ticker_date_max')}, max |no_ask - (1 - yes_bid)| = {sa.get('max_abs_no_ask_minus_1_minus_yes_bid')}.")
    A(f"- Ask sources: {json.dumps(rep['universe']['ask_sources'])}")
    A(f"- Recorded vs snapshot close ask check: {json.dumps(la.get('recorded_vs_snapshot_close_ask_check'))}")
    A("")
    A("## Universe partitions")
    A("| partition | n | n ex-NCAAB | hit rate | mean ask | EV after fee | sharp matched | by sport |")
    A("|---|---|---|---|---|---|---|---|")
    for k, v in rep["universe"]["partitions"].items():
        A(f"| {k} | {v['n']} | {v['n_main_ex_ncaab']} | {fmt(v['hit_rate'])} | {fmt(v['mean_ask'])} | {fmt(v['ev_after_fee'])} | {v['sharp_matched']} | {json.dumps(v['by_sport'])} |")
    A("")
    cv = rep["universe"]["no_fade_coverage"]
    A("## Real-quote NO-fade coverage")
    A(f"- Graded tickers {cv['graded_tickers']}; with snapshot {cv['graded_tickers_with_snapshot']}; valid close no_ask {cv['graded_tickers_with_valid_close_no_ask']} ({fmt(cv['coverage_close_no_ask'])}); valid T-60 no_ask {cv['graded_tickers_with_valid_t60_no_ask']}.")
    A(f"- By sport: {json.dumps(cv['by_sport'])}")
    A(f"- {cv['note']}")
    sc = rep["universe"]["sharp_coverage"]
    A(f"- Sharp matched legs {sc['legs_sharp_matched']} / {sc['legs']}; fade close matched {sc['fade_close_sharp_matched']} / {sc['fade_close']}; fade t60 matched {sc['fade_t60_sharp_matched']} / {sc['fade_t60']}. Books: {json.dumps(sc['books'])}")
    A("")
    A("## Stage A: walk-forward OOS scores (Brier / logloss)")
    A("| slice | n | hit | ask | EV | Brier ask | Brier ens | Brier xgb | Brier cat | Brier torch | n sharp | Brier sharp (matched) | Brier ask (matched) | Brier ens (matched) |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for s in rep["stageA"]["slices"]:
        if s.get("n", 0) == 0:
            A(f"| {s['slice']} | 0 | | | | | | | | | | | | |"); continue
        A(f"| {s['slice']} | {s['n']} | {fmt(s['hit_rate'])} | {fmt(s['mean_ask'])} | {fmt(s['realized_ev_after_fee'])} | {fmt(s.get('brier_p_ask'))} | {fmt(s.get('brier_p_ens'))} | {fmt(s.get('brier_p_xgb_cuda'))} | {fmt(s.get('brier_p_cat_gpu'))} | {fmt(s.get('brier_p_torch_resid'))} | {s.get('n_sharp_matched')} | {fmt(s.get('matched_brier_sharp_novig'))} | {fmt(s.get('matched_brier_p_ask'))} | {fmt(s.get('matched_brier_p_ens'))} |")
    A("")
    A("## Stage B: predeclared candidates")
    sb = rep["stageB"]
    A(f"Tests: {sb['n_tests']}. Status: {json.dumps(sb['status_counts'])}. Forward start {sb['forward_start']}. Promoted: {', '.join(sb['promoted']) if sb['promoted'] else 'none'}.")
    A("")
    A("| candidate | type | status | WF n | WF EV | WF t | Fwd n | Fwd W/L | Fwd EV | Fwd t | Bonf p | BH q |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    order = {"PROMOTE": 0, "PAPER": 1, "REJECT": 2}
    for r in sorted(sb["candidates"], key=lambda r: (order[r["status"]], -(r["forward"].get("ev_per_contract") or -9))):
        w, f = r["wf"], r["forward"]
        A(f"| {r['candidate']} | {r['type']} | {r['status']} | {w.get('n', 0)} | {fmt(w.get('ev_per_contract'))} | {fmt(w.get('min_clustered_t'), 2)} | {f.get('n', 0)} | {f.get('wins', 0)}/{f.get('losses', 0)} | {fmt(f.get('ev_per_contract'))} | {fmt(f.get('min_clustered_t'), 2)} | {fmt(r['bonferroni_p'])} | {fmt(r['bh_q'])} |")
    A("")
    A("Combo EV is per $1 staked; single/fade EV is per contract. Combo prices are approximate (product of real leg asks).")
    A("")
    A("## Stage C: CUDA Monte Carlo bankroll (date-cluster bootstrap of real graded bets)")
    st = rep["stageC"]
    A(f"Trials total {st['mc_trials_total']} (target {st['mc_trials_target']}, dummy {st['dummy_trials']}).")
    A("")
    A("| candidate | bets | trials | flat median ROI | flat P(profit) | flat median maxDD | 1/4 Kelly median ROI | 1/4 Kelly P(profit) | 1/8 Kelly median ROI | 1/8 Kelly P(profit) | realized clustered t |")
    A("|---|---|---|---|---|---|---|---|---|---|---|")
    for m in st["sets"]:
        fl = m.get("flat", {}); qk = m.get("quarter_kelly", {}); ek = m.get("eighth_kelly", {})
        A(f"| {m['candidate']} | {m['n_bets']} | {m['trials']} | {fmt(fl.get('median_roi'))} | {fmt(fl.get('p_profit'), 3)} | {fmt(fl.get('median_max_drawdown'))} | {fmt(qk.get('median_roi'))} | {fmt(qk.get('p_profit'), 3)} | {fmt(ek.get('median_roi'))} | {fmt(ek.get('p_profit'), 3)} | {fmt(m.get('realized_min_clustered_t'), 2)} |")
    A("")
    A("## Gate")
    A("```"); A(json.dumps(rep["gate"], indent=1)); A("```")
    A("")
    A("## Notes")
    for n in rep["notes"]:
        A(f"- {n}")
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")

if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        print(traceback.format_exc(), flush=True)
        sys.exit(1)

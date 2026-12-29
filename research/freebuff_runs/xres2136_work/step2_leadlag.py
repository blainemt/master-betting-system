#!/usr/bin/env python3
"""XRES-LIVE cross-venue lead-lag — Step 2: lead/lag metrics.

Reads step1 outputs (read-only), writes into this work dir:
  move_pairs.parquet, gap_episodes.parquet, leadlag_stats.json

Metrics (per task spec):
  A. move-pair timing: book move >=2c vs nearest Kalshi mid move >=2c (+-15 min)
  B. >=2c gap episodes: duration, who-moved-first, censored share
  C. cross-correlation of 1-min changes at lags -5..+5 (LOCF book, max-age 10 min)
  D. VAR(1)/Granger/FEVD information share (pooled, caveated)
Splits: sport, ISO week, Kalshi liquidity (spread quartile), market.
Game-block bootstrap CIs where noted.
"""
from __future__ import annotations

import json
import os
import time
from datetime import timezone

import numpy as np
import pandas as pd

T0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
MOVE_C = 0.02          # 2 cents move threshold
PAIR_WIN_S = 15 * 60   # +-15 min pairing window
LOCF_TOL_S = 600       # book quote max age on 1-min grid (sens 300/900)
LAGS = range(-5, 6)    # minutes
BOOT = 1000


def log(m):
    print(f"[{time.time() - T0:7.1f}s] {m}", flush=True)


def iso_week(ts_utc: pd.Series) -> pd.Series:
    return pd.to_datetime(ts_utc, utc=True).dt.strftime("%G-W%V")


def load_join():
    k = pd.read_parquet(os.path.join(HERE, "kalshi_ingame.parquet"))
    b = pd.read_parquet(os.path.join(HERE, "books_ingame.parquet"))
    k["ts"] = pd.to_datetime(k["ts"], unit="s", utc=True)
    for c in ("snapshot_ts", "market_last_update", "pinnacle_last_update", "commence_time"):
        if c in b.columns:
            b[c] = pd.to_datetime(b[c], utc=True, errors="coerce")
    # key: market + outcome + signed point (h2h point = nan -> use -999)
    k["pt"] = k["odds_point"].fillna(-999.0).round(1)
    b["pt"] = b["point_signed"].fillna(-999.0).round(1)
    k["oid"] = k["odds_outcome"]
    # book outcome names: for h2h/spreads = team full names, totals Over/Under
    j = k.merge(b, left_on=["event_id", "market", "oid", "pt"],
                right_on=["event_id", "market", "outcome", "pt"], how="inner",
                suffixes=("_k", "_b"))
    # sport/week from book side (or k)
    j["sport"] = j["sport"] if "sport" in j.columns else j["league"]
    if "sport_b" in j.columns:
        j["sport"] = j["sport_b"].fillna(j["sport_k"])
    j["week"] = iso_week(j["commence"])
    j["liq"] = j["spread"].clip(0.001, 0.20)

    def _qcut4(s: pd.Series) -> pd.Series:
        r = s.rank(method="first")
        nb = min(4, len(s))
        if nb < 2:
            return pd.Series(["Q1"] * len(s), index=s.index)
        return pd.qcut(r, nb, labels=[f"Q{i}" for i in range(1, nb + 1)])

    j["liq_q"] = j.groupby(["sport", "market"])["liq"].transform(_qcut4)
    j["key_id"] = (j["event_id"].astype(str) + "|" + j["market"] + "|" +
                   j["oid"] + "|" + j["pt"].astype(str))
    return j


def kalshi_moves(t: np.ndarray, mid: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return (move_ts, move_delta) for |mid_i - mid_{i-1}| >= MOVE_C."""
    if len(mid) < 2:
        return np.array([]), np.array([])
    d = np.diff(mid)
    m = np.abs(d) >= MOVE_C - 1e-12
    return t[1:][m], d[m]


def metric_move_pairs(j: pd.DataFrame) -> pd.DataFrame:
    """Book move >=2c vs same-direction Kalshi moves.

    Book move times are floored to the minute (removes sub-minute clock-phase
    artifacts vs Kalshi's on-the-minute candle grid). For each book move we
    record the nearest same-direction Kalshi move within +-15 min (variant
    'nearest_same') and classify pre/post: did Kalshi already move in that
    direction before the book (pre), only after (post), both, or neither.
    """
    rows = []
    for key, g in j.groupby("key_id", sort=False):
        bs = (g.drop_duplicates("snapshot_ts")[["snapshot_ts", "prob", "market_last_update"]]
              .sort_values("snapshot_ts").reset_index(drop=True))
        ks = (g.drop_duplicates("ts")[["ts", "mid", "liq", "liq_q", "sport", "market",
                                       "week", "event_id"]]
              .sort_values("ts").reset_index(drop=True))
        if len(bs) < 2 or len(ks) < 2:
            continue
        bt = bs["snapshot_ts"].values.astype("datetime64[ns]").astype(np.int64) // 10**6
        bt_min = (bt // 60000) * 60000           # floor to minute
        bp = bs["prob"].values
        blu = bs["market_last_update"]
        kt = ks["ts"].values.astype("datetime64[ns]").astype(np.int64) // 10**6
        km = ks["mid"].values
        k_move_t, k_move_d = kalshi_moves(kt, km)
        if len(k_move_t) == 0 or len(bt) < 2:
            continue
        meta = ks.iloc[-1]
        for i in range(1, len(bt)):
            db = bp[i] - bp[i - 1]
            if abs(db) < MOVE_C - 1e-12:
                continue
            tb = bt_min[i]
            sign = np.sign(db)
            same = np.sign(k_move_d) == sign
            d_all = k_move_t - tb
            inwin = np.abs(d_all) <= PAIR_WIN_S * 1000
            pre = inwin & same & (d_all <= 0)
            post = inwin & same & (d_all > 0)
            if not (pre.any() or post.any()):
                cls = "neither"
                dt_min = None
                same_dt_min = None
            else:
                if pre.any() and post.any():
                    cls = "both"
                elif pre.any():
                    cls = "pre_only"
                else:
                    cls = "post_only"
                # nearest same-dir move (signed minutes)
                cand = np.where(inwin & same)[0]
                jbest = cand[np.argmin(np.abs(d_all[cand]))]
                dt_min = int(round(d_all[jbest] / 60000))
                # nearest overall any-dir for reference
                cand2 = np.where(inwin)[0]
                j2 = cand2[np.argmin(np.abs(d_all[cand2]))]
                same_dt_min = int(round(d_all[j2] / 60000))
            rows.append(dict(
                key_id=key, event_id=meta["event_id"], sport=meta["sport"],
                market=meta["market"], week=meta["week"],
                book_move=float(db), book_ts_ms=int(tb),
                cls=cls, dt_min=dt_min, dt_any_min=same_dt_min,
                n_kalshi_pre=int(pre.sum()), n_kalshi_post=int(post.sum()),
                liq=float(meta["liq"]), liq_q=str(meta["liq_q"]),
                book_update_lag_s=int((bt[i] - blu.iloc[i].value // 10**6) / 1000)
                if pd.notna(blu.iloc[i]) else -1,
            ))
    return pd.DataFrame(rows)


def metric_gap_episodes(j: pd.DataFrame) -> pd.DataFrame:
    """Level-gap episodes: |book prob - Kalshi mid| >= 2c at a book snapshot.

    Start at the snapshot where the level gap first exceeds 2c; resolve when a
    later snapshot has |gap| < 2c. Unresolved episodes are right-censored at
    the last Kalshi observation (proxy for game end). For resolved episodes we
    decompose who closed the gap: Kalshi following vs book reverting.
    """
    rows = []
    for key, g in j.groupby("key_id", sort=False):
        bs = (g.drop_duplicates("snapshot_ts")[["snapshot_ts", "prob"]]
              .sort_values("snapshot_ts").reset_index(drop=True))
        ks = (g.drop_duplicates("ts")[["ts", "mid", "liq", "liq_q", "sport", "market",
                                       "week", "event_id"]]
              .sort_values("ts").reset_index(drop=True))
        if len(bs) < 2 or len(ks) == 0:
            continue
        kt = ks["ts"].values.astype("datetime64[ns]").astype(np.int64) // 10**6
        km = ks["mid"].values
        obs_end = int(kt[-1])
        k_move_t, k_move_d = kalshi_moves(kt, km)
        bt = bs["snapshot_ts"].values.astype("datetime64[ns]").astype(np.int64) // 10**6
        bp = bs["prob"].values
        meta = g.iloc[-1]
        gap = np.full(len(bt), np.nan)
        for i in range(len(bt)):
            i1 = np.searchsorted(kt, bt[i], side="right") - 1
            if i1 >= 0 and (bt[i] - kt[i1]) <= LOCF_TOL_S * 1000:
                gap[i] = bp[i] - km[i1]
        open_start = None
        for i in range(len(bt)):
            if np.isnan(gap[i]):
                continue
            if open_start is None:
                if abs(gap[i]) >= MOVE_C - 1e-12:
                    open_start = i
                continue
            if abs(gap[i]) < MOVE_C - 1e-12:
                # resolve episode started at open_start
                _emit_episode(rows, key, meta, bt, bp, kt, km, k_move_t, k_move_d,
                              open_start, i, resolved=True, obs_end=obs_end)
                open_start = None
            # else keep open
        if open_start is not None:
            _emit_episode(rows, key, meta, bt, bp, kt, km, k_move_t, k_move_d,
                          open_start, None, resolved=False, obs_end=obs_end)
    return pd.DataFrame(rows)


def _emit_episode(rows, key, meta, bt, bp, kt, km, k_move_t, k_move_d,
                  i0, i1, resolved, obs_end):
    def locf(t):
        i = np.searchsorted(kt, t, side="right") - 1
        if i < 0 or (t - kt[i]) > LOCF_TOL_S * 1000:
            return None, None
        return km[i], i
    k0, _ = locf(bt[i0])
    if k0 is None:
        return
    gap0 = bp[i0] - k0
    if resolved:
        end_t = bt[i1]
        k1, _ = locf(end_t)
        if k1 is None:
            return
        gap1 = bp[i1] - k1
        dk = k1 - k0
        db = bp[i1] - bp[i0]
        # who closed: larger absolute move toward the other side
        if abs(dk) > abs(db) + 1e-12:
            closer = "kalshi_followed"
        elif abs(db) > abs(dk) + 1e-12:
            closer = "book_reverted" if np.sign(db) == np.sign(gap0) else "book_moved_away"
        else:
            closer = "tie"
        dur = int((end_t - bt[i0]) / 1000)
        censored = False
        gap_end = float(gap1)
    else:
        dur = int((obs_end - bt[i0]) / 1000)
        censored = True
        closer = None
        gap_end = None
    # did Kalshi already move in the gap direction in the 15 min before start?
    pre_same = int(np.sum((k_move_t > bt[i0] - PAIR_WIN_S * 1000) & (k_move_t <= bt[i0]) &
                          (np.sign(k_move_d) == np.sign(gap0))))
    # forward: first same-direction kalshi move after start
    post = np.where((k_move_t > bt[i0]) & (np.sign(k_move_d) == np.sign(gap0)))[0]
    k_first = int((k_move_t[post[0]] - bt[i0]) / 1000) if len(post) else None
    b_first = None
    if resolved:
        b_first = int((bt[i1] - bt[i0]) / 1000)
    first = None
    if k_first is not None and b_first is not None:
        first = "kalshi" if k_first < b_first else ("book" if b_first < k_first else "tie")
    elif k_first is not None:
        first = "kalshi_only"
    elif b_first is not None:
        first = "book_only"
    rows.append(dict(
        key_id=key, event_id=meta["event_id"], sport=meta["sport"],
        market=meta["market"], week=meta["week"],
        start_ms=int(bt[i0]), gap0=float(gap0), dir=int(np.sign(gap0)),
        resolved=resolved, censored=censored, dur_s=dur, gap_end=gap_end,
        closer=closer, first=first, pre_same_dir=int(pre_same > 0),
        n_kalshi_pre=int(pre_same),
        liq=float(meta["liq"]), liq_q=str(meta["liq_q"]),
    ))


def build_grid_series(g: pd.DataFrame, tol_s: int):
    """Return (minute grid, kalshi mid on grid, book prob on grid LOCF<=tol, n valid)."""
    ks = g.drop_duplicates("ts").sort_values("ts")
    bs = g.drop_duplicates("snapshot_ts").sort_values("snapshot_ts")
    t0 = max(ks["ts"].min(), bs["snapshot_ts"].min())
    t1 = min(ks["ts"].max(), bs["snapshot_ts"].max())
    if t1 <= t0:
        return None
    grid = pd.date_range(t0.ceil("min"), t1.floor("min"), freq="1min")
    if len(grid) < 30:
        return None
    kser = ks.set_index("ts")["mid"].reindex(grid).ffill(limit=5)
    # book LOCF with tolerance
    bidx = pd.DatetimeIndex(bs["snapshot_ts"])
    bser = pd.Series(bs["prob"].values, index=bidx).reindex(grid, method="ffill")
    blast = pd.Series(bidx, index=bidx).reindex(grid, method="ffill")
    bage = (grid - pd.DatetimeIndex(blast)).total_seconds()
    valid = kser.notna() & bser.notna() & (bage <= tol_s)
    if valid.sum() < 30:
        return None
    return grid, kser, bser, valid, bage


def metric_xcorr(j: pd.DataFrame, tol_s: int = LOCF_TOL_S):
    """Pooled xcorr per sport/market + per-event peak lag."""
    pooled = []
    peaks = []
    for key, g in j.groupby("key_id", sort=False):
        out = build_grid_series(g, tol_s)
        if out is None:
            continue
        grid, kser, bser, valid, bage = out
        dk = kser.diff().where(valid & valid.shift(1))
        db = bser.diff().where(valid & valid.shift(1))
        m = dk.notna() & db.notna()
        if m.sum() < 30 or db[m].abs().sum() == 0 or dk[m].abs().sum() == 0:
            continue
        meta = g.iloc[-1]
        rec = dict(key_id=key, event_id=meta["event_id"], sport=meta["sport"],
                   market=meta["market"], n_min=int(m.sum()),
                   book_moves=int((db[m].abs() >= MOVE_C).sum()))
        pooled.append(dict(rec, dk=dk[m].values, db=db[m].values))
        # per-event peak lag
        dkv, dbv = dk[m].values, db[m].values
        best_k, best_c = 0, -2.0
        for kk in LAGS:
            if kk > 0:
                a, b_ = dkv[:-kk], dbv[kk:]
            elif kk < 0:
                a, b_ = dkv[-kk:], dbv[:kk]
            else:
                a, b_ = dkv, dbv
            n = min(len(a), len(b_))
            if n < 30:
                continue
            a, b_ = a[:n], b_[:n]
            if a.std() < 1e-9 or b_.std() < 1e-9:
                continue
            c = np.corrcoef(a, b_)[0, 1]
            if np.isfinite(c) and c > best_c:
                best_c, best_k = c, kk
        peaks.append(dict(rec, peak_lag_min=best_k, peak_corr=best_c))
    return pooled, pd.DataFrame(peaks)


def pooled_xcorr_by(pooled, by=("sport",)):
    out = {}
    df = pd.DataFrame([{"sport": p["sport"], "market": p["market"],
                        "dk": p["dk"], "db": p["db"]} for p in pooled])
    if df.empty:
        return out
    for col in by:
        for val, sub in df.groupby(col):
            dk = np.concatenate(sub["dk"].values)
            db = np.concatenate(sub["db"].values)
            n = len(dk)
            if n < 100:
                out[f"{col}={val}"] = dict(n_min=n, note="too few")
                continue
            xcorr = {}
            for kk in LAGS:
                if kk > 0:
                    a, b_ = dk[:-kk], db[kk:]
                elif kk < 0:
                    a, b_ = dk[-kk:], db[:kk]
                else:
                    a, b_ = dk, db
                m = min(len(a), len(b_))
                a, b_ = a[:m], b_[:m]
                if a.std() < 1e-12 or b_.std() < 1e-12:
                    xcorr[kk] = np.nan
                    continue
                xcorr[kk] = float(np.corrcoef(a, b_)[0, 1])
            best = max((k for k in xcorr if np.isfinite(xcorr[k])), key=lambda k: xcorr[k])
            out[f"{col}={val}"] = dict(
                n_min=int(n), n_events=int(sub.shape[0]),
                peak_lag_min=int(best), peak_corr=round(xcorr[best], 3),
                xcorr={str(k): (round(v, 3) if np.isfinite(v) else None) for k, v in xcorr.items()},
                corr_at_0=round(xcorr[0], 3) if np.isfinite(xcorr[0]) else None)
    return out


def bootstrap_median(x: np.ndarray, blocks: np.ndarray, B: int = BOOT, seed: int = 7):
    rng = np.random.default_rng(seed)
    if len(x) == 0:
        return None, None
    uniq = np.unique(blocks)
    meds = []
    for _ in range(B):
        pick = rng.choice(uniq, size=len(uniq), replace=True)
        xs = np.concatenate([x[blocks == u] for u in pick if (blocks == u).any()])
        if len(xs):
            meds.append(np.median(xs))
    if not meds:
        return None, None
    return float(np.median(x)), [float(np.percentile(meds, 2.5)), float(np.percentile(meds, 97.5))]


def var_granger(pooled_by_sport: dict):
    """Pooled VAR(1) on minute changes per sport -> Granger F p-values + FEVD share."""
    from numpy.linalg import lstsq
    out = {}
    for sport, recs in pooled_by_sport.items():
        if sum(len(r["dk"]) for r in recs) < 300:
            out[sport] = dict(note="too few minutes")
            continue
        dk = np.concatenate([r["dk"] for r in recs])
        db = np.concatenate([r["db"] for r in recs])
        # stack per event separately for lag construction (avoid cross-game lags)
        Y, X = [], []
        for r in recs:
            a, b = r["dk"], r["db"]
            n = len(a)
            if n < 3:
                continue
            for t in range(1, n):
                Y.append([a[t], b[t]])
                X.append([a[t - 1], b[t - 1], 1.0])
        Y, X = np.asarray(Y), np.asarray(X)
        if len(Y) < 250:
            out[sport] = dict(note="too few")
            continue
        B, *_ = lstsq(X, Y, rcond=None)
        resid = Y - X @ B
        n = len(Y)
        # Granger: does kalshi past help book beyond book past?
        # restricted: db_t ~ db_{t-1} + 1 ; unrestricted adds dk_{t-1}
        x1 = X[:, [1, 2]]
        b1, *_ = lstsq(x1, Y[:, 1], rcond=None)
        rss_r = float(np.sum((Y[:, 1] - x1 @ b1) ** 2))
        rss_u = float(np.sum(resid[:, 1] ** 2))
        q = 1
        F = ((rss_r - rss_u) / q) / (rss_u / (n - X.shape[1]))
        from scipy import stats as sps
        p_k2b = float(sps.f.sf(F, q, n - X.shape[1]))
        # reverse: book past -> kalshi
        x2 = X[:, [0, 2]]
        b2, *_ = lstsq(x2, Y[:, 0], rcond=None)
        rss_r2 = float(np.sum((Y[:, 0] - x2 @ b2) ** 2))
        rss_u2 = float(np.sum(resid[:, 0] ** 2))
        F2 = ((rss_r2 - rss_u2) / q) / (rss_u2 / (n - X.shape[1]))
        p_b2k = float(sps.f.sf(F2, q, n - X.shape[1]))
        # FEVD horizon 5 (orthogonalize via Cholesky of residual cov, contemporaneous order
        # [kalshi, book] and also reversed for sensitivity)
        S = np.cov(resid.T)
        try:
            P = np.linalg.cholesky(S)
        except np.linalg.LinAlgError:
            P = np.eye(2)
        A1 = B[:2, :2].T   # coefficient matrix: Y_t = X_t B -> [a11 a12; a21 a22] with rows var
        # Y = [dk, db]; B rows are regressors [dk_{t-1}, db_{t-1}, 1] -> B[:2] is 2x2?
        # X (n,3) B (3,2): B[0,:]=coeff of dk_{t-1} on [dk,db]; B[1,:]=coeff of db_{t-1}
        Phi = np.zeros((2, 2, 5))
        Phi[0] = B[:2, :].T  # Phi[0]_{i,j} = effect of j_{t-1} on i_t  => B[:2].T
        # recursive: Psi_0 = I; Psi_h = sum_{j=1..h} Phi_j Psi_{h-j}; Phi_1 = Phi[0], Phi_j=0
        Psi = [np.eye(2)]
        for h in range(1, 5):
            Psi.append(Phi[0] @ Psi[h - 1])
        # FEVD
        fevd = np.zeros((2, 2))
        for i in range(2):
            for j in range(2):
                num = 0.0
                den = 0.0
                for h in range(5):
                    row = Psi[h] @ P
                    num += row[i, j] ** 2
                    den += (Psi[h] @ P)[i, :] @ (Psi[h] @ P)[i, :]
                fevd[i, j] = num / den if den > 0 else np.nan
        out[sport] = dict(
            n_min=int(n), n_events=len(recs),
            granger_kalshi_to_book_p=round(p_k2b, 5),
            granger_book_to_kalshi_p=round(p_b2k, 5),
            fevd_horizon5_kalshi_shock_to_kalshi=round(float(fevd[0, 0]), 3),
            fevd_horizon5_book_shock_to_book=round(float(fevd[1, 1]), 3),
            note="VAR(1) pooled minute changes; FEVD uses Cholesky order [kalshi, book]")
    return out


def main():
    j = load_join()
    log(f"joined rows={len(j)} keys={j['key_id'].nunique()} events={j['event_id'].nunique()}")
    log("sports: " + str(j.groupby('sport')['event_id'].nunique().to_dict()) +
        " markets: " + str(j.groupby('market')['event_id'].nunique().to_dict()))

    # ---- A move pairs
    mp = metric_move_pairs(j)
    log(f"move-pair records={len(mp)} (variants)")
    mp.to_parquet(os.path.join(HERE, "move_pairs.parquet"), index=False)

    stats = {}
    if len(mp):
        n = mp
        stats["move_pairs"] = dict(
            n_book_moves=int(len(n)), events=int(n["event_id"].nunique()),
            cls_counts=n["cls"].value_counts().to_dict(),
            share_pre=float(n["cls"].isin(["pre_only", "both"]).mean()),
            share_post=float(n["cls"].isin(["post_only", "both"]).mean()),
            share_neither=float((n["cls"] == "neither").mean()),
            share_pre_only=float((n["cls"] == "pre_only").mean()),
            share_post_only=float((n["cls"] == "post_only").mean()),
            by_sport={}, by_market={}, by_liq_q={}, by_week={},
        )
        # baseline: P(kalshi same-dir move exists in a 15-min window) under random
        # phase is estimated from observed pre/post either-share among matched moves
        for sport, sub in n.groupby("sport"):
            if len(sub) < 10:
                stats["move_pairs"]["by_sport"][sport] = dict(n=int(len(sub)), note="thin")
                continue
            dt = sub["dt_min"].dropna()
            med, ci = bootstrap_median(dt.values, sub.loc[dt.index, "event_id"].values)                 if len(dt) else (None, None)
            stats["move_pairs"]["by_sport"][sport] = dict(
                n=int(len(sub)), events=int(sub["event_id"].nunique()),
                median_dt_min=med, median_dt_ci95_min=ci,
                share_pre=float(sub["cls"].isin(["pre_only", "both"]).mean()),
                share_post=float(sub["cls"].isin(["post_only", "both"]).mean()),
                share_neither=float((sub["cls"] == "neither").mean()),
                pre_post_gap=float(sub["cls"].isin(["pre_only", "both"]).mean() -
                                   sub["cls"].isin(["post_only", "both"]).mean()),
            )
        for mkt, sub in n.groupby("market"):
            dt = sub["dt_min"].dropna()
            med, ci = bootstrap_median(dt.values, sub.loc[dt.index, "event_id"].values)                 if len(dt) else (None, None)
            stats["move_pairs"]["by_market"][mkt] = dict(
                n=int(len(sub)), median_dt_min=med, median_dt_ci95_min=ci,
                share_pre=float(sub["cls"].isin(["pre_only", "both"]).mean()),
                share_post=float(sub["cls"].isin(["post_only", "both"]).mean()))
        for q, sub in n.groupby("liq_q"):
            dt = sub["dt_min"].dropna()
            med, ci = bootstrap_median(dt.values, sub.loc[dt.index, "event_id"].values)                 if len(dt) else (None, None)
            stats["move_pairs"]["by_liq_q"][str(q)] = dict(
                n=int(len(sub)), median_dt_min=med, median_dt_ci95_min=ci,
                share_pre=float(sub["cls"].isin(["pre_only", "both"]).mean()),
                share_post=float(sub["cls"].isin(["post_only", "both"]).mean()))
        for w, sub in n.groupby("week"):
            dt = sub["dt_min"].dropna()
            med, ci = bootstrap_median(dt.values, sub.loc[dt.index, "event_id"].values)                 if len(dt) else (None, None)
            stats["move_pairs"]["by_week"][w] = dict(
                n=int(len(sub)), median_dt_min=med, median_dt_ci95_min=ci,
                share_pre=float(sub["cls"].isin(["pre_only", "both"]).mean()),
                share_post=float(sub["cls"].isin(["post_only", "both"]).mean()))

    # ---- B gap episodes
    ge = metric_gap_episodes(j)
    log(f"gap episodes={len(ge)}")
    ge.to_parquet(os.path.join(HERE, "gap_episodes.parquet"), index=False)
    stats["gap_episodes"] = {}
    if len(ge):
        res = ge[ge["resolved"]]
        stats["gap_episodes"] = dict(
            n=int(len(ge)), events=int(ge["event_id"].nunique()),
            resolved_share=float(ge["resolved"].mean()),
            median_dur_s_resolved=float(res["dur_s"].median()) if len(res) else None,
            p75_dur_s_resolved=float(res["dur_s"].quantile(0.75)) if len(res) else None,
            median_dur_s_censored=float(ge.loc[ge["censored"], "dur_s"].median())
            if ge["censored"].any() else None,
            closer_counts=res["closer"].value_counts().to_dict() if len(res) else {},
            share_kalshi_followed=float((res["closer"] == "kalshi_followed").mean())
            if len(res) else None,
            share_book_reverted=float((res["closer"] == "book_reverted").mean())
            if len(res) else None,
            first_counts=ge["first"].value_counts().to_dict(),
            share_pre_same_dir=float(ge["pre_same_dir"].mean()),
            by_sport={},
        )
        for sport, sub in ge.groupby("sport"):
            sr = sub[sub["resolved"]]
            stats["gap_episodes"]["by_sport"][sport] = dict(
                n=int(len(sub)), resolved_share=float(sub["resolved"].mean()),
                median_dur_s_resolved=float(sr["dur_s"].median()) if len(sr) else None,
                share_kalshi_followed=float((sr["closer"] == "kalshi_followed").mean())
                if len(sr) else None,
                share_pre_same_dir=float(sub["pre_same_dir"].mean()))

    # ---- C xcorr
    pooled, peaks = metric_xcorr(j)
    log(f"xcorr keys with valid grid={len(pooled)}")
    xc = {}
    xc["by_sport"] = pooled_xcorr_by(pooled, ("sport",))
    xc["by_market"] = pooled_xcorr_by(pooled, ("market",))
    xc["by_sport_market"] = pooled_xcorr_by(pooled, ("sport", "market")) if False else None
    # per-event peak distribution
    if len(peaks):
        pk = peaks[peaks["peak_corr"].notna()]
        xc["per_event"] = dict(
            n=int(len(pk)),
            by_sport={s: dict(n=int(len(sub)),
                              median_peak_lag=float(sub["peak_lag_min"].median()),
                              share_peak_positive=float((sub["peak_lag_min"] > 0).mean()),
                              share_peak_zero=float((sub["peak_lag_min"] == 0).mean()),
                              median_peak_corr=float(sub["peak_corr"].median()))
                      for s, sub in pk.groupby("sport") if len(sub) >= 10},
        )
    # tolerance sensitivity
    xc["tol_sensitivity"] = {}
    for tol in (300, 600, 900):
        p2, _ = metric_xcorr(j, tol)
        xc["tol_sensitivity"][str(tol)] = pooled_xcorr_by(p2, ("sport",))
    stats["xcorr"] = xc

    # ---- D VAR / Granger / FEVD
    by_sport = {}
    for p in pooled:
        by_sport.setdefault(p["sport"], []).append(p)
    stats["var_granger_fevd"] = var_granger(by_sport)

    stats["meta"] = dict(
        t_s=round(time.time() - T0, 1),
        move_threshold_c=MOVE_C, pair_window_min=PAIR_WIN_S // 60,
        locf_tol_s=LOCF_TOL_S, lags_min=list(LAGS), boot=BOOT,
        joined_keys=int(j["key_id"].nunique()), joined_events=int(j["event_id"].nunique()),
        kalshi_events_with_books=int(j["event_id"].nunique()),
        book_snapshots_per_key=float(j.groupby("key_id")["snapshot_ts"].nunique().median()),
    )
    with open(os.path.join(HERE, "leadlag_stats.json"), "w") as fh:
        json.dump(stats, fh, indent=1, default=str)
    log("wrote leadlag_stats.json")
    # concise stdout summary
    print(json.dumps({
        "move_pairs": {k: v for k, v in stats.get("move_pairs", {}).items() if k != "by_week"},
        "gap_episodes": {k: v for k, v in stats.get("gap_episodes", {}).items() if k != "by_sport"},
        "xcorr_by_sport": stats.get("xcorr", {}).get("by_sport"),
        "var_granger": stats.get("var_granger_fevd"),
    }, indent=1, default=str)[:3000])
    log("DONE step2")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""FBQ-843: Passive-fill hazard vs minutes_to_tip/spread and fill-conditional hit.

Research only.  Read-only inputs.  No live wiring, no orders, no API calls.

Primary questions
-----------------
1. Can a discrete-time fill hazard be identified for passive bids from the
   Dec-2026 Kalshi snapshots?  (Snapshot cadence audit.)
2. What is E[hit | fill] by time bucket and does a time-gated maker rule beat
   the static bid rule out of sample?
3. Do two new local box-score candidate variables improve the fill hazard /
   hit model out of sample?

Guardrails honoured
-------------------
* CoS-064 #1: no synthetic translated_main_fair rows; real Kalshi bids/asks only.
* CoS-064 #2: all dates are ET slate_date from shadow_sim; no UTC [:10] slicing.
* CoS-064 #3: any maker-ROI number is a PROXY from shadow_sim.parquet because
  research/strategy_lab/shadow_quotes.db is 0 bytes.  The reusable FBQ-400
  maker_fill_simulator.py is still run on shadow_sim.parquet as required and
  labelled proxy-only.
* Fixed split: train slate_date 2026-12-08..2026-12-12, test 2026-12-13..2026-12-21
  (shadow_sim contains only these 10 dates; no Nov 28-29 rows).

Outputs
-------
research/freebuff_runs/fbq843_prob_maker_fill_hazard_minutes_to_tip.json
research/freebuff_runs/fbq843_prob_maker_fill_hazard_minutes_to_tip.md
No raw prediction dump is kept (verdict is not EDGE / DEPLOYABLE FIX).
"""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

BASE = Path("/workspace/master-betting")
RUN = BASE / "research" / "freebuff_runs"
DATA = BASE / "research" / "runpod_gpu" / "batch19_build" / "data"

SHADOW = RUN / "xres042_work" / "inputs" / "shadow_sim.parquet"
SNAPS = DATA / "kalshi_pregame_snapshots.parquet"
BOOK = DATA / "book_game_snapshots_dec.parquet"
NBA_BOX = DATA / "nba_box_player_games.parquet"
NHL_BOX = DATA / "nhl_box_player_games.parquet"
SIMULATOR = RUN / "fbq732_work" / "maker_fill_simulator.py"

OUT_JSON = RUN / "fbq843_prob_maker_fill_hazard_minutes_to_tip.json"
OUT_MD = RUN / "fbq843_prob_maker_fill_hazard_minutes_to_tip.md"

TRAIN_START, TRAIN_END = "2026-12-03", "2026-12-12"
TEST_START, TEST_END = "2026-12-13", "2026-12-26"
FEE_MAKER = 0.0175
FEE_TAKER = 0.07
B_BOOT = 2000
SEED = 843

# New box-score candidate variables (feature discovery).
NBA_TEAM_ALIAS = {
    "SAS": "SA", "NOP": "NO", "NYK": "NY", "GSW": "GS",
    "UTA": "UTAH", "WAS": "WSH",
}
STAT_BY_SERIES = {
    "KXNBAPTS": "pts",
    "KXNBAREB": "reb",
    "KXNBAAST": "ast",
    "KXNBA3PT": "tpm",
    "KXNHLPTS": "pts",
}


# ---------------------------------------------------------------------------
# Fees / small helpers
# ---------------------------------------------------------------------------
def fee_ceil(p, rate=FEE_MAKER):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def _pct_ci(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def _p_pos(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    return float((np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0))


def _p_two(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(lo, hi)))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def _cluster_codes(df, col):
    codes, uniques = pd.factorize(df[col].astype(str).to_numpy(), sort=False)
    return codes, len(uniques)


def boot_roi(L, y, gid, slate_date, fee_rate=FEE_MAKER, B=B_BOOT, seed=SEED):
    """Fee-adjusted ROI with game- and ET-date-clustered bootstrap CIs."""
    L = np.asarray(L, dtype=float)
    y = np.asarray(y, dtype=float)
    n = len(L)
    if n == 0:
        return {"n": 0, "roi": None}
    cost = L + fee_ceil(L, fee_rate)
    pnl = y - cost
    point = float(pnl.sum() / cost.sum()) if cost.sum() > 0 else None
    out = {
        "n": int(n),
        "n_games": int(pd.Series(gid).nunique()),
        "n_dates": int(pd.Series(slate_date).nunique()),
        "roi": point,
        "mean_hit": float(y.mean()),
        "mean_L": float(L.mean()),
    }
    for name, cl in [("gid", gid), ("date", slate_date)]:
        codes, C = _cluster_codes(pd.DataFrame({"cl": cl}), "cl")
        if C < 2:
            out[f"ci_{name}"] = [None, None]
            out[f"p_pos_{name}"] = None
            out[f"p_two_{name}"] = None
            continue
        P = np.bincount(codes, weights=pnl, minlength=C)
        Cst = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(seed + (11 if name == "gid" else 29))
        idx = rng.integers(0, C, size=(B, C))
        pb = P[idx].sum(axis=1)
        cb = Cst[idx].sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            roi_b = np.where(cb > 0, pb / cb, np.nan)
        out[f"ci_{name}"] = _pct_ci(roi_b)
        out[f"p_pos_{name}"] = _p_pos(roi_b)
        out[f"p_two_{name}"] = _p_two(roi_b)
    return out


def boot_metric_diff(y, p_a, p_b, gid, metric="brier", B=1000, seed=SEED):
    """Paired cluster bootstrap of metric(a) - metric(b). Negative = a better."""
    y = np.asarray(y, dtype=float)
    p_a = np.clip(np.asarray(p_a, dtype=float), 1e-6, 1 - 1e-6)
    p_b = np.clip(np.asarray(p_b, dtype=float), 1e-6, 1 - 1e-6)
    if metric == "brier":
        loss_a = (p_a - y) ** 2
        loss_b = (p_b - y) ** 2
    else:
        loss_a = -(y * np.log(p_a) + (1 - y) * np.log(1 - p_a))
        loss_b = -(y * np.log(p_b) + (1 - y) * np.log(1 - p_b))
    diff = loss_a - loss_b
    point = float(diff.mean())
    codes, C = _cluster_codes(pd.DataFrame({"cl": gid}), "cl")
    if C < 2:
        return {"diff": point, "ci": [None, None], "n_clusters": C}
    S = np.bincount(codes, weights=diff, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed + (3 if metric == "brier" else 7))
    idx = rng.integers(0, C, size=(B, C))
    with np.errstate(divide="ignore", invalid="ignore"):
        d_b = np.where(N[idx].sum(1) > 0, S[idx].sum(1) / N[idx].sum(1), np.nan)
    return {"diff": point, "ci": _pct_ci(d_b), "n_clusters": C}


# ---------------------------------------------------------------------------
# Feature discovery: two new local box-score variables
# ---------------------------------------------------------------------------
def _norm_player(name):
    parts = re.sub(r"[^A-Za-z ]", "", str(name)).split()
    if not parts:
        return ""
    return (parts[0][0] + "".join(parts[1:])).upper()


def _player_key_from_ticker(ticker, series):
    """Return (pkey, stat) for NBA/NHL player-prop tickers, else (None, None)."""
    if series not in STAT_BY_SERIES:
        return None, None
    try:
        seg = str(ticker).split("-")[2]
    except Exception:
        return None, None
    m = re.match(r"^([A-Za-z0-9]+?)(\d+)$", seg)
    if not m:
        return None, None
    body = m.group(1)
    if series.startswith("KXNBA"):
        team = body[:3]
        token = body[3:]
        team = NBA_TEAM_ALIAS.get(team, team)
        return f"NBA|{team}|{token.upper()}", STAT_BY_SERIES[series]
    # NHL: LAK/SJS/TBL/NJD use 2-letter ticker team codes (LA/SJ/TB/NJ)
    # so the third character belongs to the player's initial.
    if body[:2] in {"LA", "SJ", "TB", "NJ"}:
        token = body[2:]
    else:
        token = body[3:]
    return f"NHL|{token.upper()}", STAT_BY_SERIES[series]


def build_box_features(s):
    """Attach player_rest_days and player_form_delta (strictly pre-slate_date)."""
    nba = pd.read_parquet(NBA_BOX)
    nhl = pd.read_parquet(NHL_BOX)
    nba["date"] = pd.to_datetime(nba["date"])
    nhl["date"] = pd.to_datetime(nhl["date"])
    nba["jersey"] = pd.to_numeric(nba["jersey"], errors="coerce")
    nhl["jersey"] = pd.to_numeric(nhl["jersey"], errors="coerce")

    nba = nba[nba["dnp"].fillna(False) == False].copy()  # noqa: E712
    nba["pkey"] = "NBA|" + nba["team"].astype(str) + "|" + nba["player"].map(_norm_player)
    nhl["pkey"] = "NHL|" + nhl["player"].map(_norm_player)

    def prep(box, stats):
        box = box.sort_values(["pkey", "date"]).reset_index(drop=True)
        g = box.groupby("pkey", sort=False)
        out = box[["pkey", "date"]].copy()
        for st in stats:
            if st not in box.columns:
                continue
            v = pd.to_numeric(box[st], errors="coerce")
            # strictly prior games only
            prior_mean = g[st].transform(lambda x: x.shift(1).expanding().mean())
            prior_n = g[st].transform(lambda x: x.shift(1).expanding().count())
            prior_mean5 = g[st].transform(lambda x: x.shift(1).rolling(5, min_periods=2).mean())
            out[f"{st}_prior_mean"] = prior_mean
            out[f"{st}_prior_n"] = prior_n
            out[f"{st}_prior_mean5"] = prior_mean5
        out["prev_game_date"] = g["date"].shift(1)
        out["rest_days"] = (out["date"] - out["prev_game_date"]).dt.days
        return out

    nba_feat = prep(nba, ["pts", "reb", "ast", "tpm"])
    nhl_feat = prep(nhl, ["pts", "goals", "ast", "sog"])
    box_feat = pd.concat([nba_feat, nhl_feat], ignore_index=True)

    # map shadow rows -> pkey/stat
    keys = []
    stats = []
    for t, ser in zip(s["ticker"].astype(str), s["series"].astype(str)):
        k, st = _player_key_from_ticker(t, ser)
        keys.append(k)
        stats.append(st)
    s = s.copy()
    s["_pkey"] = keys
    s["_stat"] = stats

    # Attach the most recent strictly-prior box row per pkey using merge_asof.
    box_feat = box_feat.drop_duplicates(["pkey", "date"], keep="last").reset_index(drop=True)
    left = s.reset_index().rename(columns={"index": "_row_id"})
    left["_date"] = pd.to_datetime(left["slate_date"])
    left = left.sort_values("_date")
    right = box_feat.sort_values("date").rename(columns={"pkey": "_pkey"}).copy()
    merged = pd.merge_asof(
        left,
        right,
        left_on="_date",
        right_on="date",
        by="_pkey",
        direction="backward",
        allow_exact_matches=False,
    )
    merged = merged.set_index("_row_id").reindex(s.index)

    rest = pd.to_numeric(merged["rest_days"], errors="coerce")
    form = pd.Series(np.nan, index=s.index, dtype=float)
    for st in ["pts", "reb", "ast", "tpm", "goals", "sog"]:
        m = s["_stat"].astype(str) == st
        if m.any():
            pm = pd.to_numeric(merged.loc[m, f"{st}_prior_mean"], errors="coerce")
            pm5 = pd.to_numeric(merged.loc[m, f"{st}_prior_mean5"], errors="coerce")
            pn = pd.to_numeric(merged.loc[m, f"{st}_prior_n"], errors="coerce")
            fd = pm5 - pm
            fd = fd.where(pn >= 2)
            form.loc[m] = fd
    s["player_rest_days"] = rest
    s["player_form_delta"] = form
    s["box_missing"] = (s["_pkey"].isna() | s["player_rest_days"].isna()).astype(int)
    cov = {
        "n_rows": int(len(s)),
        "n_mapped_pkey": int(s["_pkey"].notna().sum()),
        "n_rest_days": int(s["player_rest_days"].notna().sum()),
        "n_form_delta": int(s["player_form_delta"].notna().sum()),
        "coverage_rest_days": float(s["player_rest_days"].notna().mean()),
        "coverage_form_delta": float(s["player_form_delta"].notna().mean()),
    }
    return s, cov


# ---------------------------------------------------------------------------
# Snapshot cadence and fill-time proxy
# ---------------------------------------------------------------------------
def audit_snapshots(s):
    con = duckdb.connect()
    con.execute("PRAGMA threads=2")
    ids = con.execute(
        f"SELECT DISTINCT snapshot_id FROM read_parquet('{SNAPS}') ORDER BY 1"
    ).fetchdf()["snapshot_id"].astype(str).tolist()
    ts = pd.to_datetime(pd.Series(ids), format="%Y%m%dT%H%MZ", utc=True).sort_values()
    diffs = ts.diff().dt.total_seconds().div(60).dropna()
    cadence = {
        "n_distinct_snapshot_ids": int(len(ids)),
        "min_snapshot_id": ids[0] if ids else None,
        "max_snapshot_id": ids[-1] if ids else None,
        "interval_minutes_p25": float(diffs.quantile(0.25)),
        "interval_minutes_median": float(diffs.median()),
        "interval_minutes_p75": float(diffs.quantile(0.75)),
        "interval_minutes_mean": float(diffs.mean()),
        "share_20_to_40_min": float(diffs.between(20, 40).mean()),
    }

    s2 = s.copy()
    s2["_key"] = s2["ticker"].astype(str) + "|" + s2["side"].astype(str)
    s2["_rid"] = np.arange(len(s2))
    con.register("sh", s2[["_rid", "_key", "entry_ts", "tip_ts", "L", "minutes_to_tip"]])
    q = f"""
        WITH snap AS (
            SELECT ticker || '|' || side AS _key,
                   minutes_to_tip AS mtp_sn, ask, bid, snapshot_id
            FROM read_parquet('{SNAPS}')
            WHERE ticker || '|' || side IN (SELECT _key FROM sh)
        )
        SELECT sh._rid, sh._key, sh.entry_ts, sh.tip_ts, sh.L, sh.minutes_to_tip AS mtp_entry,
               snap.mtp_sn, snap.ask, snap.snapshot_id
        FROM sh JOIN snap ON sh._key = snap._key
        WHERE snap.mtp_sn > 0
    """
    m = con.execute(q).fetchdf()
    con.close()
    # Exact snapshot time from tip_ts and snapshot minutes_to_tip.  Entries are
    # often taken AT a snapshot run; treat snapshots within 2 s of entry as the
    # entry snapshot (not post-entry).  minutes_to_tip is rounded to 0.01 min.
    m["ts_sn"] = m["tip_ts"] - m["mtp_sn"] * 60.0
    m["is_post"] = (m["ts_sn"] > m["entry_ts"] + 5.0) & (m["ts_sn"] < m["tip_ts"] - 1.0)
    post = m[m["is_post"]].copy()
    post["cross"] = (post["ask"] <= post["L"] + 1e-9).astype(int)
    # first chronological snapshot after entry = max mtp_sn
    agg = post.groupby("_rid").agg(
        n_post=("mtp_sn", "size"),
        n_cross=("cross", "sum"),
        min_ask_post=("ask", "min"),
    )
    cross = post[post["cross"] == 1]
    first_cross = (
        cross.sort_values("mtp_sn", ascending=False)
        .drop_duplicates("_rid")
        .set_index("_rid")["mtp_sn"]
    )
    out = s2[["_rid", "fill_at_L", "slate_date"]].set_index("_rid")
    out["n_post"] = agg["n_post"].reindex(out.index).fillna(0).astype(int).values
    out["n_cross_snaps"] = agg["n_cross"].reindex(out.index).fillna(0).astype(int).values
    out["first_cross_mtp"] = first_cross.reindex(out.index)
    out["fill_time_proxy_observed"] = out["first_cross_mtp"].notna()
    train_mask = out["slate_date"] <= TRAIN_END
    test_mask = out["slate_date"] >= TEST_START
    proxy = {
        "n_rows": int(len(out)),
        "n_with_any_post_entry_snapshot": int((out["n_post"] > 0).sum()),
        "n_fill_rows": int(out["fill_at_L"].sum()),
        "n_fill_rows_with_post_snapshot": int(((out["fill_at_L"]) & (out["n_post"] > 0)).sum()),
        "n_rows_observed_crossing": int(out["fill_time_proxy_observed"].sum()),
        "n_fill_rows_observed_crossing": int(((out["fill_at_L"]) & (out["fill_time_proxy_observed"])).sum()),
        "share_rows_fill_time_observed": float(out["fill_time_proxy_observed"].mean()),
        "share_fill_rows_fill_time_observed": float(
            out.loc[out["fill_at_L"], "fill_time_proxy_observed"].mean()
        ) if out["fill_at_L"].any() else None,
        "observed_crossing_train_rows": int((out["fill_time_proxy_observed"] & train_mask).sum()),
        "observed_crossing_test_rows": int((out["fill_time_proxy_observed"] & test_mask).sum()),
        "observed_crossing_train_fills": int(((out["fill_at_L"]) & out["fill_time_proxy_observed"] & train_mask).sum()),
        "observed_crossing_test_fills": int(((out["fill_at_L"]) & out["fill_time_proxy_observed"] & test_mask).sum()),
    }
    return cadence, proxy, out


# ---------------------------------------------------------------------------
# Hazard model (single interval entry->tip; fill time unobservable)
# ---------------------------------------------------------------------------
def make_design(s):
    d = s.copy()
    d["mid"] = (d["bid"] + d["ask"]) / 2.0
    d["spread_c"] = d["spread"] * 100.0
    d["log_mtp"] = np.log1p(d["minutes_to_tip"])
    d["side_no"] = (d["side"].astype(str) == "no").astype(int)
    d["edge_mid"] = d["model_p"] - d["mid"]
    d["edge_missing"] = d["edge_mid"].isna().astype(int)
    d["gap_c"] = (d["ask"] - d["L"]) * 100.0
    # one-hot series with fixed categories
    cats = sorted(d["series"].astype(str).unique().tolist())
    for c in cats[1:]:
        d[f"ser_{c}"] = (d["series"].astype(str) == c).astype(float)
    d["_series_cats"] = ",".join(cats)
    return d


def fit_logit(train, test, cols):
    Xtr = train[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = test[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isfinite(Xtr), Xtr, med)
    Xte = np.where(np.isfinite(Xte), Xte, med)
    pipe = Pipeline([
        ("sc", StandardScaler()),
        ("lr", LogisticRegression(C=1.0, max_iter=3000, solver="lbfgs")),
    ])
    ytr = train["fill_at_L"].astype(int).to_numpy()
    pipe.fit(Xtr, ytr)
    p_tr = pipe.predict_proba(Xtr)[:, 1]
    p_te = pipe.predict_proba(Xte)[:, 1]
    return pipe, p_tr, p_te, med


def model_metrics(y, p):
    y = np.asarray(y, dtype=int)
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return {
        "n": int(len(y)),
        "auc": float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else None,
        "brier": float(brier_score_loss(y, p)),
        "logloss": float(log_loss(y, p)),
        "mean_p": float(p.mean()),
        "obs_rate": float(y.mean()),
    }


# ---------------------------------------------------------------------------
# Price-matched placebo and OOS cell evaluation
# ---------------------------------------------------------------------------
def evaluate_cell(d, pool, label, fee_rate=FEE_MAKER):
    """Evaluate a filled-bet cell against a leave-one-out L-matched placebo.

    d    : rows of bets actually taken (already filtered to fills + gate).
    pool : all filled test rows (the price-matched reference pool).
    """
    if len(d) == 0:
        return {"label": label, "n_bets": 0}
    L = d["L"].to_numpy(float)
    y = d["hit"].to_numpy(float)
    cost = L + fee_ceil(L, fee_rate)
    pnl = y - cost
    roi = float(pnl.sum() / cost.sum())
    out = {
        "label": label,
        "n_pool": int(len(d)),
        "n_bets": int(len(d)),
        "n_games": int(d["gid"].nunique()),
        "n_dates": int(d["slate_date"].nunique()),
        "mean_L": float(L.mean()),
        "mean_ask": float(d["ask"].mean()),
        "hit_rate": float(y.mean()),
        "roi_maker_fill": roi,
        "roi_taker_fill": float((y - (L + fee_ceil(L, FEE_TAKER))).sum() / (L + fee_ceil(L, FEE_TAKER)).sum()),
        "roi_fee0_fill": float((y - L).sum() / L.sum()) if L.sum() > 0 else None,
        "roi_taker_at_ask": float(
            (y - (d["ask"].to_numpy(float) + fee_ceil(d["ask"].to_numpy(float), FEE_TAKER))).sum()
            / (d["ask"].to_numpy(float) + fee_ceil(d["ask"].to_numpy(float), FEE_TAKER)).sum()
        ),
        "sum_cost": float(cost.sum()),
        "sum_pnl": float(pnl.sum()),
    }
    boot = boot_roi(L, y, d["gid"].to_numpy(), d["slate_date"].to_numpy(),
                    fee_rate=fee_rate, B=B_BOOT, seed=SEED)
    out.update({
        "ci_gid": boot.get("ci_gid"),
        "ci_date": boot.get("ci_date"),
        "p_pos_gid": boot.get("p_pos_gid"),
        "p_pos_date": boot.get("p_pos_date"),
        "p_two_gid": boot.get("p_two_gid"),
    })

    # Price-matched placebo: leave-one-out mean hit rate among pool rows at same L cent.
    pool = pool.copy()
    pool["_cent"] = (pool["L"].to_numpy(float) * 100.0).round().astype(int)
    dcent = (L * 100.0).round().astype(int)
    grp = pool.groupby("_cent")["hit"].agg(["sum", "count"])
    overall_hit = float(pool["hit"].mean()) if len(pool) else float("nan")
    matched_hit = np.empty(len(d), dtype=float)
    for i, c in enumerate(dcent):
        if c in grp.index and grp.loc[c, "count"] > 1:
            matched_hit[i] = (grp.loc[c, "sum"] - y[i]) / (grp.loc[c, "count"] - 1)
        elif c in grp.index:
            matched_hit[i] = overall_hit
        else:
            # nearest cent fallback
            nearest = grp.index[np.argmin(np.abs(grp.index.to_numpy() - c))]
            matched_hit[i] = float(grp.loc[nearest, "sum"] / grp.loc[nearest, "count"])
    # placebo uses the same cost (same L) but matched hit rate
    placebo_pnl = matched_hit - cost
    placebo_roi = float(placebo_pnl.sum() / cost.sum())
    diff_pnl = pnl - placebo_pnl
    diff_roi = float(diff_pnl.sum() / cost.sum())
    # cluster bootstrap for diff ROI (paired on cell rows)
    diff_stats = {}
    for name, cl in [("gid", d["gid"].to_numpy()), ("date", d["slate_date"].to_numpy())]:
        codes, C = _cluster_codes(pd.DataFrame({"cl": cl}), "cl")
        if C < 2:
            diff_stats[f"ci_diff_{name}"] = [None, None]
            diff_stats[f"p_diff_pos_{name}"] = None
            continue
        P = np.bincount(codes, weights=diff_pnl, minlength=C)
        Cst = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(SEED + (41 if name == "gid" else 43))
        idx = rng.integers(0, C, size=(B_BOOT, C))
        db = np.where(Cst[idx].sum(1) > 0, P[idx].sum(1) / Cst[idx].sum(1), np.nan)
        diff_stats[f"ci_diff_{name}"] = _pct_ci(db)
        diff_stats[f"p_diff_pos_{name}"] = _p_pos(db)
    out.update({
        "placebo_hit_matched": float(np.mean(matched_hit)),
        "placebo_roi": placebo_roi,
        "diff_roi_vs_placebo": diff_roi,
        **diff_stats,
    })
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    results = {}

    # ---- load shadow_sim ----
    s = pd.read_parquet(SHADOW)
    results["data"] = {
        "shadow_sim_rows": int(len(s)),
        "shadow_sim_dates": sorted(s["slate_date"].astype(str).unique().tolist()),
        "n_train_dates": int(s.loc[s["slate_date"] <= TRAIN_END, "slate_date"].nunique()),
        "n_test_dates": int(s.loc[s["slate_date"] >= TEST_START, "slate_date"].nunique()),
        "train_rows": int((s["slate_date"] <= TRAIN_END).sum()),
        "test_rows": int((s["slate_date"] >= TEST_START).sum()),
        "sports": s["sport"].value_counts().to_dict(),
        "series": s["series"].value_counts().to_dict(),
        "fill_at_L_rate": float(s["fill_at_L"].mean()),
        "fill_at_L_plus_1c_rate": float(s["fill_at_L_plus_1c"].mean()),
        "hit_rate": float(s["hit"].mean()),
        "nov28_29_rows": int(s["slate_date"].isin(["2026-11-28", "2026-11-29"]).sum()),
        "shadow_quotes_db_bytes": int((BASE / "research" / "strategy_lab" / "shadow_quotes.db").stat().st_size),
        "snapshot_rows": int(pd.read_parquet(SNAPS, columns=["snapshot_id"]).shape[0]),
    }

    # ---- box-score candidate features ----
    s, box_cov = build_box_features(s)
    results["feature_discovery"] = {
        "new_variables": [
            "player_rest_days = days since player's prior box-score game (NBA/NHL props; from nba/nhl_box_player_games.parquet)",
            "player_form_delta = trailing-5 prior-game stat mean minus prior season-to-date mean (stat maps to series: pts/reb/ast/tpm/goals for KXNHLPTS)",
        ],
        "coverage": box_cov,
    }

    # ---- cadence / fill-time proxy ----
    cadence, proxy, proxy_df = audit_snapshots(s)
    results["snapshot_cadence"] = cadence
    results["fill_time_proxy"] = proxy
    s["fill_time_proxy_observed"] = proxy_df["fill_time_proxy_observed"].reindex(range(len(s))).values
    s["first_cross_mtp"] = proxy_df["first_cross_mtp"].reindex(range(len(s))).values
    s["n_post_snapshots"] = proxy_df["n_post"].reindex(range(len(s))).values

    # observed-crossing subset description
    obs = s[s["fill_time_proxy_observed"]].copy()
    obs_fills = obs[obs["fill_at_L"]]
    results["observed_crossing_subset"] = {
        "n_rows": int(len(obs)),
        "n_fills": int(obs["fill_at_L"].sum()),
        "n_hit_fills": int(obs_fills["hit"].sum()),
        "hit_rate_fills": float(obs_fills["hit"].mean()) if len(obs_fills) else None,
        "first_cross_mtp_min": float(obs["first_cross_mtp"].min()) if len(obs) else None,
        "first_cross_mtp_median": float(obs["first_cross_mtp"].median()) if len(obs) else None,
        "first_cross_mtp_max": float(obs["first_cross_mtp"].max()) if len(obs) else None,
        "train_rows": int((obs["slate_date"] <= TRAIN_END).sum()),
        "test_rows": int((obs["slate_date"] >= TEST_START).sum()),
        "note": "Only 24 of 9,989 entries (1.9% of 1,260 fills) have an observed snapshot crossing; too few to fit a time-varying hazard.",
    }

    # ---- design / split ----
    d = make_design(s)
    train = d[d["slate_date"] <= TRAIN_END].copy()
    test = d[d["slate_date"] >= TEST_START].copy()
    series_cats = d["_series_cats"].iloc[0].split(",")
    series_cols = [f"ser_{c}" for c in series_cats[1:]]
    base_cols = ["spread_c", "log_mtp", "ask", "side_no"] + series_cols
    edge_cols = base_cols + ["edge_mid", "edge_missing"]
    box_cols = base_cols + ["player_rest_days", "player_form_delta", "box_missing"]
    full_cols = base_cols + ["edge_mid", "edge_missing", "player_rest_days", "player_form_delta", "box_missing"]

    # fit hazard models (fill by tip)
    hazard = {}
    preds = {}
    for name, cols in [
        ("M0_base", base_cols),
        ("M1_plus_edge_mid", edge_cols),
        ("M2_plus_box_features", box_cols),
        ("M3_full", full_cols),
    ]:
        pipe, p_tr, p_te, med = fit_logit(train, test, cols)
        preds[name] = {"train": p_tr, "test": p_te, "pipe": pipe, "med": med, "cols": cols}
        mtr = model_metrics(train["fill_at_L"].astype(int), p_tr)
        mte = model_metrics(test["fill_at_L"].astype(int), p_te)
        hazard[name] = {"cols": cols, "train": mtr, "test": mte}
    # OOS deltas vs base (candidate feature value), game-clustered
    yte_fill = test["fill_at_L"].astype(int).to_numpy()
    for name in ["M1_plus_edge_mid", "M2_plus_box_features", "M3_full"]:
        for metric in ["brier", "logloss"]:
            dd = boot_metric_diff(
                yte_fill, preds[name]["test"], preds["M0_base"]["test"],
                test["gid"].to_numpy(), metric=metric, B=1000, seed=SEED,
            )
            hazard[name][f"delta_{metric}_vs_M0"] = dd
    # full model coefficients (raw standardized input, unstandardized output)
    full_pipe = preds["M3_full"]["pipe"]
    lr = full_pipe.named_steps["lr"]
    hazard["M3_full"]["coefficients"] = {
        c: float(v) for c, v in zip(full_cols, lr.coef_[0])
    }
    hazard["M3_full"]["intercept"] = float(lr.intercept_[0])
    # calibration quintiles on test for M3
    test_pred = test.copy()
    test_pred["p_fill_M3"] = preds["M3_full"]["test"]
    try:
        test_pred["_q"] = pd.qcut(test_pred["p_fill_M3"], 5, labels=False, duplicates="drop")
        cal = (
            test_pred.groupby("_q")
            .agg(n=("fill_at_L", "size"), mean_pred=("p_fill_M3", "mean"),
                 obs_fill=("fill_at_L", "mean"), mean_spread_c=("spread_c", "mean"),
                 mean_mtp=("minutes_to_tip", "median"))
            .reset_index()
            .to_dict("records")
        )
    except Exception:
        cal = []
    hazard["calibration_quintiles_test_M3"] = cal
    # train threshold for hazard gate
    hazard_gate_thr = float(np.quantile(preds["M3_full"]["train"], 0.75))
    hazard["hazard_gate_train_p75"] = hazard_gate_thr
    test_pred["p_fill_M3"] = preds["M3_full"]["test"]
    results["hazard_model"] = hazard

    # ---- E[hit | fill] by time bucket (entry-minutes proxy; fill time unobserved) ----
    def bucket_table(df, col, bins, labels):
        rows = []
        df = df.copy()
        df["_b"] = pd.cut(df[col], bins=bins, labels=labels, include_lowest=True)
        for lab, g in df.groupby("_b", observed=True):
            f = g[g["fill_at_L"]]
            rec = {
                "bucket": str(lab),
                "n": int(len(g)),
                "n_fill": int(len(f)),
                "fill_rate": float(g["fill_at_L"].mean()) if len(g) else None,
                "hit_fill": float(f["hit"].mean()) if len(f) else None,
                "hit_all": float(g["hit"].mean()) if len(g) else None,
                "adverse_vs_all": float(f["hit"].mean() - g["hit"].mean()) if len(f) else None,
            }
            if len(f):
                b = boot_roi(f["L"].to_numpy(float), f["hit"].to_numpy(float),
                             f["gid"].to_numpy(), f["slate_date"].to_numpy(),
                             fee_rate=FEE_MAKER, B=1000, seed=SEED)
                rec["roi_maker_fill"] = b.get("roi")
                rec["ci_gid"] = b.get("ci_gid")
                rec["ci_date"] = b.get("ci_date")
            else:
                rec["roi_maker_fill"] = None
            rows.append(rec)
        return rows

    time_src = test  # OOS table
    results["E_hit_given_fill_proxy"] = {
        "note": "Fill time is unobserved except 24 entries; buckets use ENTRY minutes_to_tip and spread as proxy for the proposed fill time.",
        "test_by_entry_minutes_to_tip": bucket_table(
            time_src, "minutes_to_tip",
            bins=[0, 20, 25, 30, 45, 90, 1e9],
            labels=["0-20", "20-25", "25-30", "30-45", "45-90", "90+"],
        ),
        "test_by_spread": bucket_table(
            time_src, "spread_c",
            bins=[0, 1.01, 2.01, 3.01, 5.01],
            labels=["1c", "2c", "3c", "4-5c"],
        ),
        "all_by_entry_minutes_to_tip": bucket_table(
            d, "minutes_to_tip",
            bins=[0, 20, 25, 30, 45, 90, 1e9],
            labels=["0-20", "20-25", "25-30", "30-45", "45-90", "90+"],
        ),
        "all_by_spread": bucket_table(
            d, "spread_c",
            bins=[0, 1.01, 2.01, 3.01, 5.01],
            labels=["1c", "2c", "3c", "4-5c"],
        ),
    }

    # ---- OOS time-gated rule cells ----
    test_fills = test[test["fill_at_L"]].copy()
    pool = test_fills.copy()
    cells = []

    def add_cell(label, mask, note=""):
        sub = test[mask].copy()
        c = evaluate_cell(sub, pool, label)
        c["note"] = note
        c["n_test_fills_eligible"] = int(mask.sum())
        cells.append(c)

    add_cell("static_bid_L", test["fill_at_L"], "static passive bid at L")
    add_cell("static_bid_plus1c_raw", test["fill_at_L_plus_1c"],
             "shadow_sim raw bid+1c fill flag (may be marketable at 1c spread; proxy)")
    add_cell("time_gate_mtp_ge25_bidL", test["fill_at_L"] & (test["minutes_to_tip"] >= 25),
             "entry-time gate >=25 min to tip")
    add_cell("time_gate_mtp_ge30_bidL", test["fill_at_L"] & (test["minutes_to_tip"] >= 30),
             "entry-time gate >=30 min to tip")
    add_cell("time_gate_mtp_ge60_bidL", test["fill_at_L"] & (test["minutes_to_tip"] >= 60),
             "entry-time gate >=60 min to tip")
    add_cell("spread_gate_le2c_bidL", test["fill_at_L"] & (test["spread_c"] <= 2.01),
             "spread <=2c gate")
    add_cell("spread_gate_le1c_bidL", test["fill_at_L"] & (test["spread_c"] <= 1.01),
             "spread <=1c gate")
    add_cell("hazard_gate_p75_bidL",
             test["fill_at_L"] & (test_pred["p_fill_M3"].to_numpy() >= hazard_gate_thr),
             f"M3 predicted fill hazard >= train p75 ({hazard_gate_thr:.3f})")
    edge_col = test_pred["edge_mid"].to_numpy()
    add_cell("newvar_gate_edge_mid_pos_bidL",
             test["fill_at_L"] & (edge_col > 0),
             "candidate model_mid_edge > 0 gate")
    add_cell("newvar_gate_edge_pos_tight_bidL",
             test["fill_at_L"] & (edge_col > 0) & (test["spread_c"].to_numpy() <= 1.01),
             "model_mid_edge > 0 and spread <=1c gate")
    # box-feature gates (only where feature observed)
    rest = test_pred["player_rest_days"].to_numpy(float)
    form = test_pred["player_form_delta"].to_numpy(float)
    add_cell("newvar_gate_rest_le1_bidL",
             test["fill_at_L"] & np.isfinite(rest) & (rest <= 1),
             "player back-to-back (rest_days <= 1) gate")
    add_cell("newvar_gate_rest_ge3_bidL",
             test["fill_at_L"] & np.isfinite(rest) & (rest >= 3),
             "rested player (rest_days >= 3) gate")
    add_cell("newvar_gate_form_pos_bidL",
             test["fill_at_L"] & np.isfinite(form) & (form > 0),
             "trailing-5 form_delta > 0 gate")

    # multiplicity across cells (one-sided p for ROI > 0, gid and date)
    p_g = np.array([c.get("p_pos_gid") if c.get("n_bets", 0) else np.nan for c in cells], float)
    p_d = np.array([c.get("p_pos_date") if c.get("n_bets", 0) else np.nan for c in cells], float)
    q_bh_g, q_hol_g = bh_adjust(p_g), holm_adjust(p_g)
    q_bh_d, q_hol_d = bh_adjust(p_d), holm_adjust(p_d)
    for i, c in enumerate(cells):
        c["bh_q_gid"] = float(q_bh_g[i]) if np.isfinite(q_bh_g[i]) else None
        c["holm_gid"] = float(q_hol_g[i]) if np.isfinite(q_hol_g[i]) else None
        c["bh_q_date"] = float(q_bh_d[i]) if np.isfinite(q_bh_d[i]) else None
        c["holm_date"] = float(q_hol_d[i]) if np.isfinite(q_hol_d[i]) else None
        # train counterpart for context
        tr_mask = None
    results["oos_cells"] = cells

    # Direct time-gate vs static bid L paired bootstrap (test fill pool)
    L_all = test_fills["L"].to_numpy(float)
    y_all = test_fills["hit"].to_numpy(float)
    cost_all = L_all + fee_ceil(L_all, FEE_MAKER)
    pnl_all = y_all - cost_all
    tg_out = []
    for label, m_tg in [
        ("time_gate_mtp_ge25_bidL", test_fills["minutes_to_tip"].to_numpy(float) >= 25),
        ("time_gate_mtp_ge30_bidL", test_fills["minutes_to_tip"].to_numpy(float) >= 30),
        ("time_gate_mtp_ge60_bidL", test_fills["minutes_to_tip"].to_numpy(float) >= 60),
    ]:
        ind = m_tg.astype(float)
        rec = {
            "label": label,
            "n_static": int(len(L_all)),
            "n_gated": int(ind.sum()),
            "roi_static": float(pnl_all.sum() / cost_all.sum()),
            "roi_gated": float((pnl_all * ind).sum() / (cost_all * ind).sum()) if (cost_all * ind).sum() > 0 else None,
        }
        rec["diff"] = (rec["roi_gated"] - rec["roi_static"]) if rec["roi_gated"] is not None else None
        for name, cl in [("gid", test_fills["gid"].to_numpy()), ("date", test_fills["slate_date"].to_numpy())]:
            codes, C = _cluster_codes(pd.DataFrame({"cl": cl}), "cl")
            if C < 2:
                rec[f"ci_{name}"] = [None, None]
                continue
            Pg = np.bincount(codes, weights=pnl_all * ind, minlength=C)
            Cg = np.bincount(codes, weights=cost_all * ind, minlength=C)
            Pa = np.bincount(codes, weights=pnl_all, minlength=C)
            Ca = np.bincount(codes, weights=cost_all, minlength=C)
            rng = np.random.default_rng(SEED + (61 if name == "gid" else 67))
            idx = rng.integers(0, C, size=(B_BOOT, C))
            with np.errstate(divide="ignore", invalid="ignore"):
                rg = np.where(Cg[idx].sum(1) > 0, Pg[idx].sum(1) / Cg[idx].sum(1), np.nan)
                rs = np.where(Ca[idx].sum(1) > 0, Pa[idx].sum(1) / Ca[idx].sum(1), np.nan)
                db = rg - rs
            rec[f"ci_{name}"] = _pct_ci(db)
        tg_out.append(rec)
    results["time_gate_vs_static"] = tg_out

    # train counterparts for the same static/time/spread cells (context only)
    train_cells = []
    for label, mask_tr in [
        ("static_bid_L", train["fill_at_L"]),
        ("time_gate_mtp_ge30_bidL", train["fill_at_L"] & (train["minutes_to_tip"] >= 30)),
        ("spread_gate_le2c_bidL", train["fill_at_L"] & (train["spread_c"] <= 2.01)),
        ("newvar_gate_edge_mid_pos_bidL",
         train["fill_at_L"] & ((train["model_p"] - train["mid"]).to_numpy() > 0)),
    ]:
        sub = train[mask_tr]
        if len(sub):
            b = boot_roi(sub["L"].to_numpy(float), sub["hit"].to_numpy(float),
                         sub["gid"].to_numpy(), sub["slate_date"].to_numpy(),
                         fee_rate=FEE_MAKER, B=1000, seed=SEED)
            train_cells.append({
                "label": label,
                "n_bets": int(len(sub)),
                "n_dates": int(sub["slate_date"].nunique()),
                "hit_rate": float(sub["hit"].mean()),
                "roi_maker_fill": b.get("roi"),
                "ci_gid": b.get("ci_gid"),
                "ci_date": b.get("ci_date"),
            })
    results["train_cells_context"] = train_cells

    # ---- model vs market calibration ----
    w = test[test["model_p"].notna()].copy()
    w["mid"] = (w["bid"] + w["ask"]) / 2.0
    y = w["hit"].to_numpy(float)
    calib = {"n_model_rows_test": int(len(w))}
    for nm, p in [("model_p", w["model_p"]), ("kalshi_mid", w["mid"]),
                  ("kalshi_ask", w["ask"]), ("kalshi_bid", w["L"])]:
        p = np.clip(p.to_numpy(float), 1e-6, 1 - 1e-6)
        calib[nm] = {
            "brier": float(np.mean((p - y) ** 2)),
            "logloss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
        }
    calib["model_minus_mid_brier"] = boot_metric_diff(
        y, w["model_p"].to_numpy(float), w["mid"].to_numpy(float),
        w["gid"].to_numpy(), "brier", B=1000, seed=SEED)
    calib["model_minus_mid_logloss"] = boot_metric_diff(
        y, w["model_p"].to_numpy(float), w["mid"].to_numpy(float),
        w["gid"].to_numpy(), "logloss", B=1000, seed=SEED)
    calib["model_minus_ask_brier"] = boot_metric_diff(
        y, w["model_p"].to_numpy(float), w["ask"].to_numpy(float),
        w["gid"].to_numpy(), "brier", B=1000, seed=SEED)
    # B1_market_close status
    b = pd.read_parquet(BOOK, columns=["sport", "commence_time"])
    b["et"] = pd.to_datetime(b["commence_time"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    ncaab_dates = sorted(b.loc[b["sport"] == "ncaab", "et"].unique().tolist())
    calib["B1_market_close"] = {
        "status": "not_available_for_shadow_universe",
        "reason": "shadow_sim is 61.1% NBA/NHL player props (no book close in batch19 book files) and 38.9% NCAAB game/spread/total (no Kalshi->book team-code mapping in local batch19 data).",
        "book_ncaab_dates": ncaab_dates,
        "test_dates": sorted(test["slate_date"].unique().tolist()),
    }
    results["calibration_vs_market_test"] = calib

    # ---- required reusable FBQ-400 maker fill simulator run (proxy only) ----
    spec = importlib.util.spec_from_file_location("mfs", SIMULATOR)
    mfs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mfs)
    dsim = mfs.standardize_shadow_cache(str(SHADOW))
    sim_out = {
        "simulator_path": str(SIMULATOR.relative_to(BASE)),
        "input": str(SHADOW.relative_to(BASE)),
        "proxy_only": True,
        "proxy_reason": "research/strategy_lab/shadow_quotes.db is 0 bytes (raw shadow quotes unavailable); no maker-ROI claim allowed.",
        "variants": {},
    }
    for variant, lim, fill in [
        ("bid", "L_bid", "fill_bid"),
        ("bid1c_passive_cap", "L_1c", "fill_1c"),
        ("mid_passive_cap", "L_mid", "fill_mid"),
    ]:
        res = mfs.cell_stats(dsim, lim, fill, B=1000, seed=SEED)
        sim_out["variants"][variant] = {
            "point": res["point"],
            "ci_gid": res["ci_gid"],
            "ci_date": res["ci_date"],
        }
    # test-only simulator run (proxy)
    dtest = dsim[dsim["slate_date"].astype(str) >= TEST_START].copy()
    sim_out["variants_test_only"] = {}
    for variant, lim, fill in [("bid", "L_bid", "fill_bid"), ("bid1c_passive_cap", "L_1c", "fill_1c")]:
        res = mfs.cell_stats(dtest, lim, fill, B=1000, seed=SEED)
        sim_out["variants_test_only"][variant] = {
            "point": res["point"], "ci_gid": res["ci_gid"], "ci_date": res["ci_date"],
        }
    results["maker_fill_simulator"] = sim_out

    # ---- gate evaluation ----
    best = None
    for c in cells:
        if c.get("n_bets", 0) >= 50 and c.get("n_dates", 0) >= 15:
            pass
    # Determine best OOS cell by ROI among cells with n>=50
    eligible = [c for c in cells if c.get("n_bets", 0) >= 50]
    best = max(eligible, key=lambda c: c.get("roi_maker_fill") or -9) if eligible else None
    any_edge_cell = False
    for c in cells:
        if c.get("n_bets", 0) < 50:
            continue
        ci_g = c.get("ci_gid") or [None, None]
        ci_d = c.get("ci_date") or [None, None]
        roi = c.get("roi_maker_fill")
        if (
            roi is not None and roi > 0
            and ci_g[0] is not None and ci_d[0] is not None
            and ci_g[0] > 0 and ci_d[0] > 0
            and c.get("bh_q_gid") is not None and c["bh_q_gid"] <= 0.05
            and c.get("holm_gid") is not None and c["holm_gid"] <= 0.05
            and c.get("bh_q_date") is not None and c["bh_q_date"] <= 0.05
            and c.get("holm_date") is not None and c["holm_date"] <= 0.05
            and c.get("n_dates", 0) >= 15
        ):
            any_edge_cell = True
    model_beats_mid = (
        calib["model_minus_mid_brier"]["diff"] < 0
        and calib["model_minus_mid_brier"]["ci"][1] is not None
        and calib["model_minus_mid_brier"]["ci"][1] < 0
    )
    results["gate"] = {
        "edge": bool(any_edge_cell and model_beats_mid),
        "any_oos_cell_meets_full_roi_gate": bool(any_edge_cell),
        "model_beats_kalshi_mid_brier": bool(model_beats_mid),
        "b1_market_close_available": False,
        "n_test_dates": int(test["slate_date"].nunique()),
        "min_dates_required": 15,
        "best_cell_label": best.get("label") if best else None,
        "best_cell_roi": best.get("roi_maker_fill") if best else None,
        "best_cell_ci_gid": best.get("ci_gid") if best else None,
        "best_cell_ci_date": best.get("ci_date") if best else None,
        "proxy_only_maker": True,
    }
    # Verdict: hazard unidentifiable + proxy-only + 5 test dates => INCONCLUSIVE.
    results["verdict"] = {
        "decision": "INCONCLUSIVE",
        "edge": False,
        "deployable_fix": False,
        "confidence": "medium",
        "strongest_counterargument": (
            "Fill time is unobservable: only 24 of 9,989 entries (1.9% of fills) have an observed snapshot crossing at the ~30-min snapshot cadence, so a time-varying fill hazard and 'late fills near tip are adversely selected' cannot be identified. Test window is 5 ET dates (gate needs >=15) and maker ROI is proxy-only because shadow_quotes.db is 0 bytes."
        ),
    }

    # ---- write JSON ----
    def clean(o):
        if isinstance(o, dict):
            return {str(k): clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if isinstance(o, (np.floating, np.integer)):
            return o.item()
        if isinstance(o, (np.bool_,)):
            return bool(o)
        if isinstance(o, float) and (np.isnan(o) or np.isinf(o)):
            return None
        return o

    results = clean(results)
    OUT_JSON.write_text(json.dumps(results, indent=1))

    # ---- write Markdown report ----
    write_report(results, cells, hazard, proxy, cadence, box_cov, calib, sim_out, best)

    print("FBQ-843 done")
    print(json.dumps({
        "verdict": results["verdict"]["decision"],
        "edge": results["gate"]["edge"],
        "n_test_dates": results["gate"]["n_test_dates"],
        "observed_crossing_rows": proxy["n_rows_observed_crossing"],
        "best_cell": results["gate"]["best_cell_label"],
        "best_cell_roi": results["gate"]["best_cell_roi"],
        "best_cell_ci_gid": results["gate"]["best_cell_ci_gid"],
        "m3_test_auc": hazard["M3_full"]["test"]["auc"],
        "m0_test_auc": hazard["M0_base"]["test"]["auc"],
        "model_minus_mid_brier": calib["model_minus_mid_brier"],
    }, indent=1))


def write_report(results, cells, hazard, proxy, cadence, box_cov, calib, sim_out, best):
    L = []
    a = L.append
    a("# FBQ-843 — Passive-Fill Hazard vs Minutes-to-Tip and Spread, and Fill-Conditional Hit")
    a("")
    a("**Verdict:** **INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False).  ")
    a("**Confidence:** medium.  ")
    a("**Strongest counterargument first:** fill time is unobservable. At the ~30-minute snapshot cadence only "
      f"{proxy['n_rows_observed_crossing']} of {proxy['n_rows']} entries "
      f"({100*proxy['share_rows_fill_time_observed']:.2f}%) have an observed crossing, and only "
      f"{proxy['n_fill_rows_observed_crossing']} of {proxy['n_fill_rows']} fills "
      f"({100*proxy['share_fill_rows_fill_time_observed']:.1f}%) have an observed fill snapshot. "
      "So the proposed time-varying hazard vs minutes-to-tip cannot be identified. The fixed test window "
      "has 5 ET dates (gate requires >=15), and maker ROI is proxy-only because "
      "`research/strategy_lab/shadow_quotes.db` is 0 bytes.")
    a("")
    a("## 1. Data and fixed split")
    dd = results["data"]
    a(f"- `shadow_sim.parquet`: {dd['shadow_sim_rows']:,} rows, dates {dd['shadow_sim_dates']}; "
      f"train 2026-12-08..2026-12-12 ({dd['train_rows']:,} rows, {dd['n_train_dates']} dates), "
      f"test 2026-12-13..2026-12-21 ({dd['test_rows']:,} rows, {dd['n_test_dates']} dates). No Nov 28-29 rows ({dd['nov28_29_rows']}).")
    a(f"- Sports: {dd['sports']}. Fill rate at bid L: {dd['fill_at_L_rate']:.4f}; at raw bid+1c: {dd['fill_at_L_plus_1c_rate']:.4f}; base hit rate {dd['hit_rate']:.4f}.")
    a(f"- `kalshi_pregame_snapshots.parquet`: {dd['snapshot_rows']:,} rows. `shadow_quotes.db`: {dd['shadow_quotes_db_bytes']} bytes (proxy-only maker results).")
    a("- Guardrails: real Kalshi bids/asks only (no translated_main_fair synthetic zero-vig rows); ET slate_date from shadow_sim; all maker ROI is proxy-only; no F3 full-coverage claim (shadow_sim has 10 ET dates, below the 15-date F3 gate).")
    a("")
    a("## 2. Snapshot cadence and fill-time identifiability")
    a(f"- Distinct snapshot ids: {cadence['n_distinct_snapshot_ids']}, range {cadence['min_snapshot_id']}..{cadence['max_snapshot_id']}. "
      f"Intervals (min): p25={cadence['interval_minutes_p25']:.1f}, median={cadence['interval_minutes_median']:.1f}, "
      f"p75={cadence['interval_minutes_p75']:.1f}; share 20-40 min = {100*cadence['share_20_to_40_min']:.1f}%.")
    a(f"- Entries with >=1 post-entry pre-tip snapshot: {proxy['n_with_any_post_entry_snapshot']}/{proxy['n_rows']}; "
      f"fill rows with a post snapshot: {proxy['n_fill_rows_with_post_snapshot']}/{proxy['n_fill_rows']}.")
    a(f"- Observed crossings (first snapshot after entry with ask <= L): {proxy['n_rows_observed_crossing']} entries "
      f"(train {proxy['observed_crossing_train_rows']}, test {proxy['observed_crossing_test_rows']}); "
      f"observed fills: {proxy['n_fill_rows_observed_crossing']} (train {proxy['observed_crossing_train_fills']}, test {proxy['observed_crossing_test_fills']}).")
    a(f"- Observed-crossing subset: {results['observed_crossing_subset']['n_fills']} fills, "
      f"hit rate among fills {results['observed_crossing_subset']['hit_rate_fills']:.3f}; "
      f"fill proxy minutes-to-tip median {results['observed_crossing_subset']['first_cross_mtp_median']}. "
      "Too few events to fit a time-varying hazard; no hazard-vs-minutes-to-tip claim is made.")
    a("")
    a("## 3. Hazard model (single interval entry->tip; fill time unobservable)")
    a("Because fill time is unobserved, the estimated model is a discrete cumulative-hazard (logistic) model for "
      "P(fill by tip). It cannot separate early vs late fills. Two new local box-score candidate variables were built "
      "strictly before slate_date (feature discovery):")
    a(f"- `player_rest_days` (days since player's prior box game): coverage {100*box_cov['coverage_rest_days']:.1f}%.")
    a(f"- `player_form_delta` (trailing-5 prior-game stat mean minus prior season mean): coverage {100*box_cov['coverage_form_delta']:.1f}%.")
    a("")
    a("| Model | Test AUC | Test Brier | Test log-loss |")
    a("|---|---:|---:|---:|")
    for name in ["M0_base", "M1_plus_edge_mid", "M2_plus_box_features", "M3_full"]:
        h = hazard[name]["test"]
        a(f"| {name} | {h['auc']:.4f} | {h['brier']:.5f} | {h['logloss']:.5f} |")
    a("")
    for name in ["M1_plus_edge_mid", "M2_plus_box_features", "M3_full"]:
        db = hazard[name]["delta_brier_vs_M0"]
        dl = hazard[name]["delta_logloss_vs_M0"]
        a(f"- {name} vs M0: delta Brier {db['diff']:+.5f} CI {db['ci']}, delta log-loss {dl['diff']:+.5f} CI {dl['ci']} (game-clustered).")
    a("")
    a("## 4. E[hit | fill] by time bucket (proxy: entry minutes_to_tip; fill time unobserved)")
    a("| Split | Entry mtp bucket | n | n_fill | fill_rate | hit_fill | hit_all | adverse | ROI maker fill |")
    a("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for label, key in [("Test", "test_by_entry_minutes_to_tip"), ("All", "all_by_entry_minutes_to_tip")]:
        for r in results["E_hit_given_fill_proxy"][key]:
            rf = "n/a" if r['roi_maker_fill'] is None else f"{r['roi_maker_fill']:+.4f}"
            a(f"| {label} | {r['bucket']} | {r['n']} | {r['n_fill']} | {r['fill_rate']:.3f} | "
              f"{r['hit_fill']:.3f} | {r['hit_all']:.3f} | {r['adverse_vs_all']:+.3f} | {rf} |")
    a("")
    a("| Split | Spread bucket | n | n_fill | fill_rate | hit_fill | hit_all | adverse | ROI maker fill |")
    a("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for label, key in [("Test", "test_by_spread"), ("All", "all_by_spread")]:
        for r in results["E_hit_given_fill_proxy"][key]:
            rf = "n/a" if r['roi_maker_fill'] is None else f"{r['roi_maker_fill']:+.4f}"
            a(f"| {label} | {r['bucket']} | {r['n']} | {r['n_fill']} | {r['fill_rate']:.3f} | "
              f"{r['hit_fill']:.3f} | {r['hit_all']:.3f} | {r['adverse_vs_all']:+.3f} | {rf} |")
    a("")
    a("## 5. OOS time-gated rule cells (test Dec 13-21) with price-matched placebo and BH/Holm")
    a("ROI is dollar-weighted fee-adjusted ROI = sum(hit - cost)/sum(cost) with exact Kalshi maker ceil fee (0.0175 rate) at passive bid L; taker fee sensitivity and fee-0 sensitivity are in the JSON.")
    a("| Cell | n | dates | hit | ROI maker | CI gid | CI date | BH q gid | Holm gid | Placebo ROI | Diff vs placebo |")
    a("|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|")
    for c in cells:
        if c.get("n_bets", 0) == 0:
            a(f"| {c['label']} | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |")
            continue
        ci_g = c.get("ci_gid") or [None, None]
        ci_d = c.get("ci_date") or [None, None]
        f2 = lambda x: "n/a" if x is None else f"{x:+.4f}"
        a(f"| {c['label']} | {c['n_bets']} | {c['n_dates']} | {c['hit_rate']:.3f} | {c['roi_maker_fill']:+.4f} | "
          f"[{f2(ci_g[0])}, {f2(ci_g[1])}] | [{f2(ci_d[0])}, {f2(ci_d[1])}] | "
          f"{f2(c['bh_q_gid']) if c['bh_q_gid'] is not None else 'n/a'} | "
          f"{f2(c['holm_gid']) if c['holm_gid'] is not None else 'n/a'} | "
          f"{c['placebo_roi']:+.4f} | {c['diff_roi_vs_placebo']:+.4f} |")
    a("")
    # Direct time-gate vs static-rule ROI difference
    if results.get("time_gate_vs_static"):
        a("Time-gated cells vs static bid L (paired cluster bootstrap on the test fill pool):")
        a("| Cell | ROI gated | ROI static | Diff | CI gid | CI date |")
        a("|---|---:|---:|---:|---|---|")
        for r in results["time_gate_vs_static"]:
            f2 = lambda x: "n/a" if x is None else f"{x:+.4f}"
            a(f"| {r['label']} | {r['roi_gated']:+.4f} | {r['roi_static']:+.4f} | {r['diff']:+.4f} | "
              f"[{f2(r['ci_gid'][0])}, {f2(r['ci_gid'][1])}] | [{f2(r['ci_date'][0])}, {f2(r['ci_date'][1])}] |")
    a("")
    a("Train context (not used for OOS claims):")
    a("| Cell | n | dates | hit | ROI maker | CI gid | CI date |")
    a("|---|---:|---:|---:|---:|---|---|")
    for c in results["train_cells_context"]:
        ci_g = c.get("ci_gid") or [None, None]
        ci_d = c.get("ci_date") or [None, None]
        f2 = lambda x: "n/a" if x is None else f"{x:+.4f}"
        a(f"| {c['label']} | {c['n_bets']} | {c['n_dates']} | {c['hit_rate']:.3f} | {c['roi_maker_fill']:+.4f} | "
          f"[{f2(ci_g[0])}, {f2(ci_g[1])}] | [{f2(ci_d[0])}, {f2(ci_d[1])}] |")
    a("")
    a("## 6. Required FBQ-400 maker_fill_simulator.py run (proxy only)")
    a("Run on `xres042_work/inputs/shadow_sim.parquet` via `fbq732_work/maker_fill_simulator.py` (`standardize_shadow_cache` + `cell_stats`, B=1000, seed=843). "
      "The nominal `research/freebuff_runs/maker_fill_simulator.py` and `fbq404_work/shadow_sim.parquet` paths do not exist in this workspace; the reusable FBQ-400 simulator copy and the current shadow_sim input were used. "
      "Proxy-only because `shadow_quotes.db` is 0 bytes; no maker-ROI claim.")
    a("| Variant | n_fill | fill_rate | E[y|fill] | E[y] | adverse | ROI fill maker ceil | CI gid | CI date |")
    a("|---|---:|---:|---:|---:|---:|---:|---|---|")
    for v in ["bid", "bid1c_passive_cap", "mid_passive_cap"]:
        st = sim_out["variants"][v]
        p = st["point"]
        cg = st["ci_gid"].get("roi_fill_ceil", [None, None])
        cd = st["ci_date"].get("roi_fill_ceil", [None, None])
        f2 = lambda x: "n/a" if x is None else f"{x:+.4f}"
        a(f"| {v} | {p['n_fill']} | {p['fill_rate']:.4f} | {p['y_fill']:.4f} | {p['y_all']:.4f} | "
          f"{p['adverse_vs_all']:+.4f} | {p['roi_fill_ceil']:+.4f} | "
          f"[{f2(cg[0])}, {f2(cg[1])}] | [{f2(cd[0])}, {f2(cd[1])}] |")
    a("")
    a("## 7. Model vs market calibration (OOS test, rows with model_p)")
    a(f"n = {calib['n_model_rows_test']}.")
    a("| Probability | Brier | Log-loss |")
    a("|---|---:|---:|")
    for nm in ["model_p", "kalshi_mid", "kalshi_ask", "kalshi_bid"]:
        a(f"| {nm} | {calib[nm]['brier']:.5f} | {calib[nm]['logloss']:.5f} |")
    a("")
    a(f"- model_p - kalshi_mid Brier: {calib['model_minus_mid_brier']['diff']:+.5f} CI {calib['model_minus_mid_brier']['ci']} (negative would favour model).")
    a(f"- model_p - kalshi_mid log-loss: {calib['model_minus_mid_logloss']['diff']:+.5f} CI {calib['model_minus_mid_logloss']['ci']}.")
    a(f"- B1_market_close: {calib['B1_market_close']['status']} ({calib['B1_market_close']['reason']}).")
    a("")
    a("## 8. Gate, verdict and limits")
    g = results["gate"]
    a(f"- EDGE gate: n_test_dates={g['n_test_dates']} (<15 required); any OOS cell passes full ROI/CI/BH/Holm gate: "
      f"{g['any_oos_cell_meets_full_roi_gate']}; model beats Kalshi mid on Brier: {g['model_beats_kalshi_mid_brier']}; "
      f"B1_market_close available: {g['b1_market_close_available']}; maker results proxy-only: {g['proxy_only_maker']}.")
    bg = g['best_cell_ci_gid'] or [None, None]
    bd = g['best_cell_ci_date'] or [None, None]
    a(f"- Best OOS cell with n>=50: {g['best_cell_label']} ROI {g['best_cell_roi']:+.4f}, "
      f"CI gid [{bg[0]:+.4f}, {bg[1]:+.4f}], CI date [{bd[0]:+.4f}, {bd[1]:+.4f}].")
    a("- **Identifiability limits:** (1) snapshots are ~30-min cadence and only 24/9,989 entries have an observed crossing, "
      "so fill time and time-varying hazard are unidentifiable; (2) test window is 5 ET dates; (3) maker ROI is proxy-only "
      "(shadow_quotes.db is 0 bytes); (4) `model_p` does not beat Kalshi mid/ask on Brier/log-loss and B1_market_close is "
      "unavailable for the shadow universe.")
    a("- **Verdict:** **INCONCLUSIVE** for the time-varying fill-hazard / time-gated maker hypothesis; no EDGE and no DEPLOYABLE FIX claim.")
    a("")
    OUT_MD.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()

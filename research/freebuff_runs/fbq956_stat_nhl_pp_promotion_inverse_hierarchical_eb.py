#!/usr/bin/env python3
"""FBQ-956: NHL power-play promotion reversals: preregistered unders with
hierarchical empirical-Bayes role-change decay.

Research only. Read-only SQLite (URI ?mode=ro + PRAGMA query_only=ON).
No bets, no trading/RFQ APIs, no secrets, no DB writes.
All outputs go to research/freebuff_runs/.
"""
import json
import os
import sqlite3
import unicodedata
import re
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, gammaln

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research" / "freebuff_runs"
WORK = OUT / "fbq956_work"
WORK.mkdir(parents=True, exist_ok=True)

OUTCOMES = OUT / "ext007_work" / "nhl_outcomes.parquet"
NHL_FEAT = OUT / "ext007_work" / "nhl_feat.parquet"
FS_FEAT = OUT / "fs_nhl_contracts_features.parquet"
DATA19 = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data"
BOX_DEC = DATA19 / "nhl_box_player_games.parquet"
SHARP = DATA19 / "sharp_event_odds.parquet"
QTL_DIR = ROOT / "research" / "model_continuous" / "quote_time_log" / "log"
RESULTS_JSONL = ROOT / "research" / "forward_tracker" / "results.jsonl"
CANON_SPLIT = OUT / "fbq911_canonical_dec2026_split.json"
ODDS_DB = "file:/workspace/master-betting/data/odds_hist.db?mode=ro"
PREREG = json.loads((OUT / "fbq956_preregistration.json").read_text())

REPORT = OUT / "fbq956_stat_nhl_pp_promotion_inverse_hierarchical_eb.md"
JSON_OUT = OUT / "fbq956_stat_nhl_pp_promotion_inverse_hierarchical_eb.json"
PREDS_CSV = OUT / "fbq956_stat_nhl_pp_promotion_inverse_hierarchical_eb_preds.csv"

ET = ZoneInfo("America/New_York")
SEASONS = ["2023-24", "2024-25", "2025-26", "2026-27"]
FOLDS = [
    ("F1", ["2023-24"], "2024-25"),
    ("F2", ["2023-24", "2024-25"], "2025-26"),
    ("F3", ["2023-24", "2024-25", "2025-26"], "2026-27"),
]
B = int(PREREG.get("bootstrap_B", 1000))
RNG = np.random.default_rng(956)
EPS = 1e-6
PROMO_THR = 0.10
PROMO_LAST2_MIN = 0.15


# ----------------------------------------------------------------- helpers
def fee_per_dollar(a):
    a = np.asarray(a, float)
    return np.ceil(0.07 * a * (1.0 - a) * 100.0 - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, float), EPS, 1.0 - EPS)
    return np.log(p / (1.0 - p))


def brier_per_row(y, p):
    return (np.asarray(p, float) - np.asarray(y, float)) ** 2


def logloss_per_row(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), EPS, 1.0 - EPS)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def boot_ratio(num, den, clusters, B=B):
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    if C == 0:
        return np.array([]), [None, None], None
    num_g = np.bincount(codes, weights=num, minlength=C)
    den_g = np.bincount(codes, weights=den, minlength=C)
    idx = RNG.integers(0, C, size=(B, C))
    ns = num_g[idx].sum(axis=1)
    ds = den_g[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        st = np.where(ds > 0, ns / ds, np.nan)
    st = st[np.isfinite(st)]
    if len(st) == 0:
        return st, [None, None], None
    ci = [float(np.quantile(st, 0.025)), float(np.quantile(st, 0.975))]
    return st, ci, C


def boot_mean(vals, clusters, B=B):
    st, ci, C = boot_ratio(vals, np.ones(len(vals)), clusters, B)
    if len(st) == 0:
        return {"ci": [None, None], "p": None, "n_clusters": C}
    p = (float(np.sum(st <= 0)) + 1.0) / (len(st) + 1.0)
    return {"ci": ci, "p": p, "n_clusters": C}


def boot_improvement(diff, clusters, B=B):
    return boot_mean(np.asarray(diff, float), clusters, B)


def boot_roi(net, stake, clusters, B=B):
    st, ci, C = boot_ratio(net, stake, clusters, B)
    if len(st) == 0:
        return {"ci": [None, None], "p": None, "n_clusters": C}
    p = (float(np.sum(st <= 0)) + 1.0) / (len(st) + 1.0)
    return {"ci": ci, "p": p, "n_clusters": C}


def bh_holm(pvals):
    p = np.asarray([1.0 if v is None or not np.isfinite(v) else float(v) for v in pvals], float)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([])
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    q_sorted = ranked * m / np.arange(1, m + 1)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q = np.empty(m)
    q[order] = np.minimum(q_sorted, 1.0)
    h_sorted = np.maximum.accumulate((m - np.arange(1, m + 1) + 1) * ranked)
    h = np.empty(m)
    h[order] = np.minimum(h_sorted, 1.0)
    return q, h


def fit_offset_logit(X, y, offset, l2=1e-4):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    offset = np.asarray(offset, float)

    def obj(b):
        eta = offset + X @ b
        nll = float(np.mean(np.logaddexp(0.0, eta) - y * eta) + l2 * np.sum(b[1:] ** 2))
        p = expit(eta)
        grad = X.T @ (p - y) / len(y)
        grad[1:] += 2.0 * l2 * b[1:]
        return nll, grad

    res = minimize(obj, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B",
                   options={"maxiter": 500, "ftol": 1e-12, "gtol": 1e-8})
    return res.x, {"success": bool(res.success), "nll": float(res.fun)}


def predict_offset_logit(beta, X, offset):
    return np.clip(expit(np.asarray(offset, float) + np.asarray(X, float) @ np.asarray(beta, float)),
                   EPS, 1.0 - EPS)


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    s = s.lower().replace("-", " ").replace("'", "").replace(".", " ")
    return re.sub(r"\s+", " ", s).strip()


def name_key(s):
    n = norm_name(s)
    if not n:
        return "", ""
    parts = n.split()
    return parts[-1], parts[0][:1]


def am_to_dec(x):
    x = pd.to_numeric(x, errors="coerce")
    return np.where(x > 0, 1.0 + x / 100.0, 1.0 + 100.0 / (-x))


def jf(x):
    if x is None:
        return None
    try:
        x = float(x)
    except Exception:
        return None
    return x if np.isfinite(x) else None


# ----------------------------------------------------------------- consensus
def build_hist_consensus(con, market, sport="icehockey_nhl"):
    q = """SELECT event_id, commence_time, home, away, snapshot_ts, book, player,
                  line, over_price, under_price
           FROM prop_lines WHERE market=? AND sport=?"""
    od = pd.read_sql_query(q, con, params=(market, sport))
    meta = {"raw_rows": int(len(od))}
    od["od"] = am_to_dec(od["over_price"])
    od["ud"] = am_to_dec(od["under_price"])
    ok = np.isfinite(od["od"]) & np.isfinite(od["ud"]) & (od["od"] > 1) & (od["ud"] > 1)
    od = od[ok].copy()
    meta["valid_rows"] = int(len(od))
    od["io"] = 1.0 / od["od"]
    od["iu"] = 1.0 / od["ud"]
    od["snapshot_ts"] = od["snapshot_ts"].astype(str)
    od = od.sort_values("snapshot_ts").drop_duplicates(["event_id", "player", "line", "book"], keep="last")
    meta["dedup_rows"] = int(len(od))
    meta["books"] = int(od["book"].nunique())
    rows = []
    for (ev, pl, ln), x in od.groupby(["event_id", "player", "line"], sort=False):
        io = x["io"].to_numpy(float)
        iu = x["iu"].to_numpy(float)
        rows.append({
            "event_id": str(ev), "player": str(pl), "line": float(ln),
            "p_market_odds": float(np.median(io / (io + iu))),
            "ask_over": float(io.min()), "ask_under": float(iu.min()),
            "nbooks_odds": int(len(x)),
            "commence_time": x["commence_time"].iloc[0],
        })
    cons = pd.DataFrame(rows)
    cons["cross_spread"] = cons["ask_over"] + cons["ask_under"] - 1.0
    meta["consensus_rows"] = int(len(cons))
    meta["nbooks_ge2"] = int((cons["nbooks_odds"] >= 2).sum())
    meta["spread_le_005"] = int((cons["cross_spread"] <= 0.05).sum())
    return cons, meta


# ----------------------------------------------------------------- PP state
def build_state(ob):
    ob = ob.copy()
    ob["gid"] = ob["gid"].astype(str)
    ob["pid"] = ob["pid"].astype(str)
    ob["_dt"] = pd.to_datetime(ob["date_et"])
    ob = ob.sort_values(["pid", "_dt", "gid"]).reset_index(drop=True)
    ob["pp_share"] = np.where(ob["cur_toi"] > 0, np.clip(ob["cur_pp_toi"] / ob["cur_toi"], 0.0, 1.0), 0.0)
    ob["pp_toi"] = pd.to_numeric(ob["cur_pp_toi"], errors="coerce").fillna(0.0)
    ob["toi"] = pd.to_numeric(ob["cur_toi"], errors="coerce").fillna(0.0)
    ob["shifts"] = pd.to_numeric(ob["cur_shifts"], errors="coerce").fillna(0.0)
    g = ob.groupby("pid", sort=False)

    def roll_last2(s):
        return s.transform(lambda x: x.rolling(2, min_periods=2).mean())

    def roll_base10(s):
        return s.transform(lambda x: x.shift(3).rolling(10, min_periods=3).mean())

    def roll_prior10(s):
        return s.transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())

    ob["pp_share_last2"] = roll_last2(ob["pp_share"])
    ob["pp_share_base10"] = roll_base10(ob["pp_share"])
    ob["pp_share_jump"] = ob["pp_share_last2"] - ob["pp_share_base10"]
    ob["pp_share_base_1g_prior10"] = roll_prior10(ob["pp_share"])
    ob["pp_jump_1g"] = ob["pp_share"] - ob["pp_share_base_1g_prior10"]
    ob["pp_toi_last2"] = roll_last2(ob["pp_toi"])
    ob["pp_toi_base10"] = roll_base10(ob["pp_toi"])
    ob["pp_toi_jump"] = ob["pp_toi_last2"] - ob["pp_toi_base10"]
    # pp_toi per shift intensity
    ob["_pp_per_shift"] = np.where(ob["shifts"] > 0, ob["pp_toi"] / ob["shifts"], np.nan)
    pps = ob["_pp_per_shift"]
    ob["pps_last2"] = pps.groupby(ob["pid"]).transform(lambda x: x.rolling(2, min_periods=2).mean())
    ob["pps_base10"] = pps.groupby(ob["pid"]).transform(lambda x: x.shift(3).rolling(10, min_periods=3).mean())
    ob["pp_toi_per_shift_jump"] = ob["pps_last2"] - ob["pps_base10"]

    # rate features from outcomes
    for nm, val in [("points", ob["y_points"]), ("sog", ob["y_sog"])]:
        v = pd.to_numeric(val, errors="coerce").fillna(0.0)
        s2 = v.groupby(ob["pid"]).transform(lambda x: x.rolling(2, min_periods=2).sum())
        t2 = ob["toi"].groupby(ob["pid"]).transform(lambda x: x.rolling(2, min_periods=2).sum())
        s10 = v.groupby(ob["pid"]).transform(lambda x: x.shift(3).rolling(10, min_periods=3).sum())
        t10 = ob["toi"].groupby(ob["pid"]).transform(lambda x: x.shift(3).rolling(10, min_periods=3).sum())
        ob[f"{nm}_rate60_last2"] = np.where(t2 > 0, 60.0 * s2 / t2, np.nan)
        ob[f"{nm}_rate60_base10"] = np.where(t10 > 0, 60.0 * s10 / t10, np.nan)
    ob["toi_last2"] = roll_last2(ob["toi"])
    ob["toi_prior10"] = roll_prior10(ob["toi"])
    ob["toi_jump"] = ob["toi_last2"] - ob["toi_prior10"]

    # promotion events, thresholds
    valid = ob["pp_share_jump"].notna() & ob["pp_share_last2"].notna()
    ob["ev_T10"] = valid & (ob["pp_share_jump"] >= 0.10) & (ob["pp_share_last2"] >= 0.15)
    ob["ev_T05"] = valid & (ob["pp_share_jump"] >= 0.05) & (ob["pp_share_last2"] >= 0.10)
    ob["ev_T15"] = valid & (ob["pp_share_jump"] >= 0.15) & (ob["pp_share_last2"] >= 0.15)

    gg = ob.groupby("pid", sort=False)
    for tag in ["T10", "T05", "T15"]:
        ev = ob[f"ev_{tag}"].astype(float)
        sh = [ev.groupby(ob["pid"]).shift(k) for k in range(0, 5)]
        ob[f"promo5_{tag}"] = sum(s.fillna(0.0) for s in sh[:5]) > 0
        ob[f"promo3_{tag}"] = sum(s.fillna(0.0) for s in sh[:3]) > 0
        age = np.full(len(ob), np.nan)
        assigned = np.zeros(len(ob), dtype=bool)
        for k in range(0, 5):
            m = (~assigned) & (sh[k].fillna(0.0).to_numpy(float) > 0)
            age[m] = k
            assigned |= m
        ob[f"promo_age_{tag}"] = age

    # EB event table with next-game persistence (strictly observed future within data)
    ob["next_pp_share"] = gg["pp_share"].shift(-1)
    ob["next_date_et"] = gg["date_et"].shift(-1).astype(str)
    evT = ob[ob["ev_T10"]].copy()
    evT["persist"] = np.where(
        evT["next_pp_share"].notna() & evT["pp_share_base10"].notna(),
        (evT["next_pp_share"] >= evT["pp_share_base10"] + 0.5 * evT["pp_share_jump"]).astype(float),
        np.nan,
    )
    event_tbl = evT[["pid", "team", "date_et", "pp_share_jump", "pp_share_base10",
                     "next_pp_share", "next_date_et", "persist"]].copy()
    event_tbl["date_dt"] = pd.to_datetime(event_tbl["date_et"])

    keep = ["pid", "date_et", "_dt", "gid", "team", "opp", "season",
            "pp_share", "pp_share_last2", "pp_share_base10", "pp_share_jump",
            "pp_jump_1g", "pp_toi_last2", "pp_toi_base10", "pp_toi_jump",
            "pp_toi_per_shift_jump", "toi_last2", "toi_prior10", "toi_jump",
            "points_rate60_last2", "points_rate60_base10",
            "sog_rate60_last2", "sog_rate60_base10",
            "promo5_T10", "promo3_T10", "promo_age_T10",
            "promo5_T05", "promo3_T05", "promo5_T15"]
    st = ob[keep].copy()
    st = st.rename(columns={"promo5_T10": "promo5", "promo3_T10": "promo3",
                            "promo_age_T10": "promo_age",
                            "promo5_T05": "promo5_t05", "promo3_T05": "promo3_t05",
                            "promo5_T15": "promo5_t15"})
    return st, event_tbl


def attach_state(target, state):
    t = target.copy()
    t["pid"] = t["pid"].astype(str)
    date_col = "et_date" if "et_date" in t.columns else "date"
    t["_dt"] = pd.to_datetime(t[date_col].astype(str))
    t = t.sort_values(["_dt", "pid"]).reset_index(drop=True)
    st = state.drop(columns=["gid", "team", "opp", "season", "date_et"], errors="ignore").copy()
    st = st.rename(columns={c: f"_s_{c}" for c in st.columns if c not in ("pid", "_dt")})
    st = st.sort_values(["_dt", "pid"]).reset_index(drop=True)
    t = pd.merge_asof(t, st, on="_dt", by="pid", direction="backward",
                      allow_exact_matches=False, tolerance=pd.Timedelta(days=3650))
    for c in st.columns:
        if c in ("pid", "_dt"):
            continue
        t[c.replace("_s_", "")] = t[c]
    t = t.drop(columns=[c for c in t.columns if c.startswith("_s_")])
    return t


# ----------------------------------------------------------------- EB model
def _beta_binom_loglik(x, n, prior, k):
    a = k * prior
    b = k * (1.0 - prior)
    x = np.asarray(x, float)
    n = np.asarray(n, float)
    return float(np.sum(
        gammaln(n + 1) - gammaln(x + 1) - gammaln(n - x + 1)
        + gammaln(x + a) + gammaln(n - x + b) - gammaln(n + a + b)
        - gammaln(a) - gammaln(b) + gammaln(a + b)
    ))


def fit_eb(event_tbl, before_date):
    """Hierarchical beta-binomial EB: league -> team -> player posterior means."""
    ev = event_tbl[(event_tbl["date_et"] < str(before_date)) & event_tbl["persist"].notna()].copy()
    meta = {"n_events": int(len(ev)), "before": str(before_date)}
    kp_grid = [1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0, 200.0]
    kt_grid = [2.0, 5.0, 10.0, 20.0, 50.0, 100.0, 200.0]
    if len(ev) < 20:
        meta.update({"p0": 0.5, "kp": 10.0, "kt": 10.0, "fallback": True})
        return {"p0": 0.5, "team_post": {}, "player_post": {}, "team_n": {}, "player_n": {},
                "player_team": {}, "meta": meta}
    p0 = float(ev["persist"].mean())
    team_agg = ev.groupby("team")["persist"].agg(["sum", "count"])
    best_kt, best_ll = 20.0, -1e18
    for kt in kt_grid:
        ll = _beta_binom_loglik(team_agg["sum"].to_numpy(), team_agg["count"].to_numpy(), p0, kt)
        if ll > best_ll:
            best_ll, best_kt = ll, kt
    team_post = ((best_kt * p0 + team_agg["sum"]) / (best_kt + team_agg["count"])).to_dict()
    team_n = team_agg["count"].to_dict()
    # primary team per player (most recent event team)
    pt = ev.sort_values("date_et").groupby("pid")["team"].last().to_dict()
    ev["team_post"] = ev["team"].map(team_post).fillna(p0)
    player_agg = ev.groupby("pid").agg(sum=("persist", "sum"), count=("persist", "count"),
                                       team_post=("team_post", "last"))
    # residual player deviations around team posterior: estimate kp via marginal likelihood
    best_kp, best_pll = 10.0, -1e18
    for kp in kp_grid:
        ll = 0.0
        for _, row in player_agg.iterrows():
            n = row["count"]
            x = row["sum"]
            pr = np.clip(row["team_post"], 0.02, 0.98)
            a = kp * pr
            b = kp * (1.0 - pr)
            ll += (gammaln(n + 1) - gammaln(x + 1) - gammaln(n - x + 1)
                   + gammaln(x + a) + gammaln(n - x + b) - gammaln(n + a + b)
                   - gammaln(a) - gammaln(b) + gammaln(a + b))
        if ll > best_pll:
            best_pll, best_kp = ll, kp
    player_post = {
        pid: float((best_kp * row["team_post"] + row["sum"]) / (best_kp + row["count"]))
        for pid, row in player_agg.iterrows()
    }
    meta.update({"p0": p0, "kt": best_kt, "kp": best_kp,
                 "team_ll": best_ll, "player_ll": best_pll,
                 "n_teams": int(team_agg.shape[0]), "n_players": int(player_agg.shape[0]),
                 "fallback": False})
    return {"p0": p0, "team_post": team_post, "player_post": player_post,
            "team_n": team_n, "player_n": player_agg["count"].to_dict(),
            "player_team": pt, "meta": meta}


def apply_eb(df, eb):
    d = df.copy()
    pid = d["pid"].astype(str)
    team = d["team"].astype(str)
    d["eb_team"] = team.map(eb["team_post"]).fillna(eb["p0"]).astype(float)
    d["eb_player"] = pid.map(eb["player_post"])
    # players with events not in train: use team posterior; players never seen: league p0
    d["eb_player"] = d["eb_player"].fillna(d["eb_team"])
    d["eb_team_n"] = team.map(eb["team_n"]).fillna(0.0).astype(float)
    d["eb_player_n"] = pid.map(eb["player_n"]).fillna(0.0).astype(float)
    return d


# ----------------------------------------------------------------- features / models
BASE_COLS = ["promo5", "shot_not_rising", "promo5_x_not_rising", "promo_age_f",
             "eb_player", "pp_share_base10", "points_rate60_base10", "toi_prior10",
             "pos_D", "home", "b2b"]
MODELS = {
    "M0_market": [],
    "M1_EB_min": ["promo5", "shot_not_rising", "promo5_x_not_rising", "eb_player"],
    "M2_EB_controls": BASE_COLS,
}
FEAT_ADD = {
    "C1_eb_team_persist": "eb_team",
    "C2_pp_toi_per_shift_jump": "pp_toi_per_shift_jump",
    "C3_opp_pens_drawn": "opp_pens_drawn",
    "C4_promo_x_b2b": "promo5_x_b2b",
    "C5_iff_share_jump": "iff_share_jump",
}


def prep_feature_frame(df, market_stat):
    d = df.copy()
    d["promo5"] = pd.to_numeric(d["promo5"], errors="coerce").fillna(0.0).astype(float)
    d["promo3"] = pd.to_numeric(d["promo3"], errors="coerce").fillna(0.0).astype(float)
    d["promo5_t05"] = pd.to_numeric(d["promo5_t05"], errors="coerce").fillna(0.0).astype(float)
    d["promo3_t05"] = pd.to_numeric(d["promo3_t05"], errors="coerce").fillna(0.0).astype(float)
    d["promo5_t15"] = pd.to_numeric(d["promo5_t15"], errors="coerce").fillna(0.0).astype(float)
    d["promo_age_f"] = pd.to_numeric(d["promo_age"], errors="coerce").fillna(9.0).astype(float)
    for c in ["pp_share_base10", "pp_share_jump", "toi_prior10", "points_rate60_base10",
              "sog_rate60_base10", "points_rate60_last2", "sog_rate60_last2",
              "pp_toi_per_shift_jump", "toi_jump"]:
        d[c] = pd.to_numeric(d.get(c), errors="coerce")
    for c in ["pos_D", "home", "b2b"]:
        d[c] = pd.to_numeric(d.get(c), errors="coerce").fillna(0.0).astype(float)
    for c in ["adv_icf60_5", "adv_icf60_10", "adv_iff60_5", "adv_iff60_10",
              "opp_pens_drawn", "opp_ppg_for", "player_rest"]:
        d[c] = pd.to_numeric(d.get(c), errors="coerce")
    d["shot_jump"] = d["adv_icf60_5"] - d["adv_icf60_10"]
    d["iff_share_jump"] = d["adv_iff60_5"] - d["adv_iff60_10"]
    # shot_not_rising: primary from adv_icf; fallback from outcome SOG rates when missing
    fallback = (d[f"{market_stat}_rate60_last2"] <= d[f"{market_stat}_rate60_base10"]).astype(float)
    primary = (d["adv_icf60_5"] <= d["adv_icf60_10"]).astype(float)
    d["shot_not_rising"] = np.where(d["adv_icf60_5"].notna() & d["adv_icf60_10"].notna(),
                                    primary, fallback).astype(float)
    d["shot_feature_available"] = (d["adv_icf60_5"].notna() & d["adv_icf60_10"].notna()).astype(float)
    d["promo5_x_not_rising"] = d["promo5"] * d["shot_not_rising"]
    d["promo5_x_b2b"] = d["promo5"] * d["b2b"]
    return d


def fit_predict_models(train_df, test_df, model_cols, l2=1e-4):
    med = {}
    for c in set(sum(model_cols.values(), []) + list(FEAT_ADD.values())):
        v = pd.to_numeric(train_df[c], errors="coerce") if c in train_df.columns else pd.Series(dtype=float)
        med[c] = float(v.median()) if len(v) and v.notna().any() else 0.0
    mu, sd = {}, {}
    all_cols = set(sum(model_cols.values(), []) + list(FEAT_ADD.values()))
    for c in all_cols:
        v = pd.to_numeric(train_df[c], errors="coerce").fillna(med[c])
        mu[c] = float(v.mean())
        s = float(v.std(ddof=0))
        sd[c] = s if s > 0 else 1.0

    def Z(df, c):
        v = pd.to_numeric(df[c], errors="coerce").fillna(med[c]).astype(float)
        return ((v - mu[c]) / sd[c]).to_numpy(float)

    ytr = train_df["y"].to_numpy(float)
    off_tr = logit(train_df["market_p"].to_numpy(float))
    off_te = logit(test_df["market_p"].to_numpy(float))
    preds, fits = {}, {}

    def fit_one(cols):
        Xtr = np.ones((len(train_df), 1 + len(cols)))
        Xte = np.ones((len(test_df), 1 + len(cols)))
        for j, c in enumerate(cols):
            Xtr[:, j + 1] = Z(train_df, c)
            Xte[:, j + 1] = Z(test_df, c)
        beta, diag = fit_offset_logit(Xtr, ytr, off_tr, l2=l2)
        return predict_offset_logit(beta, Xte, off_te), beta, diag

    for name, cols in model_cols.items():
        if name == "M0_market":
            preds[name] = np.clip(test_df["market_p"].to_numpy(float), EPS, 1.0 - EPS)
            fits[name] = {"cols": [], "note": "market baseline"}
            continue
        p, beta, diag = fit_one(cols)
        preds[name] = p
        fits[name] = {"beta": [float(b) for b in beta], **diag, "cols": cols}
    for fname, col in FEAT_ADD.items():
        cols = model_cols["M2_EB_controls"] + [col]
        p, beta, diag = fit_one(cols)
        preds[f"FT_{fname}"] = p
        fits[f"FT_{fname}"] = {"beta": [float(b) for b in beta], **diag, "cols": cols}
    return preds, fits


def add_bets(df, stat):
    """Under/over bet tables from real-vig consensus asks."""
    d = df.copy()
    ask_u = pd.to_numeric(d["ask_under"], errors="coerce")
    ask_o = pd.to_numeric(d["ask_over"], errors="coerce")
    d["fee_under"] = fee_per_dollar(ask_u)
    d["fee_over"] = fee_per_dollar(ask_o)
    d["hit_under"] = 1.0 - d["y"].astype(float)
    d["hit_over"] = d["y"].astype(float)
    d["net_under"] = d["hit_under"] - ask_u - d["fee_under"]
    d["stake_under"] = ask_u + d["fee_under"]
    d["net_over"] = d["hit_over"] - ask_o - d["fee_over"]
    d["stake_over"] = ask_o + d["fee_over"]
    d["eligible"] = ((d["cross_spread"] <= 0.05) & ask_u.between(0.01, 0.99) & ask_o.between(0.01, 0.99)).astype(float)
    return d


def roi_cell(sel, side, model_name, cell_name):
    if len(sel) < 1:
        return {"model": model_name, "cell": cell_name, "side": side, "n": 0, "n_games": 0,
                "n_dates": 0, "mean_ask": None, "hit_rate": None, "roi_pre_fee": None,
                "roi_post_fee": None, "roi_game_ci": [None, None], "roi_date_ci": [None, None],
                "p_roi_game": None, "p_roi_date": None}
    ask = sel[f"ask_{side}"].to_numpy(float)
    hit = sel[f"hit_{side}"].to_numpy(float)
    net = sel[f"net_{side}"].to_numpy(float)
    stake = sel[f"stake_{side}"].to_numpy(float)
    roi_pre = float((hit - ask).sum() / ask.sum()) if ask.sum() > 0 else None
    roi_post = float(net.sum() / stake.sum()) if stake.sum() > 0 else None
    bg = boot_roi(net, stake, sel["gid"].astype(str).to_numpy())
    bd = boot_roi(net, stake, sel["et_date"].astype(str).to_numpy())
    return {
        "model": model_name, "cell": cell_name, "side": side,
        "n": int(len(sel)), "n_games": int(sel["gid"].astype(str).nunique()),
        "n_dates": int(sel["et_date"].astype(str).nunique()),
        "mean_ask": float(ask.mean()), "hit_rate": float(hit.mean()),
        "roi_pre_fee": roi_pre, "roi_post_fee": roi_post,
        "roi_game_ci": bg["ci"], "roi_date_ci": bd["ci"],
        "p_roi_game": bg["p"], "p_roi_date": bd["p"],
    }


def placebo_test(sel, pool, side, seed=1, Bp=500):
    if len(sel) < 5:
        return {"placebo_mean_roi": None, "placebo_95": None, "p_perm": None, "n_perm": 0}
    rng = np.random.default_rng(956000 + seed)
    p = pool[pool["side"] == side] if "side" in pool.columns else pool
    if len(p) == 0:
        p = pool
    roi_sel = float(sel[f"net_{side}"].sum() / sel[f"stake_{side}"].sum())
    cask = p[f"ask_{side}"].to_numpy(float)
    cnet = p[f"net_{side}"].to_numpy(float)
    cstake = p[f"stake_{side}"].to_numpy(float)
    tot_net = np.zeros(Bp)
    tot_stake = np.zeros(Bp)
    for i in range(len(sel)):
        a = float(sel[f"ask_{side}"].iloc[i])
        idx = np.where(np.abs(cask - a) <= 0.02)[0]
        if len(idx) == 0:
            idx = np.where(np.abs(cask - a) <= 0.05)[0]
        if len(idx) == 0:
            idx = np.arange(len(cask))
        pick = rng.choice(idx, size=Bp, replace=True)
        tot_net += cnet[pick]
        tot_stake += cstake[pick]
    draws = tot_net / tot_stake
    p_perm = float((np.sum(draws >= roi_sel) + 1.0) / (Bp + 1.0))
    return {"placebo_mean_roi": float(draws.mean()),
            "placebo_95": [float(np.quantile(draws, 0.025)), float(np.quantile(draws, 0.975))],
            "p_perm": p_perm, "n_perm": int(Bp)}


# ----------------------------------------------------------------- main
def main():
    ledger = []

    def add_ledger(kind, model, slice_name, metric, n, value, ci_game, ci_date, p_game, p_date, cell=None):
        pg = p_game if (p_game is not None and np.isfinite(p_game)) else 1.0
        pd_ = p_date if (p_date is not None and np.isfinite(p_date)) else 1.0
        ledger.append({
            "kind": kind, "model": model, "slice": slice_name, "cell": cell,
            "metric": metric, "n": int(n), "value": jf(value),
            "ci_game": ci_game, "ci_date": ci_date,
            "p_game": jf(p_game), "p_date": jf(p_date),
            "p_cons": float(max(pg, pd_)),
        })

    print("[1/7] loading outcomes and building strictly-prior PP state...")
    ob = pd.read_parquet(OUTCOMES, columns=["gid", "pid", "date_et", "season", "team", "opp",
                                            "y_goals", "y_assists", "y_points", "y_sog",
                                            "cur_toi", "cur_pp_toi", "cur_shifts"])
    state, event_tbl = build_state(ob)
    audit = {
        "outcomes_rows": int(len(ob)),
        "outcomes_seasons": {str(k): int(v) for k, v in ob["season"].value_counts().sort_index().items()},
        "outcomes_date_range": [str(ob["date_et"].min()), str(ob["date_et"].max())],
        "promo_events_T10": int(ob.loc[state.set_index(["pid", "gid"]).index.isin([])].shape[0]) if False else int(len(event_tbl)),
        "promo_event_persistence_rate": float(event_tbl["persist"].mean()) if event_tbl["persist"].notna().any() else None,
        "event_tbl_players": int(event_tbl["pid"].nunique()),
        "event_tbl_teams": int(event_tbl["team"].nunique()),
    }

    print("[2/7] loading pregame nhl_feat columns...")
    feat_cols = ["gid", "pid", "date_et", "season", "team", "opp", "pos_D", "home", "rest", "b2b",
                 "adv_icf60_5", "adv_icf60_10", "adv_iff60_5", "adv_iff60_10",
                 "shifts_ma10", "shifts_ewm5", "pp_toi_ma10", "adv_pp_share5", "adv_pp_share10",
                 "player_rest", "opp_pens_drawn", "opp_ppg_for", "opp_ppg_against"]
    feat = pd.read_parquet(NHL_FEAT, columns=feat_cols)
    feat["gid"] = feat["gid"].astype(str)
    feat["pid"] = feat["pid"].astype(str)
    feat["_fdt"] = pd.to_datetime(feat["date_et"])
    # leakage sanity: corr with same-game vs next-game SOG
    ob2 = ob.copy()
    ob2["gid"] = ob2["gid"].astype(str)
    ob2["pid"] = ob2["pid"].astype(str)
    lc = feat.merge(ob2[["gid", "pid", "y_sog"]], on=["gid", "pid"], how="inner")
    lc = lc.sort_values(["pid", "date_et", "gid"])
    lc["y_sog_prev"] = lc.groupby("pid")["y_sog"].shift(1)
    lc["y_sog_next"] = lc.groupby("pid")["y_sog"].shift(-1)
    audit["shot_attempt_leak_check"] = {
        "corr_adv_icf60_5_vs_same_game_y_sog": float(lc["adv_icf60_5"].corr(lc["y_sog"])),
        "corr_adv_icf60_5_vs_prev_game_y_sog": float(lc["adv_icf60_5"].corr(lc["y_sog_prev"])),
        "corr_adv_icf60_5_vs_next_game_y_sog": float(lc["adv_icf60_5"].corr(lc["y_sog_next"])),
        "n": int(lc["adv_icf60_5"].notna().sum()),
    }
    del lc

    print("[3/7] building historical real-vig panels (points + sog)...")
    con = sqlite3.connect(ODDS_DB, uri=True)
    con.execute("PRAGMA query_only=ON")
    fs = pd.read_parquet(FS_FEAT)
    fs["gid"] = fs["gid"].astype(str)
    fs["pid"] = fs["pid"].astype(str)
    fs["date"] = fs["date"].astype(str)
    fs["event_id"] = fs["event_id"].astype(str)
    fs = fs[fs["modal"] == True].copy()  # noqa: E712
    fs = fs[~fs["date"].isin(["2026-11-28", "2026-11-29"])].copy()

    panels = {}
    cons_meta = {}
    for stat, market in [("points", "player_points"), ("sog", "player_shots_on_goal")]:
        cons, cm = build_hist_consensus(con, market)
        cons_meta[stat] = cm
        hp = fs[fs["stat"] == stat].copy()
        hp = hp.merge(cons, on=["event_id", "player", "line"], how="left")
        matched = float(hp["p_market_odds"].notna().mean())
        corr = float(hp["market_p"].corr(hp["p_market_odds"])) if "market_p" in hp else None
        mae = float((hp["market_p"] - hp["p_market_odds"]).abs().mean()) if "market_p" in hp else None
        hp = hp[hp["p_market_odds"].notna()].copy()
        hp["market_p"] = hp["p_market_odds"].astype(float)
        hp["ask_over"] = hp["ask_over"].astype(float)
        hp["ask_under"] = hp["ask_under"].astype(float)
        hp["cross_spread"] = hp["cross_spread"].astype(float)
        hp["y"] = (pd.to_numeric(hp["actual"], errors="coerce") > pd.to_numeric(hp["line"], errors="coerce")).astype(float)
        hp["et_date"] = hp["date"].astype(str)
        oteam = ob[["gid", "pid", "team", "opp"]].drop_duplicates(["gid", "pid"]).copy()
        oteam["gid"] = oteam["gid"].astype(str)
        oteam["pid"] = oteam["pid"].astype(str)
        hp = hp.merge(oteam, on=["gid", "pid"], how="left")
        hp = attach_state(hp, state)
        hp = hp.merge(feat.drop(columns=["date_et", "season", "team", "opp"], errors="ignore"),
                      on=["gid", "pid"], how="left", suffixes=("", "_feat"))
        hp = prep_feature_frame(hp, stat)
        hp = add_bets(hp, stat)
        panels[stat] = hp
        audit[f"panel_{stat}"] = {
            "rows_matched": int(len(hp)), "consensus_meta": cm,
            "matched_frac": matched, "market_p_corr_vs_fs": corr, "market_p_mae_vs_fs": mae,
            "seasons": {str(k): int(v) for k, v in hp["season"].value_counts().sort_index().items()},
            "dates": int(hp["et_date"].nunique()), "games": int(hp["gid"].nunique()),
            "promo5_rows": int(hp["promo5"].sum()),
            "promo5_notrising_rows": int(((hp["promo5"] == 1) & (hp["shot_not_rising"] == 1)).sum()),
            "shot_feature_available_frac": float(hp["shot_feature_available"].mean()),
            "spread_le_005_rows": int((hp["cross_spread"] <= 0.05).sum()),
            "nov28_29_rows": int(hp["date"].isin(["2026-11-28", "2026-11-29"]).sum()),
            "translated_main_fair_rows": 0,
        }
    con.close()

    print("[4/7] historical walk-forward folds, EB models, ROI cells...")
    results = {"audit": audit, "folds": {}, "roi_cells": {}, "placebos": {},
               "model_metrics": {}, "feature_discovery": {}, "primary": {}}
    oos_all = []
    for stat in ["points", "sog"]:
        hp = panels[stat]
        oos_parts = []
        fold_meta = []
        for fi, (fname, train_seasons, test_season) in enumerate(FOLDS):
            tr = hp[hp["season"].isin(train_seasons)].copy()
            te = hp[hp["season"] == test_season].copy()
            if len(te) == 0:
                continue
            before = str(te["et_date"].min())
            eb = fit_eb(event_tbl, before)
            tr = apply_eb(tr, eb)
            te = apply_eb(te, eb)
            preds, fits = fit_predict_models(tr, te, MODELS, l2=1e-3)
            for m, p in preds.items():
                te[f"p_{m}"] = p
            te["fold"] = f"{fname}:{test_season}"
            te["market_stat"] = stat
            oos_parts.append(te)
            overlap = len(set(tr["gid"]) & set(te["gid"]))
            fold_meta.append({
                "fold": fname, "train_seasons": train_seasons, "test_season": test_season,
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "n_test_games": int(te["gid"].nunique()), "n_test_dates": int(te["et_date"].nunique()),
                "gid_overlap": int(overlap), "eb_before": before,
                "eb_meta": eb["meta"],
                "promo5_test": int(te["promo5"].sum()),
                "promo5_notrising_test": int(((te["promo5"] == 1) & (te["shot_not_rising"] == 1)).sum()),
            })
        if not oos_parts:
            continue
        oos = pd.concat(oos_parts, ignore_index=True)
        oos_all.append(oos)
        results["folds"][stat] = fold_meta

        # --- model proper score metrics (pooled and per season) ---
        mrows = []
        slices = [(f":{s}", oos[oos["season"] == s]) for s in SEASONS if (oos["season"] == s).any()] + [("pooled", oos)]
        for mname in list(MODELS.keys()) + [f"FT_{k}" for k in FEAT_ADD.keys()]:
            pcol = f"p_{mname}"
            if pcol not in oos.columns:
                continue
            for sname, df in slices:
                if len(df) == 0:
                    continue
                y = df["y"].to_numpy(float)
                pm = df[pcol].to_numpy(float)
                base = df["market_p"].to_numpy(float)
                imp_br = brier_per_row(y, base) - brier_per_row(y, pm)
                imp_ll = logloss_per_row(y, base) - logloss_per_row(y, pm)
                bg = boot_improvement(imp_br, df["gid"].astype(str).to_numpy())
                bd = boot_improvement(imp_br, df["et_date"].astype(str).to_numpy())
                lg = boot_improvement(imp_ll, df["gid"].astype(str).to_numpy())
                ld = boot_improvement(imp_ll, df["et_date"].astype(str).to_numpy())
                row = {
                    "market": stat, "model": mname, "slice": sname, "n": int(len(df)),
                    "brier_model": float(brier_per_row(y, pm).mean()),
                    "brier_market": float(brier_per_row(y, base).mean()),
                    "brier_improvement": float(imp_br.mean()),
                    "brier_ci_game": bg["ci"], "brier_ci_date": bd["ci"],
                    "p_brier_game": bg["p"], "p_brier_date": bd["p"],
                    "logloss_model": float(logloss_per_row(y, pm).mean()),
                    "logloss_market": float(logloss_per_row(y, base).mean()),
                    "logloss_improvement": float(imp_ll.mean()),
                    "logloss_ci_game": lg["ci"], "logloss_ci_date": ld["ci"],
                    "p_logloss_game": lg["p"], "p_logloss_date": ld["p"],
                }
                mrows.append(row)
                if sname == "pooled" or mname in ("M1_EB_min", "M2_EB_controls"):
                    add_ledger("model_vs_market", f"{stat}:{mname}", sname, "brier", len(df),
                               float(imp_br.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"])
                    add_ledger("model_vs_market", f"{stat}:{mname}", sname, "logloss", len(df),
                               float(imp_ll.mean()), lg["ci"], ld["ci"], lg["p"], ld["p"])
        results["model_metrics"][stat] = mrows

        # --- feature discovery vs M2 (pooled) ---
        frows = []
        for fname, col in FEAT_ADD.items():
            ft_key = f"FT_{fname}"
            for sname, df in slices:
                if sname != "pooled" or f"p_{ft_key}" not in df.columns:
                    continue
                y = df["y"].to_numpy(float)
                pm = df[f"p_{ft_key}"].to_numpy(float)
                base = df["p_M2_EB_controls"].to_numpy(float)
                imp_br = brier_per_row(y, base) - brier_per_row(y, pm)
                imp_ll = logloss_per_row(y, base) - logloss_per_row(y, pm)
                bg = boot_improvement(imp_br, df["gid"].astype(str).to_numpy())
                bd = boot_improvement(imp_br, df["et_date"].astype(str).to_numpy())
                lg = boot_improvement(imp_ll, df["gid"].astype(str).to_numpy())
                ld = boot_improvement(imp_ll, df["et_date"].astype(str).to_numpy())
                frows.append({
                    "market": stat, "candidate": fname, "col": col, "n": int(len(df)),
                    "brier_improvement_vs_M2": float(imp_br.mean()),
                    "brier_ci_game": bg["ci"], "brier_ci_date": bd["ci"],
                    "p_brier_game": bg["p"], "p_brier_date": bd["p"],
                    "logloss_improvement_vs_M2": float(imp_ll.mean()),
                    "logloss_ci_game": lg["ci"], "logloss_ci_date": ld["ci"],
                    "p_logloss_game": lg["p"], "p_logloss_date": ld["p"],
                })
                add_ledger("feature_discovery", f"{stat}:{fname}", "pooled", "brier_vs_M2",
                           len(df), float(imp_br.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"])
                add_ledger("feature_discovery", f"{stat}:{fname}", "pooled", "logloss_vs_M2",
                           len(df), float(imp_ll.mean()), lg["ci"], ld["ci"], lg["p"], ld["p"])
        results["feature_discovery"][stat] = frows

        # --- ROI cells (fixed rule, no model selection) ---
        cells = []
        el = oos[oos["eligible"] == 1].copy()
        cell_defs = [
            ("P1_primary_notrising_under", (el["promo5"] == 1) & (el["shot_not_rising"] == 1), "under"),
            ("P1_primary_notrising_over", (el["promo5"] == 1) & (el["shot_not_rising"] == 1), "over"),
            ("promo5_all_under", (el["promo5"] == 1), "under"),
            ("promo5_rising_under", (el["promo5"] == 1) & (el["shot_not_rising"] == 0), "under"),
            ("promo3_notrising_under", (el["promo3"] == 1) & (el["shot_not_rising"] == 1), "under"),
            ("promo5_t05_notrising_under", (el["promo5_t05"] == 1) & (el["shot_not_rising"] == 1), "under"),
            ("nonpromo_all_under", (el["promo5"] == 0), "under"),
        ]
        for cname, mask, side in cell_defs:
            sel = el[mask].copy()
            cm = roi_cell(sel, side, "fixed_rule", cname)
            cm["market"] = stat
            cells.append(cm)
            add_ledger("roi_fixed", f"{stat}:{cname}", "pooled", f"roi_{side}",
                       cm["n"], cm["roi_post_fee"], cm["roi_game_ci"], cm["roi_date_ci"],
                       cm["p_roi_game"], cm["p_roi_date"], cell=cname)
            # per-fold direction consistency for the primary cell
            if cname == "P1_primary_notrising_under":
                fold_roi = []
                for fn in oos["fold"].unique():
                    sub = sel[sel["fold"] == fn]
                    if len(sub):
                        fold_roi.append({
                            "fold": fn, "n": int(len(sub)),
                            "n_dates": int(sub["et_date"].nunique()),
                            "roi_post_fee": float(sub[f"net_{side}"].sum() / sub[f"stake_{side}"].sum()),
                            "hit_rate": float(sub[f"hit_{side}"].mean()),
                            "mean_ask": float(sub[f"ask_{side}"].mean()),
                        })
                    else:
                        fold_roi.append({"fold": fn, "n": 0, "roi_post_fee": None})
                results["primary"][f"{stat}_fold_roi"] = fold_roi
        results["roi_cells"][stat] = cells

        # price-matched placebo for primary cell (pool = all eligible under bets)
        prim = el[(el["promo5"] == 1) & (el["shot_not_rising"] == 1)].copy()
        pl = placebo_test(prim, el, "under", seed=10 + (1 if stat == "sog" else 0))
        results["placebos"][stat] = pl
        add_ledger("placebo", f"{stat}:P1_primary_notrising_under", "pooled", "p_perm",
                   len(prim), pl.get("placebo_mean_roi"), None, None, pl.get("p_perm"), pl.get("p_perm"),
                   cell="placebo")

        # over-under residual event study (hit_over - market_p) primary cell
        resid = []
        for cname, mask in [
            ("promo5_notrising", (el["promo5"] == 1) & (el["shot_not_rising"] == 1)),
            ("promo5_all", (el["promo5"] == 1)),
            ("promo5_rising", (el["promo5"] == 1) & (el["shot_not_rising"] == 0)),
            ("nonpromo_all", (el["promo5"] == 0)),
        ]:
            sub = el[mask]
            if len(sub) == 0:
                continue
            r = sub["y"].to_numpy(float) - sub["market_p"].to_numpy(float)
            bg = boot_mean(r, sub["gid"].astype(str).to_numpy())
            bd = boot_mean(r, sub["et_date"].astype(str).to_numpy())
            resid.append({
                "market": stat, "cell": cname, "n": int(len(sub)),
                "n_games": int(sub["gid"].nunique()), "n_dates": int(sub["et_date"].nunique()),
                "hit_over": float(sub["y"].mean()), "mean_market_p": float(sub["market_p"].mean()),
                "residual_over": float(r.mean()),
                "residual_ci_game": bg["ci"], "residual_ci_date": bd["ci"],
                "p_residual_game": bg["p"], "p_residual_date": bd["p"],
            })
            add_ledger("residual", f"{stat}:{cname}", "pooled", "hit_minus_market",
                       len(sub), float(r.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"], cell=cname)
        results[f"residuals_{stat}"] = resid

        # primary cell aggregate detail
        prim_roi = [c for c in cells if c["cell"] == "P1_primary_notrising_under"][0]
        results["primary"][f"{stat}_pooled"] = prim_roi
        results["primary"][f"{stat}_placebo"] = pl
        results["primary"][f"{stat}_n_eligible"] = int(len(el))
    pd.concat(oos_all, ignore_index=True).to_pickle(WORK / "hist_oos.pkl")

    print("[5/7] Dec-2026 F3 Kalshi KXNHLPTS execution check...")
    f3_res = {"stage": "not_run"}
    try:
        f3_res = run_f3(ledger, add_ledger, state, event_tbl)
    except Exception as e:
        import traceback
        f3_res = {"stage": "error", "error": str(e), "traceback": traceback.format_exc()[-2000:]}
        print("F3 error:", e)
    results["f3"] = f3_res

    # multiplicity across full ledger
    qs, hs = bh_holm([r["p_cons"] for r in ledger])
    for r, q, h in zip(ledger, qs, hs):
        r["bh_q"] = float(q)
        r["holm_p"] = float(h)
    results["ledger_n"] = int(len(ledger))
    results["ledger_min_bh_q"] = float(np.min(qs)) if len(qs) else None
    results["ledger_min_holm_p"] = float(np.min(hs)) if len(hs) else None
    results["ledger_count_bh_le_005"] = int(np.sum(qs <= 0.05)) if len(qs) else 0
    results["ledger_count_holm_le_005"] = int(np.sum(hs <= 0.05)) if len(hs) else 0
    results["ledger"] = ledger

    # primary-cell multiplicity entries
    for stat in ["points", "sog"]:
        for r in ledger:
            if r["kind"] == "roi_fixed" and r["cell"] == "P1_primary_notrising_under" and r["model"].startswith(stat + ":"):
                results["primary"][f"{stat}_bh_q"] = r["bh_q"]
                results["primary"][f"{stat}_holm_p"] = r["holm_p"]

    # ---------------- verdict
    def eval_primary(stat):
        p = results["primary"].get(f"{stat}_pooled")
        pl = results["primary"].get(f"{stat}_placebo") or {}
        if not p:
            return {"edge": False, "deployable_fix": False, "reason": "no primary cell"}
        n = p["n"]
        n_dates = p["n_dates"]
        roi = p["roi_post_fee"]
        ci_g = p["roi_game_ci"][0] if p["roi_game_ci"] else None
        ci_d = p["roi_date_ci"][0] if p["roi_date_ci"] else None
        q = results["primary"].get(f"{stat}_bh_q")
        h = results["primary"].get(f"{stat}_holm_p")
        fold_roi = results["primary"].get(f"{stat}_fold_roi", [])
        fold_pos = sum(1 for f in fold_roi if f.get("roi_post_fee") is not None and f["roi_post_fee"] > 0)
        fold_n = sum(1 for f in fold_roi if f.get("roi_post_fee") is not None)
        # model vs market proper scores pooled
        mm = [m for m in results["model_metrics"].get(stat, []) if m["slice"] == "pooled"]
        eb_best = None
        for m in mm:
            if m["model"] == "M2_EB_controls":
                eb_best = m
        beats_b1 = bool(eb_best and eb_best["brier_improvement"] > 0 and eb_best["logloss_improvement"] > 0)
        # F3 Kalshi mid beat
        beats_kalshi = None
        if isinstance(f3_res, dict) and f3_res.get("models"):
            km = f3_res["models"].get("M2_EB_controls")
            if km:
                beats_kalshi = bool(km.get("brier_improvement_vs_mid", 0) > 0 and km.get("logloss_improvement_vs_mid", 0) > 0)
        gate_roi = bool(roi is not None and roi > 0 and ci_g is not None and ci_g > 0 and
                        ci_d is not None and ci_d > 0 and q is not None and q <= 0.05 and
                        h is not None and h <= 0.05 and n >= 50 and n_dates >= 15)
        gate_folds = bool(fold_n > 0 and fold_pos == fold_n)
        gate_model = bool(beats_b1 and beats_kalshi is True)
        edge = bool(gate_roi and gate_folds and gate_model)
        return {
            "edge": edge, "deployable_fix": False,
            "gate_roi": gate_roi, "gate_folds_consistent": gate_folds,
            "fold_positive": f"{fold_pos}/{fold_n}",
            "gate_model_beats_b1_close": beats_b1, "gate_model_beats_kalshi_mid": beats_kalshi,
            "roi": roi, "roi_ci_game_low": ci_g, "roi_ci_date_low": ci_d,
            "bh_q": q, "holm_p": h, "n": n, "n_dates": n_dates,
            "placebo_p": pl.get("p_perm"),
        }

    vp = eval_primary("points")
    vs = eval_primary("sog")
    results["primary_verdict_points"] = vp
    results["primary_verdict_sog"] = vs

    f3_ok = isinstance(f3_res, dict) and f3_res.get("stage") == "ok"
    verdict = "NO EDGE"
    if vp.get("edge") or vs.get("edge"):
        verdict = "EDGE"
    elif not f3_ok and (vp.get("n", 0) < 50 or vs.get("n", 0) < 50):
        verdict = "INCONCLUSIVE"
    results["verdict"] = verdict
    results["EDGE"] = verdict == "EDGE"
    results["DEPLOYABLE_FIX"] = False
    results["confidence"] = "moderate-high" if verdict == "NO EDGE" else "moderate"

    # outputs
    print("[6/7] writing JSON + report...")
    JSON_OUT.write_text(json.dumps(results, indent=1, default=str))
    write_report(results, vp, vs, f3_res)
    # preds CSV only if EDGE or DEPLOYABLE FIX
    if verdict in ("EDGE", "DEPLOYABLE FIX"):
        hp = pd.read_pickle(WORK / "hist_oos.pkl")
        cols = ["market_stat", "fold", "et_date", "gid", "pid", "player", "line", "y",
                "market_p", "ask_over", "ask_under", "cross_spread", "promo5", "shot_not_rising",
                "p_M1_EB_min", "p_M2_EB_controls", "eb_player", "eb_team"]
        hp[[c for c in cols if c in hp.columns]].to_csv(PREDS_CSV, index=False)
    print("[7/7] done. verdict:", verdict)
    print(json.dumps({
        "verdict": verdict,
        "points_primary": vp,
        "sog_primary": vs,
        "ledger_n": results["ledger_n"],
        "min_bh_q": results["ledger_min_bh_q"],
        "min_holm_p": results["ledger_min_holm_p"],
        "f3_stage": f3_res.get("stage") if isinstance(f3_res, dict) else None,
    }, indent=1, default=str))


# ----------------------------------------------------------------- F3 Kalshi
def run_f3(ledger, add_ledger, state, event_tbl):
    f3_audit = {}
    snap_files = sorted(str(p) for p in QTL_DIR.glob("snap_*.parquet"))
    f3_audit["qtl_snapshot_files"] = len(snap_files)
    import duckdb
    con = duckdb.connect()
    con.execute("SET threads=2")
    con.execute("SET memory_limit='1000MB'")
    files_glob = str(QTL_DIR / "snap_*.parquet")
    q = con.execute(f"""
        SELECT snapshot_id, snapshot_ts_utc, ticker, CAST(player AS VARCHAR) AS player,
               CAST(team AS VARCHAR) AS team, line, CAST(game_id AS VARCHAR) AS game_id,
               game_start_utc, side, bid, ask, ask_valid, pregame, market_status, series
        FROM read_parquet('{files_glob}', union_by_name=true)
        WHERE series = 'KXNHLPTS'
    """).fetchdf()
    con.close()
    f3_audit["qtl_raw_rows"] = int(len(q))
    f3_audit["qtl_tickers"] = int(q["ticker"].nunique())
    q["snapshot_ts_utc"] = pd.to_datetime(q["snapshot_ts_utc"], utc=True, errors="coerce")
    q["game_start_utc"] = pd.to_datetime(q["game_start_utc"], utc=True, errors="coerce")
    q["et_date"] = q["game_start_utc"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d").astype(str)
    f3_audit["qtl_et_dates"] = int(q["et_date"].nunique())
    f3_audit["qtl_et_dates_list"] = sorted(q["et_date"].unique().tolist())

    # results.jsonl coverage (F3 all-sport Dec gate) and KXNHLPTS results
    res_map = {}
    all_dec_tickers, all_dec_dates = set(), set()
    with open(RESULTS_JSONL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = str(d.get("ticker", ""))
            if t.startswith("KXNHLPTS"):
                res_map[t] = d.get("result")
            parts = t.split("-")
            if len(parts) > 1 and parts[1].startswith("26DEC"):
                all_dec_tickers.add(t)
                all_dec_dates.add(parts[1][:7])
    f3_audit["results_kxnhlpts_tickers"] = int(len(res_map))
    f3_audit["results_kxnhlpts_yes"] = int(sum(1 for v in res_map.values() if v == "yes"))
    f3_audit["results_kxnhlpts_no"] = int(sum(1 for v in res_map.values() if v == "no"))
    f3_audit["results_kxnhlpts_void_or_other"] = int(sum(1 for v in res_map.values() if v not in ("yes", "no")))
    f3_audit["results_all_sport_dec_tickers"] = int(len(all_dec_tickers))
    f3_audit["results_all_sport_dec_dates"] = int(len(all_dec_dates))
    f3_audit["f3_full_coverage_gate"] = bool(f3_audit["qtl_et_dates"] >= 15 and
                                             f3_audit["results_all_sport_dec_tickers"] >= 23000 and
                                             f3_audit["results_all_sport_dec_dates"] >= 15)

    q = q[(q["pregame"] == True) & (q["market_status"] == "active") & q["ask_valid"].fillna(False)]  # noqa: E712
    q = q[q["snapshot_ts_utc"] < q["game_start_utc"]]
    q = q.sort_values("snapshot_ts_utc").drop_duplicates(["ticker", "side"], keep="last")
    q["player"] = q["player"].astype(str)
    q["ticker"] = q["ticker"].astype(str)
    q["game_id"] = q["game_id"].astype(str)
    f3_audit["qtl_dedup_ticker_sides"] = int(len(q))
    f3_audit["qtl_dedup_tickers"] = int(q["ticker"].nunique())
    f3_audit["qtl_dedup_et_dates"] = int(q["et_date"].nunique())

    yq = q[q["side"] == "yes"].copy()
    nq = q[q["side"] == "no"].copy()
    yq["yes_bid"] = pd.to_numeric(yq["bid"], errors="coerce")
    yq["yes_ask"] = pd.to_numeric(yq["ask"], errors="coerce")
    nq["no_bid"] = pd.to_numeric(nq["bid"], errors="coerce")
    nq["no_ask"] = pd.to_numeric(nq["ask"], errors="coerce")
    wide = yq[["ticker", "et_date", "player", "team", "line", "game_id", "yes_bid", "yes_ask",
               "snapshot_id"]].merge(nq[["ticker", "no_bid", "no_ask"]], on="ticker", how="left")
    wide = wide.drop_duplicates("ticker").reset_index(drop=True)
    wide["yes_mid"] = (wide["yes_bid"] + wide["yes_ask"]) / 2.0
    wide["spread"] = wide["yes_ask"] - wide["yes_bid"]
    wide["abs_mid"] = (wide["yes_mid"] - 0.5).abs()
    wide["pg"] = wide["et_date"] + "|" + wide["player"] + "|" + wide["game_id"]
    main = wide.sort_values(["abs_mid", "line"]).drop_duplicates("pg").copy().reset_index(drop=True)
    f3_audit["main_line_tickers"] = int(len(main))
    f3_audit["main_line_dist"] = {str(k): int(v) for k, v in main["line"].value_counts().sort_index().items()}
    f3_audit["main_line_et_dates"] = int(main["et_date"].nunique())

    # box
    box = pd.read_parquet(BOX_DEC, columns=["game_id", "date", "team", "pid", "player", "position", "pts"])
    box["game_id"] = box["game_id"].astype(str)
    box["date"] = box["date"].astype(str)
    box["pid"] = box["pid"].astype(str)

    def prep_norm(df, name_col="player"):
        keys = df[name_col].map(name_key)
        df = df.copy()
        df["_last"] = [k[0] for k in keys]
        df["_init"] = [k[1] for k in keys]
        return df

    box_n = prep_norm(box.rename(columns={"date": "box_date"}))
    main = prep_norm(main)
    team_map = {"WAS": "WSH", "WIN": "WPG"}
    main["team2"] = main["team"].map(lambda t: team_map.get(str(t), str(t)) if pd.notna(t) else None)
    b1 = box_n[["box_date", "team", "_last", "_init", "pid", "pts", "position"]].rename(
        columns={"team": "box_team", "pid": "pid1", "pts": "pts1", "position": "pos1"})
    b1 = b1.drop_duplicates(["box_date", "box_team", "_last", "_init"])
    m = main.merge(b1, left_on=["et_date", "team2", "_last", "_init"],
                   right_on=["box_date", "box_team", "_last", "_init"], how="left")
    b2 = box_n[["box_date", "_last", "_init", "pid", "pts", "team", "position"]].copy()
    cnt = b2.groupby(["box_date", "_last", "_init"])["pid"].transform("nunique")
    b2 = b2[cnt == 1].rename(columns={"box_date": "et_date", "pid": "pid2", "pts": "pts2",
                                      "team": "box_team2", "position": "pos2"})
    m = m.merge(b2[["et_date", "_last", "_init", "pid2", "pts2", "box_team2", "pos2"]],
                on=["et_date", "_last", "_init"], how="left")
    m["pid"] = m["pid1"].fillna(m["pid2"])
    m["pts"] = m["pts1"].fillna(m["pts2"])
    m["box_team"] = m["box_team"].fillna(m["box_team2"])
    m["pos1"] = m["pos1"].fillna(m["pos2"])
    m["res"] = m["ticker"].map(res_map)
    f3_audit["main_box_matched_frac"] = float(m["pid"].notna().mean())
    mm = m[m["pid"].notna()].copy()
    f3_audit["main_outcome_agree_box_results"] = (
        float(((mm["pts"] > mm["line"]).astype(int) == (mm["res"] == "yes").astype(int)).mean())
        if mm["res"].isin(["yes", "no"]).any() else None)
    f3_audit["main_outcome_agree_n"] = int(mm["res"].isin(["yes", "no"]).sum())
    f3 = m[m["pid"].notna() & m["yes_ask"].notna() & m["no_ask"].notna()].copy()
    f3["pid"] = f3["pid"].astype(str)
    f3["gid"] = f3["game_id"].astype(str)
    f3["team"] = f3["box_team"].astype(str)
    f3["y"] = (f3["pts"] > f3["line"]).astype(float)
    f3["pos_D"] = (f3["pos1"].astype(str) == "D").astype(float)
    f3["et_date"] = f3["et_date"].astype(str)
    f3["market_p"] = f3["yes_mid"].astype(float).clip(0.01, 0.99)
    f3["ask_over"] = f3["yes_ask"].astype(float).clip(0.01, 0.99)
    f3["ask_under"] = f3["no_ask"].astype(float).clip(0.01, 0.99)
    f3["cross_spread"] = f3["ask_over"] + f3["ask_under"] - 1.0
    f3_audit["f3_rows"] = int(len(f3))
    f3_audit["f3_dates"] = int(f3["et_date"].nunique())
    f3_audit["f3_dates_list"] = sorted(f3["et_date"].unique().tolist())
    f3_audit["f3_games"] = int(f3["gid"].nunique())

    # attach strictly prior state + feat
    f3 = attach_state(f3, state)
    feat_cols = ["gid", "pid", "pos_D", "home", "rest", "b2b",
                 "adv_icf60_5", "adv_icf60_10", "adv_iff60_5", "adv_iff60_10",
                 "opp_pens_drawn", "opp_ppg_for"]
    feat = pd.read_parquet(NHL_FEAT, columns=feat_cols)
    feat["gid"] = feat["gid"].astype(str)
    feat["pid"] = feat["pid"].astype(str)
    f3 = f3.merge(feat.drop(columns=["pos_D"], errors="ignore"), on=["gid", "pid"], how="left")
    f3 = prep_feature_frame(f3, "points")
    f3 = add_bets(f3, "points")
    f3_audit["f3_promo5_rows"] = int(f3["promo5"].sum())
    f3_audit["f3_promo5_notrising_rows"] = int(((f3["promo5"] == 1) & (f3["shot_not_rising"] == 1)).sum())
    f3_audit["f3_shot_feature_available_frac"] = float(f3["shot_feature_available"].mean())

    # B1 close from sharp_event_odds
    sh = pd.read_parquet(SHARP, columns=["sport", "kind", "commence_time", "bookmaker",
                                         "market", "outcome", "player", "point", "price"])
    sh = sh[(sh["sport"] == "nhl") & (sh["market"] == "player_points") &
            (sh["kind"] == "close") & sh["outcome"].isin(["Over", "Under"])].copy()
    sh["et_date"] = pd.to_datetime(sh["commence_time"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d").astype(str)
    sh["player"] = sh["player"].astype(str)
    sh["od"] = am_to_dec(sh["price"].where(sh["outcome"] == "Over"))
    sh["ud"] = am_to_dec(sh["price"].where(sh["outcome"] == "Under"))
    sh["io"] = 1.0 / sh["od"]
    sh["iu"] = 1.0 / sh["ud"]
    shp = sh.pivot_table(index=["et_date", "player", "point", "bookmaker"],
                         values=["io", "iu"], aggfunc="first").reset_index().dropna(subset=["io", "iu"])
    srows = []
    for (ed, pl, pt), x in shp.groupby(["et_date", "player", "point"], sort=False):
        io = x["io"].to_numpy(float)
        iu = x["iu"].to_numpy(float)
        srows.append({"et_date": ed, "player": pl, "line": float(pt),
                      "p_b1_close": float(np.median(io / (io + iu))),
                      "b1_ask_over": float(io.min()), "b1_ask_under": float(iu.min()),
                      "b1_nbooks": int(len(x))})
    shc = pd.DataFrame(srows)
    if len(shc):
        shc["player_norm"] = shc["player"].map(norm_name)
        f3["player_norm"] = f3["player"].map(norm_name)
        f3 = f3.merge(shc[["et_date", "player_norm", "line", "p_b1_close", "b1_nbooks"]],
                      on=["et_date", "player_norm", "line"], how="left")
    else:
        f3["p_b1_close"] = np.nan
        f3["b1_nbooks"] = np.nan
    f3_audit["sharp_b1_keys"] = int(len(shc))
    f3_audit["sharp_b1_dates"] = int(shc["et_date"].nunique()) if len(shc) else 0
    f3_audit["f3_rows_with_b1"] = int(f3["p_b1_close"].notna().sum())

    # canonical Design B folds
    canon = json.loads(CANON_SPLIT.read_text())
    folds = canon["designs"]["B"]["folds"]
    f3["fold"] = ""
    oos_parts = []
    fold_meta = []
    models_eval = {}
    for fo in folds:
        tr = f3[(f3["et_date"] >= fo["train_start"]) & (f3["et_date"] <= fo["train_end"])].copy()
        te = f3[(f3["et_date"] >= fo["test_start"]) & (f3["et_date"] <= fo["test_end"])].copy()
        if len(tr) < 30 or len(te) == 0:
            fold_meta.append({"fold": fo["fold"], "n_train": int(len(tr)), "n_test": int(len(te)),
                              "note": "insufficient"})
            continue
        eb = fit_eb(event_tbl, fo["test_start"])
        tr = apply_eb(tr, eb)
        te = apply_eb(te, eb)
        preds, fits = fit_predict_models(tr, te, MODELS, l2=1e-3)
        for m, p in preds.items():
            te[f"p_{m}"] = p
        te["fold"] = f"B{fo['fold']}:{fo['test_start']}..{fo['test_end']}"
        oos_parts.append(te)
        fold_meta.append({
            "fold": fo["fold"], "train_start": fo["train_start"], "train_end": fo["train_end"],
            "test_start": fo["test_start"], "test_end": fo["test_end"],
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "test_dates": sorted(te["et_date"].unique().tolist()),
            "eb_meta": eb["meta"],
            "promo5_test": int(te["promo5"].sum()),
            "promo5_notrising_test": int(((te["promo5"] == 1) & (te["shot_not_rising"] == 1)).sum()),
        })
    if oos_parts:
        foos = pd.concat(oos_parts, ignore_index=True)
        test_dates = sorted(foos["et_date"].unique().tolist())
        f3_audit["f3_test_dates"] = test_dates
        f3_audit["f3_test_dates_count"] = int(len(test_dates))
        f3_audit["f3_test_rows"] = int(len(foos))
        f3_audit["f3_test_promo5_notrising"] = int(((foos["promo5"] == 1) & (foos["shot_not_rising"] == 1)).sum())
        # models on pooled test
        models_eval = {}
        for mname in list(MODELS.keys()) + [f"FT_{k}" for k in FEAT_ADD.keys()]:
            pcol = f"p_{mname}"
            if pcol not in foos.columns:
                continue
            y = foos["y"].to_numpy(float)
            pm = foos[pcol].to_numpy(float)
            base = foos["market_p"].to_numpy(float)
            imp_br = brier_per_row(y, base) - brier_per_row(y, pm)
            imp_ll = logloss_per_row(y, base) - logloss_per_row(y, pm)
            bg = boot_improvement(imp_br, foos["gid"].astype(str).to_numpy())
            bd = boot_improvement(imp_br, foos["et_date"].astype(str).to_numpy())
            lg = boot_improvement(imp_ll, foos["gid"].astype(str).to_numpy())
            ld = boot_improvement(imp_ll, foos["et_date"].astype(str).to_numpy())
            sub = foos[foos["p_b1_close"].notna()].copy()
            b1 = {"n": int(len(sub))}
            if len(sub) > 5:
                yb = sub["y"].to_numpy(float)
                pb = sub[pcol].to_numpy(float)
                bb = sub["p_b1_close"].to_numpy(float)
                ibr = brier_per_row(yb, bb) - brier_per_row(yb, pb)
                ill = logloss_per_row(yb, bb) - logloss_per_row(yb, pb)
                b1.update({
                    "brier_improvement_vs_b1": float(ibr.mean()),
                    "logloss_improvement_vs_b1": float(ill.mean()),
                    "p_brier_date": boot_improvement(ibr, sub["et_date"].astype(str).to_numpy())["p"],
                    "p_logloss_date": boot_improvement(ill, sub["et_date"].astype(str).to_numpy())["p"],
                })
            models_eval[mname] = {
                "n": int(len(foos)),
                "brier_model": float(brier_per_row(y, pm).mean()),
                "brier_mid": float(brier_per_row(y, base).mean()),
                "brier_improvement_vs_mid": float(imp_br.mean()),
                "brier_ci_game": bg["ci"], "brier_ci_date": bd["ci"],
                "p_brier_game": bg["p"], "p_brier_date": bd["p"],
                "logloss_model": float(logloss_per_row(y, pm).mean()),
                "logloss_mid": float(logloss_per_row(y, base).mean()),
                "logloss_improvement_vs_mid": float(imp_ll.mean()),
                "logloss_ci_game": lg["ci"], "logloss_ci_date": ld["ci"],
                "p_logloss_game": lg["p"], "p_logloss_date": ld["p"],
                "vs_b1_close": b1,
            }
            add_ledger("f3_model_vs_mid", mname, "test", "brier", len(foos),
                       float(imp_br.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"])
            add_ledger("f3_model_vs_mid", mname, "test", "logloss", len(foos),
                       float(imp_ll.mean()), lg["ci"], ld["ci"], lg["p"], ld["p"])
        # ROI cells on F3 eligible pool (Kalshi asks, spread<=0.05, fee)
        el = foos[foos["eligible"] == 1].copy()
        f3_cells = []
        for cname, mask, side in [
            ("P1_primary_notrising_under", (el["promo5"] == 1) & (el["shot_not_rising"] == 1), "under"),
            ("P1_primary_notrising_over", (el["promo5"] == 1) & (el["shot_not_rising"] == 1), "over"),
            ("promo5_all_under", (el["promo5"] == 1), "under"),
            ("promo5_rising_under", (el["promo5"] == 1) & (el["shot_not_rising"] == 0), "under"),
            ("nonpromo_all_under", (el["promo5"] == 0), "under"),
        ]:
            sel = el[mask].copy()
            cm = roi_cell(sel, side, "fixed_rule", cname)
            cm["market"] = "points"
            f3_cells.append(cm)
            add_ledger("f3_roi_fixed", cname, "test", f"roi_{side}", cm["n"], cm["roi_post_fee"],
                       cm["roi_game_ci"], cm["roi_date_ci"], cm["p_roi_game"], cm["p_roi_date"], cell=cname)
        prim = el[(el["promo5"] == 1) & (el["shot_not_rising"] == 1)].copy()
        pl = placebo_test(prim, el, "under", seed=77)
        add_ledger("f3_placebo", "P1_primary_notrising_under", "test", "p_perm",
                   len(prim), pl.get("placebo_mean_roi"), None, None, pl.get("p_perm"), pl.get("p_perm"),
                   cell="placebo")
        # residual
        resid = []
        for cname, mask in [("promo5_notrising", (el["promo5"] == 1) & (el["shot_not_rising"] == 1)),
                            ("promo5_all", (el["promo5"] == 1))]:
            sub = el[mask]
            if len(sub) == 0:
                continue
            r = sub["y"].to_numpy(float) - sub["market_p"].to_numpy(float)
            bg = boot_mean(r, sub["gid"].astype(str).to_numpy())
            bd = boot_mean(r, sub["et_date"].astype(str).to_numpy())
            resid.append({"cell": cname, "n": int(len(sub)), "n_dates": int(sub["et_date"].nunique()),
                          "hit_over": float(sub["y"].mean()), "mean_kalshi_mid": float(sub["market_p"].mean()),
                          "residual_over": float(r.mean()),
                          "residual_ci_game": bg["ci"], "residual_ci_date": bd["ci"],
                          "p_residual_game": bg["p"], "p_residual_date": bd["p"]})
            add_ledger("f3_residual", cname, "test", "hit_minus_mid", len(sub),
                       float(r.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"], cell=cname)
        # F3 primary cell verdict detail
        prim_cell = [c for c in f3_cells if c["cell"] == "P1_primary_notrising_under"][0]
        f3 = {
            "stage": "ok",
            "audit": f3_audit,
            "folds": fold_meta,
            "models": models_eval,
            "roi_cells": f3_cells,
            "primary": prim_cell,
            "placebo": pl,
            "residuals": resid,
            "preds_kept_in_memory": True,
        }
        return f3
    return {"stage": "ok", "audit": f3_audit, "folds": fold_meta, "note": "no OOS folds with data"}


def write_report(results, vp, vs, f3_res):
    A = []
    A.append("# FBQ-956: NHL power-play promotion reversals: preregistered unders with hierarchical empirical-Bayes role-change decay")
    A.append("")
    A.append("Run date: 2026-12-29. Research only: no bets, no trading/RFQ APIs, no DB writes, no secrets, no live edits, no git push. All new files are inside `research/freebuff_runs/`.")
    A.append("")
    A.append(f"**Verdict: {results['verdict']}** (`EDGE={results['EDGE']}`, `DEPLOYABLE_FIX={results['DEPLOYABLE_FIX']}`; confidence: {results['confidence']}). Direction and primary under rule were frozen in `fbq956_preregistration.json` before scoring.")
    A.append("")
    A.append("## 0. Bottom line (strongest counterargument first)")
    p = results["primary"].get("points_pooled") or {}
    s = results["primary"].get("sog_pooled") or {}
    A.append(f"1. **Strongest counterargument:** PP deployment changes are public and may be fully priced within a game; fees and spread can exceed any remaining edge. The data support this: the preregistered primary under cell on real-vig consensus main lines (player points: n={p.get('n')}, {p.get('n_dates')} ET dates, {p.get('n_games')} games) has post-fee ROI **{fmt_pct(p.get('roi_post_fee'))}** with game-clustered 95% CI {fmt_ci(p.get('roi_game_ci'))} and ET-date CI {fmt_ci(p.get('roi_date_ci'))} (BH q={fmt_num(results['primary'].get('points_bh_q'))}, Holm p={fmt_num(results['primary'].get('points_holm_p'))}; price-matched placebo p={fmt_num((results['primary'].get('points_placebo') or {}).get('p_perm'))}). Shots-on-goal secondary: n={s.get('n')}, ROI {fmt_pct(s.get('roi_post_fee'))}, game CI {fmt_ci(s.get('roi_game_ci'))}, date CI {fmt_ci(s.get('roi_date_ci'))}, BH q={fmt_num(results['primary'].get('sog_bh_q'))}, Holm p={fmt_num(results['primary'].get('sog_holm_p'))}. Neither market passes the EDGE gate.")
    A.append(f"2. **Hypothesis result:** promotion-active unders do not deliver a reliable post-fee edge. Points fold ROI: {fmt_folds(results['primary'].get('points_fold_roi'))}; SOG fold ROI: {fmt_folds(results['primary'].get('sog_fold_roi'))}. Model M2_EB_controls beats the real-vig B1 close on Brier/log-loss: points={vp.get('gate_model_beats_b1_close')}, SOG={vs.get('gate_model_beats_b1_close')}; beats Kalshi mid: {vp.get('gate_model_beats_kalshi_mid')}.")
    A.append(f"3. **Multiplicity:** {results['ledger_n']} ledger tests; BH<=0.05 count={results['ledger_count_bh_le_005']}, Holm<=0.05 count={results['ledger_count_holm_le_005']}; min BH q={fmt_num(results['ledger_min_bh_q'])}, min Holm p={fmt_num(results['ledger_min_holm_p'])}.")
    if isinstance(f3_res, dict) and f3_res.get("stage") == "ok":
        fa = f3_res.get("audit", {})
        fp = f3_res.get("primary", {})
        A.append(f"4. **Dec-2026 F3 Kalshi KXNHLPTS (Design B):** full QTL coverage {fa.get('qtl_et_dates')} ET dates, {fa.get('qtl_tickers')} tickers, {fa.get('qtl_raw_rows')} rows; results.jsonl all-sport Dec {fa.get('results_all_sport_dec_tickers')} tickers / {fa.get('results_all_sport_dec_dates')} dates; full coverage gate={fa.get('f3_full_coverage_gate')}. Box-graded main-line panel {fa.get('f3_rows')} rows / {fa.get('f3_games')} games / {fa.get('f3_dates')} ET dates; Design B test dates {fa.get('f3_test_dates_count')} ({', '.join(fa.get('f3_test_dates', []))}), test rows {fa.get('f3_test_rows')}, promo5+not-rising test rows {fa.get('f3_test_promo5_notrising')}. Primary under cell n={fp.get('n')}, dates={fp.get('n_dates')}, ROI {fmt_pct(fp.get('roi_post_fee'))}, game CI {fmt_ci(fp.get('roi_game_ci'))}, date CI {fmt_ci(fp.get('roi_date_ci'))}. Models vs Kalshi mid: M2_EB_controls Brier {fmt_num((f3_res.get('models', {}).get('M2_EB_controls') or {}).get('brier_improvement_vs_mid'))}, log-loss {fmt_num((f3_res.get('models', {}).get('M2_EB_controls') or {}).get('logloss_improvement_vs_mid'))}.")
        if fa.get("f3_test_dates_count", 0) < 15:
            A.append(f"   - F3 test panel has {fa.get('f3_test_dates_count')} ET dates (<15 gate); F3 execution check is under-powered and is secondary. F3 full-coverage gate check is separate.")
    else:
        A.append(f"4. **Dec-2026 F3:** stage={f3_res.get('stage') if isinstance(f3_res, dict) else 'error'} (see JSON). Marked INCONCLUSIVE for F3 if required coverage is missing.")
    A.append("")
    A.append("## 1. Data, splits, and guardrails")
    au = results["audit"]
    A.append(f"- **Outcomes / PP state:** `ext007_work/nhl_outcomes.parquet`, {au['outcomes_rows']} skater-game rows, seasons {au['outcomes_seasons']}, range {au['outcomes_date_range']}. Strictly prior PP state built by sorting per player; `pp_share = clip(cur_pp_toi/cur_toi,0,1)`; promotion event `pp_share_last2 - pp_share_base10 >= 0.10 AND pp_share_last2 >= 0.15` (last 2 completed games minus prior 10 games before them); active window `promo5` = event in the player's last 5 completed games, attached via `merge_asof` backward with `allow_exact_matches=False`. {au['promo_events_T10']} promotion events across {au['event_tbl_players']} players and {au['event_tbl_teams']} teams; next-game persistence rate {fmt_pct(au['promo_event_persistence_rate'])}.")
    lc = au.get("shot_attempt_leak_check", {})
    A.append(f"- **Shot attempts (pregame):** `nhl_feat.parquet` `adv_icf60_5` / `adv_icf60_10`. Leakage sanity: same-game corr with y_sog {fmt_num(lc.get('corr_adv_icf60_5_vs_same_game_y_sog'))}, next-game {fmt_num(lc.get('corr_adv_icf60_5_vs_next_game_y_sog'))}, previous-game {fmt_num(lc.get('corr_adv_icf60_5_vs_prev_game_y_sog'))} (n={lc.get('n')}). `shot_not_rising = adv_icf60_5 <= adv_icf60_10`; fallback to outcome SOG rate when missing.")
    for stat in ["points", "sog"]:
        pa = au.get(f"panel_{stat}", {})
        A.append(f"- **Historical real-vig panel ({stat}):** matched rows {pa.get('rows_matched')}, seasons {pa.get('seasons')}, {pa.get('dates')} ET dates, {pa.get('games')} games, promo5 rows {pa.get('promo5_rows')}, promo5+not-rising rows {pa.get('promo5_notrising_rows')}, shot feature available {fmt_pct(pa.get('shot_feature_available_frac'))}, spread<=0.05 rows {pa.get('spread_le_005_rows')}, Nov28-29 rows {pa.get('nov28_29_rows')}. Consensus meta: {pa.get('consensus_meta')}. Rebuilt real-vig consensus corr vs stored fs `market_p` {fmt_num(pa.get('market_p_corr_vs_fs'))}, MAE {fmt_num(pa.get('market_p_mae_vs_fs'))}. `translated_main_fair` rows used = 0.")
    A.append(f"- **Fixed splits:** historical expanding walk-forward {[(f[0], f[1], f[2]) for f in FOLDS]}; zero game overlap checked per fold (see JSON folds). Dec-2026 F3 uses `fbq911_canonical_dec2026_split.json` Design B folds; never fitted on Nov 28-29, 2026.")
    A.append("- **Guardrails:** only read-only SQLite `data/odds_hist.db?mode=ro` with `PRAGMA query_only=ON`; no `master.db`/`pm.db`/`snapshots.db`; no translated_main_fair rows; exact ceil fee `ceil(0.07*p*(1-p)*100)/100`; spread <= 0.05; DNP/void excluded; no maker-ROI claim; no same-game combo ROI; no bets/APIs/secrets.")
    A.append("")
    A.append("## 2. Preregistered primary under rule (historical WF)")
    A.append("| Market | Cell | n | Dates | Games | Mean ask | Hit rate | ROI pre-fee | ROI post-fee | Game CI | Date CI | p_game | p_date |")
    A.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for stat in ["points", "sog"]:
        for c in results["roi_cells"].get(stat, []):
            A.append(f"| {stat} | {c['cell']} | {c['n']} | {c['n_dates']} | {c['n_games']} | {fmt_num(c['mean_ask'])} | {fmt_pct(c['hit_rate'])} | {fmt_pct(c['roi_pre_fee'])} | {fmt_pct(c['roi_post_fee'])} | {fmt_ci(c['roi_game_ci'])} | {fmt_ci(c['roi_date_ci'])} | {fmt_num(c['p_roi_game'])} | {fmt_num(c['p_roi_date'])} |")
    A.append("")
    A.append("## 3. EB model proper scores and feature discovery")
    A.append("Pregame model uses offset `logit(market_p)` with L2-regularized controls; EB persistence is beta-binomial hierarchical shrinkage league -> team -> player, fitted only on promotion events in each training fold.")
    A.append("")
    A.append("| Market | Model | n | Brier model | Brier market | ΔBrier vs market | p_date | LogLoss model | LogLoss market | ΔLogLoss vs market | p_date |")
    A.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for stat in ["points", "sog"]:
        for m in results["model_metrics"].get(stat, []):
            if m["slice"] != "pooled":
                continue
            A.append(f"| {stat} | {m['model']} | {m['n']} | {fmt_num(m['brier_model'])} | {fmt_num(m['brier_market'])} | {fmt_num(m['brier_improvement'])} | {fmt_num(m['p_brier_date'])} | {fmt_num(m['logloss_model'])} | {fmt_num(m['logloss_market'])} | {fmt_num(m['logloss_improvement'])} | {fmt_num(m['p_logloss_date'])} |")
    A.append("")
    A.append("Feature-discovery candidates added to M2_EB_controls (all in BH/Holm):")
    for stat in ["points", "sog"]:
        for fr in results["feature_discovery"].get(stat, []):
            A.append(f"- {stat} `{fr['candidate']}` ({fr['col']}): ΔBrier vs M2 {fmt_num(fr['brier_improvement_vs_M2'])} (p_date {fmt_num(fr['p_brier_date'])}), ΔLogLoss {fmt_num(fr['logloss_improvement_vs_M2'])} (p_date {fmt_num(fr['p_logloss_date'])}).")
    A.append("")
    A.append("## 4. Residual event study (hit over minus market)")
    for stat in ["points", "sog"]:
        A.append(f"| {stat} | Cell | n | Dates | Hit over | Market p | Residual over | Game CI | Date CI | p_game | p_date |")
        A.append("|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|")
        for r in results.get(f"residuals_{stat}", []):
            A.append(f"| {stat} | {r['cell']} | {r['n']} | {r['n_dates']} | {fmt_pct(r['hit_over'])} | {fmt_pct(r['mean_market_p'])} | {fmt_pct(r['residual_over'])} | {fmt_ci(r['residual_ci_game'])} | {fmt_ci(r['residual_ci_date'])} | {fmt_num(r['p_residual_game'])} | {fmt_num(r['p_residual_date'])} |")
    A.append("")
    A.append("## 5. Dec-2026 F3 Kalshi execution check")
    if isinstance(f3_res, dict) and f3_res.get("stage") == "ok":
        fa = f3_res.get("audit", {})
        A.append(f"- QTL snapshot files {fa.get('qtl_snapshot_files')}; raw rows {fa.get('qtl_raw_rows')}; tickers {fa.get('qtl_tickers')}; ET dates {fa.get('qtl_et_dates')}. Dedup ticker-sides {fa.get('qtl_dedup_ticker_sides')}. Main line tickers {fa.get('main_line_tickers')}, dist {fa.get('main_line_dist')}; box matched frac {fmt_pct(fa.get('main_box_matched_frac'))}; box vs results agreement {fmt_num(fa.get('main_outcome_agree_box_results'))} (n={fa.get('main_outcome_agree_n')}).")
        A.append(f"- Panel rows {fa.get('f3_rows')}, games {fa.get('f3_games')}, ET dates {fa.get('f3_dates')} ({', '.join(fa.get('f3_dates_list', []))}); promo5 rows {fa.get('f3_promo5_rows')}; promo5+not-rising rows {fa.get('f3_promo5_notrising_rows')}; shot feature available {fmt_pct(fa.get('f3_shot_feature_available_frac'))}; B1 close keys {fa.get('sharp_b1_keys')} over {fa.get('sharp_b1_dates')} dates, F3 rows with B1 {fa.get('f3_rows_with_b1')}.")
        for fm in f3_res.get("folds", []):
            A.append(f"- Fold {fm.get('fold')}: train {fm.get('train_start')}..{fm.get('train_end')} (n={fm.get('n_train')}) -> test {fm.get('test_start')}..{fm.get('test_end')} (n={fm.get('n_test')}, dates={fm.get('test_dates')}), promo5+not-rising={fm.get('promo5_notrising_test')}.")
        A.append(f"- Primary cell on F3 (Kalshi real asks, spread<=0.05, exact fee): n={results['f3'].get('primary', {}).get('n')}, dates={results['f3'].get('primary', {}).get('n_dates')}, ROI post-fee {fmt_pct(results['f3'].get('primary', {}).get('roi_post_fee'))}, game CI {fmt_ci(results['f3'].get('primary', {}).get('roi_game_ci'))}, date CI {fmt_ci(results['f3'].get('primary', {}).get('roi_date_ci'))}.")
        for mname in ["M1_EB_min", "M2_EB_controls"]:
            m = f3_res.get("models", {}).get(mname)
            if m:
                A.append(f"- F3 {mname} vs Kalshi mid: ΔBrier {fmt_num(m.get('brier_improvement_vs_mid'))} (p_date {fmt_num(m.get('p_brier_date'))}), ΔLogLoss {fmt_num(m.get('logloss_improvement_vs_mid'))} (p_date {fmt_num(m.get('p_logloss_date'))}); vs B1 close subset n={m.get('vs_b1_close', {}).get('n')}: ΔBrier {fmt_num(m.get('vs_b1_close', {}).get('brier_improvement_vs_b1'))}, ΔLogLoss {fmt_num(m.get('vs_b1_close', {}).get('logloss_improvement_vs_b1'))}.")
    else:
        A.append(f"- F3 stage: {f3_res.get('stage') if isinstance(f3_res, dict) else 'error'}. {f3_res.get('error', '') if isinstance(f3_res, dict) else ''}")
    A.append("")
    A.append("## 6. Verdict logic, limitations, and next branches")
    A.append(f"- **EDGE gate:** ROI>0, both cluster CI lower bounds >0, BH q<=0.05 and Holm<=0.05, n>=50 over >=15 ET dates, consistent direction across full-season folds, and model beats both B1_market_close and Kalshi mid on Brier and log-loss. Points: {json.dumps(vp)}.")
    A.append(f"- **SOG secondary:** {json.dumps(vs)}.")
    A.append("- **Limitations:** historical real-vig panel samples ~1 game per date (~96 games/season; 14 dates in 2026-27 through 2026-10-20), modal main line only; consensus best asks across books may not be simultaneously executable; odds snapshots are not tick-level; promotion events are rare; F3 Kalshi covers points only and box-graded test dates may be <15; bootstrap CIs reflect cluster resampling, not model-selection uncertainty; no maker-ROI claim; `research/feature_mart/pbp` covers only 21 games (2026-03-28/29) so shot attempts come from derived `ext007_work/nhl_feat.parquet` (verified pregame).")
    A.append("- **Next branches:** (i) pre-register and forward-paper-track the fixed under cell on Kalshi KXNHLPTS and KXNHLSOG over >=15 settled ET dates with real asks before drawing ROI conclusions; (ii) obtain multi-season shift-level PBP and injury snapshots to test whether faster promotion decay (age 0-1) and shot-attempt acceleration interact with pricing, and test a PP-unit linemate spillover cell.")
    A.append("")
    A.append("## 7. Artifacts")
    A.append("- Report: `research/freebuff_runs/fbq956_stat_nhl_pp_promotion_inverse_hierarchical_eb.md`")
    A.append("- Metrics: `research/freebuff_runs/fbq956_stat_nhl_pp_promotion_inverse_hierarchical_eb.json`")
    A.append("- Script: `research/freebuff_runs/fbq956_stat_nhl_pp_promotion_inverse_hierarchical_eb.py`")
    A.append("- Preregistration: `research/freebuff_runs/fbq956_preregistration.json`")
    A.append(f"- OOS predictions CSV kept: {results['verdict'] in ('EDGE', 'DEPLOYABLE FIX')}")
    REPORT.write_text("\n".join(A) + "\n")


def fmt_num(x, nd=5):
    if x is None:
        return "NA"
    try:
        x = float(x)
    except Exception:
        return "NA"
    if not np.isfinite(x):
        return "NA"
    return f"{x:.{nd}f}"


def fmt_pct(x):
    if x is None:
        return "NA"
    try:
        x = float(x)
    except Exception:
        return "NA"
    if not np.isfinite(x):
        return "NA"
    return f"{100.0 * x:+.2f}%"


def fmt_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{100.0 * float(ci[0]):+.2f}%, {100.0 * float(ci[1]):+.2f}%]"


def fmt_folds(fr):
    if not fr:
        return "NA"
    return "; ".join(f"{f.get('fold')}: n={f.get('n')}, ROI={fmt_pct(f.get('roi_post_fee'))}" for f in fr)


if __name__ == "__main__":
    main()

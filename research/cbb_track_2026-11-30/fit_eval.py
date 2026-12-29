#!/usr/bin/env python3
"""Fit a leak-free travel residual on pre-2027 CBB v2 forecasts and score vs Kalshi / closes.

Writes only under research/cbb_track_2026-11-30/. Does not touch data/cbb or live systems.
"""
from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler
from scipy.special import logit

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = HERE / "data"
SRC = ROOT / "data" / "cbb"
PRE = ROOT / "research" / "college_pregame_2026-11-28"
sys.path.insert(0, str(ROOT / "research" / "cbb"))
from model import gt_probability  # noqa: E402

SEED = 20261130
BOOT = 2000
ALPHA = 100.0
TRAIN_SEASONS = {2024, 2025, 2026}
HOLDOUT_SEASON = 2027
T0 = pd.Timestamp("2026-11-29 00:25:44-08:00")

# Standard-time UTC offsets, split-state majority. Proxy only; DST ignored.
STATE_UTC = {
    "AL": -6, "AK": -9, "AZ": -7, "AR": -6, "CA": -8, "CO": -7, "CT": -5, "DC": -5,
    "DE": -5, "FL": -5, "GA": -5, "HI": -10, "IA": -6, "ID": -7, "IL": -6, "IN": -5,
    "KS": -6, "KY": -5, "LA": -6, "MA": -5, "MD": -5, "ME": -5, "MI": -5, "MN": -6,
    "MO": -6, "MS": -6, "MT": -7, "NC": -5, "ND": -6, "NE": -6, "NH": -5, "NJ": -5,
    "NM": -7, "NV": -8, "NY": -5, "OH": -5, "OK": -6, "OR": -8, "PA": -5, "RI": -5,
    "SC": -5, "SD": -6, "TN": -6, "TX": -6, "UT": -7, "VA": -5, "VT": -5, "WA": -8,
    "WI": -6, "WV": -5, "WY": -7,
    "ON": -5, "QC": -5, "BC": -8, "AB": -7, "MB": -6, "SK": -6, "NS": -4, "NB": -4,
    "NL": -3.5, "PE": -4, "NT": -7, "YT": -8, "NU": -5,
}


def haversine_miles(lat1, lon1, lat2, lon2):
    r = 3958.8
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dl = np.radians(lon2 - lon1)
    a = np.sin(dphi / 2.0) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2.0) ** 2
    return 2.0 * r * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


def load_gazetteer():
    cities = HERE / "data" / "cities15000.txt"
    admin = HERE / "data" / "admin1CodesASCII.txt"
    if not cities.exists() or not admin.exists():
        raise SystemExit("gazetteer missing; run fetch_gazetteer.py first")
    admin_name = {}
    admin_code_by_name = {}
    for line in admin.read_text(errors="replace").splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        key, name = parts[0], parts[1]
        admin_name[key] = name
        country = key.split(".")[0]
        admin_code_by_name[(country, name.lower())] = key
        # US/CA also index by last token of code if ascii
        if len(parts) > 2 and parts[2]:
            admin_code_by_name[(country, parts[2].lower())] = key
    rows = []
    for line in cities.read_text(errors="replace").splitlines():
        parts = line.split("\t")
        if len(parts) < 11:
            continue
        name = parts[1]
        asci = parts[2] or name
        lat = float(parts[4])
        lon = float(parts[5])
        country = parts[8]
        a1 = parts[10]
        key = f"{country}.{a1}" if a1 else country
        aname = admin_name.get(key, "")
        rows.append((name.lower(), asci.lower(), country, a1, aname.lower(), lat, lon, int(parts[14] or 0)))
        # alternates
        if parts[3]:
            for alt in parts[3].split(","):
                if alt:
                    rows.append((alt.lower(), alt.lower(), country, a1, aname.lower(), lat, lon, int(parts[14] or 0)))
    frame = pd.DataFrame(rows, columns=["name", "ascii", "country", "admin1", "admin_name", "lat", "lon", "pop"])
    frame = frame.sort_values("pop").drop_duplicates(["name", "country", "admin1"], keep="last")
    return frame, admin_code_by_name


def lookup_city(frame, city, state):
    if pd.isna(city) or not str(city).strip():
        return (np.nan, np.nan, "missing_city")
    city_k = str(city).strip().lower()
    st = str(state).strip() if pd.notna(state) else ""
    st_k = st.lower()
    # country guess
    if st.upper() in STATE_UTC and len(st) == 2:
        countries = ["US", "CA"]
    else:
        countries = ["US", "CA", "MX"]
    cand = frame[frame.name == city_k]
    if cand.empty:
        cand = frame[frame.ascii == city_k]
    if cand.empty:
        return (np.nan, np.nan, "unmatched_city")
    if st:
        hit = cand[(cand.admin1.str.lower() == st_k) | (cand.admin_name == st_k)]
        # US admin1 often is two-letter already (CA) or numeric; also try code from map
        if hit.empty:
            # admin1 codes like "CA" for California appear as "CA" in some dumps and "06" in others
            hit = cand[cand.admin1.str.upper() == st.upper()]
        if not hit.empty:
            cand = hit
        else:
            # still take same-country max pop, flag state miss
            same = cand[cand.country.isin(countries)]
            if same.empty:
                row = cand.sort_values("pop").iloc[-1]
                return (float(row.lat), float(row.lon), "city_only_foreign")
            row = same.sort_values("pop").iloc[-1]
            return (float(row.lat), float(row.lon), "city_country_state_miss")
    else:
        same = cand[cand.country.isin(countries)]
        cand = same if not same.empty else cand
    row = cand.sort_values("pop").iloc[-1]
    return (float(row.lat), float(row.lon), "ok")


def load_schedules():
    parts = []
    for season in range(2023, 2028):
        path = SRC / f"schedule_{season}.parquet"
        if not path.exists():
            continue
        s = pd.read_parquet(path)
        keep = {
            "game_id": s.game_id.astype(int),
            "season": s.season.astype(int) if "season" in s.columns else season,
            "neutral_site": s.neutral_site if "neutral_site" in s.columns else False,
            "start_date": s.start_date if "start_date" in s.columns else s.date,
            "venue_id": s.venue_id,
            "venue_city": s.venue_address_city,
            "venue_state": s.venue_address_state,
            "home_id": s.home_id.astype("int64"),
            "away_id": pd.to_numeric(s.away_id, errors="coerce"),
            "home_venue_id": pd.to_numeric(s.home_venue_id, errors="coerce"),
            "away_venue_id": pd.to_numeric(s.away_venue_id, errors="coerce"),
        }
        parts.append(pd.DataFrame(keep))
    sched = pd.concat(parts, ignore_index=True).drop_duplicates("game_id", keep="last")
    sched["start_utc"] = pd.to_datetime(sched.start_date, utc=True, errors="coerce")
    return sched


def american_to_prob(odds):
    odds = pd.to_numeric(odds, errors="coerce")
    return np.where(odds >= 0, 100.0 / (odds + 100.0), (-odds) / (-odds + 100.0))


def brier(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return np.mean((p - y) ** 2)


def log_loss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))


def bootstrap_diff(p_model, p_bench, y, groups, n=BOOT, seed=SEED):
    """Paired loss difference model minus bench, game-clustered percentile CI."""
    pm = np.asarray(p_model, float)
    pb = np.asarray(p_bench, float)
    yy = np.asarray(y, float)
    gg = np.asarray(groups).astype(str)
    mask = np.isfinite(pm) & np.isfinite(pb) & np.isfinite(yy)
    pm, pb, yy, gg = pm[mask], pb[mask], yy[mask], gg[mask]
    if pm.size == 0:
        return {"n_rows": 0, "n_games": 0, "brier_diff": None, "ll_diff": None}
    games, inv = np.unique(gg, return_inverse=True)
    # list of row index arrays per game
    idx_by = [np.where(inv == i)[0] for i in range(len(games))]
    rng = np.random.default_rng(seed)
    brier_d = np.empty(n)
    ll_d = np.empty(n)
    for i in range(n):
        draw = rng.integers(0, len(games), size=len(games))
        sel = np.concatenate([idx_by[j] for j in draw])
        brier_d[i] = brier(pm[sel], yy[sel]) - brier(pb[sel], yy[sel])
        ll_d[i] = log_loss(pm[sel], yy[sel]) - log_loss(pb[sel], yy[sel])
    point_b = brier(pm, yy) - brier(pb, yy)
    point_l = log_loss(pm, yy) - log_loss(pb, yy)
    return {
        "n_rows": int(pm.size),
        "n_games": int(len(games)),
        "brier_model": float(brier(pm, yy)),
        "brier_bench": float(brier(pb, yy)),
        "brier_diff": float(point_b),
        "brier_ci95": [float(np.percentile(brier_d, 2.5)), float(np.percentile(brier_d, 97.5))],
        "ll_model": float(log_loss(pm, yy)),
        "ll_bench": float(log_loss(pb, yy)),
        "ll_diff": float(point_l),
        "ll_ci95": [float(np.percentile(ll_d, 2.5)), float(np.percentile(ll_d, 97.5))],
        "hit_minus_ask_if_bench_is_ask": float(np.mean(yy - pb)),
        "mean_model_minus_bench": float(np.mean(pm - pb)),
    }


def calibration_and_bands(p, ask, y):
    p = np.asarray(p, float)
    ask = np.asarray(ask, float)
    y = np.asarray(y, float)
    bands = []
    edges = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.01]
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (ask >= lo) & (ask < hi) if hi < 1.01 else (ask >= lo) & (ask <= 1.0)
        if mask.sum() == 0:
            bands.append({"band": f"{lo:.1f}-{min(hi,1):.1f}", "n": 0})
            continue
        bands.append({
            "band": f"{lo:.1f}-{min(hi,1):.1f}",
            "n": int(mask.sum()),
            "mean_model": float(p[mask].mean()),
            "mean_ask": float(ask[mask].mean()),
            "hit_rate": float(y[mask].mean()),
            "hit_minus_ask": float((y[mask] - ask[mask]).mean()),
            "mean_model_minus_ask": float((p[mask] - ask[mask]).mean()),
            "brier_model": float(brier(p[mask], y[mask])),
            "brier_ask": float(brier(ask[mask], y[mask])),
        })
    return bands


def build_travel(games, sched, gazetteer):
    # unique city/state
    pairs = pd.concat([
        sched[["venue_city", "venue_state"]].rename(columns={"venue_city": "city", "venue_state": "state"}),
    ], ignore_index=True).drop_duplicates()
    cache = {}
    recs = []
    for r in pairs.itertuples(index=False):
        lat, lon, how = lookup_city(gazetteer, r.city, r.state)
        cache[(str(r.city).lower() if pd.notna(r.city) else "", str(r.state).upper() if pd.notna(r.state) else "")] = (lat, lon, how)
        recs.append({"city": r.city, "state": r.state, "lat": lat, "lon": lon, "match": how})
    cov = pd.DataFrame(recs)
    # attach coords to schedule
    def coords(city, state):
        key = (str(city).lower() if pd.notna(city) else "", str(state).upper() if pd.notna(state) else "")
        return cache.get(key, (np.nan, np.nan, "missing"))

    sched = sched.copy()
    got = [coords(c, s) for c, s in zip(sched.venue_city, sched.venue_state)]
    sched["venue_lat"] = [g[0] for g in got]
    sched["venue_lon"] = [g[1] for g in got]
    sched["venue_geo"] = [g[2] for g in got]
    sched["venue_tz"] = sched.venue_state.map(lambda s: STATE_UTC.get(str(s).upper(), np.nan) if pd.notna(s) else np.nan)

    # Usual home venue / city from earlier non-neutral home games only (expanding).
    home_hist = sched[(sched.neutral_site != True) & sched.start_utc.notna()].copy()
    home_hist = home_hist.sort_values("start_utc")

    # For speed, take each team's last known home city before the game using shift-within-team
    # Build a running last home location as of each game start (strictly earlier).
    last_loc = {}
    away_lat, away_lon, away_tz, away_miss = [], [], [], []
    home_lat, home_lon, home_tz, home_miss = [], [], [], []
    # pre-index games in start order
    rows = sched.sort_values(["start_utc", "game_id"]).itertuples(index=False)
    # We need per-row in original sched order later; compute as a map game_id -> features
    feat = {}
    # first pass chronological update
    # initialize last_loc empty
    for r in sched.sort_values(["start_utc", "game_id"]).itertuples():
        hid, aid = r.home_id, r.away_id
        # lookup prior
        def prior(tid):
            return last_loc.get(int(tid) if pd.notna(tid) else None)
        ph = prior(hid)
        pa = prior(aid) if pd.notna(aid) else None
        # game venue
        vlat, vlon, vtz = r.venue_lat, r.venue_lon, r.venue_tz
        # home travel: 0 if not neutral and we have a prior home and venue matches last home venue id, else haversine
        def travel(prior_loc):
            if prior_loc is None or not (pd.notna(vlat) and pd.notna(vlon)):
                if prior_loc is None:
                    return (np.nan, np.nan, True)
                return (np.nan, (vtz - prior_loc[3]) if pd.notna(vtz) and pd.notna(prior_loc[3]) else np.nan, True)
            miles = float(haversine_miles(prior_loc[1], prior_loc[2], vlat, vlon))
            tzs = (vtz - prior_loc[3]) if pd.notna(vtz) and pd.notna(prior_loc[3]) else np.nan
            return (miles, tzs, False)
        hm, hz, hmiss = travel(ph)
        am, az, amiss = travel(pa)
        # If not neutral and venue is the home team's listed home_venue_id, force home miles to 0
        if (r.neutral_site != True) and pd.notna(r.home_venue_id) and pd.notna(r.venue_id) and int(r.venue_id) == int(r.home_venue_id):
            hm, hmiss = 0.0, False if pd.notna(vlat) else True
        feat[int(r.game_id)] = dict(
            home_travel_miles=hm, away_travel_miles=am,
            home_tz_shift=hz, away_tz_shift=az,
            home_travel_missing=hmiss, away_travel_missing=amiss,
            venue_geo=r.venue_geo, venue_city=r.venue_city, venue_state=r.venue_state,
        )
        # update last home loc AFTER this game, only if this was a true home date
        if (r.neutral_site != True) and pd.notna(vlat):
            last_loc[int(hid)] = (r.venue_id, vlat, vlon, vtz)
        # away team's home loc is not updated from a road/neutral venue
    # also seed last_loc from listed home_venue city if we never saw a prior home game:
    # already handled as missing.
    geo_cov = {
        "unique_city_state": int(len(cov)),
        "match_counts": cov.match.value_counts(dropna=False).to_dict(),
        "share_ok_or_state_miss": float(cov.match.isin(["ok", "city_country_state_miss"]).mean()),
        "share_unmatched": float((cov.match == "unmatched_city").mean()),
        "n_with_coords": int(cov.lat.notna().sum()),
    }
    return feat, geo_cov, cov


def attach_predictions():
    hist = pd.read_parquet(PRE / "cbb_v2_predictions.parquet")
    replay = pd.read_parquet(PRE / "cbb_2026_27_replay_forecasts.parquet")
    hist["game_id"] = hist.game_id.astype(int)
    replay["game_id"] = replay.game_id.astype(int)
    # historical has season; replay is 2027
    if "season" not in replay.columns:
        replay["season"] = HOLDOUT_SEASON
    cols = ["game_id", "season", "mean_margin", "sd_margin", "mean_total", "sd_total"]
    if "day" in hist.columns:
        cols_h = cols + (["day"] if "day" in hist.columns else [])
    else:
        cols_h = cols
    keep_h = [c for c in ["game_id", "season", "day", "features_asof", "train_max_date", "mean_margin", "sd_margin", "mean_total", "sd_total"] if c in hist.columns]
    keep_r = [c for c in ["game_id", "season", "day", "features_asof", "train_max_date", "mean_margin", "sd_margin", "mean_total", "sd_total", "p_home_win"] if c in replay.columns]
    both = pd.concat([hist[keep_h], replay[keep_r]], ignore_index=True)
    both = both.drop_duplicates("game_id", keep="last")
    return both


def rest_flags(games):
    """Days since last game for each team, using only earlier starts."""
    rows = []
    last = {}
    g = games.sort_values(["start_utc", "game_id"])
    for r in g.itertuples():
        start = r.start_utc
        rec = {"game_id": int(r.game_id)}
        for side, tid in (("home", r.home_id), ("away", r.away_id)):
            prev = last.get(int(tid)) if pd.notna(tid) else None
            if prev is None or pd.isna(start) or pd.isna(prev):
                rec[f"{side}_rest_days"] = np.nan
                rec[f"{side}_b2b"] = 0.0
            else:
                days = (pd.Timestamp(start) - pd.Timestamp(prev)).total_seconds() / 86400.0
                rec[f"{side}_rest_days"] = min(days, 30.0)
                rec[f"{side}_b2b"] = 1.0 if days <= 1.25 else 0.0
        rows.append(rec)
        if pd.notna(start):
            last[int(r.home_id)] = start
            if pd.notna(r.away_id):
                last[int(r.away_id)] = start
    return pd.DataFrame(rows)


def main():
    if OUT.resolve() == SRC.resolve():
        raise SystemExit("refusing to write to data/cbb")
    OUT.mkdir(parents=True, exist_ok=True)
    games_path = OUT / "games.parquet"
    if not games_path.exists():
        raise SystemExit("run prepare_redirected.py first")
    games = pd.read_parquet(games_path)
    games["start_utc"] = pd.to_datetime(games.start_utc, utc=True)
    games["margin"] = games.home_score - games.away_score
    games["total"] = games.home_score + games.away_score
    gazetteer, _admin = load_gazetteer()
    sched = load_schedules()
    travel_map, geo_cov, city_cov = build_travel(games, sched, gazetteer)
    city_cov.to_csv(OUT / "city_geocode_coverage.csv", index=False)
    pred = attach_predictions()
    rest = rest_flags(games)
    frame = games.merge(pred, on="game_id", how="inner", suffixes=("", "_pred"))
    if "season_pred" in frame.columns and "season" in frame.columns:
        pass
    frame = frame.merge(rest, on="game_id", how="left")
    trav = pd.DataFrame.from_dict(travel_map, orient="index")
    trav.index.name = "game_id"
    trav = trav.reset_index()
    frame = frame.merge(trav, on="game_id", how="left")
    # residual targets only for finals with predictions
    frame["margin_resid"] = frame.margin - frame.mean_margin
    frame["total_resid"] = frame.total - frame.mean_total
    feat_cols = [
        "away_travel_miles", "home_travel_miles",
        "away_tz_shift", "home_tz_shift",
        "away_b2b", "home_b2b",
        "away_travel_missing", "home_travel_missing",
    ]
    # fill
    for c in ["away_travel_miles", "home_travel_miles"]:
        frame[c] = pd.to_numeric(frame[c], errors="coerce")
        frame[c] = frame[c].fillna(0.0)
    for c in ["away_tz_shift", "home_tz_shift"]:
        frame[c] = pd.to_numeric(frame[c], errors="coerce").fillna(0.0)
    for c in ["away_b2b", "home_b2b"]:
        frame[c] = pd.to_numeric(frame[c], errors="coerce").fillna(0.0)
    for c in ["away_travel_missing", "home_travel_missing"]:
        frame[c] = frame[c].fillna(True).astype(float)
    # also log miles
    frame["away_travel_log"] = np.log1p(frame.away_travel_miles)
    frame["home_travel_log"] = np.log1p(frame.home_travel_miles)
    feat_cols = feat_cols + ["away_travel_log", "home_travel_log"]

    train = frame[frame.season.isin(TRAIN_SEASONS) & frame.final & frame.margin.notna() & frame.mean_margin.notna()].copy()
    hold = frame[(frame.season == HOLDOUT_SEASON) & frame.mean_margin.notna()].copy()
    X_train = train[feat_cols].to_numpy(float)
    scaler = StandardScaler()
    Xs = scaler.fit_transform(X_train)
    ridge_m = Ridge(alpha=ALPHA)
    ridge_t = Ridge(alpha=ALPHA)
    ridge_m.fit(Xs, train.margin_resid.to_numpy(float))
    ridge_t.fit(Xs, train.total_resid.to_numpy(float))
    def apply_adj(df):
        X = scaler.transform(df[feat_cols].to_numpy(float))
        df = df.copy()
        df["travel_margin_adj"] = ridge_m.predict(X)
        df["travel_total_adj"] = ridge_t.predict(X)
        df["new_mean_margin"] = df.mean_margin + df.travel_margin_adj
        df["new_mean_total"] = df.mean_total + df.travel_total_adj
        df["new_p_home_win"] = [float(gt_probability(m, s, 0, no_ties=True)) for m, s in zip(df.new_mean_margin, df.sd_margin)]
        return df
    train = apply_adj(train)
    hold = apply_adj(hold)
    # save forecasts
    keep_cols = [c for c in [
        "game_id", "season", "start_utc", "home_id", "away_id", "home_abbr", "away_abbr",
        "neutral", "final", "margin", "total", "mean_margin", "sd_margin", "mean_total", "sd_total",
        "new_mean_margin", "new_mean_total", "travel_margin_adj", "travel_total_adj",
        "new_p_home_win", "away_travel_miles", "home_travel_miles", "away_tz_shift", "home_tz_shift",
        "away_b2b", "home_b2b", "away_rest_days", "home_rest_days",
    ] if c in hold.columns or c in train.columns]
    out_fore = pd.concat([train[keep_cols], hold[[c for c in keep_cols if c in hold.columns]]], ignore_index=True)
    out_fore.to_parquet(OUT / "forecasts.parquet", index=False)

    coefs = {
        "alpha": ALPHA,
        "train_seasons": sorted(TRAIN_SEASONS),
        "n_train": int(len(train)),
        "n_hold_with_forecast": int(len(hold)),
        "n_hold_finals": int(hold.final.sum()) if "final" in hold else None,
        "feature_cols": feat_cols,
        "scaler_mean": scaler.mean_.tolist(),
        "scaler_scale": scaler.scale_.tolist(),
        "margin_coef": dict(zip(feat_cols, ridge_m.coef_.tolist())),
        "margin_intercept": float(ridge_m.intercept_),
        "total_coef": dict(zip(feat_cols, ridge_t.coef_.tolist())),
        "total_intercept": float(ridge_t.intercept_),
        "train_margin_resid_rmse_v2": float(np.sqrt(np.mean(train.margin_resid ** 2))),
        "train_margin_resid_rmse_new": float(np.sqrt(np.mean((train.margin - train.new_mean_margin) ** 2))),
        "train_total_resid_rmse_v2": float(np.sqrt(np.mean(train.total_resid ** 2))),
        "train_total_resid_rmse_new": float(np.sqrt(np.mean((train.total - train.new_mean_total) ** 2))),
        "hold_finals_margin_rmse_v2": None,
        "hold_finals_margin_rmse_new": None,
    }
    hf = hold[hold.final & hold.margin.notna()]
    if len(hf):
        coefs["hold_finals_n"] = int(len(hf))
        coefs["hold_finals_margin_rmse_v2"] = float(np.sqrt(np.mean((hf.margin - hf.mean_margin) ** 2)))
        coefs["hold_finals_margin_rmse_new"] = float(np.sqrt(np.mean((hf.margin - hf.new_mean_margin) ** 2)))
        coefs["hold_finals_total_rmse_v2"] = float(np.sqrt(np.mean((hf.total - hf.mean_total) ** 2)))
        coefs["hold_finals_total_rmse_new"] = float(np.sqrt(np.mean((hf.total - hf.new_mean_total) ** 2)))
        # this is exposed 2026-27 through available finals, not T0
        coefs["hold_finals_start_min"] = str(hf.start_utc.min())
        coefs["hold_finals_start_max"] = str(hf.start_utc.max())
        coefs["hold_finals_after_T0"] = int((hf.start_utc > T0.tz_convert("UTC")).sum())

    # Score Kalshi contracts from the frozen replay row set, replacing model p
    # Re-derive contract p from new means using the same mapping as eval_2026_replay.py
    from importlib.machinery import SourceFileLoader
    # simpler: re-read prices and map using forecasts
    sys.path.insert(0, str(PRE))
    prices = pd.read_parquet(PRE / "kalshi_pregame_prices.parquet")
    prices = prices[prices.horizon == "last"].copy()
    meta = pd.read_parquet(PRE / "eligible_markets.parquet")
    data = prices.merge(meta[["ticker", "strike_type"]], on="ticker", validate="many_to_one")
    # forecasts lookup
    fmap = pd.concat([train, hold], ignore_index=True).drop_duplicates("game_id", keep="last")
    fmap["gid"] = fmap.game_id.astype(str)
    fmap = fmap.set_index("gid")
    # need team names for orientation — use games table plus PRE helpers
    import re as _re
    from map_markets import games as map_games, name_set, key
    gm = {(g["sport"], str(g["game_id"])): g for g in map_games()}
    rows = []
    rejected = {}
    for m in data.itertuples():
        sport = "cbb" if "AMB" in str(m.series) else "cfb"
        if sport != "cbb":
            continue
        family = "winner" if str(m.series).endswith("GAME") else "spread" if str(m.series).endswith("SPREAD") else "total"
        date = str(m.scheduled_start_utc)[:10]
        phase = "development" if date < "2026-08-01" else "replay_2026"
        if phase == "replay_2026" and date > "2026-11-28":
            continue
        gid = str(m.game_id)
        if gid not in fmap.index:
            rejected["no_forecast"] = rejected.get("no_forecast", 0) + 1
            continue
        bid, ask = m.yes_bid, m.yes_ask
        if not (pd.notna(bid) and pd.notna(ask) and 0 < bid <= ask < 1):
            continue
        g = gm.get((sport, gid))
        if not g:
            rejected["no_map_game"] = rejected.get("no_map_game", 0) + 1
            continue
        p = fmap.loc[gid]
        if isinstance(p, pd.DataFrame):
            p = p.iloc[0]
        title = str(m.yes_sub_title)
        if family == "total":
            if getattr(m, "strike_type", None) != "greater" or not _re.match(r"^Over\s+[\d.]+\s+points", title, _re.I) or pd.isna(m.floor_strike):
                continue
            probability = float(gt_probability(p.new_mean_total, p.sd_total, float(m.floor_strike)))
            v2p = float(gt_probability(p.mean_total, p.sd_total, float(m.floor_strike)))
        else:
            team = title if family == "winner" else _re.sub(r"\s+wins by\s+(?:over|more than)\s+[-\d.]+\s+points.*$", "", title, flags=_re.I)
            h = key(team) in name_set(g, "home")
            a = key(team) in name_set(g, "away")
            if h == a:
                rejected["unmatched_team"] = rejected.get("unmatched_team", 0) + 1
                continue
            direction = 1 if h else -1
            if family == "winner":
                hp = float(gt_probability(p.new_mean_margin, p.sd_margin, 0, no_ties=True))
                probability = hp if h else 1 - hp
                hp2 = float(gt_probability(p.mean_margin, p.sd_margin, 0, no_ties=True))
                v2p = hp2 if h else 1 - hp2
            else:
                if getattr(m, "strike_type", None) != "greater" or pd.isna(m.floor_strike) or team == title:
                    continue
                number = _re.search(r"wins by\s+(?:over|more than)\s+([-\d.]+)", title, _re.I)
                if not number or abs(float(number.group(1)) - float(m.floor_strike)) > 1e-9:
                    continue
                probability = float(gt_probability(direction * p.new_mean_margin, p.sd_margin, float(m.floor_strike), no_ties=True))
                v2p = float(gt_probability(direction * p.mean_margin, p.sd_margin, float(m.floor_strike), no_ties=True))
        rows.append({
            "sport": sport, "family": family, "phase": phase, "game_id": gid,
            "ticker": m.ticker, "start_utc": m.scheduled_start_utc,
            "model": float(np.clip(probability, 0.001, 0.999)),
            "v2_model": float(np.clip(v2p, 0.001, 0.999)),
            "bid": float(bid), "ask": float(ask), "mid": float((bid + ask) / 2.0),
            "y": int(m.result == "yes"),
        })
    scored = pd.DataFrame(rows)
    # market-anchored blend: fit on development only, apply to replay_2026
    scored["blend"] = np.nan
    blend_info = {}
    for family in ("winner", "spread", "total"):
        train_r = scored[(scored.family == family) & (scored.phase == "development")]
        test_m = (scored.family == family) & (scored.phase == "replay_2026")
        if train_r.game_id.nunique() < 100 or train_r.y.nunique() < 2:
            blend_info[family] = {"status": "unavailable", "prior_games": int(train_r.game_id.nunique()), "rows": int(len(train_r))}
            continue
        clf = LogisticRegression(C=1, max_iter=1000, random_state=SEED)
        clf.fit(logit(np.clip(train_r[["model", "mid"]].to_numpy(), 0.001, 0.999)), train_r.y)
        blend_info[family] = {"status": "fit", "prior_games": int(train_r.game_id.nunique()), "rows": int(len(train_r)), "coef": clf.coef_.ravel().tolist(), "intercept": float(clf.intercept_[0])}
        if test_m.any():
            scored.loc[test_m, "blend"] = clf.predict_proba(logit(np.clip(scored.loc[test_m, ["model", "mid"]].to_numpy(), 0.001, 0.999)))[:, 1]
    scored.to_parquet(OUT / "scored_contracts.parquet", index=False)

    results = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "bootstrap_draws": BOOT,
        "sign": "model minus benchmark; negative means the model beats the benchmark (SEGMENT_SCOREBOARD convention)",
        "promotion": {
            "this_model_t0_n_ask": 0,
            "status": "NON-EVIDENCE",
            "reason": "No pre-start model p from this travel-augmented track exists for games starting after T0. Exposed 2026-27 Kalshi scores through 2026-11-28 are not promotion evidence.",
        },
        "geo": geo_cov,
        "fit": coefs,
        "rejected_mappings": rejected,
        "blend": blend_info,
        "cells": {},
    }
    for family in ("winner", "spread", "total"):
        sub = scored[(scored.family == family) & (scored.phase == "replay_2026")]
        cell = {
            "n_rows": int(len(sub)),
            "n_games": int(sub.game_id.nunique()) if len(sub) else 0,
            "n_ask": int(len(sub)),
            "window": "exposed 2026-27 Kalshi last pre-start candle through 2026-11-28; NOT T0; NOT promotion",
            "status": "OPEN — exposed diagnostic, non-evidence for promotion",
        }
        if len(sub):
            cell["vs_ask"] = bootstrap_diff(sub.model, sub.ask, sub.y, sub.game_id)
            cell["vs_mid"] = bootstrap_diff(sub.model, sub.mid, sub.y, sub.game_id)
            cell["v2_vs_ask"] = bootstrap_diff(sub.v2_model, sub.ask, sub.y, sub.game_id)
            if sub.blend.notna().any():
                bsub = sub[sub.blend.notna()]
                cell["blend_vs_ask"] = bootstrap_diff(bsub.blend, bsub.ask, bsub.y, bsub.game_id)
            cell["bands_by_ask"] = calibration_and_bands(sub.model, sub.ask, sub.y)
            cell["gap_quantiles_model_minus_ask"] = {
                "q10": float(np.quantile(sub.model - sub.ask, 0.10)),
                "q50": float(np.quantile(sub.model - sub.ask, 0.50)),
                "q90": float(np.quantile(sub.model - sub.ask, 0.90)),
                "mean": float((sub.model - sub.ask).mean()),
                "mae": float((sub.model - sub.ask).abs().mean()),
            }
        results["cells"][family] = cell

    # development window: in-sample for travel fit (seasons 2024-26 include 2025-26 priced months)
    for family in ("winner", "spread", "total"):
        sub = scored[(scored.family == family) & (scored.phase == "development")]
        results["cells"][f"{family}_development_INSAMPLE"] = {
            "n_rows": int(len(sub)),
            "n_games": int(sub.game_id.nunique()) if len(sub) else 0,
            "status": "NON-EVIDENCE — in-sample / earlier season used to fit travel residual",
            "vs_ask": bootstrap_diff(sub.model, sub.ask, sub.y, sub.game_id) if len(sub) else None,
        }

    # sportsbook closes, 2027 exposed finals only (and train-era as context)
    closes = pd.read_parquet(SRC / "closing_lines.parquet")
    close_eval = {}
    merged = hf.merge(closes, on="game_id", how="left", suffixes=("", "_close")) if len(hf) else pd.DataFrame()
    close_eval["hold_finals_with_forecast"] = int(len(hf))
    close_eval["hold_finals_with_close"] = int(merged.home_ml.notna().sum()) if len(merged) and "home_ml" in merged else 0
    if len(merged) and merged.home_ml.notna().any():
        m = merged[merged.home_ml.notna() & merged.away_ml.notna()].copy()
        ph = american_to_prob(m.home_ml)
        pa = american_to_prob(m.away_ml)
        vig = ph + pa
        m["close_p_home"] = ph / vig
        m["y_home"] = (m.margin > 0).astype(int)
        # exclude ties
        m = m[m.margin != 0]
        close_eval["winner"] = bootstrap_diff(m.new_p_home_win, m.close_p_home, m.y_home, m.game_id)
        close_eval["winner"]["note"] = "Context only; ESPN explicit close no-vig vs model. Not Kalshi n_ask."
        # spread
        if "home_spread" in m.columns:
            sm = m[m.home_spread.notna()].copy()
            # cover if margin + home_spread > 0; push if equal
            line = -sm.home_spread
            # integer push
            push = np.isclose(sm.margin, line) if False else (sm.margin == np.round(-sm.home_spread * 2) / 2 * 0)
            # better: push when margin == -home_spread for integer lines
            sm["push"] = np.isclose(sm.margin + sm.home_spread, 0.0)
            sm = sm[~sm.push]
            sm["p_cover"] = [float(gt_probability(mm, sd, -hs)) for mm, sd, hs in zip(sm.new_mean_margin, sm.sd_margin, sm.home_spread)]
            sm["y_cover"] = (sm.margin + sm.home_spread > 0).astype(int)
            # market no-vig from spread odds
            ps = american_to_prob(sm.home_spread_odds)
            psk = american_to_prob(sm.away_spread_odds)
            sm["close_p_cover"] = ps / (ps + psk)
            close_eval["spread"] = bootstrap_diff(sm.p_cover, sm.close_p_cover, sm.y_cover, sm.game_id)
        if "total" in m.columns:
            tm = m[m.total.notna() & m.over_odds.notna() & m.under_odds.notna()].copy()
            # column total is game total points AND close line — disambiguate
            # after merge, closing line is 'total' from closes; game total may be overwritten!
            pass
    results["sportsbook_close_2027_exposed"] = close_eval

    # redo close join more carefully
    if len(hf):
        c = closes.copy()
        c = c.rename(columns={"total": "close_total"})
        m = hf.merge(c, on="game_id", how="inner")
        results["sportsbook_close_2027_exposed"]["joined_rows"] = int(len(m))
        if len(m) and m.home_ml.notna().any():
            m2 = m[m.home_ml.notna() & m.away_ml.notna() & (m.margin != 0)].copy()
            ph = american_to_prob(m2.home_ml)
            pa = american_to_prob(m2.away_ml)
            m2["close_p_home"] = ph / (ph + pa)
            results["sportsbook_close_2027_exposed"]["winner"] = bootstrap_diff(m2.new_p_home_win, m2.close_p_home, (m2.margin > 0).astype(int), m2.game_id)
            results["sportsbook_close_2027_exposed"]["winner_n"] = int(len(m2))
        if len(m) and "home_spread" in m.columns:
            sm = m[m.home_spread.notna() & m.home_spread_odds.notna() & m.away_spread_odds.notna()].copy()
            sm = sm[~np.isclose(sm.margin + sm.home_spread, 0.0)]
            sm["p_cover"] = [float(gt_probability(mm, sd, -hs)) for mm, sd, hs in zip(sm.new_mean_margin, sm.sd_margin, sm.home_spread)]
            sm["y_cover"] = (sm.margin + sm.home_spread > 0).astype(int)
            ps = american_to_prob(sm.home_spread_odds)
            psk = american_to_prob(sm.away_spread_odds)
            sm["close_p_cover"] = ps / (ps + psk)
            results["sportsbook_close_2027_exposed"]["spread"] = bootstrap_diff(sm.p_cover, sm.close_p_cover, sm.y_cover, sm.game_id)
        if len(m) and "close_total" in m.columns:
            tm = m[m.close_total.notna() & m.over_odds.notna() & m.under_odds.notna()].copy()
            tm = tm[~np.isclose(tm.total, tm.close_total)]
            tm["p_over"] = [float(gt_probability(mu, sd, line)) for mu, sd, line in zip(tm.new_mean_total, tm.sd_total, tm.close_total)]
            tm["y_over"] = (tm.total > tm.close_total).astype(int)
            po = american_to_prob(tm.over_odds)
            pu = american_to_prob(tm.under_odds)
            tm["close_p_over"] = po / (po + pu)
            results["sportsbook_close_2027_exposed"]["total"] = bootstrap_diff(tm.p_over, tm.close_p_over, tm.y_over, tm.game_id)
        results["sportsbook_close_2027_exposed"]["note"] = "Context only, early-season 2027 closes (n around 140 in the shared file), already exposed, not Kalshi n_ask, not promotion."

    # NBA comparison anchors (to be cited from committed reports, numbers copied only after verification in REPORT)
    results["nba_comparison_note"] = (
        "Compare CBB model-minus-ask Brier on the exposed priced sample to committed NBA rows in SEGMENT_SCOREBOARD.md. "
        "Do not treat a larger disagreement as an edge."
    )
    (HERE / "results.json").write_text(json.dumps(results, indent=2, default=str) + "\n")
    print(json.dumps({
        "wrote": str(HERE / "results.json"),
        "n_train": coefs["n_train"],
        "n_hold": coefs["n_hold_with_forecast"],
        "replay_rows": int(len(scored[scored.phase == "replay_2026"])),
        "t0_n_ask": 0,
        "rejected": rejected,
        "geo_ok_share": geo_cov.get("share_ok_or_state_miss"),
    }, indent=2, default=str))


if __name__ == "__main__":
    main()

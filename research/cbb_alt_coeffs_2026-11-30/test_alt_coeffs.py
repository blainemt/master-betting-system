#!/usr/bin/env python3
"""Walk-forward NCAAB alt-line coefficient tests. PREREG.md was written first.

Reads official data/cbb features + closes, plus read-only gazetteer / Kalshi
price files. Writes only under research/cbb_alt_coeffs_2026-11-30/.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SRC = ROOT / "data" / "cbb"
TRACK = ROOT / "research" / "cbb_track_2026-11-30"
PRE = ROOT / "research" / "college_pregame_2026-11-28"
CBB = ROOT / "research" / "cbb"
sys.path.insert(0, str(CBB))
sys.path.insert(0, str(TRACK))
from evaluate import alternate_rows, implied, paired_fair  # noqa: E402
from fit_eval import build_travel, load_gazetteer, load_schedules, rest_flags  # noqa: E402
from model import apply_calibrator, eq_probability, fit_calibrator, gt_probability  # noqa: E402

SEED = 20261130
BOOT = 1000
MIN_N = 200
BLOWOUT = 20.0
B2B_DAYS = 1.25
REST_CAP = 30.0
FORM_N = 3
PACE_N = 5
MIN_PRIOR = 2
PT = ZoneInfo("America/Los_Angeles")


def now_pt():
    return datetime.now(PT).isoformat()


def brier(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def log_loss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log1p(-p)))


def rmse(y, pred):
    return float(np.sqrt(np.mean((np.asarray(y, float) - np.asarray(pred, float)) ** 2)))


def cluster_ci(values, groups, n=BOOT, seed=SEED):
    """Percentile CI for the mean of per-row values, resampling games."""
    v = np.asarray(values, float)
    g = np.asarray(groups).astype(str)
    ok = np.isfinite(v)
    v, g = v[ok], g[ok]
    if v.size < 2:
        return {"n_rows": int(v.size), "n_games": int(pd.Series(g).nunique()) if v.size else 0, "mean": None, "ci95": [None, None]}
    games, inv = np.unique(g, return_inverse=True)
    idx_by = [np.where(inv == i)[0] for i in range(len(games))]
    rng = np.random.default_rng(seed)
    means = np.empty(n)
    for i in range(n):
        draw = rng.integers(0, len(games), size=len(games))
        sel = np.concatenate([idx_by[j] for j in draw])
        means[i] = v[sel].mean()
    return {
        "n_rows": int(v.size),
        "n_games": int(len(games)),
        "mean": float(v.mean()),
        "ci95": [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))],
    }


def fit_abc(y, mean, factor):
    """actual ~ a + b*model_mean + c*factor. Returns None if degenerate."""
    y = np.asarray(y, float)
    m = np.asarray(mean, float)
    f = np.asarray(factor, float)
    ok = np.isfinite(y) & np.isfinite(m) & np.isfinite(f)
    y, m, f = y[ok], m[ok], f[ok]
    if y.size < 50 or np.unique(f).size < 2:
        return None
    X = np.column_stack([np.ones(y.size), m, f])
    beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    return {"a": float(beta[0]), "b": float(beta[1]), "c": float(beta[2]), "n": int(y.size)}


def apply_abc(coef, mean, factor):
    return coef["a"] + coef["b"] * np.asarray(mean, float) + coef["c"] * np.asarray(factor, float)


def load_calibrated():
    feats = pd.read_parquet(SRC / "features.parquet")
    feats["start_utc"] = pd.to_datetime(feats.start_utc, utc=True)
    finals = feats[feats.final & feats.margin.notna() & (feats.margin != 0)].copy()
    parts = []
    for season, train_hi in [(2025, 2024), (2026, 2025), (2027, 2026)]:
        train = finals[(finals.season >= 2024) & (finals.season <= train_hi)]
        cal = fit_calibrator(train)
        pred = apply_calibrator(feats[feats.season == season].copy(), cal)
        pred["cal_train_through"] = int(train_hi)
        parts.append(pred)
    # 2024 gets a same-definition raw-only affine from nothing: leave raw as mean via identity-like
    # We do not use 2024 as an OOS window. Attach uncalibrated raw as mean for factor construction only.
    y24 = feats[feats.season == 2024].copy()
    y24["mean_margin"] = y24.raw_margin
    y24["mean_total"] = y24.raw_total
    # sd from 2025 calibrator trained on 2024 (for completeness; 2024 is train-only)
    cal25 = fit_calibrator(finals[finals.season == 2024])
    y24 = apply_calibrator(y24, cal25)
    y24["cal_train_through"] = 2023
    out = pd.concat(parts + [y24], ignore_index=True)
    closes = pd.read_parquet(SRC / "closing_lines.parquet")
    drop = [c for c in closes.columns if c in out.columns and c != "game_id"]
    out = out.merge(closes.drop(columns=drop), on="game_id", how="left")
    return out


def attach_schedule_factors(games):
    gazetteer, _ = load_gazetteer()
    sched = load_schedules()
    travel_map, geo_cov, city_cov = build_travel(games, sched, gazetteer)
    city_cov.to_csv(HERE / "city_geocode_coverage.csv", index=False)
    rest = rest_flags(games)
    trav = pd.DataFrame.from_dict(travel_map, orient="index")
    trav.index.name = "game_id"
    trav = trav.reset_index()
    return rest, trav, geo_cov


def rolling_team_stats(feats, boxes):
    """Leak-free prior-game team stats from earlier finals only."""
    box = boxes.copy()
    box["game_id"] = box.game_id.astype(int)
    box["team_id"] = box.team_id.astype(int)
    for c in ["field_goals_attempted", "offensive_rebounds", "turnovers", "free_throws_attempted",
              "three_point_field_goals_attempted", "three_point_field_goals_made", "fouls",
              "team_score", "opponent_team_score"]:
        if c in box.columns:
            box[c] = pd.to_numeric(box[c], errors="coerce")
    box["poss"] = box.field_goals_attempted - box.offensive_rebounds + box.turnovers + 0.475 * box.free_throws_attempted
    box["fta_rate"] = box.free_throws_attempted / box.poss.replace(0, np.nan)
    box["three_par"] = box.three_point_field_goals_attempted / box.field_goals_attempted.replace(0, np.nan)
    box["three_pct"] = box.three_point_field_goals_made / box.three_point_field_goals_attempted.replace(0, np.nan)
    box = box.merge(feats[["game_id", "start_utc", "tempo", "box_valid", "final", "margin", "raw_margin",
                           "home_id", "away_id"]], on="game_id", how="left")
    # allowed 3P% from the opponent row in the same game (known only after the game; used as PRIOR later)
    opp = box[["game_id", "team_id", "three_pct"]].rename(columns={"team_id": "opponent_team_id", "three_pct": "opp_three_pct"})
    # opponent_team_id already on box
    if "opponent_team_id" in box.columns:
        box = box.merge(opp, on=["game_id", "opponent_team_id"], how="left")
        box["three_pct_allowed"] = box.opp_three_pct
    else:
        box["three_pct_allowed"] = np.nan

    # signed residual from the team's point of view
    is_home = box.team_id == box.home_id
    box["signed_resid"] = np.where(is_home, box.margin - box.raw_margin, -(box.margin) - (-box.raw_margin))
    box["win_margin"] = np.where(is_home, box.margin, -box.margin)

    box = box[box.final.fillna(False) & box.box_valid.fillna(False)].copy()
    box = box.sort_values(["start_utc", "game_id"])

    recs = []
    # per team chronologically, store history then emit priors for each of the team's later games
    # We'll instead walk all feature games and look up history. Build a list per team.
    hist = {}
    # also need priors for games that may lack a box (still use prior finals)
    games = feats.sort_values(["start_utc", "game_id"])
    # Pre-group box rows by team in time order
    team_hist = {int(t): [] for t in set(feats.home_id).union(set(feats.away_id))}
    box_by_game = {int(g): recs_ for g, recs_ in box.groupby("game_id")}

    out_rows = []
    for r in games.itertuples():
        row = {"game_id": int(r.game_id)}
        for side, tid in (("home", int(r.home_id)), ("away", int(r.away_id))):
            h = team_hist[tid]
            n = len(h)
            row[f"{side}_prior_games_box"] = n
            if n >= MIN_PRIOR:
                last = h[-PACE_N:]
                row[f"{side}_prior_tempo"] = float(np.nanmean([x["tempo"] for x in last]))
                row[f"{side}_fta_rate"] = float(np.nanmean([x["fta_rate"] for x in last]))
                row[f"{side}_three_par"] = float(np.nanmean([x["three_par"] for x in last]))
                row[f"{side}_three_pct_allowed"] = float(np.nanmean([x["three_pct_allowed"] for x in last]))
            else:
                row[f"{side}_prior_tempo"] = np.nan
                row[f"{side}_fta_rate"] = np.nan
                row[f"{side}_three_par"] = np.nan
                row[f"{side}_three_pct_allowed"] = np.nan
            if n >= 1:
                prev = h[-1]
                row[f"{side}_off_blowout"] = 1.0 if prev["win_margin"] >= BLOWOUT else 0.0
            else:
                row[f"{side}_off_blowout"] = np.nan
            if n >= FORM_N:
                row[f"{side}_form_l3"] = float(np.nanmean([x["signed_resid"] for x in h[-FORM_N:]]))
            else:
                row[f"{side}_form_l3"] = np.nan
        out_rows.append(row)
        # AFTER the game, if it is a boxed final, append to history
        if bool(r.final) and int(r.game_id) in box_by_game:
            for rec in box_by_game[int(r.game_id)].itertuples():
                tid = int(rec.team_id)
                if tid in team_hist:
                    team_hist[tid].append({
                        "tempo": rec.tempo if pd.notna(rec.tempo) else np.nan,
                        "fta_rate": rec.fta_rate if pd.notna(rec.fta_rate) else np.nan,
                        "three_par": rec.three_par if pd.notna(rec.three_par) else np.nan,
                        "three_pct_allowed": rec.three_pct_allowed if pd.notna(rec.three_pct_allowed) else np.nan,
                        "signed_resid": rec.signed_resid if pd.notna(rec.signed_resid) else np.nan,
                        "win_margin": rec.win_margin if pd.notna(rec.win_margin) else np.nan,
                    })
        elif bool(r.final) and pd.notna(getattr(r, "margin", np.nan)):
            # still update form/blowout using game-level margin even without a box, tempo stays skipped
            for side, tid in (("home", int(r.home_id)), ("away", int(r.away_id))):
                signed = (r.margin - r.raw_margin) if side == "home" else (-r.margin - (-r.raw_margin))
                win_m = r.margin if side == "home" else -r.margin
                team_hist[tid].append({
                    "tempo": r.tempo if pd.notna(r.tempo) else np.nan,
                    "fta_rate": np.nan,
                    "three_par": np.nan,
                    "three_pct_allowed": np.nan,
                    "signed_resid": signed,
                    "win_margin": win_m,
                })
    return pd.DataFrame(out_rows)


def load_boxes():
    parts = []
    for season in range(2023, 2028):
        p = SRC / f"team_box_{season}.parquet"
        if p.exists():
            parts.append(pd.read_parquet(p))
    return pd.concat(parts, ignore_index=True)


def assemble():
    feats = load_calibrated()
    rest, trav, geo_cov = attach_schedule_factors(feats[["game_id", "start_utc", "home_id", "away_id", "season", "final", "neutral"]].copy() if "neutral" in feats.columns else feats)
    # rest_flags expects games with start_utc, game_id, home_id, away_id — already used feats
    boxes = load_boxes()
    team = rolling_team_stats(feats, boxes)
    frame = feats.merge(rest, on="game_id", how="left").merge(trav, on="game_id", how="left").merge(team, on="game_id", how="left")
    frame["coaching_pace"] = frame.home_prior_tempo + frame.away_prior_tempo
    frame["coaching_blowout_rest_margin"] = frame.away_off_blowout - frame.home_off_blowout
    frame["coaching_blowout_rest_total"] = frame.home_off_blowout + frame.away_off_blowout
    frame["coaching_foul_tendency"] = frame.home_fta_rate + frame.away_fta_rate
    frame["fatigue_b2b"] = frame.away_b2b - frame.home_b2b
    frame["fatigue_rest"] = np.where(
        frame.home_rest_days.notna() & frame.away_rest_days.notna(),
        frame.home_rest_days.clip(upper=REST_CAP) - frame.away_rest_days.clip(upper=REST_CAP),
        np.nan,
    )
    # travel: missing stays missing
    hm = pd.to_numeric(frame.home_travel_miles, errors="coerce")
    am = pd.to_numeric(frame.away_travel_miles, errors="coerce")
    frame["fatigue_travel"] = am - hm
    frame["form_l3"] = frame.home_form_l3 - frame.away_form_l3
    frame["matchup_three"] = (
        frame.home_three_par * frame.away_three_pct_allowed
        + frame.away_three_par * frame.home_three_pct_allowed
    )
    meta = {
        "geo_cov": geo_cov,
        "travel_missing_share": float(frame.fatigue_travel.isna().mean()),
        "n_rows": int(len(frame)),
    }
    return frame, meta


FACTORS = [
    # name, column, target_col, mean_col, sd_col, kind
    ("coaching_pace", "coaching_pace", "total_points", "mean_total", "sd_total", "total"),
    ("coaching_blowout_rest_margin", "coaching_blowout_rest_margin", "margin", "mean_margin", "sd_margin", "spread"),
    ("coaching_blowout_rest_total", "coaching_blowout_rest_total", "total_points", "mean_total", "sd_total", "total"),
    ("coaching_foul_tendency", "coaching_foul_tendency", "total_points", "mean_total", "sd_total", "total"),
    ("fatigue_b2b", "fatigue_b2b", "margin", "mean_margin", "sd_margin", "spread"),
    ("fatigue_rest", "fatigue_rest", "margin", "mean_margin", "sd_margin", "spread"),
    ("fatigue_travel", "fatigue_travel", "margin", "mean_margin", "sd_margin", "spread"),
    ("form_l3", "form_l3", "margin", "mean_margin", "sd_margin", "spread"),
    ("matchup_three", "matchup_three", "total_points", "mean_total", "sd_total", "total"),
]


def oos_slice(frame, season):
    return frame[frame.season == season].copy()


def train_slice(frame, season):
    # walk-forward: fit on 2024..season-1
    return frame[frame.season.ge(2024) & frame.season.lt(season)].copy()


def usable(df, col, target, mean):
    return df[df.final & df[col].notna() & df[target].notna() & df[mean].notna() & (df.margin != 0)].copy()


def assoc_and_rmse(train, hold, col, target, mean):
    t = usable(train, col, target, mean)
    h = usable(hold, col, target, mean)
    coef = fit_abc(t[target], t[mean], t[col]) if len(t) else None
    # slope of residual on factor (hold and train)
    def slope(df):
        resid = df[target] - df[mean]
        x, y, g = df[col].to_numpy(), resid.to_numpy(), df.game_id.to_numpy()
        ok = np.isfinite(x) & np.isfinite(y)
        x, y, g = x[ok], y[ok], g[ok]
        if x.size < 30 or np.unique(x).size < 2:
            return {"n": int(x.size), "slope": None}
        X = np.column_stack([np.ones(x.size), x])
        beta = np.linalg.lstsq(X, y, rcond=None)[0]
        # bootstrap slope
        games, inv = np.unique(g.astype(str), return_inverse=True)
        idx_by = [np.where(inv == i)[0] for i in range(len(games))]
        rng = np.random.default_rng(SEED)
        slopes = np.empty(BOOT)
        for i in range(BOOT):
            draw = rng.integers(0, len(games), size=len(games))
            sel = np.concatenate([idx_by[j] for j in draw])
            xs, ys = x[sel], y[sel]
            var = np.sum((xs - xs.mean()) ** 2)
            slopes[i] = (np.sum((xs - xs.mean()) * (ys - ys.mean())) / var) if var else 0.0
        return {
            "n": int(x.size),
            "n_games": int(len(games)),
            "slope": float(beta[1]),
            "ci95": [float(np.percentile(slopes, 2.5)), float(np.percentile(slopes, 97.5))],
            "excludes_zero": bool(np.percentile(slopes, 2.5) > 0 or np.percentile(slopes, 97.5) < 0),
        }

    rec = {"train_n": int(len(t)), "hold_n": int(len(h)), "coef": coef, "train_slope": slope(t) if len(t) else None, "hold_slope": slope(h) if len(h) else None}
    if coef is None or len(h) < 2:
        rec["rmse"] = {"n": int(len(h)), "diff": None}
        return rec
    base = h[mean].to_numpy()
    adj = apply_abc(coef, h[mean], h[col])
    y = h[target].to_numpy()
    g = h.game_id.to_numpy()
    d = (adj - y) ** 2 - (base - y) ** 2  # MSE diff; we'll also report RMSE point
    ci = cluster_ci(d, g)
    rec["rmse"] = {
        "n": int(len(h)),
        "n_games": int(h.game_id.nunique()),
        "rmse_base": rmse(y, base),
        "rmse_adj": rmse(y, adj),
        "rmse_diff": rmse(y, adj) - rmse(y, base),
        "mse_diff_mean": ci["mean"],
        "mse_diff_ci95": ci["ci95"],
        "adj_better_ci": bool(ci["ci95"][1] is not None and ci["ci95"][1] < 0),
    }
    rec["hold_pred"] = None  # filled by caller if needed
    rec["_adj"] = adj
    rec["_hold"] = h
    return rec


def dk_scores(hold, coef, col, target, mean, sd, kind):
    """Main close line + synthetic alts. kind is 'spread' or 'total'."""
    h = hold[hold.final & hold[col].notna() & hold[target].notna() & hold[mean].notna()].copy()
    if coef is None or len(h) == 0:
        return {"main": {"n": 0}, "synthetic_alts": {"n": 0}}
    h["adj_mean"] = apply_abc(coef, h[mean], h[col])
    out = {}
    # main close
    if kind == "spread":
        priced = h[h.home_spread.notna() & h.home_spread_odds.notna() & h.away_spread_odds.notna()].copy()
        if len(priced):
            thresh = -priced.home_spread
            push = np.where(thresh == thresh.round(), eq_probability(priced.adj_mean, priced[sd], thresh, True), 0.0)
            p_adj = gt_probability(priced.adj_mean, priced[sd], thresh, True) / np.clip(1 - push, 1e-6, 1)
            push_b = np.where(thresh == thresh.round(), eq_probability(priced[mean], priced[sd], thresh, True), 0.0)
            p_base = gt_probability(priced[mean], priced[sd], thresh, True) / np.clip(1 - push_b, 1e-6, 1)
            y = (priced.margin > thresh).astype(float)
            # exclude exact pushes
            not_push = priced.margin != thresh
            priced, p_adj, p_base, y = priced[not_push], np.asarray(p_adj)[not_push], np.asarray(p_base)[not_push], y[not_push]
            mkt = paired_fair(priced.home_spread_odds, priced.away_spread_odds)
            out["main"] = _pair_score(p_adj, p_base, mkt, y, priced.game_id)
        else:
            out["main"] = {"n": 0, "n_games": 0}
    else:
        priced = h[h.total.notna() & h.over_odds.notna() & h.under_odds.notna()].copy()
        if len(priced):
            push = np.where(priced.total == priced.total.round(), eq_probability(priced.adj_mean, priced[sd], priced.total), 0.0)
            p_adj = gt_probability(priced.adj_mean, priced[sd], priced.total) / np.clip(1 - push, 1e-6, 1)
            push_b = np.where(priced.total == priced.total.round(), eq_probability(priced[mean], priced[sd], priced.total), 0.0)
            p_base = gt_probability(priced[mean], priced[sd], priced.total) / np.clip(1 - push_b, 1e-6, 1)
            y = (priced.total_points > priced.total).astype(float)
            not_push = priced.total_points != priced.total
            priced, p_adj, p_base, y = priced[not_push], np.asarray(p_adj)[not_push], np.asarray(p_base)[not_push], y[not_push]
            mkt = paired_fair(priced.over_odds, priced.under_odds)
            out["main"] = _pair_score(p_adj, p_base, mkt, y, priced.game_id)
        else:
            out["main"] = {"n": 0, "n_games": 0}
    # synthetic alts vs actuals only (need official mean_* names)
    alt_src = h.copy()
    # alternate_rows expects mean_margin/sd_margin/margin and mean_total/sd_total/total_points
    # For adj, temporarily swap mean
    if kind == "spread":
        tmp = alt_src.copy()
        tmp["mean_margin"] = tmp["adj_mean"]
        # ensure required cols
        alt_adj = alternate_rows(tmp)
        tmp2 = alt_src.copy()
        alt_base = alternate_rows(tmp2)
        alt_adj = alt_adj[alt_adj.kind == "synthetic_alt_spread"]
        alt_base = alt_base[alt_base.kind == "synthetic_alt_spread"]
    else:
        tmp = alt_src.copy()
        tmp["mean_total"] = tmp["adj_mean"]
        alt_adj = alternate_rows(tmp)
        alt_base = alternate_rows(alt_src)
        alt_adj = alt_adj[alt_adj.kind == "synthetic_alt_total"]
        alt_base = alt_base[alt_base.kind == "synthetic_alt_total"]
    merged = alt_adj.merge(alt_base, on=["game_id", "kind", "line", "direction"], suffixes=("_adj", "_base"))
    out["synthetic_alts"] = _pair_score(merged.p_adj, merged.p_base, None, merged.y_adj, merged.game_id)
    return out


def _pair_score(p_adj, p_base, p_mkt, y, groups):
    p_adj = np.asarray(p_adj, float)
    p_base = np.asarray(p_base, float)
    y = np.asarray(y, float)
    g = np.asarray(groups)
    ok = np.isfinite(p_adj) & np.isfinite(p_base) & np.isfinite(y)
    if p_mkt is not None:
        p_mkt = np.asarray(p_mkt, float)
        ok = ok & np.isfinite(p_mkt)
    p_adj, p_base, y, g = p_adj[ok], p_base[ok], y[ok], g[ok]
    if p_mkt is not None:
        p_mkt = p_mkt[ok]
    if p_adj.size == 0:
        return {"n": 0, "n_games": 0}
    rec = {
        "n": int(p_adj.size),
        "n_games": int(pd.Series(g).nunique()),
        "brier_adj": brier(p_adj, y),
        "brier_base": brier(p_base, y),
        "logloss_adj": log_loss(p_adj, y),
        "logloss_base": log_loss(p_base, y),
        "brier_adj_minus_base": cluster_ci((p_adj - y) ** 2 - (p_base - y) ** 2, g),
        "logloss_adj_minus_base": cluster_ci(
            -(y * np.log(np.clip(p_adj, 1e-6, 1 - 1e-6)) + (1 - y) * np.log1p(-np.clip(p_adj, 1e-6, 1 - 1e-6)))
            + (y * np.log(np.clip(p_base, 1e-6, 1 - 1e-6)) + (1 - y) * np.log1p(-np.clip(p_base, 1e-6, 1 - 1e-6))),
            g,
        ),
    }
    if p_mkt is not None:
        rec["brier_mkt"] = brier(p_mkt, y)
        rec["logloss_mkt"] = log_loss(p_mkt, y)
        rec["brier_adj_minus_mkt"] = cluster_ci((p_adj - y) ** 2 - (p_mkt - y) ** 2, g)
        rec["logloss_adj_minus_mkt"] = cluster_ci(
            -(y * np.log(np.clip(p_adj, 1e-6, 1 - 1e-6)) + (1 - y) * np.log1p(-np.clip(p_adj, 1e-6, 1 - 1e-6)))
            + (y * np.log(np.clip(p_mkt, 1e-6, 1 - 1e-6)) + (1 - y) * np.log1p(-np.clip(p_mkt, 1e-6, 1 - 1e-6))),
            g,
        )
        rec["n_priced"] = int(p_mkt.size)
        rec["n_priced_games"] = int(pd.Series(g).nunique())
    return rec


def load_kalshi():
    prices = pd.read_parquet(PRE / "kalshi_pregame_prices.parquet")
    prices = prices[prices.series.isin(["KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL"])].copy()
    last = prices[prices.horizon == "last"].copy()
    last["game_id"] = pd.to_numeric(last.game_id, errors="coerce")
    last = last[last.game_id.notna() & last.yes_ask.notna() & last.result.isin(["yes", "no"])].copy()
    last["y"] = (last.result == "yes").astype(float)
    last["ask"] = pd.to_numeric(last.yes_ask, errors="coerce")
    last = last[last.ask.between(0.01, 0.99)]
    return last


def kalshi_scores(hold, coef, col, target, mean, sd, kind, kalshi, names):
    h = hold[hold.final & hold[col].notna() & hold[target].notna() & hold[mean].notna()].copy()
    if coef is None or len(h) == 0:
        return {"n": 0, "n_ask": 0, "note": "no coef or hold"}
    h["adj_mean"] = apply_abc(coef, h[mean], h[col])
    series = {"spread": "KXNCAAMBSPREAD", "total": "KXNCAAMBTOTAL"}[kind]
    k = kalshi[kalshi.series == series].merge(
        h[["game_id", "adj_mean", mean, sd, "margin", "total_points", "home_name", "home_display", "home_abbr",
           "away_name", "away_display", "away_abbr"]],
        on="game_id", how="inner",
    )
    if len(k) == 0:
        return {"n": 0, "n_ask": 0, "n_games": 0}
    if kind == "total":
        # Yes is Over {floor_strike}
        line = k.floor_strike.astype(float)
        p_adj = gt_probability(k.adj_mean, k[sd], line)
        p_base = gt_probability(k[mean], k[sd], line)
        # if subtitle is Under, flip
        under = k.yes_sub_title.fillna("").str.contains(r"(?i)\bunder\b")
        p_adj = np.where(under, 1 - p_adj, p_adj)
        p_base = np.where(under, 1 - p_base, p_base)
    else:
        line = k.floor_strike.astype(float)
        home_yes = _home_side(k)
        # "Team wins by over L" → if home: P(margin > L); if away: P(-margin > L) = P(margin < -L) = 1 - P(margin > -L) - pushapprox
        p_home_over = gt_probability(k.adj_mean, k[sd], line, True)
        p_away_over = gt_probability(-k.adj_mean, k[sd], line, True)
        p_adj = np.where(home_yes, p_home_over, p_away_over)
        p_home_over_b = gt_probability(k[mean], k[sd], line, True)
        p_away_over_b = gt_probability(-k[mean], k[sd], line, True)
        p_base = np.where(home_yes, p_home_over_b, p_away_over_b)
        unknown = ~np.isfinite(home_yes.astype(float)) if False else home_yes.isna() if hasattr(home_yes, "isna") else np.zeros(len(k), dtype=bool)
        if np.any(pd.isna(home_yes) if hasattr(pd, "isna") else False):
            mask = ~pd.Series(home_yes).isna().to_numpy() if not isinstance(home_yes, pd.Series) else ~home_yes.isna().to_numpy()
        else:
            mask = np.ones(len(k), dtype=bool)
            if isinstance(home_yes, pd.Series):
                mask = home_yes.notna().to_numpy()
        k, p_adj, p_base = k[mask], np.asarray(p_adj)[mask], np.asarray(p_base)[mask]
        home_yes = home_yes[mask] if not isinstance(home_yes, pd.Series) else home_yes[mask]
    rec = _pair_score(p_adj, p_base, k.ask.to_numpy(), k.y.to_numpy(), k.game_id)
    rec["n_ask"] = rec.get("n_priced", rec.get("n", 0))
    rec["n_ask_games"] = rec.get("n_priced_games", rec.get("n_games", 0))
    rec["retrospective"] = True
    rec["t0_n_ask"] = 0
    rec["note"] = "Retrospective last pregame yes-ask; official model p was not captured pre-start (T0 n_ask=0)."
    return rec


def _home_side(k):
    """True if the YES side is the home team, False if away, NA if unmatched."""
    title = k.yes_sub_title.fillna("").str.strip()
    # "Notre Dame wins by over 12.5 points" or just a team name
    name = title.str.replace(r"\s+wins by over .*$", "", regex=True)
    def match(col_vals, names):
        return names.str.lower().isin(set(c.lower() for c in col_vals if pd.notna(c)))
    # build per-row
    out = []
    for r, nm in zip(k.itertuples(), name):
        n = str(nm).strip().lower()
        home = {str(r.home_name).lower(), str(r.home_display).lower(), str(r.home_abbr).lower()}
        away = {str(r.away_name).lower(), str(r.away_display).lower(), str(r.away_abbr).lower()}
        # also first word / location
        home.add(str(r.home_display).lower().replace(" university", "").strip())
        away.add(str(r.away_display).lower().replace(" university", "").strip())
        if n in home and n not in away:
            out.append(True)
        elif n in away and n not in home:
            out.append(False)
        elif any(n in h or h.startswith(n) or n.startswith(h) for h in home if h and h != "nan"):
            if any(n in a or a.startswith(n) or n.startswith(a) for a in away if a and a != "nan"):
                out.append(np.nan)
            else:
                out.append(True)
        elif any(n in a or a.startswith(n) or n.startswith(a) for a in away if a and a != "nan"):
            out.append(False)
        else:
            out.append(np.nan)
    return pd.Series(out, index=k.index)


def verdict(name, window, rec):
    reasons = []
    if name.startswith("late_game"):
        return "NON-EVIDENCE (not constructible)", reasons
    hold_n = rec.get("hold_n") or 0
    slope = rec.get("hold_slope") or {}
    if hold_n < MIN_N or (slope.get("n_games") or 0) < MIN_N:
        reasons.append(f"n={hold_n} games_slope={slope.get('n_games')} < {MIN_N}")
        label = "NON-EVIDENCE (n too small)"
    else:
        label = None
    k = rec.get("kalshi") or {}
    reasons.append("T0 n_ask=0; retrospective vs-ask cannot promote")
    adds = rec.get("rmse") or {}
    dk = (rec.get("dk") or {}).get("main") or {}
    priced_n = dk.get("n_priced_games") or dk.get("n_games") or 0
    beats_price = False
    if dk.get("brier_adj_minus_mkt") and priced_n >= MIN_N:
        ci = dk["brier_adj_minus_mkt"].get("ci95") or [None, None]
        if ci[1] is not None and ci[1] < 0:
            beats_price = True
    k_ok = False
    if k.get("brier_adj_minus_mkt") and (k.get("n_ask_games") or 0) >= MIN_N:
        ci = k["brier_adj_minus_mkt"].get("ci95") or [None, None]
        if ci[1] is not None and ci[1] < 0:
            k_ok = True
    assoc = bool(slope.get("excludes_zero")) and (slope.get("n_games") or 0) >= MIN_N
    add_ok = bool(adds.get("adj_better_ci")) and (adds.get("n_games") or 0) >= MIN_N
    if label is None:
        if beats_price or k_ok:
            label = "Beats price OOS but NON-EVIDENCE for promotion (T0 n_ask=0)"
        elif add_ok:
            label = "Adds over official baseline OOS vs actuals; not a promotion (T0 n_ask=0)"
        elif assoc:
            label = "Association vs actuals only; not an edge / not a promotion"
        else:
            label = "NON-EVIDENCE (no OOS improvement; T0 n_ask=0)"
    return label, reasons


def slim(obj):
    """Drop bulky arrays before JSON."""
    if isinstance(obj, dict):
        return {k: slim(v) for k, v in obj.items() if not str(k).startswith("_")}
    if isinstance(obj, list):
        return [slim(v) for v in obj]
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj


def write_report(payload):
    lines = []
    lines.append("# NCAAB alt-line coefficient tests (paper only)")
    lines.append("")
    lines.append(f"Generated {payload['generated_pt']} (America/Los_Angeles). PREREG frozen first in `PREREG.md`. Seed {SEED}, {BOOT} game-clustered bootstrap draws.")
    lines.append("")
    lines.append("Official features rebuilt with `research/cbb/model.py --through 2026-12-01` and `evaluate.py` from the `0e0f4245f` data rebuild. Historical 2025–26 `raw_margin` matches the stale file to ~1e-11 (leak-free logic unchanged).")
    lines.append("")
    lines.append("**Promotion status: NON-EVIDENCE.** This official model's probability was not captured with a Kalshi ask before start (T0 n_ask=0). Retrospective last-pregame asks and DraftKings closes are reported honestly and cannot promote a factor.")
    lines.append("")
    lines.append("`late_game_fouling` was not constructed (no historical PBP / end-game FTA splits).")
    lines.append("")
    lines.append("## Results")
    lines.append("")
    lines.append("| Factor | Window | n (games) | n_DK | n_ask | OOS Brier adj / base / price | OOS logloss adj / price | RMSE diff (adj−base) | Vs-actuals slope [95% CI] | Verdict |")
    lines.append("|---|---|---:|---:|---:|---|---|---|---|---|")
    for row in payload["table"]:
        lines.append(
            f"| {row['factor']} | {row['window']} | {row['n']} | {row['n_dk']} | {row['n_ask']} | {row['brier']} | {row['logloss']} | {row['rmse_diff']} | {row['slope']} | {row['verdict']} |"
        )
    lines.append("")
    lines.append("Brier/logloss 'price' is the DK de-vig close for the main line, or the Kalshi last pregame yes-ask when shown in the Kalshi columns of `results.json`. The table price is **DK main close** when n_DK>0, else '—'. Synthetic alt-line Brier vs actuals is in `results.json` (unpriced grid).")
    lines.append("")
    lines.append("## Caveats")
    for c in payload["caveats"]:
        lines.append(f"- {c}")
    lines.append("")
    (HERE / "RESULTS.md").write_text("\n".join(lines) + "\n")


def table_row(name, window, rec, verdict_s):
    dk = (rec.get("dk") or {}).get("main") or {}
    slope = rec.get("hold_slope") or {}
    rmse_r = rec.get("rmse") or {}
    k = rec.get("kalshi") or {}

    def fmt3(x):
        return "—" if x is None else f"{x:.4f}"

    brier_s = "—"
    if dk.get("brier_adj") is not None:
        price = dk.get("brier_mkt")
        brier_s = f"{dk['brier_adj']:.4f} / {dk['brier_base']:.4f} / {fmt3(price)}"
    ll_s = "—"
    if dk.get("logloss_adj") is not None:
        ll_s = f"{dk['logloss_adj']:.4f} / {fmt3(dk.get('logloss_mkt'))}"
    rmse_s = "—" if rmse_r.get("rmse_diff") is None else f"{rmse_r['rmse_diff']:+.4f}"
    slope_s = "—"
    if slope.get("slope") is not None:
        ci = slope.get("ci95") or [None, None]
        slope_s = f"{slope['slope']:+.4f} [{ci[0]:+.4f}, {ci[1]:+.4f}]"
    return {
        "factor": name,
        "window": window,
        "n": rec.get("hold_n") or 0,
        "n_dk": dk.get("n_priced_games") or dk.get("n_games") or 0,
        "n_ask": k.get("n_ask_games") or k.get("n_games") or 0,
        "brier": brier_s,
        "logloss": ll_s,
        "rmse_diff": rmse_s,
        "slope": slope_s,
        "verdict": verdict_s,
    }


def main():
    print("assemble", flush=True)
    frame, meta = assemble()
    finals = frame[frame.final & frame.margin.notna()].copy()
    keep_cols = [
        "game_id", "season", "game_day", "start_utc", "final",
        "coaching_pace", "coaching_blowout_rest_margin", "coaching_blowout_rest_total",
        "coaching_foul_tendency", "fatigue_b2b", "fatigue_rest", "fatigue_travel",
        "form_l3", "matchup_three",
        "home_rest_days", "away_rest_days", "home_b2b", "away_b2b",
        "home_travel_miles", "away_travel_miles",
        "home_off_blowout", "away_off_blowout",
        "home_form_l3", "away_form_l3",
    ]
    finals[[c for c in keep_cols if c in finals.columns]].to_parquet(HERE / "factor_frame.parquet", index=False)
    print("kalshi", flush=True)
    kalshi = load_kalshi()
    results = {}
    table = []
    for name, col, target, mean, sd, kind in FACTORS:
        results[name] = {}
        for season in (2026, 2027, 2025):
            print(name, season, flush=True)
            train = train_slice(finals, season)
            hold = oos_slice(finals, season)
            rec = assoc_and_rmse(train, hold, col, target, mean)
            rec["dk"] = dk_scores(usable(hold, col, target, mean) if rec.get("coef") else hold, rec.get("coef"), col, target, mean, sd, kind)
            rec["kalshi"] = kalshi_scores(hold, rec.get("coef"), col, target, mean, sd, kind, kalshi, None)
            # drop bulky
            rec.pop("_adj", None)
            rec.pop("_hold", None)
            v, reasons = verdict(name, season, rec)
            rec["verdict"] = v
            rec["verdict_reasons"] = reasons
            results[name][str(season)] = rec
            table.append(table_row(name, str(season), rec, v))
    late = {
        "2026": {"verdict": "NON-EVIDENCE (not constructible)", "hold_n": 0, "note": "No historical PBP or late-game FTA splits in team/player boxes."},
        "2027": {"verdict": "NON-EVIDENCE (not constructible)", "hold_n": 0, "note": "No historical PBP or late-game FTA splits in team/player boxes."},
        "2025": {"verdict": "NON-EVIDENCE (not constructible)", "hold_n": 0, "note": "No historical PBP or late-game FTA splits in team/player boxes."},
    }
    results["late_game_fouling"] = late
    for season in ("2026", "2027", "2025"):
        table.append(table_row("late_game_fouling", season, late[season], late[season]["verdict"]))

    caveats = [
        "T0 n_ask=0 for the official rebuilt model: no pre-start capture of this model's p against a live Kalshi ask.",
        "DraftKings closes in closing_lines.parquet are retrospective provider-labeled closes, not proven last-tradable Kalshi prices.",
        "Kalshi comparison uses the last pregame yes-ask candle (horizon=last), which ends at or before tip but is still a retrospective join.",
        "Synthetic alt rows share games; they are an unpriced official grid, not offered alt markets.",
        "Travel miles depend on a GeoNames city gazetteer and can miss small-campus venues; missing travel is dropped, not zero-filled.",
        "fatigue_rest previously showed a confounded opposite-sign association on an earlier track; this study still uses the pre-registered 'more rest helps' sign and reports the measured slope honestly.",
        "Early-season 2026-27 samples have short form/pace histories; missing priors are dropped (can shrink n).",
        "Coefficients are isolated (one factor at a time) and may be confounded with quality, scheduling, or already-in-ratings style.",
        "No bets. Paper only.",
    ]
    payload = {
        "generated_pt": now_pt(),
        "seed": SEED,
        "bootstrap": BOOT,
        "min_n": MIN_N,
        "through": "2026-12-01",
        "t0_n_ask": 0,
        "meta": meta,
        "kalshi_last_rows": int(len(kalshi)),
        "kalshi_last_games": int(kalshi.game_id.nunique()),
        "results": slim(results),
        "table": table,
        "caveats": caveats,
    }
    (HERE / "results.json").write_text(json.dumps(payload, indent=2, default=str))
    write_report(payload)
    print("wrote", HERE / "RESULTS.md", flush=True)


if __name__ == "__main__":
    main()

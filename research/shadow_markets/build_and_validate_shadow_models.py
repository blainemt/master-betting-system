"""Shadow Models for Unmodeled Markets (Team Totals, Spreads, Game Totals) Across All 6 Sports.

Strictly SHADOW ONLY. Strictly PRE-HOLDOUT (< 2026-12-28).
Zero Kalshi/sharp prices used as model inputs — our own model probability is the thesis.
Walk-forward causal pregame features only.
"""
from __future__ import annotations

import csv
import datetime as dt
import glob
import json
import math
import os
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
from scipy.special import gammaln
from scipy.stats import norm, t as student_t

REPO = Path("/workspace/master-betting")
OUT_DIR = REPO / "research" / "shadow_markets"
OUT_DIR.mkdir(parents=True, exist_ok=True)
HOLDOUT_START = "2026-12-28"

# ---------------------------------------------------------------------------
# Stats & helpers
# ---------------------------------------------------------------------------
def kalshi_fee(p: float) -> float:
    return min(0.07 * p * (1.0 - p), 0.0175)


def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 0.0)
    phat = k / n
    denom = 1.0 + z * z / n
    center = (phat + z * z / (2 * n)) / denom
    half = z * math.sqrt((phat * (1 - phat) + z * z / (4 * n)) / n) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((y - p) ** 2)) if len(y) else float("nan")


def log_loss(y: np.ndarray, p: np.ndarray) -> float:
    if len(y) == 0:
        return float("nan")
    pc = np.clip(p, 1e-6, 1.0 - 1e-6)
    return float(-np.mean(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc)))


def game_cluster_bootstrap_diff(
    games: list[str], y: np.ndarray, p_mod: np.ndarray, p_mkt: np.ndarray, fn, n_boot: int = 500, seed: int = 42
) -> tuple[float, float, float]:
    """Return (diff = fn(mod) - fn(mkt), ci_lo, ci_hi) clustered by game_id."""
    if len(y) == 0:
        return (float("nan"), float("nan"), float("nan"))
    diff = fn(y, p_mod) - fn(y, p_mkt)
    by_g = defaultdict(list)
    for i, g in enumerate(games):
        by_g[g].append(i)
    gkeys = list(by_g.keys())
    if len(gkeys) < 3:
        return (diff, float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    diffs = []
    for _ in range(n_boot):
        samp = rng.choice(len(gkeys), size=len(gkeys), replace=True)
        idx = [i for gi in samp for i in by_g[gkeys[gi]]]
        diffs.append(fn(y[idx], p_mod[idx]) - fn(y[idx], p_mkt[idx]))
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return (float(diff), float(lo), float(hi))


def norm_abbr(sport: str, s: str) -> str:
    if not s:
        return ""
    u = re.sub(r"[^A-Z0-9]", "", str(s).upper())
    alias = {
        "NBA": {"GS": "GSW", "NY": "NYK", "NO": "NOP", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS", "PHO": "PHX", "BRK": "BKN", "CHO": "CHA"},
        "NFL": {"JAC": "JAX", "WSH": "WAS", "LA": "LAR", "LV": "LV", "OAK": "LV", "SD": "LAC", "STL": "LAR", "ARZ": "ARI", "BLT": "BAL", "CLV": "CLE", "HST": "HOU"},
        "NHL": {"SJ": "SJS", "TB": "TBL", "LA": "LAK", "NJ": "NJD", "WSH": "WAS", "UTAH": "UTA", "VGK": "VGK", "MON": "MTL", "CLB": "CBJ", "NAS": "NSH", "CAL": "CGY", "WIN": "WPG"},
    }
    return alias.get(sport, {}).get(u, u)


# ---------------------------------------------------------------------------
# 1. Load historical pre-holdout games for all 6 sports from data/lake
# ---------------------------------------------------------------------------
def load_sport_games(sport: str) -> list[dict[str, Any]]:
    con = duckdb.connect(":memory:")
    games: list[dict[str, Any]] = []
    if sport in ("NBA", "NCAAB"):
        sp = sport.lower()
        seasons = [2023, 2024, 2025, 2026, 2027]
        parts = [f"data/lake/sport={sp}/table=team_box/season={s}/part.parquet" for s in seasons if os.path.exists(f"data/lake/sport={sp}/table=team_box/season={s}/part.parquet")]
        q = f"""
            SELECT game_id, season, CAST(game_date AS VARCHAR) AS gdate,
                   team_abbreviation AS home, opponent_team_abbreviation AS away,
                   CAST(team_score AS DOUBLE) AS h_score, CAST(opponent_team_score AS DOUBLE) AS a_score
            FROM read_parquet({parts})
            WHERE lower(team_home_away) = 'home'
              AND team_score IS NOT NULL AND opponent_team_score IS NOT NULL
              AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
            ORDER BY gdate, game_id
        """
        for r in con.execute(q).fetchall():
            games.append({
                "game_id": str(r[0]), "season": int(r[1]), "date": str(r[2])[:10],
                "home": norm_abbr(sport, r[3]), "away": norm_abbr(sport, r[4]),
                "h_score": float(r[5]), "a_score": float(r[6]),
            })
    elif sport == "NHL":
        seasons = [2023, 2024, 2025, 2026, 2027]
        parts = [f"data/lake/sport=nhl/table=schedule/season={s}/part.parquet" for s in seasons if os.path.exists(f"data/lake/sport=nhl/table=schedule/season={s}/part.parquet")]
        q = f"""
            SELECT game_id, season_full, CAST(game_date AS VARCHAR) AS gdate,
                   home_team_abbr, away_team_abbr,
                   CAST(home_score AS DOUBLE), CAST(away_score AS DOUBLE)
            FROM read_parquet({parts})
            WHERE home_score IS NOT NULL AND away_score IS NOT NULL
              AND game_state IN ('OFF', 'FINAL')
              AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
            ORDER BY gdate, game_id
        """
        for r in con.execute(q).fetchall():
            games.append({
                "game_id": str(r[0]), "season": int(str(r[1])[:4]), "date": str(r[2])[:10],
                "home": norm_abbr("NHL", r[3]), "away": norm_abbr("NHL", r[4]),
                "h_score": float(r[5]), "a_score": float(r[6]),
            })
    elif sport == "NFL":
        seasons = [2021, 2022, 2023, 2024, 2025, 2026]
        parts = [f"data/lake/sport=nfl/table=games/season={s}/part.parquet" for s in seasons if os.path.exists(f"data/lake/sport=nfl/table=games/season={s}/part.parquet")]
        q = f"""
            SELECT game_id, season, CAST(gameday AS VARCHAR) AS gdate,
                   home_team, away_team,
                   CAST(home_score AS DOUBLE), CAST(away_score AS DOUBLE)
            FROM read_parquet({parts})
            WHERE home_score IS NOT NULL AND away_score IS NOT NULL
              AND CAST(gameday AS VARCHAR) < '{HOLDOUT_START}'
            ORDER BY gdate, game_id
        """
        for r in con.execute(q).fetchall():
            games.append({
                "game_id": str(r[0]), "season": int(r[1]), "date": str(r[2])[:10],
                "home": norm_abbr("NFL", r[3]), "away": norm_abbr("NFL", r[4]),
                "h_score": float(r[5]), "a_score": float(r[6]),
            })
    elif sport == "NCAAF":
        seasons = [2022, 2023, 2024, 2025, 2026]
        parts = [f"data/lake/sport=ncaaf/table=schedule/season={s}/part.parquet" for s in seasons if os.path.exists(f"data/lake/sport=ncaaf/table=schedule/season={s}/part.parquet")]
        q = f"""
            SELECT game_id, season, substr(CAST(start_date AS VARCHAR), 1, 10) AS gdate,
                   COALESCE(home_abbreviation, home_team), COALESCE(away_abbreviation, away_team),
                   CAST(home_points AS DOUBLE), CAST(away_points AS DOUBLE)
            FROM read_parquet({parts})
            WHERE home_points IS NOT NULL AND away_points IS NOT NULL
              AND substr(CAST(start_date AS VARCHAR), 1, 10) < '{HOLDOUT_START}'
            ORDER BY gdate, game_id
        """
        for r in con.execute(q).fetchall():
            games.append({
                "game_id": str(r[0]), "season": int(r[1]), "date": str(r[2])[:10],
                "home": norm_abbr("NCAAF", r[3]), "away": norm_abbr("NCAAF", r[4]),
                "h_score": float(r[5]), "a_score": float(r[6]),
            })
    elif sport == "MLB":
        seasons = [2022, 2023, 2024, 2025, 2026]
        parts = [f"data/lake/sport=mlb/table=schedule/season={s}/part.parquet" for s in seasons if os.path.exists(f"data/lake/sport=mlb/table=schedule/season={s}/part.parquet")]
        q = f"""
            SELECT game_pk, season, CAST(game_date AS VARCHAR) AS gdate,
                   home_team_name, away_team_name,
                   CAST(home_score AS DOUBLE), CAST(away_score AS DOUBLE)
            FROM read_parquet({parts})
            WHERE home_score IS NOT NULL AND away_score IS NOT NULL
              AND game_type = 'R'
              AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
            ORDER BY gdate, game_pk
        """
        for r in con.execute(q).fetchall():
            games.append({
                "game_id": str(r[0]), "season": int(r[1]), "date": str(r[2])[:10],
                "home": norm_abbr("MLB", r[3]), "away": norm_abbr("MLB", r[4]),
                "h_score": float(r[5]), "a_score": float(r[6]),
            })
    con.close()
    # Deduplicate by (date, home, away)
    seen = set()
    uniq = []
    for g in games:
        k = (g["date"], g["home"], g["away"])
        if k not in seen and g["home"] and g["away"]:
            seen.add(k)
            uniq.append(g)
    return uniq


# ---------------------------------------------------------------------------
# 2. Strictly causal pregame feature builder + walk-forward distribution model
# ---------------------------------------------------------------------------
def build_causal_features_and_fit(sport: str, games: list[dict[str, Any]]):
    """Build strictly causal as-of-prior-day team ratings and walk-forward predictions."""
    if not games:
        return [], {}
    # Decay & prior strength tuned by sport cadence (fixed structural priors, not fit on test)
    alpha_ewm = {"NBA": 0.14, "NCAAB": 0.18, "NHL": 0.12, "NFL": 0.25, "NCAAF": 0.28, "MLB": 0.08}[sport]
    prior_w = {"NBA": 8.0, "NCAAB": 6.0, "NHL": 10.0, "NFL": 4.0, "NCAAF": 4.0, "MLB": 15.0}[sport]
    is_discrete = sport in ("NHL", "MLB")

    # Track team state strictly BEFORE each game date (batch updates by date so same-day games never leak)
    team_off: dict[str, float] = {}
    team_def: dict[str, float] = {}
    team_gp: dict[str, int] = defaultdict(int)
    team_last_date: dict[str, dt.date] = {}
    lg_sum = 0.0
    lg_cnt = 0

    X_rows = []
    y_h = []
    y_a = []
    meta = []

    by_date = defaultdict(list)
    for g in games:
        by_date[g["date"]].append(g)

    for d_str in sorted(by_date.keys()):
        d_obj = dt.date.fromisoformat(d_str)
        lg_mean = (lg_sum / lg_cnt) if lg_cnt >= 20 else {"NBA": 113.0, "NCAAB": 73.0, "NHL": 3.05, "NFL": 22.5, "NCAAF": 27.5, "MLB": 4.45}[sport]

        # Extract features strictly BEFORE updating state for d_str
        for g in by_date[d_str]:
            h, a = g["home"], g["away"]
            h_gp, a_gp = team_gp[h], team_gp[a]
            h_off = (team_off.get(h, lg_mean) * h_gp + lg_mean * prior_w) / (h_gp + prior_w)
            h_def = (team_def.get(h, lg_mean) * h_gp + lg_mean * prior_w) / (h_gp + prior_w)
            a_off = (team_off.get(a, lg_mean) * a_gp + lg_mean * prior_w) / (a_gp + prior_w)
            a_def = (team_def.get(a, lg_mean) * a_gp + lg_mean * prior_w) / (a_gp + prior_w)

            h_rest = min(7, (d_obj - team_last_date[h]).days) if h in team_last_date else 3
            a_rest = min(7, (d_obj - team_last_date[a]).days) if a in team_last_date else 3
            h_b2b = 1.0 if h_rest == 1 else 0.0
            a_b2b = 1.0 if a_rest == 1 else 0.0

            # Feature vector (strictly pregame, zero market prices)
            feat = [
                1.0,
                h_off - lg_mean,
                h_def - lg_mean,
                a_off - lg_mean,
                a_def - lg_mean,
                (h_off - h_def) - (a_off - a_def),
                (h_off + h_def + a_off + a_def) / 4.0 - lg_mean,
                h_b2b,
                a_b2b,
                float(h_rest - a_rest),
                lg_mean,
            ]
            X_rows.append(feat)
            y_h.append(g["h_score"])
            y_a.append(g["a_score"])
            meta.append(g)

        # Now update team state with completed games from d_str
        for g in by_date[d_str]:
            h, a, hs, as_ = g["home"], g["away"], g["h_score"], g["a_score"]
            team_off[h] = (1 - alpha_ewm) * team_off.get(h, lg_mean) + alpha_ewm * hs
            team_def[h] = (1 - alpha_ewm) * team_def.get(h, lg_mean) + alpha_ewm * as_
            team_off[a] = (1 - alpha_ewm) * team_off.get(a, lg_mean) + alpha_ewm * as_
            team_def[a] = (1 - alpha_ewm) * team_def.get(a, lg_mean) + alpha_ewm * hs
            team_gp[h] += 1
            team_gp[a] += 1
            team_last_date[h] = d_obj
            team_last_date[a] = d_obj
            lg_sum += hs + as_
            lg_cnt += 2

    X = np.asarray(X_rows, dtype=float)
    yh = np.asarray(y_h, dtype=float)
    ya = np.asarray(y_a, dtype=float)
    seasons = np.array([m["season"] for m in meta])
    max_season = int(seasons.max())

    # Strict walk-forward split:
    # Train on all seasons < max_season (and expanding monthly within max_season)
    # Predict strictly out-of-sample for max_season (2026-27 pre-holdout; 2026 for MLB)
    val_mask = seasons == max_season
    train_base = ~val_mask
    if train_base.sum() < 100:
        # Fallback: first 60% train, last 40% out-of-sample
        cut = int(len(X) * 0.6)
        train_base = np.arange(len(X)) < cut
        val_mask = ~train_base

    # Fit Ridge on train_base, then refit expanding every 14 days inside val_mask
    lam = 50.0
    p_dim = X.shape[1]
    reg = lam * np.eye(p_dim)
    reg[0, 0] = 0.0

    def fit_ridge(Xm, yhm, yam):
        A = Xm.T @ Xm + reg
        wh = np.linalg.solve(A, Xm.T @ yhm)
        wa = np.linalg.solve(A, Xm.T @ yam)
        rh = yhm - Xm @ wh
        ra = yam - Xm @ wa
        cov = np.cov(rh, ra)
        sig_h = float(np.sqrt(max(cov[0, 0], 1e-4)))
        sig_a = float(np.sqrt(max(cov[1, 1], 1e-4)))
        rho = float(np.clip(cov[0, 1] / (sig_h * sig_a), -0.8, 0.8))
        sig_tot_emp = float(np.std(rh + ra, ddof=1))
        sig_mgn_emp = float(np.std(rh - ra, ddof=1))
        # Overdispersion for discrete sports (NegBin var = mu + alpha * mu^2)
        mu_all = np.concatenate([np.clip(Xm @ wh, 0.2, None), np.clip(Xm @ wa, 0.2, None)])
        y_all = np.concatenate([yhm, yam])
        excess = np.mean((y_all - mu_all) ** 2 - mu_all)
        nb_alpha = float(max(0.01, excess / max(float(np.mean(mu_all ** 2)), 1.0)))
        return wh, wa, sig_h, sig_a, rho, nb_alpha, sig_tot_emp, sig_mgn_emp

    val_idx = np.where(val_mask)[0]
    val_dates = sorted({meta[i]["date"] for i in val_idx})
    preds: list[dict[str, Any]] = []

    # Refit every 14 calendar days strictly on games with date < block_start
    block_size = 14
    for b_start in range(0, len(val_dates), block_size):
        b_dates = set(val_dates[b_start : b_start + block_size])
        first_d = val_dates[b_start]
        tr_idx = [i for i, m in enumerate(meta) if m["date"] < first_d]
        if len(tr_idx) < 50:
            continue
        wh, wa, sig_h, sig_a, rho, nb_alpha, sig_tot_emp, sig_mgn_emp = fit_ridge(X[tr_idx], yh[tr_idx], ya[tr_idx])
        for i in val_idx:
            if meta[i]["date"] not in b_dates:
                continue
            mh = float(max(0.3, X[i] @ wh))
            ma = float(max(0.3, X[i] @ wa))
            preds.append({
                **meta[i],
                "mu_h": mh,
                "mu_a": ma,
                "sig_h": sig_h,
                "sig_a": sig_a,
                "rho": rho,
                "nb_alpha": nb_alpha,
                "sig_tot": sig_tot_emp,
                "sig_mgn": sig_mgn_emp,
                "is_discrete": is_discrete,
            })

    summary = {
        "sport": sport,
        "total_preholdout_games": len(games),
        "oos_eval_season": max_season,
        "oos_games": len(preds),
        "is_discrete": is_discrete,
        "rmse_total": float(np.sqrt(np.mean([((p["h_score"] + p["a_score"]) - (p["mu_h"] + p["mu_a"])) ** 2 for p in preds]))) if preds else None,
        "rmse_margin": float(np.sqrt(np.mean([((p["h_score"] - p["a_score"]) - (p["mu_h"] - p["mu_a"])) ** 2 for p in preds]))) if preds else None,
    }
    return preds, summary


# ---------------------------------------------------------------------------
# 3. Exact probability evaluators (Normal bivariate vs Discrete NegBin 2D PMF)
# ---------------------------------------------------------------------------
def nb_pmf(mu: float, alpha: float, max_k: int) -> np.ndarray:
    r = 1.0 / max(alpha, 1e-4)
    p = r / (r + mu)
    k = np.arange(max_k + 1, dtype=float)
    log_pmf = gammaln(k + r) - gammaln(r) - gammaln(k + 1.0) + r * math.log(p) + k * math.log(max(1.0 - p, 1e-12))
    arr = np.exp(log_pmf)
    arr /= arr.sum()
    return arr


def prob_market(pred: dict[str, Any], market: str, team_side: str | None, threshold_n: float, side: str) -> float:
    """Compute P(hit) for YES (outcome >= threshold_n, i.e. > threshold_n - 0.5) or NO (1 - P_yes)."""
    mh, ma = pred["mu_h"], pred["mu_a"]
    if pred["is_discrete"]:
        max_k = 28 if pred.get("sport", "") == "MLB" else 16
        ph = nb_pmf(mh, pred["nb_alpha"], max_k)
        pa = nb_pmf(ma, pred["nb_alpha"], max_k)
        joint = np.outer(ph, pa)  # [h, a]
        h_idx = np.arange(max_k + 1)[:, None]
        a_idx = np.arange(max_k + 1)[None, :]
        k_req = math.ceil(threshold_n)
        if market == "TOTAL":
            p_yes = float(joint[(h_idx + a_idx) >= k_req].sum())
        elif market == "TEAMTOTAL":
            arr = ph if team_side == "home" else pa
            p_yes = float(arr[k_req:].sum()) if k_req <= max_k else 0.0
        elif market == "SPREAD":
            diff = (h_idx - a_idx) if team_side == "home" else (a_idx - h_idx)
            p_yes = float(joint[diff >= k_req].sum())
        else:
            return 0.5
    else:
        sh, sa, rho = pred["sig_h"], pred["sig_a"], pred["rho"]
        cut = float(math.ceil(threshold_n)) - 0.5  # continuity correction for integer scores >= N
        if market == "TOTAL":
            mu = mh + ma
            sd = max(pred.get("sig_tot", math.sqrt(max(sh * sh + sa * sa + 2 * rho * sh * sa, 1.0))), 1.0)
            p_yes = float(1.0 - norm.cdf((cut - mu) / sd))
        elif market == "TEAMTOTAL":
            mu = mh if team_side == "home" else ma
            sd = sh if team_side == "home" else sa
            p_yes = float(1.0 - norm.cdf((cut - mu) / sd))
        elif market == "SPREAD":
            mu = (mh - ma) if team_side == "home" else (ma - mh)
            sd = max(pred.get("sig_mgn", math.sqrt(max(sh * sh + sa * sa - 2 * rho * sh * sa, 1.0))), 1.0)
            if pred.get("sport") == "NCAAB":
                # Early-season NCAAB has heavy-tailed non-conference blowout margins; use Student-t(df=7) scaled to match variance
                scale = sd * math.sqrt(5.0 / 7.0)
                p_yes = float(1.0 - student_t.cdf((cut - mu) / scale, df=7))
            else:
                p_yes = float(1.0 - norm.cdf((cut - mu) / sd))
        else:
            return 0.5
    p_yes = float(np.clip(p_yes, 1e-4, 1.0 - 1e-4))
    return p_yes if side == "yes" else (1.0 - p_yes)


# ---------------------------------------------------------------------------
# 4. Load real pre-holdout Kalshi unmodeled market legs
# ---------------------------------------------------------------------------
_MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
_TK_RE = re.compile(r"^(KX[A-Z0-9]+)-(\d\d)([A-Z]{3})(\d\d)([A-Z0-9]+)-([A-Z0-9]+)$")


def parse_kalshi_market_ticker(ticker: str, sport: str, market: str):
    m = _TK_RE.match(ticker.upper())
    if not m:
        return None
    yy, mon_s, dd, matchup, tail = m.group(2), m.group(3), m.group(4), m.group(5), m.group(6)
    mon = _MON.get(mon_s)
    if not mon:
        return None
    gdate = f"20{yy}-{mon:02d}-{int(dd):02d}"
    if gdate >= HOLDOUT_START:
        return None
    if market == "TOTAL":
        try:
            n_val = float(tail)
        except ValueError:
            return None
        return {"date": gdate, "matchup": matchup, "target_team": None, "n": n_val}
    else:
        tm = re.match(r"^([A-Z]+)(\d+)$", tail)
        if not tm:
            return None
        return {"date": gdate, "matchup": matchup, "target_team": norm_abbr(sport, tm.group(1)), "n": float(tm.group(2))}


def load_real_kalshi_unmodeled() -> list[dict[str, Any]]:
    by_key: dict[tuple[str, str], dict[str, Any]] = {}
    # Source A: pre_holdout_unmodeled_shadow.jsonl
    p1 = REPO / "research/leg_veto/shadow_widening/pre_holdout_unmodeled_shadow.jsonl"
    if p1.exists():
        for line in p1.read_text().splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            stat = str(r.get("stat") or "").upper()
            if stat not in ("SPREAD", "TOTAL", "TEAMTOTAL"):
                continue
            sp = str(r.get("sport") or "").upper()
            if sp == "CBB":
                sp = "NCAAB"
            tk = r["ticker"]
            side = str(r["side"]).lower()
            by_key[(tk, side)] = {
                "ticker": tk, "side": side, "sport": sp, "market": stat,
                "ask": float(r["side_ask"]) if r.get("side_ask") is not None else None,
                "hit": int(r["hit"]),
                "source": "unmodeled_shadow",
            }
    # Source B: causal_postmortem_legs_2026-12-30.csv (skipped spreads/totals/team_totals)
    p2 = REPO / "research/leg_veto/causal_postmortem_legs_2026-12-30.csv"
    if p2.exists():
        mmap = {"spread": "SPREAD", "total": "TOTAL", "team_total": "TEAMTOTAL"}
        for r in csv.DictReader(p2.open()):
            if not r["quadrant"].startswith("skipped"):
                continue
            mkt = mmap.get(r["market_cat"])
            if not mkt:
                continue
            tk = r["ticker"]
            side = str(r["side"]).lower()
            sp = r["sport"].upper()
            if sp == "OTHER":
                if "NCAAF" in tk:
                    sp = "NCAAF"
                elif "NCAAMB" in tk or "NCAAB" in tk:
                    sp = "NCAAB"
            ask = float(r["side_ask"]) if r.get("side_ask") not in ("", None) else None
            k = (tk, side)
            if k not in by_key or (by_key[k]["ask"] is None and ask is not None):
                by_key[k] = {
                    "ticker": tk, "side": side, "sport": sp, "market": mkt,
                    "ask": ask, "hit": int(r["hit"]), "source": "causal_skipped",
                }
    return list(by_key.values())


# ---------------------------------------------------------------------------
# 5. Band calibration table helper
# ---------------------------------------------------------------------------
def band_table(rows: list[dict[str, Any]]) -> dict[str, Any]:
    bands = [("85-90", 0.85, 0.90), ("90-95", 0.90, 0.95), ("95+", 0.95, 1.01)]
    out = {}
    for label, lo, hi in bands:
        sub = [r for r in rows if lo <= r["model_p"] < hi]
        n = len(sub)
        if n == 0:
            out[label] = {"n": 0, "games": 0, "mean_p": None, "hit_pct": None, "wilson_95": None}
            continue
        k = sum(r["hit"] for r in sub)
        wlo, whi = wilson_ci(k, n)
        out[label] = {
            "n": n,
            "games": len({r["game_id"] for r in sub}),
            "mean_p": round(float(np.mean([r["model_p"] for r in sub])), 4),
            "hit_pct": round(k / n, 4),
            "wilson_95": [round(wlo, 4), round(whi, 4)],
        }
    return out


# ---------------------------------------------------------------------------
# 6. Main execution across all 6 sports
# ---------------------------------------------------------------------------
def main():
    sports = ["NBA", "NCAAB", "NHL", "NFL", "NCAAF", "MLB"]
    kalshi_legs = load_real_kalshi_unmodeled()
    print(f"Loaded {len(kalshi_legs)} unique pre-holdout unmodeled Kalshi legs (SPREAD/TOTAL/TEAMTOTAL)")

    all_scored_kalshi = []
    results = {"generated_pt": "2026-12-30", "holdout_boundary": HOLDOUT_START, "sports": {}, "kalshi_overall": {}}

    for sp in sports:
        games = load_sport_games(sp)
        preds, summ = build_causal_features_and_fit(sp, games)
        print(f"[{sp}] pre-holdout games={len(games)}, OOS eval season={summ.get('oos_eval_season')} n={len(preds)}, rmse_tot={summ.get('rmse_total')}, rmse_mgn={summ.get('rmse_margin')}")

        # Index OOS predictions by (date, matchup_tokens) for matching Kalshi tickers
        pred_by_date = defaultdict(list)
        for p in preds:
            p["sport"] = sp
            pred_by_date[p["date"]].append(p)

        # A. Historical OOS Alt-Line Ladder Validation (all 6 sports, 3 markets)
        # Generate realistic alt-line grid around each game's predicted distribution (only lines with model_p >= 0.85)
        hist_eval = {"TEAMTOTAL": [], "SPREAD": [], "TOTAL": []}
        for p in preds:
            mh, ma = p["mu_h"], p["mu_a"]
            sh = max(p["sig_h"], 1.5)
            tot_mu = mh + ma
            tot_sd = max(math.sqrt(p["sig_h"]**2 + p["sig_a"]**2 + 2*p["rho"]*p["sig_h"]*p["sig_a"]), 1.5)
            mgn_sd = max(math.sqrt(p["sig_h"]**2 + p["sig_a"]**2 - 2*p["rho"]*p["sig_h"]*p["sig_a"]), 1.5)
            # Sample 3 alt lines per game per market (at ~1.15, 1.45, 1.85 sigma tails -> 85-90, 90-95, 95+ bands)
            for z in (1.15, 1.45, 1.85):
                # TOTAL YES (low line) & NO (high line)
                for side, raw_n in (("yes", max(1, round(tot_mu - z * tot_sd))), ("no", max(2, round(tot_mu + z * tot_sd)))):
                    mp = prob_market(p, "TOTAL", None, float(raw_n), side)
                    if mp >= 0.85:
                        actual_tot = p["h_score"] + p["a_score"]
                        hit = int(actual_tot >= raw_n) if side == "yes" else int(actual_tot < raw_n)
                        hist_eval["TOTAL"].append({"game_id": p["game_id"], "model_p": mp, "hit": hit})
                # TEAMTOTAL (home) YES & NO
                for side, raw_n in (("yes", max(1, round(mh - z * sh))), ("no", max(2, round(mh + z * sh)))):
                    mp = prob_market(p, "TEAMTOTAL", "home", float(raw_n), side)
                    if mp >= 0.85:
                        hit = int(p["h_score"] >= raw_n) if side == "yes" else int(p["h_score"] < raw_n)
                        hist_eval["TEAMTOTAL"].append({"game_id": p["game_id"], "model_p": mp, "hit": hit})
                # SPREAD (home wins by >= N) NO (underdog cushion) & YES (when big fav)
                for side, raw_n in (("no", max(1, round((mh - ma) + z * mgn_sd))),):
                    mp = prob_market(p, "SPREAD", "home", float(raw_n), side)
                    if mp >= 0.85:
                        hit = int((p["h_score"] - p["a_score"]) < raw_n)
                        hist_eval["SPREAD"].append({"game_id": p["game_id"], "model_p": mp, "hit": hit})

        # B. Score Real Pre-Holdout Kalshi Unmodeled Legs
        sp_kalshi = [k for k in kalshi_legs if k["sport"] == sp]
        matched_kalshi = []
        for leg in sp_kalshi:
            parsed = parse_kalshi_market_ticker(leg["ticker"], sp, leg["market"])
            if not parsed:
                continue
            # Match date (allow +/- 1 day for UTC/ET date drift)
            d0 = dt.date.fromisoformat(parsed["date"])
            cands = []
            for delta in (0, -1, 1):
                cands.extend(pred_by_date.get((d0 + dt.timedelta(days=delta)).isoformat(), []))
            matched_p = None
            mu_str = parsed["matchup"]
            for c in cands:
                # Kalshi matchup is AWAY+HOME (e.g. PHXPOR)
                if (c["away"] + c["home"]) == mu_str or (c["home"] in mu_str and c["away"] in mu_str):
                    matched_p = c
                    break
            if matched_p is None:
                continue
            tside = None
            if leg["market"] in ("SPREAD", "TEAMTOTAL"):
                if parsed["target_team"] == matched_p["home"]:
                    tside = "home"
                elif parsed["target_team"] == matched_p["away"]:
                    tside = "away"
                else:
                    continue
            mp = prob_market(matched_p, leg["market"], tside, parsed["n"], leg["side"])
            row = {
                **leg,
                "game_id": matched_p["game_id"],
                "game_date": matched_p["date"],
                "threshold_n": parsed["n"],
                "model_p": round(mp, 4),
            }
            matched_kalshi.append(row)
            all_scored_kalshi.append(row)

        # Compute Kalshi metrics by market for this sport
        kalshi_by_mkt = {}
        for mkt in ("TEAMTOTAL", "SPREAD", "TOTAL"):
            sub = [r for r in matched_kalshi if r["market"] == mkt]
            with_ask = [r for r in sub if r["ask"] is not None]
            qual = [
                r for r in with_ask
                if 0.85 <= r["ask"] <= 0.95 and r["model_p"] >= 0.85 and r["model_p"] >= r["ask"] + kalshi_fee(r["ask"])
            ]
            y_all = np.array([r["hit"] for r in with_ask], dtype=float)
            pm_all = np.array([r["model_p"] for r in with_ask], dtype=float)
            pk_all = np.array([r["ask"] for r in with_ask], dtype=float)
            g_all = [r["game_id"] for r in with_ask]
            b_diff, b_lo, b_hi = game_cluster_bootstrap_diff(g_all, y_all, pm_all, pk_all, brier)
            l_diff, l_lo, l_hi = game_cluster_bootstrap_diff(g_all, y_all, pm_all, pk_all, log_loss)
            kalshi_by_mkt[mkt] = {
                "matched_n": len(sub),
                "with_ask_n": len(with_ask),
                "games": len({r["game_id"] for r in sub}),
                "model_brier": round(brier(y_all, pm_all), 4) if len(y_all) else None,
                "market_brier": round(brier(y_all, pk_all), 4) if len(y_all) else None,
                "brier_diff_ci": [round(b_diff, 4), round(b_lo, 4), round(b_hi, 4)] if not math.isnan(b_diff) else None,
                "model_logloss": round(log_loss(y_all, pm_all), 4) if len(y_all) else None,
                "market_logloss": round(log_loss(y_all, pk_all), 4) if len(y_all) else None,
                "logloss_diff_ci": [round(l_diff, 4), round(l_lo, 4), round(l_hi, 4)] if not math.isnan(l_diff) else None,
                "bands_all_matched": band_table(sub),
                "qualifying_85_95_n": len(qual),
                "qualifying_85_95_hits": sum(r["hit"] for r in qual),
                "qualifying_85_95_dates": len({r["game_date"] for r in qual}),
            }

        results["sports"][sp] = {
            "summary": summ,
            "hist_alt_validation": {
                mkt: {
                    "n": len(hist_eval[mkt]),
                    "games": len({r["game_id"] for r in hist_eval[mkt]}),
                    "brier": round(brier(np.array([r["hit"] for r in hist_eval[mkt]]), np.array([r["model_p"] for r in hist_eval[mkt]])), 4) if hist_eval[mkt] else None,
                    "logloss": round(log_loss(np.array([r["hit"] for r in hist_eval[mkt]]), np.array([r["model_p"] for r in hist_eval[mkt]])), 4) if hist_eval[mkt] else None,
                    "bands": band_table(hist_eval[mkt]),
                }
                for mkt in ("TEAMTOTAL", "SPREAD", "TOTAL")
            },
            "kalshi_unmodeled": kalshi_by_mkt,
        }

    # Overall Kalshi summary
    with_ask_all = [r for r in all_scored_kalshi if r["ask"] is not None]
    qual_all = [
        r for r in with_ask_all
        if 0.85 <= r["ask"] <= 0.95 and r["model_p"] >= 0.85 and r["model_p"] >= r["ask"] + kalshi_fee(r["ask"])
    ]
    in_band_all = [r for r in with_ask_all if 0.85 <= r["ask"] <= 0.95]
    y_a = np.array([r["hit"] for r in with_ask_all], dtype=float)
    pm_a = np.array([r["model_p"] for r in with_ask_all], dtype=float)
    pk_a = np.array([r["ask"] for r in with_ask_all], dtype=float)
    g_a = [r["game_id"] for r in with_ask_all]
    results["kalshi_overall"] = {
        "total_matched": len(all_scored_kalshi),
        "with_ask": len(with_ask_all),
        "in_0.85_0.95_ask_band": len(in_band_all),
        "qualifying_pool_widening_n": len(qual_all),
        "qualifying_hits": sum(r["hit"] for r in qual_all),
        "qualifying_hit_pct": round(sum(r["hit"] for r in qual_all) / max(1, len(qual_all)), 4),
        "qualifying_unique_dates": len({r["game_date"] for r in qual_all}),
        "qualifying_unique_games": len({r["game_id"] for r in qual_all}),
        "model_brier": round(brier(y_a, pm_a), 4) if len(y_a) else None,
        "market_brier": round(brier(y_a, pk_a), 4) if len(y_a) else None,
        "brier_diff_ci": [round(x, 4) for x in game_cluster_bootstrap_diff(g_a, y_a, pm_a, pk_a, brier)],
        "model_logloss": round(log_loss(y_a, pm_a), 4) if len(y_a) else None,
        "market_logloss": round(log_loss(y_a, pk_a), 4) if len(y_a) else None,
        "logloss_diff_ci": [round(x, 4) for x in game_cluster_bootstrap_diff(g_a, y_a, pm_a, pk_a, log_loss)],
        "bands_all_matched": band_table(all_scored_kalshi),
    }

    (OUT_DIR / "shadow_validation_results.json").write_text(json.dumps(results, indent=2) + "\n")
    with (OUT_DIR / "shadow_kalshi_scored.jsonl").open("w") as f:
        for r in all_scored_kalshi:
            f.write(json.dumps(r) + "\n")

    print("\n=== OVERALL KALSHI UNMODELED SHADOW SUMMARY ===")
    print(json.dumps(results["kalshi_overall"], indent=2))
    print("\n=== PER-SPORT HISTORICAL ALT-LINE 85%+ BANDS ===")
    for sp in sports:
        print(f"--- {sp} ---")
        for mkt in ("TEAMTOTAL", "SPREAD", "TOTAL"):
            hv = results["sports"][sp]["hist_alt_validation"][mkt]
            kv = results["sports"][sp]["kalshi_unmodeled"][mkt]
            b85 = hv["bands"]["85-90"]
            b90 = hv["bands"]["90-95"]
            b95 = hv["bands"]["95+"]
            print(f"  {mkt:9s} | HIST n={hv['n']:4d} brier={hv['brier']} ll={hv['logloss']} | 85-90:{b85['hit_pct']}(p={b85['mean_p']}) 90-95:{b90['hit_pct']}(p={b90['mean_p']}) 95+:{b95['hit_pct']}(p={b95['mean_p']}) | KALSHI matched={kv['matched_n']} ask={kv['with_ask_n']} qual={kv['qualifying_85_95_hits']}/{kv['qualifying_85_95_n']} brier={kv['model_brier']} vs mkt={kv['market_brier']}")


if __name__ == "__main__":
    main()

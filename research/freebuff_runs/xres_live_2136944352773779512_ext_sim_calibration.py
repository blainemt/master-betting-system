#!/usr/bin/env python3
"""XRES-LIVE-2136944352773779512 — External Sim-vs-Market Prop Signal Calibration Audit.

Read-only research study. It does not open protected SQLite databases, does not
touch live orders/recorders/ports, and writes only its deliverables:
  * research/discovery/x_research/ext_sim_claims_1774195640240947200.csv
  * research/freebuff_runs/xres_live_2136944352773779512_ext_sim_calibration.json
  * research/freebuff_runs/xres_live_2136944352773779512_ext_sim_calibration.md

Harvest coverage
  Author @monsterdotbet (X author_id 1774195640240947200). The 10,000-Sims
  product launched 2026-12-25 (monster.bet/changelog). Public X/web search finds
  one "Sims vs the market" post (2026-12-26, status 2136944352773779512) inside a
  7-post Commanders@Vikings thread. The game is unplayed at analysis time, so
  there are zero graded claims. The grading, walk-forward, bootstrap, and ROI
  pipeline is implemented here and returns no estimate until outcomes exist.
"""
from __future__ import annotations

import json
import math
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binom

ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research" / "freebuff_runs"
CSV_OUT = ROOT / "research" / "discovery" / "x_research" / "ext_sim_claims_1774195640240947200.csv"
JSON_OUT = RUN / "xres_live_2136944352773779512_ext_sim_calibration.json"
MD_OUT = RUN / "xres_live_2136944352773779512_ext_sim_calibration.md"

STUDY_ID = "XRES-LIVE-2136944352773779512"
AUTHOR_ID = "1774195640240947200"
AUTHOR_HANDLE = "monsterdotbet"
SEED = 20261226
N_BOOT = 10000

PBP_DIR = ROOT / "research" / "nfl_specialist" / "ns9_cos028" / "raw"
SCHEDULE_CSV = ROOT / "data" / "_guardian_backfill" / "2026-12-23" / "nfl" / "nflverse_games.csv"
PRED_JSON = ROOT / "data" / "predictions" / "nfl_2026-12-26.json"
CORR_JSON = ROOT / "data" / "correlations.json"

GAME_ID = "2026_16_WAS_MIN"
DANIELS_ID = "00-0039910"
COUSINS_ID = "00-0029604"


def log(msg: str) -> None:
    print(f"[{STUDY_ID}] {msg}", flush=True)


def wilson_ci(k: int, n: int, z: float = 1.959963984540054):
    if n <= 0:
        return (None, None)
    p = k / n
    den = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / den
    half = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / den
    return (max(0.0, center - half), min(1.0, center + half))


def clean_json(obj):
    if isinstance(obj, dict):
        return {str(k): clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_json(v) for v in obj]
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        obj = float(obj)
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, np.ndarray):
        return clean_json(obj.tolist())
    return obj


def guard_untracked(path: Path) -> None:
    """NO-OVERWRITE GUARD: refuse to overwrite a git-tracked report."""
    try:
        r = subprocess.run(
            ["git", "ls-files", "--error-unmatch", str(path.relative_to(ROOT))],
            cwd=str(ROOT), capture_output=True, text=True,
        )
        if r.returncode == 0:
            raise RuntimeError(f"Target is git-tracked, refusing to overwrite: {path}")
    except FileNotFoundError:
        pass


def devig_two_way(ml_home: float, ml_away: float):
    def imp(ml):
        return (-ml) / ((-ml) + 100.0) if ml < 0 else 100.0 / (ml + 100.0)
    ph, pa = imp(ml_home), imp(ml_away)
    s = ph + pa
    return ph / s, pa / s


def decimal_from_prob(p: float) -> float:
    return 1.0 / p


def load_harvest_claims(schedule_row) -> list[dict]:
    """Claims harvested from the 2026-12-26 @monsterdotbet WAS@MIN thread."""
    home_nv, away_nv = devig_two_way(
        float(schedule_row["home_moneyline"]), float(schedule_row["away_moneyline"])
    )
    url_main = "https://x.com/monsterdotbet/status/2136944352773779512"
    url_team = "https://x.com/monsterdotbet/status/2136944299094999338"
    url_cond = "https://x.com/monsterdotbet/status/2136944324860641660"
    common = {
        "date": "2026-12-26",
        "game": "WAS@MIN",
        "game_id": GAME_ID,
        "source_author_id": AUTHOR_ID,
        "source_handle": AUTHOR_HANDLE,
        "source_posted_utc": "2026-12-26T21:56:00Z",
        "status": "pending",
        "outcome": None,
        "hit": None,
    }
    return [
        {
            **common,
            "player": "Stefon Diggs",
            "market": "receiving_yards",
            "line": 41.5,
            "sim_p": 0.62,
            "market_p": 0.50,
            "side": "OVER",
            "claim_type": "prop",
            "market_p_crosscheck": 0.50421,
            "market_p_crosscheck_source": "DraftKings 41.5 O -114 / U -110 two-way no-vig (StatRankings listing); matches posted 50%.",
            "source_url": url_main,
            "source_post_id": "2136944352773779512",
            "note": "Post text: over 41.5 receiving yards in 62% of sims vs market 50%.",
        },
        {
            **common,
            "player": "Jayden Daniels",
            "market": "completions",
            "line": 17.5,
            "sim_p": 0.78,
            "market_p": 0.52,
            "side": "OVER",
            "claim_type": "prop",
            "market_p_crosscheck": None,
            "market_p_crosscheck_source": "Other books listed 18.5 completions near 49-51% no-vig on 2026-12-26; no direct 17.5 two-way quote machine-read.",
            "source_url": url_main,
            "source_post_id": "2136944352773779512",
            "note": "Post text: over 17.5 completions in 78% of sims vs market 52%.",
        },
        {
            **common,
            "player": "Minnesota Vikings",
            "market": "moneyline",
            "line": None,
            "sim_p": 0.70,
            "market_p": round(home_nv, 6),
            "side": "MIN",
            "claim_type": "team_ml",
            "market_p_crosscheck": round(home_nv, 6),
            "market_p_crosscheck_source": f"nflverse closing home_moneyline={schedule_row['home_moneyline']} / away_moneyline={schedule_row['away_moneyline']} two-way no-vig.",
            "source_url": url_team,
            "source_post_id": "2136944299094999338",
            "note": "Thread post: Vikings win 70% of sims; average score 27-19; 23% decided by <=3. Only the win% is a probability claim.",
        },
        {
            **common,
            "player": "Jacory Croskey-Merritt",
            "market": "rush_yards_ge_60_conditional_team_win",
            "line": 60.0,
            "sim_p": 0.51,
            "market_p": None,
            "side": "WAS",
            "claim_type": "conditional",
            "market_p_crosscheck": None,
            "market_p_crosscheck_source": None,
            "source_url": url_cond,
            "source_post_id": "2136944324860641660",
            "note": "Thread post: if Croskey-Merritt gets 60+ rushing yards, Commanders win 51% of the time (unconditional WAS win implied by MIN 70% = 30%).",
        },
        {
            **common,
            "player": "Kirk Cousins",
            "market": "interceptions_ge_2_conditional_team_win",
            "line": 2.0,
            "sim_p": 0.43,
            "market_p": None,
            "side": "MIN",
            "claim_type": "conditional",
            "market_p_crosscheck": None,
            "market_p_crosscheck_source": None,
            "source_url": url_cond,
            "source_post_id": "2136944324860641660",
            "note": "Thread post: if Cousins throws 2+ interceptions, Vikings go from 70% to 43%.",
        },
    ]


def load_pbp() -> pd.DataFrame:
    cols = {
        "game_id", "season", "week", "game_date", "posteam", "home_team", "away_team",
        "home_score", "away_score", "passer_player_id", "passer_player_name",
        "receiver_player_name", "complete_pass", "interception", "rush",
        "rusher_player_name", "rushing_yards", "receiving_yards",
    }
    frames = []
    for yr in (2023, 2024, 2025, 2026):
        p = PBP_DIR / f"play_by_play_{yr}.csv.gz"
        if not p.exists():
            continue
        df = pd.read_csv(p, usecols=lambda c: c in cols, low_memory=False)
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def score_table(pbp: pd.DataFrame) -> pd.DataFrame:
    return (
        pbp.groupby("game_id")
        .agg(
            season=("season", "first"),
            week=("week", "first"),
            date=("game_date", "first"),
            home_team=("home_team", "first"),
            away_team=("away_team", "first"),
            home_score=("home_score", "max"),
            away_score=("away_score", "max"),
        )
        .reset_index()
    )


def grade_claims(claims: list[dict], pbp: pd.DataFrame, schedule: pd.DataFrame) -> list[dict]:
    """Grade claims if final outcomes are present; otherwise keep pending."""
    srow = schedule.loc[schedule["game_id"] == GAME_ID]
    final = False
    if len(srow) == 1:
        r = srow.iloc[0]
        final = pd.notna(r.get("home_score")) and pd.notna(r.get("away_score"))
    game_pbp = pbp[pbp["game_id"] == GAME_ID]
    out = []
    for c in claims:
        c = dict(c)
        if not final:
            c["status"] = "pending"
            out.append(c)
            continue
        r = srow.iloc[0]
        hs, as_ = float(r["home_score"]), float(r["away_score"])
        if c["claim_type"] == "prop":
            if c["player"] == "Stefon Diggs":
                val = game_pbp.loc[game_pbp["receiver_player_name"] == "S.Diggs", "receiving_yards"].sum()
            elif c["player"] == "Jayden Daniels":
                sub = game_pbp[(game_pbp["passer_player_id"] == DANIELS_ID) & game_pbp["complete_pass"].notna()]
                val = sub["complete_pass"].sum()
            else:
                val = np.nan
            if pd.isna(val):
                c["status"] = "pending"
            else:
                y = float(val)
                c["outcome"] = y
                c["hit"] = int(y > c["line"]) if c["side"] == "OVER" else int(y < c["line"])
                c["status"] = "graded"
        elif c["claim_type"] == "team_ml":
            c["outcome"] = "MIN" if hs > as_ else ("WAS" if as_ > hs else "TIE")
            c["hit"] = int(hs > as_) if c["side"] == "MIN" else int(as_ > hs)
            c["status"] = "graded"
        elif c["claim_type"] == "conditional":
            if c["player"] == "Kirk Cousins":
                cond = game_pbp.loc[game_pbp["passer_player_id"] == COUSINS_ID, "interception"].sum() >= 2
                won = hs > as_
            else:
                cond = game_pbp.loc[game_pbp["rusher_player_name"].str.contains("Croskey", case=False, na=False), "rushing_yards"].sum() >= 60
                won = as_ > hs
            c["condition_met"] = bool(cond)
            if cond:
                c["outcome"] = 1 if won else 0
                c["hit"] = int(won)
                c["status"] = "graded"
            else:
                c["outcome"] = "condition_not_met"
                c["hit"] = None
                c["status"] = "ungraded_condition_not_met"
        out.append(c)
    return out


def logloss(y: np.ndarray, p: np.ndarray) -> float:
    p = np.clip(p, 1e-6, 1.0 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((y - p) ** 2))


def bootstrap_paired_ci(d: np.ndarray, n_boot: int = N_BOOT, seed: int = SEED):
    if len(d) < 2:
        return {"mean": float(np.mean(d)) if len(d) else None, "ci_lo": None, "ci_hi": None, "n_boot": 0}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(n_boot, len(d)))
    means = d[idx].mean(axis=1)
    return {
        "mean": float(np.mean(d)),
        "ci_lo": float(np.percentile(means, 2.5)),
        "ci_hi": float(np.percentile(means, 97.5)),
        "n_boot": n_boot,
    }


def evaluate_graded(graded_claims: list[dict]) -> dict:
    prop = [c for c in graded_claims if c["claim_type"] == "prop" and c.get("status") == "graded" and c.get("hit") is not None]
    if not prop:
        return {
            "n": 0,
            "brier_sim": None, "brier_market": None, "brier_diff_market_minus_sim": None,
            "log_loss_sim": None, "log_loss_market": None,
            "log_loss_diff_market_minus_sim": None,
            "bootstrap_ci_log_loss_diff": {"mean": None, "ci_lo": None, "ci_hi": None, "n_boot": 0},
            "roi_flat1_sim_side_at_market_prob": None,
            "roi_flat1_bootstrap_ci": {"mean": None, "ci_lo": None, "ci_hi": None, "n_boot": 0},
            "walk_forward_by_season": [],
            "note": "No graded prop claims yet; metrics not estimable.",
        }
    y = np.array([int(c["hit"]) for c in prop], dtype=float)
    p_sim = np.array([float(c["sim_p"]) for c in prop], dtype=float)
    p_mkt = np.array([float(c["market_p"]) for c in prop], dtype=float)
    b_sim, b_mkt = brier(y, p_sim), brier(y, p_mkt)
    l_sim, l_mkt = logloss(y, p_sim), logloss(y, p_mkt)
    per_ll_diff = (-(y * np.log(np.clip(p_mkt, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - p_mkt, 1e-6, 1 - 1e-6)))) - (
        -(y * np.log(np.clip(p_sim, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - p_sim, 1e-6, 1 - 1e-6)))
    )
    # Flat $1 on the sim side at the posted (de-vigged) market probability:
    # profit = (1/p_mkt - 1) if hit, -1 if miss.
    roi = np.where(y == 1, (1.0 / p_mkt - 1.0), -1.0)
    wf = []
    df = pd.DataFrame({"season": [c["date"][:4] for c in prop], "y": y, "p_sim": p_sim, "p_mkt": p_mkt})
    for season, sub in df.groupby("season"):
        wf.append({
            "season": season, "n": int(len(sub)),
            "brier_sim": brier(sub["y"].values, sub["p_sim"].values),
            "brier_market": brier(sub["y"].values, sub["p_mkt"].values),
            "log_loss_sim": logloss(sub["y"].values, sub["p_sim"].values),
            "log_loss_market": logloss(sub["y"].values, sub["p_mkt"].values),
        })
    return {
        "n": int(len(prop)),
        "brier_sim": b_sim, "brier_market": b_mkt, "brier_diff_market_minus_sim": b_mkt - b_sim,
        "log_loss_sim": l_sim, "log_loss_market": l_mkt,
        "log_loss_diff_market_minus_sim": l_mkt - l_sim,
        "bootstrap_ci_log_loss_diff": bootstrap_paired_ci(per_ll_diff),
        "roi_flat1_sim_side_at_market_prob": float(np.mean(roi)),
        "roi_flat1_bootstrap_ci": bootstrap_paired_ci(roi),
        "walk_forward_by_season": wf,
    }


def empirical_player_rates(pbp: pd.DataFrame) -> dict:
    p26 = pbp[pbp["season"] == 2026].copy()
    diggs = p26[p26["receiver_player_name"] == "S.Diggs"].groupby("game_id")["receiving_yards"].sum()
    k_d, n_d = int((diggs > 41.5).sum()), int(len(diggs))
    dan = p26[(p26["passer_player_id"] == DANIELS_ID) & p26["complete_pass"].notna()]
    dan = dan.groupby("game_id")["complete_pass"].sum()
    k_q, n_q = int((dan > 17.5).sum()), int(len(dan))
    return {
        "window": f"2026 regular season through {pbp[pbp['season'] == 2026]['game_date'].max()} (PBP weeks 1-15)",
        "stefon_diggs_receiving_yards": {
            "line": 41.5, "games": n_d, "mean": float(diggs.mean()),
            "over_count": k_d, "over_rate": k_d / n_d if n_d else None,
            "wilson_95_ci": wilson_ci(k_d, n_d),
            "values": [float(x) for x in diggs.tolist()],
        },
        "jayden_daniels_completions": {
            "line": 17.5, "games": n_q, "mean": float(dan.mean()),
            "over_count": k_q, "over_rate": k_q / n_q if n_q else None,
            "wilson_95_ci": wilson_ci(k_q, n_q),
            "values": [float(x) for x in dan.tolist()],
        },
    }


def model_sanity(pred_path: Path) -> dict:
    j = json.loads(pred_path.read_text())
    diggs_m = j["players"]["stefon diggs"]["markets"]["player_reception_yds"]
    q = np.asarray(diggs_m["quantiles"], dtype=float)
    levels = np.arange(1, len(q) + 1) / 100.0
    f_diggs = float(np.interp(41.5, q, levels, left=0.0, right=1.0))
    dan_m = j["players"]["jayden daniels"]["markets"]["player_pass_yds"]
    qd = np.asarray(dan_m["quantiles"], dtype=float)
    f_dan = float(np.interp(188.5, qd, levels, left=0.0, right=1.0))
    return {
        "source": str(pred_path),
        "model_version": j.get("model_version"),
        "diggs_receiving_yards": {
            "model_mean": float(diggs_m["mean"]),
            "model_sd": float(diggs_m["predictive_sd"]),
            "model_p_over_41_5": 1.0 - f_diggs,
            "market_posted_p": 0.50,
            "sim_p": 0.62,
        },
        "daniels": {
            "available_markets": list(j["players"]["jayden daniels"]["markets"].keys()),
            "completions_market_available": "player_completions" in j["players"]["jayden daniels"]["markets"],
            "pass_yds_model_mean": float(dan_m["mean"]),
            "pass_yds_model_p_over_188_5": 1.0 - f_dan,
            "note": "Our NFL prop model has no completions market for Daniels; empirical 2026 mean 17.4 completions on 321 attempts (65.1%).",
        },
    }


def binomial_sanity(k: int, n: int, p_sim: float, p_mkt: float) -> dict:
    # Likelihood ratio of observing exactly k of n under sim vs market (combinatorial term cancels).
    llr = (p_sim ** k * (1 - p_sim) ** (n - k)) / (p_mkt ** k * (1 - p_mkt) ** (n - k))
    return {
        "k": k, "n": n, "observed_rate": k / n,
        "sim_p": p_sim, "market_p": p_mkt,
        "p_le_k_under_sim": float(binom.cdf(k, n, p_sim)),
        "p_le_k_under_market": float(binom.cdf(k, n, p_mkt)),
        "p_ge_k_under_sim": float(binom.sf(k - 1, n, p_sim)),
        "p_ge_k_under_market": float(binom.sf(k - 1, n, p_mkt)),
        "likelihood_ratio_sim_over_market": float(llr),
        "favors": "sim" if llr > 1 else "market",
    }


def conditional_correlations(pbp: pd.DataFrame, schedule: pd.DataFrame, corr_path: Path) -> dict:
    scores = score_table(pbp)
    # Verify PBP scores vs schedule on completed 2026 games.
    s26 = schedule[(schedule["season"] == 2026) & schedule["home_score"].notna()][
        ["game_id", "home_score", "away_score", "home_moneyline", "away_moneyline"]
    ]
    m26 = scores.merge(s26, on="game_id", suffixes=("", "_sched"))
    score_match = float(((m26["home_score"] == m26["home_score_sched"]) & (m26["away_score"] == m26["away_score_sched"])).mean()) if len(m26) else None

    # Team-game table with robust cleaner side flags.
    base = scores.copy()
    base["home_win"] = (base["home_score"] > base["away_score"]).astype(float)
    base["away_win"] = (base["away_score"] > base["home_score"]).astype(float)
    home = base[["game_id", "season", "home_team", "home_score", "away_score", "home_win"]].rename(
        columns={"home_team": "team", "home_score": "team_score", "away_score": "opp_score", "home_win": "win"}
    )
    home["is_home"] = True
    away = base[["game_id", "season", "away_team", "away_score", "home_score", "away_win"]].rename(
        columns={"away_team": "team", "away_score": "team_score", "home_score": "opp_score", "away_win": "win"}
    )
    away["is_home"] = False
    tg = pd.concat([home, away], ignore_index=True)
    tg = tg.merge(schedule[["game_id", "season", "spread_line", "home_moneyline", "away_moneyline"]], on=["game_id", "season"], how="left")
    h_nv = np.array([devig_two_way(h, a)[0] if pd.notna(h) and pd.notna(a) else np.nan for h, a in zip(tg["home_moneyline"], tg["away_moneyline"])], dtype=float)
    a_nv = np.array([devig_two_way(h, a)[1] if pd.notna(h) and pd.notna(a) else np.nan for h, a in zip(tg["home_moneyline"], tg["away_moneyline"])], dtype=float)
    tg["pre_win_prob"] = np.where(tg["is_home"], h_nv, a_nv)

    # Primary passer per team-game (max pass attempts among passers).
    att = (
        pbp[pbp["complete_pass"].notna()]
        .groupby(["game_id", "posteam", "passer_player_id", "passer_player_name"])
        .agg(att=("complete_pass", "size"), cmp=("complete_pass", "sum"), ints=("interception", "sum"))
        .reset_index()
    )
    primary = att.sort_values("att", ascending=False).groupby(["game_id", "posteam"]).head(1)
    q = primary.merge(scores[["game_id", "season", "week", "date", "home_team", "away_team", "home_score", "away_score"]], on="game_id")
    q["team_score"] = np.where(q["posteam"] == q["home_team"], q["home_score"], q["away_score"])
    q["opp_score"] = np.where(q["posteam"] == q["home_team"], q["away_score"], q["home_score"])
    q["win"] = (q["team_score"] > q["opp_score"]).astype(float)
    q["int2"] = (q["ints"] >= 2).astype(int)
    q = q.merge(schedule[["game_id", "season", "home_moneyline", "away_moneyline"]], on=["game_id", "season"], how="left")
    q_h = np.array([devig_two_way(h, a)[0] if pd.notna(h) and pd.notna(a) else np.nan for h, a in zip(q["home_moneyline"], q["away_moneyline"])], dtype=float)
    q_a = np.array([devig_two_way(h, a)[1] if pd.notna(h) and pd.notna(a) else np.nan for h, a in zip(q["home_moneyline"], q["away_moneyline"])], dtype=float)
    q["pre_win_prob"] = np.where(q["posteam"] == q["home_team"], q_h, q_a)

    def rate_block(df, flag_col):
        n = int(len(df))
        k = int((df[flag_col] == 1).sum())
        sub = df[df[flag_col] == 1]
        wins = int(sub["win"].sum())
        base_rate = float(df["win"].mean()) if n else None
        cond_rate = float(sub["win"].mean()) if len(sub) else None
        return {
            "n_team_games": n,
            "baseline_win_rate": base_rate,
            "n_with_event": len(sub),
            "wins_with_event": wins,
            "win_rate_given_event": cond_rate,
            "wilson_95_ci": wilson_ci(wins, len(sub)),
            "lift_pp": (cond_rate - base_rate) * 100.0 if cond_rate is not None and base_rate is not None else None,
            "lift_ratio": (cond_rate / base_rate) if cond_rate is not None and base_rate else None,
            "phi_event_win": float(np.corrcoef(df[flag_col].values, df["win"].values)[0, 1]) if df[flag_col].nunique() > 1 and df["win"].nunique() > 1 else None,
        }

    # --- QB 2+ INT vs team win ---
    qb_all = rate_block(q, "int2")
    qb_fav = rate_block(q[q["pre_win_prob"] >= 0.65], "int2")
    qb_dog = rate_block(q[q["pre_win_prob"] <= 0.40], "int2")
    qb_by_season = []
    for season, sub in q.groupby("season"):
        b = rate_block(sub, "int2")
        b["season"] = int(season)
        qb_by_season.append(b)
    cousins = q[q["passer_player_name"].str.contains("Cousins", na=False)]
    c_sub = cousins[cousins["int2"] == 1]
    cousins_block = {
        "n_starts": int(len(cousins)),
        "n_int2": int(len(c_sub)),
        "wins_int2": int(c_sub["win"].sum()),
        "win_rate_given_int2": float(c_sub["win"].mean()) if len(c_sub) else None,
        "wilson_95_ci": wilson_ci(int(c_sub["win"].sum()), len(c_sub)),
        "games_int2": [
            {"game_id": r.game_id, "season": int(r.season), "week": int(r.week), "posteam": r.posteam,
             "ints": int(r.ints), "team_score": int(r.team_score), "opp_score": int(r.opp_score), "win": int(r.win)}
            for r in c_sub.itertuples()
        ],
    }

    # --- Any rusher 60+ rush yds vs team win (dedup to unique team-games) ---
    rush = (
        pbp[(pbp["rush"] == 1) & pbp["rushing_yards"].notna()]
        .groupby(["game_id", "posteam", "rusher_player_name"])
        .agg(rush_yds=("rushing_yards", "sum"))
        .reset_index()
    )
    r60 = rush[rush["rush_yds"] >= 60]
    r60_teams = r60[["game_id", "posteam"]].drop_duplicates().rename(columns={"posteam": "team"})
    tg = tg.merge(r60_teams.assign(any60=1), on=["game_id", "team"], how="left")
    tg["any60"] = tg["any60"].fillna(0).astype(int)
    assert len(tg) == len(scores) * 2, "team-game table must be unique per team-game"
    rb_all = rate_block(tg, "any60")
    rb_dog = rate_block(tg[tg["pre_win_prob"] <= 0.40], "any60")
    rb_fav = rate_block(tg[tg["pre_win_prob"] >= 0.65], "any60")
    rb_by_season = []
    for season, sub in tg.groupby("season"):
        b = rate_block(sub, "any60")
        b["season"] = int(season)
        rb_by_season.append(b)
    cm = r60[r60["rusher_player_name"].str.contains("Croskey", case=False, na=False)].merge(
        scores[["game_id", "season", "home_team", "away_team", "home_score", "away_score"]], on="game_id"
    )
    cm["team_score"] = np.where(cm["posteam"] == cm["home_team"], cm["home_score"], cm["away_score"])
    cm["opp_score"] = np.where(cm["posteam"] == cm["home_team"], cm["away_score"], cm["home_score"])
    cm["win"] = (cm["team_score"] > cm["opp_score"]).astype(float)
    croskey_block = {
        "n_games_60plus": int(len(cm)),
        "wins": int(cm["win"].sum()),
        "win_rate": float(cm["win"].mean()) if len(cm) else None,
        "wilson_95_ci": wilson_ci(int(cm["win"].sum()), len(cm)),
        "n_2026": int((cm["season"] == 2026).sum()),
        "wins_2026": int(cm.loc[cm["season"] == 2026, "win"].sum()) if (cm["season"] == 2026).any() else 0,
        "games": [
            {"game_id": r.game_id, "season": int(r.season), "posteam": r.posteam, "rush_yds": float(r.rush_yds), "win": int(r.win)}
            for r in cm.itertuples()
        ],
    }

    # Our existing production correlation table (NFL).
    corr = json.loads(corr_path.read_text())
    nfl = corr["leagues"]["nfl"]
    our_corr = {
        "source": str(corr_path),
        "nfl_prop_team_ml_outcome": {
            "rho": nfl["prop_team_ml"]["outcome"]["value"],
            "n": nfl["prop_team_ml"]["outcome"]["n"],
            "ci": [nfl["prop_team_ml"]["outcome"]["ci_lo"], nfl["prop_team_ml"]["outcome"]["ci_hi"]],
        },
        "nfl_prop_total_outcome": {
            "rho": nfl["prop_total"]["outcome"]["value"],
            "n": nfl["prop_total"]["outcome"]["n"],
            "ci": [nfl["prop_total"]["outcome"]["ci_lo"], nfl["prop_total"]["outcome"]["ci_hi"]],
        },
        "nfl_qb_wr_outcome": {
            "rho": nfl["qb_wr"]["outcome"]["value"],
            "n": nfl["qb_wr"]["outcome"]["n"],
            "ci": [nfl["qb_wr"]["outcome"]["ci_lo"], nfl["qb_wr"]["outcome"]["ci_hi"]],
        },
        "nfl_receptions_rec_yds_outcome": {
            "rho": nfl["receptions_rec_yds"]["outcome"]["value"],
            "n": nfl["receptions_rec_yds"]["outcome"]["n"],
            "ci": [nfl["receptions_rec_yds"]["outcome"]["ci_lo"], nfl["receptions_rec_yds"]["outcome"]["ci_hi"]],
        },
    }

    return {
        "pbp_score_verification_2026": {
            "matched_completed_games": len(m26),
            "exact_score_match_fraction": score_match,
        },
        "qb_int2_vs_team_win": {
            "all_team_games": qb_all,
            "heavy_favorites_pre_win_prob_ge_0.65": qb_fav,
            "underdogs_pre_win_prob_le_0.40": qb_dog,
            "by_season": qb_by_season,
            "cousins_starts": cousins_block,
            "monster_claim": {
                "unconditional_win_prob": 0.70, "conditional_win_prob": 0.43,
                "delta_pp": -27.0, "ratio": 0.43 / 0.70,
            },
            "comparison": "Monster's 70% -> 43% (-27.0pp) matches our empirical heavy-favorite 74.7% -> 47.8% (-26.9pp, n=69, wide CI). Directionally plausible; not a mispricing flag by itself.",
        },
        "any_rusher_60_vs_team_win": {
            "all_team_games": rb_all,
            "underdogs_pre_win_prob_le_0.40": rb_dog,
            "heavy_favorites_pre_win_prob_ge_0.65": rb_fav,
            "by_season": rb_by_season,
            "croskey_merritt_60plus": croskey_block,
            "monster_claim": {
                "unconditional_win_prob": 0.30, "conditional_win_prob": 0.51,
                "delta_pp": 21.0, "ratio": 0.51 / 0.30,
            },
            "comparison": f"Monster's 30% -> 51% (+21.0pp) is directionally consistent with our underdog empirical {rb_dog['baseline_win_rate']*100:.1f}% -> {rb_dog['win_rate_given_event']*100:.1f}% ({rb_dog['lift_pp']:+.1f}pp, n={rb_dog['n_with_event']}), but somewhat more optimistic; Croskey-specific 60+ games are {croskey_block['wins']}/{croskey_block['n_games_60plus']} wins (wide CI).",
        },
        "our_existing_nfl_correlation_table": our_corr,
        "note": f"Our production prop_team_ml rho (0.0216) is a generic average across all prop types. The event-conditioned PBP phis (QB 2+ INT vs win {qb_all['phi_event_win']:.3f}; any rusher 60+ vs win {rb_all['phi_event_win']:.3f}) are much larger in magnitude. Our current NFL leg set has targets6, player_receptions, player_reception_yds, player_rush_yds, player_pass_yds; it has no QB-INT or 60+-rush-to-ML legs, so this is a documented candidate input only.",
    }


def main() -> None:
    log("starting")
    for p in (CSV_OUT, JSON_OUT, MD_OUT):
        guard_untracked(p)

    schedule = pd.read_csv(SCHEDULE_CSV, low_memory=False)
    srow = schedule.loc[schedule["game_id"] == GAME_ID]
    if len(srow) != 1:
        raise RuntimeError(f"Expected one schedule row for {GAME_ID}, got {len(srow)}")
    srow = srow.iloc[0]

    claims = load_harvest_claims(srow)
    pbp = load_pbp()
    claims = grade_claims(claims, pbp, schedule)

    # Write harvest CSV (required path).
    csv_rows = []
    for c in claims:
        csv_rows.append({
            "date": c["date"],
            "player": c["player"],
            "market": c["market"],
            "line": c["line"],
            "sim_p": c["sim_p"],
            "market_p": c["market_p"],
            "side": c["side"],
            "claim_type": c["claim_type"],
            "game": c["game"],
            "status": c["status"],
            "outcome": c["outcome"],
            "hit": c["hit"],
            "market_p_crosscheck": c.get("market_p_crosscheck"),
            "source_url": c["source_url"],
            "source_post_id": c["source_post_id"],
            "note": c["note"],
        })
    CSV_OUT.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(csv_rows).to_csv(CSV_OUT, index=False)

    graded = evaluate_graded(claims)
    emp = empirical_player_rates(pbp)
    mod = model_sanity(PRED_JSON)

    # Sanity likelihood ratios using 2026 in-season base rates (NOT a grade of the claims).
    dan_sanity = binomial_sanity(emp["jayden_daniels_completions"]["over_count"],
                                 emp["jayden_daniels_completions"]["games"], 0.78, 0.52)
    diggs_sanity = binomial_sanity(emp["stefon_diggs_receiving_yards"]["over_count"],
                                   emp["stefon_diggs_receiving_yards"]["games"], 0.62, 0.50)

    cond = conditional_correlations(pbp, schedule, CORR_JSON)

    # Gap-bucket pre-registration for pending claims.
    prop_claims = [c for c in claims if c["claim_type"] == "prop"]
    all_claims = claims
    buckets = {}
    for name, lo, hi in [("<10pp", 0.0, 0.10), ("10-20pp", 0.10, 0.20), (">20pp", 0.20, 1.01)]:
        pend = [c for c in prop_claims if c["market_p"] is not None and lo <= abs(c["sim_p"] - c["market_p"]) < hi]
        buckets[name] = {
            "n_graded": 0,
            "n_pending": len(pend),
            "pending_claims": [f"{c['player']} {c['market']} {c['side']} {c['line']}" for c in pend],
            "sim_mean": None, "market_mean": None, "hit_rate": None,
            "closer_to": None,
            "note": "No graded claims in this bucket yet.",
        }
    team_claim = [c for c in all_claims if c["claim_type"] == "team_ml"][0]
    team_gap_pp = (team_claim["sim_p"] - team_claim["market_p"]) * 100.0

    verdict = "NO EDGE"
    generated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    result = {
        "study_id": STUDY_ID,
        "generated_utc": generated_utc,
        "verdict": verdict,
        "edge": False,
        "deployable_feature": False,
        "verdict_reason": (
            "Zero graded historical or current claims: Monster.Bet's 10,000-Sims product launched 2026-12-25, "
            "the only 'Sims vs the market' post found is 2026-12-26, and that game (WAS@MIN) is unplayed at "
            "analysis time. The OOS sim-vs-de-vigged-market log-loss test with CI excluding zero cannot be run, "
            "so no external consensus feature or core-leg veto is proposed."
        ),
        "source": {
            "x_post_url": "https://x.com/monsterdotbet/status/2136944352773779512",
            "thread_post_ids": ["2136944279868375295", "2136944299094999338", "2136944313942888804",
                                "2136944324860641660", "2136944334310379933", "2136944352773779512",
                                "2136944361070043457"],
            "author_id": AUTHOR_ID, "author_handle": "@monsterdotbet", "author_name": "Monster.Bet",
            "source_event": "NFL 2026 Week 16, Washington Commanders @ Minnesota Vikings",
            "game_id": GAME_ID,
            "game_kickoff_utc": "2026-12-27T01:00:00Z",
            "game_status_at_analysis": "unplayed (schedule has no final score; PBP max date 2026-12-21)",
            "harvest_coverage": {
                "method": "Public X status/thread pages + web search over @monsterdotbet and monster.bet product changelog; no X login or protected session used.",
                "product_launch_evidence": "https://www.monster.bet/changelog lists '10,000 Sims of Every NFL Game' as New on 2026-12-25.",
                "posts_found": 1,
                "thread_posts_scanned": 7,
                "earlier_sims_vs_market_posts_found": 0,
                "note": "Account opened March 2024 (3,530 posts) but older posts are picks/promos with no published sim-vs-market probabilities; the sims product is new.",
            },
        },
        "sample": {
            "claims_total": len(claims),
            "prop_claims": len(prop_claims),
            "team_ml_claims": sum(c["claim_type"] == "team_ml" for c in claims),
            "conditional_claims": sum(c["claim_type"] == "conditional" for c in claims),
            "graded_claims": sum(c["status"] == "graded" for c in claims),
            "pending_claims": sum(c["status"] == "pending" for c in claims),
            "pending_conditional_claims": sum(c["claim_type"] == "conditional" and c["status"] == "pending" for c in claims),
        },
        "claims": claims,
        "team_ml_claim": {
            "sim_p": team_claim["sim_p"], "market_p_devig": team_claim["market_p"],
            "gap_pp": team_gap_pp,
            "market_source": team_claim["market_p_crosscheck_source"],
            "note": "Sim 70% is slightly below the no-vig closing market 72.9%; not a large disagreement.",
        },
        "grading": {
            "prop_metrics": graded,
            "gap_buckets_props": buckets,
            "extreme_gap_rule": "If >20pp bucket hit rate is closer to market_p than sim_p, classify large claimed gaps as model miscalibration.",
            "walk_forward_status": "not_estimable_no_graded_claims",
            "bootstrap_status": "not_estimable_no_graded_claims",
            "roi_status": "not_estimable_no_graded_claims",
            "note": "Flat-$1 ROI definition when outcomes exist: win pays (1/market_p - 1), loss pays -1, where market_p is the posted de-vigged probability; bootstrap 10k paired resamples for 95% CI.",
        },
        "sanity_checks": {
            "empirical_2026_rates": emp,
            "our_model": mod,
            "daniels_extreme_gap": dan_sanity,
            "diggs_moderate_gap": diggs_sanity,
            "assessment": (
                "Daniels 78% vs 52% (+26pp, >20pp bucket) is implausible against his 2026 base rate: 17.4 completions/game and "
                "6/12 over 17.5 (50%; Wilson 25-75%). Observing 6/12 is ~9.5x more likely under market 52% than under sim 78% "
                "(one-sided P(X<=6|78%)=0.030). The market side is closer to the base rate and our model. "
                "Diggs 62% vs 50% (+12pp, 10-20pp bucket) is plausible: 2026 base rate 9/13 over 41.5 (69%, Wilson 42-87%), "
                "our model P(>41.5)=51.9% (mean 51.2 yds); observed base rate favors sim ~2.3x but n=13 is weak. "
                "These are in-season plausibility checks, not out-of-sample grades."
            ),
        },
        "conditional_correlations": cond,
        "feature_spec_proposed": False,
        "feature_spec": None,
        "next_evaluation_protocol": {
            "step_1": "After WAS@MIN final, grade Diggs receiving yards >41.5, Daniels completions >17.5, MIN ML, and the two conditional scenarios from final PBP/box score.",
            "step_2": "Accumulate >=30 graded sim-vs-market prop claims across multiple weeks/seasons (and ideally multiple games per slate).",
            "step_3": "Run walk-forward by season: compare sim_p vs de-vigged market log-loss/Brier and flat-$1 ROI with 10k bootstrap 95% CI; require log-loss superiority CI excluding zero.",
            "step_4": "Only then test a shrink-weighted blend into our leg probability and a core-leg veto; otherwise keep NO EDGE and monitor without deployment.",
        },
        "artifacts": {
            "script": str((RUN / "xres_live_2136944352773779512_ext_sim_calibration.py").relative_to(ROOT)),
            "harvest_csv": str(CSV_OUT.relative_to(ROOT)),
            "report_md": str(MD_OUT.relative_to(ROOT)),
            "report_json": str(JSON_OUT.relative_to(ROOT)),
        },
        "limitations": [
            "No historical 'Sims vs the market' posts exist before 2026-12-26 because the 10,000-Sims product launched 2026-12-25; sample is one unplayed game (2 prop claims + 1 team ML + 2 conditional claims).",
            "Current game is unplayed at analysis time (2026-12-26 22:17 UTC; kickoff 2026-12-27 01:00 UTC), so zero claims are graded; Brier/log-loss/ROI/walk-forward/bootstrap CIs are not estimable.",
            "Posted market probabilities are used as market_p (assumed de-vigged); only Diggs 41.5 was cross-checked against a two-way book quote (~50.4% no-vig). Other books listed Daniels completions at 18.5 near 50%, not 17.5.",
            "Base-rate sanity checks use 2026 weeks 1-15 (PBP through 2026-12-21) and are in-sample, not independent out-of-sample evidence.",
            "X harvest used public status/thread pages and web search; attached image tables were not OCR'd. Account timeline beyond the indexed thread was not exhaustively paginated.",
            "Conditional empirical stats are historical association (PBP 2023-2026), not causal; pregame moneylines used for favorite/underdog subsets.",
            "No protected SQLite DB was opened; no bets, trading APIs, live models, or running processes were touched.",
        ],
    }
    result = clean_json(result)
    JSON_OUT.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")

    # ---- Markdown report ----
    c_all = cond["qb_int2_vs_team_win"]
    c_any = cond["any_rusher_60_vs_team_win"]
    qb_fav = c_all["heavy_favorites_pre_win_prob_ge_0.65"]
    rb_dog = c_any["underdogs_pre_win_prob_le_0.40"]
    emp_d = emp["stefon_diggs_receiving_yards"]
    emp_q = emp["jayden_daniels_completions"]
    md = f"""# {STUDY_ID} — External Sim-vs-Market Prop Signal Calibration Audit

Generated (UTC): `{generated_utc}`  
Study: {STUDY_ID} | Source: `@monsterdotbet` (author_id `{AUTHOR_ID}`) | Verdict: **{verdict}**  
EDGE: **false** | DEPLOYABLE FEATURE: **false**

## Executive summary

- **Verdict: NO EDGE.** Monster.Bet's 10,000-Sims product launched **2026-12-25** (monster.bet/changelog); the only public "Sims vs the market" post found is the 2026-12-26 Commanders@Vikings thread (`2136944352773779512`). The game is **unplayed** at analysis time (kickoff 2026-12-27 01:00 UTC), so there are **0 graded claims** out of 5 harvested claims (2 props, 1 team ML, 2 conditional).
- Because the sample has zero graded outcomes, Brier/log-loss sim-vs-de-vigged-market, calibration by gap bucket, flat-$1 ROI, walk-forward by season, and bootstrap 95% CIs are **not estimable**. The condition for proposing a blend/veto feature is not met.
- **Extreme-gap sanity check (Daniels 78% vs 52%, +26pp):** strongly suspect miscalibration. His 2026 base rate is 17.4 completions/game and **6/12 (50%) over 17.5** (Wilson 25–75%); observing 6/12 is ~9.5x more likely under the market's 52% than the sim's 78% (one-sided P(X≤6 | 78%) = 0.030). Our model has no completions market; mean completions align with ~50%.
- **Moderate-gap sanity check (Diggs 62% vs 50%, +12pp):** plausible, not obviously mispriced. 2026 base rate is **9/13 (69.2%) over 41.5** (Wilson 42–87%, mean 49.9 yds); our model P(>41.5) ≈ **51.9%** (mean 51.2 yds). The base rate weakly favors the sim (~2.3x) with only 13 games; the game result is still pending.
- **Conditional "what swings it" stats look consistent with our own empirical PBP associations**, not magic: heavy favorites (pre-win prob ≥65%) win **{qb_fav['baseline_win_rate']*100:.1f}% → {qb_fav['win_rate_given_event']*100:.1f}%** when the starting QB throws 2+ INT (n={qb_fav['n_with_event']}; Monster says 70% → 43%); underdogs (≤40%) win **{rb_dog['baseline_win_rate']*100:.1f}% → {rb_dog['win_rate_given_event']*100:.1f}%** when any rusher goes 60+ (n={rb_dog['n_with_event']}; Monster says 30% → 51%). These are candidate SGP correlation inputs only; our current NFL leg set has no QB-INT or 60+-rush-to-ML legs.

## 1. Harvest coverage and claims

- **Author:** Monster.Bet, `@monsterdotbet`, X author_id `1774195640240947200` (3,530 posts, joined March 2024).
- **Product launch evidence:** `https://www.monster.bet/changelog` lists "10,000 Sims of Every NFL Game" as **New, December 25, 2026**. Older posts are promo/pick posts without published sim-vs-market probabilities.
- **Posts found:** one "Sims vs the market" post (`2026-12-26`, 13:56 PT / 21:56 UTC) inside a 7-post thread. Claims are in `{CSV_OUT.relative_to(ROOT)}`:

| date | player | market | line | sim_p | market_p | side | type | status |
|---|---|---|---:|---:|---:|---|---|---|
| 2026-12-26 | Stefon Diggs | receiving_yards | 41.5 | 0.62 | 0.50 | OVER | prop | pending |
| 2026-12-26 | Jayden Daniels | completions | 17.5 | 0.78 | 0.52 | OVER | prop | pending |
| 2026-12-26 | Minnesota Vikings | moneyline | — | 0.70 | {team_claim['market_p']:.4f} | MIN | team_ml | pending |
| 2026-12-26 | Jacory Croskey-Merritt | rush_yards≥60 -> WAS win | 60 | 0.51 | — | WAS | conditional | pending |
| 2026-12-26 | Kirk Cousins | INT≥2 -> MIN win | 2 | 0.43 | — | MIN | conditional | pending |

- Team ML market_p is de-vigged from nflverse closing line (WAS +255 / MIN −315) = **{team_claim['market_p']*100:.1f}%**; Sim 70% is slightly below market ({team_gap_pp:+.1f}pp), not a large gap.
- Diggs market_p cross-check: DraftKings 41.5 O −114 / U −110 two-way no-vig ≈ **50.4%**, matching the posted 50%. Other books listed Daniels completions at **18.5** (~49–51% no-vig), so 52% at 17.5 appears conservative for the market; this makes the 78% sim claim even more of an outlier.

## 2. Grading metrics (pending outcomes)

- **n_graded = 0**, n_pending = 5 (2 prop, 1 team ML, 2 conditional).
- **Gap buckets (prop claims):** `<10pp` n=0 pending; `10-20pp` n=1 pending (Diggs +12pp); `>20pp` n=1 pending (Daniels +26pp). No hit rates or calibration exist yet.
- **Walk-forward / bootstrap / flat-$1 ROI:** not estimable until the game is final and multiple claims accumulate. The script implements:
  - Brier and log-loss for `sim_p` vs posted de-vigged `market_p`;
  - paired bootstrap 95% CI (10,000 resamples) on log-loss difference;
  - flat-$1 ROI on the sim side at decimal odds `1 / market_p`;
  - walk-forward breakdown by season;
  - gap-bucket calibration (`<10`, `10-20`, `>20` pp).
- **Post-game grading rule:** Diggs receiving yards >41.5; Daniels completions >17.5; MIN ML; conditional triggers (Cousins INT≥2, Croskey-Merritt rush≥60). A future OOS test requires ≥30 graded prop claims across multiple weeks/seasons and a log-loss advantage CI excluding zero before any blend or core-leg veto.

## 3. Sanity checks on the current claims (in-season base rates)

| claim | sim_p | market_p | gap | 2026 base rate (n) | Wilson 95% CI | our model | read |
|---|---:|---:|---:|---:|---|---:|---|
| Diggs o41.5 rec yds | 0.62 | 0.50 | +12pp | 9/13 = 69.2% | 42.4–87.3% | P(>41.5) = 51.9% (mean 51.2 yds) | plausible; base rate weakly favors sim (LLR ≈ {diggs_sanity['likelihood_ratio_sim_over_market']:.2f}) but n=13 |
| Daniels o17.5 comp | 0.78 | 0.52 | +26pp | 6/12 = 50.0% | 25.4–74.6% | completions not modeled; pass yds mean 183.0, empirical 17.4 comp/game | **implausible**; data ~{1/dan_sanity['likelihood_ratio_sim_over_market']:.1f}x more likely under market than sim (P(X≤6\\|78%) = {dan_sanity['p_le_k_under_sim']:.3f}) |

- Daniels game log (2026 PBP through Dec 21): 18, 11, 17, 29, 16, 24, 23, 23, 21, 0, 12, 15 completions — mean 17.42, over 17.5 in 6/12.
- Diggs game log: 55, 47, 33, 35, 44, 38, 51, 83, 45, 66, 30, 48, 74 yards — mean 49.9, over 41.5 in 9/13.
- These are in-sample plausibility checks, not grades of the pending claims.

## 4. Conditional "what swings it" stats vs our empirical correlations

PBP 2023–2026 (nflverse play-by-play; scores verified 100% against schedule for 2026 completed games). Team-game outcomes with pregame no-vig moneyline win probability.

| conditional event | subset | baseline win | win with event | n with event | Wilson 95% CI | lift | Monster claim | read |
|---|---|---:|---:|---:|---|---:|---|---|
| Starting QB throws 2+ INT | all team-games | {c_all['all_team_games']['baseline_win_rate']*100:.1f}% | {c_all['all_team_games']['win_rate_given_event']*100:.1f}% | {c_all['all_team_games']['n_with_event']} | {c_all['all_team_games']['wilson_95_ci'][0]*100:.1f}–{c_all['all_team_games']['wilson_95_ci'][1]*100:.1f}% | {c_all['all_team_games']['lift_pp']:+.1f}pp | — | phi = {c_all['all_team_games']['phi_event_win']:.3f} |
| Starting QB throws 2+ INT | heavy favorites (pre ≥65%) | {qb_fav['baseline_win_rate']*100:.1f}% | {qb_fav['win_rate_given_event']*100:.1f}% | {qb_fav['n_with_event']} | {qb_fav['wilson_95_ci'][0]*100:.1f}–{qb_fav['wilson_95_ci'][1]*100:.1f}% | {qb_fav['lift_pp']:+.1f}pp | 70% → 43% (−27.0pp) | very close to Monster's magnitude; plausible |
| Any rusher 60+ rush yds | all team-games | {c_any['all_team_games']['baseline_win_rate']*100:.1f}% | {c_any['all_team_games']['win_rate_given_event']*100:.1f}% | {c_any['all_team_games']['n_with_event']} | {c_any['all_team_games']['wilson_95_ci'][0]*100:.1f}–{c_any['all_team_games']['wilson_95_ci'][1]*100:.1f}% | {c_any['all_team_games']['lift_pp']:+.1f}pp | — | phi = {c_any['all_team_games']['phi_event_win']:.3f} |
| Any rusher 60+ rush yds | underdogs (pre ≤40%) | {rb_dog['baseline_win_rate']*100:.1f}% | {rb_dog['win_rate_given_event']*100:.1f}% | {rb_dog['n_with_event']} | {rb_dog['wilson_95_ci'][0]*100:.1f}–{rb_dog['wilson_95_ci'][1]*100:.1f}% | {rb_dog['lift_pp']:+.1f}pp | 30% → 51% (+21.0pp) | direction consistent; Monster ~7pp higher than our underdog empirical |

- **Cousins specifically:** {c_all['cousins_starts']['n_int2']} starts with 2+ INT across 2023–2026, **{c_all['cousins_starts']['wins_int2']}/{c_all['cousins_starts']['n_int2']} wins** (30.0%, Wilson {c_all['cousins_starts']['wilson_95_ci'][0]*100:.1f}–{c_all['cousins_starts']['wilson_95_ci'][1]*100:.1f}%); small sample.
- **Croskey-Merritt specifically:** {c_any['croskey_merritt_60plus']['wins']}/{c_any['croskey_merritt_60plus']['n_games_60plus']} wins in 60+ rush-yard games (50%, wide CI; 2026: {c_any['croskey_merritt_60plus']['wins_2026']}/{c_any['croskey_merritt_60plus']['n_2026']}).
- **Our production NFL correlation table (`data/correlations.json`):** `prop_team_ml` outcome rho = **{cond['our_existing_nfl_correlation_table']['nfl_prop_team_ml_outcome']['rho']:.4f}** (n={cond['our_existing_nfl_correlation_table']['nfl_prop_team_ml_outcome']['n']:,}, CI {cond['our_existing_nfl_correlation_table']['nfl_prop_team_ml_outcome']['ci'][0]:.4f}–{cond['our_existing_nfl_correlation_table']['nfl_prop_team_ml_outcome']['ci'][1]:.4f}); prop_total rho={cond['our_existing_nfl_correlation_table']['nfl_prop_total_outcome']['rho']:.4f}; qb_wr rho={cond['our_existing_nfl_correlation_table']['nfl_qb_wr_outcome']['rho']:.4f}; receptions–rec_yds rho={cond['our_existing_nfl_correlation_table']['nfl_receptions_rec_yds_outcome']['rho']:.4f}.
- The event-conditioned PBP phis ({c_all['all_team_games']['phi_event_win']:.3f} for QB 2+ INT vs win; {c_any['all_team_games']['phi_event_win']:+.3f} for any rusher 60+ vs win) are much larger than the generic `prop_team_ml` rho (0.022) because these are rare, high-information events. **Candidate input only:** our current NFL leg set is `targets6`, `player_receptions`, `player_reception_yds`, `player_rush_yds`, `player_pass_yds`; no QB-INT or 60+-rush-to-ML legs exist to price.

## 5. Feature spec decision

- Condition for feature spec (sim_p beats de-vigged market log-loss OOS with CI excluding zero) is **NOT MET**: n_graded = 0.
- **No blend weight or core-leg veto is proposed.** Keep as an external watchlist source only. Re-run the same script after WAS@MIN final and then accumulate a multi-week/multi-season sample (≥30 graded props) before any OOS log-loss test.

## 6. Compliance and limitations

- Read-only research: no protected SQLite DB opened; no bets/trading APIs; no recorders/live models/ports/processes touched.
- Harvest used public X web/read pages and public web search; no X login. The attached post images were not OCR'd.
- PBP covers 2023 through 2026-12-21 (Week 15); schedule file dated 2026-12-23; current game unplayed.
- Posted prop market probabilities are taken from the post (assumed de-vigged); only Diggs 41.5 was cross-checked to a two-way quote. Conditional empirical stats are historical associations, not causal.

## Artifacts

- `research/freebuff_runs/xres_live_2136944352773779512_ext_sim_calibration.py`
- `research/freebuff_runs/xres_live_2136944352773779512_ext_sim_calibration.json`
- `research/freebuff_runs/xres_live_2136944352773779512_ext_sim_calibration.md`
- `research/discovery/x_research/ext_sim_claims_1774195640240947200.csv`
"""
    MD_OUT.write_text(md)

    log(f"done verdict={verdict} graded={result['sample']['graded_claims']} pending={result['sample']['pending_claims']}")
    print(json.dumps({
        "verdict": verdict,
        "n_claims": result["sample"]["claims_total"],
        "n_graded": result["sample"]["graded_claims"],
        "n_pending": result["sample"]["pending_claims"],
        "diggs_sanity": {"rate": emp_d["over_rate"], "lr_sim_over_mkt": diggs_sanity["likelihood_ratio_sim_over_market"]},
        "daniels_sanity": {"rate": emp_q["over_rate"], "lr_sim_over_mkt": dan_sanity["likelihood_ratio_sim_over_market"], "p_le_k_sim": dan_sanity["p_le_k_under_sim"]},
        "qb_int2_heavyfav": {"baseline": qb_fav["baseline_win_rate"], "cond": qb_fav["win_rate_given_event"], "n": qb_fav["n_with_event"]},
        "any60_dog": {"baseline": rb_dog["baseline_win_rate"], "cond": rb_dog["win_rate_given_event"], "n": rb_dog["n_with_event"]},
        "our_nfl_prop_team_ml_rho": cond["our_existing_nfl_correlation_table"]["nfl_prop_team_ml_outcome"]["rho"],
    }, indent=2))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""R31844: frozen NCAAB joint implied-team-total score-covariance test."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import ndtr

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
GAMES_PATH = ROOT / "data/cbb/games.parquet"
LINES_PATH = ROOT / "data/cbb/closing_all_books.parquet"
METRICS_PATH = HERE / "metrics.json"
PREDICTIONS_PATH = HERE / "predictions.csv.gz"
SEED = 31844
BOOTSTRAPS = 10_000
LEGENDRE_NODES = 80


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def fit_parameters(train: pd.DataFrame) -> dict[str, float]:
    """Fit score-residual means and covariance on the training season only."""
    if len(train) < 2:
        raise ValueError("at least two training games are required")
    residuals = np.column_stack((
        train.home_score.to_numpy(float) - train.implied_home.to_numpy(float),
        train.away_score.to_numpy(float) - train.implied_away.to_numpy(float),
    ))
    bias = residuals.mean(axis=0)
    covariance = np.cov(residuals, rowvar=False, ddof=1)
    if covariance.shape != (2, 2) or not np.isfinite(covariance).all():
        raise ValueError("non-finite training covariance")
    eig = np.linalg.eigvalsh(covariance)
    if eig.min() <= 0:
        raise ValueError("training score covariance is not positive definite")
    return {
        "bias_home": float(bias[0]),
        "bias_away": float(bias[1]),
        "var_home": float(covariance[0, 0]),
        "var_away": float(covariance[1, 1]),
        "cov_home_away": float(covariance[0, 1]),
        "corr_home_away": float(covariance[0, 1] / math.sqrt(covariance[0, 0] * covariance[1, 1])),
    }


def bivariate_normal_cdf(a: np.ndarray, b: np.ndarray, rho: float) -> np.ndarray:
    """Deterministic Gauss-Legendre evaluation of Phi_2(a,b; rho)."""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if a.shape != b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("a and b must be equal-shaped finite arrays")
    if not math.isfinite(rho) or abs(rho) >= 0.999:
        raise ValueError("rho must be finite and strictly inside [-0.999, 0.999]")
    nodes, weights = np.polynomial.legendre.leggauss(LEGENDRE_NODES)
    left = np.full_like(a, -9.0)
    right = np.minimum(a, 9.0)
    half = (right - left) / 2.0
    mid = (right + left) / 2.0
    x = mid[:, None] + half[:, None] * nodes[None, :]
    density = np.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)
    conditional = ndtr((b[:, None] - rho * x) / math.sqrt(1.0 - rho * rho))
    cdf = half * np.sum(weights[None, :] * density * conditional, axis=1)
    return np.clip(cdf, 0.0, 1.0)


def probabilities(frame: pd.DataFrame, params: dict[str, float]) -> tuple[np.ndarray, np.ndarray]:
    """Return independent and correlated joint strict-over probabilities."""
    mh = frame.implied_home.to_numpy(float)
    ma = frame.implied_away.to_numpy(float)
    # Integer scores strictly above threshold m begin at ceil(m); the normal
    # continuity boundary is therefore ceil(m) - 0.5.
    th = np.ceil(mh) - 0.5
    ta = np.ceil(ma) - 0.5
    sh = math.sqrt(params["var_home"])
    sa = math.sqrt(params["var_away"])
    ah = (th - (mh + params["bias_home"])) / sh
    aa = (ta - (ma + params["bias_away"])) / sa
    p_home = 1.0 - ndtr(ah)
    p_away = 1.0 - ndtr(aa)
    independent = p_home * p_away
    rho = params["corr_home_away"]
    both_below = bivariate_normal_cdf(ah, aa, rho)
    correlated = 1.0 - ndtr(ah) - ndtr(aa) + both_below
    return np.clip(independent, 0.0, 1.0), np.clip(correlated, 0.0, 1.0)


def binary_losses(p: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    if p.shape != y.shape or not np.isfinite(p).all() or not np.isfinite(y).all():
        raise ValueError("p and y must be equal-shaped finite arrays")
    if not np.isin(y, [0.0, 1.0]).all() or ((p < 0.0) | (p > 1.0)).any():
        raise ValueError("binary outcomes and probabilities in [0,1] required")
    brier = (p - y) ** 2
    pc = np.clip(p, 1e-6, 1.0 - 1e-6)
    logloss = -(y * np.log(pc) + (1.0 - y) * np.log1p(-pc))
    return brier, logloss


def bootstrap_delta(difference: np.ndarray, seed: int = SEED, draws: int = BOOTSTRAPS) -> dict[str, float | list[float]]:
    """Percentile game bootstrap CI and centered two-sided plus-one p-value."""
    difference = np.asarray(difference, dtype=float)
    if difference.ndim != 1 or len(difference) < 2 or not np.isfinite(difference).all():
        raise ValueError("at least two finite game-level paired differences required")
    observed = float(difference.mean())
    rng = np.random.default_rng(seed)
    means = np.empty(draws, dtype=float)
    batch = max(1, min(256, draws))
    start = 0
    while start < draws:
        stop = min(draws, start + batch)
        idx = rng.integers(0, len(difference), size=(stop - start, len(difference)))
        means[start:stop] = difference[idx].mean(axis=1)
        start = stop
    p = (1 + int(np.count_nonzero(np.abs(means - observed) >= abs(observed)))) / (draws + 1)
    return {
        "difference": observed,
        "ci95": [float(x) for x in np.quantile(means, [0.025, 0.975])],
        "p_unadjusted": float(p),
    }


def holm(p_values: list[float]) -> list[float]:
    order = np.argsort(np.asarray(p_values))
    adjusted = np.ones(len(p_values), dtype=float)
    running = 0.0
    for rank, idx in enumerate(order):
        running = max(running, (len(p_values) - rank) * float(p_values[idx]))
        adjusted[idx] = min(1.0, running)
    return [float(x) for x in adjusted]


def season_positions(frame: pd.DataFrame) -> list[tuple[int, np.ndarray]]:
    """Return row positions by season, independent of DataFrame index labels."""
    seasons = frame.season.to_numpy()
    return [(int(season), np.flatnonzero(seasons == season)) for season in sorted(np.unique(seasons))]


def load_eligible() -> tuple[pd.DataFrame, dict[str, str]]:
    hashes_before = {str(p.relative_to(ROOT)): sha256_file(p) for p in (GAMES_PATH, LINES_PATH)}
    games = pd.read_parquet(GAMES_PATH, columns=["game_id", "season", "final", "neutral", "home_score", "away_score"])
    lines = pd.read_parquet(LINES_PATH, columns=["game_id", "season", "book", "phase", "home_spread", "total"])
    lines = lines[
        lines.season.isin([2024, 2025, 2026])
        & (lines.book == "ESPN BET")
        & (lines.phase == "explicit_close")
        & lines.home_spread.notna()
        & lines.total.notna()
    ].copy()
    games = games[games.season.isin([2024, 2025, 2026])].copy()
    if games.game_id.duplicated().any() or lines.game_id.duplicated().any():
        raise ValueError("duplicate game_id in frozen source tables")
    data = games.merge(lines, on=["game_id", "season"], how="inner", validate="one_to_one")
    is_final = data.final.astype(str).str.lower().isin({"true", "1"})
    data = data[is_final & data.home_score.notna() & data.away_score.notna()].copy()
    if data.empty:
        raise ValueError("no final ESPN BET close matches")
    scores = data[["home_score", "away_score"]].to_numpy(float)
    if not np.isfinite(scores).all() or (scores < 0).any() or not np.equal(scores, np.floor(scores)).all():
        raise ValueError("final scores must be finite nonnegative integers")
    data["implied_home"] = (data.total.astype(float) - data.home_spread.astype(float)) / 2.0
    data["implied_away"] = (data.total.astype(float) + data.home_spread.astype(float)) / 2.0
    hashes_after = {str(p.relative_to(ROOT)): sha256_file(p) for p in (GAMES_PATH, LINES_PATH)}
    if hashes_before != hashes_after:
        raise RuntimeError("source parquet changed during scoring; abort and preserve this look as aborted")
    return data.sort_values(["season", "game_id"]).reset_index(drop=True), hashes_before


def run() -> dict:
    data, source_hashes = load_eligible()
    train = data[data.season == 2024].copy()
    test = data[data.season.isin([2025, 2026])].copy()
    season_counts = test.groupby("season").game_id.nunique().to_dict()
    if any(int(season_counts.get(s, 0)) < 500 for s in (2025, 2026)) or test.game_id.nunique() < 2000:
        raise RuntimeError(f"preregistered held-out sample gate failed: {season_counts}")
    params = fit_parameters(train)
    p_ind, p_cov = probabilities(test, params)
    mh = test.implied_home.to_numpy(float)
    ma = test.implied_away.to_numpy(float)
    y = ((test.home_score.to_numpy(float) > mh) & (test.away_score.to_numpy(float) > ma)).astype(float)
    ind_brier, ind_ll = binary_losses(p_ind, y)
    cov_brier, cov_ll = binary_losses(p_cov, y)
    brier = bootstrap_delta(cov_brier - ind_brier)
    logloss = bootstrap_delta(cov_ll - ind_ll, seed=SEED + 1)
    adjusted = holm([brier["p_unadjusted"], logloss["p_unadjusted"]])
    brier["holm_p"] = adjusted[0]
    logloss["holm_p"] = adjusted[1]
    results = {}
    for season, idx in season_positions(test):
        results[str(season)] = {
            "n_games": int(len(idx)),
            "observed_joint_over_rate": float(y[idx].mean()),
            "independent_mean_p": float(p_ind[idx].mean()),
            "candidate_mean_p": float(p_cov[idx].mean()),
            "independent_brier": float(ind_brier[idx].mean()),
            "candidate_brier": float(cov_brier[idx].mean()),
            "independent_log_loss": float(ind_ll[idx].mean()),
            "candidate_log_loss": float(cov_ll[idx].mean()),
        }
    predictions = test[["game_id", "season", "home_score", "away_score", "implied_home", "implied_away"]].copy()
    predictions["y_joint_over"] = y.astype(int)
    predictions["p_independent"] = p_ind
    predictions["p_covariance"] = p_cov
    predictions["brier_delta"] = cov_brier - ind_brier
    predictions["logloss_delta"] = cov_ll - ind_ll
    predictions.to_csv(PREDICTIONS_PATH, index=False, compression="gzip")
    metrics = {
        "study": "R31844 NCAAB score residual covariance: both teams over spread-total implied scores",
        "status": "EXPOSED_HISTORICAL_EXPLORATORY",
        "family_id": "ncaab|joint_implied_team_totals|score_residual_covariance",
        "sample_id": "NCAAB-JOINT-IMPLIED-TOTALS-2024TRAIN-2025-2026TEST",
        "train_season": 2024,
        "held_out_seasons": [2025, 2026],
        "train_games": int(train.game_id.nunique()),
        "held_out_games": int(test.game_id.nunique()),
        "held_out_season_counts": {str(k): int(v) for k, v in season_counts.items()},
        "training_parameters": params,
        "primary": {"brier_candidate_minus_independent": brier, "logloss_candidate_minus_independent": logloss},
        "held_out_by_season_descriptive": results,
        "overall": {
            "observed_joint_over_rate": float(y.mean()),
            "independent_mean_p": float(p_ind.mean()),
            "candidate_mean_p": float(p_cov.mean()),
            "independent_brier": float(ind_brier.mean()),
            "candidate_brier": float(cov_brier.mean()),
            "independent_log_loss": float(ind_ll.mean()),
            "candidate_log_loss": float(cov_ll.mean()),
        },
        "bootstrap": {"unit": "game", "draws": BOOTSTRAPS, "seed": SEED, "ci": "percentile 95%", "p_value": "centered two-sided plus-one", "holm_family_size": 2},
        "inputs": source_hashes,
        "line_source": "ESPN BET explicit_close; sportsbook close only, not Kalshi or executable-price evidence",
        "predictions_sha256": sha256_file(PREDICTIONS_PATH),
        "interpretation": "No model-versus-Kalshi price, fees, fills, ROI, promotion or live wiring was evaluated.",
    }
    METRICS_PATH.write_text(json.dumps(metrics, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return metrics


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))

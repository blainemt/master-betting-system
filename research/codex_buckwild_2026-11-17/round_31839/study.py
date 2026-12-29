"""Fixed NHL Gamma-Poisson shared-pace equation test for round 31839."""

from __future__ import annotations

import csv
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
from scipy.stats import nbinom, poisson
from sklearn.linear_model import PoissonRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


ROOT = Path(__file__).resolve().parents[3]
ROUND_DIR = Path(__file__).resolve().parent
BUILD_DIR = ROOT / "research/codex_manager/builds/2026-12-03_nhl_pricefree"
DATA_PATH = BUILD_DIR / "games.json.gz"
MODEL_PATH = BUILD_DIR / "model.py"
EXPECTED_DATA_SHA256 = "8cf17df23f0e1a0f8e19f5be857d8ebe9adddde2dde0bb37a644688384de695e"
EXPECTED_MODEL_SHA256 = "f92b468dbf3531d5884f5484396b750e38d980fe076859e89ed0e2cedd864901"
TEST_SEASONS = (2023, 2024, 2025, 2026)
THRESHOLDS = (("over_5_5", 5), ("over_6_5", 6))
BOOTSTRAPS = 5000
SEED = 31839


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def import_source_model():
    spec = importlib.util.spec_from_file_location("nhl_pricefree_source_model", MODEL_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load the frozen NHL source feature code")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def count_scores(probability: np.ndarray, outcome: np.ndarray) -> tuple[float, float]:
    p = np.clip(probability, 1e-12, 1.0 - 1e-12)
    brier = float(np.mean((p - outcome) ** 2))
    log_loss = float(-np.mean(outcome * np.log(p) + (1.0 - outcome) * np.log1p(-p)))
    return brier, log_loss


def fit_pipeline(x: np.ndarray, y: np.ndarray):
    model = make_pipeline(
        StandardScaler(),
        PoissonRegressor(alpha=1.0, max_iter=2000),
    )
    model.fit(x, y)
    return model


def holm_adjust(p_values: list[float]) -> list[float]:
    order = np.argsort(p_values)
    adjusted = np.empty(len(p_values), dtype=float)
    running = 0.0
    m = len(p_values)
    for rank, idx in enumerate(order):
        value = min(1.0, (m - rank) * p_values[idx])
        running = max(running, value)
        adjusted[idx] = running
    return [float(x) for x in adjusted]


def clustered_comparison(difference: np.ndarray, bootstrap_index: np.ndarray) -> dict:
    observed = float(np.mean(difference))
    boot_means = np.mean(difference[bootstrap_index], axis=1)
    lo, hi = np.quantile(boot_means, [0.025, 0.975])
    centered_deviation = boot_means - observed
    p_value = (1 + int(np.sum(np.abs(centered_deviation) >= abs(observed)))) / (len(boot_means) + 1)
    return {
        "difference_candidate_minus_poisson": observed,
        "ci95_game_bootstrap": [float(lo), float(hi)],
        "_raw_p_for_holm": float(p_value),
    }


def main() -> None:
    data_hash = sha256(DATA_PATH)
    model_hash = sha256(MODEL_PATH)
    if data_hash != EXPECTED_DATA_SHA256 or model_hash != EXPECTED_MODEL_SHA256:
        raise RuntimeError("Frozen NHL input hashes changed; refusing to score")

    source_model = import_source_model()
    with gzip.open(DATA_PATH, "rt", encoding="utf-8") as stream:
        games = json.load(stream)
    game_ids = [int(game["id"]) for game in games]
    if len(game_ids) != len(set(game_ids)):
        raise RuntimeError("Duplicate game IDs in frozen source")

    source_rows, _ = source_model.rows_and_state(games)
    by_id = {int(game["id"]): game for game in games}
    rows = []
    for source_row in source_rows:
        game = by_id[int(source_row["id"])]
        home_goals = int(game["homeTeam"]["score"])
        away_goals = int(game["awayTeam"]["score"])
        rows.append(
            {
                "id": int(source_row["id"]),
                "date": source_row["date"],
                "season": int(source_row["season"]),
                "x": np.asarray(source_row["x"], dtype=float),
                "home_goals": home_goals,
                "away_goals": away_goals,
                "total": home_goals + away_goals,
            }
        )

    predictions = []
    fold_audit = []
    for season in TEST_SEASONS:
        train = [row for row in rows if row["season"] < season]
        test = [row for row in rows if row["season"] == season]
        if len(train) < 100:
            raise RuntimeError(f"Season {season} has fewer than 100 prior training games")
        if not test:
            raise RuntimeError(f"Season {season} has no test games")

        x_train = np.vstack([row["x"] for row in train])
        x_test = np.vstack([row["x"] for row in test])
        home_model = fit_pipeline(x_train, np.asarray([row["home_goals"] for row in train]))
        away_model = fit_pipeline(x_train, np.asarray([row["away_goals"] for row in train]))
        total_model = fit_pipeline(x_train, np.asarray([row["total"] for row in train]))

        mu_home_train = np.clip(home_model.predict(x_train), 1e-8, None)
        mu_away_train = np.clip(away_model.predict(x_train), 1e-8, None)
        mu_train = mu_home_train + mu_away_train
        total_train = np.asarray([row["total"] for row in train], dtype=float)
        numerator = float(np.sum((total_train - mu_train) ** 2 - mu_train))
        denominator = float(np.sum(mu_train**2))
        phi = max(0.0, numerator / denominator) if denominator > 0 else 0.0

        mu_home = np.clip(home_model.predict(x_test), 1e-8, None)
        mu_away = np.clip(away_model.predict(x_test), 1e-8, None)
        candidate_mu = mu_home + mu_away
        baseline_mu = np.clip(total_model.predict(x_test), 1e-8, None)
        if phi <= 1e-12:
            candidate_probability = {
                name: poisson.sf(k, candidate_mu) for name, k in THRESHOLDS
            }
        else:
            shape = 1.0 / phi
            nb_probability = {
                name: nbinom.sf(k, shape, shape / (shape + candidate_mu))
                for name, k in THRESHOLDS
            }
            candidate_probability = nb_probability
        baseline_probability = {
            name: poisson.sf(k, baseline_mu) for name, k in THRESHOLDS
        }

        train_dates = [row["date"] for row in train]
        fold_audit.append(
            {
                "season": season,
                "n_train": len(train),
                "latest_train_date": max(train_dates),
                "n_test": len(test),
                "first_test_date": min(row["date"] for row in test),
                "last_test_date": max(row["date"] for row in test),
                "training_only_phi": float(phi),
                "gamma_shape": float(1.0 / phi) if phi > 1e-12 else None,
            }
        )

        for index, row in enumerate(test):
            record = {
                "game_id": row["id"],
                "date": row["date"],
                "season": season,
                "total_goals": row["total"],
                "phi": float(phi),
            }
            for name, k in THRESHOLDS:
                outcome = int(row["total"] > k)
                record[f"{name}_outcome"] = outcome
                record[f"{name}_gamma_p"] = float(candidate_probability[name][index])
                record[f"{name}_poisson_p"] = float(baseline_probability[name][index])
            predictions.append(record)

    if not predictions:
        raise RuntimeError("No test forecasts were generated")
    if len({row["game_id"] for row in predictions}) != len(predictions):
        raise RuntimeError("A game appeared in more than one test fold")

    rng = np.random.default_rng(SEED)
    n = len(predictions)
    bootstrap_index = rng.integers(0, n, size=(BOOTSTRAPS, n), dtype=np.int32)
    comparisons = []
    raw_p = []
    pooled = {}
    for name, _ in THRESHOLDS:
        outcome = np.asarray([row[f"{name}_outcome"] for row in predictions], dtype=float)
        gamma_p = np.asarray([row[f"{name}_gamma_p"] for row in predictions], dtype=float)
        poisson_p = np.asarray([row[f"{name}_poisson_p"] for row in predictions], dtype=float)
        gamma_scores = count_scores(gamma_p, outcome)
        poisson_scores = count_scores(poisson_p, outcome)
        pooled[name] = {
            "n_games": n,
            "observed_over_rate": float(np.mean(outcome)),
            "mean_gamma_probability": float(np.mean(gamma_p)),
            "mean_poisson_probability": float(np.mean(poisson_p)),
            "gamma_brier": gamma_scores[0],
            "poisson_brier": poisson_scores[0],
            "gamma_log_loss": gamma_scores[1],
            "poisson_log_loss": poisson_scores[1],
        }
        for metric_index, metric in enumerate(("brier", "log_loss")):
            gamma_loss = (gamma_p - outcome) ** 2 if metric == "brier" else -(
                outcome * np.log(np.clip(gamma_p, 1e-12, 1 - 1e-12))
                + (1 - outcome) * np.log1p(-np.clip(gamma_p, 1e-12, 1 - 1e-12))
            )
            poisson_loss = (poisson_p - outcome) ** 2 if metric == "brier" else -(
                outcome * np.log(np.clip(poisson_p, 1e-12, 1 - 1e-12))
                + (1 - outcome) * np.log1p(-np.clip(poisson_p, 1e-12, 1 - 1e-12))
            )
            key = f"{name}_{metric}"
            result = clustered_comparison(gamma_loss - poisson_loss, bootstrap_index)
            comparisons.append((key, result))
            raw_p.append(result.pop("_raw_p_for_holm"))

    adjusted_p = holm_adjust(raw_p)
    for (_, result), p_adjusted in zip(comparisons, adjusted_p):
        result["holm_adjusted_p"] = p_adjusted

    by_season = {}
    for season in TEST_SEASONS:
        subset = [row for row in predictions if row["season"] == season]
        by_season[str(season)] = {"n_games": len(subset)}
        for name, _ in THRESHOLDS:
            outcome = np.asarray([row[f"{name}_outcome"] for row in subset], dtype=float)
            gamma_p = np.asarray([row[f"{name}_gamma_p"] for row in subset], dtype=float)
            poisson_p = np.asarray([row[f"{name}_poisson_p"] for row in subset], dtype=float)
            gamma_brier, gamma_ll = count_scores(gamma_p, outcome)
            poisson_brier, poisson_ll = count_scores(poisson_p, outcome)
            by_season[str(season)][name] = {
                "observed_over_rate": float(np.mean(outcome)),
                "gamma_brier": gamma_brier,
                "poisson_brier": poisson_brier,
                "gamma_log_loss": gamma_ll,
                "poisson_log_loss": poisson_ll,
            }

    summary = {
        "study": "round31839_nhl_gamma_poisson_shared_pace",
        "exposure": "historical temporal holdout; same seasons were already exposed in the NHL price-free report",
        "source_data_sha256": data_hash,
        "source_feature_code_sha256": model_hash,
        "study_code_sha256": sha256(Path(__file__).resolve()),
        "test_seasons": list(TEST_SEASONS),
        "folds": fold_audit,
        "n_test_games": n,
        "pooled": pooled,
        "comparisons": {key: result for key, result in comparisons},
        "season_descriptive": by_season,
        "inference": {
            "bootstrap_unit": "whole NHL game",
            "bootstrap_draws": BOOTSTRAPS,
            "seed": SEED,
            "multiplicity": "Holm over four pooled comparisons",
            "raw_p_values_saved": False,
        },
        "market_comparison": None,
        "paper_roi": None,
    }
    (ROUND_DIR / "metrics.json").write_text(json.dumps(summary, indent=2) + "\n")
    pred_path = ROUND_DIR / "paired_predictions.csv.gz"
    with gzip.open(pred_path, "wt", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(predictions[0]))
        writer.writeheader()
        writer.writerows(predictions)
    print(json.dumps({"n_test_games": n, "metrics_path": str(ROUND_DIR / "metrics.json"), "folds": fold_audit}, indent=2))


if __name__ == "__main__":
    main()

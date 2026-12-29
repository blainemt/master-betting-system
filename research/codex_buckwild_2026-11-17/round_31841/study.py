#!/usr/bin/env python3
"""Score one preregistered NHL v3 5v5 feature on exposed historical data."""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
from collections import defaultdict, deque
from datetime import date
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V2_CSV = ROOT / "research/codex_manager/builds/2026-12-04_nhl_v2/oos_predictions.csv"
PBP_DIR = ROOT / "research/nightly_deep_2026-12-04/nhl_pbp_cache"
CUTOFF = date(2026, 12, 2)
MIN_PRIOR_TEAM_GAMES = 5
MIN_TRAIN_GAMES = 500
BOOTSTRAPS = 5000
SEED = 31841
ATTEMPT_TYPES = {"shot-on-goal", "goal", "missed-shot"}


def read_v2_rows():
    out = {}
    with V2_CSV.open(newline="") as f:
        for row in csv.DictReader(f):
            game_id = int(row["id"])
            d = date.fromisoformat(row["date"])
            if d <= CUTOFF:
                out[game_id] = {
                    "game_id": game_id,
                    "date": d.isoformat(),
                    "win": int(row["win"]),
                    "p_v2": float(row["v2"]),
                }
    if not out:
        raise RuntimeError("No v2 rows in the fixed historical window")
    return out


def read_pbp_games():
    games_by_date = defaultdict(list)
    manifest = hashlib.sha256()
    n_files = 0
    n_regular = 0
    missing_owner = 0
    for path in sorted(PBP_DIR.glob("*.json.gz")):
        raw = path.read_bytes()
        manifest.update(path.name.encode("utf-8"))
        manifest.update(hashlib.sha256(raw).digest())
        n_files += 1
        d = json.loads(gzip.decompress(raw))
        try:
            game_type = int(d.get("gameType"))
            game_date = date.fromisoformat(d["gameDate"])
        except (TypeError, ValueError, KeyError):
            continue
        if game_type != 2 or game_date > CUTOFF:
            continue
        if d.get("gameState") not in {"OFF", "FINAL"}:
            continue
        home = d.get("homeTeam") or {}
        away = d.get("awayTeam") or {}
        if home.get("id") is None or away.get("id") is None:
            continue
        home_id, away_id = int(home["id"]), int(away["id"])
        home_att = 0
        away_att = 0
        for play in d.get("plays", []):
            if play.get("type") not in ATTEMPT_TYPES or str(play.get("situationCode")) != "1551":
                continue
            owner = play.get("owner")
            if owner is None:
                missing_owner += 1
                continue
            try:
                owner = int(owner)
            except (TypeError, ValueError):
                missing_owner += 1
                continue
            if owner == home_id:
                home_att += 1
            elif owner == away_id:
                away_att += 1
        game_id = int(d["id"])
        games_by_date[game_date].append({
            "game_id": game_id,
            "date": game_date,
            "home_id": home_id,
            "away_id": away_id,
            "home_score": int(home["score"]),
            "away_score": int(away["score"]),
            "home_att": home_att,
            "away_att": away_att,
        })
        n_regular += 1
    return games_by_date, {
        "files_hashed": n_files,
        "regular_games_through_cutoff": n_regular,
        "attempt_events_missing_owner": missing_owner,
        "pbp_manifest_sha256": manifest.hexdigest(),
    }


def build_asof_rows(v2_rows, games_by_date):
    team_form = defaultdict(lambda: deque(maxlen=10))
    eligible = []
    mismatches = []
    matched_pbp_ids = set()
    for game_date in sorted(games_by_date):
        day = sorted(games_by_date[game_date], key=lambda r: r["game_id"])
        for game in day:
            game_id = game["game_id"]
            v2 = v2_rows.get(game_id)
            if v2 is not None:
                matched_pbp_ids.add(game_id)
                if v2["date"] != game_date.isoformat():
                    mismatches.append((game_id, "date", v2["date"], game_date.isoformat()))
                elif int(game["home_score"] > game["away_score"]) != v2["win"]:
                    mismatches.append((game_id, "winner", v2["win"], int(game["home_score"] > game["away_score"])))
                else:
                    home_hist = team_form[game["home_id"]]
                    away_hist = team_form[game["away_id"]]
                    if len(home_hist) >= MIN_PRIOR_TEAM_GAMES and len(away_hist) >= MIN_PRIOR_TEAM_GAMES:
                        def share(hist):
                            recent = list(hist)[-10:]
                            att_for = sum(x[0] for x in recent)
                            att_against = sum(x[1] for x in recent)
                            return (att_for + 0.5) / (att_for + att_against + 1.0)

                        eligible.append({
                            **v2,
                            "share_diff": share(home_hist) - share(away_hist),
                            "prior_home_games": len(home_hist),
                            "prior_away_games": len(away_hist),
                        })
        # Update after forecasting the entire date: no same-day games enter features.
        for game in day:
            team_form[game["home_id"]].append((game["home_att"], game["away_att"]))
            team_form[game["away_id"]].append((game["away_att"], game["home_att"]))
    if mismatches:
        raise RuntimeError(f"PBP/v2 identity or winner mismatches: {mismatches[:5]} (n={len(mismatches)})")
    return eligible, {
        "v2_rows_through_cutoff": len(v2_rows),
        "v2_ids_with_regular_pbp": len(matched_pbp_ids),
        "v2_ids_without_regular_pbp": len(set(v2_rows) - matched_pbp_ids),
        "feature_eligible_games": len(eligible),
        "identity_or_winner_mismatches": len(mismatches),
    }


def clipped_logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def walk_forward(rows):
    rows = sorted(rows, key=lambda r: (r["date"], r["game_id"]))
    training = []
    scored = []
    fold_coefs = []
    i = 0
    while i < len(rows):
        j = i + 1
        while j < len(rows) and rows[j]["date"] == rows[i]["date"]:
            j += 1
        day = rows[i:j]
        target_date = day[0]["date"]
        if len(training) >= MIN_TRAIN_GAMES:
            train_dates = [r["date"] for r in training]
            if max(train_dates) >= target_date:
                raise AssertionError("Training contains same-day or future games")
            x_train = np.column_stack((
                clipped_logit([r["p_v2"] for r in training]),
                [r["share_diff"] for r in training],
            ))
            y_train = np.asarray([r["win"] for r in training], dtype=int)
            if len(np.unique(y_train)) < 2:
                raise RuntimeError(f"Only one outcome class in training through {target_date}")
            model = make_pipeline(
                StandardScaler(),
                LogisticRegression(C=1.0, max_iter=1000, solver="lbfgs", random_state=SEED),
            )
            model.fit(x_train, y_train)
            x_day = np.column_stack((
                clipped_logit([r["p_v2"] for r in day]),
                [r["share_diff"] for r in day],
            ))
            p_v3 = model.predict_proba(x_day)[:, 1]
            scaler = model.named_steps["standardscaler"]
            logreg = model.named_steps["logisticregression"]
            fold_coefs.append({
                "date": target_date,
                "training_games": len(training),
                "v2_logit_per_sd": float(logreg.coef_[0][0]),
                "attempt_share_diff_per_sd": float(logreg.coef_[0][1]),
                "attempt_share_diff_sd": float(scaler.scale_[1]),
            })
            for r, p in zip(day, p_v3):
                scored.append({**r, "p_v3": float(np.clip(p, 1e-6, 1 - 1e-6))})
        training.extend(day)
        i = j
    if not scored:
        raise RuntimeError("No eligible games after the frozen warm-up")
    return scored, fold_coefs


def proper_scores(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, dtype=float)
    ll = -(y * np.log(p) + (1 - y) * np.log(1 - p))
    return {"log_loss": ll, "brier": (p - y) ** 2}


def paired_bootstrap(diffs):
    rng = np.random.default_rng(SEED)
    n = len(diffs)
    draws = rng.integers(0, n, size=(BOOTSTRAPS, n))
    boot = np.asarray(diffs)[draws].mean(axis=1)
    estimate = float(np.mean(diffs))
    ci = np.quantile(boot, [0.025, 0.975]).tolist()
    centered = boot - estimate
    p = float((np.sum(np.abs(centered) >= abs(estimate)) + 1) / (BOOTSTRAPS + 1))
    return estimate, ci, p


def holm(p_values):
    order = np.argsort(p_values)
    adjusted = np.empty(len(p_values), dtype=float)
    running = 0.0
    m = len(p_values)
    for rank, idx in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p_values[idx]))
        adjusted[idx] = running
    return adjusted.tolist()


def coefficient_summary(folds):
    values = np.asarray([r["attempt_share_diff_per_sd"] for r in folds], dtype=float)
    return {
        "n_folds": len(folds),
        "median_log_odds_per_training_sd": float(np.median(values)),
        "p05_log_odds_per_training_sd": float(np.quantile(values, 0.05)),
        "p95_log_odds_per_training_sd": float(np.quantile(values, 0.95)),
        "positive_fold_fraction": float(np.mean(values > 0)),
        "last_fold_log_odds_per_training_sd": float(values[-1]),
        "last_fold_training_games": int(folds[-1]["training_games"]),
    }


def main():
    v2_rows = read_v2_rows()
    games_by_date, pbp_meta = read_pbp_games()
    rows, sample_meta = build_asof_rows(v2_rows, games_by_date)
    scored, fold_coefs = walk_forward(rows)
    if len(scored) < 200:
        raise RuntimeError(f"Only {len(scored)} games; preregistered minimum is 200")

    y = np.asarray([r["win"] for r in scored], dtype=int)
    base = proper_scores([r["p_v2"] for r in scored], y)
    candidate = proper_scores([r["p_v3"] for r in scored], y)
    comparisons = []
    raw_ps = []
    for metric in ("log_loss", "brier"):
        estimate, ci, p = paired_bootstrap(candidate[metric] - base[metric])
        comparisons.append({
            "metric": metric,
            "v2": float(np.mean(base[metric])),
            "v3": float(np.mean(candidate[metric])),
            "v3_minus_v2": estimate,
            "game_cluster_bootstrap_95_ci": ci,
        })
        raw_ps.append(p)
    for comp, p_adj in zip(comparisons, holm(raw_ps)):
        comp["holm_adjusted_p"] = float(p_adj)

    result = {
        "study": "NHL v3 prior 5v5 unblocked attempt-share differential",
        "status": "exposed historical exploratory; no promotion",
        "family_id": "nhl|game_winner|prior_5v5_unblocked_attempt_share",
        "sample_id": "NHL-PRICEFREE-SEASON-WF-2023-2026",
        "feature": "home minus away rolling share over prior <=10 regular-season games; attempts are shot-on-goal, goal, missed-shot in situationCode 1551; at least 5 prior games per team",
        "v3_fit": "daily expanding training set; StandardScaler plus L2 LogisticRegression(C=1.0); predictors logit(frozen v2 OOS p) and attempt-share differential",
        "dates": [scored[0]["date"], scored[-1]["date"]],
        "n_games": len(scored),
        "n_dates": len({r["date"] for r in scored}),
        "min_prior_training_games": MIN_TRAIN_GAMES,
        "bootstrap": {"unit": "game", "draws": BOOTSTRAPS, "seed": SEED},
        "source": {
            "v2_csv_sha256": hashlib.sha256(V2_CSV.read_bytes()).hexdigest(),
            **pbp_meta,
        },
        "coverage": sample_meta,
        "scores": comparisons,
        "attempt_share_coefficient_stability": coefficient_summary(fold_coefs),
        "limitations": [
            "Previously exposed historical seasons and model outcomes; not independent forward confirmation.",
            "Retrospective NHL PBP may be revised; feature dates are isolated, but receipt-time availability is not proven.",
            "No timestamped matched game-market prices or fees; market score and paper ROI unavailable.",
            "Game bootstrap does not model shared-team or date dependence.",
        ],
    }
    (HERE / "metrics.json").write_text(json.dumps(result, indent=2) + "\n")
    with gzip.open(HERE / "paired_predictions.csv.gz", "wt", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[
            "game_id", "date", "win", "p_v2", "p_v3", "share_diff", "prior_home_games", "prior_away_games",
        ])
        w.writeheader()
        for r in scored:
            w.writerow({k: r[k] for k in w.fieldnames})
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

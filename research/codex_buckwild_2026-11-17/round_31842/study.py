#!/usr/bin/env python3
"""R31842 preregistered NBA in-game clock vs no-clock walk-forward study."""
from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler


ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
INPUT = ROOT / "data/raw/nba_v2/summary"
CUTOFF = "2026-12-05"
MIN_TRAIN_GAMES = 75
MIN_TEST_GAMES = 100
BOOTSTRAPS = 10_000
SEED = 31842
EPS = 0.001
TARGETS = (540, 180)  # 9:00 and 3:00 remaining


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_number(value):
    if value is None:
        return None
    try:
        return float(str(value).replace("+", ""))
    except (TypeError, ValueError):
        return None


def parse_clock(clock_obj):
    value = clock_obj.get("displayValue") if isinstance(clock_obj, dict) else clock_obj
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r"\s*(\d+):(\d{2})\s*", value)
    if not match:
        return None
    minutes, seconds = map(int, match.groups())
    if seconds >= 60:
        return None
    return minutes * 60 + seconds


def load_game(path: Path, exclusions: Counter):
    try:
        data_bytes = path.read_bytes()
        data = json.loads(data_bytes)
    except (OSError, json.JSONDecodeError):
        exclusions["bad_json"] += 1
        return None

    header = data.get("header") or {}
    competition = next(iter(header.get("competitions") or []), {})
    event_date = str(competition.get("date") or "")[:10]
    if not event_date:
        exclusions["missing_date"] += 1
        return None
    if event_date >= CUTOFF:
        exclusions["after_cutoff"] += 1
        return None
    status = ((competition.get("status") or {}).get("type") or {})
    if not status.get("completed"):
        exclusions["not_final"] += 1
        return None

    competitors = competition.get("competitors") or []
    teams = {}
    finals = {}
    for team in competitors:
        side = team.get("homeAway")
        tid = str(team.get("id") or "")
        score = parse_number(team.get("score"))
        if side in ("home", "away") and tid and score is not None:
            teams[side] = tid
            finals[side] = int(score)
    if set(teams) != {"home", "away"} or set(finals) != {"home", "away"}:
        exclusions["missing_final"] += 1
        return None
    if finals["home"] == finals["away"]:
        exclusions["tied_final"] += 1
        return None

    pickcenter = data.get("pickcenter") or []
    close_line = None
    for entry in pickcenter:
        try:
            line = entry["pointSpread"]["home"]["close"]["line"]
        except (KeyError, TypeError):
            continue
        parsed = parse_number(line)
        if parsed is not None:
            close_line = parsed
            break
    if close_line is None:
        exclusions["missing_close_spread"] += 1
        return None

    game_id = str(header.get("id") or competition.get("id") or path.stem)
    # The home-team spread is the signed handicap; negate it to make a
    # positive number mean the home team was favored by that many points.
    expected_home_margin = -close_line
    label = int(finals["home"] > finals["away"])
    raw_plays = data.get("plays") or []
    states = {}
    for idx, play in enumerate(raw_plays):
        period_obj = play.get("period") or {}
        try:
            period = int(period_obj.get("number"))
        except (TypeError, ValueError):
            continue
        if period not in (1, 2, 3, 4):
            continue
        remaining = parse_clock(play.get("clock"))
        if remaining is None or not 0 <= remaining <= 720:
            continue
        try:
            home_score = int(play.get("homeScore"))
            away_score = int(play.get("awayScore"))
        except (TypeError, ValueError):
            continue
        team_obj = play.get("team") or {}
        event_team = str(team_obj.get("id") or "") if isinstance(team_obj, dict) else str(team_obj)
        if event_team not in (teams["home"], teams["away"]):
            continue
        for target_remaining in TARGETS:
            if remaining < target_remaining:
                continue
            key = (period, target_remaining)
            # PBP clock descends. Keep the event closest to the mark from
            # above, resolving tied clocks by later source order.
            existing = states.get(key)
            if existing is None or remaining < existing["clock_seconds_remaining"] or (
                remaining == existing["clock_seconds_remaining"] and idx > existing["source_index"]
            ):
                states[key] = {
                    "source_index": idx,
                    "clock_seconds_remaining": remaining,
                    "period": period,
                    "current_home_margin": home_score - away_score,
                    "home_event_team": int(event_team == teams["home"]),
                }

    expected_keys = {(period, target) for period in range(1, 5) for target in TARGETS}
    if set(states) != expected_keys:
        exclusions["missing_state"] += 1
        return None

    rows = []
    for period in range(1, 5):
        for target_remaining in TARGETS:
            state = states[(period, target_remaining)]
            rem_fraction = ((4 - period) * 720 + state["clock_seconds_remaining"]) / 2880.0
            rows.append({
                "game_id": game_id,
                "date": event_date,
                "period": period,
                "target_clock_seconds": target_remaining,
                "clock_seconds_remaining": state["clock_seconds_remaining"],
                "remaining_fraction": rem_fraction,
                "pregame_expected_home_margin": expected_home_margin,
                "current_home_margin": state["current_home_margin"],
                "home_event_team": state["home_event_team"],
                "home_win": label,
                "source_index": state["source_index"],
            })

    return {
        "game_id": game_id,
        "date": event_date,
        "label": label,
        "rows": rows,
        "source_path": str(path.relative_to(ROOT)),
        "source_sha256": sha256_bytes(data_bytes),
    }


def design(rows, candidate: bool):
    base = [
        [r["pregame_expected_home_margin"], r["current_home_margin"]]
        for r in rows
    ]
    if not candidate:
        return np.asarray(base, dtype=float)
    extended = []
    for r, b in zip(rows, base):
        period = r["period"]
        extended.append(b + [
            r["remaining_fraction"],
            float(period == 2),
            float(period == 3),
            float(period == 4),
            float(r["home_event_team"]),
            r["current_home_margin"] * r["remaining_fraction"],
        ])
    return np.asarray(extended, dtype=float)


def fit_predict(train_rows, test_rows, candidate: bool):
    x_train = design(train_rows, candidate)
    x_test = design(test_rows, candidate)
    scaler = StandardScaler()
    x_train = scaler.fit_transform(x_train)
    x_test = scaler.transform(x_test)
    train_games = Counter(r["game_id"] for r in train_rows)
    weights = np.asarray([1.0 / train_games[r["game_id"]] for r in train_rows])
    # Every eligible game has exactly eight states. The expression above
    # gives each game total weight 1 even if a future source has extra rows.
    model = LogisticRegression(C=1.0, solver="lbfgs", max_iter=2000)
    model.fit(x_train, np.asarray([r["home_win"] for r in train_rows]), sample_weight=weights)
    p = model.predict_proba(x_test)[:, 1]
    return np.clip(p, EPS, 1 - EPS), model


def state_losses(rows, probabilities):
    y = np.asarray([r["home_win"] for r in rows], dtype=float)
    p = np.clip(np.asarray(probabilities, dtype=float), EPS, 1 - EPS)
    logloss = -(y * np.log(p) + (1 - y) * np.log(1 - p))
    brier = (p - y) ** 2
    per_game = defaultdict(lambda: {"logloss": [], "brier": []})
    for row, ll, br in zip(rows, logloss, brier):
        per_game[row["game_id"]]["logloss"].append(float(ll))
        per_game[row["game_id"]]["brier"].append(float(br))
    game_values = {
        gid: {metric: mean(vals) for metric, vals in values.items()}
        for gid, values in per_game.items()
    }
    return game_values


def bootstrap_difference(diff_by_game, rng):
    values = np.asarray(list(diff_by_game.values()), dtype=float)
    n = len(values)
    observed = float(values.mean())
    draws = np.empty(BOOTSTRAPS, dtype=float)
    for i in range(BOOTSTRAPS):
        draws[i] = values[rng.integers(0, n, size=n)].mean()
    lo, hi = np.quantile(draws, [0.025, 0.975])
    centered = draws - observed
    p = (1 + np.count_nonzero(np.abs(centered) >= abs(observed))) / (BOOTSTRAPS + 1)
    return {"difference": observed, "ci95": [float(lo), float(hi)], "p_unadjusted": float(p)}


def holm(p_values):
    order = sorted(range(len(p_values)), key=lambda i: p_values[i])
    adjusted = [1.0] * len(p_values)
    running = 0.0
    m = len(p_values)
    for rank, idx in enumerate(order):
        value = min(1.0, (m - rank) * p_values[idx])
        running = max(running, value)
        adjusted[idx] = running
    return adjusted


def main():
    exclusions = Counter()
    games = []
    for path in sorted(INPUT.glob("*.json")):
        game = load_game(path, exclusions)
        if game is not None:
            games.append(game)
    games.sort(key=lambda g: (g["date"], g["game_id"]))
    if not games:
        raise SystemExit("No eligible games under the frozen protocol.")

    # Keep same-date games together; each fold's training set is strictly earlier.
    by_date = defaultdict(list)
    for game in games:
        by_date[game["date"]].append(game)
    ordered_dates = sorted(by_date)
    trained_games = []
    predictions = []
    fold_count = 0
    for date in ordered_dates:
        date_games = by_date[date]
        if len(trained_games) >= MIN_TRAIN_GAMES:
            train_rows = [r for g in trained_games for r in g["rows"]]
            test_rows = [r for g in date_games for r in g["rows"]]
            p_base, _ = fit_predict(train_rows, test_rows, False)
            p_clock, _ = fit_predict(train_rows, test_rows, True)
            for row, pb, pc in zip(test_rows, p_base, p_clock):
                predictions.append({**row, "p_no_clock": float(pb), "p_clock": float(pc)})
            fold_count += 1
        trained_games.extend(date_games)

    test_game_ids = sorted({r["game_id"] for r in predictions})
    if len(test_game_ids) < MIN_TEST_GAMES:
        raise SystemExit(f"Fail-closed: only {len(test_game_ids)} eligible test games; need {MIN_TEST_GAMES}.")

    p_base = [r["p_no_clock"] for r in predictions]
    p_clock = [r["p_clock"] for r in predictions]
    base_values = state_losses(predictions, p_base)
    clock_values = state_losses(predictions, p_clock)
    common_ids = sorted(set(base_values) & set(clock_values))
    rng = np.random.default_rng(SEED)
    metrics = {}
    for metric in ("logloss", "brier"):
        baseline_mean = mean(base_values[gid][metric] for gid in common_ids)
        candidate_mean = mean(clock_values[gid][metric] for gid in common_ids)
        difference = {
            gid: clock_values[gid][metric] - base_values[gid][metric]
            for gid in common_ids
        }
        metrics[metric] = {
            "no_clock": baseline_mean,
            "clock_candidate": candidate_mean,
            **bootstrap_difference(difference, rng),
        }
    adjusted = holm([metrics["logloss"]["p_unadjusted"], metrics["brier"]["p_unadjusted"]])
    metrics["logloss"]["holm_adjusted_p"] = adjusted[0]
    metrics["brier"]["holm_adjusted_p"] = adjusted[1]

    q4_three_min = [r for r in predictions if r["period"] == 4 and r["target_clock_seconds"] == 180]
    calibration = {
        "snapshot": "Q4 at or just before 3:00 remaining",
        "n_games": len({r["game_id"] for r in q4_three_min}),
        "no_clock_mean_p": mean(r["p_no_clock"] for r in q4_three_min),
        "clock_candidate_mean_p": mean(r["p_clock"] for r in q4_three_min),
        "observed_home_win_rate": mean(r["home_win"] for r in q4_three_min),
        "descriptive_only": True,
    }

    manifest = [{"path": g["source_path"], "sha256": g["source_sha256"]} for g in games]
    manifest_hash = sha256_bytes(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode())
    result = {
        "study": "R31842 NBA in-game clock state vs no-clock baseline",
        "status": "EXPOSED_HISTORICAL_EXPLORATORY",
        "source": "static data/raw/nba_v2/summary/*.json; no DB/API/live capture",
        "cutoff_exclusive": CUTOFF,
        "eligible_games": len(games),
        "eligible_states": sum(len(g["rows"]) for g in games),
        "test_games": len(common_ids),
        "test_states": len(predictions),
        "first_test_date": min(r["date"] for r in predictions),
        "last_test_date": max(r["date"] for r in predictions),
        "walk_forward_dates": fold_count,
        "minimum_prior_training_games": MIN_TRAIN_GAMES,
        "bootstrap_draws": BOOTSTRAPS,
        "bootstrap_seed": SEED,
        "primary_metrics": metrics,
        "calibration_descriptive": calibration,
        "model_survives_screen": all(
            metrics[m]["difference"] < 0 and metrics[m]["holm_adjusted_p"] < 0.05
            for m in ("logloss", "brier")
        ),
        "exclusions": dict(exclusions),
        "source_manifest_sha256": manifest_hash,
        "market_log_loss": None,
        "executable_ask": None,
        "fees_roi_combo_ev": None,
        "limitations": [
            "One exposed 2026-27 season through Dec 4; no blind season or live confirmation.",
            "The ESPN close spread is retrospectively stored; source receipt time is unverified.",
            "PBP event-team side is a proxy, not an explicit possession field.",
            "Game-cluster bootstrap does not account for shared teams or date dependence.",
            "No matched Kalshi market prices, fills, fees, ROI or combo EV were used.",
        ],
    }
    (OUT / "metrics.json").write_text(json.dumps(result, indent=2) + "\n")
    with (OUT / "predictions.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(predictions[0]))
        writer.writeheader()
        writer.writerows(predictions)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

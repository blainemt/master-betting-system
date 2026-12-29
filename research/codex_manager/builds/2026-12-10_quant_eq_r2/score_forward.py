#!/usr/bin/env python3
"""Fail-closed scorer for the Dec 12+ forward quant-equation freeze.

Reads only explicit, small CSV/JSON files supplied on the command line. It has
no database or network access and writes no files.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import statistics
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
START_PT = date(2026, 12, 12)
MAX_INPUT_BYTES = 50 * 1024 * 1024
BOOTSTRAPS = 10_000
SEED = 20261212
FEE_RATE = 0.07

TEAM_FIELDS = {
    "capture_id", "protected_cohort_id", "record_kind", "sport", "market_type", "game_id",
    "event_id", "contract_id", "team_id", "direction", "side", "threshold",
    "main_threshold", "main_line_asof_at", "decision_at", "tip_at",
    "model_p_asof", "model_p_asof_at", "model_version", "side_ask",
    "quote_side", "side_ask_at", "ask_size", "settled_y",
    "settlement_status", "settle_available_at", "team_score",
}
NHL_FIELDS = {
    "capture_id", "protected_cohort_id", "record_kind", "sport", "market_type", "game_id",
    "event_id", "contract_id", "home_team", "away_team", "home_handicap",
    "side", "decision_at", "tip_at", "model_p_asof", "model_p_asof_at",
    "model_version", "side_ask", "quote_side", "side_ask_at", "ask_size",
    "settled_y", "settlement_status", "settle_available_at", "home_score",
    "away_score",
}


class GateError(ValueError):
    """The sample is not ready for the preregistered first look."""


def parse_time(value: str) -> datetime:
    value = str(value).strip()
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise GateError("timestamps must include a UTC offset")
    return parsed.astimezone(timezone.utc)


def _number(row: dict, key: str) -> float:
    try:
        result = float(row[key])
    except (KeyError, TypeError, ValueError) as exc:
        raise GateError(f"invalid numeric field: {key}") from exc
    if not math.isfinite(result):
        raise GateError(f"non-finite numeric field: {key}")
    return result


def _integer(row: dict, key: str) -> int:
    value = _number(row, key)
    if not value.is_integer():
        raise GateError(f"expected integer field: {key}")
    return int(value)


def normalize_row(raw: dict, kind: str) -> dict:
    required = TEAM_FIELDS if kind == "team_totals" else NHL_FIELDS
    missing = sorted(required - set(raw))
    if missing:
        raise GateError("missing fields: " + ", ".join(missing))
    row = dict(raw)
    for field in ("decision_at", "tip_at", "model_p_asof_at", "side_ask_at",
                  "settle_available_at"):
        row[field] = parse_time(row[field])
    if kind == "team_totals":
        row["main_line_asof_at"] = parse_time(row["main_line_asof_at"])
    for field in ("model_p_asof", "side_ask", "ask_size", "settled_y"):
        row[field] = _number(row, field)
    if kind == "team_totals":
        for field in ("threshold", "main_threshold", "team_score"):
            row[field] = _number(row, field)
    else:
        for field in ("home_handicap", "home_score", "away_score"):
            row[field] = _number(row, field)
    row["ask_size"] = _integer(row, "ask_size")
    row["settled_y"] = _integer(row, "settled_y")
    row["game_id"] = str(row["game_id"]).strip()
    row["event_id"] = str(row["event_id"]).strip()
    row["contract_id"] = str(row["contract_id"]).strip()
    row["side"] = str(row["side"]).strip().lower()
    row["sport"] = str(row["sport"]).strip().lower()
    row["market_type"] = str(row["market_type"]).strip().lower()
    row["direction"] = str(row.get("direction", "")).strip().lower()
    row["quote_side"] = str(row["quote_side"]).strip().lower()
    row["protected_cohort_id"] = str(row["protected_cohort_id"]).strip()
    row["capture_id"] = str(row["capture_id"]).strip()
    row["pt_date"] = row["tip_at"].astimezone(PT).date()
    return row


def validate_row(row: dict, kind: str) -> None:
    if not row["capture_id"].startswith("quant_eq_r2_"):
        raise GateError("row is not from the separately captured round-2 sample")
    if row["protected_cohort_id"]:
        raise GateError("protected or sealed cohort rows are forbidden")
    if str(row["record_kind"]).strip() != "single_contract":
        raise GateError("only individual contracts, not parlay legs, are eligible")
    if row["pt_date"] < START_PT:
        raise GateError("tip date precedes the frozen Dec 12 PT start")
    if row["decision_at"] >= row["tip_at"]:
        raise GateError("decision must precede tip")
    if (row["tip_at"] - row["decision_at"]).total_seconds() < 30 * 60:
        raise GateError("decision must be at least 30 minutes before tip")
    if row["model_p_asof_at"] > row["decision_at"]:
        raise GateError("as-of model probability timestamp follows decision")
    if row["side_ask_at"] > row["decision_at"]:
        raise GateError("exact-side ask timestamp follows decision")
    if row["settle_available_at"] <= row["tip_at"]:
        raise GateError("settlement availability must follow tip")
    if row["settlement_status"] != "binary":
        raise GateError("only binary settlements may enter the scoring file")
    if row["settled_y"] not in (0, 1):
        raise GateError("settled_y must be binary")
    if row["side"] not in ("yes", "no") or row["quote_side"] != row["side"]:
        raise GateError("ask must be the exact captured contract side")
    if not 0.0 < row["model_p_asof"] < 1.0:
        raise GateError("model_p_asof must be strictly between zero and one")
    if not 0.0 < row["side_ask"] < 1.0:
        raise GateError("side_ask must be strictly between zero and one")
    if row["ask_size"] < 0:
        raise GateError("ask_size cannot be negative")
    if not row["game_id"] or not row["event_id"] or not row["contract_id"]:
        raise GateError("game, event, and contract IDs are required")
    if kind == "team_totals":
        if not row["team_score"].is_integer():
            raise GateError("team_score must be an integer count")
        if row["sport"] not in {"nba", "ncaab", "nhl", "nfl"}:
            raise GateError("team-total sport is outside the frozen scope")
        if row["market_type"] != "team_total" or row["direction"] not in {"over", "under"}:
            raise GateError("team-total rows must have over/under direction")
        if not str(row["team_id"]).strip():
            raise GateError("team_id is required")
        if row["sport"] == "nba" and row["pt_date"] < date(2026, 12, 18):
            raise GateError("NBA row overlaps the frozen Dec 4-17 window")
        if row["sport"] == "ncaab" and row["pt_date"] < date(2026, 12, 17):
            raise GateError("NCAAB team-total row overlaps the Dec 10-16 holdout")
        for key in ("threshold", "main_threshold"):
            twice = row[key] * 2
            if abs(twice - round(twice)) > 1e-8 or int(round(twice)) % 2 == 0:
                raise GateError(f"{key} must be a half-integer without push risk")
        if row["main_line_asof_at"] > row["decision_at"]:
            raise GateError("main team-total line timestamp follows decision")
        hit_yes = (row["team_score"] > row["threshold"] if row["direction"] == "over"
                   else row["team_score"] < row["threshold"])
        expected_y = int(hit_yes if row["side"] == "yes" else not hit_yes)
        if row["settled_y"] != expected_y:
            raise GateError("team score and binary settlement disagree")
    else:
        if not row["home_score"].is_integer() or not row["away_score"].is_integer():
            raise GateError("NHL scores must be integer counts")
        if row["sport"] != "nhl" or row["market_type"] != "game_spread":
            raise GateError("Skellam scope is NHL game-spread contracts only")
        if not str(row["home_team"]).strip() or not str(row["away_team"]).strip():
            raise GateError("home_team and away_team are required")
        twice = row["home_handicap"] * 2
        if abs(twice - round(twice)) > 1e-8 or int(round(twice)) % 2 == 0:
            raise GateError("home handicap must be a half-goal line without push risk")
        home_covers = row["home_score"] + row["home_handicap"] > row["away_score"]
        expected_y = int(home_covers if row["side"] == "yes" else not home_covers)
        if row["settled_y"] != expected_y:
            raise GateError("score and binary home-spread settlement disagree")


def read_rows(path: Path, kind: str) -> list[dict]:
    if not path.is_file():
        raise GateError(f"input is not present yet: {path}")
    if path.stat().st_size > MAX_INPUT_BYTES:
        raise GateError("input exceeds the 50 MB file limit")
    with path.open(newline="", encoding="utf-8") as stream:
        raw_rows = list(csv.DictReader(stream))
    rows = [normalize_row(raw, kind) for raw in raw_rows]
    if not rows:
        raise GateError("input contains no rows")
    seen = set()
    for row in rows:
        validate_row(row, kind)
        key = (row["contract_id"], row["side"])
        if key in seen:
            raise GateError("duplicate contract-side row; keep the earliest capture")
        seen.add(key)
    return rows


def p_band(p: float) -> int:
    if not 0.70 <= p < 0.90:
        return -1
    return min(3, int((p - 0.70) // 0.05))


def _prior_rows(rows: list[dict], current: dict) -> list[dict]:
    return [r for r in rows
            if r["pt_date"] < current["pt_date"]
            and r["settle_available_at"] < current["decision_at"]
            and r["game_id"] != current["game_id"]]


def _team_bucket(row: dict) -> int:
    return math.floor((row["threshold"] - row["main_threshold"]) / 2.0)


def beta_binomial_probability(current: dict, prior_rows: list[dict], kappa: float = 20.0) -> float:
    """Team hit-rate posterior predictive, with exact-side ask as prior mean."""
    bucket = _team_bucket(current)
    matched = [r for r in prior_rows
               if r["sport"] == current["sport"]
               and r["team_id"] == current["team_id"]
               and r["direction"] == current["direction"]
               and r["side"] == current["side"]
               and _team_bucket(r) == bucket]
    # One observation per team-game prevents multiple rungs in one game from
    # manufacturing extra pseudo-history for the same realized team score.
    unique = {}
    for r in sorted(matched, key=lambda x: x["contract_id"]):
        unique.setdefault(r["game_id"], r)
    h = sum(r["settled_y"] for r in unique.values())
    n = len(unique)
    return (h + kappa * current["side_ask"]) / (n + kappa)


def _unique_nhl_games(prior_rows: list[dict]) -> list[dict]:
    games = {}
    for row in sorted(prior_rows, key=lambda x: x["contract_id"]):
        games.setdefault(row["game_id"], row)
    return list(games.values())


def _team_history(games: list[dict], team: str) -> list[tuple[float, float]]:
    observations = []
    for row in games:
        if row["home_team"] == team:
            observations.append((row["home_score"], row["away_score"]))
        elif row["away_team"] == team:
            observations.append((row["away_score"], row["home_score"]))
    return observations[-20:]


def _shrunk_mean(values: list[float], league_mean: float) -> float:
    return (sum(values) + 5.0 * league_mean) / (len(values) + 5.0)


def poisson_pmf(mean: float) -> list[float]:
    if not math.isfinite(mean) or mean < 0.0:
        raise ValueError("Poisson mean must be finite and nonnegative")
    if mean == 0.0:
        return [1.0]
    maximum = min(100, max(20, math.ceil(mean + 12 * math.sqrt(mean + 1) + 20)))
    values = [math.exp(-mean)]
    for k in range(maximum):
        values.append(values[-1] * mean / (k + 1))
    total = sum(values)
    return [value / total for value in values]


def skellam_home_cover_probability(lambda_home: float, lambda_away: float,
                                   minimum_margin: int) -> float:
    home = poisson_pmf(lambda_home)
    away = poisson_pmf(lambda_away)
    return sum(ph * pa for h, ph in enumerate(home)
               for a, pa in enumerate(away) if h - a >= minimum_margin)


def skellam_probability(current: dict, prior_rows: list[dict]) -> float | None:
    games = _unique_nhl_games(prior_rows)
    if not games:
        return None
    league_mean = sum(g["home_score"] + g["away_score"] for g in games) / (2 * len(games))
    home_hist = _team_history(games, current["home_team"])
    away_hist = _team_history(games, current["away_team"])
    if len(home_hist) < 5 or len(away_hist) < 5:
        return None
    gf_home = _shrunk_mean([x[0] for x in home_hist], league_mean)
    ga_home = _shrunk_mean([x[1] for x in home_hist], league_mean)
    gf_away = _shrunk_mean([x[0] for x in away_hist], league_mean)
    ga_away = _shrunk_mean([x[1] for x in away_hist], league_mean)
    lambda_home = math.sqrt(gf_home * ga_away)
    lambda_away = math.sqrt(gf_away * ga_home)
    cutoff = math.floor(-current["home_handicap"]) + 1
    p_yes = skellam_home_cover_probability(lambda_home, lambda_away, cutoff)
    return p_yes if current["side"] == "yes" else 1.0 - p_yes


def walk_forward(rows: list[dict], kind: str) -> list[dict]:
    """Create one-date-ahead predictions using strictly earlier PT dates only."""
    output = []
    for current in sorted(rows, key=lambda r: (r["pt_date"], r["decision_at"], r["contract_id"])):
        if p_band(current["model_p_asof"]) < 0:
            continue
        prior = _prior_rows(rows, current)
        if kind == "team_totals":
            candidate = beta_binomial_probability(current, prior)
        else:
            candidate = skellam_probability(current, prior)
            if candidate is None:
                continue
        output.append({
            "game_id": current["game_id"], "pt_date": current["pt_date"],
            "y": current["settled_y"], "model_p": current["model_p_asof"],
            "ask_p": current["side_ask"], "ask": current["side_ask"],
            "ask_size": current["ask_size"], "candidate_p": candidate,
            "contract_id": current["contract_id"],
        })
    return output


def _loss(p: float, y: int, name: str) -> float:
    p = min(1.0 - 1e-12, max(1e-12, p))
    if name == "log_loss":
        return -(y * math.log(p) + (1 - y) * math.log(1 - p))
    return (p - y) ** 2


def _percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    if not ordered:
        raise ValueError("empty bootstrap")
    index = (len(ordered) - 1) * q
    lo = int(index)
    hi = min(lo + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (index - lo)


def _clusters(records: list[dict], value_fn) -> dict[str, list[float]]:
    groups = defaultdict(list)
    for row in records:
        groups[row["game_id"]].append(value_fn(row))
    return groups


def _bootstrap_mean_delta(records: list[dict], candidate: str, baseline: str,
                          metric: str, seed: int) -> dict:
    values = _clusters(records, lambda r: _loss(r[candidate], r["y"], metric)
                       - _loss(r[baseline], r["y"], metric))
    names = sorted(values)
    n_rows = sum(len(values[name]) for name in names)
    observed = sum(sum(values[name]) for name in names) / n_rows
    rng = random.Random(seed)
    boot = []
    for _ in range(BOOTSTRAPS):
        selected = [names[rng.randrange(len(names))] for _ in names]
        numerator = sum(sum(values[name]) for name in selected)
        denominator = sum(len(values[name]) for name in selected)
        boot.append(numerator / denominator)
    # Cluster sign-flip test of the paired null, preserving within-game rows.
    cluster_sums = [sum(values[name]) for name in names]
    extreme = 0
    for _ in range(BOOTSTRAPS):
        null_mean = sum(v if rng.getrandbits(1) else -v for v in cluster_sums) / n_rows
        if abs(null_mean) >= abs(observed):
            extreme += 1
    return {"delta": observed, "ci95": [_percentile(boot, .025), _percentile(boot, .975)],
            "p_raw": (extreme + 1) / (BOOTSTRAPS + 1), "n": n_rows,
            "games": len(names)}


def _roi(records: list[dict], seed: int) -> dict | None:
    executable = [r for r in records if r["ask_size"] >= 1]
    if not executable:
        return None
    groups = defaultdict(lambda: [0.0, 0.0])
    n = 0
    for row in executable:
        a = row["ask"]
        fee = FEE_RATE * a * (1.0 - a)
        groups[row["game_id"]][0] += row["y"] - a - fee
        groups[row["game_id"]][1] += a + fee
        n += 1
    names = sorted(groups)
    profit = sum(groups[g][0] for g in names)
    cost = sum(groups[g][1] for g in names)
    observed = profit / cost
    rng = random.Random(seed)
    boot = []
    for _ in range(BOOTSTRAPS):
        selected = [names[rng.randrange(len(names))] for _ in names]
        numerator = sum(groups[g][0] for g in selected)
        denominator = sum(groups[g][1] for g in selected)
        boot.append(numerator / denominator if denominator else 0.0)
    # The null is zero ROI; game-level net profit is the sign-flip unit.
    extreme = 0
    game_profit = [groups[g][0] for g in names]
    for _ in range(BOOTSTRAPS):
        null_roi = sum(v if rng.getrandbits(1) else -v for v in game_profit) / cost
        if abs(null_roi) >= abs(observed):
            extreme += 1
    return {"roi": observed, "ci95": [_percentile(boot, .025), _percentile(boot, .975)],
            "p_raw": (extreme + 1) / (BOOTSTRAPS + 1), "n_executable": n,
            "games": len(names)}


def holm_adjust(p_values: dict[str, float]) -> dict[str, float]:
    ordered = sorted(p_values.items(), key=lambda item: item[1])
    count = len(ordered)
    result = {}
    running = 0.0
    for rank, (name, p_value) in enumerate(ordered):
        running = max(running, min(1.0, (count - rank) * p_value))
        result[name] = running
    return result


def analyze(predictions: list[dict]) -> dict:
    if not predictions:
        raise GateError("walk-forward produced no paired rows")
    out = {"n": len(predictions), "games": len({r["game_id"] for r in predictions}),
           "pt_dates": len({r["pt_date"] for r in predictions}), "comparisons": {},
           "roi": _roi(predictions, SEED + 1)}
    p_values = {}
    for candidate_name in ("candidate_p",):
        for baseline in ("model_p", "ask_p"):
            for metric in ("log_loss", "brier"):
                key = f"{candidate_name}_vs_{baseline}_{metric}"
                result = _bootstrap_mean_delta(predictions, candidate_name, baseline,
                                               metric, SEED + len(p_values))
                out["comparisons"][key] = result
                p_values[key] = result["p_raw"]
    roi_p = out["roi"]["p_raw"] if out["roi"] else 1.0
    p_values["candidate_roi"] = roi_p
    # The cross-equation Holm family is completed by main() after both samples.
    out["holm_pending"] = p_values
    return out


def check_manifest(manifest: dict, key: str) -> None:
    if manifest.get("sample_id") != "quant_eq_r2_fwd_20261212":
        raise GateError("manifest sample_id does not match this freeze")
    section = manifest.get(key, {})
    if manifest.get("status") != "closed_for_first_look":
        raise GateError("cohort must be closed before the first look")
    if section.get("all_eligible_games_settled_or_excluded") is not True:
        raise GateError("manifest has not certified settlement completeness")
    if section.get("protected_cohorts_used") is not False:
        raise GateError("manifest must certify that no protected cohort was used")


def enforce_gates(predictions: list[dict], kind: str) -> None:
    n = len(predictions)
    games = len({r["game_id"] for r in predictions})
    dates = len({r["pt_date"] for r in predictions})
    min_n, min_games = ((500, 100) if kind == "team_totals" else (300, 75))
    if n < min_n or games < min_games or dates < 30:
        raise GateError(
            f"{kind} first-look gate unmet: n={n}/{min_n}, games={games}/{min_games}, "
            f"PT dates={dates}/30")
    executable = [r for r in predictions if r["ask_size"] >= 1]
    exec_games = len({r["game_id"] for r in executable})
    if len(executable) < 100 or exec_games < 30:
        raise GateError("executable-ask ROI gate unmet: need 100 contracts across 30 games")


def enforce_settlement_available(rows: list[dict], now: datetime | None = None) -> None:
    now = now or datetime.now(timezone.utc)
    now = now.astimezone(timezone.utc)
    if any(row["settle_available_at"] > now for row in rows):
        raise GateError("at least one settlement is not yet available")


def prepare_file(path: Path, manifest: dict, kind: str) -> list[dict]:
    key = "team_totals" if kind == "team_totals" else "nhl_game_spreads"
    check_manifest(manifest, key)
    rows = read_rows(path, kind)
    enforce_settlement_available(rows)
    predictions = walk_forward(rows, kind)
    enforce_gates(predictions, kind)
    return predictions


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--team-totals", type=Path, required=True)
    parser.add_argument("--nhl-spreads", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    for path in (args.team_totals, args.nhl_spreads, args.manifest):
        if path.is_file() and path.stat().st_size > MAX_INPUT_BYTES:
            raise GateError("input exceeds the 50 MB file limit")
    if not args.manifest.is_file():
        raise GateError("manifest is not present; forward sample is not closed")
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    # Validate both sealed samples and all count gates before calculating any
    # metric. A failure in either input produces no partial score.
    team_predictions = prepare_file(args.team_totals, manifest, "team_totals")
    spread_predictions = prepare_file(args.nhl_spreads, manifest, "nhl_game_spreads")
    team = analyze(team_predictions)
    spread = analyze(spread_predictions)
    # Apply one frozen Holm correction over both equations' eight score tests and
    # two ROI tests. No report is emitted until both sample gates pass.
    raw = {}
    for label, result in (("team_total_beta_binomial", team), ("nhl_skellam", spread)):
        for name, p_value in result.pop("holm_pending").items():
            raw[f"{label}:{name}"] = p_value
    adjusted = holm_adjust(raw)
    for label, result in (("team_total_beta_binomial", team), ("nhl_skellam", spread)):
        result["holm_adjusted_p"] = {
            key.split(":", 1)[1]: value for key, value in adjusted.items()
            if key.startswith(label + ":")
        }
    print(json.dumps({"team_total_beta_binomial": team, "nhl_skellam": spread,
                      "status": "SCORED_FORWARD_PAPER"}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except GateError as exc:
        raise SystemExit(f"REFUSED: {exc}")

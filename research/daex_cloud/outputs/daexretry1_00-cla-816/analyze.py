#!/usr/bin/env python3
"""CLA-816 pass-3 leg-selection rules: historical audit and variant ledger.

Research only. Stdlib only. Reads the SHA-256-verified local CSV.gz (or a
fallback.csv if the full file is absent). No network, database, or production
edits. Every rule is selected on TRAIN ONLY (<= 2026-09-30) and evaluated on
TEST (2026-10-01..2026-11-30) and HOLDOUT (2026-12-01..2026-12-26).

Priority order: true leg hit probability and calibration first, quote EV
second. Entry = ask; taker fee per contract = 0.07 * P * (1 - P) dollars (no
x100); net profit = outcome_hit - ask - fee. Standard errors are clustered
separately by game and date and the larger available SE is reported.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Callable

EXPECTED_SHA = "1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28"
DATASET_NAME = "kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz"
CORE = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
SPLITS = ("train", "test", "holdout")
DATE_CAP = "2026-12-26"
FEE_RATE = 0.07
MIN_TRAIN_N = 200
MIN_TRAIN_GAMES = 50
MIN_TRAIN_DATES = 5
TRAIN_MIN_GAP = 0.010
TRAIN_MIN_T = 1.0
FORWARD_PROMOTION_T = 3.0
CAL_SHRINK_K = 20.0
PASS3_MARGIN = 0.020
PASS3_MIN_ASK = 0.90
PASS3_MAX_ASK = 0.95
PASS3_MAX_SPREAD = 0.02
PASS3_QMIN_MIN = 10.0
PASS3_QMIN_MAX = 360.0

EXPECTED_TOKEN = {
    "NBA": "NBA",
    "NFL": "NFL",
    "NHL": "NHL",
    "NCAAB": "NCAAM",
    "NCAAF": "NCAAF",
    "MLB": "MLB",
}

# Exposure/independence caps shared by the pass-3 spec (counts, not estimates).
EXPOSURE_CAPS = {
    "max_legs_per_player": 1,
    "max_legs_per_game": 2,
    "max_game_line_legs_per_game": 1,
    "max_legs_per_team": 2,
    "max_legs_per_sport_dabble16": 6,
    "dabble_leg_count": 16,
    "max_leg_stake_dollars": 10.0,
    "max_slip_stake_dollars": 100.0,
    "auto_cashout": False,
    "protected_picks_required": True,
}

PASS3_PARAMS = {
    "NBA": {
        "min_ask": PASS3_MIN_ASK, "max_ask": PASS3_MAX_ASK,
        "max_spread": PASS3_MAX_SPREAD, "quote_min": PASS3_QMIN_MIN,
        "quote_max": PASS3_QMIN_MAX, "min_calibrated_edge": PASS3_MARGIN,
        "allowed_leg_types": ["game_total", "game_team", "player_no"],
        "vetoed": ["player_yes (no *PROT tag; ask<0.96)", "game_total|yes"],
        "train_status": "NO_TRAIN_ROWS",
    },
    "NFL": {
        "min_ask": PASS3_MIN_ASK, "max_ask": PASS3_MAX_ASK,
        "max_spread": PASS3_MAX_SPREAD, "quote_min": PASS3_QMIN_MIN,
        "quote_max": PASS3_QMIN_MAX, "min_calibrated_edge": PASS3_MARGIN,
        "allowed_leg_types": ["game_total", "game_team", "player_no"],
        "vetoed": ["player_yes (no *PROT tag; ask<0.96)", "game_total|yes"],
        "train_status": "TRAIN_SUPPORT_INSUFFICIENT (7 games/2 dates)",
    },
    "NHL": {
        "min_ask": PASS3_MIN_ASK, "max_ask": PASS3_MAX_ASK,
        "max_spread": PASS3_MAX_SPREAD, "quote_min": PASS3_QMIN_MIN,
        "quote_max": PASS3_QMIN_MAX, "min_calibrated_edge": PASS3_MARGIN,
        "allowed_leg_types": ["game_total", "game_team", "player_no"],
        "vetoed": ["player_yes (no *PROT tag; ask<0.96)", "game_total|yes"],
        "train_status": "NO_TRAIN_ROWS",
    },
    "NCAAB": {
        "min_ask": PASS3_MIN_ASK, "max_ask": PASS3_MAX_ASK,
        "max_spread": PASS3_MAX_SPREAD, "quote_min": PASS3_QMIN_MIN,
        "quote_max": PASS3_QMIN_MAX, "min_calibrated_edge": PASS3_MARGIN,
        "allowed_leg_types": ["game_total", "game_team"],
        "vetoed": ["player_yes (no *PROT tag; ask<0.96)", "game_total|yes"],
        "train_status": "TRAIN_SUPPORT_OK_BUT_NO_VARIANT_PASSED",
    },
    "NCAAF": {
        "min_ask": PASS3_MIN_ASK, "max_ask": PASS3_MAX_ASK,
        "max_spread": PASS3_MAX_SPREAD, "quote_min": PASS3_QMIN_MIN,
        "quote_max": PASS3_QMIN_MAX, "min_calibrated_edge": PASS3_MARGIN,
        "allowed_leg_types": ["game_total", "game_team"],
        "vetoed": ["player_yes (no *PROT tag; ask<0.96)", "game_total|yes"],
        "train_status": "TRAIN_SUPPORT_OK_BUT_NO_VARIANT_PASSED",
    },
    "MLB": {
        "min_ask": PASS3_MIN_ASK, "max_ask": PASS3_MAX_ASK,
        "max_spread": PASS3_MAX_SPREAD, "quote_min": PASS3_QMIN_MIN,
        "quote_max": PASS3_QMIN_MAX, "min_calibrated_edge": PASS3_MARGIN,
        "allowed_leg_types": ["game_total", "game_team", "player_no"],
        "vetoed": ["player_yes (no *PROT tag; ask<0.96)", "game_total|yes"],
        "train_status": "NO_ROWS",
    },
}

SHADOW_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "CLA-816 pass-3 shadow leg and slip log (pre-bet separated from outcome)",
    "type": "object",
    "required": [
        "schema_version", "logged_at_utc", "ticket_id", "product", "sport",
        "date", "game", "legs", "protected_picks_enabled",
        "auto_cashout_enabled", "stake_dollars_total", "status",
    ],
    "properties": {
        "schema_version": {"const": "cla816.shadow.v1"},
        "logged_at_utc": {"type": "string"},
        "ticket_id": {"type": "string"},
        "product": {"enum": ["KALSHI_PROTECTED_COMBO", "DABBLE_SLIP"]},
        "ladder_tier": {"enum": ["100x", "250x", "500x", "1000x", None]},
        "sport": {"enum": list(CORE)},
        "date": {"type": "string", "format": "date"},
        "game": {"type": "string"},
        "protected_picks_enabled": {"const": True},
        "auto_cashout_enabled": {"const": False},
        "stake_dollars_total": {"type": "number", "exclusiveMinimum": 0},
        "status": {
            "enum": ["SHADOW_ELIGIBLE", "SHADOW_REJECTED",
                     "PAPER_NOMINATED", "NO_TRADE"]
        },
        "reasons": {"type": "array", "items": {"type": "string"}},
        "legs": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": [
                    "leg_id", "sport", "date", "game", "player", "team",
                    "stat_family", "leg_type", "kalshi_ticker", "side",
                    "bid", "ask", "fee", "spread", "quote_minutes_before_start",
                    "stake_dollars", "p_hat", "calibration_gap_edge",
                    "exclusion_reasons",
                ],
                "properties": {
                    "leg_id": {"type": "string"},
                    "sport": {"enum": list(CORE)},
                    "date": {"type": "string"},
                    "game": {"type": "string"},
                    "player": {"type": "string"},
                    "team": {"type": "string"},
                    "stat_family": {"type": "string"},
                    "leg_type": {"enum": ["game_total", "game_team", "player_no", "player_yes"]},
                    "kalshi_ticker": {"type": "string"},
                    "side": {"enum": ["YES *PROT", "NO"]},
                    "bid": {"type": "number"},
                    "ask": {"type": "number", "minimum": 0.85, "maximum": 0.95},
                    "fee": {"type": "number"},
                    "spread": {"type": "number"},
                    "quote_minutes_before_start": {"type": "number"},
                    "stake_dollars": {"type": "number", "exclusiveMinimum": 0},
                    "p_hat": {"type": ["number", "null"]},
                    "calibration_gap_edge": {"type": ["number", "null"]},
                    "exclusion_reasons": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
        "outcomes": {
            "type": "array",
            "description": "Written later by a separate settlement job; never an input feature.",
            "items": {
                "type": "object",
                "required": ["leg_id", "outcome_hit", "settled_at_utc"],
                "properties": {
                    "leg_id": {"type": "string"},
                    "outcome_hit": {"enum": [0, 1]},
                    "settled_at_utc": {"type": "string"},
                },
            },
        },
    },
}


def find_dataset() -> tuple[Path, str]:
    out_dir = Path(__file__).resolve().parent
    worktree = out_dir.parents[1]
    project = worktree.parents[1]
    candidates: list[Path] = [
        worktree / "data" / "kalshi_legs" / DATASET_NAME,
        worktree / "inbox" / DATASET_NAME,
        project / "data" / "kalshi_legs" / DATASET_NAME,
        project / "inbox" / DATASET_NAME,
    ]
    candidates.extend(sorted(project.glob("outputs/*/data/" + DATASET_NAME)))
    candidates.extend(sorted(project.glob(".daex/worktrees/*/data/kalshi_legs/" + DATASET_NAME)))
    candidates.extend(sorted(project.glob(".daex/worktrees/*/inbox/" + DATASET_NAME)))
    candidates.extend(sorted(project.glob(".daex/worktrees/*/outputs/*/data/" + DATASET_NAME)))
    for p in candidates:
        if p.is_file() and sha256_file(p) == EXPECTED_SHA:
            return p, "full_verified"
    fallbacks = sorted(project.glob("outputs/daex247_*/fallback.csv"))
    if fallbacks:
        return fallbacks[-1], "fallback_saved"
    raise FileNotFoundError("verified dataset and fallback.csv not found")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def split_of(date_s: str) -> str:
    if date_s <= "2026-09-30":
        return "train"
    if date_s <= "2026-11-30":
        return "test"
    if date_s <= DATE_CAP:
        return "holdout"
    return "excluded_after_cap"


def taker_fee(ask: float) -> float:
    return FEE_RATE * ask * (1.0 - ask)


def net_profit(hit: int, ask: float) -> float:
    return hit - ask - taker_fee(ask)


def ticker_prefix(ticker: str) -> str:
    return ticker.strip().upper().split("-", 1)[0]


def ticker_sport_ok(sport: str, ticker: str, prefix_sports: dict[str, set[str]] | None = None) -> bool:
    token=[REDACTED](sport)
    if token is None:
        return False
    prefix = ticker_prefix(ticker)
    if not prefix or token not in prefix:
        return False
    if prefix_sports is not None and len(prefix_sports.get(prefix, set())) > 1:
        return False
    return True


def _open_dataset(path: Path):
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8", newline="")
    return path.open("rt", encoding="utf-8", newline="")


def parse_rows(path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    raw_rows: list[dict[str, str]] = []
    with _open_dataset(path) as handle:
        reader = csv.DictReader(handle)
        required = {
            "date", "sport", "game", "player", "team", "stat_family", "leg_type",
            "kalshi_ticker", "side", "bid", "ask", "quote_minutes_before_start",
            "outcome_hit",
        }
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError("missing required columns: " + ", ".join(sorted(missing)))
        raw_rows = list(reader)

    prefix_sports: dict[str, set[str]] = defaultdict(set)
    for raw in raw_rows:
        prefix_sports[ticker_prefix(raw.get("kalshi_ticker", ""))].add(raw.get("sport", "").strip().upper())
    conflict_prefixes = {p: sorted(s) for p, s in prefix_sports.items() if len(s) > 1}

    qa: dict[str, Any] = {
        "raw_rows": len(raw_rows),
        "unsupported_sport_rows": 0,
        "after_date_cap_rows": 0,
        "ticker_sport_mismatch_rows": 0,
        "ticker_prefix_conflicts": conflict_prefixes,
        "bad_numeric_or_outcome_rows": 0,
        "bad_ask_rows": 0,
        "duplicate_quote_rows": 0,
        "prot_substring_rows": 0,
        "protected_tag_present_rows": 0,
        "prot_substring_samples": [],
        "prefix_sports": {p: sorted(s) for p, s in sorted(prefix_sports.items())},
        "prefix_counts": dict(sorted(Counter(ticker_prefix(r.get("kalshi_ticker", "")) for r in raw_rows).items())),
    }

    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, str, str]] = set()
    for raw in raw_rows:
        sport = raw.get("sport", "").strip().upper()
        ticker = raw.get("kalshi_ticker", "").strip()
        raw_side = raw.get("side", "").strip()
        if "PROT" in ticker.upper():
            qa["prot_substring_rows"] += 1
            if len(qa["prot_substring_samples"]) < 10:
                qa["prot_substring_samples"].append(ticker)
        if "*PROT" in ticker.upper() or "*PROT" in raw_side.upper() or raw_side.upper().endswith("PROT"):
            qa["protected_tag_present_rows"] += 1
        if sport not in CORE:
            qa["unsupported_sport_rows"] += 1
            continue
        date_s = raw.get("date", "").strip()
        if date_s > DATE_CAP:
            qa["after_date_cap_rows"] += 1
            continue
        if not ticker_sport_ok(sport, ticker, prefix_sports):
            qa["ticker_sport_mismatch_rows"] += 1
            continue
        try:
            ask = float(raw.get("ask", ""))
            bid = float(raw.get("bid", ""))
            qmin = float(raw.get("quote_minutes_before_start", ""))
            outcome = int(raw.get("outcome_hit", ""))
        except (TypeError, ValueError):
            qa["bad_numeric_or_outcome_rows"] += 1
            continue
        if outcome not in (0, 1):
            qa["bad_numeric_or_outcome_rows"] += 1
            continue
        if not (0.85 - 1e-12 <= ask <= 0.95 + 1e-12):
            qa["bad_ask_rows"] += 1
            continue
        key = (date_s, sport, raw.get("game", ""), ticker, raw.get("side", ""))
        if key in seen:
            qa["duplicate_quote_rows"] += 1
            continue
        seen.add(key)
        fee = taker_fee(ask)
        rows.append(
            {
                "date": date_s,
                "sport": sport,
                "game": raw.get("game", "").strip(),
                "player": raw.get("player", "").strip(),
                "team": raw.get("team", "").strip(),
                "stat_family": raw.get("stat_family", "").strip(),
                "leg_type": raw.get("leg_type", "").strip(),
                "kalshi_ticker": ticker,
                "side": raw.get("side", "").strip().lower(),
                "bid": bid,
                "ask": ask,
                "quote_minutes_before_start": qmin,
                "outcome_hit": outcome,
                "split": split_of(date_s),
                "fee": fee,
                "profit": outcome - ask - fee,
                "calib": outcome - ask,
            }
        )
    qa["kept_rows"] = len(rows)
    qa["excluded_rows"] = len(raw_rows) - len(rows)
    qa["sport_counts"] = dict(sorted(Counter(r["sport"] for r in rows).items()))
    return rows, qa


def mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def sample_sd(values: list[float]) -> float | None:
    n = len(values)
    if n <= 1:
        return None
    mu = sum(values) / n
    return math.sqrt(sum((v - mu) ** 2 for v in values) / (n - 1))


def cluster_se(values: list[float], keys: list[str]) -> float | None:
    n = len(values)
    if n <= 1:
        return None
    groups: dict[str, list[float]] = defaultdict(list)
    for v, k in zip(values, keys):
        groups[k].append(v)
    g = len(groups)
    if g <= 1:
        return None
    mu = sum(values) / n
    acc = 0.0
    for vals in groups.values():
        acc += (sum(vals) - len(vals) * mu) ** 2
    var = (g / (g - 1.0)) * acc / (n * n)
    return math.sqrt(var)


def metrics(sel: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(sel)
    if n == 0:
        return {
            "n_legs": 0, "n_games": 0, "n_dates": 0, "hit_rate": None,
            "mean_ask": None, "mean_fee": None, "calibration_gap": None,
            "net_profit": None, "brier": None, "se_profit_naive": None,
            "se_profit_game": None, "se_profit_date": None, "se_profit_max": None,
            "t_stat_profit": None, "se_calib_max": None,
            "design_effect_game": None, "design_effect_date": None,
        }
    profits = [r["profit"] for r in sel]
    calibs = [r["calib"] for r in sel]
    asks = [r["ask"] for r in sel]
    hits = [r["outcome_hit"] for r in sel]
    mean_profit = sum(profits) / n
    mean_ask = sum(asks) / n
    mean_fee = sum(r["fee"] for r in sel) / n
    mean_calib = sum(calibs) / n
    hit_rate = sum(hits) / n
    brier = sum((r["outcome_hit"] - r["ask"]) ** 2 for r in sel) / n
    se_pg = cluster_se(profits, [r["game"] for r in sel])
    se_pd = cluster_se(profits, [r["date"] for r in sel])
    se_cg = cluster_se(calibs, [r["game"] for r in sel])
    se_cd = cluster_se(calibs, [r["date"] for r in sel])
    sd = sample_sd(profits)
    se_naive = sd / math.sqrt(n) if sd is not None else None
    p_candidates = [x for x in (se_pg, se_pd) if x is not None]
    c_candidates = [x for x in (se_cg, se_cd) if x is not None]
    se_pmax = max(p_candidates) if p_candidates else None
    se_cmax = max(c_candidates) if c_candidates else None
    t_profit = mean_profit / se_pmax if se_pmax and se_pmax > 0 else None
    return {
        "n_legs": n,
        "n_games": len({r["game"] for r in sel}),
        "n_dates": len({r["date"] for r in sel}),
        "hit_rate": hit_rate,
        "mean_ask": mean_ask,
        "mean_fee": mean_fee,
        "calibration_gap": mean_calib,
        "net_profit": mean_profit,
        "brier": brier,
        "se_profit_naive": se_naive,
        "se_profit_game": se_pg,
        "se_profit_date": se_pd,
        "se_profit_max": se_pmax,
        "t_stat_profit": t_profit,
        "se_calib_max": se_cmax,
        "design_effect_game": ((se_pg / se_naive) ** 2) if se_pg is not None and se_naive else None,
        "design_effect_date": ((se_pd / se_naive) ** 2) if se_pd is not None and se_naive else None,
    }


def pass3_structural(r: dict[str, Any]) -> bool:
    """Pre-bet structural eligibility under the pass-3 rule (no outcome fields)."""
    params = PASS3_PARAMS.get(r["sport"])
    if params is None:
        return False
    return bool(
        params["min_ask"] - 1e-12 <= r["ask"] <= params["max_ask"] + 1e-12
        and (r["ask"] - r["bid"]) <= params["max_spread"] + 1e-12
        and params["quote_min"] <= r["quote_minutes_before_start"] <= params["quote_max"]
        and r["leg_type"] in params["allowed_leg_types"]
        and r["leg_type"] != "player_yes"
        and not (r["leg_type"] == "game_total" and r["side"] == "yes")
    )


def ask_bucket(ask: float) -> str:
    if ask < 0.90:
        return "85-89"
    if ask < 0.93:
        return "90-92"
    return "93-95"


def fit_calibration_models(rows: list[dict[str, Any]]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Fit frozen per-sport calibration lookups on train only."""
    models: dict[str, Any] = {}
    for sport in CORE:
        train = [r for r in rows if r["sport"] == sport and r["split"] == "train"]
        support = {
            "n_legs": len(train),
            "n_games": len({r["game"] for r in train}),
            "n_dates": len({r["date"] for r in train}),
            "supported": (
                len(train) >= MIN_TRAIN_N
                and len({r["game"] for r in train}) >= MIN_TRAIN_GAMES
                and len({r["date"] for r in train}) >= MIN_TRAIN_DATES
            ),
            "cells": {},
        }
        if support["supported"]:
            grouped: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
            for r in train:
                grouped[(r["leg_type"], r["side"], ask_bucket(r["ask"]))].append(r)
            for key, sel in sorted(grouped.items()):
                n = len(sel)
                hits = sum(r["outcome_hit"] for r in sel)
                mean_ask_cell = sum(r["ask"] for r in sel) / n
                p_hat = (hits + CAL_SHRINK_K * mean_ask_cell) / (n + CAL_SHRINK_K)
                support["cells"]["|".join(key)] = {
                    "n": n,
                    "games": len({r["game"] for r in sel}),
                    "dates": len({r["date"] for r in sel}),
                    "hit_rate": hits / n,
                    "mean_ask": mean_ask_cell,
                    "p_hat": p_hat,
                }
        models[sport] = support

    model_rows: list[dict[str, Any]] = []
    for sport in CORE:
        model = models[sport]
        if not model["supported"]:
            continue
        cells = model["cells"]
        for split in SPLITS:
            sel = [r for r in rows if r["sport"] == sport and r["split"] == split]
            if not sel:
                continue
            for r in sel:
                key = "|".join((r["leg_type"], r["side"], ask_bucket(r["ask"])))
                cell = cells.get(key)
                if cell is None:
                    p_hat = r["ask"]
                    fallback = True
                else:
                    p_hat = cell["p_hat"]
                    fallback = False
                r["_p_hat"] = p_hat
                r["_fallback"] = fallback
                r["_edge"] = p_hat - r["ask"] - r["fee"]
            profits = [r["profit"] for r in sel]
            p_hats = [r["_p_hat"] for r in sel]
            hits = [r["outcome_hit"] for r in sel]
            brier_p = sum((r["outcome_hit"] - r["_p_hat"]) ** 2 for r in sel) / len(sel)
            brier_ask = sum((r["outcome_hit"] - r["ask"]) ** 2 for r in sel) / len(sel)
            gate0 = [r for r in sel if r["_edge"] >= 0.0]
            gate2 = [r for r in sel if r["_edge"] >= PASS3_MARGIN]
            model_rows.append(
                {
                    "sport": sport,
                    "split": split,
                    "n_all": len(sel),
                    "n_model_covered": sum(1 for r in sel if not r["_fallback"]),
                    "hit_rate": sum(hits) / len(sel),
                    "mean_p_hat": sum(p_hats) / len(sel),
                    "mean_ask": sum(r["ask"] for r in sel) / len(sel),
                    "calibration_gap_market": sum(hits) / len(sel) - sum(r["ask"] for r in sel) / len(sel),
                    "calibration_gap_model": sum(hits) / len(sel) - sum(p_hats) / len(sel),
                    "brier_model": brier_p,
                    "brier_market_ask": brier_ask,
                    "brier_skill_vs_ask": 1.0 - brier_p / brier_ask if brier_ask else None,
                    "mean_net_profit_all": sum(profits) / len(sel),
                    "t_profit_all_cluster_max": metrics(sel)["t_stat_profit"],
                    "n_gate_edge_ge_0": len(gate0),
                    "t_gate_edge_ge_0": metrics(gate0)["t_stat_profit"],
                    "n_gate_edge_ge_2pct": len(gate2),
                    "t_gate_edge_ge_2pct": metrics(gate2)["t_stat_profit"],
                }
            )
    return models, model_rows


VariantPred = Callable[[dict[str, Any]], bool]


def build_variants_for_sport(rows: list[dict[str, Any]], sport: str) -> list[tuple[str, str, VariantPred]]:
    variants: list[tuple[str, str, VariantPred]] = [
        ("ALL", "All rows in the 0.85-0.95 file", lambda r: True),
        ("EXCL_PLAYER_YES", "Exclude YES player props (K1/K2 proxy; ask<0.96 in file)",
         lambda r: r["leg_type"] != "player_yes"),
        ("ASK90", "ask >= 0.90", lambda r: r["ask"] >= 0.90),
        ("ASK92", "ask >= 0.92", lambda r: r["ask"] >= 0.92),
        ("ASK93", "ask >= 0.93", lambda r: r["ask"] >= 0.93),
        ("ASK95", "ask >= 0.95", lambda r: r["ask"] >= 0.95),
        ("NO_ONLY", "NO side only", lambda r: r["side"] == "no"),
        ("NO_ONLY_ASK90", "NO side only; ask >= 0.90", lambda r: r["side"] == "no" and r["ask"] >= 0.90),
        ("NO_ONLY_ASK92", "NO side only; ask >= 0.92", lambda r: r["side"] == "no" and r["ask"] >= 0.92),
        ("GAME_ONLY", "game_total and game_team only",
         lambda r: r["leg_type"] in ("game_total", "game_team")),
        ("GAME_ONLY_ASK90", "game_total/game_team only; ask >= 0.90",
         lambda r: r["leg_type"] in ("game_total", "game_team") and r["ask"] >= 0.90),
        ("GAME_ONLY_ASK92", "game_total/game_team only; ask >= 0.92",
         lambda r: r["leg_type"] in ("game_total", "game_team") and r["ask"] >= 0.92),
        ("PLAYER_NO_ONLY", "player_no only", lambda r: r["leg_type"] == "player_no"),
        ("PLAYER_NO_ASK90", "player_no only; ask >= 0.90",
         lambda r: r["leg_type"] == "player_no" and r["ask"] >= 0.90),
        ("TIGHT_SPREAD", "ask-bid spread <= 0.01", lambda r: r["ask"] - r["bid"] <= 0.01 + 1e-12),
        ("TIGHT_SPREAD_EXCL_PLAYER_YES", "spread <= 0.01; exclude YES player props",
         lambda r: r["ask"] - r["bid"] <= 0.01 + 1e-12 and r["leg_type"] != "player_yes"),
        ("TIGHT_SPREAD_ASK90", "spread <= 0.01; ask >= 0.90",
         lambda r: r["ask"] - r["bid"] <= 0.01 + 1e-12 and r["ask"] >= 0.90),
        ("TIGHT_SPREAD_ASK92", "spread <= 0.01; ask >= 0.92",
         lambda r: r["ask"] - r["bid"] <= 0.01 + 1e-12 and r["ask"] >= 0.92),
        ("WINDOW_10_360_ASK90", "quote 10-360 min before start; ask >= 0.90",
         lambda r: 10.0 <= r["quote_minutes_before_start"] <= 360.0 and r["ask"] >= 0.90),
        ("WINDOW_10_360_ASK90_NO_PYES", "quote 10-360; ask >= 0.90; exclude YES player props",
         lambda r: 10.0 <= r["quote_minutes_before_start"] <= 360.0 and r["ask"] >= 0.90
         and r["leg_type"] != "player_yes"),
        ("PASS3_STRUCTURAL", "Pass-3 structural gates (ask .90-.95, spread<=.02, qmin 10-360, no player_yes, no game_total YES)",
         pass3_structural),
        ("PASS3_STRUCTURAL_TIGHT", "Pass-3 structural with spread <= 0.01",
         lambda r: pass3_structural(r) and r["ask"] - r["bid"] <= 0.01 + 1e-12),
        ("PASS3_CAL_GATE_0", "Pass-3 structural + frozen train model p_hat >= ask+fee",
         lambda r: pass3_structural(r) and "_p_hat" in r and r["_edge"] >= 0.0),
        ("PASS3_CAL_GATE_2PCT", "Pass-3 structural + frozen train model p_hat >= ask+fee+0.02",
         lambda r: pass3_structural(r) and "_p_hat" in r and r["_edge"] >= PASS3_MARGIN),
    ]
    fams = sorted({r["stat_family"] for r in rows if r["sport"] == sport})
    for fam in fams:
        safe = fam.lower().replace(" ", "_")
        variants.append((
            f"FAMILY_{safe}",
            f"stat_family == {fam}",
            lambda r, fam=fam: r["stat_family"] == fam,
        ))
        variants.append((
            f"FAMILY_{safe}_ASK90",
            f"stat_family == {fam}; ask >= 0.90",
            lambda r, fam=fam: r["stat_family"] == fam and r["ask"] >= 0.90,
        ))
    return variants


LEDGER_FIELDS = [
    "sport", "variant", "description", "split", "n_legs", "n_games", "n_dates",
    "hit_rate", "mean_ask", "mean_fee", "calibration_gap", "net_profit", "brier",
    "se_profit_naive", "se_profit_game", "se_profit_date", "se_profit_max",
    "t_stat_profit", "se_calib_max", "train_eligible", "selected_train",
]


def evaluate_variants(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    ledger: list[dict[str, Any]] = []
    selection: dict[str, Any] = {}
    for sport in CORE:
        srows = [r for r in rows if r["sport"] == sport]
        variants = build_variants_for_sport(rows, sport)
        split_rows = {s: [r for r in srows if r["split"] == s] for s in SPLITS}
        results: dict[str, dict[str, dict[str, Any]]] = {}
        for vid, _desc, pred in variants:
            results[vid] = {s: metrics([r for r in split_rows[s] if pred(r)]) for s in SPLITS}
        eligible: list[tuple[str, dict[str, Any]]] = []
        for vid, _desc, _pred in variants:
            m = results[vid]["train"]
            if (
                m["n_legs"] >= MIN_TRAIN_N
                and m["n_games"] >= MIN_TRAIN_GAMES
                and m["n_dates"] >= MIN_TRAIN_DATES
                and m["calibration_gap"] is not None
                and m["calibration_gap"] >= TRAIN_MIN_GAP
                and m["net_profit"] is not None
                and m["net_profit"] > 0.0
                and m["t_stat_profit"] is not None
                and m["t_stat_profit"] >= TRAIN_MIN_T
            ):
                eligible.append((vid, m))
        winner = None
        if eligible:
            # Calibration-first: smaller training Brier, then larger train t, then id.
            eligible_sorted = sorted(
                eligible,
                key=lambda x: (x[1]["brier"], -(x[1]["t_stat_profit"] or 0.0), x[0]),
            )
            winner = eligible_sorted[0][0]
        selection[sport] = {
            "train_n": len(split_rows["train"]),
            "train_games": len({r["game"] for r in split_rows["train"]}),
            "train_dates": len({r["date"] for r in split_rows["train"]}),
            "train_eligible_variants": [vid for vid, _ in eligible],
            "selected_train_variant": winner,
            "selected_train_metrics": results[winner] if winner else None,
            "best_train_variant_by_t": None,
        }
        train_with_n = [
            (vid, results[vid]["train"]) for vid, _d, _p in variants
            if results[vid]["train"]["n_legs"] >= 30
        ]
        if train_with_n:
            b = sorted(
                train_with_n,
                key=lambda x: (-(x[1]["t_stat_profit"] if x[1]["t_stat_profit"] is not None else -1e9), x[0]),
            )[0]
            selection[sport]["best_train_variant_by_t"] = {
                "variant": b[0],
                "train": b[1],
                "test": results[b[0]]["test"],
                "holdout": results[b[0]]["holdout"],
            }
        for vid, desc, _pred in variants:
            for split in SPLITS:
                m = results[vid][split]
                ledger.append(
                    {
                        "sport": sport,
                        "variant": vid,
                        "description": desc,
                        "split": split,
                        "train_eligible": vid in selection[sport]["train_eligible_variants"],
                        "selected_train": vid == winner,
                        **m,
                    }
                )
    return ledger, selection


def write_ledger(path: Path, ledger: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=LEDGER_FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in ledger:
            writer.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in LEDGER_FIELDS})


def independence_diagnostics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for sport in CORE:
        srows = [r for r in rows if r["sport"] == sport]
        if not srows:
            out[sport] = {"present": False}
            continue
        n = len(srows)
        p = sum(r["outcome_hit"] for r in srows) / n
        game_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        player_groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        for r in srows:
            game_groups[r["game"]].append(r)
            if r["leg_type"].startswith("player_"):
                player_groups[(r["game"], r["player"])].append(r)

        def pair_corr(groups: dict[Any, list[dict[str, Any]]], all_rows: list[dict[str, Any]]) -> dict[str, Any]:
            total = len(all_rows)
            if total < 2:
                return {"n_groups": len(groups), "pairs": 0, "hit_corr": None}
            p_all = sum(r["outcome_hit"] for r in all_rows) / total
            pair_sum = 0.0
            pair_n = 0
            for g in groups.values():
                m = len(g)
                if m < 2:
                    continue
                s = sum(r["outcome_hit"] for r in g)
                pair_sum += (s * s - s) / 2.0
                pair_n += m * (m - 1) // 2
            if pair_n == 0:
                return {"n_groups": len(groups), "pairs": 0, "hit_corr": None}
            mean_pair = pair_sum / pair_n
            denom = p_all * (1.0 - p_all)
            return {
                "n_groups": len(groups),
                "pairs": pair_n,
                "p_hit": p_all,
                "mean_pair_hit": mean_pair,
                "hit_corr": (mean_pair - p_all * p_all) / denom if denom > 0 else None,
            }

        m_all = metrics(srows)
        sizes = sorted((len(v) for v in game_groups.values()), reverse=True)
        out[sport] = {
            "present": True,
            "n": n,
            "all_metrics": m_all,
            "legs_per_game_mean": n / len(game_groups),
            "legs_per_game_p95": sizes[max(0, int(len(sizes) * 0.05) - 1)] if sizes else None,
            "legs_per_game_max": sizes[0] if sizes else None,
            "game_cluster_hit": pair_corr(game_groups, srows),
            "same_player_game_hit": pair_corr(player_groups, [r for r in srows if r["leg_type"].startswith("player_")]),
            "exposure_caps": EXPOSURE_CAPS,
        }
    return out


def check_slip_independence(legs: list[dict[str, Any]], product: str) -> list[str]:
    reasons: list[str] = []
    if product == "DABBLE_SLIP":
        if len(legs) != EXPOSURE_CAPS["dabble_leg_count"]:
            reasons.append("REJECT_DABBLE_LEG_COUNT")
    per_player: dict[str, int] = Counter()
    per_game: dict[str, int] = Counter()
    per_team: dict[str, int] = Counter()
    per_sport: dict[str, int] = Counter()
    game_lines: dict[str, int] = Counter()
    seen_sides: set[tuple[str, str]] = set()
    for leg in legs:
        if not ticker_sport_ok(leg["sport"], leg["kalshi_ticker"]):
            reasons.append("REJECT_TICKER_SPORT_MISMATCH")
        if leg["sport"] not in CORE:
            reasons.append("REJECT_UNSUPPORTED_SPORT")
        if leg["date"] > DATE_CAP:
            reasons.append("REJECT_DATE_AFTER_CAP")
        if leg["leg_type"] == "player_yes" and leg["side"] != "YES *PROT":
            reasons.append("REJECT_MISSING_PROT_TAG")
        side_key = (leg["kalshi_ticker"], leg["side"])
        if side_key in seen_sides:
            reasons.append("REJECT_DUPLICATE_LEG")
        seen_sides.add(side_key)
        if leg["player"]:
            per_player[leg["player"]] += 1
            if per_player[leg["player"]] > EXPOSURE_CAPS["max_legs_per_player"]:
                reasons.append("REJECT_PLAYER_EXPOSURE_CAP")
        per_game[leg["game"]] += 1
        if per_game[leg["game"]] > EXPOSURE_CAPS["max_legs_per_game"]:
            reasons.append("REJECT_GAME_EXPOSURE_CAP")
        if leg["team"]:
            per_team[leg["team"]] += 1
            if per_team[leg["team"]] > EXPOSURE_CAPS["max_legs_per_team"]:
                reasons.append("REJECT_TEAM_EXPOSURE_CAP")
        per_sport[leg["sport"]] += 1
        if product == "DABBLE_SLIP" and per_sport[leg["sport"]] > EXPOSURE_CAPS["max_legs_per_sport_dabble16"]:
            reasons.append("REJECT_SPORT_EXPOSURE_CAP")
        if leg["leg_type"] in ("game_total", "game_team"):
            game_lines[leg["game"]] += 1
            if game_lines[leg["game"]] > EXPOSURE_CAPS["max_game_line_legs_per_game"]:
                reasons.append("REJECT_GAME_LINE_CORRELATION")
    return sorted(set(reasons))


def ladder_math(p_hat: float, ask: float, tiers: tuple[int, ...] = (100, 250, 500, 1000)) -> dict[str, Any]:
    fee = taker_fee(ask)
    out: dict[str, Any] = {
        "ask": ask, "fee": fee, "net_cost": ask + fee,
        "p_hat": p_hat, "leg_edge": p_hat - ask - fee,
        "tiers": {},
    }
    if not (0.0 < p_hat < 1.0):
        return out
    for m in tiers:
        req = 1.0 / m
        n_breakeven = math.log(req) / math.log(p_hat)
        out["tiers"][str(m)] = {
            "payout_multiplier": m,
            "required_all_hit_prob_for_breakeven": req,
            "breakeven_legs_at_p_hat": n_breakeven,
            "max_floor_legs_nonnegative_ev": math.floor(n_breakeven),
            "example_16_leg_p_all": p_hat ** 16,
            "example_16_leg_ev_at_tier_multiplier": m * (p_hat ** 16) - 1.0,
        }
    return out


def build_worked_examples(rows: list[dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for sport in CORE:
        srows = [r for r in rows if r["sport"] == sport]
        if not srows:
            p_ill = 0.90
            ask_ill = 0.92
            out[sport] = {
                "present": False,
                "note": "No historical rows; numbers are illustrative only, not measured.",
                "example_leg": None,
                "illustrative_ask": ask_ill,
                "illustrative_p_hat": p_ill,
                "ladder": ladder_math(p_ill, ask_ill),
                "dabble16": {
                    "p_all_16": p_ill ** 16,
                    "ask_product_16": ask_ill ** 16,
                    "fair_multiplier_at_p_hat": 1.0 / (p_ill ** 16),
                    "implied_multiplier_at_ask_product": 1.0 / (ask_ill ** 16),
                    "ev_per_dollar_at_ask_product_payout": (p_ill / ask_ill) ** 16 - 1.0,
                },
            }
            continue
        by_split = {s: [r for r in srows if r["split"] == s] for s in SPLITS}
        latest = "holdout" if by_split["holdout"] else ("test" if by_split["test"] else "train")
        candidates = [r for r in by_split[latest] if pass3_structural(r)]
        if candidates:
            # Deterministic representative: closest to 0.92 ask, then tightest spread, then ticker.
            example = sorted(
                candidates,
                key=lambda r: (abs(r["ask"] - 0.92), r["ask"] - r["bid"], r["kalshi_ticker"], r["side"]),
            )[0]
            structural_metrics = metrics(candidates)
            p_hat = structural_metrics["hit_rate"] if structural_metrics["n_legs"] >= 50 and structural_metrics["hit_rate"] is not None else None
        else:
            example = None
            structural_metrics = metrics([])
            p_hat = None
        if p_hat is None:
            pool = by_split[latest]
            if len(pool) >= 50:
                p_hat = sum(r["outcome_hit"] for r in pool) / len(pool)
            else:
                p_hat = 0.90
        mean_ask = structural_metrics["mean_ask"] if structural_metrics["mean_ask"] is not None else (
            sum(r["ask"] for r in by_split[latest]) / len(by_split[latest]) if by_split[latest] else 0.92
        )
        dabble_p16 = p_hat ** 16
        ask_prod16 = mean_ask ** 16
        out[sport] = {
            "present": True,
            "latest_split": latest,
            "pass3_structural_metrics": structural_metrics,
            "p_hat_example_used_for_ladder": p_hat,
            "p_hat_basis": "latest-split pass-3 structural observed hit rate" if structural_metrics["n_legs"] >= 50 else "latest-split overall observed hit rate/illustrative",
            "example_leg": (
                {
                    "date": example["date"], "sport": example["sport"], "game": example["game"],
                    "player": example["player"], "team": example["team"],
                    "stat_family": example["stat_family"], "leg_type": example["leg_type"],
                    "kalshi_ticker": example["kalshi_ticker"], "side": example["side"],
                    "bid": example["bid"], "ask": example["ask"], "fee": example["fee"],
                    "spread": example["ask"] - example["bid"],
                    "quote_minutes_before_start": example["quote_minutes_before_start"],
                    "outcome_hit": example["outcome_hit"], "profit": example["profit"],
                    "p_hat_gate": p_hat - example["ask"] - example["fee"],
                }
                if example else None
            ),
            "ladder": ladder_math(p_hat, example["ask"] if example else mean_ask),
            "dabble16": {
                "mean_ask": mean_ask,
                "p_hat": p_hat,
                "p_all_16": dabble_p16,
                "ask_product_16": ask_prod16,
                "probability_shortfall_ratio": dabble_p16 / ask_prod16 if ask_prod16 else None,
                "fair_multiplier_at_p_hat": 1.0 / dabble_p16 if dabble_p16 else None,
                "implied_multiplier_at_ask_product": 1.0 / ask_prod16 if ask_prod16 else None,
                "ev_per_dollar_at_ask_product_payout": (p_hat / mean_ask) ** 16 - 1.0 if mean_ask else None,
            },
        }
    return out


def build_walk_forward(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    policies: list[tuple[str, VariantPred]] = [
        ("ALL", lambda r: True),
        ("PASS3_STRUCTURAL", pass3_structural),
        ("PASS3_CAL_GATE_2PCT",
         lambda r: pass3_structural(r) and "_p_hat" in r and r["_edge"] >= PASS3_MARGIN),
    ]
    ledger: list[dict[str, Any]] = []
    for sport in CORE:
        srows = [r for r in rows if r["sport"] == sport]
        if not srows:
            continue
        months = sorted({r["date"][:7] for r in srows})
        for month in months:
            mrows = [r for r in srows if r["date"][:7] == month]
            for name, pred in policies:
                sel = [r for r in mrows if pred(r)]
                met = metrics(sel)
                ledger.append(
                    {
                        "sport": sport,
                        "period_month": month,
                        "policy": name,
                        "split_of_month": mrows[0]["split"],
                        "n_legs": met["n_legs"],
                        "n_games": met["n_games"],
                        "n_dates": met["n_dates"],
                        "hit_rate": met["hit_rate"],
                        "mean_ask": met["mean_ask"],
                        "calibration_gap": met["calibration_gap"],
                        "net_profit": met["net_profit"],
                        "brier": met["brier"],
                        "se_profit_max": met["se_profit_max"],
                        "t_stat_profit": met["t_stat_profit"],
                    }
                )
    return ledger


WALK_FORWARD_FIELDS = [
    "sport", "period_month", "policy", "split_of_month", "n_legs", "n_games",
    "n_dates", "hit_rate", "mean_ask", "calibration_gap", "net_profit", "brier",
    "se_profit_max", "t_stat_profit",
]


def write_csv(path: Path, fields: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in fields})


def fmt(x: Any) -> str:
    if x is None:
        return "NA"
    if isinstance(x, float):
        return f"{x:.4f}"
    return str(x)


def build_summary(
    rows: list[dict[str, Any]], qa: dict[str, Any], models: dict[str, Any],
    calibration_rows: list[dict[str, Any]], selection: dict[str, Any],
    independence: dict[str, Any], worked: dict[str, Any],
) -> dict[str, Any]:
    splits: dict[str, Any] = {}
    for sport in CORE:
        srows = [r for r in rows if r["sport"] == sport]
        sd: dict[str, Any] = {"present": bool(srows), "splits": {}}
        for split in SPLITS:
            sr = [r for r in srows if r["split"] == split]
            met = metrics(sr)
            sd["splits"][split] = {
                "n": len(sr),
                "games": len({r["game"] for r in sr}),
                "dates": len({r["date"] for r in sr}),
                "date_min": min((r["date"] for r in sr), default=None),
                "date_max": max((r["date"] for r in sr), default=None),
                "metrics": met,
                "by_ask": {
                    f"{a:.2f}": {
                        "n": len([r for r in sr if abs(r["ask"] - a) < 1e-9]),
                        "hit": (sum(r["outcome_hit"] for r in sr if abs(r["ask"] - a) < 1e-9) /
                                len([r for r in sr if abs(r["ask"] - a) < 1e-9]))
                        if [r for r in sr if abs(r["ask"] - a) < 1e-9] else None,
                    }
                    for a in (0.85, 0.86, 0.87, 0.88, 0.89, 0.90, 0.91, 0.92, 0.93, 0.94, 0.95)
                },
                "by_ask_band": {
                    label: metrics([r for r in sr if lo <= r["ask"] <= hi])
                    for label, lo, hi in (
                        ("0.85-0.89", 0.85, 0.8999999),
                        ("0.90-0.92", 0.90, 0.9299999),
                        ("0.93-0.95", 0.93, 0.95),
                    )
                },
                "by_type_side": {
                    f"{lt}|{side}": metrics(
                        [r for r in sr if r["leg_type"] == lt and r["side"] == side]
                    )
                    for lt in ("player_yes", "player_no", "game_total", "game_team")
                    for side in ("yes", "no")
                },
                "by_family": {
                    fam: metrics([r for r in sr if r["stat_family"] == fam])
                    for fam in sorted({r["stat_family"] for r in sr})
                },
                "by_qmin": {
                    label: metrics([r for r in sr if lo <= r["quote_minutes_before_start"] <= hi])
                    for label, lo, hi in (
                        ("0-10", 0, 10), ("10-30", 10, 30), ("30-90", 30, 90),
                        ("90-360", 90, 360), (">360", 360, 1e9),
                    )
                },
                "by_spread": {
                    label: metrics([r for r in sr if lo <= r["ask"] - r["bid"] < hi])
                    for label, lo, hi in (
                        ("<=0.01", -1, 0.0100001), ("0.02", 0.0100001, 0.0200001),
                        (">0.02", 0.0200001, 1),
                    )
                },
                "pass3_structural": metrics([r for r in sr if pass3_structural(r)]),
            }
        sd["independence"] = independence.get(sport, {})
        sd["selection"] = selection.get(sport, {})
        sd["calibration_model_support"] = models.get(sport, {})
        sd["worked_example"] = worked.get(sport, {})
        splits[sport] = sd
    return {
        "dataset": {
            "sha256_expected": EXPECTED_SHA,
            "sha256_ok": True,
        },
        "qa": qa,
        "split_definitions": {
            "train": "date <= 2026-09-30",
            "test": "2026-10-01..2026-11-30",
            "holdout": "2026-12-01..2026-12-26",
            "cap": DATE_CAP,
        },
        "train_selection_gate": {
            "min_train_legs": MIN_TRAIN_N,
            "min_train_games": MIN_TRAIN_GAMES,
            "min_train_dates": MIN_TRAIN_DATES,
            "min_train_calibration_gap": TRAIN_MIN_GAP,
            "train_min_cluster_t": TRAIN_MIN_T,
            "forward_promotion_t": FORWARD_PROMOTION_T,
        },
        "calibration_model": {
            "method": "p_hat=(train_hits + k*mean_train_ask_cell)/(train_n+k), k=20; cell=leg_type|side|ask_bucket; frozen from train; unseen cell p_hat=ask",
            "ledger": calibration_rows,
        },
        "pass3_params": PASS3_PARAMS,
        "exposure_caps": EXPOSURE_CAPS,
        "sports": splits,
    }


def main() -> None:
    path, source = find_dataset()
    digest = sha256_file(path)
    if source == "full_verified" and digest != EXPECTED_SHA:
        raise SystemExit(f"sha mismatch: {digest}")
    rows, qa = parse_rows(path)
    models, calibration_rows = fit_calibration_models(rows)
    ledger, selection = evaluate_variants(rows)
    independence = independence_diagnostics(rows)
    worked = build_worked_examples(rows)
    walk_forward = build_walk_forward(rows)
    out_dir = Path(__file__).resolve().parent
    write_ledger(out_dir / "variant_ledger.csv", ledger)
    write_csv(
        out_dir / "calibration_model_ledger.csv",
        [
            "sport", "split", "n_all", "n_model_covered", "hit_rate", "mean_p_hat",
            "mean_ask", "calibration_gap_market", "calibration_gap_model",
            "brier_model", "brier_market_ask", "brier_skill_vs_ask",
            "mean_net_profit_all", "t_profit_all_cluster_max",
            "n_gate_edge_ge_0", "t_gate_edge_ge_0",
            "n_gate_edge_ge_2pct", "t_gate_edge_ge_2pct",
        ],
        calibration_rows,
    )
    write_csv(out_dir / "walk_forward_ledger.csv", WALK_FORWARD_FIELDS, walk_forward)
    (out_dir / "shadow_schema.json").write_text(
        json.dumps(SHADOW_SCHEMA, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    summary = build_summary(rows, qa, models, calibration_rows, selection, independence, worked)
    summary["dataset"].update({"path": str(path), "source": source, "sha256": digest})
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )

    print("DATASET", path)
    print("SOURCE", source, "SHA_OK", digest == EXPECTED_SHA, digest)
    print("QA", json.dumps(qa, sort_keys=True))
    print("SPLIT_COUNTS")
    for sport in CORE:
        srows = [r for r in rows if r["sport"] == sport]
        line = [sport]
        for split in SPLITS:
            sr = [r for r in srows if r["split"] == split]
            line.append(
                f"{split}:n={len(sr)},games={len({r['game'] for r in sr})},"
                f"dates={len({r['date'] for r in sr})}"
            )
        print(" ".join(line))
    print("TRAIN_SELECTION")
    for sport in CORE:
        s = selection[sport]
        print(
            sport,
            "train_n", s["train_n"], "train_games", s["train_games"],
            "train_dates", s["train_dates"],
            "eligible", s["train_eligible_variants"],
            "selected", s["selected_train_variant"],
        )
        if s.get("selected_train_metrics"):
            for split in SPLITS:
                m = s["selected_train_metrics"][split]
                if m["n_legs"]:
                    print(
                        "  selected", split, "n", m["n_legs"], "games", m["n_games"],
                        "dates", m["n_dates"], "hit", fmt(m["hit_rate"]),
                        "ask", fmt(m["mean_ask"]), "gap", fmt(m["calibration_gap"]),
                        "profit", fmt(m["net_profit"]), "brier", fmt(m["brier"]),
                        "t", fmt(m["t_stat_profit"]),
                    )
        if s.get("best_train_variant_by_t"):
            b = s["best_train_variant_by_t"]
            print(
                "  best_train_by_t", b["variant"],
                "train", fmt(b["train"]["net_profit"]), fmt(b["train"]["t_stat_profit"]),
                "n", b["train"]["n_legs"],
                "test", fmt(b["test"]["net_profit"]), fmt(b["test"]["t_stat_profit"]),
                "n", b["test"]["n_legs"],
                "holdout", fmt(b["holdout"]["net_profit"]), fmt(b["holdout"]["t_stat_profit"]),
                "n", b["holdout"]["n_legs"],
            )
    print("OVERALL_BY_SPORT_SPLIT")
    for sport in CORE:
        for split in SPLITS:
            m = summary["sports"][sport]["splits"][split]["metrics"]
            if m["n_legs"]:
                print(
                    sport, split, "n", m["n_legs"], "hit", fmt(m["hit_rate"]),
                    "ask", fmt(m["mean_ask"]), "gap", fmt(m["calibration_gap"]),
                    "profit", fmt(m["net_profit"]), "brier", fmt(m["brier"]),
                    "se_max", fmt(m["se_profit_max"]), "t", fmt(m["t_stat_profit"]),
                    "deff_game", fmt(m["design_effect_game"]),
                )
    print("PASS3_STRUCTURAL_BY_SPLIT")
    for sport in CORE:
        for split in SPLITS:
            m = summary["sports"][sport]["splits"][split]["pass3_structural"]
            if m["n_legs"]:
                print(
                    sport, split, "n", m["n_legs"], "games", m["n_games"], "dates", m["n_dates"],
                    "hit", fmt(m["hit_rate"]), "ask", fmt(m["mean_ask"]),
                    "gap", fmt(m["calibration_gap"]), "profit", fmt(m["net_profit"]),
                    "t", fmt(m["t_stat_profit"]),
                )
    print("ASK_BANDS")
    for sport in CORE:
        for split in SPLITS:
            bands = summary["sports"][sport]["splits"][split]["by_ask_band"]
            if not bands["0.85-0.89"]["n_legs"] and not bands["0.90-0.92"]["n_legs"] and not bands["0.93-0.95"]["n_legs"]:
                continue
            parts = []
            for label, m in bands.items():
                if m["n_legs"]:
                    parts.append(
                        f"{label}:n={m['n_legs']},hit={m['hit_rate']:.3f},ask={m['mean_ask']:.3f},"
                        f"gap={m['calibration_gap']:+.3f},p={m['net_profit']:+.3f},t={fmt(m['t_stat_profit'])}"
                    )
            print(sport, split, " | ".join(parts))
    print("CALIBRATION_MODEL")
    for row in calibration_rows:
        print(
            row["sport"], row["split"], "n", row["n_all"],
            "hit", fmt(row["hit_rate"]), "p_hat", fmt(row["mean_p_hat"]),
            "ask", fmt(row["mean_ask"]), "gap_p", fmt(row["calibration_gap_model"]),
            "brier_p", fmt(row["brier_model"]), "brier_ask", fmt(row["brier_market_ask"]),
            "skill", fmt(row["brier_skill_vs_ask"]),
            "gate2_n", row["n_gate_edge_ge_2pct"], "gate2_t", fmt(row["t_gate_edge_ge_2pct"]),
        )
    print("INDEPENDENCE")
    for sport in CORE:
        x = independence.get(sport, {})
        if not x.get("present"):
            continue
        print(
            sport,
            "all_n", x["n"],
            "legs/game_mean", fmt(x["legs_per_game_mean"]),
            "max", x["legs_per_game_max"],
            "game_corr", fmt(x["game_cluster_hit"].get("hit_corr")),
            "same_player_corr", fmt(x["same_player_game_hit"].get("hit_corr")),
            "deff_game", fmt(x["all_metrics"]["design_effect_game"]),
        )
    print("WORKED_EXAMPLES")
    for sport in CORE:
        w = worked[sport]
        if not w.get("present"):
            print(sport, "NO_DATA illustrative_p", w["illustrative_p_hat"],
                  "ladder_max_floor", {k: v["max_floor_legs_nonnegative_ev"] for k, v in w["ladder"]["tiers"].items()})
            continue
        e = w.get("example_leg")
        print(
            sport, "latest", w["latest_split"], "p_hat", fmt(w["p_hat_example_used_for_ladder"]),
            "p3_n", w["pass3_structural_metrics"]["n_legs"],
            "p3_hit", fmt(w["pass3_structural_metrics"]["hit_rate"]),
            "p3_gap", fmt(w["pass3_structural_metrics"]["calibration_gap"]),
            "example", (e["kalshi_ticker"] if e else None),
            "ask", fmt(e["ask"] if e else None), "fee", fmt(e["fee"] if e else None),
            "ladder_max_floor", {k: v["max_floor_legs_nonnegative_ev"] for k, v in w["ladder"]["tiers"].items()},
            "dabble16_p", fmt(w["dabble16"]["p_all_16"]),
            "dabble16_askprod", fmt(w["dabble16"]["ask_product_16"]),
            "ev_per_dollar", fmt(w["dabble16"]["ev_per_dollar_at_ask_product_payout"]),
        )
    print("EXAMPLE_ROWS")
    for sport in CORE:
        w = worked[sport]
        e = w.get("example_leg")
        if e:
            print(sport, json.dumps(e, sort_keys=True))
    print("WROTE", out_dir / "variant_ledger.csv", "rows", len(ledger))
    print("WROTE", out_dir / "calibration_model_ledger.csv", "rows", len(calibration_rows))
    print("WROTE", out_dir / "walk_forward_ledger.csv", "rows", len(walk_forward))
    print("WROTE", out_dir / "shadow_schema.json")
    print("WROTE", out_dir / "summary.json")


if __name__ == "__main__":
    main()

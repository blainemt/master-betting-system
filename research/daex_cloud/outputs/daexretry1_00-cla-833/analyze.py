#!/usr/bin/env python3
"""CLA-833 pass-3 failure-mode/postmortem review following CLA-801.

Research only, stdlib only, no live path. Reads the SHA-256-verified local
graded-leg file. Train <= 2026-09-30; test 2026-10-01..2026-11-30; holdout
2026-12-01..2026-12-26. Select rules on train only. Entry=ask; fee per
contract = 0.07*P*(1-P) dollars (never x100); profit = outcome_hit - ask - fee.
Game/date-clustered SEs; larger reported. Core 6 sports processed separately.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from typing import Any, Callable

EXPECTED_SHA = "1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28"
DATASET_NAME = "kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz"
CORE = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
SPLITS = ("train", "test", "holdout")
DATE_CAP = "2026-12-26"
FEE_RATE = 0.07
TOKEN = {"NBA": "NBA", "NFL": "NFL", "NHL": "NHL", "NCAAB": "NCAAM", "NCAAF": "NCAAF", "MLB": "MLB"}
MIN_TRAIN_N = 200
MIN_TRAIN_GAMES = 50
MIN_TRAIN_DATES = 5
TRAIN_MIN_GAP = 0.010
TRAIN_MIN_T = 1.0
FORWARD_T = 3.0
FLOOR_DEFAULT = 0.90
MAX_ASK = 0.95
WIDTH_PLACER_CAP = 0.08
WIDTH_PROT_CAP = 0.04
EARLY_BUILD_MIN = 480.0
T20_MIN = 20.0
SHARP_STALE_MIN = 40.0
QUOTE_STALE_MIN = 20.0
DABBLE_LEGS = 16
LADDER_TIERS = (50, 100, 250, 500, 1000)

PASS3 = {
    "NBA": {
        "rule": "CLA-801 v4.1 gate (F=.90, width<=8c, qmin>=20) + provisional sport thresholds; no train rows",
        "min_ask": 0.90, "max_ask": 0.95, "max_spread": 0.08, "quote_min": 20.0,
        "allowed": ["game_total NO", "game_team Spread/ML NO", "game_total/team YES"],
        "vetoes": ["player_yes without exact *PROT or ask<0.96", "player_no ceiling (B_PLAYER_NO_CEILING)",
                   "NCAAB live block", "in-play/<20min (B_INGAME/T20)", "width>8c", "early >8h requires S2 re-gate",
                   "reuse ask move >=2c", ">3 copies/ticker/slate", "same-player duplicate legs"],
        "status": "NO_TRAIN_ROWS_PROVISIONAL",
    },
    "NFL": {
        "rule": "CLA-801 v4.1 gate + provisional sport thresholds; train 7 games/2 dates",
        "min_ask": 0.90, "max_ask": 0.95, "max_spread": 0.08, "quote_min": 20.0,
        "allowed": ["game_total NO", "game_team Spread/ML NO", "game_total/team YES"],
        "vetoes": ["player_yes without exact *PROT or ask<0.96", "player_no ceiling", "in-play/<20min",
                   "width>8c", "early >8h requires S2 re-gate", "reuse >=2c", ">3 copies/ticker/slate"],
        "status": "TRAIN_SUPPORT_INSUFFICIENT_PROVISIONAL",
    },
    "NHL": {
        "rule": "CLA-801 v4.1 gate + provisional sport thresholds; no train rows; NHL goalies hold",
        "min_ask": 0.90, "max_ask": 0.95, "max_spread": 0.08, "quote_min": 20.0,
        "allowed": ["game_total NO", "game_team Spread/ML NO", "game_total/team YES"],
        "vetoes": ["player_yes without exact *PROT or ask<0.96", "player_no ceiling", "in-play/<20min",
                   "width>8c", "early >8h S2 re-gate", "goalies unconfirmed (NHL hold)", "reuse >=2c", ">3 copies/ticker/slate"],
        "status": "NO_TRAIN_ROWS_PROVISIONAL",
    },
    "NCAAB": {
        "rule": "train-selected rule (see selected_train); CLA-801 live NCAAB block remains; shadow only",
        "min_ask": 0.90, "max_ask": 0.95, "max_spread": 0.02, "quote_min": 20.0,
        "allowed": ["selected variant classes"],
        "vetoes": ["NCAAB live block per CLA-801 B_NONCORE_OR_NCAAB", "player props absent",
                   "in-play/<20min", "width>4c/2c per selected", "reuse >=2c", ">3 copies/ticker/slate"],
        "status": "TRAIN_SELECTED_SHADOW_ONLY",
    },
    "NCAAF": {
        "rule": "train-selected rule (see selected_train); shadow only; no holdout",
        "min_ask": 0.90, "max_ask": 0.95, "max_spread": 0.08, "quote_min": 20.0,
        "allowed": ["selected variant classes"],
        "vetoes": ["player props absent", "in-play/<20min", "width>8c", "early >8h S2 re-gate",
                   "reuse >=2c", ">3 copies/ticker/slate", "selected class vetoes"],
        "status": "TRAIN_SELECTED_TEST_FAILED_NO_HOLDOUT_SHADOW_ONLY",
    },
    "MLB": {
        "rule": "no rows; default guards only",
        "min_ask": 0.90, "max_ask": 0.95, "max_spread": 0.08, "quote_min": 20.0,
        "allowed": [],
        "vetoes": ["all MLB until forward data", "player_yes without exact *PROT or ask<0.96"],
        "status": "NO_DATA",
    },
}

EXPOSURE = {
    "max_copies_per_ticker_per_slate": 3,
    "R3_one_prop_per_player": 1,
    "max_legs_same_game_per_ticket": 1,
    "dabble_exact_legs": 16,
    "dabble_max_legs_per_sport": 8,
    "dabble_min_sports": 3,
    "kalshi_max_stake_per_ticket_dollars": 25.0,
    "kalshi_max_stake_per_slate_dollars": 250.0,
    "dabble_max_stake_per_slip_dollars": 25.0,
    "dabble_max_slips_per_slate": 4,
    "dabble_max_stake_per_slate_dollars": 100.0,
    "max_aggregate_same_player_dollars_per_slate": 50.0,
    "max_aggregate_same_game_dollars_per_slate": 75.0,
    "auto_cashout": False,
    "protected_picks_required": True,
}

SHADOW_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "CLA-833 cla801gate.postmortem.v1 pre-bet gate and postmortem shadow log",
    "type": "object",
    "required": ["schema", "logged_at_utc", "ticket_id", "product", "sport", "date",
                 "protected_picks_enabled", "auto_cashout_enabled", "stake_dollars",
                 "status", "legs"],
    "properties": {
        "schema": {"const": "cla801gate.postmortem.v1"},
        "logged_at_utc": {"type": "string"},
        "ticket_id": {"type": "string"},
        "product": {"enum": ["KALSHI_PROTECTED_COMBO", "DABBLE_SLIP", "SHADOW_LEG"]},
        "ladder_tier": {"enum": ["50x", "100x", "250x", "500x", "1000x", None]},
        "sport": {"enum": list(CORE)},
        "date": {"type": "string"},
        "protected_picks_enabled": {"const": True},
        "auto_cashout_enabled": {"const": False},
        "stake_dollars": {"type": "number", "exclusiveMinimum": 0},
        "status": {"enum": ["PASS", "BLOCK", "HOLD_REQUOTE", "DEMOTE", "RUNG_INFEASIBLE", "DABBLE16_SHORT"]},
        "block_codes": {"type": "array", "items": {"type": "string"}},
        "hold_codes": {"type": "array", "items": {"type": "string"}},
        "flag_codes": {"type": "array", "items": {"type": "string"}},
        "legs": {
            "type": "array", "minItems": 1,
            "items": {
                "type": "object",
                "required": ["leg_id", "sport", "date", "game", "player", "team", "stat_family",
                             "leg_type", "kalshi_ticker", "side", "bid", "ask", "fee", "width",
                             "quote_minutes_before_start", "stake_dollars", "verdict", "block_codes",
                             "hold_codes"],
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
                    "ask": {"type": "number"},
                    "fee": {"type": "number"},
                    "width": {"type": "number"},
                    "quote_minutes_before_start": {"type": "number"},
                    "quote_age_min": {"type": ["number", "null"]},
                    "sharp_age_min": {"type": ["number", "null"]},
                    "copy_rank": {"type": ["integer", "null"]},
                    "ask_first": {"type": ["number", "null"]},
                    "injury_status": {"type": ["string", "null"]},
                    "injury_status_at_build": {"type": ["string", "null"]},
                    "p_hat": {"type": ["number", "null"]},
                    "p_leg": {"type": ["number", "null"]},
                    "stake_dollars": {"type": "number", "exclusiveMinimum": 0},
                    "verdict": {"enum": ["ELIGIBLE", "DEMOTE", "HOLD_REQUOTE", "BLOCK"]},
                    "block_codes": {"type": "array", "items": {"type": "string"}},
                    "hold_codes": {"type": "array", "items": {"type": "string"}},
                    "flag_codes": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
        "postmortem": {
            "type": "object",
            "description": "Settlement writes this later; pre-bet code never reads outcomes.",
            "properties": {
                "outcome_hit": {"enum": [0, 1]},
                "ticket_hit": {"enum": [0, 1]},
                "held_win": {"type": ["boolean", "null"]},
                "realized_result": {"enum": ["settled_win", "settled_loss", "cash_out", None]},
                "settled_at_utc": {"type": "string"},
                "missed_legs": {"type": "array", "items": {"type": "string"}},
                "passed_winners": {"type": "array", "items": {"type": "string"}},
                "failure_mode": {"type": ["string", "null"]},
            },
        },
    },
}


def find_dataset() -> tuple[Path, str]:
    out = Path(__file__).resolve().parent
    worktree = out.parents[1]
    project = worktree.parents[1]
    cands = [
        worktree / "data" / "kalshi_legs" / DATASET_NAME,
        worktree / "inbox" / DATASET_NAME,
        project / "data" / "kalshi_legs" / DATASET_NAME,
        project / "inbox" / DATASET_NAME,
    ]
    cands += sorted(project.glob("outputs/*/data/" + DATASET_NAME))
    cands += sorted(project.glob(".daex/worktrees/*/data/kalshi_legs/" + DATASET_NAME))
    cands += sorted(project.glob(".daex/worktrees/*/inbox/" + DATASET_NAME))
    for p in cands:
        if p.is_file() and sha256_file(p) == EXPECTED_SHA:
            return p, "full_verified"
    fb = sorted(project.glob("outputs/daex247_*/fallback.csv"))
    if fb:
        return fb[-1], "fallback_saved"
    raise FileNotFoundError("verified dataset and fallback.csv not found")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def split_of(d: str) -> str:
    if d <= "2026-09-30":
        return "train"
    if d <= "2026-11-30":
        return "test"
    if d <= DATE_CAP:
        return "holdout"
    return "excluded_after_cap"


def taker_fee(ask: float) -> float:
    return FEE_RATE * ask * (1.0 - ask)


def net_profit(hit: int, ask: float) -> float:
    return hit - ask - taker_fee(ask)


def ticker_prefix(t: str) -> str:
    return t.strip().upper().split("-", 1)[0]


def ticker_sport_ok(sport: str, ticker: str, prefix_sports: dict[str, set[str]] | None = None) -> bool:
    tok = TOKEN.get(sport)
    if tok is None:
        return False
    p = ticker_prefix(ticker)
    if not p or tok not in p:
        return False
    if prefix_sports is not None and len(prefix_sports.get(p, set())) > 1:
        return False
    return True


def leg_class(r: dict[str, Any]) -> str:
    lt, side, fam = r["leg_type"], r["side"], r["stat_family"]
    if lt == "player_yes":
        return "protected_star_floor_yes"
    if lt == "player_no":
        return "player_no_ceiling"
    if lt == "game_total" and side == "no":
        return "tail_total_no_booster"
    if lt == "game_total" and side == "yes":
        return "total_floor_yes"
    if lt == "game_team" and fam == "Spread" and side == "no":
        return "alt_spread_no_booster"
    if lt == "game_team" and fam == "Spread" and side == "yes":
        return "spread_yes"
    if lt == "game_team" and side == "no":
        return "moneyline_no_booster"
    if lt == "game_team" and side == "yes":
        return "moneyline_yes"
    return f"{lt}|{fam}|{side}"


def is_g0(r: dict[str, Any]) -> bool:
    """CLA-801 v4.1-style game-line gate ceiling in this 0.85-0.95 file."""
    return (
        r["leg_type"] in ("game_total", "game_team")
        and FLOOR_DEFAULT - 1e-12 <= r["ask"] <= MAX_ASK + 1e-12
        and (r["ask"] - r["bid"]) <= WIDTH_PLACER_CAP + 1e-12
        and r["quote_minutes_before_start"] >= T20_MIN
    )


def exclusion_reason(r: dict[str, Any]) -> str:
    if is_g0(r):
        return "G0_INCLUDED"
    if r["leg_type"] == "player_yes":
        return "PROTECTED_STAR_FLOOR_YES_NO_PROT_TAG_OR_ASK_LT_96"
    if r["leg_type"] == "player_no":
        return "PLAYER_NO_CEILING_BLOCKED_BY_CLA801"
    if r["leg_type"] in ("game_total", "game_team"):
        if r["ask"] < FLOOR_DEFAULT:
            return "GAME_LINE_ASK_BELOW_0.90"
        if (r["ask"] - r["bid"]) > WIDTH_PLACER_CAP + 1e-12:
            return "GAME_LINE_WIDTH_ABOVE_0.08"
        if r["quote_minutes_before_start"] < T20_MIN:
            return "GAME_LINE_IN_PLAY_OR_T20"
    return "OTHER_EXCLUSION"


# --- CLA-801 v4.1 pure gate components (rebuilt independently) ---
def normalize_injury_status(status: Any) -> str:
    if status is None:
        return "CLEAR"
    s = str(status).strip().lower()
    if s in ("", "not listed", "active"):
        return "CLEAR"
    return s


def price_gate(ask: float, bid: float, floor: float = FLOOR_DEFAULT,
               kind: str = "game_total", side: str = "no", has_prot: bool = True) -> dict[str, Any]:
    width = ask - bid
    mid = (ask + bid) / 2.0
    blocks: list[str] = []
    holds: list[str] = []
    if ask > 0.9901:
        blocks.append("B_ASK_GT99")
    if width > WIDTH_PLACER_CAP + 0.0001:
        blocks.append("B_WIDE_GT8C")
    if ask < floor - 0.0001:
        blocks.append("B_ASK_BELOW_FLOOR")
    if kind == "player_yes":
        if not has_prot:
            blocks.append("B_YES_PROP_NOT_PROT")
        if ask < 0.9599 or width > WIDTH_PROT_CAP + 0.0001:
            blocks.append("B_PROT_YES_LT96_OR_GT4C")
    if kind == "player_no":
        blocks.append("B_PLAYER_NO_CEILING")
    if blocks:
        verdict = "BLOCK"
    elif mid < floor - 0.0001:
        verdict = "DEMOTE"
    else:
        verdict = "ELIGIBLE"
    return {"verdict": verdict, "block": blocks, "hold": holds, "flag": [],
            "width": width, "mid": mid}


def prot_width_requote(ask: float, width: float) -> bool:
    """CLA-801 shadow H_PROT_WIDTH_REQUOTE condition."""
    return 0.96 - 1e-9 <= ask <= 0.99 + 1e-9 and WIDTH_PROT_CAP + 1e-9 < width <= WIDTH_PLACER_CAP + 1e-9


def quote_stale(quote_age_min: float | None, stage: str) -> bool:
    return stage == "place" and (quote_age_min is None or quote_age_min > QUOTE_STALE_MIN)


def sharp_stale(sharp_age_min: float | None) -> bool:
    return sharp_age_min is None or sharp_age_min > SHARP_STALE_MIN


def early_build_requires_regate(hours_to_start: float) -> bool:
    return hours_to_start > 8.0


def injury_hold(status: Any, status_at_build: Any = None, stage: str = "build") -> list[str]:
    holds: list[str] = []
    norm = normalize_injury_status(status)
    if norm != "CLEAR":
        holds.append("H_INJURY_LISTED")
    if stage == "place":
        if normalize_injury_status(status_at_build) != norm:
            holds.append("H_INJURY_CHANGED")
    return holds


def rung_check(posted: float | None, fair: float | None, target: float | None) -> dict[str, Any]:
    if target is None:
        return {"feasible": False, "code": "RUNG_INFEASIBLE"}
    if posted is None or posted < target:
        return {"feasible": False, "code": "RUNG_INFEASIBLE"}
    return {"feasible": True, "code": None}


def poisson_binomial_probs(p_hits: list[float]) -> list[float]:
    """Probability distribution of number of misses; index k = P(k misses)."""
    probs = [1.0]
    for p in p_hits:
        q = 1.0 - p
        new = [0.0] * (len(probs) + 1)
        for k, val in enumerate(probs):
            new[k] += val * p
            new[k + 1] += val * q
        probs = new
    return probs


def passes_train_gate(m: dict[str, Any]) -> bool:
    return bool(
        m["n_legs"] >= MIN_TRAIN_N and m["n_games"] >= MIN_TRAIN_GAMES
        and m["n_dates"] >= MIN_TRAIN_DATES and m["calibration_gap"] is not None
        and m["calibration_gap"] >= TRAIN_MIN_GAP and m["net_profit"] is not None
        and m["net_profit"] > 0 and m["t_stat_profit"] is not None
        and m["t_stat_profit"] >= TRAIN_MIN_T
    )


def parse_rows(path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", newline="") as f:
        raw_rows = list(csv.DictReader(f))
    required = {
        "date", "sport", "game", "player", "team", "stat_family", "leg_type",
        "kalshi_ticker", "side", "bid", "ask", "quote_minutes_before_start", "outcome_hit",
    }
    missing = required - set(raw_rows[0].keys() if raw_rows else [])
    if missing:
        raise ValueError("missing required columns: " + ", ".join(sorted(missing)))
    prefix_sports: dict[str, set[str]] = defaultdict(set)
    for raw in raw_rows:
        prefix_sports[ticker_prefix(raw.get("kalshi_ticker", ""))].add(raw.get("sport", "").strip().upper())
    qa: dict[str, Any] = {
        "raw_rows": len(raw_rows), "unsupported_sport_rows": 0, "after_date_cap_rows": 0,
        "ticker_sport_mismatch_rows": 0,
        "ticker_prefix_conflicts": {p: sorted(v) for p, v in prefix_sports.items() if len(v) > 1},
        "bad_numeric_or_outcome_rows": 0, "bad_ask_rows": 0, "duplicate_quote_rows": 0,
        "protected_tag_present_rows": 0, "prot_substring_rows": 0,
        "prefix_sports": {p: sorted(v) for p, v in sorted(prefix_sports.items())},
        "prefix_counts": dict(sorted(Counter(ticker_prefix(r.get("kalshi_ticker", "")) for r in raw_rows).items())),
    }
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, str, str]] = set()
    for raw in raw_rows:
        sport = raw.get("sport", "").strip().upper()
        ticker = raw.get("kalshi_ticker", "").strip()
        side_raw = raw.get("side", "").strip().upper()
        if "PROT" in ticker.upper():
            qa["prot_substring_rows"] += 1
        if "*PROT" in ticker.upper() or "*PROT" in side_raw or side_raw.endswith("PROT"):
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
            ask = float(raw["ask"])
            bid = float(raw["bid"])
            qmin = float(raw["quote_minutes_before_start"])
            hit = int(raw["outcome_hit"])
        except (TypeError, ValueError):
            qa["bad_numeric_or_outcome_rows"] += 1
            continue
        if hit not in (0, 1):
            qa["bad_numeric_or_outcome_rows"] += 1
            continue
        if not (0.85 - 1e-12 <= ask <= 0.95 + 1e-12):
            qa["bad_ask_rows"] += 1
            continue
        key = (date_s, sport, raw.get("game", ""), ticker, raw.get("side", "").strip().lower())
        if key in seen:
            qa["duplicate_quote_rows"] += 1
            continue
        seen.add(key)
        fee = taker_fee(ask)
        row = {
            "row_id": len(rows), "date": date_s, "sport": sport,
            "game": raw.get("game", "").strip(), "player": raw.get("player", "").strip(),
            "team": raw.get("team", "").strip(), "stat_family": raw.get("stat_family", "").strip(),
            "leg_type": raw.get("leg_type", "").strip(), "kalshi_ticker": ticker,
            "side": raw.get("side", "").strip().lower(), "bid": bid, "ask": ask,
            "quote_minutes_before_start": qmin, "outcome_hit": hit,
            "split": split_of(date_s), "fee": fee, "profit": net_profit(hit, ask),
            "calib": hit - ask, "mid": (bid + ask) / 2.0, "spread": ask - bid,
        }
        row["leg_class"] = leg_class(row)
        row["g0"] = is_g0(row)
        row["exclusion_reason"] = exclusion_reason(row)
        rows.append(row)
    qa["kept_rows"] = len(rows)
    qa["excluded_rows"] = len(raw_rows) - len(rows)
    qa["sport_counts"] = dict(sorted(Counter(r["sport"] for r in rows).items()))
    return rows, qa


def cluster_se(vals: list[float], keys: list[str]) -> float | None:
    n = len(vals)
    if n <= 1:
        return None
    groups: dict[str, list[float]] = defaultdict(list)
    for v, k in zip(vals, keys):
        groups[k].append(v)
    g = len(groups)
    if g <= 1:
        return None
    mu = sum(vals) / n
    acc = sum((sum(vs) - len(vs) * mu) ** 2 for vs in groups.values())
    var = (g / (g - 1.0)) * acc / (n * n)
    return math.sqrt(var)


def metrics(sel: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(sel)
    if n == 0:
        return {
            "n_legs": 0, "n_games": 0, "n_dates": 0, "hit_rate": None, "mean_ask": None,
            "mean_fee": None, "calibration_gap": None, "net_profit": None, "brier": None,
            "se_profit_game": None, "se_profit_date": None, "se_profit_max": None,
            "t_stat_profit": None, "misses": 0, "winners": 0, "excess_misses_vs_ask": None,
        }
    profits = [r["profit"] for r in sel]
    asks = [r["ask"] for r in sel]
    hits = [r["outcome_hit"] for r in sel]
    se_g = cluster_se(profits, [r["game"] for r in sel])
    se_d = cluster_se(profits, [r["date"] for r in sel])
    cands = [x for x in (se_g, se_d) if x is not None]
    se_max = max(cands) if cands else None
    mean_p = sum(profits) / n
    misses = sum(1 for h in hits if h == 0)
    return {
        "n_legs": n, "n_games": len({r["game"] for r in sel}),
        "n_dates": len({r["date"] for r in sel}), "hit_rate": sum(hits) / n,
        "mean_ask": sum(asks) / n, "mean_fee": sum(r["fee"] for r in sel) / n,
        "calibration_gap": sum(r["calib"] for r in sel) / n,
        "net_profit": mean_p,
        "brier": sum((r["outcome_hit"] - r["ask"]) ** 2 for r in sel) / n,
        "se_profit_game": se_g, "se_profit_date": se_d, "se_profit_max": se_max,
        "t_stat_profit": mean_p / se_max if se_max and se_max > 0 else None,
        "misses": misses, "winners": sum(hits),
        "excess_misses_vs_ask": misses - sum(1.0 - a for a in asks),
    }


def build_leg_variants() -> list[tuple[str, str, Callable[[dict[str, Any]], bool]]]:
    def prop_ok(r, cls, width_cap=0.08):
        return (r["leg_class"] == cls and 0.90 - 1e-12 <= r["ask"] <= 0.95 + 1e-12
                and (r["ask"] - r["bid"]) <= width_cap + 1e-12
                and r["quote_minutes_before_start"] >= T20_MIN)

    return [
        ("G0", "CLA-801 v4.1 game-line gate ceiling: ask .90-.95, width<=.08, qmin>=20; player props excluded", is_g0),
        ("G_WIDTH_4C", "G0 + width <= 0.04 (CLA-801 *PROT 4c width proxy)", lambda r: is_g0(r) and r["spread"] <= 0.04 + 1e-12),
        ("G_WIDTH_2C", "G0 + width <= 0.02", lambda r: is_g0(r) and r["spread"] <= 0.02 + 1e-12),
        ("G_WIDTH_1C", "G0 + width <= 0.01", lambda r: is_g0(r) and r["spread"] <= 0.01 + 1e-12),
        ("G_LEAD_LE_480", "G0 + quote lead <= 480 min (S2 early-build proxy)", lambda r: is_g0(r) and r["quote_minutes_before_start"] <= EARLY_BUILD_MIN + 1e-12),
        ("G_LEAD_20_180", "G0 + quote 20-180 min before start", lambda r: is_g0(r) and 20.0 <= r["quote_minutes_before_start"] <= 180.0),
        ("G_ASK_GE_93", "G0 + ask >= 0.93", lambda r: is_g0(r) and r["ask"] >= 0.93 - 1e-12),
        ("G_ASK_LE_93", "G0 + ask <= 0.93", lambda r: is_g0(r) and r["ask"] <= 0.93 + 1e-12),
        ("G_NO_ONLY", "G0 + NO boosters only (drop right-tail YES)", lambda r: is_g0(r) and r["side"] == "no"),
        ("G_NO_WIDTH4", "G0 + NO only + width<=0.04", lambda r: is_g0(r) and r["side"] == "no" and r["spread"] <= 0.04 + 1e-12),
        ("G_NO_WIDTH2", "G0 + NO only + width<=0.02", lambda r: is_g0(r) and r["side"] == "no" and r["spread"] <= 0.02 + 1e-12),
        ("G_NO_WIDTH1", "G0 + NO only + width<=0.01", lambda r: is_g0(r) and r["side"] == "no" and r["spread"] <= 0.01 + 1e-12),
        ("G_TAIL_TOTAL_NO", "G0 + tail-total NO only", lambda r: is_g0(r) and r["leg_class"] == "tail_total_no_booster"),
        ("G_ALT_SPREAD_NO", "G0 + alt-spread NO only", lambda r: is_g0(r) and r["leg_class"] == "alt_spread_no_booster"),
        ("G_MONEYLINE_NO", "G0 + moneyline NO only", lambda r: is_g0(r) and r["leg_class"] == "moneyline_no_booster"),
        ("G_TOTALS_ONLY", "G0 + game totals only", lambda r: is_g0(r) and r["leg_type"] == "game_total"),
        ("G_TEAM_ONLY", "G0 + team lines only (spread/ML)", lambda r: is_g0(r) and r["leg_type"] == "game_team"),
        ("G_NO_TOTAL_YES", "G0 + veto total-floor YES", lambda r: is_g0(r) and r["leg_class"] != "total_floor_yes"),
        ("G_CORE_YES_ONLY", "G0 + right-tail YES game lines only", lambda r: is_g0(r) and r["side"] == "yes"),
        ("G_EXCL_ALT_SPREAD_NO", "G0 + exclude alt-spread NO", lambda r: is_g0(r) and r["leg_class"] != "alt_spread_no_booster"),
        ("G_EXCL_TAIL_TOTAL_NO", "G0 + exclude tail-total NO", lambda r: is_g0(r) and r["leg_class"] != "tail_total_no_booster"),
        ("G_ADD_PLAYER_NO", "G0 + add player_no ceilings 0.90-0.95 (CLA-801 blocks player_no; counterfactual only)", lambda r: is_g0(r) or prop_ok(r, "player_no_ceiling")),
        ("G_ADD_PROT_YES_PROXY", "G0 + player_yes 0.90-0.95 width<=.04 (*PROT proxy; ask<96 so real gate blocks)", lambda r: is_g0(r) or prop_ok(r, "protected_star_floor_yes", 0.04)),
        ("G_ADD_PROT_YES_WIDTH8", "G0 + player_yes 0.90-0.95 width<=.08 (wider *PROT proxy)", lambda r: is_g0(r) or prop_ok(r, "protected_star_floor_yes", 0.08)),
    ]


def build_slip_variants() -> list[tuple[str, str, Callable[[dict[str, Any]], bool], int]]:
    return [
        ("D_CAP1_G0", "G0 daily 16-leg slip, max 1 per game", is_g0, 1),
        ("D_CAP2_G0", "G0 daily 16-leg slip, max 2 per game", is_g0, 2),
        ("D_CAP3_G0", "G0 daily 16-leg slip, max 3 per game (CLA-801 cap shadow)", is_g0, 3),
        ("D_CAP2_WIDTH2", "G0 + width<=0.02, cap 2", lambda r: is_g0(r) and r["spread"] <= 0.02 + 1e-12, 2),
        ("D_CAP2_NO_ONLY", "G0 NO boosters only, cap 2", lambda r: is_g0(r) and r["side"] == "no", 2),
        ("D_CAP2_NO_WIDTH2", "G0 NO only + width<=0.02, cap 2", lambda r: is_g0(r) and r["side"] == "no" and r["spread"] <= 0.02 + 1e-12, 2),
        ("D_CAP2_LEAD_LE480", "G0 + lead<=480 (S2 proxy), cap 2", lambda r: is_g0(r) and r["quote_minutes_before_start"] <= EARLY_BUILD_MIN + 1e-12, 2),
        ("D_CAP2_NO_LEAD480", "G0 NO only + lead<=480, cap 2", lambda r: is_g0(r) and r["side"] == "no" and r["quote_minutes_before_start"] <= EARLY_BUILD_MIN + 1e-12, 2),
        ("D_CAP2_ASK93", "G0 + ask>=0.93, cap 2", lambda r: is_g0(r) and r["ask"] >= 0.93 - 1e-12, 2),
    ]


def compare_sets(var_sel: list[dict[str, Any]], base_sel: list[dict[str, Any]]) -> dict[str, Any]:
    var_ids = {r["row_id"] for r in var_sel}
    base_ids = {r["row_id"] for r in base_sel}
    vb = {r["row_id"]: r for r in var_sel}
    bb = {r["row_id"]: r for r in base_sel}
    added = var_ids - base_ids
    removed = base_ids - var_ids
    return {
        "added_legs": len(added), "added_winners": sum(vb[i]["outcome_hit"] for i in added),
        "added_losers": sum(1 - vb[i]["outcome_hit"] for i in added),
        "removed_legs": len(removed), "removed_winners": sum(bb[i]["outcome_hit"] for i in removed),
        "removed_losers": sum(1 - bb[i]["outcome_hit"] for i in removed),
    }


def slip_from_candidates(cands: list[dict[str, Any]], sport: str, date: str, split: str,
                         variant: str, cap: int) -> dict[str, Any] | None:
    ordered = sorted(cands, key=lambda r: (-r["mid"], r["spread"], r["kalshi_ticker"], r["side"], r["row_id"]))
    chosen: list[dict[str, Any]] = []
    per_game: Counter[str] = Counter()
    used_players: set[tuple[str, str]] = set()
    for r in ordered:
        if per_game[r["game"]] >= cap:
            continue
        pkey = (r["game"], r["player"]) if r["player"] else None
        if pkey is not None and pkey in used_players:
            continue  # R3 one prop per player
        chosen.append(r)
        per_game[r["game"]] += 1
        if pkey is not None:
            used_players.add(pkey)
        if len(chosen) == DABBLE_LEGS:
            break
    if len(chosen) < DABBLE_LEGS:
        return None
    asks = [r["ask"] for r in chosen]
    fees = [r["fee"] for r in chosen]
    hits = sum(r["outcome_hit"] for r in chosen)
    prod_ask = gross = net = 1.0
    for a, f in zip(asks, fees):
        prod_ask *= a
        gross *= 1.0 / a
        net *= 1.0 / (a + f)
    all_hit = 1 if hits == DABBLE_LEGS else 0
    miss_probs = poisson_binomial_probs(asks)
    p_le1_miss = sum(miss_probs[:2]) if len(miss_probs) >= 2 else 1.0
    return {
        "slip_id": f"{sport}_{date}_{variant}", "sport": sport, "date": date, "split": split,
        "variant": variant, "cap_per_game": cap, "n_legs": DABBLE_LEGS, "hits": hits,
        "misses": DABBLE_LEGS - hits, "all_hit": all_hit, "leg_hit_rate": hits / DABBLE_LEGS,
        "mean_ask": sum(asks) / DABBLE_LEGS, "expected_hits_mid_price": sum(asks),
        "product_ask": prod_ask, "gross_multiplier": gross, "net_multiplier": net,
        "fee_efficiency": net / gross, "brier": sum((r["outcome_hit"] - r["ask"]) ** 2 for r in chosen) / DABBLE_LEGS,
        "profit_per_dollar": (net if all_hit else 0.0) - 1.0,
        "p_le1_miss_at_ask": p_le1_miss,
        "max_legs_in_one_game": max(per_game.values()), "games": len(per_game),
        "leg_row_ids": ",".join(str(r["row_id"]) for r in chosen),
    }


def evaluate_slips(rows: list[dict[str, Any]], slip_variants) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    slips: list[dict[str, Any]] = []
    summaries: list[dict[str, Any]] = []
    for sport in CORE:
        srows = [r for r in rows if r["sport"] == sport]
        dates = sorted({r["date"] for r in srows})
        for vid, desc, pred, cap in slip_variants:
            for date in dates:
                cands = [r for r in srows if r["date"] == date and pred(r)]
                slip = slip_from_candidates(cands, sport, date, split_of(date), vid, cap)
                if slip is not None:
                    slips.append(slip)
            for split in SPLITS:
                msl = [s for s in slips if s["sport"] == sport and s["variant"] == vid and s["split"] == split]
                picked_ids: set[int] = set()
                for s in msl:
                    picked_ids.update(int(x) for x in s["leg_row_ids"].split(",") if x)
                picked = [r for r in srows if r["row_id"] in picked_ids]
                m = metrics(picked)
                n_slips = len(msl)
                slip_hits = sum(s["all_hit"] for s in msl)
                profits = [s["profit_per_dollar"] for s in msl]
                se_slip = cluster_se(profits, [s["date"] for s in msl])
                mean_p = sum(profits) / n_slips if n_slips else None
                summaries.append({
                    "sport": sport, "variant": vid, "description": desc, "cap_per_game": cap,
                    "split": split, "n_slips": n_slips, "slip_hits": slip_hits,
                    "slip_hit_rate": slip_hits / n_slips if n_slips else None,
                    "leg_n": m["n_legs"], "leg_hit_rate": m["hit_rate"], "mean_ask": m["mean_ask"],
                    "mean_fee": m["mean_fee"], "calibration_gap": m["calibration_gap"],
                    "brier": m["brier"], "se_profit_game": m["se_profit_game"],
                    "se_profit_date": m["se_profit_date"], "se_profit_max": m["se_profit_max"],
                    "t_stat_profit_leg": m["t_stat_profit"], "net_profit_leg": m["net_profit"],
                    "expected_hits_mean": sum(s["expected_hits_mid_price"] for s in msl) / n_slips if n_slips else None,
                    "hits_mean": sum(s["hits"] for s in msl) / n_slips if n_slips else None,
                    "expected_all_hit_mean": sum(s["product_ask"] for s in msl) / n_slips if n_slips else None,
                    "realized_vs_expected_all_hit": (
                        slip_hits / sum(s["product_ask"] for s in msl)
                        if n_slips and sum(s["product_ask"] for s in msl) > 0 else None),
                    "mean_gross_multiplier": sum(s["gross_multiplier"] for s in msl) / n_slips if n_slips else None,
                    "mean_net_multiplier": sum(s["net_multiplier"] for s in msl) / n_slips if n_slips else None,
                    "mean_fee_efficiency": sum(s["fee_efficiency"] for s in msl) / n_slips if n_slips else None,
                    "mean_p_le1_miss": sum(s["p_le1_miss_at_ask"] for s in msl) / n_slips if n_slips else None,
                    "slip_profit_per_dollar": mean_p, "slip_se_date": se_slip,
                    "slip_t": (mean_p / se_slip) if n_slips and se_slip and se_slip > 0 else None,
                })
    return slips, summaries


def ladder_math(p_hit: float, ask: float) -> dict[str, Any]:
    out: dict[str, Any] = {"p_hit": p_hit, "ask": ask, "fee": taker_fee(ask), "tiers": {}}
    if not (0.0 < p_hit < 1.0):
        return out
    for m in LADDER_TIERS:
        price = 1.0 / m
        combo_fee = taker_fee(price)
        req_combo = price + combo_fee
        n_gross = math.floor(math.log(price) / math.log(p_hit))
        n_combo = math.floor(math.log(req_combo) / math.log(p_hit))
        p_eff = p_hit * (ask / (ask + taker_fee(ask))) if ask > 0 else p_hit
        n_perleg = math.floor(math.log(price) / math.log(p_eff)) if 0 < p_eff < 1 else None
        out["tiers"][str(m)] = {
            "payout_multiplier": m, "required_all_hit_gross": price,
            "required_all_hit_with_combo_fee": req_combo,
            "combo_fee_dollars_per_contract": combo_fee,
            "max_legs_gross": n_gross, "max_legs_combo_fee": n_combo,
            "max_legs_per_leg_fee": n_perleg,
            "p_hit_power_16": p_hit ** 16,
        }
    return out


def pair_independence(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for sport in CORE:
        for split in SPLITS:
            sel = [r for r in rows if r["sport"] == sport and r["split"] == split and r["g0"]]
            if len(sel) < 2:
                continue
            by_game: dict[str, list[dict[str, Any]]] = defaultdict(list)
            by_player: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
            for r in sel:
                by_game[r["game"]].append(r)
                if r["player"]:
                    by_player[(r["game"], r["player"])].append(r)

            def cat(a, b):
                if a["side"] == b["side"] == "no":
                    return "no_no"
                if a["side"] == b["side"] == "yes":
                    return "yes_yes"
                return "mixed"

            cats = {k: {"n": 0, "joint": 0.0, "prod": 0.0} for k in ("all", "no_no", "yes_yes", "mixed")}
            for grp in by_game.values():
                if len(grp) < 2:
                    continue
                for a, b in combinations(grp, 2):
                    for k in ("all", cat(a, b)):
                        cats[k]["n"] += 1
                        cats[k]["joint"] += a["outcome_hit"] * b["outcome_hit"]
                        cats[k]["prod"] += a["ask"] * b["ask"]
            pn = 0
            pj = 0.0
            pp = 0.0
            for grp in by_player.values():
                if len(grp) < 2:
                    continue
                for a, b in combinations(grp, 2):
                    pn += 1
                    pj += a["outcome_hit"] * b["outcome_hit"]
                    pp += a["ask"] * b["ask"]
            row = {"sport": sport, "split": split, "n_rows_g0": len(sel), "n_games": len(by_game),
                   "same_player_pairs": pn,
                   "same_player_joint": pj / pn if pn else None,
                   "same_player_prod_ask": pp / pn if pn else None,
                   "same_player_excess": (pj - pp) / pn if pn else None}
            for k, v in cats.items():
                row[f"same_{k}_pairs"] = v["n"]
                row[f"same_{k}_joint"] = v["joint"] / v["n"] if v["n"] else None
                row[f"same_{k}_prod_ask"] = v["prod"] / v["n"] if v["n"] else None
                row[f"same_{k}_excess"] = (v["joint"] - v["prod"]) / v["n"] if v["n"] else None
            out.append(row)
    return out


def postmortem_audit(rows: list[dict[str, Any]], qa: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []

    def add(m, v, d=""):
        out.append({"metric": m, "value": v, "detail": d})

    add("raw_rows", qa["raw_rows"])
    add("kept_rows", qa["kept_rows"])
    add("excluded_rows", qa["excluded_rows"])
    add("unsupported_sport_rows", qa["unsupported_sport_rows"])
    add("after_date_cap_rows", qa["after_date_cap_rows"])
    add("ticker_sport_mismatch_rows", qa["ticker_sport_mismatch_rows"])
    add("ticker_prefix_conflicts", len(qa["ticker_prefix_conflicts"]))
    add("protected_tag_present_rows", qa["protected_tag_present_rows"], "exact *PROT absent; mandatory on YES props")
    add("prot_substring_rows", qa["prot_substring_rows"], "surname Protas, not tag")
    add("player_yes_rows", sum(1 for r in rows if r["leg_type"] == "player_yes"))
    add("player_yes_width_le4c_rows", sum(1 for r in rows if r["leg_type"] == "player_yes" and r["spread"] <= 0.04 + 1e-12))
    add("player_yes_width_gt4c_rows", sum(1 for r in rows if r["leg_type"] == "player_yes" and r["spread"] > 0.04 + 1e-12),
        "CLA-801 B_PROT_YES_LT96_OR_GT4C would block width>4c")
    add("player_yes_ask_ge96_rows", sum(1 for r in rows if r["leg_type"] == "player_yes" and r["ask"] >= 0.9599),
        "no ask>=0.96 in file; *PROT floor unmeasurable")
    add("player_no_rows", sum(1 for r in rows if r["leg_type"] == "player_no"),
        "CLA-801 B_PLAYER_NO_CEILING blocks all")
    add("early_lead_gt480_rows", sum(1 for r in rows if r["quote_minutes_before_start"] > EARLY_BUILD_MIN),
        "S2 re-gate flag >8h before tip (lead proxy)")
    add("late_lead_lt20_rows", sum(1 for r in rows if r["quote_minutes_before_start"] < T20_MIN),
        "B_INGAME/T20 exact threshold unknown from lead alone; proxy")
    add("qmin_min", min(r["quote_minutes_before_start"] for r in rows))
    add("qmin_max", max(r["quote_minutes_before_start"] for r in rows))
    add("injury_label_fields_present", 0, "dataset has no injury status field; I1/I2 not replayable")
    add("quote_ts_fields_present", 0, "dataset has no per-leg quote timestamp; S1 quote age not replayable")
    add("sharp_age_fields_present", 0, "dataset has no sharp cache age; S3 not replayable")
    gl = [r for r in rows if r["leg_type"] in ("game_total", "game_team")]
    g0 = [r for r in rows if r["g0"]]
    add("game_line_rows_missing_player", sum(1 for r in gl if not r["player"]), "V1-D1 player-only check would block game lines")
    add("g0_rows_missing_player", sum(1 for r in g0 if not r["player"]))
    add("g0_rows_missing_team", sum(1 for r in g0 if not r["team"]))
    add("g0_rows_missing_team_share", sum(1 for r in g0 if not r["team"]) / len(g0) if g0 else None)
    add("g0_rows", len(g0))
    add("g0_width_counts", json.dumps(dict(sorted(Counter(round(r["spread"], 2) for r in g0).items()))))
    add("g0_same_player_rows", sum(1 for r in g0 if r["player"]), "game lines have no player; R3 applies to props only")
    add("crossed_or_locked_rows", sum(1 for r in rows if r["bid"] >= r["ask"]))
    add("non_whole_cent_quotes", sum(1 for r in rows if abs(r["bid"] * 100 - round(r["bid"] * 100)) > 1e-9 or abs(r["ask"] * 100 - round(r["ask"] * 100)) > 1e-9))
    grid = [round(0.85 + i / 100.0, 2) for i in range(11)]
    gt = gm = 0
    for a, b in combinations(grid, 2):
        if abs((b - a) - 0.02) < 1e-9:
            gt += 1
            if not (abs(b - a) >= 0.02):
                gm += 1
    add("float_2c_grid_pairs_total", gt)
    add("float_2c_grid_pairs_missed", gm)
    mid_hc = sorted({int(round((r["bid"] + r["ask"]) * 100)) for r in rows})
    mt = mm = 0
    for a, b in combinations(mid_hc, 2):
        if b - a == 4:
            mt += 1
            if not (abs(b / 200.0 - a / 200.0) >= 0.02):
                mm += 1
    add("float_2c_mid_ticks_total", mt)
    add("float_2c_mid_ticks_missed", mm)
    add("integer_half_cent_misses", 0)
    bygp = Counter((r["sport"], r["game"]) for r in g0)
    add("g0_legs_per_game_mean", sum(bygp.values()) / len(bygp) if bygp else None)
    add("g0_legs_per_game_max", max(bygp.values()) if bygp else None)
    add("g0_same_game_pairs", sum(v * (v - 1) // 2 for v in bygp.values()))
    # same-player prop line counts (R3 relevance)
    by_pp = Counter((r["sport"], r["date"], r["game"], r["player"]) for r in rows if r["leg_type"].startswith("player_") and r["player"])
    add("player_prop_unit_max_rows_same_player", max(by_pp.values()) if by_pp else 0)
    add("player_prop_units_with_gt1_rows", sum(1 for v in by_pp.values() if v > 1))
    add("ticket_level_exports_present", 0, "handoff CSV exports absent in this cloud worktree; graded legs used")
    return out


LEDGER_FIELDS = [
    "scope", "sport", "variant", "description", "split", "n_legs", "n_games", "n_dates",
    "n_slips", "slip_hits", "slip_hit_rate", "leg_hit_rate", "expected_all_hit_mean",
    "mean_p_le1_miss", "hit_rate", "mean_ask", "mean_fee", "calibration_gap", "net_profit", "brier",
    "se_profit_game", "se_profit_date", "se_profit_max", "t_stat_profit",
    "delta_vs_baseline_hit_rate", "delta_vs_baseline_net_profit", "delta_vs_baseline_brier",
    "added_legs", "added_winners", "added_losers", "removed_legs", "removed_winners",
    "removed_losers", "mean_gross_multiplier", "mean_net_multiplier", "fee_efficiency",
    "slip_expected_vs_realized_ratio", "slip_profit_per_dollar", "slip_se_date", "slip_t",
    "train_eligible", "selected_train", "notes",
]


def write_csv(path: Path, fields: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for row in rows:
            w.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in fields})


def fmt(x: Any, nd: int = 4) -> str:
    if x is None:
        return "NA"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def main() -> None:
    path, source = find_dataset()
    digest = sha256_file(path)
    if source == "full_verified" and digest != EXPECTED_SHA:
        raise SystemExit(f"sha mismatch: {digest}")
    rows, qa = parse_rows(path)
    out_dir = Path(__file__).resolve().parent
    fail_rows = []
    for sport in CORE:
        srows = [r for r in rows if r["sport"] == sport]
        for split in SPLITS:
            sr = [r for r in srows if r["split"] == split]
            if not sr:
                continue
            for dim, key, sel in (
                [("summary", "ALL", sr)]
                + [("leg_class", c, [r for r in sr if r["leg_class"] == c]) for c in sorted({r["leg_class"] for r in sr})]
                + [("exclusion_reason", x, [r for r in sr if r["exclusion_reason"] == x]) for x in sorted({r["exclusion_reason"] for r in sr if not r["g0"]})]
            ):
                m = metrics(sel)
                fail_rows.append({
                    "sport": sport, "split": split, "dimension": dim, "key": key,
                    "n": m["n_legs"], "games": m["n_games"], "dates": m["n_dates"],
                    "hit_rate": m["hit_rate"], "mean_ask": m["mean_ask"],
                    "calibration_gap": m["calibration_gap"], "net_profit": m["net_profit"],
                    "brier": m["brier"], "winners": m["winners"], "misses": m["misses"],
                    "excess_misses_vs_ask": m["excess_misses_vs_ask"],
                })
    write_csv(out_dir / "failure_modes.csv",
              ["sport", "split", "dimension", "key", "n", "games", "dates", "hit_rate",
               "mean_ask", "calibration_gap", "net_profit", "brier", "winners", "misses",
               "excess_misses_vs_ask"], fail_rows)
    leg_variants = build_leg_variants()
    base_by = {(s, sp): [r for r in rows if r["sport"] == s and r["split"] == sp and r["g0"]]
               for s in CORE for sp in SPLITS}
    leg_results: dict[tuple[str, str, str], dict[str, Any]] = {}
    leg_sel: dict[str, Any] = {}
    ledger: list[dict[str, Any]] = []
    for sport in CORE:
        srows = [r for r in rows if r["sport"] == sport]
        by_split = {sp: [r for r in srows if r["split"] == sp] for sp in SPLITS}
        for vid, desc, pred in leg_variants:
            for split in SPLITS:
                sel = [r for r in by_split[split] if pred(r)]
                m = metrics(sel)
                base = base_by[(sport, split)]
                bm = metrics(base)
                cmp = compare_sets(sel, base)
                leg_results[(sport, vid, split)] = {
                    "metrics": m, "base": bm,
                    "delta_hit": m["hit_rate"] - bm["hit_rate"] if m["hit_rate"] is not None and bm["hit_rate"] is not None else None,
                    "delta_profit": m["net_profit"] - bm["net_profit"] if m["net_profit"] is not None and bm["net_profit"] is not None else None,
                    "delta_brier": m["brier"] - bm["brier"] if m["brier"] is not None and bm["brier"] is not None else None,
                    "cmp": cmp,
                }
        elig = []
        for vid, desc, pred in leg_variants:
            if vid == "G0":
                continue
            m = leg_results[(sport, vid, "train")]["metrics"]
            if passes_train_gate(m):
                elig.append((vid, m))
        winner = None
        if elig:
            elig.sort(key=lambda x: (x[1]["brier"], -(x[1]["t_stat_profit"] or 0.0), x[0]))
            winner = elig[0][0]
        leg_sel[sport] = {
            "train_n": len(by_split["train"]),
            "train_games": len({r["game"] for r in by_split["train"]}),
            "train_dates": len({r["date"] for r in by_split["train"]}),
            "train_eligible": [v for v, _ in elig],
            "selected_train": winner,
        }
    slip_variants = build_slip_variants()
    slips, slip_summaries = evaluate_slips(rows, slip_variants)
    write_csv(out_dir / "dabble_slips.csv",
              ["slip_id", "sport", "date", "split", "variant", "cap_per_game", "n_legs", "hits",
               "misses", "all_hit", "leg_hit_rate", "mean_ask", "expected_hits_mid_price",
               "product_ask", "gross_multiplier", "net_multiplier", "fee_efficiency", "brier",
               "profit_per_dollar", "p_le1_miss_at_ask", "max_legs_in_one_game", "games", "leg_row_ids"], slips)
    for sport in CORE:
        for vid, desc, pred in leg_variants:
            for split in SPLITS:
                res = leg_results[(sport, vid, split)]
                m = res["metrics"]
                is_sel = vid == leg_sel[sport]["selected_train"]
                ledger.append({
                    "scope": "leg_rule", "sport": sport, "variant": vid, "description": desc,
                    "split": split, "n_legs": m["n_legs"], "n_games": m["n_games"],
                    "n_dates": m["n_dates"], "hit_rate": m["hit_rate"], "leg_hit_rate": m["hit_rate"],
                    "mean_ask": m["mean_ask"], "mean_fee": m["mean_fee"],
                    "calibration_gap": m["calibration_gap"], "net_profit": m["net_profit"],
                    "brier": m["brier"], "se_profit_game": m["se_profit_game"],
                    "se_profit_date": m["se_profit_date"], "se_profit_max": m["se_profit_max"],
                    "t_stat_profit": m["t_stat_profit"],
                    "delta_vs_baseline_hit_rate": res["delta_hit"],
                    "delta_vs_baseline_net_profit": res["delta_profit"],
                    "delta_vs_baseline_brier": res["delta_brier"],
                    **res["cmp"], "train_eligible": vid in leg_sel[sport]["train_eligible"],
                    "selected_train": is_sel,
                    "notes": "baseline" if vid == "G0" else "counterfactual fix; train-selected only if selected_train",
                })
    for ss in slip_summaries:
        ledger.append({
            "scope": "dabble16_slip", "sport": ss["sport"], "variant": ss["variant"],
            "description": ss["description"], "split": ss["split"], "n_legs": ss["leg_n"],
            "n_games": "", "n_dates": ss["n_slips"], "n_slips": ss["n_slips"],
            "slip_hits": ss["slip_hits"], "slip_hit_rate": ss["slip_hit_rate"],
            "leg_hit_rate": ss["leg_hit_rate"], "expected_all_hit_mean": ss["expected_all_hit_mean"],
            "mean_p_le1_miss": ss["mean_p_le1_miss"], "hit_rate": ss["leg_hit_rate"],
            "mean_ask": ss["mean_ask"], "mean_fee": ss["mean_fee"],
            "calibration_gap": ss["calibration_gap"], "net_profit": ss["net_profit_leg"],
            "brier": ss["brier"], "se_profit_game": ss["se_profit_game"],
            "se_profit_date": ss["se_profit_date"], "se_profit_max": ss["se_profit_max"],
            "t_stat_profit": ss["t_stat_profit_leg"],
            "mean_gross_multiplier": ss["mean_gross_multiplier"],
            "mean_net_multiplier": ss["mean_net_multiplier"],
            "fee_efficiency": ss["mean_fee_efficiency"],
            "slip_expected_vs_realized_ratio": ss["realized_vs_expected_all_hit"],
            "slip_profit_per_dollar": ss["slip_profit_per_dollar"],
            "slip_se_date": ss["slip_se_date"], "slip_t": ss["slip_t"],
            "train_eligible": False, "selected_train": False,
            "notes": f"cap={ss['cap_per_game']}; eligible_legs={ss['leg_n']}",
        })
    write_csv(out_dir / "variant_ledger.csv", LEDGER_FIELDS, ledger)
    # Worked examples / ladder thresholds
    worked: dict[str, Any] = {}
    ladder_rows: list[dict[str, Any]] = []
    for sport in CORE:
        srows = [r for r in rows if r["sport"] == sport]
        policy_vid = leg_sel[sport]["selected_train"] or "G0"
        pred = next(p for v, d, p in leg_variants if v == policy_vid)
        by_split = {sp: [r for r in srows if r["split"] == sp and pred(r)] for sp in SPLITS}
        latest = "holdout" if by_split["holdout"] else ("test" if by_split["test"] else "train")
        sel = by_split[latest]
        if not sel:
            p_ill, ask_ill = 0.90, 0.92
            worked[sport] = {"present": False, "policy_variant": policy_vid,
                             "illustrative_p": p_ill, "illustrative_ask": ask_ill,
                             "ladder": ladder_math(p_ill, ask_ill),
                             "dabble16_p": p_ill ** 16, "ask_product_16": ask_ill ** 16,
                             "ev_at_ask_implied_payout": (p_ill / ask_ill) ** 16 - 1.0}
            for tier, t in ladder_math(p_ill, ask_ill)["tiers"].items():
                ladder_rows.append({"sport": sport, "policy_variant": policy_vid, "split": latest,
                                    "n_legs_policy": 0, "p_hat": p_ill, "mean_ask": ask_ill,
                                    "tier": tier, **t})
            continue
        m = metrics(sel)
        p_hat, mean_ask = m["hit_rate"], m["mean_ask"]
        ex = sorted(sel, key=lambda r: (abs(r["ask"] - 0.92), r["spread"], r["kalshi_ticker"], r["side"]))[0]
        lad = ladder_math(p_hat, mean_ask)
        worked[sport] = {"present": True, "policy_variant": policy_vid, "latest_split": latest,
                         "policy_metrics": m, "p_hat": p_hat, "mean_ask": mean_ask,
                         "example_leg": {k: ex[k] for k in ("date", "sport", "game", "player", "team",
                                                            "stat_family", "leg_type", "leg_class",
                                                            "kalshi_ticker", "side", "bid", "ask", "fee",
                                                            "spread", "quote_minutes_before_start",
                                                            "outcome_hit", "profit", "exclusion_reason")},
                         "ladder": lad, "dabble16_p": p_hat ** 16,
                         "ask_product_16": mean_ask ** 16,
                         "ev_at_ask_implied_payout": (p_hat / mean_ask) ** 16 - 1.0,
                         "fee_efficiency_16": (mean_ask / (mean_ask + m["mean_fee"])) ** 16}
        for tier, t in lad["tiers"].items():
            ladder_rows.append({"sport": sport, "policy_variant": policy_vid, "split": latest,
                                "n_legs_policy": m["n_legs"], "p_hat": p_hat, "mean_ask": mean_ask,
                                "tier": tier, **t})
    write_csv(out_dir / "ladder_worked_examples.csv",
              ["sport", "policy_variant", "split", "n_legs_policy", "p_hat", "mean_ask", "tier",
               "payout_multiplier", "required_all_hit_gross", "required_all_hit_with_combo_fee",
               "combo_fee_dollars_per_contract", "max_legs_gross", "max_legs_combo_fee",
               "max_legs_per_leg_fee", "p_hit_power_16"], ladder_rows)
    pairs = pair_independence(rows)
    pair_fields = ["sport", "split", "n_rows_g0", "n_games", "same_player_pairs",
                   "same_player_joint", "same_player_prod_ask", "same_player_excess"]
    for k in ("all", "no_no", "yes_yes", "mixed"):
        pair_fields += [f"same_{k}_pairs", f"same_{k}_joint", f"same_{k}_prod_ask", f"same_{k}_excess"]
    write_csv(out_dir / "pair_independence.csv", pair_fields, pairs)
    audit = postmortem_audit(rows, qa)
    write_csv(out_dir / "postmortem_audit.csv", ["metric", "value", "detail"], audit)
    rule_rows = []
    for sport in CORE:
        sel = leg_sel[sport]
        param = PASS3[sport]
        rule_rows.append({
            "sport": sport, "status": param["status"],
            "selected_train_variant": sel["selected_train"] or "",
            "effective_policy": sel["selected_train"] or "G0",
            "train_n": sel["train_n"], "train_games": sel["train_games"],
            "train_dates": sel["train_dates"], "min_ask": param["min_ask"],
            "max_ask": param["max_ask"], "max_spread": param["max_spread"],
            "quote_min": param["quote_min"],
            "allowed_classes": ";".join(param["allowed"]),
            "vetoes": ";".join(param["vetoes"]),
        })
    write_csv(out_dir / "pass3_rule_table.csv",
              ["sport", "status", "selected_train_variant", "effective_policy", "train_n",
               "train_games", "train_dates", "min_ask", "max_ask", "max_spread",
               "quote_min", "allowed_classes", "vetoes"], rule_rows)
    (out_dir / "shadow_schema.json").write_text(json.dumps(SHADOW_SCHEMA, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    summary = {
        "dataset": {"path": str(path), "source": source, "sha256": digest, "sha_ok": digest == EXPECTED_SHA},
        "qa": qa,
        "split_definitions": {"train": "<=2026-09-30", "test": "2026-10-01..2026-11-30",
                              "holdout": "2026-12-01..2026-12-26", "cap": DATE_CAP},
        "pass3_rules": PASS3, "exposure_caps": EXPOSURE,
        "leg_selection": leg_sel, "worked_examples": worked,
        "slip_summaries": slip_summaries, "pair_independence": pairs,
        "audit": {r["metric"]: r["value"] for r in audit},
        "split_counts": {
            sport: {
                sp: {
                    "n": len([r for r in rows if r["sport"] == sport and r["split"] == sp]),
                    "g0_n": len([r for r in rows if r["sport"] == sport and r["split"] == sp and r["g0"]]),
                    "g0_metrics": metrics([r for r in rows if r["sport"] == sport and r["split"] == sp and r["g0"]]),
                } for sp in SPLITS
            } for sport in CORE
        },
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    print("DATASET", path)
    print("SHA_OK", digest == EXPECTED_SHA, digest)
    print("QA", json.dumps(qa, sort_keys=True))
    print("LEG_SELECTION")
    for s in CORE:
        print(s, json.dumps(leg_sel[s], sort_keys=True))
    print("G0_BY_SPLIT")
    for s in CORE:
        for sp in SPLITS:
            sc = summary["split_counts"][s][sp]
            if sc["n"]:
                m = sc["g0_metrics"]
                print(s, sp, "all", sc["n"], "g0", sc["g0_n"], "hit", fmt(m["hit_rate"]),
                      "ask", fmt(m["mean_ask"]), "gap", fmt(m["calibration_gap"]),
                      "profit", fmt(m["net_profit"]), "brier", fmt(m["brier"]),
                      "se_max", fmt(m["se_profit_max"]), "t", fmt(m["t_stat_profit"]))
    print("SELECTED_POLICY_SPLITS")
    for s in CORE:
        vid = leg_sel[s]["selected_train"] or "G0"
        for sp in SPLITS:
            m = leg_results[(s, vid, sp)]["metrics"]
            if m["n_legs"]:
                print(s, vid, sp, "n", m["n_legs"], "hit", fmt(m["hit_rate"]),
                      "ask", fmt(m["mean_ask"]), "gap", fmt(m["calibration_gap"]),
                      "profit", fmt(m["net_profit"]), "brier", fmt(m["brier"]),
                      "t", fmt(m["t_stat_profit"]))
    print("WORKED_EXAMPLES")
    for s in CORE:
        w = worked[s]
        if not w.get("present"):
            print(s, "NO_DATA illustrative p", w["illustrative_p"])
            continue
        e = w["example_leg"]
        print(s, w["policy_variant"], w["latest_split"], "p_hat", fmt(w["p_hat"]),
              "ask", fmt(w["mean_ask"]), "p16", fmt(w["dabble16_p"]),
              "askprod16", fmt(w["ask_product_16"]), "ev", fmt(w["ev_at_ask_implied_payout"]),
              "tier_max_gross", {k: v["max_legs_gross"] for k, v in w["ladder"]["tiers"].items()},
              "tier_max_combo", {k: v["max_legs_combo_fee"] for k, v in w["ladder"]["tiers"].items()},
              "tier_max_perleg", {k: v["max_legs_per_leg_fee"] for k, v in w["ladder"]["tiers"].items()},
              "example", e["kalshi_ticker"], e["side"], e["leg_class"], "outcome", e["outcome_hit"])
    print("SLIPS_OF_INTEREST")
    for ss in slip_summaries:
        if ss["n_slips"] and ss["variant"] in ("D_CAP2_G0", "D_CAP3_G0", "D_CAP2_WIDTH2", "D_CAP2_NO_ONLY", "D_CAP2_NO_WIDTH2", "D_CAP2_LEAD_LE480", "D_CAP2_ASK93"):
            print(ss["sport"], ss["variant"], ss["split"], "slips", ss["n_slips"],
                  "hits", ss["slip_hits"], "slip_rate", fmt(ss["slip_hit_rate"]),
                  "leg_n", ss["leg_n"], "leg_hit", fmt(ss["leg_hit_rate"]),
                  "expected_all", fmt(ss["expected_all_hit_mean"]),
                  "real/exp", fmt(ss["realized_vs_expected_all_hit"]),
                  "p_le1", fmt(ss["mean_p_le1_miss"]),
                  "net_mult", fmt(ss["mean_net_multiplier"]),
                  "profit_$1", fmt(ss["slip_profit_per_dollar"]), "slip_t", fmt(ss["slip_t"]))
    print("PAIR_INDEPENDENCE")
    for p in pairs:
        if p["split"] in ("test", "holdout"):
            print(p["sport"], p["split"], "same_player_pairs", p["same_player_pairs"],
                  "same_player_excess", fmt(p["same_player_excess"]),
                  "no_no", p["same_no_no_pairs"], fmt(p["same_no_no_excess"]),
                  "yes_yes", p["same_yes_yes_pairs"], fmt(p["same_yes_yes_excess"]),
                  "mixed", p["same_mixed_pairs"], fmt(p["same_mixed_excess"]))
    print("AUDIT")
    for r in audit:
        print(r["metric"], "=", r["value"], r["detail"])
    print("WROTE_LEDGER", len(ledger), "SLIPS", len(slips), "LADDER", len(ladder_rows))


if __name__ == "__main__":
    main()

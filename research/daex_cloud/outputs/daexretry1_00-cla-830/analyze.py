#!/usr/bin/env python3
"""CLA-830 failure-mode and post-mortem review (stdlib only).

Follow-through on CLA-802. Uses the SHA-256-verified historical graded-leg
dataset as the settled-leg post-mortem corpus (the named ticket CSV exports
are not present in this cloud worktree). Research only; no live code/db/bets.

Splits: train <= 2026-09-30; test 2026-10-01..2026-11-30; holdout
2026-12-01..2026-12-26. Rules are selected on train only. Entry=ask; fee per
contract = 0.07*P*(1-P) dollars (never x100); profit=hit-ask-fee. Standard
errors cluster separately by game and date and report the larger one.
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
B0_MIN_ASK = 0.90
B0_MAX_ASK = 0.95
B0_MAX_SPREAD = 0.02
B0_QMIN_MIN = 10.0
B0_QMIN_MAX = 360.0
DABBLE_LEGS = 16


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


def is_b0(r: dict[str, Any]) -> bool:
    """CLA-802-compliant game-line universe in this 0.85-0.95 graded file."""
    return (
        r["leg_type"] in ("game_total", "game_team")
        and B0_MIN_ASK - 1e-12 <= r["ask"] <= B0_MAX_ASK + 1e-12
        and (r["ask"] - r["bid"]) <= B0_MAX_SPREAD + 1e-12
        and B0_QMIN_MIN <= r["quote_minutes_before_start"] <= B0_QMIN_MAX
    )


def exclusion_reason(r: dict[str, Any]) -> str:
    if is_b0(r):
        return "B0_INCLUDED"
    if r["leg_type"] == "player_yes":
        return "PROTECTED_STAR_FLOOR_YES_NO_PROT_TAG_OR_ASK_LT_96"
    if r["leg_type"] == "player_no":
        return "PLAYER_NO_CEILING_NOT_IN_CLA802_FAMILIES"
    if r["leg_type"] in ("game_total", "game_team"):
        if r["ask"] < B0_MIN_ASK:
            return "GAME_LINE_ASK_BELOW_0.90"
        if (r["ask"] - r["bid"]) > B0_MAX_SPREAD + 1e-12:
            return "GAME_LINE_SPREAD_ABOVE_0.02"
        if not (B0_QMIN_MIN <= r["quote_minutes_before_start"] <= B0_QMIN_MAX):
            return "GAME_LINE_QUOTE_WINDOW_OUTSIDE_10_360"
    return "OTHER_EXCLUSION"


def parse_rows(path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        raw_rows = list(reader)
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
        "raw_rows": len(raw_rows),
        "unsupported_sport_rows": 0,
        "after_date_cap_rows": 0,
        "ticker_sport_mismatch_rows": 0,
        "ticker_prefix_conflicts": {p: sorted(v) for p, v in prefix_sports.items() if len(v) > 1},
        "bad_numeric_or_outcome_rows": 0,
        "bad_ask_rows": 0,
        "duplicate_quote_rows": 0,
        "protected_tag_present_rows": 0,
        "prot_substring_rows": 0,
        "sport_counts": {},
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
            "row_id": len(rows),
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
            "outcome_hit": hit,
            "split": split_of(date_s),
            "fee": fee,
            "profit": net_profit(hit, ask),
            "calib": hit - ask,
            "mid": (bid + ask) / 2.0,
            "spread": ask - bid,
        }
        row["leg_class"] = leg_class(row)
        row["b0"] = is_b0(row)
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
            "t_stat_profit": None, "misses": 0, "winners": 0,
            "excess_misses_vs_ask": None,
        }
    profits = [r["profit"] for r in sel]
    calibs = [r["calib"] for r in sel]
    asks = [r["ask"] for r in sel]
    hits = [r["outcome_hit"] for r in sel]
    se_g = cluster_se(profits, [r["game"] for r in sel])
    se_d = cluster_se(profits, [r["date"] for r in sel])
    cands = [x for x in (se_g, se_d) if x is not None]
    se_max = max(cands) if cands else None
    mean_p = sum(profits) / n
    misses = sum(1 for h in hits if h == 0)
    return {
        "n_legs": n,
        "n_games": len({r["game"] for r in sel}),
        "n_dates": len({r["date"] for r in sel}),
        "hit_rate": sum(hits) / n,
        "mean_ask": sum(asks) / n,
        "mean_fee": sum(r["fee"] for r in sel) / n,
        "calibration_gap": sum(calibs) / n,
        "net_profit": mean_p,
        "brier": sum((r["outcome_hit"] - r["ask"]) ** 2 for r in sel) / n,
        "se_profit_game": se_g,
        "se_profit_date": se_d,
        "se_profit_max": se_max,
        "t_stat_profit": mean_p / se_max if se_max and se_max > 0 else None,
        "misses": misses,
        "winners": sum(hits),
        "excess_misses_vs_ask": misses - sum(1.0 - a for a in asks),
    }


def passes_train_gate(m: dict[str, Any]) -> bool:
    """Predeclared train-only eligibility for a leg-rule variant."""
    return bool(
        m["n_legs"] >= MIN_TRAIN_N
        and m["n_games"] >= MIN_TRAIN_GAMES
        and m["n_dates"] >= MIN_TRAIN_DATES
        and m["calibration_gap"] is not None
        and m["calibration_gap"] >= TRAIN_MIN_GAP
        and m["net_profit"] is not None
        and m["net_profit"] > 0
        and m["t_stat_profit"] is not None
        and m["t_stat_profit"] >= TRAIN_MIN_T
    )


def failure_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for sport in CORE:
        srows = [r for r in rows if r["sport"] == sport]
        for split in SPLITS:
            sr = [r for r in srows if r["split"] == split]
            if not sr:
                continue
            groups: list[tuple[str, str, list[dict[str, Any]]]] = [("summary", "ALL", sr)]
            for cls in sorted({r["leg_class"] for r in sr}):
                groups.append(("leg_class", cls, [r for r in sr if r["leg_class"] == cls]))
            for reason in sorted({r["exclusion_reason"] for r in sr if not r["b0"]}):
                groups.append(
                    ("exclusion_reason", reason, [r for r in sr if r["exclusion_reason"] == reason])
                )
            for dim, key, sel in groups:
                m = metrics(sel)
                inc = [r for r in sel if r["b0"]]
                exc = [r for r in sel if not r["b0"]]
                mi = metrics(inc)
                me = metrics(exc)
                out.append(
                    {
                        "sport": sport,
                        "split": split,
                        "dimension": dim,
                        "key": key,
                        "n": m["n_legs"],
                        "games": m["n_games"],
                        "dates": m["n_dates"],
                        "hit_rate": m["hit_rate"],
                        "mean_ask": m["mean_ask"],
                        "calibration_gap": m["calibration_gap"],
                        "net_profit": m["net_profit"],
                        "brier": m["brier"],
                        "misses": m["misses"],
                        "winners": m["winners"],
                        "excess_misses_vs_ask": m["excess_misses_vs_ask"],
                        "b0_included_n": mi["n_legs"],
                        "b0_included_hit": mi["hit_rate"],
                        "b0_included_misses": mi["misses"],
                        "b0_included_excess_misses_vs_ask": mi["excess_misses_vs_ask"],
                        "b0_excluded_n": me["n_legs"],
                        "b0_excluded_hit": me["hit_rate"],
                        "b0_excluded_winners": me["winners"],
                        "b0_excluded_losers": me["n_legs"] - me["winners"],
                    }
                )
    return out


# Predeclared pre-registered leg rules / counterfactual fixes.
def build_leg_variants() -> list[tuple[str, str, Callable[[dict[str, Any]], bool]]]:
    def tight(r):
        return r["ask"] - r["bid"] <= 0.01 + 1e-12

    variants: list[tuple[str, str, Callable[[dict[str, Any]], bool]]] = [
        ("B0", "CLA-802 compliant game lines: ask .90-.95, spread<=.02, qmin 10-360, player props excluded (*PROT/ask>=.96 not in file)", is_b0),
        ("F_TIGHT_SPREAD_1C", "B0 + bid-ask spread <= 0.01 (fee/width fix)", lambda r: is_b0(r) and tight(r)),
        ("F_SPREAD_2C_ONLY", "B0 + exactly 2c spread (failure-mode slice)", lambda r: is_b0(r) and 0.015 < (r["ask"] - r["bid"]) <= 0.02 + 1e-12),
        ("F_NO_YES_GAME_LINES", "B0 + drop right-tail YES game lines (NO boosters only)", lambda r: is_b0(r) and r["side"] == "no"),
        ("F_CORE_YES_ONLY", "B0 + keep right-tail YES game lines only", lambda r: is_b0(r) and r["side"] == "yes"),
        ("F_NO_TOTAL_YES", "B0 + veto total-floor YES", lambda r: is_b0(r) and not (r["leg_type"] == "game_total" and r["side"] == "yes")),
        ("F_TEAM_LINES_ONLY", "B0 + drop all game totals (spread/ML only)", lambda r: is_b0(r) and r["leg_type"] == "game_team"),
        ("F_TOTALS_ONLY", "B0 + keep game totals only", lambda r: is_b0(r) and r["leg_type"] == "game_total"),
        ("F_ASK_GE_93", "B0 + raise ask floor to 0.93", lambda r: is_b0(r) and r["ask"] >= 0.93 - 1e-12),
        ("F_ASK_LE_93", "B0 + lower ask ceiling to 0.93", lambda r: is_b0(r) and r["ask"] <= 0.93 + 1e-12),
        ("F_QMIN_20_180", "B0 + quote 20-180 min before start (CLA-802 lead window)", lambda r: is_b0(r) and 20.0 <= r["quote_minutes_before_start"] <= 180.0),
        ("F_QMIN_LE_90", "B0 + quote <= 90 min before start", lambda r: is_b0(r) and r["quote_minutes_before_start"] <= 90.0),
        ("F_QMIN_GE_30", "B0 + quote >= 30 min before start", lambda r: is_b0(r) and r["quote_minutes_before_start"] >= 30.0),
        ("F_ADD_PLAYER_NO", "B0 + add player_no ceilings 0.90-0.95 (normally out of compliant family set)", lambda r: is_b0(r) or (r["leg_type"] == "player_no" and 0.90 - 1e-12 <= r["ask"] <= 0.95 + 1e-12 and (r["ask"] - r["bid"]) <= 0.02 + 1e-12 and 10.0 <= r["quote_minutes_before_start"] <= 360.0)),
        ("F_ADD_PLAYER_YES_PROXY", "B0 + add player_yes 0.90-0.95 as hypothetical protected star floor (*PROT absent; counterfactual only)", lambda r: is_b0(r) or (r["leg_type"] == "player_yes" and 0.90 - 1e-12 <= r["ask"] <= 0.95 + 1e-12 and (r["ask"] - r["bid"]) <= 0.02 + 1e-12 and 10.0 <= r["quote_minutes_before_start"] <= 360.0)),
        ("F_ADD_BOTH_PROPS", "B0 + add both player_no and hypothetical player_yes 0.90-0.95", lambda r: is_b0(r) or (r["leg_type"] in ("player_no", "player_yes") and 0.90 - 1e-12 <= r["ask"] <= 0.95 + 1e-12 and (r["ask"] - r["bid"]) <= 0.02 + 1e-12 and 10.0 <= r["quote_minutes_before_start"] <= 360.0)),
        ("F_EXCLUDE_TAIL_TOTAL_NO", "B0 + drop tail-total NO booster", lambda r: is_b0(r) and not (r["leg_type"] == "game_total" and r["side"] == "no")),
    ]
    return variants


def build_slip_variants() -> list[tuple[str, str, Callable[[dict[str, Any]], bool], int]]:
    return [
        ("D_CAP1", "B0 daily 16-leg slip, max 1 leg per game (independent-cap counterfactual)", is_b0, 1),
        ("D_CAP2", "B0 daily 16-leg slip, max 2 legs per game (CLA-802 live baseline proxy)", is_b0, 2),
        ("D_CAP3", "B0 daily 16-leg slip, max 3 legs per game (CLA-802 D802-1 shadow proxy)", is_b0, 3),
        ("D_CAP2_TIGHT", "B0 + spread<=0.01, cap 2 per game", lambda r: is_b0(r) and (r["ask"] - r["bid"]) <= 0.01 + 1e-12, 2),
        ("D_CAP2_NO_YES", "B0 NO boosters only, cap 2 per game", lambda r: is_b0(r) and r["side"] == "no", 2),
        ("D_CAP3_NO_YES", "B0 NO boosters only, cap 3 per game", lambda r: is_b0(r) and r["side"] == "no", 3),
    ]


def compare_sets(var_sel: list[dict[str, Any]], base_sel: list[dict[str, Any]]) -> dict[str, Any]:
    var_ids = {r["row_id"] for r in var_sel}
    base_ids = {r["row_id"] for r in base_sel}
    var_by = {r["row_id"]: r for r in var_sel}
    base_by = {r["row_id"]: r for r in base_sel}
    added = var_ids - base_ids
    removed = base_ids - var_ids
    return {
        "added_legs": len(added),
        "added_winners": sum(var_by[i]["outcome_hit"] for i in added),
        "added_losers": sum(1 - var_by[i]["outcome_hit"] for i in added),
        "removed_legs": len(removed),
        "removed_winners": sum(base_by[i]["outcome_hit"] for i in removed),
        "removed_losers": sum(1 - base_by[i]["outcome_hit"] for i in removed),
    }


def slip_from_candidates(cands: list[dict[str, Any]], sport: str, date: str, split: str,
                         variant: str, cap: int) -> dict[str, Any] | None:
    ordered = sorted(cands, key=lambda r: (-r["mid"], r["spread"], r["kalshi_ticker"], r["side"], r["row_id"]))
    chosen: list[dict[str, Any]] = []
    per_game: Counter[str] = Counter()
    for r in ordered:
        if per_game[r["game"]] >= cap:
            continue
        chosen.append(r)
        per_game[r["game"]] += 1
        if len(chosen) == DABBLE_LEGS:
            break
    if len(chosen) < DABBLE_LEGS:
        return None
    asks = [r["ask"] for r in chosen]
    fees = [r["fee"] for r in chosen]
    hits = sum(r["outcome_hit"] for r in chosen)
    prod_ask = 1.0
    gross_mult = 1.0
    net_mult = 1.0
    for a, f in zip(asks, fees):
        prod_ask *= a
        gross_mult *= 1.0 / a
        net_mult *= 1.0 / (a + f)
    all_hit = 1 if hits == DABBLE_LEGS else 0
    return {
        "slip_id": f"{sport}_{date}_{variant}",
        "sport": sport,
        "date": date,
        "split": split,
        "variant": variant,
        "cap_per_game": cap,
        "n_legs": DABBLE_LEGS,
        "hits": hits,
        "misses": DABBLE_LEGS - hits,
        "all_hit": all_hit,
        "leg_hit_rate": hits / DABBLE_LEGS,
        "mean_ask": sum(asks) / DABBLE_LEGS,
        "expected_hits_mid_price": sum(asks),
        "product_ask": prod_ask,
        "gross_multiplier": gross_mult,
        "net_multiplier": net_mult,
        "fee_efficiency": net_mult / gross_mult,
        "brier": sum((r["outcome_hit"] - r["ask"]) ** 2 for r in chosen) / DABBLE_LEGS,
        "profit_per_dollar": (net_mult if all_hit else 0.0) - 1.0,
        "max_legs_in_one_game": max(per_game.values()),
        "games": len(per_game),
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
                split = split_of(date)
                slip = slip_from_candidates(cands, sport, date, split, vid, cap)
                if slip is not None:
                    slips.append(slip)
            for split in SPLITS:
                month_slips = [s for s in slips if s["sport"] == sport and s["variant"] == vid and s["split"] == split]
                all_legs = [r for r in srows if r["split"] == split and pred(r)]
                # leg-level metrics for eligible legs (not only those picked) plus picked legs
                picked_ids: set[int] = set()
                for s in month_slips:
                    picked_ids.update(int(x) for x in s["leg_row_ids"].split(",") if x)
                picked = [r for r in srows if r["row_id"] in picked_ids]
                m = metrics(picked)
                n_slips = len(month_slips)
                slip_hits = sum(s["all_hit"] for s in month_slips)
                profits = [s["profit_per_dollar"] for s in month_slips]
                se_slip = cluster_se(profits, [s["date"] for s in month_slips])
                mean_profit = sum(profits) / n_slips if n_slips else None
                summaries.append(
                    {
                        "sport": sport,
                        "variant": vid,
                        "description": desc,
                        "cap_per_game": cap,
                        "split": split,
                        "n_slips": n_slips,
                        "slip_hits": slip_hits,
                        "slip_hit_rate": slip_hits / n_slips if n_slips else None,
                        "leg_n": m["n_legs"],
                        "leg_hit_rate": m["hit_rate"],
                        "mean_ask": m["mean_ask"],
                        "mean_fee": m["mean_fee"],
                        "calibration_gap": m["calibration_gap"],
                        "brier": m["brier"],
                        "se_profit_game": m["se_profit_game"],
                        "se_profit_date": m["se_profit_date"],
                        "se_profit_max": m["se_profit_max"],
                        "t_stat_profit_leg": m["t_stat_profit"],
                        "net_profit_leg": m["net_profit"],
                        "expected_hits_mean": sum(s["expected_hits_mid_price"] for s in month_slips) / n_slips if n_slips else None,
                        "hits_mean": sum(s["hits"] for s in month_slips) / n_slips if n_slips else None,
                        "expected_all_hit_mean": sum(s["product_ask"] for s in month_slips) / n_slips if n_slips else None,
                        "realized_vs_expected_all_hit": (
                            sum(s["all_hit"] for s in month_slips) / sum(s["product_ask"] for s in month_slips)
                            if n_slips and sum(s["product_ask"] for s in month_slips) > 0 else None
                        ),
                        "mean_gross_multiplier": sum(s["gross_multiplier"] for s in month_slips) / n_slips if n_slips else None,
                        "mean_net_multiplier": sum(s["net_multiplier"] for s in month_slips) / n_slips if n_slips else None,
                        "mean_fee_efficiency": sum(s["fee_efficiency"] for s in month_slips) / n_slips if n_slips else None,
                        "slip_profit_per_dollar": mean_profit,
                        "slip_se_date": se_slip,
                        "slip_t": None,
                        "eligible_legs_n": metrics(all_legs)["n_legs"],
                    }
                )
                if n_slips and se_slip and se_slip > 0:
                    summaries[-1]["slip_t"] = mean_profit / se_slip
    return slips, summaries


def pair_independence(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for sport in CORE:
        for split in SPLITS:
            sel = [r for r in rows if r["sport"] == sport and r["split"] == split and r["b0"]]
            if len(sel) < 2:
                continue
            by_game: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for r in sel:
                by_game[r["game"]].append(r)
            def pair_cat(a: dict[str, Any], b: dict[str, Any]) -> str:
                if a["side"] == b["side"] == "no":
                    return "no_no"
                if a["side"] == b["side"] == "yes":
                    return "yes_yes"
                return "mixed"

            def empty_cat() -> dict[str, float]:
                return {"n": 0.0, "joint": 0.0, "prod_ask": 0.0}

            same_cats = {k: empty_cat() for k in ("all", "no_no", "yes_yes", "mixed")}
            for g, grp in by_game.items():
                if len(grp) < 2:
                    continue
                for a, b in combinations(grp, 2):
                    cat = pair_cat(a, b)
                    for key in ("all", cat):
                        same_cats[key]["n"] += 1
                        same_cats[key]["joint"] += a["outcome_hit"] * b["outcome_hit"]
                        same_cats[key]["prod_ask"] += a["ask"] * b["ask"]
            # deterministic cross-game pairs: stride through sorted rows, skip same game, dedupe
            ordered = sorted(sel, key=lambda r: (r["date"], r["game"], r["kalshi_ticker"], r["side"], r["row_id"]))
            n = len(ordered)
            cross_cats = {k: empty_cat() for k in ("all", "no_no", "yes_yes", "mixed")}
            seen_pairs: set[tuple[int, int]] = set()
            stride = max(1, n // 2)
            for offset in (stride, max(1, stride // 2), max(1, stride // 3)):
                for i in range(n):
                    j = (i + offset) % n
                    if i == j or ordered[i]["game"] == ordered[j]["game"]:
                        continue
                    key = (min(ordered[i]["row_id"], ordered[j]["row_id"]), max(ordered[i]["row_id"], ordered[j]["row_id"]))
                    if key in seen_pairs:
                        continue
                    seen_pairs.add(key)
                    cat = pair_cat(ordered[i], ordered[j])
                    for ck in ("all", cat):
                        cross_cats[ck]["n"] += 1
                        cross_cats[ck]["joint"] += ordered[i]["outcome_hit"] * ordered[j]["outcome_hit"]
                        cross_cats[ck]["prod_ask"] += ordered[i]["ask"] * ordered[j]["ask"]
                    if cross_cats["all"]["n"] >= 5000:
                        break
                if cross_cats["all"]["n"] >= 5000:
                    break
            row = {"sport": sport, "split": split, "n_rows_b0": len(sel), "n_games": len(by_game)}
            for prefix, cats in (("same", same_cats), ("cross", cross_cats)):
                for cname, vals in cats.items():
                    cnt = vals["n"]
                    row[f"{prefix}_{cname}_pairs"] = int(cnt)
                    row[f"{prefix}_{cname}_joint_hit_rate"] = vals["joint"] / cnt if cnt else None
                    row[f"{prefix}_{cname}_implied_product_ask"] = vals["prod_ask"] / cnt if cnt else None
                    row[f"{prefix}_{cname}_excess_vs_ask"] = (vals["joint"] - vals["prod_ask"]) / cnt if cnt else None
            out.append(row)
    return out


def combo_efficiency(rows: list[dict[str, Any]], slip_summaries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for sport in CORE:
        for split in SPLITS:
            sel = [r for r in rows if r["sport"] == sport and r["split"] == split and r["b0"]]
            m = metrics(sel)
            if m["n_legs"] == 0:
                continue
            a = m["mean_ask"]
            f = m["mean_fee"]
            p = m["hit_rate"]
            d2 = next(
                (s for s in slip_summaries if s["sport"] == sport and s["split"] == split and s["variant"] == "D_CAP2"),
                None,
            )
            out.append(
                {
                    "sport": sport,
                    "split": split,
                    "b0_n": m["n_legs"],
                    "b0_hit_rate": p,
                    "mean_ask": a,
                    "mean_fee": f,
                    "fee_drag_per_leg": f / a if a else None,
                    "fee_efficiency_16_legs": (a / (a + f)) ** 16 if a + f else None,
                    "gross_multiplier_16_at_mean_ask": (1.0 / a) ** 16 if a else None,
                    "net_multiplier_16_at_mean_ask_fee": (1.0 / (a + f)) ** 16 if a + f else None,
                    "implied_all_hit_16_at_ask": a ** 16 if a else None,
                    "estimated_all_hit_16_at_hit_rate": p ** 16 if p else None,
                    "calibration_multiplier_ratio_16": ((p / a) ** 16) if a and p else None,
                    "ladder_max_legs_100x": math.floor(math.log(0.01) / math.log(p)) if 0 < p < 1 else None,
                    "ladder_max_legs_250x": math.floor(math.log(0.004) / math.log(p)) if 0 < p < 1 else None,
                    "ladder_max_legs_500x": math.floor(math.log(0.002) / math.log(p)) if 0 < p < 1 else None,
                    "ladder_max_legs_1000x": math.floor(math.log(0.001) / math.log(p)) if 0 < p < 1 else None,
                    "cap2_slips": d2["n_slips"] if d2 else 0,
                    "cap2_slip_hit_rate": d2["slip_hit_rate"] if d2 else None,
                    "cap2_realized_vs_expected_all_hit": d2["realized_vs_expected_all_hit"] if d2 else None,
                    "cap2_fee_efficiency": d2["mean_fee_efficiency"] if d2 else None,
                }
            )
    return out


def postmortem_audit(rows: list[dict[str, Any]], qa: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []

    def add(metric: str, value: Any, detail: str = "") -> None:
        out.append({"metric": metric, "value": value, "detail": detail})

    add("raw_rows", qa["raw_rows"])
    add("kept_rows", qa["kept_rows"])
    add("excluded_rows", qa["excluded_rows"])
    add("unsupported_sport_rows", qa["unsupported_sport_rows"])
    add("after_date_cap_rows", qa["after_date_cap_rows"])
    add("ticker_sport_mismatch_rows", qa["ticker_sport_mismatch_rows"])
    add("ticker_prefix_conflicts", len(qa["ticker_prefix_conflicts"]))
    add("protected_tag_present_rows", qa["protected_tag_present_rows"], "exact *PROT tag required for YES player props; absent in file")
    add("prot_substring_rows", qa["prot_substring_rows"], "player surname Protas, not a protect tag")
    add("duplicate_quote_rows", qa["duplicate_quote_rows"])
    # v1-D1 style defect: player-only injury check on game lines
    game_lines = [r for r in rows if r["leg_type"] in ("game_total", "game_team")]
    gl_missing_player = sum(1 for r in game_lines if not r["player"])
    b0 = [r for r in rows if r["b0"]]
    b0_missing_player = sum(1 for r in b0 if not r["player"])
    add("game_line_rows", len(game_lines))
    add("game_line_rows_missing_player", gl_missing_player,
        "V1-D1: player-only news check would block these game lines")
    add("b0_rows_missing_player", b0_missing_player,
        "V1-D1: player-only news check would block every B0 game-line leg")
    add("b0_rows_missing_player_share", b0_missing_player / len(b0) if b0 else None)
    add("player_prop_rows_missing_player", sum(1 for r in rows if r["leg_type"].startswith("player_") and not r["player"]))
    add("b0_rows_missing_team", sum(1 for r in b0 if not r["team"]))
    add("game_total_rows_missing_team", sum(1 for r in rows if r["leg_type"] == "game_total" and not r["team"]),
        "game totals are game-level markets with empty team field in this feed")
    add("game_team_rows_missing_team", sum(1 for r in rows if r["leg_type"] == "game_team" and not r["team"]))
    add("b0_game_total_rows_missing_team", sum(1 for r in b0 if r["leg_type"] == "game_total" and not r["team"]))
    add("b0_game_team_rows_missing_team", sum(1 for r in b0 if r["leg_type"] == "game_team" and not r["team"]))
    # quote window defects
    qmins = [r["quote_minutes_before_start"] for r in rows]
    add("qmin_min", min(qmins) if qmins else None)
    add("qmin_max", max(qmins) if qmins else None)
    add("qmin_le_0_rows", sum(1 for q in qmins if q <= 0))
    add("qmin_lt_10_rows", sum(1 for q in qmins if q < 10))
    add("qmin_gt_360_rows", sum(1 for q in qmins if q > 360))
    # spreads / crossed books / whole cents
    spreads = Counter(round(r["spread"], 4) for r in rows)
    add("spread_width_counts", json.dumps(dict(sorted(spreads.items()))))
    add("crossed_or_locked_rows", sum(1 for r in rows if r["bid"] >= r["ask"]))
    non_cent = sum(1 for r in rows if abs(r["bid"] * 100 - round(r["bid"] * 100)) > 1e-9 or abs(r["ask"] * 100 - round(r["ask"] * 100)) > 1e-9)
    add("non_whole_cent_quotes", non_cent)
    # V1-D2 float 2c trap on quote grid
    grid = [round(0.85 + i / 100.0, 2) for i in range(11)]
    grid_total = 0
    grid_missed_float = 0
    for a, b in combinations(grid, 2):
        if b - a <= 0.020000000001 and b - a >= 0.019999999999:
            grid_total += 1
            if not (abs(b - a) >= 0.02):
                grid_missed_float += 1
    add("float_2c_grid_pairs_total", grid_total)
    add("float_2c_grid_pairs_missed_by_float_ge_0.02", grid_missed_float,
        "V1-D2: exact 2c moves between whole-cent quotes that float comparison misses")
    # half-cent mid grid from actual rows
    mid_hc_vals = sorted({int(round((r["bid"] + r["ask"]) * 100)) for r in rows})
    mid_total = 0
    mid_missed = 0
    for a, b in combinations(mid_hc_vals, 2):
        if b - a == 4:
            mid_total += 1
            if not (abs(b / 200.0 - a / 200.0) >= 0.02):
                mid_missed += 1
    add("float_2c_mid_ticks_total", mid_total)
    add("float_2c_mid_ticks_missed_by_float_ge_0.02", mid_missed,
        "V1-D2 on actual half-cent mid grid; integer half-cents fix gives 0 misses")
    # integer half-cent fix check
    fix_missed = sum(1 for a, b in combinations(mid_hc_vals, 2) if b - a == 4 and abs((b - a) / 2.0) < 2.0)
    add("integer_half_cent_2c_misses", fix_missed)
    # clustering and game density
    by_sport_game = Counter((r["sport"], r["game"]) for r in rows)
    b0_by_sport_game = Counter((r["sport"], r["game"]) for r in b0)
    add("legs_per_game_mean", sum(by_sport_game.values()) / len(by_sport_game) if by_sport_game else None)
    add("legs_per_game_max", max(by_sport_game.values()) if by_sport_game else None)
    add("b0_legs_per_game_mean", sum(b0_by_sport_game.values()) / len(b0_by_sport_game) if b0_by_sport_game else None)
    add("b0_legs_per_game_max", max(b0_by_sport_game.values()) if b0_by_sport_game else None)
    add("b0_same_game_pairs", sum(v * (v - 1) // 2 for v in b0_by_sport_game.values()))
    # no named ticket exports present
    add("ticket_level_exports_present", 0, "research/claude_handoff CSVs are not present in this cloud worktree; graded legs are the postmortem corpus")
    return out


LEDGER_FIELDS = [
    "scope", "sport", "variant", "description", "split", "n_legs", "n_games", "n_dates",
    "n_slips", "slip_hits", "slip_hit_rate", "leg_hit_rate", "expected_all_hit_mean",
    "hit_rate", "mean_ask", "mean_fee", "calibration_gap", "net_profit", "brier",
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
    write_csv(
        out_dir / "failure_modes.csv",
        [
            "sport", "split", "dimension", "key", "n", "games", "dates", "hit_rate", "mean_ask",
            "calibration_gap", "net_profit", "brier", "misses", "winners", "excess_misses_vs_ask",
            "b0_included_n", "b0_included_hit", "b0_included_misses",
            "b0_included_excess_misses_vs_ask", "b0_excluded_n", "b0_excluded_hit",
            "b0_excluded_winners", "b0_excluded_losers",
        ],
        failure_rows(rows),
    )
    # Leg rules and counterfactual fixes
    leg_variants = build_leg_variants()
    base_by_sport_split = {
        (sport, split): [r for r in rows if r["sport"] == sport and r["split"] == split and is_b0(r)]
        for sport in CORE for split in SPLITS
    }
    leg_results: dict[tuple[str, str, str], dict[str, Any]] = {}
    leg_selection: dict[str, Any] = {}
    ledger_rows: list[dict[str, Any]] = []
    for sport in CORE:
        srows = [r for r in rows if r["sport"] == sport]
        s_by_split = {sp: [r for r in srows if r["split"] == sp] for sp in SPLITS}
        for vid, desc, pred in leg_variants:
            for split in SPLITS:
                sel = [r for r in s_by_split[split] if pred(r)]
                m = metrics(sel)
                base = base_by_sport_split[(sport, split)]
                bm = metrics(base)
                cmp = compare_sets(sel, base)
                leg_results[(sport, vid, split)] = {
                    "metrics": m,
                    "base_metrics": bm,
                    "delta_hit_rate": (
                        m["hit_rate"] - bm["hit_rate"] if m["hit_rate"] is not None and bm["hit_rate"] is not None else None
                    ),
                    "delta_net_profit": (
                        m["net_profit"] - bm["net_profit"] if m["net_profit"] is not None and bm["net_profit"] is not None else None
                    ),
                    "delta_brier": (
                        m["brier"] - bm["brier"] if m["brier"] is not None and bm["brier"] is not None else None
                    ),
                    "cmp": cmp,
                }
        elig = []
        for vid, desc, _pred in leg_variants:
            if vid == "B0":
                continue
            if (sport, vid, "train") in leg_results:
                m = leg_results[(sport, vid, "train")]["metrics"]
                if passes_train_gate(m):
                    elig.append((vid, m))
        winner = None
        if elig:
            elig.sort(key=lambda x: (x[1]["brier"], -(x[1]["t_stat_profit"] or 0.0), x[0]))
            winner = elig[0][0]
        leg_selection[sport] = {
            "train_n": len(s_by_split["train"]),
            "train_games": len({r["game"] for r in s_by_split["train"]}),
            "train_dates": len({r["date"] for r in s_by_split["train"]}),
            "train_eligible": [v for v, _ in elig],
            "selected_train": winner,
        }
    # Slips
    slip_variants = build_slip_variants()
    slips, slip_summaries = evaluate_slips(rows, slip_variants)
    # Save slips csv
    write_csv(
        out_dir / "dabble_slips.csv",
        [
            "slip_id", "sport", "date", "split", "variant", "cap_per_game", "n_legs", "hits",
            "misses", "all_hit", "leg_hit_rate", "mean_ask", "expected_hits_mid_price",
            "product_ask", "gross_multiplier", "net_multiplier", "fee_efficiency", "brier",
            "profit_per_dollar", "max_legs_in_one_game", "games", "leg_row_ids",
        ],
        slips,
    )
    # Unified variant ledger: leg rules then slips
    for sport in CORE:
        for vid, desc, _pred in leg_variants:
            for split in SPLITS:
                res = leg_results[(sport, vid, split)]
                m = res["metrics"]
                is_sel = vid == leg_selection[sport]["selected_train"]
                ledger_rows.append(
                    {
                        "scope": "leg_rule",
                        "sport": sport,
                        "variant": vid,
                        "description": desc,
                        "split": split,
                        "n_legs": m["n_legs"],
                        "n_games": m["n_games"],
                        "n_dates": m["n_dates"],
                        "hit_rate": m["hit_rate"],
                        "leg_hit_rate": m["hit_rate"],
                        "mean_ask": m["mean_ask"],
                        "mean_fee": m["mean_fee"],
                        "calibration_gap": m["calibration_gap"],
                        "net_profit": m["net_profit"],
                        "brier": m["brier"],
                        "se_profit_game": m["se_profit_game"],
                        "se_profit_date": m["se_profit_date"],
                        "se_profit_max": m["se_profit_max"],
                        "t_stat_profit": m["t_stat_profit"],
                        "delta_vs_baseline_hit_rate": res["delta_hit_rate"],
                        "delta_vs_baseline_net_profit": res["delta_net_profit"],
                        "delta_vs_baseline_brier": res["delta_brier"],
                        **res["cmp"],
                        "train_eligible": vid in leg_selection[sport]["train_eligible"],
                        "selected_train": is_sel,
                        "notes": "counterfactual fix; selection only if selected_train on train" if vid != "B0" else "baseline compliant game-line universe",
                    }
                )
    for ss in slip_summaries:
        # Build unified row for slip summary
        ledger_rows.append(
            {
                "scope": "dabble16_slip",
                "sport": ss["sport"],
                "variant": ss["variant"],
                "description": ss["description"],
                "split": ss["split"],
                "n_legs": ss["leg_n"],
                "n_games": "",
                "n_dates": ss["n_slips"],
                "n_slips": ss["n_slips"],
                "slip_hits": ss["slip_hits"],
                "slip_hit_rate": ss["slip_hit_rate"],
                "leg_hit_rate": ss["leg_hit_rate"],
                "expected_all_hit_mean": ss["expected_all_hit_mean"],
                "hit_rate": ss["leg_hit_rate"],
                "mean_ask": ss["mean_ask"],
                "mean_fee": ss["mean_fee"],
                "calibration_gap": ss["calibration_gap"],
                "net_profit": ss["net_profit_leg"],
                "brier": ss["brier"],
                "se_profit_game": ss["se_profit_game"],
                "se_profit_date": ss["se_profit_date"],
                "se_profit_max": ss["se_profit_max"],
                "t_stat_profit": ss["t_stat_profit_leg"],
                "mean_gross_multiplier": ss["mean_gross_multiplier"],
                "mean_net_multiplier": ss["mean_net_multiplier"],
                "fee_efficiency": ss["mean_fee_efficiency"],
                "slip_expected_vs_realized_ratio": ss["realized_vs_expected_all_hit"],
                "slip_profit_per_dollar": ss["slip_profit_per_dollar"],
                "slip_se_date": ss["slip_se_date"],
                "slip_t": ss["slip_t"],
                "train_eligible": False,
                "selected_train": False,
                "notes": f"cap_per_game={ss['cap_per_game']}; eligible_legs={ss['eligible_legs_n']}; expected_hits_mean={fmt(ss['expected_hits_mean'])}; hits_mean={fmt(ss['hits_mean'])}",
            }
        )
    write_csv(out_dir / "variant_ledger.csv", LEDGER_FIELDS, ledger_rows)
    # Pair independence
    pairs = pair_independence(rows)
    pair_fields = ["sport", "split", "n_rows_b0", "n_games"]
    for prefix in ("same", "cross"):
        for cname in ("all", "no_no", "yes_yes", "mixed"):
            pair_fields += [
                f"{prefix}_{cname}_pairs", f"{prefix}_{cname}_joint_hit_rate",
                f"{prefix}_{cname}_implied_product_ask", f"{prefix}_{cname}_excess_vs_ask",
            ]
    write_csv(out_dir / "pair_independence.csv", pair_fields, pairs)
    # Combo efficiency
    combo = combo_efficiency(rows, slip_summaries)
    write_csv(
        out_dir / "combo_efficiency.csv",
        [
            "sport", "split", "b0_n", "b0_hit_rate", "mean_ask", "mean_fee", "fee_drag_per_leg",
            "fee_efficiency_16_legs", "gross_multiplier_16_at_mean_ask",
            "net_multiplier_16_at_mean_ask_fee", "implied_all_hit_16_at_ask",
            "estimated_all_hit_16_at_hit_rate", "calibration_multiplier_ratio_16",
            "ladder_max_legs_100x", "ladder_max_legs_250x", "ladder_max_legs_500x",
            "ladder_max_legs_1000x", "cap2_slips", "cap2_slip_hit_rate",
            "cap2_realized_vs_expected_all_hit", "cap2_fee_efficiency",
        ],
        combo,
    )
    # Audit
    audit = postmortem_audit(rows, qa)
    write_csv(out_dir / "postmortem_audit.csv", ["metric", "value", "detail"], audit)
    summary = {
        "dataset": {"path": str(path), "source": source, "sha256": digest, "sha_ok": digest == EXPECTED_SHA},
        "qa": qa,
        "split_definitions": {
            "train": "date <= 2026-09-30", "test": "2026-10-01..2026-11-30",
            "holdout": "2026-12-01..2026-12-26", "cap": DATE_CAP,
        },
        "constants": {
            "fee_rate": FEE_RATE, "b0_min_ask": B0_MIN_ASK, "b0_max_ask": B0_MAX_ASK,
            "b0_max_spread": B0_MAX_SPREAD, "b0_qmin": [B0_QMIN_MIN, B0_QMIN_MAX],
            "dabble_legs": DABBLE_LEGS, "train_min_n": MIN_TRAIN_N,
            "train_min_games": MIN_TRAIN_GAMES, "train_min_dates": MIN_TRAIN_DATES,
            "train_min_gap": TRAIN_MIN_GAP, "train_min_t": TRAIN_MIN_T, "forward_t": FORWARD_T,
        },
        "leg_selection": leg_selection,
        "leg_variant_results": {
            f"{sport}|{vid}|{split}": leg_results[(sport, vid, split)]
            for sport in CORE for vid, _d, _p in leg_variants for split in SPLITS
        },
        "slip_summaries": slip_summaries,
        "pair_independence": pairs,
        "combo_efficiency": combo,
        "audit": {row["metric"]: row["value"] for row in audit},
        "split_counts": {
            sport: {
                split: {
                    "n": len([r for r in rows if r["sport"] == sport and r["split"] == split]),
                    "games": len({r["game"] for r in rows if r["sport"] == sport and r["split"] == split}),
                    "dates": len({r["date"] for r in rows if r["sport"] == sport and r["split"] == split}),
                    "b0_n": len([r for r in rows if r["sport"] == sport and r["split"] == split and r["b0"]]),
                    "b0_metrics": metrics([r for r in rows if r["sport"] == sport and r["split"] == split and r["b0"]]),
                }
                for split in SPLITS
            }
            for sport in CORE
        },
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    print("DATASET", path)
    print("SOURCE", source, "SHA_OK", digest == EXPECTED_SHA, digest)
    print("QA", json.dumps(qa, sort_keys=True))
    print("SPLIT_COUNTS_B0")
    for sport in CORE:
        for split in SPLITS:
            sc = summary["split_counts"][sport][split]
            if sc["n"]:
                m = sc["b0_metrics"]
                print(
                    sport, split, "all_n", sc["n"], "b0_n", sc["b0_n"],
                    "b0_games", m["n_games"], "b0_dates", m["n_dates"],
                    "b0_hit", fmt(m["hit_rate"]), "ask", fmt(m["mean_ask"]),
                    "gap", fmt(m["calibration_gap"]), "profit", fmt(m["net_profit"]),
                    "brier", fmt(m["brier"]), "t", fmt(m["t_stat_profit"]),
                    "misses", m["misses"], "excess_miss_vs_ask", fmt(m["excess_misses_vs_ask"], 2),
                )
    print("LEG_SELECTION")
    for sport in CORE:
        print(sport, json.dumps(leg_selection[sport], sort_keys=True))
    print("LEG_VARIANTS_TEST_HOLDOUT")
    for sport in CORE:
        for vid, _d, _p in leg_variants:
            for split in ("test", "holdout"):
                m = leg_results[(sport, vid, split)]["metrics"]
                if m["n_legs"]:
                    print(
                        sport, vid, split, "n", m["n_legs"], "hit", fmt(m["hit_rate"]),
                        "gap", fmt(m["calibration_gap"]), "profit", fmt(m["net_profit"]),
                        "t", fmt(m["t_stat_profit"]),
                        "dHit", fmt(leg_results[(sport, vid, split)]["delta_hit_rate"]),
                        "dProfit", fmt(leg_results[(sport, vid, split)]["delta_net_profit"]),
                    )
    print("FAILURE_BY_CLASS")
    fr = failure_rows(rows)
    for row in fr:
        if row["dimension"] == "leg_class" and row["split"] in ("test", "holdout") and (
            row["b0_included_n"] > 0 or row["key"] in ("protected_star_floor_yes", "player_no_ceiling")
        ):
            print(
                row["sport"], row["split"], row["key"], "n", row["n"],
                "hit", fmt(row["hit_rate"]), "ask", fmt(row["mean_ask"]),
                "gap", fmt(row["calibration_gap"]), "b0_inc", row["b0_included_n"],
                "b0_misses", row["b0_included_misses"],
                "b0_excl_winners", row["b0_excluded_winners"],
            )
    print("SLIP_SUMMARY")
    for ss in slip_summaries:
        if ss["n_slips"] or ss["variant"] in ("D_CAP2", "D_CAP3"):
            print(
                ss["sport"], ss["variant"], ss["split"], "slips", ss["n_slips"],
                "slip_hits", ss["slip_hits"], "slip_hit_rate", fmt(ss["slip_hit_rate"]),
                "leg_n", ss["leg_n"], "leg_hit", fmt(ss["leg_hit_rate"]),
                "mean_ask", fmt(ss["mean_ask"]), "gap", fmt(ss["calibration_gap"]),
                "expected_all_hit", fmt(ss["expected_all_hit_mean"]),
                "realized/expected", fmt(ss["realized_vs_expected_all_hit"]),
                "gross_mult", fmt(ss["mean_gross_multiplier"], 2),
                "net_mult", fmt(ss["mean_net_multiplier"], 2),
                "fee_eff", fmt(ss["mean_fee_efficiency"]),
                "profit_$1", fmt(ss["slip_profit_per_dollar"]), "slip_t", fmt(ss["slip_t"]),
            )
    print("PAIR_INDEPENDENCE")
    for p in pairs:
        if p["split"] in ("test", "holdout"):
            print(
                p["sport"], p["split"],
                "same_all", p["same_all_pairs"], fmt(p["same_all_joint_hit_rate"]),
                fmt(p["same_all_implied_product_ask"]), fmt(p["same_all_excess_vs_ask"]),
                "same_no_no", p["same_no_no_pairs"], fmt(p["same_no_no_joint_hit_rate"]),
                fmt(p["same_no_no_excess_vs_ask"]),
                "same_yes_yes", p["same_yes_yes_pairs"], fmt(p["same_yes_yes_joint_hit_rate"]),
                fmt(p["same_yes_yes_excess_vs_ask"]),
                "same_mixed", p["same_mixed_pairs"], fmt(p["same_mixed_excess_vs_ask"]),
                "cross_all", p["cross_all_pairs"], fmt(p["cross_all_excess_vs_ask"]),
            )
    print("COMBO_EFFICIENCY")
    for c in combo:
        if c["split"] in ("test", "holdout"):
            print(
                c["sport"], c["split"], "hit", fmt(c["b0_hit_rate"]), "ask", fmt(c["mean_ask"]),
                "fee", fmt(c["mean_fee"], 5), "fee16", fmt(c["fee_efficiency_16_legs"]),
                "gross16", fmt(c["gross_multiplier_16_at_mean_ask"], 2),
                "net16", fmt(c["net_multiplier_16_at_mean_ask_fee"], 2),
                "cal_ratio16", fmt(c["calibration_multiplier_ratio_16"]),
                "maxlegs", c["ladder_max_legs_100x"], c["ladder_max_legs_250x"],
                c["ladder_max_legs_500x"], c["ladder_max_legs_1000x"],
                "cap2_slips", c["cap2_slips"], "cap2_real/exp", fmt(c["cap2_realized_vs_expected_all_hit"]),
            )
    print("AUDIT")
    for row in audit:
        print(row["metric"], "=", row["value"], row["detail"])
    print("WROTE", out_dir / "variant_ledger.csv", "rows", len(ledger_rows))
    print("WROTE", out_dir / "failure_modes.csv")
    print("WROTE", out_dir / "dabble_slips.csv", "rows", len(slips))
    print("WROTE", out_dir / "pair_independence.csv", "rows", len(pairs))
    print("WROTE", out_dir / "combo_efficiency.csv", "rows", len(combo))
    print("WROTE", out_dir / "postmortem_audit.csv", "rows", len(audit))
    print("WROTE", out_dir / "summary.json")


if __name__ == "__main__":
    main()

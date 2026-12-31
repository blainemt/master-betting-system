#!/usr/bin/env python3
"""CLA-819 leg-selection rules for Kalshi ladders and Dabble 16-leg slips.

Research/spec/prototype only. Standard library only. No database/network.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = Path(__file__).resolve().parent
DATA_NAME = "kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz"
EXPECTED_SHA = "1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28"
LEDGER_PATH = OUT_DIR / "variant_ledger.csv"

CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
RESEARCH_ONLY_SPORTS = {"NCAAB"}
SPORT_PREFIXES = {
    "NBA": ("KXNBA",), "NFL": ("KXNFL",), "NHL": ("KXNHL",),
    "NCAAB": ("KXNCAAMB",), "NCAAF": ("KXNCAAF",), "MLB": ("KXMLB",),
}
MAX_DATE = "2026-12-26"
TRAIN_END = "2026-09-30"
TEST_END = "2026-11-30"
FEE_RATE = 0.07
YES_PROP_FLOOR = 0.96
ORDINARY_MID_FLOOR = 0.90
ORDINARY_WIDTH_C = 5.0
FRESH_PROP_MIN = 30.0
FRESH_GAME_MIN = 120.0
PROP_FLOOR_KEEP_COUNT = 0
DABBLE_LEGS = 16
DABBLE_PER_GAME_CAP = 3
DABBLE_BOOSTER_CAP = 2
PAPER_STAKE = 1.0
AUTO_CASH_OUT = False
LADDER_TARGETS = (100, 250, 500, 1000)
EXPOSURE_CAPS = {
    "per_ticket_dollars": 1.00,
    "per_player_dollars": 1.00,
    "per_game_dollars": 2.00,
    "per_sport_dollars": 10.00,
    "per_slate_dollars": 20.00,
    "total_open_dollars": 50.00,
}

LEDGER_FIELDS = [
    "variant_id", "variant_label", "kind", "sport", "split",
    "n", "n_games", "n_dates", "hit_rate", "mean_p", "calib_gap",
    "brier", "ece", "mean_ask", "net_profit",
    "se_gap_game", "se_gap_date", "se_gap_max", "t_gap",
    "se_profit_game", "se_profit_date", "se_profit_max", "t_profit",
    "mean_mult_fair", "selected_on_train", "verdict", "notes",
]


def locate_dataset() -> Path:
    candidates = [
        ROOT / "inbox" / DATA_NAME,
        ROOT / "data" / "kalshi_legs" / DATA_NAME,
    ]
    candidates.extend(sorted(ROOT.glob(f"outputs/*/data/{DATA_NAME}")))
    candidates.extend(sorted(ROOT.glob(f".daex/worktrees/*/inbox/{DATA_NAME}")))
    candidates.extend(sorted(ROOT.glob(f".daex/worktrees/*/data/kalshi_legs/{DATA_NAME}")))
    for path in candidates:
        if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == EXPECTED_SHA:
            return path
    raise FileNotFoundError(f"{DATA_NAME} with SHA {EXPECTED_SHA} not found")


def split_for_date(day: str) -> str:
    if day <= TRAIN_END:
        return "train"
    if day <= TEST_END:
        return "test"
    return "holdout"


def fee_dollars(price: float) -> float:
    if not (0.0 < price < 1.0):
        raise ValueError("price must be in (0,1)")
    return FEE_RATE * price * (1.0 - price)


def leg_profit(y: float, ask: float) -> float:
    if y not in (0.0, 1.0):
        raise ValueError("outcome must be 0/1")
    return y - ask - fee_dollars(ask)


def ticker_matches_sport(sport: str, ticker: str) -> bool:
    return any(ticker.startswith(p) for p in SPORT_PREFIXES.get(sport, ()))


def is_fresh(row: dict) -> bool:
    limit = FRESH_PROP_MIN if row["leg_type"].startswith("player_") else FRESH_GAME_MIN
    return row["age"] <= limit


def load_rows(path: Path) -> tuple[list[dict], dict]:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != EXPECTED_SHA:
        raise ValueError("SHA-256 mismatch")
    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        raw_rows = list(csv.DictReader(handle))
    rows = []
    for rid, raw in enumerate(raw_rows):
        r = dict(raw)
        for key in ("bid", "ask", "outcome_hit", "quote_minutes_before_start"):
            r[key] = float(raw[key])
        r["age"] = r["quote_minutes_before_start"]
        r["mid"] = (r["bid"] + r["ask"]) / 2.0
        r["width_c"] = round(100.0 * (r["ask"] - r["bid"]), 6)
        r["fee"] = fee_dollars(r["ask"]) if 0 < r["ask"] < 1 else float("nan")
        r["profit"] = leg_profit(r["outcome_hit"], r["ask"]) if 0 < r["ask"] < 1 else float("nan")
        r["split"] = split_for_date(r["date"])
        r["rid"] = rid
        r["series"] = r["kalshi_ticker"].split("-")[0]
        r["ticker_ok"] = ticker_matches_sport(r["sport"], r["kalshi_ticker"])
        r["two_sided"] = 0.0 < r["bid"] < r["ask"] < 1.0
        r["prot_ok"] = not (r["leg_type"] == "player_yes" and not r["kalshi_ticker"].endswith("*PROT"))
        r["base_eligible"] = (
            r["sport"] in CORE_SPORTS and r["date"] <= MAX_DATE and r["ticker_ok"]
            and r["two_sided"] and r["prot_ok"] and 0.85 <= r["ask"] <= 0.95
            and r["outcome_hit"] in (0.0, 1.0) and r["age"] > 0
        )
        r["research_ok"] = (
            r["sport"] in CORE_SPORTS and r["date"] <= MAX_DATE and r["ticker_ok"]
            and r["two_sided"] and 0.85 <= r["ask"] <= 0.95
            and r["outcome_hit"] in (0.0, 1.0) and r["age"] > 0
        )
        rows.append(r)
    conflicts = defaultdict(set)
    for r in rows:
        conflicts[(r["date"], r["kalshi_ticker"])].add(r["side"])
    conflict_keys = {k for k, v in conflicts.items() if len(v) > 1}
    audit = {
        "path": str(path), "sha256": digest, "raw_rows": len(raw_rows),
        "sports": Counter(r["sport"] for r in rows),
        "min_date": min(r["date"] for r in rows),
        "max_date": max(r["date"] for r in rows),
        "out_of_core": sum(r["sport"] not in CORE_SPORTS for r in rows),
        "after_cutoff": sum(r["date"] > MAX_DATE for r in rows),
        "ticker_mismatch": sum(not r["ticker_ok"] for r in rows),
        "yes_props": sum(r["leg_type"] == "player_yes" for r in rows),
        "yes_props_missing_prot": sum(
            r["leg_type"] == "player_yes" and not r["kalshi_ticker"].endswith("*PROT") for r in rows
        ),
        "all_prot_tickers": sum(r["kalshi_ticker"].endswith("*PROT") for r in rows),
        "one_sided": sum(not r["two_sided"] for r in rows),
        "ask_outside": sum(not (0.85 <= r["ask"] <= 0.95) for r in rows),
        "nonpositive_age": sum(r["age"] <= 0 for r in rows),
        "conflicts": len(conflict_keys),
        "conflict_rows": sum((r["date"], r["kalshi_ticker"]) in conflict_keys for r in rows),
        "base": sum(r["base_eligible"] for r in rows),
        "yes_by_sport": Counter(r["sport"] for r in rows if r["leg_type"] == "player_yes"),
        "yes_by_split": Counter(r["split"] for r in rows if r["leg_type"] == "player_yes"),
    }
    return rows, audit


def annotate_flags(rows: list[dict]) -> None:
    """Compute CLA-789-style K7/K7b/K14/K9/middle/booster flags per universe."""
    for r in rows:
        r.update(
            k7_keep=True, k7_dropped=False, stacked=False, nested=False, mixed=False,
            k14_keep=True, k14_dropped=False, k9_keep=True, k9_dropped=False,
            middle=False, is_booster=False, is_floor=False, k3_pass=True,
            right_tail_breakout=(r["leg_type"] == "player_yes"),
            clean_v3=False,
        )
    by_player = defaultdict(list)
    by_series = defaultdict(list)
    by_game = defaultdict(list)
    by_nhl_team = defaultdict(list)
    for r in rows:
        by_game[(r["sport"], r["date"], r["game"])].append(r)
        if r["player"]:
            by_player[(r["sport"], r["date"], r["game"], r["player"])].append(r)
        else:
            by_series[(r["sport"], r["date"], r["game"], r["series"])].append(r)
        if r["sport"] == "NHL" and r["leg_type"] == "player_no":
            by_nhl_team[(r["date"], r["game"], r["team"])].append(r)
    for group in by_player.values():
        group.sort(key=lambda x: (-x["mid"], x["kalshi_ticker"], x["side"]))
        sides = {x["side"] for x in group}
        stats = {x["stat_family"] for x in group}
        for i, x in enumerate(group):
            x["k7_keep"] = i == 0
            x["k7_dropped"] = i > 0
            x["stacked"] = len(group) > 1
            x["nested"] = len(group) > 1 and len(stats) == 1
            x["mixed"] = len(sides) > 1
        for x in group:
            if x["mixed"]:
                x["k7b_drop"] = True
    for group in by_series.values():
        group.sort(key=lambda x: (-x["mid"], x["kalshi_ticker"], x["side"]))
        for i, x in enumerate(group):
            x["k14_keep"] = i == 0
            x["k14_dropped"] = i > 0
    for group in by_nhl_team.values():
        group.sort(key=lambda x: (-x["ask"], x["mid"], x["kalshi_ticker"], x["side"]))
        for i, x in enumerate(group):
            x["k9_keep"] = i < 3
            x["k9_dropped"] = i >= 3
    for (_, _, _), group in by_game.items():
        has_spread_no = any(
            x["leg_type"] == "game_team" and x["stat_family"] == "Spread" and x["side"] == "no"
            for x in group
        )
        has_total_yes = any(
            x["leg_type"] == "game_total" and x["side"] == "yes" for x in group
        )
        if has_spread_no and has_total_yes:
            for x in group:
                if (
                    (x["leg_type"] == "game_team" and x["stat_family"] == "Spread" and x["side"] == "no")
                    or (x["leg_type"] == "game_total" and x["side"] == "yes")
                ):
                    x["middle"] = True
    for r in rows:
        r["is_floor"] = (
            r["leg_type"] == "player_yes" and r["kalshi_ticker"].endswith("*PROT")
            and r["ask"] >= YES_PROP_FLOOR
        )
        r["k3_pass"] = not (r["leg_type"] == "player_yes") or r["is_floor"]
        r["is_booster"] = (
            (r["leg_type"] == "game_total" and r["side"] == "no")
            or (r["leg_type"] == "game_team" and r["stat_family"] == "Spread" and r["side"] == "no")
        )
        ordinary = r["mid"] >= ORDINARY_MID_FLOOR and r["width_c"] <= ORDINARY_WIDTH_C
        r["clean_v3"] = r["k3_pass"] and (r["is_floor"] or ordinary) and r["k7_keep"] and r["k14_keep"]


def ece_score(rows: list[dict]) -> float:
    if not rows:
        return float("nan")
    bins = defaultdict(list)
    for r in rows:
        idx = int(math.floor((r["mid"] - 0.85) / 0.01 + 1e-12))
        idx = max(0, min(9, idx))
        bins[idx].append(r)
    n = len(rows)
    return sum(
        len(b) / n * abs(mean(x["outcome_hit"] for x in b) - mean(x["mid"] for x in b))
        for b in bins.values()
    )


def cluster_se(values: list[float], clusters: list) -> float:
    n = len(values)
    if n < 2:
        return float("nan")
    mu = sum(values) / n
    sums = defaultdict(float)
    for v, c in zip(values, clusters):
        sums[c] += v - mu
    g = len(sums)
    if g < 2:
        return float("nan")
    return math.sqrt((g / (g - 1)) * sum(s * s for s in sums.values()) / (n * n))


def cluster_diff_se(keep_rows, drop_rows, value_key, cluster_key) -> float:
    """Clustered SE for mean(keep) - mean(drop), accounting within-cluster covariance."""
    if not keep_rows or not drop_rows:
        return float("nan")
    kvals = [r[value_key] for r in keep_rows]
    dvals = [r[value_key] for r in drop_rows]
    mk, md = mean(kvals), mean(dvals)
    clusters = set(r[cluster_key] for r in keep_rows) | set(r[cluster_key] for r in drop_rows)
    uk = defaultdict(float)
    ud = defaultdict(float)
    for r in keep_rows:
        uk[r[cluster_key]] += (r[value_key] - mk) / len(keep_rows)
    for r in drop_rows:
        ud[r[cluster_key]] += (r[value_key] - md) / len(drop_rows)
    diffs = [uk[c] - ud[c] for c in clusters]
    g = len(clusters)
    if g < 2:
        return float("nan")
    return math.sqrt((g / (g - 1)) * sum(x * x for x in diffs) / g) if False else math.sqrt((g / (g - 1)) * sum(x * x for x in diffs))


def compute_metrics(rows: list[dict]) -> dict:
    n = len(rows)
    if n == 0:
        return {"n": 0}
    y = [r["outcome_hit"] for r in rows]
    p = [r["mid"] for r in rows]
    gap = [a - b for a, b in zip(y, p)]
    profit = [r["profit"] for r in rows]
    gc = [(r["sport"], r["game"], r["date"]) for r in rows]
    dc = [r["date"] for r in rows]
    sg, sd = cluster_se(gap, gc), cluster_se(gap, dc)
    pg, pd = cluster_se(profit, gc), cluster_se(profit, dc)
    finite_sg = [x for x in (sg, sd) if not math.isnan(x)]
    finite_pg = [x for x in (pg, pd) if not math.isnan(x)]
    sg_max = max(finite_sg) if finite_sg else float("nan")
    pg_max = max(finite_pg) if finite_pg else float("nan")
    avg_gap, avg_profit = mean(gap), mean(profit)

    def _t(avg, se):
        if not se or math.isnan(se) or se <= 1e-12:
            return float("nan")
        return avg / se

    return {
        "n": n, "n_games": len(set(gc)), "n_dates": len(set(dc)),
        "hit_rate": mean(y), "mean_p": mean(p), "calib_gap": avg_gap,
        "brier": mean((a - b) ** 2 for a, b in zip(y, p)),
        "ece": ece_score(rows), "mean_ask": mean(r["ask"] for r in rows),
        "net_profit": avg_profit,
        "se_gap_game": sg, "se_gap_date": sd, "se_gap_max": sg_max, "t_gap": _t(avg_gap, sg_max),
        "se_profit_game": pg, "se_profit_date": pd, "se_profit_max": pg_max, "t_profit": _t(avg_profit, pg_max),
    }


def ticket_metrics_summary(tickets: list[dict]) -> dict:
    if not tickets:
        return {"n": 0}
    y = [t["hit"] for t in tickets]
    p = [t["product_mid"] for t in tickets]
    pnl = [t["pnl"] for t in tickets]
    dates = [t["date"] for t in tickets]
    gap = [a - b for a, b in zip(y, p)]
    sg, sp = cluster_se(gap, dates), cluster_se(pnl, dates)

    def _t(avg, se):
        if not se or math.isnan(se) or se <= 1e-12:
            return float("nan")
        return avg / se

    return {
        "n": len(tickets), "n_games": 0, "n_dates": len(set(dates)),
        "hit_rate": mean(y), "mean_p": mean(p), "calib_gap": mean(gap),
        "brier": mean((a - b) ** 2 for a, b in zip(y, p)), "ece": float("nan"),
        "mean_ask": mean(t["product_ask"] for t in tickets),
        "net_profit": mean(pnl),
        "mean_mult_fair": mean(t["mult_fair"] for t in tickets),
        "se_gap_game": float("nan"), "se_gap_date": sg, "se_gap_max": sg,
        "t_gap": _t(mean(gap), sg),
        "se_profit_game": float("nan"), "se_profit_date": sp, "se_profit_max": sp,
        "t_profit": _t(mean(pnl), sp),
    }


def independent_pick(legs: list[dict], key_fn, max_n: int | None = None,
                     per_game_cap: int = 2, max_boosters: int | None = None) -> list[dict]:
    picked = []
    per_game = defaultdict(int)
    per_game_level = defaultdict(int)
    players = set()
    tickers = set()
    boosters = 0
    for leg in sorted(legs, key=key_fn):
        if leg["kalshi_ticker"] in tickers:
            continue
        if leg["player"] and leg["player"] in players:
            continue
        if per_game[leg["game"]] >= per_game_cap:
            continue
        if leg["leg_type"] in ("game_team", "game_total") and per_game_level[leg["game"]] >= 1:
            continue
        if max_boosters is not None and leg["is_booster"] and boosters >= max_boosters:
            continue
        picked.append(leg)
        tickers.add(leg["kalshi_ticker"])
        per_game[leg["game"]] += 1
        if leg["leg_type"] in ("game_team", "game_total"):
            per_game_level[leg["game"]] += 1
        if leg["player"]:
            players.add(leg["player"])
        if leg["is_booster"]:
            boosters += 1
        if max_n is not None and len(picked) >= max_n:
            break
    return picked


def ticket_metrics(legs: list[dict], stake: float = PAPER_STAKE) -> dict:
    if not legs:
        raise ValueError("empty ticket")
    if len({r["sport"] for r in legs}) != 1:
        raise ValueError("cross-sport ticket rejected")
    if len({r["date"] for r in legs}) != 1:
        raise ValueError("cross-date ticket rejected")
    if not isinstance(stake, (int, float)) or isinstance(stake, bool) or not math.isfinite(stake) or stake <= 0:
        raise ValueError("stake must be positive finite dollars")
    tickers = [r["kalshi_ticker"] for r in legs]
    if len(set(tickers)) != len(tickers):
        raise ValueError("duplicate ticker")
    ask = math.prod(r["ask"] for r in legs)
    mid = math.prod(r["mid"] for r in legs)
    fee = fee_dollars(ask)
    hit = 1.0 if all(r["outcome_hit"] == 1.0 for r in legs) else 0.0
    pnl = (stake / (ask + fee)) * (hit - ask - fee)
    return {
        "sport": legs[0]["sport"], "date": legs[0]["date"], "leg_count": len(legs),
        "hit": hit, "product_ask": ask, "product_mid": mid, "ticket_fee": fee,
        "mult_fair": 1.0 / ask, "stake": stake, "pnl": pnl,
    }


def tier_for_leg(row: dict) -> int:
    if row["is_floor"] or row["kalshi_ticker"].endswith("*PROT") and row["ask"] >= YES_PROP_FLOOR:
        return 1
    if row["mid"] >= 0.93:
        return 2
    if row["mid"] >= 0.90:
        return 3
    return 4


def choose_same_tier_replacement(candidates, *, sport, date, target_tier, capped_players):
    """Same-tier different player; never drop to a tighter/lower tier."""
    options = []
    for r in candidates:
        if r["sport"] != sport or r["date"] != date:
            continue
        if tier_for_leg(r) != target_tier:
            continue
        if not (r.get("player") and r["leg_type"].startswith("player_")):
            continue
        if r["player"] in capped_players:
            continue
        if r["leg_type"] == "player_yes" and not r["kalshi_ticker"].endswith("*PROT"):
            continue
        if r["leg_type"] == "player_yes" and r["ask"] < YES_PROP_FLOOR:
            continue
        if not r["is_floor"] and (r["mid"] < ORDINARY_MID_FLOOR or r["width_c"] > ORDINARY_WIDTH_C):
            continue
        options.append(r)
    if not options:
        raise ValueError(f"No same-tier replacement at tier {target_tier}")
    options.sort(key=lambda r: (-r["mid"], r["width_c"], r["age"], r["kalshi_ticker"]))
    return options[0]


def validate_ticket(legs: list[dict], *, platform: str, protected_picks=None,
                    auto_cash_out: bool = AUTO_CASH_OUT, stake_dollars: float = PAPER_STAKE,
                    cap_per_game: int = 2, max_boosters: int | None = None) -> None:
    if platform not in ("kalshi", "dabble"):
        raise ValueError("platform must be kalshi or dabble")
    if auto_cash_out is not False:
        raise ValueError("auto cash-out must be locked OFF")
    if not isinstance(stake_dollars, (int, float)) or isinstance(stake_dollars, bool):
        raise ValueError("stake must be plain dollars")
    if not math.isfinite(stake_dollars) or stake_dollars <= 0:
        raise ValueError("stake must be positive finite dollars")
    if platform == "kalshi":
        if protected_picks is not True:
            raise ValueError("Kalshi requires protected_picks=True")
        if len(legs) > 120:
            raise ValueError("ladder exceeds absolute leg cap")
    if platform == "dabble" and len(legs) != DABBLE_LEGS:
        raise ValueError("Dabble slips require exactly 16 legs")
    if not legs:
        raise ValueError("empty ticket")
    if len({r["sport"] for r in legs}) != 1:
        raise ValueError("cross-sport ticket rejected")
    if len({r["date"] for r in legs}) != 1:
        raise ValueError("cross-date ticket rejected")
    if any(r["date"] > MAX_DATE for r in legs):
        raise ValueError("date after cutoff")
    if len({r["sport"] for r in legs}) != 1 or next(iter({r["sport"] for r in legs})) not in CORE_SPORTS:
        raise ValueError("non-core sport")
    seen_tickers, seen_players = set(), set()
    per_game, per_game_level, per_series = defaultdict(int), defaultdict(int), defaultdict(int)
    boosters = 0
    for r in legs:
        if not ticker_matches_sport(r["sport"], r["kalshi_ticker"]):
            raise ValueError("ticker/sport mismatch")
        if r["leg_type"] == "player_yes" and not r["kalshi_ticker"].endswith("*PROT"):
            raise ValueError("YES prop missing *PROT")
        if r["leg_type"] == "player_yes" and r["ask"] < YES_PROP_FLOOR:
            raise ValueError("YES prop below 96c")
        if not r.get("is_floor", False):
            if r["mid"] < ORDINARY_MID_FLOOR:
                raise ValueError("mid below 0.90")
            if r["width_c"] > ORDINARY_WIDTH_C:
                raise ValueError("width above 5c")
        if r["kalshi_ticker"] in seen_tickers:
            raise ValueError("duplicate ticker")
        seen_tickers.add(r["kalshi_ticker"])
        if r["player"]:
            if r["player"] in seen_players:
                raise ValueError("duplicate player")
            seen_players.add(r["player"])
        per_game[r["game"]] += 1
        if per_game[r["game"]] > cap_per_game:
            raise ValueError("per-game cap exceeded")
        if r["leg_type"] in ("game_team", "game_total"):
            per_game_level[r["game"]] += 1
            if per_game_level[r["game"]] > 1:
                raise ValueError("more than one game-level leg per game")
        if not r["player"]:
            per_series[(r["game"], r["series"])] += 1
            if per_series[(r["game"], r["series"])] > 1:
                raise ValueError("more than one non-player leg per game/series")
        if r["is_booster"]:
            boosters += 1
        if r.get("middle") and platform == "dabble":
            # middle is research-shadow only; do not hard block unless caller opts in
            pass
    if max_boosters is not None and boosters > max_boosters:
        raise ValueError("booster cap exceeded")


def audit_leg(row: dict, news_flag: bool = False) -> dict:
    """Pre-bet/postmortem action for one production candidate leg."""
    reasons = []
    hard = False
    if row["sport"] not in CORE_SPORTS:
        reasons.append("sport_not_core6")
        hard = True
    if row["date"] > MAX_DATE:
        reasons.append("date_after_cutoff")
        hard = True
    if not row.get("ticker_ok", ticker_matches_sport(row["sport"], row["kalshi_ticker"])):
        reasons.append("ticker_sport_mismatch")
        hard = True
    if row["leg_type"] == "player_yes" and not row["kalshi_ticker"].endswith("*PROT"):
        reasons.append("yes_prop_missing_prot")
        hard = True
    if row["leg_type"] == "player_yes" and row["ask"] < YES_PROP_FLOOR:
        reasons.append("yes_prop_below_96c_floor")
        hard = True
    if hard:
        return {"action": "DROP", "reasons": sorted(set(reasons))}
    if not (0.0 < row["bid"] < row["ask"] < 1.0):
        reasons.append("one_sided_quote_requote")
    if news_flag:
        reasons.append("news_public_unseen_requote")
    if not is_fresh(row):
        reasons.append("stale_quote_requote")
    if reasons:
        return {"action": "REQUOTE", "reasons": sorted(set(reasons))}
    if row.get("middle"):
        reasons.append("middle_shadow_only")
    if row.get("k7_dropped"):
        reasons.append("k7_nba_drop" if row["sport"] == "NBA" else "k7_exposure_drop")
    if row.get("k14_dropped"):
        reasons.append("k14_series_drop")
    if not row.get("is_floor", False):
        if row["mid"] < ORDINARY_MID_FLOOR:
            reasons.append("mid_below_90")
        if row["width_c"] > ORDINARY_WIDTH_C:
            reasons.append("width_gt_5")
    excluded = any(r in reasons for r in (
        "k7_nba_drop", "k7_exposure_drop", "k14_series_drop",
        "mid_below_90", "width_gt_5",
    ))
    if excluded:
        return {"action": "EXCLUDE", "reasons": sorted(set(reasons))}
    return {"action": "KEEP", "reasons": sorted(set(reasons))}


def ladder_gate(legs: list[dict], target: int) -> dict:
    """Fail-closed gate for a Kalshi ladder rung."""
    n_min, n_cap = ladder_n_min(target), ladder_n_cap(target)
    n = len(legs)
    if n < n_min:
        return {"allowed": False, "reason": "BELOW_N_MIN", "n": n, "n_min": n_min, "n_cap": n_cap}
    if n > n_cap:
        return {"allowed": False, "reason": "ABOVE_N_CAP", "n": n, "n_min": n_min, "n_cap": n_cap}
    if any(not r.get("clean_v3") for r in legs):
        return {"allowed": False, "reason": "LEG_NOT_V3_CLEAN", "n": n, "n_min": n_min, "n_cap": n_cap}
    prod_ask = math.prod(r["ask"] for r in legs)
    if 1.0 / prod_ask < target:
        return {
            "allowed": False, "reason": "MULTIPLIER_BELOW_TARGET", "n": n,
            "n_min": n_min, "n_cap": n_cap, "fair_mult": 1.0 / prod_ask,
        }
    return {
        "allowed": True, "reason": "OK", "n": n, "n_min": n_min, "n_cap": n_cap,
        "fair_mult": 1.0 / prod_ask,
    }


def shadow_ticket_record(legs: list[dict], *, platform: str, protected_picks=None,
                         stake_dollars: float = PAPER_STAKE) -> dict:
    validate_ticket(
        legs, platform=platform, protected_picks=protected_picks,
        auto_cash_out=AUTO_CASH_OUT, stake_dollars=stake_dollars,
    )
    tm = ticket_metrics(legs, stake_dollars)
    return {
        "schema": "cla819.ticket.shadow.v1",
        "platform": platform,
        "sport": tm["sport"],
        "date": tm["date"],
        "n_legs": tm["leg_count"],
        "protected_picks": protected_picks,
        "auto_cash_out": AUTO_CASH_OUT,
        "stake_dollars": stake_dollars,
        "product_ask": tm["product_ask"],
        "product_mid": tm["product_mid"],
        "ticket_fee": tm["ticket_fee"],
        "mult_fair": tm["mult_fair"],
        "p_win_mid": tm["product_mid"],
        "exp_misses": sum(1.0 - r["mid"] for r in legs),
        "selection_effect": "none_shadow_only",
        "would_order": False,
        "y": tm["hit"],
        "d": tm["pnl"],
        "failure_labels": [],
    }


def ladder_n_min(target: int) -> int:
    return math.ceil(math.log(target) / math.log(1.0 / ORDINARY_MID_FLOOR))


def ladder_n_cap(target: int) -> int:
    return math.ceil(1.15 * ladder_n_min(target))


def build_ladder_pool(rows, sport, date, target, cap_per_game=2, max_boosters=None):
    n_min, n_cap = ladder_n_min(target), ladder_n_cap(target)
    pool = [r for r in rows if r["sport"] == sport and r["date"] == date and r["clean_v3"]]
    picked = independent_pick(
        pool, lambda x: (0 if x["is_floor"] else 1, -x["mid"], x["width_c"], x["age"], x["kalshi_ticker"], x["side"]),
        max_n=n_cap, per_game_cap=cap_per_game, max_boosters=max_boosters,
    )
    if len(picked) < n_min:
        return None
    # Use the shortest prefix within cap whose product ask reaches the target; never exceed cap.
    for n in range(n_min, min(len(picked), n_cap) + 1):
        sub = picked[:n]
        prod_ask = math.prod(x["ask"] for x in sub)
        if 1.0 / prod_ask >= target:
            # validate rules on the selected ticket
            validate_ticket(sub, platform="kalshi", protected_picks=True,
                            stake_dollars=PAPER_STAKE, cap_per_game=cap_per_game,
                            max_boosters=max_boosters)
            return sub
    return None


def build_dabble_pool(rows, sport, date, cap_per_game=DABBLE_PER_GAME_CAP, max_boosters=DABBLE_BOOSTER_CAP):
    pool = [r for r in rows if r["sport"] == sport and r["date"] == date and r["clean_v3"]]
    picked = independent_pick(
        pool, lambda x: (0 if x["is_floor"] else 1, -x["mid"], x["width_c"], x["age"], x["kalshi_ticker"], x["side"]),
        max_n=DABBLE_LEGS, per_game_cap=cap_per_game, max_boosters=max_boosters,
    )
    if len(picked) < DABBLE_LEGS:
        return None
    validate_ticket(picked, platform="dabble", stake_dollars=PAPER_STAKE,
                    cap_per_game=cap_per_game, max_boosters=max_boosters)
    return picked


VARIANTS = [
    ("V00_BASELINE_ALL", "All base-eligible rows", "baseline", "base", lambda r: True),
    ("K7_KEEP_BAND90", "K7 kept (player max mid) mid>=.90", "rule_slice", "base",
     lambda r: r["player"] and r["k7_keep"] and r["mid"] >= 0.90),
    ("K7_DROP_BAND90", "K7 dropped (non-safest player rung) mid>=.90", "rule_slice", "base",
     lambda r: r["player"] and r["k7_dropped"] and r["mid"] >= 0.90),
    ("K7_KEEP_ALL", "K7 kept player legs all ask bands", "rule_slice", "base",
     lambda r: bool(r["player"]) and r["k7_keep"]),
    ("K7_DROP_ALL", "K7 dropped player legs all ask bands", "rule_slice", "base",
     lambda r: bool(r["player"]) and r["k7_dropped"]),
    ("K7_KEEP_80_90", "K7 kept player legs mid 80-90", "rule_slice", "base",
     lambda r: bool(r["player"]) and r["k7_keep"] and 0.80 <= r["mid"] < 0.90),
    ("K7_DROP_80_90", "K7 dropped player legs mid 80-90", "rule_slice", "base",
     lambda r: bool(r["player"]) and r["k7_dropped"] and 0.80 <= r["mid"] < 0.90),
    ("K7_KEEP_90_93", "K7 kept player legs mid 90-93", "rule_slice", "base",
     lambda r: bool(r["player"]) and r["k7_keep"] and 0.90 <= r["mid"] < 0.93),
    ("K7_DROP_90_93", "K7 dropped player legs mid 90-93", "rule_slice", "base",
     lambda r: bool(r["player"]) and r["k7_dropped"] and 0.90 <= r["mid"] < 0.93),
    ("K7_KEEP_93_96", "K7 kept player legs mid 93-96", "rule_slice", "base",
     lambda r: bool(r["player"]) and r["k7_keep"] and 0.93 <= r["mid"] < 0.96),
    ("K7_DROP_93_96", "K7 dropped player legs mid 93-96", "rule_slice", "base",
     lambda r: bool(r["player"]) and r["k7_dropped"] and 0.93 <= r["mid"] < 0.96),
    ("K14_KEEP", "K14 kept non-player max-mid per game/series", "rule_slice", "base",
     lambda r: (not r["player"]) and r["k14_keep"]),
    ("K14_DROP", "K14 dropped non-player lower rungs", "rule_slice", "base",
     lambda r: (not r["player"]) and r["k14_dropped"]),
    ("K14_TAILNO_KEEP", "K14 kept tail-total NO booster", "rule_slice", "base",
     lambda r: r["leg_type"] == "game_total" and r["side"] == "no" and r["k14_keep"]),
    ("K14_TAILNO_DROP", "K14 dropped lower-strike tail-total NO", "rule_slice", "base",
     lambda r: r["leg_type"] == "game_total" and r["side"] == "no" and r["k14_dropped"]),
    ("K9_KEEP", "K9 kept NHL PTS/AST NO (top 3 by ask/team)", "rule_slice", "base",
     lambda r: r["sport"] == "NHL" and r["leg_type"] == "player_no" and r["k9_keep"]),
    ("K9_DROP", "K9 dropped NHL PTS/AST NO (4th+)", "rule_slice", "base",
     lambda r: r["sport"] == "NHL" and r["leg_type"] == "player_no" and r["k9_dropped"]),
    ("MIDDLE_FLAG", "Middle veto flagged legs", "rule_slice", "base", lambda r: r["middle"]),
    ("MIDDLE_UNFLAGGED", "Middle unflagged game lines", "rule_slice", "base",
     lambda r: (not r["player"]) and not r["middle"]),
    ("M90_ALL", "All legs mid>=.90", "rule_rule", "base", lambda r: r["mid"] >= 0.90),
    ("V3_CLEAN", "v3 clean: K3/K7/K14 + mid>=.90 + width<=5", "rule_rule", "base",
     lambda r: r["clean_v3"]),
    ("V3_CLEAN_NO_K14", "v3 clean without K14", "rule_rule", "base",
     lambda r: r["k3_pass"] and (r["is_floor"] or (r["mid"] >= 0.90 and r["width_c"] <= 5))
               and r["k7_keep"]),
    ("PROP_CEILING_NO", "Player NO props (base)", "family", "base",
     lambda r: r["leg_type"] == "player_no"),
    ("TAIL_TOTAL_NO_ALL", "Tail-total NO boosters (base)", "family", "base",
     lambda r: r["leg_type"] == "game_total" and r["side"] == "no"),
    ("ALT_SPREAD_NO_ALL", "Alt-spread NO boosters (base)", "family", "base",
     lambda r: r["leg_type"] == "game_team" and r["stat_family"] == "Spread" and r["side"] == "no"),
    ("YES_PROPS_MISSING_PROT", "YES props missing *PROT (research only)", "research", "research",
     lambda r: r["leg_type"] == "player_yes"),
    ("K3_FLOOR_RESEARCH", "K3 *PROT YES ask>=.96 floor", "research", "research",
     lambda r: r["leg_type"] == "player_yes" and r["kalshi_ticker"].endswith("*PROT")
               and r["ask"] >= YES_PROP_FLOOR),
    ("K7B_MIXED_RESEARCH", "K7b mixed-side player legs (research)", "research", "research",
     lambda r: bool(r["player"]) and r.get("mixed", False)),
]
VARIANTS_BY_ID = {v[0]: v for v in VARIANTS}
SELECTABLE_IDS = {v[0] for v in VARIANTS if v[2] == "rule_rule"}


def select_on_train(base: list[dict], sport: str):
    train = [r for r in base if r["sport"] == sport and r["split"] == "train"]
    if not train:
        return None
    baseline = [r for r in train if VARIANTS_BY_ID["V00_BASELINE_ALL"][4](r)]
    base_brier = compute_metrics(baseline)["brier"] if baseline else float("nan")
    candidates = []
    for vid, label, kind, universe, fn in VARIANTS:
        if vid not in SELECTABLE_IDS:
            continue
        sub = [r for r in train if fn(r)]
        m = compute_metrics(sub)
        if m["n"] < 200 or m["n_dates"] < 20 or m["n_games"] < 50 or m["calib_gap"] <= 0:
            continue
        if not math.isnan(base_brier) and m["brier"] > base_brier:
            continue
        candidates.append((vid, m))
    if not candidates:
        return None
    candidates.sort(key=lambda x: (-x[1]["calib_gap"], x[1]["brier"], -x[1]["net_profit"], x[0]))
    return {"variant_id": candidates[0][0], "metrics": candidates[0][1]}


def fmt(v, digits=6):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "True" if v else "False"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return "" if math.isnan(v) else f"{v:.{digits}f}"
    return str(v)


def ledger_row(vid, label, kind, sport, split, metrics, *, selected=False, verdict="", note=""):
    row = {k: "" for k in LEDGER_FIELDS}
    row.update(variant_id=vid, variant_label=label, kind=kind, sport=sport,
               split=split, selected_on_train=selected, verdict=verdict, notes=note)
    if metrics.get("n", 0) == 0:
        row["n"] = 0
        return row
    row["n"] = metrics["n"]
    row["n_games"] = metrics.get("n_games", 0)
    row["n_dates"] = metrics.get("n_dates", 0)
    for key in ("hit_rate", "mean_p", "calib_gap", "brier", "ece", "mean_ask",
                "net_profit", "se_gap_game", "se_gap_date", "se_gap_max", "t_gap",
                "se_profit_game", "se_profit_date", "se_profit_max", "t_profit",
                "mean_mult_fair"):
        if key in metrics:
            row[key] = fmt(metrics[key])
    if "mean_mult_fair" in metrics:
        row["notes"] = f"{note} mean_fair_mult={metrics['mean_mult_fair']:.4f}"
    return row


def build_leg_ledger(rows, base, research, selections):
    out = []
    for vid, label, kind, universe_name, fn in VARIANTS:
        universe = base if universe_name == "base" else research
        for sport in CORE_SPORTS:
            sel = selections.get(sport)
            sel_id = sel["variant_id"] if sel else None
            for split in ("train", "test", "holdout"):
                sub = [r for r in universe if r["sport"] == sport and r["split"] == split and fn(r)]
                m = compute_metrics(sub)
                verdict = "TRAIN_SELECTED" if sel_id == vid else ("POSTMORTEM_FAMILY" if kind in ("rule_slice", "family", "research") else "")
                if sel_id == vid and sport in RESEARCH_ONLY_SPORTS:
                    verdict = "TRAIN_SELECTED_RESEARCH_ONLY" if split == "train" else "TRAIN_SELECTED_OOS_RESEARCH_ONLY"
                out.append(ledger_row(vid, label, kind, sport, split, m, selected=(sel_id == vid),
                                      verdict=verdict, note=""))
    return out


def build_ticket_ledger(rows, base):
    out = []
    # Ladder feasibility on single-sport/date clean pools.
    for target in LADDER_TARGETS:
        vid = f"LADDER_{target}x"
        label = f"Kalshi {target}x ladder eligibility (N_min={ladder_n_min(target)}, cap={ladder_n_cap(target)})"
        for sport in CORE_SPORTS:
            for split in ("train", "test", "holdout"):
                tickets = []
                for date in sorted({r["date"] for r in base if r["sport"] == sport and r["split"] == split}):
                    legs = build_ladder_pool(base, sport, date, target)
                    if legs:
                        tm = ticket_metrics(legs, PAPER_STAKE)
                        tickets.append(tm)
                m = ticket_metrics_summary(tickets)
                out.append(ledger_row(
                    vid, label, "ladder", sport, split, m,
                    verdict="FEASIBILITY_ONLY",
                    note=f"clean single-sport/date; N_min={ladder_n_min(target)}; N_cap={ladder_n_cap(target)}",
                ))
    # Dabble 16-leg slips with per-game cap 3 vs uncapped.
    for vid, label, cap in (
        ("D16_CAP3", "Dabble 16-leg proxy, B3 cap <=3/game", DABBLE_PER_GAME_CAP),
        ("D16_UNCAPPED", "Dabble 16-leg proxy, no per-game cap comparator", 16),
    ):
        for sport in CORE_SPORTS:
            for split in ("train", "test", "holdout"):
                tickets = []
                for date in sorted({r["date"] for r in base if r["sport"] == sport and r["split"] == split}):
                    legs = build_dabble_pool(base, sport, date, cap_per_game=cap)
                    if legs:
                        tickets.append(ticket_metrics(legs, PAPER_STAKE))
                m = ticket_metrics_summary(tickets)
                out.append(ledger_row(
                    vid, label, "dabble_proxy", sport, split, m,
                    verdict="DABBLE_PROXY_SHADOW_ONLY",
                    note="single-sport/date; exactly16; K3/K7/K14; mid>=.90; width<=5; $1 stake; not actual Dabble odds",
                ))
    # B3 leg-level calibration from uncapped 16-leg slips: <=3 vs 4+ legs per game on slip.
    b3_groups = {"B3_LE_3_GAME": [], "B3_GE_4_GAME": []}
    for sport in CORE_SPORTS:
        for date in sorted({r["date"] for r in base if r["sport"] == sport}):
            legs = build_dabble_pool(base, sport, date, cap_per_game=16)
            if not legs:
                continue
            counts = Counter(r["game"] for r in legs)
            for r in legs:
                key = "B3_LE_3_GAME" if counts[r["game"]] <= 3 else "B3_GE_4_GAME"
                b3_groups[key].append(r)
    for vid, group_rows in b3_groups.items():
        label = "B3 legs in <=3-leg-per-game slips" if vid == "B3_LE_3_GAME" else "B3 legs in 4+-leg-per-game slips"
        for sport in CORE_SPORTS:
            for split in ("train", "test", "holdout"):
                sub = [r for r in group_rows if r["sport"] == sport and r["split"] == split]
                m = compute_metrics(sub)
                out.append(ledger_row(vid, label, "b3_leg_proxy", sport, split, m,
                                      verdict="B3_DIAGNOSTIC", note="leg rows from uncapped 16-leg proxy slips"))
    return out


def write_ledger(rows):
    with LEDGER_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=LEDGER_FIELDS, lineterminator="\n")
        writer.writeheader()
        for r in rows:
            writer.writerow(r)


def main():
    path = locate_dataset()
    rows, audit = load_rows(path)
    base = [r for r in rows if r["base_eligible"]]
    annotate_flags(base)
    # Separate copies so research flags never alter the production base flags.
    research_rows = [dict(r) for r in rows if r["research_ok"]]
    annotate_flags(research_rows)
    research = research_rows
    print(f"data_path={path}")
    print(f"sha256={audit['sha256']} raw={audit['raw_rows']} base={audit['base']}")
    print(f"dates={audit['min_date']}..{audit['max_date']} sports={dict(audit['sports'])}")
    for k in ("out_of_core", "after_cutoff", "ticker_mismatch", "yes_props",
              "yes_props_missing_prot", "all_prot_tickers", "one_sided", "ask_outside",
              "nonpositive_age", "conflicts", "conflict_rows"):
        print(f"  {k}={audit[k]}")
    print(f"  yes_by_sport={dict(audit['yes_by_sport'])} yes_by_split={dict(audit['yes_by_split'])}")
    print("base rows by sport/split:")
    for sport in CORE_SPORTS:
        print(f"  {sport}: " + " ".join(
            f"{sp}:{sum(1 for r in base if r['sport'] == sport and r['split'] == sp)}"
            for sp in ("train", "test", "holdout")
        ))
    selections = {s: select_on_train(base, s) for s in CORE_SPORTS}
    print("\ntrain selections:")
    for s in CORE_SPORTS:
        sel = selections[s]
        if sel:
            print(f"  {s}: {sel['variant_id']} [RESEARCH_ONLY]" if s in RESEARCH_ONLY_SPORTS else f"  {s}: {sel['variant_id']}")
            print(f"    {sel['metrics']}")
        else:
            print(f"  {s}: NONE")
    ledger = build_leg_ledger(rows, base, research_rows, selections)
    ledger.extend(build_ticket_ledger(rows, base))
    write_ledger(ledger)
    print(f"\nwrote {LEDGER_PATH} rows={len(ledger)}")

    # Key K7 kept/dropped gaps by sport and band.
    print("\nK7 kept vs dropped (test + holdout):")
    for sport in CORE_SPORTS:
        for split in ("test", "holdout"):
            for band_name, fn in (
                ("all", lambda r: bool(r["player"])),
                ("80-90", lambda r: bool(r["player"]) and 0.80 <= r["mid"] < 0.90),
                ("90-93", lambda r: bool(r["player"]) and 0.90 <= r["mid"] < 0.93),
                ("93-96", lambda r: bool(r["player"]) and 0.93 <= r["mid"] < 0.96),
                ("90+", lambda r: bool(r["player"]) and r["mid"] >= 0.90),
            ):
                keep = [r for r in base if r["sport"] == sport and r["split"] == split and fn(r) and r["k7_keep"]]
                drop = [r for r in base if r["sport"] == sport and r["split"] == split and fn(r) and r["k7_dropped"]]
                if len(keep) < 2 or len(drop) < 2 or len(keep) + len(drop) < 20:
                    continue
                mk, md = compute_metrics(keep), compute_metrics(drop)
                gap = mk["calib_gap"] - md["calib_gap"]
                seg = cluster_diff_se(keep, drop, "outcome_hit", "game")
                # residual vs mid gap cluster diff
                for r in keep + drop:
                    r["_resid"] = r["outcome_hit"] - r["mid"]
                seg_r = cluster_diff_se(keep, drop, "_resid", "game")
                print(f"  {sport:5s} {split:7s} {band_name:6s} keep_n={len(keep):4d} drop_n={len(drop):4d} "
                      f"keep_d={mk['calib_gap']*100:+.2f}pp drop_d={md['calib_gap']*100:+.2f}pp "
                      f"gap={gap*100:+.2f}pp gapSE={seg*100:.2f} t={gap/seg if seg else float('nan'):+.2f}")
    print("\nK14 kept vs dropped (non-player):")
    for sport in CORE_SPORTS:
        for split in ("test", "holdout"):
            keep = [r for r in base if r["sport"] == sport and r["split"] == split and not r["player"] and r["k14_keep"]]
            drop = [r for r in base if r["sport"] == sport and r["split"] == split and not r["player"] and r["k14_dropped"]]
            if len(keep) < 2 or len(drop) < 2 or len(keep) + len(drop) < 20:
                continue
            mk, md = compute_metrics(keep), compute_metrics(drop)
            gap = mk["calib_gap"] - md["calib_gap"]
            seg = cluster_diff_se(keep, drop, "outcome_hit", "game")
            print(f"  {sport:5s} {split:7s} keep_n={len(keep):5d} drop_n={len(drop):5d} "
                  f"keep_d={mk['calib_gap']*100:+.2f}pp drop_d={md['calib_gap']*100:+.2f}pp "
                  f"gap={gap*100:+.2f}pp SE={seg*100:.2f} t={gap/seg if seg else float('nan'):+.2f}")
    print("\nK9 v2 NHL player NO (holdout):")
    for sport in ("NHL",):
        for split in ("test", "holdout"):
            keep = [r for r in base if r["sport"] == sport and r["split"] == split and r["leg_type"] == "player_no" and r["k9_keep"]]
            drop = [r for r in base if r["sport"] == sport and r["split"] == split and r["leg_type"] == "player_no" and r["k9_dropped"]]
            if len(keep) + len(drop) < 20:
                continue
            if not keep or not drop:
                print(f"  {sport} {split} keep_n={len(keep)} drop_n={len(drop)}")
                continue
            mk, md = compute_metrics(keep), compute_metrics(drop)
            seg = cluster_diff_se(keep, drop, "outcome_hit", "game")
            print(f"  {sport} {split} keep_n={len(keep)} drop_n={len(drop)} keep_d={mk['calib_gap']*100:+.2f}pp "
                  f"drop_d={md['calib_gap']*100:+.2f}pp gap={(mk['calib_gap']-md['calib_gap'])*100:+.2f}pp")
    print("\nMiddle/tail-total/alt-spread family summaries:")
    for vid in ("MIDDLE_FLAG", "MIDDLE_UNFLAGGED", "K14_TAILNO_KEEP", "K14_TAILNO_DROP",
                "M90_ALL", "V3_CLEAN", "YES_PROPS_MISSING_PROT", "K3_FLOOR_RESEARCH"):
        fn = VARIANTS_BY_ID[vid][4]
        universe = research_rows if VARIANTS_BY_ID[vid][3] == "research" else base
        for sport in CORE_SPORTS:
            for split in ("test", "holdout"):
                sub = [r for r in universe if r["sport"] == sport and r["split"] == split and fn(r)]
                if len(sub) < 20:
                    continue
                m = compute_metrics(sub)
                print(f"  {vid:24s} {sport:5s} {split:7s} n={m['n']:5d} hit={m['hit_rate']:.4f} "
                      f"p={m['mean_p']:.4f} gap={m['calib_gap']*100:+.2f}pp brier={m['brier']:.4f} "
                      f"profit={m['net_profit']*100:+.2f}pp tprof={m['t_profit']:+.2f}")
    print("\nLadder feasibility N_min/cap:", {m: (ladder_n_min(m), ladder_n_cap(m)) for m in LADDER_TARGETS})
    print("clean pool supply per sport/date:")
    for sport in CORE_SPORTS:
        dates = sorted({r["date"] for r in base if r["sport"] == sport})
        counts = []
        for date in dates:
            pool = [r for r in base if r["sport"] == sport and r["date"] == date and r["clean_v3"]]
            picked = independent_pick(pool, lambda x: (-x["mid"], x["kalshi_ticker"], x["side"]), max_n=200)
            counts.append((len(picked), date))
        counts.sort(reverse=True)
        print(f"  {sport}: max={counts[:5] if counts else []} "
              f"dates_ge_44={sum(c>=44 for c,_ in counts)} dates_ge_66={sum(c>=66 for c,_ in counts)}")
    print("\nDabble proxy / B3 / ladder ledger summary:")
    for row in ledger:
        if row["kind"] in ("dabble_proxy", "b3_leg_proxy", "ladder") and row["n"] not in ("", "0", 0):
            print(f"  {row['variant_id']:18s} {row['sport']:5s} {row['split']:7s} n={row['n']} "
                  f"hit={row['hit_rate']} p={row['mean_p']} profit={row['net_profit']} "
                  f"matched={row['cf_matched_dates'] if 'cf_matched_dates' in row else ''}")
    action_counts = Counter()
    reason_counts = Counter()
    for r in base:
        a = audit_leg(r)
        action_counts[a["action"]] += 1
        for reason in a["reasons"]:
            reason_counts[reason] += 1
    print(f"\nbase prebet audit actions={dict(action_counts)}")
    print(f"base prebet audit reasons={dict(reason_counts)}")
    print(f"base clean_v3 rows={sum(r['clean_v3'] for r in base)}")
    print("\nshadow record example:")
    ex = next((r for r in base if r["split"] == "test" and r["sport"] == "NCAAB" and r["clean_v3"]), None)
    if ex is None:
        ex = base[0]
    print(shadow_leg_record(ex))

    # Worked-example helpers: first multi-leg player group in NBA holdout.
    print("\nK7 worked group (first NBA holdout player with multiple legs):")
    by_player = defaultdict(list)
    for r in base:
        if r["sport"] == "NBA" and r["split"] == "holdout" and r["player"]:
            by_player[(r["date"], r["game"], r["player"])].append(r)
    for key, group in sorted(by_player.items()):
        if len(group) > 1:
            print("  key=", key)
            for x in sorted(group, key=lambda z: (-z["mid"], z["kalshi_ticker"], z["side"])):
                print(f"    {x['kalshi_ticker']} | {x['stat_family']} | ask={x['ask']:.2f} mid={x['mid']:.2f} "
                      f"y={int(x['outcome_hit'])} k7_keep={x['k7_keep']} stacked={x['stacked']}")
            break
    # Ladder top-prefix example: NCAAB max clean date, target 100x.
    print("\nladder 100x top-prefix example (NCAAB best clean date):")
    dates = sorted({r["date"] for r in base if r["sport"] == "NCAAB"})
    best = None
    for date in dates:
        pool = [r for r in base if r["sport"] == "NCAAB" and r["date"] == date and r["clean_v3"]]
        picked = independent_pick(pool, lambda x: (0 if x["is_floor"] else 1, -x["mid"], x["width_c"], x["age"], x["kalshi_ticker"], x["side"]), max_n=ladder_n_cap(100))
        if best is None or len(picked) > best[0]:
            best = (len(picked), date, picked)
    if best:
        n, date, picked = best
        prod_ask = math.prod(x["ask"] for x in picked)
        print(f"  date={date} clean_pool={n} cap={ladder_n_cap(100)} "
              f"product_ask={prod_ask:.6f} fair_mult={1/prod_ask:.2f} gate={ladder_gate(picked, 100)}")
    # First D16_CAP3 slip in NBA holdout or NCAAB test for worked example.
    print("\nD16_CAP3 worked slip (first available):")
    for sport in ("NBA", "NCAAB", "NHL", "NCAAF"):
        for date in sorted({r["date"] for r in base if r["sport"] == sport}):
            legs = build_dabble_pool(base, sport, date, cap_per_game=DABBLE_PER_GAME_CAP)
            if legs:
                print(f"  sport={sport} date={date} n={len(legs)} product_mid={math.prod(x['mid'] for x in legs):.6f} "
                      f"hit={int(all(x['outcome_hit']==1 for x in legs))}")
                for x in legs[:4]:
                    print(f"    {x['kalshi_ticker']} | {x['leg_type']} | {x['side']} | ask={x['ask']:.2f} mid={x['mid']:.2f} y={int(x['outcome_hit'])}")
                break
        else:
            continue
        break


def shadow_leg_record(row: dict) -> dict:
    fee = fee_dollars(row["ask"])
    audit = audit_leg(row)
    return {
        "schema": "cla819.leg_rules.shadow.v1",
        "prebet_action": audit["action"],
        "prebet_reasons": audit["reasons"],
        "eligible_v3": bool(row["clean_v3"] and audit["action"] == "KEEP"),
        "sport": row["sport"],
        "date": row["date"],
        "game": row["game"],
        "ticker": row["kalshi_ticker"],
        "series": row["series"],
        "side": row["side"],
        "leg_type": row["leg_type"],
        "stat_family": row["stat_family"],
        "player": row["player"],
        "team": row["team"],
        "ask": row["ask"], "bid": row["bid"], "mid": row["mid"],
        "p_leg": row["mid"], "width_c": row["width_c"], "quote_age_min": row["age"],
        "flags": {
            "k7_keep": row["k7_keep"], "k7_dropped": row["k7_dropped"],
            "k14_keep": row["k14_keep"], "k14_dropped": row["k14_dropped"],
            "k3_pass": row["k3_pass"], "is_floor": row["is_floor"],
            "k9_keep": row["k9_keep"], "middle": row["middle"], "mixed": row["mixed"],
            "booster": row["is_booster"], "right_tail_breakout": row["right_tail_breakout"],
        },
        "selection_effect": "none_shadow_only",
        "would_order": False,
        "fee": fee,
        "y": row["outcome_hit"],
        "d": row["outcome_hit"] - row["ask"] - fee,
    }


if __name__ == "__main__":
    main()

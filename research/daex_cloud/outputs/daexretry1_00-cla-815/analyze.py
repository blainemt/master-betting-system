#!/usr/bin/env python3
"""CLA-815 leg-selection rules, historical evaluation, and shadow prototype.

Research only. No bets, orders, RFQs, or live actions are created here.
Python standard library only. All writes stay in this output directory.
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
EXPECTED_SHA256 = "1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28"
LEDGER_PATH = OUT_DIR / "variant_ledger.csv"

CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
# Accepted CLA-781 scope decision: NCAAB is research-only, never live-promoted.
RESEARCH_ONLY_SPORTS = {"NCAAB"}
SPORT_TICKER_PREFIX = {
    "NCAAB": ("KXNCAAMB",),
    "NCAAF": ("KXNCAAF",),
    "NBA": ("KXNBA",),
    "NFL": ("KXNFL",),
    "NHL": ("KXNHL",),
    "MLB": ("KXMLB",),
}
MAX_DATE = "2026-12-26"
TRAIN_END = "2026-09-30"
TEST_END = "2026-11-30"
TAKER_FEE_RATE = 0.07
YES_PROP_PRICE_FLOOR = 0.96
PROP_WIDTH_GUARD_C = 5.0
FRESH_PROP_MIN = 30.0
FRESH_GAME_MIN = 120.0
TIGHT_GAME_MIN = 60.0
MID_CEILING_TIER1 = 0.90
MAX_COMBO_LEGS = 16
DABBLE_LEGS = 16
DABBLE_STAKE_DOLLARS = 1.00
LADDER_TARGETS = (100, 250, 500, 1000)
PAPER_STAKE_DOLLARS = 1.00
AUTO_CASH_OUT = False
LADDER_TIER_PRICE_FLOORS = {1: 0.90, 2: 0.87, 3: 0.84, 4: 0.0}
# Proposed shadow exposure caps in plain dollars.
EXPOSURE_CAPS_DOLLARS = {
    "per_ticket": 1.00,
    "per_player": 1.00,
    "per_game": 2.00,
    "per_sport": 5.00,
    "per_date": 10.00,
    "total_open": 20.00,
}

LEDGER_FIELDS = [
    "variant_id",
    "variant_label",
    "kind",
    "sport",
    "split",
    "n",
    "n_games",
    "n_dates",
    "hit_rate",
    "mean_p",
    "calib_gap",
    "brier",
    "ece",
    "mean_ask",
    "net_profit",
    "se_gap_game",
    "se_gap_date",
    "se_gap_max",
    "t_gap",
    "se_profit_game",
    "se_profit_date",
    "se_profit_max",
    "t_profit",
    "selected_on_train",
    "verdict",
    "notes",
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
        if path.is_file():
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest == EXPECTED_SHA256:
                return path
    raise FileNotFoundError(
        f"Expected {DATA_NAME} with SHA-256 {EXPECTED_SHA256} was not found locally"
    )


def split_for_date(day: str) -> str:
    if day <= TRAIN_END:
        return "train"
    if day <= TEST_END:
        return "test"
    return "holdout"


def is_player_prop(leg_type: str) -> bool:
    return leg_type in ("player_yes", "player_no")


def ticker_matches_sport(sport: str, ticker: str) -> bool:
    prefixes = SPORT_TICKER_PREFIX.get(sport, ())
    return any(ticker.startswith(prefix) for prefix in prefixes)


def fee_dollars(price: float) -> float:
    if not (0.0 < price < 1.0):
        raise ValueError(f"price must be strictly between 0 and 1, got {price!r}")
    return TAKER_FEE_RATE * price * (1.0 - price)


def leg_profit(outcome_hit: float, ask: float) -> float:
    """Dollar profit per one-contract $1 payout; fee is never multiplied by 100."""
    if outcome_hit not in (0.0, 1.0):
        raise ValueError("outcome_hit must be 0 or 1")
    return outcome_hit - ask - fee_dollars(ask)


def width_cents(bid: float, ask: float) -> float:
    return round(100.0 * (ask - bid), 6)


def mid_band(mid: float) -> str:
    mid_c = round(100.0 * mid, 6)
    if mid_c < 88.0:
        return "85-87"
    if mid_c < 90.0:
        return "88-89"
    if mid_c < 92.0:
        return "90-91"
    if mid_c < 94.0:
        return "92-93"
    return "94-95"


def ladder_tier_for_price(ask: float) -> int:
    if ask >= LADDER_TIER_PRICE_FLOORS[1]:
        return 1
    if ask >= LADDER_TIER_PRICE_FLOORS[2]:
        return 2
    if ask >= LADDER_TIER_PRICE_FLOORS[3]:
        return 3
    return 4


def prepare_row(raw: dict) -> dict:
    try:
        bid = float(raw["bid"])
        ask = float(raw["ask"])
        hit = float(raw["outcome_hit"])
        age = float(raw["quote_minutes_before_start"])
    except (TypeError, ValueError) as exc:
        raise ValueError(f"malformed numeric field in row: {raw!r}") from exc
    row = dict(raw)
    row.update(
        bid=bid,
        ask=ask,
        outcome_hit=hit,
        quote_minutes_before_start=age,
        mid=(bid + ask) / 2.0 if bid >= 0 and ask >= 0 else float("nan"),
        width_c=width_cents(bid, ask) if bid >= 0 and ask >= 0 else float("nan"),
        age=age,
    )
    row["fee"] = fee_dollars(ask) if 0 < ask < 1 else float("nan")
    row["profit"] = hit - ask - row["fee"] if 0 < ask < 1 and hit in (0.0, 1.0) else float("nan")
    row["split"] = split_for_date(row["date"])
    row["leg_class"] = row["leg_type"]
    row["g715_like"] = is_player_prop(row["leg_type"]) and row["width_c"] <= PROP_WIDTH_GUARD_C
    row["mid_band"] = mid_band(row["mid"]) if 0 < row["mid"] < 1 else ""
    row["ladder_tier"] = ladder_tier_for_price(ask) if 0 < ask < 1 else 4
    row["two_sided"] = 0.0 < bid < ask < 1.0
    row["sport_ticker_ok"] = ticker_matches_sport(row["sport"], row["kalshi_ticker"])
    row["prot_ok"] = not (
        row["leg_type"] == "player_yes" and not row["kalshi_ticker"].endswith("*PROT")
    )
    row["base_eligible"] = (
        row["sport"] in CORE_SPORTS
        and row["date"] <= MAX_DATE
        and row["sport_ticker_ok"]
        and row["two_sided"]
        and row["prot_ok"]
        and 0 < row["ask"] < 1
        and row["outcome_hit"] in (0.0, 1.0)
        and row["age"] > 0
    )
    return row


def load_rows(path: Path) -> tuple[list[dict], dict]:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != EXPECTED_SHA256:
        raise ValueError(f"SHA-256 mismatch: {digest} != {EXPECTED_SHA256}")
    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        raw_rows = list(csv.DictReader(handle))
    rows = [prepare_row(r) for r in raw_rows]
    conflicts = defaultdict(set)
    for r in rows:
        conflicts[(r["date"], r["kalshi_ticker"])].add(r["side"])
    conflicting_tickers = {k for k, v in conflicts.items() if len(v) > 1}
    audit = {
        "path": str(path),
        "sha256": digest,
        "raw_rows": len(raw_rows),
        "sports": Counter(r["sport"] for r in rows),
        "leg_types": Counter(r["leg_type"] for r in rows),
        "min_date": min(r["date"] for r in rows),
        "max_date": max(r["date"] for r in rows),
        "out_of_core_sport": sum(r["sport"] not in CORE_SPORTS for r in rows),
        "after_cutoff": sum(r["date"] > MAX_DATE for r in rows),
        "ticker_sport_mismatch": sum(not r["sport_ticker_ok"] for r in rows),
        "yes_props": sum(r["leg_type"] == "player_yes" for r in rows),
        "yes_props_missing_prot": sum(
            r["leg_type"] == "player_yes" and not r["kalshi_ticker"].endswith("*PROT")
            for r in rows
        ),
        "all_prot_tickers": sum(r["kalshi_ticker"].endswith("*PROT") for r in rows),
        "one_sided_quotes": sum(not r["two_sided"] for r in rows),
        "ask_outside_85_95": sum(not (0.85 <= r["ask"] <= 0.95) for r in rows),
        "nonpositive_age": sum(r["age"] <= 0 for r in rows),
        "duplicate_full_ids": len(rows)
        - len({(r["date"], r["sport"], r["game"], r["player"], r["team"], r["stat_family"], r["leg_type"], r["kalshi_ticker"], r["side"]) for r in rows}),
        "conflicting_ticker_pairs": len(conflicting_tickers),
        "conflicting_ticker_rows": sum(
            (r["date"], r["kalshi_ticker"]) in conflicting_tickers for r in rows
        ),
        "base_eligible_rows": sum(r["base_eligible"] for r in rows),
        "yes_props_missing_prot_by_sport": Counter(
            r["sport"]
            for r in rows
            if r["leg_type"] == "player_yes" and not r["kalshi_ticker"].endswith("*PROT")
        ),
        "yes_props_missing_prot_by_split": Counter(
            r["split"]
            for r in rows
            if r["leg_type"] == "player_yes" and not r["kalshi_ticker"].endswith("*PROT")
        ),
    }
    return rows, audit


def is_fresh(row: dict) -> bool:
    limit = FRESH_PROP_MIN if is_player_prop(row["leg_type"]) else FRESH_GAME_MIN
    return row["age"] <= limit


def is_fresh_tight(row: dict) -> bool:
    limit = FRESH_PROP_MIN if is_player_prop(row["leg_type"]) else TIGHT_GAME_MIN
    return row["age"] <= limit


def classify_cla781_action(row: dict, news_flag: bool = False) -> tuple[str, list[str]]:
    """Return shadow action KEEP/REQUOTE/DROP and reason codes.

    Stale or news legs are REQUOTE, never DROP solely for staleness/news.
    DROP is reserved for structural invalidity or the accepted width veto.
    """
    reasons: list[str] = []
    drop = False
    if row["sport"] not in CORE_SPORTS:
        reasons.append("sport_not_core")
        drop = True
    if row["date"] > MAX_DATE:
        reasons.append("date_after_cutoff")
        drop = True
    if not row.get("sport_ticker_ok", ticker_matches_sport(row["sport"], row["kalshi_ticker"])):
        reasons.append("ticker_sport_mismatch")
        drop = True
    if not (0 < row["bid"] < row["ask"] < 1):
        # One-sided/malformed quotes cannot support a two-sided mid anchor.
        reasons.append("one_sided_quote_requote")
    if not (0 < row["ask"] < 1):
        reasons.append("malformed_ask")
        drop = True
    if row["leg_type"] == "player_yes" and not row["kalshi_ticker"].endswith("*PROT"):
        reasons.append("yes_prop_missing_prot")
        drop = True
    if row["leg_type"] == "player_yes" and row["ask"] < YES_PROP_PRICE_FLOOR:
        reasons.append("yes_prop_below_96c_floor")
        drop = True
    if drop:
        return "DROP", sorted(set(reasons))
    if news_flag:
        reasons.append("news_flag_requote")
    if not is_fresh(row):
        reasons.append("stale_quote_requote")
    if not (0 < row["bid"] < row["ask"] < 1):
        return "REQUOTE", sorted(set(reasons)) if reasons else ["one_sided_quote_requote"]
    if reasons:
        return "REQUOTE", sorted(set(reasons))
    if row["width_c"] > PROP_WIDTH_GUARD_C:
        return "DROP", ["width_gt_5"]
    return "KEEP", ["ok_two_sided_fresh_width_ok"]


def shadow_record(row: dict, action: str | None = None, reasons: list[str] | None = None) -> dict:
    """Build one shadow-output record; never an order."""
    if action is None or reasons is None:
        action, computed_reasons = classify_cla781_action(row)
        reasons = computed_reasons if reasons is None else reasons
    if action not in ("KEEP", "REQUOTE", "DROP"):
        raise ValueError(f"invalid shadow action: {action!r}")
    if not (0 < row["ask"] < 1):
        raise ValueError("shadow row needs a valid ask")
    fee = fee_dollars(row["ask"])
    y = row["outcome_hit"] if row.get("outcome_hit") in (0.0, 1.0) else None
    d = (y - row["ask"] - fee) if y is not None else None
    return {
        "sport": row["sport"],
        "date": row["date"],
        "leg": {
            "ticker": row["kalshi_ticker"],
            "side": row["side"],
            "game": row["game"],
            "player": row["player"],
            "team": row["team"],
            "stat_family": row["stat_family"],
            "leg_type": row["leg_type"],
        },
        "leg_class": row["leg_type"],
        "ask": row["ask"],
        "bid": row["bid"],
        "mid": (row["bid"] + row["ask"]) / 2.0,
        "width_c": round(100.0 * (row["ask"] - row["bid"]), 6),
        "p_leg": (row["bid"] + row["ask"]) / 2.0,
        "mid_band": mid_band((row["bid"] + row["ask"]) / 2.0) if row["bid"] >= 0 else "",
        "quote_age_min": row.get("age", row.get("quote_minutes_before_start")),
        "g715_like": is_player_prop(row["leg_type"]) and 100.0 * (row["ask"] - row["bid"]) <= PROP_WIDTH_GUARD_C,
        "cla781_action": action,
        "reasons": reasons,
        "selection_effect": "none_shadow_only",
        "would_order": False,
        "fee": fee,
        "y": y,
        "d": d,
    }


# Candidate leg-rule variants. All are evaluated per sport; no cross-sport pooling.
def _v_baseline(r):
    return True


VARIANTS = [
    ("L00_baseline_all_eligible", "All eligible rows", "leg_rule", _v_baseline,
     "Reference only; no width/freshness/price guard."),
    ("L01_width_le5", "Width <= 5c", "leg_rule", lambda r: r["width_c"] <= 5.0,
     "Accepted 5c width block guard."),
    ("L02_width_le3", "Width <= 3c", "leg_rule", lambda r: r["width_c"] <= 3.0,
     "Tighter width ablation."),
    ("L03_width_gt5_veto", "Width > 5c", "veto_ablation", lambda r: r["width_c"] > 5.0,
     "Veto ablation: wide quotes must not be selected."),
    ("L04_fresh", "Fresh quote", "leg_rule", is_fresh,
     "Props <=30m and game markets <=120m."),
    ("L05_fresh_tight", "Fresh tight", "leg_rule", is_fresh_tight,
     "Props <=30m and game markets <=60m."),
    ("L06_w5_fresh_inherited_G715", "Width<=5 + fresh (inherited G715/CLA-781 guard)", "leg_rule",
     lambda r: r["width_c"] <= 5.0 and is_fresh(r),
     "Shadow-only inherited guard where a sport has no train support."),
    ("L07_w5_fresh_ask90", "Width<=5 + fresh + ask>=0.90", "leg_rule",
     lambda r: r["width_c"] <= 5.0 and is_fresh(r) and r["ask"] >= 0.90,
     "Adds safest price tier floor at ask."),
    ("L08_w5_fresh_ask92", "Width<=5 + fresh + ask>=0.92", "leg_rule",
     lambda r: r["width_c"] <= 5.0 and is_fresh(r) and r["ask"] >= 0.92,
     "Higher ask floor ablation."),
    ("L09_w3_fresh_ask90", "Width<=3 + fresh + ask>=0.90", "leg_rule",
     lambda r: r["width_c"] <= 3.0 and is_fresh(r) and r["ask"] >= 0.90,
     "Tighter width with ask floor."),
    ("L10_gameteam_w5_fresh", "Game team + width<=5 + fresh", "leg_rule",
     lambda r: r["leg_type"] == "game_team" and r["width_c"] <= 5.0 and is_fresh(r),
     "Game spread/ML sleeve."),
    ("L11_gametotal_w5_fresh", "Game total + width<=5 + fresh", "leg_rule",
     lambda r: r["leg_type"] == "game_total" and r["width_c"] <= 5.0 and is_fresh(r),
     "Game total sleeve."),
    ("L12_propno_w5_fresh", "Player NO + width<=5 + fresh<=30m", "leg_rule",
     lambda r: r["leg_type"] == "player_no" and r["width_c"] <= 5.0 and r["age"] <= 30.0,
     "Player NO prop sleeve; no *PROT suffix required by rule."),
    ("L13_propno_w5_fresh_ask90", "Player NO + width<=5 + fresh<=30m + ask>=0.90", "leg_rule",
     lambda r: r["leg_type"] == "player_no" and r["width_c"] <= 5.0 and r["age"] <= 30.0 and r["ask"] >= 0.90,
     "Player NO prop with ceiling price floor."),
    ("L14_propno_w5_fresh_ask92", "Player NO + width<=5 + fresh<=30m + ask>=0.92", "leg_rule",
     lambda r: r["leg_type"] == "player_no" and r["width_c"] <= 5.0 and r["age"] <= 30.0 and r["ask"] >= 0.92,
     "Higher player NO ask floor ablation."),
    ("L15_w5_fresh_mid90_ceiling", "Width<=5 + fresh + mid>=0.90 (ceiling tier 1)", "leg_rule",
     lambda r: r["width_c"] <= 5.0 and is_fresh(r) and r["mid"] >= MID_CEILING_TIER1,
     "Train-selected candidate in NCAAB/NCAAF; mid-anchor ceiling, not ask-only."),
    ("L16_w5_fresh_mid92", "Width<=5 + fresh + mid>=0.92", "leg_rule",
     lambda r: r["width_c"] <= 5.0 and is_fresh(r) and r["mid"] >= 0.92,
     "Higher mid-anchor ceiling ablation."),
    ("L17_stale_only_veto", "Stale quote only", "veto_ablation", lambda r: not is_fresh(r),
     "Veto ablation + requote behavior test; do not drop solely for staleness."),
]
VARIANTS_BY_ID = {v[0]: v for v in VARIANTS}
VETO_IDS = {v[0] for v in VARIANTS if v[2] == "veto_ablation"}
RESEARCH_VARIANTS = [
    ("R00_propyes_missing_prot_research", "YES player prop research (missing *PROT)", "research_only",
     lambda r: r["leg_type"] == "player_yes" and r["width_c"] <= 5.0 and r["age"] <= 30.0,
     "Research only; every row fails mandatory *PROT and 96c gate."),
    ("R01_propyes_prot_96c_mandatory_gate", "YES player prop *PROT + ask>=0.96 gate", "research_only",
     lambda r: r["leg_type"] == "player_yes" and r["kalshi_ticker"].endswith("*PROT") and r["ask"] >= YES_PROP_PRICE_FLOOR,
     "Mandatory operational gate; zero coverage in the 85-95c dataset."),
]


def ece_score(rows: list[dict]) -> float:
    if not rows:
        return float("nan")
    bins = defaultdict(list)
    for r in rows:
        # Equal-width 1c bins over the 85-95c support.
        idx = int(math.floor((r["mid"] - 0.85) / 0.01 + 1e-12))
        idx = max(0, min(9, idx))
        bins[idx].append(r)
    n = len(rows)
    total = 0.0
    for bucket in bins.values():
        w = len(bucket) / n
        total += w * abs(mean(x["outcome_hit"] for x in bucket) - mean(x["mid"] for x in bucket))
    return total


def cluster_se(values: list[float], clusters: list) -> float:
    n = len(values)
    if n < 2:
        return float("nan")
    mu = sum(values) / n
    sums = defaultdict(float)
    for value, cluster in zip(values, clusters):
        sums[cluster] += value - mu
    g = len(sums)
    if g < 2:
        return float("nan")
    return math.sqrt((g / (g - 1)) * sum(s * s for s in sums.values()) / (n * n))


def compute_metrics(rows: list[dict]) -> dict:
    n = len(rows)
    if n == 0:
        return {"n": 0}
    y = [r["outcome_hit"] for r in rows]
    p = [r["mid"] for r in rows]
    gap = [a - b for a, b in zip(y, p)]
    profit = [r["profit"] for r in rows]
    brier_vals = [(a - b) ** 2 for a, b in zip(y, p)]
    game_clusters = [(r["sport"], r["game"], r["date"]) for r in rows]
    date_clusters = [r["date"] for r in rows]
    se_gap_game = cluster_se(gap, game_clusters)
    se_gap_date = cluster_se(gap, date_clusters)
    se_profit_game = cluster_se(profit, game_clusters)
    se_profit_date = cluster_se(profit, date_clusters)
    finite_gap = [x for x in (se_gap_game, se_gap_date) if not math.isnan(x)]
    finite_profit = [x for x in (se_profit_game, se_profit_date) if not math.isnan(x)]
    se_gap_max = max(finite_gap) if finite_gap else float("nan")
    se_profit_max = max(finite_profit) if finite_profit else float("nan")
    avg_gap = mean(gap)
    avg_profit = mean(profit)
    def _t(avg, se):
        if not se or math.isnan(se) or se <= 1e-12:
            return float("nan")
        return avg / se

    return {
        "n": n,
        "n_games": len(set(game_clusters)),
        "n_dates": len(set(date_clusters)),
        "hit_rate": mean(y),
        "mean_p": mean(p),
        "calib_gap": avg_gap,
        "brier": mean(brier_vals),
        "ece": ece_score(rows),
        "mean_ask": mean(r["ask"] for r in rows),
        "net_profit": avg_profit,
        "se_gap_game": se_gap_game,
        "se_gap_date": se_gap_date,
        "se_gap_max": se_gap_max,
        "t_gap": _t(avg_gap, se_gap_max),
        "se_profit_game": se_profit_game,
        "se_profit_date": se_profit_date,
        "se_profit_max": se_profit_max,
        "t_profit": _t(avg_profit, se_profit_max),
    }


def select_on_train(
    rows: list[dict],
    sport: str,
    verbose: bool = False,
) -> dict | None:
    """Select one leg rule per sport from that sport's train rows ONLY.

    Criteria are fixed in advance: n>=200, >=20 dates, >=50 games, positive
    calibration gap, and Brier no worse than the sport's baseline. Rank by
    calibration gap, then lower Brier, then higher net profit. No cross-sport
    pooling is used.
    """
    train_rows = [r for r in rows if r["sport"] == sport and r["split"] == "train"]
    if not train_rows:
        return None
    baseline_metrics = compute_metrics([r for r in train_rows if _v_baseline(r)])
    base_brier = baseline_metrics["brier"]
    candidates = []
    for vid, label, kind, fn, note in VARIANTS:
        if kind != "leg_rule" or vid in VETO_IDS:
            continue
        subset = [r for r in train_rows if fn(r)]
        m = compute_metrics(subset)
        if m["n"] < 200 or m["n_dates"] < 20 or m["n_games"] < 50:
            continue
        if math.isnan(m["calib_gap"]) or m["calib_gap"] <= 0:
            continue
        if m["brier"] > base_brier:
            continue
        candidates.append((vid, m))
    if not candidates:
        return None
    candidates.sort(
        key=lambda vm: (
            -vm[1]["calib_gap"],
            vm[1]["brier"],
            -vm[1]["net_profit"],
            vm[0],
        )
    )
    chosen_id, chosen_metrics = candidates[0]
    if verbose:
        print(
            f"train selection {sport}: {chosen_id} n={chosen_metrics['n']} "
            f"games={chosen_metrics['n_games']} dates={chosen_metrics['n_dates']} "
            f"gap={chosen_metrics['calib_gap']:+.4f} brier={chosen_metrics['brier']:.4f}"
        )
    return {
        "sport": sport,
        "variant_id": chosen_id,
        "metrics": chosen_metrics,
        "candidates": candidates,
    }


def fmt(value, digits: int = 4) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "True" if value else "False"
    if isinstance(value, int):
        return str(value)
    if math.isnan(value):
        return ""
    return f"{value:.{digits}f}"


def build_ledger(rows: list[dict], selections: dict[str, dict | None]) -> list[dict]:
    base = [r for r in rows if r["base_eligible"]]
    research = [
        r for r in rows
        if r["sport"] in CORE_SPORTS and r["date"] <= MAX_DATE and r["two_sided"]
        and r["sport_ticker_ok"]
    ]
    ledger_rows = []
    for vid, label, kind, fn, note in VARIANTS:
        for sport in CORE_SPORTS:
            selected_id = selections.get(sport)["variant_id"] if selections.get(sport) else None
            for split in ("train", "test", "holdout"):
                subset = [
                    r for r in base
                    if r["sport"] == sport and r["split"] == split and fn(r)
                ]
                m = compute_metrics(subset)
                verdict = ""
                suffix = "_RESEARCH_ONLY" if sport in RESEARCH_ONLY_SPORTS else ""
                if split == "train" and selected_id == vid:
                    verdict = "TRAIN_SELECTED" + suffix
                elif selected_id == vid and split in ("test", "holdout"):
                    verdict = "TRAIN_SELECTED_OOS" + suffix
                ledger_rows.append(_ledger_row(
                    vid, label, kind, sport, split, m,
                    selected=(selected_id == vid),
                    verdict=verdict,
                    notes=note,
                ))
    for vid, label, kind, fn, note in RESEARCH_VARIANTS:
        for sport in CORE_SPORTS:
            for split in ("train", "test", "holdout"):
                subset = [
                    r for r in research
                    if r["sport"] == sport and r["split"] == split and fn(r)
                ]
                m = compute_metrics(subset)
                verdict = "EXCLUDED_MANDATORY_GATE" if vid.startswith("R00") else "ZERO_COVERAGE_MANDATORY_GATE"
                ledger_rows.append(_ledger_row(
                    vid, label, kind, sport, split, m,
                    selected=False,
                    verdict=verdict,
                    notes=note,
                ))
    return ledger_rows


def _ledger_row(
    vid: str,
    label: str,
    kind: str,
    sport: str,
    split: str,
    metrics: dict,
    *,
    selected: bool,
    verdict: str,
    notes: str,
    ticket_legs_min=None,
    ticket_legs_max=None,
    n_games_override=None,
) -> dict:
    row = {field: "" for field in LEDGER_FIELDS}
    row.update(
        variant_id=vid,
        variant_label=label,
        kind=kind,
        sport=sport,
        split=split,
        selected_on_train=selected,
        verdict=verdict,
        notes=notes,
    )
    if metrics.get("n", 0) == 0:
        row["n"] = 0
        return row
    for key in (
        "n", "n_games", "n_dates", "hit_rate", "mean_p", "calib_gap", "brier", "ece",
        "mean_ask", "net_profit", "se_gap_game", "se_gap_date", "se_gap_max", "t_gap",
        "se_profit_game", "se_profit_date", "se_profit_max", "t_profit",
    ):
        value = metrics.get(key)
        if key in ("n", "n_games", "n_dates"):
            row[key] = fmt(value)
        else:
            row[key] = fmt(value, 6)
    if n_games_override is not None:
        row["n_games"] = str(n_games_override)
    row["selected_on_train"] = selected
    if ticket_legs_min is not None:
        row["notes"] = f"{notes} legs={ticket_legs_min}-{ticket_legs_max}"
    return row


def write_ledger(rows: list[dict]) -> None:
    with LEDGER_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=LEDGER_FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def independent_pick(legs: list[dict], key_fn, n: int | None = None) -> list[dict]:
    """Greedy independence-constrained pick within one sport/date.

    Rules: one per ticker, one per player, max 2 per game, max 1 game-level
    leg (game_team or game_total) per game. Ranks with key_fn ascending.
    """
    picked = []
    per_game = defaultdict(int)
    per_game_level = defaultdict(int)
    players = set()
    tickers = set()
    for leg in sorted(legs, key=key_fn):
        ticker = leg["kalshi_ticker"]
        if ticker in tickers:
            continue
        if leg["player"] and leg["player"] in players:
            continue
        if per_game[leg["game"]] >= 2:
            continue
        if leg["leg_type"] in ("game_team", "game_total") and per_game_level[leg["game"]] >= 1:
            continue
        picked.append(leg)
        tickers.add(ticker)
        per_game[leg["game"]] += 1
        if leg["leg_type"] in ("game_team", "game_total"):
            per_game_level[leg["game"]] += 1
        if leg["player"]:
            players.add(leg["player"])
        if n is not None and len(picked) >= n:
            break
    return picked


def ticket_metrics(legs: list[dict], stake_dollars: float = PAPER_STAKE_DOLLARS) -> dict:
    if not legs:
        raise ValueError("ticket needs at least one leg")
    if not isinstance(stake_dollars, (int, float)) or isinstance(stake_dollars, bool):
        raise ValueError("stake must be a plain dollar number")
    if not math.isfinite(stake_dollars) or stake_dollars <= 0:
        raise ValueError("stake must be positive finite dollars")
    sports = {r["sport"] for r in legs}
    dates = {r["date"] for r in legs}
    if len(sports) != 1:
        raise ValueError("cross-sport ticket rejected")
    if len(dates) != 1:
        raise ValueError("cross-date ticket rejected")
    tickers = [r["kalshi_ticker"] for r in legs]
    if len(set(tickers)) != len(tickers):
        raise ValueError("duplicate ticker in ticket")
    product_ask = math.prod(r["ask"] for r in legs)
    product_mid = math.prod(r["mid"] for r in legs)
    ticket_fee = fee_dollars(product_ask)
    leg_fee_sum = sum(fee_dollars(r["ask"]) for r in legs)
    hit = 1.0 if all(r["outcome_hit"] == 1.0 for r in legs) else 0.0
    cost_per_contract = product_ask + ticket_fee
    contracts = stake_dollars / cost_per_contract
    sized_pnl = contracts * (hit - product_ask - ticket_fee)
    legsum_cost = product_ask + leg_fee_sum
    legsum_contracts = stake_dollars / legsum_cost
    legsum_pnl = legsum_contracts * (hit - product_ask - leg_fee_sum)
    return {
        "sport": next(iter(sports)),
        "date": next(iter(dates)),
        "leg_count": len(legs),
        "hit": hit,
        "product_ask": product_ask,
        "product_mid": product_mid,
        "ticket_fee": ticket_fee,
        "leg_fee_sum": leg_fee_sum,
        "stake_dollars": stake_dollars,
        "sized_pnl_dollars": sized_pnl,
        "legsum_pnl_dollars": legsum_pnl,
    }


def validate_combo_rules(
    legs: list[dict],
    *,
    platform: str,
    protected_picks: bool | None = None,
    auto_cash_out: bool = AUTO_CASH_OUT,
) -> None:
    if platform not in ("kalshi", "dabble"):
        raise ValueError("platform must be kalshi or dabble")
    if auto_cash_out is not False:
        raise ValueError("auto cash-out must be locked OFF")
    if platform == "kalshi":
        if protected_picks is not True:
            raise ValueError("Kalshi combos require protected_picks=True")
        for r in legs:
            if r["sport"] not in CORE_SPORTS:
                raise ValueError("non-core sport")
            if r["leg_type"] == "player_yes" and not r["kalshi_ticker"].endswith("*PROT"):
                raise ValueError("YES player prop missing *PROT")
            if r["leg_type"] == "player_yes" and r["ask"] < YES_PROP_PRICE_FLOOR:
                raise ValueError("YES player prop below 96c floor")
        if len(legs) > MAX_COMBO_LEGS:
            raise ValueError("combo exceeds 16-leg safe ceiling")
    else:
        if len(legs) != DABBLE_LEGS:
            raise ValueError("Dabble slips require exactly 16 legs")
    if len({r["sport"] for r in legs}) != 1:
        raise ValueError("cross-sport leg mixing rejected")
    if protected_picks is False and platform == "kalshi":
        raise ValueError("protected_picks cannot be False")
    if len({r["date"] for r in legs}) != 1:
        raise ValueError("legs must share one slate date")
    if any(r["date"] > MAX_DATE for r in legs):
        raise ValueError("date after cutoff")
    seen_tickers = set()
    seen_players = set()
    per_game = defaultdict(int)
    per_game_level = defaultdict(int)
    for r in legs:
        if r["kalshi_ticker"] in seen_tickers:
            raise ValueError("duplicate ticker")
        seen_tickers.add(r["kalshi_ticker"])
        if r["player"]:
            if r["player"] in seen_players:
                raise ValueError("duplicate player")
            seen_players.add(r["player"])
        per_game[r["game"]] += 1
        if per_game[r["game"]] > 2:
            raise ValueError("more than 2 legs from one game")
        if r["leg_type"] in ("game_team", "game_total"):
            per_game_level[r["game"]] += 1
            if per_game_level[r["game"]] > 1:
                raise ValueError("more than one game-level leg from one game")


def choose_same_tier_replacement(
    candidates: list[dict],
    *,
    sport: str,
    date: str,
    target_tier: int,
    capped_players: set[str],
    player_only: bool = True,
) -> dict:
    """Same-tier, different-player replacement; never drop to a tighter rung."""
    if target_tier not in LADDER_TIER_PRICE_FLOORS:
        raise ValueError("invalid target tier")
    options = []
    for r in candidates:
        if r["sport"] != sport or r["date"] != date:
            continue
        if ladder_tier_for_price(r["ask"]) != target_tier:
            continue
        if player_only and not (r.get("player") and is_player_prop(r["leg_type"])):
            continue
        if r["player"] in capped_players:
            continue
        action, _ = classify_cla781_action(r)
        if action != "KEEP":
            continue
        if r["width_c"] > PROP_WIDTH_GUARD_C or not is_fresh(r):
            continue
        options.append(r)
    if not options:
        raise ValueError(f"No same-tier replacement at tier {target_tier} for {sport} {date}")
    options.sort(key=lambda r: (-r["mid"], r["width_c"], r["age"], r["kalshi_ticker"]))
    return options[0]


def ladder_gate(target_multiple: int, max_legs: int = MAX_COMBO_LEGS) -> dict:
    """Fail-closed check for 100x/250x/500x/1000x payout-multiple ladders."""
    if target_multiple <= 1:
        raise ValueError("target multiple must be > 1")
    if max_legs < 1:
        raise ValueError("max_legs must be positive")
    # Fewest legs possible uses the cheapest permitted ask (85c).
    min_legs_at_85c = math.ceil(math.log(target_multiple) / math.log(1.0 / 0.85))
    # With every leg at the safest ceiling (95c), more legs are needed.
    min_legs_at_95c = math.ceil(math.log(target_multiple) / math.log(1.0 / 0.95))
    min_legs_at_tier1_floor = math.ceil(
        math.log(target_multiple) / math.log(1.0 / LADDER_TIER_PRICE_FLOORS[1])
    )
    allowed = min_legs_at_85c <= max_legs
    reason = (
        "TARGET_REACHABLE_WITHIN_CAP"
        if allowed
        else (
            f"BLOCKED_MIN_{min_legs_at_85c}_LEGS_GT_{max_legs}_LEG_CAP;"
            f"TIER1_NEEDS_{min_legs_at_tier1_floor}_AT_90c_UP_TO_{min_legs_at_95c}_AT_95c"
        )
    )
    return {
        "target_multiple": target_multiple,
        "max_legs": max_legs,
        "min_legs_at_85c": min_legs_at_85c,
        "min_legs_at_90c": min_legs_at_tier1_floor,
        "min_legs_at_95c": min_legs_at_95c,
        "allowed": allowed,
        "reason": reason,
    }


def simulate_ticket_variants(base: list[dict]) -> list[dict]:
    """Dabble 16-leg Kalshi-proxy slips and ladder stress tests (not live orders)."""
    rows_out = []
    gate = lambda r: r["width_c"] <= 5.0 and is_fresh(r)
    by_day = defaultdict(list)
    for r in base:
        if gate(r):
            by_day[(r["sport"], r["date"])].append(r)
    key_mid = lambda x: (-x["mid"], x["width_c"], x["age"], x["kalshi_ticker"])
    key_ask = lambda x: (-x["ask"], x["width_c"], x["age"], x["kalshi_ticker"])
    for vid, label, key_fn in (
        ("D16_PROXY_RANK_MID_ANCHOR", "Dabble 16-leg proxy ranked by two-sided mid anchor", key_mid),
        ("D16_PROXY_RANK_ASK_ONLY", "Dabble 16-leg proxy ranked by ask only (veto comparator)", key_ask),
    ):
        for sport in CORE_SPORTS:
            for split in ("train", "test", "holdout"):
                tickets = []
                for (sport_key, day), legs in sorted(by_day.items()):
                    if sport_key != sport or split_for_date(day) != split:
                        continue
                    picked = independent_pick(legs, key_fn, DABBLE_LEGS)
                    if len(picked) < DABBLE_LEGS:
                        continue
                    tickets.append(ticket_metrics(picked, DABBLE_STAKE_DOLLARS))
                metrics = _ticket_metrics_summary(tickets)
                verdict = "SHADOW_ONLY_PROXY_NO_DABBLE_DATA"
                note = (
                    "Kalshi-proxy all-or-nothing 16-leg slips; $1.00 stake; "
                    "fee once on product ask; not actual Dabble odds."
                )
                rows_out.append(_ticket_ledger_row(
                    vid, label, "ticket_proxy", sport, split, metrics,
                    verdict=verdict, notes=note,
                    legs_min=16 if tickets else None, legs_max=16 if tickets else None,
                ))
    # Upper-bound ladder stress tests intentionally violate the live 16-leg cap.
    for target in LADDER_TARGETS:
        vid = f"LADDER_{target}x_STRESS"
        label = f"{target}x ladder stress test above 16-leg safe cap"
        for sport in CORE_SPORTS:
            for split in ("train", "test", "holdout"):
                tickets = []
                lengths = []
                for (sport_key, day), legs in sorted(by_day.items()):
                    if sport_key != sport or split_for_date(day) != split:
                        continue
                    picked = independent_pick(legs, key_mid, None)
                    chosen = []
                    product_ask = 1.0
                    for leg in picked:
                        chosen.append(leg)
                        product_ask *= leg["ask"]
                        if product_ask <= 1.0 / target:
                            break
                    if product_ask <= 1.0 / target:
                        tickets.append(ticket_metrics(chosen, PAPER_STAKE_DOLLARS))
                        lengths.append(len(chosen))
                metrics = _ticket_metrics_summary(tickets)
                note = (
                    f"UPPER-BOUND STRESS ONLY; violates {MAX_COMBO_LEGS}-leg live cap; "
                    f"gate={ladder_gate(target)['reason']}"
                )
                rows_out.append(_ticket_ledger_row(
                    vid, label, "ladder_stress", sport, split, metrics,
                    verdict="KILL_BLOCKED_LADDER",
                    notes=note,
                    legs_min=(min(lengths) if lengths else None),
                    legs_max=(max(lengths) if lengths else None),
                ))
    return rows_out


def _ticket_metrics_summary(tickets: list[dict]) -> dict:
    if not tickets:
        return {"n": 0}
    dates = [t["date"] for t in tickets]
    # One ticket per sport/date in this prototype; date is the cluster.
    y = [t["hit"] for t in tickets]
    p = [t["product_mid"] for t in tickets]
    gap = [a - b for a, b in zip(y, p)]
    pnl = [t["sized_pnl_dollars"] for t in tickets]
    se_gap = cluster_se(gap, dates)
    se_profit = cluster_se(pnl, dates)

    def _t(avg, se):
        if not se or math.isnan(se) or se <= 1e-12:
            return float("nan")
        return avg / se

    return {
        "n": len(tickets),
        "n_games": 0,
        "n_dates": len(set(dates)),
        "hit_rate": mean(y),
        "mean_p": mean(p),
        "calib_gap": mean(gap),
        "brier": mean((a - b) ** 2 for a, b in zip(y, p)),
        "ece": float("nan"),
        "mean_ask": mean(t["product_ask"] for t in tickets),
        "net_profit": mean(pnl),
        "se_gap_game": float("nan"),
        "se_gap_date": se_gap,
        "se_gap_max": se_gap,
        "t_gap": _t(mean(gap), se_gap),
        "se_profit_game": float("nan"),
        "se_profit_date": se_profit,
        "se_profit_max": se_profit,
        "t_profit": _t(mean(pnl), se_profit),
    }


def _ticket_ledger_row(
    vid, label, kind, sport, split, metrics, *, verdict, notes, legs_min, legs_max
) -> dict:
    row = _ledger_row(
        vid, label, kind, sport, split, metrics,
        selected=False, verdict=verdict, notes=notes,
        ticket_legs_min=legs_min, ticket_legs_max=legs_max,
        n_games_override=(0 if metrics.get("n", 0) else None),
    )
    if legs_min is not None:
        row["notes"] = f"{notes} legs={legs_min}-{legs_max}"
    return row


def monthly_walk_forward(base: list[dict]) -> list[dict]:
    """Chronological monthly reselect using only dates before month start."""
    months = ("2026-10", "2026-11", "2026-12")
    out = []
    for month in months:
        month_start = f"{month}-01"
        for sport in CORE_SPORTS:
            prior = [r for r in base if r["date"] < month_start]
            selected = select_on_train(prior, sport)
            if selected:
                vid = selected["variant_id"]
                fn = VARIANTS_BY_ID[vid][3]
                fallback = False
            else:
                vid = "L06_w5_fresh_inherited_G715"
                fn = VARIANTS_BY_ID[vid][3]
                fallback = True
            month_rows = [
                r for r in base
                if r["date"].startswith(month) and r["sport"] == sport and fn(r)
            ]
            m = compute_metrics(month_rows)
            if m["n"] > 0:
                out.append({
                    "month": month,
                    "sport": sport,
                    "variant_id": vid,
                    "fallback": fallback,
                    "metrics": m,
                })
    return out


def walk_forward_aggregate(monthly_rows: list[dict]) -> dict[str, dict]:
    by_sport = defaultdict(list)
    for entry in monthly_rows:
        # Reconstruct only through stored metrics? We need raw rows for aggregate;
        # handled by caller storing rows separately instead.
        by_sport[entry["sport"]].append(entry)
    return {}


def run_walk_forward(base: list[dict]) -> tuple[list[dict], dict[str, dict]]:
    months = ("2026-10", "2026-11", "2026-12")
    monthly = []
    collected = defaultdict(list)
    for month in months:
        month_start = f"{month}-01"
        for sport in CORE_SPORTS:
            prior = [r for r in base if r["date"] < month_start]
            selected = select_on_train(prior, sport)
            if selected:
                vid = selected["variant_id"]
                fn = VARIANTS_BY_ID[vid][3]
                fallback = False
            else:
                vid = "L06_w5_fresh_inherited_G715"
                fn = VARIANTS_BY_ID[vid][3]
                fallback = True
            month_rows = [
                r for r in base
                if r["date"].startswith(month) and r["sport"] == sport and fn(r)
            ]
            m = compute_metrics(month_rows)
            if m["n"] > 0:
                monthly.append({
                    "month": month,
                    "sport": sport,
                    "variant_id": vid,
                    "fallback": fallback,
                    "metrics": m,
                })
                collected[sport].extend(month_rows)
    aggregate = {sport: compute_metrics(rs) for sport, rs in collected.items()}
    return monthly, aggregate


def find_worked_examples(rows: list[dict], base: list[dict]) -> dict:
    examples = {}
    examples["wide"] = next(r for r in base if r["width_c"] > 5.0)
    examples["stale"] = next(r for r in base if not is_fresh(r))
    examples["one_sided"] = next(r for r in rows if not r["two_sided"])
    examples["missing_prot"] = next(
        r for r in rows if r["leg_type"] == "player_yes" and not r["kalshi_ticker"].endswith("*PROT")
    )
    examples["fresh_valid"] = next(
        r for r in base
        if r["split"] == "test" and r["sport"] == "NCAAB"
        and r["width_c"] <= 5.0 and is_fresh(r) and r["mid"] >= 0.90
    )
    # 16-leg worked slip: earliest test NCAAB proxy under L06 ranked by mid.
    gate = lambda r: r["width_c"] <= 5.0 and is_fresh(r)
    by_day = defaultdict(list)
    for r in base:
        if gate(r):
            by_day[(r["sport"], r["date"])].append(r)
    key_mid = lambda x: (-x["mid"], x["width_c"], x["age"], x["kalshi_ticker"])
    slip = None
    for (sport, day), legs in sorted(by_day.items()):
        if sport != "NCAAB" or split_for_date(day) != "test":
            continue
        picked = independent_pick(legs, key_mid, DABBLE_LEGS)
        if len(picked) == DABBLE_LEGS:
            slip = (sport, day, picked, ticket_metrics(picked, DABBLE_STAKE_DOLLARS))
            break
    examples["slip16"] = slip
    # NFL or NBA tier-1 player replacement example.
    tier1_props = [
        r for r in base
        if r["sport"] in ("NFL", "NBA", "NHL") and r["leg_type"] == "player_no"
        and r["width_c"] <= 5.0 and is_fresh(r) and ladder_tier_for_price(r["ask"]) == 1
    ]
    by_day_prop = defaultdict(list)
    for r in tier1_props:
        by_day_prop[(r["sport"], r["date"])].append(r)
    replacement_example = None
    for (sport, day), legs in sorted(by_day_prop.items()):
        players = {}
        for r in sorted(legs, key=key_mid):
            if r["player"] not in players:
                players[r["player"]] = r
        if len(players) >= 2:
            ordered = sorted(players.values(), key=key_mid)
            capped = ordered[0]
            repl = choose_same_tier_replacement(
                base, sport=sport, date=day, target_tier=1,
                capped_players={capped["player"]},
            )
            replacement_example = (capped, repl)
            break
    examples["replacement"] = replacement_example
    return examples


def main() -> None:
    path = locate_dataset()
    rows, audit = load_rows(path)
    base = [r for r in rows if r["base_eligible"]]
    print(f"data_path={path}")
    print(f"sha256={audit['sha256']}")
    print(f"raw_rows={audit['raw_rows']} base_eligible={audit['base_eligible_rows']}")
    print(f"dates={audit['min_date']}..{audit['max_date']} sports={dict(audit['sports'])}")
    print("exclusions:")
    for key in (
        "out_of_core_sport", "after_cutoff", "ticker_sport_mismatch",
        "yes_props", "yes_props_missing_prot", "all_prot_tickers",
        "one_sided_quotes", "ask_outside_85_95", "nonpositive_age",
        "duplicate_full_ids", "conflicting_ticker_pairs", "conflicting_ticker_rows",
    ):
        print(f"  {key}={audit[key]}")
    print(f"yes_props_missing_prot_by_sport={dict(audit['yes_props_missing_prot_by_sport'])}")
    print(f"yes_props_missing_prot_by_split={dict(audit['yes_props_missing_prot_by_split'])}")
    print("\nbase rows by sport/split:")
    for sport in CORE_SPORTS:
        counts = {
            split: sum(r["sport"] == sport and r["split"] == split for r in base)
            for split in ("train", "test", "holdout")
        }
        print(f"  {sport}: {counts}")
        for split in ("train", "test", "holdout"):
            sub = [r for r in base if r["sport"] == sport and r["split"] == split]
            if sub:
                lt = Counter(r["leg_type"] for r in sub)
                print(f"    {split} leg_types={dict(lt)} games={len({r['game'] for r in sub})} dates={len({r['date'] for r in sub})}")

    selections = {sport: select_on_train(base, sport, verbose=True) for sport in CORE_SPORTS}
    print("\ntrain selections:")
    for sport in CORE_SPORTS:
        sel = selections[sport]
        if sel:
            tag = " [RESEARCH_ONLY per accepted CLA-781 scope]" if sport in RESEARCH_ONLY_SPORTS else ""
            print(f"  {sport}: {sel['variant_id']}{tag}")
        else:
            print(f"  {sport}: NONE (insufficient sport-local train clusters/data)")

    ledger = build_ledger(rows, selections)
    ticket_rows = simulate_ticket_variants(base)
    ledger.extend(ticket_rows)
    write_ledger(ledger)
    print(f"\nwrote {LEDGER_PATH} rows={len(ledger)}")

    print("\nkey leg metrics (selected or inherited shadow):")
    for sport in CORE_SPORTS:
        sel = selections.get(sport)
        vid = sel["variant_id"] if sel else "L06_w5_fresh_inherited_G715"
        label = "SELECTED" if sel else "SHADOW_INHERITED"
        fn = VARIANTS_BY_ID[vid][3]
        for split in ("train", "test", "holdout"):
            sub = [r for r in base if r["sport"] == sport and r["split"] == split and fn(r)]
            m = compute_metrics(sub)
            if m["n"] == 0:
                print(f"  {sport:5s} {split:7s} {label} {vid} n=0")
                continue
            print(
                f"  {sport:5s} {split:7s} {label} {vid} n={m['n']} g={m['n_games']} d={m['n_dates']} "
                f"hit={m['hit_rate']:.4f} p={m['mean_p']:.4f} gap={m['calib_gap']:+.4f} "
                f"brier={m['brier']:.4f} ece={m['ece']:.4f} profit={m['net_profit']:+.4f} "
                f"se_prof_g={m['se_profit_game']:.4f} se_prof_d={m['se_profit_date']:.4f} "
                f"se_prof_max={m['se_profit_max']:.4f} t_prof={m['t_profit']:+.2f} "
                f"se_gap_max={m['se_gap_max']:.4f} t_gap={m['t_gap']:+.2f}"
            )

    print("\nwalk-forward monthly reselect (2026-10..2026-12, prior dates only):")
    monthly, wf_agg = run_walk_forward(base)
    for entry in monthly:
        m = entry["metrics"]
        print(
            f"  {entry['month']} {entry['sport']:5s} {entry['variant_id']:35s} "
            f"fallback={entry['fallback']} n={m['n']} hit={m['hit_rate']:.4f} "
            f"p={m['mean_p']:.4f} gap={m['calib_gap']:+.4f} brier={m['brier']:.4f} "
            f"profit={m['net_profit']:+.4f} t_prof={m['t_profit']:+.2f}"
        )
    print("walk-forward aggregate per sport:")
    for sport in CORE_SPORTS:
        if sport not in wf_agg:
            print(f"  {sport}: n=0")
            continue
        m = wf_agg[sport]
        print(
            f"  {sport}: n={m['n']} g={m['n_games']} d={m['n_dates']} hit={m['hit_rate']:.4f} "
            f"p={m['mean_p']:.4f} gap={m['calib_gap']:+.4f} brier={m['brier']:.4f} "
            f"profit={m['net_profit']:+.4f} se_profit_max={m['se_profit_max']:.4f} "
            f"t_profit={m['t_profit']:+.2f} se_gap_max={m['se_gap_max']:.4f} t_gap={m['t_gap']:+.2f}"
        )

    print("\nticket proxy and ladder stress summary:")
    for row in ticket_rows:
        if row["n"] in ("", "0", 0):
            continue
        print(
            f"  {row['variant_id']:28s} {row['sport']:5s} {row['split']:7s} n={row['n']} "
            f"hit={row['hit_rate']} p={row['mean_p']} brier={row['brier']} "
            f"profit={row['net_profit']} t_profit={row['t_profit']} notes={row['notes']}"
        )

    print("\nladder gates:")
    for target in LADDER_TARGETS:
        gate = ladder_gate(target)
        print(f"  {target}x -> {gate}")

    examples = find_worked_examples(rows, base)
    print("\nworked examples:")
    for key in ("wide", "stale", "one_sided", "missing_prot", "fresh_valid"):
        r = examples[key]
        action, reasons = classify_cla781_action(r)
        print(
            f"  {key}: date={r['date']} sport={r['sport']} ticker={r['kalshi_ticker']} "
            f"type={r['leg_type']} side={r['side']} bid={r['bid']} ask={r['ask']} "
            f"mid={r['mid']:.4f} width_c={r['width_c']} age={r['age']} "
            f"action={action} reasons={reasons}"
        )
    if examples["slip16"]:
        sport, day, picked, tm = examples["slip16"]
        print(f"  slip16: sport={sport} date={day} legs={len(picked)}")
        for r in picked:
            print(
                f"    {r['kalshi_ticker']} | {r['leg_type']} | {r['side']} | "
                f"{r['player'] or r['team']} | ask={r['ask']:.2f} bid={r['bid']:.2f} "
                f"mid={r['mid']:.2f} w={r['width_c']:.0f}c age={r['age']:.1f}m y={int(r['outcome_hit'])}"
            )
        print(
            f"    product_ask={tm['product_ask']:.6f} product_mid={tm['product_mid']:.6f} "
            f"ticket_fee={tm['ticket_fee']:.6f} hit={tm['hit']} stake=${tm['stake_dollars']:.2f} "
            f"sized_pnl=${tm['sized_pnl_dollars']:.4f} legsum_pnl=${tm['legsum_pnl_dollars']:.4f}"
        )
    if examples["replacement"]:
        capped, repl = examples["replacement"]
        print(
            f"  replacement: sport={capped['sport']} date={capped['date']} "
            f"capped={capped['player']} {capped['kalshi_ticker']} tier={ladder_tier_for_price(capped['ask'])} -> "
            f"replacement={repl['player']} {repl['kalshi_ticker']} "
            f"tier={ladder_tier_for_price(repl['ask'])} ask={repl['ask']:.2f} mid={repl['mid']:.2f}"
        )
    # Shadow schema example.
    rec = shadow_record(examples["fresh_valid"])
    print(f"\nshadow_record_keys={list(rec.keys())}")
    print(f"shadow_record_action={rec['cla781_action']} selection_effect={rec['selection_effect']} y={rec['y']} d={rec['d']:.6f}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""CLA-831 failure-mode postmortem and counterfactual prototype.

Research only. No bets, orders, RFQs, production edits, or database access.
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
YES_PROP_FLOOR = 0.96
PROP_WIDTH_GUARD_C = 5.0
REF_WIDTH_C = 8.0
FRESH_PROP_MIN = 30.0
FRESH_GAME_MIN = 120.0
TIGHT_GAME_MIN = 60.0
MID_FLOOR = 0.90
MID_STRICT = 0.92
MID_LOOSE = 0.88
MAX_COMBO_LEGS = 16
DABBLE_LEGS = 16
PAPER_STAKE = 1.0
AUTO_CASH_OUT = False
OCCURRENCE_SHIFT_SECONDS = 3 * 3600
REPRICE_TOL = 0.0101
QUOTE_MAX_AGE_SECONDS = 60
HOLD_MAX_SECONDS = 300
REPRICE_LOOP_CAP = 2
INJURY_HOLD_MINUTES = 15

LEDGER_FIELDS = [
    "variant_id", "variant_label", "kind", "sport", "split",
    "n", "n_games", "n_dates", "hit_rate", "mean_p", "calib_gap",
    "brier", "ece", "mean_ask", "net_profit",
    "se_gap_game", "se_gap_date", "se_gap_max", "t_gap",
    "se_profit_game", "se_profit_date", "se_profit_max", "t_profit", "mean_mult_fair",
    "cf_removed_misses", "cf_removed_winners", "cf_added_winners", "cf_added_misses",
    "cf_delta_hit_rate", "cf_matched_dates", "cf_ref_ticket_hit", "cf_fix_ticket_hit",
    "cf_ticket_delta", "selected_on_train", "verdict", "notes",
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
    return any(ticker.startswith(p) for p in SPORT_TICKER_PREFIX.get(sport, ()))


def fee_dollars(price: float) -> float:
    if not (0.0 < price < 1.0):
        raise ValueError(f"price must be in (0,1), got {price!r}")
    return TAKER_FEE_RATE * price * (1.0 - price)


def leg_profit(outcome_hit: float, ask: float) -> float:
    if outcome_hit not in (0.0, 1.0):
        raise ValueError("outcome_hit must be 0/1")
    return outcome_hit - ask - fee_dollars(ask)


def width_c(ask: float, bid: float) -> float:
    return round(100.0 * (ask - bid), 6)


def fresh(row: dict) -> bool:
    return row["age"] <= (FRESH_PROP_MIN if is_player_prop(row["leg_type"]) else FRESH_GAME_MIN)


def fresh_tight(row: dict) -> bool:
    return row["age"] <= (FRESH_PROP_MIN if is_player_prop(row["leg_type"]) else TIGHT_GAME_MIN)


def public_proxy_class(row: dict) -> str:
    lt, side = row["leg_type"], row["side"]
    if lt == "player_yes":
        return "PROT_YES_MISSING_PROT"
    if lt == "player_no":
        return "PROP_CEILING_NO"
    if lt == "game_total" and side == "no":
        return "TAIL_TOTAL_NO"
    if lt == "game_total" and side == "yes":
        return "TOTAL_YES_FLOOR"
    if lt == "game_team" and side == "no":
        return "ALT_SPREAD_NO"
    if lt == "game_team" and side == "yes":
        return "ALT_SPREAD_YES"
    return "OTHER"


def prepare_row(raw: dict, rid: int) -> dict:
    row = dict(raw)
    for key in ("bid", "ask", "outcome_hit", "quote_minutes_before_start"):
        row[key] = float(raw[key])
    row["age"] = row["quote_minutes_before_start"]
    row["mid"] = (row["bid"] + row["ask"]) / 2.0
    row["width_c"] = width_c(row["ask"], row["bid"])
    row["fee"] = fee_dollars(row["ask"]) if 0 < row["ask"] < 1 else float("nan")
    row["profit"] = leg_profit(row["outcome_hit"], row["ask"]) if 0 < row["ask"] < 1 else float("nan")
    row["split"] = split_for_date(row["date"])
    row["rid"] = rid
    row["leg_class"] = public_proxy_class(row)
    row["g715_like"] = is_player_prop(row["leg_type"]) and row["width_c"] <= PROP_WIDTH_GUARD_C
    row["ticker_sport_ok"] = ticker_matches_sport(row["sport"], row["kalshi_ticker"])
    row["two_sided"] = 0.0 < row["bid"] < row["ask"] < 1.0
    row["prot_ok"] = not (
        row["leg_type"] == "player_yes" and not row["kalshi_ticker"].endswith("*PROT")
    )
    row["yes_prop_floor_ok"] = (
        row["leg_type"] != "player_yes" or row["ask"] >= YES_PROP_FLOOR
    )
    row["base_eligible"] = (
        row["sport"] in CORE_SPORTS
        and row["date"] <= MAX_DATE
        and row["ticker_sport_ok"]
        and row["two_sided"]
        and row["prot_ok"]
        and 0.85 <= row["ask"] <= 0.95
        and row["outcome_hit"] in (0.0, 1.0)
        and row["age"] > 0
    )
    return row


def load_rows(path: Path) -> tuple[list[dict], dict]:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != EXPECTED_SHA256:
        raise ValueError(f"SHA-256 mismatch: {digest}")
    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        raw_rows = list(csv.DictReader(handle))
    rows = [prepare_row(r, i) for i, r in enumerate(raw_rows)]
    conflicts = defaultdict(set)
    for r in rows:
        conflicts[(r["date"], r["kalshi_ticker"])].add(r["side"])
    conflict_keys = {k for k, v in conflicts.items() if len(v) > 1}
    audit = {
        "path": str(path),
        "sha256": digest,
        "raw_rows": len(raw_rows),
        "sports": Counter(r["sport"] for r in rows),
        "classes": Counter(r["leg_class"] for r in rows),
        "min_date": min(r["date"] for r in rows),
        "max_date": max(r["date"] for r in rows),
        "out_of_core_sport": sum(r["sport"] not in CORE_SPORTS for r in rows),
        "after_cutoff": sum(r["date"] > MAX_DATE for r in rows),
        "ticker_sport_mismatch": sum(not r["ticker_sport_ok"] for r in rows),
        "yes_props": sum(r["leg_type"] == "player_yes" for r in rows),
        "yes_props_missing_prot": sum(
            r["leg_type"] == "player_yes" and not r["kalshi_ticker"].endswith("*PROT")
            for r in rows
        ),
        "yes_props_by_sport": Counter(
            r["sport"] for r in rows if r["leg_type"] == "player_yes"
        ),
        "yes_props_by_split": Counter(
            r["split"] for r in rows if r["leg_type"] == "player_yes"
        ),
        "all_prot_tickers": sum(r["kalshi_ticker"].endswith("*PROT") for r in rows),
        "one_sided_quotes": sum(not r["two_sided"] for r in rows),
        "ask_outside_85_95": sum(not (0.85 <= r["ask"] <= 0.95) for r in rows),
        "nonpositive_age": sum(r["age"] <= 0 for r in rows),
        "conflicting_ticker_pairs": len(conflict_keys),
        "conflicting_ticker_rows": sum(
            (r["date"], r["kalshi_ticker"]) in conflict_keys for r in rows
        ),
        "base_eligible_rows": sum(r["base_eligible"] for r in rows),
        "duplicate_full_ids": len(rows)
        - len({(r["date"], r["sport"], r["game"], r["player"], r["team"],
                r["stat_family"], r["leg_type"], r["kalshi_ticker"], r["side"]) for r in rows}),
    }
    return rows, audit


# ---------------- CLA-804 defect regression fixtures ----------------

CANON_MAP = {
    "prot_yes_96": "PROT_YES",
    "prot_floor_yes": "PROT_YES",
    "prot_yes_floor": "PROT_YES",
    "prot_yes": "PROT_YES",
    "prop_ceiling_no": "PROP_CEILING_NO",
    "prop_no": "PROP_CEILING_NO",
    "tail_total_no": "TAIL_TOTAL_NO",
    "alt_spread_no": "ALT_SPREAD_NO",
    "total_yes_floor": "TOTAL_YES_FLOOR",
}


def canon_class(raw_class: object) -> str:
    if not isinstance(raw_class, str):
        return "OTHER"
    key = raw_class.strip().lower()
    return CANON_MAP.get(key, "OTHER")


def effective_tip(record: dict) -> tuple[float | None, str]:
    """Conservative pregame clock: occurrence-derived times are shifted -3h."""
    candidates = []
    for key, label in (
        ("tip_sched", "sched"),
        ("tip_espn", "espn"),
        ("tip_oddsapi", "oddsapi"),
    ):
        value = record.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
            candidates.append((float(value), label))
    occ = record.get("tip_occ")
    source = record.get("start_source")
    if isinstance(occ, (int, float)) and not isinstance(occ, bool) and occ > 0:
        if source == "odds_api_commence":
            candidates.append((float(occ), "oddsapi_occ"))
        else:
            candidates.append((float(occ) - OCCURRENCE_SHIFT_SECONDS, "occ_minus_3h"))
    if not candidates:
        return None, "missing"
    tip, label = min(candidates, key=lambda x: x[0])
    return tip, label


def live_layer_decision(record: dict) -> dict:
    """Small fixture implementation of CLA-804 v2 submit-time checks."""
    flags = []
    sport = record.get("sport")
    if sport not in CORE_SPORTS:
        return {"action": "BLOCK_RULE_SPORT", "reason": "sport_not_core6",
                "flags": flags, "cls_canon": canon_class(record.get("cls")),
                "tip_eff": None, "tip_src": "missing", "p_leg": None}
    if sport == "NCAAB" and record.get("live_ticket", True):
        return {"action": "BLOCK_RULE_NCAAB", "reason": "ncaab_live_blocked",
                "flags": flags, "cls_canon": canon_class(record.get("cls")),
                "tip_eff": None, "tip_src": "missing", "p_leg": None}
    if record.get("v21_action") != "PASS":
        return {"action": record.get("v21_action") or "BLOCK_NO_V21",
                "reason": "v21_not_pass", "flags": flags,
                "cls_canon": canon_class(record.get("cls")),
                "tip_eff": None, "tip_src": "missing", "p_leg": None}
    tip, tip_src = effective_tip(record)
    now = float(record.get("now", 0))
    cls = canon_class(record.get("cls"))
    if tip is None:
        return {"action": "BLOCK_INPLAY", "reason": "TIP_SOURCE_MISSING",
                "flags": flags, "cls_canon": cls, "tip_eff": tip, "tip_src": tip_src,
                "p_leg": None}
    if now >= tip:
        return {"action": "BLOCK_INPLAY", "reason": "STARTED",
                "flags": flags, "cls_canon": cls, "tip_eff": tip, "tip_src": tip_src,
                "p_leg": None}
    lead_min = (tip - now) / 60.0
    quote_age = record.get("quote_age_s")
    if quote_age is not None and quote_age > QUOTE_MAX_AGE_SECONDS:
        hold_started = record.get("hold_started")
        held = (now - float(hold_started)) if hold_started is not None else 0.0
        if held > HOLD_MAX_SECONDS or lead_min < 10:
            return {"action": "DROP_STALE", "reason": "quote_age_bounded",
                    "flags": flags, "cls_canon": cls, "tip_eff": tip, "tip_src": tip_src,
                    "p_leg": None}
        return {"action": "HOLD", "reason": "QUOTE_AGE_GT_60S",
                "flags": flags, "cls_canon": cls, "tip_eff": tip, "tip_src": tip_src,
                "p_leg": None}
    ask_build = record.get("ask_build")
    ask_submit = record.get("ask_submit")
    if ask_build is not None and ask_submit is not None and abs(float(ask_submit) - float(ask_build)) > REPRICE_TOL:
        if int(record.get("reprice_n", 0)) >= REPRICE_LOOP_CAP:
            return {"action": "DROP_REPRICE_LOOP", "reason": "reprice_cap",
                    "flags": flags, "cls_canon": cls, "tip_eff": tip, "tip_src": tip_src,
                    "p_leg": None}
        return {"action": "REPRICE", "reason": "ASK_MOVED_GT_1C",
                "flags": flags, "cls_canon": cls, "tip_eff": tip, "tip_src": tip_src,
                "p_leg": None}
    bid = record.get("bid_submit")
    if cls == "PROT_YES" and (
        ask_submit is None or float(ask_submit) < YES_PROP_FLOOR
        or bid is None or float(bid) < 0.30
    ):
        return {"action": "REPRICE", "reason": "PROT_BAND",
                "flags": flags, "cls_canon": cls, "tip_eff": tip, "tip_src": tip_src,
                "p_leg": None}
    own_status = str(record.get("own_status", "")).strip().lower()
    if own_status in ("out", "doubtful"):
        return {"action": "BLOCK_OWN_STATUS", "reason": "own_status_out_doubtful",
                "flags": flags, "cls_canon": cls, "tip_eff": tip, "tip_src": tip_src,
                "p_leg": None}
    if own_status == "questionable":
        flags.append("OWN_STATUS_QUESTIONABLE")
    inj_ts = record.get("inj_snap_ts")
    if cls in ("PROT_YES", "PROP_CEILING_NO") and sport in ("NBA", "NFL", "NHL", "MLB"):
        if inj_ts is not None and (now - float(inj_ts)) > INJURY_HOLD_MINUTES * 60:
            return {"action": "HOLD_REFRESH", "reason": "injury_snapshot_age_gt_15m",
                    "flags": flags, "cls_canon": cls, "tip_eff": tip, "tip_src": tip_src,
                    "p_leg": None}
    if record.get("news_public_unseen"):
        flags.append("NEWS_PUBLIC_UNSEEN")
    if record.get("sharp_change_ts") is None:
        flags.append("SHARP_CHANGE_UNKNOWN")
    elif now - float(record["sharp_change_ts"]) > 600:
        flags.append("SHARP_STALE")
    if record.get("steam_side") == "against":
        flags.append("STEAM_AGAINST")
    if record.get("steam_side") == "blind":
        flags.append("STEAM_BLIND")
    if record.get("rebuy_after_rise"):
        flags.append("REBUY_AFTER_RISE")
    p_leg = ask_submit
    first_wave = record.get("first_wave_price")
    if first_wave is not None and p_leg is not None:
        p_leg = min(float(p_leg), float(first_wave))
    return {"action": "KEEP", "reason": "ok", "flags": flags,
            "cls_canon": cls, "tip_eff": tip, "tip_src": tip_src, "p_leg": p_leg}


def prebet_audit(row: dict, news_flag: bool = False, conflict: bool = False) -> dict:
    reasons = []
    if row["sport"] not in CORE_SPORTS:
        reasons.append("sport_not_core6")
    if row["date"] > MAX_DATE:
        reasons.append("date_after_cutoff")
    if not row.get("ticker_sport_ok", ticker_matches_sport(row["sport"], row["kalshi_ticker"])):
        reasons.append("ticker_sport_mismatch")
    if row["leg_type"] == "player_yes" and not row["kalshi_ticker"].endswith("*PROT"):
        reasons.append("yes_prop_missing_prot")
    if row["leg_type"] == "player_yes" and row["ask"] < YES_PROP_FLOOR:
        reasons.append("yes_prop_below_96c_floor")
    if not (0 < row["bid"] < row["ask"] < 1):
        reasons.append("one_sided_quote_requote")
    if row.get("quote_age_s") is not None and row["quote_age_s"] > QUOTE_MAX_AGE_SECONDS:
        reasons.append("quote_age_gt_60s")
    if row["date"] and float(row.get("age", 0)) > (
        FRESH_PROP_MIN if is_player_prop(row["leg_type"]) else FRESH_GAME_MIN
    ):
        reasons.append("stale_quote_requote")
    if news_flag:
        reasons.append("news_public_unseen_requote")
    if row["width_c"] > PROP_WIDTH_GUARD_C:
        reasons.append("width_gt_5")
    if conflict:
        reasons.append("same_ticker_both_sides")
    hard = any(r in reasons for r in ("sport_not_core6", "date_after_cutoff",
                                      "ticker_sport_mismatch", "yes_prop_missing_prot",
                                      "yes_prop_below_96c_floor"))
    requote = any("requote" in r or "quote_age" in r for r in reasons)
    if hard:
        action = "DROP"
    elif requote:
        action = "REQUOTE"
    elif "width_gt_5" in reasons:
        action = "DROP"
    else:
        action = "KEEP"
    return {"action": action, "reasons": sorted(set(reasons))}


def ladder_min_legs(target_multiple: int, price: float = 0.85) -> int:
    if target_multiple <= 1:
        raise ValueError("target_multiple must be > 1")
    if not (0 < price < 1):
        raise ValueError("price must be in (0,1)")
    return math.ceil(math.log(target_multiple) / math.log(1.0 / price))


def tier_for_price(ask: float) -> int:
    if ask >= 0.90:
        return 1
    if ask >= 0.87:
        return 2
    if ask >= 0.84:
        return 3
    return 4


def validate_combo_rules(
    legs: list[dict],
    *,
    platform: str,
    protected_picks: bool | None = None,
    auto_cash_out: bool = AUTO_CASH_OUT,
    stake_dollars: float = PAPER_STAKE,
) -> None:
    if platform not in ("kalshi", "dabble"):
        raise ValueError("platform must be kalshi or dabble")
    if auto_cash_out is not False:
        raise ValueError("auto cash-out must be locked OFF")
    if not isinstance(stake_dollars, (int, float)) or isinstance(stake_dollars, bool):
        raise ValueError("stake must be a plain dollar number")
    if not math.isfinite(stake_dollars) or stake_dollars <= 0:
        raise ValueError("stake must be positive finite dollars")
    if platform == "kalshi" and protected_picks is not True:
        raise ValueError("Kalshi combo requires protected_picks=True")
    if not legs:
        raise ValueError("empty ticket")
    if len({r["sport"] for r in legs}) != 1:
        raise ValueError("cross-sport ticket rejected")
    if len({r["date"] for r in legs}) != 1:
        raise ValueError("cross-date ticket rejected")
    if any(r["date"] > MAX_DATE for r in legs):
        raise ValueError("date after cutoff")
    if platform == "kalshi" and len(legs) > MAX_COMBO_LEGS:
        raise ValueError("Kalshi combo exceeds 16-leg safe ceiling")
    if platform == "dabble" and len(legs) != DABBLE_LEGS:
        raise ValueError("Dabble slips require exactly 16 legs")
    seen_tickers = set()
    seen_players = set()
    per_game = defaultdict(int)
    per_game_level = defaultdict(int)
    for r in legs:
        if r["sport"] not in CORE_SPORTS:
            raise ValueError("non-core sport")
        if r["leg_type"] == "player_yes":
            if not r["kalshi_ticker"].endswith("*PROT"):
                raise ValueError("YES player prop missing *PROT")
            if r["ask"] < YES_PROP_FLOOR:
                raise ValueError("YES player prop below 96c floor")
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
) -> dict:
    """Switch to a different player at the same tier; never drop to tighter rung."""
    if target_tier not in (1, 2, 3, 4):
        raise ValueError("invalid target tier")
    options = []
    for r in candidates:
        if r["sport"] != sport or r["date"] != date:
            continue
        if tier_for_price(r["ask"]) != target_tier:
            continue
        if not (r.get("player") and is_player_prop(r["leg_type"])):
            continue
        if r["player"] in capped_players:
            continue
        if r["width_c"] > PROP_WIDTH_GUARD_C or not fresh(r):
            continue
        if prebet_audit(r)["action"] != "KEEP":
            continue
        options.append(r)
    if not options:
        raise ValueError(f"No same-tier player alternative at tier {target_tier}")
    options.sort(key=lambda r: (-r["mid"], r["width_c"], r["age"], r["kalshi_ticker"]))
    return options[0]


def ticket_postmortem_record(
    legs: list[dict],
    *,
    platform: str,
    protected_picks: bool | None = None,
    auto_cash_out: bool = AUTO_CASH_OUT,
    stake_dollars: float = PAPER_STAKE,
) -> dict:
    validate_combo_rules(
        legs, platform=platform, protected_picks=protected_picks,
        auto_cash_out=auto_cash_out, stake_dollars=stake_dollars,
    )
    tm = ticket_metrics_from_legs(legs, stake_dollars)
    return {
        "schema": "cla831.ticket_postmortem.v1",
        "platform": platform,
        "sport": tm["sport"],
        "date": tm["date"],
        "leg_count": tm["leg_count"],
        "protected_picks": protected_picks,
        "auto_cash_out": auto_cash_out,
        "stake_dollars": stake_dollars,
        "product_ask": tm["product_ask"],
        "product_mid": tm["product_mid"],
        "ticket_fee": tm["ticket_fee"],
        "mult_fair": tm["mult_fair"],
        "selection_effect": "none_shadow_only",
        "would_order": False,
        "outcome_hit": tm["hit"],
        "y": tm["hit"],
        "d": tm["pnl"],
        "failure_labels": [],
    }


def postmortem_record(row: dict, selected: bool, news_flag: bool = False) -> dict:
    audit = prebet_audit(row, news_flag=news_flag)
    labels = []
    if selected and row["outcome_hit"] == 0.0:
        if row["width_c"] > PROP_WIDTH_GUARD_C:
            labels.append("WIDE_MISS")
        if not fresh(row):
            labels.append("STALE_MISS")
        if row["mid"] < MID_FLOOR:
            labels.append("LOW_MID_MISS")
        if row["leg_type"] == "player_yes" and not row["kalshi_ticker"].endswith("*PROT"):
            labels.append("PROT_GATE_MISS")
        if not labels:
            labels.append("UNEXPLAINED_BASE_RATE_MISS")
    if (not selected) and row["outcome_hit"] == 1.0:
        labels.append("PASSED_WINNER")
    fee = fee_dollars(row["ask"])
    return {
        "schema": "cla831.postmortem.v1",
        "sport": row["sport"],
        "date": row["date"],
        "game": row["game"],
        "ticker": row["kalshi_ticker"],
        "side": row["side"],
        "leg_type": row["leg_type"],
        "class_canon": row["leg_class"],
        "ask": row["ask"],
        "bid": row["bid"],
        "mid": row["mid"],
        "p_leg": row["mid"],
        "width_c": row["width_c"],
        "quote_age_min": row["age"],
        "fresh_ok": fresh(row),
        "width_ok": row["width_c"] <= PROP_WIDTH_GUARD_C,
        "two_sided": row["two_sided"],
        "prot_ok": row["prot_ok"],
        "yes_prop_floor_ok": row["yes_prop_floor_ok"],
        "prebet_action": audit["action"],
        "prebet_reasons": audit["reasons"],
        "selected": selected,
        "selection_effect": "none_shadow_only",
        "would_order": False,
        "fee": fee,
        "y": row["outcome_hit"],
        "d": row["outcome_hit"] - row["ask"] - fee,
        "failure_labels": labels,
    }


# ---------------- evaluation helpers ----------------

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
        (len(b) / n) * abs(mean(x["outcome_hit"] for x in b) - mean(x["mid"] for x in b))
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


def compute_metrics(rows: list[dict]) -> dict:
    n = len(rows)
    if n == 0:
        return {"n": 0}
    y = [r["outcome_hit"] for r in rows]
    p = [r["mid"] for r in rows]
    gap = [a - b for a, b in zip(y, p)]
    profit = [r["profit"] for r in rows]
    game_clusters = [(r["sport"], r["game"], r["date"]) for r in rows]
    date_clusters = [r["date"] for r in rows]
    pr = [r["profit"] for r in rows]
    sg = cluster_se(gap, game_clusters)
    sd = cluster_se(gap, date_clusters)
    pg = cluster_se(pr, game_clusters)
    pd = cluster_se(pr, date_clusters)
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
        "n": n,
        "n_games": len(set(game_clusters)),
        "n_dates": len(set(date_clusters)),
        "hit_rate": mean(y),
        "mean_p": mean(p),
        "calib_gap": avg_gap,
        "brier": mean((a - b) ** 2 for a, b in zip(y, p)),
        "ece": ece_score(rows),
        "mean_ask": mean(r["ask"] for r in rows),
        "net_profit": avg_profit,
        "se_gap_game": sg,
        "se_gap_date": sd,
        "se_gap_max": sg_max,
        "t_gap": _t(avg_gap, sg_max),
        "se_profit_game": pg,
        "se_profit_date": pd,
        "se_profit_max": pg_max,
        "t_profit": _t(avg_profit, pg_max),
    }


# ---------------- variant definitions ----------------

def ref_filter(r: dict) -> bool:
    return r["width_c"] <= REF_WIDTH_C and fresh(r) and r["mid"] >= MID_FLOOR


VARIANTS = [
    ("P0_REF_width8_mid90_fresh", "Reference CLA-804 public proxy: width<=8, fresh, mid>=.90",
     "leg_rule", "base", ref_filter,
     "Reference policy for two-sided counterfactuals."),
    ("F01_width5", "Fix: width<=5 with fresh, mid>=.90", "leg_rule", "base",
     lambda r: r["width_c"] <= 5.0 and fresh(r) and r["mid"] >= MID_FLOOR,
     "Accepted G715 5c width guard."),
    ("F02_width3", "Fix: width<=3 with fresh, mid>=.90", "leg_rule", "base",
     lambda r: r["width_c"] <= 3.0 and fresh(r) and r["mid"] >= MID_FLOOR,
     "Tighter width guard ablation."),
    ("F03_no_width_guard", "Loosen: no width guard, fresh, mid>=.90", "loosening", "base",
     lambda r: fresh(r) and r["mid"] >= MID_FLOOR,
     "Counterfactual passed-winner test; not a promotion candidate."),
    ("F04_fresh_tight", "Fix: width<=8, tight fresh (games<=60m), mid>=.90", "leg_rule", "base",
     lambda r: r["width_c"] <= REF_WIDTH_C and fresh_tight(r) and r["mid"] >= MID_FLOOR,
     "Tighter game-market freshness."),
    ("F05_no_freshness", "Loosen: width<=8, no freshness, mid>=.90", "loosening", "base",
     lambda r: r["width_c"] <= REF_WIDTH_C and r["mid"] >= MID_FLOOR,
     "Counterfactual stale passed-winner test."),
    ("F06_mid_ge_92", "Fix: width<=8, fresh, mid>=.92", "leg_rule", "base",
     lambda r: r["width_c"] <= REF_WIDTH_C and fresh(r) and r["mid"] >= MID_STRICT,
     "Higher mid ceiling."),
    ("F07_ask_ge_92", "Fix: width<=8, fresh, mid>=.90, ask>=.92", "leg_rule", "base",
     lambda r: r["width_c"] <= REF_WIDTH_C and fresh(r) and r["mid"] >= MID_FLOOR and r["ask"] >= 0.92,
     "Price-ceiling rung test."),
    ("F08_mid_ge_88", "Loosen: width<=8, fresh, mid>=.88", "loosening", "base",
     lambda r: r["width_c"] <= REF_WIDTH_C and fresh(r) and r["mid"] >= MID_LOOSE,
     "Counterfactual lower mid-floor test."),
    ("F09_no_mid_floor", "Loosen: width<=8, fresh, no mid floor", "loosening", "base",
     lambda r: r["width_c"] <= REF_WIDTH_C and fresh(r),
     "Counterfactual mid-floor removal."),
    ("F10_width5_mid92", "Fix: width<=5, fresh, mid>=.92", "leg_rule", "base",
     lambda r: r["width_c"] <= 5.0 and fresh(r) and r["mid"] >= MID_STRICT,
     "Combined width and mid ceiling."),
    ("F11_width5_fresh_tight", "Fix: width<=5, tight fresh, mid>=.90", "leg_rule", "base",
     lambda r: r["width_c"] <= 5.0 and fresh_tight(r) and r["mid"] >= MID_FLOOR,
     "Combined width and freshness."),
    ("B01_prot_yes_missing_prot_research", "Research: YES props missing *PROT, width<=8, fresh, mid>=.90",
     "research_only", "research",
     lambda r: r["leg_type"] == "player_yes" and r["width_c"] <= REF_WIDTH_C and fresh(r) and r["mid"] >= MID_FLOOR,
     "Forbidden in production; quantifies passed-winner exposure of the mandatory PROT gate."),
    ("B02_prop_ceiling_no", "Family: PROP_CEILING_NO under reference gate", "family_slice", "base",
     lambda r: ref_filter(r) and r["leg_type"] == "player_no",
     "Player NO ceiling family."),
    ("B03_tail_total_no", "Family: TAIL_TOTAL_NO under reference gate", "family_slice", "base",
     lambda r: ref_filter(r) and r["leg_type"] == "game_total" and r["side"] == "no",
     "Extreme tail-total booster proxy."),
    ("B04_alt_spread_no", "Family: ALT_SPREAD_NO under reference gate", "family_slice", "base",
     lambda r: ref_filter(r) and r["leg_type"] == "game_team" and r["side"] == "no",
     "Alt-spread booster proxy."),
    ("B05_total_yes_floor", "Family: TOTAL_YES_FLOOR under reference gate", "family_slice", "base",
     lambda r: ref_filter(r) and r["leg_type"] == "game_total" and r["side"] == "yes",
     "Total YES floor family."),
    ("B06_alt_spread_yes", "Family: ALT_SPREAD_YES under reference gate", "family_slice", "base",
     lambda r: ref_filter(r) and r["leg_type"] == "game_team" and r["side"] == "yes",
     "Spread/ML YES family."),
    ("V01_wide_gt5_only", "Veto ablation: width>5, fresh, mid>=.90", "veto_ablation", "base",
     lambda r: r["width_c"] > 5.0 and fresh(r) and r["mid"] >= MID_FLOOR,
     "Wide-quote failure mode."),
    ("V02_stale_only", "Veto ablation: stale only, width<=8, mid>=.90", "veto_ablation", "base",
     lambda r: (not fresh(r)) and r["width_c"] <= REF_WIDTH_C and r["mid"] >= MID_FLOOR,
     "Stale-quote failure mode."),
]
VARIANTS_BY_ID = {v[0]: v for v in VARIANTS}
SELECTABLE_IDS = {v[0] for v in VARIANTS if v[2] == "leg_rule"}


def select_on_train(base: list[dict], sport: str) -> dict | None:
    """Select one leg rule per sport from that sport's train split only."""
    train = [r for r in base if r["sport"] == sport and r["split"] == "train"]
    if not train:
        return None
    ref = [r for r in train if ref_filter(r)]
    ref_brier = compute_metrics(ref)["brier"] if ref else float("nan")
    candidates = []
    for vid, label, kind, universe, fn, note in VARIANTS:
        if vid not in SELECTABLE_IDS:
            continue
        subset = [r for r in train if fn(r)]
        m = compute_metrics(subset)
        if m["n"] < 200 or m["n_dates"] < 20 or m["n_games"] < 50:
            continue
        if m["calib_gap"] <= 0:
            continue
        if not math.isnan(ref_brier) and m["brier"] > ref_brier:
            continue
        candidates.append((vid, m))
    if not candidates:
        return None
    candidates.sort(key=lambda x: (-x[1]["calib_gap"], x[1]["brier"], -x[1]["net_profit"], x[0]))
    vid, m = candidates[0]
    return {"variant_id": vid, "metrics": m}


# ---------------- ticket builders and efficiency ----------------

def independent_pick(legs: list[dict], key_fn, n: int | None = None) -> list[dict]:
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


def ticket_metrics_from_legs(legs: list[dict], stake: float = PAPER_STAKE) -> dict:
    if not legs:
        raise ValueError("empty ticket")
    if not isinstance(stake, (int, float)) or isinstance(stake, bool):
        raise ValueError("stake must be a plain dollar number")
    if not math.isfinite(stake) or stake <= 0:
        raise ValueError("stake must be positive finite dollars")
    if len({r["sport"] for r in legs}) != 1:
        raise ValueError("cross-sport ticket rejected")
    if len({r["date"] for r in legs}) != 1:
        raise ValueError("cross-date ticket rejected")
    tickers = [r["kalshi_ticker"] for r in legs]
    if len(set(tickers)) != len(tickers):
        raise ValueError("duplicate ticker")
    product_ask = math.prod(r["ask"] for r in legs)
    product_mid = math.prod(r["mid"] for r in legs)
    fee = fee_dollars(product_ask)
    hit = 1.0 if all(r["outcome_hit"] == 1.0 for r in legs) else 0.0
    cost = product_ask + fee
    contracts = stake / cost
    pnl = contracts * (hit - product_ask - fee)
    return {
        "sport": legs[0]["sport"], "date": legs[0]["date"], "leg_count": len(legs),
        "hit": hit, "product_ask": product_ask, "product_mid": product_mid,
        "ticket_fee": fee, "stake": stake, "pnl": pnl,
        "mult_fair": 1.0 / product_ask if product_ask > 0 else float("nan"),
    }


def ticket_metrics_summary(tickets: list[dict]) -> dict:
    if not tickets:
        return {"n": 0}
    y = [t["hit"] for t in tickets]
    p = [t["product_mid"] for t in tickets]
    ask = [t["product_ask"] for t in tickets]
    pnl = [t["pnl"] for t in tickets]
    dates = [t["date"] for t in tickets]
    gap = [a - b for a, b in zip(y, p)]
    sg = cluster_se(gap, dates)
    sp = cluster_se(pnl, dates)
    return {
        "n": len(tickets),
        "n_games": 0,
        "n_dates": len(set(dates)),
        "hit_rate": mean(y),
        "mean_p": mean(p),
        "calib_gap": mean(gap),
        "brier": mean((a - b) ** 2 for a, b in zip(y, p)),
        "ece": float("nan"),
        "mean_ask": mean(ask),
        "net_profit": mean(pnl),
        "mean_mult_fair": mean(t["mult_fair"] for t in tickets),
        "se_gap_game": float("nan"),
        "se_gap_date": sg,
        "se_gap_max": sg,
        "t_gap": mean(gap) / sg if sg and not math.isnan(sg) and sg > 1e-12 else float("nan"),
        "se_profit_game": float("nan"),
        "se_profit_date": sp,
        "se_profit_max": sp,
        "t_profit": mean(pnl) / sp if sp and not math.isnan(sp) and sp > 1e-12 else float("nan"),
    }


def build_tickets(rows: list[dict], filter_fn, size: int, *, ask_rank: bool = False) -> dict[str, list[dict]]:
    """Return date-keyed tickets using greedy mid-rank independence rules."""
    if ask_rank:
        key = lambda x: (-x["ask"], x["width_c"], x["age"], x["kalshi_ticker"])
    else:
        key = lambda x: (-x["mid"], x["width_c"], x["age"], x["kalshi_ticker"])
    by_day = defaultdict(list)
    for r in rows:
        if filter_fn(r):
            by_day[(r["sport"], r["date"])].append(r)
    tickets = {}
    for (sport, day), legs in sorted(by_day.items()):
        picked = independent_pick(legs, key, size)
        if len(picked) == size:
            tickets[day] = {
                "legs": picked,
                "metrics": ticket_metrics_from_legs(picked, PAPER_STAKE),
            }
    return tickets


TICKET_VARIANT_FILTERS = {
    "T_REF_5LEG": ("Reference 5-leg Kalshi proxy", ref_filter),
    "T_F01_WIDTH5_5LEG": ("Fix width<=5 5-leg Kalshi proxy",
                          lambda r: r["width_c"] <= 5.0 and fresh(r) and r["mid"] >= MID_FLOOR),
    "T_F04_FRESHTIGHT_5LEG": ("Fix tight freshness 5-leg Kalshi proxy",
                              lambda r: r["width_c"] <= REF_WIDTH_C and fresh_tight(r) and r["mid"] >= MID_FLOOR),
    "T_F06_MID92_5LEG": ("Fix mid>=.92 5-leg Kalshi proxy",
                         lambda r: r["width_c"] <= REF_WIDTH_C and fresh(r) and r["mid"] >= MID_STRICT),
    "T_F05_NOFRESH_5LEG": ("Loosen no freshness 5-leg Kalshi proxy",
                           lambda r: r["width_c"] <= REF_WIDTH_C and r["mid"] >= MID_FLOOR),
    "T_F08_MID88_5LEG": ("Loosen mid>=.88 5-leg Kalshi proxy",
                         lambda r: r["width_c"] <= REF_WIDTH_C and fresh(r) and r["mid"] >= MID_LOOSE),
    "T_F03_NOWIDTH_5LEG": ("Loosen no width guard 5-leg Kalshi proxy",
                           lambda r: fresh(r) and r["mid"] >= MID_FLOOR),
}
DABBLE_VARIANT_FILTERS = {
    "D16_REF": ("Reference 16-leg Dabble proxy", ref_filter, False),
    "D16_F01_WIDTH5": ("Fix width<=5 16-leg Dabble proxy",
                       lambda r: r["width_c"] <= 5.0 and fresh(r) and r["mid"] >= MID_FLOOR, False),
    "D16_F06_MID92": ("Fix mid>=.92 16-leg Dabble proxy",
                      lambda r: r["width_c"] <= REF_WIDTH_C and fresh(r) and r["mid"] >= MID_STRICT, False),
    "D16_F08_MID88": ("Loosen mid>=.88 16-leg Dabble proxy",
                      lambda r: r["width_c"] <= REF_WIDTH_C and fresh(r) and r["mid"] >= MID_LOOSE, False),
    "D16_ASK_ONLY_VETO": ("Comparator: 16-leg ranked by ask only",
                          ref_filter, True),
}


# ---------------- ledger generation ----------------

def fmt(v, digits=6):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "True" if v else "False"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if math.isnan(v):
            return ""
        return f"{v:.{digits}f}"
    return str(v)


def leg_cf_vs_ref(rows: list[dict], sport: str, split: str, filter_fn) -> dict:
    ref_ids = {r["rid"] for r in rows if r["sport"] == sport and r["split"] == split and ref_filter(r)}
    var_rows = [r for r in rows if r["sport"] == sport and r["split"] == split and filter_fn(r)]
    var_ids = {r["rid"] for r in var_rows}
    by_id = {r["rid"]: r for r in rows if r["sport"] == sport and r["split"] == split}
    removed_misses = sum(1 for rid in ref_ids - var_ids if by_id[rid]["outcome_hit"] == 0.0)
    removed_winners = sum(1 for rid in ref_ids - var_ids if by_id[rid]["outcome_hit"] == 1.0)
    added_winners = sum(1 for rid in var_ids - ref_ids if by_id[rid]["outcome_hit"] == 1.0)
    added_misses = sum(1 for rid in var_ids - ref_ids if by_id[rid]["outcome_hit"] == 0.0)
    ref_hit = mean(by_id[rid]["outcome_hit"] for rid in ref_ids) if ref_ids else float("nan")
    var_hit = mean(r["outcome_hit"] for r in var_rows) if var_rows else float("nan")
    return {
        "cf_removed_misses": removed_misses,
        "cf_removed_winners": removed_winners,
        "cf_added_winners": added_winners,
        "cf_added_misses": added_misses,
        "cf_delta_hit_rate": var_hit - ref_hit if ref_ids and var_rows else float("nan"),
    }


def ticket_cf_vs_ref(ref_tickets: dict, var_tickets: dict) -> dict:
    matched = sorted(set(ref_tickets) & set(var_tickets))
    if not matched:
        return {"cf_matched_dates": 0, "cf_ref_ticket_hit": float("nan"),
                "cf_fix_ticket_hit": float("nan"), "cf_ticket_delta": float("nan")}
    ref_hit = mean(ref_tickets[d]["metrics"]["hit"] for d in matched)
    var_hit = mean(var_tickets[d]["metrics"]["hit"] for d in matched)
    return {
        "cf_matched_dates": len(matched),
        "cf_ref_ticket_hit": ref_hit,
        "cf_fix_ticket_hit": var_hit,
        "cf_ticket_delta": var_hit - ref_hit,
    }


def build_leg_rows(rows: list[dict], selections: dict) -> list[dict]:
    base = [r for r in rows if r["base_eligible"]]
    research = [r for r in rows if r["sport"] in CORE_SPORTS and r["date"] <= MAX_DATE
                and r["two_sided"] and r["ticker_sport_ok"] and 0.85 <= r["ask"] <= 0.95]
    out = []
    for vid, label, kind, universe, fn, note in VARIANTS:
        universe_rows = base if universe == "base" else research
        for sport in CORE_SPORTS:
            selected_here = selections.get(sport)
            selected_id = selected_here["variant_id"] if selected_here else None
            for split in ("train", "test", "holdout"):
                subset = [r for r in universe_rows if r["sport"] == sport and r["split"] == split and fn(r)]
                m = compute_metrics(subset)
                cf = {}
                if universe == "base" and vid != "P0_REF_width8_mid90_fresh":
                    cf = leg_cf_vs_ref(base, sport, split, fn)
                elif vid == "P0_REF_width8_mid90_fresh":
                    cf = {"cf_removed_misses": 0, "cf_removed_winners": 0,
                          "cf_added_winners": 0, "cf_added_misses": 0, "cf_delta_hit_rate": 0.0}
                row = make_ledger_row(
                    vid, label, kind, sport, split, m, note=note,
                    selected=(selected_id == vid),
                    verdict=("TRAIN_SELECTED" if selected_id == vid else ""),
                    cf=cf,
                )
                if selected_id == vid and sport in RESEARCH_ONLY_SPORTS:
                    row["verdict"] = "TRAIN_SELECTED_RESEARCH_ONLY" if split == "train" else "TRAIN_SELECTED_OOS_RESEARCH_ONLY"
                out.append(row)
    return out


def make_ledger_row(vid, label, kind, sport, split, metrics, *, note, selected=False,
                    verdict="", cf=None, n_games_override=None, extra_note=""):
    row = {k: "" for k in LEDGER_FIELDS}
    row.update(variant_id=vid, variant_label=label, kind=kind, sport=sport, split=split,
               selected_on_train=selected, verdict=verdict, notes=note + ((" " + extra_note) if extra_note else ""))
    if metrics.get("n", 0) == 0:
        row["n"] = 0
        if n_games_override is not None:
            row["n_games"] = n_games_override
        return row
    row["n"] = metrics["n"]
    row["n_games"] = n_games_override if n_games_override is not None else metrics.get("n_games", "")
    row["n_dates"] = metrics.get("n_dates", "")
    for key in ("hit_rate", "mean_p", "calib_gap", "brier", "ece", "mean_ask", "net_profit",
                "se_gap_game", "se_gap_date", "se_gap_max", "t_gap",
                "se_profit_game", "se_profit_date", "se_profit_max", "t_profit",
                "mean_mult_fair"):
        if key in metrics:
            row[key] = fmt(metrics[key])
    if cf:
        for key in ("cf_removed_misses", "cf_removed_winners", "cf_added_winners", "cf_added_misses"):
            if key in cf:
                row[key] = fmt(cf[key])
        for key in ("cf_delta_hit_rate", "cf_ref_ticket_hit", "cf_fix_ticket_hit", "cf_ticket_delta"):
            if key in cf:
                row[key] = fmt(cf[key])
        if "cf_matched_dates" in cf:
            row["cf_matched_dates"] = fmt(cf["cf_matched_dates"])
    if "mean_mult_fair" in metrics:
        row["notes"] = f"{row['notes']} mean_fair_mult={metrics['mean_mult_fair']:.4f}"
    return row


def build_ticket_rows(rows: list[dict]) -> tuple[list[dict], dict]:
    base = [r for r in rows if r["base_eligible"]]
    out = []
    ticket_cache = {}
    for vid, (label, fn) in TICKET_VARIANT_FILTERS.items():
        for sport in CORE_SPORTS:
            for split in ("train", "test", "holdout"):
                subset_rows = [r for r in base if r["sport"] == sport and r["split"] == split]
                # Build tickets on split rows only; date keys stay unambiguous.
                tickets = build_tickets(subset_rows, fn, 5)
                metrics = ticket_metrics_summary([v["metrics"] for v in tickets.values()])
                cf = {}
                if vid != "T_REF_5LEG":
                    ref_split = build_tickets(subset_rows, ref_filter, 5)
                    cf = ticket_cf_vs_ref(ref_split, tickets)
                elif tickets:
                    cf = {"cf_matched_dates": len(tickets), "cf_ref_ticket_hit": metrics["hit_rate"],
                          "cf_fix_ticket_hit": metrics["hit_rate"], "cf_ticket_delta": 0.0}
                out.append(make_ledger_row(
                    vid, label, "ticket_proxy", sport, split, metrics,
                    note="Kalshi-proxy 5-leg combo; $1.00 stake; fee once on product ask.",
                    verdict="POSTMORTEM_TICKET_PROXY", cf=cf,
                    n_games_override=0 if metrics.get("n", 0) else None,
                ))
    # Dabble 16-leg proxy.
    d16_ref_by_sport_split = {}
    for vid, (label, fn, ask_rank) in DABBLE_VARIANT_FILTERS.items():
        for sport in CORE_SPORTS:
            for split in ("train", "test", "holdout"):
                subset_rows = [r for r in base if r["sport"] == sport and r["split"] == split]
                tickets = build_tickets(subset_rows, fn, DABBLE_LEGS, ask_rank=ask_rank)
                metrics = ticket_metrics_summary([v["metrics"] for v in tickets.values()])
                if vid == "D16_REF":
                    d16_ref_by_sport_split[(sport, split)] = tickets
                cf = {}
                ref_t = d16_ref_by_sport_split.get((sport, split), {})
                if ref_t and tickets:
                    cf = ticket_cf_vs_ref(ref_t, tickets)
                elif vid == "D16_REF" and tickets:
                    cf = {"cf_matched_dates": len(tickets), "cf_ref_ticket_hit": metrics["hit_rate"],
                          "cf_fix_ticket_hit": metrics["hit_rate"], "cf_ticket_delta": 0.0}
                out.append(make_ledger_row(
                    vid, label, "dabble_proxy", sport, split, metrics,
                    note="Kalshi-proxy exact 16-leg single-sport slip; $1.00 stake; not actual Dabble odds.",
                    verdict="POSTMORTEM_DABBLE_PROXY", cf=cf, n_games_override=0 if metrics.get("n", 0) else None,
                ))
    # Multiplier efficiency grid on reference filter.
    sizes = (2, 3, 4, 5, 6, 8, 10, 12, 16)
    for size in sizes:
        vid = f"MULT_REF_SIZE_{size}"
        label = f"Multiplier efficiency: reference {size}-leg combos"
        for sport in CORE_SPORTS:
            for split in ("train", "test", "holdout"):
                subset_rows = [r for r in base if r["sport"] == sport and r["split"] == split]
                tickets = build_tickets(subset_rows, ref_filter, size)
                metrics = ticket_metrics_summary([v["metrics"] for v in tickets.values()])
                note = f"Kalshi-proxy {size}-leg combos; mean_fair_mult reported in notes; $1.00 stake."
                out.append(make_ledger_row(
                    vid, label, "multiplier_efficiency", sport, split, metrics,
                    note=note, verdict="MULTIPLIER_DIAGNOSTIC",
                    n_games_override=0 if metrics.get("n", 0) else None,
                ))
    return out, ticket_cache


def write_ledger(rows: list[dict]) -> None:
    with LEDGER_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=LEDGER_FIELDS, lineterminator="\n")
        writer.writeheader()
        for r in rows:
            writer.writerow(r)


def main() -> None:
    path = locate_dataset()
    rows, audit = load_rows(path)
    base = [r for r in rows if r["base_eligible"]]
    research = [r for r in rows if r["sport"] in CORE_SPORTS and r["date"] <= MAX_DATE
                and r["two_sided"] and r["ticker_sport_ok"] and 0.85 <= r["ask"] <= 0.95]
    print(f"data_path={path}")
    print(f"sha256={audit['sha256']} raw={audit['raw_rows']} base={audit['base_eligible_rows']}")
    print(f"dates={audit['min_date']}..{audit['max_date']} sports={dict(audit['sports'])}")
    for k in ("out_of_core_sport", "after_cutoff", "ticker_sport_mismatch", "yes_props",
              "yes_props_missing_prot", "all_prot_tickers", "one_sided_quotes",
              "ask_outside_85_95", "nonpositive_age", "conflicting_ticker_pairs",
              "conflicting_ticker_rows", "duplicate_full_ids"):
        print(f"  {k}={audit[k]}")
    print(f"  yes_props_by_sport={dict(audit['yes_props_by_sport'])}")
    print(f"  yes_props_by_split={dict(audit['yes_props_by_split'])}")
    print("base rows by sport/split:")
    for sport in CORE_SPORTS:
        bits = []
        for split in ("train", "test", "holdout"):
            sub = [r for r in base if r["sport"] == sport and r["split"] == split]
            bits.append(f"{split}:{len(sub)}")
        print(f"  {sport}: " + " ".join(bits))
    print("\ntrain selections (sport-local, train only):")
    selections = {}
    for sport in CORE_SPORTS:
        sel = select_on_train(base, sport)
        selections[sport] = sel
        if sel:
            tag = " [RESEARCH_ONLY]" if sport in RESEARCH_ONLY_SPORTS else ""
            print(f"  {sport}: {sel['variant_id']}{tag} {sel['metrics']}")
        else:
            print(f"  {sport}: NONE")
    ledger = build_leg_rows(rows, selections)
    ticket_rows, _ = build_ticket_rows(rows)
    ledger.extend(ticket_rows)
    write_ledger(ledger)
    print(f"\nwrote {LEDGER_PATH} rows={len(ledger)}")

    print("\nreference P0 and key fixes (test/holdout):")
    for vid in ("P0_REF_width8_mid90_fresh", "F01_width5", "F04_fresh_tight",
                "F06_mid_ge_92", "F07_ask_ge_92", "F05_no_freshness", "F08_mid_ge_88",
                "F03_no_width_guard", "F09_no_mid_floor"):
        fn = VARIANTS_BY_ID[vid][4]
        for sport in CORE_SPORTS:
            for split in ("test", "holdout"):
                sub = [r for r in base if r["sport"] == sport and r["split"] == split and fn(r)]
                if not sub:
                    continue
                m = compute_metrics(sub)
                cf = leg_cf_vs_ref(base, sport, split, fn)
                if m["n"] >= 20:
                    print(
                        f"  {vid:28s} {sport:5s} {split:7s} n={m['n']:5d} hit={m['hit_rate']:.4f} "
                        f"p={m['mean_p']:.4f} gap={m['calib_gap']:+.4f} brier={m['brier']:.4f} "
                        f"profit={m['net_profit']:+.4f} tprof={m['t_profit']:+.2f} "
                        f"rmiss={cf['cf_removed_misses']} rwin={cf['cf_removed_winners']} "
                        f"awin={cf['cf_added_winners']} amiss={cf['cf_added_misses']} dhit={cf['cf_delta_hit_rate']:+.4f}"
                    )

    print("\nfamily slices under reference gate (all splits per sport summarized):")
    for vid in ("B01_prot_yes_missing_prot_research", "B02_prop_ceiling_no", "B03_tail_total_no",
                "B04_alt_spread_no", "B05_total_yes_floor", "B06_alt_spread_yes"):
        fn = VARIANTS_BY_ID[vid][4]
        universe = research if VARIANTS_BY_ID[vid][3] == "research" else base
        for sport in CORE_SPORTS:
            for split in ("train", "test", "holdout"):
                sub = [r for r in universe if r["sport"] == sport and r["split"] == split and fn(r)]
                if len(sub) < 20:
                    continue
                m = compute_metrics(sub)
                print(f"  {vid:36s} {sport:5s} {split:7s} n={m['n']:5d} hit={m['hit_rate']:.4f} "
                      f"p={m['mean_p']:.4f} gap={m['calib_gap']:+.4f} brier={m['brier']:.4f} "
                      f"profit={m['net_profit']:+.4f} tprof={m['t_profit']:+.2f}")

    print("\n5-leg ticket proxies (matched dates vs T_REF):")
    for row in ticket_rows:
        if row["kind"] != "ticket_proxy" or row["n"] in ("", "0", 0):
            continue
        print(f"  {row['variant_id']:26s} {row['sport']:5s} {row['split']:7s} n={row['n']} "
              f"hit={row['hit_rate']} p={row['mean_p']} profit={row['net_profit']} "
              f"matched={row['cf_matched_dates']} refhit={row['cf_ref_ticket_hit']} "
              f"fixhit={row['cf_fix_ticket_hit']} delta={row['cf_ticket_delta']}")
    print("\nDabble 16-leg proxies:")
    for row in ticket_rows:
        if row["kind"] != "dabble_proxy" or row["n"] in ("", "0", 0):
            continue
        print(f"  {row['variant_id']:24s} {row['sport']:5s} {row['split']:7s} n={row['n']} "
              f"hit={row['hit_rate']} p={row['mean_p']} profit={row['net_profit']} "
              f"delta={row['cf_ticket_delta']}")
    print("\nmultiplier efficiency reference (nonzero; size, n, hit, p, profit, mean mult):")
    for row in ticket_rows:
        if row["kind"] != "multiplier_efficiency" or row["n"] in ("", "0", 0):
            continue
        # mean multiplier is embedded in notes; recompute by reading notes not ideal, print notes
        print(f"  {row['variant_id']:22s} {row['sport']:5s} {row['split']:7s} n={row['n']} "
              f"hit={row['hit_rate']} p={row['mean_p']} profit={row['net_profit']} "
              f"notes={row['notes']}")

    # Pre-bet audit counts.
    actions = Counter()
    reason_counts = Counter()
    for r in rows:
        a = prebet_audit(r)
        actions[a["action"]] += 1
        for reason in a["reasons"]:
            reason_counts[reason] += 1
    print(f"\nprebet audit counts: actions={dict(actions)}")
    print(f"prebet reasons={dict(reason_counts)}")
    # Fixture smoke output.
    print("\nshadow POSTMORTEM example:")
    example = next(r for r in base if r["split"] == "test" and r["sport"] == "NCAAB"
                   and ref_filter(r))
    print(postmortem_record(example, selected=True))


if __name__ == "__main__":
    main()

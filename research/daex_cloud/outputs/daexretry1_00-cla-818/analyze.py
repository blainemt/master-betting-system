#!/usr/bin/env python3
"""CLA-818 leg-selection rules prototype and sport-isolated historical check.

Research only. Reads the public Kalshi 85-95 pregame CSV.GZ after SHA-256
verification; no database, network, credential, order, or live model is touched.
Extends CLA-787 leg-selection rules for Kalshi protected combos and Dabble 16.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import math
from collections import defaultdict
from pathlib import Path
from typing import Callable, Sequence

DATASET = Path("data/kalshi_legs/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz")
EXPECTED_SHA256 = "1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28"
CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
TICKER_PREFIX = {"NBA": "KXNBA", "NFL": "KXNFL", "NHL": "KXNHL",
                 "NCAAB": "KXNCAAM", "NCAAF": "KXNCAAF", "MLB": "KXMLB"}
MAX_DATE, TRAIN_END, TEST_END = "2026-12-26", "2026-09-30", "2026-11-30"
ASK_MIN, ASK_MAX, SPREAD_MAX = 0.85, 0.95, 0.04
QUOTE_MIN_KALSHI, QUOTE_MIN_DABBLE = 2.0, 15.0
DABBLE_LEGS, PROT_TAG, ANCHOR_FLOOR = 16, "*PROT", 0.96
DEFAULT_STAKE_DOLLARS = 5.00
MAX_KALSHI_LEGS, MAX_LEGS_PER_GAME = 24, 3
MAX_GAME_LINES_PER_GAME, MAX_PLAYER_LEGS_PER_GAME = 1, 2
MAX_BOOSTERS, MAX_DABBLE_PER_GAME, MIN_DABBLE_GAMES, MAX_DABBLE_PER_TEAM = 2, 2, 8, 2
MAX_TICKET_STAKE_DOLLARS = 5.00
MAX_GAME_EXPOSURE_DOLLARS = 10.00
MAX_PLAYER_EXPOSURE_DOLLARS = 5.00
MAX_SPORT_DAILY_EXPOSURE_DOLLARS = 25.00
MAX_LADDER_TOTAL_EXPOSURE_DOLLARS = 20.00
LADDER_TARGETS = (100, 250, 500, 1000)
R4_PAIR_MISS_THRESHOLD = 0.003
R14_MLB_CEILING_UNITS = 1.35
R13_MLB_CEILING_REVIEW_PP = 0.015
R16_NFL_FLOOR_REVIEW_PP = 0.010
WFS_MIN_DATES = 15
WFS_ARMS = ("N", "E", "X", "NB")
SPECS = (
    ("ALL_LEGAL", "base", True, "ask 0.85-0.95, spread<=0.04, quote>=2m, player_yes vetoed"),
    ("FLOOR88", "floor", True, "ALL_LEGAL, ask>=0.88"),
    ("FLOOR90", "floor", True, "ALL_LEGAL, ask>=0.90"),
    ("FLOOR92", "floor", True, "ALL_LEGAL, ask>=0.92"),
    ("FLOOR93", "floor", True, "ALL_LEGAL, ask>=0.93"),
    ("FLOOR95", "floor", True, "ALL_LEGAL, ask>=0.95"),
    ("F90_TIGHT02", "spread", True, "ask>=0.90, spread<=0.02"),
    ("F90_TIGHT03", "spread", True, "ask>=0.90, spread<=0.03"),
    ("F92_TIGHT02", "spread", True, "ask>=0.92, spread<=0.02"),
    ("F90_FRESH15", "fresh", True, "ask>=0.90, quote>=15m"),
    ("GAME90", "leg", True, "game lines only, ask>=0.90"),
    ("GAME92", "leg", True, "game lines only, ask>=0.92"),
    ("PLAYERNO90", "leg", True, "player_no only, ask>=0.90"),
    ("NO_SIDE90", "side", True, "side no only, ask>=0.90"),
    ("BOOSTER", "booster", False, "game line no, ask 0.85-0.89, spread<=0.03, quote>=15m"),
    ("PROT_PROXY_95", "probe", False, "player_yes ask>=0.95, *PROT UNVERIFIED"),
    ("R2_ANCHOR_96", "probe", False, "player_yes ask>=0.96, exact *PROT required (0 rows in export)"),
)
VARIANT_BY_ID = {s[0]: {"id": s[0], "family": s[1], "selectable": s[2], "desc": s[3]} for s in SPECS}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def split_of(date: str) -> str:
    return "train" if date <= TRAIN_END else ("test" if date <= TEST_END else "holdout")


def _base(row: dict, ask_min: float = ASK_MIN, spread_max: float = SPREAD_MAX,
          quote_min: float = QUOTE_MIN_KALSHI) -> bool:
    return (
        row["sport"] in CORE_SPORTS and row["date"] <= MAX_DATE
        and not row["is_player_yes"]
        and ask_min - 1e-12 <= row["ask"] <= ASK_MAX + 1e-12
        and row["spread"] <= spread_max + 1e-12 and row["qb"] >= quote_min
    )


def passes_variant(row: dict, variant: str) -> bool:
    if variant not in VARIANT_BY_ID:
        raise ValueError(f"unknown variant {variant!r}")
    if variant == "R2_ANCHOR_96":
        return (row["sport"] in CORE_SPORTS and row["date"] <= MAX_DATE
                and row["is_player_yes"] and row["prot_tag"] == PROT_TAG
                and row["ask"] >= ANCHOR_FLOOR - 1e-12
                and row["spread"] <= SPREAD_MAX + 1e-12
                and row["qb"] >= QUOTE_MIN_KALSHI)
    if variant == "PROT_PROXY_95":
        return (row["sport"] in CORE_SPORTS and row["date"] <= MAX_DATE
                and row["is_player_yes"] and row["ask"] >= 0.95 - 1e-12
                and row["ask"] <= ASK_MAX + 1e-12
                and row["spread"] <= SPREAD_MAX + 1e-12
                and row["qb"] >= QUOTE_MIN_KALSHI)
    if variant == "BOOSTER":
        return (_base(row) and row["is_game_line"] and row["side"] == "no"
                and 0.85 - 1e-12 <= row["ask"] < 0.90 - 1e-12
                and row["spread"] <= 0.03 + 1e-12 and row["qb"] >= QUOTE_MIN_DABBLE)
    if variant == "ALL_LEGAL":
        return _base(row)
    if variant.startswith("FLOOR"):
        return _base(row, ask_min=int(variant[5:]) / 100.0)
    if variant == "F90_TIGHT02":
        return _base(row, ask_min=0.90, spread_max=0.02)
    if variant == "F90_TIGHT03":
        return _base(row, ask_min=0.90, spread_max=0.03)
    if variant == "F92_TIGHT02":
        return _base(row, ask_min=0.92, spread_max=0.02)
    if variant == "F90_FRESH15":
        return _base(row, ask_min=0.90, quote_min=15.0)
    if variant == "GAME90":
        return _base(row, ask_min=0.90) and row["is_game_line"]
    if variant == "GAME92":
        return _base(row, ask_min=0.92) and row["is_game_line"]
    if variant == "PLAYERNO90":
        return _base(row, ask_min=0.90) and row["leg_type"] == "player_no"
    if variant == "NO_SIDE90":
        return _base(row, ask_min=0.90) and row["side"] == "no"
    raise AssertionError(variant)


def load_dataset(path: Path = DATASET) -> tuple[list[dict], dict]:
    digest = sha256_file(path)
    if digest != EXPECTED_SHA256:
        raise ValueError(f"dataset SHA-256 mismatch: {digest}")
    rows: list[dict] = []
    raw_n = 0
    excluded = {"non_core_sport": 0, "post_cutoff": 0,
                "ticker_sport_mismatch": 0, "ask_outside_85_95": 0}
    with gzip.open(path, "rt", newline="", encoding="utf-8") as f:
        for raw in csv.DictReader(f):
            raw_n += 1
            sport, date, ticker = raw["sport"].strip().upper(), raw["date"].strip(), raw["kalshi_ticker"].strip()
            ask, bid, hit = float(raw["ask"]), float(raw["bid"]), int(raw["outcome_hit"])
            if sport not in CORE_SPORTS:
                excluded["non_core_sport"] += 1
                continue
            if date > MAX_DATE:
                excluded["post_cutoff"] += 1
                continue
            if not ticker.startswith(TICKER_PREFIX[sport]):
                excluded["ticker_sport_mismatch"] += 1
                continue
            if not (ASK_MIN - 1e-12 <= ask <= ASK_MAX + 1e-12):
                excluded["ask_outside_85_95"] += 1
                continue
            fee = 0.07 * ask * (1.0 - ask)
            mid = (bid + ask) / 2.0
            leg_type = raw["leg_type"].strip()
            stat_family = raw["stat_family"].strip()
            rows.append({
                "date": date, "split": split_of(date), "sport": sport,
                "game": raw["game"].strip(), "player": raw["player"].strip(),
                "team": raw["team"].strip(), "stat_family": stat_family,
                "leg_type": leg_type, "kalshi_ticker": ticker,
                "side": raw["side"].strip().lower(),
                "bid": bid, "ask": ask, "qb": float(raw["quote_minutes_before_start"]),
                "outcome_hit": hit, "mid": mid, "spread": round(ask - bid, 6),
                "fee": fee, "profit": hit - ask - fee, "gap_ask": hit - ask,
                "brier_mid": (hit - mid) ** 2,
                "is_game_line": leg_type in ("game_total", "game_team"),
                "is_player_yes": leg_type == "player_yes",
                "prot_tag": "", "prot_tag_status": "TAG_UNVERIFIED",
                "protected_picks_enabled": True,
            })
    meta = {"path": str(path), "sha256": digest, "raw_rows": raw_n,
            "kept_rows": len(rows), "excluded": excluded,
            "total_excluded": sum(excluded.values())}
    return rows, meta


def _mean(vals: Sequence[float]) -> float:
    return sum(vals) / len(vals) if vals else float("nan")


def cluster_se(rows: Sequence[dict], value_fn: Callable[[dict], float],
               key_fn: Callable[[dict], str]) -> float | None:
    n = len(rows)
    if n == 0:
        return None
    vals = [value_fn(r) for r in rows]
    mean = sum(vals) / n
    sums: dict[str, float] = defaultdict(float)
    for row, value in zip(rows, vals):
        sums[key_fn(row)] += value - mean
    g = len(sums)
    if g <= 1:
        return 0.0
    variance = (g / (g - 1)) * sum(s * s for s in sums.values()) / (n * n)
    return math.sqrt(max(variance, 0.0))


def summarize(rows: Sequence[dict]) -> dict:
    n = len(rows)
    if n == 0:
        return {"n": 0, "games": 0, "dates": 0}
    hit = _mean([r["outcome_hit"] for r in rows])
    ask = _mean([r["ask"] for r in rows])
    mid = _mean([r["mid"] for r in rows])
    gap = hit - ask
    profit = _mean([r["profit"] for r in rows])
    se_hg = cluster_se(rows, lambda r: r["outcome_hit"], lambda r: r["game"])
    se_hd = cluster_se(rows, lambda r: r["outcome_hit"], lambda r: r["date"])
    se_pg = cluster_se(rows, lambda r: r["profit"], lambda r: r["game"])
    se_pd = cluster_se(rows, lambda r: r["profit"], lambda r: r["date"])
    se_gg = cluster_se(rows, lambda r: r["gap_ask"], lambda r: r["game"])
    se_gd = cluster_se(rows, lambda r: r["gap_ask"], lambda r: r["date"])
    se_pm = max(se_pg, se_pd)
    se_gm = max(se_gg, se_gd)
    return {
        "n": n, "games": len({r["game"] for r in rows}), "dates": len({r["date"] for r in rows}),
        "hit": hit, "mean_ask": ask, "mean_mid": mid, "gap": gap,
        "brier": _mean([r["brier_mid"] for r in rows]),
        "profit": profit, "roi": profit / ask,
        "se_hit_game": se_hg, "se_hit_date": se_hd, "se_hit_max": max(se_hg, se_hd),
        "se_profit_game": se_pg, "se_profit_date": se_pd, "se_profit_max": se_pm,
        "se_gap_max": se_gm,
        "t_profit": profit / se_pm if se_pm > 1e-12 else None,
    }


def select_variants(rows: Sequence[dict]) -> dict:
    out = {}
    for sport in CORE_SPORTS:
        train = [r for r in rows if r["sport"] == sport and r["split"] == "train"]
        min_n = max(30, math.ceil(0.05 * len(train))) if train else 30
        cands = []
        for vid, spec in VARIANT_BY_ID.items():
            if not spec["selectable"]:
                continue
            sub = [r for r in train if passes_variant(r, vid)]
            if len(sub) < min_n:
                continue
            s = summarize(sub)
            if s["gap"] < -0.03:
                continue
            cands.append((s["brier"], -s["hit"], -len(sub), vid, s))
        if cands:
            cands.sort()
            _, _, _, vid, s = cands[0]
            out[sport] = {"variant": vid, "fallback": False,
                          "reason": f"training-only n={s['n']}, hit={s['hit']:.3f}, gap={s['gap']:+.3f}, Brier={s['brier']:.4f} (min_n={min_n})",
                          "train_rows": len(train), "min_train_n": min_n}
        else:
            out[sport] = {"variant": "FLOOR90", "fallback": True,
                          "reason": f"fallback FLOOR90: no selectable variant met min_n={min_n} on {len(train)} train rows",
                          "train_rows": len(train), "min_train_n": min_n}
    return out


def ledger_rows(rows: Sequence[dict], selections: dict) -> list[dict]:
    out = []
    for sport in CORE_SPORTS:
        selected = selections[sport]["variant"]
        sport_rows = [r for r in rows if r["sport"] == sport]
        for vid, spec in VARIANT_BY_ID.items():
            rec = {"sport": sport, "variant": vid, "family": spec["family"],
                   "selectable": int(spec["selectable"]), "selected": int(vid == selected)}
            for split in ("train", "test", "holdout"):
                s = summarize([r for r in sport_rows if r["split"] == split and passes_variant(r, vid)])
                t = s.get("t_profit")
                vals = {
                    "n": s["n"], "hit": f"{s['hit']:.4f}" if s["n"] else "",
                    "gap": f"{s['gap']:+.4f}" if s["n"] else "",
                    "brier": f"{s['brier']:.4f}" if s["n"] else "",
                    "profit": f"{s['profit']:+.4f}" if s["n"] else "",
                    "se_max": f"{s['se_profit_max']:.4f}" if s["n"] else "",
                    "t_profit": ("n/a" if t is None else f"{t:+.2f}") if s["n"] else "",
                }
                for key, val in vals.items():
                    rec[f"{split}_{key}"] = val
            out.append(rec)
    return out


def write_ledger(path: Path, rows: Sequence[dict]) -> None:
    fields = ["sport", "variant", "family", "selectable", "selected"]
    for split in ("train", "test", "holdout"):
        fields += [f"{split}_{k}" for k in ("n", "hit", "gap", "brier", "profit", "se_max", "t_profit")]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def map_policy(sport: str, family: str) -> str:
    """R9'' cold-start map policy (ranking/model probability only; p_leg=mid)."""
    if sport == "MLB" and family == "tt_floor":
        return "NB"
    if sport == "MLB" and family == "tt_ceil":
        return "E"
    if sport == "NCAAB":
        return "Normal"
    if sport == "NFL":
        return "E"
    if sport in ("NBA", "NCAAF"):
        return "X_NFL_MAP"
    if sport == "NHL":
        return "Poisson"
    raise ValueError(f"unsupported sport {sport!r}")


def wfs_choose_arm(history: dict[str, Sequence[float]], min_dates: int = WFS_MIN_DATES) -> str:
    """R9-WFS: choose lowest cumulative-Brier arm; R9''/cold start before 15 dates."""
    if not history:
        return "R9pp"
    common = min(len(v) for v in history.values())
    if common < min_dates:
        return "R9pp"
    means = {arm: sum(vals[:common]) / common for arm, vals in history.items()}
    return min(means, key=lambda arm: (means[arm], arm))


def r13_review_mlb_ceiling(p_normal: float, p_e: float) -> bool:
    """R13': REVIEW_MLB_CEIL when Normal exceeds own map by >=1.5pp."""
    return (p_normal - p_e) >= R13_MLB_CEILING_REVIEW_PP - 1e-12


def r16_review_nfl_floor(p_e: float, p_shift: float) -> bool:
    """R16: REVIEW_NFL_FLOOR_CAL when own map lags shifted map by >=1pp."""
    return p_e < p_shift - R16_NFL_FLOOR_REVIEW_PP + 1e-12


def r4_negative_pair_veto(leg1: dict, leg2: dict) -> bool:
    """R4: veto same-game same-team negative team-level pairs at joint-miss >=0.003."""
    if leg1.get("game") != leg2.get("game"):
        return False
    if not leg1.get("team") or leg1.get("team") != leg2.get("team"):
        return False
    if leg1.get("kalshi_ticker") == leg2.get("kalshi_ticker"):
        return False
    if leg1.get("side") != "no" and leg2.get("side") != "no":
        return False
    if leg1.get("stat_family") not in ("Spread", "ML", "Total") or leg2.get("stat_family") not in ("Spread", "ML", "Total"):
        return False
    return (1.0 - leg1.get("mid", 0.0)) * (1.0 - leg2.get("mid", 0.0)) >= R4_PAIR_MISS_THRESHOLD - 1e-12


def r14_pace_summary(legs: Sequence[dict]) -> dict:
    """R14': collapse same-game same-side both-team totals into one pace unit."""
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for leg in legs:
        if leg.get("team") and leg.get("stat_family") == "Total":
            groups[(leg["game"], leg["side"])].append(leg)
    units = float(len(legs))
    mlb_ceiling_pairs = 0
    pace_pairs = 0
    for (game, side), group in groups.items():
        if len(group) < 2:
            continue
        sports = {g["sport"] for g in group}
        sport = next(iter(sports)) if len(sports) == 1 else ""
        if sport in ("NBA", "NCAAB", "NFL"):
            units += 1.0 - len(group)
            pace_pairs += 1
        elif sport == "MLB" and side == "no":
            units += R14_MLB_CEILING_UNITS - len(group)
            pace_pairs += 1
            mlb_ceiling_pairs += 1
    return {"units": units, "pace_pairs": pace_pairs,
            "mlb_ceiling_pairs": mlb_ceiling_pairs,
            "soft_ok": mlb_ceiling_pairs <= 1,
            "hard_pair_ok": pace_pairs - mlb_ceiling_pairs <= 1}


def _anchor_ok(leg: dict) -> bool:
    return (leg.get("is_player_yes") is True and leg.get("prot_tag") == PROT_TAG
            and leg.get("protected_picks_enabled", True) is True
            and leg.get("ask", 0.0) >= ANCHOR_FLOOR - 1e-12
            and leg.get("spread", 1.0) <= SPREAD_MAX + 1e-12
            and leg.get("qb", 0.0) >= QUOTE_MIN_KALSHI)


def _allowed(leg: dict, selected_variant: str) -> bool:
    return (passes_variant(leg, selected_variant)
            or (leg.get("is_booster") and passes_variant(leg, "BOOSTER"))
            or _anchor_ok(leg))


def _boolean_reasons(legs: Sequence[dict]) -> list[str]:
    if not legs:
        return ["no_legs"]
    reasons: list[str] = []
    if len({l["sport"] for l in legs}) != 1:
        reasons.append("cross_sport_ticket")
    if any(l.get("is_player_yes") and l.get("prot_tag") != PROT_TAG for l in legs):
        reasons.append("player_yes_missing_PROT")
    if any(l.get("is_player_yes") and l.get("ask", 0.0) < ANCHOR_FLOOR - 1e-12 for l in legs):
        reasons.append("player_yes_below_96")
    if len(legs) > MAX_KALSHI_LEGS:
        reasons.append("too_many_legs")
    game_n, line_n, player_n = defaultdict(int), defaultdict(int), defaultdict(int)
    player_same, booster_games = defaultdict(int), []
    for leg in legs:
        g = leg.get("game", "")
        game_n[g] += 1
        if leg.get("is_game_line"):
            line_n[g] += 1
        if leg.get("player"):
            player_n[g] += 1
            player_same[(g, leg["player"])] += 1
        if leg.get("is_booster"):
            booster_games.append(g)
    if any(v > MAX_LEGS_PER_GAME for v in game_n.values()):
        reasons.append("game_leg_cap")
    if any(v > MAX_GAME_LINES_PER_GAME for v in line_n.values()):
        reasons.append("game_line_cap")
    if any(v > MAX_PLAYER_LEGS_PER_GAME for v in player_n.values()):
        reasons.append("player_leg_cap")
    if any(v > 1 for v in player_same.values()):
        reasons.append("same_player_twice")
    if len(booster_games) > MAX_BOOSTERS:
        reasons.append("booster_cap")
    if len(set(booster_games)) != len(booster_games):
        reasons.append("booster_not_independent")
    for i in range(len(legs)):
        for j in range(i + 1, len(legs)):
            if r4_negative_pair_veto(legs[i], legs[j]):
                reasons.append("negative_same_team_pair")
    pace = r14_pace_summary(legs)
    if not pace["soft_ok"]:
        reasons.append("mlb_pace_pairs_cap")
    if not pace["hard_pair_ok"]:
        reasons.append("pace_unit_cap")
    return reasons


def check_ceiling_switch(*, safer_rung_tier: str, safer_rung_player: str,
                         selected_player: str, selected_rung_tier: str,
                         candidates: Sequence[dict]) -> dict:
    rank = {"TIER_1": 0, "TIER_2": 1, "TIER_3": 2}
    if selected_player == safer_rung_player:
        return {"ok": False, "action": "VETO_SAME_PLAYER"}
    if selected_rung_tier != safer_rung_tier:
        if rank.get(selected_rung_tier, 99) > rank.get(safer_rung_tier, -1):
            return {"ok": False, "action": "VETO_TIGHTER_RUNG"}
        return {"ok": False, "action": "VETO_CHANGED_TIER"}
    for c in candidates:
        if (c.get("player") != safer_rung_player and c.get("tier") == safer_rung_tier
                and not c.get("exposure_capped", False) and c.get("player")):
            return {"ok": True, "action": "SWITCH_PLAYER_SAME_TIER", "player": c["player"]}
    return {"ok": False, "action": "NO_PROTECTED_ALT_SAME_TIER"}


def check_kalshi_ticket(legs: Sequence[dict], *, selected_variant: str,
                        protected_picks_enabled: bool, stake_dollars: float,
                        exposures: dict | None = None,
                        target_multiplier: int | None = None) -> dict:
    reasons = _boolean_reasons(legs)
    if protected_picks_enabled is not True:
        reasons.append("protected_picks_disabled")
    if (isinstance(stake_dollars, bool)
            or not (isinstance(stake_dollars, (int, float)) and math.isfinite(stake_dollars) and stake_dollars > 0)):
        reasons.append("stake_not_positive_finite_dollars")
    elif stake_dollars > MAX_TICKET_STAKE_DOLLARS + 1e-9:
        reasons.append("stake_above_ticket_cap")
    for leg in legs:
        if not _allowed(leg, selected_variant):
            reasons.append("leg_fails_selected_variant")
            break
    if exposures:
        if exposures.get("game", 0) + stake_dollars > MAX_GAME_EXPOSURE_DOLLARS + 1e-9:
            reasons.append("game_exposure_cap")
        if exposures.get("player", 0) + stake_dollars > MAX_PLAYER_EXPOSURE_DOLLARS + 1e-9:
            reasons.append("player_exposure_cap")
        if exposures.get("sport_daily", 0) + stake_dollars > MAX_SPORT_DAILY_EXPOSURE_DOLLARS + 1e-9:
            reasons.append("sport_daily_exposure_cap")
    posted = math.prod(1.0 / leg["ask"] for leg in legs) if legs else 0.0
    status = ("RUNG_OK" if target_multiplier and posted >= target_multiplier
              else ("RUNG_SHORT" if target_multiplier else "NO_TARGET"))
    return {"ok": not reasons, "reasons": sorted(set(reasons)), "posted_multiplier": posted,
            "target_multiplier": target_multiplier, "rung_status": status,
            "log_gap": math.log(target_multiplier / posted) if target_multiplier and posted > 0 else None,
            "stake_dollars": stake_dollars,
            "pace_units": r14_pace_summary(legs)["units"]}


def check_dabble_slip(legs: Sequence[dict], *, selected_variant: str,
                      stake_dollars: float) -> dict:
    reasons = []
    if len(legs) != DABBLE_LEGS:
        reasons.append("dabble_legs_not_16")
    if not legs:
        return {"ok": False, "reasons": reasons, "expected_hits": 0.0, "p16": 0.0}
    if len({l["sport"] for l in legs}) != 1:
        reasons.append("cross_sport_slip")
    if (isinstance(stake_dollars, bool)
            or not (isinstance(stake_dollars, (int, float)) and math.isfinite(stake_dollars) and stake_dollars > 0)):
        reasons.append("stake_not_positive_finite_dollars")
    elif stake_dollars > MAX_TICKET_STAKE_DOLLARS + 1e-9:
        reasons.append("stake_above_ticket_cap")
    per_game, per_game_line, per_player, per_team = defaultdict(int), defaultdict(int), defaultdict(int), defaultdict(int)
    for leg in legs:
        if not _allowed(leg, selected_variant):
            reasons.append("leg_fails_selected_variant")
        if leg.get("is_player_yes") and leg.get("prot_tag") != PROT_TAG:
            reasons.append("player_yes_missing_PROT")
        if leg.get("is_player_yes") and leg.get("ask", 0.0) < ANCHOR_FLOOR - 1e-12:
            reasons.append("player_yes_below_96")
        if leg.get("qb", 0) < QUOTE_MIN_DABBLE:
            reasons.append("dabble_start_within_15m")
        per_game[leg["game"]] += 1
        if leg.get("is_game_line"):
            per_game_line[leg["game"]] += 1
        if leg.get("player"):
            per_player[leg["player"]] += 1
        if leg.get("team"):
            per_team[leg["team"]] += 1
    if any(v > MAX_DABBLE_PER_GAME for v in per_game.values()):
        reasons.append("dabble_game_cap")
    if any(v > MAX_GAME_LINES_PER_GAME for v in per_game_line.values()):
        reasons.append("dabble_game_line_cap")
    if len(per_game) < MIN_DABBLE_GAMES:
        reasons.append("dabble_fewer_than_8_games")
    if any(v > 1 for v in per_player.values()):
        reasons.append("dabble_same_player_twice")
    if any(v > MAX_DABBLE_PER_TEAM for v in per_team.values()):
        reasons.append("dabble_team_cap")
    for i in range(len(legs)):
        for j in range(i + 1, len(legs)):
            if r4_negative_pair_veto(legs[i], legs[j]):
                reasons.append("negative_same_team_pair")
    pace = r14_pace_summary(legs)
    if not pace["soft_ok"]:
        reasons.append("mlb_pace_pairs_cap")
    if not pace["hard_pair_ok"]:
        reasons.append("pace_unit_cap")
    return {"ok": not reasons, "reasons": sorted(set(reasons)),
            "expected_hits": sum(l["mid"] for l in legs),
            "p16": math.prod(l["mid"] for l in legs), "stake_dollars": stake_dollars,
            "pace_units": pace["units"]}


def estimate_slip(legs: Sequence[dict]) -> dict:
    n = len(legs)
    if n == 0:
        return {"expected_hits": 0.0, "p16": 0.0, "p15plus": 0.0}
    dp = [1.0] + [0.0] * n
    for leg in legs:
        p = leg["mid"]
        for k in range(n, 0, -1):
            dp[k] = dp[k] * (1 - p) + dp[k - 1] * p
        dp[0] *= (1 - p)
    return {"expected_hits": sum(l["mid"] for l in legs),
            "p16": math.prod(l["mid"] for l in legs) if n == DABBLE_LEGS else 0.0,
            "p15plus": sum(dp[15:]) if n >= 15 else 0.0}


def build_dabble_slip(rows: Sequence[dict], sport: str, selected_variant: str) -> dict | None:
    cands = [r for r in rows if r["sport"] == sport and r["split"] == "holdout"
             and passes_variant(r, selected_variant) and r["qb"] >= QUOTE_MIN_DABBLE]
    if not cands:
        return None
    by_date = defaultdict(list)
    for r in cands:
        by_date[r["date"]].append(r)
    for date in sorted(by_date, key=lambda d: (-len(by_date[d]), d)):
        chosen, per_game, per_player, per_team = [], defaultdict(int), defaultdict(int), defaultdict(int)
        for r in sorted(by_date[date], key=lambda x: (-x["mid"], x["ask"], x["kalshi_ticker"])):
            if len(chosen) == DABBLE_LEGS:
                break
            if per_game[r["game"]] >= MAX_DABBLE_PER_GAME:
                continue
            if r["player"] and per_player[r["player"]] >= 1:
                continue
            if r["team"] and per_team[r["team"]] >= MAX_DABBLE_PER_TEAM:
                continue
            if r["is_game_line"] and any(c["is_game_line"] and c["game"] == r["game"] for c in chosen):
                continue
            if any(r4_negative_pair_veto(r, c) for c in chosen):
                continue
            trial = chosen + [r]
            pace = r14_pace_summary(trial)
            if not pace["soft_ok"] or not pace["hard_pair_ok"]:
                continue
            chosen.append(r)
            per_game[r["game"]] += 1
            if r["player"]:
                per_player[r["player"]] += 1
            if r["team"]:
                per_team[r["team"]] += 1
        if len(chosen) == DABBLE_LEGS and len(per_game) >= MIN_DABBLE_GAMES:
            return {"sport": sport, "date": date, "legs": chosen,
                    "mean_ask": _mean([r["ask"] for r in chosen]),
                    "mean_mid": _mean([r["mid"] for r in chosen]), **estimate_slip(chosen)}
    return None


def r1_calibration_check(rows: Sequence[dict], selections: dict) -> list[dict]:
    """Check R1: compare raw mid Brier with a train-only mean shift per sport."""
    out = []
    for sport in CORE_SPORTS:
        vid = selections[sport]["variant"]
        train = [r for r in rows if r["sport"] == sport and r["split"] == "train" and passes_variant(r, vid)]
        shift = _mean([r["outcome_hit"] - r["mid"] for r in train]) if train else 0.0
        for split in ("train", "test", "holdout"):
            sub = [r for r in rows if r["sport"] == sport and r["split"] == split and passes_variant(r, vid)]
            if not sub:
                out.append({"sport": sport, "split": split, "n": 0})
                continue
            raw_brier = _mean([(r["outcome_hit"] - r["mid"]) ** 2 for r in sub])
            shifted = [min(max(r["mid"] + shift, 0.0), 1.0) for r in sub]
            shift_brier = _mean([(r["outcome_hit"] - p) ** 2 for r, p in zip(sub, shifted)])
            out.append({"sport": sport, "split": split, "n": len(sub), "shift": shift,
                        "raw_brier": raw_brier, "shift_brier": shift_brier,
                        "delta_brier": shift_brier - raw_brier})
    return out


def _table(headers: Sequence[str], rows: Sequence[Sequence[object]]) -> list[str]:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(str(x) for x in row) + " |" for row in rows]
    return out


def _ft(t: float | None) -> str:
    return "n/a" if t is None else f"{t:+.2f}"


def _sport_mix(rs: Sequence[dict]) -> str:
    if not rs:
        return "-"
    c = defaultdict(int)
    for r in rs:
        c["game" if r["is_game_line"] else r["leg_type"]] += 1
    return ", ".join(f"{k}:{v}" for k, v in sorted(c.items()))


def build_report(rows: Sequence[dict], meta: dict, selections: dict,
                 ledger: Sequence[dict] | None = None) -> str:
    if ledger is None:
        ledger = ledger_rows(rows, selections)
    L: list[str] = [
        "Historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.",
        "",
        "# CLA-818 - Leg-selection rules for Kalshi protected combos and Dabble 16-leg slips (pass 3)",
        "",
        "Research/spec/prototype only. No bets, orders, RFQs, database access, production edits, commits or pushes. Auto cash-out stays locked OFF. Stakes are plain dollars. All historical findings are sport-isolated; no real out-of-sample edge is claimed.",
        "",
        "## 0. Bottom line",
        "",
        f"- **Data:** full public Kalshi 85-95 pregame export SHA-256 verified (`{meta['sha256']}`); {meta['raw_rows']:,} raw rows, {meta['kept_rows']:,} kept, {meta['total_excluded']} excluded. No fallback. MLB has 0 rows. Public export has no `*PROT`, protected-picks, team-total-pair, start-time or exposure columns; those CLA-787 fields are specified and unit-tested, not reconstructed.",
        "- **Training-only selections:** NBA FLOOR90 (fallback, 0 train rows), NFL FLOOR95, NHL FLOOR90 (fallback, 0 train rows), NCAAB FLOOR95, NCAAF FLOOR93, MLB FLOOR90 (fallback, 0 rows).",
        "- **No promotion.** Every test/holdout cell with n>0 has negative mean profit after `0.07*P*(1-P)`; least-negative test/holdout `t_profit` is -0.53; no finite ledger `t_profit` reaches +3. Rules are NOMINATED for a forward paper shadow only.",
        "- **CLA-787 rules carried into the gate:** R1 (`p_leg=mid`, no offset); R2 (`*PROT` YES only at ask>=0.96; dataset max 0.95 and 0 verifiable tags, so 0 anchors validated); R4 same-team negative-pair veto at `(1-m1)(1-m2)>=0.003`; R7 ceiling switch to a different same-tier player, never tighter; R9'' map policy and R9-WFS walk-forward ranker (15-date cold start); R13' MLB ceiling review; R14' pace units and soft MLB ceiling pair cap; R16 NFL floor review; S750-1 parked.",
        "- **Dabble / ladders:** Dabble is exactly 16 same-sport legs, <=2/game, <=1/player, <=2/team, >=8 games, quote>=15m; worked holdout slips in §8; fewer than 16 returns SHORT, never pad. Under the 24-leg Kalshi cap, 100x/250x/500x/1000x are structurally RUNG_SHORT (max `(1/0.85)^24=49.5x`).",
        "- **Progress toward 75%+ main-line / near-perfect alt lines:** selected high-ask per-leg hit is 90.6%-95.7% in-sample/holdout, above 75% per leg, but this is favorite calibration, not a 75%+ model main-line accuracy proof, and near-perfect alt lines are not demonstrated. Brier is 0.0416-0.0849 in selected cells with n>0; all test/holdout gaps are negative. Measured progress is reported plainly; no predictive edge is established.",
        "",
        "## 1. Data audit and strict sport isolation",
        "",
        "Every kept ticker begins with its sport prefix (NBA `KXNBA`, NFL `KXNFL`, NHL `KXNHL`, NCAAB `KXNCAAM`, NCAAF `KXNCAAF`, MLB `KXMLB`). Splits: train <=2026-09-30, test 2026-10-01..2026-11-30, holdout 2026-12-01..2026-12-26. No row overlaps a later split; no cross-sport fitting, calibration, ranking, pooling or backtest.",
        "",
    ]
    L += _table(["Check", "Result"], [
        ["Raw rows / kept", f"{meta['raw_rows']:,} / {meta['kept_rows']:,}"],
        ["Non-core sport excluded", meta["excluded"]["non_core_sport"]],
        ["Date > 2026-12-26 excluded", meta["excluded"]["post_cutoff"]],
        ["Ticker/sport mismatch excluded", meta["excluded"]["ticker_sport_mismatch"]],
        ["Ask outside 0.85-0.95 excluded", meta["excluded"]["ask_outside_85_95"]],
        ["Row-level *PROT tags present", "0 (column absent; TAG_UNVERIFIED)"],
    ])
    prof = []
    for sport in CORE_SPORTS:
        rs = [r for r in rows if r["sport"] == sport]
        prof.append([sport, len(rs), len([r for r in rs if r["split"] == "train"]),
                     len([r for r in rs if r["split"] == "test"]),
                     len([r for r in rs if r["split"] == "holdout"]),
                     len({r["game"] for r in rs}), len({r["date"] for r in rs}),
                     " / ".join(f"{sp}:{_sport_mix([r for r in rs if r['split'] == sp])}" for sp in ("train", "test", "holdout"))])
    L += ["", ]
    L += _table(["Sport", "Rows", "Train", "Test", "Holdout", "Games", "Dates", "Leg-type mix by split"], prof)
    L += [
        "",
        "**Split-composition finding:** NBA and NHL have 0 train rows; NFL train/test are player props while NFL holdout is game lines; NCAAF has 0 holdout; MLB has 0 rows. All analysis is per sport; NFL holdout tests a different leg-type mix.",
        "",
        "## 2. Features, outcome math and map policy",
        "",
        "- `ask`, `bid`, `mid=(bid+ask)/2`, `spread=ask-bid`; `leg_type` in game_total/game_team/player_no/player_yes; `is_game_line`, `is_player_yes`; `side` yes/no; `qb=quote_minutes_before_start` (Kalshi proxy >=2m; Dabble proxy >=15m).",
        "- `fee = 0.07*ask*(1-ask)`; `profit = outcome_hit - ask - fee`; `gap = hit - ask`; `Brier(mid) = mean((hit-mid)^2)`; fees are never multiplied by 100.",
        "- `prot_tag` must be exact `*PROT` on every `player_yes`; `protected_picks_enabled` must be True on every Kalshi ticket. Both are absent from the export, so `player_yes` is vetoed from the primary gate (`TAG_UNVERIFIED`); production anchor floor is ask>=0.96. `ceiling_tier` in TIER_1/2/3; a capped safer rung switches to a different player at the same tier, never tighter or same player.",
        "- `is_booster`: game line, side NO, ask 0.85-0.89, spread<=0.03, quote>=15m. Game- and date-clustered SE: `sqrt((G/(G-1))*sum_g(S_g-n_g*m)^2/n^2)`; reported `SE_max` is the larger of game/date.",
        "- **R9'' map policy (ranking/model numbers only, never `p_leg`):** MLB team floor `NB`; MLB team ceiling `E`; NCAAB `Normal`; NFL `E`; NCAAF/NBA `X_NFL_MAP` (provisional); NHL `Poisson`. **R1** sets `p_leg = last pre-tip mid`; no learned offset.",
        "",
        "## 3. Training-only selection and variant ledger",
        "",
        "Seventeen fixed variants: ALL_LEGAL, FLOOR88/90/92/93/95, F90_TIGHT02, F90_TIGHT03, F92_TIGHT02, F90_FRESH15, GAME90, GAME92, PLAYERNO90, NO_SIDE90 (selectable), plus non-selectable BOOSTER, PROT_PROXY_95 and R2_ANCHOR_96. 102 sport-variant rows are in `variant_ledger.csv`. Selection: training n>=max(30, ceil(5% of train rows)) and gap>=-0.03; choose min train Brier, tie-break higher hit then larger n; fallback FLOOR90 if none. R9-WFS uses the same chronological principle for map arms: choose the lowest cumulative-Brier arm per (sport,family) after 15 graded dates; until then use R9''. `R2_ANCHOR_96` has zero rows because the export caps ask at 0.95 and has no tags.",
        "",
    ]
    sel_rows = []
    for sport in CORE_SPORTS:
        sel = selections[sport]
        vid = sel["variant"]
        floor = int(vid[5:]) / 100.0 if vid.startswith("FLOOR") else 0.90
        tr = [r for r in rows if r["sport"] == sport and r["split"] == "train" and passes_variant(r, vid)]
        s = summarize(tr)
        ev = f"n={s['n']}, hit={s['hit']:.4f}, gap={s['gap']:+.4f}, Brier={s['brier']:.4f}" if s["n"] else "n=0 train rows"
        sel_rows.append([sport, vid, "fallback" if sel["fallback"] else "train-selected", f"{floor:.2f}",
                         "0.04", "2m", "veto (TAG_UNVERIFIED)", f"ask>={floor:.2f}", "0.85-0.89, max 2", ev])
    L += _table(["Sport", "Selected", "Source", "Ask floor", "Max spread", "Min quote", "YES prop", "Player NO", "Booster", "Train evidence"], sel_rows)
    L += [
        "",
        "All selected variants veto non-core sports, ticker mismatch, date>2026-12-26, ask outside 0.85-0.95, spread>0.04, quote<2m, unverified/missing *PROT player_yes, player_yes ask<0.96, Protected Picks disabled, invalid stake, cross-sport legs and cap violations. High-ask player_no ceilings are re-admitted only in the shadow core band (never anchor/booster, max 1 per player); the prior live trap ban stays.",
        "",
        "## 4. Selected-rule backtest (per sport, chronological splits)",
        "",
        "`SE_hit` and `SE_profit` are `game/date/max` clustered SE; `t_profit = mean_profit / SE_profit_max`. Profit is per $1 contract after fee; Brier is vs mid.",
        "",
    ]
    perf = []
    for sport in CORE_SPORTS:
        vid = selections[sport]["variant"]
        for split in ("train", "test", "holdout"):
            s = summarize([r for r in rows if r["sport"] == sport and r["split"] == split and passes_variant(r, vid)])
            if s["n"] == 0:
                perf.append([sport, split, vid, 0, "-", "-", "-", "-", "-", "-", "-", "-", "-", "-"])
                continue
            perf.append([sport, split, vid, s["n"], s["games"], s["dates"], f"{s['hit']:.4f}",
                         f"{s['mean_ask']:.4f}", f"{s['gap']:+.4f}", f"{s['brier']:.4f}",
                         f"{s['profit']:+.4f}",
                         f"{s['se_hit_game']:.4f}/{s['se_hit_date']:.4f}/{s['se_hit_max']:.4f}",
                         f"{s['se_profit_game']:.4f}/{s['se_profit_date']:.4f}/{s['se_profit_max']:.4f}",
                         _ft(s["t_profit"])])
    L += _table(["Sport", "Split", "Variant", "n", "Games", "Dates", "Hit", "Ask", "Gap", "Brier", "Profit", "SE_hit g/d/max", "SE_profit g/d/max", "t_profit"], perf)
    cells = []
    for sport in CORE_SPORTS:
        vid = selections[sport]["variant"]
        for split in ("test", "holdout"):
            sub = [r for r in rows if r["sport"] == sport and r["split"] == split and passes_variant(r, vid)]
            if sub:
                cells.append((sport, split, summarize(sub)))
    finite_cells = [c for c in cells if c[2]["t_profit"] is not None]
    best = max(finite_cells, key=lambda c: c[2]["t_profit"])
    L += [
        "",
        f"Test/holdout n>0 cells: hit range **{min(c[2]['hit'] for c in cells):.4f}-{max(c[2]['hit'] for c in cells):.4f}**, Brier range **{min(c[2]['brier'] for c in cells):.4f}-{max(c[2]['brier'] for c in cells):.4f}**; every cell has negative mean profit after fee. Least-negative test/holdout `t_profit` is **{_ft(best[2]['t_profit'])}** ({best[0]} {best[1]}, n={best[2]['n']}); none approaches +3. Training-selected cells look positive in train and reverse in test/holdout; both are reported.",
        "",
        "**R1 diagnostic (new on public data):** train-only mean shift `mean(hit-mid)` was applied to raw mid. It is a diagnostic, not a selectable variant; the raw mid rule (`p_leg=mid`) is the pre-registered R1 rule.",
        "",
    ]
    r1rows = []
    for rec in r1_calibration_check(rows, selections):
        if rec.get("n"):
            r1rows.append([rec["sport"], rec["split"], rec["n"], f"{rec['shift']:+.4f}",
                           f"{rec['raw_brier']:.4f}", f"{rec['shift_brier']:.4f}", f"{rec['delta_brier']:+.4f}"])
        else:
            r1rows.append([rec["sport"], rec["split"], 0, "-", "-", "-", "-"])
    L += _table(["Sport", "Split", "n", "Train shift", "Brier raw mid", "Brier shifted", "Delta shifted-raw"], r1rows)
    L += [
        "",
        "The train-only shift improves Brier only inside the training cells and worsens every test/holdout cell with a fitted shift (NFL, NCAAB, NCAAF); raw mid stays the probability source, matching CLA-787 R1. NBA/NHL/MLB have no train shift (fallback 0).",
        "",
        "## 5. Protected floors, right-tail breakouts and R2",
        "",
        "**R2 anchor rule:** `player_yes` requires exact `*PROT`, Protected Picks enabled, ask>=0.96, spread<=0.04, verified pregame clock>=2m. Re-verify at submit; if the safer rung is capped or an anchor flips below 0.96, switch to another player's same-tier >=0.96 rung; never tighter/same/sub-96. No alternative -> `NO_PROTECTED_ALT_SAME_TIER`, never pad. **Coverage:** 0/50,022 rows have a verifiable *PROT tag and max ask is 0.95 (<0.96 floor); 0 anchors are eligible. The 10 ticker `PROT` hits are player-name substrings (e.g. WSHAPROTAS21). Right-tail YES props below 0.96 and unprotected YES props are vetoed; `R2_ANCHOR_96` has zero rows and `PROT_PROXY_95` is research only.",
        "",
    ]
    proxy = []
    for sport in CORE_SPORTS:
        for split in ("train", "test", "holdout"):
            sub = [r for r in rows if r["sport"] == sport and r["split"] == split and passes_variant(r, "PROT_PROXY_95")]
            if sub:
                s = summarize(sub)
                proxy.append([sport, split, s["n"], f"{s['hit']:.4f}", f"{s['mean_ask']:.4f}",
                              f"{s['gap']:+.4f}", f"{s['brier']:.4f}", f"{s['profit']:+.4f}", _ft(s["t_profit"])])
    L += _table(["Sport", "Split", "n", "Hit", "Ask", "Gap", "Brier", "Profit", "t_profit"], proxy)
    L += [
        "",
        "`PROT_PROXY_95` assumes every `player_yes` at 0.95 is tagged, is sparse (NBA holdout n=110; NFL test n=7), has no train support and cannot verify `*PROT`; NOMINATED for a future tagged forward paper test only, not promoted.",
        "",
        "## 6. Boosters, R4 negative pairs and R14 pace units",
        "",
        "**R4 veto:** same-game same-team negative team-level pairs (`Spread`/`ML`/`Total`) are vetoed when `(1-m1)(1-m2) >= 0.003`; prior CLA-787 placed-ticket check had 0 joint misses in 45 distinct pairs (22 tickets). **R14' units:** same-game both-team same-side team totals count as one exposure unit in NBA/NCAAB/NFL; MLB both-team NO ceilings count as 1.35 correlated units, allowed as at most one pair per slip. Prior half ratios: NBA 2.47/2.55, NCAAB 3.12/3.78, NFL 1.94/2.88, MLB ceilings 1.23/1.46. The public export lacks both-team team-total families and start/team-pair fields, so R4/R14 are implemented as prototype checks and unit-tested on synthetic legs; they are not claimed as reconstructed from this export.",
        "",
        "**Booster rule:** game_total/game_team, side NO, ask 0.85-0.89, spread<=0.03, quote>=15m, max **2 per ticket**, distinct games, counts toward one game line per game. Optional multiplier add-on only; never a core anchor.",
        "",
    ]
    boost = []
    for sport in CORE_SPORTS:
        for split in ("train", "test", "holdout"):
            sub = [r for r in rows if r["sport"] == sport and r["split"] == split and passes_variant(r, "BOOSTER")]
            if sub:
                s = summarize(sub)
                boost.append([sport, split, s["n"], f"{s['hit']:.4f}", f"{s['mean_ask']:.4f}",
                              f"{s['gap']:+.4f}", f"{s['brier']:.4f}", f"{s['profit']:+.4f}", _ft(s["t_profit"])])
    L += _table(["Sport", "Split", "n", "Hit", "Ask", "Gap", "Brier", "Profit", "t_profit"], boost)
    L += [
        "",
        "Boosters lower leg hit probability (~0.84-0.90) and are mostly negative after fee; max 2/distinct-game independence is mandatory. No booster promotion.",
        "",
        "## 7. R13', R16, S750-1 and map-selection notes",
        "",
        "- **R13' MLB ceilings:** REVIEW_MLB_CEIL when `p_Normal - p_E >= 1.5 pp`; never price MLB team NO ceilings with Normal or NB. Prior forward evidence: 90%+ Normal hit 0.926 vs 0.947 (z -7.45, n=18,425); a logit shift did not fix it (-1.35 pp, z -5.0). Public export has 0 MLB rows, so this is a required forward gate, not re-estimated here.",
        "- **R16 NFL floors:** REVIEW_NFL_FLOOR_CAL when `p_E < p_shift - 1 pp`; prior W1/W2 showed own map lagging recent seasons and SHIFT better calibrated at 90%+ but Brier gain not significant; keep as review flag only.",
        "- **S750-1:** parked as a Kalshi flag. Prior placed NBA team-total YES: 126 legs, 0.841 hit vs 0.811 ask; flags map-ask>=2pp fired on 5 legs. The ask already sits above the close models, so no edge claim.",
        "- **L787-1:** NHL player points NO at 80-93c was +3.5pp in two overlapping samples; player NO ceilings are barred live, so research note only.",
        "- **R9-WFS:** choose the arm among {N, E, X, NB} with lowest cumulative Brier per (sport, family), re-chosen nightly; R9'' until 15 graded dates. Prior W4 (book-close synthetic 16-leg rungs) lifted slip win 0.247->0.413 and legs 0.914->0.942; that is prior book-close evidence, not re-run on this public export and not a live promotion.",
        "",
        "## 8. Dabble 16-leg slips and worked example",
        "",
        "**Rule:** exactly 16 legs, same sport, each passing that sport's selected variant, quote lead>=15m (production: verified start >= T_finalize+15m; NHL finalize ~2:30 PM PT), <=2 legs/game, <=1/player, <=2/team, >=8 distinct games, no unverified *PROT player_yes, R4 veto, R14' pace-unit caps (at most one same-game same-side team-total pair; at most one MLB NO-ceiling pair). Fewer than 16 -> SHORT, never pad. Stake $5.00/slip (cap $5.00).",
        "",
    ]
    dabble = {}
    for sport in CORE_SPORTS:
        ex = build_dabble_slip(rows, sport, selections[sport]["variant"])
        if ex:
            dabble[sport] = ex
    dsum = []
    for sport in CORE_SPORTS:
        if sport in dabble:
            ex = dabble[sport]
            dsum.append([sport, ex["date"], 16, f"{ex['mean_ask']:.4f}", f"{ex['mean_mid']:.4f}",
                         f"{ex['expected_hits']:.3f}", f"{ex['p16']:.4f}", f"{ex['p15plus']:.4f}"])
        else:
            dsum.append([sport, "-", 0, "-", "-", "-", "-", "SHORT"])
    L += _table(["Sport", "Example holdout date", "Legs", "Mean ask", "Mean mid", "Expected hits", "P(16/16)", "P(>=15)"], dsum)
    L += [
        "",
        "Probabilities treat each mid as the leg probability; historical calibration only, not a payout promise. Example selection: deterministic holdout date with most eligible capped legs (tie-break earliest date), ranked by mid. NFL/NCAAF/MLB have no eligible example (holdout breadth/rows absent).",
        "",
    ]
    if dabble:
        ex_sport = next(s for s in CORE_SPORTS if s in dabble)
        ex = dabble[ex_sport]
        L.append(f"**Worked slip detail - {ex_sport} {ex['date']}:**")
        L.append("")
        detail = [[i, l["kalshi_ticker"], l["game"], l["leg_type"], l["side"], f"{l['ask']:.2f}",
                   f"{l['mid']:.3f}", f"{l['qb']:.0f}m"] for i, l in enumerate(ex["legs"], 1)]
        L += _table(["#", "Ticker", "Game", "Type", "Side", "Ask", "Mid", "Quote lead"], detail)
        L += ["", f"Expected hits = {ex['expected_hits']:.3f}; P(16/16) = {ex['p16']:.4f}; P(>=15) = {ex['p15plus']:.4f}; {len(set(l['game'] for l in ex['legs']))} distinct games; caps satisfied. This is one deterministic instance, not a cherry-picked edge.", ""]
    L += [
        "**Worked rule examples:** R2 anchor at ask 0.96 with exact `*PROT` -> PASS; ask 0.95 -> `player_yes_below_96` VETO; missing tag -> `player_yes_missing_PROT`. R4 same-team pair mids 0.95/0.94 -> `(0.05*0.06)=0.003` -> VETO; 0.96/0.94 -> 0.0024 -> pass threshold. R14 NBA both-team totals same side -> 2 legs become 1.0 pace unit; MLB both-team NO ceilings -> 1.35 units and max one pair/slip. Ceiling cap: TIER_1 P1 at cap -> switch to TIER_1 P2 PASS; selecting TIER_2 -> `VETO_TIGHTER_RUNG`; no same-tier alternative -> `NO_PROTECTED_ALT_SAME_TIER`.",
        "",
        "## 9. Kalshi ladders 100x/250x/500x/1000x and multiplier efficiency",
        "",
        "**Rule:** same-sport allowed legs under §10 caps, protected picks enabled, exact *PROT on every player_yes, max 24 legs; `posted=prod(1/ask)`, `fair_mid=prod(1/mid)`, `p_all=prod(mid)`. Emit RUNG_OK only when posted>=target; otherwise RUNG_SHORT and never fill with vetoed/duplicate legs. Ladder exposure cap $20 ($5 x 4 rungs).",
        "",
    ]
    req = [[f"{t}x"] + [math.ceil(math.log(t) / math.log(1.0 / a) - 1e-12) for a in (0.85, 0.90, 0.95)] for t in LADDER_TARGETS]
    L += _table(["Rung", "ask 0.85", "ask 0.90", "ask 0.95"], req)
    L += ["", "**Cap consequence:** with 24 legs at ask 0.85, max `(1/0.85)^24 = 49.5x`; all four rungs are structurally RUNG_SHORT. A long-leg exception needs Blaine's approval; required leg counts are above.", ""]
    if dabble:
        ex_sport = next(s for s in CORE_SPORTS if s in dabble)
        ex = dabble[ex_sport]
        posted = math.prod(1.0 / l["ask"] for l in ex["legs"])
        fair = math.prod(1.0 / l["mid"] for l in ex["legs"])
        pall = math.prod(l["mid"] for l in ex["legs"])
        lad = [[f"{t}x", f"{posted:.4f}x", "RUNG_OK" if posted >= t else "RUNG_SHORT",
                f"{math.log(t) - math.log(posted):+.2f} log-units"] for t in LADDER_TARGETS]
        L += [f"**Worked ladder base - {ex_sport} {ex['date']} 16-leg set:** posted={posted:.4f}x; fair mid={fair:.4f}x; P(all)={pall:.4f}; gross mid x posted={pall*posted:.4f} before combo fees.", ""]
        L += _table(["Target", "Posted", "Status", "Log gap"], lad)
        L += ["", "Illustrative; not promoted.", ""]
    L += [
        "## 10. Exposure caps, independence and ceiling switch",
        "",
        "| Cap / rule | Kalshi protected combo | Dabble 16-leg slip |",
        "|---|---|---|",
        "| Legs / ticket | <=24 | exactly 16; SHORT if fewer |",
        "| Single sport | required | required |",
        "| Legs / game | <=3 | <=2 |",
        "| Game lines / game | <=1 (boosters count) | <=1 |",
        "| Player legs / game | <=2 | <=2 |",
        "| Same player | <=1 | <=1 |",
        "| Same team | <=3 | <=2 |",
        "| Boosters | <=2, distinct games | pass selected variant |",
        "| Distinct games | per-game cap binds | >=8 |",
        "| Protected Picks | enabled; *PROT on every player_yes | same |",
        "| R4 / R14 | same-team negative pair veto; one same-game pace pair; max one MLB NO-ceiling pair per slip | same |",
        "| Quote lead | >=2m; submit age<=120s in shadow | >=15m after finalize; verified start |",
        "| Stake / caps | $5/ticket; game $10, player $5, sport-day $25, ladder $20 | $5/slip; cap $5 |",
        "| Ceiling cap | switch player same tier; never tighter/same/sub-96 | same |",
        "",
        "```text",
        "select_leg(leg, floor): veto non-core/ticker mismatch/date>2026-12-26/ask outside 0.85-0.95/ask<floor/spread>0.04/quote<2m/invalid dollar stake;",
        "  player_yes: veto unless exact *PROT, Protected Picks enabled, ask>=0.96, spread<=0.04;",
        "  player_no: shadow core only at/above floor, never anchor/booster; booster: game line NO, ask 0.85-0.89, spread<=0.03, quote>=15m, max 2 distinct games",
        "build_kalshi(legs, target): enforce single sport, <=24 legs, game/player/team caps, R4 negative-pair veto, R14 pace units; posted=prod(1/ask); posted<target -> RUNG_SHORT; else RUNG_OK",
        "build_dabble(legs, t_finalize): exactly 16 same-sport legs, qb>=15m/start>=t_finalize+15m, >=8 games, <=2/game, <=1/player, <=2/team, R4/R14 caps; <16 -> SHORT",
        "ceiling_switch(tier, capped_player, candidates): choose another player same tier under cap; none -> NO_PROTECTED_ALT_SAME_TIER; never same player/tighter tier",
        "```",
        "",
        "`analyze.py` implements `passes_variant`, `check_kalshi_ticket` (including `target_multiplier` rung status), `check_dabble_slip`, `check_ceiling_switch`, `map_policy`, `wfs_choose_arm`, `r4_negative_pair_veto`, `r14_pace_summary`, `r13_review_mlb_ceiling` and `r16_review_nfl_floor`; ticket-level checks are prototype functions because the export has no ticket IDs, start timestamps, exposure state or *PROT tag.",
        "",
        "## 11. Pre-bet/post-mortem audit, shadow schema, promotion",
        "",
        "**Pre-bet:** immutable build and submit snapshots with quote, source time, quote age, verified minutes, selected variant, `p_leg`, `map_policy`, `wfs_arm`, `p_rank`, R4 neg partners, R14 pace unit/weight, action/vetoes, tags, `prot_tag`, Protected Picks flag, ceiling tier/switch, exposure counters, posted multiplier, target/rung status, P(all), fair mid multiplier and dollar stake. Submit snapshot binds. **Post-mortem:** unique legs only (earliest per market/side), per sport, by binding action/variant: hit, ask, calibration gap, Brier(mid), mean profit after fee, n, game/date clustered SE and max SE; never pool sports or use post-prediction data. Attribute misses to binding action, map/arm, R2 anchor, R4 pair, R14 pace unit, R13/R16 review flag.",
        "",
        "```text",
        "cla818.leg.v1: schema, snapshot_utc, sport, game, ticker, side, leg_type, family, player, team, ask, bid, mid, spread, quote_utc, quote_age_s, verified_min_to_start, start_source, p_leg, map_policy, wfs_arm, p_rank, variant, action, vetoes[], tags[], prot_tag, protected_picks_enabled, ceiling_tier, rung_exposure_dollars, stake_dollars",
        "cla818.kalshi_ticket.v1: schema, snapshot_utc, sport, variant, leg_ids[], leg_count, anchors, boosters, game_count, posted_multiplier, fair_mid_multiplier, p_all, target_multiplier, rung_status, log_gap, stake_dollars, exposure_game_dollars, exposure_player_dollars, exposure_sport_day_dollars, exposure_ladder_dollars, independence_ok, pace_unit_count, r4_vetoes, ceiling_switch_action, protected_picks_enabled, final_action",
        "cla818.dabble_slip.v1: schema, snapshot_utc, sport, variant, t_finalize_utc, leg_ids[], leg_count, games, players, teams, min_start_after_finalize_min, expected_hits, p16, p15plus, pace_unit_count, r4_vetoes, r14_soft_pair, stake_dollars, final_action",
        "```",
        "",
        "Promotion criteria (forward paper shadow only; nothing live without Blaine):",
        "",
    ]
    L += _table(["ID", "Criterion", "Pass / stop"], [
        ["P818-A", "Process: exact *PROT on every YES player prop, Protected Picks enabled, same-tier player switch when capped, no cross-sport/post-cutoff", "10/10 tickets clean; any violation stops and returns VETO/NO_PROTECTED_ALT_SAME_TIER"],
        ["P818-B", "Accuracy: sport-isolated walk-forward net profit after fee, larger game/date clustered SE", "t>=3, >=300 unique legs, >=10 dates, same sign both halves; else no live"],
        ["P818-C", "Dabble: exactly 16 legs, >=8 games, start after finalize+15m, no padding, R4/R14 caps", "10/10 slips clean; any short/early/duplicate slip re-audits builder"],
        ["P818-D", "R14' MLB ceilings: forward both-team NO pairs", ">=1,000 forward pairs with joint-miss ratio >=1.2 and z>=3; else keep soft note"],
        ["P818-E", "R2 anchors / R9-WFS: tagged *PROT ask>=0.96 sample and real Dabble legs", "forward t>=3 on pre-registered metric before any live promotion; 0 export tagged rows today"],
    ])
    ledger_t = []
    for rec in ledger:
        for split in ("train", "test", "holdout"):
            val = rec.get(f"{split}_t_profit", "")
            if val not in ("", None, "n/a"):
                ledger_t.append((float(val), rec["sport"], rec["variant"], split, rec.get(f"{split}_n", "")))
    best_l = max(ledger_t, key=lambda x: x[0]) if ledger_t else (0, "-", "-", "-", 0)
    L += [
        "",
        f"Ledger: 17 variants x 6 sports = 102 rows; {len(ledger_t)} finite split cells (zero-SE cells n/a). Largest finite ledger `t_profit` = **{best_l[0]:+.2f}** ({best_l[1]} {best_l[2]}, {best_l[3]}, n={best_l[4]}), below +3. 0 promotions.",
        "",
        "## 12. Risks and recommended next tests",
        "",
        "**Risks:** (1) *PROT and 96c anchor floor are untestable on the 85-95 public export; a missing tag could admit a false anchor if the prod gate is bypassed. (2) R9-WFS cold start uses R9''; NHL/NBA/NCAAF arm evidence is thin and must stay review-flagged. (3) R4/R14 pair and pace structures are absent from the public export; prototype checks need real ticket joins before live use. (4) R14' MLB ceiling pair ratio is soft (1.23/1.46, below 1.5 hard threshold in one half); keep max-one-pair cap rather than hard veto. (5) Shift-learning and quote-EV shortcuts can look attractive on small cells; raw mid, calibration and larger clustered SE must dominate. (6) Split composition shifts by sport; no cross-sport pooling is allowed.",
        "",
        "**Recommended next tests:** (T1) shadow-run `cla818.leg.v1`/ticket/slip schema for 30 forward dates, logging every accept/reject, p_leg, map_policy, wfs_arm, R4/R14 and binding action; no live placement. (T2) re-run WFS map selection per sport/family on real graded Dabble legs once each carries p_rank; require paired t>=3 on legs/slip over >=60 slips and exact 16 legs. (T3) collect >=300 tagged *PROT YES rows at ask>=0.96 and >=200 below 0.96 per sport; confirm R2 and anchor-switch hit rates. (T4) forward-test R14' MLB both-team NO ceilings for >=1,000 pairs; promote soft cap only if joint-miss ratio>=1.2 and z>=3. (T5) build R4/R14 pair audit from real placed tickets and test R4 negative-pair veto on fresh tickets; (T6) NHL map arm comparison with 15-date burn-in; freeze floors/ceilings at p_leg>=0.95 until resolved. (T7) post-mortem update of 30-date calibration/60-date pair tables with freeze trigger after two consecutive weeks >2pp residual.",
        "",
        "## 13. Limitations",
        "",
        "- Export lacks *PROT/protected-picks flags, ticket IDs, start timestamps, exposure state, team-total-pair fields, model/map arms, sharp/book updates and MLB rows; anchor/ticket/pair rules are specified and unit-tested, not historically validated on those fields. Max ask 0.95 prevents testing the 0.96 floor/sub-96 flip; the 10 ticker PROT matches are player names, not tags.",
        "- Split mix differs by sport (NBA/NHL zero train; NFL train/test props vs holdout games; NCAAF no holdout; MLB absent). No cross-sport pooling hides this.",
        "- Historical results can only KILL or NOMINATE. High-ask hit rates near 0.90-0.95 are favorite calibration, not an independently validated 75%+ main-line model or near-perfect alt-line system. No real out-of-sample edge; nothing goes live without Blaine's approval.",
        "",
    ]
    return "\n".join(L) + "\n"


def main() -> int:
    rows, meta = load_dataset()
    selections = select_variants(rows)
    out_dir = Path(__file__).resolve().parent
    ledger = ledger_rows(rows, selections)
    write_ledger(out_dir / "variant_ledger.csv", ledger)
    (out_dir / "report.md").write_text(build_report(rows, meta, selections, ledger), encoding="utf-8", newline="\n")
    print("DATA", meta["path"], meta["sha256"], f"rows={meta['kept_rows']}", f"excluded={meta['total_excluded']}")
    for sport in CORE_SPORTS:
        sel = selections[sport]
        vid = sel["variant"]
        print(f"{sport}: selected={vid} fallback={sel['fallback']} reason={sel['reason']}")
        for split in ("train", "test", "holdout"):
            s = summarize([r for r in rows if r["sport"] == sport and r["split"] == split and passes_variant(r, vid)])
            if s["n"] == 0:
                print(f"  {split}: n=0")
            else:
                print(f"  {split}: n={s['n']} games={s['games']} dates={s['dates']} hit={s['hit']:.4f} gap={s['gap']:+.4f} brier={s['brier']:.4f} profit={s['profit']:+.4f} se_profit_max={s['se_profit_max']:.4f} t_profit={_ft(s['t_profit'])}")
    print("WROTE", out_dir / "report.md", out_dir / "variant_ledger.csv")
    for name in ("analyze.py", "test_analyze.py", "report.md", "variant_ledger.csv"):
        path = out_dir / name
        if path.exists():
            blob = path.read_bytes()
            print("FILE", name, "bytes", len(blob), "sha256", hashlib.sha256(blob).hexdigest(),
                  "crlf", blob.count(b"\r\n"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

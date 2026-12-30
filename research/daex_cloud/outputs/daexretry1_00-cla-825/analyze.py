"""CLA-825 wave: pass-3 leg-selection rules for Kalshi protected combos and Dabble 16s.

Research/spec/prototype only. No bets, orders, RFQs, production edits, database
access, network calls, secrets or git commits. Historical outcomes come only
from the local verified Kalshi 85-95c pregame extract. Worked dollar examples
are arithmetic illustrations, not observed fills.

This pass builds on CLA-768 (sharp-book gates, production book-to-probability
translator, live ladder feasibility), CLA-814 and CLA-822. It does not repeat
CLA-814's >=90c archetypes, same-game Total x Spread pairs, baseline 16-leg
slips or multiplier table, nor CLA-822's timing/width buckets or player pair
classes. New tests here:
  * high-price depth: 93c/94c protected star floors, 93c ML, 93c Total/Spread
    boosters and game-market 85-90c right-tail proxies;
  * booster sharp-gate proxies: quote <=/>120m, width <=/>2c and +1c ask
    execution stress at the >=92c booster floor;
  * four new Dabble/sleeve constructions: max 1/game, max 2/game with <=4
    right-tail legs, cross-game boosters-only 16, and an 8-leg booster sleeve;
  * cross-game extreme-tail booster pair dependence;
  * chronological logistic translator recalibration and price-band calibration;
  * rulebook-constrained historical ladder supply per sport-date.

Strict sport isolation: every fit, bucket, calibration, Brier score, pair,
slip and ladder ceiling is computed inside one sport. No sport is pooled.
Core sports only: NBA, NFL, NHL, NCAAB, NCAAF, MLB. MLB has zero rows and is
spec-only. NCAAB remains blocked on live tickets by prior rule. Historical
tickers carry no *PROT suffix, so the suffix and 96c live floor are payload
checks, not historical facts. No sharp-book, steam, live-phase, injury, RFQ
or fill fields exist in the local extract; those remain CLA-768 spec inputs.
"""

import collections
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
from statistics import NormalDist

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MAIN_ROOT = Path("/home/node/Projects/daex-cloud-bundles")
DATA_FILENAME = "kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz"
SHA = "1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28"
WAVE = "daexretry1_00-cla-825"
CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
SPLITS = (("train", "0000-00-00", "2026-09-30"),
          ("test", "2026-10-01", "2026-11-30"),
          ("holdout", "2026-12-01", "2026-12-26"))
MAX_DATE = "2026-12-26"
FEE_RATE = 0.07
MIN_TRAIN_POSTED, MIN_TRAIN_GAMES, MIN_TRAIN_DATES = 100, 30, 10
T_NOMINATE, T_FORWARD = 1.645, 3.0
MIN_PAIR_POSTED, MIN_PAIR_GAMES, MIN_PAIR_DATES = 100, 20, 10
MAX_LEGS_PER_GAME = 3
MAX_PLAYER_LEGS = 1
MAX_TICKETS_PER_LEG = 2
MAX_KALSHI_LEGS = 35
DABBLE_LEGS = 16
MAX_BREAKOUT_LEGS = 9
MAX_BREAKOUT_SHARE = 0.40
KALSHI_LADDER_MIN_PROB = {100: 0.90, 250: 0.90, 500: 0.91, 1000: 0.92}
PROT_YES_MIN_ASK = 0.96
MIN_BID = 0.30
MAX_WIDTH = 0.08
EXPOSURE_CAPS_USD = {
    "kalshi": {"player": 50.0, "game": 100.0, "slate": 250.0},
    "dabble": {"player": 25.0, "game": 50.0, "slate": 100.0},
}

SPORT_TICKERS = {
    "NBA": ("KXNBA", ("TOTAL", "SPREAD", "GAME", "REB", "3PT", "PTS", "AST")),
    "NFL": ("KXNFL", ("RECYDS", "RSHYDS", "PASSYDS", "SPREAD", "TOTAL",
                      "REC", "GAME")),
    "NHL": ("KXNHL", ("PTS", "TOTAL", "SPREAD", "GAME")),
    "NCAAB": ("KXNCAAMB", ("SPREAD", "TOTAL", "GAME")),
    "NCAAF": ("KXNCAAF", ("SPREAD", "TOTAL", "GAME")),
    "MLB": ("KXMLB", ("SPREAD", "TOTAL", "GAME")),
}

VARIANT_FIELDS = [
    "global_cumulative_index", "sport_cumulative_index", "wave", "variant_id",
    "sports", "kind", "rule_name", "archetype", "threshold", "split",
    "posted", "games", "dates", "hit_rate", "mean_mid", "mean_ask",
    "mean_width", "calibration_hit_minus_mid", "brier_mid", "roi_ask_fee",
    "se_game", "se_date", "se_used", "t_cal", "t_roi", "pair_joint_misses",
    "pair_expected_misses", "pair_r", "pair_r_se", "pair_rho", "pair_rho_se",
    "verdict", "pair_label",
]

SHADOW_SCHEMA_FIELDS = (
    "schema_version", "as_of_utc", "run_id", "slate_date", "sport",
    "platform", "ticket_id", "stake_usd", "protected_picks_enabled",
    "auto_cashout_off", "target_mult", "live_share", "sharp_gate",
    "translator", "legs", "pair_classes", "vetoes", "max_legs_per_game",
    "exposure_checks", "ladder", "action", "shadow_stake_usd",
    "pre_bet_checks", "postmortem",
)


# ---------------------------------------------------------------------------
# Data location, checksum and strict per-sport loading
# ---------------------------------------------------------------------------
def candidate_data_paths():
    candidates = [
        ROOT / "data" / "kalshi_legs" / DATA_FILENAME,
        ROOT / "inbox" / DATA_FILENAME,
        MAIN_ROOT / "data" / "kalshi_legs" / DATA_FILENAME,
        MAIN_ROOT / "inbox" / DATA_FILENAME,
    ]
    for base in (ROOT, MAIN_ROOT):
        out_root = base / "outputs"
        if out_root.is_dir():
            for out_data in sorted(out_root.glob("*/data")):
                candidates.append(out_data / DATA_FILENAME)
                candidates.append(out_data / "kalshi_legs" / DATA_FILENAME)
    for worktrees in (ROOT.parent, MAIN_ROOT / ".daex" / "worktrees"):
        if worktrees.is_dir():
            for wt in worktrees.iterdir():
                candidates.append(wt / "data" / "kalshi_legs" / DATA_FILENAME)
    seen, unique = set(), []
    for path in candidates:
        key = str(path)
        if key not in seen:
            seen.add(key)
            unique.append(path)
    return unique


def locate_data():
    for path in candidate_data_paths():
        if path.is_file():
            return path
    raise FileNotFoundError("full kalshi_legs dataset not found locally")


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ticker_token(sport, ticker):
    if sport not in SPORT_TICKERS or not isinstance(ticker, str):
        return None
    prefix, tokens = SPORT_TICKERS[sport]
    if not ticker.startswith(prefix):
        return None
    rest = ticker[len(prefix):]
    for token in sorted(tokens, key=len, reverse=True):
        if rest.startswith(token):
            return token
    return None


def split_for_date(date_str):
    if not isinstance(date_str, str) or date_str > MAX_DATE:
        return None
    for name, lo, hi in SPLITS:
        if lo <= date_str <= hi:
            return name
    return None


def rows_for_split(rows, split_name):
    for name, lo, hi in SPLITS:
        if name == split_name:
            return [r for r in rows if lo <= r["date"] <= hi]
    return []


def fee(price):
    return FEE_RATE * price * (1.0 - price)


def _empty_sport_audit(sport):
    prefix, tokens = SPORT_TICKERS[sport]
    return {
        "sport": sport, "ticker_prefix": prefix, "allowed_tokens": list(tokens),
        "raw_rows": 0, "ticker_verified_rows": 0,
        "mismatched_ticker_rows": 0, "mismatched_ticker_samples": [],
        "excluded_date_after_cap_rows": 0, "excluded_invalid_outcome_rows": 0,
        "excluded_non_pregame_rows": 0, "excluded_ask_out_of_band_rows": 0,
        "excluded_duplicate_ticker_side_rows": 0, "retained_rows": 0,
        "retained_by_split": {}, "min_date_retained": None,
        "max_date_retained": None, "families_by_split": {},
        "ticker_token_counts": {}, "player_rows": 0,
        "player_rows_with_team": 0, "prot_suffix_rows": 0,
        "min_ask_retained": None, "max_ask_retained": None,
        "min_width": None, "max_width": None, "quote_minutes_min": None,
        "quote_minutes_max": None, "share_quote_le30m": None,
        "share_quote_ge60m": None, "live_phase_rows": 0,
        "steam_rows": 0, "sharp_quote_rows": 0,
    }


def load_data(path=None):
    if path is None:
        path = locate_data()
    path = Path(path)
    observed = sha256_file(path)
    if observed != SHA:
        raise ValueError("dataset SHA-256 mismatch: %s" % observed)
    per_sport = {s: _empty_sport_audit(s) for s in CORE_SPORTS}
    mismatches = collections.defaultdict(list)
    token_counts = collections.defaultdict(collections.Counter)
    seen = set()
    rows = []
    audit = {
        "source_path": str(path), "source_sha256_expected": SHA,
        "source_sha256_observed": observed, "sha256_verified": True,
        "core_sports": list(CORE_SPORTS), "total_raw_rows": 0,
        "excluded_non_core_rows": 0, "excluded_date_after_cap_rows": 0,
        "excluded_invalid_outcome_rows": 0, "excluded_non_pregame_rows": 0,
        "excluded_ask_out_of_band_rows": 0,
        "excluded_duplicate_ticker_side_rows": 0, "retained_rows_total": 0,
        "all_rows_pregame": True, "missing_live_fields": [
            "live_phase", "commence_utc", "book_read_timestamp",
            "sharp_book_quote", "steam_60m_delta", "injury_snapshot",
            "rfq_fill_fair", "actual_ticket_payout",
        ],
        "per_sport": per_sport,
    }
    with gzip.open(path, "rt", newline="") as handle:
        for raw in csv.DictReader(handle):
            audit["total_raw_rows"] += 1
            sport = raw.get("sport")
            if sport not in CORE_SPORTS:
                audit["excluded_non_core_rows"] += 1
                continue
            sa = per_sport[sport]
            sa["raw_rows"] += 1
            token = ticker_token(sport, raw.get("kalshi_ticker"))
            if token is None:
                sa["mismatched_ticker_rows"] += 1
                if len(mismatches[sport]) < 10:
                    mismatches[sport].append({
                        "ticker": raw.get("kalshi_ticker"),
                        "date": raw.get("date")})
                continue
            sa["ticker_verified_rows"] += 1
            token_counts[sport][token] += 1
            raw_date = raw.get("date", "")
            if not isinstance(raw_date, str) or raw_date > MAX_DATE:
                sa["excluded_date_after_cap_rows"] += 1
                audit["excluded_date_after_cap_rows"] += 1
                continue
            if raw.get("outcome_hit") not in ("0", "1"):
                sa["excluded_invalid_outcome_rows"] += 1
                audit["excluded_invalid_outcome_rows"] += 1
                continue
            try:
                bid = float(raw["bid"])
                ask = float(raw["ask"])
                mins = float(raw["quote_minutes_before_start"])
            except (KeyError, TypeError, ValueError):
                sa["excluded_invalid_outcome_rows"] += 1
                audit["excluded_invalid_outcome_rows"] += 1
                continue
            if not (0.85 - 1e-9 <= ask <= 0.95 + 1e-9):
                sa["excluded_ask_out_of_band_rows"] += 1
                audit["excluded_ask_out_of_band_rows"] += 1
                continue
            if mins <= 0:
                sa["excluded_non_pregame_rows"] += 1
                audit["excluded_non_pregame_rows"] += 1
                continue
            key = (sport, raw["kalshi_ticker"], raw["side"])
            if key in seen:
                sa["excluded_duplicate_ticker_side_rows"] += 1
                audit["excluded_duplicate_ticker_side_rows"] += 1
                continue
            seen.add(key)
            row = {
                "date": raw_date, "sport": sport,
                "game": raw.get("game", ""), "player": raw.get("player", ""),
                "team": raw.get("team", ""),
                "stat_family": raw.get("stat_family", ""),
                "leg_type": raw.get("leg_type", ""),
                "kalshi_ticker": raw["kalshi_ticker"],
                "side": raw.get("side", ""), "bid": bid, "ask": ask,
                "mid": (bid + ask) / 2.0, "width": ask - bid,
                "quote_minutes_before_start": mins, "mins": mins,
                "outcome_hit": raw["outcome_hit"], "hit": int(raw["outcome_hit"]),
                "token": token, "live_share": 0.0,
            }
            rows.append(row)
            if row["leg_type"].startswith("player"):
                sa["player_rows"] += 1
                if row["team"]:
                    sa["player_rows_with_team"] += 1
            if "*PROT" in row["kalshi_ticker"]:
                sa["prot_suffix_rows"] += 1
    audit["retained_rows_total"] = len(rows)
    for sport in CORE_SPORTS:
        sa = per_sport[sport]
        sa["mismatched_ticker_samples"] = mismatches[sport]
        sr = [r for r in rows if r["sport"] == sport]
        split_counts = collections.Counter(split_for_date(r["date"]) for r in sr)
        sa["retained_rows"] = len(sr)
        sa["retained_by_split"] = {k: split_counts.get(k, 0)
                                   for k, _, _ in SPLITS}
        sa["min_date_retained"] = min((r["date"] for r in sr), default=None)
        sa["max_date_retained"] = max((r["date"] for r in sr), default=None)
        fam = collections.defaultdict(collections.Counter)
        for r in sr:
            fam[split_for_date(r["date"])][r["stat_family"]] += 1
        sa["families_by_split"] = {
            name: dict(sorted(fam.get(name, {}).items()))
            for name, _, _ in SPLITS
        }
        sa["ticker_token_counts"] = dict(sorted(token_counts[sport].items()))
        if sr:
            sa["min_ask_retained"] = round(min(r["ask"] for r in sr), 6)
            sa["max_ask_retained"] = round(max(r["ask"] for r in sr), 6)
            sa["min_width"] = round(min(r["width"] for r in sr), 6)
            sa["max_width"] = round(max(r["width"] for r in sr), 6)
            sa["quote_minutes_min"] = round(min(r["mins"] for r in sr), 4)
            sa["quote_minutes_max"] = round(max(r["mins"] for r in sr), 4)
            sa["share_quote_le30m"] = round(
                sum(1 for r in sr if r["mins"] <= 30 + 1e-9) / len(sr), 6)
            sa["share_quote_ge60m"] = round(
                sum(1 for r in sr if r["mins"] >= 60 - 1e-9) / len(sr), 6)
    return rows, audit


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------
def cluster_mean_se(values, keys):
    if not values:
        return None, 0
    n = len(values)
    mean = sum(values) / n
    sums = collections.defaultdict(float)
    for value, key in zip(values, keys):
        sums[key] += value - mean
    g = len(sums)
    if g < 2 or n == 0:
        return None, g
    var = g / (g - 1.0) * sum(s * s for s in sums.values())
    return math.sqrt(var) / n, g


def cluster_ratio_se(residuals, keys, denom):
    if not residuals or denom <= 0:
        return None, 0
    sums = collections.defaultdict(float)
    for value, key in zip(residuals, keys):
        sums[key] += value
    g = len(sums)
    if g < 2:
        return None, g
    var = g / (g - 1.0) * sum(s * s for s in sums.values())
    return math.sqrt(var) / denom, g


def empty_stats():
    return {
        "posted": 0, "games": 0, "dates": 0, "hit_rate": None,
        "mean_mid": None, "mean_ask": None, "mean_width": None,
        "calibration": None, "brier_mid": None, "roi_ask_fee": None,
        "se_game": None, "se_date": None, "se_used": None, "t_cal": None,
        "t_roi": None, "pair_joint_misses": None,
        "pair_expected_misses": None, "pair_r": None, "pair_r_se": None,
        "pair_rho": None, "pair_rho_se": None,
    }


def leg_stats(rows):
    if not rows:
        return empty_stats()
    n = len(rows)
    hits = [r["hit"] for r in rows]
    mids = [r["mid"] for r in rows]
    asks = [r["ask"] for r in rows]
    widths = [r["width"] for r in rows]
    games = [r["game"] for r in rows]
    dates = [r["date"] for r in rows]
    hit_rate = sum(hits) / n
    mean_mid = sum(mids) / n
    mean_ask = sum(asks) / n
    mean_width = sum(widths) / n
    cal = hit_rate - mean_mid
    resid = [h - m for h, m in zip(hits, mids)]
    se_g, _ = cluster_mean_se(resid, games)
    se_d, _ = cluster_mean_se(resid, dates)
    finite = [x for x in (se_g, se_d) if x is not None]
    se = max(finite) if finite else None
    t_cal = cal / se if se is not None and se > 1e-12 else None
    brier = sum((m - h) ** 2 for h, m in zip(hits, mids)) / n
    costs = [a + fee(a) for a in asks]
    profits = [h - c for h, c in zip(hits, costs)]
    total_cost = sum(costs)
    roi = sum(profits) / total_cost if total_cost > 0 else None
    roi_resid = [p - roi * c for p, c in zip(profits, costs)] \
        if roi is not None else []
    se_roi_g, _ = cluster_ratio_se(roi_resid, games, total_cost)
    se_roi_d, _ = cluster_ratio_se(roi_resid, dates, total_cost)
    finite_roi = [x for x in (se_roi_g, se_roi_d) if x is not None]
    se_roi = max(finite_roi) if finite_roi else None
    t_roi = roi / se_roi if (roi is not None and se_roi is not None
                            and se_roi > 1e-12) else None
    return {
        "posted": n, "games": len(set(games)), "dates": len(set(dates)),
        "hit_rate": hit_rate, "mean_mid": mean_mid, "mean_ask": mean_ask,
        "mean_width": mean_width, "calibration": cal, "brier_mid": brier,
        "roi_ask_fee": roi, "se_game": se_g, "se_date": se_d,
        "se_used": se, "t_cal": t_cal, "t_roi": t_roi,
        "pair_joint_misses": None, "pair_expected_misses": None,
        "pair_r": None, "pair_r_se": None, "pair_rho": None,
        "pair_rho_se": None,
    }


def leg_verdict(by_split, kind):
    if kind in ("comparator", "diagnostic", "pair_diagnostic", "stress"):
        return "diagnostic only"
    train = by_split["train"]
    if (train["posted"] < MIN_TRAIN_POSTED
            or train["games"] < MIN_TRAIN_GAMES
            or train["dates"] < MIN_TRAIN_DATES):
        return "UNTESTABLE (train sample below floor)"
    if not (train["calibration"] is not None
            and train["calibration"] > 0
            and train["t_cal"] is not None
            and train["t_cal"] >= T_NOMINATE):
        return "KILL (fails train calibration)"
    for name in ("test", "holdout"):
        s = by_split[name]
        if s["posted"] == 0:
            return "NO NOMINATION (%s empty)" % name
        if s["calibration"] is None or s["calibration"] <= 0:
            return "KILL (fails %s calibration)" % name
    return "NOMINATE for forward paper test"


# ---------------------------------------------------------------------------
# New rule specs (16 per sport, 96 total)
# ---------------------------------------------------------------------------
def is_player_yes(r):
    return r["leg_type"] == "player_yes" and r["side"] == "yes"


def is_game_booster(r):
    return (r["leg_type"] in ("game_total", "game_team")
            and r["stat_family"] in ("Total", "Spread"))


def booster_ge92(r):
    return is_game_booster(r) and r["ask"] >= 0.92 - 1e-9


def with_ask_plus(rows, delta):
    out = []
    for r in rows:
        c = dict(r)
        c["ask"] = min(0.99, r["ask"] + delta)
        # mid stays the original calibrated market mid; only entry cost moves.
        out.append(c)
    return out


def rule_specs():
    specs = []
    for sport in CORE_SPORTS:
        def add(rule, kind, archetype, threshold, fn, family,
                evaluator="leg", params=None):
            specs.append({
                "sport": sport, "rule": rule, "kind": kind,
                "archetype": archetype, "threshold": threshold, "fn": fn,
                "family": family, "evaluator": evaluator,
                "params": params or {},
            })

        add("player_yes_ge93", "leg_rule", "protected_star_floor",
            "player_yes side=yes ask>=0.93",
            lambda r: is_player_yes(r) and r["ask"] >= 0.93 - 1e-9,
            "high_price_depth")
        add("player_yes_ge94", "leg_rule", "protected_star_floor",
            "player_yes side=yes ask>=0.94",
            lambda r: is_player_yes(r) and r["ask"] >= 0.94 - 1e-9,
            "high_price_depth")
        add("ML_ge93", "leg_rule", "high_price_moneyline",
            "stat_family=ML ask>=0.93",
            lambda r: r["stat_family"] == "ML" and r["ask"] >= 0.93 - 1e-9,
            "high_price_depth")
        add("tail_total_ge93", "leg_rule", "extreme_tail_total_booster",
            "game_total Total ask>=0.93",
            lambda r: (r["leg_type"] == "game_total"
                       and r["stat_family"] == "Total"
                       and r["ask"] >= 0.93 - 1e-9),
            "high_price_depth")
        add("tail_spread_ge93", "leg_rule", "extreme_tail_spread_booster",
            "game_team Spread ask>=0.93",
            lambda r: (r["leg_type"] == "game_team"
                       and r["stat_family"] == "Spread"
                       and r["ask"] >= 0.93 - 1e-9),
            "high_price_depth")
        add("right_tail_game_85_90", "right_tail_proxy",
            "right_tail_game_proxy", "game Total/Spread 0.85<=ask<0.90",
            lambda r: is_game_booster(r)
            and 0.85 - 1e-9 <= r["ask"] < 0.90 - 1e-9,
            "high_price_depth")

        add("booster_ge92_quote_le120m", "booster_gate",
            "booster_quote_freshness", "booster ask>=0.92 quote<=120m",
            lambda r: booster_ge92(r) and r["mins"] <= 120 + 1e-9,
            "sharp_gate_proxy")
        add("booster_ge92_quote_gt120m", "booster_gate",
            "booster_quote_freshness", "booster ask>=0.92 quote>120m",
            lambda r: booster_ge92(r) and r["mins"] > 120 + 1e-9,
            "sharp_gate_proxy")
        add("booster_ge92_width_le2c", "booster_gate",
            "booster_quote_width", "booster ask>=0.92 width<=2c",
            lambda r: booster_ge92(r) and r["width"] <= 0.02 + 1e-9,
            "sharp_gate_proxy")
        add("booster_ge92_width_gt2c", "booster_gate",
            "booster_quote_width", "booster ask>=0.92 width>2c",
            lambda r: booster_ge92(r) and r["width"] > 0.02 + 1e-9,
            "sharp_gate_proxy")
        add("booster_ge92_ask_plus_1c", "stress",
            "booster_execution_stress", "booster ask>=0.92 entered at ask+1c",
            booster_ge92, "sharp_gate_proxy", evaluator="stress_plus_1c")

        add("dabble16_max1_per_game", "slip_proxy",
            "dabble16_independence", "exact 16, max1/game, max1/player, top mid",
            None, "dabble16_new_rules", evaluator="slip",
            params={"size": 16, "max_per_game": 1, "max_below90": 99,
                    "boosters_only": False})
        add("dabble16_max2_rule90", "slip_proxy",
            "dabble16_rule_mix", "exact 16, max2/game, <=4 legs <90c",
            None, "dabble16_new_rules", evaluator="slip",
            params={"size": 16, "max_per_game": 2, "max_below90": 4,
                    "boosters_only": False})
        add("dabble16_cross_game_boosters", "slip_proxy",
            "dabble16_booster_only",
            "exact16 game Total/Spread boosters max1/game",
            None, "dabble16_new_rules", evaluator="slip",
            params={"size": 16, "max_per_game": 1, "max_below90": 99,
                    "boosters_only": True})
        add("booster_sleeve_8_cross_game", "slip_proxy",
            "booster_sleeve_8", "8 boosters max1/game top mid",
            None, "dabble16_new_rules", evaluator="slip",
            params={"size": 8, "max_per_game": 1, "max_below90": 99,
                    "boosters_only": True})

        add("cross_game_booster_pair_ge90", "pair_diagnostic",
            "cross_game_booster_pair", "booster ask>=0.90 cross-game same-date",
            lambda r: (is_game_booster(r) and r["ask"] >= 0.90 - 1e-9),
            "booster_independence", evaluator="pair")
    return specs


# ---------------------------------------------------------------------------
# Slip / sleeve construction and statistics
# ---------------------------------------------------------------------------
def dedupe_slip_exposure(rows):
    best = {}
    for r in rows:
        if r["leg_type"].startswith("player"):
            key = ("player", r["game"], r["player"], r["stat_family"],
                   r["side"])
        else:
            key = ("game", r["game"], r["stat_family"], r["side"])
        cur = best.get(key)
        rank = (r["mid"], -r["ask"], r["kalshi_ticker"], r["side"])
        if cur is None or rank > cur[0]:
            best[key] = (rank, r)
    return [v[1] for v in best.values()]


def build_slip(date_rows, size, max_per_game, max_below90, boosters_only):
    pool = [r for r in date_rows if (not boosters_only) or is_game_booster(r)]
    pool = dedupe_slip_exposure(pool)
    above = [r for r in pool if r["ask"] >= 0.90 - 1e-9]
    below = [r for r in pool if r["ask"] < 0.90 - 1e-9]
    keyfn = lambda r: (-r["mid"], r["ask"], r["kalshi_ticker"], r["side"])
    above.sort(key=keyfn)
    below.sort(key=keyfn)
    selected, game_counts, players = [], collections.Counter(), set()
    game_markets = set()
    below_used = 0

    def try_add(r):
        nonlocal below_used
        if len(selected) >= size:
            return False
        if game_counts[r["game"]] >= max_per_game:
            return False
        is_below = r["ask"] < 0.90 - 1e-9
        if is_below and below_used >= max_below90:
            return False
        if r["player"]:
            if r["player"] in players:
                return False
            market_key = None
        else:
            market_key = (r["game"], r["stat_family"])
            if market_key in game_markets:
                return False
        selected.append(r)
        game_counts[r["game"]] += 1
        if is_below:
            below_used += 1
        if r["player"]:
            players.add(r["player"])
        else:
            game_markets.add(market_key)
        return True

    for r in above:
        if len(selected) >= size:
            break
        try_add(r)
    for r in below:
        if len(selected) >= size:
            break
        try_add(r)
    # If a max_below90 cap left us short, fill from other below-market rows is
    # impossible by design; the slip stays infeasible rather than weakening the
    # rule.
    if len(selected) != size:
        return None
    predicted = math.prod(r["mid"] for r in selected)
    won = 1 if all(r["hit"] for r in selected) else 0
    return {
        "date": selected[0]["date"], "won": won, "predicted": predicted,
        "games": len({r["game"] for r in selected}),
        "mean_width": sum(r["width"] for r in selected) / len(selected),
        "mean_ask": sum(r["ask"] for r in selected) / len(selected),
        "legs": selected,
    }


def slips_for_sport(rows, params):
    by_date = collections.defaultdict(list)
    for r in rows:
        by_date[r["date"]].append(r)
    out = []
    for date in sorted(by_date):
        slip = build_slip(by_date[date], params["size"],
                          params["max_per_game"], params["max_below90"],
                          params["boosters_only"])
        if slip is not None:
            out.append(slip)
    return out


def slip_stats(slips):
    if not slips:
        return empty_stats()
    ys = [s["won"] for s in slips]
    ps = [s["predicted"] for s in slips]
    dates = [s["date"] for s in slips]
    resid = [y - p for y, p in zip(ys, ps)]
    se, _ = cluster_mean_se(resid, dates)
    hit = sum(ys) / len(ys)
    mean_p = sum(ps) / len(ps)
    cal = hit - mean_p
    brier = sum((p - y) ** 2 for p, y in zip(ps, ys)) / len(ys)
    st = empty_stats()
    st.update({
        "posted": len(slips),
        "games": len({r["game"] for s in slips for r in s["legs"]}),
        "dates": len(set(dates)), "hit_rate": hit, "mean_mid": mean_p,
        "mean_ask": sum(s["mean_ask"] for s in slips) / len(slips),
        "mean_width": sum(s["mean_width"] for s in slips) / len(slips),
        "calibration": cal, "brier_mid": brier, "se_date": se,
        "se_used": se, "t_cal": cal / se if se and se > 1e-12 else None,
    })
    return st


# ---------------------------------------------------------------------------
# Cross-game booster pair independence
# ---------------------------------------------------------------------------
def primary_booster_exposures(rows, min_ask=0.90):
    best = {}
    for r in rows:
        if not (is_game_booster(r) and r["ask"] >= min_ask - 1e-9):
            continue
        key = (r["game"], r["stat_family"], r["side"])
        rank = (r["ask"], r["bid"], r["kalshi_ticker"], r["side"])
        cur = best.get(key)
        if cur is None or rank > cur[0]:
            best[key] = (rank, r)
    return [v[1] for v in best.values()]


def cross_game_booster_pairs(rows):
    """Deterministic one-to-one same-date, different-game booster pairs."""
    primary = primary_booster_exposures(rows, 0.90)
    groups = collections.defaultdict(list)
    for r in primary:
        groups[r["date"]].append(r)
    pairs = []
    for date in sorted(groups):
        rs = sorted(groups[date], key=lambda r: (
            r["game"], r["stat_family"], r["side"], r["kalshi_ticker"]))
        if len(rs) < 2:
            continue
        for i, a in enumerate(rs):
            for offset in range(1, len(rs)):
                b = rs[(i + offset) % len(rs)]
                if b["game"] != a["game"] and (
                        a["kalshi_ticker"], a["side"]) != (
                        b["kalshi_ticker"], b["side"]):
                    pairs.append((a, b))
                    break
    return pairs


def pair_stats(pairs, cluster_field="date"):
    if not pairs:
        return empty_stats()
    obs = exp = 0.0
    num = den = 0.0
    joint, prods = [], []
    clusters = collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    for a, b in pairs:
        om = (1 - a["hit"]) * (1 - b["hit"])
        em = (1 - a["mid"]) * (1 - b["mid"])
        r1 = a["hit"] - a["mid"]
        r2 = b["hit"] - b["mid"]
        d = math.sqrt(a["mid"] * (1 - a["mid"]) * b["mid"] * (1 - b["mid"]))
        obs += om
        exp += em
        num += r1 * r2
        den += d
        joint.append(a["hit"] * b["hit"])
        prods.append(a["mid"] * b["mid"])
        c = a[cluster_field]
        clusters[c][0] += om
        clusters[c][1] += em
        clusters[c][2] += r1 * r2
        clusters[c][3] += d
    r_value = obs / exp if exp > 0 else None
    rho = num / den if den > 0 else None
    g = len(clusters)
    r_se = rho_se = None
    if g > 1 and exp > 0 and r_value is not None:
        score = [(cl[0] - r_value * cl[1]) / exp for cl in clusters.values()]
        r_se = math.sqrt(g / (g - 1.0) * sum(x * x for x in score))
    if g > 1 and den > 0 and rho is not None:
        score = [(cl[2] - rho * cl[3]) / den for cl in clusters.values()]
        rho_se = math.sqrt(g / (g - 1.0) * sum(x * x for x in score))
    hit = sum(joint) / len(joint)
    mean_p = sum(prods) / len(prods)
    resid = [y - p for y, p in zip(joint, prods)]
    se, _ = cluster_mean_se(resid, [a[cluster_field] for a, b in pairs])
    brier = sum((p - y) ** 2 for p, y in zip(prods, joint)) / len(joint)
    return {
        "posted": len(pairs),
        "games": len({a["game"] for a, b in pairs}
                     | {b["game"] for a, b in pairs}),
        "dates": len({a["date"] for a, b in pairs}),
        "hit_rate": hit, "mean_mid": mean_p, "mean_ask": None,
        "mean_width": sum(a["width"] + b["width"] for a, b in pairs)
        / (2.0 * len(pairs)),
        "calibration": hit - mean_p, "brier_mid": brier,
        "roi_ask_fee": None, "se_game": None, "se_date": se,
        "se_used": se, "t_cal": (hit - mean_p) / se
        if se and se > 1e-12 else None, "t_roi": None,
        "pair_joint_misses": obs, "pair_expected_misses": exp,
        "pair_r": r_value, "pair_r_se": r_se, "pair_rho": rho,
        "pair_rho_se": rho_se,
    }


def pair_label(s):
    if s["posted"] < MIN_PAIR_POSTED:
        return "UNTESTABLE (pairs < %d)" % MIN_PAIR_POSTED
    if s["games"] < MIN_PAIR_GAMES or s["dates"] < MIN_PAIR_DATES:
        return "UNTESTABLE (games/dates below floor)"
    rho, rse = s["pair_rho"], s["pair_rho_se"]
    if rho is None:
        return "UNTESTABLE (zero variance)"
    z = abs(rho) / rse if rse and rse > 1e-12 else None
    if abs(rho) <= 0.05 and 0.80 <= (s["pair_r"] or 0) <= 1.25:
        return "CROSS-GAME BOOSTER NEAR INDEPENDENT"
    if rho > 0 and ((z is not None and z >= T_NOMINATE)
                    or (s["pair_r"] or 0) > 1.25):
        return "POSITIVE BOOSTER DEPENDENCE REVIEW"
    if rho < 0 and z is not None and z >= T_NOMINATE \
            and (s["pair_r"] or 0) < 0.80:
        return "NEGATIVE CORRELATION (CONSERVATIVE)"
    return "INCONCLUSIVE"


# ---------------------------------------------------------------------------
# Translator diagnostics: logistic recalibration and price-band calibration
# ---------------------------------------------------------------------------
def logit(p):
    p = min(0.999, max(0.001, p))
    return math.log(p / (1.0 - p))


def sigmoid(x):
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def fit_logistic_mid(rows, l2=1.0, max_iter=40):
    """Fit p=sigmoid(a*logit(mid)+b) with L2 shrink toward (1,0)."""
    if not rows:
        return None
    xs = [logit(r["mid"]) for r in rows]
    ys = [r["hit"] for r in rows]
    a, b = 1.0, 0.0
    n = len(rows)
    for _ in range(max_iter):
        ga = l2 * (a - 1.0)
        gb = l2 * b
        haa = l2
        hbb = l2
        hab = 0.0
        for x, y in zip(xs, ys):
            p = sigmoid(a * x + b)
            w = p * (1.0 - p)
            ga += (p - y) * x
            gb += (p - y)
            haa += w * x * x
            hbb += w
            hab += w * x
        det = haa * hbb - hab * hab
        if abs(det) < 1e-12:
            break
        da = (hbb * ga - hab * gb) / det
        db = (-hab * ga + haa * gb) / det
        a -= da
        b -= db
        if abs(da) + abs(db) < 1e-9:
            break
    return {"a": a, "b": b, "l2": l2, "n_fit": n}


def apply_logistic_mid(model, rows):
    out = []
    for r in rows:
        c = dict(r)
        c["mid"] = sigmoid(model["a"] * logit(r["mid"]) + model["b"])
        out.append(c)
    return out


def translator_diagnostics(rows):
    summary = {}
    for sport in CORE_SPORTS:
        sr = [r for r in rows if r["sport"] == sport]
        train = rows_for_split(sr, "train")
        model = fit_logistic_mid(train) if len(train) >= 100 else None
        entry = {
            "train_n": len(train),
            "fit_status": "FIT" if model else "UNTESTABLE (train n<100)",
            "model": model,
            "splits": {},
        }
        for split in ("test", "holdout"):
            part = rows_for_split(sr, split)
            if not part:
                entry["splits"][split] = {"posted": 0}
                continue
            base = leg_stats(part)
            if model is None:
                entry["splits"][split] = {
                    "posted": len(part),
                    "hit_rate": round(base["hit_rate"], 6),
                    "mean_mid": round(base["mean_mid"], 6),
                    "mean_model": None,
                    "calibration_model": None,
                    "brier_mid": round(base["brier_mid"], 6),
                    "brier_model": None,
                    "brier_improvement": None,
                    "t_cal_model": None,
                }
                continue
            mod_rows = apply_logistic_mid(model, part)
            s = leg_stats(mod_rows)
            entry["splits"][split] = {
                "posted": len(part),
                "mean_ask": round(base["mean_ask"], 6),
                "hit_rate": round(base["hit_rate"], 6),
                "mean_mid": round(base["mean_mid"], 6),
                "mean_model": round(s["mean_mid"], 6),
                "calibration_mid": round(base["calibration"], 6),
                "calibration_model": round(s["calibration"], 6),
                "brier_mid": round(base["brier_mid"], 6),
                "brier_model": round(s["brier_mid"], 6),
                "brier_improvement": round(base["brier_mid"] - s["brier_mid"], 6),
                "se_game_model": round(s["se_game"], 6)
                if s["se_game"] is not None else None,
                "se_date_model": round(s["se_date"], 6)
                if s["se_date"] is not None else None,
                "t_cal_model": round(s["t_cal"], 6)
                if s["t_cal"] is not None else None,
            }
        summary[sport] = entry
    return summary


def price_band(row):
    a = row["ask"]
    if a < 0.88 - 1e-9:
        return "85_88"
    if a < 0.91 - 1e-9:
        return "88_91"
    if a < 0.93 - 1e-9:
        return "91_93"
    return "93_95"


def price_band_calibration(rows):
    out = {}
    for sport in CORE_SPORTS:
        sr = [r for r in rows if r["sport"] == sport]
        out[sport] = {}
        for split in ("train", "test", "holdout"):
            part = rows_for_split(sr, split)
            cells = {}
            for band in ("85_88", "88_91", "91_93", "93_95"):
                cell = [r for r in part if price_band(r) == band]
                if not cell:
                    continue
                s = leg_stats(cell)
                cells[band] = {
                    "n": s["posted"], "games": s["games"],
                    "dates": s["dates"],
                    "hit_rate": round(s["hit_rate"], 6),
                    "mean_mid": round(s["mean_mid"], 6),
                    "calibration": round(s["calibration"], 6),
                    "brier_mid": round(s["brier_mid"], 6),
                    "t_cal": round(s["t_cal"], 6)
                    if s["t_cal"] is not None else None,
                }
            out[sport][split] = cells
    return out


# ---------------------------------------------------------------------------
# Rulebook-constrained historical ladder feasibility
# ---------------------------------------------------------------------------
def ladder_candidates_for_date(date_rows):
    """Best-price rulebook candidates: core >=90c plus breakout 85-90c proxy."""
    by_key = {}
    for r in date_rows:
        if not (is_player_yes(r) or is_game_booster(r)):
            continue
        key = (("player", r["game"], r["player"], r["stat_family"], r["side"])
               if is_player_yes(r) else
               ("game", r["game"], r["stat_family"], r["side"]))
        cur = by_key.get(key)
        rank = (-r["ask"], r["kalshi_ticker"], r["side"])
        if cur is None or rank < cur[0]:
            by_key[key] = (rank, r)
    out = []
    for _, r in by_key.values():
        if r["ask"] < 0.85 - 1e-9:
            continue
        is_breakout = r["ask"] < 0.90 - 1e-9
        out.append((r, is_breakout))
    return out


def max_ladder_for_date(date_rows):
    cands = ladder_candidates_for_date(date_rows)
    # Sort by lowest ask first (largest 1/ask), deterministic tie-break.
    cands.sort(key=lambda x: (x[0]["ask"], x[0]["kalshi_ticker"],
                              x[0]["side"]))
    selected = []
    game_counts = collections.Counter()
    game_market_seen = set()
    players = set()

    def can_add(r):
        if game_counts[r["game"]] >= MAX_LEGS_PER_GAME:
            return False
        if is_player_yes(r):
            if r["player"] in players:
                return False
        else:
            key = (r["game"], r["stat_family"])
            if key in game_market_seen:
                return False
        return True

    def add(r):
        selected.append(r)
        game_counts[r["game"]] += 1
        if is_player_yes(r):
            players.add(r["player"])
        else:
            game_market_seen.add((r["game"], r["stat_family"]))

    # Greedy build respecting game/player/market caps, up to 35 legs.
    for r, _ in cands:
        if len(selected) >= MAX_KALSHI_LEGS:
            break
        if can_add(r):
            add(r)

    # Enforce breakout cap: <=9 and <=40% of the final combo. Swap excess
    # breakouts out for next-best core legs while caps permit.
    def breakout_count(sel):
        return sum(1 for r in sel if r["ask"] < 0.90 - 1e-9)

    def allowed_breakouts(total):
        return min(MAX_BREAKOUT_LEGS,
                   int(math.floor(MAX_BREAKOUT_SHARE * total + 1e-9)))

    guard = 0
    while guard < 200:
        guard += 1
        bcount = breakout_count(selected)
        limit = allowed_breakouts(len(selected))
        if bcount <= limit:
            break
        # Remove highest-ask breakout (least multiplier value).
        rem_idx = max((i for i, r in enumerate(selected)
                       if r["ask"] < 0.90 - 1e-9),
                      key=lambda i: (selected[i]["ask"],
                                     selected[i]["kalshi_ticker"]))
        removed = selected.pop(rem_idx)
        # Remove its counters.
        game_counts[removed["game"]] -= 1
        if is_player_yes(removed):
            players.discard(removed["player"])
        else:
            game_market_seen.discard((removed["game"], removed["stat_family"]))
        # Try refilling with next core candidate not already selected.
        used = {(r["kalshi_ticker"], r["side"]) for r in selected}
        for r, is_break in cands:
            if is_break or (r["kalshi_ticker"], r["side"]) in used:
                continue
            if len(selected) >= MAX_KALSHI_LEGS:
                break
            if can_add(r):
                add(r)
                break

    # Remove any remaining excess breakouts if unable to refill core.
    bcount = breakout_count(selected)
    limit = allowed_breakouts(len(selected))
    if bcount > limit:
        kept = []
        for r in sorted(selected, key=lambda x: (x["ask"], x["kalshi_ticker"])):
            is_b = r["ask"] < 0.90 - 1e-9
            if is_b and sum(1 for x in kept if x["ask"] < 0.90 - 1e-9) >= limit:
                continue
            kept.append(r)
        selected = kept

    if not selected:
        return {"n_legs": 0, "n_breakout": 0, "max_mult": 1.0,
                "mean_ask": None, "breakout_share": 0.0}
    mult = math.prod(1.0 / r["ask"] for r in selected)
    bcount = breakout_count(selected)
    return {
        "n_legs": len(selected), "n_breakout": bcount,
        "max_mult": mult,
        "mean_ask": sum(r["ask"] for r in selected) / len(selected),
        "breakout_share": bcount / len(selected),
    }


def percentile(values, q):
    if not values:
        return None
    vals = sorted(values)
    idx = (len(vals) - 1) * q
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return vals[lo]
    return vals[lo] + (vals[hi] - vals[lo]) * (idx - lo)


def ladder_feasibility(rows):
    summary = {}
    targets = (100, 250, 500, 1000)
    for sport in CORE_SPORTS:
        sr = [r for r in rows if r["sport"] == sport]
        by_date = collections.defaultdict(list)
        for r in sr:
            by_date[r["date"]].append(r)
        summary[sport] = {}
        for split in ("train", "test", "holdout", "all"):
            dates = sorted(by_date) if split == "all" else sorted(
                d for d in by_date if split_for_date(d) == split)
            results = [max_ladder_for_date(by_date[d]) for d in dates]
            with_cands = [x for x in results if x["n_legs"] > 0]
            mults = [x["max_mult"] for x in with_cands]
            cells = {
                "dates": len(dates),
                "dates_with_candidates": len(with_cands),
                "median_legs": round(percentile(
                    [x["n_legs"] for x in with_cands], 0.5), 2)
                if with_cands else None,
                "max_legs": max((x["n_legs"] for x in with_cands), default=0),
                "median_max_mult": round(percentile(mults, 0.5), 3)
                if mults else None,
                "p90_max_mult": round(percentile(mults, 0.9), 3)
                if mults else None,
                "max_max_mult": round(max(mults), 3) if mults else None,
                "max_breakout_share": round(max(
                    (x["breakout_share"] for x in with_cands), default=0.0), 4),
            }
            for t in targets:
                n = sum(1 for m in mults if m >= t - 1e-9)
                cells["dates_reaching_%dx" % t] = n
                cells["share_reaching_%dx" % t] = round(
                    n / len(with_cands), 6) if with_cands else None
            summary[sport][split] = cells
    return summary


# ---------------------------------------------------------------------------
# Prior variant count and ledger
# ---------------------------------------------------------------------------
def prior_variant_counts(outputs_root=None):
    outputs = ROOT / "outputs" if outputs_root is None else Path(outputs_root)
    global_max = 0
    by_sport = {s: set() for s in CORE_SPORTS}
    prior_names = set()
    for ledger in sorted(outputs.glob("*/variant_ledger.csv")):
        if ledger.parent.resolve() == HERE.resolve():
            continue
        with open(ledger, newline="") as handle:
            for row in csv.DictReader(handle):
                for key in ("global_cumulative_index", "cumulative_index"):
                    try:
                        global_max = max(global_max,
                                         int(row.get(key) or 0))
                    except ValueError:
                        pass
                vid = row.get("variant_id", "")
                sports = row.get("sports", "")
                if vid and sports in by_sport:
                    by_sport[sports].add(vid)
                nm = row.get("rule_name") or row.get("name") or ""
                if nm:
                    prior_names.add(nm)
    return {
        "prior_global_cumulative": global_max,
        "prior_sport_counts": {s: len(by_sport[s]) for s in CORE_SPORTS},
        "prior_sport_ids": {s: sorted(by_sport[s], key=lambda x: int(x[1:])
                                      if x.startswith("V") and x[1:].isdigit()
                                      else 0)
                            for s in CORE_SPORTS},
        "prior_names_count": len(prior_names),
        "prior_names": sorted(prior_names),
    }


def build_variants(rows):
    prior = prior_variant_counts()
    specs = rule_specs()
    by_sport_rule = []
    counts = {s: 0 for s in CORE_SPORTS}
    global_idx = prior["prior_global_cumulative"]
    for spec in specs:
        sport = spec["sport"]
        global_idx += 1
        counts[sport] += 1
        variant_id = "V%d" % global_idx
        spec = dict(spec, variant_id=variant_id,
                    global_cumulative_index=global_idx,
                    sport_cumulative_index=prior["prior_sport_counts"][sport]
                    + counts[sport],
                    rule_name="cla825_%s_%s" % (sport.lower(), spec["rule"]))
        by_sport_rule.append(spec)
    return prior, by_sport_rule


def evaluate_spec(spec, rows):
    sport = spec["sport"]
    sr = [r for r in rows if r["sport"] == sport]
    evaluator = spec["evaluator"]
    if evaluator == "leg":
        selected = [r for r in sr if spec["fn"](r)]
        by_split = {name: leg_stats(rows_for_split(selected, name))
                    for name, _, _ in SPLITS}
        return by_split, "leg"
    if evaluator == "stress_plus_1c":
        selected = [r for r in sr if spec["fn"](r)]
        selected = with_ask_plus(selected, 0.01)
        by_split = {name: leg_stats(rows_for_split(selected, name))
                    for name, _, _ in SPLITS}
        return by_split, "leg"
    if evaluator == "slip":
        slips = slips_for_sport(sr, spec["params"])
        by_split = {name: slip_stats(
            [s for s in slips
             if any(lo <= s["date"] <= hi for _, lo, hi in SPLITS
                    if _ == name)]) for name, _, _ in SPLITS}
        return by_split, "slip"
    if evaluator == "pair":
        pairs = cross_game_booster_pairs(sr)
        by_split = {}
        for name, lo, hi in SPLITS:
            part = [(a, b) for a, b in pairs
                    if lo <= a["date"] <= hi]
            by_split[name] = pair_stats(part, "date")
        return by_split, "pair"
    raise ValueError(evaluator)


def ledger_rows(rows, built):
    prior, specs = built
    out = []
    for spec in specs:
        by_split, mode = evaluate_spec(spec, rows)
        kind = spec["kind"]
        if mode == "pair":
            verdict = "diagnostic only"
        else:
            verdict = leg_verdict(by_split, kind)
        for split, s in by_split.items():
            p_label = pair_label(s) if mode == "pair" else ""
            row = {
                "global_cumulative_index": spec["global_cumulative_index"],
                "sport_cumulative_index": spec["sport_cumulative_index"],
                "wave": WAVE, "variant_id": spec["variant_id"],
                "sports": spec["sport"], "kind": kind,
                "rule_name": spec["rule_name"],
                "archetype": spec["archetype"],
                "threshold": spec["threshold"], "split": split,
                "verdict": verdict, "pair_label": p_label,
            }
            for field in ("posted", "games", "dates"):
                row[field] = s[field]
            for field in ("hit_rate", "mean_mid", "mean_ask", "mean_width",
                          "calibration", "brier_mid", "roi_ask_fee",
                          "se_game", "se_date", "se_used", "t_cal", "t_roi"):
                val = s.get(field)
                col = ("calibration_hit_minus_mid"
                       if field == "calibration" else field)
                row[col] = "" if val is None or (
                    isinstance(val, float) and math.isnan(val)) \
                    else "%.6f" % val
            row["pair_joint_misses"] = "" if s["pair_joint_misses"] is None \
                else "%.6f" % s["pair_joint_misses"]
            row["pair_expected_misses"] = "" if s["pair_expected_misses"] is None \
                else "%.6f" % s["pair_expected_misses"]
            for field in ("pair_r", "pair_r_se", "pair_rho", "pair_rho_se"):
                val = s.get(field)
                row[field] = "" if val is None else "%.6f" % val
            # CSV field order is controlled by VARIANT_FIELDS.
            out.append(row)
    return out


def clean(value):
    if isinstance(value, float):
        if math.isnan(value):
            return None
        return round(value, 6)
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [clean(v) for v in value]
    return value


def build_summary(rows, data_audit):
    prior, specs = build_variants(rows)
    ledger = ledger_rows(rows, (prior, specs))
    variant_stats = {}
    for spec in specs:
        by_split, _ = evaluate_spec(spec, rows)
        verdict = "diagnostic only" if spec["kind"] in (
            "comparator", "diagnostic", "pair_diagnostic", "stress") else \
            leg_verdict(by_split, spec["kind"])
        variant_stats[spec["rule_name"]] = {
            "variant_id": spec["variant_id"],
            "sport": spec["sport"],
            "sport_cumulative_index": spec["sport_cumulative_index"],
            "global_cumulative_index": spec["global_cumulative_index"],
            "kind": spec["kind"], "family": spec["family"],
            "threshold": spec["threshold"], "verdict": verdict,
            "by_split": clean(by_split),
        }
    translator = translator_diagnostics(rows)
    price_bands = price_band_calibration(rows)
    ladder = ladder_feasibility(rows)
    new_global_index = prior["prior_global_cumulative"] + len(specs)
    per_sport_new = {s: sum(1 for x in specs if x["sport"] == s)
                     for s in CORE_SPORTS}
    cumulative_sport = {s: prior["prior_sport_counts"][s] + per_sport_new[s]
                        for s in CORE_SPORTS}
    bonferroni = NormalDist().inv_cdf(1.0 - 0.025 / new_global_index) \
        if new_global_index > 0 else None
    return clean({
        "data_audit": data_audit,
        "prior_counts": {
            "prior_global_cumulative": prior["prior_global_cumulative"],
            "prior_sport_counts": prior["prior_sport_counts"],
            "prior_names_count": prior["prior_names_count"],
        },
        "variant_counts": {
            "new_variants": len(specs),
            "new_by_sport": per_sport_new,
            "new_global_index": new_global_index,
            "cumulative_sport_counts": cumulative_sport,
            "ledger_rows": len(ledger),
            "global_two_sided_bonferroni_z": round(bonferroni, 3)
            if bonferroni else None,
            "variant_ids": [s["variant_id"] for s in specs],
        },
        "variant_stats": variant_stats,
        "verdict_counts": dict(collections.Counter(
            v["verdict"] for v in variant_stats.values())),
        "translator": translator,
        "price_bands": price_bands,
        "ladder_feasibility": ladder,
        "prototype_examples": prototype_examples(rows),
    }), ledger, (prior, specs)


# ---------------------------------------------------------------------------
# Prototype guards, sharp gate and exposure router
# ---------------------------------------------------------------------------
def check_ticket(platform, sport, legs, stake_usd,
                 protected_picks=True, auto_cashout_off=True,
                 live_phase="pregame", target_mult=100):
    errors = []
    if sport not in CORE_SPORTS:
        errors.append("VETO_NON_CORE_SPORT")
    if not isinstance(legs, list) or len(legs) == 0:
        errors.append("VETO_EMPTY_TICKET")
        return errors
    if any(l.get("sport") and l.get("sport") != sport for l in legs):
        errors.append("VETO_MIXED_SPORT")
    if platform not in ("kalshi", "dabble"):
        errors.append("VETO_PLATFORM")
    if platform == "kalshi":
        if protected_picks is not True:
            errors.append("VETO_PROTECTED_PICKS_DISABLED")
        if not (1 <= len(legs) <= MAX_KALSHI_LEGS):
            errors.append("VETO_KALSHI_LEG_COUNT")
    elif platform == "dabble":
        if len(legs) != DABBLE_LEGS:
            errors.append("VETO_DABBLE_NOT_16")
    if auto_cashout_off is not True:
        errors.append("VETO_AUTO_CASHOUT_MUST_BE_OFF")
    if not isinstance(stake_usd, (int, float)) or isinstance(stake_usd, bool) \
            or stake_usd <= 0 or abs(round(stake_usd, 2) - stake_usd) > 1e-9:
        errors.append("VETO_INVALID_USD_STAKE")
    if sport == "NCAAB" and live_phase == "pregame":
        # Prior standing rule: NCAAB is research-only, no live tickets.
        errors.append("VETO_NCAAB_LIVE")
    if live_phase != "pregame":
        errors.append("VETO_NOT_PREGAME")
    if platform == "kalshi":
        floor = KALSHI_LADDER_MIN_PROB.get(int(target_mult))
        if floor is None:
            errors.append("VETO_UNKNOWN_LADDER_TARGET")
    else:
        floor = None
    seen_ticker = set()
    player_counts = collections.Counter()
    game_counts = collections.Counter()
    team_counts = collections.Counter()
    game_markets = set()
    for leg in legs:
        ticker = leg.get("ticker", "")
        side = leg.get("side", "")
        lt = leg.get("leg_type", "")
        is_player = lt.startswith("player") or bool(leg.get("player"))
        if leg.get("sport") and leg.get("sport") != sport:
            errors.append("VETO_LEG_SPORT_MISMATCH")
        if (ticker, side) in seen_ticker:
            errors.append("VETO_OPPOSITE_SAME_MARKET")
        seen_ticker.add((ticker, side))
        if side == "yes" and is_player:
            product_code = leg.get("product_code", ticker)
            if "*PROT" not in product_code:
                errors.append("VETO_MISSING_PROT_SUFFIX")
            if leg.get("ask", 0.0) < PROT_YES_MIN_ASK - 1e-9:
                errors.append("VETO_PROT_YES_UNDER_96")
        if is_player and side == "no" and lt == "player_no":
            errors.append("VETO_PLAYER_NO_CEILING_LIVE")
        if leg.get("ask", 0.0) < 0.80 - 1e-9 or leg.get("ask", 0.0) > 0.99 + 1e-9:
            errors.append("VETO_PRICE_BAND")
        if leg.get("bid", 0.0) < MIN_BID - 1e-9:
            errors.append("VETO_BID_FLOOR")
        if leg.get("ask", 0.0) - leg.get("bid", 0.0) > MAX_WIDTH + 1e-9:
            errors.append("VETO_MAX_WIDTH")
        if "quote_age_sec" in leg and leg["quote_age_sec"] > 60:
            errors.append("VETO_STALE_QUOTE")
        if "p_leg" in leg and floor is not None and leg["p_leg"] < floor - 1e-9:
            errors.append("VETO_LADDER_PROB_FLOOR")
        game = leg.get("game", "")
        game_counts[game] += 1
        if is_player:
            player = leg.get("player", "")
            player_counts[player] += 1
        else:
            game_markets.add((game, leg.get("stat_family", "")))
        if leg.get("team"):
            team_counts[leg["team"]] += 1
        if leg.get("stack_team"):
            team_counts[("stack", leg["stack_team"])] += 1
    if max(game_counts.values(), default=0) > MAX_LEGS_PER_GAME:
        errors.append("VETO_MAX_LEGS_PER_GAME")
    if max(player_counts.values(), default=0) > MAX_PLAYER_LEGS:
        errors.append("VETO_DUPLICATE_PLAYER")
    if max(team_counts.values(), default=0) > 2:
        errors.append("VETO_TEAM_STACK")
    if any(v > 1 for v in collections.Counter(
            (l.get("game", ""), l.get("stat_family", ""))
            for l in legs if not (l.get("leg_type", "").startswith("player")
                                 or l.get("player"))).values()):
        errors.append("VETO_DUPLICATE_GAME_MARKET")
    # Structural pair vetoes inherited from CLA-782/814.
    for i in range(len(legs)):
        for j in range(i + 1, len(legs)):
            a, b = legs[i], legs[j]
            if a.get("team") and a.get("team") == b.get("team"):
                if (sport == "NFL" and a.get("stat_family") in (
                        "PASSYDS", "PASSCOMP", "PASSTDS")
                        and b.get("stat_family") in (
                            "REC", "RECYDS", "RECYDS")
                        and a.get("side") != b.get("side")):
                    errors.append("VETO_U_NFL_SCRIPT_V2")
                if (sport == "NHL" and a.get("side") == "yes"
                        and b.get("side") == "no"
                        and a.get("player") != b.get("player")):
                    errors.append("VETO_U_NHL_SCRIPT")
    return sorted(set(errors))


def route_exposure(primary, candidates, exposures, platform="kalshi"):
    """Same-rung substitution only; never drop to a tighter rung."""
    caps = EXPOSURE_CAPS_USD[platform]
    stake = primary["stake_usd"]
    player = primary["player"]
    if exposures.get(player, 0.0) + stake <= caps["player"] + 1e-9:
        return {
            "selected": primary, "decision": "ACCEPT",
            "rung_changed": False, "do_not_drop_rung": True,
            "exposure_after": exposures.get(player, 0.0) + stake,
        }
    same = [c for c in candidates
            if c.get("player") != player
            and c.get("rung") == primary["rung"]
            and c.get("sport") == primary.get("sport")
            and c.get("valid", True)
            and abs(c.get("stake_usd", stake) - stake) < 1e-9
            and exposures.get(c["player"], 0.0) + stake
            <= caps["player"] + 1e-9]
    if same:
        best = max(same, key=lambda c: (c.get("p_cal", 0.0),
                                        -c.get("width", 0.0), c["player"]))
        return {
            "selected": best, "decision": "SUBSTITUTE_SAME_RUNG",
            "rung_changed": False, "do_not_drop_rung": True,
            "exposure_after": exposures.get(best["player"], 0.0) + stake,
        }
    return {
        "selected": None,
        "decision": "VETO_EXPOSURE_CAP_NO_SUBSTITUTE",
        "rung_changed": False, "do_not_drop_rung": True,
        "exposure_after": exposures.get(player, 0.0),
    }


def sharp_gate_rows(legs, now_epoch, target_mult=100):
    """CLA-768 G768 + CLA-825 sharp freshness/tripwire fields, shadow only."""
    rows = []
    for l in legs:
        bid = l.get("side_bid")
        ask = l.get("side_ask")
        mid = (bid + ask) / 2.0 if bid is not None and ask is not None and bid > 0 else ask
        width = ask - bid if bid is not None and ask is not None else None
        cls = ("ANCHOR" if l.get("leg_type") == "prot_yes_floor"
               else "NCAAB" if l.get("sport") == "NCAAB"
               else "NHL_PL_NO" if (l.get("sport") == "NHL"
                                   and l.get("leg_type") == "spread_no")
               else "BOOSTER")
        start = l.get("start_utc")
        lead = (start - now_epoch) / 60.0 if start is not None else None
        blocks = []
        if cls == "NCAAB":
            blocks.append("BLOCK_NCAAB")
        if cls == "NHL_PL_NO":
            blocks.append("BLOCK_NHL_PL_NO")
        if cls == "ANCHOR" and l.get("protected") is not True:
            blocks.append("BLOCK_PROT_REQUIRED")
        if cls == "ANCHOR" and ask is not None and ask < 0.96 - 1e-9:
            blocks.append("BLOCK_PROT_UNDER_96")
        if l.get("phase", "pregame") != "pregame" or (lead is not None and lead < 0):
            blocks.append("BLOCK_IN_PLAY")
        if cls == "BOOSTER" and not (0.85 - 1e-9 <= (mid or 0) <= 0.97 + 1e-9):
            blocks.append("DROP_BAND")
        flags = []
        sp = l.get("sharp_p")
        sp_fit = l.get("sharp_p_fit")
        if width is None or width > 0.04 + 1e-9:
            flags.append("REQUOTE_WIDTH")
        if cls == "BOOSTER" and sp is None:
            flags.append("NO_SHARP")
        if cls == "BOOSTER" and sp is not None and (
                l.get("sharp_age_min") is None or l.get("sharp_age_min") > 20):
            flags.append("SHARP_STALE")
        if cls == "BOOSTER" and sp is not None and (
                l.get("sharp_books") is None or l.get("sharp_books") < 3):
            flags.append("SHARP_THIN")
        if cls == "BOOSTER" and sp is not None and mid is not None \
                and abs(sp - mid) > 0.08 + 1e-9:
            flags.append("SHARP_DISAGREE_8C")
        source = l.get("sharp_source") or ""
        if cls == "BOOSTER" and ("ml_margin_model" in source
                                 or "derived_team_total" in source):
            flags.append("SHARP_FIXED_SD_MODEL")
        if cls == "ANCHOR" and l.get("injury_status") is None:
            flags.append("INJURY_UNKNOWN")
        decision = "BLOCK" if blocks else \
            "REQUOTE" if "REQUOTE_WIDTH" in flags else "KEEP"
        rows.append({
            "ticker": l.get("ticker"), "game": l.get("game_key")
            or l.get("event_ticker"), "player": l.get("player"),
            "leg_class": cls, "p_count": mid, "mid": mid, "width": width,
            "lead_min": lead, "sharp_p": sp, "sharp_p_fit": sp_fit,
            "sharp_minus_mid": (sp - mid)
            if sp is not None and mid is not None else None,
            "blocks": blocks, "flags": flags, "decision": decision,
            "steam_tripwire_active": not (
                "SHARP_STALE" in flags or "SHARP_THIN" in flags),
        })
    return rows, target_mult


def ladder_live_summary(gate_rows, target_mult=100):
    anchors = {}
    ap = set()
    boosters = {}
    for r in gate_rows:
        if r["decision"] != "KEEP":
            continue
        if r["leg_class"] == "ANCHOR" and r["player"] not in anchors:
            anchors[r["player"]] = r
        elif r["leg_class"] == "BOOSTER":
            g = r["game"]
            if g not in boosters or r["p_count"] > boosters[g]["p_count"]:
                boosters[g] = r
    # One anchor per player, one booster per game not on anchor's player.
    keep = list(anchors.values()) + [b for b in boosters.values()
                                     if b["player"] not in anchors]
    prob = math.prod(max(1e-9, r["p_count"]) for r in keep) if keep else 1.0
    max_mult = 1.0 / prob if prob > 0 else 0.0
    return {
        "target_mult": target_mult,
        "n_keep_anchors": len(anchors), "n_keep_boosters": len(boosters),
        "max_mult_eligible": round(max_mult, 2),
        "status": "OK" if max_mult >= target_mult else "LADDER_INFEASIBLE",
        "refill_rule": "if safer rung at cap switch player same rung; never tighter",
    }


def postmortem_summary(rows):
    """Example settled-ledger aggregation: per sport x split calibration/Brier."""
    out = {}
    for sport in CORE_SPORTS:
        sr = [r for r in rows if r["sport"] == sport]
        out[sport] = {}
        for split in ("train", "test", "holdout"):
            part = rows_for_split(sr, split)
            if not part:
                continue
            s = leg_stats(part)
            out[sport][split] = {
                "n": s["posted"], "games": s["games"],
                "dates": s["dates"], "hit_rate": round(s["hit_rate"], 6),
                "mean_mid": round(s["mean_mid"], 6),
                "calibration": round(s["calibration"], 6),
                "brier_mid": round(s["brier_mid"], 6),
                "t_cal": round(s["t_cal"], 6)
                if s["t_cal"] is not None else None,
            }
    return out


def prototype_examples(rows):
    # Worked exposure-cap substitution example (USD).
    exposures = {"Player A": 40.0}
    primary = {"player": "Player A", "rung": 500, "sport": "NBA",
               "stake_usd": 15.0, "valid": True, "p_cal": 0.95}
    candidates = [
        {"player": "Player B", "rung": 500, "sport": "NBA",
         "stake_usd": 15.0, "valid": True, "p_cal": 0.94},
        {"player": "Player C", "rung": 500, "sport": "NBA",
         "stake_usd": 15.0, "valid": True, "p_cal": 0.95},
        {"player": "Player D", "rung": 1000, "sport": "NBA",
         "stake_usd": 15.0, "valid": True, "p_cal": 0.97},
    ]
    route = route_exposure(primary, candidates, exposures, "kalshi")
    # Worked sharp gate fixture.
    fixture = [
        {"ticker": "KXNBATEAMTOTAL-1", "sport": "NBA",
         "leg_type": "team_total", "side_bid": 0.94, "side_ask": 0.96,
         "phase": "pregame", "start_utc": 20000,
         "sharp_p": 0.93, "sharp_p_fit": 0.94, "sharp_age_min": 24,
         "sharp_books": 5, "sharp_source": "odds_api_derived_team_total",
         "game_key": "G1", "player": None},
        {"ticker": "KXNBASPREAD-2", "sport": "NBA",
         "leg_type": "spread", "side_bid": 0.91, "side_ask": 0.93,
         "phase": "pregame", "start_utc": 20000,
         "sharp_p": 0.90, "sharp_p_fit": 0.92, "sharp_age_min": 5,
         "sharp_books": 2, "sharp_source": "odds_api_ml_margin_model",
         "game_key": "G2", "player": None},
        {"ticker": "KXNCAAMBSPREAD-3", "sport": "NCAAB",
         "leg_type": "spread", "side_bid": 0.91, "side_ask": 0.93,
         "phase": "pregame", "start_utc": 20000,
         "sharp_p": 0.92, "sharp_p_fit": 0.92, "sharp_age_min": 5,
         "sharp_books": 5, "sharp_source": "odds_api_ml_margin_model",
         "game_key": "G3", "player": None},
    ]
    gate_rows, _ = sharp_gate_rows(fixture, now_epoch=19000,
                                   target_mult=100)
    ladder = ladder_live_summary(gate_rows, 100)
    return {
        "exposure_substitution": {
            "decision": route["decision"],
            "selected_player": route["selected"]["player"]
            if route["selected"] else None,
            "rung_changed": route["rung_changed"],
            "do_not_drop_rung": route["do_not_drop_rung"],
            "exposure_after": route["exposure_after"],
        },
        "sharp_gate_fixture": gate_rows,
        "ladder_live_fixture": ladder,
    }


def main():
    path = locate_data()
    rows, data_audit = load_data(path)
    prior, specs = build_variants(rows)
    summary, ledger, _ = build_summary(rows, data_audit)
    with open(HERE / "variant_ledger.csv", "w", newline="",
              encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=VARIANT_FIELDS,
                                lineterminator="\n")
        writer.writeheader()
        writer.writerows(ledger)
    print(json.dumps(summary, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()

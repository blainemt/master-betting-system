"""CLA-814 wave 1150: leg-selection rules for Kalshi protected combos and Dabble 16s.

Research/spec only. No bets, orders, RFQs, production edits, database access,
network calls or secret access. All historical rows are pregame Kalshi 85-95c
quotes from the verified local public dataset. Worked multiplier/slip examples
are illustrative arithmetic, not observed fills.

Strict sport isolation: every statistic, threshold, calibration, Brier score,
pair diagnostic and slip proxy is computed inside one sport. No core-6 sport is
pooled with another. MLB has zero rows in this local extract and is therefore
spec-only. Histories end 2026-12-26; NBA/NHL have no train rows here, NFL has
only 402 train rows, NCAAF has no holdout and NCAAB has zero player props.

This wave extends CLA-782 without repeating its box-score twins:
  * measures Kalshi 85-95c archetypes (protected star floors, 85-90 right-tail
    band, extreme tail Total/Spread boosters, all-high-price comparator);
  * records chronological train/test/holdout calibration, Brier(mid), ROI after
    ask+fee and larger game/date-clustered SE;
  * tests real-quote pair independence (game Total x Spread and player YES x
    game booster, same game vs deterministic cross-game same-date control);
  * builds deterministic per-date, single-sport 16-leg Dabble proxy slips with
    max 3 legs per game and max 1 per player, scored on all-hit accuracy, product
    calibration and Brier;
  * computes ladder requirements/efficiency and explicit platform/rule guards.

Rule thresholds are predeclared in this header/code:
  * Kalshi ladder leg probability floors: 100x 0.90, 250x 0.90, 500x 0.91,
    1000x 0.92. Higher ladders require tighter true hit probability, not just a
    cheaper quote. Protected Picks stays enabled; every YES player prop carries
    case-sensitive *PROT.
  * Dabble slips are exactly 16 legs; max 3 per game, max 1 per player, max 2
    per team, max 2 correlated same-team stacks. No NCAAB live tickets (the
    prior research-only restriction is retained); MLB is spec-only here.
  * Pair vetoes inherited from CLA-782 and still shadow/Blaine-review:
    NFL same-team QB pass x receiver opposite directions; NHL same-team YES
    points floor x teammate NO points ceiling. T-GAME cap is 3 legs per game.
  * Exposure caps (shadow defaults, dollars): Kalshi $50/player, $100/game,
    $250/slate; Dabble $25/player, $50/game, $100/slate. A capped safer rung
    switches player at the same rung; never move to a tighter rung.
  * No auto cash-out (locked OFF). Stakes are positive USD with <=2 decimals.
  * Historical nomination gate: train posted >=100, games >=30, dates >=10;
    train calibration hit-minus-mid > 0 and clustered t_cal >= 1.645; test and
    holdout calibration > 0 and populated. Otherwise KILL or UNTESTABLE.
    Forward/live promotion uses the standing t >= 3 bar and Blaine's approval.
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
WAVE = 1150
CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
SPLITS = (("train", "0000-00-00", "2026-09-30"),
          ("test", "2026-10-01", "2026-11-30"),
          ("holdout", "2026-12-01", "2026-12-26"))
FEE_RATE = 0.07
MIN_TRAIN_POSTED, MIN_TRAIN_GAMES, MIN_TRAIN_DATES = 100, 30, 10
T_NOMINATE, T_FORWARD = 1.645, 3.0
MIN_PAIR_POSTED, MIN_PAIR_GAMES, MIN_PAIR_DATES = 100, 20, 10

SPORT_TICKERS = {
    "NBA": ("KXNBA", ("TOTAL", "SPREAD", "GAME", "REB", "3PT", "PTS", "AST")),
    "NFL": ("KXNFL", ("RECYDS", "RSHYDS", "PASSYDS", "SPREAD", "TOTAL",
                      "REC", "GAME")),
    "NHL": ("KXNHL", ("PTS", "TOTAL", "SPREAD", "GAME")),
    "NCAAB": ("KXNCAAMB", ("SPREAD", "TOTAL", "GAME")),
    "NCAAF": ("KXNCAAF", ("SPREAD", "TOTAL", "GAME")),
    "MLB": ("KXMLB", ("SPREAD", "TOTAL", "GAME")),
}

KALSHI_LADDER_MIN_PROB = {100: 0.90, 250: 0.90, 500: 0.91, 1000: 0.92}
DABBLE_LEGS = 16
MAX_LEGS_PER_GAME = 3
MAX_PLAYER_LEGS = 1
EXPOSURE_CAPS_USD = {
    "kalshi": {"player": 50.0, "game": 100.0, "slate": 250.0},
    "dabble": {"player": 25.0, "game": 50.0, "slate": 100.0},
}

# CLA-782 twin R values retained for pair accounting/audit, not p_leg changes.
CLA782_R = {
    ("NFL", "qb_rec_opp"): 0.30,
    ("NFL", "qb_rec_yesyes"): 1.60,
    ("NFL", "qb_rec_nono"): 2.36,
    ("NHL", "same_opp"): 0.63,
    ("NHL", "same_nono"): 1.50,
    ("NHL", "same_yesyes"): 1.27,
    ("NHL", "opp_nono"): 0.84,
}
CLA782_VETO = {("NFL", "qb_rec_opp"), ("NHL", "same_opp")}
SHADOW_SCHEMA_FIELDS = (
    "schema_version", "run_id", "slate_date", "sport", "platform",
    "ticket_id", "stake_usd", "protected_picks_enabled",
    "auto_cashout_off", "legs", "pair_classes", "vetoes", "max_legs_per_game",
    "mid_product", "coupling_factor_twin", "exposure_checks", "action",
    "shadow_stake_usd", "pre_bet_checks", "postmortem",
)

VARIANT_FIELDS = [
    "global_cumulative_index", "sport_cumulative_index", "wave", "variant_id",
    "sports", "kind", "rule_name", "archetype", "threshold", "split", "posted",
    "games", "dates", "hit_rate", "mean_mid", "mean_ask",
    "calibration_hit_minus_mid", "brier_mid", "roi_ask_fee", "se_game",
    "se_date", "se_used", "t_cal", "t_roi", "pair_joint_misses",
    "pair_expected_misses", "pair_r", "pair_r_se", "verdict", "pair_label",
]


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
    if not isinstance(date_str, str) or date_str > "2026-12-26":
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
        "prot_suffix_rows": 0, "quote_minutes_min": None,
        "quote_minutes_max": None, "share_quote_le5m": None,
        "share_quote_le30m": None, "share_quote_ge60m": None,
        "ask_band_counts": {},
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
            if not isinstance(raw_date, str) or raw_date > "2026-12-26":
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
                "date": raw_date, "sport": sport, "game": raw.get("game", ""),
                "player": raw.get("player", ""), "team": raw.get("team", ""),
                "stat_family": raw.get("stat_family", ""),
                "leg_type": raw.get("leg_type", ""),
                "kalshi_ticker": raw["kalshi_ticker"],
                "side": raw.get("side", ""), "bid": bid, "ask": ask,
                "mid": (bid + ask) / 2.0, "quote_minutes_before_start": mins,
                "mins": mins, "outcome_hit": raw["outcome_hit"],
                "hit": int(raw["outcome_hit"]),
                "token": token,
            }
            rows.append(row)
            if row["leg_type"].startswith("player"):
                sa["player_rows"] += 1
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
            sa["quote_minutes_min"] = round(
                min(r["mins"] for r in sr), 4)
            sa["quote_minutes_max"] = round(
                max(r["mins"] for r in sr), 4)
            sa["share_quote_le5m"] = round(
                sum(1 for r in sr if r["mins"] <= 5 + 1e-9) / len(sr), 6)
            sa["share_quote_le30m"] = round(
                sum(1 for r in sr if r["mins"] <= 30 + 1e-9) / len(sr), 6)
            sa["share_quote_ge60m"] = round(
                sum(1 for r in sr if r["mins"] >= 60 - 1e-9) / len(sr), 6)
            sa["ask_band_counts"] = dict(sorted(collections.Counter(
                "85-90" if r["ask"] < 0.90 - 1e-9 else "90-95"
                for r in sr).items()))
    return rows, audit


# ---------------------------------------------------------------------------
# Selection archetypes
# ---------------------------------------------------------------------------
def is_player_yes(r):
    return r["leg_type"] == "player_yes" and r["side"] == "yes"


def rule_specs():
    specs = []
    for sport in CORE_SPORTS:
        def add(rule, kind, archetype, threshold, fn):
            specs.append({
                "sport": sport, "rule": rule, "kind": kind,
                "archetype": archetype, "threshold": threshold, "fn": fn,
            })
        add("protected_star_floor_ge90", "leg_rule",
            "protected_star_floor", "player_yes ask>=0.90",
            lambda r: is_player_yes(r) and r["ask"] >= 0.90 - 1e-9)
        add("protected_star_floor_ge92", "leg_rule",
            "protected_star_floor", "player_yes ask>=0.92",
            lambda r: is_player_yes(r) and r["ask"] >= 0.92 - 1e-9)
        add("right_tail_breakout_85_90", "leg_rule",
            "right_tail_breakout", "player_yes 0.85<=ask<0.90",
            lambda r: (is_player_yes(r)
                       and 0.85 - 1e-9 <= r["ask"] < 0.90 - 1e-9))
        add("tail_total_booster_ge90", "leg_rule",
            "extreme_tail_total_booster", "game_total ask>=0.90",
            lambda r: (r["leg_type"] == "game_total"
                       and r["stat_family"] == "Total"
                       and r["ask"] >= 0.90 - 1e-9))
        add("tail_spread_booster_ge90", "leg_rule",
            "extreme_tail_spread_booster", "game_team Spread ask>=0.90",
            lambda r: (r["leg_type"] == "game_team"
                       and r["stat_family"] == "Spread"
                       and r["ask"] >= 0.90 - 1e-9))
        add("tail_game_boosters_ge90", "leg_rule",
            "extreme_tail_game_booster", "Total+Spread ask>=0.90",
            lambda r: (r["leg_type"] in ("game_total", "game_team")
                       and r["stat_family"] in ("Total", "Spread")
                       and r["ask"] >= 0.90 - 1e-9))
        add("all_legs_ge90", "comparator", "all_high_price",
            "all legs ask>=0.90", lambda r: r["ask"] >= 0.90 - 1e-9)
    return specs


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


def empty_leg_stats():
    return {
        "posted": 0, "games": 0, "dates": 0, "hit_rate": None,
        "mean_mid": None, "mean_ask": None, "calibration": None,
        "brier_mid": None, "roi_ask_fee": None, "se_game": None,
        "se_date": None, "se_used": None, "t_cal": None, "t_roi": None,
    }


def leg_stats(rows):
    if not rows:
        return empty_leg_stats()
    n = len(rows)
    hits = [r["hit"] for r in rows]
    mids = [r["mid"] for r in rows]
    asks = [r["ask"] for r in rows]
    games = [r["game"] for r in rows]
    dates = [r["date"] for r in rows]
    hit_rate = sum(hits) / n
    mean_mid = sum(mids) / n
    mean_ask = sum(asks) / n
    cal = hit_rate - mean_mid
    resid = [h - m for h, m in zip(hits, mids)]
    se_g, _ = cluster_mean_se(resid, games)
    se_d, _ = cluster_mean_se(resid, dates)
    finite = [x for x in (se_g, se_d) if x is not None]
    se = max(finite) if finite else None
    t_cal = cal / se if se is not None and se > 1e-12 else None
    brier = sum((m - h) ** 2 for m, h in zip(mids, hits)) / n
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
        "calibration": cal, "brier_mid": brier, "roi_ask_fee": roi,
        "se_game": se_g, "se_date": se_d, "se_used": se,
        "t_cal": t_cal, "t_roi": t_roi,
    }


def leg_verdict(by_split, kind):
    if kind == "comparator":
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
# Deterministic Dabble 16-leg proxy slips
# ---------------------------------------------------------------------------
def dedupe_dabble_exposure(rows):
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


def build_dabble16_slip(date_rows):
    """One deterministic 16-leg proxy slip per sport-date; None if infeasible."""
    pool = dedupe_dabble_exposure(date_rows)
    pool.sort(key=lambda r: (-r["mid"], r["ask"], r["kalshi_ticker"],
                             r["side"]))
    selected, game_counts, players = [], collections.Counter(), set()
    game_markets = set()
    for r in pool:
        if len(selected) == DABBLE_LEGS:
            break
        if game_counts[r["game"]] >= MAX_LEGS_PER_GAME:
            continue
        if r["player"]:
            if r["player"] in players:
                continue
            market_key = None
        else:
            market_key = (r["game"], r["stat_family"])
            if market_key in game_markets:
                continue
        selected.append(r)
        game_counts[r["game"]] += 1
        if r["player"]:
            players.add(r["player"])
        else:
            game_markets.add(market_key)
    if len(selected) != DABBLE_LEGS:
        return None
    predicted = math.prod(r["mid"] for r in selected)
    won = 1 if all(r["hit"] for r in selected) else 0
    return {
        "date": selected[0]["date"], "won": won, "predicted": predicted,
        "games": len({r["game"] for r in selected}),
        "legs": selected,
    }


def dabble_slips_for_sport(rows):
    by_date = collections.defaultdict(list)
    for r in rows:
        by_date[r["date"]].append(r)
    slips = []
    for date in sorted(by_date):
        slip = build_dabble16_slip(by_date[date])
        if slip is not None:
            slips.append(slip)
    return slips


def slip_stats(slips):
    if not slips:
        return {
            "posted": 0, "games": 0, "dates": 0, "hit_rate": None,
            "mean_mid": None, "mean_ask": None, "calibration": None,
            "brier_mid": None, "roi_ask_fee": None, "se_game": None,
            "se_date": None, "se_used": None, "t_cal": None, "t_roi": None,
        }
    ys = [s["won"] for s in slips]
    ps = [s["predicted"] for s in slips]
    dates = [s["date"] for s in slips]
    resid = [y - p for y, p in zip(ys, ps)]
    se, _ = cluster_mean_se(resid, dates)
    hit = sum(ys) / len(ys)
    mean_p = sum(ps) / len(ps)
    cal = hit - mean_p
    brier = sum((p - y) ** 2 for p, y in zip(ps, ys)) / len(ys)
    return {
        "posted": len(slips),
        "games": len({r["game"] for s in slips for r in s["legs"]}),
        "dates": len(set(dates)), "hit_rate": hit, "mean_mid": mean_p,
        "mean_ask": None, "calibration": cal, "brier_mid": brier,
        "roi_ask_fee": None, "se_game": None, "se_date": se,
        "se_used": se, "t_cal": cal / se if se and se > 1e-12 else None,
        "t_roi": None,
    }


# ---------------------------------------------------------------------------
# Real-quote pair independence diagnostics
# ---------------------------------------------------------------------------
def primary_high_price_exposures(rows):
    """One safest >=0.90 quote per player or game exposure."""
    best = {}
    for r in rows:
        if is_player_yes(r) and r["ask"] >= 0.90 - 1e-9:
            key = ("player", r["game"], r["player"], r["stat_family"])
        elif (r["leg_type"] in ("game_total", "game_team")
              and r["stat_family"] in ("Total", "Spread")
              and r["ask"] >= 0.90 - 1e-9):
            key = ("game", r["game"], r["stat_family"], r["side"])
        else:
            continue
        rank = (r["ask"], r["bid"], r["kalshi_ticker"], r["side"])
        cur = best.get(key)
        if cur is None or rank > cur[0]:
            best[key] = (rank, r)
    return [v[1] for v in best.values()]


def same_game_pairs(a_rows, b_rows):
    pairs = []
    for a in a_rows:
        for b in b_rows:
            if a["game"] == b["game"] and (
                    a["kalshi_ticker"], a["side"]) != (
                    b["kalshi_ticker"], b["side"]):
                pairs.append((a, b))
    return pairs


def cross_game_pairs(a_rows, b_rows):
    """Deterministic one-to-one same-date, different-game control pairs."""
    pa = collections.defaultdict(list)
    pb = collections.defaultdict(list)
    for r in a_rows:
        pa[r["date"]].append(r)
    for r in b_rows:
        pb[r["date"]].append(r)
    pairs = []
    for date in sorted(set(pa) & set(pb)):
        aa = sorted(pa[date], key=lambda r: (r["game"], r["kalshi_ticker"],
                                             r["side"]))
        bb = sorted(pb[date], key=lambda r: (r["game"], r["kalshi_ticker"],
                                             r["side"]))
        if not aa or not bb:
            continue
        for i, a in enumerate(aa):
            for offset in range(len(bb)):
                b = bb[(i + offset) % len(bb)]
                if b["game"] != a["game"]:
                    pairs.append((a, b))
                    break
    return pairs


def empty_pair_stats():
    return {
        "posted": 0, "games": 0, "dates": 0, "hit_rate": None,
        "mean_mid": None, "mean_ask": None, "calibration": None,
        "brier_mid": None, "roi_ask_fee": None, "se_game": None,
        "se_date": None, "se_used": None, "t_cal": None, "t_roi": None,
        "joint_misses": None, "expected_misses": None, "pair_r": None,
        "pair_r_se": None,
    }


def pair_stats(pairs, cluster_field):
    if not pairs:
        return empty_pair_stats()
    obs = sum((1 - a["hit"]) * (1 - b["hit"]) for a, b in pairs)
    exp = sum((1 - a["mid"]) * (1 - b["mid"]) for a, b in pairs)
    r_value = obs / exp if exp > 0 else None
    clusters = collections.defaultdict(lambda: [0.0, 0.0])
    for a, b in pairs:
        key = a[cluster_field]
        clusters[key][0] += (1 - a["hit"]) * (1 - b["hit"])
        clusters[key][1] += (1 - a["mid"]) * (1 - b["mid"])
    g = len(clusters)
    r_se = None
    if g > 1 and exp > 0 and r_value is not None:
        score = [(o - r_value * e) / exp for o, e in clusters.values()]
        r_se = math.sqrt(g / (g - 1.0) * sum(s * s for s in score))
    joint = [a["hit"] * b["hit"] for a, b in pairs]
    prods = [a["mid"] * b["mid"] for a, b in pairs]
    hit = sum(joint) / len(joint)
    mean_p = sum(prods) / len(prods)
    resid = [y - p for y, p in zip(joint, prods)]
    keys = [a[cluster_field] for a, b in pairs]
    se, _ = cluster_mean_se(resid, keys)
    brier = sum((p - y) ** 2 for p, y in zip(prods, joint)) / len(joint)
    return {
        "posted": len(pairs),
        "games": len({a["game"] for a, b in pairs}),
        "dates": len({a["date"] for a, b in pairs}),
        "hit_rate": hit, "mean_mid": mean_p, "mean_ask": None,
        "calibration": hit - mean_p, "brier_mid": brier,
        "roi_ask_fee": None, "se_game": se if cluster_field == "game" else None,
        "se_date": se if cluster_field == "date" else None,
        "se_used": se,
        "t_cal": (hit - mean_p) / se if se and se > 1e-12 else None,
        "t_roi": None, "joint_misses": obs, "expected_misses": exp,
        "pair_r": r_value, "pair_r_se": r_se,
    }


def pair_label(by_split, pair_key):
    # Pooled diagnostic uses train+test+holdout pair counts/obs/exp for label.
    pooled = [by_split[k] for k in ("train", "test", "holdout")
              if by_split[k]["posted"] > 0]
    if not pooled:
        return "UNTESTABLE (no pairs)"
    n = sum(s["posted"] for s in pooled)
    games = max(s["games"] for s in pooled)
    dates = max(s["dates"] for s in pooled)
    if n < MIN_PAIR_POSTED or games < MIN_PAIR_GAMES or dates < MIN_PAIR_DATES:
        return "UNTESTABLE (pair sample below floor)"
    obs = sum(s["joint_misses"] for s in pooled)
    exp = sum(s["expected_misses"] for s in pooled)
    if exp <= 0:
        return "UNTESTABLE (zero expected misses)"
    r_value = obs / exp
    # Approximate pooled SE from split-level game/date SEs (conservative sum).
    var = sum((s["pair_r_se"] or 0.0) ** 2 for s in pooled)
    se = math.sqrt(var) if var > 0 else None
    if r_value <= 0.70:
        if se and (1 - r_value) / se >= T_NOMINATE:
            return "VETO REVIEW (anti-clustered misses)"
        return "INCONCLUSIVE (low R, CI wide)"
    if r_value >= 1.50:
        if se and (r_value - 1) / se >= T_NOMINATE:
            return "STACK LOG (clustered misses)"
        return "INCONCLUSIVE (high R, CI wide)"
    if 0.80 <= r_value <= 1.25:
        return "CONSISTENT WITH INDEPENDENCE"
    return "INCONCLUSIVE"


# ---------------------------------------------------------------------------
# Archetype/pair/slip variant construction
# ---------------------------------------------------------------------------
def prior_variant_counts(outputs_root=None):
    outputs = ROOT / "outputs" if outputs_root is None else Path(outputs_root)
    global_max = 0
    by_sport = {s: set() for s in CORE_SPORTS}
    for ledger in sorted(outputs.glob("daex247_*/variant_ledger.csv")):
        if ledger.parent.resolve() == HERE.resolve():
            continue
        with open(ledger, newline="") as handle:
            for row in csv.DictReader(handle):
                for key in ("global_cumulative_index", "cumulative_index"):
                    try:
                        global_max = max(
                            global_max, int(row.get(key) or 0))
                    except ValueError:
                        pass
                sports = row.get("sports", "")
                vid = row.get("variant_id", "")
                if vid and sports in by_sport:
                    by_sport[sports].add(vid)
    return {
        "prior_global_cumulative": global_max,
        "prior_sport_counts": {s: len(by_sport[s]) for s in CORE_SPORTS},
        "prior_sport_max_ids": {
            s: (max(by_sport[s], key=lambda x: int(x[1:])
                    if x.startswith("V") and x[1:].isdigit() else 0)
                if by_sport[s] else None)
            for s in CORE_SPORTS
        },
    }


def build_variant_specs(rows):
    """Return ordered list of variant descriptors with per-split evaluators."""
    by_sport = {s: [r for r in rows if r["sport"] == s] for s in CORE_SPORTS}
    specs = []
    # 42 leg-selection/comparator variants.
    for spec in rule_specs():
        sr = by_sport[spec["sport"]]
        selected = [r for r in sr if spec["fn"](r)]
        specs.append({
            "sport": spec["sport"], "rule_name":
                "cla814_%s_%s" % (spec["sport"].lower(), spec["rule"]),
            "kind": spec["kind"], "archetype": spec["archetype"],
            "threshold": spec["threshold"], "evaluator": "leg",
            "rows": selected,
        })
    # 6 deterministic Dabble proxy slip variants, one per sport.
    for sport in CORE_SPORTS:
        slips = dabble_slips_for_sport(by_sport[sport])
        specs.append({
            "sport": sport,
            "rule_name": "cla814_%s_dabble16_proxy" % sport.lower(),
            "kind": "slip_proxy", "archetype": "dabble16_proxy",
            "threshold": "exactly 16; top-mid; max3/game; max1/player",
            "evaluator": "slip", "slips": slips,
        })
    # Pair diagnostics: only classes with at least one observed pair.
    for sport in CORE_SPORTS:
        primary = primary_high_price_exposures(by_sport[sport])
        players = [r for r in primary if is_player_yes(r)]
        boosters = [r for r in primary
                    if r["leg_type"] in ("game_total", "game_team")]
        totals = [r for r in boosters if r["stat_family"] == "Total"]
        spreads = [r for r in boosters if r["stat_family"] == "Spread"]
        classes = (
            ("player_vs_booster_same_game", "same",
             same_game_pairs(players, boosters), "game"),
            ("player_vs_booster_cross_game", "cross",
             cross_game_pairs(players, boosters), "date"),
            ("total_vs_spread_same_game", "same",
             same_game_pairs(totals, spreads), "game"),
            ("total_vs_spread_cross_game", "cross",
             cross_game_pairs(totals, spreads), "date"),
        )
        for cls, mode, pairs, cluster in classes:
            if not pairs:
                continue
            specs.append({
                "sport": sport,
                "rule_name": "cla814_%s_pair_%s" % (sport.lower(), cls),
                "kind": "pair_diagnostic", "archetype": cls,
                "threshold": "%s; high-price >=0.90 exposures" % mode,
                "evaluator": "pair", "pairs": pairs, "cluster": cluster,
            })
    return specs


def evaluate_variant(spec):
    by_split = {}
    for split, lo, hi in SPLITS:
        if spec["evaluator"] == "leg":
            part = [r for r in spec["rows"] if lo <= r["date"] <= hi]
            by_split[split] = leg_stats(part)
        elif spec["evaluator"] == "slip":
            part = [s for s in spec["slips"] if lo <= s["date"] <= hi]
            by_split[split] = slip_stats(part)
        else:
            part = [(a, b) for a, b in spec["pairs"]
                    if lo <= a["date"] <= hi]
            by_split[split] = pair_stats(part, spec["cluster"])
    if spec["evaluator"] == "leg":
        verdict = leg_verdict(by_split, spec["kind"])
        plabel = ""
    elif spec["evaluator"] == "slip":
        verdict = "diagnostic only"
        plabel = ""
    else:
        verdict = "diagnostic only"
        plabel = pair_label(by_split, spec["archetype"])
    return by_split, verdict, plabel


def fmt_float(value):
    if value is None:
        return ""
    if isinstance(value, float) and math.isnan(value):
        return ""
    return "%.6f" % value


def ledger_rows(rows, prior):
    specs = build_variant_specs(rows)
    global_idx = prior["prior_global_cumulative"]
    sport_idx = dict(prior["prior_sport_counts"])
    out = []
    meta = []
    for spec in specs:
        global_idx += 1
        sport = spec["sport"]
        sport_idx[sport] += 1
        by_split, verdict, plabel = evaluate_variant(spec)
        meta.append({
            "variant_id": "V%d" % global_idx,
            "global_cumulative_index": global_idx,
            "sport_cumulative_index": sport_idx[sport],
            "sports": sport, "kind": spec["kind"],
            "rule_name": spec["rule_name"],
            "archetype": spec["archetype"],
            "threshold": spec["threshold"], "verdict": verdict,
            "pair_label": plabel,
            "by_split": by_split,
        })
        for split, _, _ in SPLITS:
            s = by_split[split]
            row = {
                "global_cumulative_index": global_idx,
                "sport_cumulative_index": sport_idx[sport],
                "wave": WAVE, "variant_id": "V%d" % global_idx,
                "sports": sport, "kind": spec["kind"],
                "rule_name": spec["rule_name"],
                "archetype": spec["archetype"],
                "threshold": spec["threshold"], "split": split,
                "posted": s["posted"], "games": s["games"],
                "dates": s["dates"],
                "hit_rate": fmt_float(s["hit_rate"]),
                "mean_mid": fmt_float(s["mean_mid"]),
                "mean_ask": fmt_float(s["mean_ask"]),
                "calibration_hit_minus_mid": fmt_float(s["calibration"]),
                "brier_mid": fmt_float(s["brier_mid"]),
                "roi_ask_fee": fmt_float(s["roi_ask_fee"]),
                "se_game": fmt_float(s["se_game"]),
                "se_date": fmt_float(s["se_date"]),
                "se_used": fmt_float(s["se_used"]),
                "t_cal": fmt_float(s["t_cal"]),
                "t_roi": fmt_float(s["t_roi"]),
                "pair_joint_misses": s.get("joint_misses", ""),
                "pair_expected_misses": (
                    fmt_float(s.get("expected_misses"))
                    if s.get("expected_misses") is not None else ""),
                "pair_r": fmt_float(s.get("pair_r")),
                "pair_r_se": fmt_float(s.get("pair_r_se")),
                "verdict": verdict, "pair_label": plabel,
            }
            out.append(row)
    return out, meta


# ---------------------------------------------------------------------------
# Prototype rule engine: platform guard, exposure router, multiplier math
# ---------------------------------------------------------------------------
def round_money(value):
    return round(float(value) + 1e-12, 2)


def guard_ticket(platform, sport, legs, stake_usd, protected_picks=True,
                 auto_cashout_off=True):
    """Pre-bet platform checks. Returns list of veto codes; empty is clean."""
    errors = []
    if sport not in CORE_SPORTS:
        errors.append("VETO_NON_CORE_SPORT")
    if platform not in ("kalshi", "dabble"):
        errors.append("VETO_INVALID_PLATFORM")
    try:
        stake = float(stake_usd)
    except (TypeError, ValueError):
        stake = -1.0
    if not math.isfinite(stake) or stake <= 0 or abs(stake - round_money(stake)) > 1e-9:
        errors.append("VETO_INVALID_USD_STAKE")
    if not auto_cashout_off:
        errors.append("VETO_AUTO_CASHOUT_MUST_BE_OFF")
    if platform == "kalshi":
        if protected_picks is not True:
            errors.append("VETO_PROTECTED_PICKS_DISABLED")
        if not legs or len(legs) > 35:
            errors.append("VETO_KALSHI_LEG_COUNT")
        for leg in legs:
            if leg.get("side") == "yes" and leg.get("is_player_prop"):
                ticker = leg.get("product_code", leg.get("ticker", ""))
                if "*PROT" not in ticker:
                    errors.append("VETO_MISSING_PROT_SUFFIX")
    else:
        if len(legs) != DABBLE_LEGS:
            errors.append("VETO_DABBLE_NOT_16")
    per_game, per_player = collections.Counter(), set()
    for leg in legs:
        per_game[leg.get("game_id", "")] += 1
        if leg.get("player_id"):
            if leg["player_id"] in per_player:
                errors.append("VETO_DUPLICATE_PLAYER")
            per_player.add(leg["player_id"])
    if any(v > MAX_LEGS_PER_GAME for v in per_game.values()):
        errors.append("VETO_MAX_LEGS_PER_GAME")
    return errors


def route_exposure(primary, candidates, exposures, platform="kalshi"):
    """Same-rung player substitution on exposure cap; never drop rung."""
    cap = EXPOSURE_CAPS_USD[platform]["player"]
    player = primary["player_id"]
    stake = float(primary["stake_usd"])
    if exposures.get(player, 0.0) + stake <= cap + 1e-9:
        return {
            "action": "ACCEPT", "selected_player_id": player,
            "ladder_rung": primary["ladder_rung"], "rung_changed": False,
            "exposure_after_usd": round_money(exposures.get(player, 0.0) + stake),
        }
    valid_subs = []
    for cand in candidates:
        if cand["player_id"] == player:
            continue
        if cand["ladder_rung"] != primary["ladder_rung"]:
            continue
        if cand.get("side", "yes") != "yes" or not cand.get("valid", False):
            continue
        if abs(float(cand["stake_usd"]) - stake) > 1e-9:
            continue
        if exposures.get(cand["player_id"], 0.0) + stake > cap + 1e-9:
            continue
        valid_subs.append(cand)
    if not valid_subs:
        return {
            "action": "VETO_EXPOSURE_CAP_NO_SUBSTITUTE",
            "selected_player_id": None,
            "ladder_rung": primary["ladder_rung"],
            "rung_changed": False, "do_not_drop_rung": True,
            "exposure_after_usd": round_money(exposures.get(player, 0.0)),
        }
    best = sorted(valid_subs, key=lambda c: (-float(c["p_cal"]),
                                             c["player_id"]))[0]
    return {
        "action": "SUBSTITUTE_SAME_RUNG",
        "selected_player_id": best["player_id"],
        "ladder_rung": primary["ladder_rung"], "rung_changed": False,
        "substitute_for": player,
        "exposure_after_usd": round_money(
            exposures.get(best["player_id"], 0.0) + stake),
    }


def required_legs(target_multiple, avg_ask):
    if target_multiple <= 1 or not (0 < avg_ask < 1):
        raise ValueError("invalid multiplier inputs")
    return int(math.ceil(math.log(target_multiple) / math.log(1.0 / avg_ask)))


def net_payout_multiple(gross_multiple, fee_rate=0.07):
    """Assumed 7% fee on profit only: 1 + (G-1)*(1-f). Hypothetical."""
    return 1.0 + (gross_multiple - 1.0) * (1.0 - fee_rate)


def required_avg_ask(target_multiple, n_legs):
    if target_multiple <= 1 or n_legs <= 0:
        raise ValueError("invalid inputs")
    return target_multiple ** (-1.0 / n_legs)


def joint_hit_probability(probabilities, pair_R=None):
    """p_ind * exp(sum((R-1)*(1-p_i)*(1-p_j))); audit/worked-example only."""
    if not probabilities:
        return 1.0
    p_ind = math.prod(probabilities)
    if not pair_R:
        return p_ind
    exponent = 0.0
    for i, j, r_value in pair_R:
        qi = 1.0 - probabilities[i]
        qj = 1.0 - probabilities[j]
        exponent += (r_value - 1.0) * qi * qj
    return max(0.0, min(1.0, p_ind * math.exp(exponent)))


def build_multiplier_diagnostics():
    targets = (100, 250, 500, 1000)
    asks = (0.85, 0.90, 0.92, 0.95)
    required_at_price = {
        "%.2f" % a: {str(t): required_legs(t, a) for t in targets}
        for a in asks
    }
    max_gross_35 = {
        "%.2f" % a: round((1.0 / a) ** 35, 4) for a in asks
    }
    ask_ceiling_for_n = {}
    for n in (20, 25, 30, 35):
        ask_ceiling_for_n[str(n)] = {
            str(t): round(required_avg_ask(t, n), 6) for t in targets
        }
    examples = {}
    for name, mix in (
        ("kalshi_100x_mix", {"star": 20, "booster": 9, "breakout": 6}),
        ("kalshi_250x_mix", {"star": 18, "booster": 8, "breakout": 9}),
    ):
        prices = {"star": 0.92, "booster": 0.90, "breakout": 0.70}
        probs = {"star": 0.91, "booster": 0.89, "breakout": 0.68}
        gross = 1.0
        p_ind = 1.0
        n = 0
        for key in ("star", "booster", "breakout"):
            count = mix[key]
            gross *= (1.0 / prices[key]) ** count
            p_ind *= probs[key] ** count
            n += count
        examples[name] = {
            "legs": n, "mix": mix, "assumed_ask": prices,
            "assumed_true_p": probs, "gross_multiple": round(gross, 4),
            "net_multiple_fee_on_profit": round(
                net_payout_multiple(gross), 4),
            "joint_hit_independence": round(p_ind, 8),
            "expected_gross_return_per_$1": round(gross * p_ind, 6),
            "stake_usd": 5.0,
            "gross_payout_usd": round(5.0 * gross, 2),
            "net_profit_usd_fee_on_profit": round(
                5.0 * (net_payout_multiple(gross) - 1.0), 2),
        }
    p16 = [0.90] * 16
    dabble_examples = {
        "independent_p16": joint_hit_probability(p16),
        "three_opposed_R030": joint_hit_probability(
            p16, [(0, 1, 0.30), (2, 3, 0.30), (4, 5, 0.30)]),
        "three_same_direction_R160": joint_hit_probability(
            p16, [(0, 1, 1.60), (2, 3, 1.60), (4, 5, 1.60)]),
        "three_same_direction_R236": joint_hit_probability(
            p16, [(0, 1, 2.36), (2, 3, 2.36), (4, 5, 2.36)]),
        "stake_usd": 5.0,
    }
    return {
        "required_legs_by_avg_ask": required_at_price,
        "max_gross_multiple_at_35_legs": max_gross_35,
        "avg_ask_ceiling_for_n_legs": ask_ceiling_for_n,
        "worked_examples": examples,
        "dabble16_worked_examples": dabble_examples,
    }


def sport_efficiency_summary(rows, meta):
    out = {}
    for sport in CORE_SPORTS:
        sr = [r for r in rows if r["sport"] == sport and r["ask"] >= 0.90 - 1e-9]
        if not sr:
            out[sport] = {"rows": 0}
            continue
        ask = sum(r["ask"] for r in sr) / len(sr)
        hit = sum(r["hit"] for r in sr) / len(sr)
        rec = {
            "rows": len(sr), "mean_ask": round(ask, 6),
            "hit_rate": round(hit, 6), "calibration": round(hit - ask, 6),
            "required_legs": {str(t): required_legs(t, ask)
                              for t in (100, 250, 500, 1000)},
            "joint_hit_independence": {
                str(t): round(hit ** required_legs(t, ask), 8)
                for t in (100, 250, 500, 1000)},
        }
        out[sport] = rec
    return out


def clean_stats(values):
    clean = {}
    for key, value in values.items():
        if isinstance(value, float):
            clean[key] = None if math.isnan(value) else round(value, 6)
        else:
            clean[key] = value
    return clean


def audit(rows, data_audit, prior):
    ledger, meta = ledger_rows(rows, prior)
    variants = {}
    for item in meta:
        variants[item["variant_id"]] = {
            "rule_name": item["rule_name"], "sports": item["sports"],
            "kind": item["kind"], "archetype": item["archetype"],
            "threshold": item["threshold"],
            "sport_cumulative_index": item["sport_cumulative_index"],
            "global_cumulative_index": item["global_cumulative_index"],
            "verdict": item["verdict"], "pair_label": item["pair_label"],
            "by_split": {k: clean_stats(v)
                         for k, v in item["by_split"].items()},
        }
    new_count = len(meta)
    new_by_sport = collections.Counter(m["sports"] for m in meta)
    cumulative_by_sport = {
        s: prior["prior_sport_counts"][s] + new_by_sport.get(s, 0)
        for s in CORE_SPORTS
    }
    cumulative_global = prior["prior_global_cumulative"] + new_count
    return {
        "data_audit": data_audit,
        "prior_counts": prior,
        "variant_counts": {
            "prior_global_cumulative": prior["prior_global_cumulative"],
            "new_variants": new_count,
            "new_by_sport": dict(new_by_sport),
            "cumulative_global_index": cumulative_global,
            "prior_sport_counts": prior["prior_sport_counts"],
            "cumulative_sport_counts": cumulative_by_sport,
            "ledger_row_count": len(ledger),
            "bonferroni_z_global": round(
                NormalDist().inv_cdf(1 - 0.05 / cumulative_global), 3),
        },
        "verdict_counts": dict(collections.Counter(
            m["verdict"] for m in meta)),
        "variants": variants,
        "pair_labels": {
            m["variant_id"]: m["pair_label"] for m in meta
            if m["kind"] == "pair_diagnostic"
        },
        "multiplier_diagnostics": build_multiplier_diagnostics(),
        "sport_efficiency_summary": sport_efficiency_summary(rows, meta),
        "rule_constants": {
            "kalshi_ladder_min_prob": KALSHI_LADDER_MIN_PROB,
            "dabble_legs": DABBLE_LEGS,
            "max_legs_per_game": MAX_LEGS_PER_GAME,
            "exposure_caps_usd": EXPOSURE_CAPS_USD,
            "t_nominate": T_NOMINATE, "t_forward": T_FORWARD,
            "shadow_schema_fields": list(SHADOW_SCHEMA_FIELDS),
        },
    }


def main():
    path = locate_data()
    rows, data_audit = load_data(path)
    prior = prior_variant_counts()
    ledger, _ = ledger_rows(rows, prior)
    with open(HERE / "variant_ledger.csv", "w", newline="",
              encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=VARIANT_FIELDS,
                                lineterminator="\n")
        writer.writeheader()
        writer.writerows(ledger)
    summary = audit(rows, data_audit, prior)
    print(json.dumps(summary, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()

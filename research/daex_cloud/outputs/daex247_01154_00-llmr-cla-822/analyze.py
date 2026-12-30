"""CLA-822 wave 1154: source-status/timing/width and live-layer rules.

Research/spec only. No bets, orders, RFQs, database access, network calls,
production edits, secrets or remote pushes. All historical rows are local
pregame Kalshi 85-95c quotes from the verified public extract. Worked examples
are arithmetic illustrations, not observed fills.

This pass builds on CLA-777 (live and sharp-market integration of CLA-728),
without repeating its placed-ticket markup, NBA news/re-quote dependence, or
steam panels. The local extract has no live phase, live quote, sharp-book,
steam, injury-news snapshot or RFQ fill fields. It can test new things:
  * chronological source-status / quote-lead buckets (<=5m, 5-30m,
    30-120m, 120-360m, >360m) for calibration, Brier and net ask+fee ROI;
  * quote-width buckets (<=1.5c, 1.5-3c, >3c) for the CLA-777 width layer;
  * real-quote player dependence: same-team different-player, opponent,
    same-player different-stat, nested same-player same-stat, and a
    deterministic cross-game placebo, per sport separately;
  * deterministically built Dabble 16-leg proxy slips with and without the
    CLA-777 <=3c width filter, subject to exact 16, max 3/game, max 1/player;
  * CLA-728/777 markup arithmetic for 100x/250x/500x/1000x ladders and
    in-play share (the live layer blocks in-play; this is shadow accounting).

Strict sport isolation: all features, calibration, Brier, pair dependence and
slips stay inside one sport. To be explicit about missing variables:
  * live_share is 0 for every retained row (all quotes pregame, minutes > 0);
  * no in-play row exists, so the CLA-777 in-play tax is not re-estimated;
  * no per-leg sharp price, steam delta or book-read timestamp exists;
  * historical tickers carry no *PROT suffix; that is a payload guard only.

Predeclared rules:
  * L1: pregame only; in-play or unknown phase is BLOCK.
  * L2/L-G0: core-6 sport only; no NCAAB live tickets; YES player props need
    case-sensitive *PROT; live guard blocks player NO ceilings as in CLA-777.
  * L0: live book age <=60 s; local quote_minutes is a historical proxy only.
  * K-G2..G6: bid >=0.30, width <=8c, *PROT YES >=96c live floor, 80-99 band;
    local extract is 85-95c and cannot test the 96c floor.
  * L3/L4: steam is telemetry only; width >3c is MARKUP_WIDE telemetry and a
    tighter-book tie-break when mids are within 0.5c.
  * Ladder probability floors (shadow): 100x 0.90, 250x 0.90, 500x 0.91,
    1000x 0.92. One leg per player; one line/total per game; T-GAME <=3.
  * Dabble exactly 16 legs; max 3/game, max 1/player, max 2/team, max 2
    same-team stacks. Stakes USD <=2 decimals; auto cash-out locked OFF.
  * Exposure caps (shadow defaults, USD): Kalshi $50/player, $100/game,
    $250/slate; Dabble $25/player, $50/game, $100/slate. A capped safer rung
    switches player at the same rung; never drops to a tighter rung.
  * Historical nomination gate: train n>=100, games>=30, dates>=10;
    train hit-minus-mid >0 and clustered t_cal >=1.645; test and holdout
    calibration >0 and populated. Forward promotion bar is t >= 3.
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
WAVE = 1154
CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
SPLITS = (("train", "0000-00-00", "2026-09-30"),
          ("test", "2026-10-01", "2026-11-30"),
          ("holdout", "2026-12-01", "2026-12-26"))
FEE_RATE = 0.07
MIN_TRAIN_POSTED, MIN_TRAIN_GAMES, MIN_TRAIN_DATES = 100, 30, 10
T_NOMINATE, T_FORWARD = 1.645, 3.0
MIN_PAIR_POSTED, MIN_PAIR_GAMES, MIN_PAIR_DATES = 100, 20, 10
MAX_SPREAD = 0.08
MIN_BID = 0.30
PROT_YES_MIN_ASK = 0.96
LADDER_MIN_PROB = {100: 0.90, 250: 0.90, 500: 0.91, 1000: 0.92}
DABBLE_LEGS = 16
MAX_LEGS_PER_GAME = 3
MAX_PLAYER_LEGS = 1
MAX_TICKETS_PER_LEG = 2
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

SHADOW_SCHEMA_FIELDS = (
    "schema_version", "as_of_utc", "run_id", "slate_date", "sport", "platform",
    "ticket_id", "stake_dollars", "protected_picks_enabled",
    "auto_cashout_off", "live_share", "earliest_lead_min", "max_book_age_s",
    "commence_source", "espn_tier", "espn_snapshot_age_min", "steam_60",
    "mean_width_c", "flag_markup_wide", "fair_x", "pred_realized_x",
    "legs", "vetoes", "pair_classes", "max_legs_per_game",
    "exposure_checks", "action", "shadow_stake_usd", "pre_bet_checks",
    "postmortem",
)

VARIANT_FIELDS = [
    "global_cumulative_index", "sport_cumulative_index", "wave", "variant_id",
    "sports", "kind", "rule_name", "archetype", "threshold", "split", "posted",
    "games", "dates", "hit_rate", "mean_mid", "mean_ask", "mean_width",
    "calibration_hit_minus_mid", "brier_mid", "roi_ask_fee", "se_game",
    "se_date", "se_used", "t_cal", "t_roi", "pair_joint_misses",
    "pair_expected_misses", "pair_r", "pair_r_se", "pair_rho", "pair_rho_se",
    "verdict", "pair_label",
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


def timing_bucket(mins):
    if mins <= 5 + 1e-9:
        return "le5m"
    if mins <= 30 + 1e-9:
        return "5_30m"
    if mins <= 120 + 1e-9:
        return "30_120m"
    if mins <= 360 + 1e-9:
        return "120_360m"
    return "gt360m"


def width_bucket(width):
    if width <= 0.015 + 1e-9:
        return "le1p5c"
    if width <= 0.030 + 1e-9:
        return "1p5_3c"
    return "gt3c"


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
        "min_width": None, "max_width": None,
        "timing_bucket_counts": {}, "width_bucket_counts": {},
        "quote_minutes_min": None, "quote_minutes_max": None,
        "share_quote_le5m": None, "share_quote_le30m": None,
        "share_quote_ge60m": None,
        "live_phase_rows": 0, "steam_rows": 0, "sharp_quote_rows": 0,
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
        "missing_live_fields": [
            "live_phase", "commence_utc", "book_read_timestamp",
            "sharp_book_quote", "steam_60m_delta", "injury_snapshot",
            "rfq_fill_fair", "actual_ticket_payout",
        ],
        "all_rows_pregame": True,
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
                "mid": (bid + ask) / 2.0,
                "width": ask - bid,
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
            sa["timing_bucket_counts"] = dict(sorted(collections.Counter(
                timing_bucket(r["mins"]) for r in sr).items()))
            sa["width_bucket_counts"] = dict(sorted(collections.Counter(
                width_bucket(r["width"]) for r in sr).items()))
            sa["quote_minutes_min"] = round(min(r["mins"] for r in sr), 4)
            sa["quote_minutes_max"] = round(max(r["mins"] for r in sr), 4)
            sa["share_quote_le5m"] = round(
                sum(1 for r in sr if r["mins"] <= 5 + 1e-9) / len(sr), 6)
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


def empty_leg_stats():
    return {
        "posted": 0, "games": 0, "dates": 0, "hit_rate": None,
        "mean_mid": None, "mean_ask": None, "mean_width": None,
        "calibration": None, "brier_mid": None, "roi_ask_fee": None,
        "se_game": None, "se_date": None, "se_used": None, "t_cal": None,
        "t_roi": None,
    }


def leg_stats(rows):
    if not rows:
        return empty_leg_stats()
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
        "mean_width": mean_width, "calibration": cal, "brier_mid": brier,
        "roi_ask_fee": roi, "se_game": se_g, "se_date": se_d,
        "se_used": se, "t_cal": t_cal, "t_roi": t_roi,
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


def build_dabble16_slip(date_rows, max_width=None):
    pool = [r for r in date_rows
            if max_width is None or r["width"] <= max_width + 1e-9]
    pool = dedupe_dabble_exposure(pool)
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
        "mean_width": sum(r["width"] for r in selected) / len(selected),
        "legs": selected,
    }


def dabble_slips_for_sport(rows, max_width=None):
    by_date = collections.defaultdict(list)
    for r in rows:
        by_date[r["date"]].append(r)
    slips = []
    for date in sorted(by_date):
        slip = build_dabble16_slip(by_date[date], max_width=max_width)
        if slip is not None:
            slips.append(slip)
    return slips


def slip_stats(slips):
    if not slips:
        return {
            "posted": 0, "games": 0, "dates": 0, "hit_rate": None,
            "mean_mid": None, "mean_ask": None, "mean_width": None,
            "calibration": None, "brier_mid": None, "roi_ask_fee": None,
            "se_game": None, "se_date": None, "se_used": None, "t_cal": None,
            "t_roi": None,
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
        "mean_ask": None,
        "mean_width": sum(s["mean_width"] for s in slips) / len(slips),
        "calibration": cal, "brier_mid": brier, "roi_ask_fee": None,
        "se_game": None, "se_date": se, "se_used": se,
        "t_cal": cal / se if se and se > 1e-12 else None, "t_roi": None,
    }


# ---------------------------------------------------------------------------
# Real-quote player dependence tests
# ---------------------------------------------------------------------------
def is_player(r):
    return str(r["leg_type"]).startswith("player")


def primary_player_exposures(rows):
    """One safest quote per (game, player, stat_family, side)."""
    best = {}
    for r in rows:
        if not is_player(r):
            continue
        key = (r["game"], r["player"], r["stat_family"], r["side"])
        rank = (r["ask"], r["bid"], r["kalshi_ticker"], r["side"])
        cur = best.get(key)
        if cur is None or rank > cur[0]:
            best[key] = (rank, r)
    return [v[1] for v in best.values()]


def same_team_pairs(primary):
    pairs = []
    by_game = collections.defaultdict(list)
    for r in primary:
        if r["team"]:
            by_game[r["game"]].append(r)
    for game in sorted(by_game):
        rs = by_game[game]
        for i in range(len(rs)):
            a = rs[i]
            for j in range(i + 1, len(rs)):
                b = rs[j]
                if (a["side"] == b["side"] and a["team"] == b["team"]
                        and a["player"] != b["player"]):
                    pairs.append((a, b))
    return pairs


def opponent_pairs(primary):
    pairs = []
    by_game = collections.defaultdict(list)
    for r in primary:
        if r["team"]:
            by_game[r["game"]].append(r)
    for game in sorted(by_game):
        rs = by_game[game]
        for i in range(len(rs)):
            a = rs[i]
            for j in range(i + 1, len(rs)):
                b = rs[j]
                if (a["side"] == b["side"] and a["team"] != b["team"]
                        and a["player"] != b["player"]):
                    pairs.append((a, b))
    return pairs


def same_player_diff_stat_pairs(primary):
    pairs = []
    groups = collections.defaultdict(list)
    for r in primary:
        groups[(r["game"], r["player"], r["side"])].append(r)
    for key in sorted(groups):
        rs = groups[key]
        for i in range(len(rs)):
            a = rs[i]
            for j in range(i + 1, len(rs)):
                b = rs[j]
                if a["stat_family"] != b["stat_family"]:
                    pairs.append((a, b))
    return pairs


def same_player_nested_pairs(rows):
    pairs = []
    groups = collections.defaultdict(list)
    for r in rows:
        if not is_player(r):
            continue
        key = (r["game"], r["player"], r["stat_family"], r["side"])
        groups[key].append(r)
    for key in sorted(groups):
        rs = groups[key]
        for i in range(len(rs)):
            a = rs[i]
            for j in range(i + 1, len(rs)):
                b = rs[j]
                if (a["kalshi_ticker"], a["side"]) != (
                        b["kalshi_ticker"], b["side"]):
                    pairs.append((a, b))
    return pairs


def cross_game_player_pairs(primary):
    """Deterministic same-date, different-game, same-side control."""
    groups = collections.defaultdict(list)
    for r in primary:
        groups[(r["date"], r["side"])].append(r)
    pairs = []
    for key in sorted(groups):
        rs = sorted(groups[key],
                    key=lambda r: (r["game"], r["kalshi_ticker"], r["side"]))
        if len(rs) < 2:
            continue
        for i, a in enumerate(rs):
            for offset in range(1, len(rs)):
                b = rs[(i + offset) % len(rs)]
                if b["game"] != a["game"]:
                    pairs.append((a, b))
                    break
    return pairs


def empty_pair_stats():
    return {
        "posted": 0, "games": 0, "dates": 0, "hit_rate": None,
        "mean_mid": None, "mean_ask": None, "mean_width": None,
        "calibration": None, "brier_mid": None, "roi_ask_fee": None,
        "se_game": None, "se_date": None, "se_used": None, "t_cal": None,
        "t_roi": None, "joint_misses": None, "expected_misses": None,
        "pair_r": None, "pair_r_se": None, "pair_rho": None,
        "pair_rho_se": None,
    }


def pair_stats(pairs, cluster_field):
    if not pairs:
        return empty_pair_stats()
    num = 0.0
    den = 0.0
    obs = 0.0
    exp = 0.0
    joint = []
    prods = []
    by_cluster = collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    for a, b in pairs:
        r1 = a["hit"] - a["mid"]
        r2 = b["hit"] - b["mid"]
        v1 = a["mid"] * (1.0 - a["mid"])
        v2 = b["mid"] * (1.0 - b["mid"])
        d = math.sqrt(v1 * v2)
        num += r1 * r2
        den += d
        om = (1 - a["hit"]) * (1 - b["hit"])
        em = (1 - a["mid"]) * (1 - b["mid"])
        obs += om
        exp += em
        joint.append(a["hit"] * b["hit"])
        prods.append(a["mid"] * b["mid"])
        c = a[cluster_field]
        # [num, den, obs, exp]
        by_cluster[c][0] += r1 * r2
        by_cluster[c][1] += d
        by_cluster[c][2] += om
        by_cluster[c][3] += em
    rho = num / den if den > 0 else None
    r_value = obs / exp if exp > 0 else None
    g = len(by_cluster)
    rho_se = None
    r_se = None
    if g > 1 and den > 0 and rho is not None:
        score = [(n - rho * d) / den for n, d, o, e in by_cluster.values()]
        rho_se = math.sqrt(g / (g - 1.0) * sum(x * x for x in score))
    if g > 1 and exp > 0 and r_value is not None:
        score = [(o - r_value * e) / exp for n, d, o, e in by_cluster.values()]
        r_se = math.sqrt(g / (g - 1.0) * sum(x * x for x in score))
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
        "mean_width": (sum(a["width"] + b["width"] for a, b in pairs)
                       / (2.0 * len(pairs))),
        "calibration": hit - mean_p, "brier_mid": brier, "roi_ask_fee": None,
        "se_game": se if cluster_field == "game" else None,
        "se_date": se if cluster_field == "date" else None,
        "se_used": se,
        "t_cal": (hit - mean_p) / se if se and se > 1e-12 else None,
        "t_roi": None, "joint_misses": obs, "expected_misses": exp,
        "pair_r": r_value, "pair_r_se": r_se, "pair_rho": rho,
        "pair_rho_se": rho_se,
    }


def pair_label(pooled, cls):
    if pooled["posted"] < MIN_PAIR_POSTED:
        return "UNTESTABLE (pairs < %d)" % MIN_PAIR_POSTED
    if (pooled["games"] < MIN_PAIR_GAMES
            or pooled["dates"] < MIN_PAIR_DATES):
        return "UNTESTABLE (games/dates below floor)"
    rho = pooled["pair_rho"]
    rse = pooled["pair_rho_se"]
    if rho is None:
        return "UNTESTABLE (zero variance)"
    z = abs(rho) / rse if rse and rse > 1e-12 else None
    if cls == "same_team_diff_player_same_side":
        if pooled["games"] >= 40 and abs(rho) <= 0.03:
            return "K-F4 CONSISTENT (rho within +/-0.03)"
        if z is not None and z >= T_NOMINATE:
            return "K-F1/F4 DEPENDENCE REVIEW"
        return "INCONCLUSIVE"
    if cls == "opponent_diff_player_same_side":
        if abs(rho) <= 0.03:
            return "OPPONENT NEAR INDEPENDENT"
        if z is not None and z >= T_NOMINATE:
            return "OPPONENT DEPENDENCE REVIEW"
        return "INCONCLUSIVE"
    if cls == "same_player_diff_stat_same_side":
        if rho >= 0.08 and z is not None and z >= T_NOMINATE:
            return "SAME-PLAYER DEPENDENCE (supports K-F1)"
        return "WEAK / INCONCLUSIVE"
    if cls == "same_player_nested_same_stat_same_side":
        if rho >= 0.30 and z is not None and z >= T_NOMINATE:
            return "NESTED-LINE DEPENDENCE (supports K-F1)"
        return "WEAK / INCONCLUSIVE"
    if cls == "cross_game_player_same_side":
        if abs(rho) <= 0.05:
            return "PLACEBO NEAR ZERO"
        if z is not None and z >= T_NOMINATE:
            return "PLACEBO DEPENDENCE REVIEW"
        return "INCONCLUSIVE"
    return "DIAGNOSTIC"


# ---------------------------------------------------------------------------
# Variant construction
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
    }


def rule_specs():
    specs = []
    timing_preds = {
        "lead_le5m": lambda r: timing_bucket(r["mins"]) == "le5m",
        "lead_5_30m": lambda r: timing_bucket(r["mins"]) == "5_30m",
        "lead_30_120m": lambda r: timing_bucket(r["mins"]) == "30_120m",
        "lead_120_360m": lambda r: timing_bucket(r["mins"]) == "120_360m",
        "lead_gt360m": lambda r: timing_bucket(r["mins"]) == "gt360m",
    }
    width_preds = {
        "width_le1p5c": lambda r: width_bucket(r["width"]) == "le1p5c",
        "width_1p5_3c": lambda r: width_bucket(r["width"]) == "1p5_3c",
        "width_gt3c": lambda r: width_bucket(r["width"]) == "gt3c",
    }
    for sport in CORE_SPORTS:
        for rule, fn in timing_preds.items():
            specs.append({
                "sport": sport,
                "rule_name": "cla822_%s_%s" % (sport.lower(), rule),
                "kind": "timing_rule", "archetype": "source_status_lead",
                "threshold": rule, "evaluator": "leg", "fn": fn,
            })
        for rule, fn in width_preds.items():
            specs.append({
                "sport": sport,
                "rule_name": "cla822_%s_%s" % (sport.lower(), rule),
                "kind": "width_rule", "archetype": "quote_width",
                "threshold": rule, "evaluator": "leg", "fn": fn,
            })
        specs.append({
            "sport": sport,
            "rule_name": "cla822_%s_all_pregame" % sport.lower(),
            "kind": "comparator", "archetype": "all_pregame_comparator",
            "threshold": "all retained pregame rows", "evaluator": "leg",
            "fn": lambda r: True,
        })
    return specs


def build_variant_specs(rows):
    by_sport = {s: [r for r in rows if r["sport"] == s] for s in CORE_SPORTS}
    specs = []
    for spec in rule_specs():
        specs.append({
            "sport": spec["sport"], "rule_name": spec["rule_name"],
            "kind": spec["kind"], "archetype": spec["archetype"],
            "threshold": spec["threshold"], "evaluator": "leg",
            "rows": [r for r in by_sport[spec["sport"]] if spec["fn"](r)],
        })
    # Two Dabble-16 proxy constructions per sport.
    for sport in CORE_SPORTS:
        sr = by_sport[sport]
        for tag, max_width in (("full", None), ("width_le3c", 0.030)):
            slips = dabble_slips_for_sport(sr, max_width=max_width)
            specs.append({
                "sport": sport,
                "rule_name": "cla822_%s_dabble16_%s"
                             % (sport.lower(), tag),
                "kind": "slip_proxy", "archetype": "dabble16_" + tag,
                "threshold": ("exactly 16; top-mid; max3/game; max1/player"
                              + ("" if max_width is None
                                 else "; width<=3c")),
                "evaluator": "slip", "slips": slips,
            })
    # Real-quote player dependence diagnostics.
    for sport in CORE_SPORTS:
        sr = by_sport[sport]
        primary = primary_player_exposures(sr)
        if not primary:
            continue
        classes = (
            ("same_team_diff_player_same_side", "game",
             same_team_pairs(primary)),
            ("opponent_diff_player_same_side", "game",
             opponent_pairs(primary)),
            ("same_player_diff_stat_same_side", "game",
             same_player_diff_stat_pairs(primary)),
            ("same_player_nested_same_stat_same_side", "game",
             same_player_nested_pairs(sr)),
            ("cross_game_player_same_side", "date",
             cross_game_player_pairs(primary)),
        )
        for cls, cluster, pairs in classes:
            if not pairs:
                continue
            specs.append({
                "sport": sport,
                "rule_name": "cla822_%s_pair_%s" % (sport.lower(), cls),
                "kind": "pair_diagnostic", "archetype": cls,
                "threshold": "%s; player props 85-95c" % cls,
                "evaluator": "pair", "pairs": pairs, "cluster": cluster,
                "cls": cls,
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
    pooled = None
    if spec["evaluator"] == "leg":
        verdict = leg_verdict(by_split, spec["kind"])
        plabel = ""
    elif spec["evaluator"] == "slip":
        verdict = "diagnostic only"
        plabel = ""
    else:
        pooled = pair_stats(spec["pairs"], spec["cluster"])
        verdict = "diagnostic only"
        plabel = pair_label(pooled, spec["cls"])
    return by_split, pooled, verdict, plabel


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
    out, meta = [], []
    for spec in specs:
        global_idx += 1
        sport = spec["sport"]
        sport_idx[sport] += 1
        by_split, pooled, verdict, plabel = evaluate_variant(spec)
        item = {
            "variant_id": "V%d" % global_idx,
            "global_cumulative_index": global_idx,
            "sport_cumulative_index": sport_idx[sport],
            "sports": sport, "kind": spec["kind"],
            "rule_name": spec["rule_name"],
            "archetype": spec["archetype"],
            "threshold": spec["threshold"], "verdict": verdict,
            "pair_label": plabel, "pooled_pair": pooled,
            "by_split": by_split,
        }
        meta.append(item)
        for split, _, _ in SPLITS:
            s = by_split[split]
            out.append({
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
                "mean_width": fmt_float(s["mean_width"]),
                "calibration_hit_minus_mid": fmt_float(s["calibration"]),
                "brier_mid": fmt_float(s["brier_mid"]),
                "roi_ask_fee": fmt_float(s["roi_ask_fee"]),
                "se_game": fmt_float(s["se_game"]),
                "se_date": fmt_float(s["se_date"]),
                "se_used": fmt_float(s["se_used"]),
                "t_cal": fmt_float(s["t_cal"]),
                "t_roi": fmt_float(s["t_roi"]),
                "pair_joint_misses": (
                    s.get("joint_misses")
                    if s.get("joint_misses") is not None else ""),
                "pair_expected_misses": (
                    fmt_float(s.get("expected_misses"))
                    if s.get("expected_misses") is not None else ""),
                "pair_r": fmt_float(s.get("pair_r")),
                "pair_r_se": fmt_float(s.get("pair_r_se")),
                "pair_rho": fmt_float(s.get("pair_rho")),
                "pair_rho_se": fmt_float(s.get("pair_rho_se")),
                "verdict": verdict, "pair_label": plabel,
            })
    return out, meta


# ---------------------------------------------------------------------------
# Platform guards, exposure router and CLA-728/777 markup arithmetic
# ---------------------------------------------------------------------------
def round_money(value):
    return round(float(value) + 1e-12, 2)


def guard_ticket(platform, sport, legs, stake_usd, protected_picks=True,
                 auto_cashout_off=True, live_phase=False):
    errors = []
    if sport not in CORE_SPORTS:
        errors.append("VETO_NON_CORE_SPORT")
    if sport == "NCAAB":
        errors.append("VETO_NCAAB_LIVE")
    if platform not in ("kalshi", "dabble"):
        errors.append("VETO_INVALID_PLATFORM")
    try:
        stake = float(stake_usd)
    except (TypeError, ValueError):
        stake = -1.0
    if (not math.isfinite(stake) or stake <= 0
            or abs(stake - round_money(stake)) > 1e-9):
        errors.append("VETO_INVALID_USD_STAKE")
    if not auto_cashout_off:
        errors.append("VETO_AUTO_CASHOUT_MUST_BE_OFF")
    if live_phase:
        errors.append("VETO_LIVE_PHASE_L1")
    if platform == "kalshi":
        if protected_picks is not True:
            errors.append("VETO_PROTECTED_PICKS_DISABLED")
        if not legs or len(legs) > 35:
            errors.append("VETO_KALSHI_LEG_COUNT")
    else:
        if len(legs) != DABBLE_LEGS:
            errors.append("VETO_DABBLE_NOT_16")
    for leg in legs:
        bid = float(leg.get("bid", 0.0))
        ask = float(leg.get("ask", 0.0))
        width = ask - bid
        if bid < MIN_BID - 1e-9:
            errors.append("VETO_BID_BELOW_0_30")
        if width > MAX_SPREAD + 1e-9:
            errors.append("VETO_WIDTH_ABOVE_8C")
        if ask < 0.80 - 1e-9 or ask > 0.99 + 1e-9:
            errors.append("VETO_PRICE_OUTSIDE_80_99")
        if leg.get("is_player_prop") and leg.get("side") == "no":
            errors.append("VETO_PLAYER_NO_CEILING_LIVE")
        if leg.get("side") == "yes" and leg.get("is_player_prop"):
            ticker = leg.get("product_code", leg.get("ticker", ""))
            if "*PROT" not in ticker:
                errors.append("VETO_MISSING_PROT_SUFFIX")
            if ask < PROT_YES_MIN_ASK - 1e-9:
                errors.append("VETO_PROT_FLOOR_BELOW_96C")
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
    cap = EXPOSURE_CAPS_USD[platform]["player"]
    player = primary["player_id"]
    stake = float(primary["stake_usd"])
    if exposures.get(player, 0.0) + stake <= cap + 1e-9:
        return {
            "action": "ACCEPT", "selected_player_id": player,
            "ladder_rung": primary["ladder_rung"], "rung_changed": False,
            "exposure_after_usd": round_money(
                exposures.get(player, 0.0) + stake),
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
    best = sorted(valid_subs,
                  key=lambda c: (-float(c["p_cal"]), c["player_id"]))[0]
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
    return int(math.ceil(math.log(target_multiple)
                         / math.log(1.0 / avg_ask)))


def required_avg_ask(target_multiple, n_legs):
    if target_multiple <= 1 or n_legs <= 0:
        raise ValueError("invalid inputs")
    return target_multiple ** (-1.0 / n_legs)


def net_payout_multiple(gross_multiple, fee_rate=0.07):
    return 1.0 + (gross_multiple - 1.0) * (1.0 - fee_rate)


def cla728_excess_markup(fair_multiple, n_legs, live_share=0.0):
    if fair_multiple <= 0 or n_legs < 0:
        raise ValueError("invalid markup inputs")
    return (-0.1088 + 0.0039 * n_legs
            + 0.0757 * math.log(fair_multiple) + 0.818 * live_share)


def cla777_realized_multiple(fair_multiple, n_legs, live_share=0.0):
    excess = cla728_excess_markup(fair_multiple, n_legs, live_share)
    return math.exp(math.log(fair_multiple) - excess)


def joint_hit_probability(probabilities, pair_R=None):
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
    max_gross_35 = {"%.2f" % a: round((1.0 / a) ** 35, 4)
                    for a in asks}
    ask_ceiling_for_n = {}
    for n in (20, 25, 30, 35):
        ask_ceiling_for_n[str(n)] = {
            str(t): round(required_avg_ask(t, n), 6) for t in targets
        }
    examples = {}
    for name, mix in (
        ("live_ticket_30leg_85c", {"all": 30}),
        ("kalshi_100x_mix", {"star": 20, "booster": 9, "breakout": 6}),
        ("kalshi_250x_mix", {"star": 18, "booster": 8, "breakout": 9}),
    ):
        if name == "live_ticket_30leg_85c":
            ask = 0.85
            n = mix["all"]
            gross = (1.0 / ask) ** n
            p_ask = ask ** n
            stake = 2.50
        else:
            prices = {"star": 0.92, "booster": 0.90, "breakout": 0.70}
            probs = {"star": 0.91, "booster": 0.89, "breakout": 0.68}
            gross = 1.0
            p_ask = 1.0
            n = 0
            for key in ("star", "booster", "breakout"):
                count = mix[key]
                gross *= (1.0 / prices[key]) ** count
                p_ask *= probs[key] ** count
                n += count
            stake = 5.0
        realized = {}
        for share in (0.0, 0.5, 1.0):
            rm = cla777_realized_multiple(gross, n, share)
            realized["%.1f" % share] = {
                "realized_multiple": round(rm, 4),
                "expected_return_usd": round(
                    stake * p_ask * rm, 4),
            }
        examples[name] = {
            "legs": n, "mix": mix, "gross_multiple": round(gross, 4),
            "net_multiple_fee_on_profit": round(
                net_payout_multiple(gross), 4),
            "p_at_assumed_ask_or_p": round(p_ask, 8),
            "stake_usd": stake,
            "gross_payout_usd": round(stake * gross, 2),
            "realized_by_live_share": realized,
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
        "markup_model": {
            "excess_formula": ("-0.1088 + 0.0039*n + 0.0757*ln(fair)"
                               " + 0.818*live_share"),
            "source": "CLA-728 fit as reported in CLA-777; in-sample shadow",
        },
        "worked_examples": examples,
        "dabble16_worked_examples": dabble_examples,
    }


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
            "pooled_pair": clean_stats(item["pooled_pair"])
            if item["pooled_pair"] else None,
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
        "rule_constants": {
            "ladder_min_prob": LADDER_MIN_PROB,
            "prot_yes_min_ask": PROT_YES_MIN_ASK,
            "max_spread": MAX_SPREAD,
            "min_bid": MIN_BID,
            "dabble_legs": DABBLE_LEGS,
            "max_legs_per_game": MAX_LEGS_PER_GAME,
            "max_tickets_per_leg": MAX_TICKETS_PER_LEG,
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

"""daexretry1_00-cla-823: CLA-823 leg-selection rules for protected combos / Dabble16.

Research and shadow prototype only. This follows CLA-771 (live/sharp-market
integration pass 3) with new multi-sport, strict-isolation tests on the
checksum-verified public Kalshi 85-95c leg ledger (50,022 rows). The named
derived settled-ticket exports are absent in this bundle, so actual
settled-ticket rows, *PROT markers, order clocks, injury/news timestamps,
sharp-book polls and RFQ quotes cannot be reread. No protected database,
SQLite/WAL/SHM file, live model, recorder, secret or port 8787 is accessed.

Strict sport isolation: verify full-file SHA-256 first; discard every
non-NCAAB/NBA/NFL/NHL/NCAAF/MLB row before any feature; process each present
sport separately with its own ticker regex, split counts, variants, ladder
supply, synthetic exact-16 Dabble selector and audits. No feature, model,
calibration, ranking or backtest pools sports. MLB is absent.

Predeclared quote-only leg-selection proxy variants per present sport (7):
1. protected_floor_proxy_yes_ge93: YES player prop, ask >= 0.93 (proxy for
   *PROT star floor; *PROT unavailable and source asks cap at .95).
2. right_tail_breakout_proxy_yes_89_93: YES player prop, 0.89 <= ask < 0.93
   (adjacent high-price breakout band).
3. independent_tail_game_booster_ge93: game Spread or Total, ask >= 0.93
   (tail-total/spread booster proxy; one-per-game cap applies in synthesis).
4. timing_window_10_to_360m: 10 < quote_minutes <= 360 (CLAUDE-771 L4
   placement-window proxy, pregame only).
5. tight_quote_le5c: bid > 0 and ask-bid <= 0.05 (L1/L2 tight-book proxy).
6. veto_early_gt360m: quote_minutes > 360 (L4 early-placement veto proxy).
7. dabble16_exact16_unit_capped: deterministic top-ask exact-16 selector per
   sport/date, max 1 per player, max 3 per game and max 1 per game-line unit;
   dates with <16 feasible legs are skipped. Synthetic, not actual slips.

Also computes quote-only ladder supply per sport/split/date under a one-leg
per game-line-unit cap and ask floors .85/.90: maximum posted gross multiple,
and counts of dates able to support 10x/25x/50x/100x/250x/500x/1000x rungs.
No ticket is placed; all payouts are synthetic/approximate.

Splits: train<=2026-09-30, test 2026-10-01..2026-11-30, holdout
2026-12-01..2026-12-26. Entry=ask; fee 0.07*P*(1-P); profit=outcome-ask-fee.
Every tested variant and all-split metrics are written to variant_ledger.csv.
"""

from __future__ import annotations

import collections
import csv
import gzip
import hashlib
import json
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
MAIN_CHECKOUT = "/home/node/Projects/daex-cloud-bundles"

FULL_DATASET_FILENAME = "kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz"
FULL_DATASET_SHA256 = (
    "1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28"
)
CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
TICKER_PATTERNS = {
    "NBA": r"^KXNBA(GAME|SPREAD|TOTAL|PASSYDS|REC|RSHYDS|PTS|3PT|AST|REB)-",
    "NFL": r"^KXNFL(GAME|SPREAD|TOTAL|PASSYDS|REC|RSHYDS|PTS|3PT|AST|REB)-",
    "NHL": r"^KXNHL(GAME|SPREAD|TOTAL|PASSYDS|REC|RSHYDS|PTS|3PT|AST|REB)-",
    "NCAAB": r"^KXNCAAMB(GAME|SPREAD|TOTAL|PASSYDS|REC|RSHYDS|PTS|3PT|AST|REB)-",
    "NCAAF": r"^KXNCAAF(GAME|SPREAD|TOTAL|PASSYDS|REC|RSHYDS|PTS|3PT|AST|REB)-",
    "MLB": r"^KXMLB(GAME|SPREAD|TOTAL|PASSYDS|REC|RSHYDS|PTS|3PT|AST|REB)-",
}
TICKER_RE = {s: re.compile(p) for s, p in TICKER_PATTERNS.items()}
REQUIRED_COLUMNS = [
    "date", "sport", "game", "player", "team", "stat_family", "leg_type",
    "kalshi_ticker", "side", "bid", "ask", "quote_minutes_before_start",
    "outcome_hit",
]
MAX_DATE = "2026-12-26"
SPLITS = ("train", "test", "holdout")
FEE_RATE = 0.07
ASK_MIN = 0.85
ASK_MAX = 0.95
PLAYER_TOKENS = {"PTS", "3PT", "AST", "REB", "PASSYDS", "REC", "RSHYDS"}
DABBLE_SLIP_SIZE = 16
DABBLE_MAX_PER_GAME = 3
DABBLE_MAX_PER_PLAYER = 1
DABBLE_MAX_PER_UNIT = 1
LADDER_FLOORS = (0.85, 0.90)
LADDER_RUNGS = (10, 25, 50, 100, 250, 500, 1000)
LEDGER_PATH = os.path.join(HERE, "variant_ledger.csv")

VARIANT_SPECS = (
    {
        "key": "protected_floor_proxy_yes_ge93",
        "family": "protected_floor_proxy",
        "rule": (
            "YES player prop, ask >= 0.93 (proxy for *PROT star floor; "
            "*PROT marker unavailable, asks capped at .95)"
        ),
    },
    {
        "key": "right_tail_breakout_proxy_yes_89_93",
        "family": "right_tail_breakout_proxy",
        "rule": "YES player prop, 0.89 <= ask < 0.93",
    },
    {
        "key": "independent_tail_game_booster_ge93",
        "family": "independent_game_booster",
        "rule": "game Spread or Total, ask >= 0.93",
    },
    {
        "key": "timing_window_10_to_360m",
        "family": "l4_placement_window",
        "rule": "10 < quote_minutes_before_start <= 360",
    },
    {
        "key": "tight_quote_le5c",
        "family": "l1_l2_tight_book",
        "rule": "bid > 0 and ask - bid <= 0.05",
    },
    {
        "key": "veto_early_gt360m",
        "family": "l4_early_veto",
        "rule": "quote_minutes_before_start > 360",
    },
    {
        "key": "dabble16_exact16_unit_capped",
        "family": "dabble16_synthetic",
        "rule": (
            "per sport/date exactly 16 selected legs: ask descending, max 1 "
            "per player, max 3 per game, max 1 per game-line unit; <16 skipped"
        ),
    },
)

DERIVED_INPUT_CHECKS = (
    "research/claude_architect/reports/"
    "cla-771_live_and_sharp_market_integration_follow_through_on_report_c.md",
    "research/claude_handoff/real_tickets_export.csv",
    "research/claude_handoff/real_ticket_legs_export.csv",
    "data/real_kalshi_combos.jsonl",
    "data/real_bets",
    "research/loss_autopsy/legs_all.jsonl",
)

METRIC_FIELDS = [
    "n", "n_games", "n_dates", "n_yes_props", "n_no_props", "n_game",
    "mean_ask", "mean_bid", "mean_mid", "mean_fee", "mean_spread",
    "mean_quote_minutes", "hit_rate", "mean_profit", "calib_residual_pp",
    "brier_ask", "hit_to_ask_ratio", "game_cluster_se", "date_cluster_se",
    "reported_se", "naive_se", "ci_low", "ci_high", "t_stat", "total_profit",
]
METADATA_FIELDS = [
    "sport", "variant_id", "variant_key", "variant_family",
    "rule_definition", "is_synthetic_dabble_proxy", "verdict",
]
LEDGER_FIELDS = list(METADATA_FIELDS)
for _sp in SPLITS:
    for _f in METRIC_FIELDS:
        LEDGER_FIELDS.append(f"{_sp}_{_f}")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def locate_full_dataset():
    roots = [os.getcwd(), PROJECT_ROOT, MAIN_CHECKOUT]
    seen = set()
    checked = []

    def check(candidates):
        for path in candidates:
            norm = os.path.abspath(path)
            if norm in seen:
                continue
            seen.add(norm)
            if os.path.isfile(norm):
                digest = sha256_file(norm)
                checked.append({"path": norm, "sha256": digest})
                if digest == FULL_DATASET_SHA256:
                    return norm, digest
        return None, None

    direct = []
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        direct.append(os.path.join(root, "inbox", FULL_DATASET_FILENAME))
        direct.append(
            os.path.join(root, "data", "kalshi_legs", FULL_DATASET_FILENAME)
        )
        out_dir = os.path.join(root, "outputs")
        if os.path.isdir(out_dir):
            for name in sorted(os.listdir(out_dir)):
                direct.append(
                    os.path.join(out_dir, name, "data", FULL_DATASET_FILENAME)
                )
                direct.append(os.path.join(out_dir, name, FULL_DATASET_FILENAME))
    found = check(direct)
    if found[0]:
        return found[0], found[1], checked
    walked = []
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [
                d for d in dirnames if d not in (".git", "__pycache__")
            ]
            if FULL_DATASET_FILENAME in filenames:
                walked.append(os.path.join(dirpath, FULL_DATASET_FILENAME))
    found = check(walked)
    return found[0], found[1], checked


def assign_split(date_str):
    if date_str <= "2026-09-30":
        return "train"
    if "2026-10-01" <= date_str <= "2026-11-30":
        return "test"
    if "2026-12-01" <= date_str <= "2026-12-26":
        return "holdout"
    return None


def _mean(values):
    return sum(values) / len(values) if values else None


def cluster_robust_se(values, clusters):
    n = len(values)
    if n == 0:
        return None
    groups = collections.defaultdict(list)
    for v, c in zip(values, clusters):
        groups[c].append(v)
    g = len(groups)
    if g <= 1:
        return None
    mean = sum(values) / n
    sum_sq = sum(
        (sum(vals) - len(vals) * mean) ** 2 for vals in groups.values()
    )
    var = (g / (g - 1.0)) * sum_sq / (n * n)
    return math.sqrt(max(0.0, var))


def naive_se(values):
    n = len(values)
    if n <= 1:
        return None
    mean = sum(values) / n
    var = sum((v - mean) ** 2 for v in values) / (n - 1.0)
    return math.sqrt(max(0.0, var / n))


def _game_key(row):
    return row["date"] + "|" + row["sport"] + "|" + row["game"]


def _unit_key(row):
    # Approximate game-line unit: series/token + game + player if player prop.
    if row["is_player"]:
        return row["date"] + "|" + row["sport"] + "|" + row["game"] + "|" + row["ticker_token"] + "|" + (row["player"] or row["team"])
    return row["date"] + "|" + row["sport"] + "|" + row["game"] + "|" + row["ticker_token"]


def duplicate_exposure(rows):
    if not rows:
        return {
            "n": 0, "n_games": 0, "n_dates": 0, "duplicate_tickers": 0,
            "games_with_multi_legs": 0, "max_legs_per_game": 0,
            "multi_leg_row_share": 0.0, "same_game_both_sides": 0,
        }
    tickers = collections.Counter(r["kalshi_ticker"] for r in rows)
    games = collections.defaultdict(list)
    for r in rows:
        games[_game_key(r)].append(r)
    multi = [k for k, v in games.items() if len(v) > 1]
    multi_rows = sum(len(games[k]) for k in multi)
    both = sum(
        1 for v in games.values() if len({x["side"] for x in v}) > 1
    )
    return {
        "n": len(rows),
        "n_games": len(games),
        "n_dates": len({r["date"] for r in rows}),
        "duplicate_tickers": sum(c - 1 for c in tickers.values() if c > 1),
        "games_with_multi_legs": len(multi),
        "max_legs_per_game": max(len(v) for v in games.values()),
        "multi_leg_row_share": multi_rows / len(rows),
        "same_game_both_sides": both,
    }


def parse_sport_rows(raw_sport_rows, sport):
    rows = []
    disc = collections.Counter()
    mismatch_prefixes = collections.Counter()
    ticker_tokens = collections.Counter()
    ticker_valid = 0
    for idx, r in enumerate(raw_sport_rows):
        ticker = str(r.get("kalshi_ticker", "")).strip().upper()
        m = TICKER_RE[sport].match(ticker)
        if not m:
            disc["ticker_mismatch"] += 1
            mismatch_prefixes[ticker.split("-", 1)[0]] += 1
            continue
        ticker_valid += 1
        token = m.group(1)
        ticker_tokens[token] += 1
        date_str = str(r.get("date", "")).strip()
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", date_str):
            disc["bad_date"] += 1
            continue
        if date_str > MAX_DATE:
            disc["date_after_2026_12_26"] += 1
            continue
        split = assign_split(date_str)
        if split is None:
            disc["outside_split_windows"] += 1
            continue
        if str(r.get("sport", "")).strip().upper() != sport:
            disc["wrong_sport"] += 1
            continue
        try:
            ask = float(r["ask"])
            bid = float(r["bid"])
            minutes = float(r["quote_minutes_before_start"])
            outcome_hit = int(float(r["outcome_hit"]))
        except (TypeError, ValueError):
            disc["invalid_numeric"] += 1
            continue
        if ask < ASK_MIN - 1e-9 or ask > ASK_MAX + 1e-9:
            disc["ask_outside_0.85_0.95"] += 1
            continue
        if outcome_hit not in (0, 1) or bid < 0 or bid > 1 or minutes < 0:
            disc["invalid_value"] += 1
            continue
        side = str(r.get("side", "")).strip().lower()
        if side not in ("yes", "no"):
            disc["invalid_side"] += 1
            continue
        leg_type = str(r.get("leg_type", "")).strip()
        player = str(r.get("player", "")).strip()
        team = str(r.get("team", "")).strip().upper()
        stat_family = str(r.get("stat_family", "")).strip()
        is_player = int(
            leg_type.startswith("player") or bool(player)
            or token in PLAYER_TOKENS
        )
        fee = FEE_RATE * ask * (1.0 - ask)
        mid = (bid + ask) / 2.0
        row = {
            "date": date_str, "sport": sport,
            "game": str(r.get("game", "")),
            "player": player, "team": team,
            "stat_family": stat_family, "leg_type": leg_type,
            "kalshi_ticker": ticker, "ticker_token": token,
            "side": side, "is_player": is_player,
            "is_yes_prop": int(is_player and side == "yes"),
            "is_no_prop": int(is_player and side == "no"),
            "is_game": int(not is_player),
            "bid": bid, "ask": ask, "mid": mid, "fee": fee,
            "spread": ask - bid, "quote_minutes": minutes,
            "outcome_hit": outcome_hit,
            "profit": outcome_hit - ask - fee,
            "split": split, "_order": idx,
        }
        rows.append(row)
    rows.sort(key=lambda x: (
        x["date"], x["sport"], x["game"], x["kalshi_ticker"],
        x["side"], x["ask"], x["_order"],
    ))
    by_split = collections.Counter(r["split"] for r in rows)
    meta = {
        "raw_sport_rows": len(raw_sport_rows),
        "ticker_checked_rows": len(raw_sport_rows),
        "ticker_valid_rows": ticker_valid,
        "ticker_mismatch_count": disc.get("ticker_mismatch", 0),
        "ticker_mismatch_prefixes": dict(sorted(mismatch_prefixes.items())),
        "ticker_tokens": dict(sorted(ticker_tokens.items())),
        "parsed_used_rows": len(rows),
        "discarded_total": len(raw_sport_rows) - len(rows),
        "discarded_counts": dict(sorted(disc.items())),
        "rows_by_split": {sp: by_split.get(sp, 0) for sp in SPLITS},
        "min_used_date": min((r["date"] for r in rows), default=None),
        "max_used_date": max((r["date"] for r in rows), default=None),
        "ticker_regex": TICKER_PATTERNS[sport],
    }
    return rows, meta


def evaluate_selection(selected):
    n = len(selected)
    if n == 0:
        empty = {f: None for f in METRIC_FIELDS}
        empty.update({
            "n": 0, "n_games": 0, "n_dates": 0, "n_yes_props": 0,
            "n_no_props": 0, "n_game": 0, "total_profit": 0.0,
        })
        return empty
    profits = [r["profit"] for r in selected]
    games = [_game_key(r) for r in selected]
    dates = [r["date"] for r in selected]
    game_se = cluster_robust_se(profits, games)
    date_se = cluster_robust_se(profits, dates)
    avail = [s for s in (game_se, date_se) if s is not None]
    rep = max(avail) if avail else None
    mp = sum(profits) / n
    ask = _mean([r["ask"] for r in selected])
    hit = _mean([r["outcome_hit"] for r in selected])
    return {
        "n": n, "n_games": len(set(games)), "n_dates": len(set(dates)),
        "n_yes_props": sum(r["is_yes_prop"] for r in selected),
        "n_no_props": sum(r["is_no_prop"] for r in selected),
        "n_game": sum(r["is_game"] for r in selected),
        "mean_ask": ask, "mean_bid": _mean([r["bid"] for r in selected]),
        "mean_mid": _mean([r["mid"] for r in selected]),
        "mean_fee": _mean([r["fee"] for r in selected]),
        "mean_spread": _mean([r["spread"] for r in selected]),
        "mean_quote_minutes": _mean([
            r["quote_minutes"] for r in selected
        ]),
        "hit_rate": hit, "mean_profit": mp,
        "calib_residual_pp": (hit - ask) * 100.0,
        "brier_ask": _mean([
            (r["ask"] - r["outcome_hit"]) ** 2 for r in selected
        ]),
        "hit_to_ask_ratio": hit / ask if ask and ask > 0 else None,
        "game_cluster_se": game_se, "date_cluster_se": date_se,
        "reported_se": rep, "naive_se": naive_se(profits),
        "ci_low": mp - 1.96 * rep if rep is not None else None,
        "ci_high": mp + 1.96 * rep if rep is not None else None,
        "t_stat": mp / rep if rep and rep > 0 else None,
        "total_profit": sum(profits),
    }


def _adequate(m):
    return m["n"] >= 5 and m["reported_se"] is not None


def _positive_ci(m):
    return (
        _adequate(m) and m["mean_profit"] is not None
        and m["mean_profit"] > 0 and m["ci_low"] is not None
        and m["ci_low"] > 0
    )


def variant_verdict(metrics):
    train, test, hold = metrics["train"], metrics["test"], metrics["holdout"]
    if (
        _adequate(test) and test["mean_profit"] is not None
        and test["mean_profit"] <= 0
    ):
        return "KILLED_TEST_NONPOSITIVE"
    if not (_adequate(train) and _adequate(test) and _adequate(hold)):
        return "NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT"
    if (
        train["mean_profit"] > 0 and test["mean_profit"] > 0
        and hold["mean_profit"] > 0 and _positive_ci(train)
        and _positive_ci(test) and _positive_ci(hold)
    ):
        return "NOMINATED_FOR_FORWARD_PAPER"
    if train["mean_profit"] <= 0:
        return "KILLED_TRAIN_NONPOSITIVE"
    if hold["mean_profit"] <= 0:
        return "KILLED_HOLDOUT_NONPOSITIVE"
    return "NO_NOMINATION_CI_NOT_POSITIVE"


def _format_cell(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return f"{value:.8f}" if math.isfinite(value) else ""
    return value


def write_ledger(rows, path=LEDGER_PATH):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(LEDGER_FIELDS)
        for row in rows:
            writer.writerow([_format_cell(row.get(f)) for f in LEDGER_FIELDS])
    return path


def synthetic_dabble16(rows):
    """Quote-only deterministic unit-capped exactly-16 selector per date."""
    by_date = collections.defaultdict(list)
    for r in rows:
        by_date[r["date"]].append(r)
    picked_all = []
    tickets = []
    skipped = []
    for date in sorted(by_date):
        candidates = sorted(
            by_date[date],
            key=lambda r: (
                -r["ask"], r["kalshi_ticker"], r["side"], r["game"],
                r["player"], r["_order"],
            ),
        )
        picked = []
        used_players = set()
        used_units = set()
        per_game = collections.Counter()
        for r in candidates:
            gk = r["game"]
            if per_game[gk] >= DABBLE_MAX_PER_GAME:
                continue
            uk = _unit_key(r)
            if uk in used_units:
                continue
            pk = None
            if r["is_player"] and (r["player"] or r["team"]):
                pk = (r["date"], r["game"], r["player"] or r["team"])
                if pk in used_players:
                    continue
            picked.append(r)
            per_game[gk] += 1
            used_units.add(uk)
            if pk is not None:
                used_players.add(pk)
            if len(picked) == DABBLE_SLIP_SIZE:
                break
        if len(picked) == DABBLE_SLIP_SIZE:
            picked_all.extend(picked)
            product_ask = 1.0
            for r in picked:
                product_ask *= r["ask"]
            all16_hit = int(all(r["outcome_hit"] == 1 for r in picked))
            tickets.append({
                "date": date, "split": picked[0]["split"],
                "n_legs": len(picked),
                "leg_hits": sum(r["outcome_hit"] for r in picked),
                "leg_hit_rate": sum(r["outcome_hit"] for r in picked) / 16.0,
                "product_ask": product_ask,
                "all16_hit": all16_hit,
                "brier_product_ask": (product_ask - all16_hit) ** 2,
            })
        else:
            skipped.append({
                "date": date, "n_candidates": len(candidates),
                "n_picked": len(picked), "split": by_date[date][0]["split"],
            })
    return picked_all, tickets, skipped


def dabble_ticket_summary(tickets_by_split):
    out = {}
    for sp in SPLITS:
        tickets = tickets_by_split[sp]
        n = len(tickets)
        if n == 0:
            out[sp] = {
                "n_tickets": 0, "n_dates": 0, "all16_hits": 0,
                "all16_hit_rate": None, "mean_product_ask": None,
                "brier_product_ask": None, "calib_residual_pp": None,
                "mean_leg_hit_rate": None, "mean_legs_per_ticket": None,
            }
            continue
        hits = sum(t["all16_hit"] for t in tickets)
        hr = hits / n
        mp = _mean([t["product_ask"] for t in tickets])
        out[sp] = {
            "n_tickets": n,
            "n_dates": len({t["date"] for t in tickets}),
            "all16_hits": hits, "all16_hit_rate": hr,
            "mean_product_ask": mp,
            "brier_product_ask": _mean([t["brier_product_ask"] for t in tickets]),
            "calib_residual_pp": (hr - mp) * 100.0,
            "mean_leg_hit_rate": _mean([t["leg_hit_rate"] for t in tickets]),
            "mean_legs_per_ticket": _mean([t["n_legs"] for t in tickets]),
        }
    return out


def ladder_feasibility(rows):
    """Quote-only max posted gross multiple per slate under unit cap.

    Select at most one leg per game-line unit (smallest ask in the unit, i.e.
    largest gross 1/ask) at each floor, then multiply 1/ask across units.
    No outcome is used. This is synthetic supply, not an executable quote.
    """
    out = {}
    for floor in LADDER_FLOORS:
        by_date = collections.defaultdict(list)
        for r in rows:
            if r["ask"] >= floor - 1e-12:
                by_date[r["date"]].append(r)
        per_split = {}
        for sp in SPLITS:
            date_multipliers = []
            for date, date_rows in by_date.items():
                if date_rows[0]["split"] != sp:
                    continue
                best_by_unit = {}
                for r in date_rows:
                    uk = _unit_key(r)
                    if uk not in best_by_unit or r["ask"] < best_by_unit[uk]["ask"]:
                        best_by_unit[uk] = r
                if not best_by_unit:
                    continue
                mult = 1.0
                for r in best_by_unit.values():
                    mult *= 1.0 / r["ask"]
                date_multipliers.append(mult)
            if date_multipliers:
                per_split[sp] = {
                    "n_dates": len(date_multipliers),
                    "median_max_posted_gross": sorted(date_multipliers)[
                        len(date_multipliers) // 2
                    ],
                    "max_posted_gross": max(date_multipliers),
                    "min_posted_gross": min(date_multipliers),
                    "dates_ge_rung": {
                        str(rung): sum(
                            1 for x in date_multipliers if x >= rung
                        ) for rung in LADDER_RUNGS
                    },
                }
            else:
                per_split[sp] = {
                    "n_dates": 0, "median_max_posted_gross": None,
                    "max_posted_gross": None, "min_posted_gross": None,
                    "dates_ge_rung": {str(r): 0 for r in LADDER_RUNGS},
                }
        out[f"floor_{int(round(floor * 100))}"] = per_split
    return out


def rule_matches(row, key, dabble_orders):
    if key == "protected_floor_proxy_yes_ge93":
        return bool(row["is_yes_prop"] and row["ask"] >= 0.93 - 1e-9)
    if key == "right_tail_breakout_proxy_yes_89_93":
        return bool(
            row["is_yes_prop"] and 0.89 - 1e-9 <= row["ask"] < 0.93 - 1e-9
        )
    if key == "independent_tail_game_booster_ge93":
        return bool(
            row["is_game"] and row["stat_family"] in ("Spread", "Total")
            and row["ask"] >= 0.93 - 1e-9
        )
    if key == "timing_window_10_to_360m":
        return bool(10.0 + 1e-12 < row["quote_minutes"] <= 360.0 + 1e-12)
    if key == "tight_quote_le5c":
        return bool(row["bid"] > 0 and row["spread"] <= 0.05 + 1e-12)
    if key == "veto_early_gt360m":
        return row["quote_minutes"] > 360.0 + 1e-12
    if key == "dabble16_exact16_unit_capped":
        return (row["date"], row["_order"]) in dabble_orders
    raise ValueError(f"unknown variant key {key}")


def analyze_sport(sport, all_raw, source_rows):
    raw_sport = [
        r for r in all_raw
        if str(r.get("sport", "")).strip().upper() == sport
    ]
    excluded = source_rows - len(raw_sport)
    if not raw_sport:
        return {
            "sport": sport, "present": False, "raw_sport_rows": 0,
            "excluded_other_sports": excluded, "parsed_rows": 0,
            "variants_count": 0, "verdict_summary": {},
            "variant_metrics": {}, "ledger_rows": [],
            "note": "SPORT_ABSENT_FROM_VERIFIED_DATASET",
        }
    rows, parse_meta = parse_sport_rows(raw_sport, sport)
    rows_by_split = {
        sp: [r for r in rows if r["split"] == sp] for sp in SPLITS
    }
    dabble_rows, dabble_tickets, dabble_skipped = synthetic_dabble16(rows)
    dabble_orders = {(r["date"], r["_order"]) for r in dabble_rows}
    dabble_tickets_by_split = {
        sp: [t for t in dabble_tickets if t["split"] == sp]
        for sp in SPLITS
    }
    variants = []
    for idx, spec in enumerate(VARIANT_SPECS, start=1):
        variants.append({
            "new_index": idx,
            "variant_id": f"cla823_{sport.lower()}_{spec['key']}",
            "variant_key": spec["key"],
            "variant_family": spec["family"],
            "rule_definition": spec["rule"],
            "is_synthetic_dabble_proxy": spec[
                "key"] == "dabble16_exact16_unit_capped",
        })
    metrics_by_id = {}
    for v in variants:
        m = {}
        for sp in SPLITS:
            selected = [
                r for r in rows_by_split[sp]
                if rule_matches(r, v["variant_key"], dabble_orders)
            ]
            m[sp] = evaluate_selection(selected)
        metrics_by_id[v["variant_id"]] = m
    ledger_rows = []
    for v in variants:
        vid = v["variant_id"]
        row = {
            "sport": sport, "variant_id": vid,
            "variant_key": v["variant_key"],
            "variant_family": v["variant_family"],
            "rule_definition": v["rule_definition"],
            "is_synthetic_dabble_proxy": v["is_synthetic_dabble_proxy"],
            "verdict": variant_verdict(metrics_by_id[vid]),
        }
        for sp in SPLITS:
            for f in METRIC_FIELDS:
                row[f"{sp}_{f}"] = metrics_by_id[vid][sp][f]
        ledger_rows.append(row)
    baseline_by_split = {
        sp: evaluate_selection(rows_by_split[sp]) for sp in SPLITS
    }
    baseline_pooled = evaluate_selection(rows)
    dabble_summary = dabble_ticket_summary(dabble_tickets_by_split)
    dabble_leg_summary = {
        sp: metrics_by_id[
            f"cla823_{sport.lower()}_dabble16_exact16_unit_capped"
        ][sp] for sp in SPLITS
    }
    coverage = {
        "sport": sport, "present": True,
        "strict_sport_only": all(r["sport"] == sport for r in rows),
        "ticker_regex": parse_meta["ticker_regex"],
        "rows_by_split": {sp: len(rows_by_split[sp]) for sp in SPLITS},
        "games_by_split": {
            sp: len({_game_key(r) for r in rows_by_split[sp]})
            for sp in SPLITS
        },
        "dates_by_split": {
            sp: len({r["date"] for r in rows_by_split[sp]}) for sp in SPLITS
        },
        "overall_games": len({_game_key(r) for r in rows}),
        "overall_dates": len({r["date"] for r in rows}),
        "stat_families_overall": dict(sorted(collections.Counter(
            r["stat_family"] for r in rows).items())),
        "stat_families_by_split": {
            sp: dict(sorted(collections.Counter(
                r["stat_family"] for r in rows_by_split[sp]).items()))
            for sp in SPLITS
        },
        "leg_types_overall": dict(sorted(collections.Counter(
            r["leg_type"] for r in rows).items())),
        "sides_overall": dict(sorted(collections.Counter(
            r["side"] for r in rows).items())),
        "sides_by_split": {
            sp: dict(sorted(collections.Counter(
                r["side"] for r in rows_by_split[sp]).items()))
            for sp in SPLITS
        },
        "player_rows_by_split": {
            sp: sum(r["is_player"] for r in rows_by_split[sp])
            for sp in SPLITS
        },
        "player_rows_overall": sum(r["is_player"] for r in rows),
        "yes_prop_rows_by_split": {
            sp: sum(r["is_yes_prop"] for r in rows_by_split[sp])
            for sp in SPLITS
        },
        "yes_prop_rows_overall": sum(r["is_yes_prop"] for r in rows),
        "no_prop_rows_overall": sum(r["is_no_prop"] for r in rows),
        "game_rows_overall": sum(r["is_game"] for r in rows),
        "unique_players_overall": len({
            r["player"] for r in rows if r["is_player"] and r["player"]
        }),
        "duplicate_exposure": duplicate_exposure(rows),
        "duplicate_exposure_by_split": {
            sp: duplicate_exposure(rows_by_split[sp]) for sp in SPLITS
        },
        "dabble16": {
            "slip_size": DABBLE_SLIP_SIZE,
            "max_per_game": DABBLE_MAX_PER_GAME,
            "max_per_player": DABBLE_MAX_PER_PLAYER,
            "max_per_unit": DABBLE_MAX_PER_UNIT,
            "selected_legs_total": len(dabble_rows),
            "tickets_total": len(dabble_tickets),
            "tickets_by_split": dabble_summary,
            "selected_leg_metrics_by_split": dabble_leg_summary,
            "skipped_dates": dabble_skipped,
            "selection_uses_outcomes": False,
        },
        "ladder_feasibility": ladder_feasibility(rows),
        "ladder_note": (
            "Synthetic quote-only supply under one-leg-per-unit cap; posted "
            "gross multiple is product(1/ask), not an executable RFQ quote; "
            "no 100x/250x/500x/1000x ladder ticket placed."
        ),
    }
    return {
        "sport": sport, "present": True,
        "excluded_other_sports": excluded,
        **parse_meta,
        "coverage": coverage,
        "baseline_by_split": baseline_by_split,
        "baseline_pooled": baseline_pooled,
        "variants_count": len(variants),
        "variants_definitions": [
            {k: v[k] for k in v} for v in variants
        ],
        "variant_metrics": metrics_by_id,
        "ledger_rows": ledger_rows,
        "verdict_summary": dict(sorted(collections.Counter(
            r["verdict"] for r in ledger_rows).items())),
        "training_selection_possible": False,
        "training_leading_variant": None,
        "posthoc_best_test_variant": None,
        "posthoc_best_holdout_variant": None,
        "leakage_controls": {
            "strict_sport_only": True,
            "ticker_verification_applied": True,
            "all_dates_lte_max": all(r["date"] <= MAX_DATE for r in rows),
            "variants_quote_only_no_outcomes": True,
            "dabble_selection_no_outcomes": True,
            "ladder_supply_no_outcomes": True,
            "no_fitted_model": True,
            "no_cross_sport_parameters": True,
            "sharp_odds_available": False,
            "devig_performed": False,
            "observed_ticket_or_rfq_data_available": False,
        },
    }


def analyze():
    full_path, full_sha, checked = locate_full_dataset()
    if not full_path or full_sha != FULL_DATASET_SHA256:
        raise FileNotFoundError("verified full public dataset unavailable; stop")
    with gzip.open(full_path, "rt", encoding="utf-8", newline="") as fh:
        all_raw = list(csv.DictReader(fh))
    if all_raw:
        missing = [c for c in REQUIRED_COLUMNS if c not in all_raw[0]]
        if missing:
            raise ValueError(f"dataset missing columns: {missing}")
    source_rows = len(all_raw)
    source_sport_counts = collections.Counter(
        str(r.get("sport", "")).strip().upper() for r in all_raw
    )
    per_sport = {}
    all_ledger = []
    for sport in CORE_SPORTS:
        s = analyze_sport(sport, all_raw, source_rows)
        per_sport[sport] = s
        all_ledger.extend(s.get("ledger_rows", []))
    write_ledger(all_ledger, LEDGER_PATH)
    derived_audit = {
        rel: {"exists": os.path.exists(os.path.join(PROJECT_ROOT, rel)),
              "used": False}
        for rel in DERIVED_INPUT_CHECKS
    }
    present = [s for s in CORE_SPORTS if per_sport[s]["present"]]
    absent = [s for s in CORE_SPORTS if not per_sport[s]["present"]]
    total_verdict = collections.Counter()
    for s in present:
        total_verdict.update(per_sport[s]["verdict_summary"])
    return {
        "lane_task": "daexretry1_00-cla-823",
        "data_source": {
            "full_dataset_path": full_path,
            "full_dataset_sha256": full_sha,
            "full_dataset_sha256_verified": full_sha == FULL_DATASET_SHA256,
            "full_dataset_found": True,
            "fallback_used": False,
            "network_retrieval_used": False,
            "source_rows": source_rows,
            "source_sport_counts": dict(sorted(source_sport_counts.items())),
            "candidate_paths_checked": checked,
        },
        "derived_input_audit": derived_audit,
        "core_sports": list(CORE_SPORTS),
        "present_sports": present,
        "absent_sports": absent,
        "strict_isolation": True,
        "max_date": MAX_DATE,
        "splits": {
            "train": "<=2026-09-30",
            "test": "2026-10-01..2026-11-30",
            "holdout": "2026-12-01..2026-12-26",
        },
        "fee_formula": "0.07*P*(1-P), P=ask in dollars (NOT x100)",
        "stakes_units": "USD per contract",
        "prior_report_embedded": {
            "id": "CLA-771 / CLA-767 pass 3 live/sharp layer",
            "cannot_verify_here": True,
            "key_embedded_claims": [
                "R4 on build book compliance only; R4As add supply",
                "steam/timing/news offsets null; L1-L6 process rules",
                "full compliance PASS only 38 legs on 4 Dec slates; no 50X+ December rung",
                "Dabble 16 exactly 16, last mid calibrated in every move bucket",
                "AT_PLACE_IS_BUILD_COPY lint fires 47/47 stamped tickets",
            ],
        },
        "per_sport": per_sport,
        "ledger_row_count": len(all_ledger),
        "ledger_fields_count": len(LEDGER_FIELDS),
        "variant_count_by_sport": {
            s: per_sport[s]["variants_count"] for s in present
        },
        "verdict_summary_by_sport": {
            s: per_sport[s]["verdict_summary"] for s in present
        },
        "verdict_summary_overall_administrative_only": dict(sorted(
            total_verdict.items())),
        "no_live_action": True,
    }


def main():
    summary = analyze()
    ds = summary["data_source"]
    print("DATA:", ds["full_dataset_sha256_verified"],
          ds["full_dataset_path"])
    print("SHA:", ds["full_dataset_sha256"])
    print("SOURCE:", json.dumps({
        "source_rows": ds["source_rows"],
        "source_sport_counts": ds["source_sport_counts"],
        "present_sports": summary["present_sports"],
        "absent_sports": summary["absent_sports"],
    }, sort_keys=True))
    print("DERIVED_INPUT_AUDIT:", json.dumps(
        summary["derived_input_audit"], sort_keys=True))
    for sport in summary["present_sports"]:
        s = summary["per_sport"][sport]
        cov = s["coverage"]
        print(f"--- {sport} ---")
        print("ISOLATION:", json.dumps({
            "ticker_regex": cov["ticker_regex"],
            "raw_sport_rows": s["raw_sport_rows"],
            "ticker_valid_rows": s["ticker_valid_rows"],
            "ticker_mismatch_count": s["ticker_mismatch_count"],
            "ticker_mismatch_prefixes": s["ticker_mismatch_prefixes"],
            "parsed_used_rows": s["parsed_used_rows"],
            "discarded_total": s["discarded_total"],
            "discarded_counts": s["discarded_counts"],
            "rows_by_split": cov["rows_by_split"],
            "games_by_split": cov["games_by_split"],
            "dates_by_split": cov["dates_by_split"],
            "player_rows_by_split": cov["player_rows_by_split"],
            "yes_prop_rows_by_split": cov["yes_prop_rows_by_split"],
            "ticker_tokens": s["ticker_tokens"],
        }, sort_keys=True))
        print("BASELINE:", json.dumps({
            sp: s["baseline_by_split"][sp] for sp in SPLITS
        }, sort_keys=True))
        print("DABBLE16:", json.dumps(
            cov["dabble16"]["tickets_by_split"], sort_keys=True))
        print("DABBLE16_SKIPPED:", len(cov["dabble16"]["skipped_dates"]))
        print("LADDER:", json.dumps(
            cov["ladder_feasibility"], sort_keys=True))
        print("VERDICTS:", s["verdict_summary"])
        for row in s["ledger_rows"]:
            vid = row["variant_id"]
            m = s["variant_metrics"][vid]
            def fmt(mm):
                if mm["n"] == 0:
                    return "n0"
                def f4(v, signed=False):
                    if v is None:
                        return "n/a"
                    return f"{v:+.4f}" if signed else f"{v:.4f}"
                return (
                    f"n{mm['n']} hit={f4(mm['hit_rate'])} "
                    f"ask={f4(mm['mean_ask'])} "
                    f"profit={f4(mm['mean_profit'], True)} "
                    f"res={f4(mm['calib_residual_pp'], True)}pp "
                    f"brier={f4(mm['brier_ask'])} "
                    f"se={f4(mm['reported_se'])}"
                )
            print(vid, row["verdict"], "| TRAIN", fmt(m["train"]),
                  "| TEST", fmt(m["test"]), "| HOLD", fmt(m["holdout"]))
    print("LEDGER:", summary["ledger_row_count"],
          summary["ledger_fields_count"])
    print("VERDICTS_BY_SPORT:", json.dumps(
        summary["verdict_summary_by_sport"], sort_keys=True))


if __name__ == "__main__":
    main()

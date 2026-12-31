"""CLA-836 pass 3: failure-mode and post-mortem follow-through.

Research/spec/prototype only. No bets, orders, RFQs, production edits, database
access, network calls, secrets, or git operations are performed here. Historical
outcomes come only from the verified local Kalshi 85-95c pregame extract.

Reference inputs named in the brief (CLA-796 report and the two derived ticket
CSV exports) are not present in this bundle-only lane. They are reported as
missing rather than inferred. This pass extends available prior work (CLA-825,
CLA-822) with new, explicitly two-sided counterfactual tests:

  * ticket-level failure modes: for each gate compare paired dates' base 4-leg
    tickets against gated tickets and count wins gained/lost;
  * removed-winners vs removed-losers counts for every leg gate;
  * protected-star floor + clean-core mixed gate, clean-core right-tail exit,
    fresh<=60m & width<=3c audit gate, independent>=92c booster gate;
  * a new exact-16 clean-fresh Dabble slip rule (max2/game, ask>=90c,
    quote<=120m, width<=3c);
  * stricter >=92c cross-game booster pair diagnostic;
  * clean-core ladder multiplier ceiling (no 85-90c right-tail legs).

Strict sport isolation: NBA, NFL, NHL, NCAAB, NCAAF, MLB are loaded, audited,
filtered, fitted (no fitted models here), scored and compared separately.
No sport is pooled in any feature, counterfactual, ticket, slip or pair.
Historical dates were previously researched; nothing is blind or live.
"""

import collections
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MAIN_ROOT = Path("/home/node/Projects/daex-cloud-bundles")
DATA_FILENAME = "kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz"
SHA = "1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28"
WAVE = "daex247_01236_00-llmr-cla-836"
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
MAX_KALSHI_LEGS = 35
DABBLE_LEGS = 16
TICKET_LEGS = 4
MAX_BREAKOUT_LEGS = 9
MAX_BREAKOUT_SHARE = 0.40
PROT_YES_MIN_ASK = 0.96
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

REFERENCE_INPUTS = (
    "research/claude_architect/reports/cla-796_implementation_prototype_findings.md",
    "research/claude_handoff/real_tickets_export.csv",
    "research/claude_handoff/real_ticket_legs_export.csv",
)

VARIANT_FIELDS = [
    "global_cumulative_index", "sport_cumulative_index", "wave", "variant_id",
    "sports", "kind", "rule_name", "archetype", "threshold", "split",
    "posted", "games", "dates", "hit_rate", "mean_mid", "mean_ask",
    "mean_width", "calibration_hit_minus_mid", "brier_mid", "roi_ask_fee",
    "profit_per_posted", "se_game", "se_date", "se_used", "roi_se_game",
    "roi_se_date", "roi_se_used", "t_cal", "t_roi", "kept_winners",
    "kept_losers", "removed_winners", "removed_losers", "base_hit_rate",
    "base_calibration", "base_brier_mid", "hit_rate_delta_pp", "roi_delta_pp",
    "paired_ticket_dates", "base_ticket_hit_rate", "gated_ticket_hit_rate",
    "ticket_hit_delta_pp", "ticket_wins_gained", "ticket_wins_lost",
    "pair_joint_misses", "pair_expected_misses", "pair_r", "pair_r_se",
    "pair_rho", "pair_rho_se", "pair_label", "verdict",
]

SHADOW_SCHEMA_FIELDS = (
    "schema_version", "as_of_utc", "run_id", "slate_date", "sport",
    "platform", "ticket_id", "stake_usd", "protected_picks_enabled",
    "auto_cashout_off", "target_mult", "legs", "pair_classes", "vetoes",
    "exposure_checks", "ticket_counterfactual", "postmortem", "action",
    "shadow_stake_usd",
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


def reference_input_status():
    return {rel: (ROOT / rel).is_file() for rel in REFERENCE_INPUTS}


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
        "ticker_token_counts": {}, "player_rows": 0, "prot_suffix_rows": 0,
        "min_ask_retained": None, "max_ask_retained": None,
        "min_width": None, "max_width": None,
        "quote_minutes_min": None, "quote_minutes_max": None,
        "share_quote_le30m": None, "share_quote_ge60m": None,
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
        "all_rows_pregame": True,
        "missing_live_fields": [
            "live_phase", "commence_utc", "book_read_timestamp",
            "sharp_book_quote", "steam_60m_delta", "injury_snapshot",
            "rfq_fill_fair", "actual_ticket_payout",
        ],
        "reference_inputs_present": reference_input_status(),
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
# Statistics: calibration, Brier, ROI, clustered SE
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
        "profit_per_posted": None, "se_game": None, "se_date": None,
        "se_used": None, "roi_se_game": None, "roi_se_date": None,
        "roi_se_used": None, "t_cal": None, "t_roi": None,
        "pair_joint_misses": None, "pair_expected_misses": None,
        "pair_r": None, "pair_r_se": None, "pair_rho": None,
        "pair_rho_se": None,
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
    total_profit = sum(profits)
    roi = total_profit / total_cost if total_cost > 0 else None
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
        "roi_ask_fee": roi, "profit_per_posted": total_profit / n,
        "se_game": se_g, "se_date": se_d, "se_used": se,
        "roi_se_game": se_roi_g, "roi_se_date": se_roi_d,
        "roi_se_used": se_roi, "t_cal": t_cal, "t_roi": t_roi,
        "pair_joint_misses": None, "pair_expected_misses": None,
        "pair_r": None, "pair_r_se": None, "pair_rho": None,
        "pair_rho_se": None,
    }


# ---------------------------------------------------------------------------
# Ticket / slip proxies and paired ticket counterfactuals
# ---------------------------------------------------------------------------
def is_player_yes(r):
    return r["leg_type"].startswith("player") and \
        str(r["side"]).lower() == "yes"


def is_player_no(r):
    return r["leg_type"].startswith("player") and \
        str(r["side"]).lower() != "yes"


def is_game_booster(r):
    return (r["leg_type"] in ("game_total", "game_team")
            and r["stat_family"] in ("Total", "Spread"))


def dedupe_ticket_exposure(rows):
    best = {}
    for r in rows:
        if r["leg_type"].startswith("player"):
            key = ("player", r["game"], r["player"], r["stat_family"],
                   r["side"])
        else:
            key = ("game", r["game"], r["stat_family"], r["side"])
        rank = (-r["mid"], r["ask"], r["kalshi_ticker"], r["side"])
        cur = best.get(key)
        if cur is None or rank < cur[0]:
            best[key] = (rank, r)
    return [v[1] for v in best.values()]


def build_ticket(date_rows, size=TICKET_LEGS, max_per_game=1):
    pool = dedupe_ticket_exposure(date_rows)
    pool.sort(key=lambda r: (-r["mid"], r["ask"], r["kalshi_ticker"],
                             r["side"]))
    selected, game_counts, players = [], collections.Counter(), set()
    for r in pool:
        if len(selected) >= size:
            break
        if max_per_game and game_counts[r["game"]] >= max_per_game:
            continue
        if r["player"]:
            if r["player"] in players:
                continue
        selected.append(r)
        game_counts[r["game"]] += 1
        if r["player"]:
            players.add(r["player"])
    if len(selected) != size:
        return None
    predicted = math.prod(r["mid"] for r in selected)
    won = 1 if all(r["hit"] for r in selected) else 0
    return {
        "date": selected[0]["date"], "won": won, "predicted": predicted,
        "games": len({r["game"] for r in selected}), "legs": selected,
        "mean_ask": sum(r["ask"] for r in selected) / len(selected),
        "mean_width": sum(r["width"] for r in selected) / len(selected),
    }


def tickets_by_date(rows, size=TICKET_LEGS, max_per_game=1):
    by_date = collections.defaultdict(list)
    for r in rows:
        by_date[r["date"]].append(r)
    out = {}
    for date in sorted(by_date):
        t = build_ticket(by_date[date], size, max_per_game)
        if t is not None:
            out[date] = t
    return out


def ticket_stats(tickets):
    if not tickets:
        return empty_stats()
    ys = [t["won"] for t in tickets]
    ps = [t["predicted"] for t in tickets]
    dates = [t["date"] for t in tickets]
    resid = [y - p for y, p in zip(ys, ps)]
    se_d, _ = cluster_mean_se(resid, dates)
    hit = sum(ys) / len(ys)
    mean_p = sum(ps) / len(ps)
    cal = hit - mean_p
    brier = sum((p - y) ** 2 for p, y in zip(ps, ys)) / len(ys)
    st = empty_stats()
    st.update({
        "posted": len(tickets),
        "games": len({r["game"] for t in tickets for r in t["legs"]}),
        "dates": len(set(dates)), "hit_rate": hit, "mean_mid": mean_p,
        "mean_ask": sum(t["mean_ask"] for t in tickets) / len(tickets),
        "mean_width": sum(t["mean_width"] for t in tickets) / len(tickets),
        "calibration": cal, "brier_mid": brier, "se_date": se_d,
        "se_used": se_d, "t_cal": cal / se_d if se_d and se_d > 1e-12 else None,
    })
    return st


def build_dabble16(date_rows):
    pool = [r for r in date_rows
            if not is_player_no(r)
            and r["ask"] >= 0.90 - 1e-9
            and r["mins"] <= 120 + 1e-9
            and r["width"] <= 0.03 + 1e-9]
    pool = dedupe_ticket_exposure(pool)
    pool.sort(key=lambda r: (-r["mid"], r["ask"], r["kalshi_ticker"],
                             r["side"]))
    selected, game_counts, players, markets = [], collections.Counter(), set(), set()
    for r in pool:
        if len(selected) >= DABBLE_LEGS:
            break
        if game_counts[r["game"]] >= 2:
            continue
        if r["player"]:
            if r["player"] in players:
                continue
        else:
            key = (r["game"], r["stat_family"])
            if key in markets:
                continue
        selected.append(r)
        game_counts[r["game"]] += 1
        if r["player"]:
            players.add(r["player"])
        else:
            markets.add((r["game"], r["stat_family"]))
    if len(selected) != DABBLE_LEGS:
        return None
    predicted = math.prod(r["mid"] for r in selected)
    won = 1 if all(r["hit"] for r in selected) else 0
    return {
        "date": selected[0]["date"], "won": won, "predicted": predicted,
        "games": len({r["game"] for r in selected}), "legs": selected,
        "mean_ask": sum(r["ask"] for r in selected) / len(selected),
        "mean_width": sum(r["width"] for r in selected) / len(selected),
    }


def dabble_tickets(rows):
    by_date = collections.defaultdict(list)
    for r in rows:
        by_date[r["date"]].append(r)
    out = []
    for date in sorted(by_date):
        t = build_dabble16(by_date[date])
        if t is not None:
            out.append(t)
    return out


def paired_ticket_counterfactual(base_rows, gated_rows, split_name):
    br = rows_for_split(base_rows, split_name)
    gr = rows_for_split(gated_rows, split_name)
    base = tickets_by_date(br)
    gated = tickets_by_date(gr)
    paired_dates = sorted(set(base) & set(gated))
    if not paired_dates:
        return {
            "paired_ticket_dates": 0, "base_ticket_hit_rate": None,
            "gated_ticket_hit_rate": None, "ticket_hit_delta_pp": None,
            "ticket_wins_gained": 0, "ticket_wins_lost": 0,
        }
    base_hits = sum(base[d]["won"] for d in paired_dates)
    gated_hits = sum(gated[d]["won"] for d in paired_dates)
    n = len(paired_dates)
    return {
        "paired_ticket_dates": n,
        "base_ticket_hit_rate": base_hits / n,
        "gated_ticket_hit_rate": gated_hits / n,
        "ticket_hit_delta_pp": 100.0 * (gated_hits - base_hits) / n,
        "ticket_wins_gained": sum(
            1 for d in paired_dates if not base[d]["won"] and gated[d]["won"]),
        "ticket_wins_lost": sum(
            1 for d in paired_dates if base[d]["won"] and not gated[d]["won"]),
    }


# ---------------------------------------------------------------------------
# Cross-game boosters >=92c, pair diagnostic
# ---------------------------------------------------------------------------
def primary_booster_exposures(rows, min_ask=0.92):
    best = {}
    for r in rows:
        if not (is_game_booster(r) and r["ask"] >= min_ask - 1e-9):
            continue
        key = (r["game"], r["stat_family"], r["side"])
        rank = (r["ask"], -r["bid"], r["kalshi_ticker"], r["side"])
        cur = best.get(key)
        if cur is None or rank < cur[0]:
            best[key] = (rank, r)
    return [v[1] for v in best.values()]


def independent_boosters(rows, min_ask=0.92):
    """One Total and one Spread booster per game: lowest ask per family."""
    best = {}
    for r in rows:
        if not (is_game_booster(r) and r["ask"] >= min_ask - 1e-9):
            continue
        key = (r["date"], r["game"], r["stat_family"])
        rank = (r["ask"], -r["bid"], r["kalshi_ticker"], r["side"])
        cur = best.get(key)
        if cur is None or rank < cur[0]:
            best[key] = (rank, r)
    return [v[1] for v in best.values()]


def cross_game_booster_pairs(rows, min_ask=0.92):
    primary = primary_booster_exposures(rows, min_ask)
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


def pair_stats(pairs):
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
        c = a["date"]
        clusters[c][0] += om
        clusters[c][1] += em
        clusters[c][2] += r1 * r2
        clusters[c][3] += d
    r_value = obs / exp if exp > 0 else None
    rho = num / den if den > 0 else None
    g = len(clusters)
    r_se = rho_se = None
    if g > 1 and exp > 0 and r_value is not None:
        score = [(cl[0] - r_value * cl[1]) / exp
                 for cl in clusters.values()]
        r_se = math.sqrt(g / (g - 1.0) * sum(x * x for x in score))
    if g > 1 and den > 0 and rho is not None:
        score = [(cl[2] - rho * cl[3]) / den for cl in clusters.values()]
        rho_se = math.sqrt(g / (g - 1.0) * sum(x * x for x in score))
    hit = sum(joint) / len(joint)
    mean_p = sum(prods) / len(prods)
    resid = [y - p for y, p in zip(joint, prods)]
    se, _ = cluster_mean_se(resid, [a["date"] for a, b in pairs])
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
        "roi_ask_fee": None, "profit_per_posted": None,
        "se_game": None, "se_date": se, "se_used": se,
        "roi_se_game": None, "roi_se_date": None, "roi_se_used": None,
        "t_cal": (hit - mean_p) / se if se and se > 1e-12 else None,
        "t_roi": None, "pair_joint_misses": obs,
        "pair_expected_misses": exp, "pair_r": r_value, "pair_r_se": r_se,
        "pair_rho": rho, "pair_rho_se": rho_se,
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
# New pass-3 gate rules (7 per sport, 42 total)
# ---------------------------------------------------------------------------
def star_floor_core90(r):
    if is_player_no(r):
        return False
    if is_player_yes(r):
        return r["ask"] >= 0.93 - 1e-9
    return r["ask"] >= 0.90 - 1e-9


def clean_core90(r):
    return r["ask"] >= 0.90 - 1e-9


def fresh_narrow90(r):
    return (r["ask"] >= 0.90 - 1e-9
            and r["mins"] <= 60.0 + 1e-9
            and r["width"] <= 0.03 + 1e-9)


def booster92(r):
    return is_game_booster(r) and r["ask"] >= 0.92 - 1e-9


def rule_specs():
    specs = []
    for sport in CORE_SPORTS:
        def add(rule, kind, archetype, threshold, fn, evaluator="leg",
                params=None):
            specs.append({
                "sport": sport, "rule": rule, "kind": kind,
                "archetype": archetype, "threshold": threshold, "fn": fn,
                "evaluator": evaluator, "params": params or {},
            })

        add("star_floor93_core90", "leg_rule", "protected_star_floor",
            "player_yes YES ask>=0.93; game ask>=0.90; player NO excluded",
            star_floor_core90)
        add("clean_core_ge90", "leg_rule", "right_tail_exit",
            "all legs ask>=0.90 (exclude 85-90 right-tail)", clean_core90)
        add("fresh60_narrow3_ge90", "leg_rule", "prebet_postmortem_audit",
            "ask>=0.90 & quote<=60m & width<=3c", fresh_narrow90)
        add("booster92_one_per_family", "leg_rule", "extreme_tail_booster",
            "game Total/Spread ask>=0.92, lowest ask per game-family",
            booster92, evaluator="booster")
        add("ticket4_clean_core_ge90", "ticket_gate", "parlay_ticket_fix",
            "4-leg ticket, max1/game, top mid from ask>=0.90", clean_core90,
            evaluator="ticket4")
        add("dabble16_clean_fresh", "slip_gate", "dabble16_accuracy",
            "exact16, max2/game, ask>=0.90, quote<=120m, width<=3c", None,
            evaluator="dabble16")
        add("pair_booster92_cross_game", "pair_diagnostic", "booster_pair",
            "cross-game primary boosters ask>=0.92 same date", booster92,
            evaluator="pair")
    return specs


# ---------------------------------------------------------------------------
# Ladder clean-core feasibility (new: no sub-90 right-tail legs)
# ---------------------------------------------------------------------------
def ladder_candidates_clean(date_rows):
    by_key = {}
    for r in date_rows:
        if r["ask"] < 0.90 - 1e-9:
            continue
        if not (is_player_yes(r) or is_game_booster(r)):
            continue
        key = (("player", r["game"], r["player"], r["stat_family"], r["side"])
               if is_player_yes(r) else
               ("game", r["game"], r["stat_family"], r["side"]))
        rank = (r["ask"], r["kalshi_ticker"], r["side"])
        cur = by_key.get(key)
        if cur is None or rank < cur[0]:
            by_key[key] = (rank, r)
    return [v[1] for _, v in by_key.items()]


def max_mult_clean_for_date(date_rows):
    cands = ladder_candidates_clean(date_rows)
    cands.sort(key=lambda r: (r["ask"], r["kalshi_ticker"], r["side"]))
    selected = []
    game_counts = collections.Counter()
    market_seen = set()
    players = set()
    for r in cands:
        if len(selected) >= MAX_KALSHI_LEGS:
            break
        if game_counts[r["game"]] >= MAX_LEGS_PER_GAME:
            continue
        if is_player_yes(r):
            if r["player"] in players:
                continue
        else:
            key = (r["game"], r["stat_family"])
            if key in market_seen:
                continue
        selected.append(r)
        game_counts[r["game"]] += 1
        if is_player_yes(r):
            players.add(r["player"])
        else:
            market_seen.add((r["game"], r["stat_family"]))
    if not selected:
        return {"n_legs": 0, "max_mult": 1.0, "mean_ask": None,
                "product_mid": 1.0}
    return {
        "n_legs": len(selected),
        "max_mult": math.prod(1.0 / r["ask"] for r in selected),
        "mean_ask": sum(r["ask"] for r in selected) / len(selected),
        "product_mid": math.prod(r["mid"] for r in selected),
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


def ladder_clean_summary(rows):
    summary = {}
    for sport in CORE_SPORTS:
        sr = [r for r in rows if r["sport"] == sport]
        by_date = collections.defaultdict(list)
        for r in sr:
            by_date[r["date"]].append(r)
        summary[sport] = {}
        for split in ("train", "test", "holdout", "all"):
            dates = sorted(by_date) if split == "all" else sorted(
                d for d in by_date if split_for_date(d) == split)
            results = [max_mult_clean_for_date(by_date[d]) for d in dates]
            with_c = [x for x in results if x["n_legs"] > 0]
            mults = [x["max_mult"] for x in with_c]
            pmids = [x["product_mid"] for x in with_c]
            summary[sport][split] = {
                "dates": len(dates),
                "dates_with_candidates": len(with_c),
                "median_legs": round(percentile(
                    [x["n_legs"] for x in with_c], 0.5), 2)
                if with_c else None,
                "max_legs": max((x["n_legs"] for x in with_c), default=0),
                "median_max_mult": round(percentile(mults, 0.5), 3)
                if mults else None,
                "max_max_mult": round(max(mults), 3) if mults else None,
                "median_product_mid": round(percentile(pmids, 0.5), 6)
                if pmids else None,
                "dates_reaching_100x": sum(1 for m in mults if m >= 100),
                "theoretical_max_35legs_at_90c": round((1.0 / 0.90) ** 35, 3),
            }
    return summary


# ---------------------------------------------------------------------------
# Diagnostics: protected star, right-tail, schema and prototype guards
# ---------------------------------------------------------------------------
def protected_star_audit(rows):
    out = {}
    for sport in CORE_SPORTS:
        sr = [r for r in rows if r["sport"] == sport]
        out[sport] = {}
        for split in ("train", "test", "holdout"):
            part = [r for r in rows_for_split(sr, split) if is_player_yes(r)]
            below = [r for r in part if r["ask"] < 0.93 - 1e-9]
            high = [r for r in part if r["ask"] >= 0.93 - 1e-9]
            out[sport][split] = {
                "player_yes_rows": len(part),
                "below_93_n": len(below),
                "below_93_winners": sum(r["hit"] for r in below),
                "below_93_losers": sum(1 - r["hit"] for r in below),
                "ge93_n": len(high),
                "ge93_winners": sum(r["hit"] for r in high),
                "ge93_losers": sum(1 - r["hit"] for r in high),
                "ge93_hit_rate": round(sum(r["hit"] for r in high) / len(high), 6)
                if high else None,
                "below_93_hit_rate": round(sum(r["hit"] for r in below) / len(below), 6)
                if below else None,
                "prot_suffix_rows": sum(1 for r in part if "*PROT" in r["kalshi_ticker"]),
            }
    return out


def right_tail_audit(rows):
    out = {}
    for sport in CORE_SPORTS:
        sr = [r for r in rows if r["sport"] == sport]
        out[sport] = {}
        for split in ("train", "test", "holdout"):
            part = rows_for_split(sr, split)
            low = [r for r in part if r["ask"] < 0.90 - 1e-9]
            out[sport][split] = {
                "rows_lt90": len(low),
                "winners_lt90": sum(r["hit"] for r in low),
                "losers_lt90": sum(1 - r["hit"] for r in low),
                "hit_rate_lt90": round(sum(r["hit"] for r in low) / len(low), 6)
                if low else None,
                "rows_ge90": len(part) - len(low),
            }
    return out


def guard_pre_bet(payload):
    """Pure prototype pre-bet guard; returns veto list, never places orders."""
    vetoes = []
    if payload.get("sport") not in CORE_SPORTS:
        vetoes.append("VETO_NON_CORE_SPORT")
    if payload.get("protected_picks_enabled") is not True:
        vetoes.append("VETO_PROTECTED_PICKS_DISABLED")
    if payload.get("auto_cashout_off") is not True:
        vetoes.append("VETO_AUTO_CASHOUT_MUST_BE_OFF")
    stake = payload.get("stake_usd")
    if (isinstance(stake, bool) or not isinstance(stake, (int, float))
            or not math.isfinite(stake) or stake <= 0
            or round(stake, 2) != stake):
        vetoes.append("VETO_INVALID_USD_STAKE")
    platform = payload.get("platform")
    legs = payload.get("legs", [])
    if platform == "kalshi":
        if not (1 <= len(legs) <= MAX_KALSHI_LEGS):
            vetoes.append("VETO_KALSHI_LEG_COUNT")
    elif platform == "dabble":
        if len(legs) != DABBLE_LEGS:
            vetoes.append("VETO_DABBLE_NOT_16")
    else:
        vetoes.append("VETO_UNKNOWN_PLATFORM")
    game_counts = collections.Counter()
    players = set()
    for leg in legs:
        if leg.get("sport", payload.get("sport")) not in CORE_SPORTS:
            vetoes.append("VETO_NON_CORE_SPORT")
        if leg.get("sport", payload.get("sport")) != payload.get("sport"):
            vetoes.append("VETO_MIXED_SPORT")
        if is_player_like(leg) and str(leg.get("side", "")).lower() == "yes":
            ticker = str(leg.get("ticker", ""))
            if not ticker.endswith("*PROT"):
                vetoes.append("VETO_MISSING_PROT_SUFFIX")
            if float(leg.get("ask", 0)) + 1e-9 < PROT_YES_MIN_ASK:
                vetoes.append("VETO_PROT_YES_UNDER_96")
        if is_player_like(leg) and str(leg.get("side", "")).lower() != "yes":
            vetoes.append("VETO_PLAYER_NO_CEILING_LIVE")
        game_counts[leg.get("game")] += 1
        if leg.get("player"):
            if leg["player"] in players:
                vetoes.append("VETO_DUPLICATE_PLAYER")
            players.add(leg["player"])
        if float(leg.get("width", 0)) > MAX_WIDTH + 1e-9:
            vetoes.append("VETO_MAX_WIDTH")
    if max(game_counts.values(), default=0) > MAX_LEGS_PER_GAME:
        vetoes.append("VETO_MAX_LEGS_PER_GAME")
    return sorted(set(vetoes))


def is_player_like(leg):
    return bool(leg.get("is_player_prop")) or str(
        leg.get("leg_type", "")).startswith("player")


def grade_postmortem(leg):
    """Settled-only grader; ignores cash-out/quote fields by construction."""
    out = leg.get("outcome_hit")
    if out not in (0, 1):
        return {"graded": False, "reason": "SETTLED_OUTCOME_REQUIRED"}
    mid = float(leg.get("mid", 0.5))
    return {
        "graded": True, "hit": out, "brier_mid": (mid - out) ** 2,
        "calibration_hit_minus_mid": out - mid,
    }


# ---------------------------------------------------------------------------
# Prior variant count, evaluation and ledger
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
                        global_max = max(global_max, int(row.get(key) or 0))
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
        "prior_sport_ids": {
            s: sorted(by_sport[s], key=lambda x: int(x[1:])
                      if x.startswith("V") and x[1:].isdigit() else 0)
            for s in CORE_SPORTS},
        "prior_names_count": len(prior_names),
        "prior_names": sorted(prior_names),
    }


def build_variants(rows):
    prior = prior_variant_counts()
    specs = rule_specs()
    built = []
    counts = {s: 0 for s in CORE_SPORTS}
    global_idx = prior["prior_global_cumulative"]
    for spec in specs:
        sport = spec["sport"]
        global_idx += 1
        counts[sport] += 1
        item = dict(spec)
        item.update({
            "variant_id": "V%d" % global_idx,
            "global_cumulative_index": global_idx,
            "sport_cumulative_index": prior["prior_sport_counts"][sport]
            + counts[sport],
            "rule_name": "cla836_%s_%s" % (sport.lower(), spec["rule"]),
        })
        built.append(item)
    return prior, built


def _base_for_sport(rows, sport):
    return [r for r in rows if r["sport"] == sport]


def _leg_counterfactual(base_rows, gated_rows, split):
    base = rows_for_split(base_rows, split)
    kept = rows_for_split(gated_rows, split)
    bstats = leg_stats(base)
    kstats = leg_stats(kept)
    if not bstats["posted"] or not kstats["posted"]:
        return {
            "kept_winners": sum(r["hit"] for r in kept),
            "kept_losers": sum(1 - r["hit"] for r in kept),
            "removed_winners": sum(r["hit"] for r in base) - sum(r["hit"] for r in kept),
            "removed_losers": sum(1 - r["hit"] for r in base) - sum(1 - r["hit"] for r in kept),
            "base_hit_rate": bstats["hit_rate"],
            "base_calibration": bstats["calibration"],
            "base_brier_mid": bstats["brier_mid"],
            "hit_rate_delta_pp": (None if kstats["hit_rate"] is None
                                  or bstats["hit_rate"] is None else
                                  100.0 * (kstats["hit_rate"] - bstats["hit_rate"])),
            "roi_delta_pp": (None if kstats["roi_ask_fee"] is None
                             or bstats["roi_ask_fee"] is None else
                             100.0 * (kstats["roi_ask_fee"] - bstats["roi_ask_fee"])),
        }
    return {
        "kept_winners": sum(r["hit"] for r in kept),
        "kept_losers": sum(1 - r["hit"] for r in kept),
        "removed_winners": sum(r["hit"] for r in base) - sum(r["hit"] for r in kept),
        "removed_losers": sum(1 - r["hit"] for r in base) - sum(1 - r["hit"] for r in kept),
        "base_hit_rate": bstats["hit_rate"],
        "base_calibration": bstats["calibration"],
        "base_brier_mid": bstats["brier_mid"],
        "hit_rate_delta_pp": 100.0 * (kstats["hit_rate"] - bstats["hit_rate"]),
        "roi_delta_pp": 100.0 * (kstats["roi_ask_fee"] - bstats["roi_ask_fee"]),
    }


def evaluate_spec(spec, rows):
    sport = spec["sport"]
    sr = [r for r in rows if r["sport"] == sport]
    ev = spec["evaluator"]
    fn = spec["fn"]
    if ev == "leg":
        gated = [r for r in sr if fn(r)]
        by_split = {name: leg_stats(rows_for_split(gated, name))
                    for name, _, _ in SPLITS}
        cf = {name: _leg_counterfactual(sr, gated, name)
              for name, _, _ in SPLITS}
        tk = {name: paired_ticket_counterfactual(sr, gated, name)
              for name, _, _ in SPLITS}
        return by_split, cf, tk, "leg"
    if ev == "booster":
        gated = independent_boosters(sr, 0.92)
        by_split = {name: leg_stats(rows_for_split(gated, name))
                    for name, _, _ in SPLITS}
        cf = {name: _leg_counterfactual(sr, gated, name)
              for name, _, _ in SPLITS}
        tk = {name: paired_ticket_counterfactual(sr, gated, name)
              for name, _, _ in SPLITS}
        return by_split, cf, tk, "leg"
    if ev == "ticket4":
        gated = [r for r in sr if fn(r)]
        base_t = tickets_by_date(sr)
        gate_t = tickets_by_date(gated)
        by_split = {}
        cf = {}
        tk = {}
        for name, lo, hi in SPLITS:
            bt = [t for d, t in base_t.items() if lo <= d <= hi]
            gt = [t for d, t in gate_t.items() if lo <= d <= hi]
            by_split[name] = ticket_stats(gt)
            paired = {"paired_ticket_dates": 0, "base_ticket_hit_rate": None,
                      "gated_ticket_hit_rate": None, "ticket_hit_delta_pp": None,
                      "ticket_wins_gained": 0, "ticket_wins_lost": 0}
            tk[name] = paired_ticket_counterfactual(sr, gated, name)
            cf[name] = {"kept_winners": None, "kept_losers": None,
                        "removed_winners": None, "removed_losers": None,
                        "base_hit_rate": ticket_stats(bt)["hit_rate"],
                        "base_calibration": ticket_stats(bt)["calibration"],
                        "base_brier_mid": ticket_stats(bt)["brier_mid"],
                        "hit_rate_delta_pp": (None if tk[name]["ticket_hit_delta_pp"] is None
                                              else tk[name]["ticket_hit_delta_pp"]),
                        "roi_delta_pp": None}
        return by_split, cf, tk, "ticket"
    if ev == "dabble16":
        tickets = dabble_tickets(sr)
        by_split = {}
        cf = {}
        tk = {}
        for name, lo, hi in SPLITS:
            gt = [t for t in tickets if lo <= t["date"] <= hi]
            by_split[name] = ticket_stats(gt)
            base_t = tickets_by_date(sr)
            bt = [t for d, t in base_t.items() if lo <= d <= hi]
            tk[name] = {"paired_ticket_dates": 0,
                        "base_ticket_hit_rate": None,
                        "gated_ticket_hit_rate": None,
                        "ticket_hit_delta_pp": None,
                        "ticket_wins_gained": 0, "ticket_wins_lost": 0}
            cf[name] = {"kept_winners": None, "kept_losers": None,
                        "removed_winners": None, "removed_losers": None,
                        "base_hit_rate": ticket_stats(bt)["hit_rate"],
                        "base_calibration": ticket_stats(bt)["calibration"],
                        "base_brier_mid": ticket_stats(bt)["brier_mid"],
                        "hit_rate_delta_pp": None, "roi_delta_pp": None}
        return by_split, cf, tk, "slip"
    if ev == "pair":
        pairs = cross_game_booster_pairs(sr, 0.92)
        by_split = {}
        for name, lo, hi in SPLITS:
            part = [(a, b) for a, b in pairs if lo <= a["date"] <= hi]
            by_split[name] = pair_stats(part)
        cf = {name: {"kept_winners": None, "kept_losers": None,
                     "removed_winners": None, "removed_losers": None,
                     "base_hit_rate": None, "base_calibration": None,
                     "base_brier_mid": None, "hit_rate_delta_pp": None,
                     "roi_delta_pp": None} for name, _, _ in SPLITS}
        tk = {name: {"paired_ticket_dates": 0, "base_ticket_hit_rate": None,
                     "gated_ticket_hit_rate": None, "ticket_hit_delta_pp": None,
                     "ticket_wins_gained": 0, "ticket_wins_lost": 0}
              for name, _, _ in SPLITS}
        return by_split, cf, tk, "pair"
    raise ValueError(ev)


def leg_verdict(by_split, cf, tk, kind, mode):
    if kind in ("comparator", "diagnostic", "pair_diagnostic", "stress"):
        return "diagnostic only"
    train = by_split["train"]
    if mode in ("ticket", "slip"):
        if train["posted"] < MIN_TRAIN_POSTED or train["dates"] < MIN_TRAIN_DATES:
            return "UNTESTABLE (train ticket sample below floor)"
        if not (train["calibration"] is not None and train["calibration"] > 0
                and train["t_cal"] is not None
                and train["t_cal"] >= T_NOMINATE):
            return "KILL (fails train calibration)"
        if tk["train"]["paired_ticket_dates"] >= 10 \
                and tk["train"]["ticket_hit_delta_pp"] is not None \
                and tk["train"]["ticket_hit_delta_pp"] <= 0:
            return "KILL (fails train ticket counterfactual)"
        for name in ("test", "holdout"):
            s = by_split[name]
            if s["posted"] == 0 or s["calibration"] is None \
                    or s["calibration"] <= 0:
                return "KILL (fails %s calibration)" % name
        return "NOMINATE for forward paper test"
    if (train["posted"] < MIN_TRAIN_POSTED
            or train["games"] < MIN_TRAIN_GAMES
            or train["dates"] < MIN_TRAIN_DATES):
        return "UNTESTABLE (train sample below floor)"
    if not (train["calibration"] is not None and train["calibration"] > 0
            and train["t_cal"] is not None and train["t_cal"] >= T_NOMINATE):
        return "KILL (fails train calibration)"
    if cf["train"]["hit_rate_delta_pp"] is not None \
            and cf["train"]["hit_rate_delta_pp"] <= 0:
        return "KILL (fails train counterfactual)"
    if tk["train"]["paired_ticket_dates"] >= 10 \
            and tk["train"]["ticket_hit_delta_pp"] is not None \
            and tk["train"]["ticket_hit_delta_pp"] <= 0:
        return "KILL (fails train ticket counterfactual)"
    for name in ("test", "holdout"):
        s = by_split[name]
        if s["posted"] == 0 or s["calibration"] is None \
                or s["calibration"] <= 0:
            return "KILL (fails %s calibration)" % name
    return "NOMINATE for forward paper test"


def _fmt_or_blank(value, places=6):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    if isinstance(value, float):
        return ("%." + str(places) + "f") % value
    return str(value)


def ledger_rows(rows, built):
    prior, specs = built
    out = []
    for spec in specs:
        by_split, cf, tk, mode = evaluate_spec(spec, rows)
        verdict = leg_verdict(by_split, cf, tk, spec["kind"], mode)
        for split, s in by_split.items():
            c = cf[split]
            t = tk[split]
            row = {
                "global_cumulative_index": spec["global_cumulative_index"],
                "sport_cumulative_index": spec["sport_cumulative_index"],
                "wave": WAVE, "variant_id": spec["variant_id"],
                "sports": spec["sport"], "kind": spec["kind"],
                "rule_name": spec["rule_name"],
                "archetype": spec["archetype"],
                "threshold": spec["threshold"], "split": split,
                "verdict": verdict,
            }
            for field in ("posted", "games", "dates", "kept_winners",
                          "kept_losers", "removed_winners", "removed_losers"):
                row[field] = c.get(field) if field in c else s.get(field, 0)
                if row[field] is None:
                    row[field] = ""
                else:
                    row[field] = str(row[field])
            for field in ("paired_ticket_dates", "ticket_wins_gained",
                          "ticket_wins_lost"):
                row[field] = t.get(field, 0)
                if row[field] is None:
                    row[field] = ""
                else:
                    row[field] = str(row[field])
            for field in ("hit_rate", "mean_mid", "mean_ask", "mean_width",
                          "calibration", "brier_mid", "roi_ask_fee",
                          "profit_per_posted", "se_game", "se_date",
                          "se_used", "roi_se_game", "roi_se_date",
                          "roi_se_used", "t_cal", "t_roi", "base_hit_rate",
                          "base_calibration", "base_brier_mid",
                          "hit_rate_delta_pp", "roi_delta_pp",
                          "base_ticket_hit_rate", "gated_ticket_hit_rate",
                          "ticket_hit_delta_pp", "pair_joint_misses",
                          "pair_expected_misses", "pair_r", "pair_r_se",
                          "pair_rho", "pair_rho_se"):
                val = s.get(field) if field in s else None
                if field in ("base_hit_rate", "base_calibration",
                             "base_brier_mid", "hit_rate_delta_pp",
                             "roi_delta_pp"):
                    val = c.get(field)
                if field in ("base_ticket_hit_rate", "gated_ticket_hit_rate",
                             "ticket_hit_delta_pp"):
                    val = t.get(field)
                col = ("calibration_hit_minus_mid"
                       if field == "calibration" else field)
                row[col] = _fmt_or_blank(val)
            row["pair_label"] = pair_label(s) if mode == "pair" else ""
            out.append(row)
    return out


def clean_stats(values):
    if not values:
        return {}
    out = {}
    for k, v in values.items():
        if v is None or (isinstance(v, float) and math.isnan(v)):
            out[k] = None
        elif isinstance(v, float):
            out[k] = round(v, 6)
        else:
            out[k] = v
    return out


def audit(rows, data_audit, built):
    prior, specs = built
    variant_stats = {}
    for spec in specs:
        by_split, cf, tk, mode = evaluate_spec(spec, rows)
        verdict = leg_verdict(by_split, cf, tk, spec["kind"], mode)
        variant_stats[spec["rule_name"]] = {
            "variant_id": spec["variant_id"],
            "sport": spec["sport"],
            "global_cumulative_index": spec["global_cumulative_index"],
            "sport_cumulative_index": spec["sport_cumulative_index"],
            "kind": spec["kind"], "archetype": spec["archetype"],
            "threshold": spec["threshold"], "evaluator": mode,
            "verdict": verdict,
            "by_split": {name: {
                "stats": clean_stats(by_split[name]),
                "counterfactual_legs": clean_stats(cf[name]),
                "counterfactual_tickets": clean_stats(tk[name]),
                "pair_label": pair_label(by_split[name]) if mode == "pair" else None,
            } for name, _, _ in SPLITS},
        }
    vids = [x["variant_id"] for x in specs]
    return {
        "reference_inputs_present": reference_input_status(),
        "variant_counts": {
            "prior_global_cumulative": prior["prior_global_cumulative"],
            "prior_sport_counts": prior["prior_sport_counts"],
            "new_variants": len(specs),
            "new_by_sport": dict(collections.Counter(x["sport"] for x in specs)),
            "new_global_index": specs[-1]["global_cumulative_index"] if specs else None,
            "cumulative_sport_counts": {
                s: prior["prior_sport_counts"][s] + sum(
                    1 for x in specs if x["sport"] == s)
                for s in CORE_SPORTS},
            "variant_ids": vids,
            "ledger_rows": len(specs) * len(SPLITS),
        },
        "verdict_counts": dict(collections.Counter(
            v["verdict"] for v in variant_stats.values())),
        "variant_stats": variant_stats,
        "protected_star_audit": protected_star_audit(rows),
        "right_tail_audit": right_tail_audit(rows),
        "ladder_clean_core": ladder_clean_summary(rows),
        "shadow_schema_fields": list(SHADOW_SCHEMA_FIELDS),
        "data_audit": data_audit,
        "prior_variant_metadata": {
            "prior_global_cumulative": prior["prior_global_cumulative"],
            "prior_sport_counts": prior["prior_sport_counts"],
            "prior_names_count": prior["prior_names_count"],
        },
    }


def main():
    path = locate_data()
    rows, data_audit = load_data(path)
    built = build_variants(rows)
    table = ledger_rows(rows, built)
    with open(HERE / "variant_ledger.csv", "w", newline="",
              encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=VARIANT_FIELDS,
                                lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)
    summary = audit(rows, data_audit, built)
    ordered = {
        "reference_inputs_present": summary["reference_inputs_present"],
        "variant_counts": summary["variant_counts"],
        "verdict_counts": summary["verdict_counts"],
        "variant_stats": summary["variant_stats"],
        "protected_star_audit": summary["protected_star_audit"],
        "right_tail_audit": summary["right_tail_audit"],
        "ladder_clean_core": summary["ladder_clean_core"],
        "shadow_schema_fields": summary["shadow_schema_fields"],
        "data_audit": summary["data_audit"],
        "prior_variant_metadata": summary["prior_variant_metadata"],
    }
    print(json.dumps(ordered, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()

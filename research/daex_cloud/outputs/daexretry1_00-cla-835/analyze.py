#!/usr/bin/env python3
"""CLA-835 failure-mode postmortem and counterfactuals for CLA-799.

Research/spec/prototype only. Standard library only. No database/network/bets.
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
SPORT_PREFIXES = {
    "NBA": ("KXNBA",), "NFL": ("KXNFL",), "NHL": ("KXNHL",),
    "NCAAB": ("KXNCAAMB",), "NCAAF": ("KXNCAAF",), "MLB": ("KXMLB",),
}
MAX_DATE = "2026-12-26"
TRAIN_END = "2026-09-30"
TEST_END = "2026-11-30"
FEE_RATE = 0.07
ASK_FLOOR_PROT = 0.96
V1_DISCOUNT = 0.03
BAND_LOW = 0.90
BAND_HIGH = 0.96
FRESH_PROP_MIN = 30.0
FRESH_GAME_MIN = 120.0
DABBLE_LEGS = 16
PAPER_STAKE = 1.0
AUTO_CASH_OUT = False
STALE_ASK_SECONDS = 60
STALE_TWIN_SECONDS = 900
STALE_INJURY_SECONDS = 900
EXPOSURE_CAPS = {
    "per_ticket_dollars": 1.00, "per_player_dollars": 1.00,
    "per_game_dollars": 2.00, "per_sport_dollars": 10.00,
    "per_slate_dollars": 20.00, "total_open_dollars": 50.00,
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
    candidates = [ROOT / "inbox" / DATA_NAME, ROOT / "data" / "kalshi_legs" / DATA_NAME]
    candidates.extend(sorted(ROOT.glob(f"outputs/*/data/{DATA_NAME}")))
    candidates.extend(sorted(ROOT.glob(f".daex/worktrees/*/inbox/{DATA_NAME}")))
    candidates.extend(sorted(ROOT.glob(f".daex/worktrees/*/data/kalshi_legs/{DATA_NAME}")))
    for p in candidates:
        if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == EXPECTED_SHA:
            return p
    raise FileNotFoundError(f"{DATA_NAME} with SHA {EXPECTED_SHA} not found")


def split_for_date(day: str) -> str:
    if day <= TRAIN_END:
        return "train"
    if day <= TEST_END:
        return "test"
    return "holdout"


def ticker_matches_sport(sport: str, ticker: str) -> bool:
    return any(ticker.startswith(p) for p in SPORT_PREFIXES.get(sport, ()))


def fee_dollars(price: float) -> float:
    if not (0.0 < price < 1.0):
        raise ValueError("price must be in (0,1)")
    return FEE_RATE * price * (1.0 - price)


def leg_profit(y: float, ask: float) -> float:
    if y not in (0.0, 1.0):
        raise ValueError("outcome must be 0/1")
    return y - ask - fee_dollars(ask)


def is_fresh(row: dict) -> bool:
    limit = FRESH_PROP_MIN if row["leg_type"].startswith("player_") else FRESH_GAME_MIN
    return row["age"] <= limit


def load_rows(path: Path):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != EXPECTED_SHA:
        raise ValueError("SHA mismatch")
    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        raw = list(csv.DictReader(handle))
    rows = []
    for rid, raw_r in enumerate(raw):
        r = dict(raw_r)
        for k in ("bid", "ask", "outcome_hit", "quote_minutes_before_start"):
            r[k] = float(raw_r[k])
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
        r["research_eligible"] = (
            r["sport"] in CORE_SPORTS and r["date"] <= MAX_DATE and r["ticker_ok"]
            and r["two_sided"] and 0.85 <= r["ask"] <= 0.95
            and r["outcome_hit"] in (0.0, 1.0) and r["age"] > 0
        )
        r["is_prot_yes"] = r["leg_type"] == "player_yes" and r["kalshi_ticker"].endswith("*PROT")
        r["is_floor_r1"] = r["is_prot_yes"] and r["ask"] >= ASK_FLOOR_PROT
        # V1-like public proxy: mid <= ask - 3c  (for integer cent quotes, width >= 6c).
        r["v1_proxy_drop"] = r["mid"] <= r["ask"] - V1_DISCOUNT + 1e-12
        r["v1_proxy_keep"] = not r["v1_proxy_drop"]
        r["band"] = BAND_LOW <= r["ask"] < BAND_HIGH
        r["base_band"] = bool(r["base_eligible"] and r["band"])
        rows.append(r)
    conflicts = defaultdict(set)
    for r in rows:
        conflicts[(r["date"], r["kalshi_ticker"])].add(r["side"])
    ck = {k for k, v in conflicts.items() if len(v) > 1}
    audit = {
        "path": str(path), "sha256": digest, "raw_rows": len(raw),
        "sports": Counter(r["sport"] for r in rows),
        "min_date": min(r["date"] for r in rows), "max_date": max(r["date"] for r in rows),
        "out_of_core": sum(r["sport"] not in CORE_SPORTS for r in rows),
        "after_cutoff": sum(r["date"] > MAX_DATE for r in rows),
        "ticker_mismatch": sum(not r["ticker_ok"] for r in rows),
        "yes_props": sum(r["leg_type"] == "player_yes" for r in rows),
        "yes_missing_prot": sum(r["leg_type"] == "player_yes" and not r["kalshi_ticker"].endswith("*PROT") for r in rows),
        "prot_tickers": sum(r["kalshi_ticker"].endswith("*PROT") for r in rows),
        "one_sided": sum(not r["two_sided"] for r in rows),
        "ask_outside": sum(not (0.85 <= r["ask"] <= 0.95) for r in rows),
        "nonpositive_age": sum(r["age"] <= 0 for r in rows),
        "conflicts": len(ck), "conflict_rows": sum((r["date"], r["kalshi_ticker"]) in ck for r in rows),
        "base": sum(r["base_eligible"] for r in rows),
        "base_band": sum(r["base_band"] for r in rows),
        "v1_proxy_drop": sum(r["v1_proxy_drop"] for r in rows if r["base_band"]),
        "yes_by_sport": Counter(r["sport"] for r in rows if r["leg_type"] == "player_yes"),
        "yes_by_split": Counter(r["split"] for r in rows if r["leg_type"] == "player_yes"),
    }
    return rows, audit


def cluster_se(vals, clusters):
    n = len(vals)
    if n < 2:
        return float("nan")
    mu = sum(vals) / n
    sums = defaultdict(float)
    for v, c in zip(vals, clusters):
        sums[c] += v - mu
    g = len(sums)
    if g < 2:
        return float("nan")
    return math.sqrt((g / (g - 1)) * sum(x * x for x in sums.values()) / (n * n))


def ece_score(rows):
    if not rows:
        return float("nan")
    bins = defaultdict(list)
    for r in rows:
        idx = max(0, min(9, int(math.floor((r["mid"] - 0.85) / 0.01 + 1e-12))))
        bins[idx].append(r)
    n = len(rows)
    return sum(len(b) / n * abs(mean(x["outcome_hit"] for x in b) - mean(x["mid"] for x in b)) for b in bins.values())


def compute_metrics(rows):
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
    sgmax = max(finite_sg) if finite_sg else float("nan")
    pgmax = max(finite_pg) if finite_pg else float("nan")
    avg_g, avg_p = mean(gap), mean(profit)

    def t(avg, se):
        return avg / se if se and not math.isnan(se) and se > 1e-12 else float("nan")

    return {
        "n": n, "n_games": len(set(gc)), "n_dates": len(set(dc)),
        "hit_rate": mean(y), "mean_p": mean(p), "calib_gap": avg_g,
        "brier": mean((a - b) ** 2 for a, b in zip(y, p)), "ece": ece_score(rows),
        "mean_ask": mean(r["ask"] for r in rows), "net_profit": avg_p,
        "se_gap_game": sg, "se_gap_date": sd, "se_gap_max": sgmax, "t_gap": t(avg_g, sgmax),
        "se_profit_game": pg, "se_profit_date": pd, "se_profit_max": pgmax, "t_profit": t(avg_p, pgmax),
    }


def ticket_metrics(legs, stake=PAPER_STAKE):
    if not legs:
        raise ValueError("empty ticket")
    if len({r["sport"] for r in legs}) != 1:
        raise ValueError("cross-sport ticket rejected")
    if len({r["date"] for r in legs}) != 1:
        raise ValueError("cross-date ticket rejected")
    if not isinstance(stake, (int, float)) or isinstance(stake, bool) or not math.isfinite(stake) or stake <= 0:
        raise ValueError("stake must be positive finite dollars")
    if len({r["kalshi_ticker"] for r in legs}) != len(legs):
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


def ticket_metrics_summary(tickets):
    if not tickets:
        return {"n": 0}
    y = [t["hit"] for t in tickets]
    p = [t["product_mid"] for t in tickets]
    pnl = [t["pnl"] for t in tickets]
    dates = [t["date"] for t in tickets]
    gap = [a - b for a, b in zip(y, p)]
    sg, sp = cluster_se(gap, dates), cluster_se(pnl, dates)

    def t(avg, se):
        return avg / se if se and not math.isnan(se) and se > 1e-12 else float("nan")

    return {
        "n": len(tickets), "n_games": 0, "n_dates": len(set(dates)),
        "hit_rate": mean(y), "mean_p": mean(p), "calib_gap": mean(gap),
        "brier": mean((a - b) ** 2 for a, b in zip(y, p)), "ece": float("nan"),
        "mean_ask": mean(t["product_ask"] for t in tickets),
        "net_profit": mean(pnl), "mean_mult_fair": mean(t["mult_fair"] for t in tickets),
        "se_gap_game": float("nan"), "se_gap_date": sg, "se_gap_max": sg,
        "t_gap": t(mean(gap), sg),
        "se_profit_game": float("nan"), "se_profit_date": sp, "se_profit_max": sp,
        "t_profit": t(mean(pnl), sp),
    }


def independent_pick(legs, key_fn, max_n=None, per_game_cap=2):
    picked = []
    per_game = defaultdict(int)
    per_game_level = defaultdict(int)
    players_families = set()
    tickers = set()
    for leg in sorted(legs, key=key_fn):
        if leg["kalshi_ticker"] in tickers:
            continue
        pf = (leg["player"], leg["stat_family"]) if leg["player"] else None
        if pf and pf in players_families:
            continue
        if per_game[leg["game"]] >= per_game_cap:
            continue
        if leg["leg_type"] in ("game_team", "game_total") and per_game_level[leg["game"]] >= 1:
            continue
        picked.append(leg)
        tickers.add(leg["kalshi_ticker"])
        per_game[leg["game"]] += 1
        if leg["leg_type"] in ("game_team", "game_total"):
            per_game_level[leg["game"]] += 1
        if pf:
            players_families.add(pf)
        if max_n is not None and len(picked) >= max_n:
            break
    return picked


def build_tickets(rows, filter_fn, size, per_game_cap=2):
    by_day = defaultdict(list)
    for r in rows:
        if filter_fn(r):
            by_day[(r["sport"], r["date"])].append(r)
    tickets = {}
    for (sport, day), legs in sorted(by_day.items()):
        picked = independent_pick(
            legs, lambda x: (-x["mid"], x["width_c"], x["age"], x["kalshi_ticker"]),
            max_n=size, per_game_cap=per_game_cap,
        )
        if len(picked) == size:
            tickets[day] = {"legs": picked, "metrics": ticket_metrics(picked)}
    return tickets


# ---------------- CLA-799 prototype consumers ----------------
def first_open_capture(captures: list[dict], now: float) -> dict | None:
    """L1: freeze on first two-way main-line capture at or before now."""
    valid = [c for c in captures if c.get("two_sided", True) and c.get("ts", 0) <= now]
    if not valid:
        return None
    return min(valid, key=lambda c: (c["ts"], c.get("ticker", "")))


def v1_gate(pwf_open: float | None, ask: float, book_open_nb: int) -> str:
    if book_open_nb is None or book_open_nb < 2:
        return "NOT_EVALUATED_L2"
    if pwf_open is None or not math.isfinite(pwf_open):
        return "NOT_EVALUATED_L2"
    return "VET" if pwf_open <= ask - V1_DISCOUNT + 1e-12 else "PASS"


def gate_live(row: dict, now: float, pregame_verified: bool = True) -> str:
    if row.get("sport") not in CORE_SPORTS:
        return "BLOCK_SPORT"
    if row.get("sport") == "NCAAB" and row.get("live_ticket", True):
        return "BLOCK_NCAAB_LIVE"
    if row.get("leg_type") == "player_yes" and not row.get("kalshi_ticker", "").endswith("*PROT"):
        return "BLOCK_YES_PROP_NOT_PROT"
    if row.get("leg_type") == "player_no":
        return "BLOCK_PLAYER_NO_CEILING"
    if row.get("leg_type") not in ("player_yes", "player_no"):
        return "BLOCK_NON_PLAYER_LEG"  # game-level boosters use their standing gate
    own_status = str(row.get("self_status", "") or "").strip().lower()
    if own_status in ("out", "dtd", "doubtful", "injured"):
        return "BLOCK_SELF_STATUS"
    if row.get("leg_type") == "player_yes" and row.get("ask", 0.0) < ASK_FLOOR_PROT:
        return "BLOCK_R1_floor_96c"
    if not pregame_verified:
        return "V3_TIMING_UNVERIFIED"
    return "R1_PASS"


def gate_shadow(row: dict, pwf_open: float | None, book_open_nb: int) -> str:
    if row.get("is_floor_r1") or (
        row.get("leg_type") == "player_yes" and row.get("kalshi_ticker", "").endswith("*PROT")
        and row.get("ask", 0.0) >= ASK_FLOOR_PROT
    ):
        return "R1"
    if book_open_nb is None or book_open_nb < 2:
        return "NOT_EVALUATED_L2"
    if row.get("ask", 0.0) < BAND_LOW:
        return "LT90_BLOCK"
    state = v1_gate(pwf_open, row.get("ask", 0.0), book_open_nb)
    if state == "VET":
        return "V1_BLOCK"
    if state == "PASS":
        return "R2_KEPT"
    return "NOT_EVALUATED_L2"


def dabble_flag(row: dict, pwf_open: float | None, book_open_nb: int) -> str:
    status = str(row.get("self_status", "") or "").strip().lower()
    if status in ("out", "dtd", "doubtful", "injured"):
        return "SWAP_SELF_STATUS"
    if book_open_nb is None or book_open_nb < 2:
        return "SWAP_L2_UNEVALUATED"
    if v1_gate(pwf_open, row.get("ask", 0.0), book_open_nb) == "VET":
        return "SWAP_V1"
    return "OK"


def dabble_slip_check(legs: list[dict], pwf_by_ticker: dict | None = None,
                      books_by_ticker: dict | None = None) -> dict:
    if len(legs) != DABBLE_LEGS:
        raise ValueError("Dabble slips require exactly 16 legs")
    if any(r.get("sport") not in CORE_SPORTS for r in legs):
        raise ValueError("non-core sport")
    if len({r.get("sport") for r in legs}) != 1:
        raise ValueError("mixed-sport prototype slip rejected")
    if len({(r.get("player"), r.get("stat_family")) for r in legs if r.get("player")}) != len([r for r in legs if r.get("player")]):
        raise ValueError("duplicate player/family on slip")
    pwf_by_ticker = pwf_by_ticker or {}
    books_by_ticker = books_by_ticker or {}
    flags = []
    for r in legs:
        t = r["kalshi_ticker"]
        f = dabble_flag(r, pwf_by_ticker.get(t), books_by_ticker.get(t, 2))
        if f != "OK":
            flags.append({"ticker": t, "flag": f})
    return {"ok": len(flags) == 0, "flags": flags, "n_legs": len(legs)}


def placement_staleness_ok(*, ask_age_s: float, twin_age_s: float | None,
                           injury_age_s: float | None, minutes_to_tip: float) -> tuple[bool, list[str]]:
    if minutes_to_tip <= 0:
        return False, ["pregame"]
    reasons = []
    if ask_age_s > STALE_ASK_SECONDS:
        reasons.append("ask_age_gt_60s")
    if twin_age_s is not None and twin_age_s > STALE_TWIN_SECONDS:
        reasons.append("twin_age_gt_15m")
    if minutes_to_tip <= 120 and injury_age_s is not None and injury_age_s > STALE_INJURY_SECONDS:
        reasons.append("injury_age_gt_15m")
    return len(reasons) == 0, reasons


def prebet_audit(rows: list[dict], *, protected_picks: bool, relint_games: set[str],
                 stale: bool) -> str:
    if protected_picks is not True:
        return "BLOCK"
    if any(r.get("gate_live") != "R1_PASS" for r in rows):
        return "BLOCK"
    seen = set()
    for r in rows:
        key = (r.get("player"), r.get("fam") or r.get("stat_family"))
        if r.get("player") and key in seen:
            return "BLOCK"
        if r.get("player"):
            seen.add(key)
    if relint_games:
        return "REBUILD"
    if stale:
        return "RETRY_QUOTE"
    return "PASS"


def filter_partial_snapshots(snapshots: list[dict]) -> list[dict]:
    if not snapshots:
        return []
    counts = sorted(len(s.get("teams", {})) for s in snapshots)
    median = counts[len(counts) // 2]
    return [s for s in snapshots if len(s.get("teams", {})) >= median - 3]


def detect_returns(snapshots: list[dict]) -> list[dict]:
    snaps = filter_partial_snapshots(snapshots)
    events = []
    for i in range(len(snaps) - 2):
        current = {p for team, ps in snaps[i]["teams"].items() for p in ps}
        next1 = {p for team, ps in snaps[i + 1]["teams"].items() for p in ps}
        next2 = {p for team, ps in snaps[i + 2]["teams"].items() for p in ps}
        for team, ps in snaps[i]["teams"].items():
            for player, status in ps.items():
                if status in ("Out", "DTD") and player not in next1 and player not in next2:
                    events.append({"team": team, "player": player, "prior_status": status,
                                   "stamp_index": i + 1})
    return events


def relint_required(events: list[dict], *, teams: set[str], last_lint_ts: float, now: float) -> bool:
    for ev in events:
        ts = ev.get("ts")
        if ev.get("team") in teams and (ts is None or last_lint_ts < ts <= now):
            return True
    return False


def shadow_leg_v2(row: dict, *, pwf_open, book_open_nb, gate_live_state,
                  gate_shadow_state, dabble_flag_state, now, pregame_verified=True) -> dict:
    return {
        "schema": "cla799.live_sharp_leg.v2",
        "ticker": row["kalshi_ticker"], "side": row["side"], "sport": row["sport"],
        "d": row["date"], "g": row["game"], "fam": row["stat_family"],
        "rung_n": row.get("rung_n"), "player": row["player"],
        "ask_used": row["ask"], "book_open_nb": book_open_nb,
        "pwf_open": pwf_open,
        "v1_state": v1_gate(pwf_open, row["ask"], book_open_nb),
        "v1_missing": "open_books_lt2" if (book_open_nb or 0) < 2 else None,
        "steam_rescue_shadow": False, "steam_rescue_status": "KILLED_OOS_CLA799",
        "teammate_out_return_after_open": row.get("teammate_out_return_after_open", 0),
        "self_return_72h": row.get("self_return_72h", 0),
        "self_status": row.get("self_status", "Active"),
        "placement_ts": row.get("placement_ts", now),
        "trusted_tip": row.get("trusted_tip"),
        "pregame_verified": pregame_verified,
        "gate_live": gate_live_state,
        "gate_shadow": gate_shadow_state,
        "dabble_flag": dabble_flag_state,
        "selection_effect": "none_shadow_only",
        "would_order": False,
        "y": row.get("outcome_hit"),
    }


def choose_same_tier_replacement(candidates, *, sport, date, target_tier, capped_players):
    options = []
    for r in candidates:
        if r["sport"] != sport or r["date"] != date:
            continue
        if r.get("tier") != target_tier:
            continue
        if not r.get("player") or r["player"] in capped_players:
            continue
        if r.get("status", "Active") != "Active":
            continue
        options.append(r)
    if not options:
        raise ValueError("no same-tier replacement")
    options.sort(key=lambda r: (-r["mid"], r["width_c"], r["kalshi_ticker"]))
    return options[0]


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


def ledger_row(vid, label, kind, sport, split, metrics, *, note="", verdict="", selected=False):
    row = {k: "" for k in LEDGER_FIELDS}
    row.update(variant_id=vid, variant_label=label, kind=kind, sport=sport, split=split,
               notes=note, verdict=verdict, selected_on_train=selected)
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
    return row


def ticket_cf(ref, var):
    matched = sorted(set(ref) & set(var))
    if not matched:
        return {"matched": 0, "ref_hit": float("nan"), "var_hit": float("nan"), "delta": float("nan")}
    rh = mean(ref[d]["metrics"]["hit"] for d in matched)
    vh = mean(var[d]["metrics"]["hit"] for d in matched)
    return {"matched": len(matched), "ref_hit": rh, "var_hit": vh, "delta": vh - rh}


def leg_cf(ref_rows, var_rows):
    ref = {r["rid"]: r for r in ref_rows}
    var = {r["rid"]: r for r in var_rows}
    combined = dict(ref)
    combined.update(var)
    rm = sum(1 for rid in set(ref) - set(var) if combined[rid]["outcome_hit"] == 0.0)
    rw = sum(1 for rid in set(ref) - set(var) if combined[rid]["outcome_hit"] == 1.0)
    aw = sum(1 for rid in set(var) - set(ref) if combined[rid]["outcome_hit"] == 1.0)
    am = sum(1 for rid in set(var) - set(ref) if combined[rid]["outcome_hit"] == 0.0)
    return rm, rw, aw, am


RULE_VARIANTS = [
    ("REF_BAND", "base band 90<=ask<96, all widths", lambda r: r["base_band"]),
    ("V1_PROXY_VETO", "REF band + public V1-like width/mid guard (mid>ask-3c, width<=5)", lambda r: r["base_band"] and r["v1_proxy_keep"]),
    ("V1_PROXY_DROP", "REF band + public V1-like veto slice (mid<=ask-3c)", lambda r: r["base_band"] and r["v1_proxy_drop"]),
    ("BAND_FRESH", "REF band + freshness", lambda r: r["base_band"] and is_fresh(r)),
    ("BAND_WIDTH3", "REF band + width<=3c", lambda r: r["base_band"] and r["width_c"] <= 3),
    ("ASK95_STD_HIGH", "REF band + ask>=95c standard high-price", lambda r: r["base_band"] and r["ask"] >= 0.95),
    ("LOOSE_ALL_BASE", "all base asks 85-95 (no band)", lambda r: r["base_eligible"]),
]


def select_on_train(base, sport):
    train = [r for r in base if r["sport"] == sport and r["split"] == "train"]
    if not train:
        return None
    ref = [r for r in train if r["base_band"]]
    ref_m = compute_metrics(ref)
    if ref_m.get("n", 0) == 0:
        return None
    cands = []
    for vid, label, fn in RULE_VARIANTS:
        if vid in ("V1_PROXY_DROP",):
            continue
        sub = [r for r in train if fn(r)]
        m = compute_metrics(sub)
        if m["n"] < 200 or m["n_dates"] < 20 or m["n_games"] < 50 or m["calib_gap"] <= 0:
            continue
        if m["brier"] > ref_m["brier"]:
            continue
        cands.append((vid, m))
    if not cands:
        return None
    cands.sort(key=lambda x: (-x[1]["calib_gap"], x[1]["brier"], -x[1]["net_profit"], x[0]))
    return {"variant_id": cands[0][0], "metrics": cands[0][1]}


def main():
    path = locate_dataset()
    rows, audit = load_rows(path)
    base = [r for r in rows if r["base_eligible"]]
    research = [r for r in rows if r["research_eligible"]]
    print(f"data_path={path}")
    print(f"sha256={audit['sha256']} raw={audit['raw_rows']} base={audit['base']} base_band={audit['base_band']} v1_proxy_drop={audit['v1_proxy_drop']}")
    print(f"dates={audit['min_date']}..{audit['max_date']} sports={dict(audit['sports'])}")
    for k in ("out_of_core", "after_cutoff", "ticker_mismatch", "yes_props", "yes_missing_prot",
              "prot_tickers", "one_sided", "ask_outside", "nonpositive_age", "conflicts", "conflict_rows"):
        print(f"  {k}={audit[k]}")
    print(f"  yes_by_sport={dict(audit['yes_by_sport'])} yes_by_split={dict(audit['yes_by_split'])}")
    for sport in CORE_SPORTS:
        print(f"  base {sport}: " + " ".join(
            f"{sp}:{sum(1 for r in base if r['sport'] == sport and r['split'] == sp)}"
            for sp in ("train", "test", "holdout")
        ))

    selections = {s: select_on_train(base, s) for s in CORE_SPORTS}
    print("\ntrain selections:")
    for s in CORE_SPORTS:
        sel = selections[s]
        if sel:
            print(f"  {s}: {sel['variant_id']} [RESEARCH_ONLY]" if s in ("NCAAB",) else f"  {s}: {sel['variant_id']}")
            print(f"    {sel['metrics']}")
        else:
            print(f"  {s}: NONE")

    ledger = []
    print("\nrule metrics / two-sided counterfactuals (test + holdout):")
    for vid, label, fn in RULE_VARIANTS:
        for sport in CORE_SPORTS:
            sel_id = selections[sport]["variant_id"] if selections.get(sport) else None
            for split in ("train", "test", "holdout"):
                ref_sub = [r for r in base if r["sport"] == sport and r["split"] == split and r["base_band"]]
                sub = [r for r in base if r["sport"] == sport and r["split"] == split and fn(r)]
                m = compute_metrics(sub)
                rel = leg_cf(ref_sub, sub)
                verdict = "POSTMORTEM_RULE"
                if sel_id == vid:
                    verdict = "TRAIN_SELECTED_RESEARCH_ONLY" if split == "train" else "TRAIN_SELECTED_OOS_RESEARCH_ONLY"
                row = ledger_row(
                    vid, label, "leg_rule", sport, split, m,
                    note=f"cf removed_misses={rel[0]} removed_winners={rel[1]} added_winners={rel[2]} added_misses={rel[3]}",
                    verdict=verdict, selected=(sel_id == vid),
                )
                ledger.append(row)
                if vid in ("REF_BAND", "V1_PROXY_VETO", "V1_PROXY_DROP", "ASK95_STD_HIGH", "LOOSE_ALL_BASE") and split in ("test", "holdout") and m.get("n", 0) >= 50:
                    print(f"  {vid:18s} {sport:5s} {split:7s} n={m['n']:5d} hit={m['hit_rate']:.4f} ask={m['mean_ask']:.4f} "
                          f"p={m['mean_p']:.4f} gap={m['calib_gap']*100:+.2f}pp brier={m['brier']:.4f} "
                          f"profit={m['net_profit']*100:+.2f}pp tprof={m['t_profit']:+.2f} "
                          f"rmiss={rel[0]} rwin={rel[1]} awin={rel[2]} amiss={rel[3]}")

    # Family slices.
    family_defs = [
        ("PROP_CEILING_NO", "player NO props", "base", lambda r: r["leg_type"] == "player_no"),
        ("TAIL_TOTAL_NO", "tail-total NO boosters", "base", lambda r: r["leg_type"] == "game_total" and r["side"] == "no"),
        ("ALT_SPREAD_NO", "alt-spread NO boosters", "base", lambda r: r["leg_type"] == "game_team" and r["stat_family"] == "Spread" and r["side"] == "no"),
        ("PROT_YES_MISSING", "YES props missing *PROT research", "research", lambda r: r["leg_type"] == "player_yes"),
        ("PROT_FLOOR_R1", "R1 *PROT YES floor (ask>=.96)", "research", lambda r: r["is_floor_r1"]),
        ("RIGHT_TAIL_RESEARCH", "right-tail breakout YES research", "research", lambda r: r["leg_type"] == "player_yes" and r["ask"] >= 0.95),
        ("STD_PLAYER_HIGH_ASK", "standard player props ask>=.95", "base", lambda r: r["leg_type"].startswith("player_") and r["ask"] >= 0.95),
    ]
    print("\nfamily slices (test + holdout, n>=30):")
    for vid, label, uname, fn in family_defs:
        univ = research if uname == "research" else base
        for sport in CORE_SPORTS:
            for split in ("train", "test", "holdout"):
                sub = [r for r in univ if r["sport"] == sport and r["split"] == split and fn(r)]
                m = compute_metrics(sub)
                ledger.append(ledger_row(
                    vid, label, "family", sport, split, m,
                    verdict="RESEARCH_ONLY" if uname == "research" else "POSTMORTEM_FAMILY",
                ))
                if split in ("test", "holdout") and m.get("n", 0) >= 30:
                    print(f"  {vid:20s} {sport:5s} {split:7s} n={m['n']:5d} hit={m['hit_rate']:.4f} "
                          f"ask={m['mean_ask']:.4f} p={m['mean_p']:.4f} gap={m['calib_gap']*100:+.2f}pp "
                          f"brier={m['brier']:.4f} profit={m['net_profit']*100:+.2f}pp tprof={m['t_profit']:+.2f}")

    # Ticket proxies.
    ticket_defs = [
        ("T_REF_BAND_5", "REF band 5-leg ticket", lambda r: r["base_band"], 2),
        ("T_V1_VETO_5", "V1-like veto 5-leg ticket", lambda r: r["base_band"] and r["v1_proxy_keep"], 2),
        ("T_BAND_FRESH_5", "band+fresh 5-leg", lambda r: r["base_band"] and is_fresh(r), 2),
        ("T_ASK95_5", "band ask>=95c 5-leg", lambda r: r["base_band"] and r["ask"] >= 0.95, 2),
        ("T_LOOSE_ALL_5", "all base 5-leg (no band)", lambda r: r["base_eligible"], 2),
        ("T_UNCAPPED_5", "band 5-leg no per-game cap", lambda r: r["base_band"], 16),
    ]
    print("\n5-leg tickets (test + holdout):")
    ref_tickets = {}
    for vid, label, fn, cap in ticket_defs:
        for sport in CORE_SPORTS:
            for split in ("train", "test", "holdout"):
                subset = [r for r in base if r["sport"] == sport and r["split"] == split]
                tickets = build_tickets(subset, fn, 5, per_game_cap=cap)
                m = ticket_metrics_summary([v["metrics"] for v in tickets.values()])
                if vid == "T_REF_BAND_5":
                    ref_tickets[(sport, split)] = tickets
                cf = ticket_cf(ref_tickets.get((sport, split), {}), tickets) if tickets else {}
                ledger_row_out = ledger_row(
                    vid, label, "ticket_proxy", sport, split, m,
                    note=f"matched={cf.get('matched',0)} ref_hit={cf.get('ref_hit','')} var_hit={cf.get('var_hit','')} delta={cf.get('delta','')}",
                    verdict="TICKET_POSTMORTEM",
                )
                ledger.append(ledger_row_out)
                if split in ("test", "holdout") and m.get("n", 0) >= 3:
                    print(f"  {vid:18s} {sport:5s} {split:7s} n={m['n']:3d} hit={m['hit_rate']:.4f} "
                          f"p={m['mean_p']:.4f} profit={m['net_profit']*100:+.2f}pp tprof={m['t_profit']:+.2f} "
                          f"matched={cf.get('matched',0)}")

    # Multiplier efficiency grid.
    for size in (2, 3, 4, 5, 6, 8, 10, 16):
        for sport in CORE_SPORTS:
            for split in ("train", "test", "holdout"):
                subset = [r for r in base if r["sport"] == sport and r["split"] == split]
                tickets = build_tickets(subset, lambda r: r["base_band"], size, per_game_cap=2)
                m = ticket_metrics_summary([v["metrics"] for v in tickets.values()])
                ledger.append(ledger_row(
                    f"SIZE_{size}", f"band {size}-leg combo", "multiplier_efficiency", sport, split, m,
                    verdict="MULTIPLIER_DIAGNOSTIC",
                ))
    print("\nmultiplier efficiency (NCAAB test/holdout examples):")
    for row in ledger:
        if row["kind"] == "multiplier_efficiency" and row["sport"] == "NCAAB" and row["split"] in ("test", "holdout") and row["n"] not in ("", "0"):
            print(f"  {row['variant_id']:8s} {row['split']:7s} n={row['n']} hit={row['hit_rate']} "
                  f"p={row['mean_p']} profit={row['net_profit']}")

    # Dabble 16-leg proxies (Cla-799 dabble_slip_check: exact16, core6, no duplicate player/family).
    dabble_defs = [
        ("D16_REF", "Dabble 16-leg band+width<=5 cap2", lambda r: r["base_eligible"] and r["mid"] >= 0.90 and r["width_c"] <= 5, 2),
        ("D16_CAP1", "Dabble 16-leg cap1/game", lambda r: r["base_eligible"] and r["mid"] >= 0.90 and r["width_c"] <= 5, 1),
        ("D16_CAP3", "Dabble 16-leg cap3/game", lambda r: r["base_eligible"] and r["mid"] >= 0.90 and r["width_c"] <= 5, 3),
        ("D16_UNCAPPED", "Dabble 16-leg no per-game cap", lambda r: r["base_eligible"] and r["mid"] >= 0.90 and r["width_c"] <= 5, 16),
        ("D16_LOOSE_WIDE", "Dabble 16-leg allowing V1-wide (width>5)", lambda r: r["base_eligible"] and r["mid"] >= 0.90, 2),
    ]
    print("\nDabble 16-leg proxies (test + holdout):")
    for vid, label, fn, cap in dabble_defs:
        for sport in CORE_SPORTS:
            for split in ("train", "test", "holdout"):
                subset = [r for r in base if r["sport"] == sport and r["split"] == split]
                tickets = build_tickets(subset, fn, DABBLE_LEGS, per_game_cap=cap)
                # enforce check on each built slip
                for d, t in tickets.items():
                    dabble_slip_check(t["legs"])
                m = ticket_metrics_summary([v["metrics"] for v in tickets.values()])
                ledger.append(ledger_row(
                    vid, label, "dabble_proxy", sport, split, m,
                    note="exact16; core6; no duplicate player/family; $1 stake; not actual Dabble odds",
                    verdict="DABBLE_SHADOW_ONLY",
                ))
                if split in ("test", "holdout") and m.get("n", 0) >= 1:
                    print(f"  {vid:18s} {sport:5s} {split:7s} n={m['n']:3d} hit={m['hit_rate']:.4f} "
                          f"p={m['mean_p']:.4f} profit={m['net_profit']*100:+.2f}pp")

    # Audit counts on public fields (unavailable fields explicit).
    print("\npublic audit/proxy coverage:")
    print(f"  R1 *PROT YES ask>=.96 rows: {sum(r['is_floor_r1'] for r in rows)} (all missing PROT: {audit['yes_missing_prot']})")
    print(f"  base_band={audit['base_band']} v1_proxy_drop={audit['v1_proxy_drop']} "
          f"v1_proxy_keep={audit['base_band'] - audit['v1_proxy_drop']}")
    for sport in CORE_SPORTS:
        n_band = sum(r["base_band"] for r in base if r["sport"] == sport)
        n_drop = sum(r["base_band"] and r["v1_proxy_drop"] for r in base if r["sport"] == sport)
        print(f"  {sport}: band={n_band} v1_proxy_drop={n_drop}")
    print("  unavailable public fields: book_open_nb, pwf_open, close line, steam/last, injury snapshots, self_status, placement_ts")

    # Shadow fixture record.
    ex = next((r for r in base if r["split"] == "test" and r["sport"] == "NBA" and r["base_band"] and r["v1_proxy_keep"]), base[0])
    rec = shadow_leg_v2(
        ex, pwf_open=ex["mid"] - 0.01, book_open_nb=3,
        gate_live_state=gate_live(ex, 0.0), gate_shadow_state=gate_shadow(ex, ex["mid"] - 0.01, 3),
        dabble_flag_state=dabble_flag(ex, ex["mid"] - 0.01, 3), now=0.0,
    )
    print("\nshadow fixture example:", rec)

    with LEDGER_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=LEDGER_FIELDS, lineterminator="\n")
        writer.writeheader()
        for r in ledger:
            writer.writerow(r)
    print(f"\nwrote {LEDGER_PATH} rows={len(ledger)}")


if __name__ == "__main__":
    main()

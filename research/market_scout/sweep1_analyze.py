#!/usr/bin/env python3
"""Kalshi Market Scout sweep 1 analysis.

Prereg: research/market_scout/prereg_2026-12-01_sweep1.md
Read-only inputs. Writes only under research/market_scout/ and
/workspace/scratch/market_scout_2026-12-01.

Run: python3 research/market_scout/sweep1_analyze.py
"""
from __future__ import annotations

import json
import math
import os
import random
import re
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal, ROUND_CEILING
from pathlib import Path

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/market_scout"
SCRATCH = Path("/workspace/scratch/market_scout_2026-12-01")
OUT.mkdir(parents=True, exist_ok=True)
SCRATCH.mkdir(parents=True, exist_ok=True)

SEED = 20261201

# ---------------------------------------------------------------------------
# Fees (official July 7, 2026 schedule)
# fees = round_up(M * 0.07 * C * P * (1-P))
# ---------------------------------------------------------------------------

RATE = Decimal("0.07")


def _D(x) -> Decimal:
    if isinstance(x, Decimal):
        return x
    return Decimal(str(x))


def raw_fee(C, P, M=1) -> Decimal:
    C, P, M = _D(C), _D(P), _D(M)
    if P <= 0 or P >= 1 or C <= 0:
        return Decimal("0")
    return (RATE * M * C * P * (1 - P))


def ceil_places(x: Decimal, places: int) -> Decimal:
    q = Decimal(10) ** -places
    return _D(x).quantize(q, rounding=ROUND_CEILING)


def fee_ceil6(C, P, M=1) -> Decimal:
    return ceil_places(raw_fee(C, P, M), 6)


def fee_ceil_centicent(C, P, M=1) -> Decimal:
    return ceil_places(raw_fee(C, P, M), 4)


def fee_plus_cost_to_centicent(C, P, M=1) -> Decimal:
    cost = _D(C) * _D(P)
    total = (cost + raw_fee(C, P, M)).quantize(Decimal("0.0001"), rounding=ROUND_CEILING)
    return total - cost


def fee_repo_one_contract_ceil_cent_times_C(C, P, M=1) -> Decimal:
    p = _D(P)
    if not (0 < p < 1):
        return Decimal("0")
    per = (RATE * _D(M) * p * (1 - p) * 100).to_integral_value(rounding=ROUND_CEILING) / 100
    return per * _D(C)


def pdf_one_contract_table():
    """Official PDF 1-contract and 100-contract fee table (dollars)."""
    # From kalshi-fee-schedule.pdf (July 2026 / 7.7.26 update), fetched 2026-12-01
    one = {
        Decimal("0.01"): Decimal("0.01"),
        Decimal("0.05"): Decimal("0.01"),
        Decimal("0.10"): Decimal("0.01"),
        Decimal("0.15"): Decimal("0.01"),
        Decimal("0.20"): Decimal("0.02"),
        Decimal("0.25"): Decimal("0.02"),
        Decimal("0.30"): Decimal("0.02"),
        Decimal("0.35"): Decimal("0.02"),
        Decimal("0.40"): Decimal("0.02"),
        Decimal("0.45"): Decimal("0.02"),
        Decimal("0.50"): Decimal("0.02"),
        Decimal("0.55"): Decimal("0.02"),
        Decimal("0.60"): Decimal("0.02"),
        Decimal("0.65"): Decimal("0.02"),
        Decimal("0.70"): Decimal("0.02"),
        Decimal("0.75"): Decimal("0.02"),
        Decimal("0.80"): Decimal("0.02"),
        Decimal("0.85"): Decimal("0.01"),
        Decimal("0.90"): Decimal("0.01"),
        Decimal("0.95"): Decimal("0.01"),
        Decimal("0.99"): Decimal("0.01"),
    }
    hundred = {
        Decimal("0.01"): Decimal("0.07"),
        Decimal("0.05"): Decimal("0.34"),
        Decimal("0.10"): Decimal("0.63"),
        Decimal("0.15"): Decimal("0.90"),
        Decimal("0.20"): Decimal("1.12"),
        Decimal("0.25"): Decimal("1.32"),
        Decimal("0.30"): Decimal("1.47"),
        Decimal("0.35"): Decimal("1.60"),
        Decimal("0.40"): Decimal("1.68"),
        Decimal("0.45"): Decimal("1.74"),
        Decimal("0.50"): Decimal("1.75"),
        Decimal("0.55"): Decimal("1.74"),
        Decimal("0.60"): Decimal("1.68"),
        Decimal("0.65"): Decimal("1.60"),
        Decimal("0.70"): Decimal("1.47"),
        Decimal("0.75"): Decimal("1.32"),
        Decimal("0.80"): Decimal("1.12"),
        Decimal("0.85"): Decimal("0.90"),
        Decimal("0.90"): Decimal("0.63"),
        Decimal("0.95"): Decimal("0.34"),
        Decimal("0.99"): Decimal("0.07"),
    }
    return one, hundred


def price_bucket(p: float) -> str:
    if p < 0.01 or p > 0.99:
        return "out_of_range"
    if p < 0.20:
        return "L1_0.01-0.20"
    if p < 0.40:
        return "L2_0.20-0.40"
    if p < 0.60:
        return "mid_0.40-0.60"
    if p < 0.80:
        return "F1_0.60-0.80"
    if p < 0.90:
        return "F2_0.80-0.90"
    if p < 0.95:
        return "F3_0.90-0.95"
    return "F4_0.95-0.99"


def nlegs_bin(n: int) -> str:
    if n is None:
        return "unknown"
    if n <= 1:
        return "1"
    if n <= 9:
        return "2-9"
    if n <= 19:
        return "10-19"
    if n <= 29:
        return "20-29"
    if n <= 39:
        return "30-39"
    if n <= 49:
        return "40-49"
    return "50+"


def bootstrap_roi(pnls, costs, n_boot=2000, seed=SEED):
    """Event/ticket-level ROI bootstrap. pnls and costs aligned 1:1."""
    n = len(pnls)
    if n == 0:
        return None
    if n < 15:
        tot_p, tot_c = sum(pnls), sum(costs)
        point = tot_p / tot_c if tot_c else None
        return {"point": point, "lo": None, "hi": None, "unstable": True, "n": n}
    rng = random.Random(seed)
    stats = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        c = sum(costs[i] for i in idx)
        if c == 0:
            continue
        stats.append(sum(pnls[i] for i in idx) / c)
    stats.sort()
    if not stats:
        return None
    lo = stats[int(0.025 * (len(stats) - 1))]
    hi = stats[int(0.975 * (len(stats) - 1))]
    tot_p, tot_c = sum(pnls), sum(costs)
    return {"point": tot_p / tot_c if tot_c else None, "lo": lo, "hi": hi, "unstable": False, "n": n}


def fnum(x, nd=4):
    if x is None:
        return None
    if isinstance(x, Decimal):
        x = float(x)
    if isinstance(x, float):
        if math.isnan(x) or math.isinf(x):
            return None
        return round(x, nd)
    return x


# ---------------------------------------------------------------------------
# H0 + fee verification
# ---------------------------------------------------------------------------

def analyze_fees(fills):
    one, hundred = pdf_one_contract_table()
    pdf_check = {"one_contract": [], "hundred": []}
    # Which convention matches the 1-contract PDF table? ceil-to-cent of per-contract fee.
    for p, listed in one.items():
        got = {
            "listed": float(listed),
            "raw": float(raw_fee(1, p)),
            "ceil6": float(fee_ceil6(1, p)),
            "ceil_centicent": float(fee_ceil_centicent(1, p)),
            "fee_plus_cost_centicent": float(fee_plus_cost_to_centicent(1, p)),
            "repo_ceil_cent": float(fee_repo_one_contract_ceil_cent_times_C(1, p)),
        }
        pdf_check["one_contract"].append({"P": float(p), **got, "repo_matches_listed": got["repo_ceil_cent"] == float(listed)})
    for p, listed in hundred.items():
        got = {
            "listed": float(listed),
            "raw": float(raw_fee(100, p)),
            "ceil6": float(fee_ceil6(100, p)),
            "ceil_centicent": float(fee_ceil_centicent(100, p)),
            "fee_plus_cost_centicent": float(fee_plus_cost_to_centicent(100, p)),
            "repo_ceil_cent": float(fee_repo_one_contract_ceil_cent_times_C(100, p)),
        }
        # 100-contract table should match raw / micro-rounded, not 100 * 1-contract-cent
        pdf_check["hundred"].append({"P": float(p), **got})

    # Convention match rates vs PDF
    def match_rate(rows, key, listed_key="listed"):
        ok = sum(1 for r in rows if abs(r[key] - r[listed_key]) < 1e-9)
        return ok, len(rows)

    pdf_summary = {
        "one_contract_match": {k: match_rate(pdf_check["one_contract"], k) for k in
                               ["raw", "ceil6", "ceil_centicent", "fee_plus_cost_centicent", "repo_ceil_cent"]},
        "hundred_match": {k: match_rate(pdf_check["hundred"], k) for k in
                          ["raw", "ceil6", "ceil_centicent", "fee_plus_cost_centicent", "repo_ceil_cent"]},
    }

    # Real fills
    conventions = {
        "raw": raw_fee,
        "ceil6": fee_ceil6,
        "ceil_centicent": fee_ceil_centicent,
        "fee_plus_cost_centicent": fee_plus_cost_to_centicent,
        "repo_ceil_cent_times_C": fee_repo_one_contract_ceil_cent_times_C,
    }
    rows = []
    for f in fills:
        try:
            C = float(f["count_fp"])
            fee = float(f["fee_cost"])
            side = f.get("outcome_side") or f.get("side")
            if side == "yes":
                P = float(f["yes_price_dollars"])
            else:
                P = float(f["no_price_dollars"])
        except (TypeError, ValueError, KeyError):
            continue
        if C <= 0 or not (0 < P < 1):
            continue
        rec = {
            "ticker": f.get("ticker") or f.get("market_ticker"),
            "is_taker": bool(f.get("is_taker")),
            "action": f.get("action"),
            "side": side,
            "C": C,
            "P": P,
            "fee_recorded": fee,
            "created_time": f.get("created_time"),
        }
        for name, fn in conventions.items():
            est = float(fn(C, P, 1))
            rec[name] = est
            rec[f"abs_{name}"] = abs(est - fee)
        rows.append(rec)

    def summarize(name, subset):
        if not subset:
            return {"n": 0}
        abserrs = [r[f"abs_{name}"] for r in subset]
        within = lambda tol: sum(1 for e in abserrs if e <= tol)
        return {
            "n": len(subset),
            "mean_abs": fnum(sum(abserrs) / len(abserrs), 8),
            "median_abs": fnum(statistics.median(abserrs), 8),
            "max_abs": fnum(max(abserrs), 8),
            "n_within_0.000001": within(0.000001),
            "n_within_0.0001": within(0.0001),
            "n_within_0.01": within(0.01),
        }

    subsets = {
        "all": rows,
        "taker_buy": [r for r in rows if r["is_taker"] and r["action"] == "buy"],
        "taker_sell": [r for r in rows if r["is_taker"] and r["action"] == "sell"],
        "maker": [r for r in rows if not r["is_taker"]],
        "taker_buy_P_lt_0.05": [r for r in rows if r["is_taker"] and r["action"] == "buy" and r["P"] < 0.05],
        "taker_buy_P_ge_0.20": [r for r in rows if r["is_taker"] and r["action"] == "buy" and r["P"] >= 0.20],
    }
    fill_summary = {sname: {cname: summarize(cname, subset) for cname in conventions} for sname, subset in subsets.items()}

    # Pick the convention with best taker-buy match (mean abs, then within 1e-4)
    tb = fill_summary["taker_buy"]
    best = min(tb, key=lambda k: (tb[k].get("mean_abs") or 9, -(tb[k].get("n_within_0.0001") or 0)))

    # H0 table using the official order-level formula (ceil6 + raw) and 1-contract repo
    h0 = []
    for p in [0.01, 0.05, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 0.95, 0.99]:
        row = {"P": p}
        for C in (1, 10, 100, 500):
            raw = float(raw_fee(C, p))
            c6 = float(fee_ceil6(C, p))
            repo = float(fee_repo_one_contract_ceil_cent_times_C(C, p))
            cost = C * p + c6
            be = cost / C  # break-even hit rate for $1 settlement
            row[f"C{C}"] = {
                "fee_ceil6": fnum(c6, 6),
                "fee_raw": fnum(raw, 6),
                "fee_repo_1c_x_C": fnum(repo, 6),
                "fee_pct_of_price": fnum(100 * c6 / (C * p), 3) if p and C else None,
                "break_even_hit_rate": fnum(be, 6),
                "be_minus_P": fnum(be - p, 6),
            }
        h0.append(row)

    return {
        "pdf_summary": pdf_summary,
        "pdf_check": pdf_check,
        "best_fill_convention_taker_buy": best,
        "fill_summary": fill_summary,
        "n_fills_scored": len(rows),
        "h0_table": h0,
        "worst_taker_buy_mismatches": sorted(
            [r for r in rows if r["is_taker"] and r["action"] == "buy"],
            key=lambda r: -r[f"abs_{best}"],
        )[:8],
    }


# ---------------------------------------------------------------------------
# Load tickets / jsonl / legs
# ---------------------------------------------------------------------------

def load_json(path):
    return json.loads(Path(path).read_text())


def load_jsonl(path):
    rows = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def ticker_of(obj):
    return obj.get("ticker") or obj.get("market_ticker") or obj.get("market")


def normalize_ask(x):
    """Map recorded ask to dollars in (0,1). 91 or 91.0 → 0.91; 0.91 stays."""
    if x is None:
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(v) or v <= 0:
        return None
    if v > 1.0:
        # cents or percent
        if v <= 100:
            v = v / 100.0
        else:
            return None
    if v >= 1.0:
        return None
    return v


def extract_leg_ask(leg: dict):
    for k in (
        "yes_ask", "ask", "ask_now", "market_ask", "entry_ask", "ask_at_build",
        "ask_drafted", "live_ask", "scan_ask", "now_yes_ask", "yes_ask_cents",
        "price",
    ):
        if k in leg and leg[k] is not None:
            a = normalize_ask(leg[k])
            if a is not None:
                return a, k
    return None, None


def extract_leg_type(leg: dict) -> str:
    blob = " ".join(
        str(leg.get(k, "")) for k in
        ("market", "kind", "family", "stat", "strike", "leg", "title", "yes_sub_title",
         "selection", "market_type", "desc", "label")
    ).lower()
    ticker = str(leg.get("ticker") or leg.get("kalshi_ticker") or leg.get("market_ticker") or "")
    t = ticker.upper()
    if any(s in t for s in ("ATD", "ANYTD", "ANYTIMETD", "NFLATD", "TD-")) or "anytime" in blob and "td" in blob:
        side = str(leg.get("side") or "").lower()
        return "atd_no" if side in ("no", "n") or " no" in blob else "atd_yes"
    if "spread" in blob or "SPREAD" in t or "KXNXSPREAD" in t or "KXNFSPREAD" in t or "GAME-SPREAD" in t:
        return "alt_spread" if "alt" in blob else "spread"
    if "total" in blob or "TOTAL" in t or "OU" in blob or "over" in blob or "under" in blob:
        if "team total" in blob or "tt" == blob.strip():
            return "team_total"
        return "alt_total" if "alt" in blob else "total"
    if "moneyline" in blob or "ml" in blob.split() or re.search(r"\bml\b", blob) or "MONEYLINE" in t:
        return "moneyline"
    prop_toks = ("reb", "rebound", "point", "assist", "three", "yard", "reception", "rush",
                 "passing", "shot", "sog", "steal", "block", "pra", "prop", "pts", "ast")
    if any(s in blob for s in prop_toks) or any(s in t for s in ("REB", "PTS", "AST", "3PT", "YDS", "RUSH", "REC", "PASS", "SOG", "PRA")):
        return "player_prop"
    return "other"


def extract_game_key(leg: dict) -> str | None:
    for k in ("game", "event", "game_short", "event_id", "event_ticker"):
        v = leg.get(k)
        if v:
            return str(v)
    return None


def load_legs_file(rel):
    if not rel:
        return None, None
    p = Path(rel)
    if not p.is_absolute():
        p = ROOT / rel
    if not p.exists():
        return None, str(p)
    try:
        obj = json.loads(p.read_text())
    except Exception:
        return None, str(p)
    if isinstance(obj, list):
        legs = obj
    elif isinstance(obj, dict):
        legs = obj.get("legs") or obj.get("ticket") or obj.get("items")
        if isinstance(legs, dict):
            legs = list(legs.values())
    else:
        legs = None
    if not isinstance(legs, list):
        return None, str(p)
    return [x for x in legs if isinstance(x, dict)], str(p)


def merge_jsonl_by_ticker(combo_rows):
    by = defaultdict(dict)
    for c in combo_rows:
        t = ticker_of(c)
        if not t:
            continue
        acc = by[t]
        for k, v in c.items():
            if v is None or v == "":
                continue
            # prefer first non-null; keep legs_file / prod_ask if later also present
            if k not in acc or acc[k] in (None, ""):
                acc[k] = v
            elif k in ("prod_ask", "yes_price", "posted_mult", "quoted_mult", "legs_file", "size", "n_legs"):
                # keep existing; already have
                pass
        acc["_ticker"] = t
    return by


def analyze_combos(fills, settlements, orders, typed, combos, requote):
    jsonl_by = merge_jsonl_by_ticker(combos)
    # ticket-level from typed (source of truth for P&L, per risk report)
    tickets = []
    for t in typed:
        rec = dict(t)
        j = jsonl_by.get(t["ticker"], {})
        rec["jsonl"] = j
        rec["legs_file"] = j.get("legs_file") or t.get("legs_file")
        # prefer typed n_legs, else jsonl size/n_legs, else legs file length
        legs, legs_path = load_legs_file(rec.get("legs_file"))
        rec["legs"] = legs or []
        rec["legs_path"] = legs_path
        n = rec.get("n_legs")
        if n is None:
            n = j.get("n_legs") or j.get("size")
        if n is None and legs:
            n = len(legs)
        rec["n_legs_used"] = int(n) if n is not None else None
        # prod_ask from jsonl or computed
        prod = j.get("prod_ask")
        asks = []
        types = []
        games = []
        for leg in rec["legs"]:
            a, src = extract_leg_ask(leg)
            if a is not None:
                asks.append(a)
            types.append(extract_leg_type(leg))
            g = extract_game_key(leg)
            if g:
                games.append(g)
        rec["leg_asks"] = asks
        rec["n_asks"] = len(asks)
        rec["leg_types"] = types
        rec["n_games"] = len(set(games)) if games else None
        rec["max_legs_per_game"] = max(Counter(games).values()) if games else None
        computed = None
        if asks and rec["n_legs_used"] and len(asks) == rec["n_legs_used"]:
            computed = math.prod(asks)
        elif asks and rec["n_legs_used"] and len(asks) >= rec["n_legs_used"] * 0.9:
            computed = math.prod(asks)
        rec["prod_ask_jsonl"] = prod
        rec["prod_ask_computed"] = computed
        rec["prod_ask"] = prod if prod is not None else computed
        rec["entry_px"] = t.get("entry_px")
        rec["open_fee"] = t.get("open_fee")
        rec["open_cnt"] = t.get("open_cnt")
        rec["open_cost"] = t.get("open_cost")
        rec["stake"] = t.get("stake")
        rec["pnl"] = t.get("pnl")
        rec["won"] = t.get("won")
        rec["is_open"] = t.get("is_open")
        rec["is_combo"] = t.get("is_combo")
        if rec["prod_ask"] and rec["entry_px"] and rec["prod_ask"] > 0:
            rec["fill_over_prod"] = rec["entry_px"] / rec["prod_ask"]
        else:
            rec["fill_over_prod"] = None
        # all-in implied p = stake / max_payout = stake / open_cnt (YES pays $1/contract)
        if rec.get("stake") and rec.get("open_cnt"):
            rec["allin_implied_p"] = rec["stake"] / rec["open_cnt"]
        else:
            rec["allin_implied_p"] = None
        rec["leg_type_counts"] = dict(Counter(types))
        rec["posted_mult"] = j.get("posted_mult")
        rec["quoted_mult"] = j.get("quoted_mult") or (1 / rec["entry_px"] if rec.get("entry_px") else None)
        tickets.append(rec)

    def ticket_roi_block(subset, label):
        realized = [t for t in subset if t.get("pnl") is not None and not t.get("is_open")]
        pnls = [t["pnl"] for t in realized]
        costs = [t["stake"] for t in realized]
        wins = sum(1 for t in realized if t.get("won") is True)
        ci = bootstrap_roi(pnls, costs)
        # expected wins under fill price (market-implied joint at entry, ignoring correlation beyond the fill)
        exp_at_fill = sum(t["entry_px"] for t in realized if t.get("entry_px") is not None)
        n_with_px = sum(1 for t in realized if t.get("entry_px") is not None)
        exp_at_prod = sum(t["prod_ask"] for t in realized if t.get("prod_ask") is not None)
        n_with_prod = sum(1 for t in realized if t.get("prod_ask") is not None)
        markups = [t["fill_over_prod"] for t in realized if t["fill_over_prod"] is not None]
        return {
            "label": label,
            "n": len(subset),
            "n_realized": len(realized),
            "n_open": sum(1 for t in subset if t.get("is_open")),
            "wins": wins,
            "losses": sum(1 for t in realized if t.get("won") is False),
            "stake": fnum(sum(costs), 4),
            "pnl": fnum(sum(pnls), 4),
            "roi_after_fees": ci,
            "exp_wins_at_fill_px": fnum(exp_at_fill, 4) if n_with_px else None,
            "n_with_fill_px": n_with_px,
            "exp_wins_at_prod_ask": fnum(exp_at_prod, 6) if n_with_prod else None,
            "n_with_prod_ask": n_with_prod,
            "median_fill_over_prod": fnum(statistics.median(markups), 3) if markups else None,
            "mean_fill_over_prod": fnum(sum(markups) / len(markups), 3) if markups else None,
            "n_markup_ge_1_10": sum(1 for m in markups if m > 1.10),
            "n_with_markup": len(markups),
        }

    # H3a by n_legs bin, using realized + also all tickets with quote ratios
    by_bin = defaultdict(list)
    for t in tickets:
        by_bin[nlegs_bin(t.get("n_legs_used"))].append(t)

    h3a = {}
    for b, ts in sorted(by_bin.items()):
        markups = [t["fill_over_prod"] for t in ts if t.get("fill_over_prod")]
        quoteds = []
        for t in ts:
            if t.get("quoted_mult") and t.get("posted_mult") and t["posted_mult"]:
                quoteds.append(t["quoted_mult"] / t["posted_mult"])
            elif t.get("entry_px") and t.get("prod_ask") and t["entry_px"]:
                # posted_mult ≈ 1/prod_ask, quoted ≈ 1/entry
                quoteds.append(t["prod_ask"] / t["entry_px"])
        h3a[b] = {
            **ticket_roi_block(ts, b),
            "median_quoted_over_posted": fnum(statistics.median(quoteds), 3) if quoteds else None,
            "mean_quoted_over_posted": fnum(sum(quoteds) / len(quoteds), 3) if quoteds else None,
            "n_quote_ratio": len(quoteds),
            "median_fill_over_prod_all": fnum(statistics.median(markups), 3) if markups else None,
            "mean_fill_over_prod_all": fnum(sum(markups) / len(markups), 3) if markups else None,
            "n_fill_over_prod": len(markups),
        }

    plus = [t for t in tickets if (t.get("n_legs_used") or 0) >= 40]
    # Keep the risk-report type as a cross-check set
    plus_typed = [t for t in tickets if t.get("type") == "40plus_leg_alt_parlays"]

    h3c = {
        "recount_n_legs_ge_40": ticket_roi_block(plus, "n_legs>=40"),
        "risk_report_type_40plus": ticket_roi_block(plus_typed, "typed 40plus_leg_alt_parlays"),
        "decomposition": decompose_40(plus),
        "chronological_split": None,
    }
    # chronological 50/50 by first fill time
    real_plus = [t for t in plus if t.get("pnl") is not None and not t.get("is_open") and t.get("first")]
    real_plus.sort(key=lambda t: t["first"])
    if len(real_plus) >= 10:
        mid = len(real_plus) // 2
        h3c["chronological_split"] = {
            "first_half": ticket_roi_block(real_plus[:mid], "40+_first_half"),
            "second_half": ticket_roi_block(real_plus[mid:], "40+_second_half"),
        }

    # Other type blocks
    type_blocks = {}
    for typ, ts in groupby(tickets, lambda t: t.get("type") or "unknown").items():
        type_blocks[typ] = ticket_roi_block(ts, typ)

    h3b = analyze_requote(requote)

    # Settlements scalar / void observation
    void_obs = observe_voids(settlements, tickets)

    return {
        "n_typed": len(typed),
        "n_tickets_enriched": len(tickets),
        "n_jsonl_tickers": len(jsonl_by),
        "leg_count_known": sum(1 for t in tickets if t.get("n_legs_used") is not None),
        "h3a_by_nlegs": h3a,
        "h3b_requote": h3b,
        "h3c_40plus": h3c,
        "by_typed_type": type_blocks,
        "void_observations": void_obs,
        "plus_ticket_rows": [
            {
                "ticker": t["ticker"],
                "ticket_name": t.get("ticket_name"),
                "n_legs": t.get("n_legs_used"),
                "stake": fnum(t.get("stake"), 4),
                "pnl": fnum(t.get("pnl"), 4),
                "won": t.get("won"),
                "entry_px": fnum(t.get("entry_px"), 6),
                "prod_ask": fnum(t.get("prod_ask"), 8) if t.get("prod_ask") else None,
                "prod_ask_source": "jsonl" if t.get("prod_ask_jsonl") is not None else ("computed" if t.get("prod_ask_computed") is not None else None),
                "fill_over_prod": fnum(t.get("fill_over_prod"), 3),
                "allin_implied_p": fnum(t.get("allin_implied_p"), 6),
                "allin_mult": t.get("allin_mult"),
                "n_asks": t.get("n_asks"),
                "n_games": t.get("n_games"),
                "max_legs_per_game": t.get("max_legs_per_game"),
                "leg_type_counts": t.get("leg_type_counts"),
                "first": t.get("first"),
                "in_jsonl": t.get("in_jsonl"),
                "model_EV": t.get("model_EV"),
                "exp_miss": t.get("exp_miss"),
                "model_joint": fnum(t.get("model_joint"), 8) if t.get("model_joint") else None,
            }
            for t in plus
        ],
    }


def groupby(items, key):
    out = defaultdict(list)
    for x in items:
        out[key(x)].append(x)
    return out


def decompose_40(plus):
    realized = [t for t in plus if t.get("pnl") is not None and not t.get("is_open")]
    n = len(realized)
    # (1) maker price already implied a low joint — all-in implied p small
    # We report distribution of all-in implied p and expected wins; "low" is descriptive.
    implied = [t["allin_implied_p"] for t in realized if t.get("allin_implied_p")]
    # (2) maker markup vs prod_ask, threshold fill_yes > prod_ask * 1.10
    marked = [t for t in realized if t.get("fill_over_prod") is not None]
    markup_hit = [t for t in marked if t["fill_over_prod"] > 1.10]
    # (3) leg marginals — only if we have per-leg results (mostly we don't)
    n_legs_with_result_key = 0
    n_tickets_with_any_leg_result = 0
    type_hits = Counter(); type_n = Counter()
    for t in realized:
        has = False
        for leg in t.get("legs") or []:
            res = leg.get("result")
            if res not in (None, ""):
                has = True
                n_legs_with_result_key += 1
        if has:
            n_tickets_with_any_leg_result += 1
    # (4) correlation diagnostics: same-game stacking, expected wins vs observed
    same_game = [t for t in realized if (t.get("max_legs_per_game") or 0) >= 2]
    # (5) voids: payout not 0 or 1 * C when lost/won — look at payout_sett vs binary
    nonbinary = [t for t in realized if t.get("payout_sett") not in (0, 0.0, None) and t.get("won") is False]
    scalar_win = [t for t in realized if t.get("won") is not True and (t.get("payout_sett") or 0) > 0]

    exp_fill = sum(t["entry_px"] or 0 for t in realized)
    exp_prod = sum(t["prod_ask"] or 0 for t in realized if t.get("prod_ask") is not None)
    wins = sum(1 for t in realized if t.get("won") is True)

    return {
        "n_realized": n,
        "wins": wins,
        "median_allin_implied_p": fnum(statistics.median(implied), 6) if implied else None,
        "mean_allin_implied_p": fnum(sum(implied) / len(implied), 6) if implied else None,
        "max_allin_implied_p": fnum(max(implied), 6) if implied else None,
        "sum_allin_implied_p_equals_exp_wins_if_fill_is_fair": fnum(sum(implied), 4) if implied else None,
        "exp_wins_at_fill_px": fnum(exp_fill, 4),
        "exp_wins_at_prod_ask": fnum(exp_prod, 6),
        "observed_wins": wins,
        "n_with_prod_and_fill": len(marked),
        "n_markup_over_10pct": len(markup_hit),
        "fraction_markup_over_10pct": fnum(len(markup_hit) / len(marked), 3) if marked else None,
        "median_fill_over_prod": fnum(statistics.median([t["fill_over_prod"] for t in marked]), 3) if marked else None,
        "p90_fill_over_prod": fnum(sorted(t["fill_over_prod"] for t in marked)[max(0, int(0.9 * (len(marked) - 1)))], 3) if marked else None,
        "leg_results_available_tickets": n_tickets_with_any_leg_result,
        "leg_results_available_legs": n_legs_with_result_key,
        "n_tickets_with_2plus_legs_same_game": len(same_game),
        "median_max_legs_per_game": fnum(statistics.median([t["max_legs_per_game"] for t in realized if t.get("max_legs_per_game")]), 2) if any(t.get("max_legs_per_game") for t in realized) else None,
        "n_nonbinary_payout_on_loss": len(nonbinary),
        "n_positive_payout_without_win": len(scalar_win),
        "primary_cause_label": None,  # filled below
        "cause_notes": [],
    }


def analyze_requote(rows):
    """H3b: base vs variant quotes, and quoted_mult vs n_legs."""
    # Explicit sets
    set_comparisons = []
    for o in rows:
        sets = o.get("sets")
        if not isinstance(sets, dict) or len(sets) < 2:
            continue
        # identify base = fewest legs
        parsed = []
        for tag, s in sets.items():
            if not isinstance(s, dict):
                continue
            n = s.get("n_legs") or (len(s["legs"]) if isinstance(s.get("legs"), list) else None)
            parsed.append({
                "tag": tag,
                "n_legs": n,
                "quoted_mult": s.get("quoted_mult") or s.get("allin_mult"),
                "allin_mult": s.get("allin_mult"),
                "posted_mult": s.get("posted_mult"),
                "best_yes": s.get("best_yes") or s.get("best_yes_price"),
                "asks": s.get("asks"),
                "model_joint": s.get("model_joint") or s.get("joint_model_p_indep"),
            })
        parsed = [p for p in parsed if p["n_legs"] and p.get("quoted_mult")]
        if len(parsed) < 2:
            continue
        parsed.sort(key=lambda p: p["n_legs"])
        base = parsed[0]
        for var in parsed[1:]:
            ratio_q = var["quoted_mult"] / base["quoted_mult"] if base["quoted_mult"] else None
            # fair factor from posted or asks if present
            fair_posted = None
            if var.get("posted_mult") and base.get("posted_mult"):
                fair_posted = var["posted_mult"] / base["posted_mult"]
            set_comparisons.append({
                "source": o.get("source"),
                "ts": o.get("ts_pt") or o.get("ts_rfq"),
                "base_tag": base["tag"],
                "var_tag": var["tag"],
                "base_n": base["n_legs"],
                "var_n": var["n_legs"],
                "added": var["n_legs"] - base["n_legs"],
                "quoted_mult_ratio": fnum(ratio_q, 4),
                "posted_mult_ratio": fnum(fair_posted, 4),
                "quote_over_posted_factor": fnum(ratio_q / fair_posted, 4) if ratio_q and fair_posted else None,
                "base_quoted": fnum(base["quoted_mult"], 4),
                "var_quoted": fnum(var["quoted_mult"], 4),
            })

    # Records with n_legs + quoted_mult (single quotes)
    by_bin_q = defaultdict(list)
    safe_add_pairs = []
    # Group potential variant series by source + nearby time + increasing n_legs
    # Also parse tags like v5_+LONG, probe10, BIG40/BIG42, A10/A12/A14
    singles = []
    for o in rows:
        n = o.get("n_legs")
        qm = o.get("quoted_mult") or o.get("allin_mult") or o.get("allin_mult_est")
        pm = o.get("posted_mult")
        by = o.get("best_yes")
        if n and qm:
            singles.append({
                "source": o.get("source"),
                "tag": o.get("tag"),
                "n_legs": n,
                "quoted_mult": qm,
                "posted_mult": pm,
                "best_yes": by,
                "pct_of_posted": o.get("pct_of_posted") or o.get("filled_pct_of_posted") or o.get("allin_pct_of_posted"),
                "ts": o.get("ts_pt") or o.get("ts_rfq"),
            })
            if pm:
                by_bin_q[nlegs_bin(n)].append(qm / pm if pm else None)
            elif by and pm:
                pass

    bin_summary = {}
    for b, ratios in sorted(by_bin_q.items()):
        ratios = [r for r in ratios if r]
        if not ratios:
            continue
        bin_summary[b] = {
            "n": len(ratios),
            "median_quoted_over_posted": fnum(statistics.median(ratios), 3),
            "mean_quoted_over_posted": fnum(sum(ratios) / len(ratios), 3),
        }

    # pct_of_posted already on many rows
    pct_by_bin = defaultdict(list)
    for o in rows:
        n = o.get("n_legs")
        pct = o.get("pct_of_posted") or o.get("filled_pct_of_posted") or o.get("allin_pct_of_posted")
        if n and pct is not None:
            try:
                pct_by_bin[nlegs_bin(int(n))].append(float(pct))
            except (TypeError, ValueError):
                pass
    pct_summary = {}
    for b, vs in sorted(pct_by_bin.items()):
        pct_summary[b] = {
            "n": len(vs),
            "median_pct_of_posted": fnum(statistics.median(vs), 3),
            "mean_pct_of_posted": fnum(sum(vs) / len(vs), 3),
        }

    return {
        "n_requote_rows": len(rows),
        "n_explicit_set_comparisons": len(set_comparisons),
        "set_comparisons": set_comparisons,
        "quoted_over_posted_by_nlegs_from_singles": bin_summary,
        "pct_of_posted_by_nlegs": pct_summary,
        "n_singles_with_nlegs_and_quote": len(singles),
    }


def observe_voids(settlements, tickets):
    results = Counter(s.get("market_result") for s in settlements)
    values = Counter(s.get("value") for s in settlements)
    scalars = [s for s in settlements if s.get("market_result") == "scalar" or (s.get("value") not in (0, 100, 0.0, 100.0, None))]
    # revenue in cents per risk report
    positive_non_full = []
    for s in settlements:
        try:
            rev = float(s.get("revenue") or 0)
            val = s.get("value")
        except (TypeError, ValueError):
            continue
        if rev > 0 and val not in (100, 100.0):
            positive_non_full.append({
                "ticker": s.get("ticker"),
                "market_result": s.get("market_result"),
                "value": val,
                "revenue": rev,
                "yes_count": s.get("yes_count_fp"),
                "settled_time": s.get("settled_time"),
            })
    return {
        "n_settlements": len(settlements),
        "market_result_counts": dict(results),
        "value_counts": {str(k): v for k, v in values.items()},
        "n_scalar": len(scalars),
        "scalar_or_partial_rows": [
            {"ticker": s.get("ticker"), "market_result": s.get("market_result"),
             "value": s.get("value"), "revenue": s.get("revenue"),
             "yes_count_fp": s.get("yes_count_fp"), "settled_time": s.get("settled_time")}
            for s in (scalars + [s for s in settlements if s in []])  # scalars only
        ],
        "positive_revenue_not_full_yes": positive_non_full,
        "official_rule_note": (
            "Kalshi help center (Combos, fetched 2026-12-01): a combo pays the product of each "
            "leg's settlement value. A $0 leg zeroes the combo immediately. A DNP or cancelled "
            "leg does not void the ticket; it settles at the underlying market's last fair price "
            "(or other contract-terms value between $0 and $1), and the combo payout is multiplied "
            "by that value. Official source: https://help.kalshi.com/en/articles/13823820-combos"
        ),
    }


def main():
    fills = load_json(ROOT / "research/risk/raw/fills.json")
    settlements = load_json(ROOT / "research/risk/raw/settlements.json")
    orders = load_json(ROOT / "research/risk/raw/orders.json")
    typed = load_json(ROOT / "research/risk/typed_tickets.json")
    combos = load_jsonl(ROOT / "data/real_kalshi_combos.jsonl")
    requote = load_jsonl(ROOT / "research/bankroll_scaling/safe_leg_requote_log.jsonl")

    fee = analyze_fees(fills)
    # don't dump full pdf_check 1-contract details twice; keep summary + h0
    combos_out = analyze_combos(fills, settlements, orders, typed, combos, requote)

    # fill in primary cause after seeing numbers
    dec = combos_out["h3c_40plus"]["decomposition"]
    notes = []
    exp = dec.get("exp_wins_at_fill_px") or 0
    wins = dec.get("observed_wins") or 0
    frac_mu = dec.get("fraction_markup_over_10pct")
    if dec.get("n_with_prod_and_fill", 0) and frac_mu is not None and frac_mu >= 0.8:
        notes.append(
            "Maker fill yes was more than 10% worse than product-of-asks on a large majority of "
            "40+ tickets with both numbers; this is a pricing/markup fact, not yet a settlement-edge fact."
        )
    if exp is not None and exp < 1 and wins == 0:
        notes.append(
            f"At the fill yes price, expected wins across the 40+ sample are only {exp}; "
            "0 wins is not a statistically surprising ticket-hit shortfall versus the fill-implied joint. "
            "The 0-for-N record does not by itself prove makers or correlation caused 'extra' losses vs the fill."
        )
    if (dec.get("exp_wins_at_prod_ask") or 0) < 0.5:
        notes.append(
            "Product-of-asks implied even fewer expected wins than the fill prices; these tickets were "
            "lottery-priced on the board before any maker markup."
        )
    if dec.get("leg_results_available_tickets", 0) < 5:
        notes.append(
            "Per-leg settlements are largely missing from legs files, so H3c(3) leg-marginal hit rates "
            "and H3c(4) miss-clustering cannot be confirmed in this sweep."
        )
    # Primary label per prereg: only if one cause clearly dominates AND sample rule
    if frac_mu is not None and frac_mu >= 0.8 and dec.get("n_with_prod_and_fill", 0) >= 20:
        if exp is not None and exp < 1:
            dec["primary_cause_label"] = (
                "Maker markup vs prod_ask is widespread, BUT fill-implied expected wins are <1, "
                "so the 0-for-N record is mostly 'these were long-shot tickets' (cause 1), with "
                "cause 2 (markup) as a fill-quality / payout problem, not the reason they all lost."
            )
        else:
            dec["primary_cause_label"] = "Maker markup (cause 2) is the dominant measured shortfall vs prod_ask."
    else:
        dec["primary_cause_label"] = "No single cause confirmed under prereg rules; see notes."
    dec["cause_notes"] = notes

    out = {
        "generated_pt": datetime.now().strftime("%Y-%m-%d %H:%M:%S PT"),
        "prereg": "research/market_scout/prereg_2026-12-01_sweep1.md",
        "fees": {
            "best_fill_convention_taker_buy": fee["best_fill_convention_taker_buy"],
            "pdf_summary": fee["pdf_summary"],
            "fill_summary": fee["fill_summary"],
            "n_fills_scored": fee["n_fills_scored"],
            "h0_table": fee["h0_table"],
            "worst_taker_buy_mismatches": [
                {k: fnum(v, 8) if isinstance(v, float) else v
                 for k, v in r.items() if k in
                 ("ticker", "C", "P", "fee_recorded", "raw", "ceil6", "ceil_centicent",
                  "fee_plus_cost_centicent", "repo_ceil_cent_times_C", "is_taker", "action")}
                for r in fee["worst_taker_buy_mismatches"]
            ],
        },
        "combos": combos_out,
    }
    dest = OUT / "sweep1_results.json"
    dest.write_text(json.dumps(out, indent=2, default=str))
    scratch = SCRATCH / "sweep1_results.json"
    scratch.write_text(json.dumps(out, indent=2, default=str))
    print(f"Wrote {dest}")
    # Short stdout summary
    print("=== FEE CONVENTION ===")
    print("best taker-buy:", fee["best_fill_convention_taker_buy"])
    print("pdf one-contract match", fee["pdf_summary"]["one_contract_match"])
    print("pdf hundred match", fee["pdf_summary"]["hundred_match"])
    print("taker_buy summary", json.dumps(fee["fill_summary"]["taker_buy"], indent=2))
    print("=== H3C 40+ ===")
    print(json.dumps(combos_out["h3c_40plus"]["recount_n_legs_ge_40"], indent=2))
    print(json.dumps(combos_out["h3c_40plus"]["decomposition"], indent=2))
    print("=== H3A bins ===")
    for b, v in combos_out["h3a_by_nlegs"].items():
        print(b, {k: v[k] for k in
                  ("n_realized", "wins", "stake", "pnl", "median_fill_over_prod_all",
                   "n_fill_over_prod", "median_quoted_over_posted", "n_quote_ratio") if k in v})
    print("=== H3B ===")
    print("set comparisons", combos_out["h3b_requote"]["n_explicit_set_comparisons"])
    print("pct_of_posted", json.dumps(combos_out["h3b_requote"]["pct_of_posted_by_nlegs"], indent=2))
    print("voids", json.dumps(combos_out["void_observations"]["market_result_counts"], indent=2),
          "partial", combos_out["void_observations"]["positive_revenue_not_full_yes"])


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Exp 111 — Scouts 136/137 maker vs taker post-fill drift / CLV.

PREREG (declared before counting outcomes or computing any CLV):
  Paper only. Research only. Read-only on research/risk/raw/fills.json,
  research/risk/raw_live/fills.json, and research/risk/raw_historical/hist_fills.json
  (plus orders.json for maker-cost confirmation). No live placer change.
  Do not build any follow-Polymarket trigger, arb, or resting-bid bot.

  Hypothesis under test (from the scout, treating the cited papers as
  hypotheses, not facts): at the same model edge, resting (maker) fills
  differ from taker fills in post-fill drift / CLV.

  Gate, declared first: if the number of maker (is_taker=False) fills is
  too small to compare at matched model edge — especially if combo maker
  n=0 and single-leg maker n is tiny — the test is UNSCOREABLE and we
  stop. We do not force a CLV comparison on n=2.

  Known starting claim (to verify, not assume): 294/296 in
  research/risk/raw/fills.json are taker; 820/822 across full history;
  all 796 combo fills taker; no resting combo bids in captured history.

  Cited papers, treated as hypotheses only:
    SSRN 7170178 (uninformed makers −7.39c/contract)
    Becker SSRN 7217640 (makers +1.12%)
    arXiv 2502.18625 (maker fill likelihood negatively correlated with
    post-fill returns)
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path("/workspace/master-betting")
PATHS = {
    "raw": ROOT / "research/risk/raw/fills.json",
    "live": ROOT / "research/risk/raw_live/fills.json",
    "hist": ROOT / "research/risk/raw_historical/hist_fills.json",
}
ORDERS_RAW = ROOT / "research/risk/raw/orders.json"
OUT = ROOT / "research/strategy_lab/exp111_scout136_137_results.json"
PT = ZoneInfo("America/Los_Angeles")

COMBO_PREFIXES = {
    "KXMVECROSSCATEGORY",
    "KXMVECROSSCATEGORY0",
    "KXMVESPORTSMULTIGAMEEXTENDED",
    "KXMVECBCHAMPIONSHIP",
}


def prefix(t):
    return (t or "").split("-")[0]


def is_combo(f):
    return prefix(f.get("ticker") or f.get("market_ticker")) in COMBO_PREFIXES


def load_union():
    by_id = {}
    first_seen = Counter()
    per_file = {}
    for label, path in PATHS.items():
        fills = json.load(path.open())
        taker = sum(1 for f in fills if f.get("is_taker") is True)
        maker = sum(1 for f in fills if f.get("is_taker") is False)
        combo = [f for f in fills if is_combo(f)]
        per_file[label] = {
            "path": str(path.relative_to(ROOT)),
            "n": len(fills),
            "taker": taker,
            "maker": maker,
            "combo": len(combo),
            "combo_taker": sum(1 for f in combo if f.get("is_taker") is True),
            "combo_maker": sum(1 for f in combo if f.get("is_taker") is False),
            "t_min": min((f.get("created_time") or "") for f in fills) if fills else None,
            "t_max": max((f.get("created_time") or "") for f in fills) if fills else None,
        }
        for f in fills:
            k = f.get("fill_id") or f.get("trade_id")
            if k not in by_id:
                by_id[k] = f
                first_seen[label] += 1
    return list(by_id.values()), dict(first_seen), per_file


def to_pt(s):
    if not s:
        return None
    t = str(s)
    if t.endswith("Z"):
        t = t[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(t).astimezone(PT).isoformat()
    except ValueError:
        return s


def main():
    fills, first_seen, per_file = load_union()
    taker = [f for f in fills if f.get("is_taker") is True]
    maker = [f for f in fills if f.get("is_taker") is False]
    combo = [f for f in fills if is_combo(f)]
    single = [f for f in fills if not is_combo(f)]
    maker_rows = []
    for f in maker:
        maker_rows.append({
            "fill_id": f.get("fill_id"),
            "created_time": f.get("created_time"),
            "created_time_pt": to_pt(f.get("created_time")),
            "ticker": f.get("ticker"),
            "action": f.get("action"),
            "side": f.get("side"),
            "book_side": f.get("book_side"),
            "count_fp": f.get("count_fp"),
            "yes_price_dollars": f.get("yes_price_dollars"),
            "order_id": f.get("order_id"),
            "is_combo": is_combo(f),
        })
    times = sorted(f.get("created_time") or "" for f in fills)
    # IDEA-56 style on maker fills only (the limiting sample)
    maker_days = sorted({(to_pt(f.get("created_time")) or "")[:10] for f in maker})
    maker_tickers = {f.get("ticker") for f in maker}
    idea56 = {
        "date_min": maker_days[0] if maker_days else None,
        "date_max": maker_days[-1] if maker_days else None,
        "n_days": len(maker_days),
        "n_games": len(maker_tickers),  # one ticker / market per fill; not game-clustered events
        "too_short": len(maker_days) < 14,
        "note": "IDEA-56 line is on maker fills, the limiting arm. n_games here is distinct tickers.",
    }
    n_maker = len(maker)
    unscoreable = n_maker < 30 or sum(1 for f in maker if is_combo(f)) == 0 and n_maker < 30
    # declared gate: tiny maker n => UNSCOREABLE
    if n_maker < 30:
        verdict = "UNSCOREABLE"
        confidence = "high"
        reason = (
            f"Only {n_maker} maker (is_taker=False) fills exist in the union of captured fill history "
            f"({len(taker)}/{len(fills)} are taker). Combo maker fills: 0 of {len(combo)}. "
            "Cannot compare post-fill drift/CLV at matched model edge. No CLV is computed."
        )
    else:
        verdict = "NOT RUN"
        confidence = "low"
        reason = "Maker n cleared the gate; this script stops at the gate and does not compute CLV in this pass."

    # orders confirmation: maker fill cost on combos
    orders_note = None
    if ORDERS_RAW.exists():
        orders = json.load(ORDERS_RAW.open())
        maker_cost = [o for o in orders if float(o.get("maker_fill_cost_dollars") or 0) > 0]
        combo_maker_orders = [
            o for o in maker_cost
            if prefix(o.get("ticker")) in COMBO_PREFIXES
        ]
        orders_note = {
            "n_orders_raw": len(orders),
            "n_with_positive_maker_fill_cost": len(maker_cost),
            "n_combo_with_positive_maker_fill_cost": len(combo_maker_orders),
        }

    payload = {
        "exp": 111,
        "scouts": ["136", "137"],
        "generated_at_pt": datetime.now(PT).isoformat(),
        "claim_check": {
            "raw_fills_taker_over_n": f"{per_file['raw']['taker']}/{per_file['raw']['n']}",
            "raw_matches_known_294_296": per_file["raw"]["taker"] == 294 and per_file["raw"]["n"] == 296,
            "union_taker_over_n": f"{len(taker)}/{len(fills)}",
            "known_full_history_was": "820/822 (stale vs current live dump)",
            "union_combo_taker_over_n": f"{sum(1 for f in combo if f.get('is_taker'))}/{len(combo)}",
            "known_combo_was": "796 (stale vs +6 later live combo taker fills)",
            "combo_maker": sum(1 for f in combo if f.get("is_taker") is False),
            "resting_combo_bids_in_captured_fills": 0,
        },
        "per_file": per_file,
        "union": {
            "n": len(fills),
            "taker": len(taker),
            "maker": len(maker),
            "first_seen_from": first_seen,
            "t_min": times[0] if times else None,
            "t_max": times[-1] if times else None,
            "combo": len(combo),
            "combo_taker": sum(1 for f in combo if f.get("is_taker") is True),
            "combo_maker": sum(1 for f in combo if f.get("is_taker") is False),
            "single": len(single),
            "single_taker": sum(1 for f in single if f.get("is_taker") is True),
            "single_maker": sum(1 for f in single if f.get("is_taker") is False),
            "single_prefixes": dict(Counter(prefix(f.get("ticker") or f.get("market_ticker")) for f in single)),
        },
        "maker_fills": maker_rows,
        "orders_raw": orders_note,
        "idea56_maker_arm": idea56,
        "papers_treated_as_hypotheses_only": [
            "SSRN 7170178 uninformed makers -7.39c/contract",
            "Becker SSRN 7217640 makers +1.12%",
            "arXiv 2502.18625 maker fill likelihood negatively correlated with post-fill returns",
        ],
        "no_follow_polymarket_trigger_or_arb": True,
        "clv_computed": False,
        "verdict": verdict,
        "confidence": confidence,
        "verdict_reason": reason,
    }
    OUT.write_text(json.dumps(payload, indent=2, default=str) + "\n")
    print("EXP 111 scouts 136/137")
    print("raw", per_file["raw"]["taker"], "/", per_file["raw"]["n"])
    print("union", len(taker), "/", len(fills), "maker", len(maker))
    print("combo", len(combo), "combo_maker", sum(1 for f in combo if f.get("is_taker") is False))
    print("IDEA-56 maker arm", idea56)
    print("VERDICT", verdict, "confidence", confidence)
    print(reason)
    for r in maker_rows:
        print(" maker", r)
    print("wrote", OUT)


if __name__ == "__main__":
    main()

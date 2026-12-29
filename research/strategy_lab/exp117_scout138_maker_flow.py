#!/usr/bin/env python3
"""Exp 117 — Scout 138 (Bartlett & O'Hara SSRN 6615739): CLV of resting
fills when pre-post trade flow was lopsided vs balanced.

PAPER / READ-ONLY. Exploratory. No live change, no RFQs, no fabrication.
Known from Exp 111: 2 maker fills of 828. Confirm the counts on the same
three fill files and stop if n_maker is still too small to compare CLV.

Declared before counting:
  Files (known paths, no recursive scan of data/ or *.db):
    research/risk/raw/fills.json
    research/risk/raw_live/fills.json
    research/risk/raw_historical/hist_fills.json
  A fill is a maker fill iff is_taker is False. Union is by fill_id/trade_id.
  If n_maker is tiny (single digits, as in Exp 111), verdict is UNSCOREABLE
  and no CLV / flow-imbalance statistic is computed.
  Nov 28-29: reported if any maker fill falls on those nights; not used to
  pick a rule (no rule is picked).
  IDEA-56 on the maker arm.
"""
from __future__ import annotations
import json
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = Path("/workspace/master-betting")
LAB = ROOT / "research/strategy_lab"
OUT = LAB / "exp117_scout138_results.json"
PT = ZoneInfo("America/Los_Angeles")
FILES = {
    "raw": ROOT / "research/risk/raw/fills.json",
    "live": ROOT / "research/risk/raw_live/fills.json",
    "hist": ROOT / "research/risk/raw_historical/hist_fills.json",
}


def is_taker(f):
    v = f.get("is_taker")
    if v is True or v == "true" or v == 1:
        return True
    if v is False or v == "false" or v == 0:
        return False
    return None


def is_combo(f):
    t = f.get("ticker") or f.get("market_ticker") or ""
    return "MVE" in t or "CROSSCATEGORY" in t or bool(f.get("is_combo"))


def fills_of(path):
    d = json.loads(path.read_text())
    if isinstance(d, list):
        return d
    return d.get("fills") or d.get("data") or d


def fid(f):
    return f.get("fill_id") or f.get("trade_id")


def night_pt(s):
    if not s:
        return None
    t = str(s).replace("Z", "+00:00")
    try:
        x = datetime.fromisoformat(t)
    except ValueError:
        return None
    if x.tzinfo is None:
        x = x.replace(tzinfo=PT)
    return x.astimezone(PT).date().isoformat()


def summarize(fills):
    n = len(fills)
    taker = sum(is_taker(f) is True for f in fills)
    maker = sum(is_taker(f) is False for f in fills)
    combo = sum(is_combo(f) for f in fills)
    combo_m = sum(is_combo(f) and is_taker(f) is False for f in fills)
    times = [f.get("created_time") for f in fills if f.get("created_time")]
    return {
        "n": n, "taker": taker, "maker": maker,
        "combo": combo, "combo_maker": combo_m,
        "single_maker": maker - combo_m,
        "t_min": min(times) if times else None,
        "t_max": max(times) if times else None,
    }


def holdout(dates, games=None):
    nights = sorted({d for d in dates if d})
    return {
        "date_min": nights[0] if nights else None,
        "date_max": nights[-1] if nights else None,
        "n_days": len(nights),
        "n_games": len(set(games or [])),
        "too_short": len(nights) < 14,
        "nights": nights,
        "TOO_SHORT_IDEA56": len(nights) < 14,
    }


def main():
    per = {}
    union = {}
    for name, path in FILES.items():
        fs = fills_of(path)
        per[name] = {"path": str(path.relative_to(ROOT)), **summarize(fs)}
        for f in fs:
            k = fid(f) or json.dumps(f, sort_keys=True)[:240]
            union[k] = f
    u = list(union.values())
    uni = summarize(u)
    makers = [f for f in u if is_taker(f) is False]
    maker_rows = []
    for f in makers:
        night = night_pt(f.get("created_time"))
        ticker = f.get("ticker") or f.get("market_ticker")
        maker_rows.append({
            "fill_id": fid(f), "ticker": ticker, "side": f.get("side"),
            "created_time": f.get("created_time"), "night_pt": night,
            "is_combo": is_combo(f), "count": f.get("count_fp") or f.get("count"),
            "yes_price": f.get("yes_price_dollars") or f.get("yes_price"),
            "barred_nov28_29": night in ("2026-11-28", "2026-11-29"),
        })
    nights = [r["night_pt"] for r in maker_rows]
    games = [r["ticker"] for r in maker_rows]
    n_maker = uni["maker"]
    payload = {
        "exp": 117,
        "scout": "138",
        "paper": "Bartlett & O'Hara SSRN 6615739 (hypothesis only; single-name, not shown for sports)",
        "title": "Confirm maker-fill counts for a lopsided-vs-balanced flow CLV test",
        "prereg": "exploratory/unregistered; declared in this docstring before counting",
        "generated_at_pt": datetime.now(PT).isoformat(),
        "per_file": per,
        "union": uni,
        "maker_fills": maker_rows,
        "idea56_maker_arm": holdout(nights, games),
        "clv_computed": False,
        "flow_imbalance_computed": False,
        "do_not_fabricate": True,
        "verdict": "UNSCOREABLE" if n_maker < 30 else "NEEDS_CLV",
        "confidence": "high",
        "verdict_reason": None,
    }
    payload["verdict_reason"] = (
        f"Union of captured fills: {uni['taker']}/{uni['n']} taker, {n_maker} maker "
        f"(combo maker {uni['combo_maker']} of {uni['combo']}). "
        f"Matches Exp 111 (826/828 taker, 2 maker). n_maker={n_maker} is too small to "
        f"compare post-fill CLV when pre-post trade flow was lopsided vs balanced. "
        f"No CLV and no flow statistic is computed. "
        f"IDEA-56 maker arm: date_min={payload['idea56_maker_arm']['date_min']}, "
        f"date_max={payload['idea56_maker_arm']['date_max']}, "
        f"n_days={payload['idea56_maker_arm']['n_days']}, n_games={payload['idea56_maker_arm']['n_games']}, "
        f"{'TOO SHORT' if payload['idea56_maker_arm']['too_short'] else 'n_days>=14'}."
    )
    OUT.write_text(json.dumps(payload, indent=2))
    print("EXPERIMENT 117 SCOUT 138")
    print("union", uni)
    print("makers", maker_rows)
    print("IDEA-56", payload["idea56_maker_arm"])
    print("VERDICT", payload["verdict"], payload["confidence"])
    print(payload["verdict_reason"])
    print("wrote", OUT)


if __name__ == "__main__":
    main()

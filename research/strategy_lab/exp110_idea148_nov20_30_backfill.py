#!/usr/bin/env python3
"""Exp 110 — IDEA-148 read-only backfill of receipt fields for Nov 20-30 tickets.

PREREG / scope (declared before the pass):
  Paper only. Read-only on data/real_kalshi_combos.jsonl and data/real_bets
  receipts / legs. Writes ONLY under research/strategy_lab/. Does not edit
  the live ledger, data/, or the placer.

  Window: placed tickets with America/Los_Angeles night in
  2026-11-20 .. 2026-11-30 inclusive (Dec 1 already has the target fields
  and is out of scope).

  Recompute what is possible from frozen legs/receipts. Do not invent cal_p.
  A ticket-level cal_joint / cal_EV_filled is present only when every leg
  has an explicit cal_p/cal_use, or the receipt/jsonl already stores those
  cal fields. Raw-uncalibrated `p` is recorded as model_p (or raw_p) and
  is never copied into cal_p.

  Target fields (IDEA-148 spec):
    per-leg: ask, model_p, cal_p
    ticket:  ask_joint, cal_joint, model_joint, allin_mult, cal_EV_filled, label
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path("/workspace/master-betting")
JSONL = ROOT / "data/real_kalshi_combos.jsonl"
BETS = ROOT / "data/real_bets"
OUT = ROOT / "research/strategy_lab/exp110_idea148_nov20_30_backfill.json"

PT = ZoneInfo("America/Los_Angeles")
LO = date(2026, 11, 20)
HI = date(2026, 11, 30)


def _f(x):
    try:
        if x is None or x is False:
            return None
        v = float(x)
        if math.isnan(v) or math.isinf(v):
            return None
        return v
    except (TypeError, ValueError):
        return None


def _prod(xs):
    p = 1.0
    n = 0
    for x in xs:
        v = _f(x)
        if v is None:
            return None
        p *= v
        n += 1
    return p if n else None


def parse_dt_pt(s):
    if not s:
        return None
    t = str(s).strip()
    if t.endswith("Z"):
        t = t[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(t)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=PT)
    return dt.astimezone(PT)


def night_of(row, receipt=None):
    for src in (row, receipt or {}):
        for k in ("ts_pt", "placed_at_pt", "placed_at"):
            dt = parse_dt_pt(src.get(k))
            if dt:
                return dt.date()
    return None


def index_receipts():
    by_name, by_tag, by_oid, by_market = {}, defaultdict(list), {}, {}
    files = sorted(
        p for p in BETS.iterdir()
        if p.is_file() and "receipt" in p.name.lower() and p.suffix == ".json"
    )
    for p in files:
        try:
            d = json.load(p.open())
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(d, dict):
            continue
        rec = {"_path": str(p.relative_to(ROOT)), **d}
        by_name[p.name] = rec
        if d.get("tag"):
            by_tag[str(d["tag"])].append(rec)
        for k in ("order_id", "orderId"):
            if d.get(k):
                by_oid[str(d[k])] = rec
        if isinstance(d.get("order"), dict) and d["order"].get("order_id"):
            by_oid[str(d["order"]["order_id"])] = rec
        mkt = d.get("market")
        if not mkt and isinstance(d.get("rfq"), dict):
            mkt = d["rfq"].get("market_ticker")
        if mkt:
            by_market[str(mkt)] = rec
    return {"by_name": by_name, "by_tag": dict(by_tag), "by_oid": by_oid, "by_market": by_market}


def match_receipt(order, idx):
    oid = order.get("order_id") or order.get("id")
    if oid and str(oid) in idx["by_oid"]:
        return idx["by_oid"][str(oid)]
    tag = order.get("tag")
    if tag and tag in idx["by_tag"] and len(idx["by_tag"][tag]) == 1:
        return idx["by_tag"][tag][0]
    ident = str(order.get("id") or "")
    if ident:
        hits = [r for name, r in idx["by_name"].items() if ident in name]
        if len(hits) == 1:
            return hits[0]
        stem = re.sub(r"_20\d{6}$", "", ident)
        hits = [r for name, r in idx["by_name"].items() if stem and stem in name]
        if len(hits) == 1:
            return hits[0]
    lf = order.get("legs_file") or ""
    if lf:
        base = Path(lf).name
        for suf in ("_legs.json", ".json"):
            if base.endswith(suf):
                base = base[: -len(suf)]
                break
        hits = [r for name, r in idx["by_name"].items() if base and base in name]
        if len(hits) == 1:
            return hits[0]
        hits = [r for name, r in idx["by_name"].items() if base and base.replace("_legs", "") in name]
        if len(hits) == 1:
            return hits[0]
    mkt = order.get("market_ticker")
    if mkt and mkt in idx["by_market"]:
        return idx["by_market"][mkt]
    return None


def load_legs(order, receipt):
    legs = []
    if receipt and isinstance(receipt.get("legs"), list):
        legs = receipt["legs"]
    lf = order.get("legs_file")
    if not legs and lf:
        p = ROOT / lf if not str(lf).startswith("/") else Path(lf)
        if p.exists():
            try:
                raw = json.load(p.open())
            except (OSError, json.JSONDecodeError):
                raw = None
            if isinstance(raw, list):
                legs = raw
            elif isinstance(raw, dict):
                legs = raw.get("legs") or []
    if not legs and isinstance(order.get("legs"), list):
        legs = order["legs"]
    return legs or []


def leg_fields(lg):
    """Extract ask, model_p, cal_p without promoting raw p to cal_p."""
    ask = None
    ask_src = None
    for k in ("ask", "live_ask", "market_ask", "ask_now", "yes_ask", "market_ask_yes"):
        v = _f(lg.get(k)) if isinstance(lg, dict) else None
        if v is not None:
            ask, ask_src = v, k
            break
    # NO-side sometimes stores yes bid; only use explicit ask-like fields above.
    model_p, model_src = None, None
    # Prefer explicit model_p. Raw `p` is used only when p_method is not calibrated
    # and there is no model_p — recorded as model/raw, never as cal.
    for k in ("model_p", "raw_p"):
        v = _f(lg.get(k)) if isinstance(lg, dict) else None
        if v is not None:
            model_p, model_src = v, k
            break
    if model_p is None and isinstance(lg, dict) and lg.get("p") is not None:
        method = str(lg.get("p_method") or "").lower()
        if "calibrat" not in method:
            model_p, model_src = _f(lg.get("p")), "p(uncalibrated)"
    cal_p, cal_src = None, None
    if isinstance(lg, dict):
        method = str(lg.get("p_method") or "").lower()
        for k in ("cal_p", "cal_use", "p_cal"):
            v = _f(lg.get(k))
            if v is not None:
                cal_p, cal_src = v, k
                break
        # Only accept `p` as cal if p_method clearly says calibrated
        if cal_p is None and "calibrat" in method and "un" not in method:
            cal_p, cal_src = _f(lg.get("p")), "p(calibrated p_method)"
    missing = [n for n, v in (("ask", ask), ("model_p", model_p), ("cal_p", cal_p)) if v is None]
    return {
        "ticker": (lg or {}).get("ticker") if isinstance(lg, dict) else None,
        "side": (lg or {}).get("side") if isinstance(lg, dict) else None,
        "game": (lg or {}).get("game") if isinstance(lg, dict) else None,
        "ask": ask,
        "ask_src": ask_src,
        "model_p": model_p,
        "model_p_src": model_src,
        "cal_p": cal_p,
        "cal_p_src": cal_src,
        "p_method": (lg or {}).get("p_method") if isinstance(lg, dict) else None,
        "missing": missing,
    }


def allin_mult(order, receipt, stake):
    rec = receipt or {}
    for src in (rec, order):
        for k in ("filled_allin_mult", "payout_multiple_allin"):
            v = _f(src.get(k))
            if v and v > 0:
                return v, k
    payout = _f(rec.get("payout_if_win") or rec.get("max_payout") or order.get("max_payout"))
    if payout and stake and stake > 0:
        return payout / stake, "payout_if_win/stake"
    for src in (rec, order):
        for k in ("allin_mult", "mult_all_in", "multiplier"):
            v = _f(src.get(k))
            if v and v > 0:
                return v, k
    return None, None


def stored_ticket_field(order, receipt, keys):
    for src, label in ((order, "order"), (receipt or {}, "receipt")):
        for k in keys:
            v = _f(src.get(k))
            if v is not None:
                return v, f"{label}.{k}"
    return None, None


def main():
    orders, n_jsonl = [], 0
    with JSONL.open() as f:
        for line in f:
            if not line.strip():
                continue
            n_jsonl += 1
            r = json.loads(line)
            if r.get("event") == "settlement":
                continue
            orders.append(r)
    idx = index_receipts()
    tickets = []
    for o in orders:
        rec = match_receipt(o, idx)
        night = night_of(o, rec)
        if night is None or night < LO or night > HI:
            continue
        legs_raw = load_legs(o, rec)
        stake = _f(o.get("stake_allin") or o.get("stake"))
        if stake is None and rec is not None:
            stake = _f(rec.get("stake_allin") or rec.get("stake") or rec.get("est_allin"))
        legs = [leg_fields(lg) for lg in legs_raw]
        ask_joint_prod = _prod(lg["ask"] for lg in legs) if legs and all(lg["ask"] is not None for lg in legs) else None
        model_joint_prod = _prod(lg["model_p"] for lg in legs) if legs and all(lg["model_p"] is not None for lg in legs) else None
        cal_joint_prod = _prod(lg["cal_p"] for lg in legs) if legs and all(lg["cal_p"] is not None for lg in legs) else None

        ask_joint, ask_j_src = stored_ticket_field(o, rec, ("ask_joint", "market_joint", "prod_ask"))
        if ask_joint is None and ask_joint_prod is not None:
            ask_joint, ask_j_src = ask_joint_prod, "prod(leg.ask)"
        elif ask_joint_prod is not None and ask_joint is None:
            pass

        model_joint, model_j_src = stored_ticket_field(o, rec, ("model_joint", "joint_model", "model_joint_p"))
        if model_joint is None and model_joint_prod is not None:
            model_joint, model_j_src = model_joint_prod, "prod(leg.model_p)"

        cal_joint, cal_j_src = stored_ticket_field(o, rec, ("cal_joint", "cal_joint_p"))
        if cal_joint is None and cal_joint_prod is not None:
            cal_joint, cal_j_src = cal_joint_prod, "prod(leg.cal_p)"

        mult, mult_src = allin_mult(o, rec, stake)
        stored_ev, stored_ev_src = stored_ticket_field(o, rec, ("cal_EV_filled", "cal_EV"))
        cal_ev, cal_ev_src = None, None
        if cal_joint is not None and mult is not None:
            cal_ev, cal_ev_src = cal_joint * mult, f"cal_joint*allin_mult({mult_src})"
        elif stored_ev is not None and stored_ev_src and "cal_EV_filled" in stored_ev_src:
            cal_ev, cal_ev_src = stored_ev, stored_ev_src

        label = o.get("label") or (rec or {}).get("label") or o.get("tag") or o.get("source")
        missing = []
        if not legs:
            missing.append("legs")
        if ask_joint is None:
            missing.append("ask_joint")
        if model_joint is None:
            missing.append("model_joint")
        if cal_joint is None:
            missing.append("cal_joint")
        if mult is None:
            missing.append("allin_mult")
        if cal_ev is None:
            missing.append("cal_EV_filled")
        if not label:
            missing.append("label")
        n_legs_missing_cal = sum(1 for lg in legs if lg["cal_p"] is None)
        n_legs_missing_ask = sum(1 for lg in legs if lg["ask"] is None)
        n_legs_missing_model = sum(1 for lg in legs if lg["model_p"] is None)
        tickets.append({
            "key": o.get("id") or o.get("tag") or o.get("order_id"),
            "night": str(night),
            "label": label,
            "source": o.get("source"),
            "stake": stake,
            "n_legs": len(legs),
            "receipt": None if rec is None else rec.get("_path"),
            "legs_file": o.get("legs_file"),
            "ask_joint": ask_joint,
            "ask_joint_src": ask_j_src,
            "model_joint": model_joint,
            "model_joint_src": model_j_src,
            "cal_joint": cal_joint,
            "cal_joint_src": cal_j_src,
            "allin_mult": mult,
            "allin_mult_src": mult_src,
            "cal_EV_filled": cal_ev,
            "cal_EV_filled_src": cal_ev_src,
            "stored_cal_EV_filled": stored_ev if stored_ev_src and "cal_EV_filled" in (stored_ev_src or "") else None,
            "n_legs_missing_ask": n_legs_missing_ask,
            "n_legs_missing_model_p": n_legs_missing_model,
            "n_legs_missing_cal_p": n_legs_missing_cal,
            "missing_ticket_fields": missing,
            "legs": legs,
        })

    def count_has(field):
        return sum(1 for t in tickets if t.get(field) is not None)

    complete = [t for t in tickets if not t["missing_ticket_fields"]]
    payload = {
        "exp": 110,
        "idea": "IDEA-148",
        "generated_at_pt": datetime.now(PT).isoformat(),
        "window": "2026-11-20..2026-11-30",
        "n_jsonl_rows_seen": n_jsonl,
        "n_tickets": len(tickets),
        "counts": {
            "n_tickets": len(tickets),
            "n_with_legs": sum(1 for t in tickets if t["n_legs"] > 0),
            "n_without_legs": sum(1 for t in tickets if t["n_legs"] == 0),
            "n_with_receipt": sum(1 for t in tickets if t["receipt"]),
            "n_with_label": sum(1 for t in tickets if t["label"]),
            "n_with_ask_joint": count_has("ask_joint"),
            "n_with_model_joint": count_has("model_joint"),
            "n_with_cal_joint": count_has("cal_joint"),
            "n_with_allin_mult": count_has("allin_mult"),
            "n_with_cal_EV_filled": count_has("cal_EV_filled"),
            "n_ticket_fields_complete": len(complete),
            "n_missing_cal_EV_filled": sum(1 for t in tickets if t["cal_EV_filled"] is None),
            "n_any_leg_missing_cal_p": sum(1 for t in tickets if t["n_legs"] and t["n_legs_missing_cal_p"]),
            "n_any_leg_missing_ask": sum(1 for t in tickets if t["n_legs"] and t["n_legs_missing_ask"]),
            "n_any_leg_missing_model_p": sum(1 for t in tickets if t["n_legs"] and t["n_legs_missing_model_p"]),
        },
        "missing_field_histogram": dict(Counter(f for t in tickets for f in t["missing_ticket_fields"])),
        "nights": dict(Counter(t["night"] for t in tickets)),
        "tickets": tickets,
        "note": (
            "Read-only research backfill. Not written into data/ or the live ledger. "
            "cal_joint/cal_EV_filled are missing when frozen legs have no cal_p "
            "(typical p_method=raw-uncalibrated). Do not treat market_joint*allin_mult as cal_EV_filled."
        ),
    }
    OUT.write_text(json.dumps(payload, indent=2, default=str) + "\n")
    print("EXP 110 IDEA-148 backfill")
    print("n_tickets", payload["counts"]["n_tickets"])
    for k, v in payload["counts"].items():
        print(f"  {k}: {v}")
    print("missing histogram", payload["missing_field_histogram"])
    print("nights", payload["nights"])
    print("wrote", OUT)


if __name__ == "__main__":
    main()

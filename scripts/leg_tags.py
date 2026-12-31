"""BP-93: logging-only tags and multiplier fields. Never mutate placement inputs."""
from __future__ import annotations

import json
import math
import os
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

REPO_ROOT = Path(__file__).resolve().parents[1]
PT = ZoneInfo("America/Los_Angeles")

SPORT_PREFIXES = (
    ("KXNBA", "NBA"),
    ("KXNHL", "NHL"),
    ("KXNFL", "NFL"),
    ("KXNCAAMB", "NCAAB"),
    ("KXNCAAF", "NCAAF"),
)


def tag_leg(leg):
    """Return a logged copy of a leg with ticker-derived protected and sport tags."""
    if not isinstance(leg, Mapping):
        return leg
    d = dict(leg)
    ticker = d.get("ticker") or d.get("market_ticker") or d.get("event_ticker") or ""
    series = str(ticker).strip().split("-", 1)[0].upper()
    d["protected"] = "PROT" in series
    d["sport"] = next((name for prefix, name in SPORT_PREFIXES if series.startswith(prefix)), "OTHER")
    return d


def tag_logged_row(row):
    """Tag post-fill leg dictionaries on a copy of a receipt or JSONL row."""
    out = dict(row)
    for key in ("legs", "combo_selected"):
        legs = out.get(key)
        if isinstance(legs, (list, tuple)):
            out[key] = [tag_leg(leg) for leg in legs]
    return out


def _round(value, digits=4):
    if value is None:
        return None
    value = float(value)
    return round(value, digits) if math.isfinite(value) else None


def build_rinser_receipt(res, best):
    """Add the same multiplier fields used by the fast placer to a Rinser receipt."""
    from scripts import requote_loop as rq

    legs = []
    for leg in res.get("legs") or []:
        d = dict(leg)
        if d.get("side_ask") is None:
            d["side_ask"] = rq.side_ask_of(d)
        legs.append(tag_leg(d))
    posted = rq.posted_multiplier(legs)
    fair = float(best["fair_mult"]) if best and best.get("fair_mult") else posted
    filled = bool(res.get("placed")) and bool(best)
    fill = best.get("fill_mult") if filled else None
    ratio = (fill / fair) if fill is not None and fair else None
    out = tag_logged_row(dict(res, legs=legs))
    out.update(
        posted_mult=_round(posted, 2),
        fair_mult=_round(fair),
        fill_mult=_round(fill),
        fill_over_fair=_round(ratio),
    )
    return out


def build_rinser_combo_row(receipt, *, placer, now=None):
    """Build a combo_fill row from an enriched Rinser receipt."""
    from scripts.place_combo import build_combo_fill_row

    now = (now or datetime.now(PT)).astimezone(PT)
    legs = [tag_leg(l) for l in receipt.get("legs") or []]
    fills = receipt.get("fills") or []
    orders = receipt.get("orders") or []
    fees = sum(float(f.get("fee_cost") or 0) for f in fills)
    protected = sum(bool(l.get("protected")) for l in legs if isinstance(l, Mapping))
    row = {
        "event": "combo_fill",
        "ticket": receipt["label"],
        "ticket_id": receipt["label"],
        "tag": receipt["label"],
        "slate_date": now.date().isoformat(),
        "ts_pt": now.isoformat(),
        "placer": placer,
        "ticker": receipt.get("market_ticker"),
        "market_ticker": receipt.get("market_ticker"),
        "target_multiple": 0.0,
        "requested_stake": receipt.get("stake"),
        "fee": round(fees, 4),
        "balance_before": receipt.get("balance_before"),
        "balance_after": receipt.get("balance_after"),
        "decision": "PLACED" if receipt.get("placed") else "not_filled",
        "placed": bool(receipt.get("placed")),
        "live": True,
        "rfq_id": receipt.get("rfq_id"),
        "api_check": receipt.get("api_check"),
        "card_dropped": receipt.get("card_dropped") or [],
        "prot_legs": protected,
        "protected_picks": protected > 0,
    }
    for key in ("posted_mult", "fair_mult", "fill_mult", "fill_over_fair"):
        row[key] = receipt.get(key)
    if receipt.get("fill_mult") is not None:
        row["fill_multiple"] = round(receipt["fill_mult"], 2)
    full = build_combo_fill_row(
        row, legs=legs, ticket_id=receipt["label"], placer=placer,
        chosen_quote=receipt.get("chosen_quote"),
        order=orders[0] if orders else None, fills=fills, now=now,
    )
    for key in ("posted_mult", "fair_mult", "fill_mult", "fill_over_fair"):
        full[key] = receipt.get(key)
    return tag_logged_row(full)


def write_rinser_logs(receipt, row=None, *, directory, combos_path=None, real_bets_dir=None):
    """Save the script receipt and, for a filled ticket, the permanent receipt and JSONL."""
    directory = Path(directory)
    (directory / ("result_%s.json" % receipt["label"])).write_text(
        json.dumps(receipt, indent=1, default=str))
    if row is None or not receipt.get("placed"):
        return
    from scripts.place_combo import append_combo_row

    try:
        if real_bets_dir is None and os.environ.get("PYTEST_CURRENT_TEST"):
            raise RuntimeError("refusing to write data/real_bets under pytest")
        rb = Path(real_bets_dir) if real_bets_dir is not None else REPO_ROOT / "data" / "real_bets"
        rb.mkdir(parents=True, exist_ok=True)
        (rb / ("%s_%s.json" % (row["slate_date"], row["ticket"]))).write_text(
            json.dumps(row, indent=1, default=str))
    except Exception as exc:  # The bet is already placed; preserve the local receipt.
        print("real_bets logging failed: %s: %s" % (type(exc).__name__, exc))
    try:
        append_combo_row(row, path=combos_path, ticket_id=row["ticket"], placer=row["placer"])
    except Exception as exc:
        print("combo row append failed: %s: %s" % (type(exc).__name__, exc))

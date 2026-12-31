"""CLA-937 combo eligibility lint (shadow prototype).

NOT EXECUTED: python3 needs approval in the research runner, so this file has
never been run. First step for whoever picks it up:

    python3 cla937_combo_lint.py --selftest      # must print "selftest ok"

Pure functions only. No network, no database, no order or RFQ. It never edits
a ticket; it returns one shadow row per leg (schema cla937.combo_lint.v1).

Rule codes follow report section 11.2.
"""
from __future__ import annotations

import json
import re
import sys
from typing import Any, Dict, List, Optional

SCHEMA = "cla937.combo_lint.v1"
CORE6 = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
# GB-145 list plus the four series CLA-171 added.
YES_ONLY = {
    "KXNBAGAME", "KXNBA1H", "KXNBA1Q", "KXNBARACE", "KXNCAAWBGAME",
    "KXNCAAMB1H", "KXNCAAF", "KXNCAAFFINALIST", "KXNCAAFSF",
}
_PREFIXES = ("NCAAMB", "NCAAWB", "NCAAF", "NBA", "NFL", "NHL", "MLB")
WIDTH_MAX_C = 5          # tight book
TIER_FLOOR = 0.90        # 90% tier
LOW_LIFT_ASK = 0.985     # 99c legs


def series_of(ticker: str) -> str:
    return ticker.split("-")[0]


def is_prot(series: str) -> bool:
    # Test the series only: a player code such as PROTAS also holds "PROT".
    return series.endswith("PROT")


def sport_of(series: str) -> str:
    if series.startswith("KXNBA"):
        return "NBA"
    if series.startswith("KXNFL"):
        return "NFL"
    if series.startswith("KXNHL"):
        return "NHL"
    if series.startswith("KXNCAAF"):
        return "NCAAF"
    if series.startswith("KXNCAAMB") or series.startswith("KXNCAAWB"):
        return "NCAAB"
    if series.startswith("KXMLB"):
        return "MLB"
    return "OTHER"


def fam_of(series: str) -> str:
    s = re.sub(r"^KX", "", series)
    if s.endswith("PROT"):
        s = s[: -len("PROT")]
    for p in _PREFIXES:
        if s.startswith(p):
            s = s[len(p):]
            break
    return s


def kind_of(series: str) -> str:
    f = fam_of(series)
    if "TOTAL" in f or "SPREAD" in f or "WINMARGIN" in f:
        return "line"
    if f in ("GAME", "1H", "1Q", "1P"):
        return "ml"
    return "prop"


def width_c(ask: Optional[float], bid: Optional[float]) -> Optional[int]:
    if ask is None or bid is None or bid <= 0:
        return None
    return int(round((ask - bid) * 100))


def own_mid(ask: Optional[float], bid: Optional[float]) -> Optional[float]:
    if ask is None or bid is None or bid <= 0:
        return None
    return (ask + bid) / 2.0


def twin_ticker(ticker: str) -> str:
    return ticker.replace("PROT-", "-", 1)


def lint_leg(
    leg: Dict[str, Any],
    known_series: Optional[set] = None,
    twin_quote: Optional[Dict[str, Any]] = None,
    now_epoch: Optional[float] = None,
) -> Dict[str, Any]:
    """leg: {ticker, side, ask, bid, start_epoch?, quote_age_s?}.

    twin_quote: {ask, bid, age_s} for the standard twin, or None.
    Returns the shadow row. Never raises on a missing quote.
    """
    ticker = leg["ticker"]
    side = leg.get("side", "yes")
    ask = leg.get("ask")
    bid = leg.get("bid")
    ser = series_of(ticker)
    sp = sport_of(ser)
    kd = kind_of(ser)
    prot = is_prot(ser)
    flags: List[str] = []
    route: Optional[str] = None

    if known_series is not None and ser not in known_series:
        flags.append("L1")
    if sp not in CORE6:
        flags.append("L2")
    if ser in YES_ONLY and side == "no":
        flags.append("L3")
    if kd == "prop" and side == "yes" and not prot:
        flags.append("L6" if sp == "NHL" else "L4")
    if kd == "prop" and side == "no" and prot:
        flags.append("L5")
        tw = width_c(twin_quote.get("ask"), twin_quote.get("bid")) if twin_quote else None
        # Twin must be tight; otherwise switch player. Never a tighter rung.
        route = twin_ticker(ticker) if (tw is not None and tw <= WIDTH_MAX_C) else "SWITCH_PLAYER"
    if ser.startswith("KXNCAAWB"):
        flags.append("L7")
    start = leg.get("start_epoch")
    if start is not None and now_epoch is not None and start <= now_epoch:
        flags.append("L8")

    w = width_c(ask, bid)
    mid = own_mid(ask, bid)
    anchor = mid if (w is not None and w <= WIDTH_MAX_C) else None
    counts_90 = anchor is not None and anchor >= TIER_FLOOR
    if prot and side == "yes":
        if w is None or w > WIDTH_MAX_C:
            flags.append("L9")
        if ask is not None and ask >= TIER_FLOOR and not counts_90:
            flags.append("A1")
    low_lift = ask is not None and ask >= LOW_LIFT_ASK
    if low_lift:
        flags.append("A2")

    return {
        "schema": SCHEMA,
        "leg": ticker + ":" + side,
        "series": ser,
        "sport": sp,
        "kind": kd,
        "side": side,
        "is_prot": prot,
        "ask": ask,
        "bid": bid,
        "width_c": w,
        "own_mid": mid,
        "quote_age_s": leg.get("quote_age_s"),
        "anchor_p": anchor,
        "counts_90": counts_90,
        "low_lift": low_lift,
        "flags": flags,
        "route": route,
        "twin_ask": twin_quote.get("ask") if twin_quote else None,
        "twin_bid": twin_quote.get("bid") if twin_quote else None,
        "twin_age_s": twin_quote.get("age_s") if twin_quote else None,
        "start_epoch": start,
        "mins_to_start": ((start - now_epoch) / 60.0) if (start is not None and now_epoch is not None) else None,
        "y": None,  # filled by the grader after settlement, never here
    }


def lint_ticket(
    legs: List[Dict[str, Any]],
    receipt: Optional[Dict[str, Any]] = None,
    known_series: Optional[set] = None,
    twin_quotes: Optional[Dict[str, Dict[str, Any]]] = None,
    now_epoch: Optional[float] = None,
) -> Dict[str, Any]:
    twin_quotes = twin_quotes or {}
    rows = [
        lint_leg(l, known_series, twin_quotes.get(twin_ticker(l["ticker"])), now_epoch)
        for l in legs
    ]
    ticket_flags: List[str] = []
    pp = receipt.get("protected_picks") if receipt else None
    if receipt is not None and pp is not True:
        ticket_flags.append("L10")
    for r in rows:
        r["receipt_protected_picks"] = pp
    return {"rows": rows, "ticket_flags": ticket_flags}


def _selftest() -> None:
    now = 1_798_400_000.0
    later = now + 7200

    def one(ticker, side, ask, bid, start=later, twin=None):
        return lint_leg({"ticker": ticker, "side": side, "ask": ask, "bid": bid, "start_epoch": start},
                        None, twin, now)

    # 1. Protected floor, tight, mid 0.925: clean and countable.
    r = one("KXNBAREBPROT-26DEC27MINGSW-MINRGOBERT27-6", "yes", 0.94, 0.91)
    assert r["flags"] == [] and r["counts_90"] is True, r
    # 2. Protected floor asked 0.91, mid 0.89: A1.
    r = one("KXNBAPTSPROT-26DEC27MINGSW-MINAEDWARDS5-15", "yes", 0.91, 0.87)
    assert r["flags"] == ["A1"] and r["counts_90"] is False, r
    # 3. Protected floor on a 7c book: L9 and A1.
    r = one("KXNFLRECPROT-26DEC27WASMIN-MINTHOCKENSON87-2", "yes", 0.95, 0.88)
    assert r["flags"] == ["L9", "A1"], r
    # 4. NO on a protected series with a tight twin: route to the twin.
    r = one("KXNBA3PTPROT-26DEC27MINGSW-MINLBALL1-7", "no", 0.90, 0.87,
            twin={"ask": 0.89, "bid": 0.88, "age_s": 30})
    assert r["flags"] == ["L5"] and r["route"] == "KXNBA3PT-26DEC27MINGSW-MINLBALL1-7", r
    # 5. NO on a protected series, no twin quote: switch player.
    r = one("KXNBASTLPROT-26DEC27WASCLE-WASADAVIS23-3", "no", 0.90, 0.87)
    assert r["route"] == "SWITCH_PLAYER", r
    # 6. Standard YES prop (NBA) and NHL YES prop.
    assert one("KXNBAPTS-26DEC27MINGSW-MINAEDWARDS5-15", "yes", 0.93, 0.92)["flags"] == ["L4"]
    assert one("KXNHLPTS-26DEC27PITCAR-PITSCROSBY87-1", "yes", 0.93, 0.92)["flags"] == ["L6"]
    # 7. NO on a YES-only series; men's NCAAB line passes; women's blocked.
    assert "L3" in one("KXNBAGAME-26DEC27MINGSW-MIN", "no", 0.93, 0.92)["flags"]
    assert one("KXNCAAMBSPREAD-26DEC29DUKEUNC-DUKE12", "no", 0.95, 0.94)["flags"] == []
    assert "L7" in one("KXNCAAWBGAME-26DEC29UCONNTENN-UCONN", "yes", 0.95, 0.94)["flags"]
    # 8. Started game, 99c leg, and the receipt check.
    r = one("KXNBASPREAD-26DEC27MINGSW-MIN24", "no", 0.99, 0.98, start=now - 60)
    assert r["flags"] == ["L8", "A2"], r
    t = lint_ticket([{"ticker": "KXNBASPREAD-26DEC27MINGSW-MIN24", "side": "no", "ask": 0.95, "bid": 0.94}],
                    receipt={"protected_picks": False})
    assert t["ticket_flags"] == ["L10"], t
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    else:
        for line in sys.stdin:
            line = line.strip()
            if line:
                print(json.dumps(lint_leg(json.loads(line))))

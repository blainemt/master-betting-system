"""CLA-467 coverage lint (research prototype, UNEXECUTED in the authoring session).

Shadow-only. Reads a candidate pool or a placed-ticket leg list (JSON) and emits one
shadow row per leg with the CLA-467 flags (G1-G9), the fixes F1-F5 and the replay
levels L0-L3. It never places orders, never sends RFQs, never touches a database and
makes no network calls.

The logic mirrors the jq stages in README.md (stage 1 rows467, pass L). python3 was
not available in the authoring runner, so this port has not been run; test it
against rows467.jsonl before trusting it (see README "Parity check").

Usage (research only):
    python3 cla467_coverage_lint.py --legs rows.jsonl --out shadow_cla467_<slate>.jsonl
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from typing import Iterable, Optional

GAME_TOTAL_SERIES = {"KXNBATOTAL", "KXNFLTOTAL", "KXNHLTOTAL", "KXNCAAFTOTAL", "KXMLBTOTAL"}
TEAMTOTAL_SERIES = {"KXNBATEAMTOTAL", "KXNFLTEAMTOTAL", "KXNHLTEAMTOTAL", "KXNCAAFTEAMTOTAL",
                    "KXMLBTEAMTOTAL"}
TEAM_SPREAD_SERIES = {"KXNBASPREAD", "KXNFLSPREAD", "KXNHLSPREAD", "KXNCAAFSPREAD", "KXMLBSPREAD"}
TEAM_BOOSTER_SERIES = GAME_TOTAL_SERIES | TEAMTOTAL_SERIES | TEAM_SPREAD_SERIES

PROT_FLOOR = 0.96          # F1
MAX_WIDTH_C = 4            # F2
MIN_BID = 0.30             # F2 / F4 two-sided book
MODEL_OVER_MID = 0.05      # G6
L0_MIN_PRICE, L0_MAX_PRICE, L0_MAX_WIDTH_C = 0.80, 0.99, 8   # live placer defaults


def _f(x) -> Optional[float]:
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None


def series_of(ticker: str) -> str:
    return (ticker or "").split("-")[0].upper()


def game_of(ticker: str) -> str:
    parts = (ticker or "").split("-")
    return parts[1] if len(parts) > 1 else ""


def entity_of(leg: dict) -> str:
    """game|player for props, game|TEAM for team legs (key on team+token, CLA-438)."""
    if leg.get("unit"):
        return str(leg["unit"])
    t = leg.get("tk") or leg.get("ticker") or ""
    parts = t.split("-")
    if series_of(t) in TEAM_BOOSTER_SERIES or series_of(t).endswith("GAME"):
        return game_of(t) + "|TEAM"
    return game_of(t) + "|" + (parts[2].rstrip("0123456789") if len(parts) > 2 else "")


def quote(leg: dict) -> dict:
    a = _f(leg.get("a", leg.get("side_ask")))
    b = _f(leg.get("b", leg.get("side_bid")))
    two = a is not None and b is not None and b > 0
    w = leg.get("w")
    if w is None and two:
        w = round((a - b) * 100)
    mid = leg.get("mid")
    if mid is None and two:
        mid = (a + b) / 2
    return {"a": a, "b": b, "w": w, "mid": _f(mid)}


def quote_class(q: dict) -> str:
    """Same thresholds as CLA-453 stage 2."""
    a, b, w = q["a"], q["b"], q["w"]
    if a is None:
        return "NO_FILL_ROW"
    if b is None or b <= 0:
        return "NO_BID"
    if a < 0.7999 or a > 0.9801:
        return "OUT_OF_BAND"
    if b < 0.2999:
        return "EMPTY_BOOK"
    if w >= 8:
        return "WIDE_BID_BACKED"
    if w >= 5:
        return "WIDE_5_7C"
    return "TIGHT"


def p_anchor(leg: dict, q: dict) -> Optional[float]:
    """F4: mid only on a two-sided book; otherwise ask (YES minus 1c)."""
    if q["a"] is None:
        return None
    two_sided = q["b"] is not None and q["b"] >= MIN_BID and q["w"] is not None and q["w"] <= MAX_WIDTH_C
    if two_sided:
        return q["mid"]
    return q["a"] - 0.01 if leg.get("sd", leg.get("side", "yes")) == "yes" else q["a"]


def live_rule_l0(leg: dict, q: dict) -> bool:
    """Approximation of fast_parlay_placer.standing_rule_problems with default args.
    extreme_tail_problem is NOT replayed (upper bound on supply)."""
    se = series_of(leg.get("tk") or leg.get("ticker"))
    side = leg.get("sd", leg.get("side", "yes"))
    if (leg.get("sport") or "").lower() == "ncaab" or "NCAAMB" in se or "NCAAB" in se:
        return False
    if q["a"] is None or not (L0_MIN_PRICE <= q["a"] <= L0_MAX_PRICE):
        return False
    if q["w"] is None or q["w"] > L0_MAX_WIDTH_C:
        return False
    if side == "yes":
        if se.endswith("GAME") or se in TEAMTOTAL_SERIES:
            return True
        if se in TEAM_BOOSTER_SERIES:
            return False
        return "PROT" in se
    return se in TEAM_BOOSTER_SERIES


def flag_ticket(legs: list) -> list:
    """Adds ur (same-player rank) and gr (same-game rank) inside one ticket, in list order."""
    by_unit, by_game = defaultdict(int), defaultdict(int)
    out = []
    for l in legs:
        u, g = entity_of(l), l.get("game") or game_of(l.get("tk") or l.get("ticker"))
        out.append(dict(l, ur=by_unit[u], gr=by_game[g]))
        by_unit[u] += 1
        by_game[g] += 1
    return out


def flags_for(leg: dict, q: dict, qc: str) -> list:
    se = series_of(leg.get("tk") or leg.get("ticker"))
    side = leg.get("sd", leg.get("side", "yes"))
    cls = leg.get("cls")
    prot_yes = (cls == "PROT_FLOOR_YES") or ("PROT" in se and side == "yes")
    mdl = [x for x in (_f(leg.get("mp")), _f(leg.get("cp"))) if x is not None]
    mx = max(mdl) if mdl else None
    f = []
    if prot_yes and q["a"] is not None and q["a"] < PROT_FLOOR:
        f.append("G1_prot_sub96")
    if (leg.get("sport") or "").lower() == "ncaab":
        f.append("G2_ncaab")
    if cls == "STD_PROP_YES":
        f.append("G3_unprot_yes")
    if qc in ("WIDE_5_7C", "WIDE_BID_BACKED", "EMPTY_BOOK"):
        f.append("G4_wide_quote")
    if qc == "OUT_OF_BAND":
        f.append("G5_out_of_band")
    if mx is not None and q["mid"] is not None and mx - q["mid"] >= MODEL_OVER_MID:
        f.append("G6_model_over_mid")
    if leg.get("ur", 0) >= 1:
        f.append("G7_same_player_extra")
    if leg.get("gr", 0) >= 2:
        f.append("G8_same_game_3plus")
    if leg.get("copy", 0) >= 2:
        f.append("G9_reuse_3rd_copy")
    # F5 shadow booster flags
    if side == "no" and se in (GAME_TOTAL_SERIES | TEAMTOTAL_SERIES) and q["a"] is not None and q["a"] >= 0.85:
        f.append("B_tailNO85")
    if side == "no" and se in TEAM_SPREAD_SERIES and q["a"] is not None and q["a"] < 0.90:
        f.append("B_spreadNO_sub90")
    return f


def shadow_rows(legs: Iterable[dict], slate_date: str = "", wave_label: str = "", ts_pt: str = "") -> list:
    legs = list(legs)
    by_ticket = defaultdict(list)
    for l in legs:
        by_ticket[l.get("ticket") or "_pool"].append(l)
    rows = []
    copies = defaultdict(int)
    flat = []
    for t, ls in by_ticket.items():
        flat.extend(flag_ticket(ls))
    flat.sort(key=lambda l: str(l.get("ts") or ""))
    for l in flat:
        key = (l.get("tk") or l.get("ticker"), l.get("sd", l.get("side", "yes")))
        l = dict(l, copy=copies[key])
        copies[key] += 1
        q = quote(l)
        qc = l.get("qc") or quote_class(q)
        fl = flags_for(l, q, qc)
        pa = p_anchor(l, q)
        mp = _f(l.get("mp")) or _f(l.get("cp"))
        l0 = live_rule_l0(l, q)
        l1 = l0 and "G1_prot_sub96" not in fl
        l2 = l1 and q["w"] is not None and q["w"] <= MAX_WIDTH_C
        l3 = l2 and l.get("ur", 0) == 0
        rows.append({
            "slate_date": slate_date or l.get("d"), "wave_label": wave_label or l.get("tag"),
            "ts_pt": ts_pt or l.get("ts"), "ticket": l.get("ticket"),
            "ticker": key[0], "side": key[1], "series": series_of(key[0]),
            "sport": l.get("sport"), "cls": l.get("cls"), "entity": entity_of(l),
            "side_ask": q["a"], "side_bid": q["b"], "width_c": q["w"], "mid": q["mid"],
            "two_sided": bool(q["b"] is not None and q["b"] >= MIN_BID and q["w"] is not None
                              and q["w"] <= MAX_WIDTH_C),
            "p_anchor": pa, "model_p": mp,
            "p_leg": (min(pa, mp) if (pa is not None and mp is not None) else pa),
            "flags": fl, "live_rule_l0": l0, "shadow_keep_l1": l1, "shadow_keep_l2": l2,
            "shadow_keep_l3": l3, "prior_copies": l["copy"], "y": l.get("y"),
        })
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--legs", required=True, help="JSONL of legs (rows467/legs453 layout)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--slate-date", default="")
    ap.add_argument("--wave-label", default="")
    args = ap.parse_args()
    with open(args.legs) as fh:
        legs = [json.loads(x) for x in fh if x.strip()]
    rows = shadow_rows(legs, args.slate_date, args.wave_label)
    with open(args.out, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    print("wrote %d shadow rows to %s" % (len(rows), args.out))


if __name__ == "__main__":
    main()

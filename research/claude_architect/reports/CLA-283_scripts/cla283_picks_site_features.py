#!/usr/bin/env python3
"""CLA-283 picks-site features: shadow pick cards, slot picker, ticket audit, Dabble ranker.

Standard-library port of the jq stages saved beside this file:
  stage_a_cards.jq        -> build_card(row)        schema cla283.pick_card.v2
  stage_e_slot_picker.jq  -> select_slots(cards, caps)  schema cla283.slot_pick.v1
  stage_c_ticket_audit.jq -> audit_ticket(cards)    (per-ticket fields only)
  stage_d_top16.jq        -> dabble_rank(legs)      (pick() with a builder-probability key)

SHADOW ONLY. No network access, no order or RFQ code, no database access.
Status: written in a runner that refused python3, so this file and its tests have
NOT been executed. The jq stages are the reference; fixtures_expected.jsonl was
produced by running stage_a_cards.jq on fixtures_in.jsonl.

Usage:
  python3 cla283_picks_site_features.py --selftest
  python3 cla283_picks_site_features.py --in lit_all.jsonl --out cards.jsonl
  python3 cla283_picks_site_features.py --in lit_all.jsonl --out cards.jsonl \
      --picks-out picks.jsonl --slate 2026-12-27 --caps caps.json
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from functools import cmp_to_key
from typing import Any, Dict, Iterable, List, Optional

SCHEMA_CARD = "cla283.pick_card.v2"
SCHEMA_PICK = "cla283.slot_pick.v1"
CORE_SPORTS = ("nba", "nfl", "nhl", "ncaab", "cbb", "ncaaf", "mlb")
NCAAB_CODES = ("ncaab", "cbb")
PROP_SUFFIX_RE = re.compile(
    r"(PTS|REB|AST|3PT|PRA|BLK|STL|SOG|GOAL|GOALS|PASSYDS|RSHYDS|RECYDS|REC|PASSTDS|TD|KS|HR|HITS|TB|SAVES)$"
)
GAME_SUFFIX_RE = re.compile(r"(TOTAL|SPREAD|GAME)$")
PROT_YES_FLOOR = 0.96          # protected YES props need a 96c+ anchor for a slot
OTHER_FLOOR = 0.90             # game legs need 90c+
PROT_HAIRCUT = 0.06            # applied only to a *PROT contract quote under 96c
TAKER_FEE_RATE = 0.07          # Kalshi taker fee coefficient, unrounded (CLA-309)


# ---------------------------------------------------------------- jq helpers
def jround(x: float) -> float:
    """jq `round`: half away from zero (C round), not Python banker rounding."""
    if x >= 0:
        return float(math.floor(x + 0.5))
    return -float(math.floor(-x + 0.5))


def r4(x: float) -> float:
    return jround(x * 10000) / 10000


def alt(v: Any, default: Any) -> Any:
    """jq `v // default`: default when v is null or false (0 and "" are kept)."""
    return default if (v is None or v is False) else v


def max_ask_c(p: Optional[float]) -> Optional[int]:
    """Largest integer cent price P (1..99) whose taker cost P + fee(P) is <= p.

    jq: [range(1;100) | select((./100) + 0.07*(./100)*(1-(./100)) <= $p)] | last // 0
    """
    if p is None:
        return None
    best = None
    for c in range(1, 100):
        q = c / 100
        if q + TAKER_FEE_RATE * q * (1 - q) <= p:
            best = c
    return 0 if best is None else best


def light(row: Dict[str, Any]) -> Optional[str]:
    """L5/L10/L20 traffic light at the posted rung and side. Display only."""
    if alt(row.get("n10"), 0) < 10 or alt(row.get("n20"), 0) < 10:
        return None
    h5, h10, h20, n20 = row.get("h5"), row.get("h10"), row.get("h20"), row.get("n20")
    if h5 == 5 and h10 == 10 and (h20 / n20) >= 0.95:
        return "green"
    if h10 <= 8 or h5 <= 3:
        return "red"
    return "yellow"


def grade(e: Optional[float]) -> Optional[str]:
    if e is None:
        return None
    if e >= 0.05:
        return "A"
    if e >= 0.02:
        return "B"
    if e >= 0:
        return "C"
    if e >= (0 - 0.02):
        return "D"
    return "F"


# ---------------------------------------------------------------- Stage A
def build_card(row: Dict[str, Any]) -> Dict[str, Any]:
    """One input leg row -> one cla283.pick_card.v2 shadow card (mirrors stage_a_cards.jq)."""
    ticker = row["ticker"]
    parts = ticker.split("-")
    ser = parts[0]
    base = re.sub(r"PROT$", "", ser, count=1)
    stat = row.get("stat")
    side = row.get("side")
    ask = row.get("ask")
    bid = row.get("bid")
    cal_p = row.get("cal_p")

    prop = (GAME_SUFFIX_RE.search(base) is None) and (
        stat is not None or PROP_SUFFIX_RE.search(base) is not None
    )
    if ser.endswith("PROT"):
        cls = "PROT_YES"
    elif prop and side == "yes":
        cls = "STD_YES"
    elif prop:
        cls = "NO_CEIL"
    else:
        cls = "GAME_" + side.upper()

    w = None if (bid is None or ask is None) else int(jround((ask - bid) * 100))
    if ask is None:
        qs = "no_quote"
    elif bid is None:
        qs = "ask_only"
    elif w <= 5:
        qs = "tight"
    else:
        qs = "wide"

    if qs == "tight":
        anc = r4((ask + bid) / 2)
        src = "kalshi_mid"
    elif qs == "ask_only":
        anc = r4(ask - 0.01)
        src = "ask_minus_1c"
    else:
        anc = None
        src = "none"

    yesprop = cls in ("STD_YES", "PROT_YES")
    floor = PROT_YES_FLOOR if yesprop else OTHER_FLOOR
    if anc is None:
        tier = "X_NO_ANCHOR"
    elif cls == "NO_CEIL":
        tier = "N_NO_CEIL_VETO"
    elif anc >= floor:
        tier = "A_SLOT"
    elif yesprop and anc >= 0.90:
        tier = "B_PROT_BAND"
    elif anc >= 0.80:
        tier = "C_80S"
    else:
        tier = "D_BELOW_80"

    if anc is None:
        cp = None
    elif cls == "PROT_YES" and anc < 0.96:
        cp = r4(anc - PROT_HAIRCUT)
    else:
        cp = anc

    e = None if (cal_p is None or anc is None) else r4(cal_p - anc)
    lgt = light(row)
    pt = "-".join([ser + "PROT"] + parts[1:]) if cls == "STD_YES" else ticker
    sp = row["sport"].lower()
    core = sp in CORE_SPORTS
    mxa = max_ask_c(cp)
    ask_c = None if ask is None else int(jround(ask * 100))

    flags: List[str] = []
    if qs == "wide":
        flags.append("WIDE_QUOTE")
    if qs == "ask_only":
        flags.append("ASK_ONLY")
    inj = row.get("inj")
    if inj is not None and inj != "Not listed":
        flags.append("INJ_LISTED")
    if lgt == "red":
        flags.append("LIGHT_RED")
    if tier == "B_PROT_BAND":
        flags.append("PROT_BAND_UNDER_96")
    if cls == "NO_CEIL":
        flags.append("NO_CEIL_VETO")
    if e is not None and (e >= 0.05 or e <= (0 - 0.05)):
        flags.append("MODEL_GAP_5")
    if mxa is not None and ask is not None and ask_c > mxa:
        flags.append("ASK_ABOVE_WORST")
    if core and sp in NCAAB_CODES:
        flags.append("NCAAB_NOT_LIVE")
    if not core:
        flags.append("OUT_OF_SCOPE")

    if prop:
        expo_key = alt(row.get("unit"), "") + "|" + alt(stat, base)
    else:
        expo_key = alt(row.get("game"), "")

    return {
        "schema": SCHEMA_CARD,
        "feed": "CLA283-CARDS",
        "shadow_only": True,
        "venue": "kalshi",
        "src": alt(row.get("src"), "tracked"),
        "slate": row.get("slate"),
        "sport": sp,
        "in_scope": core,
        "live_sport_ok": core and sp not in NCAAB_CODES,
        "leg": row.get("leg"),
        "ticker": ticker,
        "side": side,
        "cls": cls,
        "game": row.get("game"),
        "unit": row.get("unit"),
        "stat": stat,
        "thr": row.get("thr"),
        "tip": row.get("tip"),
        "ask": ask,
        "bid": bid,
        "width_c": w,
        "quote_state": qs,
        "anchor_p": anc,
        "p_src": src,
        "card_p": cp,
        "model_p": None if cal_p is None else r4(cal_p),
        "edge_vs_anchor": e,
        "grade": grade(e),
        "floor_p": floor,
        "tier": tier,
        # D1 fixed in both jq and port: out-of-scope sports are never slot-eligible.
        "slot_eligible": tier == "A_SLOT" and core and sp not in NCAAB_CODES,
        "fair_c": None if anc is None else int(jround(anc * 100)),
        "max_ask_c": mxa,
        "take_ok": None if (mxa is None or ask is None) else (ask_c <= mxa),
        "l5": [row.get("h5"), row.get("n5")],
        "l10": [row.get("h10"), row.get("n10")],
        "l20": [row.get("h20"), row.get("n20")],
        "light": lgt,
        "prot_required": yesprop,
        "placement_ticker": pt,
        "deep_link": "https://kalshi.com/markets/" + pt.split("-")[0].lower(),
        "deep_link_verified": False,
        "expo_key": expo_key,
        "ticket_id": alt(row.get("ticket_id"), None),
        "flags": flags,
        "result": row.get("y"),
    }


# ---------------------------------------------------------------- jq ordering
def _jq_type_rank(v: Any) -> int:
    if v is None:
        return 0
    if v is False:
        return 1
    if v is True:
        return 2
    if isinstance(v, (int, float)):
        return 3
    if isinstance(v, str):
        return 4
    if isinstance(v, list):
        return 5
    return 6


def jq_cmp(a: Any, b: Any) -> int:
    """jq total order: null < false < true < numbers < strings < arrays < objects."""
    ra, rb = _jq_type_rank(a), _jq_type_rank(b)
    if ra != rb:
        return -1 if ra < rb else 1
    if ra in (3, 4):
        return (a > b) - (a < b)
    if ra == 5:
        for x, y in zip(a, b):
            c = jq_cmp(x, y)
            if c:
                return c
        return (len(a) > len(b)) - (len(a) < len(b))
    return 0


def jq_sort_by(items: List[Any], key) -> List[Any]:
    """Stable ascending sort under jq ordering (jq sort_by is stable)."""
    return sorted(items, key=cmp_to_key(lambda x, y: jq_cmp(key(x), key(y))))


def jq_group_by(items: List[Any], key) -> List[List[Any]]:
    out: List[List[Any]] = []
    for it in jq_sort_by(items, key):
        if out and jq_cmp(key(out[-1][0]), key(it)) == 0:
            out[-1].append(it)
        else:
            out.append([it])
    return out


# ---------------------------------------------------------------- Stage E
def select_slots(cards: Iterable[Dict[str, Any]], caps: Optional[Dict[str, bool]] = None,
                 max_legs: int = 16, game_cap: int = 3) -> Dict[str, Any]:
    """Shadow slot picker for the parlay builder (mirrors stage_e_slot_picker.jq).

    Candidates are A_SLOT (slot_eligible) and B_PROT_BAND cards. Cards are grouped by
    player (unit, else game); only each player's safest rung (highest card_p) is
    considered. If that rung's expo_key is at its exposure cap, the whole player is
    skipped: we switch players and never drop to a tighter rung on the same player.
    At most `game_cap` legs per game. Caller filters to one slate first.
    """
    caps = caps or {}
    cand = [c for c in cards if c.get("slot_eligible") or c.get("tier") == "B_PROT_BAND"]
    groups = jq_group_by(cand, lambda c: alt(c.get("unit"), c.get("game")))
    groups = [list(reversed(jq_sort_by(g, lambda c: c.get("card_p")))) for g in groups]
    groups = list(reversed(jq_sort_by(groups, lambda g: g[0].get("card_p"))))
    pick: List[Dict[str, Any]] = []
    gc: Dict[Any, int] = {}
    skipped: List[Dict[str, Any]] = []
    for g in groups:
        safe = g[0]
        if len(pick) >= max_legs:
            continue
        if alt(caps.get(safe.get("expo_key")), False):
            skipped.append({"unit": safe.get("unit"), "reason": "SAFER_RUNG_CAPPED_SWITCH_PLAYER"})
        elif gc.get(safe.get("game"), 0) >= game_cap:
            skipped.append({"unit": safe.get("unit"), "reason": "GAME_CAP_3"})
        else:
            pick.append({
                "schema": SCHEMA_PICK,
                "slate": safe.get("slate"), "leg": safe.get("leg"),
                "placement_ticker": safe.get("placement_ticker"), "cls": safe.get("cls"),
                "tier": safe.get("tier"), "card_p": safe.get("card_p"),
                "anchor_p": safe.get("anchor_p"), "fair_c": safe.get("fair_c"),
                "max_ask_c": safe.get("max_ask_c"), "light": safe.get("light"),
                "flags": safe.get("flags"), "rank": 0,
            })
            gc[safe.get("game")] = gc.get(safe.get("game"), 0) + 1
    for i, p in enumerate(pick):
        p["rank"] = i + 1
    return {"pick": pick, "skipped": skipped}


# ---------------------------------------------------------------- Stage C
def audit_ticket(cards: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Pre-bet / post-mortem audit fields for one ticket's leg cards (stage_c_ticket_audit.jq)."""
    pred = 1.0
    for c in cards:
        pred = pred * alt(c.get("card_p"), 0.5)
    out = {
        "t": cards[0].get("ticket_id") if cards else None,
        "d": cards[0].get("slate") if cards else None,
        "n": len(cards),
        "std": sum(1 for c in cards if c.get("cls") == "STD_YES"),
        "noc": sum(1 for c in cards if c.get("cls") == "NO_CEIL"),
        "cbb": sum(1 for c in cards if c.get("sport") in ("cbb", "ncaab")),
        "noslot": sum(1 for c in cards if c.get("tier") != "A_SLOT"),
        "low": sum(1 for c in cards if c.get("card_p") is not None and c["card_p"] < 0.80),
        "noanc": sum(1 for c in cards if c.get("card_p") is None),
        "pred": pred,
        "miss": sum(1 for c in cards if c.get("result") == 0),
    }
    out["surv"] = 1 if out["miss"] == 0 else 0
    out["surv1"] = 1 if out["miss"] <= 1 else 0
    if out["cbb"] > 0:
        out["verdict"] = "3_NCAAB"
    elif out["std"] > 0:
        out["verdict"] = "2_STD_YES"
    elif out["noc"] > 0:
        out["verdict"] = "1_NO_CEIL"
    else:
        out["verdict"] = "0_CLEAN"
    return out


# ---------------------------------------------------------------- Dabble
def dabble_rank(legs: Iterable[Dict[str, Any]], n_legs: int = 16, game_cap: int = 3,
                p_field: str = "p_builder") -> List[Dict[str, Any]]:
    """Exactly-16-leg Dabble slip, ranked by builder probability only.

    The L5/L10/L20 light is deliberately not used: blending it in worsened Brier
    (builder 0.2378, half blend 0.2447, raw L10 0.2637). One leg per player, at most
    `game_cap` per game (stage_d_top16.jq pick()). Raises ValueError when fewer than
    16 legs qualify: Dabble slips are always exactly 16 legs, never fewer.
    """
    elig = [l for l in legs if l.get(p_field) is not None]
    ranked = list(reversed(jq_sort_by(elig, lambda l: l[p_field])))
    pick: List[Dict[str, Any]] = []
    seen: Dict[Any, bool] = {}
    gc: Dict[Any, int] = {}
    for l in ranked:
        if len(pick) >= n_legs:
            break
        if seen.get(l.get("unit")):
            continue
        if gc.get(l.get("game"), 0) >= game_cap:
            continue
        pick.append(l)
        seen[l.get("unit")] = True
        gc[l.get("game")] = gc.get(l.get("game"), 0) + 1
    if len(pick) != n_legs:
        raise ValueError("Dabble slip needs exactly %d legs; only %d qualify" % (n_legs, len(pick)))
    return pick


# ---------------------------------------------------------------- IO / CLI
def read_jsonl(path: str) -> List[Dict[str, Any]]:
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(path: str, rows: Iterable[Dict[str, Any]]) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        for r in rows:
            f.write(json.dumps(r, separators=(",", ":")) + "\n")
    os.replace(tmp, path)


def selftest() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    ins = read_jsonl(os.path.join(here, "fixtures_in.jsonl"))
    exp = read_jsonl(os.path.join(here, "fixtures_expected.jsonl"))
    assert len(ins) == len(exp), "fixture count mismatch"
    for i, (a, b) in enumerate(zip(ins, exp)):
        got = build_card(a)
        for k in b:
            gv, ev = got.get(k), b[k]
            if isinstance(ev, float) or isinstance(gv, float):
                assert gv is not None and abs(gv - ev) < 1e-9, (i, k, gv, ev)
            else:
                assert gv == ev, (i, k, gv, ev)
        assert set(got) == set(b), (i, set(got) ^ set(b))
    with open(os.path.join(here, "fixtures_picker.json")) as f:
        fx = json.load(f)
    res = select_slots(fx["cards"], fx["caps"])
    assert [p["leg"] for p in res["pick"]] == fx["expected_pick_legs"], res
    assert res["skipped"] == fx["expected_skipped"], res
    print("selftest ok")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--in", dest="inp")
    ap.add_argument("--out")
    ap.add_argument("--picks-out")
    ap.add_argument("--slate")
    ap.add_argument("--caps", help="JSON file mapping expo_key -> true when capped")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        selftest()
        return 0
    if not a.inp or not a.out:
        ap.error("--in and --out are required unless --selftest")
    cards = [build_card(r) for r in read_jsonl(a.inp)]
    write_jsonl(a.out, cards)
    if a.picks_out:
        caps = {}
        if a.caps:
            with open(a.caps) as f:
                caps = json.load(f)
        sl = [c for c in cards if a.slate is None or c.get("slate") == a.slate]
        write_jsonl(a.picks_out, select_slots(sl, caps)["pick"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

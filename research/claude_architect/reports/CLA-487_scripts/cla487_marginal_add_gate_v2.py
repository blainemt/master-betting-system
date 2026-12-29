"""CLA-487 shadow gate v2: should the builder add one more leg to this ticket?

Follow-through on CLA-455 (`../CLA-455_scripts/cla455_marginal_add_gate.py`).
Research prototype only. NOT executed in the research runner (python3 needs
approval there). The reference behaviour is the jq replay stage saved in
README.md (stage S9), whose Dec 26 output is `shadow_replay_d26.jsonl`.
Reads nothing, writes nothing, places nothing, sends no RFQ.

Changes from v1 (defects D1-D7 in the CLA-487 report, section 8):
  D1  G-B blocked a diversifying add (candidate from a NEW game) whenever the
      ticket was already concentrated. v2 has no concentration BLOCK at all;
      concentration is a label and applies only to a same-game candidate.
  D2  G-C "compliant" meant V1-V5 in code but "ex V2, V4" in the fitted
      ratios. v2 drops the length haircut (it did not survive walk-forward).
  D3  LENGTH_RATIO was keyed on n_after (all legs) but fitted on compliant
      prefix length. Removed with D2.
  D4  *PROT status came from the caller's `cls`. v2 derives it from the
      ticker series (suffix PROT), so a mislabelled leg cannot pass V5.
  D5  player-prop detection: v2 treats a leg as a player prop if its ticker
      has 4+ dash parts OR its series ends in PROT (KXNBA2DPROT has 3 parts).
  D6  float(None) crash on a missing ask. v2 BLOCKs with V0_NO_ASK.
  D7  credit label only. v2 adds value_ratio_after = a(A+f)/(Aa+f), the
      factor by which the add changes fair value per staked dollar.
"""
from __future__ import annotations

from collections import Counter

SCHEMA = "cla487.marginal_add.v2"

MIN_ASK = 0.80               # V1 placer floor
PROT_YES_MIN_ASK = 0.96      # V4 standing research floor for YES player props
CREDIT_MIN = 0.60            # CLA-266 ADD_INEFFICIENT label
VALUE_RATIO_MIN = 0.95       # VALUE_RATIO_LT_95 label
NCAAB_SPORTS = {"cbb", "ncaab", "nca"}

# Walk-forward fair value per staked dollar by posted rung (CLA-487 table 7,
# Sep 23 - Dec 25 placed tickets; refit weekly on settled tickets only).
VALUE_PER_DOLLAR = [(20, 0.83), (50, 0.70), (100, 0.66), (250, 0.64),
                    (500, 0.55), (1000, 0.44)]


def _ticker(leg: dict) -> str:
    return str(leg.get("ticker") or leg.get("k") or "").split(":")[0]


def _side(leg: dict) -> str:
    s = leg.get("side")
    if s:
        return str(s).lower()
    k = str(leg.get("k") or "")
    return k.split(":")[1].lower() if ":" in k else "yes"


def series(leg: dict) -> str:
    return _ticker(leg).split("-")[0].upper()


def is_prot(leg: dict) -> bool:
    return series(leg).endswith("PROT")


def is_player_prop(leg: dict) -> bool:
    return len(_ticker(leg).split("-")) >= 4 or is_prot(leg)


def game_key(leg: dict) -> str:
    if leg.get("g"):
        return str(leg["g"])
    parts = _ticker(leg).split("-")
    return parts[1] if len(parts) > 1 else parts[0]


def _ask(leg: dict):
    a = leg.get("ask", leg.get("a"))
    try:
        a = float(a)
    except (TypeError, ValueError):
        return None
    return a if 0.0 < a < 1.0 else None


def vetoes(leg: dict) -> list[str]:
    """G-A hard blocks. Every code is BLOCK, never WARN."""
    a = _ask(leg)
    if a is None:
        return ["V0_NO_ASK"]
    out = []
    if a < MIN_ASK:
        out.append("V1_ASK_LT_80")
    if str(leg.get("sport", leg.get("sp", ""))).lower() in NCAAB_SPORTS or series(leg).startswith("KXNCAAMB"):
        out.append("V2_NCAAB")
    player = is_player_prop(leg)
    side = _side(leg)
    if player and side == "no":
        out.append("V3_PLAYER_NO_CEILING")
    if player and side == "yes" and not is_prot(leg):
        out.append("V5_YES_PROP_NOT_PROT")
    if player and side == "yes" and a < PROT_YES_MIN_ASK:
        out.append("V4_YES_PROP_LT_96")
    return out


def value_per_dollar_hat(posted: float) -> float:
    for rung, v in VALUE_PER_DOLLAR:
        if posted < rung:
            return v
    return VALUE_PER_DOLLAR[-1][1]


def evaluate_add(ticket_legs: list[dict], candidate: dict, f_floor: float = 0.0016) -> dict:
    """One shadow record for adding `candidate` to the (already gated) ticket.

    ticket_legs: legs already accepted (each passed vetoes()).
    f_floor: walk-forward additive dollar floor per contract (CLA-266).
    """
    asks = [_ask(l) for l in ticket_legs]
    A = 1.0
    for x in asks:
        A *= x if x is not None else 1.0
    a = _ask(candidate)
    blocks = vetoes(candidate)
    games = Counter(game_key(l) for l in ticket_legs)
    g = game_key(candidate)
    same_game_before = games.get(g, 0)

    credit = A / (A + f_floor) if (A + f_floor) > 0 else 0.0
    if a is not None:
        value_ratio = a * (A + f_floor) / (A * a + f_floor)
        posted_after = 1.0 / (A * a + f_floor)
    else:
        value_ratio, posted_after = None, None
    posted_before = 1.0 / (A + f_floor)

    labels = []
    if same_game_before > 0:
        labels.append("SAME_GAME_ADD")
    if credit < CREDIT_MIN:
        labels.append("ADD_INEFFICIENT")
    if value_ratio is not None and value_ratio < VALUE_RATIO_MIN:
        labels.append("VALUE_RATIO_LT_95")

    return {
        "schema": SCHEMA,
        "candidate": f"{_ticker(candidate)}:{_side(candidate)}",
        "ask": a,
        "series": series(candidate),
        "is_prot": is_prot(candidate),
        "is_player_prop": is_player_prop(candidate),
        "game": g,
        "n_before": len(ticket_legs),
        "same_game_before": same_game_before,
        "posted_before": round(posted_before, 2),
        "posted_after": round(posted_after, 2) if posted_after else None,
        "credit_hat": round(credit, 4),
        "value_ratio_after": round(value_ratio, 4) if value_ratio is not None else None,
        "value_per_dollar_hat_after": value_per_dollar_hat(posted_after) if posted_after else None,
        "blocks": blocks,
        "labels": labels,
        "decision": "BLOCK" if blocks else ("ADD_LABELLED" if labels else "ADD_OK"),
        "promoted": False,
    }


def build_shadow(pool: list[dict], f_floor: float = 0.0016) -> list[dict]:
    """Replay of jq stage S9: walk legs by descending ask, log every candidate,
    accept only non-blocked ones. Returns the shadow records."""
    order = sorted(pool, key=lambda l: (-(_ask(l) or 0.0), _ticker(l)))
    accepted, out = [], []
    for cand in order:
        rec = evaluate_add(accepted, cand, f_floor)
        out.append(rec)
        if rec["decision"] != "BLOCK":
            accepted.append(cand)
    return out


if __name__ == "__main__":
    t = [{"k": "KXNHLTOTAL-26DEC26VANCGY-7:no", "ask": 0.92, "sp": "nhl"}]
    c_prot_low = {"k": "KXNBA3PTPROT-26DEC26MEMLAC-MEMCCOWARD23-3:yes", "ask": 0.84, "sp": "nba"}
    c_std_high = {"k": "KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-4:yes", "ask": 0.97, "sp": "nba"}
    c_ceiling = {"k": "KXNBAPTS-26DEC26CHAATL-CHANREID0-25:no", "ask": 0.90, "sp": "nba"}
    c_dd = {"k": "KXNBA2DPROT-26DEC26DETCHI-DETCCUNNINGHAM2:yes", "ask": 0.90, "sp": "nba"}
    c_ok = {"k": "KXNBAPTSPROT-26DEC26DETCHI-DETCCUNNINGHAM2-15:yes", "ask": 0.97, "sp": "nba"}
    c_none = {"k": "KXNHLTOTAL-26DEC26EDMSEA-9:no", "ask": None, "sp": "nhl"}
    assert "V4_YES_PROP_LT_96" in evaluate_add(t, c_prot_low)["blocks"]
    assert evaluate_add(t, c_std_high)["blocks"] == ["V5_YES_PROP_NOT_PROT"]
    assert evaluate_add(t, c_ceiling)["blocks"] == ["V3_PLAYER_NO_CEILING"]
    assert evaluate_add(t, c_dd)["blocks"] == ["V4_YES_PROP_LT_96"]          # D5
    assert evaluate_add(t, c_none)["blocks"] == ["V0_NO_ASK"]                 # D6
    r = evaluate_add(t, c_ok)
    assert r["decision"] == "ADD_OK", r
    r2 = evaluate_add(t + [c_ok], {"k": "KXNBAREBPROT-26DEC26DETCHI-DETJDUREN0-6:yes", "ask": 0.98, "sp": "nba"})
    assert "SAME_GAME_ADD" in r2["labels"] and r2["decision"] == "ADD_LABELLED"
    # D1: a new-game add is never blocked for concentration
    many = [{"k": f"KXNBAPTSPROT-26DEC26DETCHI-P{i}-5:yes", "ask": 0.98, "sp": "nba"} for i in range(12)]
    r3 = evaluate_add(many, {"k": "KXNHLTOTAL-26DEC26EDMSEA-9:no", "ask": 0.93, "sp": "nhl"})
    assert r3["decision"] != "BLOCK", r3
    print("ok", r)

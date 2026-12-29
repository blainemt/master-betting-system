"""CLA-710 MLB umpire block v2 (BUM + CSAE + same-game pair + tie-break shadow).

Research prototype. Port of stage_u2_ump_block.jq (the executed reference).
NOT EXECUTED in the CLA-710 runner (python3 needed approval). Before any use run
    python3 -m unittest research/claude_architect/reports/CLA-710_scripts/test_cla710_ump_block.py
which asserts the hand-derived golden values and byte parity with the jq outputs.

Contract: every row has bum_weight 0 and action / parlay_action / dabble_action "NONE".
Nothing here may gate, boost, re-rung, swap a Dabble leg or change a stake.
Inputs: a bundle dict {cfg, prior[], assign[], legs[]} (see fixture_bundle.json).
No database access, no network, no secrets.
"""
from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

SCHEMA_LEG = "cla710.mlb_ump_block.leg.v2"
SCHEMA_TICKET = "cla710.mlb_ump_block.ticket.v2"

DEFAULT_CFG = {
    "bum_mean": 0.38545, "bum_sd": 11.7413, "cut_lo": -4.4863, "cut_hi": 4.7783,
    "max_width": 0.05, "max_quote_age_s": 900, "steam_flat_pp": 1,
    "same_game_rho": 0.043, "k_shift_per_sd": 0.0162, "prot_yes_floor": 0.96,
}
EPS = 0.000001


def ts(s: Optional[str]) -> Optional[float]:
    if s is None:
        return None
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()


def jq_round(x: float) -> float:
    """jq round(): half away from zero."""
    return math.copysign(math.floor(abs(x) + 0.5), x)


def r4(x: Optional[float]) -> Optional[float]:
    if x is None:
        return None
    return jq_round(x * 10000) / 10000


def num(x: Optional[float]):
    """Render like jq: integral floats print without a decimal part."""
    if isinstance(x, float) and x.is_integer() and abs(x) < 1e17:
        return int(x)
    return x


def jq_tostring(v: Any) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        v = num(v) if isinstance(v, float) else v
        return repr(v) if isinstance(v, float) else str(v)
    if isinstance(v, str):
        return v
    return json.dumps(v, separators=(",", ":"))


def leg_row(l: Dict, A: Dict, P: Dict, c: Dict) -> Dict:
    a = A.get(str(l.get("game_pk")))
    p = None if a is None else P.get(str(a.get("hp_ump_id")))
    bt, fp = ts(l.get("build_utc")), ts(l.get("first_pitch_utc"))
    bid, ask = l.get("bid"), l.get("ask")
    w = (ask - bid) if (bid is not None and ask is not None) else None
    mid = (bid + ask) / 2 if (w is not None and w <= c["max_width"] + EPS) else None
    b6, a6 = l.get("bid_6h"), l.get("ask_6h")
    m6 = (b6 + a6) / 2 if (b6 is not None and a6 is not None and (a6 - b6) <= c["max_width"] + EPS) else None
    side = l.get("side")
    pl = None if mid is None else (mid if side == "yes" else 1 - mid)
    age = (bt - ts(l["quote_ts_utc"])) if (bt is not None and l.get("quote_ts_utc") is not None) else None
    bum = None if p is None else p.get("bum100_shrunk")
    bz = None if bum is None else (bum - c["bum_mean"]) / c["bum_sd"]
    sg = 1 if side == "yes" else -1
    st = 100 * (mid - m6) if (mid is not None and m6 is not None) else None

    fl: List[str] = []
    if bt is None:
        fl.append("NO_CLOCK")
    if bt is not None and fp is not None and bt >= fp:
        fl.append("BUILT_AFTER_FIRST_PITCH")
    if a is None:
        fl.append("UNASSIGNED")
    if a is not None and a.get("src") == "final_backfill":
        fl.append("BACKFILL_ONLY")
    if a is not None:
        if a.get("first_seen_utc") is None:
            fl.append("ASSIGNMENT_TIME_UNKNOWN")
        elif bt is not None and ts(a["first_seen_utc"]) >= bt:
            fl.append("ASSIGNMENT_AFTER_BUILD")
    if a is not None and (p is None or p.get("qualified") is not True):
        fl.append("UNQUALIFIED")
    if p is not None and p.get("seed_through") is not None and p["seed_through"] >= l.get("slate_date"):
        fl.append("LOOKAHEAD")

    if pl is None:
        cls = "NO_QUOTE"
    elif pl >= 0.85:
        cls = "YES_FLOOR_85" if side == "yes" else "NO_CEILING_85"
    elif 0.25 <= mid <= 0.75:
        cls = "MID_BAND"
    else:
        cls = "SHOULDER"

    if st is None:
        sdir = None
    elif st > c["steam_flat_pp"]:
        sdir = "up"
    elif st < -c["steam_flat_pp"]:
        sdir = "down"
    else:
        sdir = "flat"

    if a is None:
        status = "UNASSIGNED"
    elif p is None or p.get("qualified") is not True:
        status = "UNQUALIFIED"
    elif a.get("changed") is True:
        status = "CHANGED"
    else:
        status = "RATED"

    if bum is None:
        ter = None
    elif bum <= c["cut_lo"]:
        ter = "low"
    elif bum >= c["cut_hi"]:
        ter = "high"
    else:
        ter = "mid"

    csae = None if p is None else p.get("csae_z")
    return {
        "schema_version": SCHEMA_LEG, "case_id": l.get("case_id"), "ticket_id": l.get("ticket_id"),
        "ticker": l.get("ticker"), "side": side, "slate_date": l.get("slate_date"),
        "build_utc": l.get("build_utc"), "game_pk": l.get("game_pk"), "pitcher_id": l.get("pitcher_id"),
        "rung": l.get("rung"), "leg_key": l.get("ticker") + "|" + (l.get("build_utc") or "NO_CLOCK"),
        "mid_pre": r4(mid), "width_pre": r4(w), "mid_6h": r4(m6), "steam_6h_pp": r4(st), "steam_dir": sdir,
        "quote_age_s": age,
        "requote_required": (mid is None or age is None or age > c["max_quote_age_s"]),
        "p_leg": r4(pl), "leg_class": cls, "prot_required": side == "yes",
        "prot_yes_floor_ok": ((pl is not None and pl >= c["prot_yes_floor"]) if side == "yes" else None),
        "ump_hp_id": None if a is None else a.get("hp_ump_id"),
        "ump_name": None if p is None else p.get("ump_name"),
        "ump_status": status,
        "assign_src": None if a is None else a.get("src"),
        "assign_first_seen_utc": None if a is None else a.get("first_seen_utc"),
        "seed_through": None if p is None else p.get("seed_through"),
        "ump_flags": fl, "ump_usable_prebet": len(fl) == 0,
        "bum100_shrunk": bum, "bum_z": r4(bz), "bum_tercile": ter,
        "pitcher_lean_z": None if bz is None else r4(-bz),
        "bum_lean_toward_leg": None if bz is None else r4(-bz * sg),
        "csae_z": csae, "csae_toward_leg": None if csae is None else r4(csae * sg),
        "bum_k_shift_est": None if bz is None else r4(-bz * c["k_shift_per_sd"]),
        "bum_weight": 0, "action": "NONE", "parlay_action": "NONE", "dabble_action": "NONE",
        "audit_status": "INFO", "outcome_yes": None, "graded_utc": None,
    }


def jq_tostring_passthrough(v: Any) -> str:
    """CLA-736 fix. jq 1.7 keeps the original JSON literal of a number that passes through
    unmodified (input -8.0 prints as "-8.0"), but prints computed numbers canonically
    (-8.0 computed prints as "-8"). bum100_shrunk and csae_z are copied from the prior
    table without arithmetic, so they must be printed from the literal. Python's json
    module parses "-8.0" to float -8.0 whose repr is "-8.0", and "-8" to int -8, so repr
    reproduces the literal for every value in the fixtures and replays (checked by
    p0_port_parity_census.py). Literals such as 1e2 or 8.10 would still differ."""
    if isinstance(v, float):
        return repr(v)
    return jq_tostring(v)


def audit_line(r: Dict) -> str:
    t = jq_tostring
    tp = jq_tostring_passthrough
    return ("MLB UMP INFO | ump=" + (r["ump_name"] or "none") + " bum=" + tp(r["bum100_shrunk"])
            + " z=" + t(r["bum_z"]) + " ter=" + (r["bum_tercile"] or "none") + " csae_z=" + tp(r["csae_z"])
            + " | lean_to_leg=" + t(r["bum_lean_toward_leg"]) + " | " + r["leg_class"] + " p=" + t(r["p_leg"])
            + " steam6h=" + t(r["steam_6h_pp"]) + " | status=" + r["ump_status"]
            + " usable=" + t(r["ump_usable_prebet"]) + " flags=" + ",".join(r["ump_flags"])
            + " | same_game_pair=" + t(r["same_game_other_starter_in_ticket"]) + " | weight 0 action NONE")


def build(bundle: Dict) -> Dict:
    c = dict(DEFAULT_CFG, **bundle.get("cfg", {}))
    P = {str(p["hp_ump_id"]): p for p in bundle.get("prior", [])}
    A = {str(a["game_pk"]): a for a in bundle.get("assign", [])}
    rows = [leg_row(l, A, P, c) for l in bundle.get("legs", [])]

    # tie-break shadow rank (weight 0): usable, fresh, 85c+ legs; bucket = date x class x whole cent
    elig = [r for r in rows if r["ump_usable_prebet"] and not r["requote_required"]
            and r["p_leg"] is not None and r["p_leg"] >= 0.85 and r["bum_lean_toward_leg"] is not None]
    buckets: Dict[tuple, List[Dict]] = {}
    for r in elig:
        buckets.setdefault((r["slate_date"], r["leg_class"], math.floor(r["p_leg"] * 100 + EPS)), []).append(r)
    RK: Dict[str, Dict] = {}
    for grp in buckets.values():
        grp_sorted = sorted(grp, key=lambda r: (-r["bum_lean_toward_leg"], r["leg_key"]))
        for i, r in enumerate(grp_sorted):
            RK[r["leg_key"]] = {"r": i + 1, "n": len(grp)}

    out = []
    for r in rows:
        o = [x for x in rows if r["ticket_id"] is not None and x["ticket_id"] == r["ticket_id"]
             and x["game_pk"] == r["game_pk"] and x["pitcher_id"] != r["pitcher_id"]]
        if not o or r["p_leg"] is None:
            lift = None
        else:
            vals = [100 * c["same_game_rho"] * math.sqrt(r["p_leg"] * (1 - r["p_leg"]) * x["p_leg"] * (1 - x["p_leg"]))
                    for x in o if x["p_leg"] is not None]
            lift = r4(max(vals)) if vals else None
        r2 = dict(r)
        r2["same_game_other_starter_in_ticket"] = None if r["ticket_id"] is None else len(o) > 0
        r2["same_game_pair_joint_lift_pp"] = lift
        r2["tiebreak_rank_shadow"] = RK.get(r["leg_key"], {}).get("r")
        r2["tiebreak_bucket_n"] = RK.get(r["leg_key"], {}).get("n")
        r2["audit_line"] = audit_line(r2)
        out.append(r2)

    tickets = []
    for tid in sorted({r["ticket_id"] for r in out if r["ticket_id"] is not None}):
        tl = [r for r in out if r["ticket_id"] == tid]
        games: Dict[Any, set] = {}
        for r in tl:
            games.setdefault(r["game_pk"], set()).add(r["pitcher_id"])
        lifts = [r["same_game_pair_joint_lift_pp"] for r in tl if r["same_game_pair_joint_lift_pp"] is not None]
        tickets.append({
            "schema_version": SCHEMA_TICKET, "ticket_id": tid, "n_mlb_k_legs": len(tl),
            "n_ump_usable": sum(1 for r in tl if r["ump_usable_prebet"]),
            "same_game_k_pairs": sum(len(s) * (len(s) - 1) // 2 for s in games.values()),
            "max_pair_joint_lift_pp": max(lifts) if lifts else None,
            "n_requote_required": sum(1 for r in tl if r["requote_required"]),
            "action": "NONE",
        })
    return {"legs": out, "tickets": tickets}


if __name__ == "__main__":
    with open(sys.argv[1]) as f:
        res = build(json.load(f))
    print(json.dumps(res, separators=(",", ":")))

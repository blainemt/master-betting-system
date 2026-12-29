"""CLA-419 prototype: pre-bet assists-leg audit tags and post-mortem miss attribution (shadow only).

Research prototype. It never places, prices or edits anything; it reads extracts and writes shadow JSONL.
Schema: cla419.nba03.audit.v1 (one row per ticket x assists leg) -- see the report, section 8.

Usage:
  python3 cla419_assists_audit.py --selftest
  python3 cla419_assists_audit.py --replay ast_legs_flagged.jsonl --out shadow_replay.jsonl
"""
import argparse, json, math, sys
from collections import Counter, defaultdict

SCHEMA = "cla419.nba03.audit.v1"
DAY_CAP_SHARE = 0.25          # one assists leg on at most 25% of the day's tickets
DAY_CAP_SHARE_SAFE = 0.50     # legs priced at the 96c cliff or above may sit on up to 50%
                              # (CLA-419: *PROT assists at 0.96+ hit 94 of 94 slots; CORE class alone did not
                              #  protect: Boozer 2+ was CORE and missed on 13 tickets on Dec 26)
PROT_CLIFF = 0.96             # *PROT YES under 96c ran below its ask (CLA-276/296/394; here -9.2 +/- 2.9)


def cushion_class(side, rung, m20, n20):
    """CLA-325 cushion class. Frozen thresholds; do not tune."""
    if side == "no":
        return "NO_CEILING"
    if m20 is None or (n20 or 0) < 8 or rung is None:
        return "UNVERIFIED"
    if (rung == 2 and m20 >= 5.0) or (rung == 4 and m20 >= 7.5):
        return "CORE"
    if (rung == 2 and 4.0 <= m20 < 5.0) or (rung == 4 and 6.0 <= m20 < 7.5) or (rung == 6 and m20 >= 9.0):
        return "THIN"
    return "BARE"


def pa_twin(window):
    """Potential-assist twin over a window of prior player-games (CLA-140 definition).
    window: list of dicts with 'ast', 'min', and 'c' = on-floor teammate attempts/makes by type and the
    player's assists by type (keys '3a','3m','Ra','Rm','Ma','Mm','A3','AR','AM').
    Returns pa_per_game, pa36, conv (assists / potential assists)."""
    if not window:
        return None, None, None
    pa = 0.0
    for t in ("3", "R", "M"):
        A = sum(g["c"].get("A" + t, 0) for g in window)
        ta = sum(g["c"].get(t + "a", 0) for g in window)
        tm = sum(g["c"].get(t + "m", 0) for g in window)
        if tm > 0:
            pa += A * ta / tm
    mins = sum(g["min"] for g in window)
    ast = sum(g["ast"] for g in window)
    return pa / len(window), (36 * pa / mins if mins else None), (ast / pa if pa > 0 else None)


def audit_leg(leg, day_slot_index, day_tickets):
    """Pre-bet tags for one assists leg slot. Every input must be known before placement.
    leg: {ticker, side, prot, rung, ask, bid, m20, n20, min20, pa20, conv20, a2p, tos}
    day_slot_index: 1-based count of this leg (ticker|side) among the day's tickets so far, in placement order.
    day_tickets: number of tickets planned for the day."""
    cls = cushion_class(leg["side"], leg.get("rung"), leg.get("m20"), leg.get("n20"))
    tags = []
    if leg["side"] == "no":
        tags.append("BLOCK_NO_CEILING")                  # standing order
    elif not leg.get("prot"):
        tags.append("BLOCK_STD_YES")                     # standing order: YES props must be *PROT
    else:
        ask = leg.get("ask")
        if ask is not None and ask < PROT_CLIFF:
            tags.append("WARN_PROT_UNDER_96")
        if cls in ("BARE", "UNVERIFIED") and ask is not None and ask >= 0.90:
            tags.append("SHADOW_PRICE_CUSHION_CONFLICT")  # CLA-325 tag, still shadow
    ask = leg.get("ask")
    cap_share = DAY_CAP_SHARE_SAFE if (ask is not None and ask >= PROT_CLIFF) else DAY_CAP_SHARE
    cap = max(1, math.ceil(cap_share * day_tickets)) if day_tickets >= 4 else day_tickets
    if day_slot_index > cap:
        tags.append("SWITCH_PLAYER_DAY_CAP")              # switch player, never tighten the rung
    # topic diagnostics: logged, never acted on (all null in CLA-140/230/325/419)
    diag = {"pa20": leg.get("pa20"), "conv20": leg.get("conv20"), "a2p": leg.get("a2p"), "tos": leg.get("tos")}
    return {"schema": SCHEMA, "ticker": leg["ticker"], "side": leg["side"], "prot": bool(leg.get("prot")),
            "rung": leg.get("rung"), "ask": leg.get("ask"), "cushion_class": cls, "m20": leg.get("m20"),
            "n20": leg.get("n20"), "day_slot_index": day_slot_index, "day_cap": cap, "tags": tags,
            "topic_diag": diag, "stake_change_usd": 0.0}


def miss_mechanism(side, rung, realised, asof):
    """Post-mortem attribution. realised: {ast, min, team_makes_on_floor, dnp}; asof: {min20, share20, makes_per_min20}.
    Uses realised box only; never a feature."""
    if realised is None:
        return "NO_BOX"
    if realised.get("dnp") or realised.get("min", 0) == 0:
        return "DNP"
    m, tm, a = realised["min"], realised["team_makes_on_floor"], realised["ast"]
    if side == "yes":
        if asof.get("min20") and m < 0.75 * asof["min20"]:
            return "MINUTES"
        if asof.get("makes_per_min20") and tm < 0.75 * asof["makes_per_min20"] * m:
            return "VOLUME"
        if asof.get("share20") and tm > 0 and a / tm < 0.6 * asof["share20"]:
            return "SHARE"
        return "NARROW" if a == rung - 1 else "OTHER"
    if asof.get("min20") and m > 1.25 * asof["min20"]:
        return "MIN_UP"
    if asof.get("share20") and tm > 0 and a / tm > 1.4 * asof["share20"]:
        return "SHARE_UP"
    if asof.get("makes_per_min20") and tm > 1.25 * asof["makes_per_min20"] * m:
        return "VOLUME_UP"
    return "NARROW" if a == rung else "OTHER"


def selftest():
    assert cushion_class("yes", 2, 5.2, 20) == "CORE"
    assert cushion_class("yes", 2, 4.5, 20) == "THIN"
    assert cushion_class("yes", 2, 3.0, 20) == "BARE"
    assert cushion_class("yes", 2, 6.0, 7) == "UNVERIFIED"
    assert cushion_class("yes", 6, 9.3, 20) == "THIN"
    assert cushion_class("yes", 6, 8.0, 20) == "BARE"
    assert cushion_class("no", 6, 3.0, 20) == "NO_CEILING"
    w = [{"ast": 4, "min": 30, "c": {"3a": 10, "3m": 4, "A3": 2, "Ra": 6, "Rm": 4, "AR": 2, "Ma": 4, "Mm": 0}}]
    pa, pa36, conv = pa_twin(w)
    assert abs(pa - (2 * 10 / 4 + 2 * 6 / 4)) < 1e-9 and abs(conv - 4 / 8) < 1e-9 and abs(pa36 - 36 * 8 / 30) < 1e-9
    assert pa_twin([]) == (None, None, None)
    base = {"ticker": "KXNBAASTPROT-26DEC26X-XP1-2", "side": "yes", "prot": True, "rung": 2, "ask": 0.92, "m20": 3.5, "n20": 20}
    r = audit_leg(base, 1, 20)
    assert "WARN_PROT_UNDER_96" in r["tags"] and "SHADOW_PRICE_CUSHION_CONFLICT" in r["tags"] and r["stake_change_usd"] == 0.0
    r = audit_leg(dict(base, ask=0.97, m20=6.0), 1, 20)
    assert r["tags"] == [] and r["cushion_class"] == "CORE"
    r = audit_leg(dict(base, ask=0.97, m20=6.0), 11, 20)
    assert "SWITCH_PLAYER_DAY_CAP" in r["tags"] and r["day_cap"] == 10
    r = audit_leg(dict(base, ask=0.92, m20=6.0), 6, 20)
    assert "SWITCH_PLAYER_DAY_CAP" in r["tags"] and r["day_cap"] == 5
    assert "BLOCK_NO_CEILING" in audit_leg(dict(base, side="no"), 1, 20)["tags"]
    assert "BLOCK_STD_YES" in audit_leg(dict(base, prot=False), 1, 20)["tags"]
    assert audit_leg(dict(base, ask=0.97, m20=4.5), 3, 3)["day_cap"] == 3
    asof = {"min20": 32, "share20": 0.15, "makes_per_min20": 0.7}
    assert miss_mechanism("yes", 2, {"ast": 1, "min": 20, "team_makes_on_floor": 14}, asof) == "MINUTES"
    assert miss_mechanism("yes", 2, {"ast": 1, "min": 32, "team_makes_on_floor": 12}, asof) == "VOLUME"
    assert miss_mechanism("yes", 2, {"ast": 1, "min": 32, "team_makes_on_floor": 22}, asof) == "SHARE"
    assert miss_mechanism("yes", 2, {"ast": 1, "min": 32, "team_makes_on_floor": 8 / 0.15 * 0.15 + 2}, {"min20": 32, "share20": 0.08, "makes_per_min20": 0.3}) == "NARROW"
    assert miss_mechanism("no", 6, {"ast": 9, "min": 33, "team_makes_on_floor": 22}, asof) == "SHARE_UP"
    assert miss_mechanism("no", 6, {"ast": 6, "min": 45, "team_makes_on_floor": 22}, asof) == "MIN_UP"
    assert miss_mechanism("yes", 2, None, asof) == "NO_BOX"
    assert miss_mechanism("yes", 2, {"ast": 0, "min": 0, "team_makes_on_floor": 0}, asof) == "DNP"
    print("selftest ok: 24 checks")


def replay(path, out):
    """Re-tag historical placed slots (sealed through Dec 26) in ticket order and write shadow rows."""
    rows = [json.loads(l) for l in open(path)]
    day_tk = defaultdict(set)
    for r in rows:
        day_tk[r["gdate"]].add(r["combo"])
    seen = Counter()
    n = 0
    tagc = Counter()
    with open(out, "w") as fo:
        for r in sorted(rows, key=lambda r: (r["gdate"], r["combo"])):
            k = r["t"] + "|" + r["s"]
            seen[k] += 1
            leg = {"ticker": r["t"], "side": r["s"], "prot": r["prot"], "rung": r["rung"], "ask": r["ask"],
                   "m20": r.get("f_m20"), "n20": r.get("f_n20"), "pa20": r.get("f_pa20"), "conv20": r.get("f_conv20"),
                   "a2p": r.get("f_a2p_box"), "tos": r.get("t_tos")}
            a = audit_leg(leg, seen[k], len(day_tk[r["gdate"]]))
            a.update({"combo": r["combo"], "slate": r["gdate"], "outcome_postmortem": r["o"]})
            for t in a["tags"]:
                tagc[(t, r["o"])] += 1
            fo.write(json.dumps(a) + "\n"); n += 1
    print("replayed", n, "slots ->", out)
    for t in sorted({t for t, _ in tagc}):
        h, m = tagc[(t, "hit")], tagc[(t, "miss")]
        print(f"  {t:32s} slots {h+m:4d} hit {h:4d} miss {m:3d} hit rate {h/max(1,h+m):.3f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--replay")
    ap.add_argument("--out", default="shadow_replay.jsonl")
    a = ap.parse_args()
    if a.selftest:
        selftest()
    if a.replay:
        replay(a.replay, a.out)
    if not (a.selftest or a.replay):
        ap.print_help(); sys.exit(1)

#!/usr/bin/env python3
"""CLA-299 practical-rule prototype, version 2 (Python port of the jq stages).

STATUS: THIS FILE HAS NOT BEEN EXECUTED IN THE RUNNER THAT WROTE IT.
python3 is refused there, so every number in the CLA-299 report came from the
single-line jq programs saved beside this file (stage2_sequencer_v2.jq,
stage3_requote_guard_v2.jq, stage4_ticket_audit_v2.jq). This port was written
against those programs and their outputs in tests/expected_*_v2*.jsonl.
Run the tests before any use:

    python3 -I -B -m unittest discover -s tests -p "test_cla299*.py"

Research, spec and prototype only. Standard library only. Opens no database,
sends no quote request, places no order.

Functions
    jq_round(x)                 jq `round`: halves away from zero
    sequence_tickets_v2(rows)   leg.v1 rows (+ optional cfg row) -> ticket.v2 rows
                                and one seqmeta.v1 row per slate
    requote_guard_v2(row)       one before/after quote observation -> requote.v2
    audit_ticket_v2(ticket)     one ticket or Dabble slip -> audit.v2
"""

import argparse
import json
import math
import sys

LEG_SCHEMA = "cla268.practical_rule.leg.v1"
CFG_SCHEMA = "cla299.practical_rule.cfg.v1"
TICKET_SCHEMA = "cla299.practical_rule.ticket.v2"
SEQMETA_SCHEMA = "cla299.practical_rule.seqmeta.v1"
REQUOTE_SCHEMA = "cla299.practical_rule.requote.v2"
AUDIT_SCHEMA = "cla299.practical_rule.audit.v2"

CORE_SPORTS = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")

DEFAULT_CFG = {
    "n_max": 8,
    "n_min": 4,
    "stake_usd": 5,
    "unit_cap": 1,
    "include_pad": False,
    "allow_same_game": False,
    "capped": [],
    "exposure": {},
    "base": [],
    "max_tickets": 0,
}

PROT_SOFT_HAIRCUT = 0.06     # frozen from CLA-269; applied to PROT_FLOOR_SOFT legs in the audit
EXP_MISS_BUDGET = 0.69       # Poisson mean at which a clean ticket is a coin flip
EXP_MISS_HARD = 2.0          # real tickets at or above this returned nothing (CLA-299 section 7)


# ----------------------------------------------------------------------------
# jq helpers
# ----------------------------------------------------------------------------

def jq_round(x):
    """jq `round` (C round): nearest integer, halves away from zero."""
    f = math.floor(x)
    diff = x - f
    if diff > 0.5:
        return f + 1
    if diff < 0.5:
        return f
    return f + 1 if x >= 0 else f


def r4(x):
    return jq_round(x * 10000) / 10000


def truthy(v):
    """jq truthiness: only null and false are falsy."""
    return v is not None and v is not False


def alt(v, default):
    """jq `v // default`."""
    return v if truthy(v) else default


def prodp(values):
    out = 1
    for v in values:
        out = out * v
    return out


def addf(values):
    """jq `add` over numbers: left-to-right sum; None for an empty list."""
    it = list(values)
    if not it:
        return None
    out = it[0]
    for v in it[1:]:
        out = out + v
    return out


def zone(posted):
    if posted < 25:
        return ["SHORT", 0.995]
    if posted < 100:
        return ["MID", 0.725]
    if posted < 1000:
        return ["LONG", 0.671]
    return ["XL", 0.474]


def bp(legs):
    """jq `sort_by([(0 - .p_leg), .tk])` (stable)."""
    return sorted(legs, key=lambda l: (0 - l["p_leg"], l["tk"]))


def group_by(items, keyfn):
    """jq `group_by`: groups in sorted key order, input order kept inside a group."""
    groups = {}
    for it in items:
        groups.setdefault(keyfn(it), []).append(it)
    return [groups[k] for k in sorted(groups)]


# ----------------------------------------------------------------------------
# Stage 2 v2: sequencer with re-offer, rung and player caps, base ticket
# ----------------------------------------------------------------------------

def sequence_tickets_v2(rows):
    """Port of stage2_sequencer_v2.jq.

    rows: list of dicts. leg.v1 rows form the pool; at most one cfg row
    (schema cla299.practical_rule.cfg.v1) overrides DEFAULT_CFG.
    Returns, per slate in date order: the ticket.v2 rows, then one seqmeta.v1 row.
    """
    cfg_rows = [r for r in rows if r.get("schema") == CFG_SCHEMA]
    P = dict(DEFAULT_CFG)
    if cfg_rows and truthy(cfg_rows[0]):
        P.update(cfg_rows[0])

    legs = [r for r in rows if r.get("schema") == LEG_SCHEMA]
    bk = [b["tk"] + "|" + b["sd"] for b in P["base"]]
    B = [r for r in legs if (r["tk"] + "|" + r["sd"]) in bk]
    bg = set(r.get("game") for r in B)
    bu = set(r.get("unit") for r in B)

    pool = [
        r for r in legs
        if r.get("a") is not None and (
            truthy(r.get("kalshi_ok")) or (
                truthy(P["include_pad"]) and r.get("status") == "PAD" and r.get("sport") != "ncaab"
            )
        )
    ]

    out = []
    for S in group_by(pool, lambda r: r["slate"]):
        d = S[0]["slate"]

        # safest rung of each ladder, then the best ladder of each unit (player)
        lad = [{"rep": bp(g)[0], "n_tighter": len(g) - 1} for g in group_by(S, lambda r: r["ladder"])]
        U = []
        for g in group_by(lad, lambda e: e["rep"]["unit"]):
            top = sorted(g, key=lambda e: (0 - e["rep"]["p_leg"], e["rep"]["tk"]))[0]
            rep = top["rep"]
            k = rep["tk"] + "|" + rep["sd"]
            if rep["unit"] in bu:
                why = "ON_BASE"
            elif alt(P["exposure"].get(rep["unit"]), 0) >= P["unit_cap"]:
                why = "UNIT_AT_CAP"
            elif k in P["capped"]:
                why = "RUNG_AT_CAP"
            else:
                why = None
            U.append({"rep": rep, "n_tighter": top["n_tighter"], "why": why})

        skips = [
            {
                "unit": u["rep"]["unit"],
                "game": u["rep"].get("game"),
                "reason": u["why"],
                "safest_tk": u["rep"]["tk"],
                "sd": u["rep"]["sd"],
                "tighter_rungs_not_offered": u["n_tighter"],
            }
            for u in U if u["why"] is not None
        ]

        cands = []
        for u in U:
            if u["why"] is not None:
                continue
            c = dict(u["rep"])
            c["tier"] = "SAME_GAME_OTHER_PLAYER" if c.get("game") in bg else "NEW_GAME"
            if truthy(P["allow_same_game"]) or c["tier"] == "NEW_GAME":
                cands.append(c)
        G = []
        for g in group_by(cands, lambda c: c["game"]):
            ordered = bp(g)
            G.append([dict(c, game_rank=i) for i, c in enumerate(ordered)])

        if P["max_tickets"] > 0:
            MT = P["max_tickets"]
        elif len(B) > 0:
            MT = 1
        else:
            MT = 100000

        tickets = []
        j = 0
        while True:
            H = [g[0] for g in G if len(g) > 0]
            L = (bp([h for h in H if h["tier"] == "NEW_GAME"]) +
                 bp([h for h in H if h["tier"] != "NEW_GAME"]))[0:P["n_max"]]
            if len(L) < P["n_min"] or j >= MT:
                break
            used = set(l["unit"] for l in L)
            tickets.append({"j": j, "legs": L})
            j += 1
            # a used player leaves the pool; a head cut by n_max stays and is offered again
            G = [g[1:] if (len(g) > 0 and g[0]["unit"] in used) else g for g in G]

        for t in tickets:
            L = t["legs"]
            allv = B + L
            pa = prodp(l["a"] for l in allv)
            pp = prodp(l["p_leg"] for l in allv)
            posted = 1 / pa
            z = zone(posted)
            paid = posted * z[1]
            px = 1 / paid
            em = addf(1 - l["p_leg"] for l in allv)
            n_games = len(set(l.get("game") for l in allv))
            steps = []
            for i, l in enumerate(L):
                part = B + L[0:i + 1]
                steps.append({
                    "step": i + 1,
                    "tk": l.get("tk"), "sd": l.get("sd"), "sport": l.get("sport"),
                    "cls": l.get("cls"), "game": l.get("game"), "unit": l.get("unit"),
                    "a": l.get("a"), "b": l.get("b"), "p_leg": l.get("p_leg"),
                    "kappa": l.get("kappa"), "tier": l.get("tier"), "game_rank": l.get("game_rank"),
                    "posted_after": r4(1 / prodp(x["a"] for x in part)),
                    "p_survive_after": r4(prodp(x["p_leg"] for x in part)),
                    "requote_required": True,
                    "maker_check": l.get("maker_check"),
                    "y": l.get("y"),
                })
            flags = []
            if em > EXP_MISS_BUDGET:
                flags.append("EXP_MISS_OVER_0.69")
            if any(truthy(l.get("maker_check")) for l in allv):
                flags.append("HAS_99C_LEG")
            if any(l["tier"] != "NEW_GAME" for l in L):
                flags.append("HAS_SAME_GAME_ADD")
            out.append({
                "schema": TICKET_SCHEMA,
                "ticket_id": "cla299|" + d + "|REOFFER|" + str(t["j"]),
                "mode": "shadow",
                "book": "kalshi",
                "slate": d,
                "policy": "NEW_GAME_FIRST_P_DESC_REOFFER",
                "build_rank": t["j"],
                "protected_picks_required": True,
                "n_base": len(B),
                "n_added": len(L),
                "n_legs": len(allv),
                "n_games": n_games,
                "n_same_game_extra": len(allv) - n_games,
                "n_units": len(set(l.get("unit") for l in allv)),
                "posted_mult": r4(posted),
                "zone": z[0],
                "expected_paid_share": z[1],
                "expected_paid_mult": r4(paid),
                "p_survive_mid": r4(pp),
                "p_survive_ask": r4(pa),
                "exp_miss": r4(em),
                "stake_usd": P["stake_usd"],
                "payout_if_hit_usd": jq_round(P["stake_usd"] / (px * (1 + 0.07 * (1 - px))) * 100) / 100,
                "base": [
                    {"tk": b.get("tk"), "sd": b.get("sd"), "game": b.get("game"),
                     "unit": b.get("unit"), "a": b.get("a"), "p_leg": b.get("p_leg")}
                    for b in B
                ],
                "steps": steps,
                "flags": flags,
                "settled": None,
                "n_miss": None,
                "ticket_hit": None,
            })

        legs_used = alt(addf(len(t["legs"]) for t in tickets), 0)
        cfg_echo = dict(P)
        cfg_echo.pop("schema", None)
        out.append({
            "schema": SEQMETA_SCHEMA,
            "slate": d,
            "cfg": cfg_echo,
            "pool_units": len(U),
            "units_skipped": len(skips),
            "skips": skips,
            "tickets": len(tickets),
            "legs_used": legs_used,
            "units_unused": len(U) - len(skips) - legs_used,
        })
    return out


# ----------------------------------------------------------------------------
# Stage 3 v2: re-quote guard (pure function of one before/after observation)
# ----------------------------------------------------------------------------

def requote_guard_v2(row):
    """Port of stage3_requote_guard_v2.jq.

    row: {id, added: [{tk, ask, bid, same_game}], mult_before, mult_after,
          posted_before, posted_after, prev_best_maker_present}
    With both posted multiples present the same-read control is used.
    A missing bid raises TypeError, as the jq stage errors on it.
    """
    added = row["added"]
    naive = 1 / prodp(a["ask"] for a in added)
    sr = row.get("posted_before") is not None and row.get("posted_after") is not None
    if sr:
        credit = (row["mult_after"] / row["posted_after"]) / (row["mult_before"] / row["posted_before"])
        ratio = credit * naive
    else:
        ratio = row["mult_after"] / row["mult_before"]
        credit = ratio / naive
    absent = row.get("prev_best_maker_present") is False
    flags = []
    if ratio < 1:
        flags.append("PAYOUT_DOWN")
    if credit < 0.97:
        flags.append("ADD_UNDERPAID")
    if absent:
        flags.append("BEST_MAKER_ABSENT")
    if any(a["ask"] >= 0.985 for a in added):
        flags.append("NEAR_CERTAIN_LEG")
    if any((a["ask"] - a["bid"]) > 0.0401 for a in added):
        flags.append("WIDE_ADDED_LEG")
    same_game = any(truthy(a.get("same_game")) for a in added)
    if same_game:
        flags.append("SAME_GAME_ADD")
    if ratio < 1 or credit < 0.95:
        verdict = "DROP_ADD"
    elif credit < 0.97 or absent:
        verdict = "RECHECK"
    else:
        verdict = "KEEP"
    if verdict == "DROP_ADD":
        nxt = "REPLACE_WITH_NEXT_PLAYER_NEVER_TIGHTER_RUNG"
    elif verdict == "RECHECK":
        nxt = "REQUOTE_ONCE_THEN_DROP"
    else:
        nxt = "CONTINUE"
    return {
        "schema": REQUOTE_SCHEMA,
        "id": row.get("id"),
        "control": "same_read" if sr else "before_after",
        "n_add": len(added),
        "asks": [a["ask"] for a in added],
        "same_game": same_game,
        "naive": r4(naive),
        "ratio": r4(ratio),
        "credit": r4(credit),
        "flags": flags,
        "verdict": verdict,
        "next_action": nxt,
    }


# ----------------------------------------------------------------------------
# Stage 4 v2: ticket and Dabble slip audit
# ----------------------------------------------------------------------------

def audit_ticket_v2(ticket):
    """Port of stage4_ticket_audit_v2.jq.

    ticket: {ticket_id, book, slate, stake_usd, protected_picks, legs: [...]}
    Kalshi legs carry leg.v1 fields (status, a, p_leg, unit, game, sport);
    Dabble legs carry player, sport, game, p_leg.
    The output echoes protected_picks exactly as given (true, false or None),
    as the corrected jq stage does; the verdict is taken from the input value.
    """
    book = alt(ticket.get("book"), "kalshi")
    L = []
    for leg in ticket["legs"]:
        l = dict(leg)
        l["st"] = alt(leg.get("status"), "UNSCORED")
        if leg.get("status") == "PROT_FLOOR_SOFT":
            l["pa"] = leg["a"] - PROT_SOFT_HAIRCUT
        elif leg.get("p_leg") is not None:
            l["pa"] = leg["p_leg"]
        elif leg.get("a") is not None:
            l["pa"] = leg["a"] - 0.01
        else:
            l["pa"] = None
        L.append(l)
    n = len(L)
    em = alt(addf(1 - l["pa"] for l in L if l["pa"] is not None), 0)
    ids = [alt(l.get("unit"), l.get("player")) for l in L]
    ids = [i for i in ids if i is not None]
    rep = len(ids) - len(set(ids))
    nc = len([l for l in L if l.get("sport") not in CORE_SPORTS])
    nb = len([l for l in L if l["st"] == "BLOCK"])
    pp_in = ticket.get("protected_picks")

    hard = []
    if book == "dabble" and n != 16:
        hard.append("DABBLE_NOT_16")
    if nc > 0:
        hard.append("NON_CORE_SPORT")
    if book == "kalshi" and nb > 0:
        hard.append("HARD_BLOCKED_LEG")
    if book == "kalshi" and pp_in is False:
        hard.append("PROTECTED_PICKS_OFF")

    soft = []
    if book == "kalshi" and pp_in is None:
        soft.append("PROTECTED_PICKS_UNKNOWN")
    if rep > 0:
        soft.append("SAME_PLAYER_ON_SLIP" if book == "dabble" else "SAME_UNIT_REPEAT")
    if book == "kalshi" and em >= EXP_MISS_HARD:
        soft.append("EXP_MISS_GE_2")
    elif book == "kalshi" and em > EXP_MISS_BUDGET:
        soft.append("EXP_MISS_OVER_0.69")
    if book == "kalshi":
        for st in sorted(set(l["st"] for l in L)):
            if st != "ADMIT" and st != "BLOCK":
                soft.append(st)

    counts = {}
    for l in L:
        counts[l["st"]] = counts.get(l["st"], 0) + 1

    if all(l.get("a") is not None for l in L):
        posted = r4(1 / prodp(l["a"] for l in L))
    else:
        posted = None

    if hard:
        verdict = "BLOCK"
    elif soft:
        verdict = "ADVISE"
    else:
        verdict = "PASS"

    return {
        "schema": AUDIT_SCHEMA,
        "ticket_id": ticket.get("ticket_id"),
        "book": book,
        "mode": "shadow",
        "slate": ticket.get("slate"),
        "stake_usd": ticket.get("stake_usd"),
        "protected_picks": pp_in,
        "n_legs": n,
        "n_games": len(set(l.get("game") for l in L)),
        "n_units_repeated": rep,
        "status_counts": counts,
        "exp_miss": r4(em),
        "exp_hits": r4(n - em),
        "p_clean": r4(prodp(alt(l["pa"], 1) for l in L)),
        "posted_mult": posted,
        "hard_flags": hard,
        "flags": soft,
        "verdict": verdict,
    }


# ----------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------

def read_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-299 practical rule v2 (shadow only)")
    ap.add_argument("--stage2", metavar="FILE", help="leg.v1 JSONL -> ticket.v2 and seqmeta.v1 rows")
    ap.add_argument("--cfg", metavar="FILE", help="optional cfg row (one JSON line) for --stage2")
    ap.add_argument("--stage3", metavar="FILE", help="quote observations JSONL -> requote.v2 rows")
    ap.add_argument("--stage4", metavar="FILE", help="tickets or slips JSONL -> audit.v2 rows")
    args = ap.parse_args(argv)
    w = sys.stdout.write
    if args.stage2:
        rows = read_jsonl(args.stage2)
        if args.cfg:
            rows = rows + read_jsonl(args.cfg)
        for r in sequence_tickets_v2(rows):
            w(json.dumps(r, separators=(",", ":")) + "\n")
    if args.stage3:
        for r in read_jsonl(args.stage3):
            w(json.dumps(requote_guard_v2(r), separators=(",", ":")) + "\n")
    if args.stage4:
        for r in read_jsonl(args.stage4):
            w(json.dumps(audit_ticket_v2(r), separators=(",", ":")) + "\n")
    if not (args.stage2 or args.stage3 or args.stage4):
        ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())

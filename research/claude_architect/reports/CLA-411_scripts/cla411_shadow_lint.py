"""CLA-411 shadow lint for QB-scramble-linked NFL legs. Research prototype, zero-weight, never imported by production.

Usage (offline replay over the CLA-411 panel):
    python3 cla411_shadow_lint.py nfl_legs.jsonl shadow_cla411.jsonl

Each output row follows schema cla411.qb_scramble_postmortem.v1 (see report section 8). No flag changes a price;
flags are advisory until Blaine approves a rule (report section 9).
"""
import json, sys, collections

SCHEMA = "cla411.qb_scramble_postmortem.v1"
MAN_HI, MAN_LO = 0.43, -0.43          # opponent man-rate z cut points (prior-season labels), fixed in advance
P_FLOOR_DEFAULT = 0.85                 # Blaine's usual leg floor; pass the requested one
NO_CEIL_MIN_RUNG = 50                  # CLA-317 V3(a)
QB_PASS_YES_MIN_ASK = 0.85


def man_tercile(z):
    if z is None:
        return "na"
    return "man" if z >= MAN_HI else ("zone" if z <= MAN_LO else "mid")


def leg_class(r):
    b, pos = r["base"], r.get("pos")
    if b == "KXNFLRSHYDS" and pos == "QB":
        return "QB_RUSH"
    if pos == "QB" and b.startswith("KXNFLPASS"):
        return "QB_PASS"
    if pos == "QB" and b == "KXNFLTD":
        return "QB_TD"
    if b in ("KXNFLREC", "KXNFLRECYDS") and pos in ("WR", "TE", "RB"):
        return "RECV"
    return "OTHER"


def leg_flags(r, p_floor=P_FLOOR_DEFAULT):
    """Flags for one leg. r needs: base, side, prot, ask, line, in_game, pos, own_sbk, opp_def_man_z."""
    c = leg_class(r)
    f = []
    if c == "OTHER":
        return c, f
    if r.get("in_game"):
        f.append("F0_IN_GAME")
    if c == "QB_RUSH" and r["side"] == "yes":
        if not r.get("prot"):
            f.append("F1_QBRUSH_YES_NOT_PROT")
        if r.get("ask") is None:
            f.append("F1b_NO_PRICE")
        elif r["ask"] < p_floor:
            f.append("F1c_BELOW_FLOOR")
    if c == "QB_RUSH" and r["side"] == "no" and (r.get("line") or 0) < NO_CEIL_MIN_RUNG:
        f.append("F2_QBRUSH_NO_UNDER_50")
    if c == "QB_PASS" and r["side"] == "yes" and (r.get("ask") is None or r["ask"] < QB_PASS_YES_MIN_ASK):
        f.append("F3_QBPASS_YES_BELOW_85_OR_UNPRICED")
    return c, f


def ticket_flags(rows):
    """Ticket-level checks: one QB-passing-cluster leg per team-game; one QB rushing leg per QB."""
    out = collections.defaultdict(list)
    cl = collections.defaultdict(list)
    qr = collections.defaultdict(list)
    for i, r in enumerate(rows):
        c = leg_class(r)
        if r["side"] == "yes" and c in ("QB_PASS", "RECV") and r.get("game_id"):
            cl[(r["game_id"], r.get("team"))].append(i)
        if c == "QB_RUSH":
            qr[r.get("pid")].append(i)
    for k, idx in cl.items():
        if len(idx) >= 2 and any(leg_class(rows[i]) == "QB_PASS" for i in idx):
            keep = max(idx, key=lambda i: rows[i].get("ask") or 0)
            for i in idx:
                if i != keep:
                    out[i].append("T1_QB_CLUSTER_EXTRA_LEG")
    for k, idx in qr.items():
        if len(idx) >= 2:
            for i in idx[1:]:
                out[i].append("T2_SECOND_RUSH_LEG_SAME_QB")
    return out


def shadow_rows(legs, p_floor=P_FLOOR_DEFAULT):
    by_t = collections.defaultdict(list)
    for r in legs:
        by_t[r["ticket"]].append(r)
    for tk, rows in by_t.items():
        tf = ticket_flags(rows)
        for i, r in enumerate(rows):
            c, f = leg_flags(r, p_floor)
            if c == "OTHER":
                continue
            yield dict(schema=SCHEMA, ticket=tk, tag=r.get("tag"), slate_date=r["date"], game_id=r.get("game_id"),
                       market_ticker=r["mt"], side=r["side"], leg_class=c, player=r.get("player"), team=r.get("team"),
                       opp=r.get("opp"), line=r.get("line"), ask=r.get("ask"), prot=r.get("prot"), in_game=r.get("in_game"),
                       mins_before_ko=r.get("mins_before_ko"), own_qb=r.get("own_qb"), own_sr8=r.get("own_sr8"),
                       own_scramble_bucket=r.get("own_sbk"), own_top10=r.get("own_top10"),
                       opp_man_z_prev=r.get("opp_def_man_z"), opp_man_tercile=man_tercile(r.get("opp_def_man_z")),
                       p_shift=0.0, leg_flags=f, ticket_flags=tf.get(i, []),
                       verdict="FLAG" if (f or tf.get(i)) else "PASS",
                       outcome=r.get("outcome"), realised_qb_scrambles=r.get("own_qbscr"))


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    legs = [json.loads(l) for l in open(src)]
    n = collections.Counter()
    with open(dst, "w") as fo:
        for row in shadow_rows(legs):
            fo.write(json.dumps(row) + "\n")
            n[row["verdict"]] += 1
            for x in row["leg_flags"] + row["ticket_flags"]:
                n[x] += 1
    print(dict(n))

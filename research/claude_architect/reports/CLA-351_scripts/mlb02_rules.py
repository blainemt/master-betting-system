"""CLA-351 MLB-02 leg-selection rules: stdlib port of stage R, the ticket lint and the exposure ledger.

NOT EXECUTED in this session (2026-12-27): every python3 form was refused by the runner.
The jq stages (stage_r_rules.jq, stage_l_lint.jq, stage_x_exposure.jq) are the reference;
goldens in tests/ came from those jq stages. Research/shadow only: nothing here reads a
database, places an order or is imported by production code.
"""
import json
from collections import defaultdict

RULES_SCHEMA = "cla351.mlb02.rules.v1"
LINT_SCHEMA = "cla351.mlb02.lint.v1"
EXPOSURE_SCHEMA = "cla351.mlb02.exposure.v1"

T90, T93, T96 = 0.8995, 0.9295, 0.9595   # asks sit on a 1c grid; half-cent guards
STARTER_CAP, GAME_CAP, CAP_EPS = 0.30, 0.40, 1e-7
K_LEG_CAP = 2
ANCHOR_EPS = 0.0005

BLOCK_CODES = ("MLB02_NO_CEILING", "MLB02_PLAIN_YES", "MLB02_PROT_UNDER_96", "MLB02_NESTED_RUNG",
               "MLB02_K_LEG_CAP", "MLB02_DABBLE_UNDER_93", "MLB02_DABBLE_LEGS_NE_16", "MLB02_CHASE_GATE")
WARN_CODES = ("MLB02_ASK_ANCHOR", "MLB02_SAME_GAME_OTHER")


def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def k_class(safe):
    if safe is None:
        return "NONE"
    ask = safe["ask"]
    if ask >= T96:
        return "FLOOR_96"
    if ask >= T93:
        return "FLOOR_93"
    return "FLOOR_90"


def rules_rows(starter_rows):
    """Stage R. Input: rows of starters351.jsonl (one per starter per slate). Output: shadow rows.

    Row order follows jq group_by(.date): dates ascending, input order kept inside a date.
    ask_rank: 1 = highest floor ask on the slate, ties broken by ascending pitcher id.
    chase_action is the constant "none": the chase fields are logged and never gate a leg.
    """
    by_date = defaultdict(list)
    for r in starter_rows:
        by_date[r["date"]].append(r)
    out = []
    for d in sorted(by_date):
        rows = by_date[d]
        floors = sorted((r for r in rows if r.get("safe") is not None),
                        key=lambda r: (-r["safe"]["ask"], r["pid"]))
        rank = {}
        for i, r in enumerate(floors):
            rank[str(r["pid"])] = i + 1          # a repeated pid keeps the later rank, as in jq from_entries
        for r in rows:
            safe = r.get("safe")
            cls = k_class(safe)
            out.append({
                "schema": RULES_SCHEMA,
                "slate_date": r["date"],
                "game_pk": r["gp"],
                "pitcher_id": r["pid"],
                "ch_cls": r.get("tag"),
                "ch_sum": r.get("ch"),
                "f_pch": r.get("fp"),
                "f_och": r.get("fo"),
                "chase_action": "none",
                "floor_rung": safe["r"] if safe else None,
                "floor_ask": safe["ask"] if safe else None,
                "floor_mid": safe["mid"] if safe else None,
                "p_leg": safe["mid"] if safe else None,
                "k_class": cls,
                "ask_rank": rank.get(str(r["pid"])) if safe else None,
                "kalshi_use": "PROT_ONLY" if cls == "FLOOR_96" else "LOG_ONLY",
                "dabble_use": "ELIGIBLE_MAX2" if cls in ("FLOOR_96", "FLOOR_93") else "LOG_ONLY",
                "ceiling_use": "BLOCK",
                "y_floor": safe["y"] if safe else None,
            })
    return out


def lint_ticket(ticket):
    """Ticket lint. For dabble legs, ask and mid are the reference Kalshi quote at the same rung."""
    legs = ticket.get("legs") or []
    venue = ticket.get("venue")
    k = [l for l in legs if l.get("kind") == "pitcher_k"]
    other = [l for l in legs if l.get("kind") == "other"]
    codes = set()

    if any(l.get("side") == "no" for l in k):
        codes.add("MLB02_NO_CEILING")
    if venue == "kalshi" and any(l.get("side") == "yes" and l.get("is_prot") is not True for l in k):
        codes.add("MLB02_PLAIN_YES")
    if venue == "kalshi" and any(l.get("side") == "yes" and l.get("is_prot") is True
                                 and (l.get("ask") is None or l["ask"] < T96) for l in k):
        codes.add("MLB02_PROT_UNDER_96")
    seen = defaultdict(int)
    for l in k:
        seen[(l.get("slate_date"), l.get("game_pk"), l.get("pitcher_id"))] += 1
    if any(n > 1 for n in seen.values()):
        codes.add("MLB02_NESTED_RUNG")
    if len(k) > K_LEG_CAP:
        codes.add("MLB02_K_LEG_CAP")
    if venue == "dabble" and any(l.get("side") == "yes" and (l.get("ask") is None or l["ask"] < T93) for l in k):
        codes.add("MLB02_DABBLE_UNDER_93")
    if venue == "dabble" and len(legs) != 16:
        codes.add("MLB02_DABBLE_LEGS_NE_16")
    if any(l.get("chase_action") is not None and l.get("chase_action") != "none" for l in legs):
        codes.add("MLB02_CHASE_GATE")
    if any(l.get("p_leg") is not None and (l.get("mid") is None or l["p_leg"] > l["mid"] + ANCHOR_EPS) for l in k):
        codes.add("MLB02_ASK_ANCHOR")
    other_games = {l.get("game_pk") for l in other}
    if any(l.get("game_pk") in other_games for l in k):
        codes.add("MLB02_SAME_GAME_OTHER")
    by_game = defaultdict(set)
    for l in k:
        by_game[(l.get("slate_date"), l.get("game_pk"))].add(l.get("pitcher_id"))
    if any(len(p) > 1 for p in by_game.values()):
        codes.add("MLB02_OPPOSING_STARTERS_OK")

    if codes & set(BLOCK_CODES):
        verdict = "BLOCK"
    elif codes & set(WARN_CODES):
        verdict = "WARN"
    else:
        verdict = "PASS"

    if not k or any(l.get("mid") is None for l in k):
        p_block = None
    else:
        p_block = 1
        for l in k:                      # same left-to-right order as the jq reduce
            p_block = p_block * l["mid"]

    return {"schema": LINT_SCHEMA, "ticket_id": ticket.get("ticket_id"), "venue": venue,
            "n_legs": len(legs), "n_k_legs": len(k), "codes": sorted(codes),
            "verdict": verdict, "p_k_block": p_block}


def _nkey(v):
    """jq ordering: null sorts before numbers and strings."""
    return (0, 0) if v is None else (1, v)


def exposure(wave):
    """Exposure ledger for one wave (list of tickets). One row per slate + starter and per slate + game."""
    total = sum(t["stake_dollars"] for t in wave)
    groups = {}
    order = []
    for t in wave:
        k = [l for l in (t.get("legs") or []) if l.get("kind") == "pitcher_k"]
        starters = {(l.get("slate_date"), l.get("pitcher_id")) for l in k}
        games = {(l.get("slate_date"), l.get("game_pk")) for l in k}
        for sd, pid in starters:
            key = ("starter", sd, pid, None)
            groups.setdefault(key, []).append(t["stake_dollars"])
        for sd, gp in games:
            key = ("game", sd, None, gp)
            groups.setdefault(key, []).append(t["stake_dollars"])
    order = sorted(groups, key=lambda g: (g[0], g[1], _nkey(g[2]), _nkey(g[3])))
    out = []
    for key in order:
        level, sd, pid, gp = key
        dollars = 0
        for d in groups[key]:            # ticket order, as in the jq group
            dollars = dollars + d
        cap = STARTER_CAP if level == "starter" else GAME_CAP
        share = dollars / total
        breach = share > cap + CAP_EPS
        code = None
        if breach:
            code = "MLB02_STARTER_CAP" if level == "starter" else "MLB02_GAME_CAP"
        out.append({"schema": EXPOSURE_SCHEMA, "level": level, "slate_date": sd, "pitcher_id": pid,
                    "game_pk": gp, "tickets": len(groups[key]), "dollars": dollars,
                    "wave_dollars": total, "share": share, "cap": cap, "breach": breach, "code": code})
    return out


if __name__ == "__main__":
    import sys
    mode, path = sys.argv[1], sys.argv[2]
    if mode == "rules":
        for row in rules_rows(read_jsonl(path)):
            print(json.dumps(row))
    elif mode == "lint":
        for tk in read_jsonl(path):
            print(json.dumps(lint_ticket(tk)))
    elif mode == "exposure":
        for row in exposure(read_jsonl(path)):
            print(json.dumps(row))

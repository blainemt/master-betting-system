#!/usr/bin/env python3
"""CLA-326 threes leg-selection rule tagger (rule set cla326.v1), Python port of stage_tagger.jq.

NEVER EXECUTED: Python was refused in the session that wrote it. Run the self-test first:

    python3 cla326_threes_rules.py --selftest

Shadow only. Every leg row carries promoted=False, action="NONE", p_shift=0, stake_delta_usd=0.
Reads JSONL only. Opens no database, sends no order.

Input: one JSONL stream mixing
  ticket rows  {tag, slate_date, stake, n_legs, target_multiple,
                legs3: [{ticker, side, series, player, rung, ask, bid, game_key}, ...]}
  shadow rows  {sh: 1, player_key, rung, side, p_base, wo36, tpa36, audit_status, injury_status, stale}
"""
import argparse
import json
import math
import os
import re
import sys

SCHEMA = "cla326.rules.v1"
WO_CUT = 4.353           # mean + 0.43 SD of wo36, CLA-231 final fit (data through 2026-12-25)
PLAYER_SHARE_CAP = 0.25  # E1, policy proposal
CLASS_SHARE_CAP = 0.20
GAME_CAP = 4             # E3
WIDE = 0.0499            # 5c, with float slack
EMPTY_BID = 0.30


def pk(name):
    return re.sub(r"[^a-z]", "", name.lower())


def budget(target_multiple):
    """E2 block budget by ladder (policy proposal)."""
    if target_multiple <= 50:
        return 0.6
    if target_multiple <= 100:
        return 0.5
    if target_multiple <= 250:
        return 0.4
    if target_multiple <= 500:
        return 0.3
    return 0.25


def ticket_floor(tag):
    return 0.9 if "90" in tag else 0.85


def prod(xs):
    out = 1.0
    for x in xs:
        out *= x
    return out


def load(lines):
    tickets, shadow = [], {}
    for line in lines:
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        if "sh" in r:
            shadow["%s|%d|%s" % (r["player_key"], int(r["rung"]), r["side"])] = r
        else:
            tickets.append(r)
    return tickets, shadow


def tag_slate(tickets, shadow):
    slate = sum(t["stake"] for t in tickets)
    sd = tickets[0].get("slate_date") if tickets else None
    legs = []
    for t in tickets:
        for leg in t["legs3"]:
            x = dict(leg)
            x.update(tag=t["tag"], tstake=t["stake"], tfloor=ticket_floor(t["tag"]),
                     rungi=int(math.floor(leg["rung"])))
            legs.append(x)

    # stake of every ticket that holds any threes leg of the player (a ticket counts once)
    tags_by_player = {}
    for x in legs:
        tags_by_player.setdefault(x["player"], set()).add(x["tag"])
    pstake = {p: sum(t["stake"] for t in tickets if t["tag"] in tg) for p, tg in tags_by_player.items()}

    groups = {}
    for x in legs:
        groups.setdefault(x["ticker"] + "|" + x["side"], []).append(x)

    rows = []
    for key in sorted(groups):
        g = groups[key]
        l = g[0]
        s = shadow.get("%s|%d|%s" % (pk(l["player"]), l["rungi"], l["side"]))
        ask = sum(x["ask"] for x in g) / len(g)
        bid = sum(x["bid"] for x in g) / len(g)
        st = sum(x["tstake"] for x in g)
        share_p = pstake[l["player"]] / slate
        tags = []
        if l["side"] == "yes" and l["series"] != "KXNBA3PTPROT":
            tags.append("FAIL_PROT_REQUIRED")
        if l["side"] == "no":
            tags.append("NO_CEILING")
        if l["side"] == "yes" and l["rungi"] >= 2:
            tags.append("RUNG2_PLUS")
        if any((x["ask"] - x["bid"]) >= WIDE for x in g):
            tags.append("WIDE_QUOTE")
        if any(x["bid"] < EMPTY_BID for x in g):
            tags.append("EMPTY_BOOK")
        if any((x["ask"] + x["bid"]) / 2 < x["tfloor"] - 0.0001 for x in g):
            tags.append("MID_BELOW_FLOOR")
        if s is None:
            tags.append("NO_SHADOW_ROW")
        elif s.get("audit_status") == "BLOCK_INJ_OUT":
            tags.append("BLOCK_INJ_OUT")
        elif s.get("injury_status") != "Not listed":
            tags.append("INJ_LISTED")
        if s is not None and s.get("stale"):
            tags.append("STALE_BOX_TEAM")
        if s is not None and l["side"] == "yes" and s.get("wo36") is not None and s["wo36"] > WO_CUT:
            tags.append("WO_VOLUME_HIGH")
        if share_p > PLAYER_SHARE_CAP:
            tags.append("PLAYER_SHARE_OVER_25")
        rows.append({
            "row": "leg", "schema_version": SCHEMA, "slate_date": sd,
            "leg_key": "NBA|player_threes|%s|%d|%s" % (pk(l["player"]), l["rungi"], l["side"]),
            "ticker": l["ticker"], "player": l["player"], "game_key": l.get("game_key"),
            "series": l["series"], "side": l["side"], "rung": l["rungi"],
            "ask": ask, "bid": bid, "mid": (ask + bid) / 2, "width": ask - bid, "p_leg": (ask + bid) / 2,
            "copies": len(g), "stake_usd": st, "stake_share": st / slate,
            "player_stake_usd": pstake[l["player"]], "player_stake_share": share_p,
            "shadow": None if s is None else {
                "p_base": s.get("p_base"), "wo36": s.get("wo36"), "tpa36": s.get("tpa36"),
                "audit": s.get("audit_status"), "inj": s.get("injury_status"), "stale": s.get("stale")},
            "tags": tags, "promoted": False, "action": "NONE", "p_shift": 0, "stake_delta_usd": 0,
        })

    for t in tickets:
        L = t["legs3"]
        by_game = {}
        for x in L:
            by_game[x.get("game_key")] = by_game.get(x.get("game_key"), 0) + 1
        by_player = {}
        for x in L:
            by_player[x["player"]] = by_player.get(x["player"], 0) + 1
        cm = prod((x["ask"] + x["bid"]) / 2 for x in L)
        n_no = sum(1 for x in L if x["side"] == "no")
        r2 = sum(1 for x in L if x["side"] == "yes" and x["rung"] >= 2)
        mg = max(by_game.values()) if by_game else 0
        tags = []
        if cm < budget(t["target_multiple"]):
            tags.append("BLOCK_UNDER_BUDGET")
        if len(L) / t["n_legs"] > CLASS_SHARE_CAP:
            tags.append("CLASS_SHARE_OVER_20")
        if mg > GAME_CAP:
            tags.append("GAME_OVER_4")
        if n_no > 0:
            tags.append("HAS_NO_CEILING")
        if r2 > 0:
            tags.append("HAS_RUNG2_PLUS")
        rows.append({
            "row": "ticket", "schema_version": SCHEMA, "tag": t["tag"], "stake_usd": t["stake"],
            "n_legs": t["n_legs"], "target_multiple": t["target_multiple"], "n3": len(L),
            "n3_yes": len(L) - n_no, "n3_no": n_no, "class_share": len(L) / t["n_legs"],
            "max_per_game": mg, "rung2_yes": r2,
            "multi_leg_players": sum(1 for v in by_player.values() if v > 1),
            "block_clean_at_ask": prod(x["ask"] for x in L), "block_clean_at_mid": cm,
            "block_budget": budget(t["target_multiple"]), "tags": tags,
        })
    rows.append({"row": "slate", "slate_date": sd, "slate_stake_usd": slate, "tickets": len(tickets),
                 "unique_threes_legs": len(groups)})
    return rows


def swap_candidates(capped, leg_rows, floor):
    """E4 / V3: other players' rung-1 protected YES floors. Never another rung of the capped player."""
    out = []
    for r in leg_rows:
        if r.get("row") != "leg" or r["player"] == capped["player"]:
            continue
        if r["side"] != "yes" or r["rung"] != 1 or r["series"] != "KXNBA3PTPROT":
            continue
        bad = {"BLOCK_INJ_OUT", "WIDE_QUOTE", "EMPTY_BOOK", "PLAYER_SHARE_OVER_25"}
        if bad & set(r["tags"]) or r["p_leg"] < floor - 0.0001:
            continue
        out.append(r)
    # order by the mid only; WO_VOLUME_HIGH is display-only until forward test F1 passes
    return sorted(out, key=lambda r: -r["p_leg"])


def _same(a, b, path=""):
    if isinstance(a, float) or isinstance(b, float):
        if a is None or b is None or abs(a - b) > 1e-9:
            return ["%s: %r != %r" % (path, a, b)]
        return []
    if isinstance(a, dict) and isinstance(b, dict):
        errs = []
        for k in sorted(set(a) | set(b)):
            errs += _same(a.get(k), b.get(k), path + "." + k)
        return errs
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return ["%s: length %d != %d" % (path, len(a), len(b))]
        errs = []
        for i, (x, y) in enumerate(zip(a, b)):
            errs += _same(x, y, "%s[%d]" % (path, i))
        return errs
    return [] if a == b else ["%s: %r != %r" % (path, a, b)]


def selftest():
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "tests", "fixture_tagger.jsonl")) as f:
        tickets, shadow = load(f)
    with open(os.path.join(here, "tests", "expected_tagger.jsonl")) as f:
        want = [json.loads(x) for x in f if x.strip()]
    got = tag_slate(tickets, shadow)
    errs = _same(got, want)
    for e in errs[:40]:
        print("MISMATCH", e)
    print("selftest: %d rows, %d mismatches" % (len(got), len(errs)))
    return 1 if errs else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--inputs", nargs="*", help="JSONL files: ticket rows and slim shadow rows")
    ap.add_argument("--out", help="output JSONL (default stdout)")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    lines = []
    for p in a.inputs or []:
        with open(p) as f:
            lines += f.readlines()
    rows = tag_slate(*load(lines))
    out = open(a.out, "w") if a.out else sys.stdout
    for r in rows:
        out.write(json.dumps(r) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

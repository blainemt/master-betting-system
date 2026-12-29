#!/usr/bin/env python3
"""CLA-333 worked example: apply the rule layer to today's pre-game candidate pool. No result is read,
no order is built. The tickets printed are lint illustrations, not recommendations.

Run:  python3 -B pool_example.py 2026-12-27
"""
import json
import re
import sys
import collections

sys.dont_write_bytecode = True
R = "/workspace/master-betting/research/claude_architect/reports"
ROOT = "/workspace/master-betting"
sys.path.insert(0, R + "/CLA-333_scripts")
import crew_rules as cr  # noqa: E402

VAR = {"NY": ["NYK"], "GS": ["GSW"], "SA": ["SAS"], "NO": ["NOP"], "UTAH": ["UTA"], "WSH": ["WAS"],
       "NJ": ["NJD"], "TB": ["TBL"], "LA": ["LAK"], "SJ": ["SJS"]}
MON = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()


def first(d, keys):
    for k in keys:
        if d.get(k) is not None:
            return d[k]
    return None


def main(slate):
    games = {}
    with open("%s/CLA-333_scripts/shadow_crew_rules_games_%s.jsonl" % (R, slate)) as f:
        for line in f:
            g = json.loads(line)
            games[g["game_key"]] = g
    y, m, d = slate.split("-")
    tok = "%s%s%s" % (y[2:], MON[int(m) - 1], d)
    code = {}
    for k, g in games.items():
        sp, ah, _ = k.split(":")
        a, h = ah.split("@")
        for a2 in [a] + VAR.get(a, []):
            for h2 in [h] + VAR.get(h, []):
                code[(sp, tok + a2 + h2)] = k
    pool = json.load(open(ROOT + "/data/prewarm_pool/placer_compat_pool.json"))
    legs = pool["legs"] if isinstance(pool, dict) else pool
    legs = [({"ticker": x} if isinstance(x, str) else x) for x in legs]
    print(json.dumps({"pool_legs": len(legs), "first_leg_keys": sorted(legs[0].keys()) if legs else []}))
    rows = []
    skipped = collections.Counter()
    for x in legs:
        t = x.get("ticker") or ""
        parts = t.split("-")
        if len(parts) < 2:
            skipped["bad_ticker"] += 1
            continue
        ser = parts[0]
        sp = "NBA" if ser.startswith("KXNBA") else ("NHL" if ser.startswith("KXNHL") else None)
        if sp is None:
            skipped["other_sport_or_series"] += 1
            continue
        gk = code.get((sp, parts[1]))
        if gk is None:
            skipped["no_game_match"] += 1
            continue
        m2 = re.match(r"^[A-Z]{2,4}?([A-Z]+)\d*$", parts[2]) if len(parts) > 2 else None
        leg = {"ticker": t, "side": (x.get("side") or "yes").lower(), "sport": sp, "game_key": gk,
               "ask": first(x, ["ask", "yes_ask", "side_ask", "price", "ask_price"]),
               "bid": first(x, ["bid", "yes_bid", "side_bid"]),
               "player": x.get("player") or x.get("player_name") or (parts[2] if len(parts) > 3 else None)}
        rows.append(cr.leg_rule_row(leg, games[gk]))
    print(json.dumps({"rows": len(rows), "skipped": dict(skipped)}))
    tab = collections.Counter()
    for r in rows:
        tab["%s|%s|%s|%s|%s" % (r["sport"], r["whistle_bucket"], r["kind"], r["market"], r["decision"])] += 1
    print(json.dumps(dict(sorted(tab.items())), indent=0))
    print(json.dumps({"vetoes": dict(collections.Counter(v for r in rows for v in r["vetoes"])),
                      "watch": dict(collections.Counter(w for r in rows for w in r["watch_codes"])),
                      "advisory": dict(collections.Counter(r["advisory"] for r in rows))}))
    w1 = [r for r in rows if "W1_PTS_YES_LOW_WHISTLE" in r["watch_codes"]]
    for r in sorted(w1, key=lambda r: -(r["p_book"] or 0))[:8]:
        print(json.dumps({"W1": r["ticker"], "game": r["game_key"], "z": r["whistle_z"], "ask": r["ask"], "bid": r["bid"],
                          "p_book": r["p_book"], "decision": r["decision"]}))
    ok = [r for r in rows if r["decision"] == "INCLUDE" and r["p_book"] is not None and r["kind"] == "player"]
    ok.sort(key=lambda r: (-r["p_book"], r["ticker"]))

    def build(skip, n, allow_w1):
        out, per_game, players = [], collections.Counter(), set()
        for r in ok[skip:]:
            if r["player"] in players or per_game[r["game_key"]] >= cr.MAX_LEGS_PER_CREW_GAME:
                continue
            if not allow_w1 and r["watch_codes"] and "W1_PTS_YES_LOW_WHISTLE" in r["watch_codes"] and \
                    sum(1 for o in out if "W1_PTS_YES_LOW_WHISTLE" in o["watch_codes"]) >= cr.MAX_HEADWIND_LEGS_PER_TICKET:
                continue
            out.append(r)
            players.add(r["player"])
            per_game[r["game_key"]] += 1
            if len(out) == n:
                break
        return out

    tickets = []
    for i, n in enumerate((6, 8, 10, 12)):
        lg = build(i * 3, n, False)
        lint = cr.ticket_lint(lg, 2.50, ticket_id="illustration_%d" % (i + 1))
        tickets.append({"ticket_id": lint["ticket_id"], "stake_usd": 2.50, "legs": lg})
        print(json.dumps({k: lint[k] for k in ("ticket_id", "stake_usd", "n_legs", "max_legs_one_crew", "legs_extreme_crew",
                                               "headwind_legs", "p_all_independent", "expected_misses", "warnings",
                                               "blocks", "status")}))
    w = cr.wave_lint(tickets, games)
    print(json.dumps({k: w[k] for k in ("tickets", "wave_usd", "share_by_game", "headwind_usd", "warnings", "faults", "status")}))
    if w1:
        blocked = sorted(w1, key=lambda r: -(r["p_book"] or 0))[0]
        rep = cr.pick_replacement(blocked, ok)
        print(json.dumps({"rung_switch_from": blocked["ticker"], "from_p_book": blocked["p_book"],
                          "to": rep["ticker"] if rep else None, "to_p_book": rep["p_book"] if rep else None,
                          "to_game": rep["game_key"] if rep else None, "to_bucket": rep["whistle_bucket"] if rep else None}))
    with open("%s/CLA-333_scripts/shadow_crew_rules_legs_%s_pool.jsonl" % (R, slate), "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "2026-12-27")

#!/usr/bin/env python3
"""CLA-387 worked example on a real 2026 slate plus lint fixtures.

Writes: example_slate.json, fixture_tickets.jsonl, golden_lint.jsonl
Run from research/claude_architect/reports/:  python3 CLA-387_scripts/example_and_fixtures.py
"""
import json, os, sys, math, collections

BASE = os.path.dirname(os.path.abspath(__file__))
REP = os.path.dirname(BASE)
sys.path.insert(0, BASE)
import bum387_rules as R  # noqa: E402


def jl(p):
    with open(os.path.join(REP, p)) as f:
        return [json.loads(l) for l in f if l.strip()]


games = {g["pk"]: g for g in jl("CLA-289_scripts/replay2026_games.jsonl") if g.get("kind") == "shadow_game"}
st = jl("CLA-355_scripts/st355.jsonl")

# eligible: safe floor, mid >= .90, ask < 1
by = collections.defaultdict(list)
for r in st:
    q = r.get("safe")
    if not q or q.get("mid") is None or q["mid"] < 0.90 or q["ask"] > 0.995:
        continue
    g = games.get(r["gp"])
    leg = {"leg_key": f"{r['gp']}-{r['pid']}-K{q['r']}+", "venue": "dabble", "sport": "MLB",
           "slate_date": r["date"], "game_pk": r["gp"], "market": "pitcher_k", "side": "yes",
           "rung": q["r"], "player_id": r["pid"], "mid": q["mid"], "ask": q["ask"],
           "first_pitch_utc": (g or {}).get("first_pitch_utc")}
    tag = R.tag_leg(leg, g, built_utc=None)
    by[r["date"]].append((leg, tag, q["y"]))

# choose the latest slate with >= 8 eligible legs and at least one L1 leg in the neutral top 6
best = None
for d in sorted(by, reverse=True):
    rows = by[d]
    if len(rows) < 8:
        continue
    srt = sorted(rows, key=lambda x: (-x[0]["mid"], x[0]["rung"], x[0]["player_id"]))
    if any(t["bum_ext"] == "L1" for _, t, _ in srt[:6]):
        best = d
        break


def block(rows, key, k=4):
    pick, seen = [], set()
    for x in sorted(rows, key=key):
        if x[0]["game_pk"] in seen:
            continue
        pick.append(x)
        seen.add(x[0]["game_pk"])
        if len(pick) == k:
            break
    return pick


rows = by[best]
neutral = block(rows, lambda x: (-x[0]["mid"], x[0]["rung"], x[0]["player_id"]))
bz = lambda x: x[1]["bum_z"] if x[1]["bum_z"] is not None else 0.0
bumfirst = block(rows, lambda x: (-bz(x), -x[0]["mid"], x[0]["player_id"]))
vetoL = block([x for x in rows if x[1]["bum_tier"] != "L"], lambda x: (-x[0]["mid"], x[0]["rung"], x[0]["player_id"]))


def summ(p):
    return {"legs": [x[0]["leg_key"] for x in p], "prod_mid": round(math.prod(x[0]["mid"] for x in p), 4),
            "prod_ask": round(math.prod(x[0]["ask"] for x in p), 4), "all_hit": all(x[2] == 1 for x in p)}


ex = {"slate": best,
      "legs": [{"leg_key": l["leg_key"], "rung": l["rung"], "mid": l["mid"], "ask": l["ask"],
                "ump": t["ump_name"], "bum_z": t["bum_z"], "csae_z": t["csae_z"], "tier": t["bum_tier"],
                "ext": t["bum_ext"], "flags": t["flags"], "result": y}
               for l, t, y in sorted(rows, key=lambda x: (-x[0]["mid"], x[0]["rung"], x[0]["player_id"]))],
      "neutral": summ(neutral), "bum_first": summ(bumfirst), "veto_L": summ(vetoL)}
with open(os.path.join(BASE, "example_slate.json"), "w") as f:
    json.dump(ex, f, indent=1)

# ---------------- lint fixtures ----------------
ex_legs = [x[0] for x in neutral]
ex_tags = {x[0]["leg_key"]: x[1] for x in neutral}


def mk_dabble(n, **over):
    legs = []
    for i in range(n):
        legs.append({"leg_key": f"D{i}", "sport": ["NBA", "NHL", "NFL", "NCAAF"][i % 4], "market": "game",
                     "side": "yes", "mid": 0.9, "p_leg": 0.9, "player_id": None})
    for k, v in over.items():
        legs[0][k] = v
    return legs


fx = [
    {"ticket_id": "T1_kalshi_plain_k_floor", "venue": "kalshi", "live": True,
     "legs": [dict(ex_legs[0], venue="kalshi", ticker="KXMLBKS-26SEP...-3", prot=False, p_leg=ex_legs[0]["mid"])],
     "tags": ex_tags},
    {"ticket_id": "T2_kalshi_total_kept_by_bum_veto", "venue": "kalshi", "live": True,
     "legs": [{"leg_key": "TOT1", "sport": "MLB", "market": "game_total", "side": "no", "ticker": "KXMLBTOTAL-X-12",
               "mid": 0.94, "p_leg": 0.94, "ump_action": "veto_pass"}], "tags": {"TOT1": {"flags": [], "bum_tier": "H"}}},
    {"ticket_id": "T3_dabble16_prob_shift_for_L1", "venue": "dabble", "live": False,
     "legs": mk_dabble(16, leg_key=ex_legs[0]["leg_key"], sport="MLB", market="pitcher_k", player_id=ex_legs[0]["player_id"],
                       rung=ex_legs[0]["rung"], mid=ex_legs[0]["mid"], p_leg=ex_legs[0]["mid"] - 0.02),
     "tags": ex_tags},
    {"ticket_id": "T4_dabble15", "venue": "dabble", "live": False, "legs": mk_dabble(15), "tags": {}},
    {"ticket_id": "T5_dabble16_four_tagged_floors_log_only", "venue": "dabble", "live": False,
     "legs": [dict(l, p_leg=l["mid"]) for l in ex_legs] + mk_dabble(12)[0:12], "tags": ex_tags},
    {"ticket_id": "T6_tighter_rung_after_cap", "venue": "dabble", "live": False,
     "legs": [dict(ex_legs[0], rung=ex_legs[0]["rung"] + 2, p_leg=ex_legs[0]["mid"])] + mk_dabble(15),
     "tags": ex_tags, "cap_events": [{"player_id": ex_legs[0]["player_id"], "market": "pitcher_k",
                                       "capped_rung": ex_legs[0]["rung"]}]},
    {"ticket_id": "T7_rank_uses_bum", "venue": "dabble", "live": False,
     "legs": [dict(ex_legs[0], p_leg=ex_legs[0]["mid"], rank_uses_bum=True)] + mk_dabble(15), "tags": ex_tags},
    {"ticket_id": "T8_live_kalshi_ncaab_leg", "venue": "kalshi", "live": True,
     "legs": [{"leg_key": "CBB1", "sport": "NCAAB", "market": "game", "side": "yes", "ticker": "KXNCAAMBGAME-X",
               "mid": 0.93, "p_leg": 0.93}], "tags": {}},
    {"ticket_id": "T9_mlb_leg_untagged", "venue": "kalshi", "live": False,
     "legs": [{"leg_key": "TOT9", "sport": "MLB", "market": "game_total", "side": "no", "ticker": "KXMLBTOTAL-Y-13",
               "mid": 0.95, "p_leg": 0.95}], "tags": {}},
]
with open(os.path.join(BASE, "fixture_tickets.jsonl"), "w") as f:
    for t in fx:
        f.write(json.dumps(t) + "\n")
with open(os.path.join(BASE, "golden_lint.jsonl"), "w") as f:
    for t in fx:
        f.write(json.dumps(R.lint_ticket(t)) + "\n")
print(json.dumps(ex, indent=1))
for t in fx:
    print(json.dumps(R.lint_ticket(t)))

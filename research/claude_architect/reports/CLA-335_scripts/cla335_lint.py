#!/usr/bin/env python3
"""cla335_lint.py - Python port of stage_lint.jq (rule set cla335.v1, schema cla335.rules.v1).

NOT EXECUTED. python3 is refused in the worker session that wrote this file.
The jq stage is the reference. Before relying on this port, run

    python3 cla335_lint.py td_dec26_27.jsonl tickets335.jsonl > out.jsonl
    python3 cla335_lint.py td_dec26_27.jsonl tests/fixture_tickets.jsonl > out_fixture.jsonl

and compare the parsed rows with shadow_cla335_tickets.jsonl and tests/out_fixture.jsonl.
Compare parsed JSON, not text: jq and Python print some floats differently.

Research only. Reads two JSONL files and prints rows. No database, no network, no orders.
"""
import json
import math
import re
import sys
from itertools import combinations, groupby

RHO = 0.13                      # teammates' same-direction points legs, report section 4.3
LOW_CUT, HIGH_CUT = 0.981, 1.027  # label cuts on idx (K = 600), frozen in CLA-150
S1_SFA = 1.020
G_WATCH = 1.0121                # upper-third cut of the game block index
WIDE = 0.05
MIN_GAMES = 10
KT = {"LA": "LAK", "NJ": "NJD", "SJ": "SJS", "TB": "TBL"}
PLAYER_SERIES = ("KXNHLPTS", "KXNHLGOAL", "KXNHLAST")
DIRECTED = ("player", "total", "teamtotal")


def kt(code):
    return KT.get(code, code)


def r3(x):
    """Round to 3 places the way jq does (halves away from zero)."""
    if x is None:
        return None
    y = x * 1000
    return (math.floor(y + 0.5) if y >= 0 else -math.floor(-y + 0.5)) / 1000


def split_teams(s):
    """Two Kalshi team codes from the tail of the game segment, e.g. BOSNJ, SJSEA, VGKSJ."""
    if len(s) == 6:
        return [s[0:3], s[3:6]]
    if len(s) == 4:
        return [s[0:2], s[2:4]]
    if s[0:2] in KT:
        return [s[0:2], s[2:5]]
    return [s[0:3], s[3:5]]


def label(f):
    if f is None or f["n"] < MIN_GAMES:
        return None
    if f["idx"] < LOW_CUT:
        return "low_block"
    if f["idx"] >= HIGH_CUT:
        return "high_block"
    return "mid_block"


def parse_leg(leg, d, td):
    p = leg["t"].split("-")
    tt = split_teams(p[1][7:])
    lt = [kt(x) for x in tt]
    ask, bid = leg.get("sa"), leg.get("sb")
    mid = (ask + bid) / 2 if ask is not None and bid is not None else ask
    ser = leg.get("ser")
    if ser in PLAYER_SERIES:
        i = 0 if p[2].startswith(tt[0]) else 1
        cls, team, th = "player", lt[i], int(p[3])
    elif ser == "KXNHLTOTAL":
        cls, team, th = "total", None, int(p[2])
    elif ser in ("KXNHLTEAMTOTAL", "KXNHLSPREAD"):
        m = re.match(r"^([A-Z]+)([0-9]+)", p[2])
        cls = "spread" if ser == "KXNHLSPREAD" else "teamtotal"
        team, th = kt(m.group(1)), int(m.group(2))
    else:
        cls, team, th = "other", kt(p[2] if len(p) > 2 else ""), None
    side = leg.get("side")
    out = {
        "t": leg["t"], "ser": ser, "side": side, "ask": ask, "bid": bid,
        "mid": r3(mid),
        "width": r3(ask - bid) if ask is not None and bid is not None else None,
        "prot": leg.get("prot"), "game": "-".join(lt),
        "cls": cls, "team": team, "th": th,
    }
    out["dir"] = ("low" if side == "no" else "high") if cls in DIRECTED else "none"
    out["opp"] = next((x for x in lt if x != team), None) if team is not None else None
    ics = [(td.get((d, x)) or {}).get("ic") for x in lt]
    out["gidx"] = None if any(v is None for v in ics) else r3(sum(ics) / 2)
    f = td.get((d, out["opp"])) if cls == "player" else None
    out["opp_idx"] = None if f is None else r3(f["idx"])
    out["opp_sfa"] = None if f is None else r3(f["sfa"])
    out["opp_label"] = label(f)
    out["s1"] = None if f is None else (f["idx"] < LOW_CUT and f["sfa"] >= S1_SFA)
    return out


def lint_ticket(tk, td):
    d = tk["d"]
    legs = [parse_leg(leg, d, td) for leg in tk.get("legs", [])]

    blocks = []
    bkey = lambda l: (l["game"], l["team"], l["dir"])
    players = sorted((l for l in legs if l["cls"] == "player"), key=bkey)
    for key, grp in groupby(players, key=bkey):
        g = list(grp)
        o = [math.sqrt((1 - l["mid"]) / l["mid"]) for l in g]
        prod = 1.0
        for l in g:
            prod *= l["mid"]
        b = {
            "game": key[0], "team": key[1], "opp": g[0]["opp"], "dir": key[2], "k": len(g),
            "opp_label": g[0]["opp_label"], "s1": g[0]["s1"], "opp_idx": g[0]["opp_idx"],
            "prod_mid": r3(prod),
            "dep_factor": r3(1 + RHO * (sum(o) ** 2 - sum(x * x for x in o)) / 2),
        }
        b["block_p"] = r3(b["prod_mid"] * b["dep_factor"])
        blocks.append(b)

    games = []
    gkey = lambda l: l["game"]
    for game, grp in groupby(sorted(legs, key=gkey), key=gkey):
        g = list(grp)
        opposed = sum(
            1 for a, b in combinations(g, 2)
            if a["dir"] != "none" and b["dir"] != "none" and a["dir"] != b["dir"]
            and (a["cls"] == "total" or b["cls"] == "total" or a["team"] == b["team"])
        )
        games.append({
            "game": game, "gidx": g[0]["gidx"], "legs": len(g),
            "player": sum(1 for l in g if l["cls"] == "player"),
            "boosters": sum(1 for l in g if l["cls"] != "player"),
            "opposed_pairs": opposed,
        })

    flags = []
    if any(b["k"] > 2 for b in blocks):
        flags.append("DEF_BLOCK_OVER_2")
    if any(g["opposed_pairs"] > 0 for g in games):
        flags.append("OPPOSED_PAIR_SAME_GAME")
    if any(g["player"] > 0 and g["boosters"] > 0 for g in games):
        flags.append("BOOSTER_SHARES_GAME_WITH_PLAYER_LEG")
    if any(g["boosters"] > 1 for g in games):
        flags.append("MULTI_BOOSTER_SAME_GAME")
    if any(l["width"] is not None and l["width"] > WIDE for l in legs):
        flags.append("WIDE_QUOTE")
    if any(l["cls"] == "player" and l["side"] == "no" and l["th"] == 1 for l in legs):
        flags.append("RUNG1_NO")
    if any(l["cls"] == "player" and l["side"] == "yes" and l["prot"] is not True for l in legs):
        flags.append("YES_PLAYER_NOT_PROT")
    if any(l["cls"] == "total" and l["side"] == "no" and l["th"] >= 10
           and l["gidx"] is not None and l["gidx"] >= G_WATCH for l in legs):
        flags.append("HIGH_BLOCK_GAME_WATCH")
    if any(l["s1"] is True for l in legs):
        flags.append("S1_LEAKY_LOW_BLOCK_LOG")
    if any(l["cls"] == "player" and l["opp_label"] is None for l in legs):
        flags.append("NO_DEF_HISTORY")

    return {
        "schema": "cla335.rules.v1", "rule_set": "cla335.v1", "action": "log_only",
        "slate_date": d, "ticket_tag": tk.get("tag"), "stake": tk.get("stake"),
        "target_multiple": tk.get("tgt"), "filled_mult": tk.get("fm"), "n_legs": tk.get("n"),
        "protected_picks": tk.get("pp"), "nhl_legs": len(legs),
        "def_blocks": blocks, "games": games, "flags": flags, "legs": legs,
    }


def m1_bar(p_new, group_mids, rho=RHO):
    """Rule M1: smallest multiple ratio at which a second same-defence leg is fair."""
    o_new = (1 - p_new) / p_new
    credit = 1 + rho * sum(math.sqrt(o_new * (1 - p) / p) for p in group_mids)
    return 1 / (p_new * credit)


def load(td_path, tickets_path):
    td = {}
    with open(td_path) as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("k") == "td":
                f = r["f"]
                td[(r["d"], r["t"])] = {"n": f["n"], "last": f.get("last"), "idx": f["idx"],
                                        "ic": f["idx_cal"], "sfa": f["sfa"]}
    with open(tickets_path) as fh:
        tickets = [json.loads(line) for line in fh if line.strip()]
    return td, tickets


def main(argv):
    if len(argv) != 3:
        sys.stderr.write("usage: cla335_lint.py <td_rows.jsonl> <tickets.jsonl>\n")
        return 2
    td, tickets = load(argv[1], argv[2])
    for tk in tickets:
        if tk.get("d") is None:
            continue
        print(json.dumps(lint_ticket(tk, td), separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

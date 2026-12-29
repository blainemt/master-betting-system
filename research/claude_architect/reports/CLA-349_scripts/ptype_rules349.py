#!/usr/bin/env python3
"""CLA-349 possession-type leg-rule lint (schema cla349.ptype_rules.v1).

NEVER EXECUTED. python3 is refused in the worker session that wrote this file.
It is a line-by-line port of stage_rules349.jq, which did run (inline) on the
fixture and on the Dec 27 tickets. Before trusting it, run:

    python3 -m unittest test_ptype_rules349 -v

The golden outputs in tests/ come from the jq stage; if this port disagrees
with them, the jq output is right.

Research / shadow only: every row carries action "none", p_adj 0, stake_usd 0.
Reads pre-bet ticket fields only. Opens no database and no result file.

Usage (after the unittest passes):
    python3 ptype_rules349.py FEED.jsonl TICKET.json [TICKET.json ...] > shadow.jsonl
"""
import json
import math
import re
import sys

SCHEMA = "cla349.ptype_rules.v1"
SLATE = "2026-12-27"
S1 = "S1_TRDEP_PROT_UNDER_96"
SPORTS_IN_SCOPE = ("NBA", "NFL", "NHL", "NCAAF", "MLB")

# Shadow shifts (points of probability against the ask), report section on *PROT bands.
SHIFT_S1 = -0.19
SHIFT_90_95 = -0.075
SHIFT_BELOW_90 = -0.032
S4_SHARE_CAP = 0.20

_TL = {192: 97, 193: 97, 194: 97, 195: 97, 196: 97, 197: 97, 199: 99, 200: 101, 201: 101,
       202: 101, 203: 101, 204: 105, 205: 105, 206: 105, 207: 105, 209: 110, 210: 111,
       211: 111, 212: 111, 213: 111, 214: 111, 216: 111, 217: 117, 218: 117, 219: 117,
       220: 117, 221: 121, 224: 97, 225: 97, 226: 97, 227: 97, 228: 97, 229: 97, 231: 99,
       232: 101, 233: 101, 234: 101, 235: 101, 236: 105, 237: 105, 238: 105, 239: 105,
       241: 110, 242: 111, 243: 111, 244: 111, 245: 111, 246: 111, 248: 111, 249: 117,
       250: 117, 251: 117, 252: 117, 253: 121, 262: 99, 263: 99, 268: 99, 269: 99,
       272: 100, 273: 100, 275: 101, 279: 101, 287: 103, 291: 103, 299: 105, 311: 107,
       322: 108, 324: 110, 326: 110, 351: 115, 352: 115, 353: 115, 363: 117, 381: 122,
       382: 122}


def r4(x):
    """jq: (.*10000|round)/10000 ; jq round is half away from zero."""
    y = x * 10000
    return math.copysign(math.floor(abs(y) + 0.5), y) / 10000


def clamp(p):
    return max(min(p, 0.999), 0.001)


def tier_of(ask):
    if ask is None:
        return "BELOW_85"  # jq: null compares below every number
    if ask >= 0.96:
        return "SECURE_96"
    if ask >= 0.90:
        return "BAND_90_95"
    if ask >= 0.85:
        return "BAND_85_89"
    return "BELOW_85"


def name_key(player):
    s = "".join(chr(_TL.get(ord(ch), ord(ch))) for ch in player)
    s = "".join(ch.lower() if "A" <= ch <= "Z" else ch for ch in s)  # ascii_downcase
    return re.sub("[^a-z]", "", s)


def _alt(a, b):
    """jq a // b : b when a is null or false."""
    return b if a is None or a is False else a


def run_stage(rows):
    """rows: parsed JSON values in input order (feed rows and ticket objects)."""
    feed = {}
    for r in rows:
        if isinstance(r, dict) and "schema" in r and r.get("kind") == "player" and r.get("slate") == SLATE:
            feed[r.get("name_key")] = {"fl": r.get("flags"), "trs": r.get("tr_pts_share"),
                                       "st": r.get("status"), "team": r.get("team"),
                                       "leak": r.get("leak_ok")}
    tickets = [r for r in rows if isinstance(r, dict) and "legs" in r]
    out = []
    per_ticket = []
    for t in tickets:
        legs0 = []
        for l in t["legs"]:
            player = l.get("player")
            nk = None if player is None else name_key(player)
            isprop = re.search("prop", _alt(l.get("kind"), "")) is not None
            mod = l.get("sport") == "NBA" and isprop
            f = feed.get(nk) if (mod and nk is not None) else None
            ask, bid = l.get("side_ask"), l.get("side_bid")
            row = {
                "schema": SCHEMA, "row": "leg", "slate": SLATE, "ticket": t.get("ticket"),
                "ladder": t.get("target_multiple"), "leg_ticker": l.get("ticker"),
                "sport": l.get("sport"), "kind": l.get("kind"), "series": l.get("series"),
                "side": l.get("side"), "player": player, "name_key": nk,
                "team": _alt(l.get("player_team"), None if f is None else f["team"]),
                "feed_team": None if f is None else f["team"],
                "game_key": l.get("game_key"), "ask": ask, "bid": bid,
                "quote_width": None if bid is None else r4(ask - bid),
                "mid": ask if bid is None else r4((ask + bid) / 2),
                "module": "ptype" if mod else "NA",
                "feed_status": (("NO_ROW" if f is None else f["st"]) if mod else None),
                "ptype_flags": [] if f is None else f["fl"],
                "tr_pts_share": None if f is None else f["trs"],
                "price_tier": tier_of(ask),
            }
            xprot = l.get("protected") is True
            xleak = None if f is None else f["leak"]
            hits = []
            series = _alt(l.get("series"), "")
            if isprop and row["side"] == "yes" and ((not xprot) or re.search("PROT$", series) is None):
                hits.append("H1_YES_PROP_NOT_PROT")
            if row["sport"] not in SPORTS_IN_SCOPE:
                hits.append("H2_SPORT_OUT_OF_SCOPE")
            if row["quote_width"] is not None and row["quote_width"] >= 0.05:
                hits.append("W1_WIDE_QUOTE")
            if mod and (row["feed_status"] not in ("OK", "OK_STALE") or xleak is not True):
                hits.append("W2_FEED_MISSING")
            if isprop and row["side"] == "no":
                hits.append("W3_PLAYER_NO_CEILING")
            if mod and row["side"] == "yes" and ask is not None and ask < 0.96 and "TR_DEP_HI" in row["ptype_flags"]:
                hits.append(S1)
            row["rule_hits"] = hits
            legs0.append((row, xprot))

        s1 = [r for r, _ in legs0 if S1 in r["rule_hits"]]
        by_team = {}
        by_player = {}
        for r in s1:
            by_team.setdefault(r["feed_team"], set()).add(r["name_key"])
            by_player[r["name_key"]] = by_player.get(r["name_key"], 0) + 1
        clusters = sorted(tm for tm, names in by_team.items() if len(names) >= 2)
        stacks = sorted(nk for nk, n in by_player.items() if n >= 2)

        legs, n_rows, ps_all = [], [], []
        for r, xprot in legs0:
            is1 = S1 in r["rule_hits"]
            h = list(r["rule_hits"])
            if is1:
                if r["feed_team"] in clusters:
                    h.append("S2_TRDEP_TEAM_CLUSTER")
                if r["name_key"] in stacks:
                    h.append("S2B_TRDEP_PLAYER_STACK")
            if any(x.startswith("H") for x in h):
                v = "BLOCK_HARD"
            elif is1:
                v = "VETO_SHADOW"
            elif h:
                v = "WARN"
            else:
                v = "PASS"
            np_ = r["module"] == "ptype" and r["side"] == "yes" and xprot
            if np_:
                if is1:
                    shift = SHIFT_S1
                elif r["price_tier"] == "SECURE_96":
                    shift = 0
                elif r["price_tier"] == "BAND_90_95":
                    shift = SHIFT_90_95
                else:
                    shift = SHIFT_BELOW_90
                ps = clamp(r["ask"] + shift)
                n_rows.append((r, ps))
            else:
                ps = r["ask"]
            ps_all.append(ps)
            r = dict(r, rule_hits=h, verdict=v, action="none", p_adj=0, stake_usd=0)
            legs.append(r)

        def tier_count(name):
            return sum(1 for r, _ in n_rows if r["price_tier"] == name)

        games = {}
        for r in legs:
            if r["module"] == "ptype":
                games[r["game_key"]] = games.get(r["game_key"], 0) + 1
        verdicts = {}
        for r in legs:
            verdicts[r["verdict"]] = verdicts.get(r["verdict"], 0) + 1
        ratio = 1
        for r, ps in n_rows:
            ratio = ratio * (ps / r["ask"])
        trow = {
            "schema": SCHEMA, "row": "ticket", "slate": SLATE, "ticket": t.get("ticket"),
            "ladder": t.get("target_multiple"), "stake_usd_ticket": t.get("stake"),
            "n_legs": len(legs),
            "nba_prot_yes": {"n": len(n_rows), "SECURE_96": tier_count("SECURE_96"),
                             "BAND_90_95": tier_count("BAND_90_95"),
                             "BAND_85_89": tier_count("BAND_85_89"),
                             "BELOW_85": tier_count("BELOW_85")},
            "n_s1": len(s1), "s1_players": sorted(set(r["player"] for r in s1)),
            "n_team_clusters": len(clusters), "team_clusters": clusters,
            "n_player_stacks": len(stacks),
            "max_legs_one_game": max(games.values()) if games else 0,
            "verdicts": verdicts,
            "exp_miss_ask": r4(sum(1 - r["ask"] for r in legs)) if legs else 0,
            "exp_miss_mid": r4(sum(1 - r["mid"] for r in legs)) if legs else 0,
            "exp_miss_shadow": r4(sum(1 - p for p in ps_all)) if legs else 0,
            "value_ratio_shadow": r4(ratio),
            "ticket_verdict": "S3_TRDEP_TICKET_CAP" if len(s1) > 1 else "OK",
            "action": "none", "p_adj": 0, "stake_usd": 0,
        }
        out.extend(legs)
        out.append(trow)
        s1_unique = sorted(set((r["player"], r["name_key"]) for r in s1))
        per_ticket.append({"s1": s1_unique, "stake": t.get("stake"), "ticket": t.get("ticket"),
                           "n": len(legs)})

    tot = sum(x["stake"] for x in per_ticket) if per_ticket else 0
    acc = {}
    for x in per_ticket:
        for player, nk in x["s1"]:
            a = acc.setdefault(nk, {"player": player, "tickets": 0, "usd": 0})
            a["tickets"] += 1
            a["usd"] += x["stake"]
    pl = []
    for nk in sorted(acc):
        a = acc[nk]
        pl.append({"player": a["player"], "tickets": a["tickets"], "usd": r4(a["usd"]),
                   "share": r4(a["usd"] / tot) if tot > 0 else 0})
    pl.sort(key=lambda p: -p["usd"])  # stable: ties keep name_key order, as in jq
    out.append({
        "schema": SCHEMA, "row": "slate", "slate": SLATE, "tickets": len(per_ticket),
        "total_stake_usd": r4(tot), "n_leg_rows": sum(x["n"] for x in per_ticket),
        "s1_players": pl,
        "S4_TRDEP_SLATE_USD_CAP": [p["player"] for p in pl if p["share"] > S4_SHARE_CAP],
        "action": "none", "p_adj": 0, "stake_usd": 0,
    })
    return out


def read_values(path):
    """Concatenated JSON values (JSONL or pretty-printed objects), like jq -s."""
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    dec = json.JSONDecoder()
    i, n, vals = 0, len(text), []
    while i < n:
        while i < n and text[i].isspace():
            i += 1
        if i >= n:
            break
        val, i = dec.raw_decode(text, i)
        vals.append(val)
    return vals


def main(argv):
    rows = []
    for p in argv[1:]:
        rows.extend(read_values(p))
    for r in run_stage(rows):
        sys.stdout.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main(sys.argv)

#!/usr/bin/env python3
"""CLA-348 leg rules: plain-Python port of the jq stages S1 (game tagger) and S2 v2 (ticket and wave lint).

NEVER EXECUTED IN THIS RUNNER. Python is refused for Claude Architect parallel workers, so this
file was written against the jq text in s1_legrules.jq and s2_ticketlint.jq (v2) and has not been
run once. Treat it as an unverified port until test_cla348_legrules.py passes.

Research and shadow use only. Nothing here places a bet, reads a database or changes a leg
probability: every output row carries prob_adjustment 0.

Deliberate parity with the jq, including its known defects (see fork_findings.md):
  * mode must be exactly "kalshi" or "dabble"; any other value skips the standing-order checks.
  * a rung passed as a string compares above 500 (jq orders strings above numbers).
  * team-total and spread legs are not checked by the total-rung or distance rules.

Usage:
    python3 cla348_legrules.py lint  fixtures_input_v2.json      > out.jsonl
    python3 cla348_legrules.py tag   shadow_poss_a.jsonl [more]  > legrules.jsonl
"""
import json
import math
import sys

CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
# Upper-tail counts of (final total - closing total) measured in pass p02 (games, >=15, >=20, >=25).
REF = {
    "NBA": {"n": 328, "k15": 72, "k20": 39, "k25": 23},
    "NCAAB": {"n": 1730, "k15": 307, "k20": 198, "k25": 117},
}
TOTAL_TYPES = ("total_no_over", "total_yes_over", "total_no_under", "total_yes_under")
PLAYER_TYPES = ("player_floor", "player_ceiling")


def jq_round(x):
    """jq round(): half away from zero."""
    return math.copysign(math.floor(abs(x) + 0.5), x)


def r3(x):
    return jq_round(x * 1000) / 1000


def r4(x):
    return jq_round(x * 10000) / 10000


def alt(value, default):
    """jq  a // b : b when a is null or false."""
    return default if (value is None or value is False) else value


def tostring(value):
    return value if isinstance(value, str) else json.dumps(value)


def dig(obj, *keys):
    for key in keys:
        if not isinstance(obj, dict):
            return None
        obj = obj.get(key)
    return obj


def group_sorted(items, keyfn):
    """jq group_by: groups ordered by key, members in input order."""
    groups = {}
    for item in items:
        groups.setdefault(keyfn(item), []).append(item)
    return [groups[k] for k in sorted(groups)]


# --------------------------------------------------------------------------- S1
def tag_games(rows):
    """cla253.poss.v1 game_side rows -> cla348.legrules.v1 rows (one per game, from the home row)."""
    out = []
    for r in rows:
        if not (r.get("schema") == "cla253.poss.v1" and r.get("row") == "game_side"
                and r.get("home_away") == "home"):
            continue
        sport = r.get("sport")
        t = REF.get(sport)
        pa = dig(r, "rank", "apl_g_pct")
        pt = dig(r, "rank", "tr_g_pct")
        sp = dig(r, "market", "spread")
        if pa is None:
            pace = "NA"
        elif pa < 0.3333:
            pace = "FAST"
        elif pa > 0.6667:
            pace = "SLOW"
        else:
            pace = "MID"
        if pt is None:
            trans = "NA"
        elif pt < 0.3333:
            trans = "LO"
        elif pt > 0.6667:
            trans = "HI"
        else:
            trans = "MID"
        if sp is None:
            ot = "NA"
        elif sport == "NCAAB":
            a = abs(sp)
            ot = "HI" if a < 3 else ("LO" if a >= 13 else "MID")
        else:
            ot = "BASE"
        ref = None
        if t is not None:
            ref = {
                "n_games": t["n"],
                "hit_at_close_plus_15": r3(1 - t["k15"] / t["n"]),
                "hit_at_close_plus_20": r3(1 - t["k20"] / t["n"]),
                "hit_at_close_plus_25": r3(1 - t["k25"] / t["n"]),
            }
        out.append({
            "schema": "cla348.legrules.v1",
            "sport": sport,
            "slate": r.get("slate"),
            "game_id": r.get("game_id"),
            "tip_utc": r.get("tip_utc"),
            "home": r.get("team"),
            "away": r.get("opp"),
            "source_status": r.get("status"),
            "leak_ok": r.get("leak_ok"),
            "shadow_only": True,
            "prob_adjustment": 0,
            "live_ok": sport != "NCAAB",
            "feat": {
                "poss_exp": dig(r, "matchup", "poss_exp"),
                "apl_g": dig(r, "matchup", "apl_g"),
                "tr_g": dig(r, "matchup", "tr_g"),
                "apl_g_pct": pa,
                "tr_g_pct": pt,
                "total": dig(r, "market", "total"),
                "spread": sp,
            },
            "pace_class": pace,
            "transition_class": trans,
            "ot_risk": ot,
            "no_over_ref": ref,
            "tags": {"yes_floor": "NO_ACTION", "no_over_tail": "DISTANCE_AND_OT_ONLY",
                     "side": "NO_ACTION", "dabble": "NO_ACTION"},
            "consumer": {"parlay_builder": "ignore", "dabble_builder": "ignore",
                         "prebet_audit": "log", "postmortem": "tag"},
        })
    return out


# --------------------------------------------------------------------------- S2 v2
def games_index(games):
    return {tostring(g.get("game_id")): g for g in (games or [])}


def _legs(ticket):
    legs = []
    for i, leg in enumerate(alt(ticket.get("legs"), [])):
        row = dict(leg)
        row["i"] = i
        row["gk"] = tostring(alt(leg.get("game_id"), "NA"))
        legs.append(row)
    return legs


def _rung_is_big(rung):
    rung = alt(rung, 0)
    if isinstance(rung, str):      # jq orders strings above numbers (defect D2, kept for parity)
        return True
    return rung >= 500


def lint_ticket(ticket, games):
    """One ticket + game index (dict from games_index) -> cla348.ticketlint.v2 row."""
    G = games
    t = ticket
    mode = t.get("mode")
    L = _legs(t)
    n = len(L)
    tot = [l for l in L if l.get("leg_type") in TOTAL_TYPES]
    boost = [l for l in L if l.get("leg_type") == "total_no_over"]
    pl = [l for l in L if l.get("leg_type") in PLAYER_TYPES]
    bg = []
    for grp in group_sorted(L, lambda l: l["gk"]):
        risk = sum(-math.log(l["mid"]) for l in grp
                   if l.get("mid") is not None and l["mid"] > 0)
        bg.append({"game_id": grp[0]["gk"], "n": len(grp), "idx": [l["i"] for l in grp], "risk": risk})
    base = 4 if (mode == "dabble" or _rung_is_big(t.get("rung"))) else 3
    gcap = max(base, math.floor(n * 0.25))
    tcap = max(2, math.floor(n * 0.15))

    F = []
    for l in L:
        if l.get("sport") not in CORE:
            F.append({"code": "SPORT_NOT_CORE", "severity": "BLOCK", "leg_idx": l["i"], "game_id": l["gk"]})
    for l in L:
        if l.get("sport") == "NCAAB" and mode == "kalshi" and t.get("shadow") is not True:
            F.append({"code": "NCAAB_LIVE_EXCLUDED", "severity": "BLOCK", "leg_idx": l["i"], "game_id": l["gk"]})
    for l in L:
        if mode == "kalshi" and l.get("leg_type") == "player_floor" and l.get("protected") is not True:
            F.append({"code": "PROT_REQUIRED", "severity": "BLOCK", "leg_idx": l["i"], "game_id": l["gk"]})
    for l in L:
        if mode == "kalshi" and l.get("leg_type") == "player_ceiling":
            if l.get("owner_requested") is True:
                F.append({"code": "OWNER_REQUESTED_NO", "severity": "INFO", "leg_idx": l["i"], "game_id": l["gk"]})
            else:
                F.append({"code": "PLAYER_NO_CEILING", "severity": "BLOCK", "leg_idx": l["i"], "game_id": l["gk"]})
    if mode == "dabble" and n != 16:
        F.append({"code": "DABBLE_NOT_16", "severity": "BLOCK", "leg_idx": None, "game_id": None, "n": n})
    for grp in group_sorted(tot, lambda l: l["gk"] + "|" + l["leg_type"]):
        if len(grp) > 1:
            F.append({"code": "PT_TOTAL_RUNGS_SAME_GAME", "severity": "BLOCK",
                      "leg_idx": [l["i"] for l in grp], "game_id": grp[0]["gk"]})
    for grp in group_sorted(tot, lambda l: l["gk"]):
        if len(set(l["leg_type"] for l in grp)) > 1:
            F.append({"code": "PT_TOTAL_CORRIDOR_INFO", "severity": "INFO",
                      "leg_idx": [l["i"] for l in grp], "game_id": grp[0]["gk"]})
    for l in boost:
        if l.get("sport") not in ("NBA", "NCAAB"):
            continue
        close = l.get("close") if l.get("close") is not None else dig(G.get(l["gk"]), "feat", "total")
        if l.get("thr") is None or close is None:
            continue
        d = l["thr"] - close
        if d < 20:
            F.append({"code": "PT_BOOSTER_DISTANCE", "severity": "BLOCK", "leg_idx": l["i"],
                      "game_id": l["gk"], "distance": d})
        elif d < 25:
            F.append({"code": "PT_BOOSTER_DISTANCE", "severity": "WARN", "leg_idx": l["i"],
                      "game_id": l["gk"], "distance": d})
    for b in boost:
        same = [l for l in pl if l["gk"] == b["gk"] and l.get("leg_type") == "player_floor"]
        if any(l.get("market") == "points" for l in same):
            F.append({"code": "PT_BOOSTER_WITH_POINTS_FLOOR", "severity": "WARN", "leg_idx": b["i"], "game_id": b["gk"]})
        elif same:
            F.append({"code": "PT_BOOSTER_SHARES_GAME", "severity": "INFO", "leg_idx": b["i"], "game_id": b["gk"]})
    for g in bg:
        if g["n"] > gcap:
            F.append({"code": "PT_GAME_CAP", "severity": "WARN", "leg_idx": g["idx"],
                      "game_id": g["game_id"], "n": g["n"], "cap": gcap})
    for grp in group_sorted([l for l in pl if l.get("team") is not None], lambda l: l["gk"] + "|" + l["team"]):
        if len(grp) > tcap:
            F.append({"code": "PT_TEAM_CAP", "severity": "WARN", "leg_idx": [l["i"] for l in grp],
                      "game_id": grp[0]["gk"], "team": grp[0]["team"], "n": len(grp), "cap": tcap})
    for grp in group_sorted([l for l in pl if l.get("player") is not None], lambda l: l["player"]):
        if len(grp) > 1:
            F.append({"code": "PT_PLAYER_DUP", "severity": "WARN", "leg_idx": [l["i"] for l in grp],
                      "game_id": grp[0]["gk"], "player": grp[0]["player"]})
    for l in boost:
        if dig(G.get(l["gk"]), "ot_risk") == "HI":
            F.append({"code": "PT_OT_RISK_INFO", "severity": "INFO", "leg_idx": l["i"], "game_id": l["gk"]})
    for l in L:
        g = G.get(l["gk"])
        if g is not None and (g.get("pace_class") in ("FAST", "SLOW") or g.get("transition_class") in ("HI", "LO")):
            F.append({"code": "PT_PACE_FLAG_INFO", "severity": "INFO", "leg_idx": l["i"], "game_id": l["gk"],
                      "pace_class": g.get("pace_class"), "transition_class": g.get("transition_class")})
    for l in L:
        if G.get(l["gk"]) is None:
            F.append({"code": "PT_NO_FEED_ROW", "severity": "INFO", "leg_idx": l["i"], "game_id": l["gk"]})

    R = sum(g["risk"] for g in bg)
    max_n = max((g["n"] for g in bg), default=None)
    p = None
    if n > 0 and all(l.get("mid") is not None for l in L):
        p = 1.0
        for l in L:
            p *= l["mid"]
        p = r4(p)
    sev = [f["severity"] for f in F]
    verdict = "BLOCK" if "BLOCK" in sev else ("WARN" if "WARN" in sev else "PASS")
    return {
        "schema": "cla348.ticketlint.v2",
        "ticket_id": t.get("ticket_id"),
        "mode": mode,
        "rung": t.get("rung"),
        "stake": t.get("stake"),
        "n_legs": n,
        "n_games": len(bg),
        "max_legs_one_game": max_n,
        "game_cap": gcap,
        "team_cap": tcap,
        "top_game_leg_share": r4(max_n / n) if n > 0 else None,
        "top_game_risk_share": r4(max(g["risk"] for g in bg) / R) if R > 0 else None,
        "n_boosters": len(boost),
        "p_mid_product": p,
        "prob_adjustment": 0,
        "verdict": verdict,
        "findings": F,
    }


def lint_wave(doc, ticket_rows=None):
    """Whole input document -> cla348.wavelint.v2 row. Dollars are split by leg share per game."""
    tickets = alt(doc.get("tickets"), [])
    if ticket_rows is None:
        G = games_index(doc.get("games"))
        ticket_rows = [lint_ticket(t, G) for t in tickets]
    KT = [t for t in tickets if t.get("mode") == "kalshi"]
    W = sum(alt(t.get("stake"), 0) for t in KT)
    cap = max(W * 0.25, alt(doc.get("wave_floor_dollars"), 10))
    parts = []
    for t in KT:
        legs = alt(t.get("legs"), [])
        n = len(legs)
        stake = alt(t.get("stake"), 0)
        for grp in group_sorted(legs, lambda l: tostring(alt(l.get("game_id"), "NA"))):
            parts.append({"g": tostring(alt(grp[0].get("game_id"), "NA")), "st": stake,
                          "w": (stake * len(grp) / n) if n > 0 else 0})
    X = []
    for grp in group_sorted(parts, lambda p: p["g"]):
        d = sum(p["st"] for p in grp)
        dw = sum(p["w"] for p in grp)
        X.append({"game_id": grp[0]["g"], "dollars_touching": d, "dollars_leg_share": r4(dw),
                  "tickets": len(grp), "share_leg": r4(dw / W) if W > 0 else None})
    verdicts = {}
    for row in sorted(ticket_rows, key=lambda r: r["verdict"]):
        verdicts[row["verdict"]] = verdicts.get(row["verdict"], 0) + 1
    return {
        "schema": "cla348.wavelint.v2",
        "scope": "kalshi tickets in the input",
        "wave_dollars": W,
        "n_tickets": len(KT),
        "game_cap_dollars": cap,
        "exposure": sorted(X, key=lambda x: -x["dollars_leg_share"]),
        "over_cap": [x["game_id"] for x in X if x["dollars_leg_share"] > cap],
        "verdicts": verdicts,
    }


def lint_document(doc):
    G = games_index(doc.get("games"))
    rows = [lint_ticket(t, G) for t in alt(doc.get("tickets"), [])]
    return rows + [lint_wave(doc, rows)]


def _read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main(argv):
    if len(argv) < 3 or argv[1] not in ("lint", "tag"):
        sys.stderr.write(__doc__)
        return 2
    if argv[1] == "lint":
        with open(argv[2]) as fh:
            doc = json.load(fh)
        out = lint_document(doc)
    else:
        rows = []
        for path in argv[2:]:
            rows.extend(_read_jsonl(path))
        out = tag_games(rows)
    for row in out:
        sys.stdout.write(json.dumps(row, separators=(",", ":")) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

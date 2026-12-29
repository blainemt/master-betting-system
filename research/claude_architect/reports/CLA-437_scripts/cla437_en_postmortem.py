#!/usr/bin/env python3
"""CLA-437 empty-net post-mortem and pre-bet shadow tagger (research prototype).

NOT EXECUTED in the parallel runner (python3 is refused there). The jq passes in
README.md are the reference; this port mirrors them. Standard library only.
Never opens a database, never calls a trading API, never edits production code.

Usage
  python3 cla437_en_postmortem.py --selftest
  python3 cla437_en_postmortem.py postmortem --tickets tickets437.jsonl --out pm437.jsonl
  python3 cla437_en_postmortem.py shadow --legs prebet_legs.jsonl --slate 2026-12-28 --out shadow437.jsonl

Inputs
  tickets437.jsonl : one ticket per line, legs carry fam, side, k, st, en, x6, o
                     (built by the E3 jq pass in README.md).
  prebet_legs.jsonl: pre-bet leg rows {ticket_tag, ticker, side, ask, bid, pf}
                     where pf = no-vig pre-game win probability of the leg team
                     captured before placement (null if unknown).
"""
import argparse
import json
import sys

SCHEMA_PM = "cla437.pm.v1"
SCHEMA_LEG = "cla437.leg.v1"
SCHEMA_TICKET = "cla437.ticket.v1"

# League team-margin exceedance, Sep 29 to Dec 26 2026 (611 games, g343.jsonl).
P_MARGIN_GE = {1: 0.5, 2: 0.2889, 3: 0.1989, 4: 0.0851, 5: 0.0311, 6: 0.0164}
REUSE_TICKETS_CAP = 10
REUSE_STAKE_SHARE_CAP = 0.25
PLAYER_FAMS = ("PTS", "GOAL", "AST")


def parse_ticker(tk):
    """Return (fam, game_key, team_or_None, rung) for KXNHL tickers."""
    parts = tk.split("-")
    if not parts[0].startswith("KXNHL"):
        return ("other", None, None, None)
    fam = parts[0][len("KXNHL"):]
    gk = parts[1] if len(parts) > 1 else None
    if fam in PLAYER_FAMS:
        token = "".join(c for c in parts[2] if not c.isdigit())
        return (fam, gk, token, int(parts[3]))
    if fam == "TOTAL":
        return (fam, gk, None, int(parts[2]))
    if fam == "GAME":
        return (fam, gk, parts[2], 1)
    team = "".join(c for c in parts[2] if not c.isdigit())
    rung = int("".join(c for c in parts[2] if c.isdigit()))
    return (fam, gk, team, rung)


def leg_hit(side, stat, k):
    return stat >= k if side == "yes" else stat < k


def postmortem_leg(leg):
    """Classify a graded NHL leg. en = empty-net-for part, x6 = own-goalie-pulled part."""
    if leg.get("fam") in (None, "other") or leg.get("st") is None:
        return None
    st, k, side = leg["st"], leg["k"], leg["side"]
    en, x6 = leg.get("en") or 0, leg.get("x6") or 0
    hit = leg_hit(side, st, k)
    cf_en = leg_hit(side, st - en, k)
    cf_pg = leg_hit(side, st - en - x6, k)
    cause = "NONE"
    if not hit and cf_en:
        cause = "EN_FOR"
    elif not hit and cf_pg:
        cause = "SIX_ON_FIVE"
    made = "NONE"
    if hit and not cf_en:
        made = "EN_FOR"
    elif hit and not cf_pg:
        made = "SIX_ON_FIVE"
    ledger_hit = leg.get("o") == "hit"
    return {
        "schema": SCHEMA_PM, "ticker": leg["tk"], "side": side, "fam": leg["fam"],
        "rung": k, "stat": st, "en_part": en, "x6_part": x6, "box_hit": hit,
        "ledger_agrees": ledger_hit == hit, "cf_no_en_hit": cf_en,
        "cf_no_pulled_goalie_hit": cf_pg, "miss_cause": cause, "hit_made_by": made,
    }


def postmortem_ticket(t):
    legs = [l for l in t["legs"] if l.get("o") != "void"]
    rows = [postmortem_leg(l) for l in legs]

    def cf_ok(l, r, key):
        if r is None or not r["ledger_agrees"]:
            return l.get("o") == "hit"
        return r[key]

    win = t.get("m", 0) == 0
    win_en = all(cf_ok(l, r, "cf_no_en_hit") for l, r in zip(legs, rows))
    win_pg = all(cf_ok(l, r, "cf_no_pulled_goalie_hit") for l, r in zip(legs, rows))
    return {
        "schema": SCHEMA_PM + ".ticket", "ticket": t["t"], "won": win,
        "won_without_en": win_en, "won_without_pulled_goalie": win_pg,
        "killed_by_en": (not win) and win_en,
        "killed_by_pulled_goalie": (not win) and win_pg,
        "made_by_en": win and not win_en,
        "en_caused_misses": sum(1 for r in rows if r and r["ledger_agrees"] and r["miss_cause"] != "NONE"),
        "legs": [r for r in rows if r],
    }


def en_harm_team(fam, side, team):
    """Team whose empty-net goal would make this leg lose (None = no harm)."""
    if side != "no":
        return None
    if fam in ("SPREAD", "TEAMTOTAL") or fam in PLAYER_FAMS:
        return team
    if fam == "TOTAL":
        return "ANY"
    return None


def safer_rung_ask(ask, k, to):
    """Rough NO-side price at a looser spread rung, scaling the YES complement."""
    r = P_MARGIN_GE[to] / P_MARGIN_GE[k]
    return 1 - (1 - ask) * r


def shadow_legs(rows, slate, stake_by_ticket=None):
    stake_by_ticket = stake_by_ticket or {}
    slate_stake = sum(stake_by_ticket.values()) or None
    out, by_ticket, reuse = [], {}, {}
    for r in rows:
        fam, gk, team, k = parse_ticker(r["ticker"])
        if fam == "other":
            continue
        side = r.get("side", "yes")
        ask, bid = r.get("ask"), r.get("bid")
        flags = []
        if fam == "SPREAD" and side == "no" and k <= 3:
            flags.append("EN_SPREAD_NARROW")          # warn; veto at k == 2 (CLA-343 W2_NO_ANCHOR)
            if ask is not None:
                flags.append("SAFER_RUNG_EST_%.3f" % safer_rung_ask(ask, k, 4))
        if fam in PLAYER_FAMS and side == "no":
            flags.append("PLAYER_NO_CEILING_BANNED")  # standing order, veto
        if fam == "SPREAD" and side == "yes":
            flags.append("YES_SPREAD")                # CLA-343 veto
        harm = en_harm_team(fam, side, team)
        key = r["ticker"] + "|" + side
        reuse.setdefault(key, set()).add(r["ticket_tag"])
        verdict = "VETO" if any(f in ("PLAYER_NO_CEILING_BANNED", "YES_SPREAD") for f in flags) or (
            fam == "SPREAD" and side == "no" and k == 2) else ("WARN" if flags else "PASS")
        row = {"schema": SCHEMA_LEG, "slate_date": slate, "ticket_tag": r["ticket_tag"],
               "ticker": r["ticker"], "side": side, "fam": fam, "game_key": gk, "team": team,
               "rung": k, "ask": ask, "bid": bid, "pf": r.get("pf"), "en_harm_team": harm,
               "flags": flags, "verdict": verdict}
        out.append(row)
        by_ticket.setdefault(r["ticket_tag"], []).append(row)
    for row in out:
        key = row["ticker"] + "|" + row["side"]
        n_t = len(reuse[key])
        share = None
        if slate_stake:
            share = sum(stake_by_ticket.get(t, 0) for t in reuse[key]) / slate_stake
        row["reuse_tickets"] = n_t
        row["reuse_stake_share"] = share
        if n_t > REUSE_TICKETS_CAP or (share is not None and share > REUSE_STAKE_SHARE_CAP):
            row["flags"].append("EN_REUSE_CAP")
            if row["verdict"] == "PASS":
                row["verdict"] = "WARN"
    tickets = []
    for tag, legs in by_ticket.items():
        cluster = {}
        for l in legs:
            if l["en_harm_team"] is not None:
                cluster.setdefault((l["game_key"], l["en_harm_team"]), []).append(l["ticker"])
        flags = ["EN_CLUSTER"] if any(len(v) >= 2 for v in cluster.values()) else []
        order = {"PASS": 0, "WARN": 1, "VETO": 2}
        worst = max([order[l["verdict"]] for l in legs] + [1 if flags else 0])
        tickets.append({"schema": SCHEMA_TICKET, "slate_date": slate, "ticket_tag": tag,
                        "nhl_legs": len(legs),
                        "en_harm_legs": sum(1 for l in legs if l["en_harm_team"]),
                        "flags": flags, "verdict": [k for k, v in order.items() if v == worst][0]})
    return out, tickets


def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(x) for x in fh if x.strip()]


def write_jsonl(path, rows):
    with open(path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True) + "\n")


def selftest():
    # Lehkonen-style leg: NO 2+ points, 2 points, one empty-net point -> EN_FOR miss.
    r = postmortem_leg({"tk": "KXNHLPTS-99JAN01SJCOL-COLALEHKONEN62-2", "fam": "PTS", "side": "no",
                        "k": 2, "st": 2, "en": 1, "x6": 0, "o": "miss"})
    assert r["miss_cause"] == "EN_FOR" and r["ledger_agrees"]
    # Six-on-five assist on the trailing team -> SIX_ON_FIVE miss.
    r = postmortem_leg({"tk": "KXNHLAST-99JAN01NYRDET-DETLRAYMOND23-2", "fam": "AST", "side": "no",
                        "k": 2, "st": 2, "en": 0, "x6": 1, "o": "miss"})
    assert r["miss_cause"] == "SIX_ON_FIVE"
    # YES total over 3.5 made by an empty-net goal.
    r = postmortem_leg({"tk": "KXNHLTOTAL-99JAN01BOSNJ-4", "fam": "TOTAL", "side": "yes",
                        "k": 4, "st": 4, "en": 1, "x6": 0, "o": "hit"})
    assert r["hit_made_by"] == "EN_FOR"
    t = postmortem_ticket({"t": "FX1", "m": 1, "legs": [
        {"tk": "KXNHLSPREAD-99JAN01UTAEDM-UTA2", "fam": "SPREAD", "side": "no", "k": 2, "st": 2,
         "en": 1, "x6": 0, "o": "miss"},
        {"tk": "KXNBAPTS-99JAN01X-Y-10", "fam": "other", "side": "yes", "o": "hit"}]})
    assert t["killed_by_en"] and not t["made_by_en"]
    assert parse_ticker("KXNHLSPREAD-26DEC27OTTNYI-NYI3") == ("SPREAD", "26DEC27OTTNYI", "NYI", 3)
    assert parse_ticker("KXNHLPTS-26OCT28NJCOL-COLCMAKAR8-1") == ("PTS", "26OCT28NJCOL", "COLCMAKAR", 1)
    assert abs(safer_rung_ask(0.82, 3, 4) - (1 - 0.18 * 0.0851 / 0.1989)) < 1e-9
    legs, tickets = shadow_legs([
        {"ticket_tag": "A", "ticker": "KXNHLSPREAD-99JAN01OTTNYI-NYI3", "side": "no", "ask": 0.82, "bid": 0.80},
        {"ticket_tag": "A", "ticker": "KXNHLTEAMTOTAL-99JAN01OTTNYI-NYI4", "side": "no", "ask": 0.85, "bid": 0.83},
        {"ticket_tag": "B", "ticker": "KXNHLSPREAD-99JAN01BOSNJ-BOS2", "side": "no", "ask": 0.78, "bid": 0.76},
    ], "2099-01-01", {"A": 2.0, "B": 2.0})
    va = {l["ticker"]: l["verdict"] for l in legs}
    assert va["KXNHLSPREAD-99JAN01OTTNYI-NYI3"] == "WARN"
    assert va["KXNHLSPREAD-99JAN01BOSNJ-BOS2"] == "VETO"
    ta = {t["ticket_tag"]: t for t in tickets}
    assert ta["A"]["flags"] == ["EN_CLUSTER"] and ta["A"]["verdict"] == "WARN"
    print("selftest ok")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["postmortem", "shadow"], nargs="?")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--tickets")
    ap.add_argument("--legs")
    ap.add_argument("--stakes", help="optional JSON {ticket_tag: stake_dollars}")
    ap.add_argument("--slate")
    ap.add_argument("--out", required=False)
    a = ap.parse_args(argv)
    if a.selftest:
        selftest()
        return 0
    if a.cmd == "postmortem":
        write_jsonl(a.out, [postmortem_ticket(t) for t in read_jsonl(a.tickets)])
    elif a.cmd == "shadow":
        stakes = json.load(open(a.stakes)) if a.stakes else {}
        legs, tickets = shadow_legs(read_jsonl(a.legs), a.slate, stakes)
        write_jsonl(a.out, legs + tickets)
    else:
        ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""CLA-395 leg rules v2 (follow-through on CLA-359). Research prototype, shadow only.

Executed in this brief: `python3 -I cla395_leg_rules.py --selftest` (fixture asserts) and
`python3 -I cla395_leg_rules.py --replay` (placed-leg pools Dec 20-26, outcomes < Dec 27 only).
It never places, quotes or sends an RFQ, and it imports nothing from production.

Changes against the CLA-359 prototype (section 10 of that report):
  F1 lint before any p_use call (CLA-359 sorted on p_use first, so a leg with bid=None raised TypeError)
  F2 rank admitted legs by kappa = ln(ask)/ln(p_use) (CLA-356/382/384), not by highest p_use
  F3 the 85-90c "neutral line release" is removed (it was in the text, not in the code)
  F4 game-total NO tails use the placer's absolute floors (fast_parlay_placer.py:77) for parity
  F5 M1 (f = c*p/ask >= 0.97) is logged, not enforced: with same-game credit c <= 0.96 it rejects every
     same-game addition, which silently turns CLA-359's I6 caps (4-6 per game) into 1 per game
  F6 wave counters are updated inside the wave builder (CLA-359 left that to the caller)
  F7 capacity gate L1 (CLA-377): build a rung only if admitted capacity >= ln(fair) + 0.5
  F8 one per-game cap of 3 for every rung (CLA-363/377 capacity), replacing 4/5/6/6
  F9 YES on game totals and spreads is rejected, matching fast_parlay_placer.py:362-363
"""
import argparse
import json
import math
import os
import re
from collections import Counter, defaultdict

RULES_VERSION = "cla395_v2"
PROT_MIN_ASK = 0.96            # R1
NONPROT_MIN_ASK = 0.85         # R2 / band floor
NONPROT_MAX_ASK = 0.97         # 98c+ efficiency veto for non-Protected legs (CLA-363 V2, CLA-374)
LINE_NO_MIN_ASK = 0.90         # B1/B2 spread NO and game-total NO
TT_YES_MIN, TT_NO_MIN, ML_YES_MIN = 0.85, 0.90, 0.90
MIN_BID, MAX_WIDTH = 0.30, 0.05
TAIL_TOTAL_MIN_LINE = {"KXNHLTOTAL": 9.5, "KXNBATOTAL": 255.5, "KXNFLTOTAL": 58.5}   # placer parity
PER_GAME_CAP = 3
M1_MIN_F = 0.97
M1_MODE = "shadow"            # CLA-359 M1 is unsatisfiable for same-game legs at credit <= 0.96: log f, do not block
SAME_GAME_CREDIT, INDEP_CREDIT = 0.94, 0.99
POSTED_TARGET = {100: 220.0, 250: 650.0, 500: 1600.0, 1000: 3500.0}   # placer :60; 1000 is a judgment value
FAIR_FOR_GATE = {100: 140.0, 250: 400.0, 500: 1000.0, 1000: 3000.0}  # CLA-377 L1
CORE = {"nba", "nfl", "nhl", "ncaaf", "cfb", "mlb"}
NO_CEILING_TRAP_SERIES = {"KXNFLRSHYDS", "KXNFLTD"}   # only used when allow_player_no=True (S2', Blaine's call)


def series_of(t):
    return t.split("-")[0]


def family(series):
    if "PROT" in series:
        return "prot"
    if series.startswith(("KXNCAAMB", "KXNCAAWB")):
        return "ncaab"
    if re.search(r"1H|1Q|2H|1P", series) and re.search(r"TOTAL|SPREAD", series):
        return "period"
    if re.search(r"TEAMTOTAL|TOTAL|SPREAD|WINMARGIN|GAME$", series):
        return "line"
    return "prop"


def line_kind(series):
    if "TEAMTOTAL" in series:
        return "TT"
    if "TOTAL" in series:
        return "TOT"
    if "SPREAD" in series or "WINMARGIN" in series:
        return "SPR"
    if series.endswith("GAME"):
        return "ML"
    return None


def total_line(t):
    m = re.fullmatch(r"\d+(?:\.\d+)?", t.split("-")[-1])
    return float(m.group(0)) - 0.5 if m else None


def p_use(leg):
    mid = (leg["bid"] + leg["ask"]) / 2.0
    mp = leg.get("model_p")
    return min(mp, mid) if mp is not None else mid


def kappa(leg):
    p = p_use(leg)
    return math.log(leg["ask"]) / math.log(p) if 0 < p < 1 else 0.0


def entity(leg):
    s = series_of(leg["ticker"])
    fam = family(s)
    if fam in ("prot", "prop"):
        return ("player", leg["game"], leg["player"])
    return ("line", leg["game"], line_kind(s), leg["side"], leg.get("team"))


def leg_rules(leg, allow_player_no=False):
    """Return a list of failed rule codes (empty = admitted). Never touches p_use when the book is empty."""
    r = []
    t, side, ask, bid = leg["ticker"], leg["side"], leg["ask"], leg.get("bid")
    s = series_of(t)
    fam = family(s)
    if leg.get("sport") not in CORE:
        r.append("X2_out_of_scope")
    if fam == "ncaab":
        r.append("X1_ncaab")
    if bid is None or bid < MIN_BID:
        r.append("Q0_empty_book")
    elif ask - bid > MAX_WIDTH + 1e-9:
        r.append("Q0_wide")
    if not leg.get("start_ok", False):
        r.append("Q0_start_unverified")
    if fam == "period":
        r.append("B6_period_line")
    if fam == "prop":
        if side == "yes":
            r.append("S1_std_yes_needs_prot")
        elif not allow_player_no:
            r.append("S2_player_no_ceiling")            # production reading, fast_parlay_placer.py:368-370
        else:
            if s in NO_CEILING_TRAP_SERIES:
                r.append("S2p_trap_series")
            if not (NONPROT_MIN_ASK <= ask <= NONPROT_MAX_ASK):
                r.append("S2p_band")
    if fam == "prot":
        if side != "yes":
            r.append("P0_prot_no_side")
        if ask < PROT_MIN_ASK - 1e-9:
            r.append("R1_prot_under_96")
        if leg.get("player_status", "active") != "active":
            r.append("P1_status")
        if leg.get("is_safest_rung") is False:
            r.append("P2_not_safest_rung")
    if fam == "line":
        k = line_kind(s)
        if ask < NONPROT_MIN_ASK - 1e-9:
            r.append("R2_line_under_85")
        if ask > NONPROT_MAX_ASK + 1e-9:
            r.append("V98_line_98c_plus")
        if side == "yes" and k in ("TOT", "SPR"):
            r.append("F9_yes_total_or_spread")
        if side == "no" and k in ("TOT", "SPR") and ask < LINE_NO_MIN_ASK - 1e-9:
            r.append("B12_no_not_tail")
        if side == "no" and k == "TOT":
            fl = TAIL_TOTAL_MIN_LINE.get(s)
            ln = total_line(t)
            if fl is None or ln is None or ln + 1e-9 < fl:
                r.append("B1_tail_line")
        if side == "no" and k == "TT" and ask < TT_NO_MIN - 1e-9:
            r.append("B3_tt_no")
        if side == "yes" and k == "TT" and ask < TT_YES_MIN - 1e-9:
            r.append("B3_tt_yes")
        if side == "yes" and k == "ML" and ask < ML_YES_MIN - 1e-9:
            r.append("B5_ml_yes")
        if leg.get("sport") == "nhl" and not leg.get("goalie_confirmed", False):
            r.append("B1_nhl_goalie")
    return r


def credit(leg, ticket):
    return SAME_GAME_CREDIT if any(x["game"] == leg["game"] for x in ticket) else INDEP_CREDIT


def ticket_blocks(leg, ticket, games, ents):
    """Construction rules I1-I6 on a partial ticket. Returns a code or None."""
    e = entity(leg)
    if e in ents:
        return "I1I3_entity"
    if games[leg["game"]] >= PER_GAME_CAP:
        return "I6_game_cap"
    s = series_of(leg["ticker"])
    if family(s) == "line":
        kinds = [line_kind(series_of(x["ticker"])) for x in ticket
                 if x["game"] == leg["game"] and family(series_of(x["ticker"])) == "line"]
        k = line_kind(s)
        if kinds and (k in kinds or not set(kinds + [k]) <= {"TOT", "SPR"}):
            return "I2I4_line_pair"
    f = credit(leg, ticket) * p_use(leg) / leg["ask"]
    if M1_MODE == "enforce" and f < M1_MIN_F:
        return "M1_efficiency"
    return None


def capacity(pool):
    """Upper-bound ln capacity of admitted legs: per game up to PER_GAME_CAP entities, lowest asks."""
    by = defaultdict(list)
    for l in pool:
        by[l["game"]].append(l)
    c = 0.0
    for v in by.values():
        seen, k = set(), 0
        for l in sorted(v, key=lambda x: x["ask"]):
            if entity(l) in seen or k >= PER_GAME_CAP:
                continue
            seen.add(entity(l))
            k += 1
            c += -math.log(l["ask"])
    return c


def build_wave(cands, ladder=(100, 250, 500, 1000), n_tickets=None, rank="kappa", allow_player_no=False):
    """Returns (tickets, shadow_rows, report). One ticket per rung; wave caps W1-W3 across tickets."""
    rows, pool = [], []
    for l in cands:
        fails = leg_rules(l, allow_player_no)
        row = {k: l.get(k) for k in ("ticker", "side", "sport", "game", "player", "team", "ask", "bid")}
        row.update({"series": series_of(l["ticker"]), "family": family(series_of(l["ticker"])),
                    "rules_failed": fails, "eligible": not fails, "rules_version": RULES_VERSION})
        if not fails:
            row.update({"p_use": round(p_use(l), 4), "kappa": round(kappa(l), 4)})
            pool.append(l)
        rows.append(row)
    cap_ln = capacity(pool)
    n_tickets = n_tickets or len(ladder)
    wave = Counter()
    tickets, report = [], {"capacity_ln": round(cap_ln, 3), "capacity_x": round(math.exp(cap_ln), 1), "rungs": {}}
    keys = {
        "kappa": lambda x: (-kappa(x), x["ticker"]),
        "p": lambda x: (-p_use(x), x["ticker"]),
        # standing order: anchor with *PROT YES floors first, then fill by kappa
        "anchor": lambda x: (0 if family(series_of(x["ticker"])) == "prot" else 1, -kappa(x), x["ticker"]),
        "anchor1": lambda x: (-kappa(x), x["ticker"]),   # order built below: 1 Protected anchor per game, then kappa
    }
    key = keys[rank]
    for rung in sorted(ladder):
        gate = cap_ln >= math.log(FAIR_FOR_GATE[rung]) + 0.5
        if not gate:
            report["rungs"][rung] = {"built": False, "reason": "L1_supply_short"}
            continue
        t, games, ents = [], Counter(), set()
        order = sorted(pool, key=key)
        if rank == "anchor1":
            # phase 1: best-kappa *PROT YES floor per game (one anchor per game); phase 2: everything by kappa
            seen_g, first = set(), []
            for l in sorted(pool, key=keys["kappa"]):
                if family(series_of(l["ticker"])) == "prot" and l["game"] not in seen_g:
                    seen_g.add(l["game"])
                    first.append(l)
            ids = {id(x) for x in first}
            order = first + [l for l in sorted(pool, key=keys["kappa"]) if id(l) not in ids]
        for l in order:
            if wave[("leg", l["ticker"], l["side"])] >= max(1, math.floor(0.4 * n_tickets)):
                continue                                              # W1
            if l.get("player") and wave[("player", l["player"])] >= max(1, math.floor(0.5 * n_tickets)):
                continue                                              # W2 / W4: next candidate is another player
            if games[l["game"]] == 0 and wave[("game", l["game"])] >= max(1, math.floor(0.6 * n_tickets)):
                continue                                              # W3
            if ticket_blocks(l, t, games, ents):
                continue
            t.append(l)
            games[l["game"]] += 1
            ents.add(entity(l))
            if math.prod(1 / x["ask"] for x in t) >= POSTED_TARGET[rung]:
                break
        posted = math.prod(1 / x["ask"] for x in t) if t else 0
        if posted < POSTED_TARGET[rung]:
            report["rungs"][rung] = {"built": False, "reason": "target_not_reached", "posted": round(posted, 1), "legs": len(t)}
            continue
        for l in t:
            wave[("leg", l["ticker"], l["side"])] += 1
            if l.get("player"):
                wave[("player", l["player"])] += 1
        for g in {l["game"] for l in t}:
            wave[("game", g)] += 1
        ps = [p_use(l) for l in t]
        report["rungs"][rung] = {"built": True, "legs": len(t), "posted": round(posted, 1),
                                 "p_all_hit": round(math.prod(ps), 5), "exp_misses": round(sum(1 - p for p in ps), 2),
                                 "max_same_game": max(Counter(l["game"] for l in t).values())}
        tickets.append({"rung": rung, "legs": t})
    return tickets, rows, report


# ------------------------------------------------------------------ self-test fixture
def fixture():
    """Dec 26 5:00 PM PT candidates from CLA-359 section 9, with assumed bids (lines ask-2c, Protected ask-3c)."""
    def L(t, side, ask, sport, game, player=None, team=None, **kw):
        bid = round(ask - (0.03 if "PROT" in t else 0.02), 2)
        d = dict(ticker=t, side=side, ask=ask, bid=bid, sport=sport, game=game, player=player, team=team,
                 start_ok=True, goalie_confirmed=True)
        d.update(kw)
        return d
    return [
        L("KXNBAPTSPROT-26DEC26DETCHI-CHINPOWELL24-10", "yes", 0.94, "nba", "DETCHI", "CHINPOWELL24"),
        L("KXNBAREBPROT-26DEC26DETCHI-CHINCLAXTON33-2", "yes", 0.98, "nba", "DETCHI", "CHINCLAXTON33"),
        L("KXNBAREBPROT-26DEC26DETCHI-DETATHOMPSON9-4", "yes", 0.93, "nba", "DETCHI", "DETATHOMPSON9"),
        L("KXNHLTOTAL-26DEC26PITCAR-10", "no", 0.94, "nhl", "PITCAR"),
        L("KXNHLTOTAL-26DEC26CBJWSH-10", "no", 0.92, "nhl", "CBJWSH"),
        L("KXNHLTOTAL-26DEC26NYIBOS-10", "no", 0.85, "nhl", "NYIBOS"),
        L("KXNHLTOTAL-26DEC26UTALA-3", "yes", 0.98, "nhl", "UTALA"),
        L("KXNBATOTAL-26DEC26NOPBKN-242", "no", 0.98, "nba", "NOPBKN"),
        L("KXNBASPREAD-26DEC26DETCHI-CHI25", "no", 0.98, "nba", "DETCHI", team="CHI"),
        L("KXNBAPTS-26DEC26DETCHI-CHITJONES30-20", "no", 0.96, "nba", "DETCHI", "CHITJONES30"),
        L("KXNCAAFSPREAD-26DEC26WASMIN-MIN18", "no", 0.94, "ncaaf", "WASMIN", team="MIN"),
        L("KXNCAAMBTOTAL-26DEC26DUKEUNC-160", "no", 0.93, "ncaab", "DUKEUNC"),
        L("KXNHLTOTAL-26DEC26TBFLA-10", "no", 0.96, "nhl", "TBFLA", goalie_confirmed=False),
    ]


GOLDEN = {
    "KXNBAPTSPROT-26DEC26DETCHI-CHINPOWELL24-10": ["R1_prot_under_96"],
    "KXNBAREBPROT-26DEC26DETCHI-CHINCLAXTON33-2": [],
    "KXNBAREBPROT-26DEC26DETCHI-DETATHOMPSON9-4": ["R1_prot_under_96"],
    "KXNHLTOTAL-26DEC26PITCAR-10": [],
    "KXNHLTOTAL-26DEC26CBJWSH-10": [],
    "KXNHLTOTAL-26DEC26NYIBOS-10": ["B12_no_not_tail"],
    "KXNHLTOTAL-26DEC26UTALA-3": ["V98_line_98c_plus", "F9_yes_total_or_spread"],
    "KXNBATOTAL-26DEC26NOPBKN-242": ["V98_line_98c_plus", "B1_tail_line"],
    "KXNBASPREAD-26DEC26DETCHI-CHI25": ["V98_line_98c_plus"],
    "KXNBAPTS-26DEC26DETCHI-CHITJONES30-20": ["S2_player_no_ceiling"],
    "KXNCAAFSPREAD-26DEC26WASMIN-MIN18": [],
    "KXNCAAMBTOTAL-26DEC26DUKEUNC-160": ["X2_out_of_scope", "X1_ncaab"],
    "KXNHLTOTAL-26DEC26TBFLA-10": ["B1_nhl_goalie"],
}


def selftest():
    fx = fixture()
    got = {l["ticker"]: leg_rules(l) for l in fx}
    bad = {k: (got[k], v) for k, v in GOLDEN.items() if got[k] != v}
    assert not bad, bad
    # empty book must not raise (CLA-359 prototype bug F1)
    e = dict(fx[0], bid=None)
    assert "Q0_empty_book" in leg_rules(e)
    tickets, rows, rep = build_wave(fx)
    assert all(not r["built"] for r in rep["rungs"].values()), rep     # fixture cannot reach 100x: L1 says so
    # I2: a second total in one game is blocked; total + spread is allowed
    a = dict(fx[3])
    b = dict(fx[3], ticker="KXNHLTOTAL-26DEC26PITCAR-11", ask=0.96, bid=0.94)
    c = dict(fx[3], ticker="KXNHLSPREAD-26DEC26PITCAR-CAR3", ask=0.93, bid=0.91, team="CAR")
    assert ticket_blocks(b, [a], Counter({"PITCAR": 1}), {entity(a)}) == "I1I3_entity"
    assert ticket_blocks(c, [a], Counter({"PITCAR": 1}), {entity(a)}) is None
    # CLA-359 M1 with same-game credit 0.94 rejects every same-game addition (f = 0.94*p/ask < 0.97)
    assert SAME_GAME_CREDIT * p_use(c) / c["ask"] < M1_MIN_F
    print(json.dumps({"selftest": "PASS", "fixture_legs": len(fx), "admitted": sum(1 for r in rows if r["eligible"]),
                      "capacity_x": rep["capacity_x"], "rungs": rep["rungs"]}))


# ------------------------------------------------------------------ replay on placed-leg pools (Dec 20-26)
def replay(path):
    """Uses CLA-359 placed legs as a stand-in pool per date. No bids on file: mid assumed ask-1c (ask-1.8c Protected,
    CLA-303), width 2c (3.6c Protected). Outcomes are read only after the ticket is fixed."""
    rows = [json.loads(x) for x in open(path)]
    assert max(r["date"] for r in rows) < "2026-12-27"
    out = []
    for D in sorted({r["date"] for r in rows if r["date"] >= "2026-12-20"}):
        cands = []
        for r in rows:
            if r["date"] != D or r["ask"] is None or not (0.80 <= r["ask"] <= 0.99):
                continue
            prot = "PROT" in r["series"]
            h = 0.018 if prot else 0.01
            parts = r["t"].split("-")
            fam = family(r["series"])
            cands.append(dict(ticker=r["t"], side=r["side"], ask=r["ask"], bid=round(r["ask"] - 2 * h, 4),
                              sport={"cfb": "ncaaf"}.get(r["sport"], r["sport"]), game=r["gm"],
                              player=parts[2] if fam in ("prot", "prop") and len(parts) > 2 else None,
                              team=parts[2] if fam == "line" and len(parts) > 2 else None,
                              start_ok=True, goalie_confirmed=True, y=r["y"]))
        for allow in (False, True):
            for rank in ("kappa", "p", "anchor", "anchor1"):
                tickets, _, rep = build_wave(cands, rank=rank, allow_player_no=allow)
                for tk in tickets:
                    ys = [l["y"] for l in tk["legs"]]
                    rep["rungs"][tk["rung"]].update({"misses": len(ys) - sum(ys)})
                out.append({"date": D, "player_no": allow, "rank": rank, "cands": len(cands),
                            "capacity_x": rep["capacity_x"], "rungs": rep["rungs"]})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--replay", action="store_true")
    a = ap.parse_args()
    here = os.path.dirname(os.path.abspath(__file__))
    if a.selftest:
        selftest()
    if a.replay:
        res = replay(os.path.join(os.path.dirname(here), "CLA-359_scripts", "placed_legs_d26.jsonl"))
        with open(os.path.join(here, "replay_v2.jsonl"), "w") as fh:
            for r in res:
                fh.write(json.dumps(r) + "\n")
        for r in res:
            print(json.dumps(r))

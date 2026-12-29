#!/usr/bin/env python3
"""CLA-785 wave tagger and pre-bet wave audit (schema cla785.wave_audit.v1).

*** UNEXECUTED ***  python3 was not runnable in the CLA-785 runner (2026-12-28).
This is a stdlib-only port of the jq stages in README.md (extract build + wave
tagger). It has never been run; verify against t785_tagged_legs.jsonl before use.

Research / shadow only. It never places orders, never sends RFQs, never touches
SQLite. Nothing here may be wired into live pools or the placer without Blaine's yes.

Rules ported (CLA-755 v755, as validated in CLA-785):
  R1 V_TIGHTER_RUNG : a stem may supply only its safest rung in a wave.
                      NO side: highest strike is safest; YES side: lowest strike.
  R2 STEM_WAVE_UNIT : a stem may appear on at most cap = max(1, floor(n/2))
                      tickets of a wave of n >= 2 tickets (no cap for n == 1).
  R755-5 / *PROT    : YES player props must be *PROT and at an ask >= 0.96.
A stem is date|sport|event|entity|base|side, where base = market with "PROT"
removed, so *PROT and unprotected rungs of one player-stat are one stem.
"""

import math
import re
import unittest

SCHEMA = "cla785.wave_audit.v1"
PROT_FLOOR = 0.96


def _digits(s):
    d = re.sub(r"[^0-9]", "", s)
    return int(d) if d else 0


def build_row(leg, date, sport, combo, ask):
    """Port of the e785 extract row (one ticket-leg).

    leg: dict with 'ticker', 'side' ('yes'/'no'), 'market' (series, e.g. KXNBAREBPROT).
    """
    segs = leg["ticker"].split("-")
    market = leg["market"]
    base = market.replace("PROT", "")  # jq sub("PROT";"") replaces the first match only
    if len(segs) == 4:
        kind = "prop"
    elif "TEAMTOTAL" in base:
        kind = "teamtotal"
    elif "TOTAL" in base:
        kind = "total"
    elif "SPREAD" in base:
        kind = "spread"
    elif "GAME" in base or "ML" in base:
        kind = "ml"
    else:
        kind = "other"
    if len(segs) == 4:
        ent = segs[2]
    elif kind == "total":
        ent = "GAME"
    else:
        ent = re.sub(r"[0-9]", "", segs[2]) if len(segs) > 2 else ""
    k = _digits(segs[-1])
    side = leg["side"]
    prot = market.endswith("PROT")
    if kind == "prop":
        if side == "yes":
            cls = "prot_yes" if prot else "yes_unprot"
        else:
            cls = "no_ceiling"
    elif kind == "total":
        cls = "total_" + side
    else:
        cls = kind  # teamtotal / spread / ml / other
    ev = segs[1] if len(segs) > 1 else ""
    return {
        "d": date, "sp": sport, "mk": market, "base": base, "prot": prot,
        "kind": kind, "sd": side, "ent": ent, "k": k, "ev": ev,
        "t": leg["ticker"], "lg": leg["ticker"] + ":" + side,
        "a": ask, "c": combo, "cls": cls,
        "stem": "|".join([date, sport, ev, ent, base, side]),
    }


def wave_cap(n_tickets):
    if n_tickets >= 2:
        return max(1, n_tickets // 2)
    return 99  # single-ticket wave: no R2 cap (jq uses 99)


def tag_wave(rows):
    """Port of the jq tagger for ONE wave (one date). rows = ticket-leg rows.

    Returns unique legs (per lg) with rk, nr, ntk, cap, nt, r1, r2, cs.
    """
    nt = len({r["c"] for r in rows})
    cap = wave_cap(nt)
    by_stem = {}
    for r in rows:
        by_stem.setdefault(r["stem"], []).append(r)
    out = []
    for stem, srows in by_stem.items():
        strikes = sorted({r["k"] for r in srows})
        if srows[0]["sd"] == "no":
            strikes = list(reversed(strikes))  # NO: highest strike safest
        ntk = len({r["c"] for r in srows})
        by_lg = {}
        for r in srows:
            by_lg.setdefault(r["lg"], []).append(r)
        for lg, lrows in by_lg.items():
            first = dict(lrows[0])
            rk = strikes.index(first["k"]) + 1
            first.update({
                "copies": len(lrows),
                "cs": sorted({r["c"] for r in lrows}),
                "nr": len(strikes), "rk": rk, "ntk": ntk, "cap": cap, "nt": nt,
                "r1": rk >= 2, "r2": ntk > cap,
            })
            out.append(first)
    return out


def audit_wave(tickets, date, sport_of=None):
    """Pre-bet wave audit.

    tickets: {combo_id: [ {ticker, side, market, ask, sport}, ... ]}
    Returns (leg_rows, ticket_rows) in schema cla785.wave_audit.v1.
    """
    rows = []
    for combo, legs in tickets.items():
        for leg in legs:
            sp = leg.get("sport") or (sport_of(leg) if sport_of else "")
            rows.append(build_row(leg, date, sp, combo, leg["ask"]))
    tagged = tag_wave(rows)
    n = len(tickets)
    leg_rows = []
    for t in tagged:
        prot_band = (t["a"] >= PROT_FLOOR) if t["cls"] == "prot_yes" else None
        leg_rows.append({
            "schema": SCHEMA, "row": "leg", "lg": t["lg"], "stem": t["stem"],
            "rung_rank": t["rk"], "rungs_in_wave": t["nr"],
            "stem_tickets": t["ntk"], "stem_cap": t["cap"],
            "r1_tighter_rung": t["r1"], "r2_over_cap": t["r2"],
            "cls": t["cls"], "ask": t["a"], "prot_band": prot_band,
            "kill_share_if_miss": t["ntk"] / n if n else 0.0,
            "tickets": t["cs"],
        })
    by_lg = {r["lg"]: r for r in leg_rows}
    ticket_rows = []
    for combo, legs in tickets.items():
        lrs = [by_lg[l["ticker"] + ":" + l["side"]] for l in legs]
        flagged = [r for r in lrs if r["r1_tighter_rung"] or r["r2_over_cap"]]
        prot_low = [r for r in lrs if r["cls"] == "prot_yes" and r["ask"] < PROT_FLOOR]
        ticket_rows.append({
            "schema": SCHEMA, "row": "ticket", "combo": combo,
            "n_legs": len(lrs), "n_flagged": len(flagged),
            "n_prot_under_96": len(prot_low),
            "max_kill_share": max((r["kill_share_if_miss"] for r in lrs), default=0.0),
            "rebuild_required": bool(flagged or prot_low),
        })
    return leg_rows, ticket_rows


# ----------------------------------------------------------------- tests ----
def _leg(ticker, side, ask, sport="nba"):
    market = ticker.split("-")[0]
    return {"ticker": ticker, "side": side, "market": market, "ask": ask, "sport": sport}


class TestWaveTagger(unittest.TestCase):
    D = "2026-12-20"

    def test_nested_rungs_flagged(self):
        t = {
            "A": [_leg("KXNBAPTS-26DEC20AAABBB-AAAJDOE1-10", "no", 0.95)],
            "B": [_leg("KXNBAPTS-26DEC20AAABBB-AAAJDOE1-8", "no", 0.85)],
        }
        legs, _ = audit_wave(t, self.D)
        by = {r["lg"].split(":")[0].split("-")[-1]: r for r in legs}
        self.assertEqual(by["10"]["rung_rank"], 1)   # NO: highest strike safest
        self.assertFalse(by["10"]["r1_tighter_rung"])
        self.assertTrue(by["8"]["r1_tighter_rung"])

    def test_prot_and_unprot_merge(self):
        t = {
            "A": [_leg("KXNBAREBPROT-26DEC20AAABBB-AAAJDOE1-4", "yes", 0.97)],
            "B": [_leg("KXNBAREB-26DEC20AAABBB-AAAJDOE1-6", "yes", 0.90)],
        }
        legs, _ = audit_wave(t, self.D)
        self.assertEqual(len({r["stem"] for r in legs}), 1)
        by = {r["lg"].split(":")[0].split("-")[-1]: r for r in legs}
        self.assertEqual(by["4"]["rung_rank"], 1)    # YES: lowest strike safest
        self.assertTrue(by["6"]["r1_tighter_rung"])

    def test_cap_four_tickets_is_two(self):
        leg = "KXNHLGOAL-26DEC20AAABBB-AAAJDOE1-1"
        t = {c: [_leg(leg, "no", 0.92, "nhl")] for c in ["A", "B", "C"]}
        t["D"] = [_leg("KXNHLGOAL-26DEC20AAABBB-AAAXYZ2-1", "no", 0.92, "nhl")]
        legs, tk = audit_wave(t, self.D)
        r = [x for x in legs if "JDOE" in x["lg"]][0]
        self.assertEqual(r["stem_cap"], 2)
        self.assertEqual(r["stem_tickets"], 3)
        self.assertTrue(r["r2_over_cap"])
        self.assertAlmostEqual(r["kill_share_if_miss"], 0.75)

    def test_prot_under_96_requires_rebuild(self):
        t = {"A": [_leg("KXNBAPTSPROT-26DEC20AAABBB-AAAJDOE1-10", "yes", 0.93)]}
        legs, tk = audit_wave(t, self.D)
        self.assertFalse(legs[0]["prot_band"])
        self.assertTrue(tk[0]["rebuild_required"])

    def test_single_ticket_wave_no_r2(self):
        t = {"A": [_leg("KXNBATOTAL-26DEC20AAABBB-240", "no", 0.94),
                   _leg("KXNBAAST-26DEC20AAABBB-AAAJDOE1-6", "no", 0.93)]}
        legs, tk = audit_wave(t, self.D)
        self.assertTrue(all(not r["r2_over_cap"] for r in legs))
        self.assertEqual(legs[0]["stem_cap"], 99)
        self.assertFalse(tk[0]["rebuild_required"])


if __name__ == "__main__":
    unittest.main()

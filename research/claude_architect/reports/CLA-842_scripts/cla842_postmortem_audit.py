"""CLA-842 post-mortem and pre-bet audit prototype (research / shadow only).

UNEXECUTED: python3 is not runnable in the parallel runner that wrote this file.
The logic mirrors the inline jq programs in README.md (stages S1-S4).  Stdlib only.

Implements
  A842-1 SETTLE_RECONCILE   ticket status from legs_all rows
  A842-2 SEALED_TICKET_GUARD drop the whole ticket when any leg is sealed
  R842-1 PREBET_CLASS_BLOCK  prot_under_96 / unprot_yes / ncaab flags (+ r1 from the CLA-785 tagger)
  R842-2 SAME_BAND_SWAP      replace a blocked leg with a same 2c ask band candidate, mid first
  C3 arms                    expected wins under swap and drop

Never places orders, never reads SQLite, never touches live code.
"""
import math
import re
import unittest

SEALED = re.compile(r"26DEC2[789]|26DEC3")
SCHEMA = "cla842.postmortem.v1"


def band(ask):
    """2c ask band, as jq: floor(round(a*100)/2)*2."""
    return int(math.floor(round(ask * 100) / 2.0)) * 2


def prod(xs):
    out = 1.0
    for x in xs:
        out *= x
    return out


def classify(leg):
    """leg: dict with sport ('nba','nhl','nfl','cbb','ncaaf'), cls, ask, r1 (bool from CLA-785 tagger).

    cls values follow e785: prot_yes, yes_unprot, no_ceiling, total_no, total_yes, spread, ml, teamtotal.
    """
    flags = []
    if leg["cls"] == "prot_yes" and leg["ask"] < 0.96:
        flags.append("prot_under_96")
    if leg["cls"] == "yes_unprot":
        flags.append("unprot_yes")
    if leg["sport"] == "cbb":
        flags.append("ncaab")
    if leg.get("r1"):
        flags.append("r1")
    return flags


def is_blocked(leg):
    return bool(classify(leg))


def ticket_status(rows):
    """A842-1 + A842-2.  rows: legs_all rows of ONE combo (dicts with ticker, result, ticket_won, cashed_out)."""
    if any(SEALED.search(r.get("ticker") or "") for r in rows):
        return None  # A842-2: never emit, never print
    misses = [r for r in rows if r.get("result") == "miss"]
    won = bool(rows[0].get("ticket_won"))
    if any(r.get("cashed_out") for r in rows):
        status = "cashed_out"
    elif won and not misses:
        status = "won_full"
    elif won:
        status = "won_with_graded_miss"
    else:
        status = "lost"
    detail = None
    if status == "won_with_graded_miss":
        detail = [{"ticker": r.get("ticker"), "side": r.get("side"), "thr": r.get("thr"),
                   "kalshi_value": r.get("kalshi_value"), "kalshi_outcome": r.get("kalshi_outcome")}
                  for r in misses]
    return {"status": status, "n_graded_miss": len(misses), "settle_conflict_detail": detail}


def held_to_settlement_win(status, legs):
    """Outcome used by the C3 arms: cash-outs are held to settlement by leg grades."""
    if status in ("won_full", "won_with_graded_miss"):
        return True
    if status == "cashed_out":
        return all(l["y"] == 1 for l in legs)
    return False


def swap_table(passed_legs, before_date=None, min_n=30):
    """Hit rate by 2c ask band of PASSED, allowed, non-NCAAB tracker legs.

    passed_legs: dicts with d (date str), s (sport), cls, m (mid), a (ask), y, pl (placed flag).
    Allowed: no_ceiling, or yes_floor with mid >= 0.96 (*PROT proxy).  Walk-forward when before_date is set.
    """
    acc = {}
    for r in passed_legs:
        if r["pl"] or r["s"] == "ncaab":
            continue
        if not (r["cls"] == "no_ceiling" or (r["cls"] == "yes_floor" and r["m"] >= 0.96)):
            continue
        if before_date is not None and not r["d"] < before_date:
            continue
        b = band(r["a"])
        n, y = acc.get(b, (0, 0))
        acc[b] = (n + 1, y + r["y"])
    return {b: y / n for b, (n, y) in acc.items() if n >= (min_n if before_date is not None else 1)}


def ticket_arms(legs, won_settled, table):
    """C3 arms for one ticket.  legs: dicts with ask, y, flags (list).  Returns expectations."""
    bad = [l for l in legs if l["flags"]]
    clean = [l for l in legs if not l["flags"]]
    keep = 1.0 if won_settled else prod(l["y"] for l in clean)
    sw = prod(table.get(band(l["ask"]), l["ask"]) for l in bad)
    return {
        "pi_ask": prod(l["ask"] for l in legs),
        "pi_ask_clean": prod(l["ask"] for l in clean),
        "exp_win_swap": keep * sw,
        "drop_won": won_settled or all(l["y"] == 1 for l in clean),
    }


def same_band_swap(ticket_legs, pool, wave_share, share_cap=0.25):
    """R842-2.  pool candidates: dicts with key, ask, mid, kappa, width, game, stem, cls, sport, r1."""
    out = []
    for leg in ticket_legs:
        if not is_blocked(leg):
            out.append(leg)
            continue
        used_games = {l["game"] for l in out}
        used_stems = {l["stem"] for l in out}
        used_keys = {l["key"] for l in out}
        cands = [c for c in pool
                 if not is_blocked(c) and band(c["ask"]) == band(leg["ask"])
                 and c["game"] not in used_games and c["stem"] not in used_stems
                 and c["key"] not in used_keys and wave_share.get(c["stem"], 0.0) <= share_cap]
        if not cands:
            return {"action": "REBUILD", "reason": "no same-band candidate", "leg": leg["key"]}
        best = max(cands, key=lambda c: (math.floor(c["mid"] * 50), c["kappa"], -c["width"]))
        out.append(best)
    ratio = prod(l["ask"] for l in out) / prod(l["ask"] for l in ticket_legs)
    return {"action": "PLACE_SHADOW", "legs": out, "pi_ask_ratio": ratio}


def kill_share_alarm(stem_tickets, n_tickets, ask):
    """R842-3: alarm above 0.25 share for a leg priced under 96c, hard flag above 0.50."""
    s = stem_tickets / float(n_tickets) if n_tickets else 0.0
    if s > 0.50:
        return "HARD", s
    if s > 0.25 and ask < 0.96:
        return "ALARM", s
    return "OK", s


class T(unittest.TestCase):
    def test_band(self):
        self.assertEqual(band(0.92), 92)
        self.assertEqual(band(0.93), 92)
        self.assertEqual(band(0.58), 58)

    def test_classify(self):
        self.assertEqual(classify({"cls": "prot_yes", "ask": 0.90, "sport": "nba"}), ["prot_under_96"])
        self.assertEqual(classify({"cls": "prot_yes", "ask": 0.96, "sport": "nba"}), [])
        self.assertEqual(classify({"cls": "no_ceiling", "ask": 0.9, "sport": "cbb", "r1": True}), ["ncaab", "r1"])

    def test_status(self):
        base = {"ticker": "KXNBASTL-26DEC25DENGSW-X-3", "ticket_won": True}
        self.assertEqual(ticket_status([dict(base, result="hit")])["status"], "won_full")
        self.assertEqual(ticket_status([dict(base, result="miss")])["status"], "won_with_graded_miss")
        self.assertEqual(ticket_status([dict(base, result="miss", cashed_out=True)])["status"], "cashed_out")
        self.assertIsNone(ticket_status([dict(base, ticker="KXNBAGAME-26DEC27AAABBB-AAA", result="hit")]))

    def test_held(self):
        self.assertTrue(held_to_settlement_win("cashed_out", [{"y": 1}, {"y": 1}]))
        self.assertFalse(held_to_settlement_win("cashed_out", [{"y": 1}, {"y": 0}]))

    def test_arms(self):
        legs = [{"ask": 0.90, "y": 0, "flags": ["prot_under_96"]}, {"ask": 0.92, "y": 1, "flags": []}]
        a = ticket_arms(legs, False, {90: 0.912})
        self.assertAlmostEqual(a["exp_win_swap"], 0.912)
        self.assertTrue(a["drop_won"])

    def test_swap(self):
        leg = {"key": "a", "ask": 0.90, "cls": "prot_yes", "sport": "nba", "game": "G1", "stem": "S1"}
        c1 = {"key": "b", "ask": 0.91, "mid": 0.905, "kappa": 0.9, "width": 1, "cls": "no_ceiling",
              "sport": "nba", "game": "G2", "stem": "S2"}
        c2 = dict(c1, key="c", mid=0.885, stem="S3", game="G3")
        r = same_band_swap([leg], [c2, c1], {})
        self.assertEqual(r["legs"][0]["key"], "b")
        r2 = same_band_swap([leg], [c1], {"S2": 0.4})
        self.assertEqual(r2["action"], "REBUILD")

    def test_kill_share(self):
        self.assertEqual(kill_share_alarm(10, 27, 0.90)[0], "ALARM")
        self.assertEqual(kill_share_alarm(14, 27, 0.97)[0], "HARD")


if __name__ == "__main__":
    unittest.main()

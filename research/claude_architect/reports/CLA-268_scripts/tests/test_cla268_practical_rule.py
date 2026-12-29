"""Unit tests for cla268_practical_rule.py.

NOT YET EXECUTED: the runner that wrote this file refuses Python. Run from the
scripts folder with `python3 -I -B -m unittest discover -s tests`.

The fixture tests assert equality with outputs of the inline jq stages
(expected_*.jsonl in this folder); the example tests are worked by hand in the
comments beside them.
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import cla268_practical_rule as m  # noqa: E402

TOL = 1e-4
GAME = "26DEC28AAABBB"
GAME2 = "26DEC28CCCDDD"


def load(name):
    with open(os.path.join(HERE, name), "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def quote(series, player, rung, side, ask, bid, game=GAME):
    return {"tk": "%s-%s-%s-%s" % (series, game, player, rung), "sd": side, "a": ask, "b": bid,
            "d": "2026-12-28"}


def leg(series, player, rung, side, ask, bid, game=GAME):
    return m.leg_features(quote(series, player, rung, side, ask, bid, game))


class Base(unittest.TestCase):
    def assertClose(self, got, exp, path="$"):
        if isinstance(exp, bool) or isinstance(got, bool) or exp is None or got is None:
            self.assertEqual(got, exp, path)
        elif isinstance(exp, (int, float)) and isinstance(got, (int, float)):
            self.assertLessEqual(abs(got - exp), TOL, "%s: %r != %r" % (path, got, exp))
        elif isinstance(exp, dict):
            self.assertIsInstance(got, dict, path)
            self.assertEqual(sorted(got), sorted(exp), path + " keys")
            for key in exp:
                self.assertClose(got[key], exp[key], path + "." + key)
        elif isinstance(exp, list):
            self.assertIsInstance(got, list, path)
            self.assertEqual(len(got), len(exp), path + " length")
            for i, (g, e) in enumerate(zip(got, exp)):
                self.assertClose(g, e, "%s[%d]" % (path, i))
        else:
            self.assertEqual(got, exp, path)


class FixtureParity(Base):
    """Python output must equal the jq stage output on the saved fixtures."""

    def test_stage1_matches_jq(self):
        quotes, expected = load("fixture_quotes.jsonl"), load("expected_stage1.jsonl")
        self.assertEqual(len(quotes), 57)
        self.assertEqual(len(expected), 57)
        for i, (q, e) in enumerate(zip(quotes, expected)):
            self.assertClose(m.leg_features(q), e, "stage1[%d]" % i)

    def test_stage1_status_counts(self):
        rows = [m.leg_features(q) for q in load("fixture_quotes.jsonl")]
        counts = {}
        for row in rows:
            counts[row["status"]] = counts.get(row["status"], 0) + 1
        self.assertEqual(counts, {"ADMIT": 27, "BELOW_BAND": 12, "BLOCK": 7, "PAD": 6, "WIDE": 5})

    def test_stage2_matches_jq(self):
        expected = load("expected_stage2.jsonl")
        got = m.sequence_tickets(load("expected_stage1.jsonl"))
        self.assertEqual(len(expected), 3)
        self.assertClose(got, expected, "stage2")

    def test_stage2_from_raw_quotes(self):
        legs = [m.leg_features(q) for q in load("fixture_quotes.jsonl")]
        self.assertClose(m.sequence_tickets(legs), load("expected_stage2.jsonl"), "stage1+2")

    def test_requote_matches_jq(self):
        rows, expected = load("fixture_requote.jsonl"), load("expected_requote.jsonl")
        self.assertEqual(len(rows), 30)
        keys = ("n_add", "asks", "same_game", "ratio", "naive", "credit", "flags", "verdict", "pre_tier")
        table = {}
        for row, exp in zip(rows, expected):
            self.assertEqual(row["name"], exp["name"])
            got = m.requote_guard(row["added"], 1.0, row["marginal_ratio"], row["ref_present"])
            self.assertEqual(got["control"], "time_interpolated")
            for key in keys:
                self.assertClose(got[key], exp[key], "%s.%s" % (row["name"], key))
            cell = table.setdefault(got["pre_tier"], {"KEEP": 0, "RECHECK": 0, "DROP_ADD": 0})
            cell[got["verdict"]] += 1
        self.assertEqual(table["NEW_GAME_CLEAN"], {"KEEP": 11, "RECHECK": 1, "DROP_ADD": 1})
        self.assertEqual(table["NEW_GAME_99C"], {"KEEP": 2, "RECHECK": 1, "DROP_ADD": 2})
        self.assertEqual(table["SAME_GAME"], {"KEEP": 0, "RECHECK": 2, "DROP_ADD": 10})

    def test_audit_matches_jq(self):
        tickets = {}
        for row in load("fixture_tickets.jsonl"):
            tickets.setdefault(row["tk"], []).append(row)
        expected = {row["ticket_id"]: row for row in load("expected_audit.jsonl")}
        self.assertEqual(sorted(tickets), sorted(expected))
        self.assertEqual(len(expected), 6)
        for tid, rows in tickets.items():
            self.assertClose(m.audit_ticket(rows), expected[tid], tid)

    def test_audit_fixture_cases(self):
        expected = {row["ticket_id"]: row for row in load("expected_audit.jsonl")}
        self.assertEqual(expected["S20262GKE2Y2Q7SWW7P6T"]["verdict"], "PASS")
        self.assertEqual(expected["S2026YHC33OGMDB3PRI2X"]["verdict"], "BLOCK")
        soft = expected["S2026JA5MVF4SDIZGPESG"]
        self.assertEqual(soft["status_counts"]["PROT_FLOOR_SOFT"], 3)
        self.assertTrue(soft["lost_only_on_nonadmit"])
        self.assertTrue(soft["admit_core_hit"])


class LegExamples(Base):
    def test_band_edges(self):
        # 84c is under the 85c floor; 85c is in; 99c/98c is in the band but is padding
        # (kappa = ln(0.985)/ln(0.99) = 1.5038); 100c is above the band.
        self.assertEqual(leg("KXNBAREB", "AAAPLAYER1", 10, "no", 0.84, 0.83)["status"], "BELOW_BAND")
        self.assertEqual(leg("KXNBAREB", "AAAPLAYER1", 10, "no", 0.85, 0.84)["status"], "ADMIT")
        self.assertEqual(leg("KXNBAREB", "AAAPLAYER1", 10, "no", 0.99, 0.98)["status"], "PAD")
        self.assertEqual(leg("KXNBAREB", "AAAPLAYER1", 10, "no", 1.00, 0.99)["status"], "ABOVE_BAND")

    def test_pad_threshold(self):
        # ln(0.975)/ln(0.98) = 0.025318/0.020203 = 1.2532 > 1.25 -> PAD
        row = leg("KXNBAREB", "AAAPLAYER1", 10, "no", 0.98, 0.97)
        self.assertEqual(row["status"], "PAD")
        self.assertAlmostEqual(row["kappa"], 1.2532, places=3)
        # ln(0.965)/ln(0.97) = 0.035627/0.030459 = 1.1697 -> not padding
        row = leg("KXNBAREB", "AAAPLAYER1", 10, "no", 0.97, 0.96)
        self.assertEqual(row["status"], "ADMIT")
        self.assertAlmostEqual(row["kappa"], 1.1697, places=3)
        self.assertAlmostEqual(row["p_leg"], 0.965, places=6)
        self.assertFalse(row["maker_check"])

    def test_wide_and_one_sided(self):
        self.assertEqual(leg("KXNBAREB", "AAAPLAYER1", 10, "no", 0.93, 0.88)["status"], "WIDE")
        row = leg("KXNBAREB", "AAAPLAYER1", 10, "no", 0.93, None)
        self.assertEqual(row["status"], "NO_QUOTE")
        self.assertAlmostEqual(row["p_leg"], 0.92, places=6)
        self.assertIsNone(row["kappa"])

    def test_prot_floor_96c(self):
        soft = leg("KXNBAPTSPROT", "AAAPLAYER1", 10, "yes", 0.95, 0.94)
        self.assertEqual(soft["cls"], "PROT_FLOOR_YES")
        self.assertEqual(soft["stat"], "PTS")
        self.assertEqual(soft["status"], "PROT_FLOOR_SOFT")
        self.assertFalse(soft["kalshi_ok"])
        self.assertEqual(leg("KXNBAPTSPROT", "AAAPLAYER1", 10, "yes", 0.96, 0.95)["status"], "ADMIT")

    def test_yes_prop_without_prot_is_blocked(self):
        row = leg("KXNBAPTS", "AAAPLAYER1", 10, "yes", 0.93, 0.92)
        self.assertEqual(row["status"], "BLOCK")
        self.assertEqual(row["hard_blocks"], ["yes_prop_without_prot"])
        self.assertFalse(row["kalshi_ok"])

    def test_sport_scope(self):
        ncaab = m.leg_features({"tk": "KXNCAAMBTOTAL-26DEC28AAABBB-150", "sd": "no", "a": 0.92, "b": 0.91})
        self.assertEqual((ncaab["sport"], ncaab["cls"], ncaab["status"]), ("ncaab", "TAIL_TOTAL_NO", "ADMIT"))
        self.assertFalse(ncaab["kalshi_ok"])
        self.assertEqual(ncaab["unit"], "26DEC28AAABBB|game_total")
        self.assertEqual(ncaab["slate"], "2026-12-28")
        soccer = m.leg_features({"tk": "KXEPLTOTAL-26DEC28AAABBB-5", "sd": "no", "a": 0.97, "b": 0.96})
        self.assertEqual(soccer["status"], "BLOCK")
        self.assertIn("non_core_sport", soccer["hard_blocks"])
        nba_ml = m.parse_ticker("KXNBAGAME-26DEC28AAABBB-AAA", "no")
        self.assertIn("no_side_on_yes_only_event", nba_ml["hard"])

    def test_jq_round(self):
        self.assertEqual(m.jq_round(2.5), 3.0)
        self.assertEqual(m.jq_round(-2.5), -3.0)
        self.assertEqual(m.jq_round(0.4999), 0.0)


class SequencerExamples(Base):
    def test_capped_unit_switches_player_not_rung(self):
        legs = [
            leg("KXNBAREB", "AAAPLAYER1", 10, "no", 0.95, 0.94),   # safest rung, p 0.945
            leg("KXNBAREB", "AAAPLAYER1", 8, "no", 0.90, 0.89),    # tighter rung, same ladder
            leg("KXNBAREB", "AAAPLAYER2", 9, "no", 0.93, 0.92),    # another player, p 0.925
        ]
        free = m.sequence_tickets(legs, n_min=1)
        self.assertEqual([t["steps"][0]["tk"] for t in free],
                         ["KXNBAREB-%s-AAAPLAYER1-10" % GAME, "KXNBAREB-%s-AAAPLAYER2-9" % GAME])
        capped = m.sequence_tickets(legs, n_min=1, exposure={GAME + "|AAAPLAYER1": 1})
        self.assertEqual(len(capped), 1)
        self.assertEqual(capped[0]["steps"][0]["tk"], "KXNBAREB-%s-AAAPLAYER2-9" % GAME)
        used = [s["tk"] for t in free + capped for s in t["steps"]]
        self.assertNotIn("KXNBAREB-%s-AAAPLAYER1-8" % GAME, used)

    def test_one_leg_per_game_and_products(self):
        legs = [
            leg("KXNBAREB", "AAAPLAYER1", 10, "no", 0.95, 0.94),
            leg("KXNBAAST", "CCCPLAYER3", 7, "no", 0.92, 0.91, GAME2),
        ]
        tickets = m.sequence_tickets(legs, n_min=2, stake_usd=5.0)
        self.assertEqual(len(tickets), 1)
        t = tickets[0]
        self.assertEqual((t["n_legs"], t["n_games"], t["n_same_game_extra"]), (2, 2, 0))
        # posted = 1/(0.95*0.92) = 1.1442; survival at mids = 0.945*0.915 = 0.8647
        self.assertAlmostEqual(t["posted_mult"], 1.1442, places=3)
        self.assertAlmostEqual(t["p_survive_mid"], 0.8647, places=3)
        self.assertAlmostEqual(t["exp_miss"], 0.14, places=3)
        self.assertEqual(t["zone"], "SHORT")
        # paid = 1.1442*0.995 = 1.1384; px = 0.8784; all-in = 0.8784*(1+0.07*0.1216) = 0.8859
        # payout = 5 / 0.8859 = 5.64
        self.assertAlmostEqual(t["payout_if_hit_usd"], 5.64, places=1)
        self.assertEqual([s["tier"] for s in t["steps"]], ["NEW_GAME", "NEW_GAME"])
        self.assertTrue(all(s["requote_required"] for s in t["steps"]))

    def test_base_ticket_skips_its_games(self):
        base = [leg("KXNBAPTSPROT", "AAAPLAYER1", 10, "yes", 0.97, 0.96)]
        pool = [
            leg("KXNBAREB", "AAAPLAYER2", 9, "no", 0.93, 0.92),              # same game as the base
            leg("KXNBAAST", "CCCPLAYER3", 7, "no", 0.92, 0.91, GAME2),       # new game
        ]
        self.assertEqual(m.addon_tier(pool[0], base), "SAME_GAME_OTHER_PLAYER")
        self.assertEqual(m.addon_tier(pool[1], base), "NEW_GAME")
        tickets = m.sequence_tickets(pool, n_min=1, base_legs=base)
        self.assertEqual(len(tickets), 1)
        self.assertEqual([s["game"] for s in tickets[0]["steps"]], [GAME2])
        self.assertEqual(tickets[0]["n_legs"], 2)
        both = m.sequence_tickets(pool, n_min=1, base_legs=base, allow_same_game=True)
        self.assertIn("HAS_SAME_GAME_ADD", both[0]["flags"])
        self.assertEqual(both[0]["n_same_game_extra"], 1)

    def test_same_player_same_stat_is_refused(self):
        base = [leg("KXNBAREBPROT", "AAAPLAYER1", 4, "yes", 0.97, 0.96)]
        corridor = leg("KXNBAREB", "AAAPLAYER1", 10, "no", 0.95, 0.94)
        cross = leg("KXNBAAST", "AAAPLAYER1", 8, "no", 0.93, 0.92)
        self.assertEqual(m.addon_tier(corridor, base), "SAME_PLAYER_SAME_STAT")
        self.assertEqual(m.addon_tier(cross, base), "SAME_PLAYER_CROSS_STAT")
        self.assertEqual(m.sequence_tickets([corridor], n_min=1, base_legs=base, unit_cap=2,
                                            allow_same_game=True), [])
        self.assertEqual(m.sequence_tickets([corridor, cross], n_min=1, base_legs=base), [])
        loose = m.sequence_tickets([corridor, cross], n_min=1, base_legs=base, unit_cap=2,
                                   allow_same_game=True)
        self.assertEqual(len(loose), 1)
        self.assertEqual([s["tier"] for s in loose[0]["steps"]], ["SAME_PLAYER_CROSS_STAT"])

    def test_include_pad(self):
        pad = leg("KXNBAREB", "AAAPLAYER1", 12, "no", 0.98, 0.97)            # status PAD
        ok = leg("KXNBAAST", "CCCPLAYER3", 7, "no", 0.92, 0.91, GAME2)       # status ADMIT
        self.assertEqual(pad["status"], "PAD")
        default = m.sequence_tickets([pad, ok], n_min=1)
        self.assertEqual([s["tk"] for t in default for s in t["steps"]], [ok["tk"]])
        wide = m.sequence_tickets([pad, ok], n_min=1, include_pad=True)
        self.assertEqual(len(wide), 1)
        self.assertEqual([s["tk"] for s in wide[0]["steps"]], [pad["tk"], ok["tk"]])

    def test_ncaab_never_enters_a_kalshi_ticket(self):
        ncaab = m.leg_features({"tk": "KXNCAAMBTOTAL-26DEC28EEEFFF-150", "sd": "no", "a": 0.92, "b": 0.91,
                                "d": "2026-12-28"})
        self.assertEqual(m.sequence_tickets([ncaab], n_min=1), [])


class RequoteExamples(Base):
    def test_drop_when_payout_goes_down(self):
        # naive = 1/0.98 = 1.0204; ratio 0.9678 < 1; credit = 0.9678*0.98 = 0.9484
        g = m.requote_guard([{"ask": 0.98, "bid": 0.97, "same_game": True}], 1.0, 0.9678, True)
        self.assertEqual(g["verdict"], "DROP_ADD")
        self.assertAlmostEqual(g["ratio"], 0.968, places=3)
        self.assertAlmostEqual(g["credit"], 0.948, places=3)
        self.assertEqual(g["flags"], ["PAYOUT_DOWN", "ADD_UNDERPAID", "SAME_GAME_ADD"])
        self.assertEqual(g["pre_tier"], "SAME_GAME")

    def test_keep_full_credit(self):
        # credit = 1.0623*0.94 = 0.9986, maker present
        g = m.requote_guard([{"ask": 0.94, "bid": 0.93}], 1.0, 1.0623, True)
        self.assertEqual((g["verdict"], g["flags"], g["pre_tier"]), ("KEEP", [], "NEW_GAME_CLEAN"))
        self.assertAlmostEqual(g["credit"], 0.9986, delta=0.001)

    def test_recheck_when_best_maker_left(self):
        # credit = 1.0166*0.99 = 1.0064 but the previous best maker did not quote
        g = m.requote_guard([{"ask": 0.99, "bid": 0.01, "same_game": True}], 1.0, 1.0166, False)
        self.assertEqual(g["verdict"], "RECHECK")
        self.assertIn("BEST_MAKER_ABSENT", g["flags"])
        self.assertIn("NEAR_CERTAIN_LEG", g["flags"])
        self.assertAlmostEqual(g["credit"], 1.0065, delta=0.001)

    def test_same_read_control(self):
        added = [{"ask": 0.98, "bid": 0.97}]
        # same read: before 1.3097/1.3106 = 0.99931; after 1.3193/1.3374 = 0.98647
        # credit = 0.98647/0.99931 = 0.9871; ratio = 0.9871/0.98 = 1.0073 -> KEEP
        g = m.requote_guard(added, 1.3097, 1.3193, True, posted_before=1.3106, posted_after=1.3374)
        self.assertEqual(g["control"], "same_read")
        self.assertEqual(g["verdict"], "KEEP")
        self.assertAlmostEqual(g["credit"], 0.9871, places=3)
        self.assertAlmostEqual(g["ratio"], 1.0073, places=3)
        # no posted values: ratio = 1.3193/1.3097 = 1.0073; credit = 1.0073*0.98 = 0.9872
        h = m.requote_guard(added, 1.3097, 1.3193, True)
        self.assertEqual(h["control"], "time_interpolated")
        self.assertEqual(h["verdict"], "KEEP")
        self.assertAlmostEqual(h["ratio"], 1.0073, places=3)
        self.assertAlmostEqual(h["credit"], 0.9872, places=3)
        # only one posted value given: falls back to the default control
        k = m.requote_guard(added, 1.3097, 1.3193, True, posted_before=1.3106)
        self.assertEqual(k["control"], "time_interpolated")


class AuditExamples(Base):
    def test_protected_picks_off_blocks(self):
        legs = [leg("KXNBAREB", "AAAPLAYER1", 10, "no", 0.95, 0.94),
                leg("KXNBAAST", "CCCPLAYER3", 7, "no", 0.92, 0.91, GAME2)]
        on = m.audit_ticket(legs, stake_usd=5.0, protected_picks=True, ticket_id="t1")
        self.assertEqual((on["verdict"], on["flags"], on["settled"]), ("PASS", [], None))
        self.assertEqual(on["stake_usd"], 5.0)
        off = m.audit_ticket(legs, stake_usd=5.0, protected_picks=False, ticket_id="t1")
        self.assertEqual(off["verdict"], "BLOCK")
        self.assertIn("PROTECTED_PICKS_OFF", off["flags"])

    def test_stage1_rows_use_bid_statuses(self):
        legs = [leg("KXNBAREB", "AAAPLAYER1", 12, "no", 0.98, 0.97),          # PAD (kappa 1.2532)
                leg("KXNBAPTS", "AAAPLAYER2", 10, "yes", 0.93, 0.92)]         # YES prop without PROT
        out = m.audit_ticket(legs, ticket_id="t2")
        self.assertEqual(out["verdict"], "BLOCK")
        self.assertEqual(out["flags"], ["BLOCK_UNPROT", "PAD"])
        self.assertEqual(out["n_same_game_extra"], 1)

    def test_dabble_exactly_16(self):
        def slip(n):
            return [{"player": "P%d" % i, "lg": "nba", "ev": "E%d" % (i % 8), "p": 0.7, "y": None}
                    for i in range(n)]
        short = m.audit_ticket(slip(15), book="dabble")
        self.assertEqual(short["verdict"], "BLOCK")
        self.assertIn("DABBLE_NOT_16", short["flags"])
        full = m.audit_ticket(slip(16), book="dabble", stake_usd=2.0)
        self.assertEqual((full["verdict"], full["flags"], full["n_legs"]), ("PASS", [], 16))
        self.assertAlmostEqual(full["exp_hits"], 11.2, places=6)
        doubled = slip(16)
        doubled[1]["player"] = "P0"
        self.assertEqual(m.audit_ticket(doubled, book="dabble")["flags"], ["SAME_PLAYER_ON_SLIP"])
        soccer = slip(16)
        soccer[0]["lg"] = "epl"
        self.assertEqual(m.audit_ticket(soccer, book="dabble")["verdict"], "BLOCK")


if __name__ == "__main__":
    unittest.main()

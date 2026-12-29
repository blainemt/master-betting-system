#!/usr/bin/env python3
"""Unit tests for cla316_rules.py.  Run: python3 -B -m unittest -v test_cla316_rules (from this folder)."""
import unittest
import cla316_rules as R

HI = {"r5": 0.36, "r5_rank": 0.97, "prs_rank": 0.80, "n_hist": 8, "cov": 0.99}
LO = {"r5": 0.19, "r5_rank": 0.03, "prs_rank": 0.10, "n_hist": 8, "cov": 0.99}
MID = {"r5": 0.27, "r5_rank": 0.50, "prs_rank": 0.50, "n_hist": 8, "cov": 0.99}


def leg(fam="RECV_FLOOR", player="A", team="KC", game="G1", p=0.93, ticker="KXNFLRECPROT-X", side="yes", **kw):
    d = {"sport": "NFL", "family": fam, "player": player, "team": team, "game": game, "p": p, "ticker": ticker, "side": side}
    d.update(kw)
    return d


def rules(findings, level=None):
    return [r for r, lvl, _ in findings if level is None or lvl == level]


class TestContext(unittest.TestCase):
    def test_no_charting(self):
        self.assertEqual(R.blitz_context(None)["status"], "NO_CHARTING")
        self.assertEqual(R.blitz_context({"r5": float("nan")})["status"], "NO_CHARTING")

    def test_thin(self):
        self.assertEqual(R.blitz_context(dict(HI, n_hist=3))["status"], "THIN_CHARTING")
        self.assertEqual(R.blitz_context(dict(HI, cov=0.80))["status"], "THIN_CHARTING")

    def test_buckets(self):
        c = R.blitz_context(HI)
        self.assertEqual((c["blitz_bucket"], c["pressure_bucket"], c["hi_blitz_extreme"]), ("hi", "hi", True))
        self.assertTrue(R.blitz_context(LO)["lo_blitz_extreme"])
        self.assertFalse(R.blitz_context(MID)["hi_blitz_extreme"])

    def test_rate_alone_triggers_extreme(self):
        self.assertTrue(R.blitz_context(dict(MID, r5=0.34))["hi_blitz_extreme"])


class TestLeg(unittest.TestCase):
    def test_blitz_never_vetoes(self):
        for fam in ("QB_PASS_FLOOR", "RECV_FLOOR", "RB_RUSH_FLOOR"):
            f = R.evaluate_leg(leg(fam), R.blitz_context(HI))
            self.assertEqual(rules(f, "PROPOSED_VETO"), [])

    def test_shadow_flags(self):
        self.assertIn("S1_RUSH_FLOOR_VS_HI_BLITZ", rules(R.evaluate_leg(leg("RB_RUSH_FLOOR"), R.blitz_context(HI)), "SHADOW"))
        self.assertIn("S1B_RUSH_FLOOR_VS_LO_BLITZ", rules(R.evaluate_leg(leg("RB_RUSH_FLOOR"), R.blitz_context(LO)), "SHADOW"))
        self.assertIn("S2_PASS_FLOOR_VS_HI_PRESSURE", rules(R.evaluate_leg(leg("QB_PASS_FLOOR"), R.blitz_context(HI)), "SHADOW"))
        self.assertEqual(rules(R.evaluate_leg(leg("RECV_FLOOR"), R.blitz_context(MID)), "SHADOW"), [])

    def test_prot_required(self):
        f = R.evaluate_leg(leg(ticker="KXNFLREC-X"), R.blitz_context(MID))
        self.assertIn("PROT_REQUIRED", rules(f, "PROPOSED_VETO"))
        f = R.evaluate_leg(leg("GAME_TAIL_NO_OVER", player=None, team=None, ticker="KXNFLTOTAL-X", side="no"), R.blitz_context(MID))
        self.assertNotIn("PROT_REQUIRED", rules(f))

    def test_prob_floor_not_lifted_by_low_blitz(self):
        f = R.evaluate_leg(leg("RB_RUSH_FLOOR", p=0.88), R.blitz_context(LO), prob_floor=0.90)
        self.assertIn("BELOW_PROB_FLOOR", rules(f, "PROPOSED_VETO"))

    def test_starter_and_in_game(self):
        f = R.evaluate_leg(leg(listed_qb="B", priced_qb="A"), R.blitz_context(MID))
        self.assertIn("STARTER_CHANGED", rules(f, "PROPOSED_VETO"))
        f = R.evaluate_leg(leg(placed_after_kickoff=True), R.blitz_context(MID))
        self.assertIn("IN_GAME", rules(f, "PROPOSED_VETO"))

    def test_sports(self):
        self.assertIn("SPORT_NOT_CORE", rules(R.evaluate_leg(leg(sport="SOCCER"), {})))
        self.assertIn("NCAAB_LIVE_BLOCK", rules(R.evaluate_leg(leg(sport="NCAAB"), {})))
        self.assertEqual(rules(R.evaluate_leg(leg(sport="NBA", fam="OTHER"), {})), [])

    def test_no_charting_is_info(self):
        f = R.evaluate_leg(leg(), R.blitz_context(None))
        self.assertEqual(rules(f), ["BLITZ_NO_CHARTING"])


class TestTicketAndLadder(unittest.TestCase):
    def test_cluster_cap(self):
        legs = [leg(player=p) for p in "ABC"]
        self.assertEqual(rules(R.evaluate_ticket(legs)), [])
        legs.append(leg("QB_PASS_FLOOR", player="Q"))
        self.assertIn("CAP_QB_CLUSTER", rules(R.evaluate_ticket(legs)))

    def test_player_cap_and_separation(self):
        legs = [leg(player="A"), leg("PLAYER_NO_CEILING", player="A", side="no")]
        self.assertIn("CAP_PLAYER", rules(R.evaluate_ticket(legs)))
        legs = [leg(player="A"), leg("GAME_TAIL_NO_OVER", player=None, team=None, side="no", ticker="KXNFLTOTAL-X")]
        self.assertIn("SEP_NO_OVER_SAME_GAME", rules(R.evaluate_ticket(legs)))
        legs[1]["game"] = "G2"
        self.assertEqual(rules(R.evaluate_ticket(legs)), [])

    def test_ladder_share_and_dollars(self):
        t = [{"label": f"{m}X", "stake_usd": 2.50, "legs": [leg(player="A")] if i < 3 else [leg(player="Z", team="SF", game="G2")]}
             for i, m in enumerate((100, 250, 500, 1000))]
        out = R.evaluate_ladder(t)
        self.assertEqual(out[0], {"cluster": "G1|KC", "tickets": 3, "share": 0.75, "stake_exposed_usd": 7.5, "binds": True})
        self.assertFalse(out[1]["binds"])

    def test_replacement_switches_player_never_tightens(self):
        blocked = leg("PLAYER_NO_CEILING", player="A", side="no", p=0.95)
        cands = [leg("PLAYER_NO_CEILING", player="A", side="no", p=0.97),       # tighter rung, same player
                 leg("PLAYER_NO_CEILING", player="B", team="SF", game="G2", side="no", p=0.94),
                 leg("PLAYER_NO_CEILING", player="C", team="KC", game="G1", side="no", p=0.96)]
        self.assertEqual(R.pick_replacement(blocked, cands)["player"], "C")
        self.assertEqual(R.pick_replacement(blocked, cands, full_clusters=("G1|KC",))["player"], "B")
        self.assertIsNone(R.pick_replacement(blocked, cands[:1]))

    def test_replacement_tie_break_uses_shadow_flag(self):
        blocked = leg("RB_RUSH_FLOOR", player="A")
        cands = [leg("RB_RUSH_FLOOR", player="B", team="SF", game="G2", p=0.931, shadow_flags=["S1_RUSH_FLOOR_VS_HI_BLITZ"]),
                 leg("RB_RUSH_FLOOR", player="C", team="DAL", game="G3", p=0.929)]
        self.assertEqual(R.pick_replacement(blocked, cands)["player"], "C")
        cands[0]["p"] = 0.95       # a clearly better leg is not displaced by a shadow flag
        self.assertEqual(R.pick_replacement(blocked, cands)["player"], "B")

    def test_dabble(self):
        legs = [leg(player=str(i), team=f"T{i}", game=f"G{i}") for i in range(16)]
        self.assertEqual(rules(R.dabble_check(legs)), [])
        self.assertIn("DABBLE_NOT_16", rules(R.dabble_check(legs[:15])))
        legs[1].update(team="T0", game="G0"); legs[2].update(team="T0", game="G0")
        self.assertIn("DABBLE_CLUSTER_CAP", rules(R.dabble_check(legs)))

    def test_shadow_row_is_inert(self):
        l = leg("RB_RUSH_FLOOR"); c = R.blitz_context(HI)
        row = R.shadow_row(l, c, R.evaluate_leg(l, c), "2026-12-27T23:30:00Z")
        self.assertEqual((row["promoted"], row["action"], row["leg_adjust_pp"], row["max_stake_change_usd"]), (False, "NONE", 0.0, 0.0))
        self.assertEqual(row["shadow_flags"], ["S1_RUSH_FLOOR_VS_HI_BLITZ"])
        self.assertEqual(row["schema_version"], "cla316.nfl05.rules.v1")


if __name__ == "__main__":
    unittest.main()

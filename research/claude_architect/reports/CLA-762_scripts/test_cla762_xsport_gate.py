"""Unit tests for cla762_xsport_gate.py. NOT EXECUTED in the CLA-762 session."""
import unittest
from datetime import datetime, timezone

from cla762_xsport_gate import (XSportLeg, dabble16_xsport, f2f_steam, nfl_kickoff_map,
                                pair_coupling, settle_event, xsport_leg_shadow)


def utc(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)


class T(unittest.TestCase):
    def test_nfl_token_and_kickoff(self):
        m = nfl_kickoff_map([{"gameday": "2026-12-20", "gametime": "16:25",
                              "away_team": "DAL", "home_team": "LA"}])
        self.assertIn("26DEC20DALLAR", m)
        self.assertEqual(m["26DEC20DALLAR"], utc("2026-12-20T21:25"))

    def test_f2f_uses_only_fills_30_min_older(self):
        rows = [{"ts": "2026-12-21T10:00:00", "p": 0.90},
                {"ts": "2026-12-21T10:20:00", "p": 0.95},
                {"ts": "2026-12-21T10:40:00", "p": 0.93}]
        out = f2f_steam(rows)
        self.assertIsNone(out[0]["f2f"])
        self.assertIsNone(out[1]["f2f"])          # only 20 min after the first fill
        self.assertEqual(out[2]["f2f"], 3)         # vs the 10:00 fill (10:20 is too recent)
        self.assertEqual([r["prior"] for r in out], [0, 1, 2])

    def test_settle_move_and_flat(self):
        tip = utc("2026-12-21T20:00")
        q = [{"t": utc("2026-12-21T10:00"), "a": 0.86, "b": 0.85},
             {"t": utc("2026-12-21T11:00"), "a": 0.89, "b": 0.88},
             {"t": utc("2026-12-21T12:00"), "a": 0.90, "b": 0.88},
             {"t": utc("2026-12-21T13:00"), "a": 0.90, "b": 0.89}]
        ev = settle_event(q, tip)
        self.assertEqual(ev.ev, "MOVE")
        self.assertEqual(ev.direction, "UP")
        self.assertAlmostEqual(ev.m, 0.885)
        self.assertAlmostEqual(ev.m_set, 0.89)     # 11:00 -> 12:00 is 0.5c
        self.assertEqual(ev.delay_min, 60)
        flat = settle_event([{"t": utc("2026-12-21T1%d:00" % k), "a": 0.90, "b": 0.89} for k in range(4)], tip)
        self.assertEqual(flat.ev, "FLAT")

    def test_settle_ignores_wide_and_inplay(self):
        tip = utc("2026-12-21T12:00")
        q = [{"t": utc("2026-12-21T10:00"), "a": 0.95, "b": 0.85},   # wide
             {"t": utc("2026-12-21T13:00"), "a": 0.90, "b": 0.89}]   # after tip
        self.assertIsNone(settle_event(q, tip))

    def test_pair_coupling_counts(self):
        legs = [{"g": "G1", "ent": "BOSAAA", "y": 0, "p": 0.9},
                {"g": "G1", "ent": "BOSBBB", "y": 0, "p": 0.9},
                {"g": "G1", "ent": "NYRCCC", "y": 1, "p": 0.9}]
        r = pair_coupling(legs)
        self.assertEqual(r["same_team"]["obs"], 1)
        self.assertEqual(r["opp_team"]["n"], 2)
        self.assertAlmostEqual(r["all"]["exp"], 0.03)

    def test_leg_flags(self):
        row = xsport_leg_shadow(XSportLeg(leg="L", sport="NFL", family="PROT_FLOOR_YES", game="G",
                                          entity="E", p_use=0.93, lead_min=None, prior_copies=6))
        f = row["flags"]
        self.assertIn("PROT_BELOW_955_MID", f)
        self.assertIn("S713_2_REUSE_CAP_EXPOSURE", f)
        self.assertIn("G4_PHASE_NOT_EVALUATED:nflverse_schedule", f)
        self.assertIn("STEAM_NOT_EVALUATED", f)
        self.assertEqual(row["selection_effect"], "none")
        nhl = xsport_leg_shadow(XSportLeg(leg="L", sport="nhl", family="PROT_FLOOR_YES", game="G",
                                          entity="E", p_use=0.97, lead_min=60, f2f_c=-3))
        self.assertIn("PROT_SERIES_NOT_LISTED_FOR_SPORT", nhl["flags"])
        self.assertIn("S713_1_MOVED_REQUOTE_ONLY", nhl["flags"])

    def test_dabble_exactly_16_and_nhl_team_guard(self):
        rows = []
        for gi in range(8):
            for k, tm in enumerate(["AAA", "AAA", "BBB"]):
                rows.append({"leg": f"g{gi}p{k}", "sport": "nhl", "game": f"g{gi}",
                             "entity": f"e{gi}{k}", "team": f"{tm}{gi}", "p_use": 0.9 - 0.001 * k})
        slip = dabble16_xsport(rows)
        self.assertEqual(slip["n_legs"], 16)
        picked = set(slip["legs"])
        for gi in range(8):                         # second leg must be the other team
            self.assertIn(f"g{gi}p0", picked)
            self.assertIn(f"g{gi}p2", picked)
            self.assertNotIn(f"g{gi}p1", picked)
        short = dabble16_xsport(rows[:15], max_per_game=2)
        self.assertEqual(short["status"], "NOT_BUILDABLE")
        self.assertEqual(short["n_legs"], 0)
        ncaab = [dict(r, sport="ncaab") for r in rows]
        self.assertEqual(dabble16_xsport(ncaab)["status"], "NOT_BUILDABLE")


if __name__ == "__main__":
    unittest.main()

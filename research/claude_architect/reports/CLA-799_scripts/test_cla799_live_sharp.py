"""Unit tests for cla799_live_sharp.py.

Expected numbers were computed in the CLA-799 session with the identical inline jq
programs (CLA-684 nbsf/solve, the CLA-799 close-inversion stage); the pwf/pcm fixtures
are real Dec 21 tracked legs from trk_base.jsonl / close_main_inv.jsonl.
Run: python3 -m unittest test_cla799_live_sharp   (from this directory)
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cla799_live_sharp as M  # noqa: E402

DEC21 = M.ParamsTable([
    {"D": "2026-12-21", "r": {"points": "8", "rebounds": "48", "assists": "256", "threes": "512"},
     "sh": {"yes": -0.2472, "no": 0.2737}},
    {"D": "2026-12-27", "r": {"points": "8", "rebounds": "32", "assists": "512", "threes": "512"},
     "sh": {"yes": -0.1755, "no": 0.124}},
])

# (fam, side, rung_n, open_n, open_p, pwf_expected, close_n, close_p, pcm_expected)
FIXTURES = [
    ("assists", "no", 6, 4, 0.41128642016043404, 0.9107766307405436, 3, 0.5696690478152049, 0.9360143975100313),
    ("assists", "yes", 4, 8, 0.5123640609024094, 0.9344153233535, 8, 0.5620874548434405, 0.9480124366325362),
    ("points", "no", 20, 12, 0.46620522398445874, 0.9339594074489032, 12, 0.49548773838634175, 0.9227584582572337),
    ("points", "yes", 10, 20, 0.5136343954496645, 0.9112587174927282, 20, 0.5166396236305942, 0.9123014993306435),
    ("rebounds", "no", 6, 3, 0.5425202716205728, 0.9398468612716437, 3, 0.47185368404961053, 0.960021692865798),
    ("rebounds", "yes", 2, 5, 0.5678036604588719, 0.9443839232222075, 5, 0.5695922101968318, 0.9448385320670819),
    ("threes", "no", 5, 3, 0.3788696596255968, 0.9430154406722756, 3, 0.3761167969375255, 0.9438956285672325),
    ("threes", "yes", 1, 3, 0.5000000000001138, 0.9129184115014202, 3, 0.5224258196572809, 0.9204279307072253),
]


def leg(**kw):
    base = dict(ticker="KXNBAPTSPROT-26DEC28CHIMIA-CHIJGIDDEY3-10", side="yes", fam="points", rung_n=10,
                ask=0.93, slate_date="2026-12-21", game="26DEC28CHIMIA", player="Josh Giddey",
                placement_ts=1000, trusted_tip=100000)
    base.update(kw)
    return M.Leg(**base)


def snap(ts, teams):
    return {"timestamp": ts, "injuries": [
        {"displayName": tm, "injuries": [{"athlete": {"displayName": p}, "status": s} for p, s in pl]}
        for tm, pl in teams]}


class TestNB(unittest.TestCase):
    def test_nbsf_values(self):
        self.assertAlmostEqual(M.nbsf(3, 2.5, 8), 0.4384058444530756, places=12)
        self.assertAlmostEqual(M.nbsf(20, 24.0, 8), 0.6427139212428084, places=12)
        self.assertAlmostEqual(M.nbsf(1, 1.8, 512), 0.834178493929508, places=12)
        self.assertEqual(M.nbsf(0, 5, 8), 1.0)

    def test_solve(self):
        self.assertAlmostEqual(M.solve_mu(20, 0.5, 8), 20.515286370502523, places=8)
        self.assertAlmostEqual(M.solve_mu(6, 0.45, 48), 5.3992524713628, places=8)

    def test_pwf_open_and_close_fixtures(self):
        prm = DEC21.for_date("2026-12-21")
        for fam, sd, n, on, op, pw, cn, cp, pc in FIXTURES:
            self.assertAlmostEqual(M.pwf(n, sd, fam, on, op, prm), pw, places=7, msg=(fam, sd, "open"))
            self.assertAlmostEqual(M.pwf(n, sd, fam, cn, cp, prm), pc, places=7, msg=(fam, sd, "close"))

    def test_params_asof(self):
        self.assertEqual(DEC21.for_date("2026-12-23").D, "2026-12-21")
        self.assertEqual(DEC21.for_date("2026-12-28").D, "2026-12-27")
        with self.assertRaises(KeyError):
            DEC21.for_date("2026-12-01")


class TestBookRules(unittest.TestCase):
    def test_main_line_closest_then_books(self):
        rs = [M.Rung(19, 0.25, 3), M.Rung(21, 0.75, 9)]
        self.assertEqual(M.main_line(rs).n, 21)            # exact tie -> more books
        rs.append(M.Rung(20, 0.375, 1))
        self.assertEqual(M.main_line(rs).n, 20)            # closer to 0.5 wins

    def _caps(self, nb_open=6, p_open=0.5136343954496645, p_last=0.60):
        return [M.Capture(500, True, [M.Rung(20, p_open, nb_open)], "2026-12-21"),
                M.Capture(900, True, [M.Rung(20, p_last, 9)], "2026-12-21"),
                M.Capture(950, False, [M.Rung(20, 0.99, 9)], "2026-12-21"),   # one-sided: ignored (L3)
                M.Capture(5000, True, [M.Rung(20, 0.10, 9)], "2026-12-21")]   # after now: ignored (L3)

    def test_l1_freeze_uses_first_capture(self):
        ctx = M.sharp_context(leg(), self._caps(), now=1000, params=DEC21)
        self.assertEqual(ctx["book_open_ts"], 500)
        self.assertEqual(ctx["book_last_ts"], 900)
        self.assertAlmostEqual(ctx["pwf_open"], 0.9112587174927282, places=7)
        self.assertEqual(ctx["v1_state"], "PASS")          # 0.9113 > 0.93 - 0.03
        self.assertGreater(ctx["steam_pp"], 0)

    def test_v1_veto_and_rescue_logged_not_admitting(self):
        ctx = M.sharp_context(leg(ask=0.95), self._caps(p_last=0.70), now=1000, params=DEC21)
        self.assertEqual(ctx["v1_state"], "VET")           # 0.9113 <= 0.92
        self.assertTrue(ctx["steam_rescue_shadow"])
        row = M.build_shadow_row(leg(ask=0.95), ctx, {})
        self.assertEqual(row["gate_shadow"], "V1_BLOCK")   # rescue never admits
        self.assertEqual(row["steam_rescue_status"], "KILLED_OOS_CLA799")

    def test_l2_single_book_not_evaluated(self):
        ctx = M.sharp_context(leg(), self._caps(nb_open=1), now=1000, params=DEC21)
        self.assertEqual(ctx["v1_state"], "NOT_EVALUATED")
        self.assertEqual(ctx["v1_missing"], "open_books_lt2")
        row = M.build_shadow_row(leg(), ctx, {})
        self.assertEqual(row["gate_shadow"], "NOT_EVALUATED_L2")
        self.assertEqual(row["dabble_flag"], "SWAP_L2_UNEVALUATED")

    def test_no_captures(self):
        ctx = M.sharp_context(leg(), [], now=1000, params=DEC21)
        self.assertEqual(ctx["v1_state"], "NOT_EVALUATED")


class TestInjury(unittest.TestCase):
    def setUp(self):
        T = [("Chicago Bulls", []), ("Miami Heat", [])] + [(f"Team{i}", [("X%d" % i, "Out")]) for i in range(26)]
        def bulls(pl):
            return [("Chicago Bulls", pl), ("Miami Heat", [("Bam Adebayo", "Day-To-Day")])] + T[2:]
        self.snaps = [
            snap("2026-12-21T10:00:00Z", bulls([("Coby White", "Out"), ("Zach X", "Day-To-Day")])),
            snap("2026-12-21T12:00:00Z", bulls([("Coby White", "Out"), ("Zach X", "Out")])),       # DTD->Out
            snap("2026-12-21T13:00:00Z", bulls([("Zach X", "Out")])),                              # White off
            snap("2026-12-21T13:30:00Z", [("Chicago Bulls", [])]),                                 # partial pull
            snap("2026-12-21T14:00:00Z", bulls([("Zach X", "Out")])),                              # still off
        ]
        self.feed = M.InjuryFeed(self.snaps)

    def test_partial_snapshot_dropped(self):
        self.assertEqual(len(self.feed.snaps), 4)

    def test_change_and_return_detected(self):
        kinds = sorted((e.player, e.kind) for e in self.feed.events)
        self.assertIn(("Zach X", "DTD_TO_OUT"), kinds)
        self.assertIn(("Coby White", "RETURN"), kinds)
        self.assertNotIn(("Bam Adebayo", "RETURN"), kinds)

    def test_injury_context_and_relint(self):
        t0 = M._iso_to_epoch("2026-12-21T11:00:00Z")
        tip = M._iso_to_epoch("2026-12-22T01:00:00Z")
        l = leg(trusted_tip=tip)
        ctx = M.injury_context(l, self.feed, book_open_ts=t0)
        self.assertEqual(ctx["teammate_return_after_open"], 1)
        self.assertEqual(ctx["teammate_out_return_after_open"], 1)
        self.assertEqual(ctx["own_change_to_out_after_open"], 1)
        self.assertEqual(M.needs_relint([l], self.feed, lint_ts=t0, now=tip), ["26DEC28CHIMIA"])
        late = M._iso_to_epoch("2026-12-21T15:00:00Z")
        self.assertEqual(M.needs_relint([l], self.feed, lint_ts=late, now=tip), [])


class TestGatesAndConsumers(unittest.TestCase):
    def test_gate_live(self):
        self.assertEqual(M.gate_live(leg(ask=0.93)), "BLOCK_R1_floor_96c")
        self.assertEqual(M.gate_live(leg(ask=0.97)), "R1_PASS")
        self.assertEqual(M.gate_live(leg(ask=0.97, placement_ts=None)), "V3_TIMING_UNVERIFIED")
        self.assertEqual(M.gate_live(leg(ask=0.97, placement_ts=99900)), "V3_TIMING_UNVERIFIED")  # inside 5 min
        self.assertEqual(M.gate_live(leg(ask=0.97, ticker="KXNBAPTS-26DEC28CHIMIA-CHIJGIDDEY3-10")),
                         "BLOCK_YES_PROP_NOT_PROT")
        self.assertEqual(M.gate_live(leg(ask=0.97, sport="NCAAB")), "BLOCK_NCAAB_LIVE")
        self.assertEqual(M.gate_live(leg(ask=0.97, sport="EPL")), "BLOCK_SPORT")
        self.assertEqual(M.gate_live(leg(ask=0.97, self_status="Day-To-Day")), "BLOCK_SELF_STATUS")

    def test_staleness(self):
        ok, why = M.placement_staleness_ok(leg(ask_read_ts=990, inj_poll_ts=None, trusted_tip=100000), now=1000)
        self.assertTrue(ok, why)
        ok, why = M.placement_staleness_ok(leg(ask_read_ts=900, trusted_tip=5000, inj_poll_ts=None), now=1000)
        self.assertEqual(sorted(why), ["ask_stale", "injury_poll_stale"])

    def test_prebet_audit(self):
        good = {"ticker": "A", "gate_live": "R1_PASS", "player": "p1", "fam": "points"}
        self.assertEqual(M.prebet_audit([good], protected_picks=True)["status"], "PASS")
        self.assertEqual(M.prebet_audit([good], protected_picks=False)["status"], "BLOCK")
        bad = dict(good, ticker="B", gate_live="BLOCK_R1_floor_96c", player="p2")
        self.assertEqual(M.prebet_audit([good, bad], protected_picks=True)["status"], "BLOCK")
        dup = dict(good, ticker="C")
        self.assertIn("C:same_player_family_twice", M.prebet_audit([good, dup], True)["reasons"])
        self.assertEqual(M.prebet_audit([good], True, relint_games=["G"])["status"], "REBUILD")
        self.assertEqual(M.prebet_audit([good], True, stale=["ask_stale"])["status"], "RETRY_QUOTE")

    def test_dabble_slip(self):
        rows = [{"ticker": f"T{i}", "player": f"p{i}", "fam": "points", "dabble_flag": "OK"} for i in range(16)]
        self.assertTrue(M.dabble_slip_check(rows)["ok"])
        self.assertIn("slip_has_15_legs_needs_16", M.dabble_slip_check(rows[:15])["problems"])
        rows[3]["dabble_flag"] = "SWAP_V1"
        self.assertFalse(M.dabble_slip_check(rows)["ok"])

    def test_replay_row(self):
        x = {"set": "tracked", "t": "KXNBAPTS-26DEC21CHIMIA-MIABADEBAYO13-10", "sd": "yes", "d": "2026-12-21",
             "g": "26DEC21CHIMIA", "fam": "points", "n": 10, "a": 0.93, "y": 1, "pwf": 0.9112587174927282,
             "onb": 7, "osnap": 1, "pcm": 0.9123014993306435, "cnb": 9, "tip": 100, "pqt": None,
             "r_own": 0, "r_own_out": 0, "r_opp": 1, "self_ret": None, "c_own_out": None}
        r = M.replay_row(x)
        self.assertEqual(r["schema"], M.SCHEMA)
        self.assertEqual(r["v1_state"], "PASS")
        self.assertEqual(r["gate_shadow"], "R2_KEPT")
        self.assertEqual(r["gate_live"], "BLOCK_YES_PROP_NOT_PROT")
        self.assertEqual(r["steam_pp"], 0.1)
        r2 = M.replay_row(dict(x, a=0.95))
        self.assertEqual(r2["v1_state"], "VET")
        self.assertEqual(r2["dabble_flag"], "SWAP_V1")


if __name__ == "__main__":
    unittest.main()

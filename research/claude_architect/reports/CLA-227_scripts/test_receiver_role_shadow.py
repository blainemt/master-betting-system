#!/usr/bin/env python3
"""Unit tests for receiver_role_shadow.py (CLA-227, catalog NFL-11).

STATUS: NEVER EXECUTED (python3 was refused by the runner on 2026-12-27). Every expected
value below is either hand-derivable from the rule under test or a row written by the
jq stages that did run (tests/expected_*.jsonl). Run from this folder:

    python3 -m unittest test_receiver_role_shadow -v

A failure means the Python port disagrees with the executed jq reference; fix the port,
not the expectation.
"""
import json
import os
import unittest

import receiver_role_shadow as m

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")
SLATE_CODE, SEASON = 202616, 2026


def jl(*parts):
    return m.load_jsonl(os.path.join(*parts))


def close(test, got, want, path="$"):
    """Recursive equality with a 1e-9 tolerance on numbers (int 5 equals float 5.0)."""
    if isinstance(want, bool) or isinstance(got, bool) or want is None or got is None:
        test.assertEqual(got, want, path)
    elif isinstance(want, (int, float)) and isinstance(got, (int, float)):
        test.assertAlmostEqual(got, want, delta=1e-9, msg=path)
    elif isinstance(want, dict):
        test.assertIsInstance(got, dict, path)
        test.assertEqual(sorted(got), sorted(want), path)
        for k in want:
            close(test, got[k], want[k], path + "." + k)
    elif isinstance(want, list):
        test.assertEqual(len(got), len(want), path)
        for i, (g, w) in enumerate(zip(got, want)):
            close(test, g, w, "%s[%d]" % (path, i))
    else:
        test.assertEqual(got, want, path)


def fixture_prepared():
    curves = jl(HERE, "curves_frozen.json")[0]["E"]
    return m.Prepared(jl(T, "fixture_rp.jsonl"), curves, jl(T, "fixture_sn.jsonl"))


def thresholds_2026():
    return {x["pos"]: x for x in jl(HERE, "thresholds_wf.jsonl") if x["season"] == SEASON}


class PureHelpers(unittest.TestCase):
    def test_adot_bin_edges(self):
        # edges 2, 5, 8, 11, 14, 18: a value equal to an edge falls in the upper bin
        self.assertEqual([m.adot_bin(x) for x in (-3, 1.99, 2, 4.9, 5, 8, 10.99, 11, 14, 17.9, 18, 40)],
                         [0, 0, 1, 1, 2, 3, 3, 4, 5, 5, 6, 6])

    def test_name_key(self):
        self.assertEqual(m.name_key("Chris Godwin Jr."), "chrisgodwin")
        self.assertEqual(m.name_key("Ted Hurst III"), "tedhurst")
        self.assertEqual(m.name_key("Amon-Ra St. Brown"), "amonrastbrown")
        self.assertEqual(m.name_key("D'Andre Swift"), "dandreswift")

    def test_dabble_norm_matches_builder(self):
        self.assertEqual(m.dabble_norm("Chris Godwin Jr."), "chris godwin")
        self.assertEqual(m.dabble_norm("Amon-Ra St. Brown"), "amon ra st brown")

    def test_jq_round_half_away_from_zero(self):
        # 0.125 * 100 is exactly 12.5 in binary; Python's built-in round() would give 0.12
        self.assertEqual(m.jq_round(0.125, 100), 0.13)
        self.assertEqual(m.jq_round(-0.125, 100), -0.13)
        self.assertEqual(m.jq_round(0.12344, 10000), 0.1234)
        self.assertIsNone(m.jq_round(None, 1000))

    def test_frozen_curves_golden(self):
        E = jl(HERE, "curves_frozen.json")[0]["E"]
        self.assertEqual([round(b["cr"], 3) for b in E["WR"]], [0.816, 0.747, 0.702, 0.654, 0.613, 0.563, 0.479])
        self.assertEqual([round(b["cr"], 3) for b in E["TE"]], [0.779, 0.749, 0.685, 0.659, 0.596, 0.527, 0.498])


class StageBParity(unittest.TestCase):
    """Python stage B against rows written by the executed jq stage B on the full data."""

    @classmethod
    def setUpClass(cls):
        cls.prep = fixture_prepared()
        exp = jl(T, "expected_slate_twins.jsonl")
        cls.exp_slate = {x["pid"]: x for x in exp if x["kind"] == "slate"}
        cls.exp_team = {x["tm"]: x for x in exp if x["kind"] == "team"}

    def test_fixture_counts(self):
        self.assertEqual(len(self.exp_slate), 17)
        self.assertEqual(sorted(self.exp_team), ["ATL", "TB"])

    def test_slate_twins_equal_jq(self):
        got = {x["pid"]: x for x in self.prep.slate_rows(SLATE_CODE, SEASON)}
        for pid, want in self.exp_slate.items():
            self.assertIn(pid, got)
            close(self, got[pid], want, pid)

    def test_team_twin_equal_jq(self):
        got = {x["tm"]: x for x in self.prep.team_rows(SLATE_CODE, SEASON)}
        for tm, want in self.exp_team.items():
            close(self, got[tm], want, tm)

    def test_asof_guard_ignores_future_rows(self):
        # Adding a game at or after the slate week must not move any twin.
        rows = jl(T, "fixture_rp.jsonl")
        pid = next(iter(self.exp_slate))
        last = [r for r in rows if r["pid"] == pid][-1]
        future = dict(last, s=SEASON, w=16, g="2026_16_FAKE_GAME", tgt=20, rec=20, ray=400, yac=300, recy=700)
        prep2 = m.Prepared(rows + [future], jl(HERE, "curves_frozen.json")[0]["E"], jl(T, "fixture_sn.jsonl"))
        close(self, prep2.window_twins(pid, SLATE_CODE, SEASON), self.exp_slate[pid]["tw"], "asof")

    def test_thin_window_has_no_twins(self):
        thin = [x for x in self.exp_slate.values() if not x["tw"]["ok"]]
        self.assertTrue(thin, "fixture should hold at least one thin window")
        for x in thin:
            self.assertNotIn("croe", self.prep.window_twins(x["pid"], SLATE_CODE, SEASON))


class StageCParity(unittest.TestCase):
    """Python stage C against the 19 rows the executed jq stage C wrote for TB at ATL."""

    @classmethod
    def setUpClass(cls):
        prep = fixture_prepared()
        cls.want = jl(T, "expected_shadow_TB_ATL.jsonl")
        cls.got = m.build_shadow_rows(
            prep.slate_rows(SLATE_CODE, SEASON), prep.team_rows(SLATE_CODE, SEASON),
            jl(T, "fixture_roster.jsonl"), jl(T, "fixture_games.jsonl"), jl(T, "fixture_pff.jsonl"),
            thresholds_2026(), SLATE_CODE, SEASON, "X")
        for r in cls.got:
            del r["generated_at_utc"]

    def test_row_count_and_order(self):
        self.assertEqual(len(self.got), 19)
        self.assertEqual([r.get("player_id") for r in self.got], [r.get("player_id") for r in self.want])

    def test_rows_equal_jq(self):
        for g, w in zip(self.got, self.want):
            close(self, g, w, w.get("player_name") or w["game_id"])

    def test_known_rows(self):
        by = {r.get("player_name"): r for r in self.got}
        self.assertEqual(by["Chris Godwin Jr."]["flags"], ["SHALLOW_ROLE"])
        self.assertEqual(by["Jahan Dotson"]["flags"], ["DEEP_ROLE", "HIGH_YAC_PROFILE"])
        self.assertEqual(by["Chris Blair"]["notes_by_leg"]["NO|rec_yards|ge0.90"],
                         ["CEIL_DEEP_ROLE", "CEIL_PART_TIME", "CEIL_LOW_REL_CATCH"])
        self.assertEqual(by["Ko Kieft"]["status"], "NO_HISTORY")
        self.assertEqual(by["Payne Durham"]["status"], "THIN_WINDOW")
        game = [r for r in self.got if r["row_type"] == "game"][0]
        self.assertEqual(game["flags"], ["SF21_LOW_CATCH_EFF"])
        self.assertAlmostEqual(game["features"]["two_team_croe8"], -0.048, places=4)

    def test_every_row_is_shadow_only(self):
        for r in self.got:
            self.assertEqual(m.validate_row(dict(r, generated_at_utc="X")), [])
            self.assertFalse(r["promoted"])
            self.assertEqual((r["action"], r["leg_adjust_pp"], r["max_stake_change_usd"]), ("NONE", 0, 0))


class FullFeedInvariants(unittest.TestCase):
    """The feed the jq stages wrote for the ten games not yet kicked off on 2026-12-27."""

    @classmethod
    def setUpClass(cls):
        cls.rows = jl(HERE, "shadow_nfl11_2026w16.jsonl")

    def test_counts(self):
        self.assertEqual(len(self.rows), 188)
        self.assertEqual(sum(r["row_type"] == "player" for r in self.rows), 178)
        self.assertEqual(sum(r["row_type"] == "game" for r in self.rows), 10)
        self.assertEqual(sum(r.get("status") == "OK" for r in self.rows), 118)

    def test_validate_all(self):
        for r in self.rows:
            self.assertEqual(m.validate_row(r), [], r.get("player_name"))
            self.assertIsNot(r["asof_ok"], False)
            if r["asof_through_week_code"] is not None:
                self.assertLess(r["asof_through_week_code"], SLATE_CODE)

    def test_no_yes_floor_note_exists(self):
        self.assertTrue(all(r["notes_by_leg"]["YES|floor|ge0.90"] == []
                            for r in self.rows if r["row_type"] == "player"))

    def test_charted_block_predates_kickoff(self):
        for r in self.rows:
            if r["row_type"] == "player" and r["charted"]:
                self.assertTrue(r["charted"]["before_kickoff"])
                self.assertEqual(r["charted"]["use"], "display_only_single_snapshot")


class FlagsAndThresholds(unittest.TestCase):
    TH = {"adot_p67": 12.028, "adot_p33": 9.44, "snsh_p10": 0.502, "crel_p10": -0.07, "yacoe_p67": 0.21}

    def tw(self, **kw):
        base = {"ok": True, "adot": 10.0, "snsh": 0.8, "crel": 0.0, "yacoe": 0.0}
        base.update(kw)
        return base

    def test_boundaries(self):
        self.assertTrue(m.flags_for(self.tw(adot=12.028), self.TH)["deep"])        # >= cut
        self.assertFalse(m.flags_for(self.tw(adot=12.027), self.TH)["deep"])
        self.assertFalse(m.flags_for(self.tw(adot=9.44), self.TH)["shallow"])      # strictly below
        self.assertTrue(m.flags_for(self.tw(adot=9.43), self.TH)["shallow"])
        self.assertFalse(m.flags_for(self.tw(snsh=0.502), self.TH)["part"])
        self.assertTrue(m.flags_for(self.tw(snsh=0.501), self.TH)["part"])
        self.assertTrue(m.flags_for(self.tw(crel=-0.0701), self.TH)["lowrel"])
        self.assertTrue(m.flags_for(self.tw(yacoe=0.21), self.TH)["hiyac"])

    def test_missing_snap_share_is_unknown_not_part_time(self):
        self.assertIsNone(m.flags_for(self.tw(snsh=None), self.TH)["part"])

    def test_unusable_window_has_no_flags(self):
        self.assertIsNone(m.flags_for({"ok": False}, self.TH))

    def test_2026_cuts_match_validation_report(self):
        th = thresholds_2026()
        self.assertEqual((th["WR"]["adot_p67"], th["TE"]["adot_p67"]), (12.028, 7.415))
        self.assertEqual((th["WR"]["snsh_p10"], th["TE"]["snsh_p10"]), (0.502, 0.474))
        self.assertEqual((th["WR"]["crel_p10"], th["TE"]["crel_p10"]), (-0.07, -0.048))

    def test_fit_thresholds_uses_prior_seasons_only(self):
        rows = [{"s": 2024, "k": "WR", "tw": {"adot": a, "snsh": 0.7, "crel": 0.0, "yacoe": 0.0, "croe": 0.0}}
                for a in range(1, 11)]
        rows.append({"s": 2026, "k": "WR", "tw": {"adot": 99.0, "snsh": 0.1, "crel": -9, "yacoe": 9, "croe": -9}})
        th = m.fit_thresholds(rows, 2026)["WR"]
        self.assertEqual(th["n"], 10)                       # the 2026 row is excluded
        self.assertEqual(th["adot_p67"], 7)                 # sorted[floor(9 * 0.67)] = sorted[6]
        self.assertEqual(th["adot_p33"], 3)                 # sorted[floor(9 * 0.33)] = sorted[2]


class MissClass(unittest.TestCase):
    def test_fixture_equals_jq(self):
        want = {x["id"]: x["miss_class"] for x in jl(T, "expected_missclass.jsonl")}
        for x in jl(T, "fixture_missclass.jsonl"):
            self.assertEqual(m.miss_class(x["y"], x["act"], x["T"], x["n"]), want[x["id"]], x["id"])

    def test_hand_cases(self):
        self.assertIsNone(m.miss_class(1, {"tgt": 0, "rec": 0, "ex": 0}, 64, 8))
        self.assertEqual(m.miss_class(0, None, 64, 8), "zero_targets")
        self.assertEqual(m.miss_class(0, {"tgt": 3, "rec": 2, "ex": 2.0}, 64, 8), "volume_short")   # 3 < 4.8
        self.assertEqual(m.miss_class(0, {"tgt": 3, "rec": 1, "ex": 2.0}, 40, 8), "catch_shortfall")  # 3 >= 3.0


class ConsumerAdapters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = jl(HERE, "shadow_nfl11_2026w16.jsonl")
        cls.idx = m.index_for_parlay_builder(cls.rows)

    def test_ticker_parse(self):
        t = m.parse_kalshi_ticker("KXNFLRECYDSPROT-26DEC27TBATL-TBCGODWIN14-50")
        self.assertEqual((t["family"], t["is_prot"], t["kalshi_teams"], t["player_code"], t["rung"]),
                         ("rec_yards", True, "TBATL", "TBCGODWIN", 50))
        self.assertEqual(m.parse_kalshi_ticker("KXNFLREC-26DEC27TBATL-TBCGODWIN14-5")["family"], "receptions")
        self.assertIsNone(m.parse_kalshi_ticker("KXNBAPTS-26DEC27LALBOS-LALLJAMES23-25"))

    def test_yes_leg_must_be_prot(self):
        bad = m.lookup_leg(self.idx, "KXNFLRECYDS-26DEC27TBATL-TBCGODWIN14-15", "yes")
        good = m.lookup_leg(self.idx, "KXNFLRECYDSPROT-26DEC27TBATL-TBCGODWIN14-15", "yes")
        self.assertFalse(bad["prot_rule_ok"])
        self.assertEqual(bad["status"], "BLOCK")
        self.assertTrue(good["prot_rule_ok"])
        self.assertEqual((good["status"], good["notes"]), ("PASS", []))

    def test_no_leg_reads_notes_and_never_acts(self):
        # a real quoted rung from the 2026-12-26 18:25 UTC capture (Kalshi lists 70/80/90, not 75)
        leg = m.lookup_leg(self.idx, "KXNFLRECYDS-26DEC27TBATL-ATLJDOTSON4-80", "no")
        self.assertTrue(leg["matched"])
        self.assertEqual(leg["notes"], ["CEIL_DEEP_ROLE"])
        self.assertEqual((leg["status"], leg["action"], leg["leg_adjust_pp"], leg["max_stake_change_usd"]),
                         ("FLAG", "NONE", 0, 0))

    def test_unknown_player_is_unverified(self):
        leg = m.lookup_leg(self.idx, "KXNFLREC-26DEC27TBATL-TBNOBODY99-5", "no")
        self.assertEqual((leg["matched"], leg["status"]), (False, "UNVERIFIED"))

    def test_audit_context_keys(self):
        ctx = m.audit_context(self.rows, "x.jsonl")
        self.assertEqual(len(ctx), 10)
        self.assertIn("nfl:401873146", ctx)
        self.assertIn("chrisgodwin", ctx["nfl:401873146"]["players"])
        self.assertEqual(ctx["nfl:401873146"]["game"]["flags"], ["SF21_LOW_CATCH_EFF"])

    def test_dabble_index_and_slip_size(self):
        idx = m.index_for_dabble(self.rows)
        self.assertIn(("401873146", "chris godwin"), idx)
        self.assertTrue(m.dabble_slip_ok(list(range(16))))
        self.assertFalse(m.dabble_slip_ok(list(range(15))))

    def test_capped_rung_switches_player(self):
        c = [{"player_id": "A", "p": 0.951, "note_count": 0}, {"player_id": "B", "p": 0.949, "note_count": 1},
             {"player_id": "C", "p": 0.948, "note_count": 0}]
        self.assertEqual([x["player_id"] for x in m.order_no_ceiling_candidates(c)], ["A", "C", "B"])
        self.assertEqual(m.next_player_when_capped(c, ["A"])["player_id"], "C")
        self.assertIsNone(m.next_player_when_capped(c, ["A", "B", "C"]))


if __name__ == "__main__":
    unittest.main()

"""Unit tests for cla299_practical_rule_v2.py.

STATUS: NOT EXECUTED in the runner that wrote it (python3 is refused there).
The expected_*_v2*.jsonl files in this folder were produced by the jq stages;
a parity failure here means the Python port is wrong, not the report.

Run from the scripts folder:
    python3 -I -B -m unittest discover -s tests -p "test_cla299*.py"
"""

import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import cla299_practical_rule_v2 as m  # noqa: E402

TOL = 1e-4
INDDEN = "26DEC27INDDEN"
ATLSAS = "26DEC27ATLSAS"


def load(name):
    rows = []
    with open(os.path.join(HERE, name), "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def diffs(a, b, path="$"):
    """Deep comparison; floats within TOL, everything else exact. Returns a list of differences."""
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        return [] if a is b else ["%s: %r != %r" % (path, a, b)]
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return [] if abs(a - b) <= TOL else ["%s: %r != %r" % (path, a, b)]
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append("%s.%s: key on one side only" % (path, k))
            else:
                out.extend(diffs(a[k], b[k], path + "." + k))
        return out
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return ["%s: length %d != %d" % (path, len(a), len(b))]
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out.extend(diffs(x, y, "%s[%d]" % (path, i)))
        return out
    return [] if a == b else ["%s: %r != %r" % (path, a, b)]


def run_scenario(tag):
    rows = load("fixture_legs_v2.jsonl")
    cfg = os.path.join(HERE, "cfg_%s.json" % tag)
    if os.path.exists(cfg):
        rows = rows + load("cfg_%s.json" % tag)
    return m.sequence_tickets_v2(rows)


def tickets(rows):
    return [r for r in rows if r["schema"] == m.TICKET_SCHEMA]


def meta(rows):
    return [r for r in rows if r["schema"] == m.SEQMETA_SCHEMA][0]


def steps(rows):
    return [s for t in tickets(rows) for s in t["steps"]]


def leg(game, player, stat, thr, p, status="ADMIT", kalshi_ok=True, slate="2026-12-27"):
    return {
        "schema": m.LEG_SCHEMA,
        "tk": "KXT%s-%s-%s-%s" % (stat, game, player, thr), "sd": "no",
        "sport": "nba", "cls": "PROP_CEILING_NO", "game": game, "slate": slate,
        "unit": "%s|%s" % (game, player), "ladder": "%s|%s|%s|no" % (game, player, stat),
        "a": round(p + 0.005, 3), "b": round(p - 0.005, 3), "p_leg": p, "kappa": 1.1,
        "status": status, "maker_check": False, "kalshi_ok": kalshi_ok, "y": None,
    }


class TestJqRound(unittest.TestCase):
    def test_halves_away_from_zero(self):
        self.assertEqual(m.jq_round(2.5), 3)
        self.assertEqual(m.jq_round(-2.5), -3)
        self.assertEqual(m.jq_round(0.5), 1)
        self.assertEqual(m.jq_round(1234.5), 1235)
        self.assertEqual(m.jq_round(1.4999), 1)
        self.assertEqual(m.jq_round(-1.4999), -1)

    def test_r4(self):
        self.assertAlmostEqual(m.r4(1.476123), 1.4761, places=9)


class TestStage2Parity(unittest.TestCase):
    """Port output equals the jq stage on every scenario fixture."""

    def _parity(self, tag):
        got = run_scenario(tag)
        exp = load("expected_stage2_v2_%s.jsonl" % tag)
        self.assertEqual(len(got), len(exp))
        for i, (g, e) in enumerate(zip(got, exp)):
            self.assertEqual(diffs(g, e, "%s[%d]" % (tag, i)), [])

    def test_S0_defaults(self):
        self._parity("S0")

    def test_S1_rung_at_cap(self):
        self._parity("S1")

    def test_S2_player_at_cap(self):
        self._parity("S2")

    def test_S3_base_ticket(self):
        self._parity("S3")

    def test_S4_base_same_game(self):
        self._parity("S4")

    def test_S5_include_pad(self):
        self._parity("S5")

    def test_S6_four_legs_three_tickets(self):
        self._parity("S6")


class TestStage2Rules(unittest.TestCase):
    """The standing rules, asserted on the port output directly."""

    def test_S0_shape(self):
        rows = run_scenario("S0")
        t = tickets(rows)
        self.assertEqual(len(t), 4)
        self.assertEqual(sum(x["n_added"] for x in t), 30)
        self.assertAlmostEqual(t[0]["posted_mult"], 1.6074, delta=TOL)
        self.assertAlmostEqual(t[0]["p_survive_mid"], 0.5898, delta=TOL)
        self.assertAlmostEqual(t[0]["payout_if_hit_usd"], 7.79, delta=TOL)
        self.assertAlmostEqual(t[1]["posted_mult"], 1.9555, delta=TOL)
        self.assertAlmostEqual(t[1]["p_survive_mid"], 0.4735, delta=TOL)
        self.assertAlmostEqual(t[1]["payout_if_hit_usd"], 9.41, delta=TOL)
        units = [s["unit"] for s in steps(rows)]
        self.assertEqual(len(units), len(set(units)))           # each player once per slate
        for x in t:
            games = [s["game"] for s in x["steps"]]
            self.assertEqual(len(games), len(set(games)))       # one leg per game per ticket
        self.assertEqual(meta(rows)["pool_units"], 51)
        self.assertEqual(meta(rows)["units_unused"], 21)

    def test_S1_capped_rung_switches_player(self):
        rows = run_scenario("S1")
        self.assertFalse(any("INDKOUBRE10" in s["tk"] for s in steps(rows)))   # no tighter rung, no other stat
        sk = meta(rows)["skips"]
        self.assertEqual(len(sk), 1)
        self.assertEqual(sk[0]["reason"], "RUNG_AT_CAP")
        self.assertEqual(sk[0]["tighter_rungs_not_offered"], 1)
        t0 = [s["tk"] for s in tickets(rows)[0]["steps"] if s["game"] == INDDEN]
        self.assertEqual(t0, ["KXNBA3PT-26DEC27INDDEN-INDPSIAKAM43-5"])

    def test_S2_capped_player(self):
        rows = run_scenario("S2")
        self.assertFalse(any("INDPSIAKAM43" in s["tk"] for s in steps(rows)))
        sk = meta(rows)["skips"]
        self.assertEqual([x["reason"] for x in sk], ["UNIT_AT_CAP"])

    def test_S3_base_ticket_new_games_only(self):
        rows = run_scenario("S3")
        t = tickets(rows)
        self.assertEqual(len(t), 1)
        self.assertEqual(t[0]["n_base"], 2)
        self.assertEqual(t[0]["n_added"], 7)
        self.assertEqual(t[0]["n_legs"], 9)
        self.assertFalse(any(s["game"] in (INDDEN, ATLSAS) for s in t[0]["steps"]))
        self.assertTrue(all(s["tier"] == "NEW_GAME" for s in t[0]["steps"]))
        self.assertEqual(sorted(x["reason"] for x in meta(rows)["skips"]), ["ON_BASE", "ON_BASE"])

    def test_S4_same_game_add_comes_last(self):
        rows = run_scenario("S4")
        t = tickets(rows)
        self.assertEqual(len(t), 1)
        self.assertEqual(t[0]["n_added"], 8)
        last = t[0]["steps"][-1]
        self.assertEqual(last["tier"], "SAME_GAME_OTHER_PLAYER")
        self.assertEqual(last["tk"], "KXNBA3PT-26DEC27INDDEN-INDPSIAKAM43-5")
        self.assertTrue(all(s["tier"] == "NEW_GAME" for s in t[0]["steps"][:-1]))
        self.assertIn("HAS_SAME_GAME_ADD", t[0]["flags"])
        self.assertEqual(t[0]["n_same_game_extra"], 1)

    def test_S5_pad_legs_enter_only_on_request(self):
        pad = set(r["tk"] for r in load("fixture_legs_v2.jsonl") if r.get("status") == "PAD")
        self.assertFalse(any(s["tk"] in pad for s in steps(run_scenario("S0"))))
        self.assertTrue(any(s["tk"] in pad for s in steps(run_scenario("S5"))))
        self.assertEqual(len(tickets(run_scenario("S5"))), 5)

    def test_S6_ticket_count_and_size(self):
        t = tickets(run_scenario("S6"))
        self.assertEqual([x["n_added"] for x in t], [4, 4, 4])


class TestStage2Synthetic(unittest.TestCase):
    """Hand-worked cases that do not depend on the fixture files."""

    def _pool(self):
        rows = []
        first = {"GA": 0.96, "GB": 0.95, "GC": 0.94, "GD": 0.93, "GE": 0.92}
        second = {"GA": 0.90, "GB": 0.89, "GC": 0.88, "GD": 0.87, "GE": 0.86}
        for g in sorted(first):
            rows.append(leg(g, "P1", "PTS", 30, first[g]))
            rows.append(leg(g, "P2", "PTS", 30, second[g]))
        return rows

    def test_cut_leg_is_offered_again(self):
        rows = self._pool() + [{"schema": m.CFG_SCHEMA, "n_max": 4, "n_min": 4}]
        out = m.sequence_tickets_v2(rows)
        t = tickets(out)
        self.assertEqual(len(t), 2)
        self.assertEqual([s["unit"] for s in t[0]["steps"]], ["GA|P1", "GB|P1", "GC|P1", "GD|P1"])
        # GE|P1 was cut from ticket 0 by n_max; version 1 dropped it, version 2 leads ticket 1 with it
        self.assertEqual([s["unit"] for s in t[1]["steps"]], ["GE|P1", "GA|P2", "GB|P2", "GC|P2"])
        self.assertEqual(t[1]["steps"][0]["game_rank"], 0)
        self.assertEqual(meta(out)["legs_used"], 8)
        self.assertEqual(meta(out)["units_unused"], 2)

    def test_capped_safest_rung_never_falls_to_tighter_rung(self):
        rows = self._pool() + [leg("GA", "P1", "PTS", 25, 0.91)]     # tighter rung of GA|P1
        cfg = {"schema": m.CFG_SCHEMA, "n_max": 4, "n_min": 4, "capped": ["KXTPTS-GA-P1-30|no"]}
        out = m.sequence_tickets_v2(rows + [cfg])
        self.assertFalse(any(s["unit"] == "GA|P1" for s in steps(out)))
        sk = meta(out)["skips"]
        self.assertEqual(sk[0]["reason"], "RUNG_AT_CAP")
        self.assertEqual(sk[0]["tighter_rungs_not_offered"], 1)
        # the game's other player is used instead (he ranks into ticket 1 at p 0.90)
        self.assertNotIn("GA|P2", [s["unit"] for s in tickets(out)[0]["steps"]])
        self.assertIn("GA|P2", [s["unit"] for s in tickets(out)[1]["steps"]])

    def test_non_admitted_rows_stay_out(self):
        rows = self._pool() + [leg("GF", "P1", "PTS", 30, 0.97, status="PAD", kalshi_ok=False),
                               leg("GG", "P1", "PTS", 30, 0.95, status="BLOCK", kalshi_ok=False)]
        out = m.sequence_tickets_v2(rows)
        self.assertFalse(any(s["game"] in ("GF", "GG") for s in steps(out)))

    def test_fewer_games_than_minimum_builds_nothing(self):
        rows = [leg("GA", "P1", "PTS", 30, 0.95), leg("GB", "P1", "PTS", 30, 0.94)]
        out = m.sequence_tickets_v2(rows)
        self.assertEqual(tickets(out), [])
        self.assertEqual(meta(out)["legs_used"], 0)
        self.assertEqual(meta(out)["units_unused"], 2)


class TestRequoteGuard(unittest.TestCase):
    def test_fixture_parity(self):
        fx = load("fixture_requote_v2.jsonl")
        exp = load("expected_requote_v2.jsonl")
        self.assertEqual(len(fx), 8)
        for f, e in zip(fx, exp):
            self.assertEqual(diffs(m.requote_guard_v2(f), e, f["id"]), [])

    def test_verdicts(self):
        got = {f["id"]: m.requote_guard_v2(f) for f in load("fixture_requote_v2.jsonl")}
        self.assertEqual(got["same_read_keep"]["verdict"], "KEEP")
        self.assertEqual(got["same_read_keep"]["control"], "same_read")
        self.assertAlmostEqual(got["same_read_keep"]["credit"], 0.9871, delta=TOL)
        self.assertEqual(got["payout_down_drop"]["verdict"], "DROP_ADD")
        self.assertEqual(got["maker_gone_recheck"]["verdict"], "RECHECK")
        self.assertEqual(got["underpaid_recheck"]["verdict"], "RECHECK")
        self.assertEqual(got["wide_leg_keep"]["flags"], ["WIDE_ADDED_LEG"])
        self.assertEqual(got["same_game_same_read_drop"]["verdict"], "DROP_ADD")
        self.assertEqual(got["same_game_same_read_drop"]["next_action"],
                         "REPLACE_WITH_NEXT_PLAYER_NEVER_TIGHTER_RUNG")
        self.assertEqual(got["two_adds_keep"]["n_add"], 2)


class TestAudit(unittest.TestCase):
    def test_fixture_parity(self):
        fx = load("fixture_tickets_v2.jsonl")
        exp = load("expected_audit_v2.jsonl")
        self.assertEqual(len(fx), 12)
        for f, e in zip(fx, exp):
            self.assertEqual(diffs(m.audit_ticket_v2(f), e, f["ticket_id"]), [])

    def test_verdicts(self):
        got = {f["ticket_id"]: m.audit_ticket_v2(f) for f in load("fixture_tickets_v2.jsonl")}
        self.assertEqual(got["T01_kalshi_pass"]["verdict"], "PASS")
        self.assertEqual(got["T02_protected_picks_off"]["hard_flags"], ["PROTECTED_PICKS_OFF"])
        self.assertEqual(got["T02_protected_picks_off"]["verdict"], "BLOCK")
        self.assertEqual(got["T03_protected_picks_unknown"]["verdict"], "ADVISE")
        self.assertEqual(got["T04_unprotected_yes_prop"]["hard_flags"], ["HARD_BLOCKED_LEG"])
        self.assertEqual(got["T05_exp_miss_ge_2"]["flags"], ["EXP_MISS_GE_2"])
        self.assertEqual(got["T06_exp_miss_over_budget"]["flags"], ["EXP_MISS_OVER_0.69"])
        self.assertEqual(got["T07_soft_protected_floor"]["flags"], ["PROT_FLOOR_SOFT"])
        self.assertAlmostEqual(got["T07_soft_protected_floor"]["exp_miss"], 0.37, delta=TOL)
        self.assertEqual(got["T08_same_unit_repeat"]["flags"], ["SAME_UNIT_REPEAT"])
        self.assertEqual(got["T09_dabble_15"]["verdict"], "BLOCK")
        self.assertEqual(got["T09_dabble_15"]["hard_flags"], ["DABBLE_NOT_16"])
        self.assertEqual(got["T10_dabble_16"]["verdict"], "PASS")
        self.assertEqual(got["T11_dabble_repeat_player"]["flags"], ["SAME_PLAYER_ON_SLIP"])
        self.assertEqual(got["T12_dabble_non_core"]["hard_flags"], ["NON_CORE_SPORT"])

    def test_dabble_slip_must_have_16_legs(self):
        legs = [{"player": "P%d" % i, "sport": "nba", "game": "G%d" % (i % 8), "p_leg": 0.66}
                for i in range(17)]
        self.assertEqual(m.audit_ticket_v2({"book": "dabble", "legs": legs})["verdict"], "BLOCK")
        self.assertEqual(m.audit_ticket_v2({"book": "dabble", "legs": legs[:16]})["verdict"], "PASS")


if __name__ == "__main__":
    unittest.main()

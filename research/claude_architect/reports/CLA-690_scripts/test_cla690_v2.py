#!/usr/bin/env python3
"""Tests for cla690_xgate_v2 (run: python3 -I test_cla690_v2.py). Synthetic rows plus CLA-661 post texts."""
import importlib.util, json, sys, unittest

P = "/workspace/master-betting/research/claude_architect/reports/CLA-690_scripts/cla690_xgate_v2.py"
spec = importlib.util.spec_from_file_location("v2", P)
m = importlib.util.module_from_spec(spec); sys.modules["v2"] = m; spec.loader.exec_module(m)
T0 = 1_798_000_000.0
CH = {"live": m.Channel("live", 8.0), "scan": m.Channel("scan", 2205.0)}


def pid(t):
    return str(((int(t * 1000) - m.SNOWFLAKE_EPOCH_MS) << 22) | 1)


def leg(player="Sam Teammate", mates=("Star Guard",), sport="NBA", market="player_prop", in_play=False, qa=5.0, goalies=(), ss=None, tm=()):
    return m.Leg("KX-TEST:yes", sport, market, "yes", player, "AAA", "BBB", mates, goalies, 93.0, 92.0, None, None, qa, in_play, T0 + 7200,
                 ss or {}, tm)


def post(text, cap=60, ch="live", tier="news", t=T0, team=None):
    return m.Post(pid(t), "bw", text, t + cap, ch, tier, team)


class V2(unittest.TestCase):
    def test_teammate_hold(self):
        r = m.evaluate(leg(), [post("Star Guard ruled out tonight")], CH, T0 + 300)
        self.assertEqual((r[0]["decision"], r[0]["relation"]), ("HOLD_REQUOTE", "teammate"))

    def test_d1_scratch_method_posts(self):
        txt = [json.loads(l).get("txt") for l in open("/workspace/master-betting/research/claude_architect/reports/CLA-661_scripts/posts661.jsonl")]
        hits = [t for t in txt if t and m.GLN_RE.search(t)]
        self.assertLessEqual(len(hits), 3, hits)

    def test_d2_substring(self):
        for nm, t in (("Lonzo Ball", "NFL football tonight: QB ruled out"), ("Kevin Love", "lovely matchup, star ruled out"),
                      ("Jalen Green", "Greenland? no: Draymond ruled out")):
            self.assertFalse(m.mentions(t, nm))
        self.assertTrue(m.mentions("Brunson ruled out", "Jalen Brunson"))

    def test_d3_shared_surname(self):
        ss = {"jackson": 2}
        self.assertFalse(m.mentions("Jackson ruled out", "Reggie Jackson", "DEN", None, ss))
        self.assertTrue(m.mentions("Jackson ruled out", "Reggie Jackson", "DEN", "DEN", ss))
        self.assertTrue(m.mentions("Jaren Jackson Jr. ruled out", "Jaren Jackson Jr.", "MEM", None, ss))
        self.assertFalse(m.mentions("Jaren Jackson Jr. ruled out", "Reggie Jackson", "DEN", None, ss))

    def test_d4_lookahead(self):
        r = m.evaluate(leg(), [post("Star Guard ruled out tonight", cap=3600)], CH, T0 + 300)
        self.assertEqual(r[0]["post_id"], None)

    def test_d5_negative_age(self):
        r = m.evaluate(leg(), [post("Star Guard ruled out tonight", t=T0 + 600, cap=10)], CH, T0 + 300)
        self.assertEqual(r[0]["post_id"], None)

    def test_d6_reason(self):
        r = m.evaluate(leg(), [post("Star Guard ruled out tonight")], CH, T0 + 25 * 60)
        self.assertIn("unconfirmed", r[0]["reason"])

    def test_d7_ignored_channel_row(self):
        r = m.evaluate(leg(), [post("Star Guard ruled out tonight", ch="scan")], CH, T0 + 300)
        self.assertEqual(r[0]["route"], "ignored_channel"); self.assertEqual(r[0]["decision"], "PASS")

    def test_d8_out_of_scope(self):
        r = m.evaluate(leg(sport="SOCCER"), [], CH, T0)
        self.assertEqual(r[0]["decision"], "NOT_EVALUATED")

    def test_in_play(self):
        r = m.evaluate(leg(in_play=True), [post("Star Guard ruled out tonight")], CH, T0 + 300)
        self.assertEqual(r[0]["decision"], "NOT_EVALUATED")

    def test_lag_ge_20_never_holds(self):
        for lag in (20, 30, 81 * 60):
            r = m.evaluate(leg(), [post("Star Guard ruled out tonight", cap=lag * 60)], CH, T0 + lag * 60)
            self.assertNotEqual(r[0]["decision"], "HOLD_REQUOTE")

    def test_goalie_total_only(self):
        r = m.evaluate(leg(player=None, mates=(), sport="NHL", market="game_total", goalies=("Ilya Sorokin",)),
                       [post("Sorokin confirmed starter tonight")], CH, T0 + 300)
        self.assertEqual(r[0]["relation"], "goalie")
        r = m.evaluate(leg(player="Bo Horvat", mates=(), sport="NHL", market="player_points", goalies=("Ilya Sorokin",)),
                       [post("Sorokin confirmed starter tonight")], CH, T0 + 300)
        self.assertIsNone(r[0]["relation"])

    def test_s690_flag(self):
        r = m.evaluate(leg(tm=(90.0,)), [], CH, T0)
        self.assertTrue(r[0]["s690_tm_out_60_360"])
        r = m.evaluate(leg(tm=(15.0, 400.0)), [], CH, T0)
        self.assertFalse(r[0]["s690_tm_out_60_360"])

    def test_unabsorbed_block(self):
        lg = leg(); lg.book_fair_c, lg.book_fair_at_post_c, lg.mid_at_post_c = 88.0, 93.0, 92.6
        r = m.evaluate(lg, [post("Star Guard ruled out tonight")], CH, T0 + 300)
        self.assertEqual(r[0]["decision"], "BLOCK_UNABSORBED")

    def test_never_changes_mid(self):
        r = m.evaluate(leg(), [post("Star Guard ruled out tonight")], CH, T0 + 300)
        self.assertEqual(r[0]["mid_c"], 93.0)


if __name__ == "__main__":
    unittest.main(verbosity=1)

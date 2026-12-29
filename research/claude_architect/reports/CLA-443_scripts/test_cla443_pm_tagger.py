"""Unit tests for cla443_pm_tagger (synthetic fixture; no real data)."""
import unittest, sys
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-443_scripts")
import cla443_pm_tagger as T

SL = "2026-12-30"
FEED = [
    dict(kind="player", slate=SL, team="DEN", kalshi_key="CBRAUN", player="Christian Braun", status="OK", leak_ok=True, tr_dep_c=0.08, flags=["TR_DEP_HI"]),
    dict(kind="player", slate=SL, team="DEN", kalshi_key="NJOKIC", player="Nikola Jokic", status="OK", leak_ok=True, tr_dep_c=-0.06, flags=[]),
    dict(kind="player", slate=SL, team="GS", kalshi_key="SCURRY", player="Stephen Curry", status="THIN", leak_ok=True, tr_dep_c=0.09, flags=["TR_DEP_HI"]),
    dict(kind="player", slate="2026-12-29", team="DEN", kalshi_key="JMURRAY", player="Jamal Murray", status="OK", leak_ok=True, tr_dep_c=0.2, flags=["TR_DEP_HI"]),
]
TICKET = dict(ticket="FX1", stake=2.0, legs=[
    dict(tk="KXNBAPTSPROT-26DEC30DENGSW-DENCBRAUN0-10", sd="yes", a=0.82, y=0, realised=dict(min=15, min20=32, tr_pts=1, tppg=4)),
    dict(tk="KXNBAREBPROT-26DEC30DENGSW-DENCBRAUN0-4", sd="yes", a=0.91, y=1),
    dict(tk="KXNBAPTSPROT-26DEC30DENGSW-DENNJOKIC15-20", sd="yes", a=0.97, y=1),
    dict(tk="KXNBAPTS-26DEC30DENGSW-GSWSCURRY30-20", sd="yes", a=0.90, y=0, realised=dict(min=34, min20=33, tr_pts=0, tppg=5)),
    dict(tk="KXNBAPTSPROT-26DEC30DENGSW-DENJMURRAY27-15", sd="yes", a=0.93, y=0),
    dict(tk="KXNBATOTAL-26DEC30DENGSW-250", sd="no", a=0.93, y=1),
    dict(tk="KXNHLGAME-26DEC30BOSNYR-BOS", sd="yes", a=0.88, y=1),
])


class TaggerTest(unittest.TestCase):
    def setUp(self):
        self.rows = T.run(FEED, [TICKET], SL, spreads={"26DEC30DENGSW": 7.5}, settled=True)
        self.legs = [r for r in self.rows if r["kind"] == "leg"]
        self.tick = [r for r in self.rows if r["kind"] == "ticket"][0]

    def test_counts(self):
        self.assertEqual(len(self.legs), 7)
        self.assertEqual([r["verdict"] for r in self.legs], ["VETO_SHADOW", "VETO_SHADOW", "PASS", "WARN", "WARN", "PASS", "PASS"])

    def test_rules(self):
        self.assertEqual(self.legs[0]["rules"], ["T1_TRDEP_YES_U96", "T2_TRDEP_YES_U85", "T4_TRDEP_SPREAD6", "T3_TRDEP_STACK"])
        self.assertEqual(self.legs[1]["rules"], ["T1_TRDEP_YES_U96", "T4_TRDEP_SPREAD6", "T3_TRDEP_STACK"])
        self.assertEqual(self.legs[2]["rules"], [])                      # 96c+ never fires T1
        self.assertEqual(self.legs[3]["rules"], ["W2_NOT_PROT", "W1_FEED_MISSING"])  # THIN feed and not PROT
        self.assertEqual(self.legs[4]["rules"], ["W1_FEED_MISSING"])     # feed row on another slate only
        self.assertEqual(self.legs[5]["feed_status"], "NA")
        self.assertEqual(self.legs[6]["feed_status"], "NA")              # other sports are never joined

    def test_shadow_and_safety(self):
        self.assertAlmostEqual(self.legs[0]["p_shadow_audit"], 0.82 - 0.178, places=6)
        self.assertAlmostEqual(self.legs[1]["p_shadow_audit"], 0.91 - 0.029, places=6)
        for r in self.rows:
            self.assertEqual((r["action"], r["p_adj"], r["stake_usd"]), ("none", 0, 0))

    def test_ticket_and_pm(self):
        self.assertEqual(self.tick["t1_legs"], 2)
        self.assertEqual(self.tick["t2_legs"], 1)
        self.assertEqual(self.tick["t3_players"], ["Christian Braun"])
        self.assertEqual(self.tick["misses"], 3)
        self.assertFalse(self.tick["rescuable_by_t1"])
        self.assertEqual([r["pm_mode"] for r in self.legs], ["MISS_MINUTES", "HIT", "HIT", "MISS_TR_STARVED", "UNKNOWN", "HIT", "HIT"])
        self.assertAlmostEqual(self.tick["winprob_ratio_shadow_audit"], round((0.642 / 0.82) * (0.881 / 0.91), 4), places=4)
        slate = [r for r in self.rows if r["kind"] == "slate"][0]
        self.assertEqual(slate["t1_player_dollar_share"], {"Christian Braun": 1.0})


if __name__ == "__main__":
    unittest.main()

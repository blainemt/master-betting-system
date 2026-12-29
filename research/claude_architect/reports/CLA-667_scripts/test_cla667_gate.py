import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cla667_repo_live_gate import gate

BASE = dict(l="X:yes", sp="nba", se="KXNBAPTSPROT", sd="yes", mD=0.97, mP=0.97, injD="Not listed", injP="Not listed")


class T(unittest.TestCase):
    def test_ok(self):
        r = gate(dict(BASE), now_minus_tip_min=-60, quote_age_min=5)
        self.assertEqual(r["action"], "OK")
        self.assertEqual(r["p_use"], 0.97)
        self.assertIn("G1_SHARP_AGE_UNVERIFIED", r["flags"])

    def test_prot_floor_96(self):
        r = gate(dict(BASE, mD=0.95, mP=0.95), now_minus_tip_min=-60, quote_age_min=5)
        self.assertEqual(r["action"], "SWAP")
        self.assertEqual(r["floor_used"], 0.96)

    def test_in_play_blocks(self):
        r = gate(dict(BASE), now_minus_tip_min=3, quote_age_min=1)
        self.assertEqual(r["action"], "BLOCK")

    def test_phase_unknown_blocks(self):
        self.assertEqual(gate(dict(BASE), quote_age_min=1)["action"], "BLOCK")

    def test_ncaab_blocks(self):
        r = gate(dict(BASE, sp="ncaab", se="KXNCAAMBTOTAL", sd="no"), now_minus_tip_min=-60)
        self.assertEqual(r["action"], "BLOCK")

    def test_steam_down_floor_fail(self):
        r = gate(dict(BASE, se="KXNBATOTAL", sd="no", mD=0.93, mP=0.88), now_minus_tip_min=-60, quote_age_min=2)
        self.assertIn("G2_STEAM_AGAINST_4C", r["flags"])
        self.assertEqual(r["action"], "SWAP")
        self.assertEqual(r["p_use"], 0.88)   # never the screen mid

    def test_stale_requote(self):
        r = gate(dict(BASE), now_minus_tip_min=-200, quote_age_min=45)
        self.assertEqual(r["action"], "REQUOTE")

    def test_news(self):
        r = gate(dict(BASE, injP="Questionable"), now_minus_tip_min=-60, quote_age_min=2)
        self.assertEqual(r["action"], "REQUOTE")

    def test_no_boost(self):
        r = gate(dict(BASE, mD=0.94, mP=0.97), now_minus_tip_min=-60, quote_age_min=2, dk_dir="FOR")
        self.assertEqual(r["p_use"], 0.97)
        self.assertTrue(r["shadow"].get("S667_1_both_for"))
        self.assertEqual(r["selection_effect"], "none")

    def test_no_quote(self):
        r = gate(dict(BASE, mP=None), now_minus_tip_min=-60)
        self.assertEqual(r["action"], "BLOCK")


if __name__ == "__main__":
    unittest.main()

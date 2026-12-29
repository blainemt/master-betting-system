import json, os, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla803_shadow as S  # noqa: E402

FIX = os.path.join(HERE, "fixture_wave_d21_kc.json")


class Parse(unittest.TestCase):
    def test_prot_floor(self):
        r = S.parse_ticker("KXNBAPTSPROT-26DEC23SASBKN-BKNEDEMIN8-5", "yes")
        self.assertEqual((r["sp"], r["g"], r["e"], r["fam"]), ("nba", "26DEC23SASBKN", "BKNEDEMIN8", "PROT_FLOOR_YES"))

    def test_ceiling_and_game_level(self):
        self.assertEqual(S.parse_ticker("KXNHLPTS-26DEC20NJTB-NJJHUGHES86-2", "no")["fam"], "PROP_CEILING_NO")
        self.assertEqual(S.parse_ticker("KXNBA1HSPREAD-26DEC23DALSAC-DAL19", "no")["fam"], "GAME_LEVEL")
        self.assertEqual(S.parse_ticker("KXNHLTOTAL-26DEC20NJTB-9", "no")["fam"], "GAME_LEVEL")
        self.assertEqual(S.parse_ticker("KXNCAAMBGAME-26DEC03CBUUCSD-UCSD", "yes")["sp"], "ncaab")
        self.assertEqual(S.parse_ticker("KXNCAAFSPREAD-26DEC19IOWATENN-IOWA7", "no")["sp"], "ncaaf")

    def test_flags(self):
        legs = S.normalise([[{"ticker": "KXNFLRSHYDSPROT-26DEC21NEKC-KCIPACHECO10-40", "side": "yes", "p": 0.93},
                             {"ticker": "KXNBAPTS-26DEC23SASBKN-BKNEDEMIN8-5", "side": "yes", "p": 0.97},
                             {"ticker": "KXNCAAMBGAME-26DEC03CBUUCSD-UCSD", "side": "yes", "p": 0.9}]])[0]
        f = [S.rule_flags(l) for l in legs]
        self.assertIn("PROT_BELOW_955_SWAP_PLAYER", f[0])
        self.assertIn("YES_PLAYER_PROP_WITHOUT_PROT", f[1])
        self.assertIn("NCAAB_LIVE_BLOCKED", f[2])


class Audit(unittest.TestCase):
    def test_fixture_wave(self):
        w = json.load(open(FIX))
        out = S.wave_audit(w["tickets"], n_sims=500, cap_share=0.25, cap_min=2, slate_date=w["slate_date"],
                           label=w["label"])
        self.assertEqual(out["schema"], "cla803.wave_exposure_audit.v1")
        self.assertEqual(out["selection_effect"], "none")
        self.assertEqual(out["n_tickets"], 4)
        units = {s["unit"] for s in out["exposure"]["swaps"]}
        self.assertEqual(units, {"26DEC21NEKC|KC|over"})      # KC over carried by 4 tickets > cap 2
        self.assertEqual(out["exposure"]["tickets_touched"], [2, 3])
        t0 = out["tickets"][0]
        self.assertGreaterEqual(t0["p_factor"], t0["p_indep"])  # two KC over legs on one ticket: SS lifts P
        for k in ("e_wins", "sd_wins", "p_any_win", "worst_unit_wipe_share"):
            self.assertIn(k, out["sim_as_built"])
        self.assertLessEqual(out["sim_with_ideal_swaps_pcost_0.01"]["worst_unit_wipe_share"],
                             out["sim_as_built"]["worst_unit_wipe_share"] + 1e-9)


if __name__ == "__main__":
    unittest.main(verbosity=1)

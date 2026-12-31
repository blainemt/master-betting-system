"""Tests for cla892_stem_live_gate.py. UNEXECUTED (python3 is not runnable in
the parallel runner). Every expected value below is copied from a real row of
a892.jsonl or shadow892_pool_d29_2353.jsonl, both produced by the executed jq.

Run later with:  python3 -m unittest test_cla892_stem_live_gate -v
"""

import unittest

import cla892_stem_live_gate as g


class ParseStem(unittest.TestCase):
    # (leg, ent, base, strike, side, isprot) -- from a892.jsonl stems
    CASES = [
        ("KXNFLRECYDSPROT-26DEC24HOUPHI-HOUDSCHULTZ86-10:yes", "HOUDSCHULTZ86", "KXNFLRECYDS", 10, "yes", True),
        ("KXNFLRECYDS-26DEC24HOUPHI-HOUWMARKS4-30:no", "HOUWMARKS4", "KXNFLRECYDS", 30, "no", False),
        ("KXNFLSPREAD-26DEC24HOUPHI-PHI3:no", "PHI", "KXNFLSPREAD", 3, "no", False),
        ("KXNFLTOTAL-26DEC24HOUPHI-27:yes", "GAME", "KXNFLTOTAL", 27, "yes", False),
        ("KXNBA1H-26DEC23CHIMIA-MIA:yes", "MIA", "KXNBA1H", None, "yes", False),
        ("KXNFLTD-26DEC19CHIBUF-BUFJALLEN17-1:yes", "BUFJALLEN17", "KXNFLTD", 1, "yes", False),
    ]

    def test_real_legs(self):
        for leg, ent, base, k, sd, prot in self.CASES:
            s = g.parse_stem(leg)
            self.assertEqual((s["ent2"], s["base2"], s["k2"], s["sd2"], s["isprot"]),
                             (ent, base, k, sd, prot), leg)

    def test_three_segment_prop_is_parsed_as_line(self):
        # Known defect D1, kept for parity with shadow892 (stem 26DEC30NYKUTA|NYKKTOWNS|KXNBA2D|yes, rung 32).
        s = g.parse_stem("KXNBA2DPROT-26DEC30NYKUTA-NYKKTOWNS32:yes")
        self.assertEqual((s["ent2"], s["base2"], s["k2"], s["isprot"]), ("NYKKTOWNS", "KXNBA2D", 32, True))


def _row(ticket, d, leg, game, ph, T, a):
    return {"ticket": ticket, "d": d, "leg": leg, "game": game, "ph": ph, "T": T, "a": a}


class AsofWaveTag(unittest.TestCase):
    # Real a892 rows: all 13 rows of 2026-12-24 (one wave, 5 tickets) and the
    # 9 rows of 2026-12-19 in waves 0 and 1 (wave 2 is left out; no as-of
    # field of an earlier wave depends on it).
    ROWS = [
        _row("S2026CCOZWIWWFPILRZDA", "2026-12-19", "KXNFLSPREAD-26DEC19CHIBUF-BUF3:yes", "26DEC19CHIBUF", "P_120p", 1797487858, None),
        _row("S2026CCOZWIWWFPILRZDA", "2026-12-19", "KXNFLSPREAD-26DEC19SEAPHI-SEA10:yes", "26DEC19SEAPHI", "P_120p", 1797487858, None),
        _row("S2026JGHETRHA5RMIM6Z5", "2026-12-19", "KXNFLTD-26DEC19CHIBUF-BUFJALLEN17-1:yes", "26DEC19CHIBUF", "P_120p", 1797532875, None),
        _row("S2026R6USYTZ5WEUIDCCN", "2026-12-19", "KXNFLTD-26DEC19CHIBUF-BUFJALLEN17-1:yes", "26DEC19CHIBUF", "P_120p", 1797532694, 0.63),
        _row("S2026JGHETRHA5RMIM6Z5", "2026-12-19", "KXNFLTD-26DEC19CHIBUF-BUFJCOOK4-1:yes", "26DEC19CHIBUF", "P_120p", 1797532875, None),
        _row("S2026R6USYTZ5WEUIDCCN", "2026-12-19", "KXNFLTD-26DEC19CHIBUF-BUFJCOOK4-1:yes", "26DEC19CHIBUF", "P_120p", 1797532694, 0.68),
        _row("S2026JGHETRHA5RMIM6Z5", "2026-12-19", "KXNFLTD-26DEC19CHIBUF-CHIDSWIFT4-1:yes", "26DEC19CHIBUF", "P_120p", 1797532875, None),
        _row("S2026JGHETRHA5RMIM6Z5", "2026-12-19", "KXNFLTD-26DEC19SEAPHI-SEAJSMITHNJIGBA11-1:yes", "26DEC19SEAPHI", "P_120p", 1797532875, None),
        _row("S2026R6USYTZ5WEUIDCCN", "2026-12-19", "KXNFLTD-26DEC19SEAPHI-SEAJSMITHNJIGBA11-1:yes", "26DEC19SEAPHI", "P_120p", 1797532694, 0.55),
        _row("S20263ZNGKPAICKLV2Q2J", "2026-12-24", "KXNFLRECYDS-26DEC24HOUPHI-HOUWMARKS4-30:no", "26DEC24HOUPHI", "P_120p", 1797998919, 0.81),
        _row("S2026CEWLOYSL6N2ZWS5G", "2026-12-24", "KXNFLRECYDS-26DEC24HOUPHI-HOUWMARKS4-30:no", "26DEC24HOUPHI", "P_120p", 1797998140, 0.81),
        _row("S2026IDQ4IXCDZN4UBIQL", "2026-12-24", "KXNFLRECYDS-26DEC24HOUPHI-HOUWMARKS4-30:no", "26DEC24HOUPHI", "P_120p", 1797998774, None),
        _row("S2026CEWLOYSL6N2ZWS5G", "2026-12-24", "KXNFLRECYDS-26DEC24HOUPHI-HOUXHUTCHINSON19-50:no", "26DEC24HOUPHI", "P_120p", 1797998140, 0.81),
        _row("S2026I2ZA5LLNGP6IZMJ4", "2026-12-24", "KXNFLRECYDS-26DEC24HOUPHI-HOUXHUTCHINSON19-50:no", "26DEC24HOUPHI", "P_120p", 1797998905, 0.81),
        _row("S20263ZNGKPAICKLV2Q2J", "2026-12-24", "KXNFLRECYDSPROT-26DEC24HOUPHI-HOUDSCHULTZ86-10:yes", "26DEC24HOUPHI", "P_120p", 1797998919, 0.8),
        _row("S2026CEWLOYSL6N2ZWS5G", "2026-12-24", "KXNFLRECYDSPROT-26DEC24HOUPHI-HOUDSCHULTZ86-10:yes", "26DEC24HOUPHI", "P_120p", 1797998140, 0.8),
        _row("S2026CEWLOYSL6N2ZWS5G", "2026-12-24", "KXNFLRECYDSPROT-26DEC24HOUPHI-HOUMHARRISON18-10:yes", "26DEC24HOUPHI", "P_120p", 1797998140, 0.83),
        _row("S2026CAK5AXUOGIK4DEGC", "2026-12-24", "KXNFLSPREAD-26DEC24HOUPHI-PHI3:no", "26DEC24HOUPHI", "P_120p", 1797998042, 0.8),
        _row("S2026I2ZA5LLNGP6IZMJ4", "2026-12-24", "KXNFLSPREAD-26DEC24HOUPHI-PHI3:no", "26DEC24HOUPHI", "P_120p", 1797998905, 0.8),
        _row("S2026CEWLOYSL6N2ZWS5G", "2026-12-24", "KXNFLTOTAL-26DEC24HOUPHI-27:yes", "26DEC24HOUPHI", "P_120p", 1797998140, 0.81),
        _row("S2026I2ZA5LLNGP6IZMJ4", "2026-12-24", "KXNFLTOTAL-26DEC24HOUPHI-27:yes", "26DEC24HOUPHI", "P_120p", 1797998905, 0.81),
        _row("S2026IDQ4IXCDZN4UBIQL", "2026-12-24", "KXNFLTOTAL-26DEC24HOUPHI-27:yes", "26DEC24HOUPHI", "P_120p", 1797998774, None),
    ]

    # (ticket prefix, leg) -> (w, nw, nc, sw, sc, sprev, r1w, r1c, r2w, r2c, reent, fpg, a0)
    EXPECT = {
        ("S2026CCOZ", "KXNFLSPREAD-26DEC19CHIBUF-BUF3:yes"): (0, 1, 1, 1, 1, 0, False, False, False, False, False, "PRE", None),
        ("S2026CCOZ", "KXNFLSPREAD-26DEC19SEAPHI-SEA10:yes"): (0, 1, 1, 1, 1, 0, False, False, False, False, False, "PRE", None),
        ("S2026JGHE", "KXNFLTD-26DEC19CHIBUF-BUFJALLEN17-1:yes"): (1, 2, 3, 2, 2, 0, False, False, True, True, False, "PRE", None),
        ("S2026R6US", "KXNFLTD-26DEC19CHIBUF-BUFJALLEN17-1:yes"): (1, 2, 3, 2, 2, 0, False, False, True, True, False, "PRE", None),
        ("S2026JGHE", "KXNFLTD-26DEC19CHIBUF-BUFJCOOK4-1:yes"): (1, 2, 3, 2, 2, 0, False, False, True, True, False, "PRE", None),
        ("S2026JGHE", "KXNFLTD-26DEC19CHIBUF-CHIDSWIFT4-1:yes"): (1, 2, 3, 1, 1, 0, False, False, False, False, False, "PRE", None),
        ("S2026R6US", "KXNFLTD-26DEC19SEAPHI-SEAJSMITHNJIGBA11-1:yes"): (1, 2, 3, 2, 2, 0, False, False, True, True, False, "PRE", None),
        ("S20263ZNG", "KXNFLRECYDS-26DEC24HOUPHI-HOUWMARKS4-30:no"): (0, 5, 5, 3, 3, 0, False, False, True, True, False, "PRE", None),
        ("S2026CEWL", "KXNFLRECYDS-26DEC24HOUPHI-HOUXHUTCHINSON19-50:no"): (0, 5, 5, 2, 2, 0, False, False, False, False, False, "PRE", None),
        ("S20263ZNG", "KXNFLRECYDSPROT-26DEC24HOUPHI-HOUDSCHULTZ86-10:yes"): (0, 5, 5, 2, 2, 0, False, False, False, False, False, "PRE", None),
        ("S2026CEWL", "KXNFLRECYDSPROT-26DEC24HOUPHI-HOUMHARRISON18-10:yes"): (0, 5, 5, 1, 1, 0, False, False, False, False, False, "PRE", None),
        ("S2026CAK5", "KXNFLSPREAD-26DEC24HOUPHI-PHI3:no"): (0, 5, 5, 2, 2, 0, False, False, False, False, False, "PRE", None),
        ("S2026IDQ4", "KXNFLTOTAL-26DEC24HOUPHI-27:yes"): (0, 5, 5, 3, 3, 0, False, False, True, True, False, "PRE", None),
    }
    FIELDS = ("w", "nw", "nc", "sw", "sc", "sprev", "r1w", "r1c", "r2w", "r2c", "reent", "fpg", "a0")

    def setUp(self):
        self.out = g.asof_wave_tag(self.ROWS)

    def test_row_count(self):
        self.assertEqual(len(self.out), 22)

    def test_real_rows(self):
        idx = {(r["ticket"][:9], r["leg"]): r for r in self.out}
        for key, exp in self.EXPECT.items():
            got = tuple(idx[key][f] for f in self.FIELDS)
            self.assertEqual(got, exp, key)

    def test_stem_and_strike(self):
        r = [x for x in self.out if x["leg"].startswith("KXNFLRECYDSPROT-26DEC24HOUPHI-HOUDSCHULTZ86")][0]
        self.assertEqual(r["stem"], "2026-12-24|26DEC24HOUPHI|HOUDSCHULTZ86|KXNFLRECYDS|yes")
        self.assertEqual((r["k"], r["sd"], r["isprot"], r["pg"]), (10, "yes", True, "PRE"))

    def test_synthetic_reentry_and_tighter_rung(self):
        # Synthetic (not from data): wave 0 buys NO 30, wave 1 (2 h later, in play) buys NO 25.
        rows = [
            _row("A", "2026-12-24", "KXNBAPTS-26DEC24AAABBB-AAAPLAYER1-30:no", "26DEC24AAABBB", "P_120p", 1000, 0.90),
            _row("B", "2026-12-24", "KXNBAPTS-26DEC24AAABBB-AAAPLAYER1-25:no", "26DEC24AAABBB", "L_0_20", 9000, 0.80),
            _row("C", "2026-12-24", "KXNBAPTS-26DEC24AAABBB-AAAPLAYER1-30:no", "26DEC24AAABBB", "L_0_20", 9001, 0.85),
        ]
        out = {r["ticket"]: r for r in g.asof_wave_tag(rows)}
        self.assertEqual((out["A"]["w"], out["A"]["reent"], out["A"]["r1c"]), (0, False, False))
        self.assertEqual((out["B"]["w"], out["B"]["reent"], out["B"]["fpg"], out["B"]["pg"]), (1, True, "PRE", "LIVE"))
        self.assertTrue(out["B"]["r1c"])     # NO 30 (safer) was already held
        self.assertFalse(out["A"]["r1d"])    # 30 is the safest NO rung
        self.assertEqual(out["C"]["a0"], 0.90)
        self.assertIsNone(out["B"]["a0"])    # different rung: no same-leg prior


def _leg(t, k, sp, gk, pk, a, b, m, w, inj, st, ph, shp, sam, ifa):
    return {"t": t, "k": k, "sp": sp, "gk": gk, "pk": pk, "a": a, "b": b, "m": m, "w": w,
            "inj": inj, "st": st, "ph": ph, "shp": shp, "sam": sam, "ifa": ifa}


class GatePool(unittest.TestCase):
    # 14 real legs of the 2026-12-29T23:53 pool (T 1798617212), prices only.
    IFA = "2026-12-29T08:22:30.369283+00:00"
    BUILD = {"T": 1798617212, "gen": "2026-12-29T23:53", "L": [
        _leg("KXNBASPREAD-26DEC30NOPDET-DET36:no", "spread", "NBA", "26DEC30NOPDET", None, 0.98, 0.97, 0.975, 0.010000000000000009, "null", 1798675800, "pregame", True, 0.0, None),
        _leg("KXNBASPREAD-26DEC30NYKUTA-UTA22:no", "spread", "NBA", "26DEC30NYKUTA", None, 0.98, 0.97, 0.975, 0.010000000000000009, "null", 1798683000, "pregame", True, 0.0, None),
        _leg("KXNBASPREAD-26DEC30NOPDET-NOP17:no", "spread", "NBA", "26DEC30NOPDET", None, 0.98, 0.97, 0.975, 0.010000000000000009, "null", 1798675800, "pregame", True, 0.0, None),
        _leg("KXNCAAMBSPREAD-26DEC29AKRMASS-AKR29:no", "spread", "NCAAB", "26DEC29AKRMASS", None, 0.98, 0.93, 0.9550000000000001, 0.04999999999999993, "null", 1798671600, "live", False, None, None),
        _leg("KXNBASPREAD-26DEC30NYKUTA-NYK31:no", "spread", "NBA", "26DEC30NYKUTA", None, 0.97, 0.96, 0.965, 0.010000000000000009, "null", 1798683000, "pregame", True, 0.0, None),
        _leg("KXNBATEAMTOTAL-26DEC30NOPDET-DET135:no", "team_total", "NBA", "26DEC30NOPDET", None, 0.98, 0.95, 0.965, 0.030000000000000027, "null", 1798675800, "pregame", True, 0.0, None),
        _leg("KXNBATEAMTOTAL-26DEC30NOPDET-NOP87:yes", "team_total", "NBA", "26DEC30NOPDET", None, 0.97, 0.95, 0.96, 0.020000000000000018, "null", 1798675800, "pregame", True, 0.0, None),
        _leg("KXNBA3PTPROT-26DEC30NOPDET-DETDROBINSON55-1:yes", "prot_prop", "NBA", "26DEC30NOPDET", "DETDROBINSON55", 0.96, 0.93, 0.9450000000000001, 0.029999999999999916, "Not listed", 1798675800, "pregame", False, None, IFA),
        _leg("KXNBAREBPROT-26DEC30NYKUTA-NYKOANUNOBY8-2:yes", "prot_prop", "NBA", "26DEC30NYKUTA", "NYKOANUNOBY8", 0.96, 0.93, 0.9450000000000001, 0.029999999999999916, "Not listed", 1798683000, "pregame", False, None, IFA),
        _leg("KXNBAASTPROT-26DEC30NYKUTA-NYKJHART3-2:yes", "prot_prop", "NBA", "26DEC30NYKUTA", "NYKJHART3", 0.97, 0.93, 0.95, 0.039999999999999925, "Not listed", 1798683000, "pregame", False, None, IFA),
        _leg("KXNBATEAMTOTAL-26DEC30NYKUTA-NYK135:no", "team_total", "NBA", "26DEC30NYKUTA", None, 0.95, 0.94, 0.945, 0.010000000000000009, "null", 1798683000, "pregame", True, 0.0, None),
        _leg("KXNBATEAMTOTAL-26DEC30NYKUTA-UTA93:yes", "team_total", "NBA", "26DEC30NYKUTA", None, 0.95, 0.93, 0.94, 0.019999999999999907, "null", 1798683000, "pregame", True, 0.0, None),
        _leg("KXNCAAMBSPREAD-26DEC29AKRMASS-MASS12:no", "spread", "NCAAB", "26DEC29AKRMASS", None, 0.91, 0.86, 0.885, 0.050000000000000044, "null", 1798671600, "live", False, None, None),
        _leg("KXNCAAMBTOTAL-26DEC29AKRMASS-166:no", "game_total", "NCAAB", "26DEC29AKRMASS", None, 0.84, 0.76, 0.8, 0.07999999999999996, "null", 1798671600, "live", False, None, None),
    ]}

    # t -> (stem, cls, rung, lead_min, band, kap, w, inj_age_min, reasons, verdict, anchor_rank)
    EXPECT = {
        "KXNBASPREAD-26DEC30NOPDET-DET36:no": ("26DEC30NOPDET|DET|KXNBASPREAD|no", "spread_no", 36, 976, 48, 0.798, 0.01, None, ["OUT_OF_BAND"], "BLOCK", None),
        "KXNBASPREAD-26DEC30NYKUTA-NYK31:no": ("26DEC30NYKUTA|NYK|KXNBASPREAD|no", "spread_no", 31, 1096, 48, 0.855, 0.01, None, [], "ELIGIBLE", None),
        "KXNBATEAMTOTAL-26DEC30NOPDET-DET135:no": ("26DEC30NOPDET|DET|KXNBATEAMTOTAL|no", "team_total_no", 135, 976, 48, 0.567, 0.03, None, [], "ELIGIBLE", None),
        "KXNBATEAMTOTAL-26DEC30NOPDET-NOP87:yes": ("26DEC30NOPDET|NOP|KXNBATEAMTOTAL|yes", "team_total_yes", 87, 976, 48, 0.746, 0.02, None, [], "ELIGIBLE", None),
        "KXNBATEAMTOTAL-26DEC30NYKUTA-NYK135:no": ("26DEC30NYKUTA|NYK|KXNBATEAMTOTAL|no", "team_total_no", 135, 1096, 47, 0.907, 0.01, None, [], "ELIGIBLE", None),
        "KXNBATEAMTOTAL-26DEC30NYKUTA-UTA93:yes": ("26DEC30NYKUTA|UTA|KXNBATEAMTOTAL|yes", "team_total_yes", 93, 1096, 47, 0.829, 0.02, None, [], "ELIGIBLE", None),
        "KXNBA3PTPROT-26DEC30NOPDET-DETDROBINSON55-1:yes": ("26DEC30NOPDET|DETDROBINSON55|KXNBA3PT|yes", "PROT_YES", 1, 976, 47, 0.722, 0.03, 1411, ["INJ_FETCH_AT_SUBMIT"], "ELIGIBLE_PENDING_SUBMIT_CHECKS", 1),
        "KXNBAREBPROT-26DEC30NYKUTA-NYKOANUNOBY8-2:yes": ("26DEC30NYKUTA|NYKOANUNOBY8|KXNBAREB|yes", "PROT_YES", 2, 1096, 47, 0.722, 0.03, 1411, ["INJ_FETCH_AT_SUBMIT"], "ELIGIBLE_PENDING_SUBMIT_CHECKS", 2),
        "KXNBAASTPROT-26DEC30NYKUTA-NYKJHART3-2:yes": ("26DEC30NYKUTA|NYKJHART3|KXNBAAST|yes", "PROT_YES", 2, 1096, 47, 0.594, 0.04, 1411, ["INJ_FETCH_AT_SUBMIT"], "ELIGIBLE_PENDING_SUBMIT_CHECKS", 3),
        "KXNCAAMBSPREAD-26DEC29AKRMASS-AKR29:no": ("26DEC29AKRMASS|AKR|KXNCAAMBSPREAD|no", "spread_no", 29, 906, 47, 0.439, 0.05, None, ["BLOCK_NCAAB", "BLOCK_INPLAY", "SHARP_NOT_EVALUATED"], "BLOCK", None),
        "KXNCAAMBSPREAD-26DEC29AKRMASS-MASS12:no": ("26DEC29AKRMASS|MASS|KXNCAAMBSPREAD|no", "spread_no", 12, 906, 44, 0.772, 0.05, None, ["BLOCK_NCAAB", "BLOCK_INPLAY", "OUT_OF_BAND", "SHARP_NOT_EVALUATED"], "BLOCK", None),
        "KXNCAAMBTOTAL-26DEC29AKRMASS-166:no": ("26DEC29AKRMASS|GAME|KXNCAAMBTOTAL|no", "game_total_no", 166, 906, 40, 0.781, 0.08, None, ["BLOCK_NCAAB", "BLOCK_INPLAY", "OUT_OF_BAND", "SHARP_NOT_EVALUATED"], "BLOCK", None),
    }
    FIELDS = ("stem", "cls", "rung", "lead_min", "band", "kap", "w", "inj_age_min", "reasons", "verdict", "anchor_rank")

    def setUp(self):
        self.rows = {r["t"]: r for r in g.gate_pool(self.BUILD)}

    def test_real_rows(self):
        for t, exp in self.EXPECT.items():
            got = tuple(self.rows[t][f] for f in self.FIELDS)
            self.assertEqual(got, exp, t)

    def test_schema_and_ledger_defaults(self):
        for r in self.rows.values():
            self.assertEqual(r["schema"], "cla892.stem_live_leg.v1")
            self.assertEqual(r["stem_tickets_prior"], 0)
            self.assertIsNone(r["kill_share_if_added"])

    def test_prot_under_96_blocks(self):
        # Real shadow row: KXNBAREBPROT-...-NYKKTOWNS32-8:yes, band 45, kap 0.835 => ask 0.92 / bid 0.89 class.
        b = {"T": 1798617212, "gen": "x", "L": [
            _leg("KXNBAREBPROT-26DEC30NYKUTA-NYKKTOWNS32-8:yes", "prot_prop", "NBA", "26DEC30NYKUTA", "NYKKTOWNS32",
                 0.92, 0.89, 0.905, 0.03, "Not listed", 1798683000, "pregame", False, None, self.IFA)]}
        r = g.gate_pool(b)[0]
        self.assertEqual(r["verdict"], "BLOCK")
        self.assertIn("BLOCK_PROT_LT96", r["reasons"])
        self.assertIsNone(r["anchor_rank"])

    def test_active_status_blocks_known_defect(self):
        # Defect D3: "Active" is not in the pass list, so a healthy status blocks.
        b = {"T": 1798617212, "gen": "x", "L": [
            _leg("KXNBAREBPROT-26DEC30NYKUTA-NYKOANUNOBY8-2:yes", "prot_prop", "NBA", "26DEC30NYKUTA", "NYKOANUNOBY8",
                 0.96, 0.93, 0.945, 0.03, "Active", 1798683000, "pregame", False, None, self.IFA)]}
        self.assertIn("BLOCK_INJ_LISTED", g.gate_pool(b)[0]["reasons"])


if __name__ == "__main__":
    unittest.main()

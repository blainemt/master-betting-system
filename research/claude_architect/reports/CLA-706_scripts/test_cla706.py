"""Unit tests for cla706_marginal_add (and reproductions of CLA-670 G670 defects).  Run: python3 test_cla706.py"""
import importlib.util
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla706_marginal_add as M  # noqa: E402

G670_PATH = os.path.join(HERE, "..", "CLA-670_scripts", "cla670_gate.py")


def load_g670():
    spec = importlib.util.spec_from_file_location("cla670_gate", G670_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


C670 = M.PriceCurve.cla670()
T0 = 1_800_000_000


def leg(**kw):
    base = dict(ticker="KXNBATOTAL-26DEC30AAABBB-240", side="no", ask=0.92, bid=0.90, quote_age_s=30,
                tip_epoch=T0 + 3 * 3600, book_p_open=0.92, book_p_now=0.92, book_age_s=60, kalshi_mid_open=0.91)
    base.update(kw)
    return M.Leg(**base)


def ctx(**kw):
    base = dict(A_base=0.02, stake=2.50, curve=C670)
    base.update(kw)
    return M.Ctx(**base)


class TestCurve(unittest.TestCase):
    def test_cla670_need_values(self):
        self.assertAlmostEqual(M.need_curve(0.90, 1 / 30, C670), 0.910, delta=0.003)
        self.assertAlmostEqual(M.need_curve(0.90, 1 / 1000, C670), 0.920, delta=0.003)

    def test_fit_recovers_power_law(self):
        fills = []
        for i in range(200):
            post = math.exp(0.5 + 7.0 * i / 199)
            A = 1 / post
            fills.append((A, A * post ** 0.2))
        cur = M.PriceCurve.fit(fills)
        for post in (20, 100, 500):
            self.assertAlmostEqual(cur.ln_r(1 / post), 0.2 * math.log(post), delta=0.02)
        self.assertAlmostEqual(cur.tail_slope, 0.2, delta=0.01)

    def test_need_is_level_invariant(self):
        fills = [(1 / p, (1 / p) * p ** 0.2) for p in (5, 12, 20, 40, 60, 150, 200, 400, 800, 1500) for _ in range(9)]
        a = M.PriceCurve.fit(fills)
        # multiply every paid price by 1.3 except near 1x: a level shift in ln r away from the origin
        b = M.PriceCurve(a.knots and [(x, y + 0.26) for x, y in a.knots], a.tail_slope)
        for base in (1 / 50, 1 / 300):
            # need depends on differences of ln r between base and base*ask, so a constant shift cancels
            if math.log(1 / (base * 0.9)) > a.knots[0][0] and math.log(1 / base) > a.knots[0][0]:
                self.assertAlmostEqual(M.need_curve(0.9, base, a), M.need_curve(0.9, base, b), places=9)

    def test_monotone_pav_and_sparse_merge(self):
        fills = [(1 / 5, 1 / 5 * 1.3)] * 10 + [(1 / 50, 1 / 50 * 1.1)] * 10 + [(1 / 500, 1 / 500 * 2.0)] * 3
        cur = M.PriceCurve.fit(fills, min_n=8)
        ys = [y for _, y in cur.knots]
        self.assertEqual(ys, sorted(ys))
        self.assertLessEqual(len(cur.knots), 2)

    def test_fallback_when_few_fills(self):
        self.assertEqual(M.PriceCurve.fit([(0.01, 0.012)] * 3).knots, C670.knots)


class TestClassify(unittest.TestCase):
    def test_classes(self):
        cases = {
            ("KXNBAPTSPROT-26DEC26DETCHI-CHINPOWELL24-10", "yes"): ("nba", "PROT_YES"),
            ("KXNBAPTS-26DEC26CHAATL-CHABMILLER24-30", "no"): ("nba", "PLAYER_NO"),
            ("KXNBAPTS-26DEC26CHAATL-CHABMILLER24-30", "yes"): ("nba", "UNPROT_YES_PROP"),
            ("KXNBATOTAL-26DEC26NOPBKN-255", "no"): ("nba", "TAIL_NO"),
            ("KXNHLTOTAL-26DEC26PITCAR-10", "no"): ("nhl", "TAIL_NO"),
            ("KXNFLRECPROT-26DEC26WASMIN-MINTHOCKENSON87-2", "yes"): ("nfl", "PROT_YES"),
            ("KXNCAAFGAME-26DEC26ILLUNC-UNC", "yes"): ("ncaaf", "TEAM_YES"),
            ("KXNCAAMBTOTAL-26DEC21AAABBB-150", "no"): ("ncaab", "TAIL_NO"),
            ("KXMLBTOTAL-26APR01AAABBB-9", "no"): ("mlb", "TAIL_NO"),
            ("KXEPLSPREAD-26DEC26COVXXX-COV2", "no"): (None, "TAIL_NO"),
        }
        for (t, s), (sp, cls) in cases.items():
            c = M.classify(t, s)
            self.assertEqual((c["sport"], c["cls"]), (sp, cls), t)


class TestDecide(unittest.TestCase):
    def act(self, L, C=None, t=T0):
        r = M.decide(L, C or ctx(), t)
        self.assertEqual(M.validate_row(r), [], r)
        return r

    def test_blocks(self):
        self.assertIn("NCAAB_LIVE_EXCLUDED", self.act(leg(ticker="KXNCAAMBTOTAL-26DEC21AAABBB-150"))["tags"])
        self.assertIn("SPORT_NOT_CORE6", self.act(leg(ticker="KXEPLSPREAD-26DEC26COVXXX-COV2"))["tags"])
        self.assertIn("YES_PROP_NOT_PROT", self.act(leg(ticker="KXNBAPTS-26DEC30AAABBB-AAPLAYER1-10", side="yes"))["tags"])
        self.assertIn("PROT_UNDER_96", self.act(leg(ticker="KXNBAPTSPROT-26DEC30AAABBB-AAPLAYER1-10", side="yes", ask=0.95, bid=0.94))["tags"])
        self.assertIn("PLAYER_NO_CEILING", self.act(leg(ticker="KXNBAPTS-26DEC30AAABBB-AAPLAYER1-30", side="no"))["tags"])
        self.assertIn("PROTECTED_PICKS_OFF", self.act(leg(), ctx(protected_picks_on=False))["tags"])
        self.assertIn("SWITCH_PLAYER", self.act(leg(safer_rung_capped=True))["tags"])
        self.assertIn("LIVE_NOT_REQUESTED", self.act(leg(tip_epoch=T0 - 60))["tags"])
        self.assertIn("NO_TIP_CLOCK", self.act(leg(tip_epoch=None))["tags"])
        for L in (leg(ticker="KXNCAAMBTOTAL-26DEC21AAABBB-150"), leg(safer_rung_capped=True)):
            self.assertEqual(self.act(L)["action"], "BLOCK")

    def test_prot_96_passes(self):
        r = self.act(leg(ticker="KXNBAPTSPROT-26DEC30AAABBB-AAPLAYER1-10", side="yes", ask=0.96, bid=0.95,
                         injury_edition_age_s=100))
        self.assertNotEqual(r["action"], "BLOCK")

    def test_width_exact_cents(self):
        self.assertNotIn("STALE_OR_WIDE", self.act(leg(ask=0.93, bid=0.88))["tags"])     # exactly 5c
        self.assertEqual(self.act(leg(ask=0.93, bid=0.87))["action"], "REQUOTE")       # 6c

    def test_freshness(self):
        self.assertEqual(self.act(leg(quote_age_s=301))["action"], "REQUOTE")
        self.assertEqual(self.act(leg(quote_age_s=None))["action"], "REQUOTE")
        self.assertEqual(self.act(leg(book_age_s=601))["action"], "REQUOTE")
        self.assertIn("OWN_NEWS", self.act(leg(own_status_changed_after_quote=True))["tags"])
        prop = dict(ticker="KXNBAPTSPROT-26DEC30AAABBB-AAPLAYER1-10", side="yes", ask=0.97, bid=0.96, tip_epoch=T0 + 60 * 60)
        self.assertIn("INJURY_EDITION_STALE", self.act(leg(**prop, injury_edition_age_s=1200))["tags"])
        self.assertNotIn("INJURY_EDITION_STALE", self.act(leg(**prop, injury_edition_age_s=300))["tags"])

    def test_adv_requote_and_not_evaluated(self):
        r = self.act(leg(ask=0.92, bid=0.90, book_p_open=0.90, book_p_now=0.87))     # moved -3c, 5c under ask
        self.assertEqual((r["action"], r["adv"]), ("REQUOTE", True))
        r = self.act(leg(book_p_open=None))
        self.assertIn("STEAM_NOT_EVALUATED", r["tags"])
        self.assertEqual(r["steam_eval"], "NOT_EVALUATED")

    def test_price_actions_and_shadows(self):
        r = self.act(leg(ask=0.99, bid=0.98, book_p_open=None, book_p_now=None))
        self.assertIn(r["action"], ("ADD", "ADD_COSTED"))
        r = self.act(leg(ask=0.83, bid=0.81, book_p_open=None, book_p_now=None))
        self.assertIn("U85", r["tags"])
        self.assertAlmostEqual(r["p_hat_u85"], 0.79)
        self.assertLessEqual(r["need_lo"], r["need_hi"] + 1e-12)
        r = self.act(leg(ask=0.70, bid=0.60, book_p_open=None, book_p_now=None))
        self.assertEqual(r["action"], "REQUOTE")                                       # 10c wide
        r = self.act(leg(ask=0.70, bid=0.66, book_p_open=None, book_p_now=None), ctx(A_base=0.001))
        self.assertEqual(r["action"], "REJECT_COST")

    def test_live_haircut_when_requested(self):
        r = self.act(leg(tip_epoch=T0 - 600, book_p_open=None, book_p_now=None), ctx(live_requested=True))
        self.assertEqual(r["phase"], "LIVE")
        self.assertAlmostEqual(r["p_hat"], r["mid"] - 0.04)

    def test_same_game_shadow(self):
        r = self.act(leg(game="26DEC30AAABBB", book_p_open=None, book_p_now=None), ctx(base_games=frozenset({"26DEC30AAABBB"})))
        self.assertIn("SAME_GAME_ADD", r["tags"])
        self.assertAlmostEqual(r["need_sg"], r["need_curve"] + 0.06)


class TestBestQuote(unittest.TestCase):
    def test_pick_and_flags(self):
        A = 0.01
        q = [M.Quote("m1", 0.0150), M.Quote("m2", 0.0130), M.Quote("m3", 0.0200)]
        r = M.select_best_quote(q, A, C670)
        self.assertEqual((r["best_maker"], r["action"]), ("m2", "TAKE_BEST"))
        self.assertIn("BEST_GAP", r["tags"])
        r = M.select_best_quote([M.Quote("m1", 0.05)], A, C670)
        self.assertEqual(r["action"], "TAKE_BEST")
        self.assertIn("QUOTE_POOR", r["tags"])
        self.assertGreater(r["payout_shortfall_vs_curve_pct"], 30)
        self.assertIn("SINGLE_MAKER", r["tags"])
        self.assertEqual(M.select_best_quote([], A, C670)["action"], "NO_QUOTE")


class TestPartition(unittest.TestCase):
    def legs(self, n=10):
        return [M.LegQ(f"T{i:02d}", 0.90, 0.91, game=f"G{i // 2}") for i in range(n)]

    def test_ticker_cuts(self):
        parts = M.partition(self.legs(10), 3, "ticker")
        self.assertEqual([len(p) for p in parts], [3, 4, 3])
        self.assertEqual(sum(len(p) for p in parts), 10)

    def test_game_kept_together(self):
        for p in M.partition(self.legs(12), 3, "game"):
            games = {l.game for l in p}
            for g in games:
                self.assertEqual(sum(1 for l in p if l.game == g), 2)

    def test_split_beats_one_under_convex_curve(self):
        L = self.legs(30)
        e1 = M.ev_per_dollar([L], C670)
        e2 = M.ev_per_dollar(M.partition(L, 2), C670)
        self.assertGreater(e2, e1)
        self.assertGreater(M.p_any_win(M.partition(L, 2)), M.p_any_win([L]))

    def test_empty_part_refused(self):
        with self.assertRaises(ValueError):
            M.ev_per_dollar([[], self.legs(3)], C670)

    def test_report_rows(self):
        rows = M.partition_report(self.legs(12), C670, 5.0)
        self.assertEqual(rows[0]["K"], 1)
        self.assertTrue(all(r["stake_each"] * r["K"] <= 5.0 + 0.01 for r in rows))


class TestDabble(unittest.TestCase):
    def test_exactly_16_or_abstain(self):
        c = [{"ticker": f"T{i}", "p_hat": 0.9 + i / 1000, "action": "ADD"} for i in range(20)]
        r = M.dabble_pick(c)
        self.assertEqual((r["action"], len(r["legs"])), ("SLIP_16", 16))
        self.assertEqual(r["legs"][0], "T19")
        self.assertEqual(M.dabble_pick(c[:15])["action"], "ABSTAIN")
        dup = c[:15] + [dict(c[0])]
        self.assertEqual(M.dabble_pick(dup)["action"], "ABSTAIN")
        blocked = c[:15] + [{"ticker": "X", "p_hat": 0.99, "action": "BLOCK"}]
        self.assertEqual(M.dabble_pick(blocked)["action"], "ABSTAIN")


class TestTicketRow(unittest.TestCase):
    def test_ticket_row(self):
        L = [M.LegQ(f"T{i:02d}", 0.92, 0.93, game=f"G{i // 3}") for i in range(24)]
        r = M.ticket_row("D30_TEST", L, 5.0, C670, quotes=[M.Quote("m", math.prod(l.ask for l in L) * 1.1)])
        self.assertEqual(r["schema"], M.TICKET_SCHEMA)
        self.assertEqual(r["quote_check"]["action"], "TAKE_BEST")
        r = M.ticket_row("D30_TEST", L, 5.0, C670, quotes=[M.Quote("m", math.prod(l.ask for l in L) * 1.6)])
        self.assertIn("QUOTE_POOR", r["quote_check"]["tags"])   # 5.7x ticket at 1.6x markup
        self.assertAlmostEqual(r["same_game_share"], 1.0)


class TestG670Defects(unittest.TestCase):
    """Each test passes when the CLA-670 prototype shows the defect documented in the CLA-706 report."""

    @classmethod
    def setUpClass(cls):
        cls.G = load_g670()

    def base(self, **kw):
        d = dict(ticker="KXNBATOTAL-26DEC30AAABBB-240", side="no", sport="nba", cls="TAIL_NO", ask=0.93, bid=0.88,
                 quote_age_s=40, phase="PRE", minutes_to_tip=200)
        d.update(kw)
        return self.G.Leg(**d)

    def test_d1_float_width(self):
        r = self.G.decide(self.base(), self.G.Ctx(A_base=0.01, stake=2.5), 0)
        self.assertEqual(r["action"], "REQUOTE")            # exactly 5c treated as wide

    def test_d2_prot_class_bypass(self):
        L = self.base(ticker="KXNBAPTSPROT-26DEC30AAABBB-AAP1-10", side="yes", cls="PROT_PROP", ask=0.93, bid=0.92,
                      is_yes_player_prop=True, is_prot_series=True)
        r = self.G.decide(L, self.G.Ctx(A_base=0.01, stake=2.5), 0)
        self.assertNotEqual(r["action"], "BLOCK")            # *PROT YES at 93c not blocked when cls label differs

    def test_d3_caller_flags_trusted(self):
        L = self.base(ticker="KXNBAPTS-26DEC30AAABBB-AAP1-10", side="yes", cls="TEAM_YES", ask=0.93, bid=0.92)
        r = self.G.decide(L, self.G.Ctx(A_base=0.01, stake=2.5), 0)
        self.assertNotEqual(r["action"], "BLOCK")            # unprotected YES prop passes when flag not set

    def test_d4_steam_silent_when_open_missing(self):
        L = self.base(bid=0.92, book_p_now=0.85, book_age_s=60)
        r = self.G.decide(L, self.G.Ctx(A_base=0.01, stake=2.5), 0)
        self.assertFalse(any("NOT_EVAL" in t for t in r["tags"]))

    def test_d5_empty_half_counts_as_ev_one(self):
        ev = self.G.split_ev_per_dollar([("A", 0.5, 0.9)])
        self.assertGreater(ev, 0.5)                          # 0.5*(1 + 0.5/(0.9 r)) instead of an error

    def test_d6_phase_not_recomputed(self):
        L = self.base(bid=0.92, phase="PRE", minutes_to_tip=-30)
        r = self.G.decide(L, self.G.Ctx(A_base=0.01, stake=2.5), 0)
        self.assertNotIn("LIVE_NOT_REQUESTED", r["tags"])    # caller phase trusted although tip has passed

    def test_d7_no_quote_selection(self):
        self.assertFalse(hasattr(self.G, "select_best_quote"))


if __name__ == "__main__":
    unittest.main(verbosity=1)

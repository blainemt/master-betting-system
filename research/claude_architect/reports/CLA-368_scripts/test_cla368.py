"""Tests for the CLA-368 library. Run: python3 -m unittest test_cla368 -v

Synthetic fixtures for the logic; two tests read the real export (hash, and a sampler-versus-
closed-form check on real dates).
"""
import collections
import itertools
import math
import unittest

import numpy as np

import cla368_lib as L


def leg(game, ask, hit, bid=None, date="2026-10-05", ticker=None, fam="Total", lt="game_total", sport="NBA"):
    r = {"date": date, "sport": sport, "game": game, "player": "", "team": "", "stat_family": fam,
         "leg_type": lt, "kalshi_ticker": ticker or ("T-%s-%s-%s" % (game, ask, hit)), "side": "yes",
         "bid": ask - 0.01 if bid is None else bid, "ask": ask, "quote_minutes_before_start": 60.0,
         "outcome_hit": float(hit)}
    return L.prep_row(r)


def toy_games():
    g = collections.OrderedDict()
    g["A"] = [leg("A", 0.90, 1), leg("A", 0.95, 0), leg("A", 0.85, 1)]
    g["B"] = [leg("B", 0.88, 1)]
    g["C"] = [leg("C", 0.92, 0), leg("C", 0.92, 1)]
    g["D"] = [leg("D", 0.95, 1), leg("D", 0.86, 1), leg("D", 0.95, 1), leg("D", 0.87, 0)]
    g["E"] = [leg("E", 0.91, 1), leg("E", 0.89, 1)]
    return g


class Basics(unittest.TestCase):
    def test_fee_and_profit(self):
        self.assertAlmostEqual(L.fee(0.90), 0.0063)
        self.assertAlmostEqual(L.fee(0.85), 0.07 * 0.85 * 0.15)
        self.assertAlmostEqual(L.leg_profit(1.0, 0.90), 1 - 0.90 - 0.0063)
        self.assertAlmostEqual(L.leg_profit(0.0, 0.90), -0.90 - 0.0063)
        self.assertAlmostEqual(L.leg_profit(1.0, 0.90, with_fee=False), 0.10)

    def test_splits(self):
        self.assertEqual(L.split_of("2026-09-30"), "train")
        self.assertEqual(L.split_of("2025-11-03"), "train")
        self.assertEqual(L.split_of("2026-10-01"), "test")
        self.assertEqual(L.split_of("2026-11-30"), "test")
        self.assertEqual(L.split_of("2026-12-01"), "holdout")
        self.assertEqual(L.split_of("2026-12-26"), "holdout")

    def test_width_and_pools(self):
        tight = leg("A", 0.90, 1, bid=0.88)
        wide = leg("A", 0.95, 1, bid=0.05)
        self.assertEqual(L.width_bucket(tight), "a<=2c")
        self.assertEqual(L.width_bucket(wide), "e>30c")
        self.assertTrue(L.POOLS["TIGHT5"][0](tight))
        self.assertFalse(L.POOLS["TIGHT5"][0](wide))
        self.assertTrue(L.POOLS["ALL"][0](wide))
        self.assertTrue(L.POOLS["ASK90_95"][0](tight))
        self.assertFalse(L.POOLS["ASK85_89"][0](tight))
        self.assertTrue(L.POOLS["ASK85_89"][0](leg("A", 0.89, 1)))
        self.assertEqual(len(L.POOLS), 14)

    def test_ticket_return_arithmetic(self):
        g = toy_games()
        da = L.DateArrays(g)
        # legs: A/0.90 hit, B/0.88 hit, E/0.91 hit
        li = np.array([[0, 3, 10]])
        win, pa, pf = L.ticket_arrays(da, li)
        self.assertEqual(win[0], 1.0)
        self.assertAlmostEqual(pa[0], 0.90 * 0.88 * 0.91)
        self.assertAlmostEqual(pf[0], (0.90 + L.fee(0.90)) * (0.88 + L.fee(0.88)) * (0.91 + L.fee(0.91)))
        for h in L.HAIRCUTS:
            a, b = L.ticket_returns(win, pa, pf, h)
            self.assertAlmostEqual(a[0], h / (0.90 * 0.88 * 0.91) - 1)
            self.assertAlmostEqual(b[0], h / pf[0] - 1)
            self.assertLess(b[0], a[0])
        # one losing leg (A/0.95 miss) makes the ticket lose the whole stake at every haircut
        li = np.array([[1, 3, 10]])
        win, pa, pf = L.ticket_arrays(da, li)
        self.assertEqual(L.ticket_returns(win, pa, pf, 1.0)[0][0], -1.0)
        self.assertEqual(L.ticket_returns(win, pa, pf, 0.8)[1][0], -1.0)
        self.assertAlmostEqual(L.combo_fee_return(np.array([1.0]), np.array([0.5]))[0], 1 / (0.5 + 0.0175) - 1)


class Sampler(unittest.TestCase):
    def test_one_leg_per_game_all_selections(self):
        da = L.DateArrays(toy_games())
        for sel in L.SELECTIONS:
            for k in (3, 5):
                li = L.sample_tickets(da, k, 500, L.date_rng(1, "2026-10-05", k, sel), sel)
                self.assertEqual(li.shape, (500, k))
                g = da.game_of[li]
                for row in g:
                    self.assertEqual(len(set(row.tolist())), k)
                self.assertTrue((li >= 0).all() and (li < len(da.legs)).all())

    def test_too_few_games(self):
        da = L.DateArrays(toy_games())
        self.assertIsNone(L.sample_tickets(da, 8, 10, L.date_rng(1, "d", 8), "RANDOM"))

    def test_deterministic_and_date_local(self):
        da = L.DateArrays(toy_games())
        a = L.sample_tickets(da, 3, 50, L.date_rng(L.SEED, "2026-10-05", 3, "ALL|RANDOM"), "RANDOM")
        b = L.sample_tickets(da, 3, 50, L.date_rng(L.SEED, "2026-10-05", 3, "ALL|RANDOM"), "RANDOM")
        c = L.sample_tickets(da, 3, 50, L.date_rng(L.SEED, "2026-10-06", 3, "ALL|RANDOM"), "RANDOM")
        self.assertTrue((a == b).all())
        self.assertFalse((a == c).all())

    def test_random_matches_closed_form_and_brute_force(self):
        g = toy_games()
        da = L.DateArrays(g)
        k = 3
        # brute force over every (game triple, leg per game) with the sampler's weights
        tot = 0.0
        combos = list(itertools.combinations(list(g.keys()), k))
        for cmb in combos:
            for legs in itertools.product(*[g[c] for c in cmb]):
                w = 1.0 / len(combos)
                for c in cmb:
                    w /= len(g[c])
                tot += w * np.prod([r["hit"] / r["ask"] for r in legs])
        self.assertAlmostEqual(tot, L.exact_uniform_ev(g, k), places=12)
        li = L.sample_tickets(da, k, 200000, np.random.default_rng(7), "RANDOM")
        win, pa, _ = L.ticket_arrays(da, li)
        x = win / pa
        se = x.std(ddof=1) / math.sqrt(len(x))
        self.assertLess(abs(x.mean() - tot), 4 * se)

    def test_legw_matches_shuffle_definition(self):
        g = toy_games()
        da = L.DateArrays(g)
        k = 3
        li = L.sample_tickets(da, k, 200000, np.random.default_rng(11), "RANDOM_LEGW")
        fast = np.bincount(da.game_of[li].ravel(), minlength=len(da.games)) / float(li.shape[0])
        # reference: shuffle the legs, keep the first k from distinct games
        rng = np.random.default_rng(12)
        cnt = np.zeros(len(da.games))
        n = 40000
        for _ in range(n):
            seen = []
            for j in rng.permutation(len(da.legs)):
                gm = da.game_of[j]
                if gm not in seen:
                    seen.append(gm)
                    if len(seen) == k:
                        break
            for gm in seen:
                cnt[gm] += 1
        ref = cnt / n
        self.assertLess(np.abs(fast - ref).max(), 0.015)
        # games with more legs are included more often than under uniform (k/G = 0.6)
        self.assertGreater(fast[3], 0.6)
        self.assertLess(fast[1], 0.6)

    def test_safest_takes_highest_asks(self):
        g = toy_games()
        da = L.DateArrays(g)
        li = L.sample_tickets(da, 3, 2000, np.random.default_rng(5), "SAFEST")
        asks = np.sort(da.ask[li], axis=1)
        # best asks per game: A .95, B .88, C .92, D .95, E .91 -> top three are .95, .95, .92
        self.assertTrue(np.allclose(asks, np.array([0.92, 0.95, 0.95])))
        # both 0.95 legs of game D and both 0.92 legs of game C are used across draws (random ties)
        used = set(li.ravel().tolist())
        self.assertTrue({6, 8}.issubset(used))
        self.assertFalse({7, 9} & used)   # game D's 0.86 and 0.87 legs are never taken
        self.assertTrue({4, 5}.issubset(used))
        self.assertNotIn(3, used)   # game B (0.88) is never in the top three
        # SAFEST never uses outcomes: flipping every outcome leaves the picks unchanged
        g2 = toy_games()
        for legs in g2.values():
            for r in legs:
                r["hit"] = 1.0 - r["hit"]
        li2 = L.sample_tickets(L.DateArrays(g2), 3, 2000, np.random.default_rng(5), "SAFEST")
        self.assertTrue((li == li2).all())

    def test_random_never_uses_outcomes(self):
        g2 = toy_games()
        for legs in g2.values():
            for r in legs:
                r["hit"] = 1.0 - r["hit"]
        for sel in ("RANDOM", "RANDOM_LEGW"):
            a = L.sample_tickets(L.DateArrays(toy_games()), 3, 300, np.random.default_rng(3), sel)
            b = L.sample_tickets(L.DateArrays(g2), 3, 300, np.random.default_rng(3), sel)
            self.assertTrue((a == b).all())


class Stats(unittest.TestCase):
    def test_cluster_mean_against_hand(self):
        vals = [1.0, 0.0, 1.0, 1.0, 0.0, 0.0]
        cl = ["a", "a", "b", "b", "c", "c"]
        m, se, G = L.cluster_mean(vals, cl)
        self.assertAlmostEqual(m, 0.5)
        self.assertEqual(G, 3)
        # cluster residual sums: a 0, b +1, c -1 -> ss 2; var = 2/36 * 3/2
        self.assertAlmostEqual(se, math.sqrt(2 / 36.0 * 1.5))
        # singleton clusters reduce to the usual (n/(n-1)-scaled) standard error
        m2, se2, _ = L.cluster_mean(vals, list(range(6)))
        self.assertAlmostEqual(se2, np.std(vals, ddof=1) / math.sqrt(6))

    def test_two_way_takes_larger(self):
        vals = [1.0, 0.0, 1.0, 1.0, 0.0, 0.0, 1.0, 1.0]
        games = ["g1", "g1", "g2", "g2", "g3", "g3", "g4", "g4"]
        dates = ["d1", "d1", "d1", "d1", "d2", "d2", "d2", "d2"]
        r = L.mean_t_two_way(vals, games, dates)
        self.assertAlmostEqual(r["se"], max(r["se_game"], r["se_date"]))
        self.assertEqual((r["G_game"], r["G_date"]), (4, 2))

    def test_date_sums_equal_row_level(self):
        rng = np.random.default_rng(0)
        vals, cl = [], []
        ds, dn = {}, {}
        for d in range(12):
            v = rng.random(50) + 0.1 * d
            vals += v.tolist()
            cl += [d] * 50
            ds[d] = float(v.sum())
            dn[d] = 50
        m, se, G = L.cluster_mean(vals, cl)
        m2, se2, G2, N = L.date_cluster_from_sums(ds, dn)
        self.assertAlmostEqual(m, m2)
        self.assertAlmostEqual(se, se2)
        self.assertEqual((G, N), (G2, 600))


class RealFile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = L.load()

    def test_hash_rows_and_bounds(self):
        self.assertEqual(L.sha256_of(L.DATA), L.SHA256)
        self.assertEqual(len(self.rows), L.N_ROWS)
        self.assertTrue(all(0.8499 <= r["ask"] <= 0.9501 for r in self.rows))
        self.assertTrue(all(r["quote_minutes_before_start"] > 0 for r in self.rows))
        self.assertTrue(all(r["outcome_hit"] in (0.0, 1.0) for r in self.rows))
        self.assertTrue(all(r["game"].split(":")[0] == r["sport"] for r in self.rows))

    def test_one_date_per_game(self):
        gd = collections.defaultdict(set)
        for r in self.rows:
            gd[r["game"]].add(r["date"])
        self.assertTrue(all(len(v) == 1 for v in gd.values()))

    def test_sampler_z_scores_on_real_dates(self):
        bdg = L.by_date_game(self.rows)
        zs = []
        for date in list(bdg.keys())[::9]:
            games = bdg[date]
            for k in L.SIZES:
                if len(games) < k:
                    continue
                da = L.DateArrays(games)
                li = L.sample_tickets(da, k, 2000, L.date_rng(L.SEED, date, k, "t"), "RANDOM")
                win, pa, _ = L.ticket_arrays(da, li)
                x = win / pa
                sd = x.std(ddof=1)
                if sd > 0:
                    zs.append((x.mean() - L.exact_uniform_ev(games, k)) / (sd / math.sqrt(len(x))))
        zs = np.array(zs)
        self.assertGreater(len(zs), 40)
        self.assertLess(abs(zs.mean()), 0.5)
        self.assertLess(zs.std(ddof=1), 1.5)
        self.assertLess(np.abs(zs).max(), 4.5)


if __name__ == "__main__":
    unittest.main()

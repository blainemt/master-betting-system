"""Self-checks for CLA-426 outputs (run: python3 test_cla426.py). Pure stdlib unittest."""
import json, unittest, collections

S = "/workspace/master-betting/research/claude_architect/reports/CLA-426_scripts"


def rows(fn):
    return [json.loads(l) for l in open(f"{S}/{fn}")]


class T(unittest.TestCase):
    def test_seal(self):
        self.assertTrue(all(g["sd"] <= "2026-12-26" for g in rows("games426.jsonl")))
        for r in rows("legs426.jsonl"):
            if r.get("nba") and r.get("sd"):
                self.assertLessEqual(r["sd"], "2026-12-26")
        self.assertTrue(all(r["slate_date"] <= "2026-12-26" for r in rows("pm426_placed_nba_points_legs_through_20261226.jsonl")))

    def test_points_sum_equals_score(self):
        for g in rows("games426.jsonl"):
            for t, v in g["teams"].items():
                self.assertAlmostEqual(sum(p["pts"] for p in g["players"] if p["t"] == t), v["s"], places=3)

    def test_decomposition_identity(self):
        legs = {r["m"] + "|" + r["s"]: r for r in rows("legs426.jsonl") if r.get("kind") == "player" and r.get("box")}
        n = 0
        for pm in rows("pm426_placed_nba_points_legs_through_20261226.jsonl"):
            if not pm["components"]:
                continue
            r = legs[pm["ticker"] + "|" + pm["side"]]
            f, b = r["f"], r["box"]
            pra = pm["series"].startswith("KXNBAPRA")
            val = b["pts"] + (b["reb"] + b["ast"] if pra else 0)
            mean = f["mu_pts"] + (f["mu_reb"] + f["mu_ast"] if pra else 0)
            comp = sum(pm["components"].values())
            # RA component is not stored in components for PRA; add it back
            if pra:
                comp += (b["reb"] + b["ast"]) - b["min"] * (f["mu_reb"] + f["mu_ast"]) / f["mu_min"]
            self.assertAlmostEqual(comp, val - mean, delta=0.025)  # stored components are rounded to 0.01
            n += 1
        self.assertGreater(n, 100)

    def test_gate(self):
        for pm in rows("pm426_placed_nba_points_legs_through_20261226.jsonl"):
            if pm["opp_band"] != "NA":
                self.assertIsNotNone(pm["opp_ft_allow_idx"])

    def test_pm_schema(self):
        keys = None
        for pm in rows("pm426_placed_nba_points_legs_through_20261226.jsonl"):
            self.assertEqual(pm["schema_version"], "cla426.nba10.pm.v1")
            self.assertEqual(pm["action"], "LOG_ONLY")
            self.assertEqual(pm["stake_change_usd"], 0)
            k = tuple(sorted(pm))
            keys = keys or k
            self.assertEqual(k, keys)


if __name__ == "__main__":
    unittest.main(verbosity=2)

"""Unit tests for cla282_game_script_sim.py.

NEVER EXECUTED: Python is refused in the Claude Architect parallel runner, so every
expected value below was produced by running the jq stage programs inline
(stage_a_atoms.jq, stage_c_block_sim.jq; the synthetic-block variant reads the
loadings from the fixture row's `L` field instead of the rho table). Run with
`python3 cla282_game_script_sim.py --selftest` or `python3 -m unittest` from tests/.
"""

import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import cla282_game_script_sim as sim  # noqa: E402


def rd(name, base=HERE):
    with open(os.path.join(base, name)) as f:
        return [json.loads(x) for x in f if x.strip()]


def close(test, a, b, tol=1e-9, path=""):
    if isinstance(a, dict):
        test.assertEqual(sorted(a), sorted(b), path)
        for k in a:
            close(test, a[k], b[k], tol, path + "." + k)
    elif isinstance(a, list):
        test.assertEqual(len(a), len(b), path)
        for i, (x, y) in enumerate(zip(a, b)):
            close(test, x, y, tol, path + "[%d]" % i)
    elif isinstance(a, float) or isinstance(b, float):
        test.assertAlmostEqual(a, b, delta=tol, msg=path)
    else:
        test.assertEqual(a, b, path)


class StageA(unittest.TestCase):
    def test_real_atoms(self):
        got = sim.collapse_legs(rd("fixture_legs.jsonl"))
        close(self, got, rd("expected_atoms.jsonl"))

    def test_nest_and_band(self):
        got = sim.collapse_legs(rd("fixture_legs_synth.jsonl"))
        close(self, got, rd("expected_atoms_synth.jsonl"))
        kinds = sorted(a["kind"] for a in got[0]["atoms"])
        self.assertEqual(kinds, ["band", "nest", "single"])


class StageC(unittest.TestCase):
    def test_synthetic_blocks(self):
        exp = {r["tk"]: r["ps"] for r in rd("expected_blocks.jsonl")}
        for b in rd("fixture_blocks.jsonl"):
            self.assertAlmostEqual(sim.block_joint(b["atoms"], b["L"], "full"), exp[b["tk"]], delta=1e-9, msg=b["tk"])

    def test_single_atom_is_p(self):
        b = rd("fixture_blocks.jsonl")[0]
        self.assertEqual(sim.block_joint(b["atoms"], b["L"]), 0.9)

    def test_independent_equals_product(self):
        b = [r for r in rd("fixture_blocks.jsonl") if r["tk"] == "SYN4"][0]
        # GH weights sum to 1 minus about 6e-10, hence 1e-8 rather than 1e-12
        self.assertAlmostEqual(sim.block_joint(b["atoms"], b["L"]), 0.72, delta=1e-8)

    def test_same_player_raises_joint(self):
        b = [r for r in rd("fixture_blocks.jsonl") if r["tk"] == "SYN2"][0]
        self.assertGreater(sim.block_joint(b["atoms"], b["L"]), 0.81)

    def test_real_blocks(self):
        R = sim.rho_table(rd("b_rho_wf.jsonl", ROOT))
        exp = {(r["tk"], r["g"]): r for r in rd("expected_real_blocks.jsonl")}
        for b in rd("expected_atoms.jsonl"):
            L = sim.loadings(R.get(b["d"] + "|" + b["sport"], {}), "full")
            e = exp[(b["tk"], b["g"])]
            close(self, L, e["L"], 1e-12)
            self.assertAlmostEqual(sim.block_joint(b["atoms"], L, "full"), e["ps"], delta=1e-9, msg=b["g"])


class MissPmf(unittest.TestCase):
    def test_pmf_sums_and_p0(self):
        for b in rd("fixture_blocks.jsonl"):
            pmf = sim.miss_count_pmf(b["atoms"], b["L"])
            self.assertEqual(len(pmf), len(b["atoms"]) + 1)
            # weights sum to 1 - ~6e-10 per outer pass
            self.assertAlmostEqual(sum(pmf), 1.0, delta=1e-8, msg=b["tk"])
            self.assertAlmostEqual(pmf[0], sim.block_joint(b["atoms"], b["L"]), delta=1e-9, msg=b["tk"])

    def test_slip_convolution(self):
        bl = rd("fixture_blocks.jsonl")
        pmfs = [sim.miss_count_pmf(b["atoms"], b["L"]) for b in bl]
        slip = sim.slip_miss_pmf(pmfs)
        self.assertEqual(len(slip), sum(len(b["atoms"]) for b in bl) + 1)
        p_all = 1
        for b in bl:
            p_all *= sim.block_joint(b["atoms"], b["L"])
        self.assertAlmostEqual(slip[0], p_all, delta=1e-9)


class Flags(unittest.TestCase):
    def test_dabble_and_prot_flags(self):
        legs = rd("fixture_legs_synth.jsonl")
        blocks = sim.collapse_legs(legs)
        t = {"ticket_id": "SYNL", "venue": "dabble", "slate": "2026-12-01", "as_of": None, "legs": legs}
        row = sim.shadow_row(t, blocks, {}, None, 10.0, 1.0)
        self.assertIn("DABBLE_NOT_16", row["flags"])
        self.assertIn("PROT_MISSING_ON_YES_PROP", row["flags"])
        self.assertIn("NESTED_RUNG_COLLAPSED", row["flags"])
        self.assertEqual(row["schema"], "cla282.shadow.v1")
        self.assertTrue(row["research_only"])
        self.assertIsNotNone(row["dabble"])
        self.assertAlmostEqual(row["dabble"]["p_all"], row["p_sim"], delta=1e-9)

    def test_ncaab_flag_and_clean_prot(self):
        legs = [dict(l) for l in rd("fixture_legs_synth.jsonl") if l["series"].endswith("PROT")]
        for l in legs:
            l["sport"] = "ncaab"
        t = {"ticket_id": "SYNK", "venue": "kalshi", "slate": "2026-12-01", "legs": legs}
        row = sim.shadow_row(t, sim.collapse_legs(legs), {}, None, None, None)
        self.assertIn("NCAAB_LEG_ON_LIVE_TICKET", row["flags"])
        self.assertNotIn("PROT_MISSING_ON_YES_PROP", row["flags"])
        self.assertNotIn("DABBLE_NOT_16", row["flags"])


if __name__ == "__main__":
    unittest.main()

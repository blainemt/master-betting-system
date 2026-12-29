"""Parity tests for cla759_rq_priority_v3 against the executed jq stage outputs.

NOT EXECUTED in the authoring session. Run:
  python3 -m unittest discover -s /workspace/master-betting/research/claude_architect/reports/CLA-759_scripts -p "test_cla759*.py"
"""
import json
import os
import unittest

from cla759_rq_priority_v3 import is_prot_series, rq_priority_v3

HERE = os.path.dirname(os.path.abspath(__file__))
KEYS = ("leg_class", "is_prot", "scope_block", "prot_rule_ok", "flags", "rq_priority", "hint", "series", "sport")


def _load(name):
    with open(os.path.join(HERE, name)) as f:
        return [json.loads(l) for l in f if l.strip()]


class ParityTest(unittest.TestCase):
    def test_fixture_parity(self):
        inputs = {r["case"]: r for r in _load("fixtures759.jsonl")}
        expected = {r["case"]: r for r in _load("fixtures759_expected.jsonl")}
        self.assertEqual(set(inputs), set(expected))
        for case, row in inputs.items():
            got = rq_priority_v3(row)
            for k in KEYS:
                self.assertEqual(got[k], expected[case][k], f"{case}:{k}")

    def test_pool_parity_sample(self):
        legs = _load("legs759.jsonl")
        shadow = _load("shadow759_pool.jsonl")
        self.assertEqual(len(legs), len(shadow))
        for row, exp in list(zip(legs, shadow))[::25]:
            got = rq_priority_v3(row)
            for k in KEYS:
                self.assertEqual(got[k], exp[k], f"{row['k']}:{k}")


class RuleTest(unittest.TestCase):
    def test_protas_is_standard(self):
        self.assertFalse(is_prot_series("KXNHLPTS-26DEC03WSHEDM-WSHAPROTAS21-2"))
        self.assertFalse(is_prot_series("KXNHLAST-26DEC15WSHDAL-WSHIPROTAS62-1"))
        self.assertTrue(is_prot_series("KXNFLRECYDSPROT-26DEC06BUFKC-KCTKELCE87-40"))

    def test_prot_width_four_is_not_wide(self):
        r = rq_priority_v3({"k": "KXNBAPTSPROT-X-Y-15:yes", "sp": "NBA", "kind": "prot_prop", "m0": 96, "w0": 4, "lead0_h": 6})
        self.assertEqual(r["hint"], "OK")
        self.assertEqual(r["flags"], [])

    def test_line_width_four_is_wide(self):
        r = rq_priority_v3({"k": "KXNBASPREAD-X-CHI15:no", "sp": "NBA", "kind": "spread", "m0": 93, "w0": 4, "lead0_h": 5})
        self.assertEqual(r["flags"], ["WIDE_CLASS"])

    def test_half_cent_prot_mid_rejected(self):
        r = rq_priority_v3({"k": "KXNBAPTSPROT-X-Y-20:yes", "sp": "NBA", "kind": "prot_prop", "m0": 95.5, "w0": 3, "lead0_h": 6})
        self.assertFalse(r["prot_rule_ok"])
        self.assertEqual(r["hint"], "DROP_PROT_RULE")

    def test_ncaaf_never_early(self):
        r = rq_priority_v3({"k": "KXNCAAFSPREAD-X-ORE20:no", "sp": "NCAAF", "kind": "spread", "m0": 93, "w0": 2, "lead0_h": 300})
        self.assertNotIn("EARLY_SCREEN", r["flags"])

    def test_noncore_blocked(self):
        r = rq_priority_v3({"k": "KXEPLGAME-X-ARS:yes", "sp": "EPL", "kind": "moneyline", "m0": 92, "w0": 1, "lead0_h": 5})
        self.assertEqual(r["scope_block"], "G8_SCOPE")


if __name__ == "__main__":
    unittest.main()

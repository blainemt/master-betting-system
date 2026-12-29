#!/usr/bin/env python3
"""Unit tests for cla797_asof_live_v2.py.

NOT EXECUTED in the CLA-797 runner (python3 needed approval). The same 19
expectations were executed in jq against the jq stage (test_result797.json:
19/19 pass). Run with:  python3 -m unittest test_cla797_asof_live_v2 -v
from inside this folder.
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import cla797_asof_live_v2 as m  # noqa: E402


def _jsonl(name):
    with open(os.path.join(HERE, name), "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _match(rows, x):
    """Same rule as the jq assertion program: ticket rows by tag, leg rows by leg_key and optional c."""
    for o in rows:
        if x.get("ticket"):
            if o.get("schema") == m.SCHEMA_TICKET and o.get("tag") == x["ticket"]:
                return o
        elif o.get("leg_key") == x["key"] and (x.get("c") is None or o.get("c") == x["c"]):
            return o
    return None


class FixtureExpectations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = m.run(_jsonl("fixtures797.jsonl"))
        cls.expected = _jsonl("fixtures797_expected.jsonl")

    def test_expectations(self):
        self.assertEqual(len(self.expected), 19)
        for x in self.expected:
            with self.subTest(x["t"]):
                o = _match(self.out, x)
                self.assertIsNotNone(o, "ROW_MISSING")
                for k, v in x["expect"].items():
                    self.assertEqual(o.get(k), v, "%s: field %s" % (x["t"], k))

    def test_parity_with_executed_jq(self):
        jq_rows = _jsonl("fixtures797_out.jsonl")
        self.assertEqual(len(self.out), len(jq_rows))
        for i, (py, jq) in enumerate(zip(self.out, jq_rows)):
            with self.subTest(row=i, key=jq.get("leg_key") or jq.get("tag")):
                self.assertEqual(list(py.keys()), list(jq.keys()))
                for k in jq:
                    self.assertEqual(py[k], jq[k], "row %d field %s" % (i, k))

    def test_every_row_is_shadow(self):
        self.assertTrue(all(r["action"] == "NONE" for r in self.out))


class EdgeCases(unittest.TestCase):
    def test_empty_legs_list(self):
        out = m.run([{"ticker": "KXMVE-EMPTY", "tag": "E0", "legs": [], "submit_utc": "2026-12-20T01:00:00Z"}])
        self.assertEqual(len(out), 1)
        t = out[0]
        self.assertEqual(t["schema"], m.SCHEMA_TICKET)
        self.assertEqual(t["n_legs"], 0)
        self.assertIsNone(t["p_ticket_pleg"])
        self.assertIsNone(t["inj_no_record_share"])
        self.assertEqual(t["ticket_verdict"], "PASS")
        self.assertEqual(t["placed_source"], "submit_utc")

    def test_no_clock_and_no_start_fails_closed_on_start_first(self):
        out = m.run([{"ticker": "KXMVE-NOCLK", "tag": "E1",
                      "legs": [{"ticker": "KXNFLGAME-26DEC19DALPHI-DAL", "side": "yes", "side_bid": 0.9, "side_ask": 0.91}]}])
        leg, t = out[0], out[1]
        self.assertEqual(leg["placed_source"], "none")
        self.assertEqual(leg["start_source"], "none")
        self.assertEqual(leg["g1"], "BLOCK_START_UNKNOWN")
        self.assertEqual(leg["phase"], "UNKNOWN")
        self.assertEqual(leg["g_final"], "BLOCK")
        self.assertEqual(t["n_start_unknown"], 1)

    def test_uuid_without_version_7_is_ignored(self):
        self.assertIsNone(m.uuid7_epoch("01a2916d-7740-4abc-8def-0123456789ab"))
        self.assertEqual(m.uuid7_epoch("01a2916d-7740-7abc-8def-0123456789ab"),
                         m.parse_ts("2026-12-20T03:10:00Z"))
        out = m.run([{"ticker": "KXMVE-U4", "tag": "E2", "order_id": "01a2916d-7740-4abc-8def-0123456789ab",
                      "legs": [{"ticker": "KXNHLGAME-26DEC19VANCGY-CGY", "side": "yes", "side_bid": 0.9,
                                "side_ask": 0.91, "tip": "2026-12-20T02:00:00Z"}]}])
        self.assertEqual(out[0]["placed_source"], "none")
        self.assertEqual(out[0]["g1"], "BLOCK_NO_CLOCK")

    def test_minus_five_offset(self):
        self.assertEqual(m.parse_ts("2026-12-19T22:00:00-05:00"), m.parse_ts("2026-12-20T03:00:00Z"))
        self.assertEqual(m.parse_ts("2026-12-19T19:00:00.123456-08:00"), m.parse_ts("2026-12-20T03:00:00Z"))
        self.assertEqual(m.parse_ts("2026-12-20T04:00:00+01:00"), m.parse_ts("2026-12-20T03:00:00Z"))
        self.assertIsNone(m.parse_ts("2026-12-25"))
        self.assertIsNone(m.parse_ts(None))
        self.assertIsNone(m.parse_ts(True))


class HelperParity(unittest.TestCase):
    def test_jq_round_half_away_from_zero(self):
        self.assertEqual(m.jround(0.5), 1)
        self.assertEqual(m.jround(-0.5), -1)
        self.assertEqual(m.jround(2.5), 3)

    def test_alt_mirrors_jq_alternative(self):
        self.assertEqual(m.alt(0, 5), 0)          # 0 survives //
        self.assertEqual(m.alt(False, 5), 5)      # false does not
        self.assertIsNone(m.alt(None, False, None))

    def test_name_code(self):
        self.assertEqual(m.name_code("Jayson Tatum"), "JTATUM")
        self.assertEqual(m.name_code("De Aaron Fox"), "DAARONFOX")
        self.assertEqual(m.name_code("Nene"), "NENE")


if __name__ == "__main__":
    unittest.main()

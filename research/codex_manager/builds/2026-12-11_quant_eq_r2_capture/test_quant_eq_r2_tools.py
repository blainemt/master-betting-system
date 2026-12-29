#!/usr/bin/env python3
"""Unit tests for quant_eq_r2 backfill and A2/A3 converter (zero outcomes read)."""
from __future__ import annotations

import json
import math
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import backfill_archive_from_raw as bf  # noqa: E402
import convert_to_scorer as cv  # noqa: E402


class TestQuantEqR2Tools(unittest.TestCase):
    def test_archiver_sha_matches(self):
        sha = bf.verify_archiver_sha()
        self.assertEqual(len(sha), 64)

    def test_round_half_integer(self):
        self.assertEqual(cv.round_half_integer(99.8125), 99.5)
        self.assertEqual(cv.round_half_integer(100.0), 100.5)
        self.assertEqual(cv.round_half_integer(100.5), 100.5)
        self.assertEqual(cv.round_half_integer(2.99), 2.5)
        for v in (2.1, 3.5, 99.8125, 114.23, 21.0):
            r = cv.round_half_integer(v)
            self.assertEqual(int(round(r * 2)) % 2, 1)

    def test_resolve_home_away(self):
        self.assertEqual(cv.resolve_home_away("26DEC16NYRPHI", {"NYR", "PHI"}), ("NYR", "PHI"))
        self.assertEqual(cv.resolve_home_away("26DEC19SJVAN", {"SJ", "VAN"}), ("SJ", "VAN"))
        self.assertIsNone(cv.resolve_home_away("26DEC16NYRPHI", {"NYR"}))

    def test_nhl_spread_orientation_equivalence(self):
        # Home PHI wins by > 6.5 -> home_handicap = -6.5, c = floor(6.5)+1 = 7 -> H-A >= 7
        home_rec = {"game_id": "26DEC16NYRPHI", "team_id": "PHI", "alt_threshold": 6.5, "side": "yes"}
        m_h = cv.map_nhl_spread_row(home_rec, "NYR", "PHI")
        self.assertEqual(m_h["home_handicap"], -6.5)
        self.assertEqual(m_h["side"], "yes")
        self.assertEqual(math.floor(-m_h["home_handicap"]) + 1, 7)

        # Away NYR wins by > 2.5 -> home_handicap = +2.5, side flipped to 'no'
        # c = floor(-2.5)+1 = -2; complement H-A <= -3 <=> A-H >= 3 <=> A-H > 2.5
        away_rec = {"game_id": "26DEC16NYRPHI", "team_id": "NYR", "alt_threshold": 2.5, "side": "yes"}
        m_a = cv.map_nhl_spread_row(away_rec, "NYR", "PHI")
        self.assertEqual(m_a["home_handicap"], 2.5)
        self.assertEqual(m_a["side"], "no")
        self.assertEqual(math.floor(-m_a["home_handicap"]) + 1, -2)

    def test_replay_matches_live_archive_sample(self):
        # Verify replaying raw 2026-12-16 snapshot reproduces archive/2026-12-16.jsonl exactly.
        arch_path = HERE / "archive" / "2026-12-16.jsonl"
        raw_path = HERE / "data" / "2026-12-16.jsonl"
        if not (arch_path.exists() and raw_path.exists()):
            self.skipTest("archive/raw 2026-12-16 not present")
        with arch_path.open() as fh:
            sample = json.loads(fh.readline())
        target_cap = sample["decision_at"]
        snap = []
        with raw_path.open() as fh:
            for line in fh:
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if r.get("captured_at") == target_cap:
                    snap.append(r)
        if not snap:
            self.skipTest("snapshot timestamp in adjacent raw file")
        replayed = {
            (r["contract_id"], r["side"]): r
            for r in bf.compute_snapshot_records(snap, target_cap)
        }
        key = (sample["contract_id"], sample["side"])
        self.assertIn(key, replayed)
        got = replayed[key]
        for field in (
            "sport", "market_type", "game_id", "team_id", "alt_threshold",
            "main_team_total_at_decision", "model_p_asof", "side_ask", "ask_size",
        ):
            self.assertEqual(got[field], sample[field], f"mismatch on {field}")


if __name__ == "__main__":
    unittest.main()

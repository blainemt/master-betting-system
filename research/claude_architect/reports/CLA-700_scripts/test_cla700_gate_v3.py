"""Unit tests for cla700_phase_shape_gate_v3.py (stdlib unittest).

UNEXECUTED when written (python3 needs approval in the parallel runner).
Run from this folder:  python3 -m unittest test_cla700_gate_v3 -v

Fixture parity: fixtures_pool_legs.jsonl holds 25 real legs from
pool_20261226T1927.json and pool_20261226T2223.json (one per action / reason /
phase / shape cell), each tagged with _pool_generated_pt.  fixtures_expected.jsonl
holds the matching rows of shadow_v3_dec26_pregame.jsonl produced by the executed
jq stage (stage_v3.jq).  The port must agree on action, phase, quote_shape,
p_shadow and blocks.  Intentional differences (not compared): fix (a) family
game_total_no -> booster_no (no such leg in the fixtures) and fix (b) the
kalshi_clock_implies_started flag on unknown-phase legs (fires on the WASMIN
fixture in the port, not in jq) plus the port-only flag p_shadow_ask_minus_5c.
"""
import json
import os
import unittest
from datetime import timedelta

import cla700_phase_shape_gate_v3 as g

HERE = os.path.dirname(os.path.abspath(__file__))

# ESPN Dec 26 NBA schedule (shortName/date only, from data/raw/nba_v2/scoreboard/2026-12-26.json)
ESPN_DOC = {"events": [
    {"shortName": "POR @ WSH", "date": "2026-12-26T18:00Z"},
    {"shortName": "CHA @ ATL", "date": "2026-12-26T20:30Z"},
    {"shortName": "IND @ UTAH", "date": "2026-12-26T22:00Z"},
    {"shortName": "NO @ BKN", "date": "2026-12-26T23:00Z"},
    {"shortName": "TOR @ ORL", "date": "2026-12-27T00:00Z"},
    {"shortName": "DET @ CHI", "date": "2026-12-27T01:00Z"},
    {"shortName": "PHX @ DAL", "date": "2026-12-27T01:00Z"},
    {"shortName": "MEM @ LAC", "date": "2026-12-27T03:30Z"},
]}
ESPN = g.espn_starts_from_scoreboard(ESPN_DOC, "NBA")

GEN = "2026-12-26T19:27:18-08:00"


def leg(**kw):
    base = {"ticker": "KXNBASPREAD-26DEC27MEMLAL-LAL25", "side": "no", "sport": "NBA",
            "series": "KXNBASPREAD", "leg_type": "spread_no", "kind": "spread", "phase": "pregame",
            "side_ask": 0.99, "side_bid": 0.98, "game_key": "26DEC27MEMLAL",
            "start_source": "odds_api_commence", "start_utc": "2026-12-28T02:10:00+00:00",
            "sharp_commence_utc": "2026-12-28T02:10:00Z", "occurrence_utc": "2026-12-28T05:00:00+00:00",
            "player": None, "injury_status": None}
    base.update(kw)
    return base


def run(l, mode="pregame", gen=GEN, ts=None, floor=0.85, espn=ESPN):
    if ts is None:
        ts = g.default_t_submit(gen, mode)
    return g.gate_leg(l, gen, ts, mode=mode, floor=floor, espn=espn)


class TestFixtureParity(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(HERE, "fixtures_pool_legs.jsonl")) as fh:
            self.legs = [json.loads(x) for x in fh if x.strip()]
        with open(os.path.join(HERE, "fixtures_expected.jsonl")) as fh:
            self.exp = {(r["pool_generated_pt"], r["ticker"], r["side"]): r
                        for r in (json.loads(x) for x in fh if x.strip())}

    def test_fixture_counts_and_coverage(self):
        self.assertEqual(len(self.legs), 25)
        self.assertEqual(len(self.exp), 25)
        acts = {r["action"] for r in self.exp.values()}
        self.assertEqual(acts, {"pass", "hold", "block"})
        reasons = {b for r in self.exp.values() for b in r["blocks"]} | {h for r in self.exp.values() for h in r["holds"]}
        for need in ("start_clock_untrusted", "in_game_on_pregame_ticket", "live_non_tight_book",
                     "prot_yes_under_96c", "below_floor_on_p_shadow", "requote_non_tight_book", "quote_stale"):
            self.assertIn(need, reasons)

    def test_port_matches_jq_stage(self):
        for l in self.legs:
            gen = l["_pool_generated_pt"]
            key = (gen, l["ticker"], l["side"])
            e = self.exp[key]
            r = run(l, gen=gen)
            for f in ("action", "phase", "quote_shape", "p_shadow", "blocks", "holds", "clock_source", "family"):
                self.assertEqual(r[f], e[f], "%s %s: port %r vs jq %r" % (key, f, r[f], e[f]))
            self.assertEqual(r["mins_to_start"], e["mins_to_start"], key)


class TestBlocks(unittest.TestCase):
    def test_pass_tight_pregame(self):
        r = run(leg())
        self.assertEqual((r["action"], r["phase"], r["quote_shape"], r["p_shadow"]), ("pass", "pregame", "TIGHT", 0.985))
        self.assertEqual(r["gates"]["N1"], "NOT_EVALUATED")
        self.assertEqual(r["gates"]["X1"], "NOT_EVALUATED")

    def test_ncaab_excluded(self):
        r = run(leg(sport="NCAAB"))
        self.assertIn("ncaab_excluded", r["blocks"])
        self.assertEqual(r["action"], "block")

    def test_start_clock_untrusted_kalshi(self):
        r = run(leg(start_source="kalshi_occurrence_datetime(unreliable)", sharp_commence_utc=None))
        self.assertEqual(r["phase"], "unknown")
        self.assertIn("start_clock_untrusted", r["blocks"])

    def test_in_game_on_pregame_ticket(self):
        r = run(leg(game_key="26DEC26DETCHI", sharp_commence_utc="2026-12-27T01:10:00Z"))
        self.assertEqual(r["phase"], "live")
        self.assertIn("in_game_on_pregame_ticket", r["blocks"])

    def test_ask_missing(self):
        r = run(leg(side_ask=None, side_bid=None))
        self.assertEqual(r["quote_shape"], "NOQUOTE")
        self.assertIsNone(r["p_shadow"])
        self.assertIn("ask_missing", r["blocks"])

    def test_live_non_tight_book_live_mode(self):
        r = run(leg(game_key="26DEC26DETCHI", sharp_commence_utc="2026-12-27T01:10:00Z",
                    side_ask=0.99, side_bid=0.92), mode="live")
        self.assertEqual(r["quote_shape"], "WIDE")
        self.assertEqual(r["blocks"], ["live_non_tight_book"])
        self.assertNotIn("in_game_on_pregame_ticket", r["blocks"])

    def test_prot_yes_under_96c(self):
        r = run(leg(leg_type="prot_yes_floor", kind="prot_prop", side="yes", side_ask=0.95, side_bid=0.94))
        self.assertEqual(r["blocks"], ["prot_yes_under_96c"])

    def test_below_floor_on_p_shadow(self):
        r = run(leg(side_ask=0.84, side_bid=0.83))
        self.assertEqual(r["p_shadow"], 0.835)
        self.assertEqual(r["blocks"], ["below_floor_on_p_shadow"])

    def test_moneyline_no_blocked_team_total_yes_allowed(self):
        r = run(leg(leg_type="moneyline_no", kind="moneyline", side="no"))
        self.assertIn("moneyline_no_not_allowed", r["blocks"])
        r2 = run(leg(leg_type="team_total_yes", kind="team_total", side="yes"))
        self.assertEqual(r2["action"], "pass")


class TestHolds(unittest.TestCase):
    def test_requote_wide(self):
        r = run(leg(side_ask=0.99, side_bid=0.94))  # width 0.05 -> WIDE
        self.assertEqual(r["quote_shape"], "WIDE")
        self.assertEqual((r["action"], r["holds"]), ("hold", ["requote_non_tight_book"]))
        self.assertEqual(r["p_shadow"], 0.94)
        self.assertIn("p_shadow_ask_minus_5c", r["flags"])

    def test_requote_onesided_low_bid(self):
        r = run(leg(side_ask=0.99, side_bid=0.20))
        self.assertEqual(r["quote_shape"], "ONESIDED")
        self.assertIn("requote_non_tight_book", r["holds"])

    def test_quote_stale_pregame(self):
        ts = g.parse_iso(GEN) + timedelta(minutes=100)
        r = run(leg(), ts=ts)
        self.assertEqual((r["action"], r["holds"]), ("hold", ["quote_stale"]))
        self.assertEqual(r["quote_clock"], "pool_generated")

    def test_quote_stale_live(self):
        ts = g.parse_iso(GEN) + timedelta(minutes=5)
        r = run(leg(game_key="26DEC26DETCHI", sharp_commence_utc="2026-12-27T01:10:00Z",
                    side_ask=0.97, side_bid=0.95), mode="live", ts=ts)
        self.assertEqual((r["phase"], r["action"], r["holds"]), ("live", "hold", ["quote_stale"]))

    def test_live_mode_tight_in_game_passes_at_mid(self):
        r = run(leg(game_key="26DEC26DETCHI", sharp_commence_utc="2026-12-27T01:10:00Z",
                    side_ask=0.97, side_bid=0.95), mode="live")
        self.assertEqual((r["phase"], r["action"], r["p_shadow"]), ("live", "pass", 0.96))
        self.assertEqual(r["quote_age_min"], 0)


class TestClock(unittest.TestCase):
    def test_memlac_1919_espn_vs_odds_min_clock(self):
        gen = "2026-12-26T19:19:03-08:00"
        ts = g.parse_t_submit("2026-12-26T19:34:00-08:00")
        l = leg(game_key="26DEC26MEMLAC", sharp_commence_utc="2026-12-27T03:40:00Z")
        r = run(l, gen=gen, ts=ts)
        self.assertEqual((r["phase"], r["clock_source"]), ("live", "espn+odds_api"))
        self.assertEqual(r["espn_odds_gap_min"], 10.0)
        self.assertEqual(r["mins_to_start"], -4.0)
        r2 = run(l, gen=gen, ts=ts, espn={})  # Odds API alone says 6 min to go
        self.assertEqual((r2["phase"], r2["clock_source"], r2["mins_to_start"]), ("pregame", "odds_api_commence", 6.0))

    def test_detchi_1945_kalshi_clock_but_espn_started(self):
        gen = "2026-12-26T19:45:40-08:00"
        l = leg(game_key="26DEC26DETCHI", start_source="kalshi_occurrence_datetime(unreliable)",
                sharp_commence_utc=None, start_utc="2026-12-27T04:00:00+00:00",
                occurrence_utc="2026-12-27T04:00:00+00:00")
        r = run(l, gen=gen)
        self.assertEqual((r["phase"], r["clock_source"]), ("live", "espn_scoreboard"))
        self.assertIn("in_game_on_pregame_ticket", r["blocks"])
        self.assertTrue(r["kalshi_implied_started"])
        self.assertIn("pool_phase_stale:pregame->live", r["flags"])
        self.assertNotIn("kalshi_clock_implies_started", r["flags"])  # phase is live, not pregame/unknown

    def test_token_date_mismatch_untrusted(self):
        r = run(leg(game_key="26DEC26WASMIN", sport="NFL", sharp_commence_utc="2026-12-29T18:00:00Z"))
        self.assertEqual(r["phase"], "unknown")
        self.assertIn("start_clock_untrusted", r["blocks"])

    def test_kalshi_flag_on_unknown_fix_b(self):
        r = run(leg(game_key="26DEC26WASMIN", sport="NFL", start_source="kalshi_occurrence_datetime(unreliable)",
                    sharp_commence_utc=None, occurrence_utc="2026-12-27T04:00:00+00:00"))
        self.assertEqual(r["phase"], "unknown")
        self.assertIn("kalshi_clock_implies_started", r["flags"])

    def test_espn_key_no_cross_sport_collision(self):
        r = run(leg(sport="NHL", game_key="26DEC26DETCHI", sharp_commence_utc=None,
                    start_source="kalshi_occurrence_datetime(unreliable)"))
        self.assertEqual(r["phase"], "unknown")  # NBA DET@CHI start must not leak into an NHL leg

    def test_t_submit_requires_offset(self):
        with self.assertRaises(ValueError):
            g.parse_t_submit("2026-12-26T19:34:00")
        self.assertEqual(g.to_iso_z(g.parse_t_submit("2026-12-26T19:34:00-08:00")), "2026-12-27T03:34:00Z")

    def test_default_t_submit_by_mode(self):
        gen = g.parse_iso(GEN)
        self.assertEqual(g.default_t_submit(GEN, "live"), gen)
        self.assertEqual(g.default_t_submit(GEN, "pregame"), gen + timedelta(minutes=15))

    def test_leg_quote_ts_clock_fix_c(self):
        r = run(leg(quote_ts="2026-12-26T19:40:00-08:00"))
        self.assertEqual((r["quote_clock"], r["quote_age_min"]), ("leg_quote_ts", 2))


class TestFamilyAndRounding(unittest.TestCase):
    def test_game_total_no_is_booster_fix_a(self):
        self.assertEqual(g.family({"leg_type": "game_total_no"}), "booster_no")

    def test_jq_round_half_away_from_zero(self):
        self.assertEqual(g.jq_round(2.5), 3.0)
        self.assertEqual(g.jq_round(-2.5), -3.0)
        self.assertEqual(g.jq_round(0.985, 3), 0.985)  # 984.9999999999999 -> 985, as jq round


class TestConsumers(unittest.TestCase):
    def rows(self):
        return [
            {"ticker": "A", "game_key": "G1", "phase": "live", "clock_source": "espn_scoreboard", "action": "block"},
            {"ticker": "B", "game_key": "G1", "phase": "live", "clock_source": "espn_scoreboard", "action": "block"},
            {"ticker": "C", "game_key": "G2", "phase": "live", "clock_source": "odds_api_commence", "action": "block"},
            {"ticker": "D", "game_key": "G3", "phase": "pregame", "clock_source": "odds_api_commence", "action": "pass"},
            {"ticker": "E", "game_key": "G4", "phase": "unknown", "clock_source": "none", "action": "block"},
        ]

    def test_late_slate(self):
        self.assertEqual(g.late_slate_live_games(self.rows()), 2)
        self.assertEqual([r["ticker"] for r in g.late_slate_source(self.rows())], ["D"])

    def test_ticket_audit(self):
        a = g.ticket_audit(self.rows())
        self.assertEqual(a["status"], "FAIL")
        self.assertIn("leg_not_pregame_at_submit", a["reasons"])
        self.assertIn("leg_clock_untrusted", a["reasons"])
        ok = g.ticket_audit([self.rows()[3]])
        self.assertEqual(ok["status"], "PASS")

    def slate(self):
        s = [{"player": "P%d" % i, "game_key": "G%d" % i, "phase": "pregame", "ticker": "T%d" % i} for i in range(16)]
        s[3]["phase"] = "live"
        s[7]["phase"] = "unknown"
        return s

    def test_dabble16_replace_keeps_16_and_switches_player(self):
        pool = [
            {"player": "P3", "ticker": "X1", "phase": "pregame", "action": "pass", "p_shadow": 0.99},  # same player: skip
            {"player": "Q1", "ticker": "X2", "phase": "pregame", "action": "pass", "p_shadow": 0.97},
            {"player": "Q2", "ticker": "X3", "phase": "pregame", "action": "hold", "p_shadow": 0.98},  # not pass
            {"player": "Q3", "ticker": "X4", "phase": "pregame", "action": "pass", "p_shadow": 0.95},
            {"player": "Q4", "ticker": "X5", "phase": "pregame", "action": "pass", "p_shadow": 0.93},
        ]
        out = g.dabble16_replace(self.slate(), pool)
        self.assertEqual(len(out), 16)
        self.assertTrue(all(x["phase"] == "pregame" for x in out))
        added = [x["player"] for x in out if x.get("replaced")]
        self.assertEqual(added, ["Q1", "Q3"])
        self.assertNotIn("P3", added)

    def test_dabble16_raises_when_impossible(self):
        with self.assertRaises(ValueError):
            g.dabble16_replace(self.slate(), [{"player": "Q1", "ticker": "X", "phase": "pregame",
                                               "action": "pass", "p_shadow": 0.9}])

    def test_dabble16_requires_16(self):
        with self.assertRaises(ValueError):
            g.dabble16_replace(self.slate()[:15], [])


class TestTicketTiming(unittest.TestCase):
    def test_time_ticket_legs(self):
        starts = {"26DEC26DETCHI": "2026-12-27T01:00:00Z"}
        rows = [
            {"game": "26DEC26DETCHI", "ts": "2026-12-26T20:10:00-08:00"},  # 190 min after tip
            {"game": "26DEC26DETCHI", "ts": "2026-12-26T14:20:00-08:00"},  # 160 min before tip
            {"game": "26DEC26DETCHI", "ts": ""},
            {"game": "26DEC26NJBUF", "ts": "2026-12-26T14:20:00-08:00"},
        ]
        out = g.time_ticket_legs(rows, starts)
        self.assertEqual([x["timing"] for x in out], ["in_game", "pregame", "untimed_leg", "untimed_game"])
        self.assertEqual(out[0]["ld"], -190.0)
        self.assertEqual(out[1]["ld"], 160.0)


class TestCli(unittest.TestCase):
    def test_pool_without_out_errors(self):
        with self.assertRaises(SystemExit):
            g.main(["--pool", "x.json"])


if __name__ == "__main__":
    unittest.main()

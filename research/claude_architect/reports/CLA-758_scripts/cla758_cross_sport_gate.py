"""CLA-758 cross-sport layer over the CLA-715 G715 gate (research / shadow only).

UNEXECUTED PROTOTYPE. python3 needed approval in the Claude Architect runner, so
nothing here has been run. Every number in the CLA-758 report comes from inline jq.

What it adds on top of `cla715_niche_live_gate.evaluate` (schema cla715.niche_live_gate.v2):
  * a per-sport config table (injury/lineup source, near-tip window, same-game cap),
  * shadow-only flags that are sport specific (NHL near-puck-drop, NFL same-game
    *PROT floor concentration, missing injury source),
  * a ticket audit that prints same-game concentration and expected misses per sport.

It NEVER changes p_leg (= Kalshi mid, 0.85 cap in play) and NEVER adds a leg.
selection_effect stays "none_shadow_only". No orders, no RFQs, no network calls.
"""
from __future__ import annotations

import importlib.util
import os
import unittest
from typing import Any, Dict, List

SCHEMA = "cla758.cross_sport_gate.v1"
_HERE = os.path.dirname(os.path.abspath(__file__))
_G715_PATH = os.path.join(_HERE, "..", "CLA-715_scripts", "cla715_niche_live_gate.py")


def _load_g715():
    spec = importlib.util.spec_from_file_location("cla715_gate", _G715_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


# Per-sport configuration. Evidence tiers: A = placed-leg replay with >= 50 games,
# B = placed legs but < 10 games, C = no placed legs (design only).
SPORT_CFG: Dict[str, Dict[str, Any]] = {
    "nba": {"tier": "A", "inj_source": "espn_nba_injuries+official_pdf", "near_tip_min": None,
            "max_prot_floors_per_game": None, "quote_path": True},
    "nhl": {"tier": "A", "inj_source": "goalie_confirmation+espn_nhl_injuries", "near_tip_min": 30,
            "max_prot_floors_per_game": None, "quote_path": True},
    "nfl": {"tier": "B", "inj_source": "espn_nfl_inactives_90min", "near_tip_min": None,
            "max_prot_floors_per_game": 6, "quote_path": False},
    "ncaab": {"tier": "A", "inj_source": "espn_cbb_injuries", "near_tip_min": None,
              "max_prot_floors_per_game": None, "quote_path": True},   # live-excluded anyway
    "ncaaf": {"tier": "B", "inj_source": "bowl_opt_out_list", "near_tip_min": None,
              "max_prot_floors_per_game": 6, "quote_path": False},
    "mlb": {"tier": "C", "inj_source": "confirmed_lineup+probable_pitcher", "near_tip_min": None,
            "max_prot_floors_per_game": None, "quote_path": False},
}


def evaluate_cross_sport(x: Dict[str, Any], g715=None) -> Dict[str, Any]:
    """x = cla715.gate_input.v1 plus optional `inj_source_ok` (bool) and `lineup_confirmed` (bool)."""
    g715 = g715 or _load_g715()
    row = dict(g715.evaluate(x))
    sport = (x.get("sport") or "").lower()
    cfg = SPORT_CFG.get(sport)
    flags = dict(row.get("flags", {}))
    lead_min = None
    if x.get("tip") is not None and x.get("now") is not None:
        lead_min = round((x["tip"] - x["now"]) / 60.0, 1)
    # Diagnostic only: the -12.7 pp between-ticket gap failed the within-ticket check
    # (+7.8 pp on the same ticket), so score it within ticket and never as a rule.
    flags["NEAR_TIP_NHL_SHADOW"] = bool(
        cfg and cfg["near_tip_min"] is not None and lead_min is not None
        and 0 <= lead_min < cfg["near_tip_min"]
    )
    # A prop whose sport has no wired injury/lineup source can never PASS on that check;
    # G715 already HOLDs on inj_now == None. This flag says *why* (source missing vs player listed).
    flags["INJ_SOURCE_MISSING"] = bool(x.get("is_prop") and x.get("inj_source_ok") is False)
    flags["MLB_LINEUP_UNCONFIRMED"] = bool(sport == "mlb" and x.get("is_prop") and not x.get("lineup_confirmed"))
    flags["NO_QUOTE_PATH_SPORT"] = bool(cfg and not cfg["quote_path"])  # steam / quote age not evaluable
    row.update({
        "schema": SCHEMA,
        "g715_schema": row.get("schema"),
        "sport_tier": cfg["tier"] if cfg else None,
        "inj_source": cfg["inj_source"] if cfg else None,
        "lead_min": lead_min,
        "flags": flags,
        "selection_effect": "none_shadow_only",
    })
    return row


def ticket_audit_cross_sport(rows: List[Dict[str, Any]], stake_usd: float, builder: str = "kalshi",
                             g715=None) -> Dict[str, Any]:
    g715 = g715 or _load_g715()
    t = dict(g715.ticket_audit(rows, stake_usd, builder))
    by_game: Dict[str, Dict[str, int]] = {}
    exp_miss_by_sport: Dict[str, float] = {}
    for r in rows:
        game = (r.get("leg") or "").split("-")[1] if "-" in (r.get("leg") or "") else None
        g = by_game.setdefault(str(game), {"legs": 0, "prot_floors": 0})
        g["legs"] += 1
        if r.get("side") == "yes" and "PROT" in (r.get("leg") or ""):
            g["prot_floors"] += 1
        if r.get("p_leg") is not None:
            s = r.get("sport") or "?"
            exp_miss_by_sport[s] = round(exp_miss_by_sport.get(s, 0.0) + (1 - r["p_leg"]), 4)
    over_cap = []
    for game, g in by_game.items():
        sport = next((r.get("sport") for r in rows if game in (r.get("leg") or "")), None)
        cap = SPORT_CFG.get(sport or "", {}).get("max_prot_floors_per_game")
        if cap is not None and g["prot_floors"] > cap:
            over_cap.append({"game": game, "prot_floors": g["prot_floors"], "cap": cap})
    t.update({
        "schema": SCHEMA + ".ticket",
        "same_game_prot_floors_max": max((g["prot_floors"] for g in by_game.values()), default=0),
        "prot_floor_cap_breaches_shadow": over_cap,   # print only; Blaine sets caps
        "expected_misses_by_sport": exp_miss_by_sport,
        "near_tip_nhl_count": sum(1 for r in rows if r.get("flags", {}).get("NEAR_TIP_NHL_SHADOW")),
        "inj_source_missing_count": sum(1 for r in rows if r.get("flags", {}).get("INJ_SOURCE_MISSING")),
    })
    return t


class CrossSportTest(unittest.TestCase):
    def setUp(self):
        self.g = _load_g715()
        self.base = {"leg": "KXNHLPTS-26DEC30AAABBB-AAAX1-2:no", "sport": "nhl", "market": "KXNHLPTS",
                     "side": "no", "is_prop": True, "is_prot": False, "now": 1_000_000, "tip": 1_000_000 + 20 * 60,
                     "ask": 0.90, "bid": 0.88, "ask_submit": 0.90, "quote_t": 1_000_000, "mid_prev": None,
                     "mid_prev_t": None, "model_p": None, "model_t": None, "inj_first": "not listed",
                     "inj_now": "not listed", "inj_change_t": None, "book_t": None, "book_move": None, "ctx": {}}

    def test_near_tip_nhl_flag_only(self):
        r = evaluate_cross_sport(self.base, self.g)
        self.assertTrue(r["flags"]["NEAR_TIP_NHL_SHADOW"])
        self.assertEqual(r["p_leg"], 0.89)                 # p_leg is still the mid
        self.assertEqual(r["selection_effect"], "none_shadow_only")

    def test_nba_never_near_tip(self):
        x = dict(self.base, sport="nba", leg="KXNBAPTS-26DEC30AAABBB-AAAX1-2:no")
        self.assertFalse(evaluate_cross_sport(x, self.g)["flags"]["NEAR_TIP_NHL_SHADOW"])

    def test_nfl_prot_under_96_still_blocks(self):
        x = dict(self.base, sport="nfl", leg="KXNFLRECYDSPROT-26DEC30AAABBB-X-40:yes", side="yes",
                 is_prot=True, ask=0.86, bid=0.84, ask_submit=0.86, tip=self.base["now"] + 7200)
        r = evaluate_cross_sport(x, self.g)
        self.assertEqual(r["verdict"], "BLOCK")
        self.assertTrue(r["flags"]["NO_QUOTE_PATH_SPORT"])

    def test_mlb_lineup_flag(self):
        x = dict(self.base, sport="mlb", leg="KXMLBHITS-26APR01AAABBB-X-1:yes", side="yes", is_prot=True,
                 ask=0.97, bid=0.96, ask_submit=0.97, tip=self.base["now"] + 7200, lineup_confirmed=False)
        self.assertTrue(evaluate_cross_sport(x, self.g)["flags"]["MLB_LINEUP_UNCONFIRMED"])


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""CLA-902 (NFL-10, yards before contact, walk-forward pass 4) shadow tagger.

STATUS: NEVER EXECUTED. Python was refused in the runner that wrote this file
(2026-12-30), so nothing here has run, including the self-test. Run

    python3 ybc_pass4_shadow.py --selftest

before trusting any line of it. Every number in the CLA-902 report came from
the jq programs in README.md, not from this file.

What it is
----------
A standard-library prototype of the shadow rules the CLA-902 report registers.
It only writes tags. It never changes a probability, never adds a leg, never
moves a rung and never sets a stake above $0.00. The true yards-before-contact
column (PFR weekly advanced rushing) is still not in the repo, so the feature
is the stand-in used since CLA-136: yards per non-explosive carry.

Feature definitions (identical to stage_feat902.jq)
---------------------------------------------------
nonexp(car, yds, r10, r20) = (yds - 10*r10 - 10*r20, car - r10)
    r10 counts runs of 10+ yards (it includes the 20+ runs), r20 counts runs
    of 20+ yards. The first value is an upper bound on yards gained on
    non-explosive carries, the second is the number of such carries.
nx8   = sum(ny) / sum(nc) over the back's last 8 same-season games played
        before this game; None when those games hold fewer than 30 carries.
nxeb  = (sum(w*ny) + K*mu) / (sum(w*nc) + K) over every earlier game, with
        w = 1.0 same season, 0.5 previous season, 0.25 older; K = 100
        non-explosive carries; mu = league nx over all earlier seasons.

Shadow rules (tags only)
------------------------
BRK_LOW_EFF_V2          YES rushing yards, rung >= 75, tier low  -> SWITCH_PLAYER
NO_CEIL_HIGH_EFF        NO rushing yards, tier high              -> TAG
FLOOR_LOW_EFF_LOW_ITT   YES rushing yards, rung <= 60, tier low,
                        implied team total <= 20.0               -> TAG
FLOOR_HIGH_EFF_PREF     YES rushing yards, rung <= 60, tier high -> TAG (log only)
LINT_PLAYER_NO          any player NO leg (standing rule: no player NO
                        ceilings)                                -> tag only
LINT_YES_NOT_PROT       YES player prop that is not a protected market
                        (standing rule: *PROT on every YES prop) -> tag only

SWITCH_PLAYER means "pick a different player". It never means a tighter rung
on the same player.

History rows passed to nx8 / nxeb must hold only games that kicked off before
the game being rated. The functions sort them but cannot check that.
"""

from __future__ import annotations

import argparse
import json
import sys
import unittest
from datetime import datetime, timezone

SCHEMA = "cla902.nfl10_wf4.v1"

# nx8 tercile cuts for the 2026 season, taken from the 2022-2025 rows of the
# CLA-600 back-game panel (2,872 rows with nx8). Source: j902.jsonl cuts row.
CUTS_2026 = (3.1463, 3.6471)
# 2027 cuts must be recomputed from 2022-2026 rows before the first 2027 slate.

K_PRIOR = 100.0          # non-explosive carries of league-mean prior for nxeb
NX8_WINDOW = 8           # same-season games
NX8_MIN_CARRIES = 30
W_SAME, W_PREV, W_OLDER = 1.0, 0.5, 0.25
ITT_LOW = 20.0           # implied team total at or below this is "low"
BRK_RUNG_MIN = 75
FLOOR_RUNG_MAX = 60
RUSH_MARKET = "rush_yds"

ACTIONS = ("NONE", "TAG", "SWITCH_PLAYER")
_RANK = {a: i for i, a in enumerate(ACTIONS)}


# --------------------------------------------------------------------------
# features
# --------------------------------------------------------------------------

def nonexp(car, yds, r10, r20):
    """Return (non-explosive yards upper bound, non-explosive carries)."""
    return (yds - 10 * r10 - 10 * r20, car - r10)


def _sorted(history):
    return sorted(history, key=lambda g: (g["season"], g["week"]))


def _row_nonexp(g):
    return nonexp(g["car"], g["yds"], g.get("r10", 0), g.get("r20", 0))


def _nx8_window(history, season):
    same = [g for g in _sorted(history) if g["season"] == season]
    return same[-NX8_WINDOW:]


def nx8_carries(history, season):
    """Carries in the nx8 window (0 when the window is empty)."""
    return sum(g["car"] for g in _nx8_window(history, season))


def nx8(history, season):
    """Same-season last-8-game yards per non-explosive carry, or None."""
    win = _nx8_window(history, season)
    if sum(g["car"] for g in win) < NX8_MIN_CARRIES:
        return None
    ny = sum(_row_nonexp(g)[0] for g in win)
    nc = sum(_row_nonexp(g)[1] for g in win)
    if nc <= 0:
        return None
    return ny / nc


def _season_weight(game_season, season):
    if game_season == season:
        return W_SAME
    if game_season == season - 1:
        return W_PREV
    return W_OLDER


def nxeb_wnc(history, season):
    """Season-weighted non-explosive carries behind nxeb."""
    return sum(_season_weight(g["season"], season) * _row_nonexp(g)[1]
               for g in history)


def nxeb(history, season, mu, K=K_PRIOR):
    """Cross-season, shrunk yards per non-explosive carry.

    With no history it returns mu exactly.
    """
    wny = 0.0
    wnc = 0.0
    for g in history:
        w = _season_weight(g["season"], season)
        ny, nc = _row_nonexp(g)
        wny += w * ny
        wnc += w * nc
    return (wny + K * mu) / (wnc + K)


def tercile_cuts(values):
    """Return (lo, hi) = (sorted[n//3], sorted[2n//3]) over non-None values."""
    v = sorted(x for x in values if x is not None)
    n = len(v)
    if n < 3:
        raise ValueError("tercile_cuts needs at least 3 values")
    return (v[n // 3], v[(2 * n) // 3])


def eff_tier(nx8_value, cut_lo, cut_hi):
    """'thin' when nx8 is missing; a value equal to a cut is 'mid'."""
    if nx8_value is None:
        return "thin"
    if nx8_value < cut_lo:
        return "low"
    if nx8_value > cut_hi:
        return "high"
    return "mid"


# --------------------------------------------------------------------------
# rules
# --------------------------------------------------------------------------

def _raise_action(current, new):
    return new if _RANK[new] > _RANK[current] else current


def tag_leg(leg, ctx):
    """Return (tags, action) for one candidate leg. Tags only.

    leg: side ('yes'|'no'), market, rung, prot (bool),
         is_player_prop (bool, default True)
    ctx: eff_tier ('thin'|'low'|'mid'|'high'), itt (float or None)
    """
    tags = []
    action = "NONE"
    side = str(leg.get("side", "yes")).lower()
    market = leg.get("market")
    rung = leg.get("rung")
    is_player = leg.get("is_player_prop", True)
    tier = ctx.get("eff_tier", "thin")
    itt = ctx.get("itt")
    is_rush = market == RUSH_MARKET and rung is not None

    if is_rush and side == "yes" and rung >= BRK_RUNG_MIN and tier == "low":
        tags.append("BRK_LOW_EFF_V2")
        action = _raise_action(action, "SWITCH_PLAYER")

    if is_rush and side == "no" and tier == "high":
        tags.append("NO_CEIL_HIGH_EFF")
        action = _raise_action(action, "TAG")

    if (is_rush and side == "yes" and rung <= FLOOR_RUNG_MAX and tier == "low"
            and itt is not None and itt <= ITT_LOW):
        tags.append("FLOOR_LOW_EFF_LOW_ITT")
        action = _raise_action(action, "TAG")

    # Log-only label added by the main thread after the packaging pass
    # (report section 6.5 and 6.11). It never changes order, p or stake.
    if is_rush and side == "yes" and rung <= FLOOR_RUNG_MAX and tier == "high":
        tags.append("FLOOR_HIGH_EFF_PREF")
        action = _raise_action(action, "TAG")

    # Standing-rule lints. They add a tag and leave the action alone.
    if is_player and side == "no":
        tags.append("LINT_PLAYER_NO")
    if is_player and side == "yes" and not leg.get("prot", False):
        tags.append("LINT_YES_NOT_PROT")

    return tags, action


def _mid(leg):
    bid, ask = leg.get("bid"), leg.get("ask")
    if bid is not None and ask is not None:
        return (bid + ask) / 2.0
    return leg.get("mid")


def shadow_row(leg, ctx, now_utc):
    """One shadow line. model_p is copied through untouched; stake is $0.00."""
    tags, action = tag_leg(leg, ctx)
    if isinstance(now_utc, datetime):
        ts = now_utc.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    else:
        ts = str(now_utc)
    return {
        "schema": SCHEMA,
        "ts_utc": ts,
        "slate_date": leg.get("slate_date"),
        "game_id": leg.get("game_id"),
        "team": leg.get("team"),
        "opp": leg.get("opp"),
        "player_id": leg.get("player_id"),
        "player": leg.get("player"),
        "market": leg.get("market"),
        "rung": leg.get("rung"),
        "side": str(leg.get("side", "yes")).lower(),
        "prot": bool(leg.get("prot", False)),
        "features": {
            "nx8": ctx.get("nx8"),
            "nx8_carries": ctx.get("nx8_carries"),
            "nxeb": ctx.get("nxeb"),
            "nxeb_wnc": ctx.get("nxeb_wnc"),
            "cut_lo": ctx.get("cut_lo"),
            "cut_hi": ctx.get("cut_hi"),
            "eff_tier": ctx.get("eff_tier", "thin"),
            "itt": ctx.get("itt"),
            "ybc_src": "none",
        },
        "model_p": leg.get("model_p"),
        "ask": leg.get("ask"),
        "bid": leg.get("bid"),
        "mid": _mid(leg),
        "tags": tags,
        "action": action,
        "promoted": False,
        "stake_usd": 0.00,
        "result": None,
        "actual_yds": None,
    }


def build_ctx(history, season, mu, itt, cuts=CUTS_2026, K=K_PRIOR):
    """Convenience: features + tier for one back before one game."""
    v8 = nx8(history, season)
    lo, hi = cuts
    return {
        "nx8": v8,
        "nx8_carries": nx8_carries(history, season),
        "nxeb": nxeb(history, season, mu, K),
        "nxeb_wnc": nxeb_wnc(history, season),
        "cut_lo": lo,
        "cut_hi": hi,
        "eff_tier": eff_tier(v8, lo, hi),
        "itt": itt,
    }


# --------------------------------------------------------------------------
# self-test (never run; see module docstring)
# --------------------------------------------------------------------------

def _g(season, week, car, yds, r10=0, r20=0):
    return {"season": season, "week": week, "car": car, "yds": yds,
            "r10": r10, "r20": r20}


class SelfTest(unittest.TestCase):

    def test_nonexp_arithmetic(self):
        self.assertEqual(nonexp(20, 100, 3, 1), (60, 17))
        self.assertEqual(nonexp(10, 26, 0, 0), (26, 10))

    def test_nx8_thin_window_is_none(self):
        hist = [_g(2026, w, 5, 20) for w in range(1, 6)]      # 25 carries
        self.assertIsNone(nx8(hist, 2026))
        self.assertEqual(nx8_carries(hist, 2026), 25)
        self.assertEqual(eff_tier(nx8(hist, 2026), *CUTS_2026), "thin")

    def test_nx8_same_season_last_eight_only(self):
        hist = [_g(2025, 18, 30, 300)]                          # other season
        hist += [_g(2026, 1, 10, 100)]                          # ninth-last
        hist += [_g(2026, w, 10, 30) for w in range(2, 10)]     # last eight
        self.assertAlmostEqual(nx8(hist, 2026), 3.0)
        self.assertEqual(nx8_carries(hist, 2026), 80)

    def test_nxeb_season_weights(self):
        hist = [_g(2026, 1, 10, 40), _g(2025, 5, 10, 30), _g(2024, 5, 10, 20)]
        # wny = 40 + 15 + 5 = 60 ; wnc = 10 + 5 + 2.5 = 17.5
        self.assertAlmostEqual(nxeb_wnc(hist, 2026), 17.5)
        self.assertAlmostEqual(nxeb(hist, 2026, 3.5), (60 + 350.0) / 117.5)

    def test_nxeb_no_history_is_prior(self):
        self.assertAlmostEqual(nxeb([], 2026, 3.44), 3.44)

    def test_tercile_cuts(self):
        self.assertEqual(tercile_cuts([9, 1, 5, 3, 7, 2, 8, 4, 6]), (4, 7))
        self.assertEqual(tercile_cuts([None, 1, 2, 3]), (2, 3))
        with self.assertRaises(ValueError):
            tercile_cuts([1, None])

    def test_tier_boundaries(self):
        lo, hi = CUTS_2026
        self.assertEqual(eff_tier(None, lo, hi), "thin")
        self.assertEqual(eff_tier(lo - 0.0001, lo, hi), "low")
        self.assertEqual(eff_tier(lo, lo, hi), "mid")
        self.assertEqual(eff_tier(hi, lo, hi), "mid")
        self.assertEqual(eff_tier(hi + 0.0001, lo, hi), "high")

    def test_brk_low_eff_tag(self):
        leg = {"side": "yes", "market": "rush_yds", "rung": 100, "prot": True}
        tags, action = tag_leg(leg, {"eff_tier": "low", "itt": 24.0})
        self.assertEqual(tags, ["BRK_LOW_EFF_V2"])
        self.assertEqual(action, "SWITCH_PLAYER")
        for tier in ("mid", "high", "thin"):
            self.assertEqual(tag_leg(leg, {"eff_tier": tier}), ([], "NONE"))
        low_rung = dict(leg, rung=60)
        self.assertNotIn("BRK_LOW_EFF_V2",
                         tag_leg(low_rung, {"eff_tier": "low", "itt": 24.0})[0])

    def test_no_ceiling_tag_and_lint(self):
        leg = {"side": "no", "market": "rush_yds", "rung": 100, "prot": False}
        tags, action = tag_leg(leg, {"eff_tier": "high", "itt": 24.0})
        self.assertEqual(tags, ["NO_CEIL_HIGH_EFF", "LINT_PLAYER_NO"])
        self.assertEqual(action, "TAG")
        tags, action = tag_leg(leg, {"eff_tier": "low", "itt": 24.0})
        self.assertEqual(tags, ["LINT_PLAYER_NO"])
        self.assertEqual(action, "NONE")

    def test_floor_low_eff_low_itt_tag(self):
        leg = {"side": "yes", "market": "rush_yds", "rung": 40, "prot": True}
        self.assertEqual(tag_leg(leg, {"eff_tier": "low", "itt": 19.5}),
                         (["FLOOR_LOW_EFF_LOW_ITT"], "TAG"))
        self.assertEqual(tag_leg(leg, {"eff_tier": "low", "itt": 20.0}),
                         (["FLOOR_LOW_EFF_LOW_ITT"], "TAG"))
        self.assertEqual(tag_leg(leg, {"eff_tier": "low", "itt": 20.5}),
                         ([], "NONE"))
        self.assertEqual(tag_leg(leg, {"eff_tier": "low", "itt": None}),
                         ([], "NONE"))

    def test_floor_high_eff_pref_tag(self):
        leg = {"side": "yes", "market": "rush_yds", "rung": 25, "prot": True}
        self.assertEqual(tag_leg(leg, {"eff_tier": "high", "itt": 24.0}),
                         (["FLOOR_HIGH_EFF_PREF"], "TAG"))
        self.assertEqual(tag_leg(leg, {"eff_tier": "mid", "itt": 24.0}),
                         ([], "NONE"))
        self.assertEqual(tag_leg(dict(leg, rung=75), {"eff_tier": "high"}),
                         ([], "NONE"))

    def test_yes_not_prot_lint(self):
        leg = {"side": "yes", "market": "rush_yds", "rung": 25, "prot": False}
        self.assertEqual(tag_leg(leg, {"eff_tier": "mid", "itt": 24.0}),
                         (["LINT_YES_NOT_PROT"], "NONE"))
        game_line = {"side": "no", "market": "total", "rung": 60.5,
                     "prot": False, "is_player_prop": False}
        self.assertEqual(tag_leg(game_line, {"eff_tier": "high"}),
                         ([], "NONE"))

    def test_shadow_row_never_raises_p_or_stake(self):
        now = datetime(2027, 1, 3, 18, 0, 0, tzinfo=timezone.utc)
        for tier in ("thin", "low", "mid", "high"):
            for side in ("yes", "no"):
                for rung in (25, 60, 75, 100, 125):
                    leg = {"side": side, "market": "rush_yds", "rung": rung,
                           "prot": side == "yes", "model_p": 0.9123,
                           "bid": 0.90, "ask": 0.94, "game_id": "G",
                           "player": "X"}
                    row = shadow_row(leg, {"eff_tier": tier, "itt": 18.0}, now)
                    self.assertEqual(row["model_p"], 0.9123)
                    self.assertEqual(row["stake_usd"], 0.0)
                    self.assertFalse(row["promoted"])
                    self.assertIn(row["action"], ACTIONS)
                    self.assertEqual(row["schema"], SCHEMA)
                    self.assertEqual(row["features"]["ybc_src"], "none")
                    self.assertAlmostEqual(row["mid"], 0.92)
                    self.assertIsNone(row["result"])
                    self.assertIsNone(row["actual_yds"])
                    self.assertEqual(row["ts_utc"], "2027-01-03T18:00:00Z")

    def test_build_ctx(self):
        hist = [_g(2026, w, 12, 36) for w in range(1, 9)]       # nx8 = 3.0
        ctx = build_ctx(hist, 2026, 3.44, 19.0)
        self.assertEqual(ctx["eff_tier"], "low")
        self.assertEqual(ctx["nx8_carries"], 96)
        self.assertAlmostEqual(ctx["nxeb"], (288 + 344.0) / 196.0)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def _run(args):
    now = datetime.now(timezone.utc)
    out = open(args.out, "w") if args.out else sys.stdout
    try:
        with open(args.legs) as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                row = shadow_row(rec["leg"], rec.get("ctx", {}), now)
                out.write(json.dumps(row, sort_keys=True) + "\n")
    finally:
        if args.out:
            out.close()
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true",
                    help="run the unit tests and exit")
    ap.add_argument("--legs",
                    help='JSONL of {"leg": {...}, "ctx": {...}} objects')
    ap.add_argument("--out",
                    help="shadow JSONL path; stdout when omitted")
    args = ap.parse_args(argv)
    if args.selftest:
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(SelfTest)
        res = unittest.TextTestRunner(verbosity=2).run(suite)
        return 0 if res.wasSuccessful() else 1
    if not args.legs:
        ap.error("give --selftest or --legs")
    return _run(args)


if __name__ == "__main__":
    sys.exit(main())

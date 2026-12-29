"""cla576_booster_engine_v2.py -- research prototype, NEVER EXECUTED (python3 refused in this runner).

Shadow-only all-sport booster engine. Reads a pool JSONL of quotes and writes shadow leg and
ticket rows. No network, no database, no orders, no RFQs. Every stake is $0.00.

Changes from the CLA-550 prototype (defects D1-D11 in the CLA-576 report, section 6):
  D1  exposure unit (ukey) is built from player id / game key, so the copy cap is enforced
  D2  team caps on NO ceilings use the leg's team field (required for props)
  D3  quote width is compared in integer cents (an exact 5c width was rejected by float error)
  D4  winning-side moneyline YES at 82c+ is an admitted anchor (standing order), not "class_not_listed"
  D5  98c+ boosters get a named watch reason (CLA-550 blocked them only through the 82-97c range check),
      and every 99-100c leg, anchors included, carries the maker-flight warning CLA-550 specified but never coded
  D6  a missing or zero bid is a reason, not a crash
  D7  team totals use the team sigma (NBA 11.47), not the game sigma (17.45)
  D8  base table extended to k = 0.5..2.0 (placed NBA rungs sit at median k 1.09)
  D9  NHL and MLB use a line-keyed empirical table (parity), not a sigma multiple
  D10 the same player is never re-entered on a tighter rung once his safest rung is used or capped
  D11 Dabble writer asserts exactly 16 legs; grader refuses outcomes dated 2026-12-27+
Usage (when Python is available):  python3 cla576_booster_engine_v2.py pool.jsonl out.jsonl
Tests:                             python3 -m unittest cla576_booster_engine_v2
"""
import json
import math
import sys
import unittest

CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_EXCLUDED = {"ncaab"}
HOLDOUT_FIRST_DATE = "2026-12-27"
PROT_SPORTS = {"nba", "nfl"}
TEAMCAP = {"nba": 6, "nfl": 3, "nhl": 1, "ncaaf": 1, "mlb": 1, "ncaab": 0}

# Walk-forward sigma of (final - close); team sigma measured for NBA only (b1, 59 legs' priors).
SIGMA_GAME = {"nba": 17.44, "nfl": 13.19, "ncaab": 16.75, "ncaaf": 14.65}
SIGMA_TEAM = {"nba": 11.47}
# b4: k -> (P(NO Over hits), P(YES floor hits)), strictly earlier games, through 2026-12-26.
K_TABLE = {
    "nba":   {0.5: (0.692, 0.681), 0.75: (0.757, 0.772), 1.0: (0.837, 0.878), 1.25: (0.913, 0.932), 1.5: (0.947, 0.962), 2.0: (0.981, 0.989)},
    "nfl":   {0.5: (0.704, 0.696), 0.75: (0.769, 0.782), 1.0: (0.837, 0.854), 1.25: (0.888, 0.914), 1.5: (0.920, 0.950), 2.0: (0.966, 0.988)},
    "ncaab": {0.5: (0.688, 0.689), 0.75: (0.792, 0.780), 1.0: (0.852, 0.846), 1.25: (0.900, 0.908), 1.5: (0.934, 0.939), 2.0: (0.974, 0.984)},
    "ncaaf": {0.5: (0.671, 0.693), 0.75: (0.784, 0.753), 1.0: (0.861, 0.857), 1.25: (0.896, 0.926), 1.5: (0.948, 0.957), 2.0: (0.987, 1.000)},
}
# Line-keyed empirical CDF P(T <= t) for parity sports (NHL 4,535 games 2023-26; MLB 6,352 games 2023-Aug 2025).
# POOLED values. Before any shadow run, replace with a trailing 60-day table shrunk toward these values with
# weight n/(n+300): NHL P(T<=9) was 0.911 on Nov 27-Dec 21, 2026 (190 games), against 0.926 pooled (CLA-576 4.4).
LINE_CDF = {
    "nhl": {5: 0.435, 6: 0.546, 7: 0.749, 8: 0.824, 9: 0.926, 10: 0.952, 11: 0.985, 12: 0.993, 13: 0.998},
    "mlb": {5: 0.248, 6: 0.320, 7: 0.432, 8: 0.505, 9: 0.606, 10: 0.671, 11: 0.744, 12: 0.793, 13: 0.852, 14: 0.886, 15: 0.915},
}
SPORT_PREFIX = (("KXNCAAMB", "ncaab"), ("KXNCAAF", "ncaaf"), ("KXNBA", "nba"),
                ("KXNFL", "nfl"), ("KXNHL", "nhl"), ("KXMLB", "mlb"))


def sport_of(series):
    s = (series or "").upper()
    for pre, sp in SPORT_PREFIX:
        if s.startswith(pre):
            return sp
    return None


def classify(series, side, is_player_prop):
    s = series.upper()
    if s.endswith("PROT"):
        return "B4_prot_yes" if side == "yes" else "B4_prot_no"
    if "TOTAL" in s:                     # before prop checks: TOTALPRECISE contains "REC"
        return "B1_total_no" if side == "no" else "B1y_total_yes"
    if "SPREAD" in s:
        return "B2_spread_no" if side == "no" else "B2y_spread_yes"
    if is_player_prop:
        return "B3_prop_no" if side == "no" else "B5_unprot_yes"
    return "B0_ml_" + side


def cents(x):
    return int(round(x * 100))


def interp_k(sport, k, side_idx):
    tab = K_TABLE.get(sport)
    if tab is None or k is None:
        return None
    ks = sorted(tab)
    if k < ks[0]:
        return None
    if k >= ks[-1]:
        return tab[ks[-1]][side_idx]
    for lo, hi in zip(ks, ks[1:]):
        if lo <= k <= hi:
            w = (k - lo) / (hi - lo)
            return tab[lo][side_idx] * (1 - w) + tab[hi][side_idx] * w
    return None


def line_base(sport, line, side):
    """P(NO Over `line` hits) = P(T <= line - 0.5); YES floor = 1 - P(T <= line - 0.5)."""
    cdf = LINE_CDF.get(sport)
    top = int(math.floor(line))          # half-integer line: NO wins iff T <= floor(line)
    if cdf is None or top not in cdf:
        return None
    return cdf[top] if side == "no" else 1 - cdf[top]


def ukey_of(q, comp):
    if comp in ("B3_prop_no", "B4_prot_yes", "B4_prot_no", "B5_unprot_yes"):
        return "player|" + str(q.get("player_id") or q.get("player") or q["ticker"])
    if comp.startswith("B1"):
        tm = q.get("team")
        return q["game"] + ("|teamtotal|" + tm if tm else "|total")
    if comp.startswith("B2") or comp.startswith("B0"):
        return q["game"] + "|margin"
    return q["ticker"]


def score_leg(q):
    sp = sport_of(q.get("series"))
    if sp not in CORE6:
        return None
    comp = classify(q["series"], q["side"], q.get("is_player_prop", False))
    reasons, monitors = [], []
    ask, bid = q.get("ask"), q.get("bid")
    if ask is None or not (0 < ask < 1):
        return None
    if not bid or bid <= 0:
        reasons.append("no_bid")
        mid, width_c = ask, None
    else:
        mid, width_c = (ask + bid) / 2, cents(ask) - cents(bid)
    p_leg = min(mid, 0.965) if comp == "B3_prop_no" else mid
    row = {"schema": "cla576.booster_engine.sport_leg.v2", "slate_date": q.get("slate_date"),
           "sport": sp, "comp": comp, "ticker": q["ticker"], "side": q["side"], "game": q["game"],
           "team": q.get("team"), "ukey": ukey_of(q, comp), "rung_rank": q.get("rung_rank"),
           "ask": ask, "bid": bid, "mid": round(mid, 4), "width_c": width_c, "p_leg": round(p_leg, 4),
           "keep_ratio": round(math.log(ask) / math.log(mid), 4) if 0 < mid < 1 else None,
           "tail_pool": "NCAAB" if sp == "ncaab" else "PRO",
           "k_basis": None, "sigma_kind": None, "k_rung": None, "p_base": None, "base_gap": None,
           "parity_top": None, "stake_usd": 0.00, "y": None}
    if comp in ("B1_total_no", "B1y_total_yes") and q.get("line") is not None:
        side = "no" if comp == "B1_total_no" else "yes"
        if sp in LINE_CDF and not q.get("team"):
            base = line_base(sp, q["line"], side)
            top = int(math.floor(q["line"]))
            row.update(k_basis="line_table", p_base=base, parity_top="odd" if top % 2 else "even")
        elif q.get("close_total") is not None:
            sig = SIGMA_TEAM.get(sp) if q.get("team") else SIGMA_GAME.get(sp)
            if sig:
                k = (q["line"] - q["close_total"]) / sig
                base = interp_k(sp, k if side == "no" else -k, 0 if side == "no" else 1) if not q.get("team") or sp == "nba" else None
                row.update(k_basis="sigma", sigma_kind="team" if q.get("team") else "game",
                           k_rung=round(k, 3), p_base=base)
        if row["p_base"] is not None:
            row["base_gap"] = round(row["p_base"] - mid, 4)
            monitors.append("base_gap_monitor_only")
    # Admission rules (CLA-550 6.2 plus v2 fixes)
    if sp in LIVE_EXCLUDED:
        reasons.append("ncaab_live_excluded")
    if width_c is not None and width_c > 5:
        reasons.append("width_over_5c")
    if comp in ("B1_total_no", "B3_prop_no") and cents(ask) >= 98:
        reasons.append("watch_98c_plus")          # boosters only (CLA-550 rule 2); anchors keep the warning below
    if cents(ask) >= 99:
        monitors.append("maker_flight_risk")
    if comp in ("B1_total_no", "B3_prop_no") and not (82 <= cents(ask) <= 97):
        reasons.append("ask_outside_82_97")
    if comp == "B5_unprot_yes":
        reasons.append("unprotected_yes_prop")
    if comp == "B4_prot_yes":
        if sp not in PROT_SPORTS:
            reasons.append("no_prot_series")
        elif cents(ask) < 96:
            reasons.append("prot_yes_under_96c")
    if comp == "B4_prot_no":
        reasons.append("prot_no_side_not_listed")
    if comp == "B0_ml_yes" and cents(ask) < 82:
        reasons.append("anchor_under_82c")
    if comp in ("B0_ml_no", "B2_spread_no", "B1y_total_yes", "B2y_spread_yes"):
        reasons.append("shadow_only_class")
    if comp == "B3_prop_no" and not q.get("team"):
        reasons.append("prop_missing_team")
    if sp == "nhl" and q.get("goalie_status") not in (None, "confirmed"):
        monitors.append("goalie_unconfirmed")
    for v in q.get("veto", []):
        reasons.append("veto:" + v)
    row.update(admit=not reasons, reasons=reasons, monitors=monitors)
    return row


def assemble(legs, prior_exposure=None, max_legs=10, budget=0.69, wave_label="W1"):
    """prior_exposure: {ukey: count already used in earlier waves}. Cap is 1 per unit per wave.
    For each player only the safest admitted rung (lowest rung_rank, then highest p_leg) is eligible;
    if that unit is capped the player is skipped -- never re-entered on a tighter rung (D10)."""
    prior_exposure = prior_exposure or {}
    best = {}
    for l in legs:
        if not l["admit"]:
            continue
        key = l["ukey"]
        cur = best.get(key)
        rank = (l.get("rung_rank") if l.get("rung_rank") is not None else 99, -l["p_leg"])
        if cur is None or rank < cur[0]:
            best[key] = (rank, l)
    pool = sorted((v[1] for v in best.values()), key=lambda l: (-(l["keep_ratio"] or 0), -l["p_leg"]))
    ticket, game_level, team_n, exp_miss = [], set(), {}, 0.0
    for l in pool:
        if prior_exposure.get(l["ukey"], 0) >= 1:
            continue                                   # switch player: the whole unit is skipped
        if l["comp"] == "B1_total_no" and l["game"] in game_level:
            continue
        if l["comp"] == "B3_prop_no":
            t = (l["sport"], l["team"])
            if team_n.get(t, 0) >= TEAMCAP[l["sport"]]:
                continue
        if exp_miss + (1 - l["p_leg"]) > budget + 1e-9:
            continue
        ticket.append(l)
        exp_miss += 1 - l["p_leg"]
        if l["comp"] == "B1_total_no":
            game_level.add(l["game"])
        if l["comp"] == "B3_prop_no":
            t = (l["sport"], l["team"])
            team_n[t] = team_n.get(t, 0) + 1
        if len(ticket) >= max_legs:
            break
    yes_props = [l for l in ticket if l["comp"] in ("B4_prot_yes", "B5_unprot_yes")]
    return {"schema": "cla576.booster_engine.ticket.v2", "wave_label": wave_label,
            "legs": [l["ticker"] + ":" + l["side"] for l in ticket], "n_legs": len(ticket),
            "n_games": len({l["game"] for l in ticket}),
            "comps": {c: sum(1 for l in ticket if l["comp"] == c) for c in sorted({l["comp"] for l in ticket})},
            "exp_misses": round(exp_miss, 3),
            "p_all_hit_indep": round(math.prod(l["p_leg"] for l in ticket), 4) if ticket else None,
            "posted_mult": round(1 / math.prod(l["ask"] for l in ticket), 3) if ticket else None,
            "prot_compliant": all(l["comp"] == "B4_prot_yes" for l in yes_props),
            "protected_picks_required": True, "stake_usd": 0.00}


def dabble16(slate_date, legs, nhl_goalie_gate_passed):
    if len(legs) != 16:
        raise ValueError("Dabble slip must have exactly 16 legs, got %d" % len(legs))
    if any(l.get("sport") == "nhl" for l in legs) and not nhl_goalie_gate_passed:
        raise ValueError("NHL legs need the goalie gate (about 2:30 PM PT)")
    return {"schema": "cla576.booster_engine.dabble16.v2", "slate_date": slate_date, "n_legs": 16,
            "legs": legs, "exp_hits": round(sum(l["p"] for l in legs), 3),
            "nhl_goalie_gate_passed": nhl_goalie_gate_passed}


def grade(row, outcome, outcome_date, holdout_open=False):
    if outcome_date >= HOLDOUT_FIRST_DATE and not holdout_open:
        raise PermissionError("holdout sealed: Blaine must open it")
    row = dict(row)
    row["y"] = int(outcome)
    return row


if __name__ == "__main__" and len(sys.argv) == 3:
    rows = [r for r in (score_leg(json.loads(x)) for x in open(sys.argv[1])) if r]
    with open(sys.argv[2], "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
        f.write(json.dumps(assemble(rows)) + "\n")


# ---------------------------------------------------------------- tests (never run)
def _q(**kw):
    base = {"series": "KXNHLTOTAL", "ticker": "KXNHLTOTAL-26DEC20AAABBB-10", "side": "no",
            "game": "26DEC20AAABBB", "ask": 0.91, "bid": 0.89, "line": 9.5}
    base.update(kw)
    return base


class EngineTests(unittest.TestCase):
    def test_exact_5c_width_admitted(self):                       # D3
        r = score_leg(_q(ask=0.94, bid=0.89))
        self.assertNotIn("width_over_5c", r["reasons"])

    def test_6c_width_blocked(self):
        self.assertIn("width_over_5c", score_leg(_q(ask=0.94, bid=0.88))["reasons"])

    def test_ncaab_always_blocked(self):
        r = score_leg(_q(series="KXNCAAMBTOTAL", ticker="KXNCAAMBTOTAL-X-150", line=149.5, close_total=140))
        self.assertIn("ncaab_live_excluded", r["reasons"])

    def test_prot_95c_blocked_96c_admitted(self):
        p = dict(series="KXNBAPTSPROT", ticker="KXNBAPTSPROT-X-P1-10", side="yes", player_id="p1", line=None)
        self.assertIn("prot_yes_under_96c", score_leg(_q(ask=0.95, bid=0.93, **p))["reasons"])
        self.assertTrue(score_leg(_q(ask=0.96, bid=0.94, **p))["admit"])

    def test_unprotected_yes_blocked(self):
        r = score_leg(_q(series="KXNBAPTS", ticker="KXNBAPTS-X-P1-10", side="yes", is_player_prop=True, player_id="p1", team="BOS", line=None))
        self.assertIn("unprotected_yes_prop", r["reasons"])

    def test_ml_anchor_admitted(self):                               # D4
        r = score_leg(_q(series="KXNBAGAME", ticker="KXNBAGAME-X-BOS", side="yes", ask=0.86, bid=0.84, line=None))
        self.assertEqual(r["comp"], "B0_ml_yes")
        self.assertTrue(r["admit"])

    def test_nhl_line_table_parity(self):                            # D9
        r = score_leg(_q())
        self.assertEqual(r["k_basis"], "line_table")
        self.assertAlmostEqual(r["p_base"], 0.926)
        self.assertEqual(r["parity_top"], "odd")

    def test_team_total_uses_team_sigma(self):                       # D7
        r = score_leg(_q(series="KXNBATEAMTOTAL", ticker="KXNBATEAMTOTAL-X-BOS130", line=129.5, close_total=116.0, team="BOS"))
        self.assertEqual(r["sigma_kind"], "team")
        self.assertAlmostEqual(r["k_rung"], round(13.5 / 11.47, 3))

    def test_no_bid_is_reason_not_crash(self):                       # D6
        self.assertIn("no_bid", score_leg(_q(bid=None))["reasons"])

    def test_98c_watch_only(self):                                   # D5
        self.assertIn("watch_98c_plus", score_leg(_q(ask=0.98, bid=0.96))["reasons"])

    def test_switch_player_never_tighter_rung(self):                 # D1, D10
        mk = lambda rank, ask, bid: score_leg(_q(series="KXNBAREB", ticker="KXNBAREB-X-P1-%d" % rank, is_player_prop=True,
                                                    player_id="p1", team="BOS", ask=ask, bid=bid, line=None, rung_rank=rank))
        safe, tight = mk(1, 0.95, 0.93), mk(2, 0.90, 0.88)
        other = score_leg(_q(series="KXNBAREB", ticker="KXNBAREB-X-P2-1", is_player_prop=True, player_id="p2",
                             team="BOS", ask=0.92, bid=0.90, line=None, rung_rank=1))
        t = assemble([safe, tight, other], prior_exposure={"player|p1": 1})
        self.assertEqual(t["legs"], ["KXNBAREB-X-P2-1:no"])

    def test_nhl_team_cap_one(self):                                 # D2
        legs = [score_leg(_q(series="KXNHLPTS", ticker="KXNHLPTS-X-P%d-2" % i, is_player_prop=True, player_id="p%d" % i,
                             team="BOS", line=None)) for i in range(3)]
        self.assertEqual(assemble(legs)["n_legs"], 1)

    def test_dabble_16_only(self):
        legs = [{"p": 0.8, "sport": "nba"}] * 15
        with self.assertRaises(ValueError):
            dabble16("2026-12-20", legs, True)
        self.assertEqual(dabble16("2026-12-20", legs + [{"p": 0.8, "sport": "nba"}], True)["n_legs"], 16)

    def test_holdout_sealed(self):
        with self.assertRaises(PermissionError):
            grade({"y": None}, 1, "2026-12-27")

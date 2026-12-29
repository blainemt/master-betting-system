"""CLA-723 leg-selection rules v1 (schema "cla723.leg_rules.v1").

UNEXECUTED: python3 needed approval in the CLA-723 runner, so neither this
module nor its unittest suite has been run. It is a port of the rule logic
that the jq stages in programs/ executed (n9_worked_example_dec26.jq for the
vetoes, n5_ladder_feasibility.jq for the kappa builder, n3_dabble_caps.jq for
Dabble 16). Run `python3 cla723_leg_rules.py` to execute the tests.

Research / shadow only. Nothing here places orders, sends RFQs or reads any
database. Stakes, where they appear, are dollars.

Every threshold is compared in integer half-cents: hc(p) = round(p * 200).
"""
import math
import unittest

SCHEMA = "cla723.leg_rules.v1"
CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_EXCLUDED = {"ncaab"}
NCAAB_SERIES_PREFIXES = ("KXNCAAMB", "KXNCAAB", "KXCBB")

HC_MIN_BID = 60          # bid under 30c: anchor on the ask
HC_MAX_WIDTH = 10        # width over 5c: veto
HC_PROT_MIN_ASK = 192    # *PROT YES ask must be 96c+
HC_FILLER_ASK = 196      # ask 98c+: filler veto
HC_RESCREEN_MOVE = 4     # mid moved 2c+ since screen: re-screen on the current mid
QUOTE_MAX_AGE_S = 15 * 60
DABBLE_LO_HC, DABBLE_HI_HC = 170, 194   # Dabble band 0.85-0.97


def hc(p):
    """Integer half-cents. round() is banker's rounding on exact .5, so add a
    tiny epsilon to keep 0.9625 -> 193 the same way jq round does."""
    return int(math.floor(p * 200 + 0.5 + 1e-9))


def is_prot_series(series):
    # Test the series suffix, never a ticker substring (player Protas trap).
    return bool(series) and series.upper().endswith("PROT")


def norm_player(name):
    return " ".join((name or "").lower().replace(".", "").split())


def player_key(leg):
    return (leg.get("sport"), leg.get("game_key"), norm_player(leg.get("player")))


def kappa(mid, ask):
    """Multiplier bought per unit of log-probability spent: ln(ask)/ln(mid)."""
    if not (0 < mid < 1 and 0 < ask < 1):
        return None
    return math.log(ask) / math.log(mid)


def evaluate_leg(leg, now, floor):
    """Return a row with action ADMIT / VETO / HOLD, every code recorded.

    leg keys: sport, series, ticker, side ('yes'|'no'), is_prop, player, stat,
    game_key, team, bid, ask, quote_t (epoch s), phase ('pregame'|'live'|None),
    injury_found (True/False/None; props only), mid_screen (optional float).
    """
    codes, holds = [], []
    sport = (leg.get("sport") or "").lower()
    series = (leg.get("series") or "").upper()
    if sport not in CORE6:
        codes.append("V_SCOPE")
    if sport in LIVE_EXCLUDED or series.startswith(NCAAB_SERIES_PREFIXES):
        codes.append("V_NCAAB")

    bid, ask = leg.get("bid"), leg.get("ask")
    mid = width = None
    anchor = None
    if ask is None or bid is None or ask <= 0 or ask >= 1 or bid <= 0:
        codes.append("V_NO_QUOTE")
    else:
        hb, ha = hc(bid), hc(ask)
        width = ha - hb
        if width < 0:
            codes.append("V_CROSSED")
        elif width > HC_MAX_WIDTH:
            codes.append("V_WIDE")
        elif hb < HC_MIN_BID:
            mid, anchor = ask, "ask"
        else:
            mid, anchor = (bid + ask) / 2.0, "mid"

    qt = leg.get("quote_t")
    if qt is None or qt > now + 60 or now - qt > QUOTE_MAX_AGE_S:
        holds.append("HOLD_REQUOTE")

    phase = leg.get("phase")
    if phase == "live":
        codes.append("V_INPLAY")
    elif phase != "pregame":
        holds.append("HOLD_PHASE_UNKNOWN")

    rescreen = False
    if mid is not None:
        if hc(mid) < hc(floor):
            codes.append("V_BELOW_FLOOR")
        ms = leg.get("mid_screen")
        if ms is not None and abs(hc(ms) - hc(mid)) >= HC_RESCREEN_MOVE:
            rescreen = True  # floor already re-applied on the current mid; no offset
        if hc(ask) >= HC_FILLER_ASK:
            codes.append("V_98C_FILLER")

    if leg.get("is_prop") and leg.get("side") == "yes":
        if not is_prot_series(series):
            codes.append("V_YES_PROP_NOT_PROT")
        elif ask is not None and 0 < ask < 1 and hc(ask) < HC_PROT_MIN_ASK:
            codes.append("V_PROT_UNDER_96")

    if leg.get("is_prop"):
        inj = leg.get("injury_found")
        if inj is False:
            codes.append("V_NOT_FOUND")
        elif inj is None:
            holds.append("HOLD_INJURY")

    action = "VETO" if codes else ("HOLD" if holds else "ADMIT")
    return {
        "schema": SCHEMA, "ticker": leg.get("ticker"), "side": leg.get("side"),
        "sport": sport, "player_key": list(player_key(leg)),
        "stat": leg.get("stat"), "team": leg.get("team"),
        "game_key": leg.get("game_key"), "is_prop": bool(leg.get("is_prop")),
        "action": action, "codes": codes + holds, "anchor": anchor,
        "p_leg": mid, "hc_p_leg": hc(mid) if mid is not None else None,
        "ask": ask, "width_hc": width,
        "kappa": kappa(mid, ask) if mid is not None else None,
        "rescreen": rescreen,
    }


def mark_tighter_rungs(rows):
    """Among ADMIT rows of one (player_key, stat, side), keep the safest rung
    (highest p_leg); every other rung gets V_TIGHTER_RUNG."""
    groups = {}
    for r in rows:
        if r["action"] == "ADMIT" and r["is_prop"]:
            k = (tuple(r["player_key"]), r["stat"], r["side"])
            groups.setdefault(k, []).append(r)
    for grp in groups.values():
        grp.sort(key=lambda r: -r["hc_p_leg"])
        for r in grp[1:]:
            r["action"] = "VETO"
            r["codes"].append("V_TIGHTER_RUNG")
    return rows


def _best_per_player(rows, key):
    best = {}
    for r in rows:
        if r["action"] != "ADMIT":
            continue
        pk = tuple(r["player_key"])
        if pk not in best or key(r) > key(best[pk]):
            best[pk] = r
    return list(best.values())


def build_kalshi_ticket(rows, target_mult, game_cap=3, nhl_no_team_cap=1,
                        exposure=None, exposure_cap=None):
    """Kappa-ordered greedy ticket. One leg per player_key (its safest admitted
    rung). A player whose leg is at its exposure cap, or whose game/team cap is
    full, is skipped: switch player, never a tighter rung. Never pads."""
    exposure = exposure or {}
    cands = _best_per_player(rows, key=lambda r: (r["kappa"], -r["width_hc"], r["hc_p_leg"]))
    cands.sort(key=lambda r: (-r["kappa"], r["width_hc"], -r["hc_p_leg"]))
    legs, gc, tc, log_m = [], {}, {}, 0.0
    target = math.log(target_mult)
    for r in cands:
        if log_m >= target:
            break
        lk = "%s:%s" % (r["ticker"], r["side"])
        if exposure_cap is not None and exposure.get(lk, 0) >= exposure_cap:
            continue
        if gc.get(r["game_key"], 0) >= game_cap:
            continue
        nhl_no = r["sport"] == "nhl" and r["side"] == "no" and r["is_prop"]
        tk = (r["game_key"], r["team"])
        if nhl_no and tc.get(tk, 0) >= nhl_no_team_cap:
            continue
        legs.append(r)
        gc[r["game_key"]] = gc.get(r["game_key"], 0) + 1
        if nhl_no:
            tc[tk] = tc.get(tk, 0) + 1
        log_m += -math.log(r["ask"])
    feasible = log_m >= target
    pw = math.prod(r["p_leg"] for r in legs) if legs else 0.0
    return {
        "schema": SCHEMA, "target_mult": target_mult, "feasible": feasible,
        "n_legs": len(legs), "mult_ask": math.exp(log_m),
        "pwin_mid": pw,
        "r_mid": math.prod(r["p_leg"] / r["ask"] for r in legs) if legs else None,
        "max_game_share": max(gc.values()) if gc else 0,
        "legs": [{"ticker": r["ticker"], "side": r["side"], "p_leg": r["p_leg"],
                  "ask": r["ask"], "kappa": r["kappa"]} for r in legs] if feasible else [],
    }


def build_dabble16(rows, game_cap=3):
    """Exactly 16 legs, one per player, p_leg 0.85-0.97, ranked by p_leg.
    complete=False (and no legs returned) if fewer than 16; never pads."""
    inband = [r for r in rows if r["action"] == "ADMIT"
              and DABBLE_LO_HC <= r["hc_p_leg"] <= DABBLE_HI_HC]
    cands = _best_per_player(inband, key=lambda r: (r["hc_p_leg"], -r["width_hc"]))
    cands.sort(key=lambda r: (-r["hc_p_leg"], r["width_hc"]))
    legs, gc = [], {}
    for r in cands:
        if len(legs) == 16:
            break
        if gc.get(r["game_key"], 0) >= game_cap:
            continue
        legs.append(r)
        gc[r["game_key"]] = gc.get(r["game_key"], 0) + 1
    complete = len(legs) == 16
    return {
        "schema": SCHEMA, "n": len(legs), "complete": complete,
        "expected_hits": sum(r["p_leg"] for r in legs),
        "p_all16": math.prod(r["p_leg"] for r in legs) if complete else None,
        "legs": [{"ticker": r["ticker"], "side": r["side"], "p_leg": r["p_leg"]}
                 for r in legs] if complete else [],
    }


# ---------------------------------------------------------------- tests
NOW = 1_800_000_000


def _leg(ticker, bid, ask, side="no", sport="nba", series="KXNBAPTS", player="P",
         stat="pts", game="G1", team="T1", is_prop=True, phase="pregame",
         inj=True, qt=NOW - 60, mid_screen=None):
    return {"ticker": ticker, "bid": bid, "ask": ask, "side": side, "sport": sport,
            "series": series, "player": player, "stat": stat, "game_key": game,
            "team": team, "is_prop": is_prop, "phase": phase, "injury_found": inj,
            "quote_t": qt, "mid_screen": mid_screen}


class TestRules(unittest.TestCase):
    def test_hc(self):
        self.assertEqual(hc(0.96), 192)
        self.assertEqual(hc(0.9625), 193)
        self.assertEqual(hc(0.98), 196)

    def test_kappa_dec26_ordering(self):
        a = evaluate_leg(_leg("A-1", 0.85, 0.86, player="A"), NOW, 0.85)
        b = evaluate_leg(_leg("B-1", 0.95, 0.96, player="B"), NOW, 0.85)
        self.assertAlmostEqual(a["kappa"], 0.963, places=3)
        self.assertLess(b["kappa"], a["kappa"])
        t = build_kalshi_ticket([b, a], 1.1)
        self.assertEqual(t["legs"][0]["ticker"], "A-1")

    def test_prot_suffix_not_substring(self):
        self.assertFalse(is_prot_series("KXNHLPTS"))
        r = evaluate_leg(_leg("KXNHLPTS-X-WSHAPROTAS21-2", 0.96, 0.97, side="yes",
                              sport="nhl", series="KXNHLPTS"), NOW, 0.85)
        self.assertIn("V_YES_PROP_NOT_PROT", r["codes"])

    def test_prot_96_boundary(self):
        ok = evaluate_leg(_leg("P-1", 0.95, 0.96, side="yes", series="KXNBAPTSPROT"), NOW, 0.85)
        bad = evaluate_leg(_leg("P-2", 0.94, 0.95, side="yes", series="KXNBAPTSPROT"), NOW, 0.85)
        self.assertEqual(ok["action"], "ADMIT")
        self.assertIn("V_PROT_UNDER_96", bad["codes"])

    def test_filler_wide_floor_noquote(self):
        self.assertIn("V_98C_FILLER", evaluate_leg(_leg("F", 0.97, 0.98), NOW, 0.85)["codes"])
        self.assertIn("V_WIDE", evaluate_leg(_leg("W", 0.80, 0.86), NOW, 0.85)["codes"])
        self.assertIn("V_BELOW_FLOOR", evaluate_leg(_leg("L", 0.88, 0.89), NOW, 0.90)["codes"])
        self.assertIn("V_NO_QUOTE", evaluate_leg(_leg("Z", 0.90, 0.0), NOW, 0.85)["codes"])

    def test_holds_and_inplay(self):
        self.assertEqual(evaluate_leg(_leg("I", 0.90, 0.91, inj=None), NOW, 0.85)["action"], "HOLD")
        self.assertEqual(evaluate_leg(_leg("Q", 0.90, 0.91, qt=NOW - 1000), NOW, 0.85)["action"], "HOLD")
        self.assertIn("V_INPLAY", evaluate_leg(_leg("V", 0.90, 0.91, phase="live"), NOW, 0.85)["codes"])
        self.assertIn("V_NOT_FOUND", evaluate_leg(_leg("N", 0.90, 0.91, inj=False), NOW, 0.85)["codes"])
        self.assertIn("V_NCAAB", evaluate_leg(_leg("C", 0.90, 0.91, sport="ncaab"), NOW, 0.85)["codes"])

    def test_rescreen_flag(self):
        r = evaluate_leg(_leg("R", 0.88, 0.89, mid_screen=0.91), NOW, 0.85)
        self.assertTrue(r["rescreen"])
        self.assertEqual(r["action"], "ADMIT")

    def test_tighter_rung_and_switch_player(self):
        rows = [evaluate_leg(_leg("A-2", 0.93, 0.94, player="A"), NOW, 0.85),
                evaluate_leg(_leg("A-3", 0.86, 0.87, player="A"), NOW, 0.85),
                evaluate_leg(_leg("B-2", 0.90, 0.91, player="B", game="G2"), NOW, 0.85)]
        mark_tighter_rungs(rows)
        self.assertIn("V_TIGHTER_RUNG", rows[1]["codes"])
        t = build_kalshi_ticket(rows, 1.05, exposure={"A-2:no": 5}, exposure_cap=5)
        self.assertEqual([l["ticker"] for l in t["legs"]], ["B-2"])

    def test_infeasible_never_pads(self):
        rows = [evaluate_leg(_leg("A", 0.95, 0.96), NOW, 0.85)]
        t = build_kalshi_ticket(rows, 100)
        self.assertFalse(t["feasible"])
        self.assertEqual(t["legs"], [])

    def test_dabble_incomplete(self):
        rows = [evaluate_leg(_leg("D%d" % i, 0.90, 0.91, player="P%d" % i, game="G%d" % i),
                             NOW, 0.85) for i in range(10)]
        d = build_dabble16(rows)
        self.assertFalse(d["complete"])
        self.assertEqual(d["legs"], [])

    def test_dabble_complete_game_cap(self):
        rows = [evaluate_leg(_leg("D%d" % i, 0.90, 0.91, player="P%d" % i, game="G%d" % (i // 4)),
                             NOW, 0.85) for i in range(40)]
        d = build_dabble16(rows, game_cap=3)
        self.assertTrue(d["complete"])
        self.assertEqual(d["n"], 16)


if __name__ == "__main__":
    unittest.main()

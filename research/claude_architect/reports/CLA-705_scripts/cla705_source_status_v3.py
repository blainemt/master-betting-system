#!/usr/bin/env python3
"""CLA-705 source-status gate v3 (shadow only).

Port of the jq stages that were EXECUTED in this brief:
  stage_v3_gate.jq      -> decide()
  ticket stage (README) -> ticket_rollup()
  game-start pre-pass   -> impute_game_start()

STATUS: this Python file was NOT executed (python3 needs approval in the
parallel-worker shell). The jq stages it mirrors were executed on
fixtures_v3.jsonl (26/26 pass), fixtures_ticket.jsonl (5/5 pass), the
38 placed Dec 27-28 tickets and the 04:31 Dec 28 pool/rung files.
Run `python3 cla705_source_status_v3.py --selftest` first; the tests assert
equality with the stored jq outputs.

Research only: reads JSON files, never places orders, never opens SQLite.
p_leg is ALWAYS the in-force mid ((ask+bid)/2 with bid >= 0.30); no source
may raise or lower it.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import unittest
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

SCHEMA_LEG = "cla705.source_status.v3"
SCHEMA_TICKET = "cla705.ticket_status.v3"
CORE6 = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
PROT_FLOOR = 0.96          # G5; may never drop below 0.96 without Blaine's sign-off
ONE_SIDED_BID = 0.30       # G3
MAX_WIDTH_C = 8            # G4
START_BUFFER_S = 300       # G1: block legs within 5 min of start
# Shadow per-leg EV factor (hit / price) by first gate, CLA-695 walk-forward table.
EV_FACTOR = {"PASS": 1.003, "G0_UNPROT_YES": 0.963, "G0_NCAAB": 0.963,
             "G1_STARTED": 0.947, "G5_PROT_UNDER_96": 0.921}
HERE = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------- helpers
def _epoch(ts: Optional[str]) -> Optional[int]:
    """Minute-precision UTC epoch, matching the jq `.[0:16] + ":00Z"` rule."""
    if not ts:
        return None
    return int(datetime.strptime(ts[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc).timestamp())


def _epoch_pt(ts_pt: str) -> int:
    """Placement stamp written in PT (-08:00); jq adds 28,800 s to the naive time."""
    naive = datetime.strptime(ts_pt[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    return int(naive.timestamp()) + 28800


def tier(inj: Optional[str]) -> str:
    if inj is None:
        return "NONE"
    s = inj.lower()
    if any(k in s for k in ("not listed", "available", "active", "healthy")):
        return "NOT_LISTED"
    if "doubt" in s:
        return "DOUBTFUL"
    if any(k in s for k in ("out", "inactive", "injured reserve", "suspend")):
        return "OUT"
    if any(k in s for k in ("question", "day-to-day", "day to day", "gtd")):
        return "QUESTIONABLE"
    if "probable" in s:
        return "PROBABLE"
    return "OTHER"


def leg_class(r: Dict[str, Any]) -> str:
    series = r.get("series") or ""
    if r.get("pl") is not None or r.get("kind") == "prot_prop":
        if r.get("sd") == "yes":
            return "prot_yes" if "PROT" in series else "yes_unprot"
        return "no_ceil"
    if r.get("kind") == "game_total":
        return "game_tot"
    if r.get("kind") == "team_total":
        return "team_tot"
    if any(k in series for k in ("1H", "1Q", "2H")):
        return "period_line"
    return "line"


def mid_anchor(a: Optional[float], b: Optional[float]) -> Optional[float]:
    if a is None or b is None or b < ONE_SIDED_BID:
        return None
    return (a + b) / 2.0


def _width_c(a, b) -> Optional[int]:
    if a is None or b is None:
        return None
    # jq `round` = round half away from zero
    x = (a - b) * 100.0
    return int(math.floor(x + 0.5)) if x >= 0 else -int(math.floor(-x + 0.5))


# ---------------------------------------------------------------- leg gate
def reasons(r: Dict[str, Any]) -> List[str]:
    out: List[str] = []
    path, lc, t = r.get("path"), r["lc"], r["tier"]
    a, b = r.get("a"), r.get("b")
    if r.get("sp") not in CORE6:
        out.append("G0_SCOPE")
    if r.get("sp") == "NCAAB" and path != "dabble":
        out.append("G0_NCAAB")
    if lc == "yes_unprot" and path != "dabble":
        out.append("G0_UNPROT_YES")
    if lc == "prot_yes" and path != "dabble" and (not r.get("pr") or not r.get("tpp")):
        out.append("G0_PROT_FLAG")
    if lc == "no_ceil" and path != "dabble":
        out.append("G0_NO_CEIL")
    ph = str(r.get("ph"))
    st, now = r.get("st"), r.get("now")
    if any(k in ph for k in ("live", "in_play", "inplay", "tipping", "started")) or (
            st is not None and now is not None and st - now < START_BUFFER_S):
        out.append("G1_STARTED")
    if path != "dabble" or a is not None:
        if a is None:
            out.append("G2_NO_ASK")
        if a is not None and (b is None or b < ONE_SIDED_BID):
            out.append("G3_ONE_SIDED")
        w = _width_c(a, b)
        if w is not None and w > MAX_WIDTH_C:
            out.append("G4_WIDE")
    if lc == "prot_yes" and a is not None and a < PROT_FLOOR:
        out.append("G5_PROT_UNDER_96")
    if t in ("OUT", "DOUBTFUL"):
        out.append("G6_SWAP")
    if t == "QUESTIONABLE":
        out.append("C1_QUESTIONABLE")
    if lc in ("prot_yes", "yes_unprot", "no_ceil") and t == "NONE":
        out.append("C2_NO_STATUS")
    return out


def decide(row: Dict[str, Any]) -> Dict[str, Any]:
    r = dict(row)
    r["lc"] = leg_class(r)
    r["tier"] = tier(r.get("inj"))
    rs = reasons(r)
    hard = [x for x in rs if x.startswith("G") and not x.startswith("G6")]
    if hard:
        d = "BLOCK"
    elif "G6_SWAP" in rs:
        d = "SWAP"
    elif any(x.startswith("C") for x in rs):
        d = "CONFIRM"
    else:
        d = "PASS"
    m = mid_anchor(r.get("a"), r.get("b"))
    st, now, stk = r.get("st"), r.get("now"), r.get("stk")
    r.update({
        "schema": SCHEMA_LEG, "reasons": rs, "decision": d,
        "gate": rs[0] if rs else "PASS", "mid_anchor": m, "p_leg": m,
        "width_c": _width_c(r.get("a"), r.get("b")),
        "min_to_start": None if st is None or now is None else math.floor((st - now) / 60),
        "start_gap_min": None if st is None or stk is None else math.floor((stk - st) / 60),
    })
    return r


def impute_game_start(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """D10 fix: use the earliest Odds API commence seen for the game on ANY leg."""
    best: Dict[str, int] = {}
    for x in rows:
        if x.get("ss") == "odds_api" and x.get("st") is not None:
            best[x["gk"]] = min(best.get(x["gk"], x["st"]), x["st"])
    out = []
    for x in rows:
        y = dict(x)
        c = best.get(x.get("gk"))
        if c is not None:
            y["st"] = min(v for v in (x.get("st"), c) if v is not None)
            y["ss"] = "odds_api" if x.get("ss") == "odds_api" else "odds_api_game"
        out.append(y)
    return out


# ---------------------------------------------------------------- ticket
def ticket_rollup(legs: List[Dict[str, Any]]) -> Dict[str, Any]:
    path = legs[0].get("path")
    n = len(legs)
    cnt = lambda d: sum(1 for x in legs if x["decision"] == d)  # noqa: E731
    nb, ns, nc = cnt("BLOCK"), cnt("SWAP"), cnt("CONFIRM")
    gates: Dict[str, int] = {}
    for x in legs:
        gates[x["gate"]] = gates.get(x["gate"], 0) + 1

    def prod_inv(sel):
        return math.exp(sum(math.log(1.0 / x["a"]) for x in sel))

    if path == "dabble":
        pm_all = pm_pass = evf = None
    else:
        pm_all = prod_inv([x for x in legs if x.get("a") is not None])
        pm_pass = prod_inv([x for x in legs if x["decision"] == "PASS" and x.get("a") is not None])
        evf = math.exp(sum(math.log(EV_FACTOR.get(x["gate"], 1.0)) for x in legs))
    pj = math.exp(sum(math.log(x["p_leg"]) for x in legs
                      if x["decision"] == "PASS" and x.get("p_leg") is not None))
    if path == "dabble" and n != 16:
        td = "BLOCK_DABBLE_NOT_16"
    elif nb:
        td = "REBUILD"
    elif ns:
        td = "SWAP"
    elif nc:
        td = "CONFIRM"
    else:
        td = "PASS"
    return {"schema": SCHEMA_TICKET, "tag": legs[0].get("tag"), "slate": legs[0].get("slate"),
            "path": path, "n_legs": n, "n_pass": cnt("PASS"), "n_block": nb, "n_swap": ns,
            "n_confirm": nc, "gates": gates, "stake": legs[0].get("stake"),
            "filled_mult": legs[0].get("fm"), "posted_mult_all": pm_all, "pass_mult": pm_pass,
            "p_joint_pass": pj, "ev_factor_shadow": evf, "ticket_decision": td}


def wave_concentration(legs: List[Dict[str, Any]], cap: float = 0.40) -> List[Dict[str, Any]]:
    """Share of a slate's tickets carrying each player; WARN above the 40% seatbelt."""
    by_slate: Dict[str, Dict[str, set]] = {}
    tickets: Dict[str, set] = {}
    for x in legs:
        s = x.get("slate")
        tickets.setdefault(s, set()).add(x["tag"])
        if x.get("pl"):
            by_slate.setdefault(s, {}).setdefault(x["pl"], set()).add(x["tag"])
    out = []
    for s, pls in by_slate.items():
        nt = len(tickets[s])
        for pl, tg in pls.items():
            share = len(tg) / nt
            if share > cap:
                out.append({"slate": s, "player": pl, "tickets": len(tg), "share": round(share, 3),
                            "flag": "WARN_CONCENTRATION"})
    return sorted(out, key=lambda r: -r["share"])


# ---------------------------------------------------------------- normalise
def normalise_ticket_file(obj: Dict[str, Any]) -> List[Dict[str, Any]]:
    """data/real_bets/<slate>_<label>.json, rung_*.json or pool_*.json -> rows."""
    tag = obj.get("ticket") or obj.get("rung") or "POOL"
    ts = obj.get("ts_pt") or obj.get("generated_pt")
    now = _epoch_pt(ts)
    tpp = obj.get("protected_picks", True) is True
    path = "placer" if obj.get("ticket") else ("rung_file" if obj.get("rung") else "shadow_pool")
    rows = []
    for g in obj.get("legs", []):
        rows.append({
            "tag": tag, "slate": obj.get("slate_date"), "path": path, "now": now, "tpp": tpp,
            "nl": len(obj.get("legs", [])), "stake": obj.get("stake"), "fm": obj.get("filled_mult"),
            "tk": g.get("ticker"), "gk": g.get("game_key"), "sp": (g.get("sport") or "").upper(),
            "sd": g.get("side"), "kind": g.get("kind"), "series": g.get("series") or "",
            "pl": g.get("player"), "pr": g.get("protected") is True, "a": g.get("side_ask"),
            "b": g.get("side_bid"), "ph": g.get("phase"),
            "st": _epoch(g.get("sharp_commence_utc") or g.get("start_utc")),
            "stk": _epoch(g.get("start_utc")),
            "ss": "odds_api" if g.get("sharp_commence_utc") else "kalshi",
            "inj": g.get("injury_status"), "mp": g.get("model_p"),
            "req": (g.get("leg_type") or "").startswith("owner"),
        })
    return rows


def run_files(paths: Iterable[str]) -> Dict[str, List[Dict[str, Any]]]:
    rows: List[Dict[str, Any]] = []
    for p in paths:
        with open(p) as fh:
            rows.extend(normalise_ticket_file(json.load(fh)))
    legs = [decide(r) for r in impute_game_start(rows)]
    tickets: Dict[str, List[Dict[str, Any]]] = {}
    for x in legs:
        tickets.setdefault(x["tag"], []).append(x)
    return {"legs": legs, "tickets": [ticket_rollup(v) for v in tickets.values()],
            "concentration": wave_concentration(legs)}


# ---------------------------------------------------------------- tests
def _jsonl(name: str) -> List[Dict[str, Any]]:
    with open(os.path.join(HERE, name)) as fh:
        return [json.loads(line) for line in fh if line.strip()]


class TestV3(unittest.TestCase):
    def test_leg_fixtures_match_expected(self):
        for fx in _jsonl("fixtures_v3.jsonl"):
            out = decide(fx)
            with self.subTest(fx["id"]):
                self.assertEqual(out["decision"], fx["exp_decision"])
                self.assertEqual(out["gate"], fx["exp_gate"])
                if fx["exp_p_leg"] is None:
                    self.assertIsNone(out["p_leg"])
                else:
                    self.assertAlmostEqual(out["p_leg"], fx["exp_p_leg"], places=6)

    def test_leg_fixtures_match_jq_run(self):
        jq = {r["id"]: r for r in _jsonl("fixtures_v3_result.jsonl")}
        for fx in _jsonl("fixtures_v3.jsonl"):
            out = decide(fx)
            with self.subTest(fx["id"]):
                self.assertEqual(out["reasons"], jq[fx["id"]]["reasons"])

    def test_ticket_fixtures(self):
        rows = _jsonl("fixtures_ticket.jsonl")
        groups: Dict[str, List[Dict[str, Any]]] = {}
        for r in rows:
            groups.setdefault(r["tag"], []).append(r)
        exp = {"TF1_dabble16_pass": "PASS", "TF2_dabble15_block": "BLOCK_DABBLE_NOT_16",
               "TF3_kalshi_one_g5": "REBUILD", "TF4_kalshi_all_pass": "PASS",
               "TF5_kalshi_swap": "SWAP"}
        for tag, legs in groups.items():
            with self.subTest(tag):
                self.assertEqual(ticket_rollup(legs)["ticket_decision"], exp[tag])

    def test_p_leg_never_moves(self):
        for fx in _jsonl("fixtures_v3.jsonl"):
            out = decide(fx)
            self.assertEqual(out["p_leg"], out["mid_anchor"])

    def test_one_sided_never_ask_anchored(self):
        out = decide({"path": "placer", "sp": "NHL", "sd": "no", "kind": "game_total", "series": "X",
                      "pl": None, "a": 0.97, "b": 0.05, "ph": "pregame", "now": 0, "st": 10 ** 6,
                      "tpp": True, "pr": False, "inj": None})
        self.assertIsNone(out["p_leg"])
        self.assertEqual(out["gate"], "G3_ONE_SIDED")

    def test_prot_floor_is_96(self):
        base = {"path": "placer", "sp": "NBA", "sd": "yes", "kind": "prot_prop", "series": "KXNBAREBPROT",
                "pl": "Z", "pr": True, "tpp": True, "b": 0.90, "ph": "pregame", "now": 0, "st": 10 ** 6,
                "inj": "Not listed"}
        self.assertEqual(decide({**base, "a": 0.9599})["gate"], "G5_PROT_UNDER_96")
        self.assertEqual(decide({**base, "a": 0.96})["decision"], "PASS")

    def test_game_start_imputation(self):
        rows = [{"gk": "G", "ss": "odds_api", "st": 1000}, {"gk": "G", "ss": "kalshi", "st": 1000 + 10800}]
        out = impute_game_start(rows)
        self.assertEqual(out[1]["st"], 1000)
        self.assertEqual(out[1]["ss"], "odds_api_game")

    def test_forward_counts_if_inputs_present(self):
        p = os.path.join(HERE, "fwd_v3.jsonl")
        if not os.path.exists(p):
            self.skipTest("fwd_v3.jsonl missing")
        jq_rows = _jsonl("fwd_v3.jsonl")
        raw = _jsonl("fwd_legs_g.jsonl")
        py = [decide(r) for r in raw]
        self.assertEqual([r["gate"] for r in py], [r["gate"] for r in jq_rows])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--files", nargs="*", default=[])
    ap.add_argument("--out-dir", default=None)
    a = ap.parse_args(argv)
    if a.selftest:
        res = unittest.main(argv=[sys.argv[0]], exit=False, verbosity=2).result
        return 0 if res.wasSuccessful() else 1
    res = run_files(a.files)
    if a.out_dir:
        os.makedirs(a.out_dir, exist_ok=True)
        for k in ("legs", "tickets"):
            with open(os.path.join(a.out_dir, f"shadow_{k}.jsonl"), "w") as fh:
                for r in res[k]:
                    fh.write(json.dumps(r) + "\n")
    print(json.dumps({"legs": len(res["legs"]), "tickets": len(res["tickets"]),
                      "concentration_warns": len(res["concentration"])}))
    return 0


if __name__ == "__main__":
    sys.exit(main())

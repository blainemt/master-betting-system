"""CLA-699 findings engine: Python port of lib.jq (research/shadow only).

NOT EXECUTED in the CLA-699 runner (python3 needs approval there). The jq version in
lib.jq is the reference implementation; all 19 unit tests were run against it
(README.md). This file mirrors it line for line so the parlay builder, the Dabble
16-leg builder and the pre-bet audit can import it later. Run the tests with
`python3 -m unittest cla699_findings_engine` from this directory.

It reads only JSON/JSONL files from disk. It never opens a database, never calls
Kalshi, never places, never sends an RFQ. Output is shadow rows only.
"""
from __future__ import annotations

import datetime as _dt
import json
import math
import re
import unittest
from collections import defaultdict

SCHEMA_LEG = "cla699_findings_shadow.v1"
SCHEMA_BOARD = "cla699_prob_board.v1"
PROT_FLOOR_ASK = 0.96      # research guidance (CLA-276/296/682); not a live rule here
WIDE_QUOTE = 0.05          # CLA-125: quotes 5c or wider are a price problem
MODEL_GAP = 0.03           # info only: model and mid disagree by 3 pp or more


def r4(x):
    return None if x is None else round(x * 10000) / 10000


def dshift(d: str, n: int) -> str:
    return (_dt.date.fromisoformat(d) - _dt.timedelta(days=n)).isoformat()


def band(a: float) -> str:
    if a >= 0.96:
        return "96+"
    if a >= 0.93:
        return "93-96"
    if a >= 0.90:
        return "90-93"
    if a >= 0.85:
        return "85-90"
    return "<85"


def cls_of(leg: dict) -> str:
    lt = leg.get("leg_type") or ""
    if lt == "prot_yes_floor":
        return "PROT_YES"
    if re.match(r"^(spread|team_total|total|game_total)", lt):
        return "TAIL"
    if "moneyline" in lt:
        return "ML"
    if leg.get("side") == "no":
        return "NO_CEIL"
    return "YES_PROP"


def leg_row(leg: dict, cal: dict) -> dict:
    a = leg["side_ask"]
    b = leg.get("side_bid")
    has_bid = b is not None and b > 0
    m = (a + b) / 2 if has_bid else None
    w = (a - b) if has_bid else None
    c = cls_of(leg)
    h = cal.get(f"{c}|{band(a)}")
    mp = leg.get("model_p")
    flags = []
    if c == "YES_PROP" and leg.get("player") is not None and leg.get("protected") is not True:
        flags.append("BLOCK_UNPROT_YES_PROP")
    if (leg.get("sport") or "").lower() == "ncaab":
        flags.append("BLOCK_NCAAB_LIVE")
    if c == "PROT_YES" and a < PROT_FLOOR_ASK:
        flags.append("WARN_PROT_BELOW_96")
    if w is not None and r4(w) >= WIDE_QUOTE:          # compare at 4 dp (float guard)
        flags.append("WARN_WIDE_QUOTE")
    if m is None:
        flags.append("WARN_NO_BID")
    if mp is not None and m is not None and r4(abs(mp - m)) >= MODEL_GAP:
        flags.append("INFO_MODEL_MID_GAP")
    if any(f.startswith("BLOCK") for f in flags):
        audit = "BLOCK"
    elif any(f.startswith("WARN") for f in flags):
        audit = "WARN"
    else:
        audit = "PASS"
    return {
        "schema": SCHEMA_LEG, "ticker": leg.get("ticker"), "game_key": leg.get("game_key"),
        "sport": (leg.get("sport") or "").lower(), "cls": c, "leg_type": leg.get("leg_type"),
        "side": leg.get("side"), "protected": leg.get("protected") is True,
        "player": leg.get("player"), "ask": a, "bid": b, "mid": r4(m), "width": r4(w),
        "half_spread": r4(a - m) if m is not None else None,
        "p_leg": r4(m if m is not None else a),
        "p_source": "mid" if m is not None else "ask_fallback",
        "model_p": mp, "sharp_p": leg.get("sharp_p"),
        "model_mid_gap": r4(mp - m) if (mp is not None and m is not None) else None,
        "ask_band": band(a),
        "hist_band_hit": h["hit"] if h else None, "hist_band_n": h["n"] if h else None,
        "hist_band_ask": h["ask"] if h else None,
        "flags": flags, "audit": audit, "board_choice": "mid",
    }


def murphy(rows, f=lambda r: r["p"]):
    n = len(rows)
    yb = sum(r["y"] for r in rows) / n
    bins = defaultdict(list)
    for r in rows:
        bins[math.floor(f(r) * 50)].append(r)
    rel = res = 0.0
    for b in bins.values():
        p = sum(f(r) for r in b) / len(b)
        o = sum(r["y"] for r in b) / len(b)
        rel += len(b) * (p - o) ** 2
        res += len(b) * (o - yb) ** 2
    return {"brier": sum((f(r) - r["y"]) ** 2 for r in rows) / n,
            "rel": rel / n, "res": res / n, "unc": yb * (1 - yb)}


def binlo(n: int, h: int, p: float) -> float:
    """P(X <= h) for X ~ Binomial(n, p)."""
    q = min(p, 0.9999)
    return sum(math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1)
                        + i * math.log(q) + (n - i) * math.log(1 - q)) for i in range(h + 1))


def pdiff(rows, s):
    by_d = defaultdict(list)
    for r in rows:
        by_d[r["d"]].append(r)
    c = [(len(v), sum((r["p"][s] - r["y"]) ** 2 - (r["p"]["mid"] - r["y"]) ** 2 for r in v))
         for v in by_d.values()]
    N = sum(n for n, _ in c)
    mu = sum(x for _, x in c) / N
    K = len(c)
    se = (math.sqrt(K / (K - 1) * sum((x - mu * n) ** 2 for n, x in c)) / N) if K > 1 else None
    t = (-mu / se) if (se is not None and se > 0) else 0.0
    return {"s": s, "K": K, "N": N, "delta": mu, "se": se, "t": t}


def board(rows, D, win=14, lag=1, min_dates=10, min_legs=300, t_bar=3.0):
    lo, hi = dshift(D, win + lag), dshift(D, 1 + lag)
    W = [r for r in rows if r["p"]["mid"] >= 0.85 and lo <= r["d"] <= hi]
    S = sorted({k for r in W for k in r["p"]} - {"mid"})
    T = [pdiff(W, s) for s in S]
    ok = [x for x in T if x["K"] >= min_dates and x["N"] >= min_legs and x["t"] >= t_bar]
    best = max(ok, key=lambda x: x["t"]) if ok else None
    return {"schema": SCHEMA_BOARD, "date": D, "chosen": best["s"] if best else "mid",
            "t_best": max((x["t"] for x in T), default=0.0), "n_legs": len(W),
            "n_dates": len({r["d"] for r in W}),
            "delta_vs_mid": {x["s"]: {k: x[k] for k in ("delta", "se", "t", "K", "N")} for x in T}}


def prot_tel(rows, D):
    ds = sorted({r["d"] for r in rows if r["d"] < D})[-5:]
    W = [r for r in rows if ds and ds[0] <= r["d"] < D]
    hi = [r for r in W if r["a"] >= 0.96]
    md = [r for r in W if 0.93 <= r["a"] < 0.96]

    def agg(x):
        return {"n": len(x), "hit": sum(r["y"] for r in x),
                "ask": (sum(r["a"] for r in x) / len(x)) if x else None}

    out = {"date": D, "n_dates": len(ds), "hi": agg(hi), "band_93_96": agg(md)}
    out["p_hi_low"] = binlo(out["hi"]["n"], out["hi"]["hit"], out["hi"]["ask"]) if hi else None
    out["alert_hi_miss"] = out["p_hi_low"] is not None and out["p_hi_low"] < 0.05
    m = out["band_93_96"]
    out["alert_93_96_recovered"] = len(ds) >= 5 and m["n"] >= 30 and m["hit"] >= m["n"] * m["ask"]
    return out


def ticket(legs):
    p = math.prod(l["p_leg"] for l in legs)
    cost = math.prod(l["ask"] for l in legs)
    nb = sum(l["audit"] == "BLOCK" for l in legs)
    nw = sum(l["audit"] == "WARN" for l in legs)
    return {"n_legs": len(legs), "p_ticket_indep": p, "cost_ask": cost,
            "n_games": len({l["game_key"] for l in legs}), "n_block": nb, "n_warn": nw,
            "min_p": min(l["p_leg"] for l in legs), "ev_ratio_vs_ask_product": p / cost,
            "spread_drag": 1 - p / cost,
            "verdict": "BLOCK" if nb else ("WARN" if nw else "PASS")}


def dabble16(rows, gcap=4):
    """Exactly 16 legs or no slip. One leg per player, at most gcap legs per game."""
    legs, players, games = [], set(), defaultdict(int)
    for r in sorted((r for r in rows if r["audit"] != "BLOCK"), key=lambda r: -r["p_leg"]):
        if len(legs) >= 16:
            break
        if r.get("player") is not None and r["player"] in players:
            continue
        if games[r["game_key"]] >= gcap:
            continue
        legs.append(r)
        if r.get("player") is not None:
            players.add(r["player"])
        games[r["game_key"]] += 1
    if len(legs) != 16:
        return {"status": "SHORT_NO_SLIP", "n_legs": len(legs), "legs": []}
    return {"status": "OK", "n_legs": 16, "exp_hits": sum(l["p_leg"] for l in legs),
            "p_all16_indep": math.prod(l["p_leg"] for l in legs),
            "legs": [l["ticker"] for l in legs]}


def run_pool(pool_path, calib_path):
    cal = json.load(open(calib_path))["table"]
    pool = json.load(open(pool_path))
    return [dict(leg_row(l, cal), pool_generated_pt=pool.get("generated_pt")) for l in pool["legs"]]


class T(unittest.TestCase):
    CAL = {"PROT_YES|96+": {"n": 91, "hit": 1, "ask": 0.9744}}

    def lr(self, **k):
        return leg_row(k, self.CAL)

    def test_01_prot_wide(self):
        r = self.lr(sport="NBA", leg_type="prot_yes_floor", side="yes", protected=True,
                    player="A", side_ask=0.99, side_bid=0.93, model_p=0.98)
        self.assertAlmostEqual(r["mid"], 0.96); self.assertAlmostEqual(r["width"], 0.06)
        self.assertEqual(r["flags"], ["WARN_WIDE_QUOTE"]); self.assertEqual(r["hist_band_hit"], 1)

    def test_02_prot_below_96(self):
        r = self.lr(sport="NBA", leg_type="prot_yes_floor", side="yes", protected=True,
                    player="B", side_ask=0.95, side_bid=0.94, model_p=0.946)
        self.assertEqual(r["flags"], ["WARN_PROT_BELOW_96"])

    def test_03_unprot_yes_block(self):
        r = self.lr(sport="NBA", leg_type="player_points_yes", side="yes", protected=False,
                    player="C", side_ask=0.97, side_bid=0.96)
        self.assertEqual(r["audit"], "BLOCK")

    def test_04_ncaab_block(self):
        r = self.lr(sport="NCAAB", leg_type="spread_no", side="no", side_ask=0.97, side_bid=0.96)
        self.assertEqual(r["flags"], ["BLOCK_NCAAB_LIVE"])

    def test_05_tail_pass(self):
        r = self.lr(sport="NHL", leg_type="spread_no", side="no", side_ask=0.98, side_bid=0.96)
        self.assertEqual((r["audit"], r["cls"], r["p_leg"]), ("PASS", "TAIL", 0.97))

    def test_06_no_bid(self):
        r = self.lr(sport="NFL", leg_type="team_total_no", side="no", side_ask=0.97, side_bid=0)
        self.assertEqual((r["p_source"], r["flags"]), ("ask_fallback", ["WARN_NO_BID"]))

    def test_07_murphy(self):
        m = murphy([{"p": .9, "y": 1}, {"p": .9, "y": 0}, {"p": .1, "y": 0}, {"p": .1, "y": 0}])
        for k, v in {"brier": .21, "rel": .085, "res": .0625, "unc": .1875}.items():
            self.assertAlmostEqual(m[k], v)

    def test_08_binlo(self):
        self.assertAlmostEqual(binlo(10, 7, 0.95), 0.011504, places=5)

    def _bf(self):
        rows = []
        for i in range(12):
            z = i % 3 + 2
            for j in range(30):
                y = 1 if j < 30 - z else 0
                rows.append({"d": dshift("2026-12-21", 11 - i), "y": y,
                             "p": {"mid": 0.9, "cand": 0.95 if y else 0.85}})
        return rows

    def test_09_board_leaves_mid(self):
        b = board(self._bf(), "2026-12-22", lag=0)
        self.assertEqual((b["chosen"], b["n_dates"], b["n_legs"]), ("cand", 12, 360))

    def test_10_board_keeps_mid(self):
        b = board(self._bf(), "2026-12-16", lag=0)
        self.assertEqual((b["chosen"], b["n_dates"]), ("mid", 6))

    def test_11_prot_alert(self):
        rows = [{"d": dshift("2026-12-20", i), "a": 0.97, "y": 0 if j == 0 else 1}
                for i in range(5) for j in range(4)]
        t = prot_tel(rows, "2026-12-21")
        self.assertTrue(t["alert_hi_miss"]); self.assertEqual((t["hi"]["n"], t["hi"]["hit"]), (20, 15))

    def test_12_ticket_drag(self):
        t = ticket([{"p_leg": .95, "ask": .96, "game_key": "a", "audit": "PASS"},
                    {"p_leg": .97, "ask": .98, "game_key": "b", "audit": "PASS"}])
        self.assertAlmostEqual(t["spread_drag"], 0.0205144558, places=8)

    def _d17(self):
        return [{"ticker": f"d{i}", "player": f"P{i}", "game_key": f"G{i % 6}",
                 "p_leg": 0.6 + i * 0.01, "audit": "PASS"} for i in range(17)]

    def test_13_dabble_16(self):
        d = dabble16(self._d17()); self.assertEqual(d["status"], "OK"); self.assertNotIn("d0", d["legs"])

    def test_14_dabble_short(self):
        self.assertEqual(dabble16(self._d17()[:15])["status"], "SHORT_NO_SLIP")

    def test_15_dabble_one_per_player(self):
        d = dabble16(self._d17() + [{"ticker": "dup", "player": "P16", "game_key": "G9",
                                      "p_leg": 0.99, "audit": "PASS"}])
        self.assertIn("dup", d["legs"]); self.assertNotIn("d16", d["legs"])

    def test_16_dabble_game_cap(self):
        rows = [{"ticker": f"x{i}", "player": f"Q{i}", "game_key": "G0", "p_leg": .7,
                 "audit": "PASS"} for i in range(20)]
        self.assertEqual(dabble16(rows)["n_legs"], 4)

    def test_17_dshift(self):
        self.assertEqual(dshift("2026-12-01", 1), "2026-11-30")

    def test_18_dabble_skips_block(self):
        d = dabble16(self._d17() + [{"ticker": "blk", "player": "Z", "game_key": "G8",
                                      "p_leg": .999, "audit": "BLOCK"}])
        self.assertNotIn("blk", d["legs"])

    def test_19_float_guard(self):
        r = self.lr(sport="NBA", leg_type="prot_yes_floor", side="yes", protected=True,
                    player="D", side_ask=0.96, side_bid=0.91, model_p=0.965)
        self.assertEqual(r["flags"], ["WARN_WIDE_QUOTE", "INFO_MODEL_MID_GAP"])


if __name__ == "__main__":
    unittest.main()

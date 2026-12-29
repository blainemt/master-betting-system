#!/usr/bin/env python3
"""CLA-138 prototype: rebound-chance conversion twin, binomial-chance ladder,
shadow row and miss-cause label.

NOT EXECUTED in the research session (Python is refused in the parallel runner).
Run `python3 cla138_reb_chance_shadow.py --selftest` first and expect PASS.

Shadow only. Nothing here gates, sizes or places a bet, and nothing here reads a
database. Inputs are plain dicts built from ESPN summary JSON files.
"""
from __future__ import annotations

import argparse
import math
from typing import Dict, Iterable, List, Optional

SHRINK_20 = 60.0  # prior weight (chances) on the as-of position mean, 20-game window
SHRINK_5 = 30.0   # prior weight (chances) on the player's own 20-game value, 5-game window
MIN_GAMES = 8     # earlier games needed before a row is produced
BCL_CUT = 0.90    # binomial-chance ladder disagreement cut (shadow flag only)
HOT_CUT = 0.061   # ln(c5s / c20s) top-tercile cut measured on real YES 90%+ legs


def period_end(period: int) -> int:
    return period * 720 if period <= 4 else 2880 + (period - 4) * 300


def count_on_floor_chances(events: Iterable[dict], team_of: Dict[str, str],
                           starters: Iterable[str]) -> Dict[str, dict]:
    """Seconds on floor and rebound chances per player for one game.

    events: chronological dicts with keys
      t (elapsed seconds), period, team (id of the acting team or None),
      kind in {"sub", "admin", "play"}, p0, p1 (athlete ids or None),
      reb in {0, 1 (defensive), 2 (offensive)}.
      For kind == "sub", p0 enters and p1 leaves.
    A defensive chance for an on-floor player is a player-credited defensive
    rebound by his team or an offensive rebound by the opponent. Team rebounds
    (no athlete) are not chances.
    """
    events = list(events)
    first: Dict[int, Dict[str, str]] = {}
    for e in events:
        seen = first.setdefault(e["period"], {})
        if e["kind"] == "sub":
            if e.get("p0") and e["p0"] not in seen:
                seen[e["p0"]] = "in"
            if e.get("p1") and e["p1"] not in seen:
                seen[e["p1"]] = "on"
        elif e["kind"] == "play":
            for key in ("p0", "p1"):
                if e.get(key) and e[key] not in seen:
                    seen[e[key]] = "on"

    out: Dict[str, dict] = {}

    def row(pid: str) -> dict:
        return out.setdefault(pid, {"sec": 0, "dc": 0, "oc": 0, "dr": 0, "orb": 0})

    on = set(starters)
    period, clock = 1, 0
    teams = sorted(set(team_of.values()))

    def credit(dt: int) -> None:
        if dt > 0:
            for pid in on:
                row(pid)["sec"] += dt

    for e in events:
        if e["period"] != period:
            credit(period_end(period) - clock)
            clock = period_end(period)
            seen = first.get(e["period"], {})
            nxt = {pid for pid, state in seen.items() if state == "on"}
            for team in teams:
                have = [pid for pid in nxt if team_of.get(pid) == team]
                if len(have) < 5:
                    fill = [pid for pid in sorted(on)
                            if team_of.get(pid) == team and pid not in seen]
                    nxt.update(fill[: 5 - len(have)])
            on = nxt
            period = e["period"]
        credit(e["t"] - clock)
        clock = max(clock, e["t"])
        if e.get("reb", 0) > 0 and e.get("p0"):
            defensive = e["reb"] == 1
            row(e["p0"])["dr" if defensive else "orb"] += 1
            for pid in on:
                same_team = team_of.get(pid) == e["team"]
                row(pid)["dc" if same_team == defensive else "oc"] += 1
        if e["kind"] == "sub":
            on.discard(e.get("p1"))
            if e.get("p0"):
                on.add(e["p0"])
    credit(period_end(period) - clock)
    return out


def binom_tail(n: int, p: float, k: int) -> float:
    """P(Binomial(n, p) >= k)."""
    if k <= 0:
        return 1.0
    if k > n:
        return 0.0
    term, below = (1.0 - p) ** n, 0.0
    for j in range(k):
        below += term
        term *= (n - j) / (j + 1) * p / (1.0 - p)
    return max(0.0, 1.0 - below)


def asof_features(history: List[dict], pos_conv: float, pos_ch36: float) -> Optional[dict]:
    """history: the player's earlier games, oldest first, each
    {sec, ch (dc + oc), reb, orb, min}. Every game must predate the prediction time."""
    if len(history) < MIN_GAMES:
        return None
    h20, h5 = history[-20:], history[-5:]
    reb20, ch20 = sum(g["reb"] for g in h20), sum(g["ch"] for g in h20)
    sec20 = sum(g["sec"] for g in h20)
    reb5, ch5 = sum(g["reb"] for g in h5), sum(g["ch"] for g in h5)
    sec5 = sum(g["sec"] for g in h5)
    if ch20 <= 0 or sec20 <= 0 or sec5 <= 0 or ch5 <= 0:
        return None
    c20s = (reb20 + SHRINK_20 * pos_conv) / (ch20 + SHRINK_20)
    c5s = (reb5 + SHRINK_5 * c20s) / (ch5 + SHRINK_5)
    pmin = sum(g["min"] for g in h20) / len(h20)
    return {
        "n_games": len(history),
        "pmin": pmin,
        "reb_conv_20": c20s,
        "reb_conv_5": c5s,
        "reb_ch36_20": ch20 / sec20 * 2160.0,
        "reb_ch36_5": ch5 / sec5 * 2160.0,
        "conv_vs_pos": math.log(c20s / pos_conv),
        "conv_hot": math.log(c5s / c20s),
        "oreb_share": sum(g["orb"] for g in h20) / (reb20 + 0.001),
        "exp_chances": int(round(pmin * pos_ch36 / 36.0)),
    }


def shadow_row(leg: dict, feats: dict) -> dict:
    """leg: {ticker, slate_date, side ('yes'/'no'), rung, ask}. Returns the shadow record."""
    p_event = min(0.998, max(0.002, binom_tail(feats["exp_chances"], feats["reb_conv_20"], leg["rung"])))
    p_side = p_event if leg["side"] == "yes" else 1.0 - p_event
    return {
        "schema": "cla138.reb_chance_shadow.v1",
        "ticker": leg["ticker"],
        "slate_date": leg["slate_date"],
        "side": leg["side"],
        "rung": leg["rung"],
        "ask": leg["ask"],
        "bcl_p_side": round(p_side, 4),
        "bcl_disagree": bool(leg["ask"] >= 0.90 and p_side < BCL_CUT),
        "conv_hot": round(feats["conv_hot"], 4),
        "conv_hot_top": bool(leg["side"] == "yes" and feats["conv_hot"] >= HOT_CUT),
        "conv_vs_pos": round(feats["conv_vs_pos"], 4),
        "reb_conv_20": round(feats["reb_conv_20"], 4),
        "reb_ch36_20": round(feats["reb_ch36_20"], 2),
        "oreb_share": round(feats["oreb_share"], 3),
        "n_games": feats["n_games"],
        "action": "none_shadow_only",
    }


def miss_cause(feats: dict, sec: float, chances: float, reb: float) -> dict:
    """Split realised minus expected rebounds into minutes, chance-rate and
    conversion parts. The three parts sum to the gap exactly."""
    se = feats["pmin"] * 60.0
    re = feats["reb_ch36_20"] / 2160.0
    ce = feats["reb_conv_20"]
    ra = chances / sec if sec > 0 else 0.0
    ca = reb / chances if chances > 0 else 0.0
    parts = {
        "minutes": (sec - se) * re * ce,
        "chance_volume": sec * (ra - re) * ce,
        "conversion": sec * ra * (ca - ce),
    }
    gap = reb - se * re * ce
    lead = (min if gap < 0 else max)(parts, key=parts.get)
    return {"gap": gap, **parts, "lead_cause": lead}


def _selftest() -> None:
    assert abs(binom_tail(10, 0.5, 5) - 0.623046875) < 1e-12
    assert binom_tail(10, 0.5, 0) == 1.0 and binom_tail(10, 0.5, 11) == 0.0
    hist = [{"sec": 1800, "ch": 55, "reb": 8, "orb": 2, "min": 30} for _ in range(20)]
    f = asof_features(hist, pos_conv=0.11, pos_ch36=65.0)
    assert f is not None and f["exp_chances"] == 54
    assert abs(f["reb_conv_20"] - (160 + 6.6) / (1100 + 60)) < 1e-12
    assert abs(f["reb_ch36_20"] - 66.0) < 1e-9
    assert asof_features(hist[:5], 0.11, 65.0) is None
    m = miss_cause(f, sec=1500, chances=40, reb=3)
    assert abs(m["minutes"] + m["chance_volume"] + m["conversion"] - m["gap"]) < 1e-9
    row = shadow_row({"ticker": "T", "slate_date": "2026-12-26", "side": "yes", "rung": 4, "ask": 0.93}, f)
    assert 0.0 < row["bcl_p_side"] < 1.0 and row["action"] == "none_shadow_only"
    team_of = {**{f"h{i}": "H" for i in range(6)}, **{f"a{i}": "A" for i in range(5)}}
    starters = [f"h{i}" for i in range(5)] + [f"a{i}" for i in range(5)]
    events = [
        {"t": 100, "period": 1, "team": "H", "kind": "play", "p0": "h0", "p1": None, "reb": 1},
        {"t": 200, "period": 1, "team": "H", "kind": "sub", "p0": "h5", "p1": "h0", "reb": 0},
        {"t": 300, "period": 1, "team": "A", "kind": "play", "p0": "a1", "p1": None, "reb": 2},
    ]
    res = count_on_floor_chances(events, team_of, starters)
    assert res["h0"]["sec"] == 200 and res["h0"]["dr"] == 1 and res["h0"]["dc"] == 1
    assert res["h5"]["sec"] == 520 and res["h5"]["dc"] == 1 and res["h5"]["oc"] == 0
    assert res["a1"]["orb"] == 1 and res["a1"]["oc"] == 2 and res["a1"]["sec"] == 720
    print("PASS")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    if ap.parse_args().selftest:
        _selftest()

#!/usr/bin/env python3
"""CLA-934 shadow writer and walk-forward port (MLB-04 quick-hook index, pass 4).

NOT EXECUTED: the Claude Architect runner refuses Python. The numbers in the
report come from the jq programs in passes.md. This file is the Python port of
the same logic, for whoever runs it on a lane that allows Python.

Research only. Reads JSONL extracts, writes JSONL shadow rows. It opens no
database, places no order, sends no RFQ and never changes a live probability:
`p_leg` is always the Kalshi mid.

Usage (paper only):
    python3 cla934_shadow.py walkforward p934_legs.jsonl
    python3 cla934_shadow.py shadow slate_legs.jsonl out_shadow.jsonl
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict

SCHEMA = "cla934.mlb04.shadow.v1"
VERSION = "S934-1"
HAIRCUT_F90_L = 0.014  # frozen 2026-12-30: last 2026 forward haircut, in probability
TEST_MONTHS = ("2026-06", "2026-07", "2026-08", "2026-09")


def need_band(rung: int, ks_asof: float) -> tuple[float, str]:
    """Batters required to reach the rung at the pitcher's own as-of K rate."""
    need = rung / ks_asof
    band = "A" if need <= 18 else ("B" if need <= 27 else "C")
    return need, band


def leg_class(mid: float) -> str:
    if mid >= 0.90:
        return "F90"
    if mid >= 0.85:
        return "F85"
    if mid <= 0.10:
        return "C90"
    if mid <= 0.15:
        return "C85"
    return "MID"


def miss_tag(y: int | None, bf_real: int | None, side: str) -> str | None:
    """Post-mortem tag for a settled YES floor that missed."""
    if y is None or bf_real is None or side != "yes" or y == 1:
        return None
    if bf_real < 19:
        return "EARLY_EXIT_LT19"
    return "RATE_MISS_19_24" if bf_real <= 24 else "RATE_MISS_25P"


def shadow_row(leg: dict) -> dict:
    """leg needs: slate_date game_pk pitcher_id rung bid ask ks_asof bfe_asof
    team_cell team_tq team_n; optional context and graded fields pass through."""
    mid = (leg["bid"] + leg["ask"]) / 2.0
    need, band = need_band(leg["rung"], leg["ks_asof"])
    cls = leg_class(mid)
    side = "no" if mid <= 0.15 else "yes"
    hit_cell = cls == "F90" and leg.get("team_cell") == "L"
    haircut = HAIRCUT_F90_L if hit_cell else 0.0
    flags = []
    if side == "yes" and mid >= 0.85 and band != "A":
        flags.append("MLB04_NEED_BAND")
    if side == "no":
        flags.append("MLB04_NO_CEILING")  # standing ban on player NO ceilings
    return {
        "schema": SCHEMA, "version": VERSION,
        "slate_date": leg["slate_date"], "game_pk": leg["game_pk"],
        "pitcher_id": leg["pitcher_id"], "rung": leg["rung"], "side": side,
        "quote_ts": leg.get("quote_ts"), "bid": leg["bid"], "ask": leg["ask"],
        "mid_pre": mid,
        "ks_asof": leg["ks_asof"], "bfe_asof": leg["bfe_asof"],
        "need": round(need, 2), "need_band": band,
        "slack": round(leg["bfe_asof"] - need, 2),
        "team_cell": leg.get("team_cell"), "team_tq": leg.get("team_tq"),
        "team_n": leg.get("team_n"), "label_cut_date": leg.get("label_cut_date"),
        "pitcher_leash": leg.get("pitcher_leash"), "pitcher_n": leg.get("pitcher_n"),
        "prev_start_bf": leg.get("prev_start_bf"), "prev_pitches": leg.get("prev_pitches"),
        "leg_class": cls,
        "p_leg": mid,                                   # never altered
        "p_shadow": min(mid + haircut, 0.995),
        "haircut_pts": round(haircut * 100, 2),
        "flags": flags,
        "y": leg.get("y"), "bf_real": leg.get("bf_real"),
        "pitches_real": leg.get("pitches_real"), "k_real": leg.get("k_real"),
        "miss_tag": miss_tag(leg.get("y"), leg.get("bf_real"), side),
    }


# ---------------------------------------------------------------- walk-forward

def _sig(v: float) -> float:
    return 1.0 / (1.0 + math.exp(-v))


def fit_offset(rows: list[tuple[float, float, int]], steps: int = 7) -> tuple[float, float]:
    """Newton fit of logit p = offset + a + b*x with ridge 1 on b.
    rows: (offset, x, y). With x == 0 everywhere this returns (a, 0)."""
    a = b = 0.0
    for _ in range(steps):
        ga = gb = haa = hab = hbb = 0.0
        for o, x, y in rows:
            p = _sig(o + a + b * x)
            w = p * (1 - p)
            ga += y - p
            gb += (y - p) * x
            haa += w
            hab += w * x
            hbb += w * x * x
        gb -= b
        hbb += 1.0
        det = haa * hbb - hab * hab
        a += (hbb * ga - hab * gb) / det
        b += (haa * gb - hab * ga) / det
    return a, b


def clustered_z(diffs_by_date: dict[str, float]) -> float:
    tot = sum(diffs_by_date.values())
    den = math.sqrt(sum(v * v for v in diffs_by_date.values()))
    return tot / den if den > 0 else float("nan")


def walkforward(legs: list[dict], feature, cls3: str) -> dict:
    """feature(leg) -> float or None. cls3 in FLO / CEI / MID.
    Expanding monthly folds; reference is the intercept-only refit of the mid."""
    def c3(m):
        return "FLO" if m >= 0.85 else ("CEI" if m <= 0.15 else "MID")

    rows = []
    for g in legs:
        x = feature(g)
        if x is None or c3(g["m"]) != cls3:
            continue
        m = min(max(g["m"], 0.005), 0.995)
        rows.append((g["date"], math.log(m / (1 - m)), x, g["y"], m))
    gain_rec, gain_mid, n, betas = defaultdict(float), defaultdict(float), 0, []
    for month in TEST_MONTHS:
        tr = [r for r in rows if r[0] < month + "-01"]
        te = [r for r in rows if r[0][:7] == month]
        if len(tr) < 200 or not te:
            continue
        mu = sum(r[2] for r in tr) / len(tr)
        sd = math.sqrt(sum((r[2] - mu) ** 2 for r in tr) / len(tr))
        if sd == 0:
            continue
        a0, _ = fit_offset([(r[1], 0.0, r[3]) for r in tr])
        a1, b1 = fit_offset([(r[1], (r[2] - mu) / sd, r[3]) for r in tr])
        betas.append(round(b1, 3))
        for d, o, x, y, m in te:
            p_rec = _sig(o + a0)
            p_new = _sig(o + a1 + b1 * (x - mu) / sd)
            gain_rec[d] += (y - p_rec) ** 2 - (y - p_new) ** 2
            gain_mid[d] += (y - m) ** 2 - (y - p_new) ** 2
            n += 1
    return {"class": cls3, "n": n, "betas": betas,
            "z_vs_recal": round(clustered_z(gain_rec), 2),
            "z_vs_mid": round(clustered_z(gain_mid), 2)}


ARMS = {
    "tq": lambda g: g.get("tqa") if g.get("cell") in ("L", "M", "H") else None,
    "ppa": lambda g: g.get("ppa") if (g.get("pn") or 0) >= 5 else None,
    "slack": lambda g: g["bfe"] - g["r"] / g["ks"],
    "bfe": lambda g: g["bfe"] - 22,
    "pnp": lambda g: (g["pnp"] - 90) if (g.get("pnp") or 0) >= 40 else None,
}


def main(argv: list[str]) -> int:
    if len(argv) >= 3 and argv[1] == "walkforward":
        legs = [json.loads(line) for line in open(argv[2])]
        for name, fn in ARMS.items():
            for cls3 in ("FLO", "CEI", "MID"):
                print(json.dumps({"arm": name, **walkforward(legs, fn, cls3)}))
        return 0
    if len(argv) >= 4 and argv[1] == "shadow":
        with open(argv[2]) as src, open(argv[3], "w") as dst:
            for line in src:
                dst.write(json.dumps(shadow_row(json.loads(line))) + "\n")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))

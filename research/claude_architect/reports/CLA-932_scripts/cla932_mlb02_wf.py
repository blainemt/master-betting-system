"""CLA-932 reference implementation (NOT EXECUTED in the worker session).

MLB-02 chase twin: ladder-sum residual test, monthly expanding mid-offset
walk-forward, as-of thirds, shadow rows and the selection lint.

Research / shadow only. Reads a JSONL panel shaped like
research/claude_architect/reports/CLA-630_scripts/kp2.jsonl. Opens no database,
places no orders, and never changes a leg probability.
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict

SD = {"ch": 0.115, "fp": 0.090, "fo": 0.069, "fx": 0.0075}
TEST_MONTHS = ["2026-05", "2026-06", "2026-07", "2026-08", "2026-09"]
FORBIDDEN_IN_SELECTION = ("fp", "fo", "ch", "fx", "z_", "terc_", "tag_F932_")


def load(path):
    rows = [json.loads(line) for line in open(path) if line.strip()]
    for r in rows:
        r["fx"] = r["fp"] * r["fo"]
        r["mo"] = r["date"][:7]
    return rows


def logit(p):
    p = min(max(p, 0.005), 0.995)
    return math.log(p / (1 - p))


def sigmoid(x):
    return 1 / (1 + math.exp(-x))


def clustered_ols(rows, x, y):
    """Slope of y on x with a date-clustered sandwich SE."""
    n = len(rows)
    mx = sum(x(r) for r in rows) / n
    my = sum(y(r) for r in rows) / n
    sxx = sum((x(r) - mx) ** 2 for r in rows)
    b = sum((x(r) - mx) * (y(r) - my) for r in rows) / sxx
    by_date = defaultdict(float)
    for r in rows:
        by_date[r["date"]] += (x(r) - mx) * ((y(r) - my) - b * (x(r) - mx))
    se = math.sqrt(sum(v * v for v in by_date.values())) / sxx
    return {"b": b, "se": se, "t": b / se, "n": n}


def ladder_rows(rows):
    """One row per starter-start: R = sum over rungs of (result - mid)."""
    starts = defaultdict(list)
    for r in rows:
        starts[(r["gp"], r["pid"])].append(r)
    out = []
    for (gp, pid), rs in starts.items():
        f = rs[0]
        out.append({
            "date": f["date"], "mo": f["mo"], "gp": gp, "pid": pid,
            "fp": f["fp"], "fo": f["fo"], "ch": f["ch"], "fx": f["fx"],
            "n_rungs": len(rs),
            "ladder_implied": sum(r["m"] for r in rs),
            "R": sum(r["y"] - r["m"] for r in rs),
        })
    return out


def fit_offset(train, use_x, ridge=1.0, steps=12):
    """logit P(h) = o + a + b x, Newton steps, ridge on a and b."""
    a = b = 0.0
    for _ in range(steps):
        g0 = -ridge * a
        g1 = -ridge * b
        h00 = ridge
        h01 = 0.0
        h11 = ridge
        for r in train:
            q = sigmoid(r["o"] + a + b * r["x"])
            w = q * (1 - q)
            g0 += r["h"] - q
            g1 += (r["h"] - q) * r["x"]
            h00 += w
            h01 += w * r["x"]
            h11 += w * r["x"] * r["x"]
        if use_x:
            det = h00 * h11 - h01 * h01
            a, b = a + (h11 * g0 - h01 * g1) / det, b + (h00 * g1 - h01 * g0) / det
        else:
            a = a + g0 / h00
    return a, b


def legs(rows, cls):
    out = []
    for r in rows:
        if cls == "F90" and r["a"] >= 0.90:
            p, h = r["m"], r["y"]
        elif cls == "F96" and r["a"] >= 0.96:
            p, h = r["m"], r["y"]
        elif cls == "N90" and (1 - r["b"]) >= 0.90:
            p, h = 1 - r["m"], 1 - r["y"]
        else:
            continue
        out.append({**r, "p": p, "h": h, "o": logit(p)})
    return out


def walk_forward(rows, cls, feat):
    """Monthly expanding walk-forward. Returns test legs with q0 (recal) and q1 (tilt)."""
    ls = legs(rows, cls)
    for r in ls:
        r["x"] = r[feat] / SD[feat]
    out = []
    for mo in TEST_MONTHS:
        train = [r for r in ls if r["mo"] < mo]
        test = [r for r in ls if r["mo"] == mo]
        if not train or not test:
            continue
        a0, _ = fit_offset(train, use_x=False)
        a1, b1 = fit_offset(train, use_x=True)
        for r in test:
            out.append({**r, "q0": sigmoid(r["o"] + a0), "q1": sigmoid(r["o"] + a1 + b1 * r["x"]), "b": b1})
    return out


def brier_report(test):
    n = len(test)
    mid = sum((r["h"] - r["p"]) ** 2 for r in test) / n
    rec = sum((r["h"] - r["q0"]) ** 2 for r in test) / n
    tilt = sum((r["h"] - r["q1"]) ** 2 for r in test) / n
    by_date = defaultdict(float)
    d_mean = tilt - mid
    for r in test:
        by_date[r["date"]] += ((r["h"] - r["q1"]) ** 2 - (r["h"] - r["p"]) ** 2) - d_mean
    se = math.sqrt(sum(v * v for v in by_date.values())) / n
    return {"n": n, "brier_mid": mid, "brier_recal": rec, "brier_tilt": tilt,
            "tilt_minus_mid": d_mean, "se": se, "t": d_mean / se if se else float("nan")}


def asof_thirds(prior_values, value):
    """0/1/2 using cut points from earlier slates only."""
    s = sorted(prior_values)
    if len(s) < 30:
        return None
    c1, c2 = s[len(s) // 3], s[2 * len(s) // 3]
    return 0 if value < c1 else (1 if value < c2 else 2)


def shadow_row(start, prior, asof_ts):
    """One pre-game shadow row per starter. Never alters the leg probability."""
    row = {
        "slate_date": start["date"], "game_pk": start["gp"], "pitcher_id": start["pid"],
        "asof_ts": asof_ts,
        "fp": start["fp"], "fo": start["fo"], "ch": start["ch"], "fx": start["fp"] * start["fo"],
        "z_ch": start["ch"] / SD["ch"], "z_fp": start["fp"] / SD["fp"], "z_fo": start["fo"] / SD["fo"],
        "terc_ch": asof_thirds([p["ch"] for p in prior], start["ch"]),
        "terc_fp": asof_thirds([p["fp"] for p in prior], start["fp"]),
        "terc_fo": asof_thirds([p["fo"] for p in prior], start["fo"]),
        "ladder_implied": start.get("ladder_implied"), "ladder_n": start.get("n_rungs"),
        "status": "SHADOW_TAG_ONLY", "ladder_resid": None,
    }
    row["tag_F932_1_scope"] = "YES floor, ask >= 0.96, terc_fp == 0"
    row["tag_F932_2_scope"] = "NO ceiling, terc_fo == 0"
    return row


def lint_selection_fields(fields_read_by_builder):
    """Pre-bet audit: a ticket or slip builder must not read chase fields."""
    bad = [f for f in fields_read_by_builder
           if f in FORBIDDEN_IN_SELECTION or f.startswith(("z_", "terc_", "tag_F932_"))]
    return {"ok": not bad, "offending_fields": bad}


def main(path):
    rows = load(path)
    starts = ladder_rows(rows)
    report = {"ladder_sum": {f: clustered_ols(starts, lambda r, f=f: r[f] / SD[f], lambda r: r["R"])
                             for f in SD}}
    for cls in ("F90", "F96", "N90"):
        report[cls] = {f: brier_report(walk_forward(rows, cls, f)) for f in SD}
    json.dump(report, sys.stdout, indent=1)


if __name__ == "__main__":
    main(sys.argv[1])

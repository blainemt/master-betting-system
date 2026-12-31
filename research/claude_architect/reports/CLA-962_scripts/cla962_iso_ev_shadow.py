"""CLA-962 shadow port: walk-forward isotonic + EV flags at the 6-hour decision point.

UNEXECUTED. python3 needed approval in the runner that produced the report, so every
number in the report came from the inline jq programs in README.md. This file is a
line-for-line port of those programs for a reviewer to run and compare against the
saved outputs (w2_wf.jsonl, shadow_cla962_dec27_29.jsonl, frozen_maps_v1.jsonl).

Research only. Reads JSONL extracts; opens no database; places no orders.
Input rows (w1_rows.jsonl): l, sp, cls, g, d, a3, b3, c3, a0, b0, y (null from Dec 27).
"""
import json
import math
import sys
from collections import defaultdict

BURN_IN_DATES = 5
MIN_TRAIN = 200
SEAL = "2026-12-27"          # no outcome on or after this date is ever read
LAST_UNSEEN = "2026-12-30"   # exclusive: Dec 30 games had not started at log end


def clip(p, lo=0.005, hi=0.995):
    return lo if p < lo else hi if p > hi else p


def pav(bins):
    """bins: list of dicts {s, n, lo, hi} sorted by bin index. Returns pooled blocks."""
    stack = []
    for b in bins:
        stack.append(dict(b))
        while len(stack) >= 2 and stack[-2]["s"] / stack[-2]["n"] > stack[-1]["s"] / stack[-1]["n"]:
            q = stack.pop()
            p = stack.pop()
            stack.append({"s": p["s"] + q["s"], "n": p["n"] + q["n"], "lo": p["lo"], "hi": q["hi"]})
    return stack


def lookup(blocks, i):
    def dist(b):
        if i < b["lo"]:
            return b["lo"] - i
        if i > b["hi"]:
            return i - b["hi"]
        return 0
    blk = min(blocks, key=dist)          # first minimum, as jq min_by
    return blk["s"] / blk["n"]


def bins(rows, key, value):
    acc = defaultdict(lambda: [0.0, 0])
    for r in rows:
        acc[key(r)][0] += value(r)
        acc[key(r)][1] += 1
    return [{"s": acc[k][0], "n": acc[k][1], "lo": k, "hi": k} for k in sorted(acc)]


def jq_round(x):
    """jq round is half away from zero; Python round is banker's."""
    return int(math.floor(abs(x) + 0.5)) * (1 if x >= 0 else -1)


def prep(rows):
    out = []
    for r in rows:
        if r["d"] >= LAST_UNSEEN:
            continue
        if (r["a3"] - r["b3"]) >= 0.0501 or not (0.795 < r["a3"] < 0.995):
            continue
        r = dict(r)
        r["m3"] = (r["a3"] + r["b3"]) / 2
        r["m0"] = (r["a0"] + r["b0"]) / 2
        r["bi"] = int(math.floor(r["c3"] * 50))
        gap = max(-0.15, min(0.15, r["c3"] - r["m3"]))
        r["gi"] = jq_round(gap * 100)
        out.append(r)
    return out


def fit(train):
    b = pav(bins(train, lambda r: r["bi"], lambda r: r["y"]))
    g = pav(bins(train, lambda r: r["gi"], lambda r: r["y"] - r["m3"]))
    return b, g


def apply(r, b, g):
    r = dict(r)
    r["ic"] = clip(lookup(b, r["bi"]))
    r["ig"] = clip(r["m3"] + lookup(g, r["gi"]))
    return r


def walk_forward(rows):
    graded = [r for r in rows if r.get("y") is not None and r["d"] < SEAL]
    dates = sorted({r["d"] for r in graded})
    out = []
    for dt in dates[BURN_IN_DATES:]:
        for sp in ("nba", "nhl", "ncaab"):
            train = [r for r in graded if r["sp"] == sp and r["d"] < dt]
            test = [r for r in graded if r["sp"] == sp and r["d"] == dt]
            if len(train) < MIN_TRAIN or not test:
                continue
            b, g = fit(train)
            out.extend(apply(r, b, g) for r in test)
    return out


def freeze_and_shadow(rows):
    """Fit on all graded rows before the seal; apply to unseen rows. Emits no outcome field."""
    out = []
    for sp in ("nba", "nhl", "ncaab"):
        train = [r for r in rows if r["sp"] == sp and r.get("y") is not None and r["d"] < SEAL]
        test = [r for r in rows if r["sp"] == sp and r["d"] >= SEAL]
        if not train:
            continue
        b, g = fit(train)
        for r in test:
            s = apply(r, b, g)
            ga = s["c3"] - s["a3"]
            flag = "EV5" if ga >= 0.05 else "EV2" if ga >= 0.02 else "NEG" if (s["m3"] - s["c3"]) >= 0.02 else "NEU"
            out.append({k: s[k] for k in ("l", "d", "sp", "cls", "g", "a3", "b3", "m3", "c3", "a0", "b0", "m0", "ic", "ig")}
                       | {"ntr": len(train), "ev_cal": flag, "ev_iso": (s["ic"] - s["a3"]) >= 0.02,
                          "s962_1": sp == "nba" and (s["c3"] - s["m3"]) < -0.005, "frozen": "cla962.v1"})
    return out


def cluster_z(rows, value):
    by_date = defaultdict(float)
    for r in rows:
        by_date[r["d"]] += value(r)
    sums = list(by_date.values())
    if len(sums) < 2:
        return None
    return sum(sums) / math.sqrt(sum(v * v for v in sums))


def brier_delta(rows, arm):
    """Mean Brier(arm) minus Brier(6h mid) and its date-clustered z."""
    def v(r):
        return (r["y"] - r[arm]) ** 2 - (r["y"] - r["m3"]) ** 2
    return sum(v(r) for r in rows) / len(rows), cluster_z(rows, v)


def information_share(rows, arm):
    """beta = (D - realized excess over the close) / (2 D); break-even is 0.5."""
    d = sum((r[arm] - r["m0"]) ** 2 for r in rows) / len(rows)
    realized = sum((r["y"] - r[arm]) ** 2 - (r["y"] - r["m0"]) ** 2 for r in rows) / len(rows)
    return (d - realized) / (2 * d)


if __name__ == "__main__":
    src = sys.argv[1]
    with open(src) as fh:
        raw = [json.loads(line) for line in fh if line.strip()]
    rows = prep(raw)
    wf = walk_forward(rows)
    top = [r for r in wf if r["m3"] >= 0.9]
    for arm in ("c3", "ic", "ig", "m0"):
        print(arm, len(top), brier_delta(top, arm))
    clean = [r for r in top if (r["a0"] - r["b0"]) < 0.0501]
    for arm in ("c3", "ic"):
        print("beta", arm, round(information_share(clean, arm), 3))
    print("shadow rows", len(freeze_and_shadow(rows)))

#!/usr/bin/env python3
"""CLA-912 foul-trouble rate (NBA-09): as-of rate, expanding walk-forward, shadow rows.

RESEARCH ONLY. NEVER EXECUTED: python3 is refused in the Claude Architect worker
runner, so this is a line-for-line port of the inline jq programs in README.md.
Run it and compare against the golden values in README.md before trusting it.

Standard library only. Reads JSONL extracts; opens no database, places no bets,
sends no RFQs. The decision field is always NEUTRAL.

Inputs
  stage_a_pg.jsonl      player-game foul states (this folder)
  prior_2025_26.jsonl   prior-season games and events (CLA-236_scripts)
  lv.jsonl              Kalshi legs with last pre-tip ask and bid (CLA-610_scripts)
"""
import json
import math
import sys
from collections import defaultdict

LEAGUE_PRIOR = 0.0910
SEALED_FROM = "2026-12-27"  # never read outcomes on or after this slate


def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def clip(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def logit(p):
    return math.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + math.exp(-z))


# ---------------------------------------------------------------- as-of rate
def build_history(stage_a_rows):
    by_id = defaultdict(list)
    for r in stage_a_rows:
        if r["slate"] >= SEALED_FROM:
            raise ValueError("sealed row in stage A: %s" % r["g"])
        by_id[r["id"]].append(r)
    for rows in by_id.values():
        rows.sort(key=lambda r: r["dt"])
    return by_id


def asof_ftr(by_id, prior, player_id, slate):
    """Shrunk foul-trouble game rate from games strictly before `slate`."""
    hist = [r for r in by_id.get(player_id, []) if r["slate"] < slate]
    pv = prior.get(player_id, {"g25": 0, "e25": 0})
    p0 = (pv["e25"] + 20 * LEAGUE_PRIOR) / (pv["g25"] + 20)
    n = len(hist)
    nft = sum(1 for r in hist if r["ev"]["f"])
    last10 = hist[-10:]
    return {
        "n": n,
        "nft": nft,
        "p0": p0,
        "ftr": (nft + 10 * p0) / (n + 10),
        "b10": (sum(r["min"] for r in last10) / len(last10)) if n >= 5 else None,
    }


def x1_of(ftr):
    return clip((ftr - 0.10) * 10.0, -1.0, 3.0)


def flag_of(ftr):
    return "FT_HI20" if ftr >= 0.20 else "FT_HI15" if ftr >= 0.15 else "NONE"


# ------------------------------------------------------------ logistic fit
def solve(a, b):
    n = len(b)
    a = [row[:] for row in a]
    b = b[:]
    for i in range(n):
        p = a[i][i]
        a[i] = [v / p for v in a[i]]
        b[i] /= p
        for r in range(n):
            if r != i:
                f = a[r][i]
                a[r] = [a[r][c] - f * a[i][c] for c in range(n)]
                b[r] -= f * b[i]
    return b


def fit(rows, k, lam=1.0, steps=8):
    """Newton logistic on xv[0:k]; start at slope 1 on the mid; ridge on columns 2+."""
    w = [1.0 if j == 1 else 0.0 for j in range(k)]
    for _ in range(steps):
        g = [0.0] * k
        h = [[0.0] * k for _ in range(k)]
        for r in rows:
            x = r["xv"][:k]
            p = sigmoid(sum(w[j] * x[j] for j in range(k)))
            v = p * (1.0 - p)
            for a_ in range(k):
                g[a_] += (r["y"] - p) * x[a_]
                for b_ in range(k):
                    h[a_][b_] += v * x[a_] * x[b_]
        for a_ in range(2, k):
            g[a_] -= lam * w[a_]
            h[a_][a_] += lam
        d = solve(h, g)
        w = [w[j] + d[j] for j in range(k)]
    return w


# ------------------------------------------------------------ walk-forward
def prepare(legs):
    out = []
    for r in legs:
        if r["sd"] >= SEALED_FROM or (r["ask"] - r["bid"]) >= 0.05:
            continue
        mid = (r["ask"] + r["bid"]) / 2.0
        e = clip(mid if r["side"] == "yes" else 1.0 - mid, 0.005, 0.995)
        x1 = x1_of(r["ftr"])
        x2 = clip(r["pf36"] - 3.0, -2.0, 3.0)
        row = dict(r)
        row.update(ml=mid, e=e, x1=x1, x2=x2,
                   y=r["hit"] if r["side"] == "yes" else 1 - r["hit"],
                   xv=[1.0, logit(e), x1, x2, x1 * r["st"]])
        out.append(row)
    return out


def walk_forward(legs, first_test_index=5):
    rows = prepare(legs)
    dates = sorted({r["sd"] for r in rows})
    oof = []
    for d in dates[first_test_index:]:
        for side in ("yes", "no"):
            train = [r for r in rows if r["side"] == side and r["sd"] < d]
            test = [r for r in rows if r["side"] == side and r["sd"] == d]
            w1, w2 = fit(train, 2), fit(train, 3)
            for r in test:
                x = r["xv"]
                r = dict(r)
                r["p1"] = sigmoid(sum(w1[j] * x[j] for j in range(2)))
                r["p2"] = sigmoid(sum(w2[j] * x[j] for j in range(3)))
                r["w1"], r["w2"], r["fit_through"] = w1, w2, d
                oof.append(r)
    return oof


def brier_gain_t(rows, a, b, cluster="sd"):
    """Mean Brier of arm a minus arm b, and t from cluster sums."""
    sums = defaultdict(float)
    for r in rows:
        sums[r[cluster]] += (r[a] - r["y"]) ** 2 - (r[b] - r["y"]) ** 2
    c = list(sums.values())
    m = sum(c) / len(c)
    sd = math.sqrt(sum((v - m) ** 2 for v in c) / (len(c) - 1))
    return sum(c) / len(rows), (m / (sd / math.sqrt(len(c))) if sd else 0.0)


# ----------------------------------------------------------------- shadow
def shadow_row(r):
    leg = (lambda p: p if r["side"] == "yes" else 1.0 - p)
    lead = "L912-NOFT20" if (r["side"] == "no" and r["ml"] >= 0.90 and r["ftr"] >= 0.20) else None
    return {
        "schema": "cla912.nba09.wf.v1", "slate": r["sd"], "side": r["side"],
        "player_id": r["id"], "player": r["nm"], "market": r["mk"], "rung": r["thr"],
        "mid": r["ml"], "ask": r["ask"], "width": round(r["ask"] - r["bid"], 4),
        "n_hist": r["an"], "ftr": r["ftr"], "x1": r["x1"], "flag": flag_of(r["ftr"]),
        "w_m1": r["w1"], "w_m2": r["w2"], "fit_through": r["fit_through"],
        "p_m0": r["ml"], "p_m1": leg(r["p1"]), "p_m2": leg(r["p2"]),
        "decision": "NEUTRAL", "lead": lead,
    }


def main(argv):
    lv_path = argv[1]
    oof = walk_forward(read_jsonl(lv_path))
    for cls, keep in (("yes_90", lambda r: r["side"] == "yes" and r["ml"] >= 0.90),
                      ("no_90", lambda r: r["side"] == "no" and r["ml"] >= 0.90)):
        sub = [r for r in oof if keep(r)]
        gain, t = brier_gain_t(sub, "p1", "p2")
        sys.stderr.write("%s n=%d M2 vs M1 gain=%.6f t=%.2f\n" % (cls, len(sub), gain, t))
    for r in oof:
        sys.stdout.write(json.dumps(shadow_row(r)) + "\n")


if __name__ == "__main__":
    main(sys.argv)

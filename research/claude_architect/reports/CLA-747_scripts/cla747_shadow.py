#!/usr/bin/env python3
"""CLA-747 shadow prototype (NOT EXECUTED in the CLA-747 run: python3 needed approval).

S747-1  shrunk class prior shift      pss = sigmoid(logit(pm) + delta * n / (n + N0))
S747-2  band Learn-Then-Test floor    lowest 2-pp band chain whose Wilson LB >= T (fixed sequence)
Shadow  writes one JSON row per candidate leg to shadow_s747.jsonl (schema in the report, section 8)

Research only. Stdlib only. Reads JSONL; never opens a database, never places orders or RFQs,
never touches production code. Rows dated 2026-12-27 or later never get an outcome filled in.

Usage:
  python3 -I cla747_shadow.py --selftest
  python3 -I cla747_shadow.py --train L_mlb.jsonl --score candidates.jsonl --out shadow_s747.jsonl
Training rows: {"sp","d","g","c","pm","y"}.  Candidate rows: {"sp","slate","ticker","side","cls","x","ask","asof_utc"}.
"""
import argparse, json, math, sys
from collections import defaultdict

N0 = 2000            # pre-registered shrinkage constant (report section 2.2)
HOLDOUT = "2026-12-27"
BANDS = [round(0.98 - 0.02 * i, 2) for i in range(10)]   # 0.98 .. 0.80
MIN_GAMES = 30
Z95 = 1.645


def clip(p, lo=0.005, hi=0.995):
    return min(hi, max(lo, p))


def logit(p):
    p = clip(p)
    return math.log(p / (1 - p))


def sigmoid(z):
    return 1.0 / (1.0 + math.exp(-z))


def fit_shift(rows, steps=10):
    """Intercept-only logistic on logit(pm) for rows with pm >= 0.85. Returns (delta, n)."""
    r = [(logit(x["pm"]), x["y"]) for x in rows if x["pm"] >= 0.85]
    if len(r) < 50:
        return 0.0, len(r)
    d = 0.0
    for _ in range(steps):
        ps = [sigmoid(lx + d) for lx, _ in r]
        g = sum(y for _, y in r) - sum(ps)
        h = sum(p * (1 - p) for p in ps) + 1e-6
        d += g / h
    return d, len(r)


def shrunk(pm, delta, n, n0=N0):
    return sigmoid(logit(pm) + delta * n / (n + n0))


def wilson_lb(hits, n, z=Z95):
    if n == 0:
        return 0.0
    p = hits / n
    den = 1 + z * z / n
    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / den


def band_ltt(rows, target, key="pm"):
    """Return the lowest certified band floor tau, or None (abstain). n_eff = distinct games."""
    tau = None
    for t in BANDS:
        band = [r for r in rows if t <= r[key] < t + 0.02]
        games = {r["g"] for r in band}
        if len(games) < MIN_GAMES:
            continue
        hr = sum(r["y"] for r in band) / len(band)
        if wilson_lb(hr * len(games), len(games)) >= target:
            tau = t
        else:
            break
    return tau


def train_cells(rows, asof_date):
    """Group training rows (date < asof_date) by sport|class and fit S747-1 and S747-2."""
    cells = defaultdict(list)
    for r in rows:
        if r["d"] < asof_date and r["d"] < HOLDOUT:
            cells[r["sp"] + "|" + r["c"]].append(r)
    out = {}
    for k, rs in cells.items():
        d, n = fit_shift(rs)
        out[k] = dict(delta=d, n=n, tau_85=band_ltt(rs, 0.85), tau_90=band_ltt(rs, 0.90))
    return out


def shadow_row(cand, cell, current_gate_pass):
    x = cand["x"]
    tau90 = cell.get("tau_90") if cell else None
    return dict(
        asof_utc=cand["asof_utc"], slate=cand["slate"], sport=cand["sp"], ticker=cand["ticker"],
        side=cand["side"], cls=cand["cls"], x_raw=x, ask=cand.get("ask"),
        delta=cell["delta"] if cell else 0.0, n_train=cell["n"] if cell else 0,
        x_shrunk=shrunk(x, cell["delta"], cell["n"]) if cell else x,
        tau_85=cell.get("tau_85") if cell else None, tau_90=tau90,
        ltt_veto_90=bool(current_gate_pass and tau90 is not None and x < tau90),
        prot_required=(cand["side"] == "yes" and cand.get("is_player_prop", False)),
        ncaab_excluded=(cand["sp"] == "NCAAB"),
        y=None,  # filled only by a post-grading job, never for slates >= HOLDOUT until released
    )


def selftest():
    # Wilson goldens
    assert abs(wilson_lb(90, 100) - 0.8396) < 1e-3, wilson_lb(90, 100)   # hand-computed, z = 1.645
    assert wilson_lb(0, 0) == 0.0
    # shift sign: model understates -> positive delta
    rows = [dict(pm=0.88, y=1 if i % 20 else 0) for i in range(1000)]   # hit 0.95 vs 0.88
    d, n = fit_shift(rows)
    assert d > 0 and n == 1000
    assert abs(sigmoid(logit(0.88) + d) - 0.95) < 1e-3
    # shrinkage: tiny n -> near raw
    assert abs(shrunk(0.9, 0.5, 10) - 0.9) < 0.003
    # band LTT: 40 games per band at 0.95 hit for bands >= 0.90, 0.80 hit below
    rows = []
    gid = 0
    for t in BANDS:
        for j in range(40):
            gid += 1
            hit = (j % 20 != 0) if t >= 0.90 else (j % 5 != 0)
            rows.append(dict(pm=t + 0.01, y=int(hit), g=gid))
    tau = band_ltt(rows, 0.85)
    assert tau is not None and tau >= 0.90, tau
    # abstain when thin
    assert band_ltt(rows[:20], 0.90) is None
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--train")
    ap.add_argument("--score")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if not (a.train and a.score and a.out):
        ap.error("--train, --score and --out are required unless --selftest")
    train = [json.loads(l) for l in open(a.train) if l.strip()]
    cands = [json.loads(l) for l in open(a.score) if l.strip()]
    by_date = defaultdict(list)
    for c in cands:
        by_date[c["slate"]].append(c)
    with open(a.out, "w") as f:
        for slate in sorted(by_date):
            cells = train_cells(train, slate)
            for c in by_date[slate]:
                cell = cells.get(c["sp"] + "|" + c["cls"])
                f.write(json.dumps(shadow_row(c, cell, c.get("gate_pass", True))) + "\n")


if __name__ == "__main__":
    sys.exit(main())

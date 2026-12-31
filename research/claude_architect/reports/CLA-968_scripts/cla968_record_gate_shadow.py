"""cla968_record_gate_shadow.py -- shadow layer `cla968.record_gate_shadow.v1`  (research only, telemetry only)

What it does
  Given graded legs from strictly earlier dates and a list of candidate legs, it attaches to every candidate the
  track-record evidence of its cell (class x price band) and the flag the Reddit 'bootstrap confidence' practice
  would give it.  The layer NEVER changes a probability, a stake, a ticket or a veto: `action` is always "NONE".
  CLA-968 measured the flag as having no forward value (GOOD) or an unproven one (BAD); the layer exists so the
  sealed forward test can be scored without re-deriving anything.

Inputs  (JSON lines; no database, no network)
  history rows : {"src","d","cls","m","y"}      d = game date (YYYY-MM-DD), m = tight mid (ask for placed legs), y = 0/1
  candidates   : {"src","d","cls","m", ...}     any extra keys are passed through
Rules (frozen 2026-12-30, CLA-968 section 3)
  band      : 80-85, 85-90, 90-93, 93-95, 95-97, 97+ on round(m*1000)
  eligible  : >= 60 history legs on >= 5 history dates in the same src + cell, all dated before the candidate date
  conf_leg  : Phi(mean / (sd / sqrt(n)))                      leg-level resample (normal approximation)
  conf_block: date-block bootstrap, B = 300, ratio estimator, seed 968
  conf      : GOOD needs min(conf_leg, conf_block) >= 0.88 ; BAD needs max(conf_leg, conf_block) <= 0.12
  shadow_p  : m + 0.15 * prior_gap for BAD cells only (the measured persistence share), else m.  Reported, never used.

Run:  python3 cla968_record_gate_shadow.py           -> self-test, frozen cell table as of the last history date
"""
import json, math, collections, sys
import numpy as np

SCHEMA = "cla968.record_gate_shadow.v1"
BANDS = [(800, 850, "80-85"), (850, 900, "85-90"), (900, 930, "90-93"), (930, 950, "93-95"), (950, 970, "95-97"), (970, 1001, "97+")]
MIN_N, MIN_D, B, THR, PERSIST = 60, 5, 300, 0.88, 0.15
HOLDOUT_START = "2026-12-27"


def band(m):
    k = int(round(m * 1000))
    for lo, hi, nm in BANDS:
        if lo <= k < hi:
            return nm
    return None


def _phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def cell_evidence(hist_rows, seed=968):
    """hist_rows: graded legs of ONE src+cell. Returns the evidence dict."""
    n = len(hist_rows)
    by = collections.defaultdict(lambda: [0.0, 0])
    q = 0.0
    for r in hist_rows:
        e = r["y"] - r["m"]
        by[r["d"]][0] += e
        by[r["d"]][1] += 1
        q += e * e
    D = len(by)
    if n < MIN_N or D < MIN_D:
        return dict(n_prior=n, dates_prior=D, prior_gap=None, conf_leg=None, conf_block=None, flag="INSUFF")
    S = np.array([v[0] for v in by.values()])
    N = np.array([v[1] for v in by.values()])
    mu = float(S.sum() / n)
    var = max(q / n - mu * mu, 1e-12)
    conf_leg = _phi(mu / math.sqrt(var / n))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, D, size=(B, D))
    bs = S[idx].sum(axis=1) / N[idx].sum(axis=1)
    conf_block = float((bs > 0).mean() + 0.5 * (bs == 0).mean())
    lo, hi = min(conf_leg, conf_block), max(conf_leg, conf_block)
    flag = "GOOD" if lo >= THR else ("BAD" if hi <= 1 - THR else "NEUT")
    return dict(n_prior=n, dates_prior=D, prior_gap=round(mu, 5), conf_leg=round(conf_leg, 4), conf_block=round(conf_block, 4), flag=flag)


def annotate(history, candidates):
    """history: graded rows; candidates: rows to annotate. Uses only history dated before each candidate's date."""
    out = []
    hist_by = collections.defaultdict(list)
    for r in history:
        if r["d"] >= HOLDOUT_START:
            raise ValueError("history row inside the sealed holdout: " + r["d"])
        b = band(r["m"])
        if b:
            hist_by[(r["src"], r["cls"] + "|" + b)].append(r)
    cache = {}
    for c in candidates:
        b = band(c["m"])
        if b is None:
            out.append(dict(c, schema=SCHEMA, cell=None, flag="OUT_OF_RANGE", action="NONE", shadow_p=c["m"]))
            continue
        key = (c["src"], c["cls"] + "|" + b, c["d"])
        if key not in cache:
            cache[key] = cell_evidence([r for r in hist_by.get(key[:2], []) if r["d"] < c["d"]])
        ev = cache[key]
        sp = c["m"]
        if ev["flag"] == "BAD":
            sp = min(0.995, max(0.5, c["m"] + PERSIST * ev["prior_gap"]))
        out.append(dict(c, schema=SCHEMA, cell=key[1], action="NONE", shadow_p=round(sp, 4), **ev))
    return out


def _self_test():
    rng = np.random.default_rng(1)
    hist = []
    for d in range(1, 21):
        for _ in range(30):
            hist.append(dict(src="t", d="2026-11-%02d" % d, cls="A", m=0.91, y=int(rng.random() < 0.97)))   # truly good cell
            hist.append(dict(src="t", d="2026-11-%02d" % d, cls="B", m=0.91, y=int(rng.random() < 0.84)))   # truly bad cell
            hist.append(dict(src="t", d="2026-11-%02d" % d, cls="C", m=0.91, y=int(rng.random() < 0.91)))   # calibrated
    cand = [dict(src="t", d="2026-12-01", cls=k, m=0.915) for k in "ABC"] + [dict(src="t", d="2026-11-03", cls="A", m=0.915),
                                                                                dict(src="t", d="2026-12-01", cls="Z", m=0.915), dict(src="t", d="2026-12-01", cls="A", m=0.70)]
    o = annotate(hist, cand)
    assert o[0]["flag"] == "GOOD" and o[1]["flag"] == "BAD" and o[2]["flag"] in ("NEUT", "GOOD", "BAD")
    assert o[3]["flag"] == "INSUFF" and o[3]["dates_prior"] == 2            # only earlier dates are used
    assert o[4]["flag"] == "INSUFF" and o[5]["flag"] == "OUT_OF_RANGE"
    assert all(x["action"] == "NONE" for x in o)
    assert o[1]["shadow_p"] < 0.915 and o[0]["shadow_p"] == 0.915           # only BAD moves the reported shadow_p
    try:
        annotate([dict(src="t", d="2026-12-27", cls="A", m=0.9, y=1)], [])
        raise AssertionError("holdout guard failed")
    except ValueError:
        pass
    return "self-test ok (9 assertions)"


if __name__ == "__main__":
    print(_self_test())
    R = "/workspace/master-betting/research/claude_architect/reports/"
    hist = [json.loads(l) for l in open(R + "CLA-952_scripts/u_all.jsonl")]
    hist = [r for r in hist if r["d"] < HOLDOUT_START]
    # frozen table: one synthetic candidate per observed src+cell, dated at the first sealed date
    cells = {}
    for r in hist:
        b = band(r["m"])
        if b:
            cells[(r["src"], r["cls"], b)] = r
    mids = {"80-85": 0.825, "85-90": 0.875, "90-93": 0.915, "93-95": 0.94, "95-97": 0.96, "97+": 0.98}
    cand = [dict(src=s, d=HOLDOUT_START, cls=c, m=mids[b]) for (s, c, b) in sorted(cells)]
    fro = annotate(hist, cand)
    cnt = collections.Counter((x["src"], x["flag"]) for x in fro)
    print("frozen cells", len(fro), dict(sorted(cnt.items())))
    json.dump(dict(schema=SCHEMA, frozen_asof="2026-12-26", note="history = CLA-952 u_all.jsonl; MLB cells end 2026-09-27", cells=fro),
              open(R + "CLA-968_scripts/frozen_cell_flags_dec26.json", "w"), indent=1)
    for x in fro:
        if x["flag"] in ("GOOD", "BAD") and x["src"] in ("trk", "plc", "per") and band(x["m"]) not in ("80-85", "85-90"):
            print(x["src"], x["cell"], x["flag"], x["n_prior"], x["dates_prior"], x["prior_gap"], x["conf_leg"], x["conf_block"])
    # pooled block-only flags from the walk-forward file (primary definition of section 3)
    rows = [json.loads(l) for l in open(R + "CLA-968_scripts/wf968_flags.jsonl")]
    def cs(g):
        v = np.array([r["y"] - r["m"] for r in g]); mu = v.mean(); by = collections.defaultdict(float)
        for r, x in zip(g, v): by[r["d"]] += x - mu
        D = len(by); return mu, math.sqrt(D / (D - 1) * sum(s * s for s in by.values())) / len(g)
    for lab, sel in (("all", lambda r: True), ("m90", lambda r: int(round(r["m"] * 1000)) >= 900)):
        for fl in ("GOOD", "BAD", "NEUT"):
            parts = []
            for src in ("trk", "per", "mlb", "plc"):
                g = [r for r in rows if r["src"] == src and r["fb"] == fl and sel(r)]
                if len(g) > 30: parts.append(cs(g) + (len(g),))
            w = [1 / s ** 2 for _, s, _ in parts]; mu = sum(wi * m for wi, (m, _, _) in zip(w, parts)) / sum(w)
            print("pooled block-flag", lab, fl, "n", sum(p[2] for p in parts), "gap_pp", round(100 * mu, 2), "se_pp", round(100 / math.sqrt(sum(w)), 2), "z", round(mu * math.sqrt(sum(w)), 2))

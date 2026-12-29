import json, math
from collections import defaultdict, Counter
ROOT = "/workspace/master-betting"

def load_settlements():
    res = defaultdict(set)
    src = Counter()
    for p in ("research/strategy_lab/chalk_capture/data/settled.jsonl", "research/forward_tracker/results.jsonl"):
        for l in open(ROOT + "/" + p):
            if not l.strip():
                continue
            try:
                r = json.loads(l)
            except Exception:
                continue
            t = r.get("ticker"); v = r.get("result")
            if t and v:
                res[t].add(v)
    rows = load_ledger()
    latest = latest_leg_grades(rows)
    for tag, g in latest.items():
        for l in g.get("legs") or []:
            if not isinstance(l, dict):
                continue
            t = l.get("market_ticker") or l.get("ticker")
            v = l.get("result")
            if t and v in ("yes", "no", "scalar", "void"):
                res[t].add(v)
    out = {}; conflicts = 0; nonbinary = 0
    for t, vs in res.items():
        b = vs & {"yes", "no"}
        if len(b) > 1:
            conflicts += 1; continue
        if len(b) == 1:
            out[t] = b.pop()
        else:
            nonbinary += 1
    return out, {"conflicts": conflicts, "nonbinary_only": nonbinary, "tickers": len(out)}

def load_ledger():
    rows = []
    for l in open(ROOT + "/data/real_kalshi_combos.jsonl"):
        if l.strip():
            try:
                rows.append(json.loads(l))
            except Exception:
                pass
    return rows

def latest_leg_grades(rows):
    latest = {}
    for i, r in enumerate(rows):
        if r.get("row_type") != "leg_grades":
            continue
        tag = r.get("tag")
        key = (str(r.get("graded_at") or ""), i)
        if tag not in latest or key > latest[tag][0]:
            latest[tag] = (key, r)
    return {k: v[1] for k, v in latest.items()}

def leg_ticker(l):
    return l.get("ticker") or l.get("market_ticker")

def leg_outcome(t, side, settled):
    v = settled.get(t)
    if v not in ("yes", "no"):
        return None
    side = (side or "yes").lower()
    won = (v == "yes") if side == "yes" else (v == "no")
    return 1 if won else 0

def game_of(t):
    parts = str(t).split("-")
    return parts[1] if len(parts) > 1 else str(t)

def series_of(t):
    return str(t).split("-")[0]

def boot_mean(vals, clusters, B=2000, seed=20261226):
    import numpy as np
    vals = np.asarray(vals, float)
    if len(vals) == 0:
        return None
    groups = defaultdict(list)
    for v, c in zip(vals, clusters):
        groups[c].append(v)
    keys = list(groups)
    sums = np.array([np.sum(groups[k]) for k in keys]); ns = np.array([len(groups[k]) for k in keys])
    rng = np.random.default_rng(seed)
    if len(keys) < 2:
        return {"mean": float(vals.mean()), "n": int(len(vals)), "clusters": len(keys), "ci": None}
    idx = rng.integers(0, len(keys), size=(B, len(keys)))
    bs = sums[idx].sum(1) / ns[idx].sum(1)
    return {"mean": float(vals.mean()), "n": int(len(vals)), "clusters": len(keys),
            "ci": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]}

def boot_diff(v1, c1, v2, c2, B=2000, seed=20261226):
    """Difference of means, resampling the union of clusters (game) jointly."""
    import numpy as np
    g1 = defaultdict(list); g2 = defaultdict(list)
    for v, c in zip(v1, c1): g1[c].append(v)
    for v, c in zip(v2, c2): g2[c].append(v)
    keys = sorted(set(g1) | set(g2))
    if len(v1) == 0 or len(v2) == 0:
        return None
    s1 = np.array([np.sum(g1.get(k, [0.0])) for k in keys]); n1 = np.array([len(g1.get(k, [])) for k in keys])
    s2 = np.array([np.sum(g2.get(k, [0.0])) for k in keys]); n2 = np.array([len(g2.get(k, [])) for k in keys])
    point = float(np.mean(v1) - np.mean(v2))
    if len(keys) < 2:
        return {"diff": point, "clusters": len(keys), "ci": None}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(keys), size=(B, len(keys)))
    N1 = n1[idx].sum(1); N2 = n2[idx].sum(1)
    ok = (N1 > 0) & (N2 > 0)
    bs = s1[idx].sum(1)[ok] / N1[ok] - s2[idx].sum(1)[ok] / N2[ok]
    return {"diff": point, "clusters": len(keys), "valid_draws": int(ok.sum()),
            "ci": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]}

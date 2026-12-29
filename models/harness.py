"""Shared walk-forward evaluation helpers (stdlib only).
Every record must be built from data strictly before the event (callers guarantee as_of < start)."""
import math
EPS = 1e-6
def clip(p): return min(1 - EPS, max(EPS, p))
def logloss(p, y): p = clip(p); return -(y * math.log(p) + (1 - y) * math.log(1 - p))
def sigmoid(z): return 1 / (1 + math.exp(-z))
def pois_pmf(k, lam): return math.exp(-lam + k * math.log(lam) - math.lgamma(k + 1)) if lam > 0 else (1.0 if k == 0 else 0.0)
def pois_sf(line, lam):
    """P(X > line) for half-point line, Poisson."""
    k = int(math.floor(line)); return max(0.0, 1 - sum(pois_pmf(i, lam) for i in range(k + 1)))
def norm_sf(line, mu, sd): return 0.5 * math.erfc((line - mu) / (sd * math.sqrt(2)))
def nb_sf(line, mu, r):
    """Negative binomial P(X>line), mean mu, dispersion r (var = mu + mu^2/r)."""
    p = r / (r + mu); k = int(math.floor(line)); c = 0.0
    for i in range(k + 1):
        c += math.exp(math.lgamma(i + r) - math.lgamma(r) - math.lgamma(i + 1) + r * math.log(p) + i * math.log(1 - p))
    return max(0.0, 1 - c)

def binary_metrics(rows, key_p, key_y="y"):
    n = len(rows)
    if not n: return None
    ll = sum(logloss(r[key_p], r[key_y]) for r in rows) / n
    br = sum((r[key_p] - r[key_y]) ** 2 for r in rows) / n
    return {"n": n, "logloss": round(ll, 4), "brier": round(br, 4), "base_rate": round(sum(r[key_y] for r in rows) / n, 4)}

def calibration(rows, key_p, key_y="y", bins=10):
    out = []
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        g = [r for r in rows if lo <= r[key_p] < hi or (b == bins - 1 and r[key_p] == 1)]
        if g: out.append({"lo": lo, "hi": hi, "n": len(g), "pred": round(sum(r[key_p] for r in g) / len(g), 4), "obs": round(sum(r[key_y] for r in g) / len(g), 4)})
    return out

def paired_bootstrap(rows, key_a, key_b, cluster="date", reps=500, seed=7):
    """Mean log-loss difference (b - a; positive = a better) with cluster bootstrap 95% CI."""
    import random
    rnd = random.Random(seed)
    groups = {}
    for r in rows: groups.setdefault(r[cluster], []).append(logloss(r[key_b], r["y"]) - logloss(r[key_a], r["y"]))
    keys = list(groups); sums = {k: (sum(v), len(v)) for k, v in groups.items()}
    tot = sum(s for s, _ in sums.values()) / sum(n for _, n in sums.values())
    bs = []
    for _ in range(reps):
        s = n = 0
        for _ in keys:
            k = keys[rnd.randrange(len(keys))]; s += sums[k][0]; n += sums[k][1]
        bs.append(s / n)
    bs.sort()
    return {"diff": round(tot, 5), "lo": round(bs[int(.025 * reps)], 5), "hi": round(bs[int(.975 * reps)], 5), "clusters": len(keys)}

def market_eval(rows, key_p, edge_min=0.03):
    """rows need 'price' (American, the side we'd bet = over), 'y'. Flat $1 bets when model edge >= edge_min."""
    bets = []
    for r in rows:
        if r.get("price") is None: continue
        d = 1 + (r["price"] / 100 if r["price"] > 0 else 100 / -r["price"])
        for side, p, y, dd in (("over", r[key_p], r["y"], d), ("under", 1 - r[key_p], 1 - r["y"], r.get("under_dec"))):
            if dd and p * dd - 1 >= edge_min: bets.append((dd - 1) if y else -1)
    if not bets: return {"bets": 0}
    return {"bets": len(bets), "roi": round(sum(bets) / len(bets), 4)}

def norm_name(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower().replace(".", "").replace("'", "")
    for suf in (" jr", " sr", " iii", " ii"):
        if s.endswith(suf): s = s[: -len(suf)]
    return " ".join(s.split())

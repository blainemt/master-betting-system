"""CLA-795 shared helpers: game-clustered cells, Brier, windows."""
import math, collections

WIN_EDGES = [(0, 20, "ip_0_20"), (20, 60, "ip_20_60"), (60, 10**6, "ip_60p")]
FINE = [(0, 5), (5, 10), (10, 15), (15, 20), (20, 30), (30, 45), (45, 60), (60, 90), (90, 10**6)]


def win(mins_in_play):
    for lo, hi, name in WIN_EDGES:
        if lo <= mins_in_play < hi:
            return name
    return None


def cell(rows, p="ask", y="y", g="g"):
    """Game-clustered mean residual y - p (pp) with cluster SE, plus hit, mean p, Brier."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    G = collections.defaultdict(lambda: [0, 0.0])
    for r in rows:
        G[r[g]][0] += 1
        G[r[g]][1] += r[y] - r[p]
    m = sum(v[1] for v in G.values()) / n
    k = len(G)
    var = sum((v[1] - v[0] * m) ** 2 for v in G.values())
    se = math.sqrt(var * k / (k - 1)) / n if k > 1 else float("nan")
    hit = sum(r[y] for r in rows) / n
    mp = sum(r[p] for r in rows) / n
    brier = sum((r[y] - r[p]) ** 2 for r in rows) / n
    return {"n": n, "games": k, "p": round(mp, 4), "hit": round(hit, 4), "res_pp": round(100 * m, 2),
            "se_pp": round(100 * se, 2), "t": round(m / se, 2) if se and se == se and se > 0 else None,
            "brier": round(brier, 5)}


def paired_brier(rows, pa, pb, y="y", g="g"):
    """Mean Brier(pb) - Brier(pa), game-clustered SE. Negative = pb better."""
    n = len(rows)
    G = collections.defaultdict(lambda: [0, 0.0])
    for r in rows:
        dlt = (r[y] - r[pb]) ** 2 - (r[y] - r[pa]) ** 2
        G[r[g]][0] += 1
        G[r[g]][1] += dlt
    m = sum(v[1] for v in G.values()) / n
    k = len(G)
    var = sum((v[1] - v[0] * m) ** 2 for v in G.values())
    se = math.sqrt(var * k / (k - 1)) / n if k > 1 else float("nan")
    return {"n": n, "games": k, "dbrier": round(m, 6), "se": round(se, 6), "t": round(m / se, 2) if se > 0 else None}


def reliability(rows, p="ask", y="y", edges=(0.85, 0.90, 0.93, 0.95, 0.97, 0.99, 1.0)):
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        s = [r for r in rows if lo <= r[p] < hi]
        if s:
            out.append({"bin": f"{lo:.2f}-{hi:.2f}", "n": len(s), "p": round(sum(r[p] for r in s) / len(s), 4),
                        "hit": round(sum(r[y] for r in s) / len(s), 4)})
    return out


def ece(rows, p="ask", y="y"):
    rel = reliability(rows, p, y)
    n = sum(b["n"] for b in rel)
    return round(sum(b["n"] * abs(b["hit"] - b["p"]) for b in rel) / n, 4) if n else None

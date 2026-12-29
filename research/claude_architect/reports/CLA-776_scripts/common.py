"""Shared helpers for CLA-776 passes (stdlib only)."""
import json, math, collections

R = "/workspace/master-betting/research/claude_architect/reports"
P776 = f"{R}/CLA-776_scripts/p776.jsonl"


def load(path=P776):
    return [json.loads(x) for x in open(path)]


def leg_type(o):
    tkr = o["ticker"]
    # Typed by series, not by the ledger `player` field (CLA-732 quirk: some line legs carry a player text).
    is_line = any(s in o["mk"] for s in ("SPREAD", "TOTAL", "GAME", "1H", "1Q", "WINS", "TIE", "MBML")) and "PROT" not in o["mk"]
    player = not is_line
    if not player:
        return "ly" if o["side"] == "yes" else "ln"
    if o["side"] == "no":
        return "pn"
    return "pyP" if "PROT" in tkr else "pyS"


def band(a):
    return "b96" if a >= 0.96 else ("b90" if a >= 0.90 else "b80")


def hand_rule(o):
    if leg_type(o) == "pyP" and o["a"] is not None and o["a"] < 0.96:
        return "PROT_LT_96"
    if o["s"] == "ncaab":
        return "NCAAB"
    return None


def priced(o):
    return o.get("a") is not None and 0.02 < o["a"] < 0.995


def uniq(rows):
    """first placement per leg (ticker:side) per slate; rows without t sort last."""
    g = collections.defaultdict(list)
    for o in rows:
        g[(o["d"], o["l"])].append(o)
    out = []
    for k, v in g.items():
        v.sort(key=lambda o: (o.get("t") is None, o.get("t") or 0))
        f = dict(v[0])
        f["copies"] = len(v)
        out.append(f)
    return out


def gap_stats(rows, p="a", w=None):
    """hit, mean p, gap (pp) and date-clustered SE of the gap."""
    rows = [o for o in rows if o.get(p) is not None]
    if not rows:
        return {"n": 0}
    W = (lambda o: 1.0) if w is None else w
    sw = sum(W(o) for o in rows)
    hit = sum(o["y"] * W(o) for o in rows) / sw
    pm = sum(o[p] * W(o) for o in rows) / sw
    gap = hit - pm
    by = collections.defaultdict(float)
    for o in rows:
        by[o["d"]] += W(o) * ((o["y"] - o[p]) - gap)
    se = math.sqrt(sum(v * v for v in by.values())) / sw
    brier = sum(W(o) * (o["y"] - o[p]) ** 2 for o in rows) / sw
    return {"n": len(rows), "dates": len(by), "hit": round(hit, 4), "p": round(pm, 4), "gap_pp": round(100 * gap, 2),
            "se_pp": round(100 * se, 2), "z": round(gap / se, 2) if se > 0 else None, "brier": round(brier, 5)}


def kill_test(tickets, drop):
    """tickets: list of lists of legs. drop(leg)->bool. Kill test on tickets whose kept legs all hit and
    dropped legs all priced: obs = dropped set had a miss, exp = 1 - prod(a_drop)."""
    n = obs = exp = var = 0.0
    rescued = rexp = 0.0
    for L in tickets:
        D = [o for o in L if drop(o)]
        if not D:
            continue
        K = [o for o in L if not drop(o)]
        if all(o["y"] == 1 for o in K) and all(priced(o) for o in D):
            pd = 1 - math.prod(o["a"] for o in D)
            n += 1; obs += 1 if any(o["y"] == 0 for o in D) else 0; exp += pd; var += pd * (1 - pd)
        if all(priced(o) for o in L):
            ak = math.prod(o["a"] for o in K)
            ad = math.prod(o["a"] for o in D)
            rexp += ak * (1 - ad)
            if all(o["y"] == 1 for o in K) and any(o["y"] == 0 for o in D):
                rescued += 1
    z = (obs - exp) / math.sqrt(var) if var > 0 else None
    return {"kill_n": int(n), "obs": int(obs), "exp": round(exp, 2), "z": round(z, 2) if z is not None else None,
            "rescued_obs": int(rescued), "rescued_exp": round(rexp, 2)}


def tickets_of(rows):
    g = collections.defaultdict(list)
    for o in rows:
        g[o["tk"]].append(o)
    return list(g.values())

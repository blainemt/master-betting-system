"""CLA-787 shadow prototype: R9'' map router, R9-WFS selector, R14' pace units, Dabble-16 builder.

Research/shadow only. Never sets p_leg (R1: p_leg = mid). Not wired into any production path.
Self-test: `python3 -P cla787_map_router.py` recomputes N and NB for MLB events in wf_events.jsonl and
checks them against the values written by wf_arms.py.
"""
import bisect, json, math, collections
from scipy.stats import norm, nbinom

def p_normal(fam, line, base, sigma):
    """fam: tt_floor/fm_floor = P(X >= line); tt_ceil/fm_ceil = P(X <= line); continuity corrected."""
    if fam.endswith("floor"):
        return 1 - norm.cdf((line - 0.5 - base) / sigma)
    return norm.cdf((line + 0.5 - base) / sigma)

def p_nb(fam, line, mu, r):
    p = r / (r + mu)
    if fam.endswith("floor"):
        return float(nbinom.sf(line - 1, r, p))
    return float(nbinom.cdf(line, r, p))

def nb_r_moments(pairs):
    """pairs: iterable of (mu, y) strictly before the prediction date"""
    a = b = 0.0
    for mu, y in pairs:
        a += mu * mu; b += (y - mu) ** 2 - mu
    return a / b if b > 0 else 1e6

def p_emp(fam, line, base, sorted_resid):
    """tie-safe empirical map from sorted residuals (score - implied) of earlier games"""
    n = len(sorted_resid)
    if fam.endswith("floor"):
        x = line - 0.5 - base
        c = n - bisect.bisect_right(sorted_resid, x + 1e-7)
    else:
        x = line + 0.5 - base
        c = bisect.bisect_left(sorted_resid, x - 1e-7)
    return (c + 0.5) / (n + 1)

R9PP = {  # (sport, fam family) -> arm
    ("mlb", "tt_floor"): "NB", ("mlb", "tt_ceil"): "E",
    ("ncaab", "*"): "N", ("nfl", "*"): "E", ("nba", "*"): "X", ("ncaaf", "*"): "X", ("nhl", "*"): "P",
}
def r9pp_arm(sport, fam):
    return R9PP.get((sport, fam)) or R9PP.get((sport, "*")) or "N"

class Selector:
    """R9-WFS: cumulative Brier per (sport, fam, arm) over graded legs; choose the lowest once >= burn dates."""
    def __init__(self, burn=15):
        self.burn = burn; self.cb = collections.defaultdict(float); self.dates = collections.defaultdict(set)
    def update(self, sport, fam, d, y, arm_ps):
        for a, p in arm_ps.items():
            if p is not None:
                self.cb[(sport, fam, a)] += (p - y) ** 2
        self.dates[(sport, fam)].add(d)
    def choose(self, sport, fam, arms):
        if len(self.dates[(sport, fam)]) < self.burn:
            return r9pp_arm(sport, fam)
        return min(arms, key=lambda a: self.cb[(sport, fam, a)])

def pace_unit(leg_a, leg_b):
    """R14': returns weight of the shared exposure unit, or None if not a pace pair"""
    if leg_a["game"] != leg_b["game"] or leg_a["team"] == leg_b["team"]:
        return None
    if not (leg_a["fam"] == leg_b["fam"] and leg_a["fam"].startswith("tt")):
        return None
    if leg_a["sport"] in ("nba", "ncaab", "nfl"):
        return 1.0
    if leg_a["sport"] == "mlb" and leg_a["fam"] == "tt_ceil":
        return 1.35
    return None

def neg_pair(a, b):
    """R4 (book form): spread NO on the favourite with the favourite's team YES floor"""
    if a["game"] != b["game"]:
        return False
    fams = {a["fam"], b["fam"]}
    if fams != {"fm_ceil", "tt_floor"}:
        return False
    tt = a if a["fam"] == "tt_floor" else b
    return bool(tt.get("fav"))

def build_dabble16(cands, rank_key="p_rank"):
    """exactly 16 legs, <= 2 per game, R4 veto, R14' hard units vetoed, at most one soft (MLB ceiling) unit"""
    cands = sorted(cands, key=lambda c: -c[rank_key])
    pick, per, soft = [], collections.Counter(), 0
    for c in cands:
        if per[c["game"]] >= 2:
            continue
        ok = True
        for p in pick:
            if neg_pair(p, c):
                ok = False; break
            w = pace_unit(p, c)
            if w == 1.0 or (w and soft >= 1):
                ok = False; break
        if not ok:
            continue
        for p in pick:
            if pace_unit(p, c) == 1.35:
                soft += 1
        pick.append(c); per[c["game"]] += 1
        if len(pick) == 16:
            return pick
    return None  # never emit a slip that is not exactly 16 legs

if __name__ == "__main__":
    R = "/workspace/master-betting/research/claude_architect/reports"
    rows = sorted((json.loads(l) for l in open(R + "/CLA-750_scripts/rows_mlb.jsonl")), key=lambda r: r["d"])
    ev = [json.loads(l) for l in open(R + "/CLA-787_scripts/wf_events.jsonl")]
    mlb = [e for e in ev if e["sp"] == "mlb" and e["fam"].startswith("tt") and e["NB"] is not None][::997]
    worst_nb = worst_n = 0.0
    for e in mlb:
        prior = [(m, y) for r in rows if r["d"] < e["d"] for m, y in (((r["T"] + r["mh"]) / 2, r["hs"]), ((r["T"] - r["mh"]) / 2, r["as"]))]
        rr = nb_r_moments(prior)
        worst_nb = max(worst_nb, abs(p_nb(e["fam"], e["line"], e["imp"], rr) - e["NB"]))
    # N check needs sigma, which wf_events does not carry; check on x2_events directly
    x2 = []
    with open(R + "/CLA-750_scripts/x2_events.jsonl") as f:
        for i, l in enumerate(f):
            if i % 1500 == 0:
                x2.append(json.loads(l))
    for e in x2:
        fam = e["mk"] + "_" + e["ls"]
        base = e["imp"] if e["mk"] == "tt" else abs(e["me"])
        s = e["st"] if e["mk"] == "tt" else e["sm"]
        worst_n = max(worst_n, abs(p_normal(fam, e["line"], base, s) - e["N"]))
    print("NB self-test events", len(mlb), "max abs diff", worst_nb)
    print("N self-test events", len(x2), "max abs diff", worst_n)
    assert worst_nb < 1e-9 and worst_n < 1e-9
    # builder smoke test: 20 synthetic games, two legs each
    c = []
    for g in range(20):
        for t, fam in (("h", "tt_floor"), ("a", "tt_ceil")):
            c.append({"game": "g%d" % g, "team": t, "fam": fam, "sport": "mlb", "fav": t == "h", "p_rank": 0.9 + 0.001 * g})
    s = build_dabble16(c)
    assert s is not None and len(s) == 16 and max(collections.Counter(x["game"] for x in s).values()) <= 2
    print("builder smoke test ok: 16 legs")

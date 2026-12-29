"""CLA-579 status-tier shadow tagger v2 + forward grader. RESEARCH/SHADOW ONLY.

Never imported by production code; never places orders, RFQs or cash-outs; reads JSONL only.
v2 = CLA-551 v1 fields + rung rank, player novelty, series novelty, coarse borrowed status, and a
grader that estimates the U0-vs-E30 contrast by within-group regression (the v1 demeaned-cell
estimator is attenuated when U0 legs dominate their fixed-effect group; CLA-579 section 3.1).

Usage:
  python3 status_tier_v2.py tag HISTORY.jsonl CANDIDATES.jsonl YYYY-MM-DD > shadow.jsonl
  python3 status_tier_v2.py grade GRADED_SHADOW.jsonl          # rows with y filled after settlement
  python3 status_tier_v2.py selftest                           # rebuild CLA-579 golden values
History/candidate rows: dicts with t (ticker), sp, cls, sd, a (ask), d (slate date), gk (game key);
history rows also carry y (1/0). Only history with d < slate date is used.
"""
from __future__ import annotations
import json, math, re, sys
from collections import defaultdict

SCHEMA = "cla579.status_tier.v2"
CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
GEN = re.compile(r"^KX(NCAAMB|NCAAF|NBA|NHL|NFL|MLB)")
EST_N, XS_EST_N = 30, 30


def band(a):
    return "lo" if a < 0.80 else "80" if a < 0.85 else "85" if a < 0.90 else "90" if a < 0.96 else "96"


def parts(t):
    p = t.split("-")
    ser, game = p[0], (p[1] if len(p) > 1 else "")
    player = p[2] if len(p) >= 4 else None
    thr = None
    if len(p) >= 4:
        try:
            thr = float(p[3])
        except ValueError:
            pass
    return ser, game, player, thr


def fam(ser):
    return ser.replace("PROT", "")


def pbase(tok):
    return re.sub(r"\d+$", "", tok or "")


def tier(n):
    return "U0" if n == 0 else ("T1_29" if n < EST_N else "E30")


def tag(cands, history, slate):
    H = [h for h in history if h.get("y") is not None and h.get("a") is not None and h["d"] < slate]
    own, ser_n, pl_n = defaultdict(int), defaultdict(int), defaultdict(int)
    xs = defaultdict(lambda: defaultdict(lambda: [0, 0.0]))
    for h in H:
        s, g, p, th = parts(h["t"])
        own[(h["sp"], s, h["sd"], band(h["a"]))] += 1
        ser_n[(h["sp"], s, h["sd"])] += 1
        if p:
            pl_n[(h["sp"], fam(s), pbase(p))] += 1
        c = xs[(GEN.sub("G", s), h["sd"])][h["sp"]]
        c[0] += 1
        c[1] += h["y"] - h["a"]
    # rung rank among today's candidates of the same ladder (safest = 1)
    lad = defaultdict(set)
    for c in cands:
        s, g, p, th = parts(c["t"])
        if p and th is not None:
            lad[(s, g, p, c["sd"])].add(th)
    out = []
    for c in cands:
        if c["sp"] not in CORE6 or c.get("a") is None:
            continue
        s, g, p, th = parts(c["t"])
        n_own = own.get((c["sp"], s, c["sd"], band(c["a"])), 0)
        n_ser = ser_n.get((c["sp"], s, c["sd"]), 0)
        n_pl = pl_n.get((c["sp"], fam(s), pbase(p)), 0) if p else None
        rr = None
        if p and th is not None:
            ths = sorted(lad[(s, g, p, c["sd"])], reverse=(c["sd"] == "no"))
            rr = ths.index(th) + 1
        xn = xr = 0
        for sp, (n, r) in xs.get((GEN.sub("G", s), c["sd"]), {}).items():
            if sp != c["sp"]:
                xn += n
                xr += r
        tr = tier(n_own)
        flags = []
        if tr == "U0":
            flags.append("S551-1_untested_class")
            if c.get("cls") == "prop_no_ceiling":
                flags.append("S551-2_untested_no_ceiling")
            if c["sp"] == "nba" and c.get("cls") != "game_line":
                flags.append("S579-1_nba_untested_prop")
            if xn >= XS_EST_N and xr / xn < 0:
                flags.append("S579-2_borrowed_negative")
        if rr and rr > 1:
            flags.append("tighter_rung_same_ladder")
        if c["sp"] == "ncaab":
            flags.append("placebo_arm_ncaab")
        out.append({"schema": SCHEMA, "slate_date": slate, "ticker": c["t"], "sport": c["sp"],
                    "cls": c.get("cls", ""), "side": c["sd"], "ask": c["a"], "band": band(c["a"]),
                    "gk": c.get("gk"), "n_own": n_own, "tier": tr, "n_ser": n_ser, "series_new": n_ser == 0,
                    "n_player": n_pl, "player_new": (n_pl == 0) if n_pl is not None else None,
                    "rung_rank": rr, "n_xs_coarse": xn,
                    "resid_xs_coarse_pp": round(100 * xr / xn, 2) if xn else None,
                    "shadow_flags": flags, "y": None, "verdict": "SHADOW_ONLY"})
    return out


def ticket_lint(legs):
    u0 = [l["ticker"] for l in legs if l["tier"] == "U0"]
    return {"schema": SCHEMA + ".ticket", "n_legs": len(legs), "n_u0": len(u0), "u0_legs": u0,
            "lint": "WARN_U0_PRESENT" if u0 else "OK", "verdict": "SHADOW_ONLY"}


# ---------------- grader: within-group contrast with game-clustered SE (pure Python) -------------
def _solve(A, b):
    n = len(A)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for i in range(n):
        piv = max(range(i, n), key=lambda r: abs(M[r][i]))
        M[i], M[piv] = M[piv], M[i]
        if abs(M[i][i]) < 1e-12:
            return None
        for r in range(n):
            if r != i:
                f = M[r][i] / M[i][i]
                M[r] = [x - f * y for x, y in zip(M[r], M[i])]
    return [M[i][n] / M[i][i] for i in range(n)]


def within_contrast(rows, fe_key=lambda r: (r["slate_date"], r["sport"], r["cls"], r["band"])):
    """OLS of (y - ask) on [U0, T1_29] after demeaning within fe_key; returns U0 coef (pp), SE, t.
    Groups holding only one tier carry zero weight (that is the point: no attenuation)."""
    rows = [r for r in rows if r.get("y") is not None]
    G = defaultdict(list)
    for r in rows:
        G[fe_key(r)].append(r)
    X, Y, C = [], [], []
    for g in G.values():
        mx0 = sum(r["tier"] == "U0" for r in g) / len(g)
        mx1 = sum(r["tier"] == "T1_29" for r in g) / len(g)
        my = sum(r["y"] - r["ask"] for r in g) / len(g)
        for r in g:
            X.append([(r["tier"] == "U0") - mx0, (r["tier"] == "T1_29") - mx1])
            Y.append(r["y"] - r["ask"] - my)
            C.append(r["gk"])
    k = 2
    XtX = [[sum(x[i] * x[j] for x in X) for j in range(k)] for i in range(k)]
    Xty = [sum(x[i] * y for x, y in zip(X, Y)) for i in range(k)]
    b = _solve(XtX, Xty)
    if b is None:
        return {"n": len(rows), "U0_pp": None, "se_pp": None, "t": None}
    inv = [_solve(XtX, [1.0 if i == j else 0.0 for i in range(k)]) for j in range(k)]
    inv = [[inv[j][i] for j in range(k)] for i in range(k)]
    S = defaultdict(lambda: [0.0] * k)
    for x, y, c in zip(X, Y, C):
        u = y - sum(bi * xi for bi, xi in zip(b, x))
        for i in range(k):
            S[c][i] += x[i] * u
    meat = [[sum(s[i] * s[j] for s in S.values()) for j in range(k)] for i in range(k)]
    V00 = sum(inv[0][i] * meat[i][j] * inv[j][0] for i in range(k) for j in range(k))
    se = math.sqrt(max(V00, 0.0))
    return {"n": len(rows), "n_u0": sum(r["tier"] == "U0" for r in rows), "U0_pp": round(100 * b[0], 2),
            "se_pp": round(100 * se, 2), "t": round(b[0] / se, 2) if se else None}


def selftest():
    base = "/workspace/master-betting/research/claude_architect/reports/"
    hist = [json.loads(l) for l in open(base + "CLA-551_scripts/rows551.jsonl")]
    out = []
    for d in sorted({h["d"] for h in hist}):
        cands = [h for h in hist if h["d"] == d]
        rows = tag(cands, hist, d)
        yb = {h["t"]: h["y"] for h in cands}
        for r in rows:
            r["y"] = yb[r["ticker"]]
        out += rows
    L = [r for r in out if 0.80 <= r["ask"] < 0.99]
    props = [r for r in L if r["cls"] != "game_line"]
    res = {"rows": len(out), "u0_80_99": sum(r["tier"] == "U0" for r in L),
           "props_dscb": within_contrast(props),
           "nc_dsb": within_contrast([r for r in props if r["cls"] == "prop_no_ceiling"]),
           "nba_props_dcb": within_contrast([r for r in props if r["sport"] == "nba"])}
    print(json.dumps(res))
    with open(base + "CLA-579_scripts/shadow_status_v2_hist.jsonl", "w") as f:
        for r in out:
            f.write(json.dumps(r) + "\n")
    return res


def main(a):
    if len(a) >= 2 and a[1] == "selftest":
        selftest(); return 0
    if len(a) == 5 and a[1] == "tag":
        hist = [json.loads(x) for x in open(a[2]) if x.strip()]
        cand = [json.loads(x) for x in open(a[3]) if x.strip()]
        for r in tag(cand, hist, a[4]):
            print(json.dumps(r))
        return 0
    if len(a) == 3 and a[1] == "grade":
        rows = [json.loads(x) for x in open(a[2]) if x.strip()]
        print(json.dumps({"props": within_contrast([r for r in rows if r["cls"] != "game_line"]),
                          "ncaab_placebo": within_contrast([r for r in rows if r["sport"] == "ncaab"])}))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#!/usr/bin/env python3
"""CLA-327 analysis: rule replay and independence checks for NBA-05
(opponent corner / above-the-break three-point attempt allowance).

Read-only on everything except stdout. Inputs are JSONL extracts written by
earlier briefs (CLA-142, CLA-232, CLA-077) and the loss-autopsy ledger.
No database, no network, no results for games on or after 2026-12-27.

Run:  python3 -B analysis_cla327.py [part ...]     parts: A B C  (default all)
"""
import json
import math
import random
import sys
from collections import defaultdict

R = "/workspace/master-betting/research/claude_architect/reports/"
LEGS = R + "CLA-232_scripts/legs232.jsonl"
GAMES = R + "CLA-232_scripts/stage_a_games.jsonl"
ASOF = R + "CLA-232_scripts/stage_b_asof.jsonl"
CLOSE = R + "CLA-077_scripts/nba_games.jsonl"
LEDGER = "/workspace/master-betting/research/loss_autopsy/legs_all.jsonl"
HOLDOUT_FROM = "2026-12-27"          # results on or after this date are sealed
CUT = 0.03                           # frozen in CLA-142


def rj(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def zc(lz):
    if lz is None:
        return "NA"
    return "HI" if lz >= CUT else ("LO" if lz <= -CUT else "MID")


def cl_stats(rows, key):
    """mean hit, mean ask, hit-ask with cluster-robust SE, Brier vs ask."""
    n = len(rows)
    if n == 0:
        return None
    hit = sum(r["hit"] for r in rows) / n
    ask = sum(r["ask"] for r in rows) / n
    d = [r["hit"] - r["ask"] for r in rows]
    m = sum(d) / n
    g = defaultdict(float)
    for r, x in zip(rows, d):
        g[key(r)] += x - m
    C = len(g)
    se = math.sqrt(sum(v * v for v in g.values()) * C / (C - 1)) / n if C > 1 else float("nan")
    brier = sum((r["hit"] - r["ask"]) ** 2 for r in rows) / n
    return dict(n=n, C=C, miss=n - sum(r["hit"] for r in rows), hit=hit, ask=ask, d=m, se=se, brier=brier)


def fmt(s):
    if s is None:
        return "n=0"
    return (f"n={s['n']:4d} cl={s['C']:3d} miss={s['miss']:3d} hit={s['hit']:.4f} ask={s['ask']:.4f} "
            f"d={s['d']:+.4f} se={s['se']:.4f} brier={s['brier']:.5f}")


# --------------------------------------------------------------------- part A
def part_a():
    legs = [r for r in rj(LEGS) if r.get("sd", "") < HOLDOUT_FROM]
    print("A0 rows", len(legs), "src", {s: sum(1 for r in legs if r["src"] == s) for s in ("trk", "plc")})
    plc0 = next(r for r in legs if r["src"] == "plc")
    print("A0 plc keys", sorted(plc0.keys()))
    ok = [r for r in legs if r.get("st") == "OK" and r.get("ask") is not None and r.get("lz") is not None
          and r.get("hit") in (0, 1)]
    for r in ok:
        r["zc"] = zc(r["lz"])
        r["prot"] = r["ser"].endswith("PROT")
        r["stat"] = "3" if "3PT" in r["ser"] else "P"
    trk = [r for r in ok if r["src"] == "trk" and r.get("bid") is not None and (r["ask"] - r["bid"]) < 0.05]
    plc = [r for r in ok if r["src"] == "plc"]
    # events already analysed by CLA-142 (player, date, rung, stat) -> not new evidence
    seen = {(r["sd"], r["nm"], r["k"], r["stat"]) for r in trk if r.get("in142")}
    for r in plc:
        r["new"] = (r["sd"], r.get("nm"), r["k"], r["stat"]) not in seen
    for r in trk:
        r["new"] = not r.get("in142")
    kd = lambda r: r["sd"]
    kg = lambda r: (r["sd"], r.get("opp"), r.get("nm"))

    def table(title, rows, key):
        print("\n" + title)
        for c in ("HI", "MID", "LO", "ALL"):
            sub = rows if c == "ALL" else [r for r in rows if r["zc"] == c]
            print(f"  {c:4s}", fmt(cl_stats(sub, key)))

    # A1: threes YES floors, by band, by evidence set
    for lo, hi, lab in ((0.90, 1.01, "ask>=0.90"), (0.85, 0.90, "ask 0.85-0.90"), (0.85, 1.01, "ask>=0.85")):
        y3 = lambda r: r["stat"] == "3" and r["side"] == "yes" and lo <= r["ask"] < hi
        table(f"A1 tracked plain threes YES {lab}, analysed", [r for r in trk if y3(r) and not r["new"]], kd)
        table(f"A1 tracked plain threes YES {lab}, NEW", [r for r in trk if y3(r) and r["new"]], kd)
        table(f"A1 placed PROT threes YES {lab}, all", [r for r in plc if y3(r) and r["prot"]], kg)
        table(f"A1 placed PROT threes YES {lab}, NEW events", [r for r in plc if y3(r) and r["prot"] and r["new"]], kg)
        table(f"A1 placed plain threes YES {lab}, all", [r for r in plc if y3(r) and not r["prot"]], kg)

    # A2: rule replay on the out-of-sample pool (tracked NEW + placed PROT NEW), de-duplicated by event
    def oos_pool(stat, side, lo, hi=1.01):
        pool, used = [], set()
        for r in sorted([x for x in plc if x["prot"] or side == "no"], key=lambda x: x["sd"]) + \
                sorted(trk, key=lambda x: x["sd"]):
            if r["stat"] != stat or r["side"] != side or not (lo <= r["ask"] < hi) or not r["new"]:
                continue
            k = (r["sd"], r.get("nm"), r["k"])
            if k in used:
                continue
            used.add(k)
            pool.append(r)
        return pool

    rules = {
        "BASE  (keep all)": lambda r: True,
        "INC-HI (keep HI only)": lambda r: r["zc"] == "HI",
        "VETO-LO (drop LO)": lambda r: r["zc"] != "LO",
        "VETO-HI (drop HI)": lambda r: r["zc"] != "HI",
        "MID only": lambda r: r["zc"] == "MID",
    }
    for stat, side, lo, lab in (("3", "yes", 0.90, "threes YES 90c+"), ("3", "yes", 0.85, "threes YES 85c+"),
                                ("P", "yes", 0.85, "points YES 85c+"), ("3", "no", 0.90, "threes NO 90c+")):
        pool = oos_pool(stat, side, lo)
        print(f"\nA2 out-of-sample pool, {lab}: {len(pool)} distinct player-game-rung events, "
              f"{len({r['sd'] for r in pool})} dates")
        for name, f in rules.items():
            kept = [r for r in pool if f(r)]
            drop = [r for r in pool if not f(r)]
            print(f"  {name:22s} kept {fmt(cl_stats(kept, kd))}")
            if drop:
                print(f"  {'':22s} drop {fmt(cl_stats(drop, kd))}")

    # A3: chronological blocks, fixed rule, all tracked threes YES 90c+ (analysed + new)
    y = [r for r in trk if r["stat"] == "3" and r["side"] == "yes" and r["ask"] >= 0.90]
    dates = sorted({r["sd"] for r in y})
    print("\nA3 tracked threes YES 90c+ dates", dates)
    blocks = [dates[i * len(dates) // 4:(i + 1) * len(dates) // 4] for i in range(4)]
    for b in blocks:
        sub = [r for r in y if r["sd"] in b]
        print(f"  block {b[0]}..{b[-1]}")
        for c in ("HI", "MID", "LO"):
            print(f"    {c:4s}", fmt(cl_stats([r for r in sub if r["zc"] == c], kd)))

    # A4: expanding-window learned veto (walk-forward): on each date, veto the class whose
    # hit-ask on earlier dates is worst, if it has >= 15 earlier legs and is below -0.02
    for lab, sel in (("threes YES 90c+", lambda r: r["stat"] == "3" and r["side"] == "yes" and r["ask"] >= 0.90),
                     ("threes YES 85c+", lambda r: r["stat"] == "3" and r["side"] == "yes" and r["ask"] >= 0.85),
                     ("threes NO 90c+", lambda r: r["stat"] == "3" and r["side"] == "no" and r["ask"] >= 0.90),
                     ("points YES 90c+", lambda r: r["stat"] == "P" and r["side"] == "yes" and r["ask"] >= 0.90)):
        pool = [r for r in trk if sel(r)]
        ds = sorted({r["sd"] for r in pool})
        kept, vetoed, hist = [], [], []
        for d in ds:
            today = [r for r in pool if r["sd"] == d]
            worst, wv = None, -0.02
            for c in ("HI", "MID", "LO"):
                h = [r for r in hist if r["zc"] == c]
                if len(h) >= 15:
                    v = sum(r["hit"] - r["ask"] for r in h) / len(h)
                    if v < wv:
                        worst, wv = c, v
            for r in today:
                (vetoed if r["zc"] == worst else kept).append(r)
            hist += today
        print(f"\nA4 learned class veto, tracked {lab}")
        print("  all   ", fmt(cl_stats(pool, kd)))
        print("  kept  ", fmt(cl_stats(kept, kd)))
        print("  vetoed", fmt(cl_stats(vetoed, kd)))

    # A5: calibration of the ask inside each class, threes YES, tracked, by 5c band
    print("\nA5 calibration by class and ask band (tracked plain threes YES, width < 5c)")
    for lo, hi in ((0.80, 0.85), (0.85, 0.90), (0.90, 0.93), (0.93, 0.97), (0.97, 1.01)):
        row = []
        for c in ("HI", "MID", "LO"):
            s = cl_stats([r for r in trk if r["stat"] == "3" and r["side"] == "yes" and lo <= r["ask"] < hi
                          and r["zc"] == c], kd)
            row.append(f"{c} n={s['n']} hit={s['hit']:.3f} ask={s['ask']:.3f}" if s else f"{c} n=0")
        print(f"  {lo:.2f}-{hi:.2f}: " + " | ".join(row))


# --------------------------------------------------------------------- part B
def part_b():
    games = rj(GAMES)
    asof = {}
    for r in rj(ASOF):
        if r.get("tg") == 3 and r.get("g") and r.get("f"):
            asof[(r["g"], str(r["id"]))] = r
    close = {r["g"]: r for r in rj(CLOSE)}
    rows = []
    hist = defaultdict(list)              # player id -> list of prior (pts)
    for g in sorted(games, key=lambda x: x["dt"]):
        slate = g["dt"][:10]
        if slate >= HOLDOUT_FROM:
            continue
        tot = sum(t["s"] for t in g["teams"])
        cl = close.get(g["id"], {})
        ou = cl.get("ou") or cl.get("tot")
        for p in g["players"]:
            a = asof.get((g["id"], str(p["id"])))
            prior = hist[p["id"]][-20:]
            if a and (p.get("min") or 0) > 0:
                f, P, OD = a["f"], a.get("P") or {}, a.get("OD") or {}
                mu3 = f.get("mu3")
                if mu3 is not None and (P.get("nw") or 0) >= 8 and (OD.get("n") or 0) >= 8:
                    p0 = 1 - math.exp(-mu3)
                    # points floor rung: largest of 5..30 step 5 reached in >= 90% of prior window games
                    krung = None
                    if len(prior) >= 10:
                        for k in (30, 25, 20, 15, 10, 5):
                            if sum(1 for x in prior if x >= k) / len(prior) >= 0.90:
                                krung = k
                                break
                    rows.append(dict(g=g["id"], d=slate, t=p["t"], id=p["id"], n=p["n"], tpm=p.get("tpm") or 0,
                                     pts=p.get("pts") or 0, mu3=mu3, p0=p0, pmin=f.get("pmin") or 0,
                                     lz=f.get("lz"), fl=math.log(f["ix"]["idx_flat"]) if f.get("ix") else None,
                                     hit=1 if (p.get("tpm") or 0) >= 1 else 0, krung=krung,
                                     phit=(1 if (p.get("pts") or 0) >= krung else 0) if krung else None,
                                     tot=tot, ou=ou))
            if (p.get("min") or 0) > 0:
                hist[p["id"]].append(p.get("pts") or 0)
    print("B0 player-games with as-of state", len(rows))

    def boot(stat, units, B=400, seed=7):
        rnd = random.Random(seed)
        keys = list(units.keys())
        vals = []
        for _ in range(B):
            samp = [units[rnd.choice(keys)] for _ in keys]
            v = stat([x for u in samp for x in u])
            if v is not None:
                vals.append(v)
        m = sum(vals) / len(vals)
        return math.sqrt(sum((v - m) ** 2 for v in vals) / (len(vals) - 1))

    def phi(pairs):
        n = len(pairs)
        if n < 5:
            return None
        a = sum(x for x, _ in pairs) / n
        b = sum(y for _, y in pairs) / n
        if a in (0, 1) or b in (0, 1):
            return None
        ab = sum(x * y for x, y in pairs) / n
        return (ab - a * b) / math.sqrt(a * (1 - a) * b * (1 - b))

    for thr, lab in ((0.85, "p0>=0.85 (mean made threes >= 1.90)"), (0.90, "p0>=0.90 (>= 2.30)"),
                     (0.78, "p0>=0.78 (>= 1.50)")):
        fl = [r for r in rows if r["p0"] >= thr and r["pmin"] >= 20]
        n = len(fl)
        hr = sum(r["hit"] for r in fl) / n
        print(f"\nB1 synthetic 1+ threes floors {lab}: legs={n} hit={hr:.4f} mean p0={sum(r['p0'] for r in fl)/n:.4f} "
              f"games={len({r['g'] for r in fl})}")
        byg = defaultdict(list)
        for r in fl:
            byg[r["g"]].append(r)
        byd = defaultdict(list)
        for r in fl:
            byd[r["d"]].append(r)
        tm, op = defaultdict(list), defaultdict(list)
        for g, rs in byg.items():
            for i in range(len(rs)):
                for j in range(i + 1, len(rs)):
                    pr = (1 - rs[i]["hit"], 1 - rs[j]["hit"], rs[i], rs[j])
                    (tm if rs[i]["t"] == rs[j]["t"] else op)[g].append(pr)
        ctl = defaultdict(list)
        rnd = random.Random(3)
        for d, rs in byd.items():
            for i in range(len(rs)):
                for j in range(i + 1, len(rs)):
                    if rs[i]["g"] != rs[j]["g"] and rnd.random() < 0.15:
                        ctl[d].append((1 - rs[i]["hit"], 1 - rs[j]["hit"], rs[i], rs[j]))
        for name, U in (("teammates, same game", tm), ("opponents, same game", op), ("same slate, other game", ctl)):
            allp = [x for u in U.values() for x in u]
            if not allp:
                continue
            st = lambda ps: phi([(a, b) for a, b, _, _ in ps])
            both = sum(1 for a, b, _, _ in allp if a and b)
            ma = sum(a for a, _, _, _ in allp) / len(allp)
            mb = sum(b for _, b, _, _ in allp) / len(allp)
            anymiss = sum(1 for a, b, _, _ in allp if a or b) / len(allp)
            print(f"  {name:24s} pairs={len(allp):5d} units={len(U):3d} miss-miss={both:3d} "
                  f"expected={len(allp)*ma*mb:6.2f} phi={st(allp):+.4f} se={boot(st, U):.4f} "
                  f"P(pair clean)={1-anymiss:.4f} indep={(1-ma)*(1-mb):.4f}")
        # team-level overdispersion: teams with >= 2 floors
        byt = defaultdict(list)
        for r in fl:
            byt[(r["g"], r["t"])].append(r)
        for cls, f in (("all", lambda x: True), ("vs HI defence (flat log idx >= +0.03)", lambda x: x >= CUT),
                       ("vs LO defence (<= -0.03)", lambda x: x <= -CUT), ("vs MID", lambda x: -CUT < x < CUT)):
            T = [rs for rs in byt.values() if len(rs) >= 2 and rs[0]["fl"] is not None and f(rs[0]["fl"])]
            if not T:
                continue
            legs_ = [r for rs in T for r in rs]
            p = sum(r["hit"] for r in legs_) / len(legs_)
            allhit = sum(1 for rs in T if all(r["hit"] for r in rs)) / len(T)
            exp = sum(math.prod([p] * len(rs)) for rs in T) / len(T)
            m2 = sum(1 for rs in T if sum(1 - r["hit"] for r in rs) >= 2)
            exp2 = sum(1 - p ** len(rs) - len(rs) * (1 - p) * p ** (len(rs) - 1) for rs in T)
            print(f"  team-games with 2+ floors, {cls}: teams={len(T)} legs={len(legs_)} leg hit={p:.4f} "
                  f"all-hit={allhit:.4f} indep={exp:.4f} teams with 2+ misses={m2} expected={exp2:.1f}")
        # single-leg hit by player zone class
        for c in ("HI", "MID", "LO"):
            s = [r for r in fl if zc(r["lz"]) == c]
            if s:
                print(f"  leg hit by zone class {c}: n={len(s)} hit={sum(r['hit'] for r in s)/len(s):.4f} "
                      f"p0={sum(r['p0'] for r in s)/len(s):.4f}")

    # B2: floors vs game total tail (booster independence)
    fl = [r for r in rows if r["p0"] >= 0.85 and r["pmin"] >= 20 and r["ou"]]
    print(f"\nB2 threes floors (p0>=0.85) with a closing total: {len(fl)} legs")
    for lab, f in (("total <= close-20", lambda r: r["tot"] - r["ou"] <= -20),
                   ("close-20 < total < close+20", lambda r: -20 < r["tot"] - r["ou"] < 20),
                   ("total >= close+20", lambda r: r["tot"] - r["ou"] >= 20),
                   ("total < close", lambda r: r["tot"] < r["ou"]), ("total > close", lambda r: r["tot"] > r["ou"])):
        s = [r for r in fl if f(r)]
        if s:
            print(f"  {lab:28s} legs={len(s):4d} games={len({r['g'] for r in s}):3d} "
                  f"hit={sum(r['hit'] for r in s)/len(s):.4f}")
    pairs = [(1 - r["hit"], 1 if r["tot"] - r["ou"] >= 20 else 0) for r in fl]
    print("  phi(threes floor miss, NO Over close+20 booster miss) =", round(phi(pairs), 4))
    pairs = [(1 - r["hit"], 1 if r["tot"] - r["ou"] <= -20 else 0) for r in fl]
    print("  phi(threes floor miss, YES Over close-20 booster miss) =", round(phi(pairs), 4))

    # B3: same-player stack: 1+ threes floor and a points floor
    st = [r for r in rows if r["p0"] >= 0.85 and r["pmin"] >= 20 and r["krung"]]
    n = len(st)
    a = sum(1 - r["hit"] for r in st) / n
    b = sum(1 - r["phit"] for r in st) / n
    ab = sum(1 for r in st if not r["hit"] and not r["phit"])
    print(f"\nB3 same-player stack (1+ threes floor and 90%-window points floor): n={n} threes miss={a:.4f} "
          f"points miss={b:.4f} both miss={ab} expected indep={n*a*b:.1f} "
          f"phi={phi([(1-r['hit'], 1-r['phit']) for r in st]):+.4f} "
          f"P(both hit)={sum(1 for r in st if r['hit'] and r['phit'])/n:.4f} indep={(1-a)*(1-b):.4f}")
    # teammates: threes floor of A with points floor of B
    byt = defaultdict(list)
    for r in st:
        byt[(r["g"], r["t"])].append(r)
    pr = [(1 - x["hit"], 1 - y["phit"]) for rs in byt.values() for x in rs for y in rs if x["id"] != y["id"]]
    print(f"   teammate cross (A threes floor, B points floor): pairs={len(pr)} phi={phi(pr):+.4f}")


# --------------------------------------------------------------------- part C
def part_c():
    led = [r for r in rj(LEDGER) if (r.get("slate_date") or r.get("date") or "") < HOLDOUT_FROM]
    nb3 = [r for r in led if str(r.get("market", "")).startswith("KXNBA3PT") and r.get("result") in ("hit", "miss")]
    print("C1 ledger NBA threes ticket-legs", len(nb3), "tickets", len({r["combo"] for r in nb3}),
          "by market/side", dict(sorted({(r["market"], r["side"]): 0 for r in nb3}.items())))
    cnt = defaultdict(int)
    for r in nb3:
        cnt[(r["market"], r["side"], r["result"])] += 1
    print("   ", dict(sorted(cnt.items())))
    byt = defaultdict(list)
    for r in nb3:
        byt[r["combo"]].append(r)
    dist = defaultdict(int)
    same_def = defaultdict(int)
    co = dict(pairs=0, mm=0, m=0)
    for c, rs in byt.items():
        ys = [r for r in rs if r["side"] == "yes"]
        dist[len(ys)] += 1
        gm = defaultdict(list)
        for r in ys:
            # game key and player team from the ticker: KXNBA3PT[PROT]-26DEC21AAABBB-AAAPLAYER#-k
            parts = r["ticker"].split("-")
            gk = parts[1] if len(parts) > 2 else None
            tm = None
            if gk and len(parts) > 2:
                teams = gk[7:]
                for L in (3, 2, 4):
                    if parts[2].startswith(teams[:L]) or parts[2].startswith(teams[-L:]):
                        tm = teams[:L] if parts[2].startswith(teams[:L]) else teams[-L:]
                        break
            gm[(gk, tm)].append(r)
        mx = max((len(v) for v in gm.values()), default=0)
        same_def[mx] += 1
        for v in gm.values():
            for i in range(len(v)):
                for j in range(i + 1, len(v)):
                    co["pairs"] += 1
                    a, b = v[i]["result"] == "miss", v[j]["result"] == "miss"
                    co["mm"] += a and b
                    co["m"] += a + b
    print("   YES threes legs per ticket:", dict(sorted(dist.items())))
    print("   max YES threes legs against one defence per ticket:", dict(sorted(same_def.items())))
    print("   same-defence YES pairs:", co)


if __name__ == "__main__":
    parts = sys.argv[1:] or ["A", "B", "C"]
    if "A" in parts:
        part_a()
    if "B" in parts:
        part_b()
    if "C" in parts:
        part_c()

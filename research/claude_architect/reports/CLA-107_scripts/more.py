"""CLA-107 extra sections. Read-only. Run: python3 -I more.py <tod|sides|mix|onemiss|late>"""
import json, glob, math, sys, collections, statistics as st
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-107_scripts")
import analyze as A

LN20, LN300, LN3000 = math.log(20), math.log(300), math.log(3000)


def curve_lnq(u):
    return u - 0.1491 * max(0, u - LN20) - 0.2844 * max(0, u - LN300) - 0.4073 * max(0, u - LN3000)


def tod():
    rows = [r for r in A.load_obs() if r["posted"] >= 20 and not r.get("in_game")]
    for r in rows:
        u = math.log(r["posted"])
        r["res"] = math.log(1 / r["P"]) - curve_lnq(u)
        t = A.ts(r.get("ts"))
        r["t"] = t
        r["hour"] = None
        if r.get("ts") and len(r["ts"]) >= 13:
            try:
                r["hour"] = int(r["ts"][11:13])
            except Exception:
                pass
    print("obs posted>=20 not in-game:", len(rows), "residual = ln(actual quote) - ln(CLA-079 curve); positive = better than curve")
    print("== by local hour (PT) of the RFQ")
    for lo, hi in ((0, 6), (6, 10), (10, 13), (13, 16), (16, 19), (19, 24)):
        g = [r for r in rows if r["hour"] is not None and lo <= r["hour"] < hi]
        if g:
            nq = [r.get("nq") for r in g if r.get("nq")]
            print("hour %02d-%02d n %3d days %2d median res %+.3f mean res %+.3f median nq %s" % (lo, hi, len(g), len(set(r["day"] for r in g)), st.median([r["res"] for r in g]), sum(r["res"] for r in g) / len(g), st.median(nq) if nq else "-"))
    days = collections.defaultdict(list)
    for r in rows:
        if r.get("day"):
            days[r["day"]].append(r["res"])
    allr = [x for v in days.values() for x in v]
    gm = sum(allr) / len(allr)
    ssb = sum(len(v) * (sum(v) / len(v) - gm) ** 2 for v in days.values())
    sst = sum((x - gm) ** 2 for x in allr)
    print("== residual variance: total SD %.3f | between-day share of sum of squares %.2f | days %d" % (math.sqrt(sst / len(allr)), ssb / sst, len(days)))
    print("day medians:", " ".join("%s:%+.2f(n%d)" % (d[5:], st.median(v), len(v)) for d, v in sorted(days.items())))
    print("== order within the day (fills only, sorted by time): residual by sequence position")
    seq = collections.defaultdict(list)
    fills = collections.defaultdict(list)
    for r in rows:
        if r["src"] == "fill" and r["t"] and r.get("day"):
            fills[r["day"]].append(r)
    first_last = []
    for d, g in fills.items():
        g.sort(key=lambda r: r["t"])
        for i, r in enumerate(g):
            seq["1" if i == 0 else "2-3" if i < 3 else "4-6" if i < 6 else "7-12" if i < 12 else "13+"].append(r["res"] - st.median([x["res"] for x in g]))
        if len(g) >= 6:
            h = len(g) // 2
            first_last.append((d, st.median([x["res"] for x in g[:h]]), st.median([x["res"] for x in g[h:]]), len(g)))
    for k in ("1", "2-3", "4-6", "7-12", "13+"):
        if seq.get(k):
            print("position %-5s n %3d median residual minus day median %+.3f" % (k, len(seq[k]), st.median(seq[k])))
    print("first half vs second half of the day's fills (days with 6+ fills):")
    for d, a, b, n in sorted(first_last):
        print("  %s n %2d first %+.2f second %+.2f diff %+.2f" % (d, n, a, b, b - a))
    if first_last:
        diffs = [b - a for _, a, b, _ in first_last]
        print("  days", len(diffs), "median diff %+.3f" % st.median(diffs), "days where second half worse:", sum(1 for x in diffs if x < 0))
    print("== legs per game and residual (posted >= 100)")
    for lo, hi in ((0, 2.0001), (2.0001, 4), (4, 8), (8, 99)):
        g = [r for r in rows if r["posted"] >= 100 and r.get("n") and r.get("n_games") and lo < r["n"] / r["n_games"] <= hi]
        if g:
            print("legs/game (%.0f,%.0f] n %3d median res %+.3f median keep %.2f" % (lo, hi, len(g), st.median([r["res"] for r in g]), st.median([r["keep"] for r in g])))


def sides():
    rows, _ = A.load_legs()
    dates = sorted(set(r["date"] for r in rows))
    cut = [dates[len(dates) // 3], dates[2 * len(dates) // 3]]
    print("period cuts:", dates[0], cut, dates[-1])

    def per(d):
        return 0 if d < cut[0] else 1 if d < cut[1] else 2
    groups = (("NO legs (player + team), 85-95c", lambda r: r["side"] == "no" and r["band"] in ("85-90", "90-95")),
              ("NO player props, 85-95c", lambda r: r["cls"] == "PLAYER_NO" and r["band"] in ("85-90", "90-95")),
              ("YES legs (all), 85-95c", lambda r: r["side"] == "yes" and r["band"] in ("85-90", "90-95")),
              ("YES player props incl *PROT, 85-95c", lambda r: r["cls"] in ("PROT_YES", "PLAYER_YES_STD") and r["band"] in ("85-90", "90-95")),
              ("any leg 80-85c", lambda r: r["band"] == "80-85"),
              ("any leg 95-98c", lambda r: r["band"] == "95-98"))
    for name, f in groups:
        out = []
        for p in (0, 1, 2):
            g = [r for r in rows if f(r) and per(r["date"]) == p]
            if g:
                a = sum(r["ask"] for r in g) / len(g); h = sum(r["y"] for r in g) / len(g); se = A.clus_se(g)
                out.append("P%d n %4d gap %+5.2f (%s) k %s" % (p + 1, len(g), 100 * (h - a), A.fmt(100 * se if se else None, 2), A.fmt(A.kappa(h, a), 2)))
        print("%-38s | " % name + " | ".join(out))
    print("== walk-forward side rule: at each test date the side with the better prior hit-minus-ask (85-95c, all earlier dates) is labelled FAVOURED")
    acc = {"yes": [0.0, 0], "no": [0.0, 0]}
    by_date = collections.defaultdict(list)
    for r in rows:
        if r["band"] in ("85-90", "90-95"):
            by_date[r["date"]].append(r)
    fav = []; unf = []; picks = collections.Counter()
    for i, d in enumerate(sorted(by_date)):
        if i >= 12 and acc["yes"][1] >= 200 and acc["no"][1] >= 200:
            gy = acc["yes"][0] / acc["yes"][1]; gn = acc["no"][0] / acc["no"][1]
            side = "no" if gn > gy else "yes"
            picks[side] += 1
            for r in by_date[d]:
                (fav if r["side"] == side else unf).append(r)
        for r in by_date[d]:
            acc[r["side"]][0] += r["y"] - r["ask"]; acc[r["side"]][1] += 1
    print("test dates by favoured side:", dict(picks))
    for name, g in (("FAVOURED side", fav), ("other side", unf)):
        a = sum(r["ask"] for r in g) / len(g); h = sum(r["y"] for r in g) / len(g); se = A.clus_se(g)
        print("%-14s n %4d dates %2d ask %.4f hit %.4f gap %+5.2f (%s) Brier(ask) %.4f kappa %s" % (name, len(g), len(set(r["date"] for r in g)), a, h, 100 * (h - a), A.fmt(100 * se, 2), sum((r["y"] - r["ask"]) ** 2 for r in g) / len(g), A.fmt(A.kappa(h, a), 2)))
    df = collections.defaultdict(lambda: [0.0, 0, 0.0, 0])
    for r in fav:
        df[r["date"]][0] += r["y"] - r["ask"]; df[r["date"]][1] += 1
    for r in unf:
        df[r["date"]][2] += r["y"] - r["ask"]; df[r["date"]][3] += 1
    dd = [v[0] / v[1] - v[2] / v[3] for v in df.values() if v[1] >= 10 and v[3] >= 10]
    if len(dd) > 2:
        m = sum(dd) / len(dd); sd = st.stdev(dd)
        print("per-date difference (favoured minus other) in hit-minus-ask: dates %d mean %+.2f pts SE %.2f t %.2f; dates favoured better: %d" % (len(dd), 100 * m, 100 * sd / math.sqrt(len(dd)), m / (sd / math.sqrt(len(dd))), sum(1 for x in dd if x > 0)))


def mix():
    cells = json.load(open(A.REP + "CLA-107_scripts/leg_test_cells.json"))
    windows = {100: (163, 167, 205), 250: (417, 417, 560), 500: (833, 833, 1350), 1000: (1667, 1667, 2100)}
    print("== payout at the rung price for a $5 all-in target")
    for k, p in A.RUNG_PRICE.items():
        c = p * (1 + 0.07 * (1 - p)); cu = math.ceil(c * 10000 - 1e-9) / 10000
        n = math.floor(5 / cu * 100) / 100
        print("%5dx price $%.4f all-in per contract $%.6f (rounded up $%.4f) contracts %.2f payout $%.2f cost $%.4f all-in multiple %.1f" % (k, p, c, cu, n, n, n * cu, 1 / c))
    print("\n== legs needed and ticket hit probability by class x band (test-period hit rate h, mean ask a): N = ceil(ln posted / ln(1/a)); P_hit = h^N")
    print("posted targets: floor-compliant ceiling (rung / 0.60) and reach-optimal")
    for cls in ("PLAYER_NO", "TEAM_NO", "PLAYER_YES_STD", "PROT_YES", "TEAM_YES", "ALL"):
        for b in ("80-85", "85-90", "90-95", "95-98"):
            v = cells.get("%s|%s" % (cls, b))
            if not v:
                continue
            n, a, h, k = v
            out = "%-15s %-6s n %4d a %.3f h %.3f k %s |" % (cls, b, n, a, h, A.fmt(k, 2))
            for R in (100, 250, 500, 1000):
                for posted in (R / 0.6, windows[R][2]):
                    N = math.ceil(math.log(posted) / math.log(1 / a))
                    ph = h ** N if 0 < h < 1 else float("nan")
                    out += " %dx@%d: N %d p %.3f%%" % (R, posted, N, 100 * ph)
            print(out)
    print("\n== ticket hit probability = posted^(-kappa) at the two posted targets")
    for kap in (0.90, 0.95, 1.00, 1.06, 1.15, 1.50):
        out = "kappa %.2f |" % kap
        for R in (100, 250, 500, 1000):
            for posted in (R / 0.6, windows[R][2]):
                out += " %dx@%d %.3f%%" % (R, posted, 100 * posted ** (-kap))
        print(out)
    print("\n== reach probability at the two posted targets (logistic fits from analyze.py rungs: ALL / recent)")
    fits = {100: ((163, 3.65), (185, 4.43)), 250: ((550, 3.09), (477, 2.61)), 500: ((1922, 1.66), (1081, 3.15)), 1000: ((16039, 1.15), (37192, 0.88))}
    for R in (100, 250, 500, 1000):
        for posted in (R / 0.6, windows[R][2]):
            ps = [1 / (1 + math.exp(-b * math.log(posted / x50))) for x50, b in fits[R]]
            print("%5dx posted %5.0f reach ALL %.2f recent %.2f | all-in fill-to-fair if quote lands exactly on rung %.2f" % (R, posted, ps[0], ps[1], (1 / (A.RUNG_PRICE[R] * (1 + 0.07 * (1 - A.RUNG_PRICE[R])))) / posted))


def onemiss():
    rows = [r for r in A.load_obs() if r["src"] == "fill" and (r.get("outcome") or {}).get("lg_complete") and r.get("mean_ask") and r.get("n")]
    print("graded fills", len(rows))
    for lo, hi, name in ((0, 50, "<50x"), (50, 175, "100x rung"), (175, 375, "250x rung"), (375, 750, "500x rung"), (750, 1e9, "1000x rung")):
        g = [r for r in rows if lo <= r["allin"] < hi]
        if not g:
            continue
        e0 = sum(r["A"] for r in g)
        e1 = sum(r["A"] * (1 + r["n"] * (1 - r["gm_ask"]) / r["gm_ask"]) for r in g if r.get("gm_ask"))
        o0 = sum(1 for r in g if r["outcome"].get("lg_n_miss") == 0)
        o1 = sum(1 for r in g if (r["outcome"].get("lg_n_miss") or 0) <= 1)
        ms = sorted(r["outcome"].get("lg_n_miss") or 0 for r in g)
        print("%-11s n %3d zero-miss obs %d exp %.2f | <=1 miss obs %d exp %.2f | misses min %d median %s" % (name, len(g), o0, e0, o1, e1, ms[0], st.median(ms)))
    print("== by legs per game (all rungs >= 50x all-in): miss ratio")
    for lo, hi in ((0, 2.0001), (2.0001, 4), (4, 8), (8, 99)):
        g = [r for r in rows if r["allin"] >= 50 and r.get("n_games") and lo < r["n"] / r["n_games"] <= hi]
        if g:
            em = sum(r["n"] * (1 - r["mean_ask"]) for r in g); om = sum(r["outcome"].get("lg_n_miss") or 0 for r in g)
            print("legs/game (%.0f,%.0f] tickets %3d misses %d / %.1f ratio %.2f min misses %d" % (lo, hi, len(g), om, em, om / em, min(r["outcome"].get("lg_n_miss") or 0 for r in g)))


def late():
    for f in sorted(glob.glob(A.ROOT + "data/real_bets/2026-12-26_D26L*_PROT_*.json")):
        d = json.load(open(f))
        legs = d.get("legs") or []
        l0 = legs[0] if legs else {}
        print(f.split("/")[-1], "| keys", sorted(k for k in d.keys() if k != "legs")[:60])
        print("   ts", d.get("ts_pt"), "n", len(legs), "posted", d.get("posted_mult"), "yes_price", d.get("yes_price"), "fill", d.get("fill_yes_price"), "placed", d.get("placed"), "decision", d.get("decision"), "mult", d.get("fill_multiple"), "live_legs", d.get("live_legs") if not isinstance(d.get("live_legs"), list) else len(d.get("live_legs")))
        print("   leg0 keys", sorted(l0.keys()) if isinstance(l0, dict) else l0)
        cq = d.get("chosen_quote") or {}
        print("   maker", (cq.get("creator_id") or "")[:8], "no_bid", cq.get("no_bid_dollars"), "games", d.get("games"))


if __name__ == "__main__":
    {"tod": tod, "sides": sides, "mix": mix, "onemiss": onemiss, "late": late}[sys.argv[1]]()

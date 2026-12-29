"""CLA-594 stage 4: live in-game pressure state from ESPN NFL play-by-play.

Source: data/raw/grading/espn_nfl_*.json (89 games, 2026 season, all before 2026-12-27; date checked).
Per offence-half: dropbacks (pass plays + sacks), sacks taken, net pass yards (pass plays + sack yards).
Tests: (1) within-game persistence of sack rate H1 -> H2; (2) does H1 sack rate predict H2 net
pass yards per dropback and H2 dropback volume after controlling for H1 yards/dropback and the
halftime margin (OLS, game-clustered SE)?
Writes halves.jsonl and results_s4.json.
"""
import glob, json, math, statistics as st, collections

OUT = "/workspace/master-betting/research/claude_architect/reports/CLA-594_scripts/"
PASS = {"Pass Reception", "Pass Incompletion", "Passing Touchdown", "Pass Interception Return", "Interception Return Touchdown", "Pass"}
SACK = {"Sack", "Sack Opp Fumble Recovery"}


def ols(X, y, cl):
    k = len(X[0])
    XtX = [[sum(r[i] * r[j] for r in X) for j in range(k)] for i in range(k)]
    Xty = [sum(r[i] * yy for r, yy in zip(X, y)) for i in range(k)]
    M = [XtX[i][:] + [1.0 if i == j else 0.0 for j in range(k)] for i in range(k)]
    for c in range(k):
        piv = max(range(c, k), key=lambda r_: abs(M[r_][c]))
        M[c], M[piv] = M[piv], M[c]
        pv = M[c][c]
        M[c] = [v / pv for v in M[c]]
        for r_ in range(k):
            if r_ != c:
                f = M[r_][c]
                M[r_] = [a - f * b for a, b in zip(M[r_], M[c])]
    inv = [row[k:] for row in M]
    b = [sum(inv[i][j] * Xty[j] for j in range(k)) for i in range(k)]
    e = [yy - sum(bi * xi for bi, xi in zip(b, r)) for r, yy in zip(X, y)]
    S = collections.defaultdict(lambda: [0.0] * k)
    for r, ee, c in zip(X, e, cl):
        for i in range(k):
            S[c][i] += r[i] * ee
    meat = [[sum(s[i] * s[j] for s in S.values()) for j in range(k)] for i in range(k)]
    V = [[sum(inv[i][a] * meat[a][bb] * inv[bb][j] for a in range(k) for bb in range(k)) for j in range(k)] for i in range(k)]
    G = len(S)
    adj = G / (G - 1) if G > 1 else 1
    se = [math.sqrt(V[i][i] * adj) for i in range(k)]
    return b, se, G


def main():
    rows = []
    dates = []
    for f in sorted(glob.glob("/workspace/master-betting/data/raw/grading/espn_nfl_*.json")):
        d = json.load(open(f))
        dt = d["header"]["competitions"][0]["date"]
        dates.append(dt)
        if dt[:10] >= "2026-12-27":
            continue
        comp = d["header"]["competitions"][0]["competitors"]
        hid = [c for c in comp if c["homeAway"] == "home"][0]["team"]["abbreviation"]
        agg = collections.defaultdict(lambda: dict(db=0, sk=0, ny=0))
        margin_h = None
        for dr in d.get("drives", {}).get("previous", []):
            off = dr.get("team", {}).get("abbreviation")
            for p in dr.get("plays", []):
                per = p.get("period", {}).get("number")
                if per is None or per > 4:
                    continue
                h = 1 if per <= 2 else 2
                ty = p.get("type", {}).get("text", "")
                if p.get("isPenalty") and ty not in PASS | SACK:
                    continue
                if ty in PASS or ty in SACK:
                    a = agg[(off, h)]
                    a["db"] += 1
                    a["sk"] += 1 if ty in SACK else 0
                    a["ny"] += p.get("statYardage", 0) or 0
                if per == 2:
                    margin_h = (p.get("homeScore"), p.get("awayScore"))
        if margin_h is None:
            continue
        teams = {k[0] for k in agg}
        for t in teams:
            a1, a2 = agg.get((t, 1)), agg.get((t, 2))
            if not a1 or not a2 or a1["db"] < 8 or a2["db"] < 5:
                continue
            mg = (margin_h[0] - margin_h[1]) * (1 if t == hid else -1)
            rows.append(dict(ev=f.split("_")[-1][:-5], tm=t, db1=a1["db"], sk1=a1["sk"], ny1=a1["ny"], db2=a2["db"], sk2=a2["sk"], ny2=a2["ny"], mg_ht=mg))
    with open(OUT + "halves.jsonl", "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    res = dict(games=len({r["ev"] for r in rows}), team_halves=len(rows), date_min=min(dates)[:10], date_max=max(dates)[:10])
    cl = [r["ev"] for r in rows]
    # (1) persistence: H2 sack rate on H1 sack rate
    X = [[1.0, r["sk1"] / r["db1"]] for r in rows]
    y = [r["sk2"] / r["db2"] for r in rows]
    b, se, G = ols(X, y, cl)
    res["persist_sackrate"] = dict(b=[round(v, 4) for v in b], se=[round(v, 4) for v in se], t=round(b[1] / se[1], 2), mean_h1=round(st.mean(x[1] for x in X), 4), mean_h2=round(st.mean(y), 4))
    # (2) H2 net yards per dropback ~ H1 sack rate + H1 ny/db + halftime margin
    X = [[1.0, r["sk1"] / r["db1"], r["ny1"] / r["db1"], r["mg_ht"] / 7.0] for r in rows]
    y = [r["ny2"] / r["db2"] for r in rows]
    b, se, G = ols(X, y, cl)
    res["h2_ypd"] = dict(names=["c", "sk1_rate", "ypd1", "mg_ht_per7"], b=[round(v, 4) for v in b], se=[round(v, 4) for v in se], t=[round(x / s, 2) for x, s in zip(b, se)], clusters=G)
    # (3) H2 net pass yards total ~ same (volume x efficiency, what a live yardage floor needs)
    y = [r["ny2"] for r in rows]
    b, se, G = ols(X, y, cl)
    res["h2_netyards"] = dict(b=[round(v, 3) for v in b], se=[round(v, 3) for v in se], t=[round(x / s, 2) for x, s in zip(b, se)])
    # (4) sacked 3+ times in H1 vs not: H2 net yards
    hi = [r for r in rows if r["sk1"] >= 3]
    lo = [r for r in rows if r["sk1"] <= 1]
    res["h1_sacks3plus"] = dict(n=len(hi), h2_ny=round(st.mean(r["ny2"] for r in hi), 1) if hi else None, h2_sk=round(st.mean(r["sk2"] for r in hi), 2) if hi else None,
                                n_lo=len(lo), h2_ny_lo=round(st.mean(r["ny2"] for r in lo), 1), h2_sk_lo=round(st.mean(r["sk2"] for r in lo), 2))
    json.dump(res, open(OUT + "results_s4.json", "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()

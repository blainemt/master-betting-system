#!/usr/bin/env python3
"""CLA-071 shared shadow evaluation harness (offline demo run).

Read-only on its inputs (JSONL extracts written by earlier Claude Architect briefs);
writes results.json and results.md next to this file. No database, no network.

Design (the same contract the forward shadow grader uses):
  leg row     = date, side (yes/no or more/less), baseline probability p0, outcome y
  feature row = as-of value built ONLY from games dated strictly before the leg date
  walk-forward= expanding window by slate date; each test date is scored by a model
                fitted on earlier dates only
  B0          = baseline probability as logged before tip
  B1          = B0 recalibrated (Platt on logit p0, shrunk toward identity), prior dates only
  CH_f        = B1 + one feature f with a separate coefficient per side
  intervals   = date-clustered bootstrap (resample slate dates)
Usage: python3 research/claude_architect/reports/CLA-071_scripts/shadow_eval.py
"""
import collections
import json
import math
import re
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent
R = OUT.parent
RNG = np.random.default_rng(71)
NB = 2000


def jl(p):
    return [json.loads(l) for l in open(p) if l.strip()]


def norm(n):
    s = re.sub(r"[^a-z ]", "", str(n).lower().replace("-", " ").replace(".", ""))
    return " ".join(t for t in s.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v"))


# ----------------------------------------------------------------- as-of features
def nba_store():
    rows = collections.defaultdict(list)
    allrows = []
    for g in jl(R / "CLA-067_scripts/pg.jsonl"):
        for p in g["players"]:
            if (p.get("min") or 0) <= 0:
                continue
            rows[norm(p["n"])].append((g["date"], p))
            allrows.append((g["date"], p))
    for k in rows:
        rows[k].sort(key=lambda x: x[0])
    allrows.sort(key=lambda x: x[0])
    return rows, allrows


_LG = {}


def _early(p):
    return 1 if ((p.get("pfq1") or 0) >= 2 or (p.get("pfh1") or 0) >= 3) else 0


def lg_prior(allrows, dt):
    if dt not in _LG:
        n = e = ua = fg = 0
        for d, p in allrows:
            if d >= dt:
                break
            n += 1
            e += _early(p)
            ua += p.get("uast") or 0
            fg += p.get("pfgm") or 0
        _LG[dt] = (e / n if n else None, ua / fg if fg else None)
    return _LG[dt]


def nba_feats(store, player, dt):
    rows, allrows = store
    hist = [p for d, p in rows.get(norm(player), []) if d < dt]  # strictly earlier dates
    f = {}
    if len(hist) < 5:
        return f
    mins = sum(p["min"] for p in hist)
    if mins < 60:
        return f
    S = lambda k: sum((p.get(k) or 0) for p in hist)
    n = len(hist)
    le, lu = lg_prior(allrows, dt)
    f["pf36"] = 36.0 * S("pf") / mins
    if le is not None:
        f["early_foul"] = (sum(_early(p) for p in hist) + 10 * le) / (n + 10)
    f["drv36"] = 36.0 * S("drv") / mins
    f["rim36"] = 36.0 * S("rim") / mins
    if lu is not None:
        f["uast_share"] = (S("uast") + 20 * lu) / (S("pfgm") + 20)
    if S("tpa") >= 15:
        f["c3_share"] = S("c3a") / S("tpa")
        f["pu3_share"] = S("pu3a") / S("tpa")
    if S("reb") >= 20:
        f["oreb_share"] = S("oreb") / S("reb")
    f["min_sd10"] = float(np.std([p["min"] for p in hist[-10:]], ddof=1))
    return f


def nhl_store():
    rows = collections.defaultdict(list)
    for g in jl(R / "CLA-068_scripts/games.jsonl"):
        for p in g["P"]:
            rows[norm(p["n"])].append((g["d"], p))
    for k in rows:
        rows[k].sort(key=lambda x: x[0])
    return rows


def nhl_feats(rows, player, dt):
    hist = [p for d, p in rows.get(norm(player), []) if d < dt]
    f = {}
    if len(hist) < 8:
        return f
    s = sum(p.get("s") or 0 for p in hist)
    m = sum(p.get("m") or 0 for p in hist)
    b = sum(p.get("b") or 0 for p in hist)
    att = s + m + b
    f["att_pg"] = att / len(hist)
    f["ppp_pg"] = sum(p.get("ppp") or 0 for p in hist) / len(hist)
    f["pd_pg"] = sum(p.get("pd") or 0 for p in hist) / len(hist)
    if att >= 25:
        f["sog_conv"] = s / att
        f["blk_share"] = b / att
    return f


# ----------------------------------------------------------------- model
def fit(X, y, ridge, w0):
    w = w0.copy()
    for _ in range(60):
        p = 1 / (1 + np.exp(-(X @ w)))
        g = X.T @ (p - y) + ridge * (w - w0)
        H = (X * (p * (1 - p))[:, None]).T @ X + np.diag(ridge) + 1e-9 * np.eye(len(w))
        step = np.linalg.solve(H, g)
        w = w - step
        if np.max(np.abs(step)) < 1e-9:
            break
    return w


def sig(z):
    return 1 / (1 + np.exp(-z))


try:
    from scipy.stats import t as _t
    TCRIT = lambda df: float(_t.ppf(0.975, df))
except Exception:  # fallback: conservative constant
    TCRIT = lambda df: 2.3


def boot(d, cols, fn):
    """[estimate, bootstrap lo, bootstrap hi, jackknife-t lo, jackknife-t hi], clusters = slate dates."""
    ud = np.unique(d)
    if len(ud) == 0:
        return [None, None, None, None, None]
    M = np.array([[float(c[d == u].sum()) for c in cols] for u in ud])
    tot = M.sum(0)
    est = fn(tot)
    out = [est, None, None, None, None]
    if est is None:
        return out
    out[0] = float(est)
    bs = []
    for _ in range(NB):
        v = fn(M[RNG.integers(0, len(ud), len(ud))].sum(0))
        if v is not None and np.isfinite(v):
            bs.append(v)
    if len(bs) >= 100:
        lo, hi = np.percentile(bs, [2.5, 97.5])
        out[1], out[2] = float(lo), float(hi)
    D = len(ud)
    jv = [fn(tot - M[i]) for i in range(D)]
    if D >= 3 and all(v is not None and np.isfinite(v) for v in jv):
        jv = np.array(jv)
        se = math.sqrt((D - 1) / D * float(((jv - jv.mean()) ** 2).sum()))
        tc = TCRIT(D - 1)
        out[3], out[4] = float(est - tc * se), float(est + tc * se)
    return out


def ratio(v):
    return v[0] / v[1] if v[1] > 0 else None


def rdiff(v):
    if v[1] <= 0 or v[3] <= 0:
        return None
    return v[0] / v[1] - v[2] / v[3]


def walk(legs, feats, burn, subsets):
    """legs: list of dict(d, yes(0/1), p0, y, f{...}, ask?)."""
    dates = sorted(set(l["d"] for l in legs))
    di = {d: i for i, d in enumerate(dates)}
    d = np.array([di[l["d"]] for l in legs])
    y = np.array([float(l["y"]) for l in legs])
    yes = np.array([float(l["yes"]) for l in legs])
    p0 = np.clip(np.array([float(l["p0"]) for l in legs]), 0.01, 0.99)
    lp = np.log(p0 / (1 - p0))
    ask = np.array([l.get("ask") if l.get("ask") is not None else np.nan for l in legs], dtype=float)
    F = {f: np.array([l["f"].get(f, np.nan) for l in legs], dtype=float) for f in feats}
    mk = np.array([str(l.get("mk", "")) for l in legs])
    te_all = d >= burn
    pb1 = np.full(len(legs), np.nan)
    pch = {f: np.full(len(legs), np.nan) for f in feats}
    flag = {f: {s: np.zeros(len(legs), bool) for s in subsets} for f in feats}
    coef = {f: None for f in feats}
    smask = {s: fn(yes, p0) for s, fn in subsets.items()}
    for t in range(burn, len(dates)):
        tr = d < t
        te = d == t
        X1 = np.column_stack([np.ones(len(legs)), lp])
        w1 = fit(X1[tr], y[tr], np.array([1.0, 1.0]), np.array([0.0, 1.0]))
        pb1[te] = sig(X1[te] @ w1)
        for f in feats:
            v = F[f]
            ok = ~np.isnan(v)
            if (tr & ok).sum() < 50:
                pch[f][te] = pb1[te]
                continue
            mu, sd = v[tr & ok].mean(), v[tr & ok].std() or 1.0
            z = np.clip(np.where(ok, (v - mu) / sd, 0.0), -3, 3)
            X = np.column_stack([np.ones(len(legs)), lp, z * yes, z * (1 - yes)])
            w = fit(X[tr], y[tr], np.array([1.0, 1.0, 5.0, 5.0]), np.array([0.0, 1.0, 0.0, 0.0]))
            pch[f][te] = sig(X[te] @ w)
            adj = w[2] * z * yes + w[3] * z * (1 - yes)
            coef[f] = [float(w[2]), float(w[3])]
            for s, m in smask.items():
                base = tr & ok & m
                if base.sum() < 30:
                    continue
                thr = np.percentile(adj[base], 20)
                flag[f][s] |= te & ok & m & (adj <= thr) & (adj < 0)
    o = te_all
    res = {"n_legs": int(len(legs)), "n_dates": len(dates), "burn_dates": burn,
           "oos_legs": int(o.sum()), "oos_dates": int(len(dates) - burn),
           "date_range": [dates[0], dates[-1]], "first_test_date": dates[burn] if burn < len(dates) else None}
    br = lambda p: (p - y) ** 2
    ll = lambda p: -(y * np.log(np.clip(p, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1)))
    one = np.ones(len(legs))
    base = {}
    groups = {"all": np.ones(len(legs), bool), "yes_all": yes == 1, "no_all": yes == 0}
    groups.update(smask)
    for gname, gm in groups.items():
        m = o & gm
        if m.sum() == 0:
            continue
        row = {"n": int(m.sum()), "dates": int(len(np.unique(d[m]))),
               "hit": boot(d[m], [y[m], one[m]], ratio),
               "mean_p0": float(p0[m].mean()), "mean_pB1": float(pb1[m].mean()),
               "gap_hit_minus_p0": boot(d[m], [(y - p0)[m], one[m]], ratio),
               "brier_B0": float(br(p0)[m].mean()), "logloss_B0": float(ll(p0)[m].mean()),
               "brier_B1": float(br(pb1)[m].mean()), "logloss_B1": float(ll(pb1)[m].mean())}
        ma = m & ~np.isnan(ask)
        if ma.sum() > 0:
            row["mean_ask"] = float(ask[ma].mean())
            row["hit_minus_ask"] = boot(d[ma], [(y - ask)[ma], one[ma]], ratio)
        base[gname] = row
    res["baseline"] = base
    fa = {}
    for f in feats:
        ok = ~np.isnan(F[f])
        r = {"coverage_oos": float((o & ok).sum() / max(1, o.sum())), "coef_yes_no_last_fold": coef[f]}
        for gname in ["all"] + list(subsets):
            m = o & groups[gname]
            if m.sum() == 0:
                continue
            r[gname] = {
                "n": int(m.sum()),
                "d_brier_x1e4": [None if x is None else 1e4 * x for x in
                                 boot(d[m], [(br(pch[f]) - br(pb1))[m], one[m]], ratio)],
                "d_logloss_x1e4": [None if x is None else 1e4 * x for x in
                                   boot(d[m], [(ll(pch[f]) - ll(pb1))[m], one[m]], ratio)],
            }
        for s in subsets:
            m = o & smask[s] & ok
            fl = flag[f][s] & m
            un = m & ~fl
            r[s + "_flag"] = {
                "n_covered": int(m.sum()), "n_flag": int(fl.sum()), "n_unflag": int(un.sum()),
                "hit_flag": float(y[fl].mean()) if fl.sum() else None,
                "hit_unflag": float(y[un].mean()) if un.sum() else None,
                "p0_flag": float(p0[fl].mean()) if fl.sum() else None,
                "p0_unflag": float(p0[un].mean()) if un.sum() else None,
                "hit_diff_flag_minus_unflag": boot(d[m], [(y * fl)[m], fl[m].astype(float),
                                                          (y * un)[m], un[m].astype(float)], rdiff),
                "gap_diff_flag_minus_unflag": boot(d[m], [((y - p0) * fl)[m], fl[m].astype(float),
                                                          ((y - p0) * un)[m], un[m].astype(float)], rdiff),
            }
            od = np.unique(d[o])
            mid = od[len(od) // 2]
            for hn, hm in (("half1", m & (d < mid)), ("half2", m & (d >= mid))):
                fa_, ua_ = fl & hm, un & hm
                r[s + "_flag"][hn] = [int(fa_.sum()),
                                      float(y[fa_].mean() - y[ua_].mean()) if fa_.sum() and ua_.sum() else None]
            bm = {}
            for k in sorted(set(mk[m])):
                fa_, ua_ = fl & m & (mk == k), un & m & (mk == k)
                bm[k] = [int(fa_.sum()), float(y[fa_].mean()) if fa_.sum() else None,
                         int(ua_.sum()), float(y[ua_].mean()) if ua_.sum() else None]
            r[s + "_flag"]["by_market"] = bm
        fa[f] = r
    res["features"] = fa
    return res


# ----------------------------------------------------------------- panels
NBA_F = ["pf36", "early_foul", "drv36", "rim36", "uast_share", "c3_share", "pu3_share", "oreb_share", "min_sd10"]
NHL_F = ["att_pg", "sog_conv", "blk_share"]


def main():
    nba = nba_store()
    nhl = nhl_store()
    out = {}

    # Panel A: Kalshi NBA rung legs, last pre-tip row (CLA-053 extract)
    legs = []
    for x in jl(R / "CLA-053_scripts/nba_panel_box.jsonl"):
        if x.get("cp") is None or x.get("ask") is None or x.get("bid") is None:
            continue
        if x["ask"] - x["bid"] > 0.05 + 1e-9:
            continue
        legs.append({"d": x["dt"], "yes": 1 if x["side"] == "yes" else 0, "p0": x["cp"], "y": x["hit"],
                     "ask": x["ask"], "mk": x["market"], "f": nba_feats(nba, x["player"], x["dt"])})
    subs = {"floor90_yes": lambda yes, p0: (yes == 1) & (p0 >= 0.90),
            "ceil90_no": lambda yes, p0: (yes == 0) & (p0 >= 0.90)}
    out["A_kalshi_nba"] = walk(legs, NBA_F, 5, subs)

    # Panel B: Dabble delivered More/Less legs (CLA-055 extract), unique by key
    seen, dl = set(), []
    for x in jl(R / "CLA-055_scripts/legs_graded.jsonl"):
        if x.get("cohort") != "delivered" or x["key"] in seen or x.get("p") is None or x.get("hit") not in (0, 1):
            continue
        seen.add(x["key"])
        dl.append(x)
    subs_d = {"more": lambda yes, p0: yes == 1, "less": lambda yes, p0: yes == 0}
    for lg, fn, st, names in (("nba", nba_feats, nba, NBA_F), ("nhl", nhl_feats, nhl, NHL_F)):
        L = [{"d": x["date"], "yes": 1 if x["side"] == "more" else 0, "p0": x["p"], "y": x["hit"],
              "ask": x.get("q"), "f": fn(st, x["player"], x["date"])} for x in dl if x["league"] == lg]
        out["B_dabble_" + lg] = walk(L, names, 6, subs_d)
    L = [{"d": x["date"], "yes": 1 if x["side"] == "more" else 0, "p0": x["p"], "y": x["hit"],
          "ask": x.get("q"), "f": {}} for x in dl]
    out["B_dabble_all"] = walk(L, [], 6, subs_d)

    # Panel C: Kalshi NHL points rung legs (CLA-054 last pre-tip extract + forward tracker results)
    res = {}
    for l in open(R.parent.parent / "forward_tracker/results.jsonl"):
        try:
            x = json.loads(l)
        except Exception:
            continue
        if x.get("status") == "finalized" and x.get("result") in ("yes", "no"):
            res[x["ticker"]] = x["result"]
    idx = collections.defaultdict(set)
    for k in nhl:
        parts = k.split()
        if len(parts) >= 2:
            idx[(parts[0][0] + "".join(parts[1:])).upper()].add(k)
    MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
    legs, stats = [], collections.Counter()
    for x in jl(R / "CLA-054_scripts/ft_last_pretip.jsonl"):
        tk, side = x["l"].rsplit(":", 1)
        if not tk.startswith("KXNHLPTS-"):
            continue
        stats["rows"] += 1
        a = tk.split("-")
        if tk not in res or x.get("c") is None or x.get("a") is None or x.get("b") is None:
            stats["no_result_or_price"] += 1
            continue
        if x["a"] - x["b"] > 0.05 + 1e-9:
            stats["wide_spread"] += 1
            continue
        try:
            dt = "20%s-%02d-%s" % (a[1][:2], MON[a[1][2:5]], a[1][5:7])
        except Exception:
            stats["bad_ticker"] += 1
            continue
        letters = re.sub(r"[^A-Z]", "", a[2])
        cands = set()
        for plen in (3, 2):
            cands |= idx.get(letters[plen:], set())
        name = next(iter(cands)) if len(cands) == 1 else None
        stats["matched" if name else "unmatched"] += 1
        legs.append({"d": dt, "yes": 1 if side == "yes" else 0, "p0": x["c"],
                     "y": 1 if res[tk] == side else 0, "ask": x["a"], "mk": "nhl_points_" + a[3],
                     "f": nhl_feats(nhl, name, dt) if name else {}})
    out["C_kalshi_nhl_points"] = walk(legs, ["att_pg", "sog_conv", "blk_share", "ppp_pg", "pd_pg"], 5, subs)
    out["C_kalshi_nhl_points"]["build_counts"] = dict(stats)

    json.dump(out, open(OUT / "results.json", "w"), indent=1)

    # markdown
    def ci(t, k=1.0, nd=3):
        if t is None or t[0] is None:
            return "n/a"
        if t[1] is None:
            return f"{k*t[0]:.{nd}f}"
        return f"{k*t[0]:.{nd}f} [{k*t[1]:.{nd}f}, {k*t[2]:.{nd}f}]"

    md = []
    for pn, r in out.items():
        if r.get("build_counts"):
            md.append(f"\nbuild counts {pn}: {r['build_counts']}")
        md.append(f"\n### {pn}: {r['n_legs']} legs, {r['n_dates']} dates {r['date_range']}, "
                  f"OOS {r['oos_legs']} legs on {r['oos_dates']} dates from {r['first_test_date']}\n")
        md.append("| group | n | dates | hit [95% CI] | mean p0 | hit - p0 [CI] | mean ask/q | hit - ask [CI] | Brier B0 | LL B0 | Brier B1 | LL B1 |")
        md.append("|---|---:|---:|---|---:|---|---:|---|---:|---:|---:|---:|")
        for g, b in r["baseline"].items():
            md.append(f"| {g} | {b['n']} | {b['dates']} | {ci(b['hit'])} | {b['mean_p0']:.3f} | {ci(b['gap_hit_minus_p0'])} | "
                      f"{b.get('mean_ask', float('nan')):.3f} | {ci(b.get('hit_minus_ask'))} | {b['brier_B0']:.4f} | "
                      f"{b['logloss_B0']:.4f} | {b['brier_B1']:.4f} | {b['logloss_B1']:.4f} |")
        if r["features"]:
            sn = [k for k in next(iter(r["features"].values())) if k.endswith("_flag")]
            gn = [k[:-5] for k in sn]
            md.append("")
            md.append("| feature | coverage | coef yes / no | dLL x1e4 all [CI] | dBrier x1e4 all [CI] | " +
                      " | ".join(f"dLL x1e4 {g} [CI]" for g in gn) + " |")
            md.append("|---|---:|---|---|---|" + "---|" * len(gn))
            for f, v in r["features"].items():
                c = v["coef_yes_no_last_fold"]
                cs = "n/a" if c is None else f"{c[0]:+.3f} / {c[1]:+.3f}"
                md.append(f"| {f} | {v['coverage_oos']:.2f} | {cs} | {ci(v['all']['d_logloss_x1e4'], nd=1)} | "
                          f"{ci(v['all']['d_brier_x1e4'], nd=1)} | " +
                          " | ".join(ci(v[g]['d_logloss_x1e4'], nd=1) if g in v else "n/a" for g in gn) + " |")
            for s in sn:
                md.append("")
                md.append(f"| {s}: feature | covered | flagged | hit flagged | hit unflagged | hit diff [boot CI] | hit diff [jackknife-t CI] | half1 n, diff | half2 n, diff |")
                md.append("|---|---:|---:|---:|---:|---|---|---|---|")
                for f, v in r["features"].items():
                    w = v[s]
                    hf = "n/a" if w["hit_flag"] is None else f"{w['hit_flag']:.3f}"
                    hu = "n/a" if w["hit_unflag"] is None else f"{w['hit_unflag']:.3f}"
                    hd = w['hit_diff_flag_minus_unflag']
                    jk = "n/a" if hd[3] is None else f"[{hd[3]:.3f}, {hd[4]:.3f}]"
                    hs = lambda h: "n/a" if h[1] is None else f"{h[0]}, {h[1]:+.3f}"
                    md.append(f"| {f} | {w['n_covered']} | {w['n_flag']} | {hf} | {hu} | "
                              f"{ci(hd)} | {jk} | {hs(w['half1'])} | {hs(w['half2'])} |")
                for f, v in r["features"].items():
                    hd = v[s]['hit_diff_flag_minus_unflag']
                    if hd[1] is not None and (hd[1] > 0 or hd[2] < 0) and v[s]['n_flag'] >= 50:
                        md.append("")
                        md.append(f"by market, {s} / {f} (flagged n, flagged hit, unflagged n, unflagged hit): " +
                                  "; ".join(f"{k}: {b[0]}, {'n/a' if b[1] is None else round(b[1], 3)}, {b[2]}, "
                                            f"{'n/a' if b[3] is None else round(b[3], 3)}"
                                            for k, b in v[s]['by_market'].items()))
    open(OUT / "results.md", "w").write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""CLA-172 analysis: booster-leg counts, chronological walk-forward validation.
Reads only JSONL/JSON extracts (no database). Run: python3 analysis.py [section ...]
Sections: A B C D E F G H  (default: all)
"""
import json, sys, math, collections
import numpy as np, pandas as pd
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500); pd.set_option("display.max_columns", 40)
R = "/workspace/master-betting/research/claude_architect/reports/"
S = R + "CLA-172_scripts/"
SECT = set(sys.argv[1:]) or set("ABCDEFGH")
rng = np.random.default_rng(20261227)

def cl_se(df, col, by="d"):
    """date-clustered SE of the mean of df[col]"""
    n = len(df); m = df[col].mean()
    g = df.groupby(by)[col].agg(["sum", "count"]); D = len(g)
    if D < 2: return float("nan")
    e = g["sum"] - m * g["count"]
    return math.sqrt((e ** 2).sum() * D / (D - 1)) / n

def rel(df, by, pcols=("a", "m")):
    out = []
    for k, x in df.groupby(by, observed=True):
        x = x.copy(); row = dict(key=k, n=len(x), D=x["d"].nunique(), hit=x["y"].mean())
        for p in pcols:
            x["r_" + p] = x["y"] - x[p]
            row["mean_" + p] = x[p].mean(); row["res_" + p] = x["r_" + p].mean(); row["se_" + p] = cl_se(x, "r_" + p)
            row["brier_" + p] = ((x["y"] - x[p]) ** 2).mean()
        out.append(row)
    return pd.DataFrame(out)

def load_panel():
    df = pd.read_json(S + "panel.jsonl", lines=True, dtype={"g": str})
    df["m"] = (df["a"] + df["b"]) / 2; df["w"] = df["a"] - df["b"]
    df["boost"] = (df["a"] >= 0.80) & (df["a"] <= 0.98) & (df["w"] <= 0.0501) & (df["b"] > 0)
    df["unit"] = df["pl"].fillna(df["tm"]).fillna("game")
    df["lad"] = df["g"] + "|" + df["unit"].astype(str) + "|" + df["mk"].astype(str) + "|" + df["sd"]
    df["plk"] = df["g"] + "|" + df["unit"].astype(str)
    df["fam"] = df["sp"] + "|" + df["mk"].astype(str) + "|" + df["sd"]
    df["band"] = pd.cut(df["a"], [0, 0.80, 0.85, 0.90, 0.95, 0.985, 1.01], right=False,
                        labels=["<80", "80-84", "85-89", "90-94", "95-98", "99+"])
    return df

def irls(X, y, iters=50):
    b = np.zeros(X.shape[1])
    for _ in range(iters):
        z = X @ b; p = 1 / (1 + np.exp(-z)); W = p * (1 - p) + 1e-9
        H = X.T @ (X * W[:, None]) + 1e-6 * np.eye(X.shape[1]); g = X.T @ (y - p)
        step = np.linalg.solve(H, g); b = b + step
        if np.abs(step).max() < 1e-8: break
    return b

def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))

# ---------------------------------------------------------------- A: counts per slate
if "A" in SECT or "B" in SECT or "C" in SECT or "D" in SECT or "E" in SECT:
    df = load_panel()
    print("PANEL legs", len(df), "graded", df["y"].notna().sum(), "dates", df["d"].nunique(), df["d"].min(), df["d"].max())
    print("no bid / zero bid:", int((~(df["b"] > 0)).sum()))
    bs = df[df["boost"]].copy()
    # count features over the whole quoted (logged) universe, graded or not
    bs["n_game"] = bs.groupby("g")["l"].transform("count")
    bs["n_lad"] = bs.groupby("lad")["l"].transform("count")
    bs["n_player"] = bs.groupby("plk")["l"].transform("count")
    bs["n_slate"] = bs.groupby(["d", "sp"])["l"].transform("count")
    bs["n_slate90"] = bs.assign(h=(bs["a"] >= 0.90).astype(int)).groupby(["d", "sp"])["h"].transform("sum")
    bs["rung_pos"] = bs.groupby("lad")["a"].rank(method="first", ascending=False)
    bs["g_games"] = bs.groupby(["d", "sp"])["g"].transform("nunique")
    bs["per_game"] = bs["n_slate"] / bs["g_games"]

if "A" in SECT:
    print("\n=== A. tracker booster counts per slate (sides vs ladders vs players vs games) ===")
    print(df.groupby(["sp", "mk", "sd"]).size().to_string())
    rows = []
    for (d, sp), x in bs.groupby(["d", "sp"]):
        x90 = x[x["a"] >= 0.90]
        rows.append(dict(d=d, sp=sp, s80=len(x), s85=(x["a"] >= 0.85).sum(), s90=len(x90), s95=(x["a"] >= 0.95).sum(),
                         lad80=x["lad"].nunique(), pl80=x["plk"].nunique(), g80=x["g"].nunique(),
                         lad90=x90["lad"].nunique(), pl90=x90["plk"].nunique(), g90=x90["g"].nunique()))
    A = pd.DataFrame(rows)
    A.to_csv(S + "A_slate_counts.csv", index=False)
    agg = A.groupby("sp").agg(slates=("d", "count"), s80_med=("s80", "median"), s90_med=("s90", "median"), s95_med=("s95", "median"),
                              lad80_med=("lad80", "median"), pl80_med=("pl80", "median"), g80_med=("g80", "median"),
                              lad90_med=("lad90", "median"), pl90_med=("pl90", "median"), g90_med=("g90", "median"),
                              s80_sum=("s80", "sum"), lad80_sum=("lad80", "sum"), pl80_sum=("pl80", "sum"), g80_sum=("g80", "sum"),
                              s90_sum=("s90", "sum"), lad90_sum=("lad90", "sum"), pl90_sum=("pl90", "sum"), g90_sum=("g90", "sum"))
    print(agg.T.to_string())
    print(A[A.sp == "nba"].to_string(index=False))
    print(A[A.sp == "nhl"].to_string(index=False))

# ---------------------------------------------------------------- B: definition validation
if "B" in SECT:
    print("\n=== B. booster definition: reliability inside vs outside (graded legs) ===")
    gd = df[df["y"].notna() & (df["b"] > 0)].copy(); gd["y"] = gd["y"].astype(float)
    gd["wcls"] = pd.cut(gd["w"], [-1, 0.0101, 0.0201, 0.0401, 0.0501, 0.0801, 1], labels=["<=1c", "2c", "3-4c", "5c", "6-8c", "9c+"])
    hi = gd[gd["a"] >= 0.80]
    print("-- by sport x band, width<=5c")
    print(rel(hi[hi["w"] <= 0.0501], ["sp", "band"]).round(4).to_string(index=False))
    print("-- by sport x width class, ask 80-98")
    print(rel(hi[hi["a"] <= 0.98], ["sp", "wcls"]).round(4).to_string(index=False))
    print("-- pooled NBA+NHL by band x in/out of width rule")
    x = hi[hi["sp"].isin(["nba", "nhl"])].copy(); x["inw"] = np.where(x["w"] <= 0.0501, "w<=5c", "w>5c")
    print(rel(x, ["inw", "band"]).round(4).to_string(index=False))
    print("-- booster set by family")
    b2 = gd[gd["boost"]]
    print(rel(b2, ["fam"]).round(4).to_string(index=False))
    print("-- booster set 90-98 by family")
    print(rel(b2[b2["a"] >= 0.90], ["fam"]).round(4).to_string(index=False))
    print("-- chronological halves, booster set, by sport")
    dates = sorted(b2["d"].unique()); cut = dates[len(dates) // 2]
    b2 = b2.assign(half=np.where(b2["d"] < cut, "H1", "H2"))
    print("cut", cut); print(rel(b2, ["sp", "half"]).round(4).to_string(index=False))
    print(rel(b2[b2["a"] >= 0.90], ["sp", "half"]).round(4).to_string(index=False))

# ---------------------------------------------------------------- C: count features walk-forward
if "C" in SECT:
    print("\n=== C. count features: tercile residuals and walk-forward logistic ===")
    gb = bs[bs["y"].notna()].copy(); gb["y"] = gb["y"].astype(float); gb["r"] = gb["y"] - gb["m"]
    feats = ["n_game", "n_lad", "n_player", "n_slate", "n_slate90", "rung_pos", "per_game"]
    for sp in ["nba", "nhl", "ncaab"]:
        x = gb[gb["sp"] == sp]
        print("--", sp, "n", len(x), "dates", x["d"].nunique(), "games", x["g"].nunique())
        for f in feats:
            if x[f].nunique() < 3: continue
            try:
                q = pd.qcut(x[f].rank(method="first"), 3, labels=["lo", "mid", "hi"])
            except Exception: continue
            t = []
            for k, xx in x.groupby(q, observed=True):
                t.append(f"{k}: n={len(xx)} f=[{xx[f].min():.0f},{xx[f].max():.0f}] hit={xx['y'].mean():.4f} mid={xx['m'].mean():.4f} res={xx['r'].mean():+.4f} se={cl_se(xx,'r'):.4f}")
            print("  ", f, " | ".join(t))
    # walk-forward: fit on dates < d (min 6 training dates)
    def wf(x, feats_use, name):
        dates = sorted(x["d"].unique()); res = []
        for i, d in enumerate(dates):
            if i < 6: continue
            tr = x[x["d"] < d]; te = x[x["d"] == d]
            if len(tr) < 300 or len(te) == 0: continue
            lt = logit(tr["m"].values); le = logit(te["m"].values)
            Xb = np.column_stack([np.ones(len(tr)), lt]); bb = irls(Xb, tr["y"].values)
            pb = 1 / (1 + np.exp(-(np.column_stack([np.ones(len(te)), le]) @ bb)))
            cols_tr = [np.ones(len(tr)), lt]; cols_te = [np.ones(len(te)), le]
            for f in feats_use:
                v = np.log(tr[f].values.astype(float)); mu, sd = v.mean(), v.std() + 1e-9
                cols_tr.append((v - mu) / sd); cols_te.append((np.log(te[f].values.astype(float)) - mu) / sd)
            bf = irls(np.column_stack(cols_tr), tr["y"].values)
            pf = 1 / (1 + np.exp(-(np.column_stack(cols_te) @ bf)))
            o = te[["d", "y", "m", "a"]].copy(); o["pb"] = pb; o["pf"] = pf; o["gam"] = bf[2] if len(bf) > 2 else np.nan
            res.append(o)
        if not res: return None
        o = pd.concat(res)
        for c in ["m", "a", "pb", "pf"]: o["b_" + c] = (o[c] - o["y"]) ** 2
        o["dfb"] = o["b_pf"] - o["b_pb"]; o["dfm"] = o["b_pf"] - o["b_m"]; o["dbm"] = o["b_pb"] - o["b_m"]
        print(f"  {name:34s} n={len(o):6d} D={o['d'].nunique():2d} brier mid={o['b_m'].mean():.5f} ask={o['b_a'].mean():.5f} platt={o['b_pb'].mean():.5f} +feat={o['b_pf'].mean():.5f}"
              f" | feat-platt={o['dfb'].mean():+.5f} (se {cl_se(o,'dfb'):.5f}) feat-mid={o['dfm'].mean():+.5f} (se {cl_se(o,'dfm'):.5f}) platt-mid={o['dbm'].mean():+.5f} (se {cl_se(o,'dbm'):.5f}) last_gamma={o['gam'].iloc[-1]:+.3f}")
        return o
    for sp in ["nba", "nhl", "ncaab", "nba+nhl"]:
        x = gb[gb["sp"].isin(sp.split("+"))]
        print("-- walk-forward", sp, "(all booster legs 80-98c)")
        for f in feats: wf(x, [f], f)
        wf(x, ["n_game", "n_lad", "n_player", "n_slate"], "all4")
        x9 = x[x["a"] >= 0.90]
        print("-- walk-forward", sp, "(90-98c only)")
        for f in ["n_game", "n_lad", "n_player", "n_slate90", "rung_pos"]: wf(x9, [f], f)
    # slate-level: predicted hits vs realised hits among counted boosters
    print("-- slate-level expected vs realised misses among counted 90-98c booster sides")
    x = gb[gb["a"] >= 0.90].copy(); dates = sorted(x["d"].unique()); out = []
    for i, d in enumerate(dates):
        for sp, te in x[x["d"] == d].groupby("sp"):
            tr = x[(x["d"] < d) & (x["sp"] == sp)]
            wfrate = tr["y"].mean() if len(tr) >= 200 else np.nan
            out.append(dict(d=d, sp=sp, n=len(te), miss=int((1 - te["y"]).sum()), e_ask=(1 - te["a"]).sum(), e_mid=(1 - te["m"]).sum(),
                            e_wf=(1 - wfrate) * len(te) if wfrate == wfrate else np.nan,
                            games=te["g"].nunique(), miss_games=te[te["y"] == 0]["g"].nunique()))
    o = pd.DataFrame(out); o.to_csv(S + "C_slate_expected_vs_realised.csv", index=False)
    for sp, t in o.groupby("sp"):
        t2 = t.dropna(subset=["e_wf"])
        print(f"  {sp}: slates={len(t)} sides={t['n'].sum()} miss={t['miss'].sum()} E_ask={t['e_ask'].sum():.1f} E_mid={t['e_mid'].sum():.1f} | wf slates={len(t2)} miss={t2['miss'].sum()} E_wf={t2['e_wf'].sum():.1f} E_mid={t2['e_mid'].sum():.1f} E_ask={t2['e_ask'].sum():.1f}"
              f" | MAE/slate ask={np.abs(t2['miss']-t2['e_ask']).mean():.2f} mid={np.abs(t2['miss']-t2['e_mid']).mean():.2f} wf={np.abs(t2['miss']-t2['e_wf']).mean():.2f}"
              f" | disp var(miss-E_mid)/sum p(1-p)~ {((t['miss']-t['e_mid'])**2).sum()/ (t['e_mid']*0.94).sum():.2f}")

# ---------------------------------------------------------------- D: clustering and effective count
if "D" in SECT:
    print("\n=== D. clustering of residuals; effective independent count ===")
    gb = bs[bs["y"].notna()].copy(); gb["y"] = gb["y"].astype(float); gb["r"] = gb["y"] - gb["m"]
    def icc(x, key):
        g = x.groupby(key)["r"].agg(["sum", "count", "mean"]); N = g["count"].sum(); k = len(g)
        if k < 2 or N <= k: return float("nan"), k, N
        gm = x["r"].mean(); ssb = (g["count"] * (g["mean"] - gm) ** 2).sum()
        ssw = ((x["r"] - x.groupby(key)["r"].transform("mean")) ** 2).sum()
        msb = ssb / (k - 1); msw = ssw / (N - k); n0 = (N - (g["count"] ** 2).sum() / N) / (k - 1)
        return (msb - msw) / (msb + (n0 - 1) * msw), k, N
    for lab, x in [("nba 80-98", gb[gb.sp == "nba"]), ("nba 90-98", gb[(gb.sp == "nba") & (gb.a >= 0.90)]),
                   ("nba NO 90-98", gb[(gb.sp == "nba") & (gb.a >= 0.90) & (gb.sd == "no")]), ("nba YES 90-98", gb[(gb.sp == "nba") & (gb.a >= 0.90) & (gb.sd == "yes")]),
                   ("nhl 80-98", gb[gb.sp == "nhl"]), ("nhl 90-98", gb[(gb.sp == "nhl") & (gb.a >= 0.90)]),
                   ("ncaab 80-98", gb[gb.sp == "ncaab"]), ("ncaab 90-98", gb[(gb.sp == "ncaab") & (gb.a >= 0.90)])]:
        s = []
        for key in ["lad", "plk", "g", "d"]:
            ic, k, N = icc(x, key); s.append(f"{key}: icc={ic:+.3f} groups={k} mean_size={N/k:.1f}")
        print(f"  {lab:14s} n={len(x):6d} | " + " | ".join(s))
    # effective count per slate with game-level design effect
    print("-- effective count per slate = sum_g n_g / (1 + (n_g-1)*icc_game), 90-98c sides")
    for sp in ["nba", "nhl", "ncaab"]:
        x = gb[(gb.sp == sp) & (gb.a >= 0.90)]
        ic, _, _ = icc(x, "g"); ic = max(ic, 0)
        ng = x.groupby(["d", "g"]).size().rename("n").reset_index(); ng["eff"] = ng["n"] / (1 + (ng["n"] - 1) * ic)
        sl = ng.groupby("d").agg(sides=("n", "sum"), games=("g", "count"), eff=("eff", "sum"))
        print(f"  {sp}: icc_game={ic:.3f} median sides={sl['sides'].median():.0f} games={sl['games'].median():.0f} eff={sl['eff'].median():.1f} ratio eff/sides={sl['eff'].sum()/sl['sides'].sum():.3f}")
    # pair-level: same ladder / same player / same game / other game: P(both hit) vs product of mids ; P(both miss)
    print("-- pairs among 90-98c graded booster sides (NBA): joint hit vs product of mids")
    x = gb[(gb.sp == "nba") & (gb.a >= 0.90)][["d", "g", "plk", "lad", "y", "m"]].reset_index(drop=True)
    acc = collections.defaultdict(lambda: [0, 0.0, 0.0, 0, 0.0])
    for d, xx in x.groupby("d"):
        y = xx["y"].values; m = xx["m"].values; g = xx["g"].values; p = xx["plk"].values; l = xx["lad"].values; n = len(xx)
        if n > 700:
            idx = rng.choice(n, 700, replace=False); y, m, g, p, l = y[idx], m[idx], g[idx], p[idx], l[idx]; n = 700
        iu = np.triu_indices(n, 1)
        sg = g[iu[0]] == g[iu[1]]; spl = p[iu[0]] == p[iu[1]]; sl = l[iu[0]] == l[iu[1]]
        cls = np.where(sl, 0, np.where(spl, 1, np.where(sg, 2, 3)))
        both = y[iu[0]] * y[iu[1]]; prod = m[iu[0]] * m[iu[1]]; bm = (1 - y[iu[0]]) * (1 - y[iu[1]]); pm = (1 - m[iu[0]]) * (1 - m[iu[1]])
        for c in range(4):
            k = cls == c; a_ = acc[c]; a_[0] += int(k.sum()); a_[1] += both[k].sum(); a_[2] += prod[k].sum(); a_[3] += bm[k].sum(); a_[4] += pm[k].sum()
    for c, nm in enumerate(["same ladder", "same player, other stat/side", "same game, other player", "other game, same slate"]):
        a_ = acc[c]
        if a_[0]: print(f"  {nm:30s} pairs={a_[0]:8d} both_hit={a_[1]/a_[0]:.4f} prod_mid={a_[2]/a_[0]:.4f} | both_miss={a_[3]/a_[0]:.5f} indep={a_[4]/a_[0]:.5f} ratio={a_[3]/max(a_[4],1e-9):.2f}")

# ---------------------------------------------------------------- E: pseudo-ticket policies
if "E" in SECT:
    print("\n=== E. pseudo-tickets from the counted 90-98c pool (NBA+NHL): count-naive vs de-duplicated ===")
    gb = bs[bs["y"].notna() & (bs["a"] >= 0.90) & bs["sp"].isin(["nba", "nhl"])].copy(); gb["y"] = gb["y"].astype(float)
    NS = 1500
    for N in [8, 16]:
        res = collections.defaultdict(list)
        for d, x in gb.groupby("d"):
            x = x.reset_index(drop=True); n = len(x)
            lad_groups = [v.values for _, v in x.groupby("lad").groups.items()]
            pl_groups = [v.values for _, v in x.groupby("plk").groups.items()]
            g_groups = [v.values for _, v in x.groupby("g").groups.items()]
            y = x["y"].values; m = x["m"].values; a = x["a"].values; lad = x["lad"].values; g = x["g"].values
            def score(idx_list, name):
                hits = []; pm = []; pa = []; dl = []; dg = []
                for idx in idx_list:
                    hits.append(y[idx].min()); pm.append(m[idx].prod()); pa.append(a[idx].prod()); dl.append(len(set(lad[idx]))); dg.append(len(set(g[idx])))
                res[name].append(dict(d=d, win=np.mean(hits), pm=np.mean(pm), pa=np.mean(pa), dl=np.mean(dl), dg=np.mean(dg), pool=n))
            if n >= N:
                score([rng.choice(n, N, replace=False) for _ in range(NS)], "a_naive_sides")
            if len(lad_groups) >= N:
                score([np.array([rng.choice(grp) for grp in [lad_groups[i] for i in rng.choice(len(lad_groups), N, replace=False)]]) for _ in range(NS)], "b_one_per_ladder")
            if len(pl_groups) >= N:
                score([np.array([rng.choice(grp) for grp in [pl_groups[i] for i in rng.choice(len(pl_groups), N, replace=False)]]) for _ in range(NS)], "c_one_per_player")
            if len(g_groups) >= N:
                score([np.array([rng.choice(grp) for grp in [g_groups[i] for i in rng.choice(len(g_groups), N, replace=False)]]) for _ in range(NS)], "d_one_per_game")
            if len(g_groups) * 2 >= N and all(len(grp) >= 2 for grp in g_groups):
                def two_per_game():
                    gs = rng.choice(len(g_groups), N // 2, replace=False)
                    return np.concatenate([rng.choice(g_groups[i], 2, replace=False) for i in gs])
                score([two_per_game() for _ in range(NS)], "e_two_per_game")
        for name in sorted(res):
            t = pd.DataFrame(res[name]); D = len(t)
            print(f"  N={N:2d} {name:18s} slates={D:2d} win={t['win'].mean():.4f} (se {t['win'].std()/math.sqrt(D):.4f}) prod_mid={t['pm'].mean():.4f} prod_ask={t['pa'].mean():.4f}"
                  f" ratio win/prod_mid={t['win'].mean()/t['pm'].mean():.3f} distinct_ladders={t['dl'].mean():.2f} distinct_games={t['dg'].mean():.2f} posted_mult={1/t['pa'].mean():.2f}x")
        # common-slate comparison
        common = None
        for name in res:
            s = set(pd.DataFrame(res[name])["d"]); common = s if common is None else common & s
        print("   common slates:", len(common))
        for name in sorted(res):
            t = pd.DataFrame(res[name]); t = t[t["d"].isin(common)]
            if len(t): print(f"     {name:18s} win={t['win'].mean():.4f} prod_mid={t['pm'].mean():.4f} prod_ask={t['pa'].mean():.4f} dl={t['dl'].mean():.2f} dg={t['dg'].mean():.2f}")

# ---------------------------------------------------------------- F: placed legs by family, booster band
if "F" in SECT:
    print("\n=== F. placed legs (CLA-103 panel_plc), ask 80-98c: family bucket tables + walk-forward family shift ===")
    pl = pd.read_json(R + "CLA-103_scripts/panel_plc.jsonl", lines=True)
    pl = pl[pl["a"].notna()].copy(); pl["y"] = pl["y"].astype(float); pl["d"] = pl["d"].astype(str)
    print("priced placed legs", len(pl), "dates", pl["d"].nunique(), pl["d"].min(), pl["d"].max())
    pb = pl[(pl["a"] >= 0.80) & (pl["a"] <= 0.98)].copy()
    pb["cls"] = pb["sp"] + "|" + pb["fam"] + np.where(pb["prot"], "PROT", "") + "|" + pb["sd"]
    pb["band"] = np.where(pb["a"] >= 0.95, "95-98", np.where(pb["a"] >= 0.90, "90-94", "80-89"))
    pb["r"] = pb["y"] - pb["a"]
    t = rel(pb, ["cls"], pcols=("a",)); t = t[t["n"] >= 25].sort_values("n", ascending=False)
    print(t.round(4).to_string(index=False))
    def grp(r):
        f, s, p = r["fam"], r["sd"], r["prot"]
        team = f in ("TOTAL", "SPREAD", "TEAMTOTAL", "GAME", "1HTOTAL", "1HSPREAD", "1QTOTAL", "1QSPREAD", "1H", "WINMARGIN")
        if team and f in ("TOTAL", "TEAMTOTAL", "1HTOTAL", "1QTOTAL") and s == "no": return "tail_total_NO"
        if team and f in ("TOTAL", "TEAMTOTAL", "1HTOTAL", "1QTOTAL") and s == "yes": return "total_floor_YES"
        if team and f in ("SPREAD", "1HSPREAD", "1QSPREAD", "WINMARGIN") and s == "no": return "alt_spread_NO"
        if team: return "other_team"
        if p and s == "yes": return "PROT_floor_YES"
        if s == "yes": return "std_prop_YES"
        return "prop_ceiling_NO"
    pb["grp"] = pb.apply(grp, axis=1)
    print("-- booster groups x band")
    print(rel(pb, ["grp", "band"], pcols=("a",)).round(4).to_string(index=False))
    print("-- booster groups x sport, 90-98c")
    print(rel(pb[pb["a"] >= 0.90], ["grp", "sp"], pcols=("a",)).round(4).to_string(index=False))
    # walk-forward class shift with shrinkage
    dates = sorted(pb["d"].unique()); out = []
    for i, d in enumerate(dates):
        if i < 8: continue
        tr = pb[pb["d"] < d]; te = pb[pb["d"] == d].copy()
        if len(tr) < 500: continue
        gbias = tr.groupby("grp")["r"].agg(["sum", "count"]); cbias = tr.groupby("cls")["r"].agg(["sum", "count"])
        K = 100.0
        te["p_grp"] = np.clip(te["a"] + te["grp"].map(gbias["sum"] / (gbias["count"] + K)).fillna(0), 0.01, 0.999)
        te["p_cls"] = np.clip(te["a"] + te["cls"].map(cbias["sum"] / (cbias["count"] + K)).fillna(0), 0.01, 0.999)
        te["p_all"] = np.clip(te["a"] + tr["r"].sum() / (len(tr) + K), 0.01, 0.999)
        out.append(te)
    o = pd.concat(out)
    for c in ["a", "p_all", "p_grp", "p_cls"]: o["b_" + c] = (o[c] - o["y"]) ** 2
    def line(x, lab):
        s = f"  {lab:24s} n={len(x):5d} D={x['d'].nunique():2d} hit={x['y'].mean():.4f} ask={x['a'].mean():.4f} brier ask={x['b_a'].mean():.5f}"
        for c in ["p_all", "p_grp", "p_cls"]:
            x = x.assign(dd=x["b_" + c] - x["b_a"]); s += f" | {c}: mean={x[c].mean():.4f} dBrier={x['dd'].mean():+.5f} (se {cl_se(x,'dd'):.5f})"
        print(s)
    line(o, "all 80-98c")
    line(o[o["a"] >= 0.90], "all 90-98c")
    for gname, x in o.groupby("grp"): line(x, gname)
    for gname, x in o[o["a"] >= 0.90].groupby("grp"): line(x, gname + " 90-98")
    pb.to_json(S + "F_placed_booster_legs.jsonl", orient="records", lines=True)

# ---------------------------------------------------------------- G: tickets by leg count
if "G" in SECT:
    print("\n=== G. real tickets (CLA-101 tickets.jsonl): booster leg counts vs outcome ===")
    T = [json.loads(l) for l in open(R + "CLA-101_scripts/tickets.jsonl")]
    rows = []
    for t in T:
        L = t["legs"]
        if not L or any(x.get("o") not in ("hit", "miss") for x in L): continue
        if any(x.get("a") is None for x in L): continue
        a = np.array([x["a"] for x in L], float); miss = np.array([x["o"] == "miss" for x in L])
        games = collections.Counter(x.get("g") for x in L)
        units = collections.Counter((x.get("g"), (x.get("u") or "")[:12]) for x in L)
        bmask = (a >= 0.80) & (a <= 0.98)
        rows.append(dict(tk=t["tk"], ld=t["ld"], tag=t.get("tag"), n=len(L), nb=int(bmask.sum()), n99=int((a > 0.98).sum()), nlo=int((a < 0.80).sum()),
                         games=len(games), maxpg=max(games.values()), lpg=len(L) / len(games), exp_miss=float((1 - a).sum()), miss=int(miss.sum()),
                         miss_b=int(miss[bmask].sum()), exp_miss_b=float((1 - a[bmask]).sum()), prod=float(a.prod()), won=bool(t.get("won")),
                         clean=int(miss.sum() == 0), stake=t.get("stake"), contracts=t.get("contracts"), pnl=t.get("pnl"),
                         miss_games=len(set(x.get("g") for x in L if x["o"] == "miss"))))
    G = pd.DataFrame(rows); G.to_csv(S + "G_tickets.csv", index=False)
    print("fully priced+graded tickets", len(G), "slates", G["ld"].nunique(), G["ld"].min(), G["ld"].max(), "stake $", round(G["stake"].sum(), 2), "pnl $", round(G["pnl"].sum(), 2))
    G["nbk"] = pd.cut(G["n"], [0, 12, 20, 30, 45, 500], labels=["<=12", "13-20", "21-30", "31-45", "46+"])
    G["lpgk"] = pd.cut(G["lpg"], [0, 2, 4, 6, 100], labels=["<=2", "2-4", "4-6", "6+"])
    def tk(by):
        o = G.groupby(by, observed=True).agg(tickets=("n", "count"), slates=("ld", "nunique"), legs=("n", "mean"), boosters=("nb", "mean"), games=("games", "mean"), lpg=("lpg", "mean"),
                                           exp_miss=("exp_miss", "mean"), miss=("miss", "mean"), miss_games=("miss_games", "mean"), clean=("clean", "mean"), pred_clean=("prod", "mean"),
                                           stake=("stake", "sum"), pnl=("pnl", "sum"))
        o["miss_ratio"] = o["miss"] / o["exp_miss"]; return o.round(3)
    print(tk("nbk").to_string()); print(tk("lpgk").to_string())
    dates = sorted(G["ld"].unique()); cut = dates[len(dates) // 2]; G["half"] = np.where(G["ld"] < cut, "H1", "H2")
    print("cut", cut); print(tk(["half", "nbk"]).to_string())
    # per-leg miss rate of booster-band legs by ticket length (does stacking more boosters lower per-leg quality?)
    G["pl_miss_b"] = G["miss_b"] / G["nb"].clip(lower=1); G["pl_exp_b"] = G["exp_miss_b"] / G["nb"].clip(lower=1)
    print(G.groupby("nbk", observed=True).apply(lambda x: pd.Series(dict(booster_legs=x["nb"].sum(), miss_rate=x["miss_b"].sum() / max(x["nb"].sum(), 1), exp_rate=x["exp_miss_b"].sum() / max(x["nb"].sum(), 1)))).round(4).to_string())
    # walk-forward: predict misses = exp_miss * prior-slate ratio
    out = []
    for i, d in enumerate(dates):
        if i < 4: continue
        tr = G[G["ld"] < d]; te = G[G["ld"] == d]
        ratio = tr["miss"].sum() / tr["exp_miss"].sum()
        out.append(dict(d=d, tickets=len(te), miss=te["miss"].sum(), e_ask=te["exp_miss"].sum(), e_wf=te["exp_miss"].sum() * ratio, ratio=ratio))
    o = pd.DataFrame(out); print(o.round(2).to_string(index=False))
    print("totals: miss", o["miss"].sum(), "E_ask", round(o["e_ask"].sum(), 1), "E_wf", round(o["e_wf"].sum(), 1), "MAE/slate ask", round(np.abs(o["miss"] - o["e_ask"]).mean(), 2), "wf", round(np.abs(o["miss"] - o["e_wf"]).mean(), 2))

# ---------------------------------------------------------------- H: tail totals per slate count
if "H" in SECT:
    print("\n=== H. tail-total boosters: one unit per game; slate count and miss dispersion ===")
    nh = pd.read_json(R + "CLA-073_scripts/nhl26_actual.jsonl", lines=True); nh["tot"] = nh["hg"] + nh["ag"]; nh["d"] = nh["d"].astype(str)
    print("NHL 2026-27 games", len(nh), "dates", nh["d"].nunique(), nh["d"].min(), nh["d"].max())
    for rung, lab in [(10, "NO Over 9.5"), (11, "NO Over 10.5")]:
        nh["y"] = (nh["tot"] < rung).astype(float)
        sl = nh.groupby("d").agg(k=("y", "count"), hit=("y", "sum")); sl["miss"] = sl["k"] - sl["hit"]
        dates = sorted(sl.index); out = []
        for i, d in enumerate(dates):
            if i < 20: continue
            p = nh[nh["d"] < d]["y"].mean(); out.append(dict(d=d, k=sl.loc[d, "k"], miss=sl.loc[d, "miss"], p=p))
        o = pd.DataFrame(out); o["e"] = o["k"] * (1 - o["p"]); o["v"] = o["k"] * o["p"] * (1 - o["p"])
        o["sz"] = pd.cut(o["k"], [0, 4, 8, 20], labels=["1-4 games", "5-8", "9+"])
        print(f"  {lab}: OOS games={o['k'].sum()} hit={1 - o['miss'].sum()/o['k'].sum():.4f} wf_pred={1 - o['e'].sum()/o['k'].sum():.4f} dispersion={(((o['miss']-o['e'])**2).sum()/o['v'].sum()):.2f} slates={len(o)}")
        print(o.groupby("sz", observed=True).apply(lambda x: pd.Series(dict(slates=len(x), games=x["k"].sum(), hit=1 - x["miss"].sum() / x["k"].sum(), pred=1 - x["e"].sum() / x["k"].sum(), p_all_hit=(x["miss"] == 0).mean(), pred_all_hit=(x["p"] ** x["k"]).mean()))).round(4).to_string())
    nb = pd.read_json(R + "CLA-073_scripts/nba27.jsonl", lines=True)
    nb = nb[nb["ou"].notna() & (nb["st"] == "STATUS_FINAL")].copy(); nb["tot"] = nb["c"].apply(lambda c: c[0]["sc"] + c[1]["sc"]); nb["d"] = nb["d"].astype(str).str[:10]
    print("NBA 2026-27 lined games", len(nb), "dates", nb["d"].nunique())
    for off in [15.5, 20.5, 25.5]:
        nb["y"] = (nb["tot"] < nb["ou"] + off).astype(float)
        sl = nb.groupby("d").agg(k=("y", "count"), hit=("y", "sum")); sl["miss"] = sl["k"] - sl["hit"]
        dates = sorted(sl.index); out = []
        for i, d in enumerate(dates):
            if i < 15: continue
            p = nb[nb["d"] < d]["y"].mean(); out.append(dict(d=d, k=sl.loc[d, "k"], miss=sl.loc[d, "miss"], p=p))
        o = pd.DataFrame(out); o["e"] = o["k"] * (1 - o["p"]); o["v"] = o["k"] * o["p"] * (1 - o["p"])
        o["sz"] = pd.cut(o["k"], [0, 4, 8, 20], labels=["1-4 games", "5-8", "9+"])
        print(f"  NO Over close+{off}: OOS games={o['k'].sum()} hit={1 - o['miss'].sum()/o['k'].sum():.4f} wf_pred={1 - o['e'].sum()/o['k'].sum():.4f} dispersion={(((o['miss']-o['e'])**2).sum()/o['v'].sum()):.2f} slates={len(o)}")
        print(o.groupby("sz", observed=True).apply(lambda x: pd.Series(dict(slates=len(x), games=x["k"].sum(), hit=1 - x["miss"].sum() / x["k"].sum(), pred=1 - x["e"].sum() / x["k"].sum(), p_all_hit=(x["miss"] == 0).mean(), pred_all_hit=(x["p"] ** x["k"]).mean()))).round(4).to_string())

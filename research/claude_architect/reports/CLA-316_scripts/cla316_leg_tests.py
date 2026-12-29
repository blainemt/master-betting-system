#!/usr/bin/env python3
"""CLA-316 stage 2: score leg panels against the as-of charted blitz features (research only).

Inputs: tg_features.csv (stage 1), CLA-312_scripts/ql.jsonl, CLA-081_scripts/preds.jsonl + feat.jsonl,
        CLA-105_scripts/nfl_legs105.jsonl, CLA-131_scripts/bzf.jsonl.  No database, no network.
Output: results.json, legs_scored.csv (this folder).
"""
import json
import math
import numpy as np
import pandas as pd

R = "/workspace/master-betting/research/claude_architect/reports/"
OUT = R + "CLA-316_scripts/"
TESTS = []          # multiple-testing ledger: one entry per inferential test


def jl(path):
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def tb(x):
    if x != x or x is None:
        return None
    return "lo" if x < 1 / 3 else ("mid" if x < 2 / 3 else "hi")


def st(df):
    n = len(df)
    if n == 0:
        return {"n": 0}
    d = (df["y"] - df["p"]).values
    gap = d.mean()
    g = df.assign(d=d).groupby("wk")["d"].agg(["sum", "size"])
    C = len(g)
    se = math.sqrt(((g["sum"] - g["size"] * gap) ** 2).sum() * (C / (C - 1) if C > 1 else 1)) / n
    return {"n": int(n), "wks": int(C), "pred": round(float(df["p"].mean()), 4), "hit": round(float(df["y"].mean()), 4),
            "gap_pp": round(100 * gap, 2), "se_pp": round(100 * se, 2), "z": round(gap / se, 2) if se > 0 else None,
            "brier": round(float((d ** 2).mean()), 5)}


def slope(df, col, label):
    """Offset-logit: logit(q) = logit(p) + a + b * z(col). Week-clustered sandwich SE for b."""
    x = df[[col, "p", "y", "wk"]].dropna()
    if len(x) < 150 or x[col].std() == 0:
        return None
    z = ((x[col] - x[col].mean()) / x[col].std()).values
    off = np.log(x["p"].clip(1e-4, 1 - 1e-4) / (1 - x["p"].clip(1e-4, 1 - 1e-4))).values
    X = np.column_stack([np.ones(len(x)), z])
    y = x["y"].values
    b = np.zeros(2)
    for _ in range(30):
        q = 1 / (1 + np.exp(-(off + X @ b)))
        H = (X * (q * (1 - q))[:, None]).T @ X
        step = np.linalg.solve(H, X.T @ (y - q))
        b = b + step
        if np.abs(step).max() < 1e-9:
            break
    q = 1 / (1 + np.exp(-(off + X @ b)))
    sc = X * (y - q)[:, None]
    S = pd.DataFrame(sc).groupby(x["wk"].values).sum().values
    C = len(S)
    V = np.linalg.inv(H) @ (S.T @ S) @ np.linalg.inv(H) * (C / (C - 1))
    se = math.sqrt(V[1, 1])
    out = {"test": label, "n": int(len(x)), "wks": int(C), "b_per_sd": round(float(b[1]), 4), "se": round(se, 4),
           "t": round(float(b[1] / se), 2), "pp_per_sd_at_p": round(float(100 * b[1] * x["p"].mean() * (1 - x["p"].mean())), 2)}
    TESTS.append({"kind": "slope", "test": label, "t": out["t"], "n": out["n"]})
    return out


def walk_forward(df, bcol, label):
    x = df.dropna(subset=[bcol])
    rows = []
    for S in (2024, 2025):
        tr, te = x[x.s < S], x[x.s == S]
        if len(tr) < 100 or len(te) < 50:
            continue
        hp = (tr.y - tr.p).sum() / (len(tr) + 50)
        hb = {k: (g.y - g.p).sum() / (len(g) + 50) for k, g in tr.groupby(bcol)}
        h = te[bcol].map(hb).fillna(hp)
        rows.append(pd.DataFrame({"wk": te.wk, "s": te.s, "raw": (te.y - te.p) ** 2,
                                  "pool": (te.y - (te.p + hp).clip(0.01, 0.99)) ** 2,
                                  "bkt": (te.y - (te.p + h).clip(0.01, 0.99)) ** 2}))
    if not rows:
        return None
    w = pd.concat(rows)
    w["x"] = w.bkt - w.pool
    n = len(w)
    mx = w.x.mean()
    g = w.groupby("wk")["x"].agg(["sum", "size"])
    C = len(g)
    se = math.sqrt(((g["sum"] - g["size"] * mx) ** 2).sum() * C / (C - 1)) / n
    out = {"test": label, "n": int(n), "wks": int(C), "brier_raw": round(float(w.raw.mean()), 5),
           "brier_pooled": round(float(w.pool.mean()), 5), "brier_bucket": round(float(w.bkt.mean()), 5),
           "dbrier": round(float(mx), 6), "se": round(se, 6), "t": round(float(mx / se), 2) if se > 0 else None,
           "by_season": {int(s): round(float(v), 6) for s, v in w.groupby("s")["x"].mean().items()}}
    TESTS.append({"kind": "walk_forward", "test": label, "t": out["t"], "n": out["n"]})
    return out


def contrast(df, mask, label):
    """Flagged vs kept legs: difference in (hit - predicted), week-clustered."""
    a, b = df[mask], df[~mask]
    if len(a) < 30 or len(b) < 30:
        return {"test": label, "flagged": st(a), "kept": st(b)}
    sa, sb = st(a), st(b)
    diff = sa["gap_pp"] - sb["gap_pp"]
    se = math.sqrt(sa["se_pp"] ** 2 + sb["se_pp"] ** 2)
    out = {"test": label, "flagged": sa, "kept": sb, "diff_pp": round(diff, 2), "se_pp": round(se, 2),
           "z": round(diff / se, 2) if se > 0 else None}
    TESTS.append({"kind": "contrast", "test": label, "t": out["z"], "n": sa["n"]})
    return out


def main():
    F = pd.read_csv(OUT + "tg_features.csv")
    # response terciles fixed on 2023 only; sack-rate rank within week
    q1, q2 = F.loc[F.s == 2023, "resp"].dropna().quantile([1 / 3, 2 / 3])
    F["resp_bk"] = F["resp"].map(lambda v: None if v != v else ("bad" if v <= q1 else ("mid" if v < q2 else "good")))
    F["dsk_rank"] = F.groupby("t")["dsk"].rank(pct=True)
    for c in ("r5", "prs", "ftn_bz", "ftn_pr"):
        F[c + "_bk"] = F[c + "_rank"].map(tb)
    F["dsk_bk"] = F["dsk_rank"].map(tb)
    F["flag_hi_bad"] = ((F.r5_bk == "hi") & (F.resp_bk == "bad")).astype(float)
    F.loc[F.r5_bk.isna() | F.resp_bk.isna(), "flag_hi_bad"] = np.nan
    F["flag_hi_good"] = ((F.r5_bk == "hi") & (F.resp_bk == "good")).astype(float)
    F.loc[F.r5_bk.isna() | F.resp_bk.isna(), "flag_hi_good"] = np.nan
    fcols = ["g", "tm", "d", "r5", "r5_rank", "r5_bk", "prs", "prs_rank", "prs_bk", "ftn_bz", "ftn_bz_rank", "ftn_bz_bk",
             "ftn_pr", "ftn_pr_rank", "ftn_pr_bk", "dsk", "dsk_bk", "resp", "resp_sk", "resp_bk", "shift_ypg",
             "flag_hi_bad", "flag_hi_good", "qb_change", "st"]
    FX = F[fcols]
    res = {"resp_cuts_2023": [round(float(q1), 3), round(float(q2), 3)]}

    # ---------- leg panels ----------
    legs = []
    for r in jl(R + "CLA-312_scripts/ql.jsonl"):
        legs.append({"fam": "QB_py", "T": 0.90, "g": r["g"], "tm": r["tm"], "s": r["s"], "w": r["w"], "pid": r["pid"],
                     "mk": "py", "k": r["k"], "p": r["p"], "y": r["y"], "x": r["x"], "ref": r["mpy"]})
    pos = {}
    try:
        for r in jl(R + "CLA-081_scripts/feat.jsonl"):
            if "pos" in r and "pid" in r:
                pos[r["pid"]] = r["pos"]
    except Exception:
        pass
    rb_ids, P = set(), []
    for r in jl(R + "CLA-081_scripts/preds.jsonl"):
        if r.get("kind") != "p" or r.get("stub") != 0 or not (2023 <= r["s"] <= 2025):
            continue
        if r["mk"] == "ry":
            rb_ids.add(r["pid"])
        P.append(r)
    for r in P:
        is_rb = (pos.get(r["pid"]) == "RB") if pos else (r["pid"] in rb_ids)
        base = {"g": r["g"], "tm": r["tm"], "s": r["s"], "w": r["w"], "pid": r["pid"], "mk": r["mk"], "x": r["x"]}
        p2, y, ks = r["p2"][:7], r["y"][:7], r["ks"][:7]
        for T in (0.85, 0.90):
            idx = [i for i in range(7) if p2[i] is not None and p2[i] >= T]
            if idx:
                i = max(idx)
                fam = "RB_ry" if r["mk"] == "ry" else (("RB_" if is_rb else "WRTE_") + r["mk"])
                legs.append(dict(base, fam=fam, T=T, k=ks[i], p=p2[i], y=y[i]))
        idx = [i for i in range(7) if p2[i] is not None and p2[i] <= 0.10]
        if idx and r["mk"] in ("ry", "recy"):
            i = min(idx)
            fam = "NO_RB_ry" if r["mk"] == "ry" else ("NO_RB_recy" if is_rb else "NO_WRTE_recy")
            legs.append(dict(base, fam=fam, T=0.90, k=ks[i], p=1 - p2[i], y=1 - y[i]))
    L = pd.DataFrame(legs)
    L["wk"] = L.s * 100 + L.w
    L = L[(L.s >= 2023) & (L.s <= 2025)].merge(FX, on=["g", "tm"], how="left")
    # one receiving floor per player-game (prefer yards), as in CLA-312
    rec = L[L.fam.isin(["WRTE_recy", "WRTE_rec", "RB_recy", "RB_rec"])].copy()
    rec["grp"] = np.where(rec.fam.str.startswith("WRTE"), "WRTE_recv", "RB_recv")
    rec = rec.sort_values("mk").groupby(["g", "tm", "pid", "T"], as_index=False).tail(1)
    rec["fam"] = rec["grp"]
    L2 = pd.concat([L[~L.fam.isin(["WRTE_recy", "WRTE_rec", "RB_recy", "RB_rec"])], rec.drop(columns=["grp"])])
    L2.to_csv(OUT + "legs_scored.csv", index=False)
    res["panel_counts"] = {f"{k[0]}@{k[1]}": int(v) for k, v in L2.groupby(["fam", "T"]).size().items()}
    res["panel_with_r5"] = {f"{k[0]}@{k[1]}": int(v) for k, v in L2[L2.r5.notna()].groupby(["fam", "T"]).size().items()}
    res["pos_source"] = "feat.jsonl pos" if pos else "ry-row set"

    floors90 = L2[(L2["T"] == 0.90) & L2.fam.isin(["QB_py", "WRTE_recv", "RB_recv", "RB_ry"])]
    floors85 = L2[(L2["T"] == 0.85) & L2.fam.isin(["WRTE_recv", "RB_recv", "RB_ry"])]
    ceil = L2[L2.fam.str.startswith("NO_")]
    groups = {"ALL_floors@0.90": floors90, "QB_py@0.90": floors90[floors90.fam == "QB_py"],
              "WRTE_recv@0.90": floors90[floors90.fam == "WRTE_recv"], "RB_recv@0.90": floors90[floors90.fam == "RB_recv"],
              "RB_ry@0.90": floors90[floors90.fam == "RB_ry"], "ALL_floors@0.85": floors85,
              "WRTE_recv@0.85": floors85[floors85.fam == "WRTE_recv"], "RB_recv@0.85": floors85[floors85.fam == "RB_recv"],
              "RB_ry@0.85": floors85[floors85.fam == "RB_ry"], "NO_ceilings": ceil,
              "NO_WRTE_recy": ceil[ceil.fam == "NO_WRTE_recy"], "NO_RB_ry": ceil[ceil.fam == "NO_RB_ry"]}

    # ---------- A. bucket tables ----------
    A = {}
    for gname, df in groups.items():
        A[gname] = {"all": st(df), "rated": st(df[df.r5.notna()])}
        for bc in ("r5_bk", "ftn_bz_bk", "prs_bk", "ftn_pr_bk", "dsk_bk", "resp_bk"):
            A[gname][bc] = {k: st(g) for k, g in df.dropna(subset=[bc]).groupby(bc)}
        A[gname]["r5_extreme"] = {"top10": st(df[df.r5_rank >= 0.9]), "bot10": st(df[df.r5_rank <= 0.1])}
        A[gname]["abs_r5"] = {"ge_33pct": st(df[df.r5 >= 0.33]), "le_21pct": st(df[df.r5 <= 0.21])}
        A[gname]["by_season_hi_minus_lo"] = {
            int(s): round(st(g[g.r5_bk == "hi"]).get("gap_pp", float("nan")) - st(g[g.r5_bk == "lo"]).get("gap_pp", float("nan")), 2)
            for s, g in df.dropna(subset=["r5_bk"]).groupby("s")}
    res["A_buckets"] = A

    # ---------- B. slope tests ----------
    B = []
    for gname in ("ALL_floors@0.90", "QB_py@0.90", "WRTE_recv@0.90", "RB_recv@0.90", "RB_ry@0.90", "ALL_floors@0.85",
                  "WRTE_recv@0.85", "RB_recv@0.85", "RB_ry@0.85", "NO_ceilings"):
        for col in ("r5", "ftn_bz", "prs", "ftn_pr", "dsk", "resp", "shift_ypg"):
            o = slope(groups[gname], col, f"{gname}|{col}")
            if o:
                B.append(o)
    res["B_slopes"] = B

    # ---------- C. walk-forward ----------
    Cc = []
    for gname in ("ALL_floors@0.90", "QB_py@0.90", "WRTE_recv@0.90", "RB_recv@0.90", "RB_ry@0.90", "ALL_floors@0.85", "NO_ceilings"):
        df = groups[gname].copy()
        df["ix_bk"] = np.where(df.r5_bk.isna() | df.resp_bk.isna(), None,
                               np.where(df.r5_bk != "hi", "rest", "hi_" + df.resp_bk.fillna("")))
        for bc in ("r5_bk", "prs_bk", "resp_bk", "ix_bk"):
            o = walk_forward(df, bc, f"{gname}|{bc}")
            if o:
                Cc.append(o)
    res["C_walk_forward"] = Cc

    # ---------- D. candidate rules ----------
    D = []
    qb = groups["QB_py@0.90"]; wr = groups["WRTE_recv@0.90"]; rbr = groups["RB_recv@0.90"]; wr85 = groups["WRTE_recv@0.85"]
    rb85 = groups["RB_recv@0.85"]
    d1 = qb.dropna(subset=["flag_hi_bad"]); D.append(contrast(d1, d1.flag_hi_bad == 1, "V1 QB floor: hi-blitz defence + bad QB split"))
    d1 = floors90.dropna(subset=["flag_hi_bad"]); D.append(contrast(d1, d1.flag_hi_bad == 1, "V1b all pass-game floors: hi-blitz + bad split"))
    d1 = wr.dropna(subset=["prs_bk"]); D.append(contrast(d1, d1.prs_bk == "hi", "V2 WR/TE floor 0.90: hi-pressure defence (participation)"))
    d1 = wr.dropna(subset=["ftn_pr_bk"]); D.append(contrast(d1, d1.ftn_pr_bk == "hi", "V2b WR/TE floor 0.90: hi-pressure defence (FTN)"))
    d1 = wr85.dropna(subset=["prs_bk"]); D.append(contrast(d1, d1.prs_bk == "hi", "V2c WR/TE floor 0.85: hi-pressure defence (participation)"))
    d1 = rbr.dropna(subset=["r5_bk"]); D.append(contrast(d1, d1.r5_bk == "hi", "I1 RB receiving floor 0.90: hi-blitz defence (checkdown idea)"))
    d1 = rb85.dropna(subset=["r5_bk"]); D.append(contrast(d1, d1.r5_bk == "hi", "I1b RB receiving floor 0.85: hi-blitz defence"))
    d1 = qb.dropna(subset=["dsk_bk", "r5_bk"]); D.append(contrast(d1, (d1.dsk_bk == "hi") & (d1.r5_bk == "hi"), "V3 QB floor: hi-blitz and hi-sack defence"))
    d1 = qb.dropna(subset=["r5_rank"]); D.append(contrast(d1, d1.r5_rank >= 0.9, "V4 QB floor: top-tenth blitz defence"))
    d1 = floors90.dropna(subset=["r5_rank"]); D.append(contrast(d1, d1.r5_rank >= 0.9, "V4b all floors: top-tenth blitz defence"))
    d1 = ceil.dropna(subset=["r5_bk"]); D.append(contrast(d1, d1.r5_bk == "hi", "C1 NO ceilings: hi-blitz defence (breakout risk)"))
    d1 = ceil.dropna(subset=["r5_bk"]); D.append(contrast(d1, d1.r5_bk == "lo", "C2 NO ceilings: lo-blitz defence"))
    nq = L2[(L2["T"] == 0.90) & L2.fam.isin(["WRTE_recv", "RB_recv", "RB_ry"]) & L2.qb_change.notna()]
    D.append(contrast(nq, nq.qb_change == 1, "Y1 yardstick: non-QB floors when the starter differs from last game"))
    res["D_rules"] = D

    # ---------- E. dependence inside one passing cluster, by blitz bucket ----------
    cl = L2[(L2.fam.isin(["QB_py", "WRTE_recv", "RB_recv"])) & (((L2["T"] == 0.85) & (L2.fam != "QB_py")) | (L2.fam == "QB_py"))].copy()
    cl["z"] = (cl.y - cl.p) / np.sqrt(cl.p * (1 - cl.p))
    tg = cl.groupby(["g", "tm", "wk"], as_index=False).agg(n=("z", "size"), S=("z", "sum"), Q=("z", lambda v: (v ** 2).sum()),
                                                           m=("y", lambda v: int((1 - v).sum())), sp=("p", "prod"),
                                                           allhit=("y", "min"))
    tg = tg.merge(FX[["g", "tm", "r5_bk", "prs_bk"]], on=["g", "tm"], how="left")
    tg["nu"] = (tg.S ** 2 - tg.Q) / 2
    tg["de"] = tg.n * (tg.n - 1) / 2

    def corr(x):
        x = x[x.de > 0]
        if len(x) < 20:
            return {"tg": int(len(x))}
        r = x.nu.sum() / x.de.sum()
        w = x.groupby("wk").agg(a=("nu", "sum"), b=("de", "sum"))
        se = math.sqrt(((w.a - r * w.b) ** 2).sum()) / x.de.sum()
        x3 = x[x.n >= 3]
        return {"tg": int(len(x)), "pairs": int(x.de.sum()), "r": round(float(r), 4), "se": round(se, 4),
                "legs_per_cluster": round(float(x.n.mean()), 2), "stack3_n": int(len(x3)),
                "stack3_allhit": round(float(x3.allhit.mean()), 4) if len(x3) else None,
                "stack3_product": round(float(x3.sp.mean()), 4) if len(x3) else None,
                "two_plus_miss": round(float((x.m >= 2).mean()), 4)}
    res["E_dependence"] = {"all": corr(tg), "by_r5": {k: corr(g) for k, g in tg.dropna(subset=["r5_bk"]).groupby("r5_bk")},
                           "by_pressure": {k: corr(g) for k, g in tg.dropna(subset=["prs_bk"]).groupby("prs_bk")}}
    hi, lo = res["E_dependence"]["by_r5"].get("hi", {}), res["E_dependence"]["by_r5"].get("lo", {})
    if "r" in hi and "r" in lo:
        zz = (hi["r"] - lo["r"]) / math.sqrt(hi["se"] ** 2 + lo["se"] ** 2)
        res["E_dependence"]["hi_minus_lo"] = {"diff": round(hi["r"] - lo["r"], 4), "z": round(zz, 2)}
        TESTS.append({"kind": "dependence", "test": "pair corr hi vs lo blitz", "t": round(zz, 2), "n": hi["pairs"]})

    # ---------- F. game tails by the two defences' mean blitz rank ----------
    gm = F.dropna(subset=["r5_rank"]).groupby("g").agg(n=("r5_rank", "size"), b=("r5_rank", "mean"), pz=("prs_rank", "mean"))
    gm = gm[gm.n == 2]
    T = []
    for r in jl(R + "CLA-105_scripts/nfl_legs105.jsonl"):
        if 2023 <= r["s"] <= 2025 and r.get("p0") is not None and r["g"] in gm.index:
            T.append({"g": r["g"], "s": r["s"], "wk": r["s"] * 100 + int(r["g"][5:7]), "c": r["c"], "cls": r["c"][:2],
                      "p": r["p0"], "y": r["y"], "b": gm.at[r["g"], "b"], "pz": gm.at[r["g"], "pz"]})
    T = pd.DataFrame(T)
    T["gb"] = T.b.map(lambda v: "lo" if v < 0.408 else ("mid" if v < 0.592 else "hi"))
    Fg = {}
    for cls, df in T[T.p >= 0.90].groupby("cls"):
        Fg[cls] = {"all": st(df), "by_pair_bucket": {k: st(g) for k, g in df.groupby("gb")}, "slope": slope(df, "b", f"game_tail_{cls}|pair_blitz_rank")}
    res["F_game_tails"] = Fg

    # ---------- G. dispersion of QB yards by blitz bucket ----------
    q = qb.dropna(subset=["r5_bk"]).copy()
    q["ratio"] = q.x / q.ref
    res["G_qb_dispersion"] = {k: {"n": int(len(g)), "mean_ratio": round(float(g.ratio.mean()), 3), "sd_ratio": round(float(g.ratio.std()), 3),
                                  "lt_0.6": round(float((g.ratio < 0.6).mean()), 4), "gt_1.4": round(float((g.ratio > 1.4).mean()), 4)}
                              for k, g in q.groupby("r5_bk")}

    # ---------- H. box twin (CLA-131) against real charting ----------
    bz = pd.DataFrame([{"g": r["g"], "tm": r["tm"], "bz16": r.get("bz16"), "bz16r": r.get("bz16r"), "pr": r.get("pr")}
                       for r in jl(R + "CLA-131_scripts/bzf.jsonl") if 2023 <= r["s"] <= 2025])
    m = F.merge(bz, on=["g", "tm"]).dropna(subset=["r5", "bz16"])
    m2 = m.dropna(subset=["r5_bk", "bz16r"])
    res["H_box_twin"] = {"rows": int(len(m)), "corr_bz16_vs_r5": round(float(np.corrcoef(m.bz16, m.r5)[0, 1]), 3),
                         "corr_bz16_vs_ftn": round(float(m.dropna(subset=["ftn_bz"])[["bz16", "ftn_bz"]].corr().iloc[0, 1]), 3),
                         "corr_pr_vs_prs": round(float(m.dropna(subset=["prs", "pr"])[["pr", "prs"]].corr().iloc[0, 1]), 3),
                         "tercile_agreement": round(float((m2.bz16r.map(tb) == m2.r5_bk).mean()), 3),
                         "twin_hi_that_are_real_hi": round(float((m2[m2.bz16r.map(tb) == "hi"].r5_bk == "hi").mean()), 3)}

    # ---------- ledger ----------
    ts = [abs(t["t"]) for t in TESTS if t["t"] is not None]
    res["tests"] = {"count": len(TESTS), "abs_t_ge_1.96": int(sum(1 for t in ts if t >= 1.96)),
                    "abs_t_ge_3": int(sum(1 for t in ts if t >= 3.0)), "max_abs_t": max(ts) if ts else None,
                    "bonferroni_z_5pct": None, "top5": sorted(TESTS, key=lambda t: -abs(t["t"] or 0))[:8]}
    json.dump(res, open(OUT + "results.json", "w"), indent=1, default=str)
    json.dump(TESTS, open(OUT + "tests_ledger.json", "w"), indent=1)
    print(json.dumps({k: res[k] for k in ("resp_cuts_2023", "panel_counts", "panel_with_r5", "pos_source", "tests", "H_box_twin",
                                          "G_qb_dispersion", "E_dependence")}, indent=1, default=str))


if __name__ == "__main__":
    main()

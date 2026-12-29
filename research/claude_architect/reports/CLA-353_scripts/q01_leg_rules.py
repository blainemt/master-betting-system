"""CLA-353 q01: leg-rule tests for the MLB-04 quick-hook index.

Read-only on the CLA-258 extracts and the fbq529 parquet files. No database is opened.
Writes out/q01_results.json and out/q01_summary.txt beside this script.

Blocks
  A  box-line floors by as-of class (pre-specified cells, every season a test) and the hook thirds
  B  dependence: opposing starters, same pitcher, pitcher floor vs game result, same-date spread
  C  game tails (total, margin) by the two teams' hook ranks, expanding cut points
  D  real 2026 Kalshi strikeout legs: floors by rung, ask band and as-of class; chronological halves
  E  real-leg joint hits: same-game pairs, cross-game pairs, sampled k-leg tickets
  F  right-tail (YES at 15c or less) by long-leash third and leash bucket
  G  slate capacity: eligible floors per date
"""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = "/workspace/master-betting"
SRC258 = ROOT + "/research/claude_architect/reports/CLA-258_scripts/out"
FBQ = ROOT + "/research/freebuff_runs/fbq529_work"
OUT = HERE + "/out"
os.makedirs(OUT, exist_ok=True)

RES = {}
LINES = []


def say(*a):
    s = " ".join(str(x) for x in a)
    LINES.append(s)
    print(s)


def cl(df, val, by="date"):
    """mean of val with a date-clustered standard error"""
    if len(df) == 0:
        return dict(n=0, dates=0, mean=None, se=None)
    g = df.groupby(by)[val].agg(["sum", "count"])
    n = float(g["count"].sum())
    m = float(g["sum"].sum()) / n
    D = len(g)
    se = float(np.sqrt(((g["sum"] - g["count"] * m) ** 2).sum()) / n * np.sqrt(D / (D - 1))) if D > 1 else None
    return dict(n=int(n), dates=int(D), mean=m, se=se)


def fmt(r, scale=100.0, nd=2):
    if r["mean"] is None:
        return "n=0"
    se = "" if r["se"] is None else " (SE %.*f)" % (nd, r["se"] * scale)
    return "%.*f%s n=%d d=%d" % (nd, r["mean"] * scale, se, r["n"], r["dates"])


def phi_boot(df, x, y, by="date", B=300, seed=353):
    """phi correlation of two 0/1 columns with a date bootstrap"""
    d = df[[by, x, y]].dropna()
    if len(d) < 30:
        return dict(n=int(len(d)), phi=None, se=None)
    xx = d[x].astype(float).values
    yy = d[y].astype(float).values
    t = pd.DataFrame({"by": d[by].values, "n": 1.0, "x": xx, "y": yy, "xy": xx * yy})
    g = t.groupby("by")[["n", "x", "y", "xy"]].sum().values

    def phi(s):
        n, sx, sy, sxy = s
        px, py = sx / n, sy / n
        den = np.sqrt(px * (1 - px) * py * (1 - py))
        return (sxy / n - px * py) / den if den > 0 else np.nan

    base = phi(g.sum(axis=0))
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(B):
        idx = rng.integers(0, len(g), len(g))
        bs.append(phi(g[idx].sum(axis=0)))
    return dict(n=int(len(d)), phi=float(base), se=float(np.nanstd(bs)),
                px=float(xx.mean()), py=float(yy.mean()),
                p_y_given_x1=float(yy[xx == 1].mean()) if (xx == 1).any() else None,
                p_y_given_x0=float(yy[xx == 0].mean()) if (xx == 0).any() else None)


# ---------------------------------------------------------------- load
st = pd.read_parquet(SRC258 + "/qh_starts.parquet")
st["date"] = st["date"].astype(str)
gm = []
for y in (2023, 2024, 2025, 2026):
    g = pd.read_parquet(FBQ + "/games_%d.parquet" % y,
                        columns=["game_pk", "official_date", "away_score", "home_score", "venue_id", "home_id", "away_id"])
    gm.append(g)
gm = pd.concat(gm, ignore_index=True).drop_duplicates("game_pk")
gm["total"] = gm["away_score"] + gm["home_score"]
gm["margin_home"] = gm["home_score"] - gm["away_score"]
st = st.merge(gm[["game_pk", "total", "margin_home", "venue_id"]], on="game_pk", how="left")
st["team_margin"] = np.where(st["home"] == 1, st["margin_home"], -st["margin_home"])
st["win"] = (st["team_margin"] > 0).astype(float)
for r in (2, 3, 4, 5):
    st["k%d" % r] = (st["k"] >= r).astype(int)
for r in (9, 12, 15, 18):
    st["o%d" % r] = (st["outs"] >= r).astype(int)
st["early"] = (st["bf"] < 18).astype(int)
st["qh_third"] = np.where(st["qh3_pct"] > 2 / 3, 2, np.where(st["qh3_pct"] < 1 / 3, 0, 1))
st["long_third"] = np.where(st["long3_pct"] > 2 / 3, 2, np.where(st["long3_pct"] < 1 / 3, 0, 1))
say("starts", len(st), "seasons", sorted(st["season"].unique().tolist()), "games with score", int(st["total"].notna().sum()))
say("leash buckets", st["leash_bucket"].value_counts().to_dict())
say("p_k_bf quantiles", st.loc[st["p_n_starts"] >= 5, "p_k_bf"].quantile([.1, .25, .5, .75, .9]).round(3).to_dict())

# as-of class, pre-specified before any result was read
#   EST  established: 10+ earlier starts and mean pitches over the last 10 starts >= 90 (buckets b2, b3)
#   MID  5+ earlier starts and mean pitches 80-89.9 (b1)
#   SHORT mean pitches < 80 (b0)
#   NEW  fewer than 5 earlier starts or unknown bucket
def asof_class(r):
    lb = r["leash_bucket"]
    n = r["p_n_starts"]
    if lb == "unk" or n < 5:
        return "NEW"
    if lb == "b0":
        return "SHORT"
    if lb == "b1":
        return "MID"
    if n >= 10:
        return "EST"
    return "MID"


st["cls"] = st.apply(asof_class, axis=1)
st["kq"] = np.where(st["p_k_bf"] >= 0.27, "K_HI", np.where(st["p_k_bf"] >= 0.22, "K_MID", "K_LO"))
st["short_rank_date"] = st.groupby("date")["u_short10"].rank(pct=True)
st["short_top5"] = (st["short_rank_date"] > 0.8).astype(int)

# ---------------------------------------------------------------- A
say("\n=== A. box-line floors by as-of class, test seasons 2024-2026 ===")
T = st[st["season"] >= 2024].copy()
A = {}
for ev in ("k2", "k3", "k4", "o12", "o15"):
    A[ev] = {}
    say("-- event", ev, "all:", fmt(cl(T, ev)))
    for c in ("EST", "MID", "SHORT", "NEW"):
        for kq in ("K_HI", "K_MID", "K_LO"):
            sub = T[(T["cls"] == c) & (T["kq"] == kq)]
            r = cl(sub, ev)
            A[ev]["%s|%s" % (c, kq)] = r
            by = [cl(sub[sub["season"] == y], ev)["mean"] for y in (2024, 2025, 2026)]
            say("  %-5s %-5s %s  by season %s" % (c, kq, fmt(r), ["%.1f" % (100 * b) if b is not None else "-" for b in by]))
RES["A_cells"] = A

# walk-forward calibration: predict season T cell rate from all earlier seasons
say("-- walk-forward cell forecast (cell = class x K band), predicted from earlier seasons")
WF = {}
for ev in ("k2", "k3", "k4", "o12", "o15"):
    rows = []
    for y in (2024, 2025, 2026):
        tr = st[st["season"] < y]
        te = st[st["season"] == y].copy()
        rate = tr.groupby(["cls", "kq"])[ev].agg(["sum", "count"])
        base = tr[ev].mean()
        p = (rate["sum"] + 20 * base) / (rate["count"] + 20)
        te["p"] = [p.get((a, b), base) for a, b in zip(te["cls"], te["kq"])]
        te["p0"] = base
        rows.append(te[["date", "season", ev, "p", "p0", "qh_third", "long_third", "short_top5", "cls", "kq"]])
    w = pd.concat(rows)
    w["b"] = (w["p"] - w[ev]) ** 2
    w["b0"] = (w["p0"] - w[ev]) ** 2
    w["res"] = w[ev] - w["p"]
    WF[ev] = {"brier_cell": float(w["b"].mean()), "brier_base": float(w["b0"].mean()), "n": int(len(w))}
    say("  %s Brier cell %.4f vs season-base %.4f n=%d" % (ev, w["b"].mean(), w["b0"].mean(), len(w)))
    for lo, hi in ((0.90, 1.01), (0.85, 0.90), (0.80, 0.85)):
        s = w[(w["p"] >= lo) & (w["p"] < hi)]
        if len(s) == 0:
            continue
        r = cl(s, ev)
        rp = float(s["p"].mean())
        WF[ev]["band_%.2f" % lo] = dict(n=r["n"], hit=r["mean"], pred=rp, se=r["se"], brier=float(s["b"].mean()))
        th = {}
        for t3 in (0, 1, 2):
            q = cl(s[s["qh_third"] == t3], "res")
            th[t3] = q
        d = (th[2]["mean"] - th[0]["mean"]) if th[2]["mean"] is not None and th[0]["mean"] is not None else None
        dse = np.sqrt((th[2]["se"] or 0) ** 2 + (th[0]["se"] or 0) ** 2) if d is not None else None
        sh = cl(s[s["short_top5"] == 1], "res")
        sh0 = cl(s[s["short_top5"] == 0], "res")
        say("    pred %.2f-%.2f: n=%d hit %.2f pred %.2f gap %.2f (SE %.2f) Brier %.4f | quick-hook top-bottom third resid %s (SE %s) | short-team top fifth resid %s vs rest %s" % (
            lo, hi, r["n"], 100 * r["mean"], 100 * rp, 100 * (r["mean"] - rp), 100 * (r["se"] or 0), s["b"].mean(),
            "%.2f" % (100 * d) if d is not None else "-", "%.2f" % (100 * dse) if dse is not None else "-",
            fmt(sh), fmt(sh0)))
        WF[ev]["band_%.2f" % lo]["qh_top_minus_bottom"] = d
        WF[ev]["band_%.2f" % lo]["qh_se"] = float(dse) if dse is not None else None
        WF[ev]["band_%.2f" % lo]["short_top5_resid"] = sh
        WF[ev]["band_%.2f" % lo]["short_rest_resid"] = sh0
RES["A_walkforward"] = WF

# how floors die: exit class share of floor losses for EST starters
say("-- exit class of lost k3 floors, EST|K_HI and EST|K_MID, 2024-2026")
sub = T[(T["cls"] == "EST") & (T["kq"].isin(["K_HI", "K_MID"]))]
tab = sub.groupby("exit_class").agg(n=("k3", "size"), lost=("k3", lambda x: int((1 - x).sum())))
tab["loss_rate"] = tab["lost"] / tab["n"]
tab["share_of_losses"] = tab["lost"] / tab["lost"].sum()
say(tab.round(3).to_string())
RES["A_exit_k3_est"] = json.loads(tab.reset_index().to_json(orient="records"))

# ---------------------------------------------------------------- B
say("\n=== B. dependence (2023-2026 box lines) ===")
B = {}
h = st[st["home"] == 1].set_index("game_pk")
a = st[st["home"] == 0].set_index("game_pk")
pair = h.join(a, lsuffix="_h", rsuffix="_a", how="inner")
pair["date"] = pair["date_h"]
say("games with both starters", len(pair))
for ev in ("k2", "k3", "k4", "o12", "o15", "early", "opener", "qh3", "long3"):
    r = phi_boot(pair, ev + "_h", ev + "_a")
    B["opp_" + ev] = r
    say("  opposing starters %-6s phi %.3f (SE %.3f) n=%d  P(a|h=1) %.3f  P(a|h=0) %.3f" % (
        ev, r["phi"], r["se"], r["n"], r["p_y_given_x1"], r["p_y_given_x0"]))
for x, y in (("k3", "o15"), ("k2", "o12"), ("k3", "o12"), ("k4", "o15"), ("k3", "win"), ("o15", "win"), ("k2", "win")):
    r = phi_boot(st, x, y)
    B["same_%s_%s" % (x, y)] = r
    say("  same pitcher %-3s x %-3s phi %.3f (SE %.3f)  P(y|x=1) %.3f  P(y|x=0) %.3f" % (
        x, y, r["phi"], r["se"], r["p_y_given_x1"], r["p_y_given_x0"]))
sc = st[st["total"].notna()].copy()
for thr in (11, 13, 15):
    sc["no_over_%d" % thr] = (sc["total"] < thr).astype(int)
sc["no_under_5"] = (sc["total"] >= 5).astype(int)
sc["not_lose_by5"] = (sc["team_margin"] > -5).astype(int)
sc["opp_not_win_by5"] = sc["not_lose_by5"]
for x in ("k3", "o15", "k2"):
    for y in ("no_over_11", "no_over_13", "no_over_15", "no_under_5", "not_lose_by5"):
        r = phi_boot(sc, x, y)
        B["floor_%s_%s" % (x, y)] = r
        say("  floor %-3s x game leg %-13s phi %.3f (SE %.3f)  P(game leg|floor hit) %.3f  P(game leg|floor lost) %.3f  base %.3f" % (
            x, y, r["phi"], r["se"], r["p_y_given_x1"], r["p_y_given_x0"], r["py"]))
# same-date spread: overdispersion of date hit counts
for ev in ("k3", "k2", "o15"):
    g = st.groupby("date")[ev].agg(["sum", "count"])
    p = st[ev].mean()
    z = (g["sum"] - g["count"] * p) / np.sqrt(g["count"] * p * (1 - p))
    z = z[g["count"] >= 10]
    B["date_overdisp_" + ev] = dict(var_z=float(z.var()), dates=int(len(z)))
    say("  same-date spread %s: variance of standardised date totals %.3f over %d dates (1.0 = independent)" % (ev, z.var(), len(z)))
RES["B_dependence"] = B

# ---------------------------------------------------------------- C
say("\n=== C. game tails by the two teams' hook ranks (expanding cut points) ===")
C = {}
gp = pair.copy()
gp["season"] = gp["season_h"]
gp["total"] = gp["total_h"]
gp["absm"] = gp["margin_home_h"].abs()
gp["qh_mean"] = (gp["qh3_pct_h"] + gp["qh3_pct_a"]) / 2
gp["long_mean"] = (gp["long3_pct_h"] + gp["long3_pct_a"]) / 2
gp["short_sum"] = gp["u_short10_h"] + gp["u_short10_a"]
gp["form_r"] = gp["p_r_bf_h"] + gp["p_r_bf_a"]
gp = gp[gp["total"].notna()]
for thr in (11, 13, 15):
    gp["ov%d" % thr] = (gp["total"] >= thr).astype(int)
gp["un5"] = (gp["total"] <= 4).astype(int)
gp["m5"] = (gp["absm"] >= 5).astype(int)
gp["m7"] = (gp["absm"] >= 7).astype(int)
for feat in ("qh_mean", "long_mean", "short_sum", "form_r"):
    parts = []
    for y in (2024, 2025, 2026):
        tr = gp[gp["season"] < y][feat]
        lo, hi = tr.quantile(1 / 3), tr.quantile(2 / 3)
        te = gp[gp["season"] == y].copy()
        te["third"] = np.where(te[feat] > hi, 2, np.where(te[feat] < lo, 0, 1))
        parts.append(te)
    w = pd.concat(parts)
    C[feat] = {"share_top": float((w["third"] == 2).mean()), "share_bottom": float((w["third"] == 0).mean())}
    for ev in ("ov11", "ov13", "ov15", "un5", "m5", "m7"):
        t2, t0 = cl(w[w["third"] == 2], ev), cl(w[w["third"] == 0], ev)
        d = t2["mean"] - t0["mean"]
        se = np.sqrt(t2["se"] ** 2 + t0["se"] ** 2)
        bys = []
        for y in (2024, 2025, 2026):
            wy = w[w["season"] == y]
            bys.append(100 * (wy.loc[wy["third"] == 2, ev].mean() - wy.loc[wy["third"] == 0, ev].mean()))
        C[feat][ev] = dict(top=t2["mean"], bottom=t0["mean"], diff=float(d), se=float(se), z=float(d / se), n_top=t2["n"], n_bottom=t0["n"], by_season=bys)
        say("  %-10s %-5s top %.2f bottom %.2f diff %+.2f (SE %.2f, z %+.2f) n %d/%d by season %s" % (
            feat, ev, 100 * t2["mean"], 100 * t0["mean"], 100 * d, 100 * se, d / se, t2["n"], t0["n"], ["%+.1f" % b for b in bys]))
# realised mechanism: tails by how the starters left
gp["any_early_ko"] = ((gp["exit_class_h"].isin(["early_ko", "ko3"])) | (gp["exit_class_a"].isin(["early_ko", "ko3"]))).astype(int)
gp["any_opener"] = ((gp["opener_h"] == 1) | (gp["opener_a"] == 1)).astype(int)
gp["both_clean18"] = ((gp["bf_h"] >= 18) & (gp["bf_a"] >= 18) & (gp["runs_h"] <= 2) & (gp["runs_a"] <= 2)).astype(int)
for flag in ("any_early_ko", "any_opener", "both_clean18"):
    for ev in ("ov11", "ov13", "ov15"):
        r1, r0 = gp.loc[gp[flag] == 1, ev].mean(), gp.loc[gp[flag] == 0, ev].mean()
        C["real_%s_%s" % (flag, ev)] = dict(flag1=float(r1), flag0=float(r0), share=float(gp[flag].mean()))
        say("  realised %-13s (share %.3f) %-5s rate %.3f vs %.3f" % (flag, gp[flag].mean(), ev, r1, r0))
RES["C_tails"] = C
say("  base rates: ov11 %.3f ov13 %.3f ov15 %.3f un5 %.3f m5 %.3f m7 %.3f games %d" % (
    gp["ov11"].mean(), gp["ov13"].mean(), gp["ov15"].mean(), gp["un5"].mean(), gp["m5"].mean(), gp["m7"].mean(), len(gp)))
RES["C_base"] = {k: float(gp[k].mean()) for k in ("ov11", "ov13", "ov15", "un5", "m5", "m7")}
RES["C_base"]["games"] = int(len(gp))

# ---------------------------------------------------------------- D
say("\n=== D. real 2026 Kalshi strikeout legs ===")
keep = ("game_pk", "pitcher_id", "slate_date", "side", "side_ask", "side_bid", "side_mid", "width", "tight", "rung", "hit",
        "leg_class", "exit_class", "qh3_tercile", "long3_tercile", "u_short10", "flags", "ticker", "lead_min", "k_actual")
rows = []
with open(SRC258 + "/kalshi_k_legs_2026.jsonl") as f:
    for line in f:
        j = json.loads(line)
        rows.append({k: j.get(k) for k in keep})
lg = pd.DataFrame(rows)
lg["date"] = lg["slate_date"].astype(str)
lg = lg.merge(st[["game_pk", "pitcher_id", "cls", "kq", "leash_bucket", "p_n_starts", "p_k_bf", "mean_pit_l10", "short_top5", "qh_third", "long_third", "home"]],
              on=["game_pk", "pitcher_id"], how="left")
say("legs", len(lg), "dates", lg["date"].nunique(), "sides", lg["side"].value_counts().to_dict(), "joined class", int(lg["cls"].notna().sum()))
lg["x_ask"] = lg["hit"] - lg["side_ask"]
lg["x_mid"] = lg["hit"] - lg["side_mid"]
lg["b_mid"] = (lg["side_mid"] - lg["hit"]) ** 2
lg["b_ask"] = (lg["side_ask"] - lg["hit"]) ** 2
tight = lg[(lg["tight"] == True) & lg["side_ask"].notna()]  # noqa: E712
D = {}
yf = tight[(tight["side"] == "yes") & (tight["side_ask"] >= 0.85)]
nc = tight[(tight["side"] == "no") & (tight["side_ask"] >= 0.85)]
say("tight YES legs at 85c+:", len(yf), " tight NO legs at 85c+:", len(nc))


def leg_row(s, label):
    if len(s) == 0:
        say("  %-34s n=0" % label)
        return dict(n=0)
    ra, rm = cl(s, "x_ask"), cl(s, "x_mid")
    out = dict(n=len(s), dates=ra["dates"], games=int(s[["game_pk", "pitcher_id"]].drop_duplicates().shape[0]),
               hit=float(s["hit"].mean()), ask=float(s["side_ask"].mean()), mid=float(s["side_mid"].mean()),
               hit_minus_ask=ra["mean"], se=ra["se"], hit_minus_mid=rm["mean"], se_mid=rm["se"],
               brier_mid=float(s["b_mid"].mean()), brier_ask=float(s["b_ask"].mean()))
    say("  %-34s n=%5d pg=%5d d=%3d hit %.2f ask %.2f mid %.2f | hit-ask %+.2f (SE %.2f) hit-mid %+.2f (SE %.2f) | Brier mid %.4f ask %.4f" % (
        label, out["n"], out["games"], out["dates"], 100 * out["hit"], 100 * out["ask"], 100 * out["mid"],
        100 * ra["mean"], 100 * (ra["se"] or 0), 100 * rm["mean"], 100 * (rm["se"] or 0), out["brier_mid"], out["brier_ask"]))
    return out


say("-- YES floors, tight, by ask band and rung")
for lo, hi in ((0.85, 0.90), (0.90, 0.93), (0.93, 0.96), (0.96, 1.01)):
    s = yf[(yf["side_ask"] >= lo) & (yf["side_ask"] < hi)]
    D["yes_band_%.2f" % lo] = leg_row(s, "YES ask %.2f-%.2f" % (lo, hi))
    for rg in (2, 3, 4):
        ss = s[s["rung"] == rg] if rg < 4 else s[s["rung"] >= 4]
        D["yes_band_%.2f_r%d" % (lo, rg)] = leg_row(ss, "   rung %d%s" % (rg, "+" if rg == 4 else ""))
say("-- YES floors 85c+, tight, by as-of class")
for c in ("EST", "MID", "SHORT", "NEW"):
    D["yes85_cls_" + c] = leg_row(yf[yf["cls"] == c], "YES 85c+ class " + c)
    D["yes90_cls_" + c] = leg_row(yf[(yf["cls"] == c) & (yf["side_ask"] >= 0.90)], "YES 90c+ class " + c)
for c in ("K_HI", "K_MID", "K_LO"):
    D["yes85_kq_" + c] = leg_row(yf[yf["kq"] == c], "YES 85c+ " + c)
say("-- YES floors 85c+, tight, rung <= 3, established, by half season (cut 2026-07-01)")
CUT = "2026-07-01"
rules = {
    "R1 rung<=3": yf[yf["rung"] <= 3],
    "R2 R1 + EST": yf[(yf["rung"] <= 3) & (yf["cls"] == "EST")],
    "R3 R1 + EST + not short-team": yf[(yf["rung"] <= 3) & (yf["cls"] == "EST") & (yf["short_top5"] == 0)],
    "R4 R1 + SHORT/NEW": yf[(yf["rung"] <= 3) & (yf["cls"].isin(["SHORT", "NEW"]))],
    "R5 R1 + short-team top fifth": yf[(yf["rung"] <= 3) & (yf["short_top5"] == 1)],
    "R6 rung 2 only": yf[yf["rung"] == 2],
    "R7 rung 2 + EST": yf[(yf["rung"] == 2) & (yf["cls"] == "EST")],
    "R8 rung>=4": yf[yf["rung"] >= 4],
    "R9 R1 + quick-hook top third": yf[(yf["rung"] <= 3) & (yf["qh_third"] == 2)],
    "R10 R1 + quick-hook bottom third": yf[(yf["rung"] <= 3) & (yf["qh_third"] == 0)],
}
for name, s in rules.items():
    D[name + "|all"] = leg_row(s, name + " all")
    D[name + "|H1"] = leg_row(s[s["date"] < CUT], name + " H1")
    D[name + "|H2"] = leg_row(s[s["date"] >= CUT], name + " H2")
say("-- NO ceilings, tight, by ask band")
for lo, hi in ((0.85, 0.90), (0.90, 0.93), (0.93, 0.96), (0.96, 1.01)):
    D["no_band_%.2f" % lo] = leg_row(nc[(nc["side_ask"] >= lo) & (nc["side_ask"] < hi)], "NO ask %.2f-%.2f" % (lo, hi))
say("-- favoured side by mid band, all tight legs (Dabble-style accuracy proxy)")
fav = tight[tight["side_mid"] >= 0.5]
for lo, hi in ((0.50, 0.60), (0.60, 0.70), (0.70, 0.80), (0.80, 0.90), (0.90, 1.01)):
    for side in ("yes", "no"):
        s = fav[(fav["side_mid"] >= lo) & (fav["side_mid"] < hi) & (fav["side"] == side)]
        D["fav_%s_%.2f" % (side, lo)] = leg_row(s, "favoured %s mid %.2f-%.2f" % (side.upper(), lo, hi))
RES["D_real_legs"] = D

# ---------------------------------------------------------------- E
say("\n=== E. joint hits on real YES floors (one leg per pitcher-game: highest ask at 85c+, rung <= 3) ===")
E = {}
one = yf[yf["rung"] <= 3].sort_values(["side_ask", "rung"], ascending=[False, True]).drop_duplicates(["game_pk", "pitcher_id"])
E["one_leg_per_pg"] = leg_row(one, "one leg per pitcher-game")
cnt = one.groupby("game_pk").size()
both = one[one["game_pk"].isin(cnt[cnt == 2].index)].sort_values(["game_pk", "pitcher_id"])
g1 = both.groupby("game_pk")
jp = pd.DataFrame({"date": g1["date"].first(), "h": g1["hit"].prod(), "pm": g1["side_mid"].prod(), "pa": g1["side_ask"].prod(),
                   "h1": g1["hit"].first(), "h2": g1["hit"].last()})
E["same_game_pairs"] = dict(n=int(len(jp)), joint_hit=float(jp["h"].mean()), prod_mid=float(jp["pm"].mean()), prod_ask=float(jp["pa"].mean()),
                            phi=phi_boot(jp.reset_index(), "h1", "h2"))
say("  same-game opposing pairs n=%d joint hit %.3f product of mids %.3f product of asks %.3f phi %s" % (
    len(jp), jp["h"].mean(), jp["pm"].mean(), jp["pa"].mean(), E["same_game_pairs"]["phi"]))
# cross-game pairs on the same date
tot_pairs = both_hit = exp_mid = 0.0
for d, s in one.groupby("date"):
    m = len(s)
    if m < 2:
        continue
    hsum = s["hit"].sum()
    psum, p2 = s["side_mid"].sum(), (s["side_mid"] ** 2).sum()
    tot_pairs += m * (m - 1) / 2
    both_hit += hsum * (hsum - 1) / 2
    exp_mid += (psum ** 2 - p2) / 2
E["same_date_all_pairs"] = dict(pairs=tot_pairs, joint_hit=both_hit / tot_pairs, prod_mid=exp_mid / tot_pairs)
say("  same-date pairs (all, incl. same game) n=%d joint hit %.4f product of mids %.4f" % (tot_pairs, both_hit / tot_pairs, exp_mid / tot_pairs))
rng = np.random.default_rng(353)
dates = [(d, s) for d, s in one.groupby("date")]
for k in (2, 4, 6, 8):
    hits = []
    pm = []
    pa = []
    for d, s in dates:
        gms = s.drop_duplicates("game_pk") if False else s
        ug = s["game_pk"].unique()
        if len(ug) < k:
            continue
        for _ in range(40):
            pick_g = rng.choice(ug, k, replace=False)
            sel = s[s["game_pk"].isin(pick_g)].groupby("game_pk").sample(1, random_state=int(rng.integers(0, 1 << 30)))
            hits.append(sel["hit"].prod())
            pm.append(sel["side_mid"].prod())
            pa.append(sel["side_ask"].prod())
    if hits:
        nd = len(hits) / 40
        E["ticket_k%d" % k] = dict(samples=len(hits), dates=nd, all_hit=float(np.mean(hits)), prod_mid=float(np.mean(pm)), prod_ask=float(np.mean(pa)))
        say("  sampled %d-leg tickets (different games, one date): dates %d all-hit %.3f product of mids %.3f product of asks %.3f" % (
            k, nd, np.mean(hits), np.mean(pm), np.mean(pa)))
RES["E_joint"] = E

# ---------------------------------------------------------------- F
say("\n=== F. right tail: tight YES legs at ask <= 15c ===")
F = {}
rt = tight[(tight["side"] == "yes") & (tight["side_ask"] <= 0.15) & (tight["side_ask"] >= 0.02)]
F["all"] = leg_row(rt, "right tail all")
for t3 in (0, 1, 2):
    F["long_third_%d" % t3] = leg_row(rt[rt["long_third"] == t3], "long-leash third %d" % t3)
for b in ("b0", "b1", "b2", "b3", "unk"):
    F["leash_" + b] = leg_row(rt[rt["leash_bucket"] == b], "leash bucket " + b)
for c in ("K_HI", "K_MID", "K_LO"):
    F["kq_" + c] = leg_row(rt[rt["kq"] == c], "K band " + c)
RES["F_right_tail"] = F

# ---------------------------------------------------------------- G
say("\n=== G. slate capacity (tight YES floors, rung <= 3, established) ===")
G = {}
for lab, s in (("85c+", yf[(yf["rung"] <= 3) & (yf["cls"] == "EST")]), ("90c+", yf[(yf["rung"] <= 3) & (yf["cls"] == "EST") & (yf["side_ask"] >= 0.90)]),
               ("93c+", yf[(yf["rung"] <= 3) & (yf["cls"] == "EST") & (yf["side_ask"] >= 0.93)])):
    per = s.drop_duplicates(["game_pk", "pitcher_id"]).groupby("date").size()
    alld = pd.Series(0, index=sorted(lg["date"].unique()))
    alld.update(per)
    G[lab] = dict(dates=int(len(alld)), median=float(alld.median()), p25=float(alld.quantile(.25)), p75=float(alld.quantile(.75)),
                  zero_days=int((alld == 0).sum()), mean=float(alld.mean()))
    say("  eligible pitcher-games per date at %s: median %.0f (IQR %.0f-%.0f), mean %.1f, zero on %d of %d dates" % (
        lab, alld.median(), alld.quantile(.25), alld.quantile(.75), alld.mean(), (alld == 0).sum(), len(alld)))
RES["G_capacity"] = G

with open(OUT + "/q01_results.json", "w") as f:
    json.dump(RES, f, indent=1, default=str)
with open(OUT + "/q01_summary.txt", "w") as f:
    f.write("\n".join(LINES) + "\n")
print("written", OUT)

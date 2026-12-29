"""CLA-353 q02: follow-up checks for the rule set (read-only inputs, no database).

  1  flagged-minus-unflagged contrasts with one date-clustered standard error
  2  the candidate rule set on chronological halves of 2026 (cut 2026-07-01)
  3  capped safest rung: tighter rung on the same pitcher vs the safest rung of another pitcher
  4  main-line (closest to 50c) picks by hook thirds: a Dabble-style accuracy proxy
  5  tail totals by hook rank inside thirds of the starters' recent run rate
  6  slate capacity under the rule set and sampled tickets
"""
import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = "/workspace/master-betting"
SRC258 = ROOT + "/research/claude_architect/reports/CLA-258_scripts/out"
FBQ = ROOT + "/research/freebuff_runs/fbq529_work"
OUT = HERE + "/out"
RES = {}
LINES = []


def say(*a):
    s = " ".join(str(x) for x in a)
    LINES.append(s)
    print(s)


def contrast(df, val, flag, by="date"):
    """mean(val | flag=1) - mean(val | flag=0) with a date-clustered SE (linearised)"""
    d = df[[by, val, flag]].dropna()
    a, b = d[d[flag] == 1], d[d[flag] == 0]
    if len(a) < 20 or len(b) < 20:
        return dict(n1=int(len(a)), n0=int(len(b)), diff=None, se=None, z=None, m1=None, m0=None)
    m1, m0 = a[val].mean(), b[val].mean()
    s1 = ((a[val] - m1) / len(a)).groupby(a[by]).sum()
    s0 = ((b[val] - m0) / len(b)).groupby(b[by]).sum()
    s = s1.sub(s0, fill_value=0.0)
    D = len(s)
    se = float(np.sqrt((s ** 2).sum() * D / (D - 1)))
    return dict(n1=int(len(a)), n0=int(len(b)), m1=float(m1), m0=float(m0), diff=float(m1 - m0), se=se, z=float((m1 - m0) / se), dates=int(D))


def cfmt(r):
    if r["diff"] is None:
        return "n %d/%d too few" % (r["n1"], r["n0"])
    return "flag %+.2f rest %+.2f diff %+.2f (SE %.2f, z %+.2f) n %d/%d" % (100 * r["m1"], 100 * r["m0"], 100 * r["diff"], 100 * r["se"], r["z"], r["n1"], r["n0"])


def cl(df, val, by="date"):
    g = df.groupby(by)[val].agg(["sum", "count"])
    n = float(g["count"].sum())
    m = float(g["sum"].sum()) / n
    D = len(g)
    se = float(np.sqrt(((g["sum"] - g["count"] * m) ** 2).sum()) / n * np.sqrt(D / (D - 1))) if D > 1 else float("nan")
    return m, se


def leg_row(s, label):
    if len(s) == 0:
        say("  %-44s n=0" % label)
        return dict(n=0)
    ma, sa = cl(s, "x_ask")
    mm, sm = cl(s, "x_mid")
    out = dict(n=int(len(s)), dates=int(s["date"].nunique()), hit=float(s["hit"].mean()), ask=float(s["side_ask"].mean()), mid=float(s["side_mid"].mean()),
               hit_minus_ask=ma, se_ask=sa, hit_minus_mid=mm, se_mid=sm, brier_mid=float(s["b_mid"].mean()), brier_ask=float(s["b_ask"].mean()),
               brier_const=float(((s["hit"].mean() - s["hit"]) ** 2).mean()))
    say("  %-44s n=%5d d=%3d hit %.2f ask %.2f mid %.2f | hit-ask %+.2f (SE %.2f) hit-mid %+.2f (SE %.2f) | Brier mid %.4f ask %.4f" % (
        label, out["n"], out["dates"], 100 * out["hit"], 100 * out["ask"], 100 * out["mid"], 100 * ma, 100 * sa, 100 * mm, 100 * sm, out["brier_mid"], out["brier_ask"]))
    return out


# ---------------------------------------------------------------- load (same definitions as q01)
st = pd.read_parquet(SRC258 + "/qh_starts.parquet")
st["date"] = st["date"].astype(str)
gm = pd.concat([pd.read_parquet(FBQ + "/games_%d.parquet" % y, columns=["game_pk", "away_score", "home_score"]) for y in (2023, 2024, 2025, 2026)],
               ignore_index=True).drop_duplicates("game_pk")
gm["total"] = gm["away_score"] + gm["home_score"]
st = st.merge(gm[["game_pk", "total"]], on="game_pk", how="left")
for r in (2, 3, 4):
    st["k%d" % r] = (st["k"] >= r).astype(int)
st["o12"] = (st["outs"] >= 12).astype(int)
st["qh_third"] = np.where(st["qh3_pct"] > 2 / 3, 2, np.where(st["qh3_pct"] < 1 / 3, 0, 1))
st["long_third"] = np.where(st["long3_pct"] > 2 / 3, 2, np.where(st["long3_pct"] < 1 / 3, 0, 1))


def asof_class(lb, n):
    if lb == "unk" or n < 5:
        return "NEW"
    if lb == "b0":
        return "SHORT"
    if lb == "b1":
        return "MID"
    return "EST" if n >= 10 else "MID"


st["cls"] = [asof_class(a, b) for a, b in zip(st["leash_bucket"], st["p_n_starts"])]
st["kq"] = np.where(st["p_k_bf"] >= 0.27, "K_HI", np.where(st["p_k_bf"] >= 0.22, "K_MID", "K_LO"))
st["short_top5"] = (st.groupby("date")["u_short10"].rank(pct=True) > 0.8).astype(int)

# ---------------------------------------------------------------- 1a box-line contrasts
say("=== 1a. box-line cell residuals (walk-forward), flag contrasts ===")
R1 = {}
for ev in ("k2", "k3", "o12"):
    rows = []
    for y in (2024, 2025, 2026):
        tr, te = st[st["season"] < y], st[st["season"] == y].copy()
        rate = tr.groupby(["cls", "kq"])[ev].agg(["sum", "count"])
        base = tr[ev].mean()
        p = (rate["sum"] + 20 * base) / (rate["count"] + 20)
        te["p"] = [p.get((a, b), base) for a, b in zip(te["cls"], te["kq"])]
        rows.append(te)
    w = pd.concat(rows)
    w["res"] = w[ev] - w["p"]
    w["qh_top"] = np.where(w["qh_third"] == 2, 1.0, np.where(w["qh_third"] == 0, 0.0, np.nan))
    w["long_top"] = np.where(w["long_third"] == 2, 1.0, np.where(w["long_third"] == 0, 0.0, np.nan))
    for lo, hi in ((0.90, 1.01), (0.85, 0.90)):
        s = w[(w["p"] >= lo) & (w["p"] < hi)]
        if len(s) < 200:
            continue
        for flag in ("short_top5", "qh_top", "long_top"):
            r = contrast(s, "res", flag)
            bys = []
            for y in (2024, 2025, 2026):
                ry = contrast(s[s["season"] == y], "res", flag)
                bys.append("%+.1f" % (100 * ry["diff"]) if ry["diff"] is not None else "-")
            R1["%s_%.2f_%s" % (ev, lo, flag)] = dict(r, by_season=bys)
            say("  %s pred %.2f-%.2f %-10s %s by season %s" % (ev, lo, hi, flag, cfmt(r), bys))
RES["1a_box"] = R1

# ---------------------------------------------------------------- legs
keep = ("game_pk", "pitcher_id", "slate_date", "side", "side_ask", "side_bid", "side_mid", "width", "tight", "rung", "hit", "exit_class")
rows = []
with open(SRC258 + "/kalshi_k_legs_2026.jsonl") as f:
    for line in f:
        j = json.loads(line)
        rows.append({k: j.get(k) for k in keep})
lg = pd.DataFrame(rows)
lg["date"] = lg["slate_date"].astype(str)
lg = lg.merge(st[["game_pk", "pitcher_id", "cls", "kq", "leash_bucket", "short_top5", "qh_third", "long_third", "team_id"]], on=["game_pk", "pitcher_id"], how="left")
lg["x_ask"] = lg["hit"] - lg["side_ask"]
lg["x_mid"] = lg["hit"] - lg["side_mid"]
lg["b_mid"] = (lg["side_mid"] - lg["hit"]) ** 2
lg["b_ask"] = (lg["side_ask"] - lg["hit"]) ** 2
tight = lg[(lg["tight"] == True) & lg["side_ask"].notna()].copy()  # noqa: E712
yes = tight[tight["side"] == "yes"].copy()
yf = yes[yes["side_ask"] >= 0.85].copy()
yf["is_new"] = (yf["cls"] == "NEW").astype(int)
yf["rung4"] = (yf["rung"] >= 4).astype(int)
yf["k_hi"] = (yf["kq"] == "K_HI").astype(int)
yf["qh_top"] = np.where(yf["qh_third"] == 2, 1.0, np.where(yf["qh_third"] == 0, 0.0, np.nan))
yf["long_top"] = np.where(yf["long_third"] == 2, 1.0, np.where(yf["long_third"] == 0, 0.0, np.nan))
yf["est"] = (yf["cls"] == "EST").astype(int)

say("\n=== 1b. real YES floors 85c+ tight: flag contrasts on hit - mid ===")
R1b = {}
for flag in ("short_top5", "is_new", "rung4", "k_hi", "qh_top", "long_top", "est"):
    for lab, s in (("85c+", yf), ("90c+", yf[yf["side_ask"] >= 0.90]), ("85c+ H1", yf[yf["date"] < "2026-07-01"]), ("85c+ H2", yf[yf["date"] >= "2026-07-01"])):
        r = contrast(s, "x_mid", flag)
        R1b["%s|%s" % (flag, lab)] = r
        say("  %-10s %-8s %s" % (flag, lab, cfmt(r)))
RES["1b_real"] = R1b

# ---------------------------------------------------------------- 2 rule set on halves
say("\n=== 2. candidate rule set, chronological halves ===")
R2 = {}
CUT = "2026-07-01"
base = yes[(yes["rung"] <= 3)]
sets = {
    "S0 rung<=3, mid>=0.90": base[base["side_mid"] >= 0.90],
    "S1 S0 + not NEW": base[(base["side_mid"] >= 0.90) & (base["cls"] != "NEW")],
    "S2 S1 + not short-team top fifth": base[(base["side_mid"] >= 0.90) & (base["cls"] != "NEW") & (base["short_top5"] == 0)],
    "S2x vetoed by S2 (NEW or short-team)": base[(base["side_mid"] >= 0.90) & ((base["cls"] == "NEW") | (base["short_top5"] == 1))],
    "S3 rung 2 only, mid>=0.90, S2 filters": base[(base["rung"] == 2) & (base["side_mid"] >= 0.90) & (base["cls"] != "NEW") & (base["short_top5"] == 0)],
    "S4 mid>=0.93, S2 filters": base[(base["side_mid"] >= 0.93) & (base["cls"] != "NEW") & (base["short_top5"] == 0)],
    "S5 mid 0.85-0.90, S2 filters": base[(base["side_mid"] >= 0.85) & (base["side_mid"] < 0.90) & (base["cls"] != "NEW") & (base["short_top5"] == 0)],
    "S6 rung>=4, mid>=0.90": yes[(yes["rung"] >= 4) & (yes["side_mid"] >= 0.90)],
    "S7 ask>=0.96 any rung": yes[yes["side_ask"] >= 0.96],
}
for name, s in sets.items():
    R2[name + "|all"] = leg_row(s, name + " all")
    R2[name + "|H1"] = leg_row(s[s["date"] < CUT], name + " H1")
    R2[name + "|H2"] = leg_row(s[s["date"] >= CUT], name + " H2")
RES["2_rules"] = R2

# ---------------------------------------------------------------- 3 capped rung: tighter rung vs another pitcher
say("\n=== 3. safest rung capped: tighter rung on the same pitcher vs another pitcher's safest rung ===")
R3 = {}
safe = base[base["side_ask"] >= 0.90].sort_values(["side_ask", "rung"], ascending=[False, True]).drop_duplicates(["game_pk", "pitcher_id"])
allyes = yes.set_index(["game_pk", "pitcher_id", "rung"])
rec = []
by_date = {d: s for d, s in safe.groupby("date")}
for _, r in safe.iterrows():
    key = (r["game_pk"], r["pitcher_id"], r["rung"] + 1)
    if key not in allyes.index:
        continue
    nxt = allyes.loc[key]
    if isinstance(nxt, pd.DataFrame):
        nxt = nxt.iloc[0]
    oth = by_date[r["date"]]
    oth = oth[oth["game_pk"] != r["game_pk"]]
    if len(oth) == 0:
        continue
    rec.append(dict(date=r["date"], safe_hit=r["hit"], safe_mid=r["side_mid"], safe_ask=r["side_ask"],
                    tight_hit=nxt["hit"], tight_mid=nxt["side_mid"], tight_ask=nxt["side_ask"],
                    switch_hit=oth["hit"].mean(), switch_mid=oth["side_mid"].mean(), switch_ask=oth["side_ask"].mean(), n_other=len(oth)))
rc = pd.DataFrame(rec)
rc["d_hit"] = rc["switch_hit"] - rc["tight_hit"]
m, se = cl(rc, "d_hit")
R3 = dict(n=int(len(rc)), dates=int(rc["date"].nunique()), safe_hit=float(rc["safe_hit"].mean()), safe_ask=float(rc["safe_ask"].mean()),
          tight_hit=float(rc["tight_hit"].mean()), tight_mid=float(rc["tight_mid"].mean()), tight_ask=float(rc["tight_ask"].mean()),
          switch_hit=float(rc["switch_hit"].mean()), switch_mid=float(rc["switch_mid"].mean()), switch_ask=float(rc["switch_ask"].mean()),
          switch_minus_tight=m, se=se, mean_other=float(rc["n_other"].mean()))
say("  pitcher-games %d on %d dates: safest rung hit %.2f (ask %.2f) | next rung up, same pitcher: hit %.2f mid %.2f ask %.2f | other pitchers' safest rung: hit %.2f mid %.2f ask %.2f | switch - tighter %+.2f (SE %.2f), mean alternatives %.1f" % (
    R3["n"], R3["dates"], 100 * R3["safe_hit"], 100 * R3["safe_ask"], 100 * R3["tight_hit"], 100 * R3["tight_mid"], 100 * R3["tight_ask"],
    100 * R3["switch_hit"], 100 * R3["switch_mid"], 100 * R3["switch_ask"], 100 * m, 100 * se, R3["mean_other"]))
RES["3_switch"] = R3

# ---------------------------------------------------------------- 4 main-line proxy
say("\n=== 4. main line (tight rung closest to 50c), favoured side, by thirds ===")
R4 = {}
ml = yes.assign(dist=(yes["side_mid"] - 0.5).abs()).sort_values("dist").drop_duplicates(["game_pk", "pitcher_id"])
ml = ml[ml["dist"] <= 0.15].copy()
ml["fav_hit"] = np.where(ml["side_mid"] >= 0.5, ml["hit"], 1 - ml["hit"])
ml["fav_mid"] = np.where(ml["side_mid"] >= 0.5, ml["side_mid"], 1 - ml["side_mid"])
ml["fav_x"] = ml["fav_hit"] - ml["fav_mid"]
m, se = cl(ml, "fav_hit")
say("  main-line picks n=%d favoured side hit %.2f (SE %.2f) mean favoured mid %.2f" % (len(ml), 100 * m, 100 * se, 100 * ml["fav_mid"].mean()))
R4["all"] = dict(n=int(len(ml)), fav_hit=m, se=se, fav_mid=float(ml["fav_mid"].mean()))
ml["more_x"] = ml["hit"] - ml["side_mid"]
for col in ("qh_third", "long_third"):
    for t3 in (0, 1, 2):
        s = ml[ml[col] == t3]
        m, se = cl(s, "more_x")
        R4["%s_%d" % (col, t3)] = dict(n=int(len(s)), more_minus_mid=m, se=se, more_hit=float(s["hit"].mean()))
        say("  %-10s third %d: n=%d MORE hit %.2f, MORE hit - mid %+.2f (SE %.2f)" % (col, t3, len(s), 100 * s["hit"].mean(), 100 * m, 100 * se))
RES["4_mainline"] = R4

# ---------------------------------------------------------------- 5 tails inside starter-form thirds
say("\n=== 5. tail totals by hook rank inside thirds of the starters' recent run rate ===")
R5 = {}
h = st[st["home"] == 1].set_index("game_pk")
a = st[st["home"] == 0].set_index("game_pk")
gp = h.join(a, lsuffix="_h", rsuffix="_a", how="inner")
gp["date"] = gp["date_h"]
gp["season"] = gp["season_h"]
gp["total"] = gp["total_h"]
gp["qh_mean"] = (gp["qh3_pct_h"] + gp["qh3_pct_a"]) / 2
gp["short_sum"] = gp["u_short10_h"] + gp["u_short10_a"]
gp["form_r"] = gp["p_r_bf_h"] + gp["p_r_bf_a"]
gp = gp[gp["total"].notna()]
for thr in (11, 13, 15):
    gp["ov%d" % thr] = (gp["total"] >= thr).astype(int)
parts = []
for y in (2024, 2025, 2026):
    tr, te = gp[gp["season"] < y], gp[gp["season"] == y].copy()
    for feat in ("qh_mean", "short_sum", "form_r"):
        lo, hi = tr[feat].quantile(1 / 3), tr[feat].quantile(2 / 3)
        te[feat + "_t"] = np.where(te[feat] > hi, 2, np.where(te[feat] < lo, 0, 1))
    parts.append(te)
w = pd.concat(parts)
for feat in ("qh_mean", "short_sum"):
    w["top"] = np.where(w[feat + "_t"] == 2, 1.0, np.where(w[feat + "_t"] == 0, 0.0, np.nan))
    for ev in ("ov11", "ov13", "ov15"):
        ds, ws = [], []
        for f3 in (0, 1, 2):
            r = contrast(w[w["form_r_t"] == f3], ev, "top")
            if r["diff"] is not None:
                ds.append(r["diff"])
                ws.append(1 / r["se"] ** 2)
        ds, ws = np.array(ds), np.array(ws)
        pooled = float((ds * ws).sum() / ws.sum())
        pse = float(np.sqrt(1 / ws.sum()))
        R5["%s_%s" % (feat, ev)] = dict(pooled=pooled, se=pse, z=pooled / pse, strata=[float(x) for x in ds])
        say("  %-9s %s top-bottom inside form thirds: %s pooled %+.2f (SE %.2f, z %+.2f)" % (feat, ev, ["%+.1f" % (100 * x) for x in ds], 100 * pooled, 100 * pse, pooled / pse))
RES["5_tails_strat"] = R5

# ---------------------------------------------------------------- 6 capacity and tickets
say("\n=== 6. capacity and sampled tickets under S2 ===")
R6 = {}
s2 = sets["S2 S1 + not short-team top fifth"].sort_values(["side_mid", "rung"], ascending=[False, True]).drop_duplicates(["game_pk", "pitcher_id"])
alld = pd.Series(0, index=sorted(lg["date"].unique()))
per = s2.groupby("date").size()
alld.update(per)
pg = s2.groupby("date")["game_pk"].nunique()
allg = pd.Series(0, index=alld.index)
allg.update(pg)
R6["capacity"] = dict(dates=int(len(alld)), median=float(alld.median()), p25=float(alld.quantile(.25)), p75=float(alld.quantile(.75)), mean=float(alld.mean()),
                      zero=int((alld == 0).sum()), games_median=float(allg.median()), lt4=int((allg < 4).sum()))
say("  S2 pitcher-games per date: median %.0f (IQR %.0f-%.0f) mean %.1f zero on %d of %d dates; distinct games median %.0f; fewer than 4 games on %d dates" % (
    alld.median(), alld.quantile(.25), alld.quantile(.75), alld.mean(), (alld == 0).sum(), len(alld), allg.median(), (allg < 4).sum()))
rng = np.random.default_rng(353)
for k in (2, 3, 4, 6):
    hits, pm, pa = [], [], []
    nd = 0
    for d, s in s2.groupby("date"):
        ug = s["game_pk"].unique()
        if len(ug) < k:
            continue
        nd += 1
        for _ in range(40):
            pick = rng.choice(ug, k, replace=False)
            sel = s[s["game_pk"].isin(pick)].groupby("game_pk").sample(1, random_state=int(rng.integers(0, 1 << 30)))
            hits.append(sel["hit"].prod())
            pm.append(sel["side_mid"].prod())
            pa.append(sel["side_ask"].prod())
    if hits:
        R6["ticket_k%d" % k] = dict(dates=nd, all_hit=float(np.mean(hits)), prod_mid=float(np.mean(pm)), prod_ask=float(np.mean(pa)))
        say("  S2 sampled %d-leg tickets on %d dates: all-hit %.3f product of mids %.3f product of asks %.3f" % (k, nd, np.mean(hits), np.mean(pm), np.mean(pa)))
# per-team concentration: how often the same team supplies an S2 leg
tc = s2.groupby("team_id").size().sort_values(ascending=False)
R6["team_share_top5"] = float(tc.head(5).sum() / tc.sum())
say("  S2 legs: top five teams supply %.1f%% of %d pitcher-games; pitchers %d" % (100 * tc.head(5).sum() / tc.sum(), len(s2), s2["pitcher_id"].nunique()))
pc = s2.groupby("pitcher_id").size().sort_values(ascending=False)
R6["pitcher_share_top10"] = float(pc.head(10).sum() / pc.sum())
say("  top ten pitchers supply %.1f%%" % (100 * pc.head(10).sum() / pc.sum()))
RES["6_capacity"] = R6

with open(OUT + "/q02_results.json", "w") as f:
    json.dump(RES, f, indent=1, default=str)
with open(OUT + "/q02_summary.txt", "w") as f:
    f.write("\n".join(LINES) + "\n")
print("written", OUT)

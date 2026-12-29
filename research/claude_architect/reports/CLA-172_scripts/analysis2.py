#!/usr/bin/env python3
"""CLA-172 analysis part 2. Reads only JSONL/JSON/CSV extracts (no database).
Run: python3 analysis2.py [I J K L M P]
I  Dec 26 tracker vs GB-145 snapshot counts          J  ticket survival vs booster count (walk-forward)
K  tail totals by slate size, 5 sports               L  Dabble 16-leg slips: concentration counts
M  Dec 26 fully graded tickets (post-snapshot)       P  EV retention per added booster, by band
"""
import json, sys, math, collections
import numpy as np, pandas as pd
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500); pd.set_option("display.max_columns", 40)
ROOT = "/workspace/master-betting/"
R = ROOT + "research/claude_architect/reports/"; S = R + "CLA-172_scripts/"
SECT = set(sys.argv[1:]) or set("IJKLMP")

def cl_se(df, col, by="d"):
    n = len(df); m = df[col].mean(); g = df.groupby(by)[col].agg(["sum", "count"]); D = len(g)
    if D < 2: return float("nan")
    e = g["sum"] - m * g["count"]; return math.sqrt((e ** 2).sum() * D / (D - 1)) / n

def load_panel():
    df = pd.read_json(S + "panel.jsonl", lines=True, dtype={"g": str})
    df["m"] = (df["a"] + df["b"]) / 2; df["w"] = df["a"] - df["b"]
    df["boost"] = (df["a"] >= 0.80) & (df["a"] <= 0.98) & (df["w"] <= 0.0501) & (df["b"] > 0)
    df["ser"] = df["tk"].str.split("-").str[0]
    return df

if "I" in SECT:
    print("=== I. Dec 26: tracker (last pre-tip quote, model-supported legs only) vs GB-145 snapshot (5:00 PM PT, all quoted sides) ===")
    df = load_panel(); x = df[(df["d"] == "2026-12-26") & df["boost"]].copy()
    x["late"] = x["tip"].str[11:16] > "17:03"
    x["w4"] = x["w"] <= 0.0401
    T = {r["series"]: r for r in json.load(open(ROOT + "research/discovery/gb145_rfq_experiments/series_table.json"))}
    for ser, g in x.groupby("ser"):
        s = T.get(ser, {})
        print(f"  {ser:10s} tracker all: 80+={len(g)} 90+={(g.a>=0.90).sum()} 95+={(g.a>=0.95).sum()} yes/no={(g.sd=='yes').sum()}/{(g.sd=='no').sum()} | tip after 5:03 PM: 80+={g.late.sum()} 90+={(g.late&(g.a>=0.90)).sum()}"
              f" | width<=4c share={g.w4.mean():.3f} | snapshot d80={s.get('d80')} d90={s.get('d90')} d95={s.get('d95')} yes/no={s.get('dyes')}/{s.get('dno')}")
    print("  games by tip (PT):", x.groupby("sp")["tip"].apply(lambda t: sorted(set(v[11:16] for v in t))).to_dict())
    allq = df[(df["d"] == "2026-12-26")]
    print("  all tracker legs Dec 26:", len(allq), "booster:", int(allq["boost"].sum()), "ask>=0.99:", int((allq["a"] >= 0.985).sum()), "wide>5c at ask 80-98:", int(((allq.a >= 0.80) & (allq.a <= 0.98) & (allq.w > 0.0501)).sum()))
    # share of booster sides that are 5c wide (in the count definition, outside the 4c gate)
    b = df[df["boost"]]
    print("  whole panel: booster sides", len(b), "of which width in (4c,5c]:", int((b.w > 0.0401).sum()), f"({(b.w > 0.0401).mean():.3%})")
    print(b.groupby("sp").apply(lambda g: pd.Series(dict(n=len(g), w_le1=(g.w <= 0.0101).mean(), w2=((g.w > 0.0101) & (g.w <= 0.0201)).mean(), w34=((g.w > 0.0201) & (g.w <= 0.0401)).mean(), w5=(g.w > 0.0401).mean()))).round(3).to_string())
    # how much does the price band + width rule remove from the 80c+ universe
    u = df[df["a"] >= 0.80]
    print(u.groupby("sp").apply(lambda g: pd.Series(dict(sides_80plus=len(g), in_def=g.boost.mean(), cut_99=(g.a > 0.98).mean(), cut_wide=((g.a <= 0.98) & (g.w > 0.0501)).mean()))).round(3).to_string())

if "J" in SECT:
    print("\n=== J. tickets: survival vs booster count; walk-forward count-based survival forecast ===")
    T = [json.loads(l) for l in open(R + "CLA-101_scripts/tickets.jsonl")]
    rows = []
    for t in T:
        L = t["legs"]
        if not L or any(x.get("o") not in ("hit", "miss") for x in L) or any(x.get("a") is None for x in L): continue
        a = np.clip(np.array([x["a"] for x in L], float), 0.01, 0.999); miss = np.array([x["o"] == "miss" for x in L])
        p0 = a.prod(); p1 = p0 * ((1 - a) / a).sum()
        prot = sum(1 for x in L if "PROT" in (x.get("ser") or ""))
        rows.append(dict(ld=t["ld"], n=len(L), a=a, miss=int(miss.sum()), p0=p0, p01=p0 + p1, exp=float((1 - a).sum()), won=bool(t.get("won")),
                         stake=t.get("stake") or 0.0, pnl=t.get("pnl") or 0.0, contracts=t.get("contracts") or 0.0, prot=prot, games=len(set(x.get("g") for x in L))))
    G = pd.DataFrame(rows); G["clean"] = (G.miss == 0).astype(float); G["le1"] = (G.miss <= 1).astype(float)
    G["nbk"] = pd.cut(G["n"], [0, 8, 12, 16, 20, 30, 45, 500], labels=["<=8", "9-12", "13-16", "17-20", "21-30", "31-45", "46+"])
    o = G.groupby("nbk", observed=True).agg(tickets=("n", "count"), slates=("ld", "nunique"), legs=("n", "mean"), exp_miss=("exp", "mean"), miss=("miss", "mean"),
                                           clean=("clean", "mean"), pred_clean=("p0", "mean"), le1=("le1", "mean"), pred_le1=("p01", "mean"), won=("won", "mean"),
                                           stake=("stake", "sum"), pnl=("pnl", "sum"))
    o["roi"] = o["pnl"] / o["stake"]; print(o.round(3).to_string())
    print("  all: tickets", len(G), "clean", G.clean.sum(), "pred", round(G.p0.sum(), 1), "| le1", G.le1.sum(), "pred", round(G.p01.sum(), 1), "| won", int(G.won.sum()), "| stake $", round(G.stake.sum(), 2), "pnl $", round(G.pnl.sum(), 2))
    # walk-forward: scale each leg's miss prob by prior-slate ratio (realised misses / ask-implied misses)
    dates = sorted(G["ld"].unique()); out = []
    for i, d in enumerate(dates):
        if i < 6: continue
        tr = G[G["ld"] < d]; ratio = tr["miss"].sum() / tr["exp"].sum()
        for _, r in G[G["ld"] == d].iterrows():
            a2 = np.clip(1 - (1 - r["a"]) * ratio, 0.01, 0.999); q0 = a2.prod(); q01 = q0 * (1 + ((1 - a2) / a2).sum())
            out.append(dict(d=d, n=r["n"], nbk=r["nbk"], clean=r["clean"], le1=r["le1"], p0=r["p0"], p01=r["p01"], q0=q0, q01=q01, ratio=ratio))
    W = pd.DataFrame(out)
    for ev, pa, pw in [("clean", "p0", "q0"), ("le1", "p01", "q01")]:
        W["ba"] = (W[pa] - W[ev]) ** 2; W["bw"] = (W[pw] - W[ev]) ** 2; W["db"] = W["bw"] - W["ba"]
        print(f"  WF {ev}: tickets={len(W)} slates={W.d.nunique()} realised={W[ev].mean():.4f} ask-PB={W[pa].mean():.4f} wf-PB={W[pw].mean():.4f} brier ask={W['ba'].mean():.5f} wf={W['bw'].mean():.5f} diff={W['db'].mean():+.5f} (se {cl_se(W,'db'):.5f})")
        print(W.groupby("nbk", observed=True).agg(tickets=("n", "count"), realised=(ev, "mean"), ask_pred=(pa, "mean"), wf_pred=(pw, "mean")).round(4).to_string())
    G.drop(columns=["a"]).to_csv(S + "J_tickets_survival.csv", index=False)

def tail_test(df, name, ycol, warm, buckets, labels):
    """df: one row per game with d (date str) and ycol (1 = booster hit). Walk-forward: pooled prior rate vs prior rate of the same slate-size bucket."""
    df = df.sort_values("d").reset_index(drop=True); df["k"] = df.groupby("d")[ycol].transform("count")
    df["sz"] = pd.cut(df["k"], buckets, labels=labels)
    dates = sorted(df["d"].unique()); out = []
    cs = df.groupby("d")[ycol].agg(["sum", "count"]).cumsum().shift(1)
    bsum = {}
    for lab in labels:
        t = df[df["sz"] == lab].groupby("d")[ycol].agg(["sum", "count"]).reindex(dates).fillna(0).cumsum().shift(1)
        bsum[lab] = t
    df["p_pool"] = df["d"].map(cs["sum"] / cs["count"]); df["n_prior"] = df["d"].map(cs["count"])
    K = 200.0
    pb = []
    for d, lab, pp in zip(df["d"], df["sz"], df["p_pool"]):
        t = bsum[lab].loc[d]
        pb.append((t["sum"] + K * pp) / (t["count"] + K) if pp == pp else np.nan)
    df["p_bkt"] = pb
    te = df[df["n_prior"] >= warm].copy()
    te["b_pool"] = (te["p_pool"] - te[ycol]) ** 2; te["b_bkt"] = (te["p_bkt"] - te[ycol]) ** 2; te["db"] = te["b_bkt"] - te["b_pool"]; te["r"] = te[ycol] - te["p_pool"]
    sl = te.groupby("d").agg(k=(ycol, "count"), hit=(ycol, "sum"), p=("p_pool", "mean")); sl["miss"] = sl["k"] - sl["hit"]
    disp = ((sl["miss"] - sl["k"] * (1 - sl["p"])) ** 2).sum() / (sl["k"] * sl["p"] * (1 - sl["p"])).sum()
    print(f"  {name}: OOS games={len(te)} slates={len(sl)} hit={te[ycol].mean():.4f} wf_pool={te['p_pool'].mean():.4f} res={te['r'].mean():+.4f} (se {cl_se(te,'r'):.4f}) dispersion={disp:.2f} | bucket-rate Brier diff={te['db'].mean():+.6f} (se {cl_se(te,'db'):.6f})")
    t = []
    for lab, x in te.groupby("sz", observed=True):
        s2 = sl.loc[sorted(set(x["d"]))]
        t.append(dict(slate_size=lab, slates=len(s2), games=len(x), hit=x[ycol].mean(), pred=x["p_pool"].mean(), res=x["r"].mean(), se=cl_se(x, "r"),
                      all_hit=(s2["miss"] == 0).mean(), pred_all_hit=(s2["p"] ** s2["k"]).mean()))
    print(pd.DataFrame(t).round(4).to_string(index=False))

if "K" in SECT:
    print("\n=== K. tail-total boosters: one unit per game. Slate size (count of available units) vs hit rate, walk-forward ===")
    gh = pd.read_json(R + "CLA-084_scripts/g_hist.jsonl", lines=True); g6 = pd.read_json(R + "CLA-084_scripts/g_2026.jsonl", lines=True)
    print("  NHL hist rows", len(gh), "by season", gh.groupby("s").size().to_dict(), "| 2026 rows", len(g6), "fin!=tot:", int((g6["fin"] != g6["tot"]).sum()) if "fin" in g6 else "n/a")
    g6["tot"] = g6["fin"] if "fin" in g6 else g6["tot"]
    nh = pd.concat([gh[["d", "s", "tot"]], g6[["d", "s", "tot"]]]); nh = nh[nh["tot"].notna()].copy(); nh["d"] = nh["d"].astype(str)
    print("  NHL games", len(nh), nh["d"].min(), nh["d"].max(), "rate tot>=10 by season:", nh.assign(o=(nh.tot >= 10)).groupby("s")["o"].mean().round(4).to_dict())
    for rung, lab in [(10, "NHL NO Over 9.5"), (11, "NHL NO Over 10.5")]:
        nh["y"] = (nh["tot"] < rung).astype(float); tail_test(nh, lab, "y", 600, [0, 4, 8, 20], ["1-4", "5-8", "9+"])
    nh["y"] = (nh["tot"] >= 3).astype(float); tail_test(nh, "NHL YES Over 2.5", "y", 600, [0, 4, 8, 20], ["1-4", "5-8", "9+"])
    # same test inside 2026-27 only
    n26 = nh[nh["s"] == 2026].copy(); n26["y"] = (n26["tot"] < 10).astype(float); tail_test(n26, "NHL NO Over 9.5 (2026-27 only)", "y", 120, [0, 4, 8, 20], ["1-4", "5-8", "9+"])
    nf = pd.read_json(R + "CLA-073_scripts/nfl.jsonl", lines=True); nf = nf[nf["tl"].notna() & nf["as"].notna() & (nf["s"] >= 2010)].copy(); nf["d"] = nf["d"].astype(str); nf["tot"] = nf["as"] + nf["hs"]
    for m in [12, 19, 24]:
        nf["y"] = (nf["tot"] < nf["tl"] + m).astype(float); tail_test(nf, f"NFL NO Over close+{m} (2010+)", "y", 500, [0, 2, 9, 20], ["1-2", "3-9", "10+"])
    cb = pd.read_json(R + "CLA-044_scripts/analysis_2027.jsonl", lines=True); cb = cb[(cb["lined"] == True) & cb["ou"].notna() & cb["tot"].notna()].copy(); cb["d"] = cb["day"].astype(str).str[:10]
    for m in [20.5, 25.5]:
        cb["y"] = (cb["tot"] < cb["ou"] + m).astype(float); tail_test(cb, f"NCAAB NO Over close+{m} (2026-27)", "y", 300, [0, 20, 50, 400], ["1-20", "21-50", "51+"])
    ml = pd.read_json(R + "CLA-046_scripts/sbr_clean.jsonl", lines=True, dtype={"d": str, "s": str}); ml = ml[ml["tl"].notna() & ml["t"].notna()].copy(); ml["d"] = ml["d"].astype(str).str[:10]
    for m in [5.5, 7.5]:
        ml["y"] = (ml["t"] < ml["tl"] + m).astype(float); tail_test(ml, f"MLB NO Over close+{m} ({ml['s'].min()}-{ml['s'].max()})", "y", 1000, [0, 8, 13, 40], ["1-8", "9-13", "14+"])
    nb = pd.read_json(R + "CLA-073_scripts/nba27.jsonl", lines=True); nb = nb[nb["ou"].notna() & (nb["st"] == "STATUS_FINAL")].copy()
    nb["tot"] = nb["c"].apply(lambda c: c[0]["sc"] + c[1]["sc"]); nb["d"] = (pd.to_datetime(nb["d"], utc=True) - pd.Timedelta(hours=8)).dt.strftime("%Y-%m-%d")
    for m in [20.5, 25.5]:
        nb["y"] = (nb["tot"] < nb["ou"] + m).astype(float); tail_test(nb, f"NBA NO Over close+{m} (2026-27)", "y", 100, [0, 4, 8, 20], ["1-4", "5-8", "9+"])

if "L" in SECT:
    print("\n=== L. Dabble 16-leg slips (CLA-111 wf_slips.jsonl): concentration counts vs hits ===")
    SL = [json.loads(l) for l in open(R + "CLA-111_scripts/wf_slips.jsonl")]
    rows = []; legrows = []
    for s in SL:
        L = s.get("legs") or []
        if s.get("nf") != 16 or len(L) != 16 or any(x.get("y") is None for x in L): continue
        ev = collections.Counter(x.get("ev") for x in L); pl = collections.Counter(x.get("player") for x in L)
        hits = sum(x["y"] for x in L); ps = [x.get("p") for x in L]
        rows.append(dict(slip=s["slip"], d=s["date"], games=len(ev), players=len(pl), maxpg=max(ev.values()), maxpp=max(pl.values()), hits=hits,
                         exp=sum(p for p in ps if p is not None) if all(p is not None for p in ps) else np.nan))
        for x in L: legrows.append(dict(d=s["date"], slip=s["slip"], y=x["y"], p=x.get("p"), same_game=ev[x.get("ev")], same_player=pl[x.get("player")], lg=x.get("lg")))
    D = pd.DataFrame(rows); print("  graded 16-leg slips", len(D), "dates", D["d"].nunique(), "mean hits", round(D.hits.mean(), 2), "mean expected (engine p)", round(D.exp.mean(), 2), "max hits", D.hits.max(), "slips 16/16:", int((D.hits == 16).sum()), "15+:", int((D.hits >= 15).sum()), "14+:", int((D.hits >= 14).sum()))
    D["gb"] = pd.cut(D["games"], [0, 4, 7, 20], labels=["<=4 games", "5-7", "8+"])
    print(D.groupby("gb", observed=True).agg(slips=("hits", "count"), dates=("d", "nunique"), games=("games", "mean"), players=("players", "mean"), maxpg=("maxpg", "mean"), hits=("hits", "mean"), exp=("exp", "mean"), hit_sd=("hits", "std"), p14=("hits", lambda h: (h >= 14).mean())).round(3).to_string())
    print("  slips with a repeated player:", int((D.maxpp > 1).sum()))
    Lg = pd.DataFrame(legrows); Lg["r"] = Lg["y"] - Lg["p"]; Lg["sg"] = pd.cut(Lg["same_game"], [0, 1, 3, 6, 16], labels=["1", "2-3", "4-6", "7+"])
    print(Lg.groupby("sg", observed=True).apply(lambda x: pd.Series(dict(leg_slots=len(x), hit=x.y.mean(), p=x.p.mean(), res=x.r.mean(), se=cl_se(x, "r")))).round(4).to_string())

if "M" in SECT:
    print("\n=== M. Dec 26 fully graded tickets placed around/after the GB-145 snapshot ===")
    rows = []
    with open(ROOT + "data/real_kalshi_combos.jsonl") as f:
        for i, line in enumerate(f):
            try: r = json.loads(line)
            except Exception: continue
            rows.append(r)
    fills = {}; grades = {}
    for r in rows:
        if str(r.get("slate_date")) != "2026-12-26": continue
        if r.get("event") == "combo_fill" and r.get("legs"): fills[r.get("ticker")] = r
        if r.get("graded_complete") is True: grades[r.get("ticker")] = r
    tot = dict(n=0, miss=0, exp=0.0, stake=0.0, pnl=0.0)
    for tk, g in grades.items():
        f = fills.get(tk)
        if not f: print("  no fill row for", g.get("tag")); continue
        L = f["legs"]; asks = [x.get("side_ask") for x in L]; nm = g.get("n_missed") if g.get("n_missed") is not None else g.get("n_missed_final")
        nb = sum(1 for a in asks if a is not None and 0.80 <= a <= 0.98); n99 = sum(1 for a in asks if a is not None and a > 0.98); nlo = sum(1 for a in asks if a is not None and a < 0.80)
        wide = sum(1 for x in L if (x.get("spread") or 0) > 0.0501); prot = sum(1 for x in L if "PROT" in str(x.get("market_ticker") or x.get("ticker") or ""))
        exp = sum(1 - a for a in asks if a is not None)
        print(f"  {g.get('tag'):20s} placed {str(f.get('ts_pt'))[:16]} legs={len(L)} booster-band={nb} >98c={n99} <80c={nlo} wide>5c={wide} PROT={prot} games={len(set(x.get('game_key') for x in L))} exp_miss@ask={exp:.2f} miss={nm} stake=${f.get('stake')} pnl=${g.get('pnl')} posted={f.get('posted_mult')} fill={f.get('fill_multiple')}")
        tot["n"] += len(L); tot["miss"] += nm or 0; tot["exp"] += exp; tot["stake"] += f.get("stake") or 0; tot["pnl"] += g.get("pnl") or 0
    print("  total:", {k: round(v, 2) for k, v in tot.items()})
    # how many Dec 26 tickets exist and how many are complete
    alltk = set(r.get("ticker") for r in rows if str(r.get("slate_date")) == "2026-12-26" and r.get("event") == "combo_fill")
    print("  Dec 26 combo_fill tickets:", len(alltk), "fully graded:", len(grades))

if "P" in SECT:
    print("\n=== P. payout retention per added booster (hit/ask) and stack survival, tracker booster set ===")
    df = load_panel(); g = df[df["boost"] & df["y"].notna()].copy()
    g["band"] = pd.cut(g["a"], [0.795, 0.845, 0.895, 0.945, 0.985], labels=["80-84", "85-89", "90-94", "95-98"])
    g["grp"] = np.where(g["sp"] == "ncaab", "ncaab", "nba+nhl")
    for (grp, band), x in g.groupby(["grp", "band"], observed=True):
        h = x["y"].mean(); a = x["a"].mean(); m = x["m"].mean(); r = h / a
        s = " ".join(f"N={N}: P(all)={h**N:.3f} posted={a**-N:.2f}x keep={r**N:.3f}" for N in [4, 8, 16, 30])
        print(f"  {grp:8s} {band}: n={len(x):5d} hit={h:.4f} ask={a:.4f} mid={m:.4f} per-leg posted lift={1/a-1:+.3f} retention={r:.4f} | {s}")
    print("  legs needed for a posted multiple (independent legs at band mean ask) and survival at realised hit rate (NBA+NHL):")
    for band, x in g[g["grp"] == "nba+nhl"].groupby("band", observed=True):
        h = x["y"].mean(); a = x["a"].mean()
        print("   ", band, " ".join(f"{M}x: N={math.log(M)/math.log(1/a):.1f} P(all)={h**(math.log(M)/math.log(1/a)):.4f} P(<=1 miss)~{(h**(math.log(M)/math.log(1/a)))*(1+(math.log(M)/math.log(1/a))*(1-h)/h):.4f}" for M in [2, 5, 10, 50, 100, 250]))

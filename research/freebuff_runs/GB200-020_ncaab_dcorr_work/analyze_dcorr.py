#!/usr/bin/env python3
"""GB200-020 NCAAB D_correlation: same-game combo correlation vs independence.
Read-only analysis of derived extracts. No DB access. Writes compact JSON + JSONL ledger."""
import json, math, os, itertools
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

BASE = "/workspace/master-betting"
INP = os.path.join(BASE, "research/gb200_zero_miss/inputs")
OUT = os.path.join(BASE, "research/freebuff_runs/GB200-020_ncaab_dcorr_work")
os.makedirs(OUT, exist_ok=True)
RNG = np.random.default_rng(20261230)

def norm_sf(z):
    return 0.5 * math.erfc(z / math.sqrt(2.0))

def norm_p_two(z):
    return 2.0 * norm_sf(abs(z))

def cluster_mean_test(d, clusters):
    d = np.asarray(d, dtype=float)
    n = len(d)
    if n == 0:
        return dict(n=0, mean=None, se=None, z=None, p=None, n_clusters=0)
    mean = float(d.mean())
    df = pd.DataFrame({"d": d, "c": np.asarray(clusters)})
    g = df.groupby("c")["d"].agg(["sum", "count"])
    G = len(g)
    if G < 2:
        return dict(n=n, mean=mean, se=None, z=None, p=None, n_clusters=G)
    resid = g["sum"] - g["count"] * mean
    var = float((resid ** 2).sum()) / (n ** 2) * (G / (G - 1.0))
    se = math.sqrt(max(var, 0.0))
    z = mean / se if se > 0 else float("nan")
    p = norm_p_two(z) if se > 0 else None
    return dict(n=n, mean=mean, se=se, z=z, p=p, n_clusters=G)

def pct(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(100.0 * float(x), 4)

def sig4(x):
    return None if x is None else round(float(x), 5)

def get_p(v):
    for k in ("disc_p", "p", "p_vs_price"):
        if v.get(k) is not None:
            return float(v[k])
    return None

def pair_stats(df, price_col, label, fam, folds_col="season"):
    if len(df) == 0:
        return None
    test_price = cluster_mean_test(df["both"].values - df[price_col].values, df["cluster"].values)
    test_emp = cluster_mean_test(df["both"].values - df["emp_prod"].values, df["cluster"].values)
    h1 = float(df.hit1.mean())
    h2 = float(df.hit2.mean())
    both = float(df.both.mean())
    denom = math.sqrt(max(h1*(1-h1)*h2*(1-h2), 1e-12))
    phi = (both - h1*h2) / denom
    cond_1_given_2 = float((df.hit1 * df.hit2).sum() / max(df.hit2.sum(), 1))
    fold_signs = []
    valid_folds = 0
    for fv, fd in df.groupby(folds_col):
        if len(fd) < 20:
            continue
        valid_folds += 1
        fold_signs.append(float((fd["both"] - fd[price_col]).mean()))
    k = sum(1 for x in fold_signs if test_price["mean"] is not None and np.sign(x) == np.sign(test_price["mean"]))
    return {
        "kind": "pair", "family": fam, "label": label, "price_basis": price_col,
        "n": int(len(df)), "n_clusters": int(test_price["n_clusters"]),
        "both_hit": sig4(both), "price_product": sig4(df[price_col].mean()),
        "emp_product": sig4(df.emp_prod.mean()),
        "h1": sig4(h1), "h2": sig4(h2),
        "edge_vs_price_pp": pct(test_price["mean"]), "p_vs_price": sig4(test_price["p"]),
        "z_vs_price": sig4(test_price["z"]),
        "edge_vs_emp_pp": pct(test_emp["mean"]), "p_vs_emp": sig4(test_emp["p"]),
        "phi": sig4(phi), "p_i_hit_given_j_hit": sig4(cond_1_given_2),
        "valid_folds": valid_folds, "same_sign_folds": int(k),
        "fold_edges_pp": [pct(x) for x in fold_signs],
    }

# ---------------------------------------------------------------- historical
def historical_pairs():
    cols = ["sport","season","date","gid","market","side","line","alt_dist","ask","fair","hit","price_source"]
    d = pq.read_table(os.path.join(INP, "fs_parlay_legs.parquet"), columns=cols).to_pandas()
    c = d[d.sport == "NCAAB"].copy()
    assert (c.price_source == "book_game_contract").all(), "unexpected price_source"
    assert c.alt_dist.eq(0).all()
    c = c.reset_index(drop=True)
    q = c.groupby(["season","market","side"])["hit"].mean().to_dict()
    recs = []
    for gid, idx in c.groupby("gid").groups.items():
        idx = list(idx)
        for a, b in itertools.combinations(idx, 2):
            ra, rb = c.loc[a], c.loc[b]
            recs.append((ra.season, gid, ra.date,
                         ra.market, ra.side, int(ra.hit), float(ra.ask), float(ra.fair),
                         rb.market, rb.side, int(rb.hit), float(rb.ask), float(rb.fair),
                         gid))
    p = pd.DataFrame(recs, columns=["season","gid","date","mkt1","side1","hit1","ask1","fair1",
                                    "mkt2","side2","hit2","ask2","fair2","cluster"])
    p["both"] = p.hit1 * p.hit2
    p["ask_prod"] = p.ask1 * p.ask2
    p["fair_prod"] = p.fair1 * p.fair2
    p["emp_prod"] = [q[(s,m1,s1)] * q[(s,m2,s2)] for s,m1,s1,m2,s2 in
                     zip(p.season, p.mkt1, p.side1, p.mkt2, p.side2)]
    p["diff_market"] = p.mkt1 != p.mkt2
    p["same_side"] = p.side1 == p.side2
    p["band_both"] = p.ask1.between(0.80, 0.95) & p.ask2.between(0.80, 0.95)
    p["combo"] = ["+".join(sorted([x, y])) for x, y in zip(p.mkt1, p.mkt2)]
    # cross-game random baseline
    n = len(c)
    a = RNG.integers(0, n, 100000); b = RNG.integers(0, n, 100000)
    diff = c.gid.values[a] != c.gid.values[b]
    a, b = a[diff], b[diff]
    ca = c.iloc[a].reset_index(drop=True); cb = c.iloc[b].reset_index(drop=True)
    cross = pd.DataFrame({
        "season": ca.season, "gid": ca.gid, "date": ca.date,
        "mkt1": ca.market, "side1": ca.side, "hit1": ca.hit, "ask1": ca.ask, "fair1": ca.fair,
        "mkt2": cb.market, "side2": cb.side, "hit2": cb.hit, "ask2": cb.ask, "fair2": cb.fair,
        "cluster": ca.gid.values})
    cross["both"] = cross.hit1 * cross.hit2
    cross["ask_prod"] = cross.ask1 * cross.ask2
    cross["fair_prod"] = cross.fair1 * cross.fair2
    cross["emp_prod"] = [q[(s,m1,s1)] * q[(s,m2,s2)] for s,m1,s1,m2,s2 in
                         zip(cross.season, cross.mkt1, cross.side1, cross.mkt2, cross.side2)]
    cross["band_both"] = cross.ask1.between(0.80, 0.95) & cross.ask2.between(0.80, 0.95)
    return c, p, cross

# ---------------------------------------------------------------- real Kalshi tickets
def real_data():
    d = pq.read_table(os.path.join(INP, "real_distinct_legs.parquet")).to_pandas()
    c = d[d.sport == "cbb"].copy().reset_index(drop=True)
    tot = d.groupby("ticket").size()
    cbbn = c.groupby("ticket").size()
    allcbb = {t: (tot.get(t, 0) == cbbn.get(t, 0)) for t in cbbn.index}
    c["all_cbb_ticket"] = c.ticket.map(allcbb)
    g = c.groupby(["ticket","game_key"])["hit"].transform("size")
    c["n_samegame_in_ticket"] = g
    c["has_samegame_partner"] = g >= 2
    g2 = c.groupby(["ticket","game_key","mtype2"])["hit"].transform("size")
    c["has_samemarket_partner"] = g2 >= 2
    return c

def build_real_pairs(c, mask, q_marg):
    sub = c[mask].reset_index(drop=True)
    recs = []
    for ticket, gidx in sub.groupby("ticket").groups.items():
        idx = list(gidx)
        for a, b in itertools.combinations(idx, 2):
            ra, rb = sub.loc[a], sub.loc[b]
            recs.append((ra.placed_date, ticket, ra.game_key, rb.game_key,
                         ra.mtype2, rb.mtype2, ra.side, rb.side,
                         int(ra.hit), int(rb.hit), float(ra.price), float(rb.price)))
    if not recs:
        return pd.DataFrame()
    p = pd.DataFrame(recs, columns=["placed_date","ticket","game1","game2","mtype1","mtype2",
                                    "side1","side2","hit1","hit2","price1","price2"])
    p["same_game"] = p.game1 == p.game2
    p["same_market"] = p.mtype1 == p.mtype2
    p["same_side"] = p.side1 == p.side2
    p["both"] = p.hit1 * p.hit2
    p["price_prod"] = p.price1 * p.price2
    p["band_both"] = p.price1.between(0.80,0.95) & p.price2.between(0.80,0.95)
    p["emp_prod"] = [q_marg.get((a, sa), np.nan) * q_marg.get((b, sb), np.nan)
                     for a, sa, b, sb in zip(p.mtype1, p.side1, p.mtype2, p.side2)]
    p["cluster"] = p.game1.where(p.same_game, p.placed_date)
    return p

def assign_real_folds(df, date_col="placed_date"):
    dates = sorted(df[date_col].dropna().unique())
    chunks = np.array_split(np.array(dates), 3)
    mp = {}
    for i, ch in enumerate(chunks, 1):
        for dt in ch:
            mp[dt] = f"F{i}"
    return df[date_col].map(mp)

def ticket_subsets(c, mask, label_prefix):
    sub = c[mask].reset_index(drop=True)
    stats = []
    for name, sel in [
        ("all tickets >=2 NCAAB legs", sub.groupby("ticket").size() >= 2),
        ("all-NCAAB tickets >=2 legs", (sub.groupby("ticket").size() >= 2) & sub.groupby("ticket")["all_cbb_ticket"].first()),
    ]:
        tickets = sel[sel].index.tolist()
        if len(tickets) == 0:
            continue
        rows = []
        for t in tickets:
            x = sub[sub.ticket == t]
            rows.append((t, x.placed_date.iloc[0], int((x.hit == 1).all()), float(np.prod(x.price.values)), len(x)))
        df = pd.DataFrame(rows, columns=["ticket","date","win","exp","nlegs"])
        df["resid"] = df.win - df.exp
        test = cluster_mean_test(df.resid.values, df.date.values)
        stats.append({"kind":"ticket_subset","family":"real","label":f"{label_prefix} {name}",
              "n": int(len(df)), "n_clusters": int(test["n_clusters"]),
              "observed_winners": int(df.win.sum()), "expected_winners": sig4(df.exp.sum()),
              "obs_exp_ratio": sig4(df.win.sum()/df.exp.sum()) if df.exp.sum()>0 else None,
              "mean_resid_pp": pct(test["mean"]), "p": sig4(test["p"]),
              "mean_legs": sig4(df.nlegs.mean()), "fold": "n/a", "verdict": "INCONCLUSIVE", "verdict_note": "descriptive all-hit independence check; n small / no holdout rule"})
    cl = sub.groupby(["ticket","game_key"]).filter(lambda x: len(x) >= 2)
    rows = []
    for (t, g), x in cl.groupby(["ticket","game_key"]):
        rows.append((t, g, x.placed_date.iloc[0], int((x.hit==1).all()), float(np.prod(x.price.values)), len(x)))
    if rows:
        df = pd.DataFrame(rows, columns=["ticket","game","date","win","exp","nlegs"])
        df["resid"] = df.win - df.exp
        test = cluster_mean_test(df.resid.values, df.date.values)
        stats.append({"kind":"samegame_cluster","family":"real","label":f"{label_prefix} same-game NCAAB cluster >=2 legs all-hit",
              "n": int(len(df)), "n_clusters": int(test["n_clusters"]),
              "observed_winners": int(df.win.sum()), "expected_winners": sig4(df.exp.sum()),
              "obs_exp_ratio": sig4(df.win.sum()/df.exp.sum()) if df.exp.sum()>0 else None,
              "mean_resid_pp": pct(test["mean"]), "p": sig4(test["p"]),
              "mean_legs": sig4(df.nlegs.mean()), "fold": "n/a", "verdict": "INCONCLUSIVE", "verdict_note": "descriptive all-hit independence check; n small / no holdout rule"})
    return stats

# ---------------------------------------------------------------- broad Kalshi 85-95
def kalshi_analysis():
    d = pd.read_csv(os.path.join(INP, "kalshi_legs_85_95.csv.gz"))
    c = d[d.sport == "NCAAB"].copy().drop_duplicates(subset=["kalshi_ticker","side"]).reset_index(drop=True)
    dates = sorted(c.date.unique())
    chunks = np.array_split(np.array(dates), 4)
    fmap = {}
    for i, ch in enumerate(chunks, 1):
        for dt in ch:
            fmap[dt] = f"F{i}"
    c["fold"] = c.date.map(fmap)
    c["season"] = np.where(c.date >= "2026-07-01", "2026-27", "2025-26")
    leg_stats = []
    for name, sel in [
        ("all NCAAB 85-95 legs", pd.Series(True, index=c.index)),
        ("stat_family=Total", c.stat_family == "Total"),
        ("stat_family=Spread", c.stat_family == "Spread"),
        ("stat_family=ML", c.stat_family == "ML"),
    ]:
        x = c[sel].reset_index(drop=True)
        test = cluster_mean_test(x.outcome_hit.values - x.ask.values, x.game.values)
        fsigns = []
        for fv, fd in x.groupby("season"):
            if len(fd) < 20: continue
            fsigns.append(float((fd.outcome_hit - fd.ask).mean()))
        leg_stats.append({"kind":"leg","family":"kalshi","label":name,"n":int(len(x)),
              "n_clusters":int(test["n_clusters"]),"hit":sig4(x.outcome_hit.mean()),
              "price_ask":sig4(x.ask.mean()),"edge_pp":pct(test["mean"]),
              "p":sig4(test["p"]),"z":sig4(test["z"]),
              "valid_folds":len(fsigns),
              "same_sign_folds":int(sum(1 for s in fsigns if test["mean"] is not None and np.sign(s)==np.sign(test["mean"]))),
              "fold_edges_pp":[pct(s) for s in fsigns]})
    recs = []
    for game, idx in c.groupby("game").groups.items():
        idx = list(idx)
        if len(idx) < 2: continue
        for a, b in itertools.combinations(idx, 2):
            ra, rb = c.loc[a], c.loc[b]
            recs.append((game, ra.date, ra.fold, ra.season, ra.stat_family, rb.stat_family,
                         ra.kalshi_ticker, rb.kalshi_ticker, ra.side, rb.side,
                         int(ra.outcome_hit), int(rb.outcome_hit), float(ra.ask), float(rb.ask)))
    p = pd.DataFrame(recs, columns=["game","date","fold","season","fam1","fam2","t1","t2",
                                    "side1","side2","hit1","hit2","ask1","ask2"])
    p["both"] = p.hit1 * p.hit2
    p["price_prod"] = p.ask1 * p.ask2
    p["cluster"] = p.game
    p["diff_market"] = p.fam1 != p.fam2
    p["same_side"] = p.side1 == p.side2
    p["same_contract_opp"] = (p.t1 == p.t2) & (p.side1 != p.side2)
    p["same_market_multiline"] = (~p.diff_market) & (~p.same_contract_opp)
    p["combo"] = ["+".join(sorted([x, y])) for x, y in zip(p.fam1, p.fam2)]
    q = c.groupby(["season","stat_family","side"])["outcome_hit"].mean().to_dict()
    p["emp_prod"] = [q[(s, f1, s1)] * q[(s, f2, s2)] for s, f1, s1, f2, s2 in
                     zip(p.season, p.fam1, p.side1, p.fam2, p.side2)]
    pair_variants = []
    defs = [
        ("same-game different-market pair (all)", p.diff_market),
        ("same-game Total+Spread pair (all)", p.combo == "Spread+Total"),
        ("same-game ML+Total pair (all)", p.combo == "ML+Total"),
        ("same-game ML+Spread pair (all)", p.combo == "ML+Spread"),
        ("same-game same-market multi-line pair (all)", p.same_market_multiline),
        ("same-game same-market Total+Total same-side", (p.combo == "Total+Total") & p.same_side),
        ("same-game same-market Total+Total opposite-side", (p.combo == "Total+Total") & ~p.same_side),
        ("same-game same-market Spread+Spread same-side", (p.combo == "Spread+Spread") & p.same_side),
        ("same-game same-market Spread+Spread opposite-side", (p.combo == "Spread+Spread") & ~p.same_side),
        ("same-game all pairs (descriptive)", pd.Series(True, index=p.index)),
        ("same-contract opposite-side pair (structural negative control)", p.same_contract_opp),
    ]
    for name, sel in defs:
        st = pair_stats(p[sel].reset_index(drop=True), "price_prod", name, "kalshi", folds_col="season")
        if st:
            pair_variants.append(st)
    return c, leg_stats, pair_variants, p

# ---------------------------------------------------------------- main
def main():
    res = {}
    ledger = []
    hist_legs, hist_pairs, hist_cross = historical_pairs()
    res["historical_meta"] = {
        "n_legs": int(len(hist_legs)), "n_games": int(hist_legs.gid.nunique()),
        "player_legs": 0,
        "seasons": sorted(hist_legs.season.unique().tolist()),
        "price_sources": hist_legs.price_source.value_counts().to_dict(),
        "markets": hist_legs.market.value_counts().to_dict(),
    }
    hist_vars = []
    def add_hist(label, df, price_col="fair_prod"):
        st = pair_stats(df, price_col, label, "hist", folds_col="season")
        if st: hist_vars.append(st)
    ms = hist_pairs.combo == "moneyline+spread"
    st = hist_pairs.combo == "spread+total"
    mt = hist_pairs.combo == "moneyline+total"
    add_hist("same-game ML+Spread same-side pair", hist_pairs[ms & hist_pairs.same_side])
    add_hist("same-game ML+Spread opposite-side pair", hist_pairs[ms & ~hist_pairs.same_side])
    add_hist("same-game Spread+Total same-side pair", hist_pairs[st & hist_pairs.same_side])
    add_hist("same-game Spread+Total opposite-side pair", hist_pairs[st & ~hist_pairs.same_side])
    add_hist("same-game ML+Total same-side pair", hist_pairs[mt & hist_pairs.same_side])
    add_hist("same-game ML+Total opposite-side pair", hist_pairs[mt & ~hist_pairs.same_side])
    add_hist("same-game same-market opposite-side pair (structural negative control)", hist_pairs[~hist_pairs.diff_market])
    add_hist("cross-game pair baseline (all prices, sampled)", hist_cross)
    add_hist("cross-game pair baseline (both ask 80-95c, sampled)", hist_cross[hist_cross.band_both])
    res["historical_variants"] = hist_vars
    ledger.extend(hist_vars)

    # real tickets
    c = real_data()
    disc_mask = c.is_holdout == 0
    hold_mask = c.is_holdout == 1
    res["real_meta"] = {
        "n_legs_total": int(len(c)), "n_tickets": int(c.ticket.nunique()),
        "n_games": int(c.game_key.nunique()),
        "disc_n_legs": int(disc_mask.sum()), "disc_n_tickets": int(c[disc_mask].ticket.nunique()),
        "disc_dates": sorted(c[disc_mask].placed_date.unique().tolist()),
        "hold_n_legs": int(hold_mask.sum()), "hold_n_tickets": int(c[hold_mask].ticket.nunique()),
        "hold_dates": sorted(c[hold_mask].placed_date.unique().tolist()),
        "hold_n_games": int(c[hold_mask].game_key.nunique()),
        "hold_max_legs_per_ticket_game": int(c[hold_mask].groupby(["ticket","game_key"]).size().max()) if hold_mask.sum() else 0,
        "all_cbb_tickets": int(c[c.all_cbb_ticket].ticket.nunique()),
        "same_player_available": False,
        "note": "NCAAB extracts have game-level markets only; player field is a leg description, not a player name.",
    }
    disc = c[disc_mask].reset_index(drop=True)
    hold = c[hold_mask].reset_index(drop=True)
    disc["fold"] = assign_real_folds(disc)
    hold["fold"] = "H"
    inband = lambda x: x.price.between(0.80, 0.95)
    leg_defs = [
        ("leg price 80-95c (all NCAAB legs)", lambda x: inband(x)),
        ("leg price 80-85c", lambda x: (x.price >= 0.80) & (x.price < 0.85)),
        ("leg price 85-90c", lambda x: (x.price >= 0.85) & (x.price < 0.90)),
        ("leg price 90-95c", lambda x: (x.price >= 0.90) & (x.price <= 0.95)),
        ("mtype2=total (80-95c)", lambda x: inband(x) & (x.mtype2 == "total")),
        ("mtype2=spread (80-95c)", lambda x: inband(x) & (x.mtype2 == "spread")),
        ("mtype2=alt_spread (80-95c)", lambda x: inband(x) & (x.mtype2 == "alt_spread")),
        ("mtype2=moneyline (80-95c)", lambda x: inband(x) & (x.mtype2 == "moneyline")),
        ("live=True (80-95c)", lambda x: inband(x) & x.live.fillna(False).astype(bool)),
        ("pregame live=False (80-95c)", lambda x: inband(x) & ~x.live.fillna(False).astype(bool)),
        ("ticket has same-game partner (80-95c)", lambda x: inband(x) & x.has_samegame_partner),
        ("ticket has no same-game partner (80-95c)", lambda x: inband(x) & ~x.has_samegame_partner),
        ("ticket has same-game same-market partner (80-95c)", lambda x: inband(x) & x.has_samemarket_partner),
        ("model_p - price <= -2pp (80-95c)", lambda x: inband(x) & x.model_p.notna() & ((x.model_p - x.price) <= -0.02)),
        ("model_p - price >= +2pp (80-95c)", lambda x: inband(x) & x.model_p.notna() & ((x.model_p - x.price) >= 0.02)),
    ]
    leg_vars = []
    for name, fn in leg_defs:
        xd = disc[fn(disc)].reset_index(drop=True)
        xh = hold[fn(hold)].reset_index(drop=True)
        if len(xd) == 0: continue
        td = cluster_mean_test(xd.hit.values - xd.price.values, xd.game_key.values)
        th = cluster_mean_test(xh.hit.values - xh.price.values, xh.game_key.values) if len(xh) else dict(n=0, mean=None, p=None, z=None, n_clusters=0)
        fs = []
        for fv, fd in xd.groupby("fold"):
            if len(fd) >= 10:
                fs.append(float((fd.hit - fd.price).mean()))
        leg_vars.append({"kind":"leg","family":"real","rule":name,
              "disc_n":int(len(xd)),"disc_hit":sig4(xd.hit.mean()),"disc_price":sig4(xd.price.mean()),
              "disc_edge_pp":pct(td["mean"]),"disc_p":sig4(td["p"]),"disc_z":sig4(td["z"]),
              "disc_clusters":int(td["n_clusters"]),
              "valid_folds":len(fs),
              "same_sign_folds":int(sum(1 for s in fs if td["mean"] is not None and np.sign(s)==np.sign(td["mean"]))),
              "fold_edges_pp":[pct(s) for s in fs],
              "hold_n":int(len(xh)),"hold_hit":sig4(xh.hit.mean()) if len(xh) else None,
              "hold_price":sig4(xh.price.mean()) if len(xh) else None,
              "hold_edge_pp":pct(th["mean"]),"hold_p":sig4(th["p"])})
    res["real_leg_variants"] = leg_vars
    ledger.extend(leg_vars)

    q_marg = c[disc_mask].groupby(["mtype2","side"])["hit"].mean().to_dict()
    pdisc = build_real_pairs(c, disc_mask, q_marg)
    phold = build_real_pairs(c, hold_mask, q_marg)
    if len(pdisc): pdisc["fold"] = assign_real_folds(pdisc, "placed_date")
    if len(phold): phold["fold"] = "H"
    pair_vars = []
    def real_pair_variant(name, fn):
        xd = pdisc[fn(pdisc)].reset_index(drop=True)
        xh = phold[fn(phold)].reset_index(drop=True) if len(phold) else pdisc.iloc[0:0]
        if len(xd) == 0: return
        sd = pair_stats(xd, "price_prod", name, "real", folds_col="fold")
        sh = pair_stats(xh, "price_prod", name, "real", folds_col="fold") if len(xh) else None
        pair_vars.append({"kind":"pair","family":"real","rule":name,
              "disc_n":int(sd["n"]),"disc_both_hit":sd["both_hit"],"disc_price_product":sd["price_product"],
              "disc_edge_pp":sd["edge_vs_price_pp"],"disc_p":sd["p_vs_price"],
              "disc_edge_emp_pp":sd["edge_vs_emp_pp"],"disc_p_emp":sd["p_vs_emp"],
              "disc_phi":sd["phi"],"disc_cond":sd["p_i_hit_given_j_hit"],
              "disc_clusters":sd["n_clusters"],"valid_folds":sd["valid_folds"],
              "same_sign_folds":sd["same_sign_folds"],"fold_edges_pp":sd["fold_edges_pp"],
              "hold_n":int(sh["n"]) if sh else 0,
              "hold_both_hit":sh["both_hit"] if sh else None,
              "hold_price_product":sh["price_product"] if sh else None,
              "hold_edge_pp":sh["edge_vs_price_pp"] if sh else None,
              "hold_p":sh["p_vs_price"] if sh else None,
              "hold_phi":sh["phi"] if sh else None})
    real_pair_variant("same-game different-market pair (all prices)", lambda x: x.same_game & ~x.same_market)
    real_pair_variant("same-game different-market pair, same-side", lambda x: x.same_game & ~x.same_market & x.same_side)
    real_pair_variant("same-game different-market pair, opposite-side", lambda x: x.same_game & ~x.same_market & ~x.same_side)
    real_pair_variant("same-game different-market pair, both 80-95c", lambda x: x.same_game & ~x.same_market & x.band_both)
    real_pair_variant("same-game different-market pair, both 90-95c", lambda x: x.same_game & ~x.same_market & (x.price1>=0.90) & (x.price2>=0.90))
    real_pair_variant("same-game different-market pair, both 80-90c", lambda x: x.same_game & ~x.same_market & (x.price1<0.90) & (x.price2<0.90))
    real_pair_variant("same-game same-market pair (all prices)", lambda x: x.same_game & x.same_market)
    real_pair_variant("same-game same-market pair, both 80-95c", lambda x: x.same_game & x.same_market & x.band_both)
    real_pair_variant("cross-game pair within ticket, both 80-95c (baseline)", lambda x: ~x.same_game & x.band_both)
    res["real_pair_variants"] = pair_vars
    ledger.extend(pair_vars)

    tdisc = ticket_subsets(c, disc_mask, "discovery")
    thold = ticket_subsets(c, hold_mask, "holdout")
    res["ticket_subsets"] = {"discovery": tdisc, "holdout": thold}
    for st in tdisc:
        st2 = dict(st)
        st2["rule"] = st["label"]; st2["disc_n"] = st["n"]; st2["disc_p"] = st["p"]
        ledger.append(st2)

    kc, kleg, kpair, kpairs = kalshi_analysis()
    res["kalshi_meta"] = {
        "n_legs": int(len(kc)), "n_dates": int(kc.date.nunique()),
        "date_min": kc.date.min(), "date_max": kc.date.max(),
        "n_games": int(kc.game.nunique()), "n_pairs": int(len(kpairs)),
        "holdout_rows": int((kc.date >= "2026-12-28").sum()),
        "note": "File ends 2026-12-23; no 2026-12-28+ holdout rows exist in this extract.",
    }
    res["kalshi_leg_variants"] = kleg
    res["kalshi_pair_variants"] = kpair
    ledger.extend(kleg)
    ledger.extend(kpair)

    # BH across all discovery p-values
    pidx = []
    for i, v in enumerate(ledger):
        pval = get_p(v)
        if pval is not None and not (isinstance(pval, float) and math.isnan(pval)):
            pidx.append((i, pval))
    m_total = len(ledger)
    m_test = len(pidx)
    if pidx:
        ps = np.array([p for _, p in pidx], dtype=float)
        order = np.argsort(ps)
        ranked = ps[order]
        q = np.empty_like(ranked)
        prev = 1.0
        for rank in range(len(ranked), 0, -1):
            val = min(prev, ranked[rank-1] * m_test / rank)
            q[rank-1] = val
            prev = val
        qmap = {}
        for pos, idx in enumerate(order):
            qmap[pidx[idx][0]] = float(q[pos])
        for i, v in enumerate(ledger):
            if i in qmap:
                v["bh_q_global"] = round(qmap[i], 6)
                pv = get_p(v)
                v["bonferroni_p_global"] = round(min(1.0, pv * m_test), 6)
            else:
                v["bh_q_global"] = None
                v["bonferroni_p_global"] = None

    for v in ledger:
        fam = v.get("family")
        kind = v.get("kind")
        pv = get_p(v)
        qval = v.get("bh_q_global")
        if kind == "pair" and fam == "hist":
            n = v["n"]; edge = v["edge_vs_price_pp"]
            fold_pass = v["valid_folds"] >= 2 and v["same_sign_folds"] >= 2
            if n < 30 or edge is None:
                v["verdict"] = "INCONCLUSIVE"; v["verdict_note"] = "discovery n<30"
            elif qval is not None and qval <= 0.10 and fold_pass:
                v["verdict"] = "CONFIRMED"; v["verdict_note"] = "BH q<=0.10 + 2/2 seasons same sign; no 12-28+ holdout rows in historical extract"
            else:
                v["verdict"] = "NOT CONFIRMED"; v["verdict_note"] = "BH or seasonal fold criterion failed"
        elif kind in ("leg","pair") and fam == "kalshi":
            n = v["n"]; edge = v.get("edge_pp", v.get("edge_vs_price_pp"))
            fold_pass = v["valid_folds"] >= 2 and v["same_sign_folds"] >= 2
            if n < 30 or edge is None:
                v["verdict"] = "INCONCLUSIVE"; v["verdict_note"] = "discovery n<30"
            elif v["valid_folds"] < 2:
                v["verdict"] = "INCONCLUSIVE"; v["verdict_note"] = "only one time fold has n>=20; replication not assessable"
            elif qval is not None and qval <= 0.10 and fold_pass:
                v["verdict"] = "CONFIRMED"; v["verdict_note"] = "BH q<=0.10 + 2/2 seasons same sign; no 12-28+ holdout rows in kalshi_legs_85_95"
            elif qval is not None and qval <= 0.10 and not fold_pass:
                v["verdict"] = "NOT CONFIRMED"; v["verdict_note"] = "fold stability failed (sign mismatch across seasons)"
            else:
                v["verdict"] = "NOT CONFIRMED"; v["verdict_note"] = "BH q>0.10"
        elif kind in ("leg","pair") and fam == "real":
            dn = v.get("disc_n", 0); hn = v.get("hold_n", 0)
            dedge = v.get("disc_edge_pp"); hedge = v.get("hold_edge_pp")
            fold_pass = v.get("valid_folds", 0) >= 2 and v.get("same_sign_folds", 0) >= max(2, v.get("valid_folds", 0)-1)
            if dn < 30:
                v["verdict"] = "INCONCLUSIVE"; v["verdict_note"] = "discovery n<30"
            elif not (qval is not None and qval <= 0.10) or not fold_pass:
                v["verdict"] = "NOT CONFIRMED"; v["verdict_note"] = "BH or chronological fold criterion failed"
            elif hn < 20 or hedge is None:
                v["verdict"] = "INCONCLUSIVE"; v["verdict_note"] = "holdout n<20"
            elif dedge is not None and np.sign(hedge) == np.sign(dedge):
                v["verdict"] = "CONFIRMED"; v["verdict_note"] = "BH q<=0.10 + fold stable + holdout same sign"
            else:
                v["verdict"] = "NOT CONFIRMED"; v["verdict_note"] = "holdout sign reversed"
        else:
            v["verdict"] = "INCONCLUSIVE"; v["verdict_note"] = "descriptive all-hit independence check; n small / no holdout rule"

    res["ledger_summary"] = {"n_variants_total": int(m_total), "n_variants_with_test": int(m_test),
                             "by_family": {}, "by_verdict": {}}
    for v in ledger:
        fam = v.get("family", "ticket")
        res["ledger_summary"]["by_family"][fam] = res["ledger_summary"]["by_family"].get(fam, 0) + 1
        vd = v.get("verdict", "NA")
        res["ledger_summary"]["by_verdict"][vd] = res["ledger_summary"]["by_verdict"].get(vd, 0) + 1

    cal = []
    for split, df0 in [("discovery", disc), ("holdout", hold)]:
        for lo, hi, nm in [(0.80,0.85,"80-85"),(0.85,0.90,"85-90"),(0.90,0.95,"90-95"),(0.80,0.95,"80-95")]:
            x = df0[(df0.price >= lo) & (df0.price <= hi)]
            if len(x) == 0: continue
            test = cluster_mean_test(x.hit.values - x.price.values, x.game_key.values)
            cal.append({"split":split,"band":nm,"n":int(len(x)),"hit":sig4(x.hit.mean()),
                        "price":sig4(x.price.mean()),"edge_pp":pct(test["mean"]),"p":sig4(test["p"])})
    res["real_band_calibration"] = cal
    res["kalshi_calibration_by_market"] = []
    for fam, x in kc.groupby("stat_family"):
        test = cluster_mean_test(x.outcome_hit.values - x.ask.values, x.game.values)
        res["kalshi_calibration_by_market"].append({"stat_family":fam,"n":int(len(x)),
            "hit":sig4(x.outcome_hit.mean()),"ask":sig4(x.ask.mean()),
            "edge_pp":pct(test["mean"]),"p":sig4(test["p"])})

    with open(os.path.join(OUT, "dcorr_result.json"), "w") as f:
        json.dump(res, f, indent=1, default=str)
    with open(os.path.join(OUT, "dcorr_ledger.jsonl"), "w") as f:
        for v in ledger:
            f.write(json.dumps(v, default=str) + "\n")

    print("ledger", res["ledger_summary"])
    print("hist pairs", len(hist_pairs), "cross", len(hist_cross), "real disc/hold legs", len(disc), len(hold), "kalshi legs/pairs", len(kc), len(kpairs))
    print("-- HIST --")
    for v in hist_vars:
        print(f"{v['label'][:55]:55s} n={v['n']:6d} both={v['both_hit']} pr={v['price_product']} edge={v['edge_vs_price_pp']} p={v['p_vs_price']} q={v.get('bh_q_global')} phi={v['phi']} folds={v['same_sign_folds']}/{v['valid_folds']} | {v['verdict']}")
    print("-- REAL LEGS --")
    for v in leg_vars:
        print(f"{v['rule'][:48]:48s} dn={v['disc_n']} hit={v['disc_hit']} pr={v['disc_price']} edge={v['disc_edge_pp']} p={v['disc_p']} q={v.get('bh_q_global')} folds={v['same_sign_folds']}/{v['valid_folds']} hn={v['hold_n']} hedge={v['hold_edge_pp']} | {v['verdict']}")
    print("-- REAL PAIRS --")
    for v in pair_vars:
        print(f"{v['rule'][:48]:48s} dn={v['disc_n']} both={v['disc_both_hit']} pr={v['disc_price_product']} edge={v['disc_edge_pp']} p={v['disc_p']} q={v.get('bh_q_global')} phi={v['disc_phi']} folds={v['same_sign_folds']}/{v['valid_folds']} hn={v['hold_n']} hedge={v['hold_edge_pp']} | {v['verdict']}")
    print("-- KALSHI LEGS --")
    for v in kleg:
        print(f"{v['label'][:40]:40s} n={v['n']} hit={v['hit']} ask={v['price_ask']} edge={v['edge_pp']} p={v['p']} q={v.get('bh_q_global')} folds={v['same_sign_folds']}/{v['valid_folds']} | {v['verdict']}")
    print("-- KALSHI PAIRS --")
    for v in kpair:
        print(f"{v['label'][:56]:56s} n={v['n']:6d} both={v['both_hit']} pr={v['price_product']} edge={v['edge_vs_price_pp']} p={v['p_vs_price']} q={v.get('bh_q_global')} phi={v['phi']} folds={v['same_sign_folds']}/{v['valid_folds']} | {v['verdict']}")
    print("-- TICKETS --")
    for st in tdisc + thold:
        print(st["label"], "| n=", st["n"], "obs=", st["observed_winners"], "exp=", st["expected_winners"], "ratio=", st["obs_exp_ratio"], "resid_pp=", st["mean_resid_pp"], "p=", st["p"], "|", st.get("verdict"))
    print("-- BANDS --")
    for x in res["real_band_calibration"]: print(x)
    print("-- KALSHI CAL --")
    for x in res["kalshi_calibration_by_market"]: print(x)

if __name__ == "__main__":
    main()

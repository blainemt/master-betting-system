#!/usr/bin/env python3
"""GB200-020-R2 NCAAB D_correlation refill pass 2.
Read-only analysis of derived extracts in research/gb200_zero_miss/inputs/.
New variants + red-team of GB200-020-R1 candidates. No DB access.
Writes compact JSON + JSONL ledger only (no raw prediction dumps).
"""
import json, math, os, re, itertools
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

BASE = "/workspace/master-betting"
INP = os.path.join(BASE, "research/gb200_zero_miss/inputs")
OUT = os.path.join(BASE, "research/freebuff_runs/GB200-020-R2_ncaab_dcorr_work")
os.makedirs(OUT, exist_ok=True)
RNG = np.random.default_rng(20261230)

# ------------------------------------------------------------------ helpers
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
    if x is None:
        return None
    try:
        xf = float(x)
    except Exception:
        return None
    if math.isnan(xf):
        return None
    return round(100.0 * xf, 4)

def sig4(x):
    if x is None:
        return None
    try:
        xf = float(x)
    except Exception:
        return None
    if math.isnan(xf):
        return None
    return round(xf, 5)

def assign_chunks_by_count(values, n_folds=4):
    """Chronological date -> fold map, balanced by row counts (leg rows)."""
    vc = pd.Series(values).value_counts().sort_index()
    total = float(vc.sum())
    fmap = {}
    prev = 0.0
    for dt, cnt in vc.items():
        mid = prev + cnt / 2.0
        f = min(n_folds - 1, int(mid / total * n_folds))
        fmap[dt] = f"F{f+1}"
        prev += cnt
    return fmap

def fold_edges(df, col, fold_col, min_n=20):
    edges, valid = [], 0
    if len(df) == 0:
        return [], 0
    for fv, fd in df.groupby(fold_col):
        if len(fd) < min_n:
            continue
        valid += 1
        edges.append(float((fd[col]).mean()))
    return edges, valid

def pair_stats(df, price_col, emp_col="emp_prod", cluster_col="cluster",
               folds_col="fold", min_fold_n=20):
    if len(df) == 0:
        return None
    tp = cluster_mean_test(df["both"].values - df[price_col].values, df[cluster_col].values)
    te = cluster_mean_test(df["both"].values - df[emp_col].values, df[cluster_col].values)
    h1 = float(df.hit1.mean()); h2 = float(df.hit2.mean())
    both = float(df.both.mean())
    denom = math.sqrt(max(h1 * (1 - h1) * h2 * (1 - h2), 1e-12))
    phi = (both - h1 * h2) / denom
    fe, vf = fold_edges(df.assign(_e=df["both"] - df[price_col]), "_e", folds_col, min_fold_n)
    ss = sum(1 for x in fe if tp["mean"] is not None and np.sign(x) == np.sign(tp["mean"]))
    return {
        "n": int(len(df)), "n_clusters": int(tp["n_clusters"]),
        "both_hit": sig4(both), "price_product": sig4(df[price_col].mean()),
        "emp_product": sig4(df[emp_col].mean()),
        "h1": sig4(h1), "h2": sig4(h2),
        "edge_vs_price_pp": pct(tp["mean"]), "p_vs_price": sig4(tp["p"]),
        "z_vs_price": sig4(tp["z"]),
        "edge_vs_emp_pp": pct(te["mean"]), "p_vs_emp": sig4(te["p"]),
        "phi": sig4(phi),
        "valid_folds": int(vf), "same_sign_folds": int(ss),
        "fold_edges_pp": [pct(x) for x in fe],
    }

def make_pair_variant(rule, st, family, kind="pair", extra=None):
    v = {
        "kind": kind, "family": family, "rule": rule, "label": rule,
        "disc_n": st["n"], "disc_hit": st["both_hit"], "disc_price": st["price_product"],
        "disc_emp_price": st.get("emp_product"),
        "disc_edge_pp": st["edge_vs_price_pp"], "disc_p": st["p_vs_price"],
        "disc_z": st.get("z_vs_price"),
        "disc_edge_emp_pp": st["edge_vs_emp_pp"], "disc_p_emp": st["p_vs_emp"],
        "disc_phi": st["phi"], "disc_clusters": st["n_clusters"],
        "valid_folds": st["valid_folds"], "same_sign_folds": st["same_sign_folds"],
        "fold_edges_pp": st["fold_edges_pp"],
        "hold_n": extra.get("hold_n", 0) if extra else 0,
        "hold_hit": extra.get("hold_hit") if extra else None,
        "hold_price": extra.get("hold_price") if extra else None,
        "hold_edge_pp": extra.get("hold_edge_pp") if extra else None,
        "hold_p": extra.get("hold_p") if extra else None,
        "hold_phi": extra.get("hold_phi") if extra else None,
    }
    if extra:
        for k, val in extra.items():
            if k not in v:
                v[k] = val
    return v

# ================================================================== 1. KALSHI 85-95 NCAAB
def kalshi_r2():
    k = pd.read_csv(os.path.join(INP, "kalshi_legs_85_95.csv.gz"))
    c = k[k.sport == "NCAAB"].copy()
    n_raw = len(c)
    c = c.drop_duplicates(subset=["kalshi_ticker", "side"]).reset_index(drop=True)
    # parse line/team suffix from ticker
    def parse_row(r):
        parts = str(r.kalshi_ticker).split("-")
        suf = parts[-1]
        fam = r.stat_family
        if fam == "Total":
            try:
                return float(suf), None
            except Exception:
                return np.nan, None
        if fam == "Spread":
            m = re.match(r"^([A-Za-z]+)(\d+(?:\.\d+)?)$", suf)
            if m:
                return float(m.group(2)), m.group(1)
            return np.nan, None
        return np.nan, suf
    parsed = c.apply(lambda r: pd.Series(parse_row(r)), axis=1)
    c["line"] = parsed[0].values
    c["suffix_team"] = parsed[1].values
    c["season"] = np.where(c.date >= "2026-07-01", "2026-27", "2025-26")
    # global 4-chunk date folds (by leg count)
    c["fold_all"] = c.date.map(assign_chunks_by_count(c.date, 4))
    # main-block (2026-27) 4-chunk date folds
    main_mask = c.date >= "2026-11-01"
    main_map = assign_chunks_by_count(c.loc[main_mask, "date"], 4)
    c["fold_main"] = c.date.map(main_map).fillna("PRE")
    meta = {
        "n_raw": int(n_raw), "n_legs": int(len(c)), "n_dates": int(c.date.nunique()),
        "date_min": c.date.min(), "date_max": c.date.max(),
        "n_games": int(c.game.nunique()),
        "season_counts": c.season.value_counts().to_dict(),
        "holdout_rows_ge_2026_12_28": int((c.date >= "2026-12-28").sum()),
        "stat_family": c.stat_family.value_counts().to_dict(),
        "fold_all_counts": c.fold_all.value_counts().sort_index().to_dict(),
        "fold_main_counts": c[c.date >= "2026-11-01"].fold_main.value_counts().sort_index().to_dict(),
        "note": "Real Kalshi asks 0.85-0.95; file ends 2026-12-23; no 2026-12-28+ holdout rows.",
    }
    # leg variants: correlation-structure rules (new) + 4-fold replication of baseline
    leg_defs = [
        ("r2_k_leg_all_85_95_fold4", "all NCAAB 85-95c legs (4 date-fold replication)", lambda x: pd.Series(True, index=x.index)),
        ("r2_k_leg_has_same_market_partner", "leg has same-game same-market partner", None),
        ("r2_k_leg_has_diff_market_partner", "leg has same-game different-market partner", None),
        ("r2_k_leg_no_same_game_partner", "leg has NO same-game partner", None),
        ("r2_k_leg_has_any_same_game_partner", "leg has >=1 same-game partner (any market)", None),
        ("r2_k_leg_ge2_same_game_partners", "leg has >=2 same-game partners", None),
    ]
    # same-game partner counts per leg within its game
    c["n_samegame_other"] = c.groupby("game")["kalshi_ticker"].transform("size") - 1
    c["n_samegame_same_market"] = c.groupby(["game", "stat_family"])["kalshi_ticker"].transform("size") - 1
    c["n_samegame_diff_market"] = c["n_samegame_other"] - c["n_samegame_same_market"]
    leg_mask = {
        "r2_k_leg_all_85_95_fold4": pd.Series(True, index=c.index),
        "r2_k_leg_has_same_market_partner": c.n_samegame_same_market >= 1,
        "r2_k_leg_has_diff_market_partner": c.n_samegame_diff_market >= 1,
        "r2_k_leg_no_same_game_partner": c.n_samegame_other == 0,
        "r2_k_leg_has_any_same_game_partner": c.n_samegame_other >= 1,
        "r2_k_leg_ge2_same_game_partners": c.n_samegame_other >= 2,
    }
    leg_vars = []
    for rid, label, _ in leg_defs:
        x = c[leg_mask[rid]].reset_index(drop=True)
        if len(x) == 0:
            continue
        tst = cluster_mean_test(x.outcome_hit.values - x.ask.values, x.game.values)
        fe, vf = fold_edges(x.assign(_e=x.outcome_hit - x.ask), "_e", "fold_all", 20)
        ss = sum(1 for e in fe if tst["mean"] is not None and np.sign(e) == np.sign(tst["mean"]))
        leg_vars.append({
            "kind": "leg", "family": "kalshi", "rule": rid, "label": label,
            "disc_n": int(len(x)), "disc_hit": sig4(x.outcome_hit.mean()),
            "disc_price": sig4(x.ask.mean()), "disc_edge_pp": pct(tst["mean"]),
            "disc_p": sig4(tst["p"]), "disc_z": sig4(tst["z"]),
            "disc_clusters": int(tst["n_clusters"]),
            "valid_folds": int(vf), "same_sign_folds": int(ss),
            "fold_edges_pp": [pct(e) for e in fe],
            "hold_n": 0, "hold_hit": None, "hold_price": None,
            "hold_edge_pp": None, "hold_p": None,
        })

    # pairs
    recs = []
    for game, idx in c.groupby("game").groups.items():
        idx = list(idx)
        if len(idx) < 2:
            continue
        for a, b in itertools.combinations(idx, 2):
            ra, rb = c.loc[a], c.loc[b]
            recs.append((
                game, ra.date, ra.fold_all, ra.fold_main, ra.season,
                ra.stat_family, rb.stat_family, ra.side, rb.side,
                ra.line, rb.line, ra.suffix_team, rb.suffix_team,
                ra.quote_minutes_before_start, rb.quote_minutes_before_start,
                ra.kalshi_ticker, rb.kalshi_ticker,
                int(ra.outcome_hit), int(rb.outcome_hit), float(ra.ask), float(rb.ask),
            ))
    p = pd.DataFrame(recs, columns=[
        "game", "date", "fold_all", "fold_main", "season",
        "fam1", "fam2", "side1", "side2", "line1", "line2", "team1", "team2",
        "q1", "q2", "t1", "t2", "hit1", "hit2", "ask1", "ask2"])
    p["both"] = p.hit1 * p.hit2
    p["price_prod"] = p.ask1 * p.ask2
    p["same_side"] = p.side1 == p.side2
    p["same_market"] = p.fam1 == p.fam2
    p["same_team"] = p.team1 == p.team2
    p["combo"] = ["+".join(sorted([x, y])) for x, y in zip(p.fam1, p.fam2)]
    p["line_gap"] = (p.line1 - p.line2).abs()
    p["same_ticker"] = p.t1 == p.t2
    p["main"] = p.date >= "2026-11-01"
    # pooled empirical product per pair subset (pi * pj)
    p["emp_prod"] = p.hit1.mean() * p.hit2.mean()

    def run_pair(rid, label, mask, price_col="price_prod", use_main=False, min_fold_n=20):
        x = p[mask].copy()
        if len(x) == 0:
            return None
        x["cluster"] = x.game
        x["emp_prod"] = x.hit1.mean() * x.hit2.mean()
        foldcol = "fold_main" if use_main else "fold_all"
        st = pair_stats(x, price_col, "emp_prod", "cluster", foldcol, min_fold_n)
        return make_pair_variant(rid, st, "kalshi", "pair",
                                 extra={"label": label, "fold_design": "main_2026-27_4_folds" if use_main else "all_dates_4_folds"})

    main = p.main
    pair_vars = []
    defs = [
        # --- red-team R1 Total+Total strong pair claims, main 2026-27 block 4 folds
        ("r2_k_pair_total_total_same_side_main4", "RED-TEAM Total+Total same-side (same direction), main block 4 folds", main & (p.combo == "Total+Total") & p.same_side, True),
        ("r2_k_pair_total_total_opp_side_main4", "RED-TEAM Total+Total opposite-side, main block 4 folds", main & (p.combo == "Total+Total") & ~p.same_side & ~p.same_ticker, True),
        ("r2_k_pair_total_total_same_side_over_over", "Total+Total same-side over+over only", main & (p.combo == "Total+Total") & (p.side1 == "yes") & (p.side2 == "yes"), True),
        ("r2_k_pair_total_total_same_side_under_under", "Total+Total same-side under+under only", main & (p.combo == "Total+Total") & (p.side1 == "no") & (p.side2 == "no"), True),
        ("r2_k_pair_total_total_same_side_gap_le4", "Total+Total same-side, line gap <=4", main & (p.combo == "Total+Total") & p.same_side & (p.line_gap <= 4), True),
        ("r2_k_pair_total_total_same_side_gap_gt4", "Total+Total same-side, line gap >4", main & (p.combo == "Total+Total") & p.same_side & (p.line_gap > 4), True),
        ("r2_k_pair_total_total_opp_side_gap_le4", "Total+Total opposite-side, line gap <=4", main & (p.combo == "Total+Total") & ~p.same_side & ~p.same_ticker & (p.line_gap <= 4), True),
        ("r2_k_pair_total_total_opp_side_gap_gt4", "Total+Total opposite-side, line gap >4", main & (p.combo == "Total+Total") & ~p.same_side & ~p.same_ticker & (p.line_gap > 4), True),
        ("r2_k_pair_total_total_same_side_alldates_fold4", "Total+Total same-side, all dates 4 folds", (p.combo == "Total+Total") & p.same_side, False),
        ("r2_k_pair_total_total_opp_side_alldates_fold4", "Total+Total opposite-side, all dates 4 folds", (p.combo == "Total+Total") & ~p.same_side & ~p.same_ticker, False),
        # --- structural spread combinations
        ("r2_k_pair_spread_spread_same_team_same_side", "Spread+Spread same-team same-side (nested)", main & (p.combo == "Spread+Spread") & p.same_team & p.same_side, True),
        ("r2_k_pair_spread_spread_same_team_opp_side", "Spread+Spread same-team opposite-side", main & (p.combo == "Spread+Spread") & p.same_team & ~p.same_side, True),
        ("r2_k_pair_spread_spread_diff_team", "Spread+Spread different-team pair", main & (p.combo == "Spread+Spread") & ~p.same_team, True),
        ("r2_k_pair_spread_total_all", "Spread+Total same-game pair (all)", main & (p.combo == "Spread+Total"), True),
        ("r2_k_pair_spread_total_same_side", "Spread+Total same-game pair, same-side", main & (p.combo == "Spread+Total") & p.same_side, True),
        ("r2_k_pair_spread_total_opp_side", "Spread+Total same-game pair, opposite-side", main & (p.combo == "Spread+Total") & ~p.same_side, True),
        ("r2_k_pair_ml_spread_same_side", "ML+Spread same-game pair, same-side", main & (p.combo == "ML+Spread") & p.same_side, True),
        ("r2_k_pair_ml_spread_opp_side", "ML+Spread same-game pair, opposite-side", main & (p.combo == "ML+Spread") & ~p.same_side, True),
        ("r2_k_pair_ml_total_same_side", "ML+Total same-game pair, same-side", main & (p.combo == "ML+Total") & p.same_side, True),
        ("r2_k_pair_ml_total_opp_side", "ML+Total same-game pair, opposite-side", main & (p.combo == "ML+Total") & ~p.same_side, True),
        ("r2_k_pair_ml_ml_same_game", "ML+ML same-game pair (all)", main & (p.combo == "ML+ML"), True),
        ("r2_k_pair_ml_ml_redundant_same_outcome", "ML+ML same-game redundant same-outcome pair (teamA yes + teamB no or mirror)", main & (p.combo == "ML+ML") & (p.t1 != p.t2) & (p.side1 != p.side2), True),
        ("r2_k_pair_ml_ml_exclusive_opp_outcome", "ML+ML same-game exclusive pair (both yes/both no or same ticker)", main & (p.combo == "ML+ML") & ((p.t1 == p.t2) | (p.side1 == p.side2)), True),
        # --- priority 90-95 band pair slices
        ("r2_k_pair_all_90_95", "same-game all pairs both 90-95c", main & (p.ask1 >= 0.90) & (p.ask2 >= 0.90) & ~p.same_ticker, True),
        ("r2_k_pair_all_90_95_same_side", "same-game all pairs both 90-95c, same-side", main & (p.ask1 >= 0.90) & (p.ask2 >= 0.90) & p.same_side, True),
        ("r2_k_pair_all_90_95_opp_side", "same-game all pairs both 90-95c, opposite-side", main & (p.ask1 >= 0.90) & (p.ask2 >= 0.90) & ~p.same_side & ~p.same_ticker, True),
        ("r2_k_pair_total_total_same_side_90_95", "Total+Total same-side, both 90-95c", main & (p.combo == "Total+Total") & p.same_side & (p.ask1 >= 0.90) & (p.ask2 >= 0.90), True),
        ("r2_k_pair_total_total_same_side_85_90", "Total+Total same-side, both 85-90c", main & (p.combo == "Total+Total") & p.same_side & (p.ask1 < 0.90) & (p.ask2 < 0.90), True),
        # --- quote timing slices
        ("r2_k_pair_same_game_both_quotes_le60", "same-game pairs, both quote <=60 min before start", main & (p.q1 <= 60) & (p.q2 <= 60) & ~p.same_ticker, True),
        ("r2_k_pair_same_game_both_quotes_gt60", "same-game pairs, both quote >60 min before start", main & (p.q1 > 60) & (p.q2 > 60) & ~p.same_ticker, True),
    ]
    for rid, label, mask, use_main in defs:
        v = run_pair(rid, label, mask, "price_prod", use_main)
        if v:
            pair_vars.append(v)

    # cross-game same-date baseline (sample 120 pairs/date, different games same date)
    cross_recs = []
    for dt, grp in c.groupby("date"):
        if len(grp) < 4:
            continue
        gvals = grp.game.values
        n = len(grp)
        tries = 0
        got = 0
        while got < 120 and tries < 20:
            a = RNG.integers(0, n, 400)
            b = RNG.integers(0, n, 400)
            ok = gvals[a] != gvals[b]
            for ia, ib in zip(a[ok], b[ok]):
                ra, rb = grp.iloc[ia], grp.iloc[ib]
                cross_recs.append((dt, ra.fold_main, ra.fold_all,
                                   ra.stat_family, rb.stat_family, ra.side, rb.side,
                                   int(ra.outcome_hit), int(rb.outcome_hit),
                                   float(ra.ask), float(rb.ask)))
                got += 1
                if got >= 120:
                    break
            tries += 1
    cross_vars = []
    if cross_recs:
        cp = pd.DataFrame(cross_recs, columns=["date", "fold_main", "fold_all", "fam1", "fam2",
                                               "side1", "side2", "hit1", "hit2", "ask1", "ask2"])
        cp = cp[cp.date >= "2026-11-01"].reset_index(drop=True)
        cp["both"] = cp.hit1 * cp.hit2
        cp["price_prod"] = cp.ask1 * cp.ask2
        cp["emp_prod"] = cp.hit1.mean() * cp.hit2.mean()
        cp["cluster"] = cp.date
        st = pair_stats(cp, "price_prod", "emp_prod", "cluster", "fold_main", 20)
        if st:
            cross_vars.append(make_pair_variant(
                "r2_k_pair_cross_game_same_date_baseline",
                st, "kalshi", "pair",
                extra={"label": "cross-game same-date pair baseline (120/date sample), main block", "fold_design": "main_2026-27_4_folds"}))
    pair_vars.extend(cross_vars)

    # diagnostics: leave-one-date-out for Total+Total same-side/opp (main block)
    def lodo_diag(mask, name):
        x = p[mask].copy()
        x["resid"] = x.both - x.price_prod
        g = x.groupby("date")["resid"].agg(["sum", "count"])
        tot_sum = x.resid.sum(); tot_n = len(x)
        loo = []
        for dt, row in g.iterrows():
            if g.loc[dt, "count"] < 20:
                continue
            m = (tot_sum - row["sum"]) / (tot_n - row["count"])
            loo.append(float(m))
        if not loo:
            return {"name": name, "n": int(len(x)), "loo_n_dates": 0}
        return {
            "name": name, "n": int(len(x)), "n_dates": int(x.date.nunique()),
            "full_edge_pp": pct(tot_sum / tot_n),
            "loo_min_pp": pct(min(loo)), "loo_max_pp": pct(max(loo)),
            "loo_positive": int(sum(1 for v in loo if v > 0)),
            "loo_negative": int(sum(1 for v in loo if v < 0)),
            "loo_n_dates": len(loo),
        }
    diag = {
        "total_total_same_side_main": lodo_diag(main & (p.combo == "Total+Total") & p.same_side, "Total+Total same-side"),
        "total_total_opp_side_main": lodo_diag(main & (p.combo == "Total+Total") & ~p.same_side & ~p.same_ticker, "Total+Total opposite-side"),
        "spread_spread_same_team_same_side": lodo_diag(main & (p.combo == "Spread+Spread") & p.same_team & p.same_side, "Spread+Spread same-team same-side"),
    }
    return c, meta, leg_vars, pair_vars, diag

# ================================================================== 2. FS HISTORICAL NCAAB
def fs_r2():
    cols = ["sport", "season", "date", "gid", "market", "side", "line", "alt_dist",
            "ask", "fair", "hit", "price_source"]
    d = pq.read_table(os.path.join(INP, "fs_parlay_legs.parquet"), columns=cols).to_pandas()
    c = d[d.sport == "NCAAB"].copy()
    assert (c.price_source == "book_game_contract").all(), "unexpected price_source"
    assert c.alt_dist.eq(0).all()
    c = c.reset_index(drop=True)
    c["side"] = c.side.str.upper()
    q = c.groupby(["season", "market", "side"])["hit"].mean().to_dict()
    fm = assign_chunks_by_count(c.date, 4)
    recs = []
    for gid, idx in c.groupby("gid").groups.items():
        idx = list(idx)
        for a, b in itertools.combinations(idx, 2):
            ra, rb = c.loc[a], c.loc[b]
            recs.append((ra.season, gid, ra.date,
                         ra.market, ra.side, int(ra.hit), float(ra.ask), float(ra.fair),
                         rb.market, rb.side, int(rb.hit), float(rb.ask), float(rb.fair),
                         gid))
    p = pd.DataFrame(recs, columns=["season", "gid", "date", "mkt1", "side1", "hit1", "ask1", "fair1",
                                    "mkt2", "side2", "hit2", "ask2", "fair2", "cluster"])
    p["both"] = p.hit1 * p.hit2
    p["ask_prod"] = p.ask1 * p.ask2
    p["fair_prod"] = p.fair1 * p.fair2
    p["emp_prod"] = [q[(s, m1, s1)] * q[(s, m2, s2)] for s, m1, s1, m2, s2 in
                     zip(p.season, p.mkt1, p.side1, p.mkt2, p.side2)]
    p["fold"] = p.date.map(fm)
    p["combo"] = ["+".join(sorted([x, y])) for x, y in zip(p.mkt1, p.mkt2)]
    p["same_side"] = p.side1 == p.side2
    # orient ML side / fair
    is_ml1 = p.mkt1 == "moneyline"
    p["ml_side"] = np.where(is_ml1, p.side1, p.side2)
    p["ml_fair"] = np.where(is_ml1, p.fair1, p.fair2)
    p["other_side"] = np.where(is_ml1, p.side2, p.side1)
    p["ml_other_same_side"] = p.ml_side == p.other_side

    # cross-game same-date baseline sample: 100 pairs/date across different games
    cross_recs = []
    by_date = {dt: grp for dt, grp in c.groupby("date")}
    for dt, grp in by_date.items():
        if len(grp) < 4:
            continue
        gv = grp.gid.values
        n = len(grp)
        got, tries = 0, 0
        while got < 100 and tries < 20:
            a = RNG.integers(0, n, 300)
            b = RNG.integers(0, n, 300)
            ok = gv[a] != gv[b]
            for ia, ib in zip(a[ok], b[ok]):
                ra, rb = grp.iloc[ia], grp.iloc[ib]
                cross_recs.append((ra.season, ra.date, dt,
                                   ra.market, ra.side, int(ra.hit), float(ra.ask), float(ra.fair),
                                   rb.market, rb.side, int(rb.hit), float(rb.ask), float(rb.fair)))
                got += 1
                if got >= 100:
                    break
            tries += 1
    cp = pd.DataFrame(cross_recs, columns=["season", "date", "cluster", "mkt1", "side1", "hit1", "ask1", "fair1",
                                           "mkt2", "side2", "hit2", "ask2", "fair2"])
    cp["both"] = cp.hit1 * cp.hit2
    cp["fair_prod"] = cp.fair1 * cp.fair2
    cp["ask_prod"] = cp.ask1 * cp.ask2
    cp["emp_prod"] = [q[(s, m1, s1)] * q[(s, m2, s2)] for s, m1, s1, m2, s2 in
                      zip(cp.season, cp.mkt1, cp.side1, cp.mkt2, cp.side2)]
    cp["combo"] = ["+".join(sorted([x, y])) for x, y in zip(cp.mkt1, cp.mkt2)]
    cp["same_side"] = cp.side1 == cp.side2
    is_ml1c = cp.mkt1 == "moneyline"
    cp["ml_side"] = np.where(is_ml1c, cp.side1, cp.side2)
    cp["other_side"] = np.where(is_ml1c, cp.side2, cp.side1)
    cp["fold"] = cp.date.map(fm)

    meta = {
        "n_legs": int(len(c)), "n_games": int(c.gid.nunique()),
        "season_counts": c.season.value_counts().to_dict(),
        "n_same_game_pairs": int(len(p)),
        "fold_counts_legs": c.date.map(fm).value_counts().sort_index().to_dict(),
        "price_source": c.price_source.value_counts().to_dict(),
        "markets": c.market.value_counts().to_dict(),
        "holdout_rows_ge_2026_12_28": 0,
        "note": "Real-vig book_game_contract; alt_dist=0 only; 2 seasons; no 2026-12-28+ holdout rows.",
    }
    vars_ = []
    def add(rid, label, df, price_col="fair_prod", cluster_col="cluster", folds_col="fold", min_fold_n=20):
        x = df.copy()
        if len(x) == 0:
            return None
        x["cluster2"] = x[cluster_col]
        st = pair_stats(x, price_col, "emp_prod", "cluster2", folds_col, min_fold_n)
        v = make_pair_variant(rid, st, "fs", "pair", extra={"label": label, "fold_design": "4 chronological date chunks"})
        vars_.append(v)
        return v

    mlsp = p.combo == "moneyline+spread"
    mltot = p.combo == "moneyline+total"
    sptot = p.combo == "spread+total"
    add("r2_fs_ml_spread_same_side_fold4", "RED-TEAM ML+Spread same-side (4 date folds)", p[mlsp & p.same_side])
    add("r2_fs_ml_spread_opp_side_fold4", "RED-TEAM ML+Spread opposite-side (4 date folds)", p[mlsp & ~p.same_side])
    add("r2_fs_ml_spread_side_YY", "ML+Spread side combo YES+YES", p[mlsp & (p.ml_side == "YES") & (p.other_side == "YES")])
    add("r2_fs_ml_spread_side_YN", "ML+Spread side combo YES+NO", p[mlsp & (p.ml_side == "YES") & (p.other_side == "NO")])
    add("r2_fs_ml_spread_side_NY", "ML+Spread side combo NO+YES", p[mlsp & (p.ml_side == "NO") & (p.other_side == "YES")])
    add("r2_fs_ml_spread_side_NN", "ML+Spread side combo NO+NO", p[mlsp & (p.ml_side == "NO") & (p.other_side == "NO")])
    add("r2_fs_ml_spread_same_side_mlfair_ge70", "ML+Spread same-side, ML fair >=0.70", p[mlsp & p.same_side & (p.ml_fair >= 0.70)])
    add("r2_fs_ml_spread_same_side_mlfair_lt70", "ML+Spread same-side, ML fair <0.70", p[mlsp & p.same_side & (p.ml_fair < 0.70)])
    add("r2_fs_ml_total_same_side_fold4", "ML+Total same-side (4 date folds)", p[mltot & p.same_side])
    add("r2_fs_ml_total_opp_side_fold4", "ML+Total opposite-side (4 date folds)", p[mltot & ~p.same_side])
    add("r2_fs_ml_total_side_YY", "ML+Total side combo YES+YES", p[mltot & (p.ml_side == "YES") & (p.other_side == "YES")])
    add("r2_fs_ml_total_side_NN", "ML+Total side combo NO+NO", p[mltot & (p.ml_side == "NO") & (p.other_side == "NO")])
    add("r2_fs_spread_total_same_side_fold4", "Spread+Total same-side (4 date folds)", p[sptot & p.same_side])
    add("r2_fs_spread_total_opp_side_fold4", "Spread+Total opposite-side (4 date folds)", p[sptot & ~p.same_side])
    # cross-game same-date baselines
    add("r2_fs_cross_game_ml_spread_same_side", "cross-game same-date ML+Spread same-side baseline (sample)",
        cp[(cp.combo == "moneyline+spread") & (cp.ml_side == cp.other_side)], cluster_col="cluster")
    add("r2_fs_cross_game_all_pairs", "cross-game same-date all-pairs baseline (sample)",
        cp, cluster_col="cluster")
    # decomposition diagnostics
    diag = {}
    for name, df in [("ml_spread_same_side", p[mlsp & p.same_side]),
                     ("ml_spread_opp_side", p[mlsp & ~p.same_side]),
                     ("ml_total_opp_side", p[mltot & ~p.same_side])]:
        diag[name] = {
            "n": int(len(df)), "both_hit": sig4(df.both.mean()),
            "fair_product": sig4(df.fair_prod.mean()),
            "emp_product": sig4(df.emp_prod.mean()),
            "corr_excess_vs_emp_pp": pct((df.both - df.emp_prod).mean()),
            "marginal_gap_emp_minus_fair_pp": pct((df.emp_prod - df.fair_prod).mean()),
            "net_edge_vs_fair_pp": pct((df.both - df.fair_prod).mean()),
            "phi": sig4((df.both.mean() - df.hit1.mean() * df.hit2.mean()) /
                        math.sqrt(max(df.hit1.mean() * (1 - df.hit1.mean()) * df.hit2.mean() * (1 - df.hit2.mean()), 1e-12))),
        }
    return meta, vars_, diag

# ================================================================== 3. REAL DISTINCT TICKET LEGS
def real_r2():
    d = pq.read_table(os.path.join(INP, "real_distinct_legs.parquet")).to_pandas()
    c = d[d.sport == "cbb"].copy().reset_index(drop=True)
    tot = d.groupby("ticket").size()
    cbbn = c.groupby("ticket").size()
    allcbb = {t: (tot.get(t, 0) == cbbn.get(t, 0)) for t in cbbn.index}
    c["all_cbb_ticket"] = c.ticket.map(allcbb)
    c["ticket_cbb_size"] = c.groupby("ticket")["ticket"].transform("size")
    c["n_samegame_in_ticket"] = c.groupby(["ticket", "game_key"])["hit"].transform("size")
    c["has_samegame_partner"] = c.n_samegame_in_ticket >= 2
    c["pregame"] = ~c.live.fillna(False).astype(bool)
    disc = c[c.is_holdout == 0].copy().reset_index(drop=True)
    hold = c[c.is_holdout == 1].copy().reset_index(drop=True)
    dmap = assign_chunks_by_count(disc.placed_date, 3)
    disc["fold"] = disc.placed_date.map(dmap)
    hold["fold"] = "H"

    meta = {
        "n_legs_total": int(len(c)), "n_tickets": int(c.ticket.nunique()),
        "n_games": int(c.game_key.nunique()),
        "disc_n_legs": int(len(disc)), "disc_n_tickets": int(disc.ticket.nunique()),
        "disc_dates": sorted(disc.placed_date.unique().tolist()),
        "disc_fold_counts": disc.fold.value_counts().sort_index().to_dict(),
        "hold_n_legs": int(len(hold)), "hold_n_tickets": int(hold.ticket.nunique()),
        "hold_dates": sorted(hold.placed_date.unique().tolist()),
        "hold_max_legs_per_ticket_game": int(hold.groupby(["ticket", "game_key"]).size().max()) if len(hold) else 0,
        "hold_samegame_pairs": 0,
        "same_player_available": False,
        "player_field_note": "NCAAB player field is a leg description (e.g. 'Full Game: Over 126.5 points scored'), not a player name.",
    }
    inband = lambda x: x.price.between(0.80, 0.95)
    inband85 = lambda x: x.price.between(0.85, 0.95)
    leg_defs = [
        ("r2_real_leg_85_95_no_partner", "80-95c->85-95c leg with NO same-game partner", lambda x: inband85(x) & ~x.has_samegame_partner),
        ("r2_real_leg_85_95_no_partner_pregame", "85-95c no-partner leg, pregame only", lambda x: inband85(x) & ~x.has_samegame_partner & x.pregame),
        ("r2_real_leg_90_95_no_partner", "90-95c no-partner leg (all live/pregame)", lambda x: (x.price >= 0.90) & (x.price <= 0.95) & ~x.has_samegame_partner),
        ("r2_real_leg_80_95_no_partner_pregame", "80-95c no-partner leg, pregame only", lambda x: inband(x) & ~x.has_samegame_partner & x.pregame),
        ("r2_real_leg_80_95_samegame_partner_pregame", "80-95c same-game-partner leg, pregame only", lambda x: inband(x) & x.has_samegame_partner & x.pregame),
        ("r2_real_leg_80_95_ticket_single_cbb", "80-95c leg in ticket with exactly 1 NCAAB leg", lambda x: inband(x) & (x.ticket_cbb_size == 1)),
        ("r2_real_leg_80_95_ticket_multi_cbb", "80-95c leg in ticket with >=2 NCAAB legs", lambda x: inband(x) & (x.ticket_cbb_size >= 2)),
        ("r2_real_leg_85_95_samegame_partner", "85-95c leg with same-game partner", lambda x: inband85(x) & x.has_samegame_partner),
    ]
    leg_vars = []
    for rid, label, fn in leg_defs:
        xd = disc[fn(disc)].reset_index(drop=True)
        xh = hold[fn(hold)].reset_index(drop=True)
        if len(xd) == 0:
            continue
        td = cluster_mean_test(xd.hit.values - xd.price.values, xd.game_key.values)
        th = cluster_mean_test(xh.hit.values - xh.price.values, xh.game_key.values) if len(xh) else dict(n=0, mean=None, p=None, z=None, n_clusters=0)
        fe, vf = fold_edges(xd.assign(_e=xd.hit - xd.price), "_e", "fold", 10)
        ss = sum(1 for e in fe if td["mean"] is not None and np.sign(e) == np.sign(td["mean"]))
        leg_vars.append({
            "kind": "leg", "family": "real", "rule": rid, "label": label,
            "disc_n": int(len(xd)), "disc_hit": sig4(xd.hit.mean()),
            "disc_price": sig4(xd.price.mean()), "disc_edge_pp": pct(td["mean"]),
            "disc_p": sig4(td["p"]), "disc_z": sig4(td["z"]), "disc_clusters": int(td["n_clusters"]),
            "valid_folds": int(vf), "same_sign_folds": int(ss),
            "fold_edges_pp": [pct(e) for e in fe],
            "hold_n": int(len(xh)), "hold_hit": sig4(xh.hit.mean()) if len(xh) else None,
            "hold_price": sig4(xh.price.mean()) if len(xh) else None,
            "hold_edge_pp": pct(th["mean"]), "hold_p": sig4(th["p"]),
        })

    # pairs within tickets
    def build_pairs(frame, fold_map=None):
        sub = frame.reset_index(drop=True)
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
        p = pd.DataFrame(recs, columns=["placed_date", "ticket", "game1", "game2", "mtype1", "mtype2",
                                        "side1", "side2", "hit1", "hit2", "price1", "price2"])
        p["same_game"] = p.game1 == p.game2
        p["same_market"] = p.mtype1 == p.mtype2
        p["same_side"] = p.side1 == p.side2
        p["both"] = p.hit1 * p.hit2
        p["price_prod"] = p.price1 * p.price2
        p["band_both"] = p.price1.between(0.80, 0.95) & p.price2.between(0.80, 0.95)
        p["band85_both"] = p.price1.between(0.85, 0.95) & p.price2.between(0.85, 0.95)
        p["cluster"] = np.where(p.same_game, p.game1, p.placed_date)
        p["combo"] = ["+".join(sorted([x, y])) for x, y in zip(p.mtype1, p.mtype2)]
        if fold_map is not None:
            p["fold"] = p.placed_date.map(fold_map)
        else:
            p["fold"] = "H"
        return p

    q_marg = disc.groupby(["mtype2", "side"])["hit"].mean().to_dict()
    pdisc = build_pairs(disc, dmap)
    phold = build_pairs(hold)
    if len(pdisc):
        pdisc["emp_prod"] = [q_marg.get((a, sa), np.nan) * q_marg.get((b, sb), np.nan)
                             for a, sa, b, sb in zip(pdisc.mtype1, pdisc.side1, pdisc.mtype2, pdisc.side2)]
    if len(phold):
        phold["emp_prod"] = [q_marg.get((a, sa), np.nan) * q_marg.get((b, sb), np.nan)
                             for a, sa, b, sb in zip(phold.mtype1, phold.side1, phold.mtype2, phold.side2)]

    pair_vars = []
    pair_defs = [
        ("r2_real_pair_same_game_85_95", "same-game diff-mkt pair, both 85-95c", lambda x: x.same_game & ~x.same_market & x.band85_both),
        ("r2_real_pair_same_game_80_95_same_side", "same-game diff-mkt pair, both 80-95c, same-side", lambda x: x.same_game & ~x.same_market & x.band_both & x.same_side),
        ("r2_real_pair_same_game_80_95_opp_side", "same-game diff-mkt pair, both 80-95c, opposite-side", lambda x: x.same_game & ~x.same_market & x.band_both & ~x.same_side),
        ("r2_real_pair_same_game_80_95_both_yes", "same-game diff-mkt pair, both 80-95c, both side yes", lambda x: x.same_game & ~x.same_market & x.band_both & (x.side1 == "yes") & (x.side2 == "yes")),
        ("r2_real_pair_same_game_80_95_both_no", "same-game diff-mkt pair, both 80-95c, both side no", lambda x: x.same_game & ~x.same_market & x.band_both & (x.side1 == "no") & (x.side2 == "no")),
        ("r2_real_pair_same_game_total_spread_80_95", "same-game Total+Spread pair, both 80-95c", lambda x: x.same_game & (x.combo == "spread+total") & x.band_both),
        ("r2_real_pair_same_game_altspread_total_80_95", "same-game alt_spread+total pair, both 80-95c", lambda x: x.same_game & (x.combo == "alt_spread+total") & x.band_both),
        ("r2_real_pair_cross_game_90_95", "cross-game within-ticket pair, both 90-95c (baseline)", lambda x: ~x.same_game & (x.price1 >= 0.90) & (x.price2 >= 0.90)),
        ("r2_real_pair_same_game_80_95_price_gap_le3", "same-game pair, both 80-95c, price gap <=3c", lambda x: x.same_game & ~x.same_market & x.band_both & ((x.price1 - x.price2).abs() <= 0.03)),
    ]
    def extra_from_hold(sel_fn):
        xh = phold[sel_fn(phold)].reset_index(drop=True) if len(phold) else pd.DataFrame()
        if len(xh) == 0:
            return {"hold_n": 0, "hold_hit": None, "hold_price": None, "hold_edge_pp": None, "hold_p": None, "hold_phi": None}
        xh = xh.copy()
        xh["emp_prod"] = xh.emp_prod.fillna(xh.hit1.mean() * xh.hit2.mean())
        sh = pair_stats(xh, "price_prod", "emp_prod", "cluster", "fold", 10)
        return {"hold_n": int(sh["n"]), "hold_hit": sh["both_hit"], "hold_price": sh["price_product"],
                "hold_edge_pp": sh["edge_vs_price_pp"], "hold_p": sh["p_vs_price"], "hold_phi": sh["phi"]}
    for rid, label, fn in pair_defs:
        xd = pdisc[fn(pdisc)].reset_index(drop=True) if len(pdisc) else pd.DataFrame()
        if len(xd) == 0:
            continue
        xd = xd.copy()
        xd["emp_prod"] = xd.emp_prod.fillna(xd.hit1.mean() * xd.hit2.mean())
        sd = pair_stats(xd, "price_prod", "emp_prod", "cluster", "fold", 10)
        pair_vars.append(make_pair_variant(rid, sd, "real", "pair", extra=extra_from_hold(fn) | {"label": label}))

    # DID same-game vs cross-game residual both 80-95 (bootstrap over dates)
    did_var = None
    sg = pdisc[pdisc.same_game & pdisc.band_both]
    cg = pdisc[~pdisc.same_game & pdisc.band_both]
    if len(sg) > 0 and len(cg) > 0:
        dates = sorted(set(sg.placed_date) | set(cg.placed_date))
        rows = []
        for dt in dates:
            a = sg[sg.placed_date == dt]; b = cg[cg.placed_date == dt]
            rows.append((dt, (a.both - a.price_prod).sum(), len(a),
                         (b.both - b.price_prod).sum(), len(b)))
        arr = np.array([[r[1], r[2], r[3], r[4]] for r in rows], dtype=float)
        n_sg = arr[:, 1].sum(); n_cg = arr[:, 3].sum()
        diff = arr[:, 0].sum() / n_sg - arr[:, 2].sum() / n_cg
        boots = []
        G = len(arr)
        for _ in range(3000):
            w = RNG.integers(0, G, G)
            b = arr[w]
            if b[:, 1].sum() == 0 or b[:, 3].sum() == 0:
                continue
            boots.append(b[:, 0].sum() / b[:, 1].sum() - b[:, 2].sum() / b[:, 3].sum())
        boots = np.array(boots)
        p_did = 2.0 * min(float((boots <= 0).mean()), float((boots >= 0).mean()))
        p_did = min(1.0, p_did)
        did_var = {
            "kind": "did", "family": "real", "rule": "r2_real_did_same_game_vs_cross_game_80_95",
            "label": "DID same-game minus cross-game price-product residual, both 80-95c",
            "disc_n": int(len(sg) + len(cg)), "disc_hit": sig4(sg.both.mean()),
            "disc_price": sig4(sg.price_prod.mean()),
            "disc_edge_pp": pct(diff), "disc_p": round(p_did, 6),
            "disc_z": None, "disc_clusters": int(G),
            "group_edges_pp": {"same_game": pct((sg.both - sg.price_prod).mean()),
                               "cross_game": pct((cg.both - cg.price_prod).mean())},
            "group_n": {"same_game": int(len(sg)), "cross_game": int(len(cg))},
            "valid_folds": 0, "same_sign_folds": 0, "fold_edges_pp": [],
            "hold_n": 0, "hold_hit": None, "hold_price": None, "hold_edge_pp": None, "hold_p": None,
        }

    # ticket / cluster all-hit checks (new slices)
    ticket_vars = []
    def ticket_stats(frame, mask, label, rid, fold_map, split):
        sub = frame[mask].reset_index(drop=True)
        tickets = sub.groupby("ticket").size()
        tickets = tickets[tickets >= 2].index.tolist()
        rows = []
        for t in tickets:
            x = sub[sub.ticket == t]
            if split == "all_cbb":
                if not bool(x.all_cbb_ticket.iloc[0]):
                    continue
            rows.append((t, x.placed_date.iloc[0], int((x.hit == 1).all()), float(np.prod(x.price.values)), len(x)))
        if not rows:
            return None
        df = pd.DataFrame(rows, columns=["ticket", "date", "win", "exp", "nlegs"])
        df["resid"] = df.win - df.exp
        test = cluster_mean_test(df.resid.values, df.date.values)
        return {"n": int(len(df)), "obs": int(df.win.sum()), "exp": sig4(df.exp.sum()),
                "ratio": sig4(df.win.sum() / df.exp.sum()) if df.exp.sum() > 0 else None,
                "resid_pp": pct(test["mean"]), "p": sig4(test["p"])}

    def cluster_stats(frame, mask, label, rid):
        sub = frame[mask].reset_index(drop=True)
        rows = []
        for (t, g), x in sub.groupby(["ticket", "game_key"]):
            if len(x) < 2:
                continue
            rows.append((t, g, x.placed_date.iloc[0], int((x.hit == 1).all()), float(np.prod(x.price.values)), len(x)))
        if not rows:
            return None
        df = pd.DataFrame(rows, columns=["ticket", "game", "date", "win", "exp", "nlegs"])
        df["resid"] = df.win - df.exp
        test = cluster_mean_test(df.resid.values, df.date.values)
        return {"n": int(len(df)), "obs": int(df.win.sum()), "exp": sig4(df.exp.sum()),
                "ratio": sig4(df.win.sum() / df.exp.sum()) if df.exp.sum() > 0 else None,
                "resid_pp": pct(test["mean"]), "p": sig4(test["p"])}

    def ticket_rows_stats(rows):
        if not rows:
            return None
        df = pd.DataFrame(rows, columns=["ticket", "date", "win", "exp", "nlegs"])
        df["resid"] = df.win - df.exp
        test = cluster_mean_test(df.resid.values, df.date.values)
        return {"n": int(len(df)), "obs": int(df.win.sum()), "exp": sig4(df.exp.sum()),
                "ratio": sig4(df.win.sum() / df.exp.sum()) if df.exp.sum() > 0 else None,
                "resid_pp": pct(test["mean"]), "p": sig4(test["p"])}

    def ticket_all_band_stats(frame, lo, hi):
        sub = frame[frame.all_cbb_ticket].reset_index(drop=True)
        rows = []
        for t, x in sub.groupby("ticket"):
            if len(x) >= 2 and x.price.between(lo, hi).all():
                rows.append((t, x.placed_date.iloc[0], int((x.hit == 1).all()), float(np.prod(x.price.values)), len(x)))
        return ticket_rows_stats(rows)

    def ticket_size_stats(frame, lo, hi):
        sub = frame[frame.all_cbb_ticket].reset_index(drop=True)
        rows = []
        for t, x in sub.groupby("ticket"):
            if lo <= len(x) <= hi:
                rows.append((t, x.placed_date.iloc[0], int((x.hit == 1).all()), float(np.prod(x.price.values)), len(x)))
        return ticket_rows_stats(rows)

    def cluster_all_band_stats(frame, lo, hi):
        rows = []
        for (t, g), x in frame.groupby(["ticket", "game_key"]):
            if len(x) >= 2 and x.price.between(lo, hi).all():
                rows.append((t, g, x.placed_date.iloc[0], int((x.hit == 1).all()), float(np.prod(x.price.values)), len(x)))
        if not rows:
            return None
        df = pd.DataFrame(rows, columns=["ticket", "game", "date", "win", "exp", "nlegs"])
        df["resid"] = df.win - df.exp
        test = cluster_mean_test(df.resid.values, df.date.values)
        return {"n": int(len(df)), "obs": int(df.win.sum()), "exp": sig4(df.exp.sum()),
                "ratio": sig4(df.win.sum() / df.exp.sum()) if df.exp.sum() > 0 else None,
                "resid_pp": pct(test["mean"]), "p": sig4(test["p"])}

    for rid, label, sd, sh in [
        ("r2_real_ticket_allcbb_ge2_85_95", "all-NCAAB ticket >=2 legs, all legs 85-95c",
         ticket_all_band_stats(disc, 0.85, 0.95), ticket_all_band_stats(hold, 0.85, 0.95)),
        ("r2_real_ticket_allcbb_ge2_size_2_4", "all-NCAAB ticket >=2 legs, ticket size 2-4",
         ticket_size_stats(disc, 2, 4), ticket_size_stats(hold, 2, 4)),
        ("r2_real_cluster_samegame_ge2_80_95", "same-game NCAAB cluster >=2 legs, all legs 80-95c",
         cluster_all_band_stats(disc, 0.80, 0.95), cluster_all_band_stats(hold, 0.80, 0.95)),
    ]:
        if sd is None:
            continue
        ticket_vars.append({
            "kind": "ticket_cluster", "family": "real_ticket", "rule": rid, "label": label,
            "disc_n": sd["n"], "disc_hit": round(sd["ratio"], 5) if sd["ratio"] is not None else None,
            "disc_price": sd["exp"], "disc_edge_pp": sd["resid_pp"], "disc_p": sd["p"],
            "disc_obs": sd["obs"], "disc_exp": sd["exp"],
            "valid_folds": 0, "same_sign_folds": 0,
            "hold_n": sh["n"] if sh else 0,
            "hold_hit": round(sh["ratio"], 5) if sh and sh["ratio"] is not None else None,
            "hold_price": sh["exp"] if sh else None,
            "hold_edge_pp": sh["resid_pp"] if sh else None,
            "hold_p": sh["p"] if sh else None,
            "hold_obs": sh["obs"] if sh else None,
            "hold_exp": sh["exp"] if sh else None,
        })

    # red-team paired/matched controls for no-partner and same-game-partner legs (discovery 80-95c)
    rt_vars = []
    def paired_within_ticket(dsub, treated_mask, rid, label):
        x = dsub[dsub.price.between(0.80, 0.95)].copy()
        x["resid"] = x.hit - x.price
        rows = []
        for t, g in x.groupby("ticket"):
            tr = g[treated_mask(g)]
            ct = g[~treated_mask(g)]
            if len(tr) == 0 or len(ct) == 0:
                continue
            rows.append((t, g.placed_date.iloc[0], float(tr.resid.mean() - ct.resid.mean()),
                         len(tr), len(ct)))
        if not rows:
            return None
        df = pd.DataFrame(rows, columns=["ticket", "date", "diff", "n_tr", "n_ct"])
        test = cluster_mean_test(df["diff"].values, df.date.values)
        fe, vf = fold_edges(df.assign(_e=df["diff"]), "_e", "date", 5)
        # date fold assignment
        df["fold"] = df.date.map(assign_chunks_by_count(dsub.loc[dsub.price.between(0.80, 0.95), "placed_date"], 3))
        fe, vf = fold_edges(df.assign(_e=df["diff"]), "_e", "fold", 5)
        return {
            "kind": "redteam_paired", "family": "real", "rule": rid, "label": label,
            "disc_n": int(len(df)), "disc_hit": None, "disc_price": None,
            "disc_edge_pp": pct(test["mean"]), "disc_p": sig4(test["p"]),
            "disc_z": sig4(test["z"]), "disc_clusters": int(test["n_clusters"]),
            "disc_mean_treated_legs": sig4(df.n_tr.mean()), "disc_mean_control_legs": sig4(df.n_ct.mean()),
            "valid_folds": int(vf), "same_sign_folds": int(sum(1 for e in fe if test["mean"] is not None and np.sign(e) == np.sign(test["mean"]))),
            "fold_edges_pp": [pct(e) for e in fe],
            "hold_n": 0, "hold_hit": None, "hold_price": None, "hold_edge_pp": None, "hold_p": None,
        }

    def matched_diff(dsub, treated_mask, rid, label):
        x = dsub[dsub.price.between(0.80, 0.95)].copy()
        x["resid"] = x.hit - x.price
        x["pb"] = (x.price * 20).round() / 20
        x["tsb"] = pd.cut(x.ticket_cbb_size, bins=[0, 1, 4, 9, 100], labels=["1", "2-4", "5-9", "10+"], right=True)
        keys = ["placed_date", "mtype2", "side", "pb", "tsb"]
        tr = x[treated_mask(x)]
        ct = x[~treated_mask(x)]
        if len(tr) == 0 or len(ct) == 0:
            return None
        ct_mean = ct.groupby(keys)["resid"].agg(["mean", "count"]).reset_index()
        m = tr.merge(ct_mean, on=keys, how="inner")
        if len(m) == 0:
            return None
        m["diff"] = m.resid - m["mean"]
        test = cluster_mean_test(m["diff"].values, m.placed_date.values)
        fold_map = assign_chunks_by_count(dsub.loc[dsub.price.between(0.80, 0.95), "placed_date"], 3)
        m["fold"] = m.placed_date.map(fold_map)
        fe, vf = fold_edges(m.assign(_e=m["diff"]), "_e", "fold", 5)
        return {
            "kind": "redteam_matched", "family": "real", "rule": rid, "label": label,
            "disc_n": int(len(m)), "disc_hit": None, "disc_price": None,
            "disc_edge_pp": pct(test["mean"]), "disc_p": sig4(test["p"]),
            "disc_z": sig4(test["z"]), "disc_clusters": int(test["n_clusters"]),
            "matched_controls_mean": sig4(m["mean"].mean()),
            "valid_folds": int(vf), "same_sign_folds": int(sum(1 for e in fe if test["mean"] is not None and np.sign(e) == np.sign(test["mean"]))),
            "fold_edges_pp": [pct(e) for e in fe],
            "hold_n": 0, "hold_hit": None, "hold_price": None, "hold_edge_pp": None, "hold_p": None,
        }

    v = paired_within_ticket(disc, lambda g: ~g.has_samegame_partner, "r2_rt_no_partner_within_ticket",
                             "RED-TEAM no-same-game-partner: within-ticket paired diff vs partner legs")
    if v: rt_vars.append(v)
    v = matched_diff(disc, lambda g: ~g.has_samegame_partner, "r2_rt_no_partner_matched",
                     "RED-TEAM no-same-game-partner: exact-matched control diff (date/mtype/side/price/ticketsize)")
    if v: rt_vars.append(v)
    v = matched_diff(disc, lambda g: g.has_samegame_partner, "r2_rt_samegame_partner_matched",
                     "RED-TEAM same-game-partner: exact-matched control diff (date/mtype/side/price/ticketsize)")
    if v: rt_vars.append(v)
    if did_var: rt_vars.append(did_var)
    return c, meta, leg_vars, pair_vars, ticket_vars, rt_vars

# ================================================================== 4. PREHOLDOUT REAL LEGS JSONL (new extract)
def preholdout_r2():
    rows = []
    with open(os.path.join(INP, "real_legs_preholdout.jsonl")) as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("sport") == "cbb":
                rows.append(r)
    d = pd.DataFrame(rows)
    d["hit"] = (d["result"] == "hit").astype(int)
    d["ask"] = d["ask"].astype(float)
    d["date"] = d["date"].astype(str)
    # missing event_id must never join two legs as same-game
    d["event_key"] = [str(v) if (v is not None and str(v) != "" and str(v) != "nan") else f"__MISSING_{i}" for i, v in enumerate(d["event_id"])]
    d["ticket"] = d["combo"].astype(str)
    d["line_num"] = pd.to_numeric(d["line"], errors="coerce")
    # ticker suffix team for spread
    def suf_team(r):
        t = str(r["ticker"])
        parts = t.split("-")
        suf = parts[-1]
        if r["market"] == "KXNCAAMBSPREAD":
            m = re.match(r"^([A-Za-z]+)(\d+(?:\.\d+)?)$", suf)
            if m:
                return m.group(1)
        if r["market"] == "KXNCAAMBGAME":
            return suf
        return None
    d["suf_team"] = d.apply(suf_team, axis=1)
    # pairs within ticket
    recs = []
    for t, g in d.groupby("ticket"):
        idx = list(g.index)
        for a, b in itertools.combinations(idx, 2):
            ra, rb = d.loc[a], d.loc[b]
            recs.append((t, ra.date, ra.event_key, rb.event_key,
                         ra.market, rb.market, ra.side, rb.side,
                         ra.line_num, rb.line_num, ra.suf_team, rb.suf_team,
                         int(ra.hit), int(rb.hit), float(ra.ask), float(rb.ask)))
    p = pd.DataFrame(recs, columns=["ticket", "date", "ev1", "ev2", "mkt1", "mkt2", "side1", "side2",
                                    "line1", "line2", "team1", "team2", "hit1", "hit2", "ask1", "ask2"])
    p["both"] = p.hit1 * p.hit2
    p["price_prod"] = p.ask1 * p.ask2
    p["same_game"] = p.ev1 == p.ev2
    p["same_market"] = p.mkt1 == p.mkt2
    p["same_side"] = p.side1 == p.side2
    p["same_team"] = p.team1 == p.team2
    p["combo"] = ["+".join(sorted([x, y])) for x, y in zip(p.mkt1, p.mkt2)]
    p["line_gap"] = (p.line1 - p.line2).abs()
    p["band_both"] = p.ask1.between(0.80, 0.95) & p.ask2.between(0.80, 0.95)
    p["band85_both"] = p.ask1.between(0.85, 0.95) & p.ask2.between(0.85, 0.95)
    p["cluster"] = np.where(p.same_game, p.ev1, p.date)
    p["fold"] = p.date.map(assign_chunks_by_count(d.date, 4))
    p["emp_prod"] = p.hit1.mean() * p.hit2.mean()

    meta = {
        "n_legs": int(len(d)), "n_tickets": int(d.ticket.nunique()), "n_events": int(d.event_key.nunique()),
        "dates": sorted(d.date.unique().tolist()),
        "markets": d.market.value_counts().to_dict(),
        "result_counts": d.result.value_counts().to_dict(),
        "ticket_won_values": d.ticket_won.value_counts(dropna=False).to_dict() if "ticket_won" in d else {},
        "n_pairs": int(len(p)), "n_same_game_pairs": int(p.same_game.sum()),
        "overlap_tickets_with_real_distinct": 74,
        "holdout_rows_ge_2026_12_28": 0,
        "note": "Preholdout real-ticket legs extract (Dec 2-21). ticket_won is False for all rows (loss-conditioned extract): use for correlation contrasts only, not marginal calibration or all-hit claims.",
    }
    vars_ = []
    def add(rid, label, mask, cluster_col="cluster"):
        x = p[mask].copy()
        if len(x) == 0:
            return
        x["emp_prod"] = x.hit1.mean() * x.hit2.mean()
        x["cluster2"] = x[cluster_col]
        st = pair_stats(x, "price_prod", "emp_prod", "cluster2", "fold", 10)
        vars_.append(make_pair_variant(rid, st, "preholdout", "pair",
                                        extra={"label": label, "fold_design": "date_chunks_4 (10 dates)",
                                               "sample_note": "loss-conditioned preholdout extract; descriptive only"}))
    sg = p.same_game
    add("r2_pre_same_game_all", "preholdout same-game pair all prices", sg)
    add("r2_pre_same_game_80_95", "preholdout same-game pair both 80-95c", sg & p.band_both)
    add("r2_pre_same_game_85_95", "preholdout same-game pair both 85-95c", sg & p.band85_both)
    add("r2_pre_same_game_same_market_all", "preholdout same-game same-market pair all", sg & p.same_market)
    add("r2_pre_total_total_same_side", "preholdout Total+Total same-side", sg & (p.combo == "KXNCAAMBTOTAL+KXNCAAMBTOTAL") & p.same_side)
    add("r2_pre_total_total_opp_side", "preholdout Total+Total opposite-side", sg & (p.combo == "KXNCAAMBTOTAL+KXNCAAMBTOTAL") & ~p.same_side)
    add("r2_pre_same_game_diff_market_all", "preholdout same-game diff-market pair all", sg & ~p.same_market)
    add("r2_pre_same_game_diff_market_same_side", "preholdout same-game diff-market pair same-side", sg & ~p.same_market & p.same_side)
    add("r2_pre_same_game_diff_market_opp_side", "preholdout same-game diff-market pair opposite-side", sg & ~p.same_market & ~p.same_side)
    add("r2_pre_spread_spread_same_team_same_side", "preholdout Spread+Spread same-team same-side (nested)",
        sg & (p.combo == "KXNCAAMBSPREAD+KXNCAAMBSPREAD") & p.same_team & p.same_side)
    add("r2_pre_same_game_diff_market_80_95", "preholdout same-game diff-market pair both 80-95c", sg & ~p.same_market & p.band_both)
    add("r2_pre_same_game_total_total_same_side_gap_le4", "preholdout Total+Total same-side line gap <=4",
        sg & (p.combo == "KXNCAAMBTOTAL+KXNCAAMBTOTAL") & p.same_side & (p.line_gap <= 4))
    add("r2_pre_same_game_total_total_same_side_gap_gt4", "preholdout Total+Total same-side line gap >4",
        sg & (p.combo == "KXNCAAMBTOTAL+KXNCAAMBTOTAL") & p.same_side & (p.line_gap > 4))
    add("r2_pre_cross_game_80_95_baseline", "preholdout cross-game within-ticket pair both 80-95c (baseline)",
        ~sg & p.band_both, cluster_col="date")
    # DID same-game vs cross-game both 80-95 (bootstrap over dates)
    sgb = p[sg & p.band_both]; cgb = p[~sg & p.band_both]
    if len(sgb) > 0 and len(cgb) > 0:
        dates = sorted(set(sgb.date) | set(cgb.date))
        rows2 = []
        for dt in dates:
            a = sgb[sgb.date == dt]; b = cgb[cgb.date == dt]
            rows2.append((dt, (a.both - a.price_prod).sum(), len(a),
                          (b.both - b.price_prod).sum(), len(b)))
        arr = np.array([[r[1], r[2], r[3], r[4]] for r in rows2], dtype=float)
        G = len(arr)
        diff = arr[:, 0].sum() / arr[:, 1].sum() - arr[:, 2].sum() / arr[:, 3].sum()
        boots = []
        for _ in range(3000):
            w = RNG.integers(0, G, G); b = arr[w]
            if b[:, 1].sum() == 0 or b[:, 3].sum() == 0:
                continue
            boots.append(b[:, 0].sum() / b[:, 1].sum() - b[:, 2].sum() / b[:, 3].sum())
        boots = np.array(boots)
        p_did = min(1.0, 2.0 * min(float((boots <= 0).mean()), float((boots >= 0).mean())))
        vars_.append({
            "kind": "did", "family": "preholdout",
            "rule": "r2_pre_did_same_game_vs_cross_game_80_95",
            "label": "preholdout DID same-game minus cross-game residual, both 80-95c",
            "disc_n": int(len(sgb) + len(cgb)), "disc_hit": sig4(sgb.both.mean()),
            "disc_price": sig4(sgb.price_prod.mean()), "disc_edge_pp": pct(diff),
            "disc_p": round(p_did, 6), "disc_z": None, "disc_clusters": int(G),
            "group_edges_pp": {"same_game": pct((sgb.both - sgb.price_prod).mean()),
                               "cross_game": pct((cgb.both - cgb.price_prod).mean())},
            "group_n": {"same_game": int(len(sgb)), "cross_game": int(len(cgb))},
            "valid_folds": 0, "same_sign_folds": 0, "fold_edges_pp": [],
            "hold_n": 0, "hold_hit": None, "hold_price": None, "hold_edge_pp": None, "hold_p": None,
        })
    return meta, vars_

# ================================================================== main
def main():
    res = {}
    ledger = []
    res["report_id"] = "00_FBQ-GB200-020-R2_ncaab_D_corr"
    res["lane"] = "GB200-020 NCAAB D_correlation refill pass 2"
    res["prior_report"] = "research/gb200_zero_miss/lane_reports/GB200-020-R1.md"

    # Kalshi
    kc, kmeta, kleg, kpair, kdiag = kalshi_r2()
    res["kalshi_meta"] = kmeta
    res["kalshi_leg_variants"] = kleg
    res["kalshi_pair_variants"] = kpair
    res["kalshi_redteam_diagnostics"] = kdiag
    ledger.extend(kleg); ledger.extend(kpair)

    # FS historical
    fmeta, fvars, fdiag = fs_r2()
    res["fs_meta"] = fmeta
    res["fs_variants"] = fvars
    res["fs_redteam_diagnostics"] = fdiag
    ledger.extend(fvars)

    # real distinct
    rc, rmeta, rleg, rpair, rtix, rrt = real_r2()
    res["real_meta"] = rmeta
    res["real_leg_variants"] = rleg
    res["real_pair_variants"] = rpair
    res["real_ticket_variants"] = rtix
    res["real_redteam_variants"] = rrt
    ledger.extend(rleg); ledger.extend(rpair); ledger.extend(rtix); ledger.extend(rrt)

    # preholdout jsonl
    pmeta, pvars = preholdout_r2()
    res["preholdout_meta"] = pmeta
    res["preholdout_variants"] = pvars
    ledger.extend(pvars)

    # BH + Bonferroni across all new variants with a discovery p
    pidx = []
    for i, v in enumerate(ledger):
        pv = v.get("disc_p")
        if pv is not None:
            try:
                pv = float(pv)
            except Exception:
                pv = None
        if pv is not None and not math.isnan(pv):
            pidx.append((i, pv))
    m_total = len(ledger)
    m_test = len(pidx)
    if pidx:
        ps = np.array([p for _, p in pidx], dtype=float)
        order = np.argsort(ps)
        ranked = ps[order]
        q = np.empty_like(ranked)
        prev = 1.0
        for rank in range(len(ranked), 0, -1):
            val = min(prev, ranked[rank - 1] * m_test / rank)
            q[rank - 1] = val
            prev = val
        qmap = {pidx[idx][0]: float(q[pos]) for pos, idx in enumerate(order)}
        for i, v in enumerate(ledger):
            if i in qmap:
                v["bh_q_global"] = round(min(1.0, qmap[i]), 6)
                pv = float(v["disc_p"])
                v["bonferroni_p_global"] = round(min(1.0, pv * m_test), 6)
            else:
                v["bh_q_global"] = None
                v["bonferroni_p_global"] = None

    # verdicts
    def set_verdict(v):
        fam = v.get("family")
        dn = v.get("disc_n", 0) or 0
        pv = v.get("disc_p")
        qv = v.get("bh_q_global")
        vf = v.get("valid_folds", 0) or 0
        ss = v.get("same_sign_folds", 0) or 0
        if fam in ("real", "real_ticket"):
            hn = v.get("hold_n", 0) or 0
        else:
            hn = 0
        if fam == "preholdout":
            if dn < 30 or pv is None:
                v["verdict"] = "INCONCLUSIVE"; v["verdict_note"] = "small discovery n / no test; loss-conditioned preholdout extract"
            elif qv is not None and qv > 0.10:
                v["verdict"] = "NOT CONFIRMED"; v["verdict_note"] = "BH q>0.10; preholdout extract"
            elif vf < 2 or ss < vf:
                v["verdict"] = "NOT CONFIRMED"; v["verdict_note"] = "fails fold replication; preholdout extract"
            else:
                v["verdict"] = "INCONCLUSIVE"; v["verdict_note"] = "loss-conditioned preholdout extract, no 2026-12-28+ holdout coverage"
            return
        if dn < 30 or pv is None:
            v["verdict"] = "INCONCLUSIVE"; v["verdict_note"] = "discovery n<30 / no test"
            return
        if qv is not None and qv > 0.10:
            v["verdict"] = "NOT CONFIRMED"; v["verdict_note"] = "BH q>0.10"
            return
        # BH pass
        if v.get("kind") == "did" or v.get("kind") in ("redteam_paired", "redteam_matched"):
            v["verdict"] = "INCONCLUSIVE"; v["verdict_note"] = "BH pass; red-team contrast, no holdout paired coverage (hold n<20)"
            return
        if vf < 2:
            v["verdict"] = "INCONCLUSIVE"; v["verdict_note"] = "BH pass but insufficient fold coverage"
            return
        if ss < vf:
            v["verdict"] = "NOT CONFIRMED"; v["verdict_note"] = "BH pass but fails chronological fold replication"
            return
        if fam not in ("real", "real_ticket"):
            v["verdict"] = "INCONCLUSIVE"; v["verdict_note"] = "BH pass + folds same sign; no 2026-12-28+ holdout rows in extract"
            return
        if fam == "real_ticket":
            v["verdict"] = "INCONCLUSIVE"; v["verdict_note"] = "BH pass + folds; descriptive all-hit ticket/cluster check, small holdout"
            return
        if hn < 20:
            v["verdict"] = "INCONCLUSIVE"; v["verdict_note"] = "BH pass + folds same sign; holdout n<20"
            return
        de = v.get("disc_edge_pp"); he = v.get("hold_edge_pp")
        if de is None or he is None:
            v["verdict"] = "INCONCLUSIVE"; v["verdict_note"] = "holdout edge missing"
            return
        if np.sign(he) == np.sign(de):
            v["verdict"] = "CONFIRMED"; v["verdict_note"] = "BH q<=0.10 + folds same sign + holdout n>=20 same sign"
        else:
            v["verdict"] = "NOT CONFIRMED"; v["verdict_note"] = "holdout sign reversed"
    for v in ledger:
        set_verdict(v)

    summary = {
        "n_variants_total": int(m_total),
        "n_variants_with_test": int(m_test),
        "by_family": {}, "by_verdict": {}, "by_kind": {},
        "bh_pass_q10": int(sum(1 for v in ledger if v.get("bh_q_global") is not None and v["bh_q_global"] <= 0.10)),
        "bonferroni_pass_p10": int(sum(1 for v in ledger if v.get("bonferroni_p_global") is not None and v["bonferroni_p_global"] <= 0.10)),
        "bonferroni_pass_p05": int(sum(1 for v in ledger if v.get("bonferroni_p_global") is not None and v["bonferroni_p_global"] <= 0.05)),
        "cumulative_with_r1": int(m_total + 48),
    }
    for v in ledger:
        summary["by_family"][v["family"]] = summary["by_family"].get(v["family"], 0) + 1
        summary["by_kind"][v.get("kind", "NA")] = summary["by_kind"].get(v.get("kind", "NA"), 0) + 1
        summary["by_verdict"][v["verdict"]] = summary["by_verdict"].get(v["verdict"], 0) + 1
    res["ledger_summary"] = summary

    with open(os.path.join(OUT, "dcorr_r2_result.json"), "w") as f:
        json.dump(res, f, indent=1, default=str)
    with open(os.path.join(OUT, "dcorr_r2_ledger.jsonl"), "w") as f:
        for v in ledger:
            f.write(json.dumps(v, default=str) + "\n")

    # concise print
    print("== GB200-020-R2 D_correlation NCAAB ==")
    print("ledger summary:", summary)
    print("kalshi meta:", {k: kmeta[k] for k in ("n_legs", "n_dates", "date_min", "date_max", "holdout_rows_ge_2026_12_28")})
    print("fs meta:", {k: fmeta[k] for k in ("n_legs", "n_games", "n_same_game_pairs")})
    print("real meta:", {k: rmeta[k] for k in ("disc_n_legs", "hold_n_legs", "hold_max_legs_per_ticket_game")})
    print("preholdout meta:", {k: pmeta[k] for k in ("n_legs", "n_tickets", "n_pairs", "n_same_game_pairs")})
    print("-- KALSHI LEGS --")
    for v in kleg:
        print(f"{v['rule'][:38]:38s} n={v['disc_n']:5d} hit={v['disc_hit']} pr={v['disc_price']} edge={v['disc_edge_pp']} p={v['disc_p']} q={v.get('bh_q_global')} folds={v['same_sign_folds']}/{v['valid_folds']} | {v['verdict']}")
    print("-- KALSHI PAIRS --")
    for v in kpair:
        print(f"{v['rule'][:48]:48s} n={v['disc_n']:6d} both={v['disc_hit']} pr={v['disc_price']} emp={v['disc_emp_price']} edge={v['disc_edge_pp']} corr={v['disc_edge_emp_pp']} p={v['disc_p']} q={v.get('bh_q_global')} folds={v['same_sign_folds']}/{v['valid_folds']} | {v['verdict']}")
    print("-- KALSHI REDTEAM DIAG --")
    for k, v in kdiag.items(): print(k, v)
    print("-- FS --")
    for v in fvars:
        print(f"{v['rule'][:48]:48s} n={v['disc_n']:6d} both={v['disc_hit']} fair={v['disc_price']} emp={v['disc_emp_price']} edge={v['disc_edge_pp']} corr={v['disc_edge_emp_pp']} p={v['disc_p']} q={v.get('bh_q_global')} folds={v['same_sign_folds']}/{v['valid_folds']} | {v['verdict']}")
    print("-- REAL LEGS --")
    for v in rleg:
        print(f"{v['rule'][:50]:50s} dn={v['disc_n']} hit={v['disc_hit']} pr={v['disc_price']} edge={v['disc_edge_pp']} p={v['disc_p']} q={v.get('bh_q_global')} folds={v['same_sign_folds']}/{v['valid_folds']} hn={v['hold_n']} hedge={v['hold_edge_pp']} | {v['verdict']}")
    print("-- REAL PAIRS --")
    for v in rpair:
        print(f"{v['rule'][:52]:52s} dn={v['disc_n']} both={v['disc_hit']} pr={v['disc_price']} edge={v['disc_edge_pp']} corr={v['disc_edge_emp_pp']} p={v['disc_p']} q={v.get('bh_q_global')} folds={v['same_sign_folds']}/{v['valid_folds']} hn={v['hold_n']} hedge={v['hold_edge_pp']} | {v['verdict']}")
    print("-- REAL TICKETS --")
    for v in rtix:
        print(f"{v['rule'][:50]:50s} dn={v['disc_n']} ratio={v['disc_hit']} resid={v['disc_edge_pp']} p={v['disc_p']} hn={v['hold_n']} hratio={v['hold_hit']} hresid={v['hold_edge_pp']} | {v['verdict']}")
    print("-- REAL REDTEAM --")
    for v in rrt:
        print(f"{v['rule'][:52]:52s} n={v['disc_n']} effect={v['disc_edge_pp']} p={v['disc_p']} q={v.get('bh_q_global')} folds={v['same_sign_folds']}/{v['valid_folds']} | {v['verdict']}")
    print("-- PREHOLDOUT --")
    for v in pvars:
        print(f"{v['rule'][:52]:52s} n={v['disc_n']:5d} both={v.get('disc_hit')} pr={v.get('disc_price')} emp={v.get('disc_emp_price')} edge={v['disc_edge_pp']} corr={v.get('disc_edge_emp_pp')} p={v['disc_p']} q={v.get('bh_q_global')} folds={v['same_sign_folds']}/{v['valid_folds']} | {v['verdict']}")

if __name__ == "__main__":
    main()

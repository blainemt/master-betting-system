#!/usr/bin/env python3
"""GB200-020-R3 NCAAB D_correlation refill pass 3.
Read-only analysis of derived extracts in research/gb200_zero_miss/inputs/.
NEW variants + red-team of R1/R2 candidates. No DB access, no sports pooling.
Writes compact JSON + JSONL ledger only (no raw prediction dumps).
"""
import json, math, os, re, itertools
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

BASE = "/workspace/master-betting"
INP = os.path.join(BASE, "research/gb200_zero_miss/inputs")
OUT = os.path.join(BASE, "research/freebuff_runs/GB200-020-R3_ncaab_dcorr_work")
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
        "hold_n": 0, "hold_hit": None, "hold_price": None, "hold_edge_pp": None, "hold_p": None,
    }
    if extra:
        v.update(extra)
    return v


# ============================================================ KALSHI 85-95c NCAAB
def kalshi_r3():
    k = pd.read_csv(os.path.join(INP, "kalshi_legs_85_95.csv.gz"))
    c = k[k.sport == "NCAAB"].copy()
    n_raw = len(c)
    c = c.drop_duplicates(subset=["kalshi_ticker", "side"]).reset_index(drop=True)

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
    c["fold_all"] = c.date.map(assign_chunks_by_count(c.date, 4))
    main_mask = c.date >= "2026-11-01"
    main_map = assign_chunks_by_count(c.loc[main_mask, "date"], 4)
    c["fold_main"] = c.date.map(main_map).fillna("PRE")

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
    p["mean_line"] = (p.line1 + p.line2) / 2.0
    p["min_ask"] = np.minimum(p.ask1, p.ask2)
    p["max_ask"] = np.maximum(p.ask1, p.ask2)
    p["max_q"] = np.maximum(p.q1, p.q2)
    p["min_q"] = np.minimum(p.q1, p.q2)

    meta = {
        "n_raw": int(n_raw), "n_legs": int(len(c)), "n_dates": int(c.date.nunique()),
        "date_min": c.date.min(), "date_max": c.date.max(),
        "n_games": int(c.game.nunique()),
        "season_counts": c.season.value_counts().to_dict(),
        "holdout_rows_ge_2026_12_28": int((c.date >= "2026-12-28").sum()),
        "n_pairs_total": int(len(p)), "n_pairs_main": int(p.main.sum()),
        "stat_family": c.stat_family.value_counts().to_dict(),
        "note": "Real Kalshi asks 0.85-0.95; file ends 2026-12-23; no 2026-12-28+ holdout rows.",
    }

    main = p.main
    tt = main & (p.combo == "Total+Total") & p.same_side & ~p.same_ticker
    tto = main & (p.combo == "Total+Total") & ~p.same_side & ~p.same_ticker
    ss = main & (p.combo == "Spread+Spread") & p.same_team & p.same_side & ~p.same_ticker
    defs = [
        # TT same-side gap buckets (R2 tested <=4 / >4 only)
        ("r3_k_tt_same_gap1", "Total+Total same-side, line gap ==1", tt & (p.line_gap == 1)),
        ("r3_k_tt_same_gap2", "Total+Total same-side, line gap ==2", tt & (p.line_gap == 2)),
        ("r3_k_tt_same_gap3", "Total+Total same-side, line gap ==3", tt & (p.line_gap == 3)),
        ("r3_k_tt_same_gap5_8", "Total+Total same-side, line gap 5-8", tt & p.line_gap.between(5, 8)),
        ("r3_k_tt_same_gap_gt8", "Total+Total same-side, line gap >8", tt & (p.line_gap > 8)),
        ("r3_k_tt_same_gap_le2", "Total+Total same-side, line gap <=2 (near-identical lines)", tt & (p.line_gap <= 2)),
        ("r3_k_tt_same_gap6_10", "Total+Total same-side, line gap 6-10", tt & p.line_gap.between(6, 10)),
        # TT same-side price-band / timing / total-level slices
        ("r3_k_tt_same_mixed_band", "Total+Total same-side, one leg <90c and one >=90c", tt & (p.min_ask < 0.90) & (p.max_ask >= 0.90)),
        ("r3_k_tt_same_both_ge93", "Total+Total same-side, both legs >=93c", tt & (p.min_ask >= 0.93)),
        ("r3_k_tt_same_both_q_le30", "Total+Total same-side, both quotes <=30 min before start", tt & (p.max_q <= 30)),
        ("r3_k_tt_same_q_equal", "Total+Total same-side, same quote time (q1==q2)", tt & (p.q1 == p.q2)),
        ("r3_k_tt_same_q_diff", "Total+Total same-side, different quote times (q1!=q2)", tt & (p.q1 != p.q2)),
        ("r3_k_tt_same_meanline_ge150", "Total+Total same-side, mean total line >=150", tt & (p.mean_line >= 150)),
        ("r3_k_tt_same_meanline_lt140", "Total+Total same-side, mean total line <140", tt & (p.mean_line < 140)),
        # TT opposite-side different-line gap (R2 only >4 aggregate)
        ("r3_k_tt_opp_gap5_10", "Total+Total opposite-side, line gap 5-10", tto & p.line_gap.between(5, 10)),
        ("r3_k_tt_opp_gap_gt10", "Total+Total opposite-side, line gap >10", tto & (p.line_gap > 10)),
        # Spread+Spread same-team same-side slices
        ("r3_k_ss_same_team_same_gap_le3", "Spread+Spread same-team same-side, line gap <=3", ss & (p.line_gap <= 3)),
        ("r3_k_ss_same_team_same_gap4", "Spread+Spread same-team same-side, line gap ==4", ss & (p.line_gap == 4)),
        ("r3_k_ss_same_team_same_gap_ge5", "Spread+Spread same-team same-side, line gap >=5", ss & (p.line_gap >= 5)),
        ("r3_k_ss_same_team_same_side_no", "Spread+Spread same-team same-side, both side NO", ss & (p.side1 == "no")),
        ("r3_k_ss_same_team_same_side_yes", "Spread+Spread same-team same-side, both side YES", ss & (p.side1 == "yes")),
        ("r3_k_ss_same_team_same_both_90_95", "Spread+Spread same-team same-side, both 90-95c", ss & (p.min_ask >= 0.90)),
        ("r3_k_ss_same_team_same_both_85_90", "Spread+Spread same-team same-side, both 85-90c", ss & (p.max_ask < 0.90)),
    ]
    pair_vars = []
    def run_pair(rid, label, mask, use_main=True):
        x = p[mask].copy()
        if len(x) == 0:
            return None
        x["cluster"] = x.game
        x["emp_prod"] = x.hit1.mean() * x.hit2.mean()
        foldcol = "fold_main" if use_main else "fold_all"
        st = pair_stats(x, "price_prod", "emp_prod", "cluster", foldcol, 20)
        v = make_pair_variant(rid, st, "kalshi", "pair", extra={"label": label, "fold_design": "main_2026-27_4_folds" if use_main else "all_dates_4_folds"})
        pair_vars.append(v)
    for rid, label, mask in defs:
        run_pair(rid, label, mask, True)

    # red-team diagnostics
    diag = {}
    def loo_diag(x, col="both", price="price_prod"):
        if len(x) == 0:
            return None
        x = x.copy()
        x["res"] = x[col] - x[price]
        by = x.groupby("date")["res"].agg(["sum", "count"])
        tot_s, tot_n = by["sum"].sum(), by["count"].sum()
        full = tot_s / tot_n
        vals = []
        for dt, r in by.iterrows():
            if tot_n - r["count"] >= 20:
                vals.append((tot_s - r["sum"]) / (tot_n - r["count"]))
        pos = sum(1 for v in vals if np.sign(v) == np.sign(full))
        return {"full_pp": pct(full), "loo_min_pp": pct(min(vals)) if vals else None,
                "loo_max_pp": pct(max(vals)) if vals else None,
                "loo_same_sign": f"{pos}/{len(vals)}",
                "date_edges_same_sign": f"{int((np.sign(by['sum']/by['count'])==np.sign(full)).sum())}/{len(by)}"}
    x = p[tt].copy(); x["cluster"] = x.game
    x["emp_prod"] = x.hit1.mean() * x.hit2.mean()
    st = pair_stats(x, "price_prod", "emp_prod", "cluster", "fold_main", 20)
    diag["tt_same_side_main"] = {
        "pair_stats": st, "loo": loo_diag(x),
        "fold_edges_pp": st["fold_edges_pp"],
    }
    for name, mask in [("gap_le2", tt & (p.line_gap <= 2)), ("gap3", tt & (p.line_gap == 3)),
                       ("gap4", tt & (p.line_gap == 4)), ("gap5_8", tt & p.line_gap.between(5, 8)),
                       ("gap_gt8", tt & (p.line_gap > 8))]:
        diag[f"tt_same_{name}"] = loo_diag(p[mask])
    diag["ss_same_team_same_side_loo"] = loo_diag(p[ss])
    # ML+ML redundant LOO red-team of R2
    mlml = main & (p.combo == "ML+ML") & (p.t1 != p.t2) & (p.side1 != p.side2)
    diag["ml_ml_redundant_loo"] = loo_diag(p[mlml])
    return meta, pair_vars, diag


# ============================================================ FS HISTORICAL
def fs_r3():
    cols = ["sport", "season", "date", "gid", "market", "side", "line", "alt_dist",
            "ask", "fair", "hit", "price_source", "f_neutral", "f_is_conf"]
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
                         ra.market, ra.side, int(ra.hit), float(ra.ask), float(ra.fair), float(ra.line),
                         bool(ra.f_neutral), bool(ra.f_is_conf),
                         rb.market, rb.side, int(rb.hit), float(rb.ask), float(rb.fair), float(rb.line),
                         bool(rb.f_neutral), bool(rb.f_is_conf)))
    p = pd.DataFrame(recs, columns=[
        "season", "gid", "date", "mkt1", "side1", "hit1", "ask1", "fair1", "line1", "neutral1", "conf1",
        "mkt2", "side2", "hit2", "ask2", "fair2", "line2", "neutral2", "conf2"])
    p["both"] = p.hit1 * p.hit2
    p["fair_prod"] = p.fair1 * p.fair2
    p["ask_prod"] = p.ask1 * p.ask2
    p["emp_prod"] = [q[(s, m1, s1)] * q[(s, m2, s2)] for s, m1, s1, m2, s2 in
                     zip(p.season, p.mkt1, p.side1, p.mkt2, p.side2)]
    p["fold"] = p.date.map(fm)
    p["cluster"] = p.gid
    p["combo"] = ["+".join(sorted([x, y])) for x, y in zip(p.mkt1, p.mkt2)]
    p["same_side"] = p.side1 == p.side2
    is_ml1 = p.mkt1 == "moneyline"
    p["ml_side"] = np.where(is_ml1, p.side1, p.side2)
    p["ml_fair"] = np.where(is_ml1, p.fair1, p.fair2)
    p["other_side"] = np.where(is_ml1, p.side2, p.side1)
    p["ml_other_same_side"] = p.ml_side == p.other_side
    p["spread_line"] = np.where(p.mkt1 == "spread", p.line1,
                                np.where(p.mkt2 == "spread", p.line2, np.nan))
    p["spread_abs"] = p.spread_line.abs()
    p["total_line"] = np.where(p.mkt1 == "total", p.line1, np.where(p.mkt2 == "total", p.line2, np.nan))
    p["neutral"] = p.neutral1 & p.neutral2
    p["is_conf"] = p.conf1 & p.conf2

    meta = {
        "n_legs": int(len(c)), "n_games": int(c.gid.nunique()),
        "season_counts": c.season.value_counts().to_dict(),
        "n_same_game_pairs": int(len(p)),
        "price_source": c.price_source.value_counts().to_dict(),
        "markets": c.market.value_counts().to_dict(),
        "holdout_rows_ge_2026_12_28": 0,
        "note": "Real-vig book_game_contract; alt_dist=0; 2 seasons; no 2026-12-28+ holdout rows.",
    }
    mlsp = (p.combo == "moneyline+spread") & p.ml_other_same_side
    mltot = (p.combo == "moneyline+total") & p.ml_other_same_side
    sptot = (p.combo == "spread+total") & p.same_side
    vars_ = []
    def add(rid, label, df):
        x = df.copy()
        if len(x) == 0:
            return
        st = pair_stats(x, "fair_prod", "emp_prod", "cluster", "fold", 20)
        vars_.append(make_pair_variant(rid, st, "fs", "pair", extra={"label": label, "fold_design": "4 chronological date chunks"}))
    add("r3_fs_ml_spread_same_side_2024_25", "ML+Spread same-side, season 2024-25", p[mlsp & (p.season == "2024-25")])
    add("r3_fs_ml_spread_same_side_2025_26", "ML+Spread same-side, season 2025-26", p[mlsp & (p.season == "2025-26")])
    add("r3_fs_ml_spread_same_side_mlfair_lt50", "ML+Spread same-side, ML fair <0.50", p[mlsp & (p.ml_fair < 0.50)])
    add("r3_fs_ml_spread_same_side_mlfair_50_70", "ML+Spread same-side, ML fair 0.50-0.70", p[mlsp & p.ml_fair.between(0.50, 0.70, inclusive="left")])
    add("r3_fs_ml_spread_same_side_mlfair_70_85", "ML+Spread same-side, ML fair 0.70-0.85", p[mlsp & p.ml_fair.between(0.70, 0.85, inclusive="left")])
    add("r3_fs_ml_spread_same_side_mlfair_ge85", "ML+Spread same-side, ML fair >=0.85", p[mlsp & (p.ml_fair >= 0.85)])
    add("r3_fs_ml_spread_same_side_spabs_le25", "ML+Spread same-side, |spread line| <=2.5", p[mlsp & (p.spread_abs <= 2.5)])
    add("r3_fs_ml_spread_same_side_spabs_3_65", "ML+Spread same-side, |spread line| 3-6.5", p[mlsp & p.spread_abs.between(3, 6.5)])
    add("r3_fs_ml_spread_same_side_spabs_ge7", "ML+Spread same-side, |spread line| >=7", p[mlsp & (p.spread_abs >= 7)])
    add("r3_fs_ml_total_same_side_tot_le135", "ML+Total same-side, total line <=135", p[mltot & (p.total_line <= 135)])
    add("r3_fs_ml_total_same_side_tot_gt145", "ML+Total same-side, total line >145", p[mltot & (p.total_line > 145)])
    add("r3_fs_ml_spread_same_side_neutral", "ML+Spread same-side, neutral-site game", p[mlsp & p.neutral])
    add("r3_fs_ml_spread_same_side_non_neutral", "ML+Spread same-side, non-neutral game", p[mlsp & ~p.neutral])
    add("r3_fs_ml_spread_same_side_conf", "ML+Spread same-side, conference game", p[mlsp & p.is_conf])
    add("r3_fs_ml_spread_same_side_nonconf", "ML+Spread same-side, non-conference game", p[mlsp & ~p.is_conf])
    add("r3_fs_spread_total_same_side_tot_le135", "Spread+Total same-side, total line <=135", p[sptot & (p.total_line <= 135)])
    add("r3_fs_spread_total_same_side_tot_gt145", "Spread+Total same-side, total line >145", p[sptot & (p.total_line > 145)])
    # season splits for near-null combos
    add("r3_fs_ml_total_same_side_2024_25", "ML+Total same-side, season 2024-25", p[mltot & (p.season == "2024-25")])
    add("r3_fs_ml_total_same_side_2025_26", "ML+Total same-side, season 2025-26", p[mltot & (p.season == "2025-26")])
    add("r3_fs_spread_total_same_side_2024_25", "Spread+Total same-side, season 2024-25", p[sptot & (p.season == "2024-25")])
    add("r3_fs_spread_total_same_side_2025_26", "Spread+Total same-side, season 2025-26", p[sptot & (p.season == "2025-26")])

    # diagnostics
    diag = {}
    def loo_diag_fs(df):
        if len(df) == 0:
            return None
        x = df.copy()
        x["res"] = x.both - x.fair_prod
        by = x.groupby("date")["res"].agg(["sum", "count"])
        tot_s, tot_n = by["sum"].sum(), by["count"].sum()
        full = tot_s / tot_n
        vals = []
        for dt, r in by.iterrows():
            if tot_n - r["count"] >= 20:
                vals.append((tot_s - r["sum"]) / (tot_n - r["count"]))
        pos = sum(1 for v in vals if np.sign(v) == np.sign(full))
        return {"n": int(len(x)), "full_pp": pct(full), "loo_min_pp": pct(min(vals)) if vals else None,
                "loo_max_pp": pct(max(vals)) if vals else None, "loo_same_sign": f"{pos}/{len(vals)}",
                "date_edges_same_sign": f"{int((np.sign(by['sum']/by['count'])==np.sign(full)).sum())}/{len(by)}"}
    diag["ml_spread_same_side_loo"] = loo_diag_fs(p[mlsp])
    diag["ml_spread_same_side_24_25"] = loo_diag_fs(p[mlsp & (p.season == "2024-25")])
    diag["ml_spread_same_side_25_26"] = loo_diag_fs(p[mlsp & (p.season == "2025-26")])
    diag["ml_total_same_side_loo"] = loo_diag_fs(p[mltot])
    diag["spread_total_same_side_loo"] = loo_diag_fs(p[sptot])
    return meta, vars_, diag


# ============================================================ REAL DISTINCT TICKET LEGS
def real_r3():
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
    # dataset-wide count of distinct tickets that carry this game (NCAAB only)
    c["n_tickets_for_game"] = c.groupby("game_key")["ticket"].transform("nunique")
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
        "hold_n_legs": int(len(hold)), "hold_n_tickets": int(hold.ticket.nunique()),
        "hold_dates": sorted(hold.placed_date.unique().tolist()),
        "hold_max_legs_per_ticket_game": int(hold.groupby(["ticket", "game_key"]).size().max()) if len(hold) else 0,
        "hold_samegame_pairs": 0,
        "disc_multi_ticket_game_legs": int((disc.n_tickets_for_game >= 2).sum()),
        "hold_multi_ticket_game_legs": int((hold.n_tickets_for_game >= 2).sum()),
        "same_player_available": False,
        "player_field_note": "NCAAB player field is a leg description, not a player name.",
    }
    inband = lambda x: x.price.between(0.80, 0.95)
    leg_defs = [
        ("r3_real_leg_80_85_no_partner_pregame", "80-85c no-partner leg, pregame only", lambda x: x.price.between(0.80, 0.85) & ~x.has_samegame_partner & x.pregame),
        ("r3_real_leg_85_90_no_partner_pregame", "85-90c no-partner leg, pregame only", lambda x: x.price.between(0.85, 0.90, inclusive="left") & ~x.has_samegame_partner & x.pregame),
        ("r3_real_leg_90_95_no_partner_pregame", "90-95c no-partner leg, pregame only", lambda x: x.price.between(0.90, 0.95) & ~x.has_samegame_partner & x.pregame),
        ("r3_real_leg_80_95_no_partner_pregame_total", "80-95c no-partner pregame leg, mtype2=total", lambda x: inband(x) & ~x.has_samegame_partner & x.pregame & (x.mtype2 == "total")),
        ("r3_real_leg_80_95_no_partner_pregame_altspread", "80-95c no-partner pregame leg, mtype2=alt_spread", lambda x: inband(x) & ~x.has_samegame_partner & x.pregame & (x.mtype2 == "alt_spread")),
        ("r3_real_leg_80_95_no_partner_pregame_moneyline", "80-95c no-partner pregame leg, mtype2=moneyline", lambda x: inband(x) & ~x.has_samegame_partner & x.pregame & (x.mtype2 == "moneyline")),
        ("r3_real_leg_80_95_no_partner_pregame_spread", "80-95c no-partner pregame leg, mtype2=spread", lambda x: inband(x) & ~x.has_samegame_partner & x.pregame & (x.mtype2 == "spread")),
        ("r3_real_leg_80_95_no_partner_pregame_n1ticket", "80-95c no-partner pregame leg, ticket size 1", lambda x: inband(x) & ~x.has_samegame_partner & x.pregame & (x.n_tickets == 1)),
        ("r3_real_leg_80_95_no_partner_pregame_n2ticket", "80-95c no-partner pregame leg, ticket size >=2", lambda x: inband(x) & ~x.has_samegame_partner & x.pregame & (x.n_tickets >= 2)),
        ("r3_real_leg_80_95_no_partner_pregame_side_yes", "80-95c no-partner pregame leg, side=yes", lambda x: inband(x) & ~x.has_samegame_partner & x.pregame & (x.side == "yes")),
        ("r3_real_leg_80_95_no_partner_pregame_side_no", "80-95c no-partner pregame leg, side=no", lambda x: inband(x) & ~x.has_samegame_partner & x.pregame & (x.side == "no")),
        ("r3_real_leg_80_95_samegame_partner_pregame_85_90", "85-90c same-game-partner leg, pregame only", lambda x: x.price.between(0.85, 0.90, inclusive="left") & x.has_samegame_partner & x.pregame),
        ("r3_real_leg_80_95_samegame_partner_pregame_90_95", "90-95c same-game-partner leg, pregame only", lambda x: x.price.between(0.90, 0.95) & x.has_samegame_partner & x.pregame),
        ("r3_real_leg_80_95_pregame_multi_ticket_game", "80-95c pregame leg, game appears in >=2 distinct tickets", lambda x: inband(x) & x.pregame & (x.n_tickets_for_game >= 2)),
        ("r3_real_leg_80_95_pregame_single_ticket_game", "80-95c pregame leg, game appears in exactly 1 ticket", lambda x: inband(x) & x.pregame & (x.n_tickets_for_game == 1)),
        ("r3_real_leg_80_95_no_partner_pregame_multi_ticket_game", "80-95c no-partner pregame leg, game in >=2 distinct tickets", lambda x: inband(x) & ~x.has_samegame_partner & x.pregame & (x.n_tickets_for_game >= 2)),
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

    # diagnostics: LOO for R2 confirmed no-partner rule and holdout band panel
    diag = {}
    base = disc[inband(disc) & ~disc.has_samegame_partner & disc.pregame].copy()
    base["res"] = base.hit - base.price
    if len(base):
        by = base.groupby("placed_date")["res"].agg(["sum", "count"])
        tot_s, tot_n = by["sum"].sum(), by["count"].sum()
        full = tot_s / tot_n
        vals = []
        for dt, r in by.iterrows():
            if tot_n - r["count"] >= 20:
                vals.append((tot_s - r["sum"]) / (tot_n - r["count"]))
        diag["no_partner_pregame_rule_loo"] = {
            "n": int(tot_n), "full_pp": pct(full),
            "loo_min_pp": pct(min(vals)) if vals else None,
            "loo_max_pp": pct(max(vals)) if vals else None,
            "loo_same_sign": f"{sum(1 for v in vals if np.sign(v)==np.sign(full))}/{len(vals)}",
            "date_edges": {str(dt): {"n": int(r['count']), "edge_pp": pct(r['sum']/r['count'])} for dt, r in by.iterrows()},
        }
    # holdout band panel (all pregame NCAAB legs, partner vs no-partner)
    panel = {}
    for nm, m in [("all_pregame_80_95", inband(hold) & hold.pregame),
                  ("no_partner_pregame_80_95", inband(hold) & hold.pregame & ~hold.has_samegame_partner),
                  ("partner_pregame_80_95", inband(hold) & hold.pregame & hold.has_samegame_partner)]:
        x = hold[m]
        panel[nm] = {"n": int(len(x)), "hit": sig4(x.hit.mean()) if len(x) else None,
                     "price": sig4(x.price.mean()) if len(x) else None,
                     "edge_pp": pct((x.hit - x.price).mean()) if len(x) else None}
    diag["holdout_pregame_panel"] = panel
    diag["multi_ticket_game_counts"] = {
        "disc_legs": int((disc.n_tickets_for_game >= 2).sum()),
        "disc_legs_with_samegame_partner": int(((disc.n_tickets_for_game >= 2) & disc.has_samegame_partner).sum()),
        "hold_legs": int((hold.n_tickets_for_game >= 2).sum()),
        "hold_legs_with_samegame_partner": int(((hold.n_tickets_for_game >= 2) & hold.has_samegame_partner).sum()),
        "disc_n_tickets_for_game_counts": disc.groupby("game_key")["ticket"].nunique().value_counts().sort_index().head(10).to_dict(),
        "hold_n_tickets_for_game_counts": hold.groupby("game_key")["ticket"].nunique().value_counts().sort_index().head(10).to_dict(),
    }
    return meta, leg_vars, diag


# ============================================================ PREHOLDOUT JSONL
def preholdout_r3():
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
    d["event_key"] = [str(v) if (v is not None and str(v) != "" and str(v) != "nan") else f"__MISSING_{i}" for i, v in enumerate(d["event_id"])]
    d["ticket"] = d["combo"].astype(str)
    d["line_num"] = pd.to_numeric(d["line"], errors="coerce").astype(float)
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
        "n_pairs": int(len(p)), "n_same_game_pairs": int(p.same_game.sum()),
        "ticket_won_values": d["ticket_won"].value_counts(dropna=False).to_dict() if "ticket_won" in d else {},
        "holdout_rows_ge_2026_12_28": 0,
        "note": "Preholdout real-ticket legs extract (Dec 2-21), loss-conditioned (ticket_won=False for all rows): descriptive correlation contrasts only.",
    }
    sg = p.same_game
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
    ts = sg & (p.combo == "KXNCAAMBSPREAD+KXNCAAMBTOTAL")
    tg = sg & (p.combo == "KXNCAAMBGAME+KXNCAAMBTOTAL")
    sgm = sg & (p.combo == "KXNCAAMBGAME+KXNCAAMBSPREAD")
    add("r3_pre_same_game_total_spread_same_side", "preholdout same-game Total+Spread same-side", ts & p.same_side)
    add("r3_pre_same_game_total_spread_opp_side", "preholdout same-game Total+Spread opposite-side", ts & ~p.same_side)
    add("r3_pre_same_game_total_game_same_side", "preholdout same-game Total+Game same-side", tg & p.same_side)
    add("r3_pre_same_game_total_game_opp_side", "preholdout same-game Total+Game opposite-side", tg & ~p.same_side)
    add("r3_pre_same_game_spread_game_same_side", "preholdout same-game Spread+Game same-side", sgm & p.same_side)
    add("r3_pre_same_game_spread_game_opp_side", "preholdout same-game Spread+Game opposite-side", sgm & ~p.same_side)
    add("r3_pre_same_game_diff_market_85_95_same_side", "preholdout same-game diff-market pair both 85-95c same-side", sg & ~p.same_market & p.band85_both & p.same_side)
    add("r3_pre_same_game_diff_market_85_95_opp_side", "preholdout same-game diff-market pair both 85-95c opposite-side", sg & ~p.same_market & p.band85_both & ~p.same_side)
    add("r3_pre_same_game_diff_market_80_95_same_side", "preholdout same-game diff-market pair both 80-95c same-side", sg & ~p.same_market & p.band_both & p.same_side)
    add("r3_pre_same_game_diff_market_80_95_opp_side", "preholdout same-game diff-market pair both 80-95c opposite-side", sg & ~p.same_market & p.band_both & ~p.same_side)
    add("r3_pre_same_game_90_95_both", "preholdout same-game pair both 90-95c", sg & (p.ask1 >= 0.90) & (p.ask2 >= 0.90))
    add("r3_pre_cross_game_same_side_80_95_baseline", "preholdout cross-game within-ticket pair both 80-95c same-side", ~sg & p.band_both & p.same_side, cluster_col="date")
    return meta, vars_


def main():
    res = {"report_id": "00_FBQ-GB200-020-R3_ncaab_D_corr", "lane": "GB200-020 NCAAB D_correlation refill pass 3",
           "prior_reports": ["research/gb200_zero_miss/lane_reports/GB200-020-R1.md",
                             "research/gb200_zero_miss/lane_reports/00_FBQ-GB200-020-R2_ncaab_D_corr.md"]}
    ledger = []
    kmeta, kvars, kdiag = kalshi_r3()
    res["kalshi_meta"] = kmeta; res["kalshi_pair_variants"] = kvars; res["kalshi_redteam_diagnostics"] = kdiag
    ledger.extend(kvars)
    fmeta, fvars, fdiag = fs_r3()
    res["fs_meta"] = fmeta; res["fs_variants"] = fvars; res["fs_redteam_diagnostics"] = fdiag
    ledger.extend(fvars)
    rmeta, rvars, rdiag = real_r3()
    res["real_meta"] = rmeta; res["real_leg_variants"] = rvars; res["real_redteam_diagnostics"] = rdiag
    ledger.extend(rvars)
    pmeta, pvars = preholdout_r3()
    res["preholdout_meta"] = pmeta; res["preholdout_variants"] = pvars
    ledger.extend(pvars)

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
                v["bh_q_global"] = None; v["bonferroni_p_global"] = None

    def set_verdict(v):
        fam = v.get("family")
        dn = v.get("disc_n", 0) or 0
        pv = v.get("disc_p"); qv = v.get("bh_q_global")
        vf = v.get("valid_folds", 0) or 0; ss = v.get("same_sign_folds", 0) or 0
        hn = (v.get("hold_n", 0) or 0) if fam == "real" else 0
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
        if vf < 2:
            v["verdict"] = "INCONCLUSIVE"; v["verdict_note"] = "BH pass but insufficient fold coverage"
            return
        if ss < vf:
            v["verdict"] = "NOT CONFIRMED"; v["verdict_note"] = "BH pass but fails chronological fold replication"
            return
        if fam != "real":
            v["verdict"] = "INCONCLUSIVE"; v["verdict_note"] = "BH pass + folds same sign; no 2026-12-28+ holdout rows in extract"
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

    summary = {"n_variants_total": int(m_total), "n_variants_with_test": int(m_test),
               "by_family": {}, "by_verdict": {}, "by_kind": {},
               "bh_pass_q10": int(sum(1 for v in ledger if v.get("bh_q_global") is not None and v["bh_q_global"] <= 0.10)),
               "bonferroni_pass_p10": int(sum(1 for v in ledger if v.get("bonferroni_p_global") is not None and v["bonferroni_p_global"] <= 0.10)),
               "bonferroni_pass_p05": int(sum(1 for v in ledger if v.get("bonferroni_p_global") is not None and v["bonferroni_p_global"] <= 0.05)),
               "cumulative_with_r1_r2": int(m_total + 48 + 85)}
    for v in ledger:
        summary["by_family"][v["family"]] = summary["by_family"].get(v["family"], 0) + 1
        summary["by_kind"][v.get("kind", "NA")] = summary["by_kind"].get(v.get("kind", "NA"), 0) + 1
        summary["by_verdict"][v["verdict"]] = summary["by_verdict"].get(v["verdict"], 0) + 1
    res["ledger_summary"] = summary

    with open(os.path.join(OUT, "dcorr_r3_result.json"), "w") as f:
        json.dump(res, f, indent=1, default=str)
    with open(os.path.join(OUT, "dcorr_r3_ledger.jsonl"), "w") as f:
        for v in ledger:
            f.write(json.dumps(v, default=str) + "\n")

    print("== GB200-020-R3 D_correlation NCAAB ==")
    print("ledger summary:", summary)
    print("kalshi meta:", {k: kmeta[k] for k in ("n_legs", "n_dates", "date_min", "date_max", "n_pairs_main", "holdout_rows_ge_2026_12_28")})
    print("fs meta:", {k: fmeta[k] for k in ("n_legs", "n_games", "n_same_game_pairs")})
    print("real meta:", {k: rmeta[k] for k in ("disc_n_legs", "hold_n_legs", "hold_max_legs_per_ticket_game", "disc_multi_ticket_game_legs", "hold_multi_ticket_game_legs")})
    print("preholdout meta:", {k: pmeta[k] for k in ("n_legs", "n_tickets", "n_pairs", "n_same_game_pairs")})
    print("-- KALSHI PAIRS --")
    for v in kvars:
        print(f"{v['rule'][:46]:46s} n={v['disc_n']:6d} both={v['disc_hit']} pr={v['disc_price']} emp={v['disc_emp_price']} edge={v['disc_edge_pp']} corr={v['disc_edge_emp_pp']} p={v['disc_p']} q={v.get('bh_q_global')} folds={v['same_sign_folds']}/{v['valid_folds']} | {v['verdict']}")
    print("-- FS PAIRS --")
    for v in fvars:
        print(f"{v['rule'][:48]:48s} n={v['disc_n']:6d} both={v['disc_hit']} fair={v['disc_price']} emp={v['disc_emp_price']} edge={v['disc_edge_pp']} corr={v['disc_edge_emp_pp']} p={v['disc_p']} q={v.get('bh_q_global')} folds={v['same_sign_folds']}/{v['valid_folds']} | {v['verdict']}")
    print("-- REAL LEGS --")
    for v in rvars:
        print(f"{v['rule'][:54]:54s} dn={v['disc_n']:4d} hit={v['disc_hit']} pr={v['disc_price']} edge={v['disc_edge_pp']} p={v['disc_p']} q={v.get('bh_q_global')} folds={v['same_sign_folds']}/{v['valid_folds']} hn={v['hold_n']:4d} hhit={v['hold_hit']} hpr={v['hold_price']} hedge={v['hold_edge_pp']} | {v['verdict']}")
    print("-- PREHOLDOUT --")
    for v in pvars:
        print(f"{v['rule'][:52]:52s} n={v['disc_n']:5d} both={v.get('disc_hit')} pr={v.get('disc_price')} emp={v.get('disc_emp_price')} edge={v['disc_edge_pp']} corr={v.get('disc_edge_emp_pp')} p={v['disc_p']} q={v.get('bh_q_global')} folds={v['same_sign_folds']}/{v['valid_folds']} | {v['verdict']}")
    print("-- KALSHI DIAG --")
    for k, v in kdiag.items():
        print(k, json.dumps(v, default=str)[:600])
    print("-- FS DIAG --")
    for k, v in fdiag.items():
        print(k, json.dumps(v, default=str)[:400])
    print("-- REAL DIAG --")
    for k, v in rdiag.items():
        print(k, json.dumps(v, default=str)[:900])


if __name__ == "__main__":
    main()

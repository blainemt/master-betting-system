#!/usr/bin/env python3
"""GB200-012 R3 (refill pass 3) NHL D_correlation.

New variants and red-team of earlier GB200-012 candidates. Research only.
Reads derived extracts read-only; no DB access, no bets, no live edits.
Reuses the frozen helper/loader functions from the R2 script via import.
Holdout (placed_date >= 2026-12-28 / is_holdout==1) is scored once at the end.
"""
import os, sys, json, math, importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

BASE = Path("/workspace/master-betting")
R2_DIR = BASE / "research/freebuff_runs/gb200_012_r2_nhl_d_corr_work"
OUT_DIR = BASE / "research/freebuff_runs/gb200_012_r3_nhl_d_corr_work"
OUT_DIR.mkdir(parents=True, exist_ok=True)

spec = importlib.util.spec_from_file_location("dcorr_r2", R2_DIR / "analyze_d_corr_nhl_r2.py")
m2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m2)
m2.OUT_DIR = OUT_DIR

HOLD_DATE = m2.HOLD_DATE
PRICE_LO, PRICE_HI = m2.PRICE_LO, m2.PRICE_HI
RNG = np.random.default_rng(20261231)


def build_clusters_ext(d):
    """Extended same-game cluster table (ticket x game_key) with composition flags."""
    d2 = d.copy()
    d2["_one"] = 1
    g = d2.groupby(["ticket", "game_key"], sort=False)
    c = g.agg(
        placed_date=("placed_date", "first"), hold=("hold", "first"), fold=("fold", "first"),
        n_legs=("market_ticker", "size"), all_hit=("hit", "min"), prod_price=("price", "prod"),
        all_band=("band", "min"), all_props=("props", "min"), any_live=("live_b", "max"),
        any_prot=("prot_b", "max"), n_mtype=("mtype", "nunique"),
        n_player=("player_v", "nunique"), n_team=("subject_team", "nunique"),
        n_side=("side", "nunique"), n_tix_n_games=("tix_ng", "nunique"),
        ticket_ngames=("tix_ng", "first"), all_nhl=("all_nhl", "first"),
    ).reset_index()
    c["hit"] = c["all_hit"].astype(float)
    c["price"] = c["prod_price"].astype(float)
    c["same_mtype"] = c["n_mtype"] == 1
    c["same_side"] = c["n_side"] == 1
    c["same_team"] = (c["n_team"] == 1) & c["subject_team_present"] if "subject_team_present" in c else (c["n_team"] == 1)
    c["diff_player"] = (c["n_player"] == c["n_legs"]) & (c["n_player"] >= 2)
    c["single_game_ticket"] = c["ticket_ngames"] == 1
    return c


def build_fs_alt_pairs(alt):
    """All within-game pairs among FS alt-line legs (outcome/correlation only)."""
    a = alt.copy()
    a["gid_code"] = pd.factorize(a["gid"])[0]
    a["side_code"] = (a["side"] == "YES").astype(np.int8)
    rows = []
    for gid_code, g in a.groupby("gid_code", sort=False):
        k = len(g)
        if k < 2:
            continue
        ii, jj = np.triu_indices(k, k=1)
        h = g["hit"].values.astype(np.float32)
        f = g["fair"].values.astype(np.float32)
        a_ = g["ask"].values.astype(np.float32)
        side = g["side_code"].values
        player = g["player_key"].values
        mkt = g["market"].values
        ad = g["alt_dist"].values.astype(np.float32)
        rows.append(pd.DataFrame({
            "gid": np.full(len(ii), int(gid_code), dtype=np.int64),
            "fold": np.full(len(ii), int(g["season_code"].iloc[0]), dtype=np.int8),
            "alt_dist_i": ad[ii], "alt_dist_j": ad[jj],
            "same_player": player[ii] == player[jj],
            "same_market": mkt[ii] == mkt[jj],
            "same_side": side[ii] == side[jj],
            "both": (h[ii] * h[jj]).astype(np.float32),
            "hi": h[ii], "hj": h[jj],
            "fair_i": f[ii], "fair_j": f[jj],
            "fair_prod": (f[ii] * f[jj]).astype(np.float32),
            "ask_prod": (a_[ii] * a_[jj]).astype(np.float32),
        }))
    p = pd.concat(rows, ignore_index=True)
    p["gid"] = p["gid"].astype(np.int64)
    p["price_prod"] = p["ask_prod"]
    p["hit"] = p["both"]
    p["hit_both"] = p["both"]
    p["price"] = p["price_prod"]
    p["hold"] = False
    return p


def build_within_ticket_pairs(d, treated_mask, control_mask):
    rows = []
    for ticket, g in d.groupby("ticket", sort=False):
        tm = treated_mask[g.index]
        if not tm.any():
            continue
        cm = control_mask[g.index]
        if not cm.any():
            continue
        gt = g[tm]
        gc = g[cm]
        cy = float(gc["hit"].mean() - gc["price"].mean())
        for _, a in gt.iterrows():
            rows.append(dict(
                ticket=ticket, placed_date=a["placed_date"], hold=bool(a["hold"]),
                fold=int(a["fold"]),
                y_pair=float((a["hit"] - a["price"]) - cy),
                hit_diff=float(a["hit"] - gc["hit"].mean()),
                treated_hit=float(a["hit"]), treated_price=float(a["price"]),
                control_hit=float(gc["hit"].mean()), control_price=float(gc["price"].mean()),
            ))
    if not rows:
        return pd.DataFrame(columns=["ticket", "placed_date", "hold", "fold", "y_pair", "hit_diff",
                                     "treated_hit", "treated_price", "control_hit", "control_price"])
    return pd.DataFrame(rows)


def main():
    d, folds_map, all_nhl_tix = m2.load_real_nhl()
    # add extra NHL leg columns not selected by the R2 loader (read-only join on ticket+market_ticker)
    _extra = pd.read_parquet(m2.IN_DIR / "real_distinct_legs.parquet",
                             columns=["ticket", "market_ticker", "sport", "lead_h", "rest_days", "b2b", "home_away"])
    _extra = _extra[_extra["sport"].astype(str).str.lower() == "nhl"].drop_duplicates(["ticket", "market_ticker"])
    d = d.drop(columns=[c for c in ("lead_h", "rest_days", "b2b", "home_away") if c in d.columns])
    d = d.merge(_extra.drop(columns=["sport"]), on=["ticket", "market_ticker"], how="left")
    p_real = m2.build_real_pairs(d)
    tix = m2.build_real_tickets(d)
    cl, spc = m2.build_real_clusters(d)
    c_ext = build_clusters_ext(d)
    nk, kfolds = m2.load_kalshi_nhl()
    p_ks = m2.build_kalshi_pairs(nk)
    p_ks_cross = m2.build_kalshi_cross_baseline(nk)
    fs, seasons = m2.load_fs_nhl()
    main_fs = fs[fs["alt_dist"] == 0].copy()
    alt_fs = fs[fs["alt_dist"] > 0].copy()
    p_fs = m2.build_fs_main_pairs(main_fs)
    ps_fs, po_fs = m2.build_fs_alt_nested(alt_fs)
    p_alt = build_fs_alt_pairs(alt_fs)

    b = d["band"].values
    live_b = d["live_b"].values
    prot_b = d["prot_b"].values
    np_ = (~d["has_sg"].values)
    base_nl = b & np_ & (~live_b)
    partner_nl = b & d["has_sg"].values & (~live_b)

    # matched / paired tables for the R2-confirmed no-partner excl-LIVE rule
    mm_propflag = m2.build_matched_pairs(
        d, base_nl, partner_nl,
        keys=("placed_date", "props", "side", "price_bucket", "size_bucket"))
    mm_mtype = m2.build_matched_pairs(
        d, base_nl, partner_nl,
        keys=("placed_date", "mtype", "side", "price_bucket", "size_bucket"))
    mm_coarse = m2.build_matched_pairs(
        d, base_nl, partner_nl,
        keys=("placed_date", "side", "price_bucket"))
    wt_partner = build_within_ticket_pairs(d, base_nl, partner_nl)

    tables = dict(d=d, p_real=p_real, tix=tix, cl=cl, spc=spc, c_ext=c_ext,
                  nk=nk, p_ks=p_ks, p_ks_cross=p_ks_cross,
                  p_fs=p_fs, ps_fs=ps_fs, po_fs=po_fs, p_alt=p_alt,
                  mm_propflag=mm_propflag, mm_mtype=mm_mtype,
                  mm_coarse=mm_coarse, wt_partner=wt_partner)

    specs = []
    def add(**kw):
        kw.setdefault("sport", "NHL")
        specs.append(kw)

    # ---------------- REAL LEG VARIANTS ----------------
    leg_defs = [
        ("r3_leg_np_nl_prop", "80-95c no-partner non-LIVE leg, player prop", base_nl & d["props"].values),
        ("r3_leg_np_nl_game", "80-95c no-partner non-LIVE leg, game market", base_nl & (~d["props"].values)),
        ("r3_leg_np_nl_prop_pts", "80-95c no-partner non-LIVE leg, prop_pts", base_nl & (d["mtype"].values == "prop_pts")),
        ("r3_leg_np_nl_prop_goal", "80-95c no-partner non-LIVE leg, prop_goal", base_nl & (d["mtype"].values == "prop_goal")),
        ("r3_leg_np_nl_prop_ast", "80-95c no-partner non-LIVE leg, prop_ast", base_nl & (d["mtype"].values == "prop_ast")),
        ("r3_leg_np_nl_side_no", "80-95c no-partner non-LIVE leg, side NO", base_nl & d["side_no"].values),
        ("r3_leg_np_nl_side_yes", "80-95c no-partner non-LIVE leg, side YES", base_nl & (~d["side_no"].values)),
        ("r3_leg_np_nl_80_85", "80-85c no-partner non-LIVE leg", base_nl & ((d["price"].values < 0.85))),
        ("r3_leg_np_nl_85_90", "85-90c no-partner non-LIVE leg", base_nl & d["band_85_90"].values),
        ("r3_leg_np_nl_90_95", "90-95c no-partner non-LIVE leg", base_nl & d["band_90_95"].values),
        ("r3_leg_np_nl_85_95", "85-95c no-partner non-LIVE leg", base_nl & d["band_85_95"].values),
        ("r3_leg_np_nl_lead_ge3", "80-95c no-partner non-LIVE leg, lead_h >= 3h", base_nl & (d["lead_h"].values >= 3)),
        ("r3_leg_np_nl_lead_lt3", "80-95c no-partner non-LIVE leg, lead_h < 3h", base_nl & (d["lead_h"].values < 3)),
        ("r3_leg_np_nl_nonb2b", "80-95c no-partner non-LIVE leg, own team not b2b", base_nl & (d["b2b"].values == False)),  # noqa: E712
        ("r3_leg_np_nl_b2b", "80-95c no-partner non-LIVE leg, own team b2b", base_nl & (d["b2b"].values == True)),  # noqa: E712
        ("r3_leg_np_nl_rest2", "80-95c no-partner non-LIVE leg, rest_days == 2", base_nl & (d["rest_days"].values == 2)),
        ("r3_leg_np_nl_rest_ge3", "80-95c no-partner non-LIVE leg, rest_days >= 3", base_nl & (d["rest_days"].values >= 3)),
        ("r3_leg_np_nl_all_nhl_tix", "80-95c no-partner non-LIVE leg on all-NHL ticket", base_nl & d["all_nhl"].values),
        ("r3_leg_np_nl_tix_1", "80-95c no-partner non-LIVE leg, ticket size 1", base_nl & (d["tix_n"].values == 1)),
        ("r3_leg_np_nl_tix_2_4", "80-95c no-partner non-LIVE leg, ticket size 2-4", base_nl & (d["tix_n"].between(2, 4).values)),
        ("r3_leg_np_nl_tix_5_14", "80-95c no-partner non-LIVE leg, ticket size 5-14", base_nl & (d["tix_n"].between(5, 14).values)),
        ("r3_leg_partner_nl_all", "80-95c same-game-partner non-LIVE leg (comparator)", partner_nl),
        ("r3_leg_np_live", "80-95c no-partner LIVE leg (comparator)", b & np_ & live_b),
        ("r3_leg_partner_live", "80-95c same-game-partner LIVE leg (comparator)", b & d["has_sg"].values & live_b),
    ]
    for vid, label, m in leg_defs:
        add(id=vid, domain="real_leg", label=label, table="d", mask=np.asarray(m, bool),
            cluster_col="placed_date", mode="leg", primary_metric="edge_hit_minus_price")

    # ---------------- REAL PAIR VARIANTS ----------------
    sg_dp = p_real["same_game_diff_player"].values
    bb = p_real["both_band"].values
    ss = p_real["same_side"].values
    pb = p_real["props_both"].values
    same_mtype = p_real["same_mtype"].values
    mt = p_real["mtype_i"].astype(str).values
    pair_defs = [
        ("r3_pair_sg_dp_band_props_mixed_side", "Same-game diff-player pair, both 80-95c props, mixed sides",
         sg_dp & bb & pb & (~ss)),
        ("r3_pair_sg_dp_all_same_side", "Same-game diff-player all prices, same side",
         sg_dp & ss),
        ("r3_pair_cross_band_same_mtype_pts", "Cross-game 80-95c prop_pts+prop_pts (baseline)",
         (~p_real["same_game"].values) & bb & same_mtype & (mt == "prop_pts")),
        ("r3_pair_cross_band_same_mtype_goal", "Cross-game 80-95c prop_goal+prop_goal (baseline)",
         (~p_real["same_game"].values) & bb & same_mtype & (mt == "prop_goal")),
    ]
    for vid, label, m in pair_defs:
        add(id=vid, domain="real_pair", label=label, table="p_real", mask=np.asarray(m, bool),
            cluster_col="placed_date", mode="pair", primary_metric="corr_excess_empirical",
            baseline_col=None)

    # ---------------- REAL CLUSTER VARIANTS (extended table) ----------------
    ce = c_ext
    cl_defs = [
        ("r3_cluster_sg_ge3_props", "Same-game cluster >=3 NHL legs, all player props",
         (ce["n_legs"].values >= 3) & ce["all_props"].values),
        ("r3_cluster_sg_ge3_props_band", "Same-game cluster >=3 NHL legs, all props, all 80-95c",
         (ce["n_legs"].values >= 3) & ce["all_props"].values & ce["all_band"].values),
        ("r3_cluster_sg_ge2_props_same_team", "Same-game cluster >=2 props, same subject team",
         (ce["n_legs"].values >= 2) & ce["all_props"].values & ce["same_team"].values),
        ("r3_cluster_sg_ge2_props_diff_player", "Same-game cluster >=2 props, all distinct players",
         (ce["n_legs"].values >= 2) & ce["all_props"].values & ce["diff_player"].values),
        ("r3_cluster_sg_ge2_props_same_mtype", "Same-game cluster >=2 props, same mtype",
         (ce["n_legs"].values >= 2) & ce["all_props"].values & ce["same_mtype"].values),
        ("r3_cluster_sg_ge2_props_single_game_ticket", "Same-game cluster >=2 props, whole ticket is single-game",
         (ce["n_legs"].values >= 2) & ce["all_props"].values & ce["single_game_ticket"].values),
    ]
    for vid, label, m in cl_defs:
        add(id=vid, domain="real_cluster", label=label, table="c_ext", mask=np.asarray(m, bool),
            cluster_col="placed_date", mode="leg", primary_metric="edge_hit_minus_price")

    # ---------------- REAL RED-TEAM MATCHED / PAIRED / DID ----------------
    for vid, label, tbl in [
        ("r3_rt_base_np_nl_matched_propflag", "RED-TEAM: no-partner non-LIVE leg vs partner non-LIVE leg, matched date/prop-flag/side/5c/size", "mm_propflag"),
        ("r3_rt_base_np_nl_matched_mtype", "RED-TEAM: no-partner non-LIVE leg vs partner non-LIVE leg, matched date/mtype/side/5c/size", "mm_mtype"),
        ("r3_rt_base_np_nl_matched_coarse", "RED-TEAM: no-partner non-LIVE leg vs partner non-LIVE leg, matched date/side/5c only", "mm_coarse"),
        ("r3_rt_base_np_nl_within_ticket_partner", "RED-TEAM: within-ticket paired residual diff, no-partner non-LIVE vs partner non-LIVE band legs", "wt_partner"),
    ]:
        add(id=vid, domain="real_rt", label=label, table=tbl,
            mask=np.ones(len(tables[tbl]), bool), cluster_col="placed_date",
            mode="paired", primary_metric="paired_residual_diff")

    def make_did_rows(mask_same, mask_cross):
        a = p_real[mask_same].copy()
        b_ = p_real[mask_cross].copy()
        a["y_g"] = a["hit_both"] - a["price_prod"]; a["group"] = 1
        b_["y_g"] = b_["hit_both"] - b_["price_prod"]; b_["group"] = 0
        cols = ["placed_date", "fold", "hold", "y_g", "group"]
        return pd.concat([a[cols], b_[cols]], ignore_index=True)

    cross = ~p_real["same_game"].values
    did_specs = [
        ("r3_rt_did_sg_vs_cross_props_mixed_side", "RED-TEAM DID: same-game vs cross-game 80-95c props mixed-side residual",
         sg_dp & bb & pb & (~ss), cross & bb & pb & (~ss)),
        ("r3_rt_did_sg_vs_cross_mtype_pts", "RED-TEAM DID: same-game vs cross-game 80-95c prop_pts+prop_pts residual",
         sg_dp & bb & same_mtype & (mt == "prop_pts"), cross & bb & same_mtype & (mt == "prop_pts")),
        ("r3_rt_did_sg_vs_cross_mtype_goal", "RED-TEAM DID: same-game vs cross-game 80-95c prop_goal+prop_goal residual",
         sg_dp & bb & same_mtype & (mt == "prop_goal"), cross & bb & same_mtype & (mt == "prop_goal")),
    ]
    for vid, label, ms, mc in did_specs:
        tbl = "did_" + vid
        tables[tbl] = make_did_rows(ms, mc)
        add(id=vid, domain="real_rt", label=label, table=tbl,
            mask=np.ones(len(tables[tbl]), bool), cluster_col="placed_date",
            mode="did", primary_metric="did_diff")

    # ---------------- KALSHI LEG VARIANTS ----------------
    kl_defs = [
        ("r3_k85_leg_player_no_90_95", "Kalshi 90-95c NHL player points NO leg",
         (nk["leg_type"].values == "player_no") & (nk["ask"].values >= 0.90) & (nk["ask"].values <= 0.95)),
        ("r3_k85_leg_game_total_90_95", "Kalshi 90-95c NHL game total leg",
         (nk["leg_type"].values == "game_total") & (nk["ask"].values >= 0.90) & (nk["ask"].values <= 0.95)),
        ("r3_k85_leg_game_team_90_95", "Kalshi 90-95c NHL team spread leg",
         (nk["leg_type"].values == "game_team") & (nk["ask"].values >= 0.90) & (nk["ask"].values <= 0.95)),
    ]
    for vid, label, m in kl_defs:
        add(id=vid, domain="kalshi_leg", label=label, table="nk", mask=np.asarray(m, bool),
            cluster_col="date", mode="leg", primary_metric="edge_hit_minus_price")

    # ---------------- KALSHI PAIR VARIANTS ----------------
    pp = p_ks["player_pair"].values
    lt_i = p_ks["lt_i"].astype(str).values
    lt_j = p_ks["lt_j"].astype(str).values
    same_side = p_ks["side_same"].values
    ask90 = ((p_ks["ask_i"].values >= 0.90) & (p_ks["ask_i"].values <= 0.95) &
             (p_ks["ask_j"].values >= 0.90) & (p_ks["ask_j"].values <= 0.95))
    game_pair = lt_i.astype(str).astype(object)  # placeholder to avoid unused warnings
    is_player_i = pd.Series(lt_i).str.startswith("player").values
    is_player_j = pd.Series(lt_j).str.startswith("player").values
    player_game = (is_player_i & ~is_player_j) | (is_player_j & ~is_player_i)
    kp_defs = [
        ("r3_k85_pair_player_same_side", "Kalshi same-game diff-player prop pair, same side",
         pp & same_side),
        ("r3_k85_pair_player_same_side_90_95", "Kalshi same-game diff-player prop pair, same side, both asks 90-95c",
         pp & same_side & ask90),
        ("r3_k85_pair_player_same_team_90_95", "Kalshi same-game diff-player prop pair, same team, both asks 90-95c",
         pp & p_ks["same_team"].values & ask90),
        ("r3_k85_pair_player_same_team_same_side", "Kalshi same-game diff-player prop pair, same team, same side",
         pp & p_ks["same_team"].values & same_side),
        ("r3_k85_pair_player_opp_team_90_95", "Kalshi same-game diff-player prop pair, opp team, both asks 90-95c",
         pp & p_ks["opp_team"].values & ask90),
        ("r3_k85_pair_total_total_same_side_85_90", "Kalshi within-game total+total pair, same side, both 85-90c",
         (lt_i == "game_total") & (lt_j == "game_total") & same_side & p_ks["both_85_90"].values),
        ("r3_k85_pair_spread_spread_same_team_90_95", "Kalshi within-game spread+spread pair, same team, both asks 90-95c",
         (lt_i == "game_team") & (lt_j == "game_team") & p_ks["same_team"].values & ask90),
        ("r3_k85_pair_spread_total_same_side", "Kalshi within-game spread+total pair, same side",
         ((lt_i == "game_team") & (lt_j == "game_total") | (lt_i == "game_total") & (lt_j == "game_team")) & same_side),
        ("r3_k85_pair_player_game_same_side_90_95", "Kalshi within-game player prop + game line pair, same side, both asks 90-95c",
         player_game & same_side & ask90),
        ("r3_k85_pair_player_game_same_team_same_side", "Kalshi within-game player prop + game line pair, same team, same side",
         player_game & p_ks["same_team"].values & same_side),
    ]
    for vid, label, m in kp_defs:
        add(id=vid, domain="kalshi_pair", label=label, table="p_ks", mask=np.asarray(m, bool),
            cluster_col="date", mode="pair", primary_metric="corr_excess_empirical",
            baseline_col=None)

    # ---------------- FS HISTORICAL VARIANTS ----------------
    def add_fs(vid, label, table_name, mask, baseline_col=None, primary="corr_excess_empirical",
               cluster_col="gid"):
        add(id=vid, domain="fs_hist", label=label, table=table_name, mask=np.asarray(mask, bool),
            cluster_col=cluster_col, mode="pair", primary_metric=primary,
            baseline_col=baseline_col)

    sp = p_fs["same_player"].values
    sm = p_fs["same_market"].values
    ss_fs = p_fs["same_side"].values
    side_i = p_fs["side_i"].values
    fs_defs = [
        ("r3_fs_main_sg_dp_same_market_same_side", "FS main both sides: same-game diff-player same-market same-side pair vs player-season-market q product",
         (~sp) & sm & ss_fs, "pq_prod", "corr_excess_player_q"),
        ("r3_fs_main_sg_dp_same_market_same_side_yes", "FS main YES: same-game diff-player same-market same-side pair vs player-season-market q product",
         (~sp) & sm & ss_fs & (side_i == 1), "pq_prod", "corr_excess_player_q"),
        ("r3_fs_main_sg_dp_same_market_same_side_no", "FS main NO: same-game diff-player same-market same-side pair vs player-season-market q product",
         (~sp) & sm & ss_fs & (side_i == 0), "pq_prod", "corr_excess_player_q"),
        ("r3_fs_main_sg_dp_same_market_mixed_side", "FS main both sides: same-game diff-player same-market mixed-side pair vs player-season-market q product",
         (~sp) & sm & (~ss_fs), "pq_prod", "corr_excess_player_q"),
        ("r3_fs_main_sg_dp_same_market_same_side_vs_fair", "FS main both sides: same-game diff-player same-market same-side pair vs de-vigged fair product",
         (~sp) & sm & ss_fs, "fair_prod", "corr_excess_fair"),
        ("r3_fs_main_sg_dp_same_market_same_side_pts", "FS main both sides: same-game diff-player POINTS same-market same-side pair vs player-season-market q product",
         (~sp) & sm & ss_fs & (main_fs["market"].values[:0].sum() if False else True), "pq_prod", "corr_excess_player_q"),
    ]
    for vid, label, m, bc, pr in fs_defs:
        add_fs(vid, label, "p_fs", m, baseline_col=bc, primary=pr)

    # alt pairs
    sp_a = p_alt["same_player"].values
    sm_a = p_alt["same_market"].values
    ss_a = p_alt["same_side"].values
    fair_i = p_alt["fair_i"].values
    fair_j = p_alt["fair_j"].values
    band_both = (fair_i >= 0.80) & (fair_i <= 0.95) & (fair_j >= 0.80) & (fair_j <= 0.95)
    ad_i = p_alt["alt_dist_i"].values
    ad_j = p_alt["alt_dist_j"].values
    alt_defs = [
        ("r3_fs_alt_sg_dp_same_side", "FS alt lines: same-game diff-player same-side pair vs pooled empirical independence",
         (~sp_a) & ss_a, None),
        ("r3_fs_alt_sg_dp_same_market_same_side", "FS alt lines: same-game diff-player same-market same-side pair vs pooled empirical independence",
         (~sp_a) & sm_a & ss_a, None),
        ("r3_fs_alt_sg_dp_same_market_mixed_side", "FS alt lines: same-game diff-player same-market mixed-side pair vs pooled empirical independence",
         (~sp_a) & sm_a & (~ss_a), None),
        ("r3_fs_alt_sp_diff_market_same_side", "FS alt lines: same-player diff-market same-side pair vs pooled empirical independence",
         sp_a & (~sm_a) & ss_a, None),
        ("r3_fs_alt_nested_sp_sm_ss_band80_95", "FS alt lines: nested same-player same-market same-side pair, both fair 80-95",
         sp_a & sm_a & ss_a & band_both, None),
        ("r3_fs_alt_nested_sp_sm_ss_fair_ge50", "FS alt lines: nested same-player same-market same-side pair, both fair >= 0.50",
         sp_a & sm_a & ss_a & (fair_i >= 0.50) & (fair_j >= 0.50), None),
        ("r3_fs_alt_nested_sp_sm_ss_dist_05", "FS alt lines: nested same-player same-market same-side pair, both alt_dist 0.5",
         sp_a & sm_a & ss_a & (ad_i == 0.5) & (ad_j == 0.5), None),
    ]
    for vid, label, m, bc in alt_defs:
        add_fs(vid, label, "p_alt", m, baseline_col=bc, primary=("corr_excess_empirical" if bc is None else "corr_excess_baseline"))

    # drop the placeholder points-only FS spec built with always-True mask (it duplicates r3_fs_main_sg_dp_same_market_same_side)
    specs = [s for s in specs if s["id"] != "r3_fs_main_sg_dp_same_market_same_side_pts"]

    # score discovery
    specs, tables = m2.score_all(specs, tables)
    # holdout scored once after all definitions are frozen
    specs = m2.score_holdout(specs, tables)
    specs = m2.apply_multiplicity_and_verdicts(specs, n_prior_family=143)

    # ---------------- red-team diagnostics ----------------
    out = {}
    disc = d[~d["hold"]]
    def leg_diag(mask):
        sub = d[mask & (~d["hold"])]
        n = len(sub)
        if n == 0:
            return dict(n=0)
        dates = sorted(sub["placed_date"].unique())
        loo = []
        for dt in dates:
            s = sub[sub["placed_date"] != dt]
            loo.append(float((s["hit"] - s["price"]).mean()) if len(s) else None)
        return dict(
            disc_n=int(n), disc_hit=float(sub["hit"].mean()), disc_price=float(sub["price"].mean()),
            disc_edge=float((sub["hit"] - sub["price"]).mean()),
            n_dates=int(sub["placed_date"].nunique()),
            top_date_share=float(sub["placed_date"].value_counts().max() / n),
            top_ticket_share=float(sub["ticket"].value_counts().max() / n),
            prop_share=float(sub["props"].mean()),
            live_share=float(sub["live_b"].mean()), prot_share=float(sub["prot_b"].mean()),
            loo_date_min=min([x for x in loo if x is not None]) if loo else None,
            loo_date_max=max([x for x in loo if x is not None]) if loo else None,
            positive_dates=int(sum(1 for x in loo if x is not None and x > 0)),
            holdout={
                "n": int((mask & d["hold"]).sum()),
                "hit": float(d.loc[mask & d["hold"], "hit"].mean()) if (mask & d["hold"]).any() else None,
                "price": float(d.loc[mask & d["hold"], "price"].mean()) if (mask & d["hold"]).any() else None,
                "edge": float((d.loc[mask & d["hold"], "hit"] - d.loc[mask & d["hold"], "price"]).mean()) if (mask & d["hold"]).any() else None,
                "dates": sorted(d.loc[mask & d["hold"], "placed_date"].unique().tolist()),
                "mtypes": d.loc[mask & d["hold"]].groupby("mtype").size().to_dict() if (mask & d["hold"]).any() else {},
            },
        )
    out["r2_confirmed_no_partner_excl_live_prot"] = leg_diag(base_nl)
    out["r2_leg_band_no_partner_prop"] = leg_diag(b & np_ & d["props"].values)
    out["prot_audit"] = dict(
        n_real_nhl=int(len(d)), prot_true=int(d["prot_b"].sum()),
        prot_na=int(d["prot"].isna().sum()) if "prot" in d.columns else None,
        note="real_distinct_legs NHL prot column is all False (0 True, 0 missing); R2 'excl PROT' was a no-op for NHL. The R2-confirmed rule is therefore effectively band & no-same-game-partner & non-LIVE.",
    )

    # Kalshi pair concentration / line structure for the two suggestive structural pairs
    def kalshi_pair_diag(mask_pairs, label):
        p = p_ks[mask_pairs]
        n = len(p)
        if n == 0:
            return dict(label=label, n=0)
        dates = sorted(p["date"].unique())
        loo = []
        for dt in dates:
            s = p[p["date"] != dt]
            if len(s):
                loo.append(float((s["hit_both"] - (s["hi"].mean() * s["hj"].mean())).mean()))
        top_g = p.groupby("game").size().sort_values(ascending=False)
        return dict(
            label=label, n=int(n), n_dates=int(len(dates)), n_games=int(p["game"].nunique()),
            both_hit=float(p["hit_both"].mean()), price_prod=float(p["price_prod"].mean()),
            edge=float((p["hit_both"] - p["price_prod"]).mean()),
            corr_excess=float((p["hit_both"] - p["hi"].mean() * p["hj"].mean()).mean()),
            top_date_share=float(p["date"].value_counts().max() / n),
            top_game_share=float(top_g.iloc[0] / n),
            top_game=str(top_g.index[0]),
            loo_date_corr_min=min(loo) if loo else None,
            loo_date_corr_max=max(loo) if loo else None,
            n_pos_dates=int(sum(1 for x in loo if x > 0)),
        )
    tot_tot_ss = ((p_ks["lt_i"].astype(str).values == "game_total") &
                  (p_ks["lt_j"].astype(str).values == "game_total") &
                  p_ks["side_same"].values)
    spr_spr_st = ((p_ks["lt_i"].astype(str).values == "game_team") &
                  (p_ks["lt_j"].astype(str).values == "game_team") &
                  p_ks["same_team"].values)
    out["kalshi_total_total_same_side"] = kalshi_pair_diag(tot_tot_ss, "total+total same-side")
    out["kalshi_spread_spread_same_team"] = kalshi_pair_diag(spr_spr_st, "spread+spread same-team")
    # ticker line audit: are same-team spread pairs nested (different lines) or same line?
    sp_rows = p_ks.index[spr_spr_st]
    nk_idx_ticker = nk["kalshi_ticker"].astype(str).values
    # map p_ks rows to tickers via order is lost; inspect nk spread tickers per game directly
    spr = nk[nk["leg_type"] == "game_team"].copy()
    spr["line"] = spr["kalshi_ticker"].str.extract(r"([A-Za-z]+)(\d+(?:\.\d+)?)$")[1].astype(float)
    spr["team_c"] = spr["kalshi_ticker"].str.extract(r"-([A-Za-z]+)\d+(?:\.\d+)?$")[0]
    spread_audit = []
    for (date, game, team_c), g in spr.groupby(["date", "game", "team_c"]):
        if len(g) >= 2:
            lines = sorted(g["line"].dropna().unique().tolist())
            spread_audit.append(dict(date=str(date), game=str(game), team=team_c, n=len(g), lines=lines))
    lines_diff = sum(1 for x in spread_audit if len(x["lines"]) >= 2)
    out["kalshi_spread_ticker_audit"] = dict(
        n_ticker_groups_ge2=len(spread_audit), n_groups_with_distinct_lines=lines_diff,
        sample=spread_audit[:10],
    )
    # FS alt band count audit
    out["fs_alt_audit"] = dict(
        n_alt_pairs=int(len(p_alt)),
        n_sp_sm_ss=int((sp_a & sm_a & ss_a).sum()),
        n_sp_sm_ss_band=int((sp_a & sm_a & ss_a & band_both).sum()),
        n_sg_dp_same_side=int(((~sp_a) & ss_a).sum()),
        note="FS alt ask/fair are book_contract / synthetic; outcomes & correlation only; no ROI/EDGE claim.",
    )

    # ---------------- write outputs ----------------
    m = len(specs)
    variant_counts = {}
    for s in specs:
        variant_counts[s["domain"]] = variant_counts.get(s["domain"], 0) + 1
    summary = dict(
        lane="GB200-012_nhl_D_correlation_R3",
        sport="NHL",
        generated_utc=pd.Timestamp.now("UTC").isoformat(),
        decision_rule=dict(
            holdout_start=HOLD_DATE,
            band="0.80 <= price <= 0.95 for leg/ticket/cluster rules; pair rules use stated masks",
            bh_q=0.10, cluster_unit_real="placed_date", cluster_unit_kalshi="date",
            cluster_unit_fs="gid",
            folds="3 discovery date folds (by leg count) for real/Kalshi; 3 seasons for FS",
            verdict_rule=(
                "CONFIRMED = discovery n>=30 + BH q=0.10 pass + all valid folds same sign + "
                "holdout n>=20 + same-sign holdout primary metric; NOT CONFIRMED = BH fail, fold fail, or holdout sign flip; "
                "INCONCLUSIVE = small discovery n, holdout n<20, or no holdout coverage (FS/Kalshi)."
            ),
        ),
        variant_count=m, variant_counts=variant_counts,
        prior_lane_variant_count=143,
        cumulative_lane_variant_count=143 + m,
        bonferroni_threshold_10=0.10 / m if m else None,
        bonferroni_threshold_05=0.05 / m if m else None,
        cumulative_bonferroni_threshold_10=0.10 / (143 + m) if (143 + m) else None,
        redteam_diagnostics=out,
        variants=specs,
    )
    summary = m2.conv(summary)
    for v in summary["variants"]:
        v.pop("mask", None)
    (OUT_DIR / "d_corr_r3_result.json").write_text(json.dumps(summary, indent=1))
    with open(OUT_DIR / "d_corr_r3_ledger.jsonl", "w") as f:
        for v in summary["variants"]:
            f.write(json.dumps(v) + "\n")
    rows = []
    for v in summary["variants"]:
        dd = v["disc"]; h = v["hold"]
        rows.append(dict(
            variant_id=v["id"], domain=v["domain"], sport=v["sport"], label=v["label"],
            primary_metric=v.get("primary_metric"),
            disc_n=dd.get("n"), disc_hit=dd.get("hit"), disc_price=dd.get("price"),
            disc_edge=dd.get("edge"), disc_corr_excess=dd.get("corr_excess"),
            disc_p=dd.get("p"), disc_q_bh=v.get("q_bh"), bh_pass=v.get("bh_pass"),
            bonferroni_pass=v.get("bonferroni_pass"),
            fold_stability=v.get("fold_stability"),
            hold_n=h.get("n"), hold_hit=h.get("hit"), hold_price=h.get("price"),
            hold_edge=h.get("edge"), hold_corr_excess=h.get("corr_excess"),
            hold_p=h.get("p"), verdict=v.get("verdict"),
        ))
    pd.DataFrame(rows).to_csv(OUT_DIR / "d_corr_r3_ledger.csv", index=False)

    print("VARIANT_COUNTS", json.dumps(variant_counts), "TOTAL", m)
    vc = {}
    for v in summary["variants"]:
        key = v["verdict"].split(" (")[0]
        vc[key] = vc.get(key, 0) + 1
    print("VERDICT_COUNTS", vc)
    print("BH_PASS", sum(1 for v in summary["variants"] if v.get("bh_pass")),
          "BONF_10", sum(1 for v in summary["variants"] if v.get("bonferroni_pass")),
          "BONF_05", sum(1 for v in summary["variants"] if v.get("bonferroni_05_pass")))
    print("\nTOP VARIANTS BY DISCOVERY P:")
    for v in sorted(summary["variants"], key=lambda x: (x["disc"].get("p") is None, x["disc"].get("p") or 1))[:30]:
        dd = v["disc"]; h = v["hold"]
        pv = dd.get("p")
        pstr = "None" if pv is None else format(pv, ".2e")
        co = dd.get("corr_excess")
        print(f"{v['id']:52s} {v['domain']:12s} n={str(dd.get('n')):>6} hit={dd.get('hit') if dd.get('hit') is None else round(dd['hit'],4)} "
              f"edge={dd.get('edge') if dd.get('edge') is None else round(dd['edge'],4)} "
              f"corr={co if co is None else round(co,4)} p={pstr} q={v.get('q_bh') if v.get('q_bh') is None else round(v['q_bh'],3)} "
              f"fold={v.get('fold_stability')} hn={h.get('n')} | {v['verdict']}")
    print("\nREDTEAM_DIAG", json.dumps(summary["redteam_diagnostics"], indent=1))
    print("DONE")


if __name__ == "__main__":
    main()

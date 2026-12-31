#!/usr/bin/env python3
"""GB200-030-R3 — NFL F_submarkets refill pass 3 (new variants + red-team).

NFL only. Research only: no DB opens, no bets, no orders, no git operations.
Universes:
  U1 = real_distinct_legs.parquet, NFL, price 0.80-0.95 (real Kalshi ticket legs).
       Discovery = is_holdout==0; holdout = is_holdout==1 (placed >= 2026-12-28).
  U2 = kalshi_legs_85_95.csv.gz, NFL (real Kalshi pregame asks 85-95c, max 2026-12-26, no holdout).
  U3 = fs_parlay_legs.parquet, NFL, ask 0.80-0.95 (book_contract; supporting only, no holdout).

New pass-3 dimensions (not identical to pass 1/2; exact-mask dedupe is enforced):
  - U1: lead-time intervals (0.6-1h, 1-3h, 3-8h), obscure props (RSHYDS/PASSYDS/REC/TD x side x PROT),
        ticket-concentration bands (n_tickets), model/calibration gap thresholds, alt_spread vs spread,
        PROT-series red-team splits, and new-feature splits of the pass-2 qualified candidates.
  - U2: new quote-time intervals (<=5m, (10,20], (30,60], (60,120], >120), width>=4c / width<=1c,
        ask extremes (<=0.86, >=0.94), bid levels, game-legs / player-menu / series-count coverage proxies,
        leg_type & stat_family cells, implied-points (team/opp) context, and red-team splits of every
        pass-2 qualified cell.
  - U3: alt-depth / route / snap / target-share / wopr / season splits and red-team of top U3 cells
        (supporting only; no ROI/EDGE claim from book_contract prices).

Multiple testing: BH q=0.10 over all evaluated variants + Bonferroni 0.05/M.
Cluster bootstrap by game and by date (B=2000, conservative p = max(p_game, p_date)).
Frozen U1 discovery-qualified rules are scored ONCE on the untouched holdout at the end.
"""
import os, json, glob, re
import numpy as np
import pandas as pd
import importlib.util

ROOT = "/workspace/master-betting"
INP = os.path.join(ROOT, "research", "gb200_zero_miss", "inputs")
OUT = os.path.join(ROOT, "research", "freebuff_runs", "gb200_030_r3_work", "out")
os.makedirs(OUT, exist_ok=True)
HOLDOUT_START = "2026-12-28"
BH_Q = 0.10
B = 2000
SEED = 20261230


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


R1 = _load_mod("r1sub", os.path.join(ROOT, "research", "freebuff_runs",
                                      "gb200_030_work", "gb200_030_f_submarkets.py"))
R2 = _load_mod("r2sub", os.path.join(ROOT, "research", "freebuff_runs",
                                      "gb200_030_r2_work", "gb200_030_r2_nfl_subs.py"))


# ----------------------------------------------------------------------------- loaders (extend R2 features)
def load_u1():
    full = pd.read_parquet(os.path.join(INP, "real_distinct_legs.parquet"),
                           filters=[("sport", "==", "nfl")])
    full = full[(full["price"] >= 0.80) & (full["price"] <= 0.95)].reset_index(drop=True)
    u1 = R2.load_u1().reset_index(drop=True)
    assert len(u1) == len(full), (len(u1), len(full))
    assert (u1["market_ticker"].values == full["market_ticker"].values).all()
    for c in ["mtype2", "n_tickets", "injury_status", "tag"]:
        u1[c] = full[c].values
    u1["model_p"] = pd.to_numeric(u1["model_p"], errors="coerce")
    u1["cal_p"] = pd.to_numeric(u1["cal_p"], errors="coerce")
    u1["model_vs_cal"] = u1["model_p"] - u1["cal_p"]
    return u1


def load_u2():
    u2 = R2.load_u2().reset_index(drop=True)
    u2["team_implied"] = u2["total_line"] / 2.0 - u2["team_spread"] / 2.0
    u2["opp_implied"] = u2["total_line"] - u2["team_implied"]
    u2["n_players_game"] = u2.groupby("game")["player"].transform("nunique")
    u2["n_series_game"] = u2.groupby("game")["series"].transform("nunique")
    return u2


def load_u3():
    cols = ["leg_id", "sport", "season", "date", "gid", "market", "side", "line", "ask", "fair", "hit",
            "f_abs_spread", "f_total", "f_wind", "f_temp", "f_snap", "f_route",
            "f_target_share", "f_wopr", "f_line_vs_modal", "f_alt_line",
            "f_implied", "f_rest", "f_spread", "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te",
            "f_ewm5_stat", "f_ewm5_usage"]
    df = pd.read_parquet(os.path.join(INP, "fs_parlay_legs.parquet"),
                         columns=cols, filters=[("sport", "==", "NFL")]).copy()
    df = df[(df["ask"] >= 0.80) & (df["ask"] <= 0.95)].copy().reset_index(drop=True)
    # sanity: same row order as R2 loader
    r2u3 = R2.load_u3()
    assert len(df) == len(r2u3) and np.allclose(df["ask"].values, r2u3["ask"].values)
    df["alt_depth"] = df["f_line_vs_modal"].abs()
    df["imp_share"] = df["f_implied"] / df["f_total"]
    df["opp_imp"] = df["f_total"] - df["f_implied"]
    df["fav"] = df["f_spread"] < 0
    df["dog"] = df["f_spread"] > 0
    df["route_snap"] = df["f_route"] / df["f_snap"].clip(lower=0.1)
    med_alt = df.groupby("market")["f_alt_line"].transform("median")
    df["alt_ratio"] = df["f_alt_line"] / med_alt.clip(lower=1.0)
    df["season_str"] = df["season"].astype(str)
    return df


# ----------------------------------------------------------------------------- variant lists
def u1_variants():
    V = []

    def add(rule, fn, relation="new"):
        V.append(dict(id=f"U1R3-{len(V)+1:02d}", universe="U1", relation=relation,
                      rule=rule, mask=fn))

    # A. early vs late lines: new lead-time intervals and interactions
    for lo, hi, lab in [(0.6, 1, "lead0.6-1h"), (1, 3, "lead1-3h"), (3, 8, "lead3-8h")]:
        for side in ["no", "yes"]:
            add(f"{lab} & side={side}",
                lambda d, lo=lo, hi=hi, side=side: (d.lead_h > lo) & (d.lead_h <= hi) & (d.side == side))
    add("lead_h>3 & mtype=prop_recyds & side=no",
        lambda d: (d.lead_h > 3) & (d.mtype == "prop_recyds") & (d.side == "no"))
    add("lead_h>3 & mtype=prop_td & side=no",
        lambda d: (d.lead_h > 3) & (d.mtype == "prop_td") & (d.side == "no"))
    add("lead_h>3 & price<0.90 & side=no",
        lambda d: (d.lead_h > 3) & (d.price < 0.90) & (d.side == "no"))
    add("lead_h<=0.6 & side=no & price<0.90",
        lambda d: (d.lead_h <= 0.6) & (d.side == "no") & (d.price < 0.90))
    add("lead_h<=0.6 & mtype=prop_recyds & side=no",
        lambda d: (d.lead_h <= 0.6) & (d.mtype == "prop_recyds") & (d.side == "no"))
    add("lead_h>3 & prot=false & side=no",
        lambda d: (d.lead_h > 3) & (~d.prot_bool) & (d.side == "no"))
    add("lead_h>3 & price>=0.93 & side=no",
        lambda d: (d.lead_h > 3) & (d.price >= 0.93) & (d.side == "no"))
    add("lead_h>3 & side=no & n_tickets>=2",
        lambda d: (d.lead_h > 3) & (d.side == "no") & (d.n_tickets >= 2))

    # B. obscure props (whole markets x side, plus PROT / live splits)
    for mt in ["prop_rshyds", "prop_passyds", "prop_rec", "prop_td"]:
        for side in ["no", "yes"]:
            add(f"mtype={mt} & side={side}",
                lambda d, mt=mt, side=side: (d.mtype == mt) & (d.side == side))
    for mt in ["prop_rshyds", "prop_rec", "prop_td"]:
        add(f"mtype={mt} & prot=true & side=yes",
            lambda d, mt=mt: (d.mtype == mt) & d.prot_bool & (d.side == "yes"))
    add("mtype=prop_rshyds & live=false & side=no",
        lambda d: (d.mtype == "prop_rshyds") & (d.live == False) & (d.side == "no"))  # noqa: E712

    # C. ticket-concentration / low-liquidity proxy (n_tickets bands)
    for lab, fn in [
        ("n_tickets==1 & side=no", lambda d: (d.n_tickets == 1) & (d.side == "no")),
        ("n_tickets==1 & side=yes", lambda d: (d.n_tickets == 1) & (d.side == "yes")),
        ("n_tickets>=2 & side=no", lambda d: (d.n_tickets >= 2) & (d.side == "no")),
        ("n_tickets>=2 & side=yes", lambda d: (d.n_tickets >= 2) & (d.side == "yes")),
        ("n_tickets>=3 & side=no", lambda d: (d.n_tickets >= 3) & (d.side == "no")),
        ("n_tickets>=3 & side=yes", lambda d: (d.n_tickets >= 3) & (d.side == "yes")),
        ("n_tickets>=2 & mtype=prop_recyds & side=no",
         lambda d: (d.n_tickets >= 2) & (d.mtype == "prop_recyds") & (d.side == "no")),
        ("n_tickets>=2 & mtype=prop_recyds & side=yes",
         lambda d: (d.n_tickets >= 2) & (d.mtype == "prop_recyds") & (d.side == "yes")),
        ("n_tickets>=3 & price>=0.90 & side=no",
         lambda d: (d.n_tickets >= 3) & (d.price >= 0.90) & (d.side == "no")),
    ]:
        add(lab, fn)

    # D. model / calibration disagreements (new thresholds)
    for lab, fn in [
        ("model_gap<=-0.10", lambda d: d.model_gap <= -0.10),
        ("model_gap<=-0.10 & side=no", lambda d: (d.model_gap <= -0.10) & (d.side == "no")),
        ("model_gap>0.05 & side=no", lambda d: (d.model_gap > 0.05) & (d.side == "no")),
        ("model_p>=0.95 & side=no", lambda d: (d.model_p >= 0.95) & (d.side == "no")),
        ("model_p<0.85 & side=yes", lambda d: (d.model_p < 0.85) & (d.side == "yes")),
        ("model_vs_cal>=0.05 & side=no", lambda d: (d.model_vs_cal >= 0.05) & (d.side == "no")),
        ("model_vs_cal<=-0.05 & side=no", lambda d: (d.model_vs_cal <= -0.05) & (d.side == "no")),
        ("cal_p>=0.95 & side=no", lambda d: (d.cal_p >= 0.95) & (d.side == "no")),
        ("model_gap<=-0.05 & price>=0.90 & side=no",
         lambda d: (d.model_gap <= -0.05) & (d.price >= 0.90) & (d.side == "no")),
    ]:
        add(lab, fn)

    # E. alt lines (mtype2) vs main lines
    for lab, fn in [
        ("mtype2=alt_spread", lambda d: d.mtype2 == "alt_spread"),
        ("mtype2=alt_spread & side=no", lambda d: (d.mtype2 == "alt_spread") & (d.side == "no")),
        ("mtype2=spread & side=no", lambda d: (d.mtype2 == "spread") & (d.side == "no")),
        ("mtype2=spread & side=yes", lambda d: (d.mtype2 == "spread") & (d.side == "yes")),
    ]:
        add(lab, fn)

    # F. PROT-series red-team new splits
    for lab, fn, rel in [
        ("series_prot & side=yes & price>=0.90",
         lambda d: d.series_prot & (d.side == "yes") & (d.price >= 0.90),
         "redteam_refines:prot_series_avoid"),
        ("series_prot & side=yes & live=false",
         lambda d: d.series_prot & (d.side == "yes") & (d.live == False),  # noqa: E712
         "redteam_refines:prot_series_avoid"),
        ("series_prot & price<0.90 & live=false",
         lambda d: d.series_prot & (d.price < 0.90) & (d.live == False),  # noqa: E712
         "redteam_refines:prot_series_avoid"),
        ("series_prot & mtype=prop_recyds & side=yes",
         lambda d: d.series_prot & (d.mtype == "prop_recyds") & (d.side == "yes"),
         "redteam_refines:prot_series_avoid"),
        ("prot=true & side=yes & price>=0.90",
         lambda d: d.prot_bool & (d.side == "yes") & (d.price >= 0.90),
         "redteam_refines:prot_avoid"),
        ("prot=true & side=yes & live=false",
         lambda d: d.prot_bool & (d.side == "yes") & (d.live == False),  # noqa: E712
         "redteam_refines:prot_avoid"),
    ]:
        add(lab, fn, relation=rel)

    # G. red-team splits of pass-2 qualified U1 candidates
    for lab, fn, rel in [
        ("live=false & side=no & price>=0.90 & mtype=prop_recyds",
         lambda d: (d.live == False) & (d.side == "no") & (d.price >= 0.90) & (d.mtype == "prop_recyds"),  # noqa: E712
         "redteam_refines:GB200-030-R2-U1R2-42/44"),
        ("live=false & side=no & price>=0.90 & price<0.93",
         lambda d: (d.live == False) & (d.side == "no") & (d.price >= 0.90) & (d.price < 0.93),  # noqa: E712
         "redteam_refines:GB200-030-R2-U1R2-44"),
        ("live=false & side=no & price>=0.93",
         lambda d: (d.live == False) & (d.side == "no") & (d.price >= 0.93),  # noqa: E712
         "redteam_refines:GB200-030-R2-U1R2-44"),
        ("live=false & side=no & price>=0.90 & prot=false",
         lambda d: (d.live == False) & (d.side == "no") & (d.price >= 0.90) & (~d.prot_bool),  # noqa: E712
         "redteam_refines:GB200-030-R2-U1R2-44"),
        ("mtype=prop_recyds & line>=60 & side=no & live=false & price>=0.90",
         lambda d: (d.mtype == "prop_recyds") & (d.line_num >= 60) & (d.side == "no") &
         (d.live == False) & (d.price >= 0.90),  # noqa: E712
         "redteam_refines:GB200-030-R2-U1R2-38"),
        ("mtype=prop_recyds & line>=60 & side=no & live=false & lead_h>3",
         lambda d: (d.mtype == "prop_recyds") & (d.line_num >= 60) & (d.side == "no") &
         (d.live == False) & (d.lead_h > 3),  # noqa: E712
         "redteam_refines:GB200-030-R2-U1R2-38"),
        ("at_max_ex & side=no & live=false",
         lambda d: d.at_max_ex & (d.side == "no") & (d.live == False),  # noqa: E712
         "redteam_refines:GB200-030-R2-U1R2-29"),
        ("at_max_ex & mtype=prop_recyds & side=no & price>=0.90",
         lambda d: d.at_max_ex & (d.mtype == "prop_recyds") & (d.side == "no") & (d.price >= 0.90),
         "redteam_refines:GB200-030-R2-U1R2-29"),
        ("pl_single & mtype=prop_recyds & side=yes & price>=0.90",
         lambda d: d.pl_single & (d.mtype == "prop_recyds") & (d.side == "yes") & (d.price >= 0.90),
         "redteam_refines:GB200-030-R2-U1R2-24"),
        ("mtype=prop_recyds & line<=25 & side=yes & price>=0.90",
         lambda d: (d.mtype == "prop_recyds") & (d.line_num <= 25) & (d.side == "yes") & (d.price >= 0.90),
         "redteam_refines:GB200-030-U1-02"),
        ("live=false & side=no & price>=0.90 & mtype=prop_td",
         lambda d: (d.live == False) & (d.side == "no") & (d.price >= 0.90) & (d.mtype == "prop_td"),  # noqa: E712
         "redteam_refines:GB200-030-R2-U1R2-44"),
        ("lead_h>3 & side=no & live=false",
         lambda d: (d.lead_h > 3) & (d.side == "no") & (d.live == False),  # noqa: E712
         "redteam_refines:GB200-030-R2-U1R2-10/47"),
    ]:
        add(lab, fn, relation=rel)
    return V


def u2_variants():
    V = []

    def add(rule, fn, relation="new"):
        V.append(dict(id=f"U2R3-{len(V)+1:02d}", universe="U2", relation=relation,
                      rule=rule, mask=fn))

    # A. early vs late quote-time intervals (new) + side
    for lo, hi, lab in [(0, 5, "quote<=5m"), (10, 20, "quote10-20m"),
                        (30, 60, "quote30-60m"), (60, 120, "quote60-120m"),
                        (120, 1e9, "quote>120m")]:
        for side in ["no", "yes"]:
            add(f"{lab} & side={side}",
                lambda d, lo=lo, hi=hi, side=side: (d.quote_minutes_before_start > lo) &
                (d.quote_minutes_before_start <= hi) & (d.side == side))
    for lab, fn, rel in [
        ("quote<=5m & series=KXNFLRECYDS & side=no",
         lambda d: (d.quote_minutes_before_start <= 5) & (d.series == "KXNFLRECYDS") & (d.side == "no"),
         "redteam_refines:quote_time_series"),
        ("quote<=5m & series=KXNFLRECYDS & side=yes",
         lambda d: (d.quote_minutes_before_start <= 5) & (d.series == "KXNFLRECYDS") & (d.side == "yes"),
         "redteam_refines:quote_time_series"),
        ("quote<=5m & series=KXNFLREC & side=yes",
         lambda d: (d.quote_minutes_before_start <= 5) & (d.series == "KXNFLREC") & (d.side == "yes"),
         "redteam_refines:quote_time_series"),
        ("quote<=5m & series=KXNFLREC & side=no",
         lambda d: (d.quote_minutes_before_start <= 5) & (d.series == "KXNFLREC") & (d.side == "no"),
         "redteam_refines:quote_time_series"),
        ("quote>=60m & side=yes",
         lambda d: (d.quote_minutes_before_start >= 60) & (d.side == "yes"),
         "redteam_refines:prior_U2_quote>=60"),
    ]:
        add(lab, fn, relation=rel)

    # B. liquidity / width / ask-bid extremes / game coverage proxies
    for lab, fn in [
        ("width>=4c", lambda d: d.width >= 0.04),
        ("width>=4c & side=no", lambda d: (d.width >= 0.04) & (d.side == "no")),
        ("width>=4c & side=yes", lambda d: (d.width >= 0.04) & (d.side == "yes")),
        ("width<=1c & side=yes", lambda d: (d.width <= 0.01) & (d.side == "yes")),
        ("width<=1c & side=no", lambda d: (d.width <= 0.01) & (d.side == "no")),
        ("ask<=0.86 & side=yes", lambda d: (d.ask <= 0.86) & (d.side == "yes")),
        ("ask<=0.86 & side=no", lambda d: (d.ask <= 0.86) & (d.side == "no")),
        ("ask>=0.94 & side=yes", lambda d: (d.ask >= 0.94) & (d.side == "yes")),
        ("ask>=0.94 & side=no", lambda d: (d.ask >= 0.94) & (d.side == "no")),
        ("bid>=0.92 & side=no", lambda d: (d.bid >= 0.92) & (d.side == "no")),
        ("bid>=0.92 & side=yes", lambda d: (d.bid >= 0.92) & (d.side == "yes")),
        ("bid<=0.80 & side=yes", lambda d: (d.bid <= 0.80) & (d.side == "yes")),
        ("bid<=0.80 & side=no", lambda d: (d.bid <= 0.80) & (d.side == "no")),
        ("game_legs>=40 & side=no", lambda d: (d.game_legs >= 40) & (d.side == "no")),
        ("game_legs>=40 & side=yes", lambda d: (d.game_legs >= 40) & (d.side == "yes")),
        ("game_legs>=120 & side=no", lambda d: (d.game_legs >= 120) & (d.side == "no")),
        ("game_legs>=120 & side=yes", lambda d: (d.game_legs >= 120) & (d.side == "yes")),
        ("game_legs<=30 & side=yes", lambda d: (d.game_legs <= 30) & (d.side == "yes")),
        ("n_players_game<=8 & side=yes", lambda d: (d.n_players_game <= 8) & (d.side == "yes")),
        ("n_players_game<=8 & side=no", lambda d: (d.n_players_game <= 8) & (d.side == "no")),
        ("n_players_game>=16 & side=yes", lambda d: (d.n_players_game >= 16) & (d.side == "yes")),
        ("n_series_game<=2 & side=yes", lambda d: (d.n_series_game <= 2) & (d.side == "yes")),
        ("player_lines==2 & side=yes", lambda d: (d.player_lines == 2) & (d.side == "yes")),
        ("player_lines==2 & side=no", lambda d: (d.player_lines == 2) & (d.side == "no")),
        ("player_lines>=4 & side=yes", lambda d: (d.player_lines >= 4) & (d.side == "yes")),
        ("player_lines>=4 & side=no", lambda d: (d.player_lines >= 4) & (d.side == "no")),
    ]:
        add(lab, fn)

    # C. leg_type / stat_family cells (new)
    for lab, fn in [
        ("leg_type=player_no & series=KXNFLRECYDS",
         lambda d: (d.leg_type == "player_no") & (d.series == "KXNFLRECYDS")),
        ("leg_type=player_no & series=KXNFLREC & side=no",
         lambda d: (d.leg_type == "player_no") & (d.series == "KXNFLREC") & (d.side == "no")),
        ("leg_type=player_no & series=KXNFLRSHYDS & side=no",
         lambda d: (d.leg_type == "player_no") & (d.series == "KXNFLRSHYDS") & (d.side == "no")),
        ("leg_type=player_no & series=KXNFLPASSYDS",
         lambda d: (d.leg_type == "player_no") & (d.series == "KXNFLPASSYDS")),
        ("leg_type=player_yes & series=KXNFLRECYDS",
         lambda d: (d.leg_type == "player_yes") & (d.series == "KXNFLRECYDS")),
        ("leg_type=game_team & side=no", lambda d: (d.leg_type == "game_team") & (d.side == "no")),
        ("leg_type=game_team & side=yes", lambda d: (d.leg_type == "game_team") & (d.side == "yes")),
        ("leg_type=game_total & side=no", lambda d: (d.leg_type == "game_total") & (d.side == "no")),
        ("leg_type=game_total & side=yes", lambda d: (d.leg_type == "game_total") & (d.side == "yes")),
        ("stat_family=Receiving & side=yes", lambda d: (d.stat_family == "Receiving") & (d.side == "yes")),
        ("stat_family=Rushing & side=yes", lambda d: (d.stat_family == "Rushing") & (d.side == "yes")),
        ("stat_family=Passing & side=yes", lambda d: (d.stat_family == "Passing") & (d.side == "yes")),
        ("stat_family=Rushing & side=no", lambda d: (d.stat_family == "Rushing") & (d.side == "no")),
        ("stat_family=Passing & side=no", lambda d: (d.stat_family == "Passing") & (d.side == "no")),
    ]:
        add(lab, fn)

    # D. implied-points context (new derived from schedule join)
    for lab, fn in [
        ("team_implied>=25 & side=yes", lambda d: (d.team_implied >= 25) & (d.side == "yes")),
        ("team_implied>=25 & side=no", lambda d: (d.team_implied >= 25) & (d.side == "no")),
        ("team_implied<=17 & side=yes", lambda d: (d.team_implied <= 17) & (d.side == "yes")),
        ("team_implied<=17 & side=no", lambda d: (d.team_implied <= 17) & (d.side == "no")),
        ("opp_implied>=25 & side=yes", lambda d: (d.opp_implied >= 25) & (d.side == "yes")),
        ("opp_implied>=25 & side=no", lambda d: (d.opp_implied >= 25) & (d.side == "no")),
        ("opp_implied<=17 & side=yes", lambda d: (d.opp_implied <= 17) & (d.side == "yes")),
        ("opp_implied<=17 & side=no", lambda d: (d.opp_implied <= 17) & (d.side == "no")),
        ("total>=47 & series=KXNFLRSHYDS & side=no",
         lambda d: (d.total_line >= 47) & (d.series == "KXNFLRSHYDS") & (d.side == "no")),
        ("total<=41 & series=KXNFLRECYDS & side=yes",
         lambda d: (d.total_line <= 41) & (d.series == "KXNFLRECYDS") & (d.side == "yes")),
        ("abs_spread>=10 & side=no", lambda d: (d.abs_spread >= 10) & (d.side == "no")),
        ("abs_spread>=10 & side=yes", lambda d: (d.abs_spread >= 10) & (d.side == "yes")),
        ("abs_spread7-14 & side=no", lambda d: (d.abs_spread >= 7) & (d.abs_spread < 14) & (d.side == "no")),
        ("team_dog & total>=47 & side=yes",
         lambda d: d.team_dog & (d.total_line >= 47) & (d.side == "yes")),
        ("team_fav & total<=41 & side=no",
         lambda d: d.team_fav & (d.total_line <= 41) & (d.side == "no")),
    ]:
        add(lab, fn)

    # E. red-team splits of pass-2 qualified U2 cells
    qt25 = lambda d: np.isclose(d.quote_minutes_before_start.to_numpy(), 25, atol=0.6)  # noqa: E731
    rt = "redteam_refines:GB200-030-R2"
    for lab, fn in [
        ("is_home & side=yes & series=KXNFLPASSYDS & quote<=15",
         lambda d: d.is_home & (d.side == "yes") & (d.series == "KXNFLPASSYDS") &
         (d.quote_minutes_before_start <= 15)),
        ("is_home & side=yes & series=KXNFLPASSYDS & ask>=0.91",
         lambda d: d.is_home & (d.side == "yes") & (d.series == "KXNFLPASSYDS") & (d.ask >= 0.91)),
        ("is_home & side=yes & series=KXNFLPASSYDS & at_min",
         lambda d: d.is_home & (d.side == "yes") & (d.series == "KXNFLPASSYDS") & d.at_min),
        ("is_home & side=yes & series=KXNFLPASSYDS & team_fav",
         lambda d: d.is_home & (d.side == "yes") & (d.series == "KXNFLPASSYDS") & d.team_fav),
        ("is_home & side=yes & series=KXNFLPASSYDS & team_dog",
         lambda d: d.is_home & (d.side == "yes") & (d.series == "KXNFLPASSYDS") & d.team_dog),
        ("is_home & side=yes & ask<=0.89",
         lambda d: d.is_home & (d.side == "yes") & (d.ask <= 0.89)),
        ("is_home & side=yes & ask>=0.91",
         lambda d: d.is_home & (d.side == "yes") & (d.ask >= 0.91)),
        ("is_home & side=yes & at_min",
         lambda d: d.is_home & (d.side == "yes") & d.at_min),
        ("quote_at_25m & side=yes & series=KXNFLREC",
         lambda d: qt25(d) & (d.side.to_numpy() == "yes") & (d.series.to_numpy() == "KXNFLREC")),
        ("quote_at_25m & side=yes & series=KXNFLRSHYDS",
         lambda d: qt25(d) & (d.side.to_numpy() == "yes") & (d.series.to_numpy() == "KXNFLRSHYDS")),
        ("quote_at_25m & side=yes & series=KXNFLPASSYDS",
         lambda d: qt25(d) & (d.side.to_numpy() == "yes") & (d.series.to_numpy() == "KXNFLPASSYDS")),
        ("quote_at_25m & side=yes & ask<=0.89",
         lambda d: qt25(d) & (d.side.to_numpy() == "yes") & (d.ask.to_numpy() <= 0.89)),
        ("quote_at_25m & side=yes & team_dog",
         lambda d: qt25(d) & (d.side.to_numpy() == "yes") & d.team_dog.to_numpy(dtype=bool)),
        ("RECYDS line<=25 & side=yes & is_away",
         lambda d: (d.series == "KXNFLRECYDS") & (d.line_num <= 25) & (d.side == "yes") & d.is_away),
        ("RECYDS line<=25 & side=yes & at_max",
         lambda d: (d.series == "KXNFLRECYDS") & (d.line_num <= 25) & (d.side == "yes") & d.at_max),
        ("RECYDS line<=25 & side=yes & ask>=0.91",
         lambda d: (d.series == "KXNFLRECYDS") & (d.line_num <= 25) & (d.side == "yes") & (d.ask >= 0.91)),
        ("RECYDS line<=25 & side=yes & total>=47",
         lambda d: (d.series == "KXNFLRECYDS") & (d.line_num <= 25) & (d.side == "yes") & (d.total_line >= 47)),
        ("RECYDS line<=25 & side=yes & abs_spread<=3",
         lambda d: (d.series == "KXNFLRECYDS") & (d.line_num <= 25) & (d.side == "yes") & (d.abs_spread <= 3)),
        ("PASSYDS line<=200 & side=yes & is_away",
         lambda d: (d.series == "KXNFLPASSYDS") & (d.line_num <= 200) & (d.side == "yes") & d.is_away),
        ("PASSYDS line<=200 & side=yes & at_max",
         lambda d: (d.series == "KXNFLPASSYDS") & (d.line_num <= 200) & (d.side == "yes") & d.at_max),
        ("PASSYDS line<=200 & side=yes & quote<=15",
         lambda d: (d.series == "KXNFLPASSYDS") & (d.line_num <= 200) & (d.side == "yes") &
         (d.quote_minutes_before_start <= 15)),
        ("PASSYDS line<=200 & side=yes & ask>=0.90",
         lambda d: (d.series == "KXNFLPASSYDS") & (d.line_num <= 200) & (d.side == "yes") & (d.ask >= 0.90)),
        ("player_yes & time15-60 & series=KXNFLPASSYDS",
         lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 15) &
         (d.quote_minutes_before_start <= 60) & (d.series == "KXNFLPASSYDS")),
        ("player_yes & time15-60 & ask<=0.89",
         lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 15) &
         (d.quote_minutes_before_start <= 60) & (d.ask <= 0.89)),
        ("player_yes & time15-60 & ask>=0.91",
         lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 15) &
         (d.quote_minutes_before_start <= 60) & (d.ask >= 0.91)),
        ("player_yes & time20-30 & series=KXNFLRECYDS",
         lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 20) &
         (d.quote_minutes_before_start <= 30) & (d.series == "KXNFLRECYDS")),
        ("player_yes & time20-30 & series=KXNFLREC",
         lambda d: (d.leg_type == "player_yes") & (d.quote_minutes_before_start > 20) &
         (d.quote_minutes_before_start <= 30) & (d.series == "KXNFLREC")),
        ("quote_at_30m & side=no & series=KXNFLPASSYDS",
         lambda d: np.isclose(d.quote_minutes_before_start.to_numpy(), 30, atol=0.6) &
         (d.side.to_numpy() == "no") & (d.series.to_numpy() == "KXNFLPASSYDS")),
        ("quote_at_30m & side=no & team_fav",
         lambda d: np.isclose(d.quote_minutes_before_start.to_numpy(), 30, atol=0.6) &
         (d.side.to_numpy() == "no") & d.team_fav.to_numpy(dtype=bool)),
        ("quote_at_30m & side=no & ask>=0.91",
         lambda d: np.isclose(d.quote_minutes_before_start.to_numpy(), 30, atol=0.6) &
         (d.side.to_numpy() == "no") & (d.ask.to_numpy() >= 0.91)),
        ("quote_at_30m & side=no & abs_spread>=7",
         lambda d: np.isclose(d.quote_minutes_before_start.to_numpy(), 30, atol=0.6) &
         (d.side.to_numpy() == "no") & (d.abs_spread.to_numpy() >= 7)),
        ("quote>=60 & team_fav & side=yes",
         lambda d: (d.quote_minutes_before_start >= 60) & d.team_fav & (d.side == "yes")),
        ("quote>=60 & team_dog",
         lambda d: (d.quote_minutes_before_start >= 60) & d.team_dog),
        ("quote<=15 & team_fav & side=no & series=KXNFLRECYDS",
         lambda d: (d.quote_minutes_before_start <= 15) & d.team_fav & (d.side == "no") &
         (d.series == "KXNFLRECYDS")),
        ("quote<=15 & team_fav & side=no & ask>=0.91",
         lambda d: (d.quote_minutes_before_start <= 15) & d.team_fav & (d.side == "no") &
         (d.ask >= 0.91)),
        ("total<=41 & series=KXNFLREC & side=yes & is_home",
         lambda d: (d.total_line <= 41) & (d.series == "KXNFLREC") & (d.side == "yes") & d.is_home),
        ("total<=41 & series=KXNFLREC & side=yes & at_min",
         lambda d: (d.total_line <= 41) & (d.series == "KXNFLREC") & (d.side == "yes") & d.at_min),
        ("total<=41 & series=KXNFLREC & side=yes & quote<=15",
         lambda d: (d.total_line <= 41) & (d.series == "KXNFLREC") & (d.side == "yes") &
         (d.quote_minutes_before_start <= 15)),
        ("abs_spread<=3 & series=KXNFLPASSYDS & side=no & is_home",
         lambda d: (d.abs_spread <= 3) & (d.series == "KXNFLPASSYDS") & (d.side == "no") & d.is_home),
        ("abs_spread<=3 & series=KXNFLPASSYDS & side=no & ask>=0.91",
         lambda d: (d.abs_spread <= 3) & (d.series == "KXNFLPASSYDS") & (d.side == "no") &
         (d.ask >= 0.91)),
        ("abs_spread<=3 & series=KXNFLPASSYDS & side=no & quote<=15",
         lambda d: (d.abs_spread <= 3) & (d.series == "KXNFLPASSYDS") & (d.side == "no") &
         (d.quote_minutes_before_start <= 15)),
        ("at_min & side=yes & series=KXNFLRECYDS & ask<=0.89",
         lambda d: d.at_min & (d.side == "yes") & (d.series == "KXNFLRECYDS") & (d.ask <= 0.89)),
        ("at_min & side=yes & series=KXNFLRECYDS & team_dog",
         lambda d: d.at_min & (d.side == "yes") & (d.series == "KXNFLRECYDS") & d.team_dog),
        ("at_min & side=yes & series=KXNFLRECYDS & quote<=15",
         lambda d: d.at_min & (d.side == "yes") & (d.series == "KXNFLRECYDS") &
         (d.quote_minutes_before_start <= 15)),
        ("at_min & side=yes & series=KXNFLPASSYDS & ask<=0.89",
         lambda d: d.at_min & (d.side == "yes") & (d.series == "KXNFLPASSYDS") & (d.ask <= 0.89)),
        ("at_min & side=yes & series=KXNFLPASSYDS & quote<=15",
         lambda d: d.at_min & (d.side == "yes") & (d.series == "KXNFLPASSYDS") &
         (d.quote_minutes_before_start <= 15)),
        ("at_min & side=no & series=KXNFLRECYDS",
         lambda d: d.at_min & (d.side == "no") & (d.series == "KXNFLRECYDS")),
        ("at_min & side=no & series=KXNFLRSHYDS",
         lambda d: d.at_min & (d.side == "no") & (d.series == "KXNFLRSHYDS")),
    ]:
        add(lab, fn, relation=rt)
    return V


def u3_variants():
    V = []

    def add(rule, fn, relation="new_derived"):
        V.append(dict(id=f"U3R3-{len(V)+1:02d}", universe="U3", relation=relation,
                      rule=rule, mask=fn))

    for lab, fn in [
        ("alt_depth>=5 & side=NO", lambda d: (d.alt_depth >= 5) & (d.side == "NO")),
        ("alt_depth>=15 & side=NO", lambda d: (d.alt_depth >= 15) & (d.side == "NO")),
        ("alt_depth<=2 & side=NO", lambda d: (d.alt_depth <= 2) & (d.side == "NO")),
        ("f_alt_line<=5 & side=NO", lambda d: (d.f_alt_line <= 5) & (d.side == "NO")),
        ("f_alt_line>=30 & side=NO", lambda d: (d.f_alt_line >= 30) & (d.side == "NO")),
        ("f_target_share>=0.2 & side=NO", lambda d: (d.f_target_share >= 0.2) & (d.side == "NO")),
        ("f_target_share<=0.1 & side=NO", lambda d: (d.f_target_share <= 0.1) & (d.side == "NO")),
        ("f_wopr>=0.5 & market=player_reception_yds & NO",
         lambda d: (d.f_wopr >= 0.5) & (d.market == "player_reception_yds") & (d.side == "NO")),
        ("f_wopr>=0.5 & market=player_receptions & NO",
         lambda d: (d.f_wopr >= 0.5) & (d.market == "player_receptions") & (d.side == "NO")),
        ("f_wopr>=0.5 & side=NO", lambda d: (d.f_wopr >= 0.5) & (d.side == "NO")),
        ("f_route>=0.8 & side=NO", lambda d: (d.f_route >= 0.8) & (d.side == "NO")),
        ("f_route<=0.4 & side=NO", lambda d: (d.f_route <= 0.4) & (d.side == "NO")),
        ("f_is_qb==1 & side=NO", lambda d: (d.f_is_qb == 1) & (d.side == "NO")),
        ("f_ewm5_stat>=0 & side=NO", lambda d: (d.f_ewm5_stat >= 0) & (d.side == "NO")),
        ("season=2023-24 & side=NO", lambda d: (d.season_str == "2023-24") & (d.side == "NO")),
        ("season=2024-25 & side=NO", lambda d: (d.season_str == "2024-25") & (d.side == "NO")),
        ("season=2023-24 & market=player_reception_yds & NO",
         lambda d: (d.season_str == "2023-24") & (d.market == "player_reception_yds") & (d.side == "NO")),
        ("season=2024-25 & market=player_reception_yds & NO",
         lambda d: (d.season_str == "2024-25") & (d.market == "player_reception_yds") & (d.side == "NO")),
    ]:
        add(lab, fn)

    for _item in [
        ("fav & side=NO & season=2023-24",
         lambda d: d.fav & (d.side == "NO") & (d.season_str == "2023-24"),
         "redteam_refines:U3R2-01"),
        ("fav & side=NO & season=2024-25",
         lambda d: d.fav & (d.side == "NO") & (d.season_str == "2024-25"),
         "redteam_refines:U3R2-01"),
        ("fav & side=NO & market=player_receptions",
         lambda d: d.fav & (d.side == "NO") & (d.market == "player_receptions"),
         "redteam_refines:U3R2-01/06"),
        ("fav & side=NO & market=player_rush_yds",
         lambda d: d.fav & (d.side == "NO") & (d.market == "player_rush_yds"),
         "redteam_refines:U3R2-01"),
        ("dog & side=NO & market=player_receptions",
         lambda d: d.dog & (d.side == "NO") & (d.market == "player_receptions"),
         "redteam_refines:U3R2-03"),
        ("imp_share>=0.55 & side=NO & season=2024-25",
         lambda d: (d.imp_share >= 0.55) & (d.side == "NO") & (d.season_str == "2024-25"),
         "redteam_refines:U3R2-11"),
        ("f_line_vs_modal>=1 & side=NO & season=2024-25",
         lambda d: (d.f_line_vs_modal >= 1) & (d.side == "NO") & (d.season_str == "2024-25"),
         "redteam_refines:U3R2-02"),
        ("f_line_vs_modal>=1 & side=NO & season=2023-24",
         lambda d: (d.f_line_vs_modal >= 1) & (d.side == "NO") & (d.season_str == "2023-24"),
         "redteam_refines:U3R2-02"),
        ("f_temp>=70 & side=NO & season=2024-25",
         lambda d: (d.f_temp >= 70) & (d.side == "NO") & (d.season_str == "2024-25"),
         "redteam_refines:U3R2-23"),
        ("f_temp>=70 & side=NO & season=2023-24",
         lambda d: (d.f_temp >= 70) & (d.side == "NO") & (d.season_str == "2023-24"),
         "redteam_refines:U3R2-23"),
        ("f_implied>=25 & side=NO", lambda d: (d.f_implied >= 25) & (d.side == "NO")),
        ("f_implied<=17 & side=NO", lambda d: (d.f_implied <= 17) & (d.side == "NO")),
        ("f_total>=47 & side=NO", lambda d: (d.f_total >= 47) & (d.side == "NO")),
        ("f_total<=41 & side=NO", lambda d: (d.f_total <= 41) & (d.side == "NO")),
        ("f_rest<=5 & side=NO", lambda d: (d.f_rest <= 5) & (d.side == "NO")),
        ("f_rest>=14 & side=NO", lambda d: (d.f_rest >= 14) & (d.side == "NO")),
        ("f_wind>=15 & side=NO", lambda d: (d.f_wind >= 15) & (d.side == "NO")),
        ("f_temp<=40 & side=NO", lambda d: (d.f_temp <= 40) & (d.side == "NO")),
    ]:
        lab, fn = _item[0], _item[1]
        rel = _item[2] if len(_item) == 3 else "new_derived"
        add(lab, fn, relation=rel)
    return V


# ----------------------------------------------------------------------------- prior mask dedupe
def prior_mask_hashes(varlists, df):
    out = {}
    rdf = df.reset_index(drop=True)
    for varlist in varlists:
        for v in varlist:
            try:
                m = np.asarray(v["mask"](rdf), dtype=bool)
            except Exception:
                continue
            if len(m) == len(rdf) and int(m.sum()) > 0:
                out[np.packbits(m).tobytes()] = v["rule"]
    return out


def main():
    rng = np.random.default_rng(SEED)
    u1_all = load_u1()
    u2_all = load_u2()
    u3_all = load_u3()

    u2_dates_max = str(u2_all["date"].max())
    u3_dates_max = str(u3_all["date"].max())
    assert u2_dates_max < HOLDOUT_START, f"U2 has rows on/after holdout: {u2_dates_max}"
    assert u3_dates_max < HOLDOUT_START, f"U3 has rows on/after holdout: {u3_dates_max}"

    u1_disc = u1_all[u1_all["is_holdout"] == 0].copy().reset_index(drop=True)
    u1_hold = u1_all[u1_all["is_holdout"] == 1].copy().reset_index(drop=True)
    u2_disc = u2_all.copy().reset_index(drop=True)
    u3_disc = u3_all.copy().reset_index(drop=True)

    # prior exact-mask hashes: pass 1 (R1) + pass 2 (R2) + T5 sweep cells
    p1h1 = prior_mask_hashes([R1.u1_variants()], u1_disc)
    p1h2 = prior_mask_hashes([R1.u2_variants()], u2_disc)
    p1h3 = prior_mask_hashes([R1.u3_variants()], u3_disc)
    p2h1 = prior_mask_hashes([R2.u1_variants()], u1_disc)
    p2h2 = prior_mask_hashes([R2.u2_variants()], u2_disc)
    p2h3 = prior_mask_hashes([R2.u3_variants()], u3_disc)
    t5h1, t5n1, t5s1 = R2.load_t5_hashes(u1_disc, "U1")
    t5h2, t5n2, t5s2 = R2.load_t5_hashes(u2_disc, "U2")
    prior_h = {
        "U1": {**p1h1, **p2h1, **t5h1},
        "U2": {**p1h2, **p2h2, **t5h2},
        "U3": {**p1h3, **p2h3},
    }

    prior_rules = set(R2.load_prior_rule_strings())
    try:
        b2 = pd.read_csv(os.path.join(ROOT, "research", "freebuff_runs", "gb200_030_r2_work",
                                      "out", "gb200_030_r2_variant_ledger.csv"))
        prior_rules.update(b2["rule"].astype(str).str.strip().str.lower().unique())
    except Exception:
        pass

    def dedupe(variants, df, uh):
        seen = {}
        kept, dropped = [], []
        rdf = df.reset_index(drop=True)
        for v in variants:
            m = np.asarray(v["mask"](rdf), dtype=bool)
            if len(m) != len(rdf):
                raise RuntimeError(f"mask length mismatch {v['id']}")
            if int(m.sum()) == 0:
                kept.append(v)
                continue
            key = np.packbits(m).tobytes()
            if key in seen:
                dropped.append((v["id"], v["rule"], "dup_within_pass:" + seen[key]))
                continue
            if key in uh:
                dropped.append((v["id"], v["rule"], "dup_prior:" + str(uh[key])))
                continue
            if v["rule"].strip().lower() in prior_rules:
                dropped.append((v["id"], v["rule"], "dup_prior_rule_text"))
                continue
            seen[key] = v["id"]
            kept.append(v)
        return kept, dropped

    v1_def, v2_def, v3_def = u1_variants(), u2_variants(), u3_variants()
    v1, d1 = dedupe(v1_def, u1_disc, prior_h["U1"])
    v2, d2 = dedupe(v2_def, u2_disc, prior_h["U2"])
    v3, d3 = dedupe(v3_def, u3_disc, prior_h["U3"])
    dropped_all = d1 + d2 + d3

    r1 = R1.evaluate_universe("U1", u1_disc, "price", "game_key", "placed_date", "placed_date", v1, rng)
    r2 = R1.evaluate_universe("U2", u2_disc, "ask", "game", "date", "date", v2, rng, hit_col="outcome_hit")
    r3 = R1.evaluate_universe("U3", u3_disc, "ask", "gid", "date", "date", v3, rng)

    ledger = pd.concat([r1, r2, r3], ignore_index=True)
    evaluated = ledger["n"] > 0
    p = ledger["p_primary"].where(evaluated, np.nan)
    ledger["bh_q"] = np.nan
    ledger.loc[evaluated, "bh_q"] = R1.bh_qvalues(p[evaluated].to_numpy())
    M = int(evaluated.sum())
    ledger["bonf_alpha"] = 0.05 / max(M, 1)
    ledger["bonf_pass"] = (ledger["p_primary"] <= ledger["bonf_alpha"]) & evaluated
    ledger["bh_pass"] = (ledger["bh_q"] <= BH_Q) & evaluated
    ledger["direction"] = np.where(ledger["edge"] > 0, "KEEP",
                                   np.where(ledger["edge"] < 0, "AVOID", "FLAT"))
    ledger["bh_q_univ"] = np.nan
    for uname in ["U1", "U2", "U3"]:
        m = (ledger["universe"] == uname) & evaluated
        if m.sum() > 0:
            ledger.loc[m, "bh_q_univ"] = R1.bh_qvalues(ledger.loc[m, "p_primary"].to_numpy())
    ledger["disc_qualified"] = (
        (ledger["n"] >= 20) & ledger["bh_pass"] &
        (ledger["folds_tested"] >= 2) & (ledger["folds_same_sign"] >= 2)
    )
    ledger["frozen_candidate"] = (ledger["universe"] == "U1") & ledger["disc_qualified"]

    frozen_ids = ledger.loc[ledger["frozen_candidate"], "variant_id"].tolist()
    frozen_variants = [v for v in v1 if v["id"] in frozen_ids]
    if frozen_variants:
        hold_df = R1.score_holdout(u1_hold, "price", frozen_variants)
    else:
        hold_df = pd.DataFrame(columns=["variant_id", "hold_n", "hold_hit", "hold_ref",
                                        "hold_edge", "hold_games", "hold_dates"])
    ledger = ledger.merge(hold_df, on="variant_id", how="left")
    for c in ["hold_n", "hold_hit", "hold_ref", "hold_edge", "hold_games", "hold_dates"]:
        ledger[c] = ledger[c].where(ledger["frozen_candidate"], np.nan)

    def verdict(row):
        if not bool(row["disc_qualified"]):
            return "NOT CONFIRMED"
        if row["universe"] != "U1":
            return "INCONCLUSIVE"
        hn = row.get("hold_n", np.nan)
        if pd.isna(hn) or hn == 0:
            return "INCONCLUSIVE"
        he = row.get("hold_edge", np.nan)
        if pd.notna(he) and he == 0:
            return "INCONCLUSIVE"
        same = (he > 0) == (row["edge"] > 0)
        hd = row.get("hold_dates", 0)
        if same and hn >= 20 and hd >= 3:
            return "CONFIRMED"
        if (not same) and hn >= 10:
            return "NOT CONFIRMED"
        return "INCONCLUSIVE"

    ledger["verdict"] = ledger.apply(verdict, axis=1)
    ledger = ledger.sort_values(["universe", "variant_id"]).reset_index(drop=True)

    diag = dict(
        study="GB200-030-R3", lane="F_submarkets", sport="NFL", research_only=True,
        holdout_start=HOLDOUT_START, bh_q=BH_Q, B=B, seed=SEED,
        universes=dict(
            U1=dict(rows_band=int(len(u1_all)), disc_n=int(len(u1_disc)),
                    disc_dates=int(u1_disc["placed_date"].nunique()),
                    disc_games=int(u1_disc["game_key"].nunique()),
                    hit=float(u1_disc["hit"].mean()), price=float(u1_disc["price"].mean()),
                    hold_n=int(len(u1_hold)),
                    hold_dates=int(u1_hold["placed_date"].nunique()),
                    hold_games=int(u1_hold["game_key"].nunique()),
                    hold_hit=float(u1_hold["hit"].mean()) if len(u1_hold) else None,
                    hold_price=float(u1_hold["price"].mean()) if len(u1_hold) else None),
            U2=dict(rows=int(len(u2_disc)), dates=int(u2_disc["date"].nunique()),
                    games=int(u2_disc["game"].nunique()),
                    hit=float(u2_disc["outcome_hit"].mean()), ask=float(u2_disc["ask"].mean()),
                    date_max=u2_dates_max,
                    schedule_join_missing=int(u2_disc["spread_line"].isna().sum())),
            U3=dict(rows=int(len(u3_disc)), dates=int(u3_disc["date"].nunique()),
                    games=int(u3_disc["gid"].nunique()),
                    hit=float(u3_disc["hit"].mean()), ask=float(u3_disc["ask"].mean()),
                    fair=float(u3_disc["fair"].mean()), date_max=u3_dates_max,
                    price_source="book_contract (NOT real Kalshi ask; supporting only)"),
        ),
        variants=dict(
            defined_by_universe={"U1": len(v1_def), "U2": len(v2_def), "U3": len(v3_def)},
            kept_by_universe={"U1": len(v1), "U2": len(v2), "U3": len(v3)},
            dropped_duplicates=len(dropped_all),
            evaluated=M,
            by_universe=ledger.groupby("universe").size().to_dict(),
            qualified_by_universe={u: int(ledger[(ledger["universe"] == u) & ledger["disc_qualified"]].shape[0])
                                   for u in ["U1", "U2", "U3"]},
            bh_pass_total=int(ledger["bh_pass"].sum()),
            bh_pass_by_universe=ledger[ledger["bh_pass"]].groupby("universe").size().to_dict(),
            bonf_pass_total=int(ledger["bonf_pass"].sum()),
            frozen_u1=int(len(frozen_ids)),
            verdicts=ledger["verdict"].value_counts().to_dict(),
            t5_cells_checked={"U1": [t5n1, t5s1], "U2": [t5n2, t5s2]},
            prior_masks_checked={"U1": len(prior_h["U1"]), "U2": len(prior_h["U2"]), "U3": len(prior_h["U3"])},
            prior_rule_strings_checked=len(prior_rules),
        ),
    )

    ledger.to_csv(os.path.join(OUT, "gb200_030_r3_variant_ledger.csv"), index=False)
    pd.DataFrame(dropped_all, columns=["variant_id", "rule", "drop_reason"]).to_csv(
        os.path.join(OUT, "gb200_030_r3_dropped_duplicates.csv"), index=False)
    with open(os.path.join(OUT, "gb200_030_r3_frozen_rules.json"), "w") as f:
        json.dump(dict(study="GB200-030-R3", lane="F_submarkets", sport="NFL",
                       holdout_start=HOLDOUT_START, bh_q=BH_Q,
                       frozen_rules=[v["rule"] for v in frozen_variants],
                       frozen_ids=frozen_ids), f, indent=1)
    with open(os.path.join(OUT, "gb200_030_r3_summary.json"), "w") as f:
        json.dump(diag, f, indent=1, default=str)

    print(json.dumps(diag, indent=1, default=str))
    cols = ["variant_id", "universe", "rule", "relation", "n", "hit", "ref_mean", "edge",
            "folds_same_sign", "folds_tested", "bh_q", "verdict", "hold_n", "hold_hit", "hold_edge"]
    print("\nTOP QUALIFIED:")
    q = ledger[ledger["disc_qualified"]].sort_values(["universe", "p_primary"])
    print(q[cols].to_string(index=False) if len(q) else "(none)")
    print("\nTOP 30 ALL (n>=20 by p_primary):")
    t = ledger[ledger["n"] >= 20].sort_values("p_primary").head(30)
    print(t[cols].to_string(index=False))


if __name__ == "__main__":
    main()

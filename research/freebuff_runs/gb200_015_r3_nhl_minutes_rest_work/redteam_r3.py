#!/usr/bin/env python3
"""GB200-015 R3 red-team: prior candidates + new R3 top cells.

Checks:
  A) Kalshi new BH candidates p_blowout_bin=high x side=no / width=1c
  B) pre_close10_bin=high cross-universe (role probe, hist real-vig, team/player FE)
  C) Real R3 top cells: ex-top-date, leave-one-date-out, team FE
  D) Role top cell toi_b2b_delta=steady x strength_bin=hi (ex-date, LOO, player FE)
  E) New look-ahead schedule dims: 1-way across real/role/Kalshi + within-team FE
  F) Blowout model validation + actual blowout minutes diagnostic
Research only. Discovery only; holdout NOT read here.
"""
import json
import numpy as np
import pandas as pd
import common_r3 as C
import scan_family1_real_r3 as F1
import scan_family2_role_r3 as F2
import scan_family3_fs_r3 as F3
import scan_family4_kalshi_r3 as F4

WORK = C.WORK


def cell(g, cluster="game_key"):
    st = C.cluster_stats(g, "y", cluster)
    return {k: st.get(k) for k in ("n", "hits", "hit", "price", "edge", "p2", "p_binom",
                                   "p_cons", "games", "wilson_lo")}


def st_block(g, date_col, cluster="game_key"):
    out = cell(g, cluster)
    out["max_date"] = str(g[date_col].value_counts().idxmax()) if len(g) else None
    out["max_date_share"] = round(float(g[date_col].value_counts().iloc[0] / len(g)), 3) if len(g) else None
    if len(g):
        mx = out["max_date"]
        out["excl_top_date"] = cell(g[g[date_col].astype(str) != mx], cluster)
    loo = []
    if len(g) and g[date_col].nunique() > 1:
        for dt in sorted(g[date_col].astype(str).unique()):
            gg = g[g[date_col].astype(str) != dt]
            if len(gg) >= 15:
                loo.append((cell(gg, cluster)))
    if loo:
        out["loo_edge_min"] = min(x["edge"] for x in loo)
        out["loo_edge_max"] = max(x["edge"] for x in loo)
        out["loo_pmax"] = max(x["p_cons"] for x in loo)
        out["loo_n"] = len(loo)
    out["folds"] = {}
    for f in ["F1", "F2", "F3"]:
        gg = g[g["fold"] == f]
        out["folds"][f] = {"n": int(len(gg)),
                           "edge": round(float(gg.y.mean()), 4) if len(gg) else None,
                           "hit": round(float(gg.hit.mean()), 4) if len(gg) else None}
    return out


def univ_1way(B, col, group_col="game_key", date_col="placed_date", label=""):
    out = {}
    for lv in sorted(map(str, B[col].dropna().unique())):
        if lv in ("na", "unk", "nan"):
            continue
        g = B[B[col].astype(str) == lv]
        if len(g) < 25:
            continue
        st = cell(g, group_col)
        out[lv] = {"n": st["n"], "hit": st["hit"], "price": st["price"],
                   "edge": st["edge"], "p_cons": st["p_cons"], "games": st["games"]}
    return out


def main():
    out = {"lane": "GB200-015-R3", "holdout_read": False}

    # ---------- real legs ----------
    d = F1.enrich_real()
    F = F1.make_feats(d)
    B1 = pd.concat([d, F], axis=1)
    disc1 = B1[B1.is_holdout == 0].copy().reset_index(drop=True)
    dates = sorted(disc1["placed_date"].unique())
    c1, c2 = dates[len(dates) // 3], dates[(2 * len(dates)) // 3]
    disc1["fold"] = np.where(disc1.placed_date < c1, "F1",
                             np.where(disc1.placed_date < c2, "F2", "F3"))

    # C) real R3 top cells
    rt = {}
    for nm, m in [
        ("C_pblow_high_three4game", (disc1.f_p_blowout_bin == "high") & (disc1.f_three4_game == "yes")),
        ("C_pblow_high_prop_pts", (disc1.f_p_blowout_bin == "high") & (disc1.f_market == "prop_pts")),
        ("C_pblow_high_side_no", (disc1.f_p_blowout_bin == "high") & (disc1.f_side == "no")),
        ("C_pblow_high", disc1.f_p_blowout_bin == "high"),
        ("C_nextb2b_no_close10_high", (disc1.f_next_b2b == "no") & (disc1.f_pre_close10_bin == "high")),
        ("C_homestand1_close10_high", (disc1.f_homestand == "1") & (disc1.f_pre_close10_bin == "high")),
        ("C_model_edge_pos02_close10_low", (disc1.f_model_edge_bin == "pos0-2c") & (disc1.f_pre_close10_bin == "low")),
        ("C_anymodel_nextb2b_no_prop_pts", (disc1.f_next_b2b == "no") & (disc1.f_market == "prop_pts")),
    ]:
        g = disc1[m]
        b = st_block(g, "placed_date")
        if len(g) > 20:
            dd = g.copy()
            dd["ind"] = 1.0
            dd["price_c"] = dd.price - dd.price.mean()
            dd["prop"] = dd.f_market.str.startswith("prop").astype(float)
            dd["hom"] = (dd.f_home_away == "home").astype(float)
            dd["gd"] = dd.s_gd_gap.fillna(dd.s_gd_gap.mean()) if "s_gd_gap" in dd else 0.0
            dd["rest_c"] = dd.rest_days.fillna(dd.rest_days.median()) - dd.rest_days.median()
            dd["team_fe"] = dd.st.fillna("NA")
            b["ols_teamfe"] = C.ols_fe(dd, "y", ["ind", "price_c", "prop", "hom", "rest_c"],
                                       ["team_fe"], cluster="game_key")
        rt[nm] = b
    out["C_real_top_cells"] = rt

    # team FE for look-ahead dims (indicator one at a time, all discovery)
    fe = {}
    base = disc1.copy()
    base["price_c"] = base.price - base.price.mean()
    base["prop"] = base.f_market.str.startswith("prop").astype(float)
    base["rest_c"] = base.rest_days.fillna(base.rest_days.median()) - base.rest_days.median()
    base["team_fe"] = base.st.fillna("NA")
    base["game_fe"] = base.game_key.astype(str)
    for nm, col, val in [
        ("next_b2b_yes", "f_next_b2b", "yes"),
        ("next_b2b_no", "f_next_b2b", "no"),
        ("homestand_3plus", "f_homestand", "3+"),
        ("three4_pos_3", "f_three4_pos", "3"),
        ("slate_big9", "f_slate_size", "big9+"),
        ("weekend", "f_weekend", "weekend"),
        ("p_blowout_high", "f_p_blowout_bin", "high"),
        ("model_edge_pos0_2", "f_model_edge_bin", "pos0-2c"),
        ("pre_close10_high", "f_pre_close10_bin", "high"),
        ("three4_own_yes", "f_three4_own", "yes"),
    ]:
        dd = base.copy()
        dd["ind"] = (dd[col].astype(str) == val).astype(float)
        dd = dd[dd[col].astype(str) != "na"]
        fe[nm] = C.ols_fe(dd, "y", ["ind", "price_c", "prop", "rest_c"],
                          ["team_fe"], cluster="game_key")
        fe[nm]["n_ind"] = int(dd.ind.sum())
    out["C_team_fe_lookahead"] = fe

    # E) 1-way look-ahead across universes
    u1 = {}
    for nm, col in [("next_b2b", "f_next_b2b"), ("next_g4", "f_next_g4"),
                    ("homestand", "f_homestand"), ("roadtrip_end", "f_roadtrip_end"),
                    ("three4_pos", "f_three4_pos"), ("slate_size", "f_slate_size"),
                    ("weekend", "f_weekend"), ("p_blowout_bin", "f_p_blowout_bin")]:
        u1[nm] = univ_1way(disc1, col)
    out["E_real_1way"] = u1

    # ---------- Kalshi ----------
    k = F4.load_kalshi()
    FK = F4.make_feats(k)
    BK = pd.concat([k, FK], axis=1)
    BK["game_key"] = BK["gkey"]
    kdates = sorted(BK.date.dropna().unique())
    kc1, kc2 = kdates[len(kdates) // 3], kdates[(2 * len(kdates)) // 3]
    BK["fold"] = np.where(BK.date < kc1, "F1", np.where(BK.date < kc2, "F2", "F3"))
    out["A_kalshi_1way"] = {}
    for nm, col in [("team_next_b2b", "f_team_next_b2b"), ("team_homestand", "f_team_homestand"),
                    ("team_three4_pos", "f_team_three4_pos"), ("slate_size", "f_slate_size"),
                    ("weekend", "f_weekend"), ("start_slot", "f_start_slot"),
                    ("p_blowout_bin", "f_p_blowout_bin")]:
        out["A_kalshi_1way"][nm] = univ_1way(BK, col)
    rtA = {}
    for nm, m in [
        ("A_pblow_high_side_no", (BK.f_p_blowout_bin == "high") & (BK.f_side == "no")),
        ("A_pblow_high_width1c", (BK.f_p_blowout_bin == "high") & (BK.f_width == "1c")),
        ("A_pblow_high", BK.f_p_blowout_bin == "high"),
    ]:
        g = BK[m]
        b = st_block(g, "date")
        if len(g) > 20:
            dd = g.copy()
            dd["ind"] = 1.0
            dd["price_c"] = dd.price - dd.price.mean()
            dd["pts"] = dd.f_stat.eq("NHL Points").astype(float)
            dd["spread"] = dd.f_stat.eq("Spread").astype(float)
            dd["w1"] = dd.f_width.eq("1c").astype(float)
            dd["pno"] = dd.f_legtype.eq("player_no").astype(float)
            dd["team_fe"] = dd.team2.fillna("NA")
            b["ols_controls"] = C.ols_cluster(dd, "y",
                                              ["ind", "price_c", "pts", "spread", "pno", "w1"],
                                              cluster="game_key")
            b["ols_teamfe"] = C.ols_fe(dd, "y",
                                       ["ind", "price_c", "pts", "spread", "pno", "w1"],
                                       ["team_fe"], cluster="game_key")
        rtA[nm] = b
    # top game/day concentration for Kalshi p_blowout high
    g = BK[BK.f_p_blowout_bin == "high"]
    rtA["profile_pblow_high"] = {
        "n": int(len(g)), "share": round(len(g) / len(BK), 3),
        "games": int(g.gkey.nunique()), "dates": int(g.date.nunique()),
        "top_date_share": round(float(g.date.value_counts().iloc[0] / len(g)), 3),
        "top_game_share": round(float(g.gkey.value_counts().iloc[0] / len(g)), 3),
        "stat_mix": g.f_stat.value_counts().to_dict(),
        "mean_bid_ask_width": round(float((g.ask - g.bid).mean()), 4),
        "nonhigh_mean_width": round(float((BK[BK.f_p_blowout_bin != "high"].ask -
                                           BK[BK.f_p_blowout_bin != "high"].bid).mean()), 4),
    }
    # p_blowout bin x side interactions in Kalshi (all combos)
    rtA["pblow_x_side"] = {}
    for pb in ["low", "mid", "high"]:
        for sd in ["yes", "no"]:
            gg = BK[(BK.f_p_blowout_bin == pb) & (BK.f_side == sd)]
            if len(gg) >= 20:
                rtA["pblow_x_side"][f"{pb}|{sd}"] = cell(gg, "game_key")
    out["A_kalshi_redteam"] = rtA

    # cross-universe p_blowout high x side=no in real legs already C; Kalshi done.

    # ---------- role probe ----------
    dfr, _ = F2.load_role()
    Fr = F2.make_feats(dfr)
    Br = pd.concat([dfr, Fr], axis=1)
    rdates = sorted(Br.date.dropna().unique())
    rc1, rc2 = rdates[len(rdates) // 3], rdates[(2 * len(rdates)) // 3]
    Br["fold"] = np.where(Br.date < rc1, "F1", np.where(Br.date < rc2, "F2", "F3"))
    out["E_role_1way"] = {}
    for nm, col in [("next_b2b", "f_next_b2b"), ("next_g4", "f_next_g4"),
                    ("homestand", "f_homestand"), ("three4_pos", "f_three4_pos"),
                    ("slate_size", "f_slate_size"), ("weekend", "f_weekend"),
                    ("p_blowout_bin", "f_p_blowout_bin"),
                    ("pre_close10_bin", "f_pre_close10_bin"),
                    ("toi_b2b_delta", "f_toi_b2b_delta")]:
        out["E_role_1way"][nm] = univ_1way(Br, col)
    out["D_role_top"] = {}
    g = Br[(Br.f_toi_b2b_delta == "steady") & (Br.f_strength_bin == "hi")]
    b = st_block(g, "date")
    b["top_player_share"] = round(float(g.player_id.value_counts(dropna=False).iloc[0] / len(g)), 3) if len(g) else None
    b["n_players"] = int(g.player_id.nunique())
    b["mean_l5_min"] = round(float(g.l5_min.mean()), 2) if len(g) else None
    dd = g.copy()
    dd["ind"] = 1.0
    dd["price_c"] = dd.price - dd.price.mean()
    dd["prop"] = 1.0
    dd["pw"] = dd.player_id.fillna("NA").astype(str)
    b["ols_playerfe"] = C.ols_fe(dd, "y", ["ind", "price_c"], ["pw"], cluster="game_key")
    out["D_role_top"]["toi_steady_strength_hi"] = b
    # pre_close10 high in role standalone
    out["B_role_close10_high"] = st_block(Br[Br.f_pre_close10_bin == "high"], "date")
    out["B_role_close10_low"] = st_block(Br[Br.f_pre_close10_bin == "low"], "date")
    # actual TOI b2b drop diagnostic
    td = Br.toi_b2b_delta.dropna()
    out["D_toi_b2b_diag"] = {
        "n": int(len(td)), "mean": round(float(td.mean()), 3), "median": round(float(td.median()), 3),
        "share_neg": round(float((td < 0).mean()), 3),
        "share_drop_lt1": round(float((td < -1).mean()), 3),
        "by_team_b2b": {k_: {"n": int(len(v)), "mean_toi_drop": round(float(v.toi_b2b_delta.mean()), 3)}
                        for k_, v in Br[Br.toi_b2b_delta.notna()].groupby("f_rest_own_b")},
    }

    # ---------- historical real-vig ----------
    dfs = F3.load_fs()
    Fs = F3.make_feats(dfs)
    Bs = pd.concat([dfs, Fs], axis=1)
    sdates = sorted(Bs.date.dropna().unique())
    sc1, sc2 = sdates[len(sdates) // 3], sdates[(2 * len(sdates)) // 3]
    Bs["fold"] = np.where(Bs.date < sc1, "F1", np.where(Bs.date < sc2, "F2", "F3"))
    out["E_hist_1way"] = {}
    for nm, col in [("next_b2b", "f_next_b2b"), ("homestand", "f_homestand"),
                    ("three4_pos", "f_three4_pos"), ("slate_size", "f_slate_size"),
                    ("weekend", "f_weekend"), ("p_blowout_bin", "f_p_blowout_bin"),
                    ("pre_close10_bin", "f_pre_close10_bin")]:
        out["E_hist_1way"][nm] = univ_1way(Bs, col, group_col="gid", date_col="date")
    out["B_hist_close10_high"] = st_block(Bs[Bs.f_pre_close10_bin == "high"], "date", cluster="gid")
    out["B_hist_close10_low"] = st_block(Bs[Bs.f_pre_close10_bin == "low"], "date", cluster="gid")
    out["B_hist_close10_season"] = {}
    for s_ in sorted(Bs.season.astype(str).unique()):
        gg = Bs[(Bs.f_pre_close10_bin == "high") & (Bs.season.astype(str) == s_)]
        if len(gg) >= 16:
            out["B_hist_close10_season"][s_] = cell(gg, "gid")

    # real pre_close10 high team FE + player FE (new red-team)
    gh = disc1[disc1.f_pre_close10_bin == "high"]
    b = st_block(gh, "placed_date")
    dd = gh.copy()
    dd["ind"] = 1.0
    dd["price_c"] = dd.price - dd.price.mean()
    dd["prop"] = dd.f_market.str.startswith("prop").astype(float)
    dd["away"] = (dd.f_home_away == "away").astype(float)
    dd["win10_c"] = dd.s_pre_win10 - dd.s_pre_win10.mean()
    dd["gdc"] = dd.s_gd_gap.fillna(dd.s_gd_gap.mean()) - dd.s_gd_gap.mean()
    dd["rest_c"] = dd.rest_days.fillna(dd.rest_days.median()) - dd.rest_days.median()
    dd["team_fe"] = dd.st.fillna("NA")
    dd["pw_fe"] = dd.player.fillna("NA").astype(str)
    b["ols_teamfe"] = C.ols_fe(dd, "y",
                               ["ind", "price_c", "win10_c", "gdc", "prop", "away", "rest_c"],
                               ["team_fe"], cluster="game_key")
    b["ols_playerfe"] = C.ols_fe(dd, "y",
                                 ["ind", "price_c", "win10_c", "gdc", "away", "rest_c"],
                                 ["pw_fe"], cluster="game_key")
    out["B_real_close10_high"] = b

    # ---------- F) blowout model validation + minutes diagnostic ----------
    bm = json.load(open(f"{WORK}/blowout_model.json"))
    out["F_blowout_model"] = bm["validation"]["current_season"]
    out["F_blowout_loso"] = bm["validation"]["loso"]
    # actual blowout rate by p_blowout bin on 2026-27 completed games
    gm = bm["validation"]["current_season"]
    # minutes diagnostic from player_box 2027 joined to schedule game margin
    import sched_r3 as S
    tg, tg_map, gmap = S.load_schedule_full(season_tag="2027")
    box = pd.read_parquet(f"{C.ROOT}/data/lake/sport=nhl/table=player_box/season=2027/part.parquet",
                          columns=["game_date", "team_abbrev", "player_id", "toi"])
    box["date"] = pd.to_datetime(box.game_date).dt.strftime("%Y-%m-%d")
    box["team"] = box.team_abbrev.map(C.canon_team)
    box["toi_m"] = box.toi.map(F2.parse_toi)
    # need game margins: from tg map team-> game_margin/team_margin
    box["game_margin"] = [tg_map.get((d_, t), {}).get("game_margin", np.nan)
                          for d_, t in zip(box.date, box.team)]
    box["team_margin"] = [tg_map.get((d_, t), {}).get("team_margin", np.nan)
                          for d_, t in zip(box.date, box.team)]
    b2 = box.dropna(subset=["toi_m", "game_margin"]).copy()
    def mcat(x):
        if x <= 1: return "close<=1"
        if x == 2: return "margin2"
        return "blowout>=3"
    b2["mcat"] = b2.game_margin.map(mcat)
    out["F_minutes_by_margin"] = {
        c: {"n": int(len(v)), "mean_toi": round(float(v.toi_m.mean()), 2)}
        for c, v in b2.groupby("mcat")}
    b2["lead_trail"] = np.where(b2.team_margin >= 2, "led>=2",
                                np.where(b2.team_margin <= -2, "trail>=2", "within1"))
    out["F_minutes_lead_trail"] = {
        c: {"n": int(len(v)), "mean_toi": round(float(v.toi_m.mean()), 2)}
        for c, v in b2.groupby("lead_trail")}

    json.dump(out, open(f"{WORK}/redteam_r3.json", "w"), indent=1, default=str)
    # compact console summary
    print(json.dumps({
        "C_real_top_cells": {k: {kk: v.get(kk) for kk in ("n", "hit", "price", "edge", "p_cons", "excl_top_date")}
                              for k, v in rt.items()},
        "A_kalshi_redteam": {k: {kk: v.get(kk) for kk in ("n", "hit", "edge", "p_cons", "excl_top_date", "loo_edge_min", "loo_edge_max", "loo_pmax", "ols_controls", "ols_teamfe")}
                             for k, v in rtA.items() if isinstance(v, dict)},
        "B_role_close10_high": {k: out["B_role_close10_high"].get(k) for k in ("n", "hit", "price", "edge", "p_cons", "folds", "excl_top_date")},
        "B_hist_close10_high": {k: out["B_hist_close10_high"].get(k) for k in ("n", "hit", "price", "edge", "p_cons", "folds", "excl_top_date")},
        "B_real_close10_high": {k: out["B_real_close10_high"].get(k) for k in ("n", "hit", "price", "edge", "p_cons", "ols_teamfe", "ols_playerfe")},
        "D_toi_b2b_diag": out["D_toi_b2b_diag"],
        "F_minutes_by_margin": out["F_minutes_by_margin"],
    }, indent=1, default=str)[:5000])


if __name__ == "__main__":
    main()

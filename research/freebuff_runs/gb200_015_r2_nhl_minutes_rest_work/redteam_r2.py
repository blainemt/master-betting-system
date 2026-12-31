#!/usr/bin/env python3
"""GB200-015 R2 (refill pass 3): pre-specified red-team checks on new + prior signals.

New checks only (not repeats of refill1/refill2):
  A) pre_close10 (prior-10 close-game rate) top new real-leg signal
  B) subj_gf10 high x prop_pts, both_short x three4, win_st_mid x three4_game
  C) refill2 strength candidate subj_win10_bin=hi vs expanding pre_win_st and
     leave-one-team-out / adjusted OLS / team FE / props vs game markets / blowout profile
  D) rest / three4 within-team (real) and within-player (role probe) fixed effects
  E) blowout proxy validation for new pregame proxies
  F) cross-universe ledger lookups for new dims
  G) historical three4=yes concentration + LOO-date
  H) Kalshi team_win_st_bin=mid top new signal red-team
Discovery only (holdout not read). Writes redteam_r2.json.
"""
import json
import numpy as np
import pandas as pd
import scan_family1_real_r2 as F1
import scan_family2_role_r2 as F2
import scan_family3_fs_r2 as F3
import common_r2 as C
import sched_r2 as S

WORK = C.WORK


def st_block(g, cluster="game_key", date_col="placed_date"):
    if len(g) == 0:
        return {"n": 0}
    g = g.copy()
    if "fold" not in g.columns and g[date_col].notna().any():
        dts = sorted(g[date_col].dropna().unique())
        if len(dts) >= 3:
            c1, c2 = dts[len(dts) // 3], dts[(2 * len(dts)) // 3]
        else:
            c1, c2 = dts[0], dts[-1]
        g["fold"] = np.where(g[date_col] < c1, "F1", np.where(g[date_col] < c2, "F2", "F3"))
    st = C.cluster_stats(g, "y", cluster)
    st["fold_stable"] = bool(C.fold_info(g)["fold_stable"]) if "fold" in g.columns else False
    vc = g[date_col].value_counts()
    st["n_dates"] = int(g[date_col].nunique())
    st["max_date"] = str(vc.index[0])
    st["max_date_share"] = round(float(vc.iloc[0] / len(g)), 3)
    if "st" in g.columns and g["st"].notna().any():
        tc = g["st"].dropna().value_counts()
        st["top_team"] = str(tc.index[0])
        st["top_team_share"] = round(float(tc.iloc[0] / len(g)), 3)
    eds, pcons = [], []
    for dt in sorted(g[date_col].unique()):
        gg = g[g[date_col] != dt]
        if len(gg) >= 15 and gg[cluster].nunique() >= 4:
            s2 = C.cluster_stats(gg, "y", cluster)
            eds.append(round(s2["edge"], 4))
            if s2["p_cons"] == s2["p_cons"]:
                pcons.append(s2["p_cons"])
    st["loo_edge_minmax"] = [min(eds), max(eds)] if eds else None
    st["loo_p_max"] = round(max(pcons), 4) if pcons else None
    return st


def redteam_real():
    d = F1.enrich_real()
    F = F1.make_feats(d)
    B = pd.concat([d, F], axis=1)
    disc = B[B.is_holdout == 0].copy().reset_index(drop=True)
    # prior refill2 strength bin (rolling win10) and four6-own for red-team
    disc["f_subj_win10_bin"] = np.where(disc.s_pre_win10.isna(), "na",
                                        pd.cut(disc.s_pre_win10, [-0.01, 0.35, 0.65, 1.01],
                                               labels=["lo", "mid", "hi"]).astype(str))
    disc["f_four6_own"] = np.where(disc.subject_team.isna(), "na",
                                   np.where(disc.s_four6.isna(), "na",
                                            np.where(disc.s_four6 == 1, "yes", "no")))
    dates = sorted(disc.placed_date.unique())
    c1, c2 = dates[len(dates) // 3], dates[(2 * len(dates)) // 3]
    disc["fold"] = np.where(disc.placed_date < c1, "F1",
                            np.where(disc.placed_date < c2, "F2", "F3"))
    out = {}

    # ---- A) pre_close10_bin=high ----
    g = disc[disc.f_pre_close10_bin == "high"]
    blk = st_block(g)
    blk["fold_edges"] = {f: round(float(g[g.fold == f].y.mean()), 4) if (g.fold == f).any() else None
                         for f in ["F1", "F2", "F3"]}
    blk["fold_ns"] = {f: int((g.fold == f).sum()) for f in ["F1", "F2", "F3"]}
    blk["excl_top_date"] = {k: C.cluster_stats(g[g.placed_date != blk["max_date"]], "y", "game_key").get(k)
                            for k in ("n", "hit", "price", "edge", "p_cons")}
    ex1128 = g[g.placed_date != "2026-11-28"]
    blk["excl_1128"] = {k: C.cluster_stats(ex1128, "y", "game_key").get(k)
                        for k in ("n", "hit", "price", "edge", "p_cons")}
    if "top_team" in blk:
        ext = g[g.st != blk["top_team"]]
        blk["ex_top_team"] = {k: C.cluster_stats(ext, "y", "game_key").get(k)
                              for k in ("n", "hit", "price", "edge", "p_cons")}
    blk["market_top"] = g.f_market.value_counts().head(4).to_dict()
    blk["props_only"] = {k: C.cluster_stats(g[g.f_market.str.startswith("prop")], "y", "game_key").get(k)
                         for k in ("n", "hit", "price", "edge", "p_cons")}
    blk["game_only"] = {k: C.cluster_stats(g[~g.f_market.str.startswith("prop")], "y", "game_key").get(k)
                        for k in ("n", "hit", "price", "edge", "p_cons")}
    blk["low_cell"] = {k: C.cluster_stats(disc[disc.f_pre_close10_bin == "low"], "y", "game_key").get(k)
                       for k in ("n", "hit", "price", "edge", "p_cons")}
    blk["strength_profile"] = {
        "mean_pre_win10_high": round(float(g.s_pre_win10.mean()), 3),
        "mean_gd_gap_high": round(float(g.s_gd_gap.mean()), 3),
        "mean_pre_win10_rest": round(float(disc[disc.f_pre_close10_bin != "high"].s_pre_win10.mean()), 3),
        "mean_gd_gap_rest": round(float(disc[disc.f_pre_close10_bin != "high"].s_gd_gap.mean()), 3),
    }
    d2 = disc.copy()
    d2["close_high"] = (d2.f_pre_close10_bin == "high").astype(float)
    d2["prop"] = d2.f_market.str.startswith("prop").astype(float)
    d2["away"] = (d2.f_home_away == "away").astype(float)
    d2["price_c"] = d2.price - d2.price.mean()
    d2["win10_c"] = d2.s_pre_win10 - d2.s_pre_win10.mean()
    d2["gdc"] = d2.s_gd_gap.fillna(d2.s_gd_gap.mean()) - d2.s_gd_gap.mean()
    d2["rest_c"] = d2.rest_days.fillna(d2.rest_days.median()) - d2.rest_days.median()
    blk["ols_adj"] = S.ols_cluster(d2.dropna(subset=["close_high", "s_pre_win10"]), "y",
                                   ["close_high", "price_c", "win10_c", "gdc", "prop", "away", "rest_c"])
    out["A_pre_close10_high"] = blk

    # ---- B) other top real cells ----
    for nm, m in [
        ("B_gf10_high_prop_pts", (disc.f_subj_gf10_bin == "high") & (disc.f_market == "prop_pts")),
        ("B_both_short_three4", (disc.f_both_short == "yes") & (disc.f_three4_own == "yes")),
        ("B_win_st_mid_three4game", (disc.f_subj_win_st_bin == "mid") & (disc.f_three4_game == "yes")),
        ("B_tz_none_prop_pts", (disc.f_tz_travel == "none<=0") & (disc.f_market == "prop_pts")),
        ("B_afternoon", disc.f_start_slot == "afternoon<17"),
        ("B_tz_east2", disc.f_tz_travel == "east2+"),
    ]:
        g = disc[m]
        b = st_block(g)
        b["excl_top_date"] = {k: C.cluster_stats(g[g.placed_date != b.get("max_date")], "y", "game_key").get(k)
                              for k in ("n", "hit", "price", "edge", "p_cons")} if len(g) else {}
        out[nm] = b

    # ---- C) strength candidate red-team ----
    g = disc[disc.f_subj_win10_bin == "hi"]
    q = st_block(g)
    q["lo_cell"] = {k: C.cluster_stats(disc[disc.f_subj_win10_bin == "lo"], "y", "game_key").get(k)
                    for k in ("n", "hit", "price", "edge", "p_cons")}
    q["win_st_hi_cell"] = {k: C.cluster_stats(disc[disc.f_subj_win_st_bin == "hi"], "y", "game_key").get(k)
                           for k in ("n", "hit", "price", "edge", "p_cons")}
    q["win_st_mid_cell"] = {k: C.cluster_stats(disc[disc.f_subj_win_st_bin == "mid"], "y", "game_key").get(k)
                            for k in ("n", "hit", "price", "edge", "p_cons")}
    q["gd_st_fav_cell"] = {k: C.cluster_stats(disc[disc.f_subj_gd_st_bin == "fav"], "y", "game_key").get(k)
                           for k in ("n", "hit", "price", "edge", "p_cons")}
    # leave-one-team-out
    teds = []
    top_team = q.get("top_team")
    for tm in sorted(disc.st.dropna().unique()):
        gg = g[g.st != tm]
        if len(gg) >= 30 and gg.game_key.nunique() >= 5:
            teds.append(round(float(gg.y.mean()), 4))
    q["loo_team_edge_minmax"] = [min(teds), max(teds)] if teds else None
    q["ex_top_team"] = {k: C.cluster_stats(g[g.st != top_team], "y", "game_key").get(k)
                        for k in ("n", "hit", "price", "edge", "p_cons")}
    q["props_only"] = {k: C.cluster_stats(g[g.f_market.str.startswith("prop")], "y", "game_key").get(k)
                       for k in ("n", "hit", "price", "edge", "p_cons")}
    q["game_only"] = {k: C.cluster_stats(g[~g.f_market.str.startswith("prop")], "y", "game_key").get(k)
                      for k in ("n", "hit", "price", "edge", "p_cons")}
    dd = disc.copy()
    dd["hi"] = (dd.f_subj_win10_bin == "hi").astype(float)
    dd["prop"] = dd.f_market.str.startswith("prop").astype(float)
    dd["away"] = (dd.f_home_away == "away").astype(float)
    dd["price_c"] = dd.price - dd.price.mean()
    dd["rest_c"] = dd.rest_days.fillna(dd.rest_days.median()) - dd.rest_days.median()
    dd["gd_c"] = dd.s_gd_gap.fillna(dd.s_gd_gap.mean()) - dd.s_gd_gap.mean()
    dd["win_c"] = dd.s_pre_win10.fillna(dd.s_pre_win10.mean()) - dd.s_pre_win10.mean()
    dd["gno_c"] = dd.s_gno.fillna(dd.s_gno.median()) - dd.s_gno.median()
    q["ols_adj"] = S.ols_cluster(dd.dropna(subset=["hi", "s_pre_win10"]), "y",
                                 ["hi", "price_c", "win_c", "gd_c", "prop", "away", "rest_c", "gno_c"])
    q["team_fe_ols"] = S.ols_fe(dd.dropna(subset=["hi", "st"]), "y", ["hi", "price_c"], ["st"],
                                cluster="game_key")
    # blowout profile of strong vs weak teams
    sub = disc.dropna(subset=["g_game_margin"])
    q["blowout_profile_hi"] = {
        "n": int(len(sub[sub.f_subj_win10_bin == "hi"])),
        "share_margin_ge3": round(float((sub[sub.f_subj_win10_bin == "hi"].g_game_margin >= 3).mean()), 3),
        "mean_abs_margin": round(float(sub[sub.f_subj_win10_bin == "hi"].g_game_margin.mean()), 2),
    }
    q["blowout_profile_lo"] = {
        "n": int(len(sub[sub.f_subj_win10_bin == "lo"])),
        "share_margin_ge3": round(float((sub[sub.f_subj_win10_bin == "lo"].g_game_margin >= 3).mean()), 3),
        "mean_abs_margin": round(float(sub[sub.f_subj_win10_bin == "lo"].g_game_margin.mean()), 2),
    }
    out["C_strength_hi_redteam"] = q

    # ---- D1) rest / three4 within-team FE (real legs) ----
    dd = disc.copy()
    dd["three4_own_b"] = (dd.f_three4_own == "yes").astype(float)
    dd["b2b_b"] = (dd.f_b2b == "b2b").astype(float)
    dd["four6_b"] = (dd.f_four6_own == "yes").astype(float)
    dd["rest_sum_low"] = (dd.f_rest_sum == "low<=4").astype(float)
    dd["prop"] = dd.f_market.str.startswith("prop").astype(float)
    dd["away"] = (dd.f_home_away == "away").astype(float)
    dd["price_c"] = dd.price - dd.price.mean()
    dd["rest_c"] = dd.rest_days.fillna(dd.rest_days.median()) - dd.rest_days.median()
    dd["win_c"] = dd.s_pre_win10.fillna(dd.s_pre_win10.mean()) - dd.s_pre_win10.mean()
    res = {}
    for var in ["three4_own_b", "b2b_b", "four6_b", "rest_sum_low"]:
        sub = dd.dropna(subset=[var, "st"])
        naive = C.cluster_stats(dd.assign(y=dd.y)[dd[var] == 1], "y", "game_key")
        ols = S.ols_cluster(dd.dropna(subset=[var]), "y",
                            [var, "price_c", "prop", "away", "rest_c", "win_c"])
        fe = S.ols_fe(sub, "y", [var, "price_c"], ["st"], cluster="game_key")
        res[var] = {"cell_n": int(naive["n"]), "cell_hit": naive["hit"], "cell_price": naive["price"],
                    "cell_edge": naive["edge"], "naive_p_cons": naive["p_cons"],
                    "ols_adj": ols.get(var), "team_fe": fe.get(var),
                    "team_fe_n": fe.get("_n"), "team_fe_clusters": fe.get("_clusters")}
    out["D1_rest_within_team_fe_real"] = res
    return out, disc, B


def redteam_role():
    df = F2.load_role()
    F = F2.make_feats(df)
    B = pd.concat([df, F], axis=1)
    out = {}
    B["three4_own_b"] = (B.f_three4_own == "yes").astype(float)
    B["b2b_b"] = (B.f_rest_own_b == "b2b").astype(float)
    B["toi_steady_b"] = (B.f_toi_diff == "steady").astype(float)
    B["toi_rise_b"] = (B.f_toi_diff == "rising>1.5").astype(float)
    B["price_c"] = B.price - B.price.mean()
    B["prop"] = 1.0
    B["pid"] = B.player_id.fillna(-1).astype(str)
    B["strength_hi_b"] = (B.f_strength_bin == "hi").astype(float)
    B["line_05_10_b"] = (B.f_line_vs_l10 == "0.5-1.0").astype(float)
    res = {}
    for var in ["three4_own_b", "b2b_b", "toi_steady_b", "line_05_10_b", "strength_hi_b"]:
        sub = B.dropna(subset=[var, "pid"])
        # players with variation on var
        pv = sub.groupby("pid")[var].nunique()
        keep_p = set(pv[pv > 1].index)
        subv = sub[sub.pid.isin(keep_p)]
        naive = C.cluster_stats(B[B[var] == 1], "y", "game_key") if (B[var] == 1).any() else {"n": 0}
        ols = S.ols_cluster(B.dropna(subset=[var]), "y", [var, "price_c"])
        fe = S.ols_fe(subv, "y", [var, "price_c"], ["pid"], cluster="game_key") if len(subv) > 10 else {}
        res[var] = {
            "cell_n": naive.get("n"), "cell_hit": naive.get("hit"), "cell_edge": naive.get("edge"),
            "args_p_cons": naive.get("p_cons"),
            "ols_adj": ols.get(var),
            "players_with_variation": len(keep_p),
            "variation_n": int(len(subv)),
            "player_fe": fe.get(var) if fe else None,
            "player_fe_n": fe.get("_n") if fe else None,
            "player_fe_clusters": fe.get("_clusters") if fe else None,
        }
    out["D2_role_within_player_fe"] = res
    return out


def redteam_fs():
    df = F3.load_fs()
    F = F3.make_feats(df)
    df = pd.concat([df, F], axis=1)
    out = {}
    g = df[(df.s_three4 == 1)]
    b = st_block(g, cluster="gid", date_col="date")
    b["by_season"] = {str(k): {"n": int(len(gg)), "hit": round(float(gg.hit.mean()), 4),
                               "price": round(float(gg.price.mean()), 4),
                               "edge": round(float(gg.y.mean()), 4)}
                      for k, gg in g.groupby("season")}
    b["top_player_share"] = round(float(g.player_key.value_counts().iloc[0] / len(g)), 3) if len(g) else None
    out["G_hist_three4_yes"] = b
    # historical top new signal checks
    g2 = df[(df.f_team_ga10_bin == "mid") & (df.f_pp_share >= 0.50)]
    out["G_hist_ga10mid_ppshare50"] = st_block(g2, cluster="gid", date_col="date")
    g3 = df[df.f_backup.astype(float) == 1]
    out["G_hist_backup_yes"] = {k: C.cluster_stats(g3, "y", "gid").get(k)
                                for k in ("n", "hit", "price", "edge", "p_cons")}
    g4 = df[df.f_toi_trend < -0.75]
    out["G_hist_toi_trend_falling"] = {k: C.cluster_stats(g4, "y", "gid").get(k)
                                       for k in ("n", "hit", "price", "edge", "p_cons")}
    return out


def redteam_kalshi():
    import scan_family4_kalshi_r2 as F4
    df = F4.load_kalshi()
    F = F4.make_feats(df)
    B = pd.concat([df, F], axis=1)
    B["game_key"] = B["gkey"]
    out = {}
    g = B[(B.f_team_win_st_bin == "mid") & (B.f_stat == "Spread")]
    b = st_block(g, cluster="game_key", date_col="date")
    b["excl_top_date"] = {k: C.cluster_stats(g[g.date != b["max_date"]], "y", "game_key").get(k)
                          for k in ("n", "hit", "price", "edge", "p_cons")}
    b["ex_top_team"] = {k: C.cluster_stats(g[g.team2 != b.get("top_team")], "y", "game_key").get(k)
                        for k in ("n", "hit", "price", "edge", "p_cons")} if b.get("top_team") else {}
    b["by_stat"] = {str(k): {"n": int(len(gg)), "edge": round(float(gg.y.mean()), 4),
                             "p_cons": round(C.cluster_stats(gg, "y", "game_key")["p_cons"], 4)}
                    for k, gg in B[B.f_team_win_st_bin == "mid"].groupby("stat_family")}
    out["H_kalshi_win_st_mid_spread"] = b
    # new dims cross checks
    for nm, m in [
        ("H_kalshi_pre_close10_high", B.f_team_pre_close10_bin == "high"),
        ("H_kalshi_game_pre_close10_high", B.f_game_pre_close10_bin == "high"),
        ("H_kalshi_tz_east2", B.f_team_tz_travel == "east2+"),
        ("H_kalshi_rest_sum_low", B.f_game_rest_sum_bin == "low<=4"),
        ("H_kalshi_exp_total_high", B.f_game_exp_total_bin == "high"),
    ]:
        gg = B[m]
        out[nm] = {k: C.cluster_stats(gg, "y", "game_key").get(k)
                   for k in ("n", "hit", "price", "edge", "p_cons", "games")}
    return out


def ledger_lookup():
    keys = ["pre_close10", "win_st", "tz_travel", "tz_shift", "exp_total", "pre_blowout10",
            "start_slot", "backup", "toi_trend", "line_vs_l10", "season_gno", "rest_sum"]
    res = {}
    files = {"real_r2new": "ledger_family1_real_r2.csv", "role_r2new": "ledger_family2_role_r2.csv",
             "hist_realvig_r2new": "ledger_family3_fs_r2.csv", "kalshi_r2new": "ledger_family4_kalshi_r2.csv"}
    for fam, fn in files.items():
        L = pd.read_csv(f"{WORK}/{fn}")
        one = L[L.depth == "1way"]
        res[fam] = {}
        for k in keys:
            sub = one[one.rule.str.startswith(k)]
            if len(sub):
                res[fam][k] = sub[["rule", "n", "hit", "price", "edge", "p_cons",
                                   "folds_same_sign", "fold_stable"]].to_dict("records")
    return res


def main():
    out = {}
    real_out, disc, B = redteam_real()
    out.update(real_out)
    out.update(redteam_role())
    out.update(redteam_fs())
    out.update(redteam_kalshi())
    out["F_ledger_oneway_lookup"] = ledger_lookup()
    # E) blowout proxy validation table
    sub = disc.dropna(subset=["g_game_margin"])
    ev = {}
    for dim in ["f_pre_blowout10_bin", "f_pre_close10_bin", "f_subj_win_st_bin",
                "f_gd_gap_strong", "f_exp_total_bin", "f_game_blowout10_bin",
                "f_start_slot", "f_tz_travel"]:
        ev[dim] = {}
        for lv, gg in sub.groupby(dim):
            if lv == "na" or len(gg) < 20:
                continue
            ev[dim][lv] = {"n": int(len(gg)),
                           "share_margin_ge3": round(float((gg.g_game_margin >= 3).mean()), 3),
                           "mean_abs_margin": round(float(gg.g_game_margin.mean()), 2),
                           "edge": round(float(gg.y.mean()), 4),
                           "hit": round(float(gg.hit.mean()), 4),
                           "price": round(float(gg.price.mean()), 4)}
    out["E_proxy_validation"] = ev
    json.dump(out, open(f"{WORK}/redteam_r2.json", "w"), indent=1, default=str)
    print(json.dumps(out, indent=1, default=str)[:9000])


if __name__ == "__main__":
    main()

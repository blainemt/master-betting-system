#!/usr/bin/env python3
"""GB200-015 refill2 family 2: NHL role/minutes probe (real_legs_preholdout, Dec 2026).

NEW role dims vs refill1: minutes vs l10 mean gap, PP dependence, season-min bins,
role stability absolute gap, role x rest interactions, pregame team strength,
plus post-game minutes/blowout diagnostics.
Overlaps discovery dates; NOT independent, NOT holdout. Discovery-only.
"""
import json
import numpy as np
import pandas as pd
import sched2 as S
import common2 as C

WORK = C.WORK


def load_role():
    rows = []
    with open(f"{C.INPUTS}/real_legs_preholdout.jsonl") as f:
        for line in f:
            r = json.loads(line)
            if str(r.get("sport", "")).lower() == "nhl":
                rows.append(r)
    j = pd.DataFrame(rows)
    j["gcode"] = j.ticker.str.split("-").str[1]
    df = j[(j.ask >= C.BAND_LO) & (j.ask < C.BAND_HI)].sort_values("placed").drop_duplicates("ticker").copy()
    df["hit"] = df.result.map({"hit": 1.0, "miss": 0.0, "void": np.nan})
    df = df[df.hit.notna()].copy().reset_index(drop=True)
    df["y"] = df.hit - df.ask
    df["price"] = df["ask"]
    df["game_key"] = df.gcode.map(C.gkey_of)
    df["sdate"] = df.game_key.str[:10]
    df["team"] = df.player_team.map(C.canon_team)
    tg, tg_map, gm = S.load_schedule_full()
    sfields = ["rest", "b2b", "three4", "four6", "g7", "opp_b2b", "opp_three4",
               "rest_diff", "roadtrip", "pre_win10", "pre_gd10", "pre_win5",
               "gd_gap", "win_gap"]
    for f in sfields:
        df["s_" + f] = np.nan
    for f in ["any_b2b", "any_three4", "game_margin"]:
        df["g_" + f] = np.nan
    for i, r in df.iterrows():
        if isinstance(r.sdate, str) and r.team is not None:
            rec = tg_map.get((r.sdate, r.team))
            if rec is not None:
                for f in sfields:
                    df.at[i, "s_" + f] = rec.get(f, np.nan)
        if isinstance(r.game_key, str):
            rec = gm.get(r.game_key)
            if rec is not None:
                for f in ["any_b2b", "any_three4", "game_margin"]:
                    df.at[i, "g_" + f] = rec.get(f, np.nan)
    df["thr"] = df.ticker.str.split("-").str[-1].str.extract(r"(\d+)")[0].astype(float)
    return df


def make_feats(df):
    b = pd.DataFrame(index=df.index)
    b["market"] = df.market.astype(str)
    b["side"] = df.side.astype(str)
    b["band"] = pd.cut(df.ask, [0.80, 0.85, 0.90, 0.95], right=False,
                       labels=["80-85", "85-90", "90-95"]).astype(str)
    b["l5_min"] = pd.cut(df.l5_min, [0, 15, 17, 20, 100], right=False,
                         labels=["<15", "15-17", "17-20", "20+"]).astype(str).replace("nan", "unk")
    b["l10_rate"] = pd.cut(df.l10_side_rate, [0, 0.7, 0.9, 0.99, 1.001], right=False,
                           labels=["<0.7", "0.7-0.9", "0.9-0.99", "1.0"]).astype(str).replace("nan", "unk")
    b["l10_mean_b"] = pd.cut(df.l10_mean, [0, 0.5, 1.0, 2.01], right=False,
                             labels=["<0.5", "0.5-1.0", "1.0+"]).astype(str).replace("nan", "unk")
    b["l10_ppp_b"] = pd.cut(df.l10_ppp, [0, 1, 2, 4, 100], right=False,
                            labels=["<1", "1-2", "2-4", "4+"]).astype(str).replace("nan", "unk")
    b["n_prior_b"] = pd.cut(df.n_prior, [0, 20, 30, 100], right=False,
                            labels=["<20", "20-30", "30+"]).astype(str).replace("nan", "unk")
    b["in_game"] = df.placed_in_game.map({True: "in_game", False: "pregame"}).fillna("unk")
    b["pos"] = df.pos.fillna("na").astype(str)
    is_prop = df.market.isin(["KXNHLPTS", "KXNHLGOAL", "KXNHLAST"])
    b["prop_line"] = np.where(~is_prop, "na",
                              np.where(df.market == "KXNHLPTS", np.where(df.thr >= 3, "PTS_3+", "PTS_2+"),
                                       np.where(df.market == "KXNHLGOAL", np.where(df.thr >= 2, "GOAL_2+", "GOAL_1+"),
                                                "AST_2+")))
    b["l5_18"] = np.where(df.l5_min.isna(), "na", np.where(df.l5_min >= 18, "ge18", "lt18"))
    b["rest_own_b"] = np.where(df.s_rest.isna(), "na",
                               np.where(df.s_rest <= 1, "b2b",
                                        np.where(df.s_rest == 2, "2d", "3d+")))
    b["three4_own"] = np.where(df.s_three4.isna(), "na", np.where(df.s_three4 == 1, "yes", "no"))

    # ---- NEW role dims ----
    gap10 = df.l5_min - df.l10_mean
    b["min_gap"] = np.where(df.l5_min.isna() | df.l10_mean.isna(), "na",
                            pd.cut(gap10, [-100, -1, 0, 1, 100],
                                   labels=["lt_-1", "-1_0", "0_1", "gt_1"]).astype(str))
    ppd = df.l10_ppp / df.l10_mean.where(df.l10_mean > 0)
    b["pp_dep"] = np.where(df.l10_mean.isna() | (df.l10_mean <= 0), "na",
                           pd.cut(ppd, [-0.01, 0.0001, 0.34, 0.67, 10],
                                  labels=["zero", "low", "mid", "high"]).astype(str))
    b["season_min_b"] = pd.cut(df.season_min, [0, 15, 18, 20, 100], right=False,
                               labels=["<15", "15-18", "18-20", "20+"]).astype(str).replace("nan", "na")
    absg = (df.l5_min - df.season_min).abs()
    b["role_stable"] = np.where(df.l5_min.isna() | df.season_min.isna(), "na",
                                np.where(absg <= 1, "stable", np.where(absg <= 3, "mild", "shift")))
    reach_b = pd.cut(df.l10_reach, [-0.01, 0.001, 0.1, 0.2, 1.01], right=True,
                     labels=["0", "0_01", "01_02", "02plus"]).astype(str).replace("nan", "na")
    b["reach_rest"] = np.where((reach_b == "na") | (b["rest_own_b"] == "na"), "na",
                               reach_b.astype(str) + "_" + b["rest_own_b"].astype(str))
    b["ppp_rest"] = np.where((b["l10_ppp_b"] == "unk") | (b["rest_own_b"] == "na"), "na",
                             b["l10_ppp_b"].astype(str) + "_" + b["rest_own_b"].astype(str))
    b["rate_rest"] = np.where((b["l10_rate"] == "unk") | (b["rest_own_b"] == "na"), "na",
                              b["l10_rate"].astype(str) + "_" + b["rest_own_b"].astype(str))
    b["prior_rest"] = np.where((b["n_prior_b"] == "unk") | (b["rest_own_b"] == "na"), "na",
                               b["n_prior_b"].astype(str) + "_" + b["rest_own_b"].astype(str))
    b["min_rest_combo"] = np.where((b["l5_18"] == "na") | (b["rest_own_b"] == "na"), "na",
                                   b["l5_18"].astype(str) + "_" + b["rest_own_b"].astype(str))

    # pregame team strength
    gd = df["s_gd_gap"]
    b["strength_bin"] = np.where(pd.isna(df["s_pre_win10"]), "na",
                                 pd.cut(df["s_pre_win10"], [-0.01, 0.35, 0.65, 1.01],
                                        labels=["lo", "mid", "hi"]).astype(str))
    b["gd_gap_bin"] = np.where(pd.isna(gd), "na",
                               pd.cut(gd, [-100, -0.8, -0.2, 0.2, 0.8, 100],
                                      labels=["heavy_dog", "dog", "even", "fav", "heavy_fav"]).astype(str))
    b["heavy_fav"] = np.where(pd.isna(gd), "na", np.where(gd >= 0.8, "yes", "no"))
    b["heavy_dog"] = np.where(pd.isna(gd), "na", np.where(gd <= -0.8, "yes", "no"))
    b["close_game"] = np.where(pd.isna(gd), "na", np.where(gd.abs() <= 0.25, "yes", "no"))
    b.columns = ["f_" + c for c in b.columns]
    return b


NEW_DIMS = ["f_min_gap", "f_pp_dep", "f_season_min_b", "f_role_stable",
            "f_reach_rest", "f_ppp_rest", "f_rate_rest", "f_prior_rest",
            "f_min_rest_combo", "f_strength_bin", "f_gd_gap_bin",
            "f_heavy_fav", "f_heavy_dog", "f_close_game"]
CTX_DIMS = ["f_market", "f_side", "f_band", "f_l5_18", "f_three4_own",
            "f_rest_own_b", "f_in_game", "f_prop_line"]
NEW_NEW = [("f_strength_bin", "f_market"), ("f_gd_gap_bin", "f_market"),
           ("f_heavy_fav", "f_market"), ("f_heavy_fav", "f_band"),
           ("f_heavy_dog", "f_market"), ("f_heavy_fav", "f_three4_own"),
           ("f_heavy_fav", "f_l5_18"), ("f_strength_bin", "f_l5_18"),
           ("f_min_gap", "f_rest_own_b"), ("f_min_gap", "f_market"),
           ("f_pp_dep", "f_rest_own_b"), ("f_pp_dep", "f_market"),
           ("f_role_stable", "f_rest_own_b"), ("f_season_min_b", "f_rest_own_b"),
           ("f_strength_bin", "f_rest_own_b"), ("f_gd_gap_bin", "f_rest_own_b"),
           ("f_min_gap", "f_l5_18"), ("f_role_stable", "f_l10_rate"),
           ("f_pp_dep", "f_l10_rate"), ("f_close_game", "f_market")]
TRIPLES = [("f_market", "f_min_gap", "f_band"), ("f_market", "f_pp_dep", "f_band"),
           ("f_market", "f_strength_bin", "f_band"), ("f_market", "f_l5_18", "f_rest_own_b"),
           ("f_market", "f_min_gap", "f_rest_own_b"), ("f_market", "f_heavy_fav", "f_band"),
           ("f_market", "f_role_stable", "f_band"), ("f_market", "f_gd_gap_bin", "f_band"),
           ("f_side", "f_strength_bin", "f_market"), ("f_market", "f_pp_dep", "f_rest_own_b")]

SEEN = set()


def add_cell(out, d, feat_names, vals, depth):
    m = np.ones(len(d), dtype=bool)
    for fn, v in zip(feat_names, vals):
        m &= (d[fn].astype(str).values == str(v))
    g = d[m]
    if len(g) < 25 or g["game_key"].nunique() < 5:
        return
    rule = " AND ".join(f"{fn[2:]}={v}" for fn, v in zip(feat_names, vals))
    if rule in SEEN:
        return
    SEEN.add(rule)
    st = C.cluster_stats(g, "y", "game_key")
    fi = C.fold_info(g, min_n=8)
    out.append({"family": "role_probe2", "depth": depth, "rule": rule,
                "dims": "|".join(f[2:] for f in feat_names), **st, **fi,
                "p_date": C.date_p(g, "date"),
                "direction": "keep" if st["edge"] > 0 else "avoid"})


def main():
    df = load_role()
    F = make_feats(df)
    B = pd.concat([df, F], axis=1)
    dates = sorted(B.date.unique())
    c1, c2 = dates[len(dates) // 3], dates[(2 * len(dates)) // 3]
    B["fold"] = np.where(B.date < c1, "F1", np.where(B.date < c2, "F2", "F3"))

    rows = []
    for nd in NEW_DIMS:
        for lv in sorted(map(str, B[nd].dropna().unique())):
            if lv in ("na", "unk", "nan"):
                continue
            add_cell(rows, B, [nd], [lv], "1way")
    for nd in NEW_DIMS:
        for cd in CTX_DIMS:
            sub = B.groupby([nd, cd], observed=True).size()
            for (v1, v2), cnt in sub.items():
                if cnt < 25 or str(v1) in ("na", "unk", "nan") or str(v2) in ("na", "unk", "nan"):
                    continue
                add_cell(rows, B, [nd, cd], [v1, v2], "2way")
    for d1, d2 in NEW_NEW:
        sub = B.groupby([d1, d2], observed=True).size()
        for (v1, v2), cnt in sub.items():
            if cnt < 25 or str(v1) in ("na", "unk", "nan") or str(v2) in ("na", "unk", "nan"):
                continue
            add_cell(rows, B, [d1, d2], [v1, v2], "2way")
    for triple in TRIPLES:
        sub = B.groupby(list(triple), observed=True).size()
        for vals, cnt in sub.items():
            if cnt < 25 or any(str(v) in ("na", "unk", "nan") for v in vals):
                continue
            add_cell(rows, B, list(triple), list(vals), "3way")

    L = pd.DataFrame(rows)
    valid = L.p_cons.notna()
    L["bh_pass"] = False
    L.loc[valid, "bh_pass"] = C.bh_pass(L.loc[valid, "p_cons"].values, q=0.10)
    L["bonf_pass"] = L.p_cons < (0.05 / max(int(valid.sum()), 1))
    L["fold_stable"] = L["fold_stable"].fillna(False).astype(bool)
    L["candidate_pass"] = (L.bh_pass & L.fold_stable & (L.edge.abs() >= 0.015) &
                           (L.games >= 8) & (L.n >= 40))
    L.to_csv(f"{WORK}/ledger_family2_role.csv", index=False)
    L.to_json(f"{WORK}/ledger_family2_role.jsonl", orient="records", lines=True)

    # red-team / diagnostics
    rt = {"baseline": C.cluster_stats(B, "y", "game_key"),
          "baseline_p_date": round(C.date_p(B, "date"), 4),
          "n": int(len(B)), "games": int(B.game_key.nunique()),
          "dates": int(B.date.nunique()),
          "market_mix": B.market.value_counts().to_dict(),
          "role_fields_nonnull": int(B.l5_min.notna().sum()),
          "strength_nonnull": int(B.s_pre_win10.notna().sum())}

    def blk(g):
        if len(g) == 0:
            return {"n": 0}
        st = C.cluster_stats(g, "y", "game_key")
        st["p_date"] = round(C.date_p(g, "date"), 4) if g.date.nunique() > 1 else None
        st["fold_stable"] = bool(C.fold_info(g, min_n=8)["fold_stable"])
        vc = g.date.value_counts()
        st["date_conc"] = {"n_dates": int(g.date.nunique()), "max_date": str(vc.index[0]),
                           "max_date_share": round(float(vc.iloc[0] / len(g)), 3)}
        # leave-one-date-out
        eds = []
        for dt in sorted(g.date.unique()):
            gg = g[g.date != dt]
            if len(gg) >= 10:
                eds.append(round(float(gg.y.mean()), 4))
        st["loo_date_edge_minmax"] = [min(eds), max(eds)] if eds else None
        return st

    rt["new_strength_hi"] = blk(B[B.f_strength_bin == "hi"])
    rt["new_strength_hi_props"] = blk(B[(B.f_strength_bin == "hi") & (B.f_prop_line != "na")])
    rt["new_strength_lo"] = blk(B[B.f_strength_bin == "lo"])
    rt["new_heavy_fav"] = blk(B[B.f_heavy_fav == "yes"])
    rt["new_heavy_dog"] = blk(B[B.f_heavy_dog == "yes"])
    rt["new_close_game"] = blk(B[B.f_close_game == "yes"])
    rt["new_min_gap_gt1"] = blk(B[B.f_min_gap == "gt_1"])
    rt["new_min_gap_lt-1"] = blk(B[B.f_min_gap == "lt_-1"])
    rt["new_pp_dep_high"] = blk(B[B.f_pp_dep == "high"])
    rt["new_pp_dep_zero"] = blk(B[B.f_pp_dep == "zero"])
    rt["new_role_shift"] = blk(B[B.f_role_stable == "shift"])
    rt["new_role_stable"] = blk(B[B.f_role_stable == "stable"])

    # prior top role candidates recheck with new stress stats
    for nm, m in [("prior_l10_rate_07_09", B.f_l10_rate == "0.7-0.9"),
                  ("prior_l5_18_lt18_rate", (B.f_l5_18 == "lt18") & (B.f_l10_rate == "0.7-0.9")),
                  ("prior_l10_mean_ge1", B.f_l10_mean_b == "1.0+")]:
        rt[nm] = blk(B[m])

    # adjusted OLS for strength_hi controlling price + market + rest
    sd = B[B.s_pre_win10.notna()].copy().reset_index(drop=True)
    sd["price_c"] = sd["price"]
    sd["_hi"] = (sd.f_strength_bin == "hi").astype(float)
    sd["_t4"] = (sd.f_three4_own == "yes").astype(float)
    sd["_b2b"] = (sd.f_rest_own_b == "b2b").astype(float)
    for m in ["KXNHLPTS", "KXNHLGOAL", "KXNHLAST"]:
        sd[f"m_{m}"] = (sd["market"] == m).astype(float)
    rt["adj_ols_strength_hi"] = S.ols_cluster(
        sd, "y", ["price_c", "_hi", "_t4", "_b2b", "m_KXNHLPTS", "m_KXNHLGOAL", "m_KXNHLAST"],
        cluster="game_key")

    # post-game minutes / blowout diagnostic
    diag = {}
    md = B[B.minutes.notna()].copy()
    diag["n_minutes"] = int(len(md))
    diag["actual_minutes_mean_hit"] = round(float(md[md.hit == 1].minutes.mean()), 2)
    diag["actual_minutes_mean_miss"] = round(float(md[md.hit == 0].minutes.mean()), 2)
    diag["actual_vs_l5_mean_hit"] = round(float((md[md.hit == 1].minutes - md[md.hit == 1].l5_min).mean()), 2)
    diag["actual_vs_l5_mean_miss"] = round(float((md[md.hit == 0].minutes - md[md.hit == 0].l5_min).mean()), 2)
    diag["minutes_drop3_hit"] = blk(md[(md.minutes - md.l5_min) <= -3])
    diag["minutes_drop3_share"] = round(float(((md.minutes - md.l5_min) <= -3).mean()), 3)
    if "team_margin" in md:
        leaf = md[md.team_margin >= 2]
        trail = md[md.team_margin <= -2]
        diag["led2"] = {**blk(leaf), "mean_minus_l5": round(float((leaf.minutes - leaf.l5_min).mean()), 2)}
        diag["trailed2"] = {**blk(trail), "mean_minus_l5": round(float((trail.minutes - trail.l5_min).mean()), 2)}
        # within led2/trail2, pregame strength groups
        diag["led2_by_strength"] = {lv: {"n": int(len(g)),
                                         "hit": round(float(g.hit.mean()), 3),
                                         "edge": round(float(g.y.mean()), 4)}
                                    for lv, g in leaf.groupby("f_strength_bin") if lv != "na"}
    if "game_margin_abs" in md:
        blow = md[md.game_margin_abs >= 3]
        close = md[md.game_margin_abs <= 1]
        diag["margin_ge3"] = {**blk(blow), "mean_minus_l5": round(float((blow.minutes - blow.l5_min).mean()), 2)}
        diag["margin_le1"] = {**blk(close), "mean_minus_l5": round(float((close.minutes - close.l5_min).mean()), 2)}
        # pregame blowout proxy validation
        diag["actual_margin_by_pregame_strength"] = {
            lv: {"n": int(len(g)), "mean_abs_margin": round(float(g.game_margin_abs.mean()), 2),
                 "share_ge3": round(float((g.game_margin_abs >= 3).mean()), 3)}
            for lv, g in md.dropna(subset=["f_gd_gap_bin", "game_margin_abs"]).groupby("f_gd_gap_bin") if lv != "na"}
    rt["diagnostics"] = diag
    rt["top_new_cells"] = L.sort_values("p_cons").head(20)[
        ["rule", "n", "hit", "price", "edge", "p_cons", "folds_same_sign", "folds_valid",
         "fold_stable", "bh_pass"]].to_dict("records")

    summary = {
        "family": "role_probe2", "n_variants": int(len(L)), "n_valid_p": int(valid.sum()),
        "bh_pass_p_cons": int(L.bh_pass.sum()), "bonf_pass_p_cons": int(L.bonf_pass.sum()),
        "candidate_pass": int(L.candidate_pass.sum()),
        "bonf_alpha": 0.05 / max(int(valid.sum()), 1),
        "n_bh_cluster_only": int(C.bh_pass(L.p2.fillna(1).values, q=0.10).sum()),
        "n": int(len(B)), "games": int(B.game_key.nunique()), "dates": int(B.date.nunique()),
    }
    with open(f"{WORK}/ledger_family2_role.summary.json", "w") as f:
        json.dump(summary, f, indent=2, default=str)
    with open(f"{WORK}/redteam_family2_role.json", "w") as f:
        json.dump(rt, f, indent=2, default=str)
    print(json.dumps(summary, indent=2, default=str))
    print(L.sort_values("p_cons").head(15)[
        ["rule", "n", "hit", "price", "edge", "p_cons", "folds_same_sign", "fold_stable", "bh_pass"]].to_string(index=False))


if __name__ == "__main__":
    main()

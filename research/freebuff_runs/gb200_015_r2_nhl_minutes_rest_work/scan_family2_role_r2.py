#!/usr/bin/env python3
"""GB200-015 R2 (refill pass 3) family 2: NHL role/minutes probe (real_legs_preholdout).

NEW role dims vs refill1/refill2: prop-line minus recent scoring mean (line_vs_l10),
signed minutes trend vs season mean (toi_diff), prior-10 reach rate, sample size
n_prior, position (C/L/R/D), and role x strength/rest/market interactions.
Overlaps discovery dates; NOT independent, NOT holdout. Discovery-only.
"""
import json
import numpy as np
import pandas as pd
import sched_r2 as S
import common_r2 as C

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
               "pre_win_st", "pre_gd_st", "pre_blowout10", "pre_close10",
               "gd_gap", "win_gap", "gd_st_gap", "win_st_gap"]
    for f in sfields:
        df["s_" + f] = np.nan
    for f in ["any_b2b", "any_three4", "game_margin", "exp_total", "tz_shift"]:
        df["g_" + f] = np.nan
    df["is_home"] = np.nan
    for i, r in df.iterrows():
        if isinstance(r.sdate, str) and r.team is not None:
            rec = tg_map.get((r.sdate, r.team))
            if rec is not None:
                for f in sfields:
                    df.at[i, "s_" + f] = rec.get(f, np.nan)
        if isinstance(r.game_key, str):
            rec = gm.get(r.game_key)
            if rec is not None:
                for f in ["any_b2b", "any_three4", "game_margin", "exp_total", "tz_shift"]:
                    df.at[i, "g_" + f] = rec.get(f, np.nan)
                if r.team == rec["home"]:
                    df.at[i, "is_home"] = 1
                elif r.team == rec["away"]:
                    df.at[i, "is_home"] = 0
    df["thr"] = df.ticker.str.split("-").str[-1].str.extract(r"(\d+)")[0].astype(float)
    return df


def make_feats(df):
    b = pd.DataFrame(index=df.index)
    b["market"] = df.market.astype(str)
    b["side"] = df.side.astype(str)
    b["band"] = pd.cut(df.ask, [0.80, 0.85, 0.90, 0.95], right=False,
                       labels=["80-85", "85-90", "90-95"]).astype(str)
    b["l5_min_b"] = pd.cut(df.l5_min, [0, 15, 17, 20, 100], right=False,
                           labels=["<15", "15-17", "17-20", "20+"]).astype(str).replace("nan", "unk")
    b["l10_rate"] = pd.cut(df.l10_side_rate, [0, 0.7, 0.9, 0.99, 1.001], right=False,
                           labels=["<0.7", "0.7-0.9", "0.9-0.99", "1.0"]).astype(str).replace("nan", "unk")
    b["l10_mean_b"] = pd.cut(df.l10_mean, [0, 0.5, 1.0, 2.01], right=False,
                             labels=["<0.5", "0.5-1.0", "1.0+"]).astype(str).replace("nan", "unk")
    b["l10_ppp_b"] = pd.cut(df.l10_ppp, [0, 1, 2, 4, 100], right=False,
                            labels=["<1", "1-2", "2-4", "4+"]).astype(str).replace("nan", "unk")
    b["in_game"] = df.placed_in_game.map({True: "in_game", False: "pregame"}).fillna("unk")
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
    b["strength_bin"] = np.where(df.s_pre_win10.isna(), "na",
                                 pd.cut(df.s_pre_win10, [-0.01, 0.35, 0.65, 1.01],
                                        labels=["lo", "mid", "hi"]).astype(str))
    b["win_st_bin"] = np.where(df.s_pre_win_st.isna(), "na",
                               pd.cut(df.s_pre_win_st, [-0.01, 0.42, 0.58, 1.01],
                                      labels=["lo", "mid", "hi"]).astype(str))

    # ---- NEW role dims ----
    prop = is_prop & df.thr.notna() & df.l10_mean.notna()
    lv = pd.Series(np.nan, index=df.index)
    lv[prop] = df.loc[prop, "thr"] - df.loc[prop, "l10_mean"]
    b["line_vs_l10"] = np.where(lv.isna(), "na",
                                pd.cut(lv, [-100, 0.5, 1.0, 1.5, 100],
                                       labels=["<0.5", "0.5-1.0", "1.0-1.5", "1.5+"]).astype(str))
    td = df.l5_min - df.season_min
    b["toi_diff"] = np.where(td.isna(), "na",
                             pd.cut(td, [-100, -1.5, 1.5, 100],
                                    labels=["falling<-1.5", "steady", "rising>1.5"]).astype(str))
    b["l10_reach_bin"] = pd.cut(df.l10_reach, [-0.01, 0.001, 0.2, 1.01], right=True,
                                labels=["zero", "low<0.2", "high0.2+"]).astype(str).replace("nan", "na")
    b["n_prior_b"] = pd.cut(df.n_prior, [0, 15, 25, 100], right=False,
                            labels=["<15", "15-25", "25+"]).astype(str).replace("nan", "na")
    b["pos"] = df.pos.fillna("na").astype(str)
    b["min_thr"] = np.where(~prop | df.l5_min.isna(), "na",
                            b["l5_min_b"].astype(str) + "_thr" + df.thr.fillna(-1).astype(int).astype(str))
    b["line_pos"] = np.where((b["line_vs_l10"] == "na") | (b["pos"] == "na"), "na",
                             b["line_vs_l10"].astype(str) + "_" + b["pos"].astype(str))
    b["toi_strength"] = np.where((b["toi_diff"] == "na") | (b["strength_bin"] == "na"), "na",
                                 b["toi_diff"].astype(str) + "_" + b["strength_bin"].astype(str))
    b.columns = ["f_" + c for c in b.columns]
    return b


NEW_DIMS = ["f_line_vs_l10", "f_toi_diff", "f_l10_reach_bin", "f_n_prior_b", "f_pos",
            "f_min_thr", "f_line_pos", "f_toi_strength", "f_win_st_bin"]
CTX_DIMS = ["f_market", "f_side", "f_band", "f_l5_18", "f_three4_own",
            "f_rest_own_b", "f_in_game", "f_prop_line"]
NEW_NEW = [("f_line_vs_l10", "f_market"), ("f_line_vs_l10", "f_three4_own"),
           ("f_line_vs_l10", "f_rest_own_b"), ("f_line_vs_l10", "f_strength_bin"),
           ("f_toi_diff", "f_rest_own_b"), ("f_toi_diff", "f_market"),
           ("f_toi_diff", "f_l5_18"), ("f_l10_reach_bin", "f_market"),
           ("f_l10_reach_bin", "f_rest_own_b"), ("f_l10_reach_bin", "f_three4_own"),
           ("f_n_prior_b", "f_rest_own_b"), ("f_n_prior_b", "f_market"),
           ("f_pos", "f_market"), ("f_pos", "f_rest_own_b"), ("f_pos", "f_band"),
           ("f_pos", "f_strength_bin"), ("f_l10_mean_b", "f_market"),
           ("f_l5_18", "f_strength_bin"), ("f_l10_rate", "f_strength_bin"),
           ("f_win_st_bin", "f_market"), ("f_win_st_bin", "f_band"),
           ("f_toi_diff", "f_strength_bin"), ("f_min_thr", "f_rest_own_b")]
TRIPLES = [("f_market", "f_line_vs_l10", "f_band"),
           ("f_market", "f_toi_diff", "f_rest_own_b"),
           ("f_market", "f_l10_reach_bin", "f_three4_own"),
           ("f_pos", "f_market", "f_band"), ("f_market", "f_n_prior_b", "f_band"),
           ("f_market", "f_toi_diff", "f_band")]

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
    out.append({"family": "role_r2new", "depth": depth, "rule": rule,
                "dims": "|".join(f[2:] for f in feat_names), **st, **fi,
                "p_date": round(C.date_p(g, "date"), 4) if g.date.nunique() > 1 else np.nan,
                "direction": "keep" if st["edge"] > 0 else "avoid"})


def main():
    df = load_role()
    F = make_feats(df)
    B = pd.concat([df, F], axis=1)
    dates = sorted(B.date.dropna().unique())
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
    L.to_csv(f"{WORK}/ledger_family2_role_r2.csv", index=False)
    summary = {
        "family": "role_r2new", "n_variants": int(len(L)), "n_valid_p": int(valid.sum()),
        "bh_pass_p_cons": int(L.bh_pass.sum()), "bonf_pass_p_cons": int(L.bonf_pass.sum()),
        "candidate_pass": int(L.candidate_pass.sum()),
        "bonf_alpha": 0.05 / max(int(valid.sum()), 1),
        "n_bh_cluster_only": int(C.bh_pass(L.p2.fillna(np.nan).values, q=0.10).sum()),
        "baseline": C.cluster_stats(B, "y", "game_key"),
        "n": int(len(B)), "games": int(B.game_key.nunique()),
        "dates": int(B.date.nunique()),
        "role_fields_nonnull": int(B.l5_min.notna().sum()),
        "dim_nonnull": {x[2:]: int(B[x].astype(str).ne("na").sum()) for x in NEW_DIMS},
        "top_cells": L.sort_values("p_cons").head(20)[
            ["rule", "n", "hit", "price", "edge", "p_cons", "folds_same_sign",
             "fold_stable", "bh_pass"]].to_dict("records"),
    }
    json.dump(summary, open(f"{WORK}/summary_family2_role_r2.json", "w"), indent=1, default=str)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("top_cells",)}, indent=1, default=str))
    print(L.sort_values("p_cons").head(15)[
        ["rule", "n", "hit", "price", "edge", "p_cons", "folds_same_sign",
         "fold_stable", "bh_pass"]].to_string())


if __name__ == "__main__":
    main()

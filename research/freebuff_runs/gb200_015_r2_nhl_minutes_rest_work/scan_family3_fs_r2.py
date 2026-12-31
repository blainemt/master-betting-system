#!/usr/bin/env python3
"""GB200-015 R2 (refill pass 3) family 3: historical real-vig NHL 80-95 (fs_parlay_legs).

Real vig only: price_source=book_contract and fair < ask (427 rows; 2023-24 heavy).
NEW dims vs refill1/refill2: prior TOI trend, shifts, PP TOI, backup-goalie flag,
close total (game total O/U), consensus fair price bucket, team/opp recent GF/GA
(pace/defense), alt line distance.  Historical only, no holdout.
"""
import json
import numpy as np
import pandas as pd
import sched_r2 as S
import common_r2 as C

WORK = C.WORK
SEASONS = [("2023-24", 2024), ("2024-25", 2025), ("2025-26", 2026)]


def load_fs():
    f = pd.read_parquet(f"{C.INPUTS}/fs_parlay_legs.parquet",
                        filters=[("sport", "==", "NHL")])
    df = f[(f.ask >= C.BAND_LO) & (f.ask < C.BAND_HI)].copy()
    df = df[df.fair < df.ask].copy().reset_index(drop=True)
    df["gid"] = df.gid.astype(str)
    df["price"] = df["ask"]
    df["y"] = df.hit.astype(float) - df.ask.astype(float)
    df["last"] = df.player_key.str.split().str[-1]
    df["init"] = df.player_key.str[0].str.lower()
    team_map = {}
    for season, yr in SEASONS:
        pb = pd.read_parquet(f"{C.ROOT}/data/lake/sport=nhl/table=player_box/season={yr}/part.parquet",
                             columns=["game_id", "player_name", "team_abbrev"])
        pb["game_id"] = pb.game_id.astype(str)
        pb["last"] = pb.player_name.str.split().str[-1].str.lower()
        pb["init"] = pb.player_name.str[0].str.lower()
        pb = pb.drop_duplicates(["game_id", "last", "init"])
        for r in pb.itertuples():
            team_map[(season, r.game_id, r.last, r.init)] = C.canon_team(r.team_abbrev)
    df["team"] = [team_map.get((s, g, l, i)) for s, g, l, i in
                  zip(df.season, df.gid, df["last"], df["init"])]

    tg_maps, game_margins, gid_date, gid_gm, gid_gkey = {}, {}, {}, {}, {}
    for season, yr in SEASONS:
        sched_path = f"{C.ROOT}/data/lake/sport=nhl/table=schedule/season={yr}/part.parquet"
        tg, tg_map, gm = S.load_schedule_full(sched_path)
        tg_maps[season] = tg_map
        s = pd.read_parquet(sched_path)
        s = s[s.game_type == "R"]
        for r in s.itertuples():
            dt = str(r.game_date)[:10]
            gid_date[(season, str(r.game_id))] = dt
            hm = C.canon_team(r.home_team_abbr)
            aw = C.canon_team(r.away_team_abbr)
            gid_gkey[(season, str(r.game_id))] = dt + "_" + "-".join(sorted([hm, aw]))
            game_margins[(season, str(r.game_id))] = {
                "home": hm, "away": aw,
                "home_margin": r.home_score - r.away_score if pd.notna(r.home_score) else np.nan,
                "away_margin": r.away_score - r.home_score if pd.notna(r.home_score) else np.nan,
                "game_margin": abs(r.home_score - r.away_score) if pd.notna(r.home_score) else np.nan,
            }
        gid_gm[season] = gm
    df["gdate"] = [gid_date.get((s, g)) for s, g in zip(df.season, df.gid)]

    subj_fields = ["rest", "b2b", "three4", "four6", "g7", "opp_b2b", "opp_three4",
                   "opp_rest", "rest_diff", "roadtrip", "pre_win10", "pre_gd10",
                   "pre_win5", "pre_last_win", "pre_win_st", "pre_gd_st",
                   "pre_blowout10", "pre_close10", "pre_gf10", "pre_ga10",
                   "opp_pre_gf10", "opp_pre_ga10", "gd_gap", "win_gap",
                   "gd_st_gap", "win_st_gap"]
    game_fields = ["any_b2b", "any_three4", "any_four6", "abs_gd_gap", "abs_win_gap",
                   "exp_total", "game_margin"]
    for f_ in subj_fields:
        df["s_" + f_] = np.nan
    for f_ in game_fields:
        df["g_" + f_] = np.nan
    df["subj_margin"] = np.nan
    for i, r in df.iterrows():
        if isinstance(r.gdate, str) and r.team is not None:
            rec = tg_maps[r.season].get((r.gdate, r.team))
            if rec is not None:
                for f_ in subj_fields:
                    df.at[i, "s_" + f_] = rec.get(f_, np.nan)
        gmr = game_margins.get((r.season, r.gid))
        if gmr:
            if r.team == gmr["home"]:
                df.at[i, "subj_margin"] = gmr["home_margin"]
            elif r.team == gmr["away"]:
                df.at[i, "subj_margin"] = gmr["away_margin"]
        gkey_ = gid_gkey.get((r.season, r.gid))
        rec2 = gid_gm[r.season].get(gkey_) if gkey_ is not None else None
        if rec2 is not None:
            for f_ in game_fields:
                df.at[i, "g_" + f_] = rec2.get(f_, np.nan)
    return df


def make_feats(df):
    b = pd.DataFrame(index=df.index)
    b["market"] = df.market.astype(str)
    b["side"] = df.side.astype(str)
    b["band"] = pd.cut(df.ask, [0.80, 0.85, 0.90, 0.95], right=False,
                       labels=["80-85", "85-90", "90-95"]).astype(str)
    b["toi_bin"] = pd.cut(df.f_toi, [0, 16, 18, 20, 100], right=False,
                          labels=["<16", "16-18", "18-20", "20+"]).astype(str)
    b["pp_share_bin"] = pd.cut(df.f_pp_share, [0, 0.35, 0.50, 1.01], right=False,
                               labels=["<0.35", "0.35-0.50", "0.50+"]).astype(str)
    b["rate_prior_bin"] = pd.cut(df.f_rate_prior, [-1, 2.0, 100], right=False,
                                 labels=["<2", "2+"]).astype(str)
    b["close_ml_bin"] = pd.cut(df.f_close_ml, [0, 0.45, 0.60, 1.01], right=False,
                               labels=["<.45", ".45-.60", ".60+"]).astype(str)
    b["season_bin"] = df.season.astype(str)
    b["rest_bin"] = df.f_rest.map(lambda v: "b2b" if v <= 1 else ("2d" if v == 2 else "3d+")).astype(str)
    b["three4_own"] = np.where(df.s_three4.isna(), "na", np.where(df.s_three4 == 1, "yes", "no"))
    has = df.team.notna()
    b["rest3_own"] = np.where(~has, "na", np.where(df.s_rest >= 3, "rest3+", "rest<3"))
    b["heavy_fav"] = np.where(df.s_gd_gap.isna(), "na",
                              np.where(df.s_gd_gap >= 0.8, "yes", "no"))

    # ---- NEW dims ----
    b["toi_trend_bin"] = pd.cut(df.f_toi_trend, [-100, -0.75, 0.75, 100], right=False,
                                labels=["falling<-0.75", "steady", "rising>0.75"]).astype(str)
    b["shifts_bin"] = pd.cut(df.f_shifts, [0, 20, 24, 100], right=False,
                             labels=["<20", "20-24", "24+"]).astype(str)
    b["pp_toi_bin"] = pd.cut(df.f_pp_toi, [0, 1.5, 3.0, 100], right=False,
                             labels=["<1.5", "1.5-3.0", "3.0+"]).astype(str)
    b["backup_g"] = np.where(df.f_backup.astype(float) == 1, "yes", "no")
    b["close_tot_bin"] = df.f_close_tot.round(1).astype(str)
    b["fair_bin"] = pd.cut(df.fair, [0, 0.82, 0.86, 1.01], right=False,
                           labels=["<0.82", "0.82-0.86", "0.86+"]).astype(str)
    b["team_gf10_bin"] = pd.cut(df.f_team_gf10, [0, 2.9, 3.3, 100], right=False,
                                labels=["low", "mid", "high"]).astype(str)
    b["team_ga10_bin"] = pd.cut(df.f_team_ga10, [0, 2.8, 3.2, 100], right=False,
                                labels=["low", "mid", "high"]).astype(str)
    b["opp_ga10_bin"] = pd.cut(df.f_opp_team_ga10, [0, 2.8, 3.2, 100], right=False,
                               labels=["low", "mid", "high"]).astype(str)
    b["alt_line_bin"] = pd.cut(df.f_alt_line, [0, 1.0, 2.5, 100], right=False,
                               labels=["<1.0", "1.0-2.5", "2.5+"]).astype(str)
    b["alt_dist_bin"] = df.alt_dist.astype(str)
    b["subj_win_st_bin"] = np.where(df.s_pre_win_st.isna(), "na",
                                    pd.cut(df.s_pre_win_st, [-0.01, 0.42, 0.58, 1.01],
                                           labels=["lo", "mid", "hi"]).astype(str))
    b["pre_blowout10_bin"] = np.where(df.s_pre_blowout10.isna(), "na",
                                      np.where(df.s_pre_blowout10 < 0.35, "low",
                                               np.where(df.s_pre_blowout10 < 0.45, "mid", "high")))
    b["exp_total_bin"] = np.where(df.g_exp_total.isna(), "na",
                                  np.where(df.g_exp_total < 12.0, "low",
                                           np.where(df.g_exp_total < 13.0, "mid", "high")))
    b.columns = ["f_" + c for c in b.columns]
    return b


NEW_DIMS = ["f_toi_trend_bin", "f_shifts_bin", "f_pp_toi_bin", "f_backup_g",
            "f_close_tot_bin", "f_fair_bin", "f_team_gf10_bin", "f_team_ga10_bin",
            "f_opp_ga10_bin", "f_alt_line_bin", "f_alt_dist_bin",
            "f_subj_win_st_bin", "f_pre_blowout10_bin", "f_exp_total_bin"]
CTX_DIMS = ["f_market", "f_side", "f_band", "f_season_bin", "f_three4_own",
            "f_rest_bin", "f_toi_bin", "f_pp_share_bin", "f_rate_prior_bin",
            "f_close_ml_bin", "f_heavy_fav"]
NEW_NEW = [("f_backup_g", "f_rest_bin"), ("f_backup_g", "f_three4_own"),
           ("f_backup_g", "f_band"), ("f_backup_g", "f_toi_bin"),
           ("f_toi_trend_bin", "f_rest_bin"), ("f_toi_trend_bin", "f_toi_bin"),
           ("f_toi_trend_bin", "f_market"), ("f_pp_toi_bin", "f_toi_bin"),
           ("f_pp_toi_bin", "f_market"), ("f_shifts_bin", "f_toi_bin"),
           ("f_close_tot_bin", "f_market"), ("f_close_tot_bin", "f_band"),
           ("f_fair_bin", "f_band"), ("f_team_gf10_bin", "f_market"),
           ("f_team_ga10_bin", "f_market"), ("f_opp_ga10_bin", "f_market"),
           ("f_alt_line_bin", "f_market"), ("f_subj_win_st_bin", "f_market"),
           ("f_subj_win_st_bin", "f_band"), ("f_pre_blowout10_bin", "f_market"),
           ("f_exp_total_bin", "f_market")]
TRIPLES = [("f_market", "f_toi_trend_bin", "f_band"),
           ("f_market", "f_backup_g", "f_band"),
           ("f_market", "f_pp_toi_bin", "f_band"),
           ("f_close_tot_bin", "f_market", "f_band"),
           ("f_toi_bin", "f_toi_trend_bin", "f_rest_bin"),
           ("f_market", "f_team_ga10_bin", "f_band")]

SEEN = set()


def add_cell(out, d, feat_names, vals, depth):
    m = np.ones(len(d), dtype=bool)
    for fn, v in zip(feat_names, vals):
        m &= (d[fn].astype(str).values == str(v))
    g = d[m]
    if len(g) < 25 or g["gid"].nunique() < 5:
        return
    rule = " AND ".join(f"{fn[2:]}={v}" for fn, v in zip(feat_names, vals))
    if rule in SEEN:
        return
    SEEN.add(rule)
    st = C.cluster_stats(g, "y", "gid")
    fi = C.fold_info(g, min_n=8)
    out.append({"family": "hist_realvig_r2new", "depth": depth, "rule": rule,
                "dims": "|".join(f[2:] for f in feat_names), **st, **fi,
                "p_date": round(C.date_p(g, "date"), 4) if g.date.nunique() > 1 else np.nan,
                "direction": "keep" if st["edge"] > 0 else "avoid"})


def main():
    df = load_fs()
    F = make_feats(df)
    B = pd.concat([df, F], axis=1)
    dates = sorted(B.date.dropna().unique())
    c1, c2 = dates[len(dates) // 3], dates[(2 * len(dates)) // 3]
    B["fold"] = np.where(B.date < c1, "F1", np.where(B.date < c2, "F2", "F3"))

    val = {
        "n": int(len(B)), "games": int(B.gid.nunique()),
        "seasons": B.season.value_counts().to_dict(),
        "date_range": [str(B.date.min())[:10], str(B.date.max())[:10]],
        "team_mapped": int(B.team.notna().sum()),
        "dim_nonnull": {x[2:]: int(B[x].astype(str).ne("na").sum()) for x in NEW_DIMS},
        "market_mix": B.market.value_counts().to_dict(),
    }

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
    L.to_csv(f"{WORK}/ledger_family3_fs_r2.csv", index=False)
    summary = {
        "family": "hist_realvig_r2new", "n_variants": int(len(L)), "n_valid_p": int(valid.sum()),
        "bh_pass_p_cons": int(L.bh_pass.sum()), "bonf_pass_p_cons": int(L.bonf_pass.sum()),
        "candidate_pass": int(L.candidate_pass.sum()),
        "bonf_alpha": 0.05 / max(int(valid.sum()), 1),
        "n_bh_cluster_only": int(C.bh_pass(L.p2.fillna(np.nan).values, q=0.10).sum()),
        "baseline": C.cluster_stats(B, "y", "gid"),
        "validation": val,
        "top_cells": L.sort_values("p_cons").head(20)[
            ["rule", "n", "hit", "price", "edge", "p_cons", "folds_same_sign",
             "fold_stable", "bh_pass"]].to_dict("records"),
    }
    json.dump(summary, open(f"{WORK}/summary_family3_fs_r2.json", "w"), indent=1, default=str)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("top_cells", "validation")},
                     indent=1, default=str))
    print("validation:", json.dumps(val, indent=1, default=str)[:1200])
    print(L.sort_values("p_cons").head(15)[
        ["rule", "n", "hit", "price", "edge", "p_cons", "folds_same_sign",
         "fold_stable", "bh_pass"]].to_string())


if __name__ == "__main__":
    main()

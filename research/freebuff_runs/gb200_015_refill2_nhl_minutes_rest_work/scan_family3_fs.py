#!/usr/bin/env python3
"""GB200-015 refill2 family 3: historical real-vig NHL 80-95 (fs_parlay_legs.parquet).

Real vig only: price_source=book_contract and fair < ask (all 427 rows).
NEW dims vs refill1: strict PREGAME schedule team-strength/blowout proxies, extended
schedule density, rest-diff magnitude, venue/rest spots.  Also red-teams the refill1
claim that the historical sample has the opposite sign for three4_own: show per-season
coverage (2023-24 carries 413/427 rows; 2024-25=12; 2025-26=2 -> no multi-season test).
"""
import json
import numpy as np
import pandas as pd
import sched2 as S
import common2 as C

WORK = C.WORK
SEASONS = [("2023-24", 2024), ("2024-25", 2025), ("2025-26", 2026)]


def load_fs():
    f = pd.read_parquet(f"{C.INPUTS}/fs_parlay_legs.parquet")
    df = f[(f.sport == "NHL") & (f.ask >= C.BAND_LO) & (f.ask < C.BAND_HI)].copy()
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

    tg_maps, game_margins, gid_date, gid_gm = {}, {}, {}, {}
    for season, yr in SEASONS:
        sched_path = f"{C.ROOT}/data/lake/sport=nhl/table=schedule/season={yr}/part.parquet"
        tg, tg_map, gm = S.load_schedule_full(sched_path)
        tg_maps[season] = tg_map
        s = pd.read_parquet(sched_path)
        s = s[s.game_type == "R"]
        for r in s.itertuples():
            gid_date[(season, str(r.game_id))] = str(r.game_date)[:10]
            game_margins[(season, str(r.game_id))] = {
                "home": C.canon_team(r.home_team_abbr), "away": C.canon_team(r.away_team_abbr),
                "home_margin": r.home_score - r.away_score if pd.notna(r.home_score) else np.nan,
                "away_margin": r.away_score - r.home_score if pd.notna(r.home_score) else np.nan,
                "game_margin": abs(r.home_score - r.away_score) if pd.notna(r.home_score) else np.nan,
            }
        gid_gm[season] = gm
    df["gdate"] = [gid_date.get((s, g)) for s, g in zip(df.season, df.gid)]

    subj_fields = ["rest", "b2b", "three4", "four6", "g7", "g14", "opp_b2b", "opp_three4",
                   "opp_rest", "rest_diff", "roadtrip", "pre_win10", "pre_gd10",
                   "pre_win5", "pre_last_win", "gd_gap", "win_gap"]
    game_fields = ["any_b2b", "any_three4", "any_four6", "abs_gd_gap", "abs_win_gap"]
    for f_ in subj_fields:
        df["s_" + f_] = np.nan
    for f_ in game_fields:
        df["g_" + f_] = np.nan
    df["subj_margin"] = np.nan
    df["game_margin"] = np.nan
    for i, r in df.iterrows():
        if isinstance(r.gdate, str) and r.team is not None:
            rec = tg_maps[r.season].get((r.gdate, r.team))
            if rec is not None:
                for f_ in subj_fields:
                    df.at[i, "s_" + f_] = rec.get(f_, np.nan)
        gmr = game_margins.get((r.season, r.gid))
        if gmr:
            df.at[i, "game_margin"] = gmr["game_margin"]
            if r.team == gmr["home"]:
                df.at[i, "subj_margin"] = gmr["home_margin"]
            elif r.team == gmr["away"]:
                df.at[i, "subj_margin"] = gmr["away_margin"]
        rec2 = gid_gm[r.season].get(r.gid)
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
    b["opp_three4"] = np.where(df.s_opp_three4.isna(), "na", np.where(df.s_opp_three4 == 1, "yes", "no"))

    has = df.team.notna()
    b["rest3_own"] = np.where(~has, "na", np.where(df.s_rest >= 3, "rest3+", "rest<3"))
    b["tired2"] = np.where(~has, "na", np.where(df.s_rest_diff <= -2, "tired2+", "not_tired2"))
    b["rested3"] = np.where(~has, "na", np.where(df.s_rest_diff >= 3, "rested3+", "lt3"))
    b["density7"] = np.where(~has, "na", np.where(df.s_g7 >= 3, "g7_3+", "g7_lt3"))
    b["density14"] = np.where(~has, "na", np.where(df.s_g14 >= 6, "g14_6+", "g14_lt6"))
    away = df.side.notna() & (df.f_travel > 0)  # not used; use roadtrip only
    b["road_b2b"] = np.where(~has, "na",
                             np.where((df.s_b2b == 1) & (df.s_roadtrip >= 1), "yes", "no"))
    b["road_three4"] = np.where(~has, "na",
                                np.where((df.s_three4 == 1) & (df.s_roadtrip >= 1), "yes", "no"))
    b["rested_vs_b2b"] = np.where(~has, "na",
                                  np.where((df.s_rest >= 3) & (df.s_opp_b2b == 1), "yes", "no"))
    b["b2b_vs_rested"] = np.where(~has, "na",
                                  np.where((df.s_b2b == 1) & (df.s_opp_b2b == 0), "yes", "no"))

    gd = df.s_gd_gap
    b["gd_gap_bin"] = np.where(pd.isna(gd), "na",
                               pd.cut(gd, [-1e3, -0.8, -0.2, 0.2, 0.8, 1e3],
                                      labels=["heavy_dog", "dog", "even", "fav", "heavy_fav"]).astype(str))
    b["win_gap_bin"] = np.where(pd.isna(df.s_win_gap), "na",
                                pd.cut(df.s_win_gap, [-1e3, -0.25, -0.1, 0.1, 0.25, 1e3],
                                       labels=["dog2", "dog1", "even", "fav1", "fav2"]).astype(str))
    b["heavy_fav"] = np.where(pd.isna(gd), "na", np.where(gd >= 0.8, "yes", "no"))
    b["heavy_dog"] = np.where(pd.isna(gd), "na", np.where(gd <= -0.8, "yes", "no"))
    b["blowout_prone"] = np.where(pd.isna(gd), "na", np.where(gd.abs() >= 0.8, "yes", "no"))
    b["close_game"] = np.where(pd.isna(gd), "na", np.where(gd.abs() <= 0.25, "yes", "no"))
    form = df.s_pre_win5 - df.s_pre_win10
    b["hot_form"] = np.where(pd.isna(form), "na",
                             pd.cut(form, [-1e3, -0.25, 0.25, 1e3],
                                    labels=["cold", "steady", "hot"]).astype(str))
    b["subj_win10_bin"] = np.where(pd.isna(df.s_pre_win10), "na",
                                   pd.cut(df.s_pre_win10, [-0.01, 0.35, 0.65, 1.01],
                                          labels=["lo", "mid", "hi"]).astype(str))
    b["last_result"] = np.where(pd.isna(df.s_pre_last_win), "na",
                                np.where(df.s_pre_last_win == 1, "W", "L"))
    b["game_blowout_prone"] = np.where(pd.isna(df.g_abs_gd_gap), "na",
                                       np.where(df.g_abs_gd_gap >= 0.8, "yes", "no"))
    b.columns = ["f_" + c for c in b.columns]
    return b


NEW_DIMS = ["f_rest3_own", "f_tired2", "f_rested3", "f_density7", "f_density14",
            "f_road_b2b", "f_road_three4", "f_rested_vs_b2b", "f_b2b_vs_rested",
            "f_gd_gap_bin", "f_win_gap_bin", "f_heavy_fav", "f_heavy_dog",
            "f_blowout_prone", "f_close_game", "f_hot_form", "f_subj_win10_bin",
            "f_last_result", "f_game_blowout_prone"]
CTX_DIMS = ["f_market", "f_side", "f_band", "f_rest_bin", "f_toi_bin",
            "f_pp_share_bin", "f_rate_prior_bin", "f_close_ml_bin", "f_season_bin",
            "f_three4_own", "f_opp_three4"]
NEW_NEW = [("f_heavy_fav", "f_market"), ("f_heavy_dog", "f_market"),
           ("f_gd_gap_bin", "f_market"), ("f_blowout_prone", "f_market"),
           ("f_close_game", "f_market"), ("f_heavy_fav", "f_close_ml_bin"),
           ("f_heavy_fav", "f_toi_bin"), ("f_heavy_dog", "f_toi_bin"),
           ("f_heavy_fav", "f_three4_own"), ("f_blowout_prone", "f_three4_own"),
           ("f_heavy_fav", "f_band"), ("f_heavy_dog", "f_band"),
           ("f_density7", "f_three4_own"), ("f_density14", "f_three4_own"),
           ("f_tired2", "f_market"), ("f_rest3_own", "f_market"),
           ("f_hot_form", "f_market"), ("f_last_result", "f_rest_bin"),
           ("f_subj_win10_bin", "f_market"), ("f_heavy_fav", "f_season_bin")]
TRIPLES = [("f_market", "f_heavy_fav", "f_band"), ("f_market", "f_gd_gap_bin", "f_band"),
           ("f_market", "f_heavy_dog", "f_band"), ("f_market", "f_density7", "f_band"),
           ("f_market", "f_tired2", "f_band"), ("f_market", "f_rest3_own", "f_band"),
           ("f_market", "f_close_game", "f_band"), ("f_market", "f_hot_form", "f_band"),
           ("f_market", "f_blowout_prone", "f_three4_own"),
           ("f_market", "f_heavy_fav", "f_three4_own")]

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
    out.append({"family": "hist_realvig2", "depth": depth, "rule": rule,
                "dims": "|".join(f[2:] for f in feat_names), **st, **fi,
                "p_date": C.date_p(g, "date"),
                "direction": "keep" if st["edge"] > 0 else "avoid"})


def main():
    df = load_fs()
    F = make_feats(df)
    B = pd.concat([df, F], axis=1)
    dates = sorted(B.date.dropna().unique())
    c1, c2 = dates[len(dates) // 3], dates[(2 * len(dates)) // 3]
    B["fold"] = np.where(B.date < c1, "F1", np.where(B.date < c2, "F2", "F3"))

    # validation of schedule join + pregame strength
    val = {
        "n": int(len(B)),
        "games": int(B.gid.nunique()),
        "seasons": B.season.value_counts().to_dict(),
        "team_mapped": int(B.team.notna().sum()),
        "rest_joined": int(B.s_rest.notna().sum()),
        "strength_joined": int(B.s_pre_win10.notna().sum()),
        "three4_joined": int(B.s_three4.notna().sum()),
        "date_range": [str(B.date.min())[:10], str(B.date.max())[:10]],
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
                           (L.games >= 10) & (L.n >= 40))
    L.to_csv(f"{WORK}/ledger_family3_fs.csv", index=False)
    L.to_json(f"{WORK}/ledger_family3_fs.jsonl", orient="records", lines=True)

    rt = {"baseline": C.cluster_stats(B, "y", "gid"),
          "baseline_p_date": round(C.date_p(B, "date"), 4),
          "validation": val}

    def blk(g):
        if len(g) == 0:
            return {"n": 0}
        st = C.cluster_stats(g, "y", "gid")
        st["fold_stable"] = bool(C.fold_info(g, min_n=8)["fold_stable"])
        st["seasons"] = g.season.value_counts().to_dict()
        vc = g.date.value_counts()
        st["date_conc"] = {"n_dates": int(g.date.nunique()),
                           "max_date": str(vc.index[0])[:10],
                           "max_date_share": round(float(vc.iloc[0] / len(g)), 3)} if len(g) else None
        return st

    # per-season breakdown of the refill1 "opposite sign" claim
    for nm, m in [("prior_three4_own_yes", B.f_three4_own == "yes"),
                  ("prior_three4_own_no", B.f_three4_own == "no"),
                  ("new_strength_hi", B.f_subj_win10_bin == "hi"),
                  ("new_strength_lo", B.f_subj_win10_bin == "lo"),
                  ("new_heavy_fav", B.f_heavy_fav == "yes"),
                  ("new_heavy_dog", B.f_heavy_dog == "yes"),
                  ("new_close_game", B.f_close_game == "yes"),
                  ("new_blowout_prone", B.f_blowout_prone == "yes"),
                  ("new_density7_3+", B.f_density7 == "g7_3+"),
                  ("new_rest3_own", B.f_rest3_own == "rest3+"),
                  ("new_tired2", B.f_tired2 == "tired2+"),
                  ("new_hot_form", B.f_hot_form == "hot"),
                  ("new_last_W", B.f_last_result == "W")]:
        rr = blk(B[m])
        rr["by_season"] = {str(s): blk(g) for s, g in B[m].groupby("season")
                           if len(g) > 0}
        rt[nm] = rr

    # exact prior-definition three4_own (schedule-derived) by season
    rt["three4_own_by_season"] = {
        str(s): {
            "n": int(len(g)), "hit": round(float(g.hit.mean()), 4),
            "price": round(float(g.price.mean()), 4),
            "edge": round(float(g.y.mean()), 4),
            "games": int(g.gid.nunique()),
        } for s, g in B[B.f_three4_own == "yes"].groupby("season")
    }

    # blowout diagnostics: actual margin by pregame strength; hit by leading/trailing
    bd = {}
    md = B.dropna(subset=["game_margin"]).copy()
    bd["actual_margin_by_pregame_gd_bin"] = {
        lv: {"n": int(len(g)), "mean_abs_margin": round(float(g.game_margin.mean()), 2),
             "share_ge3": round(float((g.game_margin >= 3).mean()), 3)}
        for lv, g in md.dropna(subset=["f_gd_gap_bin"]).groupby("f_gd_gap_bin") if lv != "na"}
    if "subj_margin" in md:
        leaf = md[md.subj_margin >= 2]
        trail = md[md.subj_margin <= -2]
        bd["led2"] = blk(leaf)
        bd["trailed2"] = blk(trail)
    if "f_close_ml_bin" in md:
        bd["blowout_share_by_close_ml"] = {
            lv: {"n": int(len(g)),
                 "share_ge3": round(float((g.game_margin >= 3).mean()), 3)}
            for lv, g in md.groupby("f_close_ml_bin")}
    rt["blowout_diag"] = bd
    rt["top_new_cells"] = L.sort_values("p_cons").head(20)[
        ["rule", "n", "hit", "price", "edge", "p_cons", "folds_same_sign", "folds_valid",
         "fold_stable", "bh_pass"]].to_dict("records")

    summary = {
        "family": "hist_realvig2", "n_variants": int(len(L)), "n_valid_p": int(valid.sum()),
        "bh_pass_p_cons": int(L.bh_pass.sum()), "bonf_pass_p_cons": int(L.bonf_pass.sum()),
        "candidate_pass": int(L.candidate_pass.sum()),
        "bonf_alpha": 0.05 / max(int(valid.sum()), 1),
        "n_bh_cluster_only": int(C.bh_pass(L.p2.fillna(1).values, q=0.10).sum()),
        "n": int(len(B)), "games": int(B.gid.nunique()),
        "dates": int(B.date.nunique()),
    }
    with open(f"{WORK}/ledger_family3_fs.summary.json", "w") as f:
        json.dump(summary, f, indent=2, default=str)
    with open(f"{WORK}/redteam_family3_fs.json", "w") as f:
        json.dump(rt, f, indent=2, default=str)
    print(json.dumps(summary, indent=2, default=str))
    print(json.dumps(val, indent=2, default=str))
    print(L.sort_values("p_cons").head(15)[
        ["rule", "n", "hit", "price", "edge", "p_cons", "folds_same_sign", "fold_stable", "bh_pass"]].to_string(index=False))


if __name__ == "__main__":
    main()

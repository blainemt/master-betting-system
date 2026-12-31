#!/usr/bin/env python3
"""GB200-015 refill2 family 4: Kalshi NHL 85-95c pregame universe (Oct 21 - Dec 26 2026).

NEW dims vs refill1: strict PREGAME team/game strength/blowout proxies, extended schedule
density (7/14-day), rest-diff magnitude, venue/rest spots.  Real Kalshi asks only.
Cluster by game; 3 date folds; BH q=0.10 and Bonferroni.
"""
import json
import numpy as np
import pandas as pd
import sched2 as S
import common2 as C

WORK = C.WORK


def load_kalshi():
    k = pd.read_csv(f"{C.INPUTS}/kalshi_legs_85_95.csv.gz")
    df = k[k.sport.astype(str).str.upper() == "NHL"].copy().reset_index(drop=True)
    df["hit"] = df.outcome_hit.astype(float)
    df["y"] = df.hit - df.ask.astype(float)
    df["price"] = df["ask"]
    df["gcode"] = df.game.str.replace("NHL:", "", regex=False)
    df["gkey"] = df.gcode.map(C.gkey_of)
    df["sdate"] = df.gkey.str[:10]
    df["team"] = df.team.map(C.canon_team)

    def parse_team(row):
        if isinstance(row.team, str) and row.team in C.NHL_TEAMS:
            return row.team
        tok = str(row.kalshi_ticker).split("-")[-1]
        letters = "".join([ch for ch in tok if ch.isalpha()])
        t = C.canon_team(letters)
        return t if t in C.NHL_TEAMS else None
    df["team2"] = [parse_team(r) for r in df.itertuples()]
    tg, tg_map, gm = S.load_schedule_full()
    sfields = ["rest", "b2b", "three4", "four6", "g7", "g14", "opp_b2b", "opp_three4",
               "rest_diff", "roadtrip", "pre_win10", "pre_gd10", "pre_win5",
               "pre_last_win", "gd_gap", "win_gap"]
    gfields = ["any_b2b", "both_b2b", "any_three4", "any_four6", "any_g7_3",
               "min_rest", "abs_win_gap", "abs_gd_gap", "gd_gap", "win_gap",
               "game_margin", "home_margin", "away_margin"]
    for f in sfields:
        df["s_" + f] = np.nan
    for f in gfields:
        df["g_" + f] = np.nan
    df["subj_margin"] = np.nan
    for i, r in df.iterrows():
        if isinstance(r.sdate, str) and r.team2 is not None:
            rec = tg_map.get((r.sdate, r.team2))
            if rec is not None:
                for f in sfields:
                    df.at[i, "s_" + f] = rec.get(f, np.nan)
        if isinstance(r.gkey, str):
            rec = gm.get(r.gkey)
            if rec is not None:
                for f in gfields:
                    df.at[i, "g_" + f] = rec.get(f, np.nan)
                if r.team2 == rec["home"]:
                    df.at[i, "subj_margin"] = rec["home_margin"]
                elif r.team2 == rec["away"]:
                    df.at[i, "subj_margin"] = rec["away_margin"]
    return df


def make_feats(df):
    b = pd.DataFrame(index=df.index)
    b["stat"] = df.stat_family.astype(str)
    b["legtype"] = df.leg_type.astype(str)
    b["side"] = df.side.astype(str)
    b["band"] = pd.cut(df.ask, [0.8499, 0.88, 0.91, 0.93, 0.9501], right=False,
                       labels=["85-88", "88-91", "91-93", "93-95"]).astype(str)
    b["time"] = pd.cut(df.quote_minutes_before_start, [-1, 15, 30, 60, 180, 720, 1e9],
                       labels=["<15m", "15-30m", "30-60m", "1-3h", "3-12h", "12h+"]).astype(str)
    b["width"] = pd.cut(df.ask - df.bid, [-0.001, 0.011, 0.021, 1.0],
                        labels=["1c", "2c", "3c+"]).astype(str)
    b["month"] = df.date.str[:7].astype(str)
    has_team = df.team2.notna()
    # game-level NEW
    b["game_blowout_prone"] = np.where(pd.isna(df.g_abs_gd_gap), "na",
                                       np.where(df.g_abs_gd_gap >= 0.8, "yes", "no"))
    b["game_close"] = np.where(pd.isna(df.g_abs_win_gap), "na",
                               np.where(df.g_abs_win_gap <= 0.15, "yes", "no"))
    b["game_abs_gd_gap_bin"] = np.where(pd.isna(df.g_abs_gd_gap), "na",
                                        pd.cut(df.g_abs_gd_gap, [-0.01, 0.35, 0.8, 1e3],
                                               labels=["low", "mid", "high"]).astype(str))
    b["game_any_g7_3"] = np.where(pd.isna(df.g_any_g7_3), "na",
                                  np.where(df.g_any_g7_3 == 1, "yes", "no"))
    b["game_any_four6"] = np.where(pd.isna(df.g_any_four6), "na",
                                   np.where(df.g_any_four6 == 1, "yes", "no"))
    # team-level NEW (mostly Spread legs)
    b["team_rest3"] = np.where(~has_team, "na",
                               np.where(pd.isna(df.s_rest), "na",
                                        np.where(df.s_rest >= 3, "rest3+", "rest<3")))
    b["team_density7"] = np.where(~has_team, "na",
                                  np.where(pd.isna(df.s_g7), "na",
                                           np.where(df.s_g7 >= 3, "g7_3+", "g7_lt3")))
    b["team_density14"] = np.where(~has_team, "na",
                                   np.where(pd.isna(df.s_g14), "na",
                                            np.where(df.s_g14 >= 6, "g14_6+", "g14_lt6")))
    b["team_tired2"] = np.where(~has_team, "na",
                                np.where(pd.isna(df.s_rest_diff), "na",
                                         np.where(df.s_rest_diff <= -2, "tired2+", "not_tired2")))
    b["team_rested3"] = np.where(~has_team, "na",
                                 np.where(pd.isna(df.s_rest_diff), "na",
                                          np.where(df.s_rest_diff >= 3, "rested3+", "lt3")))
    b["team_strength_bin"] = np.where(~has_team, "na",
                                      np.where(pd.isna(df.s_pre_win10), "na",
                                               pd.cut(df.s_pre_win10, [-0.01, 0.35, 0.65, 1.01],
                                                      labels=["lo", "mid", "hi"]).astype(str)))
    gd = df.s_gd_gap
    b["team_gd_gap_bin"] = np.where(~has_team, "na",
                                    np.where(pd.isna(gd), "na",
                                             pd.cut(gd, [-1e3, -0.8, -0.2, 0.2, 0.8, 1e3],
                                                    labels=["heavy_dog", "dog", "even", "fav", "heavy_fav"]).astype(str)))
    b["team_heavy_fav"] = np.where(~has_team, "na", np.where(pd.isna(gd), "na",
                                                             np.where(gd >= 0.8, "yes", "no")))
    b["team_heavy_dog"] = np.where(~has_team, "na", np.where(pd.isna(gd), "na",
                                                             np.where(gd <= -0.8, "yes", "no")))
    b["team_close_game"] = np.where(~has_team, "na", np.where(pd.isna(gd), "na",
                                                              np.where(gd.abs() <= 0.25, "yes", "no")))
    b["team_road_b2b"] = np.where(~has_team, "na",
                                  np.where((df.s_b2b == 1) & (df.s_roadtrip >= 1), "yes", "no"))
    b["team_road_three4"] = np.where(~has_team, "na",
                                     np.where((df.s_three4 == 1) & (df.s_roadtrip >= 1), "yes", "no"))
    form = df.s_pre_win5 - df.s_pre_win10
    b["team_hot_form"] = np.where(~has_team, "na",
                                  np.where(pd.isna(form), "na",
                                           pd.cut(form, [-1e3, -0.25, 0.25, 1e3],
                                                  labels=["cold", "steady", "hot"]).astype(str)))
    b["team_last_result"] = np.where(~has_team, "na",
                                     np.where(pd.isna(df.s_pre_last_win), "na",
                                              np.where(df.s_pre_last_win == 1, "W", "L")))
    b.columns = ["f_" + c for c in b.columns]
    return b


NEW_DIMS = ["f_game_blowout_prone", "f_game_close", "f_game_abs_gd_gap_bin",
            "f_game_any_g7_3",
            "f_team_rest3", "f_team_density7", "f_team_density14", "f_team_tired2",
            "f_team_rested3", "f_team_strength_bin", "f_team_gd_gap_bin",
            "f_team_heavy_fav", "f_team_heavy_dog", "f_team_close_game",
            "f_team_road_b2b", "f_team_road_three4", "f_team_hot_form",
            "f_team_last_result"]
CTX_DIMS = ["f_stat", "f_legtype", "f_side", "f_band", "f_time", "f_width", "f_month"]
NEW_NEW = [("f_game_blowout_prone", "f_stat"), ("f_game_close", "f_stat"),
           ("f_game_abs_gd_gap_bin", "f_stat"), ("f_game_blowout_prone", "f_band"),
           ("f_game_close", "f_band"), ("f_game_blowout_prone", "f_legtype"),
           ("f_team_strength_bin", "f_stat"), ("f_team_gd_gap_bin", "f_stat"),
           ("f_team_heavy_fav", "f_stat"), ("f_team_heavy_dog", "f_stat"),
           ("f_team_close_game", "f_stat"), ("f_team_strength_bin", "f_band"),
           ("f_team_tired2", "f_stat"), ("f_team_rested3", "f_stat"),
           ("f_team_density7", "f_stat"), ("f_team_density14", "f_stat"),
           ("f_team_road_three4", "f_stat"), ("f_team_road_b2b", "f_stat"),
           ("f_game_any_g7_3", "f_stat")]
TRIPLES = [("f_stat", "f_game_blowout_prone", "f_band"),
           ("f_stat", "f_game_close", "f_band"),
           ("f_stat", "f_team_strength_bin", "f_band"),
           ("f_stat", "f_team_tired2", "f_band"),
           ("f_stat", "f_team_density7", "f_band"),
           ("f_stat", "f_team_road_three4", "f_band"),
           ("f_stat", "f_game_any_g7_3", "f_band"),
           ("f_stat", "f_team_heavy_fav", "f_band")]

SEEN = set()


def add_cell(out, d, feat_names, vals, depth):
    m = np.ones(len(d), dtype=bool)
    for fn, v in zip(feat_names, vals):
        m &= (d[fn].astype(str).values == str(v))
    g = d[m]
    if len(g) < 30 or g["game"].nunique() < 5:
        return
    rule = " AND ".join(f"{fn[2:]}={v}" for fn, v in zip(feat_names, vals))
    if rule in SEEN:
        return
    SEEN.add(rule)
    st = C.cluster_stats(g, "y", "game")
    fi = C.fold_info(g, min_n=10)
    out.append({"family": "kalshi_new2", "depth": depth, "rule": rule,
                "dims": "|".join(f[2:] for f in feat_names), **st, **fi,
                "p_date": C.date_p(g, "date"),
                "direction": "keep" if st["edge"] > 0 else "avoid"})


def main():
    df = load_kalshi()
    F = make_feats(df)
    B = pd.concat([df, F], axis=1)
    dates = sorted(B.date.unique())
    c1, c2 = dates[len(dates) // 3], dates[(2 * len(dates)) // 3]
    B["fold"] = np.where(B.date < c1, "F1", np.where(B.date < c2, "F2", "F3"))

    val = {
        "n": int(len(B)), "games": int(B.game.nunique()), "dates": int(B.date.nunique()),
        "team_mapped": int(B.team2.notna().sum()),
        "game_strength_nonnull": int(B.g_abs_gd_gap.notna().sum()),
        "team_strength_nonnull": int(B.s_pre_win10.notna().sum()),
        "strength_join_rate": round(float(B.g_abs_gd_gap.notna().mean()), 4),
        "date_range": [str(B.date.min()), str(B.date.max())],
        "market_mix": B.stat_family.value_counts().to_dict(),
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
                if cnt < 30 or str(v1) in ("na", "unk", "nan") or str(v2) in ("na", "unk", "nan"):
                    continue
                add_cell(rows, B, [nd, cd], [v1, v2], "2way")
    for d1, d2 in NEW_NEW:
        sub = B.groupby([d1, d2], observed=True).size()
        for (v1, v2), cnt in sub.items():
            if cnt < 30 or str(v1) in ("na", "unk", "nan") or str(v2) in ("na", "unk", "nan"):
                continue
            add_cell(rows, B, [d1, d2], [v1, v2], "2way")
    for triple in TRIPLES:
        sub = B.groupby(list(triple), observed=True).size()
        for vals, cnt in sub.items():
            if cnt < 30 or any(str(v) in ("na", "unk", "nan") for v in vals):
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
    L.to_csv(f"{WORK}/ledger_family4_kalshi.csv", index=False)
    L.to_json(f"{WORK}/ledger_family4_kalshi.jsonl", orient="records", lines=True)

    rt = {"baseline": C.cluster_stats(B, "y", "game"),
          "baseline_p_date": round(C.date_p(B, "date"), 4),
          "validation": val}

    def blk(g):
        if len(g) == 0:
            return {"n": 0}
        st = C.cluster_stats(g, "y", "game")
        st["fold_stable"] = bool(C.fold_info(g, min_n=10)["fold_stable"])
        vc = g.date.value_counts()
        st["date_conc"] = {"n_dates": int(g.date.nunique()), "max_date": str(vc.index[0]),
                           "max_date_share": round(float(vc.iloc[0] / len(g)), 3)}
        eds, ps = [], []
        for dt in sorted(g.date.unique()):
            gg = g[g.date != dt]
            if len(gg) >= 20 and gg.game.nunique() >= 4:
                s2 = C.cluster_stats(gg, "y", "game")
                eds.append(round(s2["edge"], 4))
                if s2["p_cons"] == s2["p_cons"]:
                    ps.append(s2["p_cons"])
        st["loo_date_edge_minmax"] = [min(eds), max(eds)] if eds else None
        st["loo_date_p_max"] = round(max(ps), 4) if ps else None
        return st

    # red-team prior top Kalshi rest cells
    for nm, m in [
        ("prior_spread_any_b2b", (B.f_stat == "Spread") & (B.g_any_b2b == 1)),
        ("prior_spread_any_four6", (B.f_stat == "Spread") & (B.g_any_four6 == 1)),
        ("prior_spread_team_four6", (B.f_stat == "Spread") & (B.team2.notna()) & (B.s_four6 == 1)),
        ("prior_spread_team_three4", (B.f_stat == "Spread") & (B.team2.notna()) & (B.s_three4 == 1)),
        ("new_game_blowout_prone", B.f_game_blowout_prone == "yes"),
        ("new_game_close", B.f_game_close == "yes"),
        ("new_team_strength_hi", B.f_team_strength_bin == "hi"),
        ("new_team_strength_lo", B.f_team_strength_bin == "lo"),
        ("new_team_heavy_fav", B.f_team_heavy_fav == "yes"),
        ("new_team_heavy_dog", B.f_team_heavy_dog == "yes"),
        ("new_team_tired2", B.f_team_tired2 == "tired2+"),
        ("new_team_rest3", B.f_team_rest3 == "rest3+"),
        ("new_team_density7", B.f_team_density7 == "g7_3+"),
        ("new_team_road_three4", B.f_team_road_three4 == "yes"),
        ("new_game_any_g7_3", B.f_game_any_g7_3 == "yes"),
    ]:
        rt[nm] = blk(B[m])

    # blowout proxy validation
    md = B.dropna(subset=["g_game_margin"])
    bd = {"actual_margin_by_pregame_gd_bin": {
        lv: {"n": int(len(g)), "mean_abs_margin": round(float(g.g_game_margin.mean()), 2),
             "share_ge3": round(float((g.g_game_margin >= 3).mean()), 3)}
        for lv, g in md.dropna(subset=["f_game_abs_gd_gap_bin"]).groupby("f_game_abs_gd_gap_bin")
        if lv != "na"}}
    rt["blowout_diag"] = bd
    # Brier / calibration baseline by strength bin
    rt["hit_by_strength"] = {
        lv: {"n": int(len(g)), "hit": round(float(g.hit.mean()), 4),
             "price": round(float(g.price.mean()), 4), "edge": round(float(g.y.mean()), 4)}
        for lv, g in B[B.f_team_strength_bin != "na"].groupby("f_team_strength_bin")}
    rt["top_new_cells"] = L.sort_values("p_cons").head(20)[
        ["rule", "n", "hit", "price", "edge", "p_cons", "folds_same_sign", "folds_valid",
         "fold_stable", "bh_pass"]].to_dict("records")

    summary = {
        "family": "kalshi_new2", "n_variants": int(len(L)), "n_valid_p": int(valid.sum()),
        "bh_pass_p_cons": int(L.bh_pass.sum()), "bonf_pass_p_cons": int(L.bonf_pass.sum()),
        "candidate_pass": int(L.candidate_pass.sum()),
        "bonf_alpha": 0.05 / max(int(valid.sum()), 1),
        "n_bh_cluster_only": int(C.bh_pass(L.p2.fillna(1).values, q=0.10).sum()),
        "n": int(len(B)), "games": int(B.game.nunique()), "dates": int(B.date.nunique()),
    }
    with open(f"{WORK}/ledger_family4_kalshi.summary.json", "w") as f:
        json.dump(summary, f, indent=2, default=str)
    with open(f"{WORK}/redteam_family4_kalshi.json", "w") as f:
        json.dump(rt, f, indent=2, default=str)
    print(json.dumps(summary, indent=2, default=str))
    print(val)
    print(L.sort_values("p_cons").head(15)[
        ["rule", "n", "hit", "price", "edge", "p_cons", "folds_same_sign", "fold_stable", "bh_pass"]].to_string(index=False))


if __name__ == "__main__":
    main()

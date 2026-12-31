#!/usr/bin/env python3
"""GB200-015 R2 (refill pass 3) family 4: Kalshi NHL 85-95c pregame universe.

NEW dims vs refill1/refill2: exact team rest bins, team rest_diff magnitude,
expanding-window team strength/gap, prior-10 blowout/close tendency, away travel
timezone shift, season game number, expected game total, combined rest_sum,
game abs strength gap, game prior-close rate.  Real Kalshi asks only.
Cluster by game; 3 date folds; BH q=0.10 and Bonferroni.
"""
import json
import numpy as np
import pandas as pd
import sched_r2 as S
import common_r2 as C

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
               "pre_last_win", "pre_win_st", "pre_gd_st", "pre_blowout10",
               "pre_close10", "pre_gf10", "pre_ga10", "gd_st_gap", "win_st_gap",
               "gd_gap", "win_gap", "gno", "tz_off"]
    gfields = ["any_b2b", "both_b2b", "any_three4", "any_four6", "any_g7_3",
               "min_rest", "max_rest", "rest_sum", "rest_home", "rest_away",
               "abs_win_gap", "abs_gd_gap", "gd_gap", "win_gap", "win_st_gap",
               "gd_st_gap", "exp_total", "tz_shift", "game_blowout10",
               "home_close10", "away_close10", "game_margin", "home_margin", "away_margin"]
    for f in sfields:
        df["s_" + f] = np.nan
    for f in gfields:
        df["g_" + f] = np.nan
    df["subj_margin"] = np.nan
    df["home_team"] = None
    df["away_team"] = None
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
                df.at[i, "home_team"] = rec["home"]
                df.at[i, "away_team"] = rec["away"]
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

    # game-level new
    et = df.g_exp_total
    b["game_exp_total_bin"] = np.where(pd.isna(et), "na",
                                       np.where(et < 12.0, "low",
                                                np.where(et < 13.0, "mid", "high")))
    rs = df.g_rest_sum
    b["game_rest_sum_bin"] = np.where(pd.isna(rs), "na", np.where(rs >= 5, "high5+", "low<=4"))
    mr = df.g_max_rest
    b["game_max_rest_bin"] = np.where(pd.isna(mr), "na", np.where(mr >= 4, "ge4", "le3"))
    both_short = (df.g_rest_home.fillna(99) <= 2) & (df.g_rest_away.fillna(99) <= 2)
    b["game_both_short"] = np.where(pd.isna(rs), "na", np.where(both_short, "yes", "no"))
    tzs = df.g_tz_shift
    b["game_tz_shift"] = np.where(pd.isna(tzs), "na",
                                  np.where(tzs >= 2, "east2+",
                                           np.where(tzs == 1, "east1", "none<=0")))
    gc10 = (df.g_home_close10 + df.g_away_close10) / 2.0
    b["game_pre_close10_bin"] = np.where(pd.isna(gc10), "na",
                                         np.where(gc10 < 0.35, "low",
                                                  np.where(gc10 < 0.45, "mid", "high")))
    ags = df.g_win_st_gap.abs()
    b["game_abs_st_gap"] = np.where(pd.isna(ags), "na",
                                    np.where(ags >= 0.24, "high",
                                             np.where(ags >= 0.12, "mid", "low")))
    b["game_abs_gd_gap_bin"] = np.where(pd.isna(df.g_abs_gd_gap), "na",
                                        pd.cut(df.g_abs_gd_gap, [-0.01, 0.5, 1.2, 1e3],
                                               labels=["even", "mild", "strong"]).astype(str))

    # team-level new
    b["team_rest_bin"] = np.where(~has_team | pd.isna(df.s_rest), "na",
                                  np.where(df.s_rest <= 1, "b2b",
                                           np.where(df.s_rest == 2, "2d", "3d+")))
    rd = df.s_rest_diff
    b["team_rest_diff_bin"] = np.where(~has_team | pd.isna(rd), "na",
                                       np.where(rd <= -1, "tired<=-1",
                                                np.where(rd >= 1, "rested>=1", "even")))
    b["team_long_rest"] = np.where(~has_team | pd.isna(df.s_rest), "na",
                                   np.where(df.s_rest >= 5, "ge5", "lt5"))
    ws = df.s_pre_win_st
    b["team_win_st_bin"] = np.where(~has_team | pd.isna(ws), "na",
                                    np.where(ws < 0.42, "lo",
                                             np.where(ws < 0.58, "mid", "hi")))
    gs = df.s_pre_gd_st
    b["team_gd_st_bin"] = np.where(~has_team | pd.isna(gs), "na",
                                   np.where(gs <= -0.4, "dog",
                                            np.where(gs < 0.4, "even", "fav")))
    wsg = df.s_win_st_gap
    b["team_win_st_gap_bin"] = np.where(~has_team | pd.isna(wsg), "na",
                                        np.where(wsg <= -0.12, "dog",
                                                 np.where(wsg < 0.12, "even", "fav")))
    gsg = df.s_gd_st_gap
    b["team_gd_st_gap_bin"] = np.where(~has_team | pd.isna(gsg), "na",
                                       np.where(gsg <= -0.5, "dog",
                                                np.where(gsg < 0.5, "even", "fav")))
    pb = df.s_pre_blowout10
    b["team_pre_blowout10_bin"] = np.where(~has_team | pd.isna(pb), "na",
                                           np.where(pb < 0.35, "low",
                                                    np.where(pb < 0.45, "mid", "high")))
    pc = df.s_pre_close10
    b["team_pre_close10_bin"] = np.where(~has_team | pd.isna(pc), "na",
                                         np.where(pc < 0.35, "low",
                                                  np.where(pc < 0.45, "mid", "high")))
    away = (df.team2.values == df.away_team.values)
    b["team_tz_travel"] = np.where(~has_team, "na",
                                   np.where(~away, "home",
                                            np.where(pd.isna(tzs), "na",
                                                     np.where(tzs >= 2, "east2+",
                                                              np.where(tzs == 1, "east1",
                                                                       "none<=0")))))
    gno = df.s_gno
    b["team_season_gno"] = np.where(~has_team | pd.isna(gno), "na",
                                    np.where(gno <= 10, "1-10",
                                             np.where(gno <= 20, "11-20", "21+")))
    b.columns = ["f_" + c for c in b.columns]
    return b


NEW_DIMS = ["f_game_exp_total_bin", "f_game_rest_sum_bin", "f_game_max_rest_bin",
            "f_game_both_short", "f_game_tz_shift", "f_game_pre_close10_bin",
            "f_game_abs_st_gap", "f_game_abs_gd_gap_bin",
            "f_team_rest_bin", "f_team_rest_diff_bin", "f_team_long_rest",
            "f_team_win_st_bin", "f_team_gd_st_bin", "f_team_win_st_gap_bin",
            "f_team_gd_st_gap_bin", "f_team_pre_blowout10_bin",
            "f_team_pre_close10_bin", "f_team_tz_travel", "f_team_season_gno"]
CTX_DIMS = ["f_stat", "f_legtype", "f_side", "f_band", "f_time", "f_width", "f_month"]
NEW_NEW = [("f_team_rest_bin", "f_stat"), ("f_team_rest_bin", "f_band"),
           ("f_team_rest_diff_bin", "f_stat"), ("f_team_win_st_bin", "f_stat"),
           ("f_team_win_st_bin", "f_band"), ("f_team_gd_st_bin", "f_stat"),
           ("f_team_win_st_gap_bin", "f_stat"), ("f_team_gd_st_gap_bin", "f_stat"),
           ("f_team_pre_blowout10_bin", "f_stat"), ("f_team_pre_blowout10_bin", "f_band"),
           ("f_team_pre_close10_bin", "f_stat"), ("f_team_pre_close10_bin", "f_band"),
           ("f_team_tz_travel", "f_stat"), ("f_team_tz_travel", "f_band"),
           ("f_team_season_gno", "f_stat"), ("f_game_exp_total_bin", "f_stat"),
           ("f_game_exp_total_bin", "f_band"), ("f_game_rest_sum_bin", "f_stat"),
           ("f_game_max_rest_bin", "f_stat"), ("f_game_both_short", "f_stat"),
           ("f_game_tz_shift", "f_stat"), ("f_game_tz_shift", "f_side"),
           ("f_game_pre_close10_bin", "f_stat"), ("f_game_pre_close10_bin", "f_legtype"),
           ("f_game_abs_st_gap", "f_stat"), ("f_game_abs_gd_gap_bin", "f_stat"),
           ("f_team_long_rest", "f_stat")]
TRIPLES = [("f_stat", "f_team_rest_bin", "f_band"),
           ("f_stat", "f_team_win_st_bin", "f_band"),
           ("f_stat", "f_team_pre_close10_bin", "f_band"),
           ("f_stat", "f_game_exp_total_bin", "f_band"),
           ("f_stat", "f_team_tz_travel", "f_band"),
           ("f_stat", "f_game_pre_close10_bin", "f_band")]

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
    out.append({"family": "kalshi_r2new", "depth": depth, "rule": rule,
                "dims": "|".join(f[2:] for f in feat_names), **st, **fi,
                "p_date": round(C.date_p(g, "date"), 4) if g.date.nunique() > 1 else np.nan,
                "direction": "keep" if st["edge"] > 0 else "avoid"})


def main():
    df = load_kalshi()
    F = make_feats(df)
    B = pd.concat([df, F], axis=1)
    B["game_key"] = B["gkey"]
    dates = sorted(B.date.dropna().unique())
    c1, c2 = dates[len(dates) // 3], dates[(2 * len(dates)) // 3]
    B["fold"] = np.where(B.date < c1, "F1", np.where(B.date < c2, "F2", "F3"))

    val = {
        "n": int(len(B)), "games": int(B.gkey.nunique()),
        "dates": int(B.date.nunique()),
        "date_range": [str(B.date.min()), str(B.date.max())],
        "team_mapped": int(B.team2.notna().sum()),
        "dim_nonnull": {x[2:]: int(B[x].astype(str).ne("na").sum()) for x in NEW_DIMS},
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
    L.to_csv(f"{WORK}/ledger_family4_kalshi_r2.csv", index=False)
    summary = {
        "family": "kalshi_r2new", "n_variants": int(len(L)), "n_valid_p": int(valid.sum()),
        "bh_pass_p_cons": int(L.bh_pass.sum()), "bonf_pass_p_cons": int(L.bonf_pass.sum()),
        "candidate_pass": int(L.candidate_pass.sum()),
        "bonf_alpha": 0.05 / max(int(valid.sum()), 1),
        "n_bh_cluster_only": int(C.bh_pass(L.p2.fillna(np.nan).values, q=0.10).sum()),
        "baseline": C.cluster_stats(B, "y", "game_key"),
        "validation": val,
        "top_cells": L.sort_values("p_cons").head(20)[
            ["rule", "n", "hit", "price", "edge", "p_cons", "folds_same_sign",
             "fold_stable", "bh_pass"]].to_dict("records"),
    }
    json.dump(summary, open(f"{WORK}/summary_family4_kalshi_r2.json", "w"), indent=1, default=str)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("top_cells", "validation")},
                     indent=1, default=str))
    print("validation:", json.dumps(val, indent=1, default=str)[:1200])
    print(L.sort_values("p_cons").head(15)[
        ["rule", "n", "hit", "price", "edge", "p_cons", "folds_same_sign",
         "fold_stable", "bh_pass"]].to_string())


if __name__ == "__main__":
    main()

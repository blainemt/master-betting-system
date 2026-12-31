#!/usr/bin/env python3
"""GB200-015 R2 (refill pass 3) family 1: real NHL 80-95 ticket legs.

NEW variants vs refill1/refill2: travel/timezone (away eastward shift), ET start slot
(afternoon/matinee), prior-10 blowout/close tendency, expanding-window strength,
expected game total / offense-defense pace, combined rest_sum, season game number
(early-season), roadtrip>=3, home-b2b, strong gap thresholds.
Discovery only (is_holdout == 0). Holdout not read here.
"""
import json
import numpy as np
import pandas as pd
import sched_r2 as S
import common_r2 as C

WORK = C.WORK

SUBJ_FIELDS = ["rest", "b2b", "three4", "four6", "g7", "g14", "opp_rest", "opp_b2b",
               "opp_three4", "opp_four6", "opp_g7", "opp_g14", "rest_diff", "roadtrip",
               "pre_win10", "pre_gd10", "pre_win5", "pre_gd5", "pre_win_st", "pre_gd_st",
               "pre_last_win", "pre_blowout10", "pre_close10", "pre_gf10", "pre_ga10",
               "opp_pre_win10", "opp_pre_gd10", "opp_pre_win_st", "opp_pre_gd_st",
               "opp_pre_gf10", "opp_pre_ga10", "opp_pre_blowout10", "opp_pre_close10",
               "gd_gap", "win_gap", "gd_st_gap", "win_st_gap", "gno", "off_vs_oppga"]
GAME_FIELDS = ["any_b2b", "both_b2b", "any_three4", "any_four6", "any_g7_3",
               "min_rest", "max_rest", "rest_sum", "rest_home", "rest_away",
               "game_margin", "home_margin",
               "away_margin", "home_win10", "away_win10", "home_gd10", "away_gd10",
               "home_win_st", "away_win_st", "home_gd_st", "away_gd_st",
               "home_gf10", "home_ga10", "away_gf10", "away_ga10",
               "home_blowout10", "away_blowout10", "game_blowout10",
               "win_gap", "gd_gap", "win_st_gap", "gd_st_gap",
               "abs_win_gap", "abs_gd_gap", "exp_total", "tz_shift",
               "gno_home", "gno_away"]


def enrich_real():
    d = pd.read_parquet(f"{C.INPUTS}/real_distinct_legs.parquet")
    d = d[(d.sport.astype(str).str.lower() == "nhl") &
          (d.price >= C.BAND_LO) & (d.price < C.BAND_HI)].copy().reset_index(drop=True)
    d["mp"] = d["cal_p"].fillna(d["model_p"])
    d["gap"] = d["mp"] - d["price"]
    d["y"] = d["hit"].astype(float) - d["price"].astype(float)
    d["gkey"] = d["game_key"].map(C.gkey_of)
    d["sdate"] = d["gkey"].str[:10]
    d["st"] = d["subject_team"].map(C.canon_team)
    tg, tg_map, gm = S.load_schedule_full()
    for f in SUBJ_FIELDS:
        d["s_" + f] = np.nan
    for f in GAME_FIELDS:
        d["g_" + f] = np.nan
    d["subj_margin"] = np.nan
    d["home_team"] = None
    d["away_team"] = None
    for i, r in d.iterrows():
        if isinstance(r.sdate, str) and r.st is not None:
            rec = tg_map.get((r.sdate, r.st))
            if rec is not None:
                for f in SUBJ_FIELDS:
                    d.at[i, "s_" + f] = rec.get(f, np.nan)
        if isinstance(r.gkey, str):
            rec = gm.get(r.gkey)
            if rec is not None:
                for f in GAME_FIELDS:
                    d.at[i, "g_" + f] = rec.get(f, np.nan)
                d.at[i, "home_team"] = rec["home"]
                d.at[i, "away_team"] = rec["away"]
                if r.st == rec["home"]:
                    d.at[i, "subj_margin"] = rec["home_margin"]
                elif r.st == rec["away"]:
                    d.at[i, "subj_margin"] = rec["away_margin"]
    return d


def make_feats(d):
    b = pd.DataFrame(index=d.index)
    b["market"] = d["mtype2"].fillna(d["mtype"]).astype(str)
    b["side"] = d["side"].astype(str)
    b["band5"] = pd.cut(d["price"], [0.80, 0.83, 0.86, 0.89, 0.92, 0.95], right=False,
                        labels=["80-83", "83-86", "86-89", "89-92", "92-95"]).astype(str)
    b["live"] = d["live"].map({True: "live", False: "pregame"}).fillna("unk")
    b["lead_h"] = pd.cut(d["lead_h"], [-1e9, 0.0, 1, 3, 8, 24, 1e9],
                         labels=["after_start", "0-1h", "1-3h", "3-8h", "8-24h", "24h+"])
    b["lead_h"] = b["lead_h"].astype(str).fillna("unk")
    b.loc[d["live"].fillna(False).astype(bool), "lead_h"] = "after_start"
    b["home_away"] = d["home_away"].fillna("unk").astype(str)
    b["b2b"] = d["b2b"].map({True: "b2b", False: "no_b2b"}).fillna("unk")
    b["opp_b2b"] = d["opp_b2b"].map({True: "opp_b2b", False: "opp_rested"}).fillna("unk")
    b["rest_prior"] = d["rest_days"].map(
        lambda v: "unk" if pd.isna(v) else ("b2b" if v <= 1 else ("2d" if v == 2 else "3d+")))

    has_subj = d["subject_team"].notna()

    # prior rest dims needed as context
    t4v = d["s_three4"].fillna(0).astype(float).values == 1
    b["three4_own"] = np.where(~has_subj, "na",
                               np.where(pd.isna(d["s_three4"]), "na",
                                        np.where(t4v, "yes", "no")))
    b["three4_game"] = np.where(pd.isna(d["g_any_three4"]), "na",
                                np.where(d["g_any_three4"].fillna(0).astype(float).values == 1,
                                         "yes", "no"))
    b["any_b2b_game"] = np.where(pd.isna(d["g_any_b2b"]), "na",
                                 np.where(d["g_any_b2b"].fillna(0).astype(float).values == 1,
                                          "yes", "no"))

    # ---- NEW: combined rest / season / venue ----
    rs = d["g_rest_sum"]
    b["rest_sum"] = np.where(pd.isna(rs), "na", np.where(rs >= 5, "high5+", "low<=4"))
    mr = d["g_max_rest"]
    b["max_rest"] = np.where(pd.isna(mr), "na", np.where(mr >= 4, "ge4", "le3"))
    both_short = (d["g_rest_home"].fillna(99) <= 2) & (d["g_rest_away"].fillna(99) <= 2)
    b["both_short"] = np.where(pd.isna(d["g_rest_sum"]), "na",
                               np.where(both_short, "yes", "no"))
    home = d["home_away"].astype(str).values == "home"
    b2bv = d["b2b"].fillna(False).astype(bool).values
    b["home_b2b"] = np.where(~has_subj, "na", np.where(home & b2bv, "yes", "no"))
    lr = d["s_rest"]
    b["long_rest_own"] = np.where(~has_subj, "na",
                                  np.where(pd.isna(lr), "na",
                                           np.where(lr >= 5, "ge5", "lt5")))
    b["opp_long_rest"] = np.where(~has_subj, "na",
                                  np.where(pd.isna(d["s_opp_rest"]), "na",
                                           np.where(d["s_opp_rest"] >= 5, "ge5", "lt5")))
    rt = d["s_roadtrip"]
    b["roadtrip3"] = np.where(~has_subj, "na",
                              np.where(pd.isna(rt), "na",
                                       np.where(rt >= 3, "road3+", "lt3")))
    gno = d["s_gno"]
    b["season_gno"] = np.where(~has_subj, "na",
                               np.where(pd.isna(gno), "na",
                                        np.where(gno <= 10, "1-10",
                                                 np.where(gno <= 20, "11-20", "21+"))))

    # ---- NEW: ET start slot / month / travel ----
    st = pd.to_datetime(d["start"], utc=True, errors="coerce").dt.tz_convert("America/New_York")
    hour = st.dt.hour
    b["start_slot"] = np.where(hour.isna(), "na",
                               np.where(hour < 17, "afternoon<17",
                                        np.where(hour < 19, "early_eve17-18",
                                                 np.where(hour < 21, "prime19-20", "late21+"))))
    mn = d["sdate"].astype(str).str[5:7]
    b["game_month"] = mn.map({"10": "Oct", "11": "Nov", "12": "Dec"}).fillna("na")
    shift = d["g_tz_shift"]
    b["game_tz_shift"] = np.where(pd.isna(shift), "na",
                                  np.where(shift >= 2, "east2+",
                                           np.where(shift == 1, "east1", "none<=0")))
    away = d["home_away"].astype(str).values == "away"
    b["tz_travel"] = np.where(~has_subj, "na",
                              np.where(~away, "home",
                                       np.where(pd.isna(shift), "na",
                                                np.where(shift >= 2, "east2+",
                                                         np.where(shift == 1, "east1",
                                                                  "none<=0")))))

    # ---- NEW: blowout / close tendency (strict pregame prior 10) ----
    pb = d["s_pre_blowout10"]
    b["pre_blowout10_bin"] = np.where(pd.isna(pb), "na",
                                      np.where(pb < 0.35, "low",
                                               np.where(pb < 0.45, "mid", "high")))
    pc = d["s_pre_close10"]
    b["pre_close10_bin"] = np.where(pd.isna(pc), "na",
                                    np.where(pc < 0.35, "low",
                                             np.where(pc < 0.45, "mid", "high")))
    opb = d["g_game_blowout10"]
    b["game_blowout10_bin"] = np.where(pd.isna(opb), "na",
                                       np.where(opb < 0.4, "low",
                                                np.where(opb < 0.55, "mid", "high")))

    # ---- NEW: expanding-window strength ----
    ws = d["s_pre_win_st"]
    b["subj_win_st_bin"] = np.where(pd.isna(ws), "na",
                                    np.where(ws < 0.42, "lo",
                                             np.where(ws < 0.58, "mid", "hi")))
    gs = d["s_pre_gd_st"]
    b["subj_gd_st_bin"] = np.where(pd.isna(gs), "na",
                                   np.where(gs <= -0.4, "dog",
                                            np.where(gs < 0.4, "even", "fav")))
    wsg = d["s_win_st_gap"]
    b["win_st_gap_bin"] = np.where(pd.isna(wsg), "na",
                                   np.where(wsg <= -0.12, "dog",
                                            np.where(wsg < 0.12, "even", "fav")))
    gsg = d["s_gd_st_gap"]
    b["gd_st_gap_bin"] = np.where(pd.isna(gsg), "na",
                                  np.where(gsg <= -0.5, "dog",
                                           np.where(gsg < 0.5, "even", "fav")))
    absg = d["g_abs_gd_gap"]
    b["gd_gap_strong"] = np.where(pd.isna(absg), "na",
                                  np.where(absg >= 1.2, "strong",
                                           np.where(absg >= 0.5, "mild", "even")))
    wins = d["g_win_st_gap"]
    absg2 = wins.abs()
    b["game_abs_st_gap"] = np.where(pd.isna(absg2), "na",
                                    np.where(absg2 >= 0.24, "high",
                                             np.where(absg2 >= 0.12, "mid", "low")))
    b["game_blowout_prone"] = np.where(pd.isna(absg), "na",
                                       np.where(absg >= 0.8, "yes", "no"))
    b["game_close"] = np.where(pd.isna(d["g_abs_win_gap"]), "na",
                               np.where(d["g_abs_win_gap"] <= 0.15, "yes", "no"))

    # ---- NEW: pace / offense-defense ----
    et = d["g_exp_total"]
    b["exp_total_bin"] = np.where(pd.isna(et), "na",
                                  np.where(et < 12.0, "low",
                                           np.where(et < 13.0, "mid", "high")))
    ga = d["s_pre_ga10"]
    b["subj_ga10_bin"] = np.where(pd.isna(ga), "na",
                                  np.where(ga < 2.8, "low",
                                           np.where(ga < 3.4, "mid", "high")))
    gf = d["s_pre_gf10"]
    b["subj_gf10_bin"] = np.where(pd.isna(gf), "na",
                                  np.where(gf < 2.8, "low",
                                           np.where(gf < 3.4, "mid", "high")))
    oga = d["s_opp_pre_ga10"]
    b["opp_ga10_bin"] = np.where(pd.isna(oga), "na",
                                 np.where(oga < 2.8, "low",
                                          np.where(oga < 3.4, "mid", "high")))

    b.columns = ["f_" + c for c in b.columns]
    return b


NEW_DIMS = ["f_rest_sum", "f_max_rest", "f_both_short", "f_home_b2b", "f_long_rest_own",
            "f_opp_long_rest", "f_roadtrip3", "f_season_gno", "f_start_slot",
            "f_game_month", "f_game_tz_shift", "f_tz_travel", "f_pre_blowout10_bin",
            "f_pre_close10_bin", "f_game_blowout10_bin", "f_subj_win_st_bin",
            "f_subj_gd_st_bin", "f_win_st_gap_bin", "f_gd_st_gap_bin", "f_gd_gap_strong",
            "f_game_abs_st_gap", "f_exp_total_bin", "f_subj_ga10_bin", "f_subj_gf10_bin",
            "f_opp_ga10_bin"]
CTX_DIMS = ["f_market", "f_side", "f_band5", "f_live", "f_home_away",
            "f_b2b", "f_rest_prior", "f_three4_own", "f_three4_game", "f_any_b2b_game"]
NEW_NEW_PAIRS = [
    ("f_tz_travel", "f_market"), ("f_tz_travel", "f_b2b"), ("f_tz_travel", "f_band5"),
    ("f_game_tz_shift", "f_market"), ("f_game_tz_shift", "f_side"),
    ("f_start_slot", "f_market"), ("f_start_slot", "f_band5"), ("f_start_slot", "f_side"),
    ("f_pre_blowout10_bin", "f_market"), ("f_pre_blowout10_bin", "f_band5"),
    ("f_pre_blowout10_bin", "f_b2b"), ("f_gd_gap_strong", "f_market"),
    ("f_gd_gap_strong", "f_band5"), ("f_gd_gap_strong", "f_three4_own"),
    ("f_subj_win_st_bin", "f_market"), ("f_subj_win_st_bin", "f_band5"),
    ("f_subj_win_st_bin", "f_three4_game"), ("f_subj_win_st_bin", "f_side"),
    ("f_win_st_gap_bin", "f_market"), ("f_gd_st_gap_bin", "f_market"),
    ("f_subj_gd_st_bin", "f_market"), ("f_subj_gd_st_bin", "f_band5"),
    ("f_exp_total_bin", "f_market"), ("f_exp_total_bin", "f_side"),
    ("f_exp_total_bin", "f_band5"), ("f_exp_total_bin", "f_three4_game"),
    ("f_subj_ga10_bin", "f_market"), ("f_opp_ga10_bin", "f_market"),
    ("f_subj_gf10_bin", "f_market"), ("f_season_gno", "f_b2b"),
    ("f_season_gno", "f_market"), ("f_rest_sum", "f_market"),
    ("f_rest_sum", "f_three4_own"), ("f_both_short", "f_market"),
    ("f_max_rest", "f_market"), ("f_pre_close10_bin", "f_market"),
    ("f_roadtrip3", "f_market"), ("f_home_b2b", "f_market"),
    ("f_long_rest_own", "f_market"), ("f_game_abs_st_gap", "f_market"),
    ("f_game_blowout10_bin", "f_market"), ("f_game_month", "f_tz_travel"),
]
TRIPLES = [
    ("f_market", "f_tz_travel", "f_band5"), ("f_market", "f_start_slot", "f_band5"),
    ("f_market", "f_pre_blowout10_bin", "f_band5"),
    ("f_market", "f_subj_win_st_bin", "f_band5"),
    ("f_market", "f_exp_total_bin", "f_band5"),
    ("f_subj_win_st_bin", "f_three4_own", "f_market"),
    ("f_tz_travel", "f_b2b", "f_market"),
    ("f_side", "f_start_slot", "f_market"),
    ("f_home_away", "f_tz_travel", "f_market"),
    ("f_market", "f_gd_st_gap_bin", "f_band5"),
    ("f_market", "f_season_gno", "f_band5"),
    ("f_market", "f_subj_ga10_bin", "f_band5"),
]

SEEN = set()


def add_cell(out, d, feat_names, vals, depth):
    m = np.ones(len(d), dtype=bool)
    for fn, v in zip(feat_names, vals):
        m &= (d[fn].astype(str).values == str(v))
    g = d[m]
    if len(g) < 30 or g["game_key"].nunique() < 5:
        return
    rule = " AND ".join(f"{fn[2:]}={v}" for fn, v in zip(feat_names, vals))
    if rule in SEEN:
        return
    SEEN.add(rule)
    st = C.cluster_stats(g, "y", "game_key")
    fi = C.fold_info(g)
    out.append({"family": "real_r2new", "depth": depth, "rule": rule,
                "dims": "|".join(f[2:] for f in feat_names), **st, **fi,
                "p_date": round(C.date_p(g, "placed_date"), 4)
                if g.placed_date.nunique() > 1 else np.nan,
                "direction": "keep" if st["edge"] > 0 else "avoid"})


def main():
    d = enrich_real()
    F = make_feats(d)
    B = pd.concat([d, F], axis=1)
    disc = B[B.is_holdout == 0].copy().reset_index(drop=True)
    dates = sorted(disc["placed_date"].unique())
    c1, c2 = dates[len(dates) // 3], dates[(2 * len(dates)) // 3]
    disc["fold"] = np.where(disc.placed_date < c1, "F1",
                            np.where(disc.placed_date < c2, "F2", "F3"))

    # validation
    sub = disc[disc.subject_team.notna() & disc.s_rest.notna()]
    val = {
        "disc_n": int(len(disc)), "games": int(disc.game_key.nunique()),
        "dates": int(disc.placed_date.nunique()),
        "subject_rest_checked": int(len(sub)),
        "rest_days_match": round(float((sub.s_rest == sub.rest_days).mean()), 4),
        "b2b_match": round(float((sub.s_b2b.astype(float) == sub.b2b.astype(float)).mean()), 4),
        "new_dims_nonnull": {x[2:]: int(disc[x].astype(str).ne("na").sum()) for x in NEW_DIMS},
        "start_slot_dist": disc.f_start_slot.value_counts().to_dict(),
        "tz_travel_dist": disc.f_tz_travel.value_counts().to_dict(),
        "exp_total_bounds": [round(float(disc.g_exp_total.min()), 2),
                             round(float(disc.g_exp_total.max()), 2)],
    }
    # blowout tendency validation: actual mean |margin| by prior-10 blowout bin
    val["blowout10_actual"] = {}
    for lv, g in disc.dropna(subset=["g_game_margin"]).groupby("f_pre_blowout10_bin"):
        if lv != "na" and len(g):
            val["blowout10_actual"][lv] = {
                "n": int(len(g)), "mean_abs_margin": round(float(g.g_game_margin.mean()), 2),
                "share_margin_ge3": round(float((g.g_game_margin >= 3).mean()), 3)}

    rows = []
    for nd in NEW_DIMS:
        for lv in sorted(map(str, disc[nd].dropna().unique())):
            if lv in ("na", "unk", "nan"):
                continue
            add_cell(rows, disc, [nd], [lv], "1way")
    for nd in NEW_DIMS:
        for cd in CTX_DIMS:
            sub_g = disc.groupby([nd, cd], observed=True).size()
            for (v1, v2), cnt in sub_g.items():
                if cnt < 30 or str(v1) in ("na", "unk", "nan") or str(v2) in ("na", "unk", "nan"):
                    continue
                add_cell(rows, disc, [nd, cd], [v1, v2], "2way")
    for d1, d2 in NEW_NEW_PAIRS:
        sub_g = disc.groupby([d1, d2], observed=True).size()
        for (v1, v2), cnt in sub_g.items():
            if cnt < 30 or str(v1) in ("na", "unk", "nan") or str(v2) in ("na", "unk", "nan"):
                continue
            add_cell(rows, disc, [d1, d2], [v1, v2], "2way")
    for triple in TRIPLES:
        sub_g = disc.groupby(list(triple), observed=True).size()
        for vals, cnt in sub_g.items():
            if cnt < 30 or any(str(v) in ("na", "unk", "nan") for v in vals):
                continue
            add_cell(rows, disc, list(triple), list(vals), "3way")

    L = pd.DataFrame(rows)
    valid = L.p_cons.notna()
    L["bh_pass"] = False
    L.loc[valid, "bh_pass"] = C.bh_pass(L.loc[valid, "p_cons"].values, q=0.10)
    L["bonf_pass"] = L.p_cons < (0.05 / max(int(valid.sum()), 1))
    L["fold_stable"] = L["fold_stable"].fillna(False).astype(bool)
    L["candidate_pass"] = (L.bh_pass & L.fold_stable & (L.edge.abs() >= 0.015) &
                           (L.games >= 10) & (L.n >= 40))
    L.to_csv(f"{WORK}/ledger_family1_real_r2.csv", index=False)
    summary = {
        "family": "real_r2new", "n_variants": int(len(L)), "n_valid_p": int(valid.sum()),
        "bh_pass_p_cons": int(L.bh_pass.sum()), "bonf_pass_p_cons": int(L.bonf_pass.sum()),
        "candidate_pass": int(L.candidate_pass.sum()),
        "bonf_alpha": 0.05 / max(int(valid.sum()), 1),
        "n_bh_cluster_only": int(C.bh_pass(L.p2.fillna(np.nan).values, q=0.10).sum()),
        "baseline": C.cluster_stats(disc, "y", "game_key"),
        "validation": val,
        "top_cells": L.sort_values("p_cons").head(20)[
            ["rule", "n", "hit", "price", "edge", "p_cons", "folds_same_sign",
             "fold_stable", "bh_pass"]].to_dict("records"),
    }
    json.dump(summary, open(f"{WORK}/summary_family1_real_r2.json", "w"), indent=1, default=str)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("top_cells", "validation")},
                     indent=1, default=str))
    print("validation:", json.dumps(val, indent=1, default=str)[:1500])
    print("top cells:")
    print(L.sort_values("p_cons").head(15)[
        ["rule", "n", "hit", "price", "edge", "p_cons", "folds_same_sign",
         "fold_stable", "bh_pass"]].to_string())


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""GB200-015 refill2 family 1: real NHL 80-95 ticket legs.

NEW dims vs refill1: strict PREGAME team-strength/blowout proxies (schedule rolling
prior games), extended schedule density (7/14-day), rest-diff magnitude, rest x venue
spots, plus red-team of refill1 rest/role candidates (LOO-date, exclude top date,
strength confounding, adjusted OLS, date concentration).

Discovery only (is_holdout == 0). Holdout not read here.
"""
import json
import numpy as np
import pandas as pd
import sched2 as S
import common2 as C

WORK = C.WORK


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
    subj_fields = ["rest", "b2b", "three4", "four6", "g7", "g14", "opp_rest", "opp_b2b",
                   "opp_three4", "opp_four6", "opp_g7", "opp_g14", "rest_diff",
                   "roadtrip", "pre_win10", "pre_gd10", "pre_win5", "pre_gd5",
                   "pre_win_st", "pre_gd_st", "pre_last_win", "opp_pre_win10", "opp_pre_gd10",
                   "gd_gap", "win_gap"]
    game_fields = ["any_b2b", "both_b2b", "any_three4", "any_four6", "any_g7_3",
                   "min_rest", "max_rest", "rest_sum", "game_margin",
                   "home_margin", "away_margin", "home_win10", "away_win10",
                   "home_gd10", "away_gd10", "win_gap", "gd_gap", "abs_win_gap",
                   "abs_gd_gap", "exp_total"]
    for f in subj_fields:
        d["s_" + f] = np.nan
    for f in game_fields:
        d["g_" + f] = np.nan
    d["subj_margin"] = np.nan
    d["home_team"] = None
    d["away_team"] = None
    for i, r in d.iterrows():
        if isinstance(r.sdate, str) and r.st is not None:
            rec = tg_map.get((r.sdate, r.st))
            if rec is not None:
                for f in subj_fields:
                    d.at[i, "s_" + f] = rec.get(f, np.nan)
        if isinstance(r.gkey, str):
            rec = gm.get(r.gkey)
            if rec is not None:
                for f in game_fields:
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
                         labels=["after_start", "0-1h", "1-3h", "3-8h", "8-24h", "24h+"]).astype(str).fillna("unk")
    b.loc[d["live"].fillna(False).astype(bool), "lead_h"] = "after_start"
    b["home_away"] = d["home_away"].fillna("unk").astype(str)
    b["b2b"] = d["b2b"].map({True: "b2b", False: "no_b2b"}).fillna("unk")
    b["opp_b2b"] = d["opp_b2b"].map({True: "opp_b2b", False: "opp_rested"}).fillna("unk")
    b["rest_prior"] = d["rest_days"].map(
        lambda v: "unk" if pd.isna(v) else ("b2b" if v <= 1 else ("2d" if v == 2 else "3d+")))

    has_subj = d["subject_team"].notna()

    # ---- extended schedule NEW ----
    b["rest3_own"] = np.where(~has_subj, "na",
                              np.where(pd.isna(d["s_rest"]), "na",
                                       np.where(d["s_rest"] >= 3, "rest3+", "rest<3")))
    b["tired2"] = np.where(~has_subj, "na",
                           np.where(pd.isna(d["s_rest_diff"]), "na",
                                    np.where(d["s_rest_diff"] <= -2, "tired2+", "not_tired2")))
    b["rested3"] = np.where(~has_subj, "na",
                            np.where(pd.isna(d["s_rest_diff"]), "na",
                                     np.where(d["s_rest_diff"] >= 3, "rested3+", "lt3")))
    b["density7"] = np.where(~has_subj, "na",
                             np.where(pd.isna(d["s_g7"]), "na",
                                      np.where(d["s_g7"] >= 3, "g7_3+", "g7_lt3")))
    b["density14"] = np.where(~has_subj, "na",
                              np.where(pd.isna(d["s_g14"]), "na",
                                       np.where(d["s_g14"] >= 6, "g14_6+", "g14_lt6")))
    # venue / rest spots
    away = d["home_away"].astype(str).values == "away"
    b2bv = d["s_b2b"].fillna(0).astype(float).values == 1
    t4v = d["s_three4"].fillna(0).astype(float).values == 1
    f6v = d["s_four6"].fillna(0).astype(float).values == 1
    b["road_b2b"] = np.where(~has_subj, "na", np.where(b2bv & away, "yes", "no"))
    b["road_three4"] = np.where(~has_subj, "na", np.where(t4v & away, "yes", "no"))
    b["home_four6"] = np.where(~has_subj, "na",
                               np.where(f6v & (d["home_away"].astype(str).values == "home"), "yes", "no"))
    rested = d["s_rest"].fillna(0).astype(float).values >= 3
    ob2b = d["s_opp_b2b"].fillna(0).astype(float).values == 1
    b["rested_vs_b2b"] = np.where(~has_subj, "na", np.where(rested & ob2b, "yes", "no"))
    b["b2b_vs_rested"] = np.where(~has_subj, "na", np.where(b2bv & ~ob2b, "yes", "no"))
    b["both_three4"] = np.where(~has_subj, "na",
                                np.where(t4v & (d["s_opp_three4"].fillna(0).astype(float).values == 1),
                                         "yes", "no"))

    # ---- NEW strict pregame strength / blowout proxies ----
    gd_gap = d["s_gd_gap"]
    win_gap = d["s_win_gap"]
    b["gd_gap_bin"] = np.where(pd.isna(gd_gap), "na",
                               pd.cut(gd_gap, [-1e3, -0.8, -0.2, 0.2, 0.8, 1e3],
                                      labels=["heavy_dog", "dog", "even", "fav", "heavy_fav"]).astype(str))
    b["win_gap_bin"] = np.where(pd.isna(win_gap), "na",
                                pd.cut(win_gap, [-1e3, -0.25, -0.1, 0.1, 0.25, 1e3],
                                       labels=["dog2", "dog1", "even", "fav1", "fav2"]).astype(str))
    b["heavy_fav"] = np.where(pd.isna(gd_gap), "na", np.where(gd_gap >= 0.8, "yes", "no"))
    b["heavy_dog"] = np.where(pd.isna(gd_gap), "na", np.where(gd_gap <= -0.8, "yes", "no"))
    b["blowout_prone"] = np.where(pd.isna(gd_gap), "na",
                                  np.where(gd_gap.abs() >= 0.8, "yes", "no"))
    b["close_game"] = np.where(pd.isna(gd_gap), "na",
                               np.where(gd_gap.abs() <= 0.25, "yes", "no"))
    form = d["s_pre_win5"] - d["s_pre_win10"]
    b["hot_form"] = np.where(pd.isna(form), "na",
                             pd.cut(form, [-1e3, -0.25, 0.25, 1e3],
                                    labels=["cold", "steady", "hot"]).astype(str))
    b["subj_win10_bin"] = np.where(pd.isna(d["s_pre_win10"]), "na",
                                   pd.cut(d["s_pre_win10"], [-0.01, 0.35, 0.65, 1.01],
                                          labels=["lo", "mid", "hi"]).astype(str))
    b["last_result"] = np.where(pd.isna(d["s_pre_last_win"]), "na",
                                np.where(d["s_pre_last_win"] == 1, "W", "L"))
    # game-level strength (all rows incl. totals)
    b["game_blowout_prone"] = np.where(pd.isna(d["g_abs_gd_gap"]), "na",
                                       np.where(d["g_abs_gd_gap"] >= 0.8, "yes", "no"))
    b["game_close"] = np.where(pd.isna(d["g_abs_win_gap"]), "na",
                               np.where(d["g_abs_win_gap"] <= 0.15, "yes", "no"))
    b["game_abs_gd_gap_bin"] = np.where(pd.isna(d["g_abs_gd_gap"]), "na",
                                        pd.cut(d["g_abs_gd_gap"], [-0.01, 0.35, 0.8, 1e3],
                                               labels=["low", "mid", "high"]).astype(str))
    b.columns = ["f_" + c for c in b.columns]
    return b


def head_ok(d):
    return np.ones(len(d), dtype=bool)


NEW_DIMS = ["f_rest3_own", "f_tired2", "f_rested3", "f_density7", "f_density14",
            "f_road_b2b", "f_road_three4", "f_home_four6", "f_rested_vs_b2b",
            "f_b2b_vs_rested", "f_both_three4", "f_gd_gap_bin", "f_win_gap_bin",
            "f_heavy_fav", "f_heavy_dog", "f_blowout_prone", "f_close_game",
            "f_hot_form", "f_subj_win10_bin", "f_last_result",
            "f_game_blowout_prone", "f_game_close", "f_game_abs_gd_gap_bin"]
CTX_DIMS = ["f_market", "f_side", "f_band5", "f_live", "f_home_away",
            "f_b2b", "f_opp_b2b", "f_rest_prior"]
NEW_NEW_PAIRS = [
    ("f_heavy_fav", "f_market"), ("f_heavy_dog", "f_market"),
    ("f_blowout_prone", "f_market"), ("f_close_game", "f_market"),
    ("f_gd_gap_bin", "f_market"), ("f_win_gap_bin", "f_market"),
    ("f_heavy_fav", "f_band5"), ("f_heavy_dog", "f_band5"),
    ("f_heavy_fav", "f_three4_game") if False else ("f_heavy_fav", "f_b2b"),
    ("f_heavy_dog", "f_b2b"), ("f_blowout_prone", "f_rest3_own"),
    ("f_blowout_prone", "f_density7"), ("f_close_game", "f_density7"),
    ("f_gd_gap_bin", "f_side"), ("f_hot_form", "f_three4_own"),
    ("f_hot_form", "f_rest_prior"), ("f_last_result", "f_b2b"),
    ("f_last_result", "f_rest_prior"), ("f_density7", "f_density14"),
    ("f_rested_vs_b2b", "f_market"), ("f_tired2", "f_road_three4"),
    ("f_game_blowout_prone", "f_market"), ("f_game_close", "f_market"),
    ("f_game_blowout_prone", "f_band5"), ("f_game_close", "f_side"),
    ("f_heavy_fav", "f_density7"), ("f_heavy_dog", "f_density7"),
]
# add prior schedule dims needed as context
PRIOR_SCHED = ["f_three4_own", "f_four6_own", "f_three4_game", "f_any_b2b_game"]
# We build them too for strength x prior-rest interactions
CTX_DIMS = CTX_DIMS + PRIOR_SCHED
TRIPLES = [
    ("f_market", "f_heavy_fav", "f_band5"), ("f_market", "f_heavy_fav", "f_b2b"),
    ("f_market", "f_blowout_prone", "f_band5"), ("f_market", "f_close_game", "f_band5"),
    ("f_market", "f_gd_gap_bin", "f_band5"), ("f_heavy_fav", "f_three4_own", "f_market"),
    ("f_heavy_fav", "f_rest_prior", "f_market"), ("f_hot_form", "f_market", "f_band5"),
    ("f_density7", "f_market", "f_band5"), ("f_density14", "f_market", "f_band5"),
    ("f_tired2", "f_market", "f_band5"), ("f_rested_vs_b2b", "f_market", "f_band5"),
    ("f_road_b2b", "f_market", "f_band5"), ("f_road_three4", "f_market", "f_band5"),
    ("f_heavy_dog", "f_three4_own", "f_market"), ("f_subj_win10_bin", "f_market", "f_side"),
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
    out.append({"family": "real_new2", "depth": depth, "rule": rule,
                "dims": "|".join(f[2:] for f in feat_names), **st, **fi,
                "p_date": C.date_p(g, "placed_date"),
                "direction": "keep" if st["edge"] > 0 else "avoid"})


def rt_block(g, name):
    if len(g) == 0:
        return {"n": 0}
    st = C.cluster_stats(g, "y", "game_key")
    st["p_date"] = round(C.date_p(g, "placed_date"), 4) if len(g) and g.placed_date.nunique() > 1 else None
    st["fold_stable"] = bool(C.fold_info(g)["fold_stable"])
    vc = g.placed_date.value_counts()
    st["date_conc"] = {"n_dates": int(g.placed_date.nunique()),
                       "max_date": str(vc.index[0]) if len(vc) else None,
                       "max_date_share": round(float(vc.iloc[0] / len(g)), 3) if len(vc) else None}
    # leave-one-date-out edges and p (cluster by game after removal, one-sided sign kept)
    loo_edges, loo_ps = [], []
    for dt in sorted(g.placed_date.unique()):
        gg = g[g.placed_date != dt]
        if len(gg) >= 15 and gg.game_key.nunique() >= 4:
            s2 = C.cluster_stats(gg, "y", "game_key")
            loo_edges.append(round(s2["edge"], 4))
            if s2["p_cons"] == s2["p_cons"]:
                loo_ps.append(s2["p_cons"])
    st["loo_date_edge_minmax"] = [min(loo_edges), max(loo_edges)] if loo_edges else None
    st["loo_date_p_max"] = round(max(loo_ps), 4) if loo_ps else None
    st["loo_date_p_min"] = round(min(loo_ps), 4) if loo_ps else None
    ex = g[g.placed_date != "2026-11-28"]
    st["excl_1128"] = {k: C.cluster_stats(ex, "y", "game_key").get(k) for k in
                       ("n", "hit", "price", "edge", "p_cons", "games")} if len(ex) else {"n": 0}
    # strength profile of the cell
    if "s_gd_gap" in g and g["s_gd_gap"].notna().any():
        st["mean_gd_gap"] = round(float(g["s_gd_gap"].mean()), 3)
        st["mean_pre_win10"] = round(float(g["s_pre_win10"].mean()), 3)
    st["mean_price"] = round(float(g["price"].mean()), 4)
    st["market_mix_top"] = g["f_market"].value_counts().head(3).to_dict()
    return st


def main():
    d = enrich_real().reset_index(drop=True)
    F = make_feats(d)
    # add prior schedule dims into F for context/pairs
    has_subj = d["subject_team"].notna()
    F["f_three4_own"] = np.where(~has_subj, "na",
                                 np.where(pd.isna(d["s_three4"]), "na",
                                          np.where(d["s_three4"] == 1, "yes", "no")))
    F["f_four6_own"] = np.where(~has_subj, "na",
                                np.where(pd.isna(d["s_four6"]), "na",
                                         np.where(d["s_four6"] == 1, "yes", "no")))
    F["f_three4_game"] = np.where(pd.isna(d["g_any_three4"]), "unk",
                                  np.where(d["g_any_three4"] == 1, "yes", "no"))
    F["f_any_b2b_game"] = np.where(pd.isna(d["g_any_b2b"]), "unk",
                                   np.where(d["g_any_b2b"] == 1, "yes", "no"))
    B = pd.concat([d, F], axis=1)

    sub = B[B.subject_team.notna() & B.rest_days.notna()]
    val = {
        "n_subject_rest_checked": int(len(sub)),
        "rest_days_match_rate": float((sub["s_rest"] == sub["rest_days"]).mean()),
        "b2b_match_rate": float((sub["s_b2b"].astype(float) == sub["b2b"].astype(float)).mean()),
        "three4_own_n": int(B["f_three4_own"].isin(["yes", "no"]).sum()),
        "pregame_strength_nonnull_subject": int(B["s_pre_win10"].notna().sum()),
        "game_strength_nonnull_all": int(B["g_abs_gd_gap"].notna().sum()),
    }
    # blowout-proxy validation (actual game margin by pregame abs gd gap)
    val["blowout_proxy_actual_margin"] = {
        lv: {"n": int(len(g)), "mean_abs_margin": round(float(g["g_game_margin"].mean()), 2),
             "share_margin_ge3": round(float((g["g_game_margin"] >= 3).mean()), 3)}
        for lv, g in B.dropna(subset=["f_game_abs_gd_gap_bin", "g_game_margin"]).groupby("f_game_abs_gd_gap_bin")
        if lv != "na"
    }

    disc = B[B.is_holdout == 0].copy().reset_index(drop=True)
    dates = sorted(disc["placed_date"].unique())
    c1, c2 = dates[len(dates) // 3], dates[(2 * len(dates)) // 3]
    disc["fold"] = np.where(disc.placed_date < c1, "F1",
                            np.where(disc.placed_date < c2, "F2", "F3"))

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
    L.to_csv(f"{WORK}/ledger_family1_real.csv", index=False)
    L.to_json(f"{WORK}/ledger_family1_real.jsonl", orient="records", lines=True)

    # ---------------- red-team of refill1 candidates ----------------
    rt = {}
    rt["baseline_discovery"] = C.cluster_stats(disc, "y", "game_key")
    rt["baseline_p_date"] = round(C.date_p(disc), 4)
    rt["validation"] = val

    checks = {
        "prior_three4_own_yes": disc.f_three4_own == "yes",
        "prior_three4_game_yes": disc.f_three4_game == "yes",
        "prior_any_b2b_game_yes": disc.f_any_b2b_game == "yes",
        "prior_opp_b2b_yes": disc.f_opp_b2b == "opp_b2b",
        "prior_b2b_yes": disc.f_b2b == "b2b",
        "prior_four6_own_yes_b2b": (disc.f_four6_own == "yes") & (disc.f_b2b == "b2b"),
        "prior_opp_three4_yes": disc.f_three4_own.notna() & (disc.s_opp_three4.fillna(-1) == 1),
        "prior_band86_89_opp_b2b": (disc.f_band5 == "86-89") & (disc.f_opp_b2b == "opp_b2b"),
        "prior_three4_own_yes_sideno": (disc.f_three4_own == "yes") & (disc.f_side == "no"),
        "new_heavy_fav": disc.f_heavy_fav == "yes",
        "new_heavy_dog": disc.f_heavy_dog == "yes",
        "new_blowout_prone": disc.f_blowout_prone == "yes",
        "new_close_game": disc.f_close_game == "yes",
        "new_density7_3plus": disc.f_density7 == "g7_3+",
        "new_density14_6plus": disc.f_density14 == "g14_6+",
        "new_tired2": disc.f_tired2 == "tired2+",
        "new_rested3": disc.f_rested3 == "rested3+",
    }
    for name, mask in checks.items():
        rt[name] = rt_block(disc[mask], name)

    # strength confounding: rest profile by group + hit within strength strata
    conf = {}
    for flag, mask in [("three4_own_yes", disc.f_three4_own == "yes"),
                       ("any_b2b_game_yes", disc.f_any_b2b_game == "yes"),
                       ("opp_b2b_yes", disc.f_opp_b2b == "opp_b2b")]:
        g1, g0 = disc[mask], disc[~mask]
        conf[f"{flag}_vs_rest_profile"] = {
            "yes_n": int(len(g1)),
            "yes_mean_pre_win10": round(float(g1.s_pre_win10.mean()), 3) if g1.s_pre_win10.notna().any() else None,
            "no_mean_pre_win10": round(float(g0.s_pre_win10.mean()), 3) if g0.s_pre_win10.notna().any() else None,
            "yes_mean_gd_gap": round(float(g1.s_gd_gap.mean()), 3) if g1.s_gd_gap.notna().any() else None,
            "no_mean_gd_gap": round(float(g0.s_gd_gap.mean()), 3) if g0.s_gd_gap.notna().any() else None,
            "yes_mean_price": round(float(g1.price.mean()), 4),
            "no_mean_price": round(float(g0.price.mean()), 4),
            "yes_edge": round(float(g1.y.mean()), 4),
            "no_edge": round(float(g0.y.mean()), 4),
        }
        # within strength strata
        strata = {}
        for lv in ["heavy_dog", "dog", "even", "fav", "heavy_fav"]:
            ss = disc[disc.f_gd_gap_bin == lv]
            if len(ss) == 0:
                continue
            a = ss[mask.reindex(ss.index).fillna(False)]
            b = ss[~mask.reindex(ss.index).fillna(False)]
            strata[lv] = {
                "yes": {"n": int(len(a)), "edge": round(float(a.y.mean()), 4) if len(a) else None},
                "no": {"n": int(len(b)), "edge": round(float(b.y.mean()), 4) if len(b) else None},
            }
        conf[f"{flag}_within_strength"] = strata

    # adjusted OLS: y ~ price + flag + gd_gap + away + market dummies (subject rows only)
    sd = disc[disc.s_gd_gap.notna()].copy().reset_index(drop=True)
    sd["price_c"] = sd["price"]
    sd["away_i"] = (sd["home_away"] == "away").astype(float)
    for m in ["prop_goal", "total", "spread", "alt_spread", "team_total", "moneyline", "prop_ast"]:
        sd[f"m_{m}"] = (sd["f_market"] == m).astype(float)
    adj = {}
    for flag, fcol in [("three4_own", (sd.f_three4_own == "yes").astype(float)),
                       ("any_b2b_game", (sd.f_any_b2b_game == "yes").astype(float)),
                       ("opp_b2b", (sd.f_opp_b2b == "opp_b2b").astype(float)),
                       ("three4_game", (sd.f_three4_game == "yes").astype(float))]:
        sd["_flag"] = fcol
        xs = ["price_c", "_flag", "s_gd_gap", "away_i", "m_prop_goal", "m_total",
              "m_spread", "m_alt_spread", "m_team_total", "m_moneyline", "m_prop_ast"]
        adj[flag] = S.ols_cluster(sd, "y", xs, cluster="game_key")
    conf["adjusted_ols"] = adj

    # date-level profile: edge vs rest share
    dprof = []
    for dt, g in disc.groupby("placed_date"):
        dprof.append({
            "date": dt, "n": int(len(g)), "games": int(g.game_key.nunique()),
            "edge": round(float(g.y.mean()), 4),
            "three4_share": round(float((g.f_three4_own == "yes").mean()), 3),
            "b2b_share": round(float((g.f_b2b == "b2b").mean()), 3),
            "any_b2b_share": round(float((g.f_any_b2b_game == "yes").mean()), 3),
            "prop_share": round(float(g.f_market.str.startswith("prop").mean()), 3),
        })
    rt["date_profile"] = sorted(dprof, key=lambda x: x["date"])
    rt["confounding"] = conf

    # new-dim top cells
    Ls = L.sort_values("p_cons").head(20)
    rt["top_new_cells"] = Ls[["rule", "n", "hit", "price", "edge", "p_cons", "folds_same_sign",
                              "folds_valid", "fold_stable", "bh_pass"]].to_dict("records")

    summary = {
        "family": "real_new2",
        "n_variants": int(len(L)),
        "n_valid_p": int(valid.sum()),
        "bh_pass_p_cons": int(L.bh_pass.sum()),
        "bonf_pass_p_cons": int(L.bonf_pass.sum()),
        "candidate_pass": int(L.candidate_pass.sum()),
        "bonf_alpha": 0.05 / max(int(valid.sum()), 1),
        "n_bh_cluster_only": int(C.bh_pass(L.p2.fillna(1).values, q=0.10).sum()),
        "disc_n": int(len(disc)),
        "disc_games": int(disc.game_key.nunique()),
        "disc_dates": int(disc.placed_date.nunique()),
        "validation": val,
    }
    with open(f"{WORK}/ledger_family1_real.summary.json", "w") as f:
        json.dump(summary, f, indent=2, default=str)
    with open(f"{WORK}/redteam_family1_real.json", "w") as f:
        json.dump(rt, f, indent=2, default=str)
    print(json.dumps(summary, indent=2, default=str)[:2500])
    print("top cells:")
    print(Ls[["rule", "n", "hit", "price", "edge", "p_cons", "folds_same_sign", "fold_stable", "bh_pass"]].to_string(index=False))


if __name__ == "__main__":
    main()

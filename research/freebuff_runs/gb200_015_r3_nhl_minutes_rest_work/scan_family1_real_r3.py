#!/usr/bin/env python3
"""GB200-015 R3 family 1: real NHL 80-95 ticket legs, NEW dimensions only.

NEW vs R1/R2 (checked against the prior rule ledger = 10,025 rules):
  schedule look-ahead (next_b2b, next_g4, homestand, roadtrip_end, three4_pos),
  league slate_size, weekend, blowout-model p_blowout_bin (pregame-trained),
  pregame model-vs-price edge (model_edge_bin, cal vs model gap).
Discovery only (is_holdout == 0). Holdout is NOT read here.
"""
import json
import numpy as np
import pandas as pd
import sched_r3 as S
import common_r3 as C

WORK = C.WORK

SUBJ_FIELDS = ["rest", "b2b", "three4", "four6", "g7", "opp_b2b", "opp_three4",
               "next_b2b", "next_g4", "next_g6", "homestand", "roadtrip_end", "three4_pos",
               "pre_win10", "pre_gd10", "pre_win_st", "pre_gd_st",
               "pre_blowout10", "pre_close10", "gd_gap", "win_gap",
               "gd_st_gap", "win_st_gap", "gno", "slate_size", "weekend"]
GAME_FIELDS = ["any_b2b", "any_three4", "any_four6", "any_next_b2b",
               "min_rest", "max_rest", "rest_sum", "game_margin",
               "abs_gd_gap", "abs_win_gap", "exp_total", "tz_shift",
               "game_blowout10", "p_blowout", "slate_size", "weekend"]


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
    bmap = S.load_blowout_map()
    tg, tg_map, gm = S.load_schedule_full(season_tag="2027", blowout_map=bmap or {})
    for f in SUBJ_FIELDS:
        d["s_" + f] = np.nan
    d["s_three4_pos"] = d["s_three4_pos"].astype(object)
    for f in GAME_FIELDS:
        d["g_" + f] = np.nan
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
    return d


def make_feats(d):
    b = pd.DataFrame(index=d.index)
    b["market"] = d["mtype2"].fillna(d["mtype"]).astype(str)
    b["side"] = d["side"].astype(str)
    b["band5"] = pd.cut(d["price"], [0.80, 0.83, 0.86, 0.89, 0.92, 0.95], right=False,
                        labels=["80-83", "83-86", "86-89", "89-92", "92-95"]).astype(str)
    b["live"] = d["live"].map({True: "live", False: "pregame"}).fillna("unk")
    b["home_away"] = d["home_away"].fillna("unk").astype(str)
    b["b2b"] = d["b2b"].map({True: "b2b", False: "no_b2b"}).fillna("unk")
    b["rest_prior"] = d["rest_days"].map(
        lambda v: "unk" if pd.isna(v) else ("b2b" if v <= 1 else ("2d" if v == 2 else "3d+")))
    has_subj = d["subject_team"].notna()
    b["three4_own"] = np.where(~has_subj | d["s_three4"].isna(), "na",
                               np.where(d["s_three4"].fillna(0).astype(float) == 1, "yes", "no"))
    b["three4_game"] = np.where(d["g_any_three4"].isna(), "na",
                                np.where(d["g_any_three4"].fillna(0).astype(float) == 1, "yes", "no"))
    b["any_b2b_game"] = np.where(d["g_any_b2b"].isna(), "na",
                                 np.where(d["g_any_b2b"].fillna(0).astype(float) == 1, "yes", "no"))
    b["pre_close10_bin"] = np.where(d["s_pre_close10"].isna(), "na",
                                    np.where(d["s_pre_close10"] < 0.35, "low",
                                             np.where(d["s_pre_close10"] < 0.45, "mid", "high")))
    b["pre_blowout10_bin"] = np.where(d["s_pre_blowout10"].isna(), "na",
                                      np.where(d["s_pre_blowout10"] < 0.35, "low",
                                               np.where(d["s_pre_blowout10"] < 0.45, "mid", "high")))

    # ---- NEW R3 dims ----
    nb = d["s_next_b2b"]
    b["next_b2b"] = np.where(~has_subj | nb.isna(), "na", np.where(nb == 1, "yes", "no"))
    ng = d["s_next_g4"]
    b["next_g4"] = np.where(~has_subj | ng.isna(), "na",
                            np.where(ng <= 0, "0", np.where(ng == 1, "1", "2+")))
    hs = d["s_homestand"]
    b["homestand"] = np.where(~has_subj | pd.isna(hs), "na",
                              np.where(hs <= 1, "1", np.where(hs == 2, "2", "3+")))
    b["roadtrip_end"] = np.where(~has_subj | pd.isna(d["s_roadtrip_end"]), "na",
                                 np.where(d["s_roadtrip_end"] == 1, "yes", "no"))
    tp = d["s_three4_pos"]
    b["three4_pos"] = np.where(~has_subj | tp.isna(), "na", tp.astype(str))
    sl = d["g_slate_size"]
    b["slate_size"] = np.where(pd.isna(sl), "na",
                               np.where(sl <= 5, "small<=5", np.where(sl <= 8, "mid6-8", "big9+")))
    wk = d["g_weekend"]
    b["weekend"] = np.where(pd.isna(wk), "na", np.where(wk == 1, "weekend", "weekday"))
    pb = d["g_p_blowout"]
    if pb.notna().sum() > 50:
        q1, q2 = 0.4005, 0.4266
        b["p_blowout_bin"] = np.where(pb.isna(), "na",
                                      np.where(pb < q1, "low",
                                               np.where(pb < q2, "mid", "high")))
    else:
        b["p_blowout_bin"] = "na"
    b["any_next_b2b_game"] = np.where(d["g_any_next_b2b"].isna(), "na",
                                      np.where(d["g_any_next_b2b"].fillna(0).astype(float) == 1,
                                               "yes", "no"))
    # pregame model-vs-price edge (new in this lane)
    gap = d["gap"]
    b["model_edge_bin"] = np.where(gap.isna(), "na",
                                   np.where(gap < -0.02, "neg<-2c",
                                            np.where(gap < 0.0, "neg0-2c",
                                                     np.where(gap < 0.02, "pos0-2c", "pos2c+"))))
    cm = d["cal_p"] - d["model_p"]
    b["cal_model_gap_bin"] = np.where(cm.isna(), "na",
                                      np.where(cm < -0.005, "cal<mod",
                                               np.where(cm <= 0.005, "same", "cal>mod")))
    return b.add_prefix("f_")


NEW_DIMS = ["f_next_b2b", "f_next_g4", "f_homestand", "f_roadtrip_end",
            "f_three4_pos", "f_slate_size", "f_weekend", "f_p_blowout_bin",
            "f_any_next_b2b_game", "f_model_edge_bin", "f_cal_model_gap_bin"]
CTX_DIMS = ["f_market", "f_side", "f_band5", "f_live", "f_home_away",
            "f_b2b", "f_rest_prior", "f_three4_own", "f_three4_game",
            "f_any_b2b_game", "f_pre_close10_bin"]
NEW_NEW = [("f_next_b2b", "f_market"), ("f_next_b2b", "f_band5"),
           ("f_next_b2b", "f_three4_own"), ("f_next_b2b", "f_home_away"),
           ("f_homestand", "f_market"), ("f_homestand", "f_band5"),
           ("f_three4_pos", "f_market"), ("f_three4_pos", "f_band5"),
           ("f_three4_pos", "f_three4_own"),
           ("f_slate_size", "f_market"), ("f_slate_size", "f_side"),
           ("f_weekend", "f_market"), ("f_weekend", "f_band5"),
           ("f_p_blowout_bin", "f_market"), ("f_p_blowout_bin", "f_side"),
           ("f_p_blowout_bin", "f_band5"),
           ("f_model_edge_bin", "f_market"), ("f_model_edge_bin", "f_band5"),
           ("f_model_edge_bin", "f_b2b"), ("f_model_edge_bin", "f_three4_own"),
           ("f_cal_model_gap_bin", "f_market"), ("f_cal_model_gap_bin", "f_band5")]
TRIPLES = [("f_market", "f_next_b2b", "f_band5"),
           ("f_market", "f_three4_pos", "f_band5"),
           ("f_market", "f_model_edge_bin", "f_band5"),
           ("f_market", "f_p_blowout_bin", "f_band5"),
           ("f_market", "f_slate_size", "f_band5"),
           ("f_market", "f_weekend", "f_band5")]

PRIOR = C.load_prior_rules()
SEEN = set()


def add_cell(out, d, feat_names, vals, depth):
    m = np.ones(len(d), dtype=bool)
    for fn, v in zip(feat_names, vals):
        m &= (d[fn].astype(str).values == str(v))
    g = d[m]
    if len(g) < 30 or g["game_key"].nunique() < 5:
        return
    rule = " AND ".join(f"{fn[2:]}={v}" for fn, v in zip(feat_names, vals))
    if rule in SEEN or rule in PRIOR:
        return
    SEEN.add(rule)
    st = C.cluster_stats(g, "y", "game_key")
    fi = C.fold_info(g)
    out.append({"family": "real_r3new", "depth": depth, "rule": rule,
                "dims": "|".join(f[2:] for f in feat_names), **st, **fi,
                "p_date": round(C.date_p(g, "placed_date"), 4) if g.placed_date.nunique() > 1 else np.nan,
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
    val = {
        "n": int(len(disc)), "games": int(disc.game_key.nunique()),
        "dates": int(disc.placed_date.nunique()),
        "date_range": [str(disc.placed_date.min()), str(disc.placed_date.max())],
        "subject_mapped": int(disc.s_next_b2b.notna().sum()),
        "p_blowout_nonnull": int(disc.g_p_blowout.notna().sum()),
        "model_edge_nonnull": int(disc.gap.notna().sum()),
        "dim_nonnull": {x[2:]: int((disc[x].astype(str) != "na").sum()) for x in NEW_DIMS},
    }
    rows = []
    for nd in NEW_DIMS:
        for lv in sorted(map(str, disc[nd].dropna().unique())):
            if lv in ("na", "unk", "nan"):
                continue
            add_cell(rows, disc, [nd], [lv], "1way")
    for nd in NEW_DIMS:
        for cd in CTX_DIMS:
            sub = disc.groupby([nd, cd], observed=True).size()
            for (v1, v2), cnt in sub.items():
                if cnt < 30 or str(v1) in ("na", "unk", "nan") or str(v2) in ("na", "unk", "nan"):
                    continue
                add_cell(rows, disc, [nd, cd], [v1, v2], "2way")
    for d1, d2 in NEW_NEW:
        sub = disc.groupby([d1, d2], observed=True).size()
        for (v1, v2), cnt in sub.items():
            if cnt < 30 or str(v1) in ("na", "unk", "nan") or str(v2) in ("na", "unk", "nan"):
                continue
            add_cell(rows, disc, [d1, d2], [v1, v2], "2way")
    for triple in TRIPLES:
        sub = disc.groupby(list(triple), observed=True).size()
        for vals, cnt in sub.items():
            if cnt < 30 or any(str(v) in ("na", "unk", "nan") for v in vals):
                continue
            add_cell(rows, disc, list(triple), list(vals), "3way")

    L = pd.DataFrame(rows)
    valid = L.p_cons.notna() if len(L) else pd.Series(dtype=bool)
    if len(L):
        L["bh_pass"] = False
        L.loc[valid, "bh_pass"] = C.bh_pass(L.loc[valid, "p_cons"].values, q=0.10)
        L["bonf_pass"] = L.p_cons < (0.05 / max(int(valid.sum()), 1))
        L["fold_stable"] = L["fold_stable"].fillna(False).astype(bool)
        L["candidate_pass"] = (L.bh_pass & L.fold_stable & (L.edge.abs() >= 0.015) &
                               (L.games >= 10) & (L.n >= 40))
        L.to_csv(f"{WORK}/ledger_family1_real_r3.csv", index=False)
        print(L.sort_values("p_cons").head(15)[
            ["rule", "n", "hit", "price", "edge", "p_cons", "fold_stable", "bh_pass"]].to_string())
    summary = {
        "family": "real_r3new", "n_variants": int(len(L)), "n_valid_p": int(valid.sum()),
        "bh_pass_p_cons": int(L.bh_pass.sum()) if len(L) else 0,
        "bonf_pass_p_cons": int(L.bonf_pass.sum()) if len(L) else 0,
        "candidate_pass": int(L.candidate_pass.sum()) if len(L) else 0,
        "bonf_alpha": 0.05 / max(int(valid.sum()), 1),
        "baseline": C.cluster_stats(disc, "y", "game_key"),
        "validation": val,
    }
    json.dump(summary, open(f"{WORK}/summary_family1_real_r3.json", "w"), indent=1, default=str)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("validation",)}, indent=1, default=str))
    print("validation:", json.dumps(val, default=str)[:900])


if __name__ == "__main__":
    main()

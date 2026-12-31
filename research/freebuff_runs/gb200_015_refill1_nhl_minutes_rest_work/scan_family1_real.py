#!/usr/bin/env python3
"""GB200-015 refill1 family 1: real NHL 80-95 ticket legs, NEW schedule/rest dims.

Discovery only (is_holdout == 0). Holdout is NOT read here.
Writes ledger_family1_real.csv/.jsonl and summary_family1_real.json in work dir.
"""
import itertools, json
from pathlib import Path
import numpy as np
import pandas as pd

import common_nhl as C

WORK = C.WORK


def enrich_real():
    d = pd.read_parquet(f"{C.INPUTS}/real_distinct_legs.parquet")
    d = d[(d.sport.astype(str).str.lower() == "nhl") &
          (d.price >= C.BAND_LO) & (d.price < C.BAND_HI)].copy().reset_index(drop=True)
    d["mp"] = d["cal_p"].fillna(d["model_p"])
    d["gap"] = d["mp"] - d["price"]
    d["eq_fallback"] = d["cal_p"].notna() & ((d["cal_p"] - d["price"]).abs() < 1e-9)
    d["y"] = d["hit"].astype(float) - d["price"].astype(float)
    d["gkey"] = d["game_key"].map(C.gkey_of)
    d["sdate"] = d["gkey"].str[:10]
    d["st"] = d["subject_team"].map(C.canon_team)
    tg, tg_map, gm = C.load_schedule()
    # team-level rest features for subject rows
    for f in ["rest", "b2b", "three4", "four6", "g7", "opp_b2b", "opp_three4"]:
        d[f"s_{f}"] = np.nan
    for i, r in d.iterrows():
        if r.st is not None and isinstance(r.sdate, str):
            rec = tg_map.get((r.sdate, r.st))
            if rec is not None:
                for f in ["rest", "b2b", "three4", "four6", "g7", "opp_b2b", "opp_three4"]:
                    d.at[i, f"s_{f}"] = rec.get(f, np.nan)
    # game-level rest features for all rows
    for f in ["any_b2b", "both_b2b", "any_three4", "any_four6", "min_rest", "max_rest",
              "rest_sum", "game_margin", "home_margin", "away_margin"]:
        d[f"g_{f}"] = np.nan
    for i, r in d.iterrows():
        if isinstance(r.gkey, str):
            rec = gm.get(r.gkey)
            if rec is not None:
                for f in ["any_b2b", "both_b2b", "any_three4", "any_four6", "min_rest",
                          "max_rest", "rest_sum", "game_margin", "home_margin", "away_margin"]:
                    d.at[i, f"g_{f}"] = rec.get(f, np.nan)
    d["s_rest_diff"] = d["s_rest"] - d["s_opp_rest"] if "s_opp_rest" in d else np.nan
    # explicit subject/opponent rest diff
    d["s_rest_diff"] = np.nan
    for i, r in d.iterrows():
        if isinstance(r.sdate, str) and r.st is not None:
            rec = tg_map.get((r.sdate, r.st))
            if rec is not None:
                d.at[i, "s_rest_diff"] = rec.get("rest_diff", np.nan)
                d.at[i, "s_roadtrip"] = rec.get("roadtrip", np.nan)
    d["s_roadtrip"] = d.get("s_roadtrip", np.nan)
    # team margin for subject rows
    d["subj_margin"] = np.nan
    for i, r in d.iterrows():
        if not isinstance(r.gkey, str):
            continue
        rec = gm.get(r.gkey)
        if rec is None:
            continue
        if r.st == rec["home"]:
            d.at[i, "subj_margin"] = rec["home_margin"]
        elif r.st == rec["away"]:
            d.at[i, "subj_margin"] = rec["away_margin"]
    return d


def make_feats(d):
    b = pd.DataFrame(index=d.index)
    b["market"] = d["mtype2"].fillna(d["mtype"]).astype(str)
    b["side"] = d["side"].astype(str)
    b["band5"] = pd.cut(d["price"], [0.80, 0.83, 0.86, 0.89, 0.92, 0.95], right=False, labels=["80-83","83-86","86-89","89-92","92-95"]).astype(str)
    b["live"] = d["live"].map({True: "live", False: "pregame"}).fillna("unk")
    b["lead_h"] = pd.cut(d["lead_h"], [-1e9, 0.0, 1, 3, 8, 24, 1e9],
                         labels=["after_start", "0-1h", "1-3h", "3-8h", "8-24h", "24h+"]).astype(str).fillna("unk")
    b.loc[d["live"].fillna(False).astype(bool), "lead_h"] = "after_start"
    b["home_away"] = d["home_away"].fillna("unk").astype(str)
    b["b2b"] = d["b2b"].map({True: "b2b", False: "no_b2b"}).fillna("unk")
    b["opp_b2b"] = d["opp_b2b"].map({True: "opp_b2b", False: "opp_rested"}).fillna("unk")
    b["rest_prior"] = d["rest_days"].map(
        lambda v: "unk" if pd.isna(v) else ("b2b" if v <= 1 else ("2d" if v == 2 else "3d+")))

    # NEW schedule-derived dims
    has_subj = d["subject_team"].notna()
    b["three4_own"] = np.where(~has_subj, "na",
                               np.where(pd.isna(d["s_three4"]), "na",
                                        np.where(d["s_three4"] == 1, "yes", "no")))
    b["four6_own"] = np.where(~has_subj, "na",
                              np.where(pd.isna(d["s_four6"]), "na",
                                       np.where(d["s_four6"] == 1, "yes", "no")))
    b["rest4_own"] = np.where(~has_subj, "na",
                              np.where(pd.isna(d["s_rest"]), "na",
                                       np.where(d["s_rest"] >= 4, "rest4+", "rest<4")))
    b["rest_diff"] = np.where(~has_subj, "na",
                              np.where(pd.isna(d["s_rest_diff"]), "na",
                                       np.where(d["s_rest_diff"] < 0, "tired",
                                                np.where(d["s_rest_diff"] > 0, "rested", "even"))))
    b["roadtrip"] = np.where(~has_subj, "na",
                             np.where(pd.isna(d["s_roadtrip"]), "na",
                                      np.where(d["s_roadtrip"] >= 2, "road2+", "not_road2+")))
    b["opp_three4"] = np.where(~has_subj, "na",
                               np.where(pd.isna(d["s_opp_three4"]), "na",
                                        np.where(d["s_opp_three4"] == 1, "yes", "no")))
    b["rest_adv2"] = np.where(~has_subj, "na",
                              np.where(pd.isna(d["s_rest_diff"]), "na",
                                       np.where(d["s_rest_diff"] >= 2, "yes", "no")))
    b["three4_game"] = np.where(pd.isna(d["g_any_three4"]), "unk",
                                np.where(d["g_any_three4"] == 1, "yes", "no"))
    b["four6_game"] = np.where(pd.isna(d["g_any_four6"]), "unk",
                               np.where(d["g_any_four6"] == 1, "yes", "no"))
    b["any_b2b_game"] = np.where(pd.isna(d["g_any_b2b"]), "unk",
                                 np.where(d["g_any_b2b"] == 1, "yes", "no"))
    b["both_b2b_game"] = np.where(pd.isna(d["g_both_b2b"]), "unk",
                                  np.where(d["g_both_b2b"] == 1, "yes", "no"))
    b["min_rest_game"] = np.where(pd.isna(d["g_min_rest"]), "unk",
                                  np.where(d["g_min_rest"] <= 1, "b2b",
                                           np.where(d["g_min_rest"] == 2, "2d", "3d+")))
    b.columns = ["f_" + c for c in b.columns]
    return b


NEW_DIMS = ["f_three4_own", "f_four6_own", "f_rest4_own", "f_rest_diff", "f_roadtrip",
            "f_opp_three4", "f_rest_adv2", "f_three4_game", "f_four6_game",
            "f_any_b2b_game", "f_both_b2b_game", "f_min_rest_game"]
CTX_DIMS = ["f_market", "f_side", "f_band5", "f_live", "f_lead_h", "f_home_away",
            "f_b2b", "f_opp_b2b", "f_rest_prior"]
NEW_NEW_PAIRS = [
    ("f_three4_own", "f_rest_diff"), ("f_four6_own", "f_rest_diff"),
    ("f_three4_own", "f_opp_three4"), ("f_three4_game", "f_any_b2b_game"),
    ("f_four6_game", "f_any_b2b_game"), ("f_rest4_own", "f_rest_diff"),
    ("f_roadtrip", "f_rest_diff"),
]
TRIPLES = [
    ("f_market", "f_three4_own", "f_band5"), ("f_market", "f_four6_own", "f_band5"),
    ("f_market", "f_rest_diff", "f_band5"), ("f_market", "f_any_b2b_game", "f_band5"),
    ("f_market", "f_three4_game", "f_band5"), ("f_b2b", "f_three4_own", "f_band5"),
    ("f_side", "f_rest_diff", "f_market"), ("f_home_away", "f_rest_diff", "f_market"),
    ("f_market", "f_rest4_own", "f_live"), ("f_market", "f_min_rest_game", "f_band5"),
    ("f_live", "f_any_b2b_game", "f_market"), ("f_market", "f_roadtrip", "f_band5"),
    ("f_market", "f_opp_three4", "f_band5"), ("f_market", "f_rest_adv2", "f_band5"),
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
    r = {"family": "real_new", "depth": depth, "rule": rule,
         "dims": "|".join(f[2:] for f in feat_names), **st, **fi,
         "p_date": C.date_p(g), "direction": "keep" if st["edge"] > 0 else "avoid"}
    out.append(r)


def main():
    d = enrich_real().reset_index(drop=True)
    F = make_feats(d)
    B = pd.concat([d, F], axis=1)
    # validation
    sub = B[B.subject_team.notna() & B.rest_days.notna()]
    val = {
        "n_subject_rest_checked": int(len(sub)),
        "rest_days_match_rate": float((sub["s_rest"] == sub["rest_days"]).mean()),
        "b2b_match_rate": float((sub["s_b2b"].astype(float) == sub["b2b"].astype(float)).mean()),
        "opp_b2b_match_rate": float((sub["s_opp_b2b"].astype(float) == sub["opp_b2b"].astype(float)).mean()),
        "n_total_rows_no_team_rest": int(B.subject_team.isna().sum()),
        "n_game_rest_joined": int(B.g_any_b2b.notna().sum()),
    }
    disc = B[B.is_holdout == 0].copy().reset_index(drop=True)
    hold = B[B.is_holdout == 1].copy()
    dates = sorted(disc["placed_date"].unique())
    c1, c2 = dates[len(dates) // 3], dates[(2 * len(dates)) // 3]
    disc["fold"] = np.where(disc.placed_date < c1, "F1", np.where(disc.placed_date < c2, "F2", "F3"))
    fdates = {f: [x for x in dates if (("F1" if x < c1 else ("F2" if x < c2 else "F3")) == f)] for f in ["F1", "F2", "F3"]}
    fold_map = {f: {"start": str(min(fdates[f])) if fdates[f] else None,
                    "end": str(max(fdates[f])) if fdates[f] else None} for f in ["F1", "F2", "F3"]}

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
    if len(L):
        valid = L.p_cons.notna()
        L["bh_pass"] = False
        L.loc[valid, "bh_pass"] = C.bh_pass(L.loc[valid, "p_cons"].values, q=0.10)
        L["bonf_pass"] = L.p_cons < (0.05 / max(int(valid.sum()), 1))
        L["fold_stable"] = L["fold_stable"].fillna(False).astype(bool)
        L["candidate_pass"] = (L.bh_pass & L.fold_stable & (L.edge.abs() >= 0.015) &
                               (L.games >= 10) & (L.n >= 40))
    L.to_csv(f"{WORK}/ledger_family1_real.csv", index=False)
    L.to_json(f"{WORK}/ledger_family1_real.jsonl", orient="records", lines=True)

    # red-team checks of prior 009 rest/min candidates (discovery only)
    rt = {}
    rt["baseline_discovery"] = C.cluster_stats(disc, "y", "game_key")
    rt["baseline_discovery_p_date"] = round(C.date_p(disc), 4)
    def subcheck(name, mask):
        g = disc[mask]
        if len(g) == 0:
            rt[name] = {"n": 0}
            return
        st = C.cluster_stats(g, "y", "game_key")
        st["p_date"] = round(C.date_p(g), 4)
        st["fold_stable"] = bool(C.fold_info(g)["fold_stable"])
        g_ex = g[g.placed_date != "2026-11-28"]
        st_ex = C.cluster_stats(g_ex, "y", "game_key") if len(g_ex) else {"n": 0}
        st["excl_2026-11-28"] = {k: st_ex.get(k) for k in ("n", "hit", "price", "edge", "p2", "games")}
        rt[name] = st
    subcheck("prior_own_b2b", disc.b2b == True)
    subcheck("prior_opp_b2b", disc.opp_b2b == True)
    subcheck("new_games_any_b2b", disc.f_any_b2b_game == "yes")
    subcheck("new_games_any_b2b_excl_1128", (disc.f_any_b2b_game == "yes") & (disc.placed_date != "2026-11-28"))
    subcheck("new_three4_own", disc.f_three4_own == "yes")
    subcheck("new_four6_own", disc.f_four6_own == "yes")
    subcheck("new_rest_diff_tired", disc.f_rest_diff == "tired")
    subcheck("new_rest_diff_rested", disc.f_rest_diff == "rested")
    subcheck("prior_band86_89_opp_b2b", (disc.f_band5 == "86-89") & (disc.f_opp_b2b == "opp_b2b"))
    subcheck("prior_band83_86_b2b", (disc.f_band5 == "83-86") & (disc.f_b2b == "b2b"))
    # date concentration of any new 1-way / BH cells
    conc = {}
    for name, mask in [("three4_own", disc.f_three4_own == "yes"),
                       ("any_b2b_game", disc.f_any_b2b_game == "yes"),
                       ("rest_diff_tired", disc.f_rest_diff == "tired"),
                       ("roadtrip", disc.f_roadtrip == "road2+")]:
        g = disc[mask]
        if len(g):
            vc = g.placed_date.value_counts()
            conc[name] = {"n_dates": int(g.placed_date.nunique()),
                          "max_date_share": round(float(vc.iloc[0] / len(g)), 3),
                          "max_date": str(vc.index[0])}
    rt["date_concentration"] = conc

    # post-game blowout diagnostic (not a filter)
    bl = {}
    subj = disc[disc.subj_margin.notna()].copy()
    def blk(name, g):
        if len(g) == 0:
            bl[name] = {"n": 0}
            return
        st = C.cluster_stats(g, "y", "game_key")
        bl[name] = {k: st[k] for k in ("n", "hit", "price", "edge", "p2", "games")}
    bl["subject_team_trailed_ge2"] = C.cluster_stats(subj[subj.subj_margin <= -2], "y", "game_key")
    bl["subject_team_led_ge2"] = C.cluster_stats(subj[subj.subj_margin >= 2], "y", "game_key")
    bl["subject_team_close"] = C.cluster_stats(subj[subj.subj_margin.abs() <= 1], "y", "game_key")
    bl["game_margin_ge3_all"] = C.cluster_stats(disc[disc.g_game_margin >= 3], "y", "game_key")
    bl["game_margin_le1_all"] = C.cluster_stats(disc[disc.g_game_margin <= 1], "y", "game_key")
    bl["props_trailed_ge2"] = C.cluster_stats(subj[(subj.subj_margin <= -2) & subj.mtype2.str.startswith("prop")], "y", "game_key")
    bl["props_close"] = C.cluster_stats(subj[(subj.subj_margin.abs() <= 1) & subj.mtype2.str.startswith("prop")], "y", "game_key")
    bl["game_markets_margin_ge3"] = C.cluster_stats(disc[(disc.g_game_margin >= 3) & ~disc.mtype2.str.startswith("prop")], "y", "game_key")
    bl["n_rows_no_final_score"] = int(disc.g_game_margin.isna().sum())
    for k in list(bl):
        if isinstance(bl[k], dict) and "hit" in bl[k]:
            bl[k] = {kk: bl[k][kk] for kk in ("n", "hit", "price", "edge", "p2", "games")}

    meta = {
        "source": "real_distinct_legs.parquet NHL 80-95",
        "n_band_all": int(len(B)), "n_discovery": int(len(disc)), "n_holdout": int(len(hold)),
        "discovery_games": int(disc.game_key.nunique()), "discovery_dates": int(disc.placed_date.nunique()),
        "date_range": [str(disc.placed_date.min()), str(disc.placed_date.max())],
        "fold_cuts": {"c1": str(c1), "c2": str(c2)}, "folds": fold_map,
        "validation": val,
        "variants_tested": int(len(L)),
        "valid_p": int(L.p_cons.notna().sum()) if "p_cons" in L else 0,
        "bh_pass": int(L.bh_pass.sum()) if len(L) else 0,
        "bonf_pass": int(L.bonf_pass.sum()) if len(L) else 0,
        "candidate_pass": int(L.candidate_pass.sum()) if len(L) else 0,
        "bonf_alpha": 0.05 / max(int(L.p_cons.notna().sum()), 1) if len(L) else None,
        "baseline": rt["baseline_discovery"],
        "fold_stable_count": int(L.fold_stable.sum()) if len(L) else 0,
    }
    Path(f"{WORK}/summary_family1_real.json").write_text(json.dumps(C_js(meta), indent=1, default=str))
    Path(f"{WORK}/redteam_family1_real.json").write_text(json.dumps(C_js(rt), indent=1, default=str))
    Path(f"{WORK}/blowout_family1_real.json").write_text(json.dumps(C_js(bl), indent=1, default=str))
    # also save enriched discovery features for freeze/report (compact)
    keep = ["game_key", "placed_date", "mtype2", "price", "hit", "subject_team", "y", "fold"] + \
           [c for c in B.columns if c.startswith("f_")]
    disc[keep].to_parquet(f"{WORK}/disc_real_features.parquet", index=False)
    print(json.dumps(C_js(meta), indent=1, default=str))
    print("top cells by p2:")
    cols = ["depth", "rule", "n", "hit", "price", "edge", "p2", "p_cons", "games", "folds_same_sign",
            "folds_valid", "fold_stable", "bh_pass", "bonf_pass", "candidate_pass"]
    if len(L):
        print(L[L.p_cons.notna()].sort_values("p_cons").head(25)[cols].to_string(index=False))
        print("BH keep:")
        print(L[L.bh_pass & (L.edge > 0)].sort_values("edge", ascending=False)[cols].head(20).to_string(index=False))
        print("BH avoid:")
        print(L[L.bh_pass & (L.edge < 0)].sort_values("edge")[cols].head(20).to_string(index=False))
    print("red-team:", json.dumps(C_js({k: rt[k] for k in ["prior_own_b2b", "prior_opp_b2b", "new_games_any_b2b", "new_three4_own"]}), default=str))
    print("blowout:", json.dumps(C_js(bl), default=str))


def C_js(o):
    if isinstance(o, dict):
        return {k: C_js(v) for k, v in o.items()}
    if isinstance(o, list):
        return [C_js(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, float):
        return None if not np.isfinite(o) else o
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


if __name__ == "__main__":
    main()

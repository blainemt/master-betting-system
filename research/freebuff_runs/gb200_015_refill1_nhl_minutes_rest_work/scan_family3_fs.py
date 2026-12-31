#!/usr/bin/env python3
"""GB200-015 refill1 family 3: historical real-vig NHL 80-95 (fs_parlay_legs.parquet).

All 427 rows: price_source=book_contract, fair<ask (real vig, NOT zero-vig synthetic).
NEW schedule rest dims (derived from NHL schedule + player_box team mapping) + new role/context
dims + red-team of prior fs hints + post-game blowout diagnostic.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd

import common_nhl as C

WORK = C.WORK
SEASONS = [("2023-24", 2024), ("2024-25", 2025), ("2025-26", 2026)]


def load_fs():
    f = pd.read_parquet(f"{C.INPUTS}/fs_parlay_legs.parquet")
    df = f[(f.sport == "NHL") & (f.ask >= C.BAND_LO) & (f.ask < C.BAND_HI)].copy()
    df = df[df.fair < df.ask].copy().reset_index(drop=True)
    df["gid"] = df.gid.astype(str)
    df["price"] = df["ask"]
    df["y"] = df.hit.astype(float) - df.ask.astype(float)
    df["y_fair"] = df.hit.astype(float) - df.fair.astype(float)
    df["last"] = df.player_key.str.split().str[-1]
    df["init"] = df.player_key.str[0].str.lower()
    # team mapping per season from player_box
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

    # schedule rest + scores
    sched_frames, tg_maps, game_margins = [], {}, {}
    for season, yr in SEASONS:
        tg, tg_map, gm = C.load_schedule(f"{C.ROOT}/data/lake/sport=nhl/table=schedule/season={yr}/part.parquet")
        tg["season"] = season
        sched_frames.append(tg)
        tg_maps[season] = tg_map
        s = pd.read_parquet(f"{C.ROOT}/data/lake/sport=nhl/table=schedule/season={yr}/part.parquet")
        s = s[s.game_type == "R"]
        for r in s.itertuples():
            game_margins[(season, str(r.game_id))] = {
                "home": C.canon_team(r.home_team_abbr), "away": C.canon_team(r.away_team_abbr),
                "home_margin": r.home_score - r.away_score if pd.notna(r.home_score) else np.nan,
                "away_margin": r.away_score - r.home_score if pd.notna(r.home_score) else np.nan,
                "game_margin": abs(r.home_score - r.away_score) if pd.notna(r.home_score) else np.nan,
            }
    # date per gid from schedule
    gid_date = {}
    for season, yr in SEASONS:
        s = pd.read_parquet(f"{C.ROOT}/data/lake/sport=nhl/table=schedule/season={yr}/part.parquet",
                            columns=["game_id", "game_date", "game_type"])
        s = s[s.game_type == "R"]
        for r in s.itertuples():
            gid_date[(season, str(r.game_id))] = str(r.game_date)[:10]
    df["gdate"] = [gid_date.get((s, g)) for s, g in zip(df.season, df.gid)]

    for f_ in ["rest", "b2b", "three4", "four6", "opp_b2b", "opp_three4", "rest_diff", "roadtrip"]:
        df["s_" + f_] = np.nan
    df["subj_margin"] = np.nan
    df["game_margin"] = np.nan
    for i, r in df.iterrows():
        if not isinstance(r.gdate, str) or r.team is None:
            continue
        rec = tg_maps[r.season].get((r.gdate, r.team))
        if rec is not None:
            for f_ in ["rest", "b2b", "three4", "four6", "opp_b2b", "opp_three4", "rest_diff", "roadtrip"]:
                df.at[i, "s_" + f_] = rec.get(f_, np.nan)
        gmr = game_margins.get((r.season, r.gid))
        if gmr:
            df.at[i, "game_margin"] = gmr["game_margin"]
            if r.team == gmr["home"]:
                df.at[i, "subj_margin"] = gmr["home_margin"]
            elif r.team == gmr["away"]:
                df.at[i, "subj_margin"] = gmr["away_margin"]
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
    b["shifts_bin"] = pd.cut(df.f_shifts, [0, 19, 23, 100], right=False,
                             labels=["<19", "19-23", "23+"]).astype(str)
    b["rest_bin"] = df.f_rest.map(lambda v: "b2b" if v <= 1 else ("2d" if v == 2 else "3d+")).astype(str)
    b["b2b_bin"] = df.f_b2b.map({0: "no", 1: "yes"}).fillna("unk").astype(str)
    b["opp_b2b_bin"] = df.f_opp_b2b.map({0: "no", 1: "yes"}).fillna("unk").astype(str)
    b["rate_prior_bin"] = pd.cut(df.f_rate_prior, [-1, 2.0, 100], right=False,
                                 labels=["<2", "2+"]).astype(str)
    b["close_ml_bin"] = pd.cut(df.f_close_ml, [0, 0.45, 0.60, 1.01], right=False,
                               labels=["<.45", ".45-.60", ".60+"]).astype(str)
    b["season_bin"] = df.season.astype(str)
    b["ga10_bin"] = np.where(df.f_team_ga10 >= df.f_team_ga10.median(), "hi", "lo")
    # NEW dims
    b["three4_own"] = np.where(df.s_three4.isna(), "na", np.where(df.s_three4 == 1, "yes", "no"))
    b["four6_own"] = np.where(df.s_four6.isna(), "na", np.where(df.s_four6 == 1, "yes", "no"))
    b["opp_three4"] = np.where(df.s_opp_three4.isna(), "na", np.where(df.s_opp_three4 == 1, "yes", "no"))
    b["rest_diff"] = np.where(df.s_rest_diff.isna(), "na",
                              np.where(df.s_rest_diff < 0, "tired",
                                       np.where(df.s_rest_diff > 0, "rested", "even")))
    b["roadtrip"] = np.where(df.s_roadtrip.isna(), "na",
                             np.where(df.s_roadtrip >= 2, "road2+", "not_road2+"))
    b["rate_prior3_bin"] = pd.cut(df.f_rate_prior3, [-1, 2, 5, 8, 100], right=False,
                                  labels=["<2", "2-5", "5-8", "8+"]).astype(str)
    ratio = df.f_pp_toi / df.f_toi.replace(0, np.nan)
    b["pp_ratio_bin"] = pd.cut(ratio, [-1, 0.12, 0.20, 10], right=False,
                               labels=["<0.12", "0.12-0.20", "0.20+"]).astype(str)
    b["close_tot_bin"] = pd.cut(df.f_close_tot, [0, 5.5, 6.5, 100], right=False,
                                labels=["<5.5", "5.5-6.5", "6.5+"]).astype(str)
    ext = (df.f_close_ml - 0.5).abs()
    b["ml_extreme"] = pd.cut(ext, [-1, 0.10, 0.20, 1], right=False,
                             labels=["<0.10", "0.10-0.20", "0.20+"]).astype(str)
    strength = df.f_team_gf10 - df.f_team_ga10
    b["strength_bin"] = pd.cut(strength, [-100, -0.3, 0.3, 100], right=False,
                               labels=["<-0.3", "-0.3-0.3", ">0.3"]).astype(str)
    b["alt_line_bin"] = pd.cut(df.f_alt_line, [-1, 0.5, 1.5, 10], right=False,
                               labels=["0.5", "1.5", "2.5+"]).astype(str)
    b.columns = ["f_" + c for c in b.columns]
    return b


NEW_DIMS = ["f_three4_own", "f_four6_own", "f_opp_three4", "f_rest_diff", "f_roadtrip",
            "f_rate_prior3_bin", "f_pp_ratio_bin", "f_close_tot_bin", "f_ml_extreme",
            "f_strength_bin", "f_alt_line_bin"]
CTX_DIMS = ["f_market", "f_side", "f_band", "f_rest_bin", "f_b2b_bin", "f_opp_b2b_bin",
            "f_toi_bin", "f_pp_share_bin", "f_rate_prior_bin", "f_close_ml_bin"]
NEW_NEW = [("f_three4_own", "f_rest_diff"), ("f_four6_own", "f_rest_diff"),
           ("f_three4_own", "f_pp_share_bin"), ("f_three4_own", "f_rate_prior_bin"),
           ("f_three4_own", "f_toi_bin"), ("f_rest_diff", "f_toi_bin"),
           ("f_ml_extreme", "f_close_tot_bin"), ("f_strength_bin", "f_ml_extreme"),
           ("f_pp_ratio_bin", "f_rate_prior_bin")]
TRIPLES = [("f_market", "f_three4_own", "f_band"), ("f_market", "f_rest_diff", "f_band"),
           ("f_market", "f_rate_prior3_bin", "f_band"), ("f_market", "f_pp_ratio_bin", "f_band"),
           ("f_three4_own", "f_b2b_bin", "f_band"), ("f_market", "f_ml_extreme", "f_close_ml_bin"),
           ("f_market", "f_strength_bin", "f_band"), ("f_three4_own", "f_toi_bin", "f_market")]


def js(o):
    if isinstance(o, dict):
        return {k: js(v) for k, v in o.items()}
    if isinstance(o, list):
        return [js(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, float):
        return None if not np.isfinite(o) else o
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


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
    st_fair = C.cluster_stats(g, "y_fair", "gid")
    out.append({"family": "fs_realvig", "depth": depth, "rule": rule,
                "dims": "|".join(f[2:] for f in feat_names), **st,
                "edge_fair": st_fair["edge"], **fi,
                "direction": "keep" if st["edge"] > 0 else "avoid"})


def main():
    df = load_fs()
    F = make_feats(df)
    B = pd.concat([df, F], axis=1)
    # folds: 3 date tertiles within 2023-24
    d2324 = B[B.season == "2023-24"]
    dates = sorted(d2324.date.unique())
    c1, c2 = dates[len(dates) // 3], dates[(2 * len(dates)) // 3]
    B["fold"] = np.where(B.date < c1, "F1", np.where(B.date < c2, "F2", "F3"))
    B.loc[B.season != "2023-24", "fold"] = "OUT"
    fdates = {f: [x for x in dates if (("F1" if x < c1 else ("F2" if x < c2 else "F3")) == f)] for f in ["F1", "F2", "F3"]}
    fold_map = {f: {"start": str(min(fdates[f])) if fdates[f] else None,
                    "end": str(max(fdates[f])) if fdates[f] else None} for f in ["F1", "F2", "F3"]}

    val = {
        "n_rows": int(len(B)), "n_mapped_team": int(B.team.notna().sum()),
        "team_mapping_rate": round(float(B.team.notna().mean()), 4),
        "rest_match_rate": round(float((B.loc[B.s_rest.notna(), "s_rest"] ==
                                        B.loc[B.s_rest.notna(), "f_rest"]).mean()), 4) if B.s_rest.notna().any() else None,
        "b2b_match_rate": round(float((B.loc[B.s_b2b.notna(), "s_b2b"].astype(float) ==
                                       B.loc[B.s_b2b.notna(), "f_b2b_bin"].map({"no": 0.0, "yes": 1.0}).values).mean()), 4) if B.s_b2b.notna().any() else None,
        "n_gdates_joined": int(B.gdate.notna().sum()),
        "n_final_scores_joined": int(B.game_margin.notna().sum()),
        "season_counts": B.season.value_counts().to_dict(),
        "price_source": B.price_source.value_counts().to_dict(),
        "fair_lt_ask_share": round(float((B.fair < B.ask).mean()), 4),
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
    L.to_csv(f"{WORK}/ledger_family3_fs.csv", index=False)
    L.to_json(f"{WORK}/ledger_family3_fs.jsonl", orient="records", lines=True)

    # red-team of prior fs hints
    rt = {}
    rt["baseline_all"] = C.cluster_stats(B, "y", "gid")
    rt["baseline_2023_24"] = C.cluster_stats(B[B.season == "2023-24"], "y", "gid")
    rt["baseline_other_seasons"] = C.cluster_stats(B[B.season != "2023-24"], "y", "gid")
    def chk(name, mask):
        g = B[mask]
        if len(g) == 0:
            rt[name] = {"n": 0}
            return
        st = C.cluster_stats(g, "y", "gid")
        st["edge_fair"] = C.cluster_stats(g, "y_fair", "gid")["edge"]
        st["season_split"] = {s: {k: C.cluster_stats(g[g.season == s], "y", "gid").get(k)
                                  for k in ("n", "hit", "price", "edge", "p2")}
                              for s in ["2023-24", "2024-25", "2025-26"]}
        loo = []
        for gid in sorted(g.gid.unique()):
            gg = g[g.gid != gid]
            if len(gg) >= 10:
                loo.append(float(gg.y.mean()))
        st["loo_gid_edge_minmax"] = [round(min(loo), 4), round(max(loo), 4)] if loo else None
        rt[name] = st
    chk("prior_pp_share_050plus", B.f_pp_share_bin == "0.50+")
    chk("prior_rate_prior_2plus", B.f_rate_prior_bin == "2+")
    chk("prior_close_ml_lt45", B.f_close_ml_bin == "<.45")
    chk("prior_toi_lt16", B.f_toi_bin == "<16")
    chk("prior_shifts_19_23", B.f_shifts_bin == "19-23")
    chk("prior_ga10_hi", B.f_ga10_bin == "hi")
    chk("prior_rest_2d", B.f_rest_bin == "2d")
    chk("new_three4_own", B.f_three4_own == "yes")
    chk("new_four6_own", B.f_four6_own == "yes")
    chk("new_rest_diff_tired", B.f_rest_diff == "tired")
    chk("new_pp_ratio_020plus", B.f_pp_ratio_bin == "0.20+")

    # blowout diagnostic
    bl = {}
    def blk(name, g):
        if len(g) == 0:
            bl[name] = {"n": 0}
            return
        st = C.cluster_stats(g, "y", "gid")
        bl[name] = {k: st[k] for k in ("n", "hit", "price", "edge", "p2", "games")}
        bl[name]["edge_fair"] = C.cluster_stats(g, "y_fair", "gid")["edge"]
    blk("all", B)
    blk("game_margin_ge3", B[B.game_margin >= 3])
    blk("game_margin_le1", B[B.game_margin <= 1])
    blk("subject_trailed_ge2", B[B.subj_margin <= -2])
    blk("subject_led_ge2", B[B.subj_margin >= 2])
    blk("close_ml_lt45_share_blowout", B[(B.f_close_ml_bin == "<.45") & (B.game_margin >= 3)])
    blk("close_ml_ge60_share_blowout", B[(B.f_close_ml_bin == ".60+") & (B.game_margin >= 3)])
    bl["blowout_rate_by_close_ml"] = {
        str(k): round(float(v), 3) for k, v in
        B.groupby("f_close_ml_bin").apply(lambda g: (g.game_margin >= 3).mean() if g.game_margin.notna().any() else np.nan).items()
    }

    meta = {
        "source": "fs_parlay_legs.parquet (NHL 80-95, price_source=book_contract, fair<ask real-vig)",
        "validation": val, "folds": fold_map, "fold_cuts": {"c1": str(c1), "c2": str(c2)},
        "variants_tested": int(len(L)), "valid_p": int(L.p_cons.notna().sum()),
        "bh_pass": int(L.bh_pass.sum()), "bonf_pass": int(L.bonf_pass.sum()),
        "candidate_pass": int(L.candidate_pass.sum()),
        "bonf_alpha": 0.05 / max(int(L.p_cons.notna().sum()), 1),
        "baseline": rt["baseline_all"],
    }
    Path(f"{WORK}/summary_family3_fs.json").write_text(json.dumps(js(meta), indent=1, default=str))
    Path(f"{WORK}/redteam_family3_fs.json").write_text(json.dumps(js(rt), indent=1, default=str))
    Path(f"{WORK}/blowout_family3_fs.json").write_text(json.dumps(js(bl), indent=1, default=str))
    cols = ["depth", "rule", "n", "hit", "price", "edge", "edge_fair", "p2", "games", "folds_same_sign",
            "folds_valid", "fold_stable", "bh_pass", "bonf_pass", "candidate_pass"]
    print(json.dumps(js(meta), indent=1, default=str))
    print("TOP by p2:")
    print(L[L.p_cons.notna()].sort_values("p_cons").head(25)[cols].to_string(index=False))
    print("BH keep:", int((L.bh_pass & (L.edge > 0)).sum()), "BH avoid:", int((L.bh_pass & (L.edge < 0)).sum()))
    print(L[L.bh_pass].sort_values("edge")[cols].to_string(index=False))
    print("REDTEAM:", json.dumps(js(rt), default=str)[:2500])
    print("BLOWOUT:", json.dumps(js(bl), default=str)[:1500])


if __name__ == "__main__":
    main()

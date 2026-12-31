#!/usr/bin/env python3
"""GB200-015 R3 family 3: historical real-vig NHL 80-95 (fs_parlay_legs).

NEW vs prior passes: pre_close10_bin (red-team cross-check of the top 2026
real-leg discovery signal on 3 historical seasons), schedule look-ahead
(next_b2b, next_g4, homestand, roadtrip_end, three4_pos), league slate/weekend,
and pregame blowout-model probability bin (leave-one-season-out scored).
Real vig only (price_source=book_contract and fair < ask; 427 rows).
"""
import json
import numpy as np
import pandas as pd
import sched_r3 as S
import common_r3 as C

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

    bmap = S.load_blowout_map()
    tg_maps, gid_date, gid_gm, gid_gkey = {}, {}, {}, {}
    for season, yr in SEASONS:
        sched_path = f"{C.ROOT}/data/lake/sport=nhl/table=schedule/season={yr}/part.parquet"
        tag = str(yr)
        tg, tg_map, gm = S.load_schedule_full(sched_path, season_tag=tag,
                                              blowout_map=bmap or {})
        tg_maps[season] = tg_map
        s = pd.read_parquet(sched_path)
        s = s[s.game_type == "R"]
        for r in s.itertuples():
            dt = str(r.game_date)[:10]
            gid = str(r.game_id)
            hm = C.canon_team(r.home_team_abbr)
            aw = C.canon_team(r.away_team_abbr)
            gk = dt + "_" + "-".join(sorted([hm, aw]))
            gid_date[(season, gid)] = dt
            gid_gkey[(season, gid)] = gk
        gid_gm[season] = gm
    df["gdate"] = [gid_date.get((s, g)) for s, g in zip(df.season, df.gid)]

    subj_fields = ["rest", "b2b", "three4", "three4_pos", "four6", "g7", "opp_b2b",
                   "opp_three4", "next_b2b", "next_g4", "next_g6", "homestand",
                   "roadtrip_end", "roadtrip", "pre_win10", "pre_gd10",
                   "pre_win5", "pre_last_win", "pre_win_st", "pre_gd_st",
                   "pre_blowout10", "pre_close10", "pre_gf10", "pre_ga10",
                   "gd_gap", "win_gap", "slate_size", "weekend"]
    # note: opp_pre_gf10/opp_pre_ga10 not in sched_r3 opp_fields; use gd_gap/opp from R2 style
    game_fields = ["any_b2b", "any_three4", "any_four6", "any_next_b2b",
                   "abs_gd_gap", "abs_win_gap", "exp_total", "game_margin",
                   "p_blowout", "slate_size", "weekend"]
    for f_ in subj_fields:
        df["s_" + f_] = np.nan
    df["s_three4_pos"] = df["s_three4_pos"].astype(object)
    for f_ in game_fields:
        df["g_" + f_] = np.nan
    df["subj_margin"] = np.nan
    for i, r in df.iterrows():
        if isinstance(r.gdate, str) and r.team is not None:
            rec = tg_maps[r.season].get((r.gdate, r.team))
            if rec is not None:
                for f_ in subj_fields:
                    df.at[i, "s_" + f_] = rec.get(f_, np.nan)
        gkey_ = gid_gkey.get((r.season, r.gid))
        rec2 = gid_gm[r.season].get(gkey_) if gkey_ is not None else None
        if rec2 is not None:
            for f_ in game_fields:
                df.at[i, "g_" + f_] = rec2.get(f_, np.nan)
            if r.team == rec2.get("home"):
                df.at[i, "subj_margin"] = rec2.get("home_margin")
            elif r.team == rec2.get("away"):
                df.at[i, "subj_margin"] = rec2.get("away_margin")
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
    b["heavy_fav"] = np.where(df.s_gd_gap.isna(), "na",
                              np.where(df.s_gd_gap >= 0.8, "yes", "no"))
    # ---- NEW R3 dims ----
    b["pre_close10_bin"] = np.where(df.s_pre_close10.isna(), "na",
                                    np.where(df.s_pre_close10 < 0.35, "low",
                                             np.where(df.s_pre_close10 < 0.45, "mid", "high")))
    pb = df.g_p_blowout
    if pb.notna().sum() > 50:
        q1, q2 = 0.4005, 0.4266
        b["p_blowout_bin"] = np.where(pb.isna(), "na",
                                      np.where(pb < q1, "low",
                                               np.where(pb < q2, "mid", "high")))
    else:
        b["p_blowout_bin"] = "na"
    b["next_b2b"] = np.where(df.s_next_b2b.isna(), "na",
                             np.where(df.s_next_b2b == 1, "yes", "no"))
    b["next_g4"] = np.where(df.s_next_g4.isna(), "na",
                            np.where(df.s_next_g4 <= 0, "0",
                                     np.where(df.s_next_g4 == 1, "1", "2+")))
    b["homestand"] = np.where(df.s_homestand.isna(), "na",
                              np.where(df.s_homestand <= 1, "1",
                                       np.where(df.s_homestand == 2, "2", "3+")))
    b["three4_pos"] = np.where(df.s_three4_pos.isna(), "na", df.s_three4_pos.astype(str))
    b["roadtrip_end"] = np.where(df.s_roadtrip_end.isna(), "na",
                                 np.where(df.s_roadtrip_end == 1, "yes", "no"))
    sl = df.g_slate_size
    b["slate_size"] = np.where(sl.isna(), "na",
                               np.where(sl <= 5, "small<=5",
                                        np.where(sl <= 8, "mid6-8", "big9+")))
    b["weekend"] = np.where(df.g_weekend.isna(), "na",
                            np.where(df.g_weekend == 1, "weekend", "weekday"))
    b["any_next_b2b"] = np.where(df.g_any_next_b2b.isna(), "na",
                                 np.where(df.g_any_next_b2b == 1, "yes", "no"))
    return b.add_prefix("f_")


NEW_DIMS = ["f_pre_close10_bin", "f_p_blowout_bin", "f_next_b2b", "f_next_g4",
            "f_homestand", "f_three4_pos", "f_roadtrip_end", "f_slate_size",
            "f_weekend", "f_any_next_b2b"]
CTX_DIMS = ["f_market", "f_side", "f_band", "f_season_bin", "f_three4_own",
            "f_rest_bin", "f_toi_bin", "f_pp_share_bin", "f_rate_prior_bin",
            "f_close_ml_bin", "f_heavy_fav"]
NEW_NEW = [("f_next_b2b", "f_rest_bin"), ("f_next_b2b", "f_market"),
           ("f_next_b2b", "f_three4_own"), ("f_homestand", "f_market"),
           ("f_three4_pos", "f_market"), ("f_three4_pos", "f_rest_bin"),
           ("f_p_blowout_bin", "f_market"), ("f_p_blowout_bin", "f_band"),
           ("f_slate_size", "f_market"), ("f_weekend", "f_market"),
           ("f_pre_close10_bin", "f_market"), ("f_pre_close10_bin", "f_band"),
           ("f_pre_close10_bin", "f_season_bin"),
           ("f_pre_close10_bin", "f_three4_own")]
TRIPLES = [("f_market", "f_pre_close10_bin", "f_band"),
           ("f_market", "f_next_b2b", "f_band"),
           ("f_market", "f_p_blowout_bin", "f_band")]

PRIOR = C.load_prior_rules()
SEEN = set()


def add_cell(out, d, feat_names, vals, depth):
    m = np.ones(len(d), dtype=bool)
    for fn, v in zip(feat_names, vals):
        m &= (d[fn].astype(str).values == str(v))
    g = d[m]
    if len(g) < 25 or g["gid"].nunique() < 5:
        return
    rule = " AND ".join(f"{fn[2:]}={v}" for fn, v in zip(feat_names, vals))
    key = tuple(sorted((fn[2:], str(v)) for fn, v in zip(feat_names, vals)))
    if key in SEEN or rule in PRIOR:
        return
    SEEN.add(key)
    st = C.cluster_stats(g, "y", "gid")
    fi = C.fold_info(g, min_n=8)
    out.append({"family": "hist_realvig_r3new", "depth": depth, "rule": rule,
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
        "p_blowout_nonnull": int(B.g_p_blowout.notna().sum()),
        "dim_nonnull": {x[2:]: int((B[x].astype(str) != "na").sum()) for x in NEW_DIMS},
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
    valid = L.p_cons.notna() if len(L) else pd.Series(dtype=bool)
    if len(L):
        L["bh_pass"] = False
        L.loc[valid, "bh_pass"] = C.bh_pass(L.loc[valid, "p_cons"].values, q=0.10)
        L["bonf_pass"] = L.p_cons < (0.05 / max(int(valid.sum()), 1))
        L["fold_stable"] = L["fold_stable"].fillna(False).astype(bool)
        L["candidate_pass"] = (L.bh_pass & L.fold_stable & (L.edge.abs() >= 0.015) &
                               (L.games >= 8) & (L.n >= 30))
        L.to_csv(f"{WORK}/ledger_family3_fs_r3.csv", index=False)
        print(L.sort_values("p_cons").head(15)[
            ["rule", "n", "hit", "price", "edge", "p_cons", "fold_stable", "bh_pass"]].to_string())
    summary = {
        "family": "hist_realvig_r3new", "n_variants": int(len(L)),
        "n_valid_p": int(valid.sum()),
        "bh_pass_p_cons": int(L.bh_pass.sum()) if len(L) else 0,
        "bonf_pass_p_cons": int(L.bonf_pass.sum()) if len(L) else 0,
        "candidate_pass": int(L.candidate_pass.sum()) if len(L) else 0,
        "bonf_alpha": 0.05 / max(int(valid.sum()), 1),
        "baseline": C.cluster_stats(B, "y", "gid"),
        "validation": val,
    }
    json.dump(summary, open(f"{WORK}/summary_family3_fs_r3.json", "w"), indent=1, default=str)
    print(json.dumps({k: v for k, v in summary.items() if k != "validation"}, indent=1, default=str))
    print("validation:", json.dumps(val, default=str)[:900])


if __name__ == "__main__":
    main()

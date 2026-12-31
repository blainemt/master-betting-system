#!/usr/bin/env python3
"""GB200-015 R3 family 2: NHL role/minutes probe (real_legs_preholdout, Dec 2026).

NEW vs prior passes: schedule look-ahead (next_b2b, next_g4, homestand,
three4_pos), slate/weekend, pregame blowout-model bin, pre_close10_bin
(red-team cross-check in this probe), and a NEW player-level minutes feature:
the player's prior-games TOI difference on back-to-backs vs rested games
computed strictly from games before the target date (player_box 2027).
Overlaps discovery dates; NOT independent, NOT holdout. Discovery-only.
"""
import json
import numpy as np
import pandas as pd
import sched_r3 as S
import common_r3 as C

WORK = C.WORK


def parse_toi(x):
    if pd.isna(x):
        return np.nan
    s = str(x)
    if ":" in s:
        a, b = s.split(":")[:2]
        try:
            return int(a) + int(b) / 60.0
        except Exception:
            return np.nan
    try:
        return float(s)
    except Exception:
        return np.nan


def build_player_b2b_toi(tg_map):
    b = pd.read_parquet(f"{C.ROOT}/data/lake/sport=nhl/table=player_box/season=2027/part.parquet",
                        columns=["game_date", "team_abbrev", "player_id", "player_name", "toi"])
    b["date"] = pd.to_datetime(b.game_date).dt.strftime("%Y-%m-%d")
    b["team"] = b.team_abbrev.map(C.canon_team)
    b["toi_m"] = b.toi.map(parse_toi)
    b["rest"] = [tg_map.get((d, t), {}).get("rest", np.nan)
                 for d, t in zip(b.date, b.team)]
    b = b.dropna(subset=["player_id", "toi_m"]).copy()
    b["player_id"] = b.player_id.astype(float)
    b["is_b2b"] = (b.rest <= 1).astype(float)
    b = b.sort_values(["player_id", "date"]).reset_index(drop=True)
    gb = b.groupby("player_id", group_keys=False)
    # strict pregame: shift(1) then expanding mean over prior games only
    b["pb2b_toi"] = gb.apply(lambda g: (g.toi_m * g.is_b2b).shift(1).expanding(2).sum() /
                             g.is_b2b.shift(1).expanding(2).sum().replace(0, np.nan),
                             include_groups=False).reindex(b.index)
    b["prest_toi"] = gb.apply(lambda g: (g.toi_m * (1 - g.is_b2b)).shift(1).expanding(2).sum() /
                              (1 - g.is_b2b).shift(1).expanding(2).sum().replace(0, np.nan),
                              include_groups=False).reindex(b.index)
    b["n_b2b_prior"] = gb["is_b2b"].transform(lambda x: x.shift(1).expanding(2).sum())
    b["n_rest_prior"] = gb["is_b2b"].transform(lambda x: (1 - x).shift(1).expanding(2).sum())
    b["toi_b2b_delta"] = b.pb2b_toi - b.prest_toi
    keep = ["player_id", "date", "pb2b_toi", "prest_toi", "toi_b2b_delta",
            "n_b2b_prior", "n_rest_prior"]
    b = b[keep].copy()
    b = b[b.n_b2b_prior >= 2]
    b = b[b.n_rest_prior >= 3]
    return b.drop_duplicates(["player_id", "date"])


def load_role():
    rows = []
    with open(f"{C.INPUTS}/real_legs_preholdout.jsonl") as f:
        for line in f:
            r = json.loads(line)
            if str(r.get("sport", "")).lower() == "nhl":
                rows.append(r)
    j = pd.DataFrame(rows)
    j["gcode"] = j.ticker.str.split("-").str[1]
    df = j[(j.ask >= C.BAND_LO) & (j.ask < C.BAND_HI)].sort_values("placed").drop_duplicates("ticker").copy()
    df["hit"] = df.result.map({"hit": 1.0, "miss": 0.0, "void": np.nan})
    df = df[df.hit.notna()].copy().reset_index(drop=True)
    df["y"] = df.hit - df.ask
    df["price"] = df["ask"]
    df["game_key"] = df.gcode.map(C.gkey_of)
    df["sdate"] = df.game_key.str[:10]
    df["team"] = df.player_team.map(C.canon_team)
    bmap = S.load_blowout_map()
    tg, tg_map, gm = S.load_schedule_full(season_tag="2027", blowout_map=bmap or {})
    sfields = ["rest", "b2b", "three4", "three4_pos", "four6", "g7", "opp_b2b",
               "opp_three4", "rest_diff", "roadtrip", "next_b2b", "next_g4",
               "next_g6", "homestand", "roadtrip_end", "pre_win10", "pre_gd10",
               "pre_win5", "pre_win_st", "pre_gd_st", "pre_blowout10", "pre_close10",
               "gd_gap", "win_gap", "gd_st_gap", "win_st_gap", "slate_size", "weekend"]
    gfields = ["any_b2b", "any_three4", "any_next_b2b", "p_blowout", "slate_size",
               "weekend", "game_margin"]
    for f in sfields:
        df["s_" + f] = np.nan
    for f in gfields:
        df["g_" + f] = np.nan
    df["s_three4_pos"] = df["s_three4_pos"].astype(object)
    df["is_home"] = np.nan
    for i, r in df.iterrows():
        if isinstance(r.sdate, str) and r.team is not None:
            rec = tg_map.get((r.sdate, r.team))
            if rec is not None:
                for f in sfields:
                    df.at[i, "s_" + f] = rec.get(f, np.nan)
        if isinstance(r.game_key, str):
            rec = gm.get(r.game_key)
            if rec is not None:
                for f in gfields:
                    df.at[i, "g_" + f] = rec.get(f, np.nan)
                if r.team == rec["home"]:
                    df.at[i, "is_home"] = 1
                elif r.team == rec["away"]:
                    df.at[i, "is_home"] = 0
    # player b2b TOI prior feature (strictly prior games)
    pb = build_player_b2b_toi(tg_map)
    df["player_id_f"] = pd.to_numeric(df.player_id, errors="coerce")
    df["gdate"] = df["sdate"]
    m = pb.rename(columns={"player_id": "player_id_f", "date": "gdate"})
    df = df.merge(m, on=["player_id_f", "gdate"], how="left")
    return df, tg_map


def make_feats(df):
    b = pd.DataFrame(index=df.index)
    b["market"] = df.market.astype(str)
    b["side"] = df.side.astype(str)
    b["band"] = pd.cut(df.ask, [0.80, 0.85, 0.90, 0.95], right=False,
                       labels=["80-85", "85-90", "90-95"]).astype(str)
    is_prop = df.market.isin(["KXNHLPTS", "KXNHLGOAL", "KXNHLAST"])
    b["prop_line"] = np.where(~is_prop, "na",
                              np.where(df.market == "KXNHLPTS", np.where(df.thr >= 3, "PTS_3+", "PTS_2+"),
                                       np.where(df.market == "KXNHLGOAL", np.where(df.thr >= 2, "GOAL_2+", "GOAL_1+"),
                                                "AST_2+")))
    b["in_game"] = df.placed_in_game.map({True: "in_game", False: "pregame"}).fillna("unk")
    b["l5_18"] = np.where(df.l5_min.isna(), "na", np.where(df.l5_min >= 18, "ge18", "lt18"))
    b["l10_rate"] = pd.cut(df.l10_side_rate, [0, 0.7, 0.9, 0.99, 1.001], right=False,
                           labels=["<0.7", "0.7-0.9", "0.9-0.99", "1.0"]).astype(str).replace("nan", "na")
    b["l10_mean_b"] = pd.cut(df.l10_mean, [0, 0.5, 1.0, 2.01], right=False,
                             labels=["<0.5", "0.5-1.0", "1.0+"]).astype(str).replace("nan", "na")
    b["l10_ppp_b"] = pd.cut(df.l10_ppp, [0, 1, 2, 4, 100], right=False,
                            labels=["<1", "1-2", "2-4", "4+"]).astype(str).replace("nan", "na")
    b["rest_own_b"] = np.where(df.s_rest.isna(), "na",
                               np.where(df.s_rest <= 1, "b2b",
                                        np.where(df.s_rest == 2, "2d", "3d+")))
    b["three4_own"] = np.where(df.s_three4.isna(), "na", np.where(df.s_three4 == 1, "yes", "no"))
    b["strength_bin"] = np.where(df.s_pre_win10.isna(), "na",
                                 pd.cut(df.s_pre_win10, [-0.01, 0.35, 0.65, 1.01],
                                        labels=["lo", "mid", "hi"]).astype(str))
    b["win_st_bin"] = np.where(df.s_pre_win_st.isna(), "na",
                               pd.cut(df.s_pre_win_st, [-0.01, 0.42, 0.58, 1.01],
                                      labels=["lo", "mid", "hi"]).astype(str))

    # ---- NEW R3 role dims ----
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
    sl = df.g_slate_size
    b["slate_size"] = np.where(sl.isna(), "na",
                               np.where(sl <= 5, "small<=5",
                                        np.where(sl <= 8, "mid6-8", "big9+")))
    b["weekend"] = np.where(df.g_weekend.isna(), "na",
                            np.where(df.g_weekend == 1, "weekend", "weekday"))
    td = df.toi_b2b_delta
    b["toi_b2b_delta"] = np.where(td.isna(), "na",
                                  np.where(td < -1.0, "drop<-1",
                                           np.where(td <= 1.0, "steady", "rise>1")))
    b["toi_b2b_has"] = np.where(td.isna(), "no_hist", "has_hist")
    b["pos"] = df.pos.fillna("na").astype(str)
    return b.add_prefix("f_")


NEW_DIMS = ["f_pre_close10_bin", "f_p_blowout_bin", "f_next_b2b", "f_next_g4",
            "f_homestand", "f_three4_pos", "f_slate_size", "f_weekend",
            "f_toi_b2b_delta", "f_toi_b2b_has"]
CTX_DIMS = ["f_market", "f_side", "f_band", "f_l5_18", "f_three4_own",
            "f_rest_own_b", "f_in_game", "f_prop_line", "f_strength_bin",
            "f_l10_rate"]
NEW_NEW = [("f_next_b2b", "f_rest_own_b"), ("f_next_b2b", "f_l5_18"),
           ("f_next_b2b", "f_market"), ("f_next_b2b", "f_three4_own"),
           ("f_homestand", "f_market"), ("f_homestand", "f_l5_18"),
           ("f_three4_pos", "f_market"), ("f_three4_pos", "f_l5_18"),
           ("f_three4_pos", "f_rest_own_b"), ("f_l10_rate", "f_next_b2b"),
           ("f_toi_b2b_delta", "f_rest_own_b"), ("f_toi_b2b_delta", "f_market"),
           ("f_toi_b2b_delta", "f_three4_own"), ("f_toi_b2b_delta", "f_next_b2b"),
           ("f_toi_b2b_delta", "f_l5_18"), ("f_p_blowout_bin", "f_market"),
           ("f_p_blowout_bin", "f_band"), ("f_slate_size", "f_market"),
           ("f_weekend", "f_market"), ("f_pre_close10_bin", "f_market"),
           ("f_pre_close10_bin", "f_band"), ("f_pre_close10_bin", "f_next_b2b")]
TRIPLES = [("f_market", "f_next_b2b", "f_band"),
           ("f_market", "f_pre_close10_bin", "f_band"),
           ("f_market", "f_toi_b2b_delta", "f_band"),
           ("f_market", "f_three4_pos", "f_rest_own_b")]

PRIOR = C.load_prior_rules()
SEEN = set()


def add_cell(out, d, feat_names, vals, depth):
    m = np.ones(len(d), dtype=bool)
    for fn, v in zip(feat_names, vals):
        m &= (d[fn].astype(str).values == str(v))
    g = d[m]
    if len(g) < 25 or g["game_key"].nunique() < 5:
        return
    rule = " AND ".join(f"{fn[2:]}={v}" for fn, v in zip(feat_names, vals))
    key = tuple(sorted((fn[2:], str(v)) for fn, v in zip(feat_names, vals)))
    if key in SEEN or rule in PRIOR:
        return
    SEEN.add(key)
    st = C.cluster_stats(g, "y", "game_key")
    fi = C.fold_info(g)
    out.append({"family": "role_r3new", "depth": depth, "rule": rule,
                "dims": "|".join(f[2:] for f in feat_names), **st, **fi,
                "p_date": round(C.date_p(g, "date"), 4) if g.date.nunique() > 1 else np.nan,
                "direction": "keep" if st["edge"] > 0 else "avoid"})


def main():
    df, tg_map = load_role()
    F = make_feats(df)
    B = pd.concat([df, F], axis=1)
    B["game_key"] = B["game_key"]
    dates = sorted(B.date.dropna().unique())
    c1, c2 = dates[len(dates) // 3], dates[(2 * len(dates)) // 3]
    B["fold"] = np.where(B.date < c1, "F1", np.where(B.date < c2, "F2", "F3"))
    val = {
        "n": int(len(B)), "games": int(B.game_key.nunique()),
        "dates": int(B.date.nunique()),
        "date_range": [str(B.date.min()), str(B.date.max())],
        "team_mapped": int(B.team.notna().sum()),
        "toi_b2b_delta_nonnull": int(B.toi_b2b_delta.notna().sum()),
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
                               (L.games >= 8) & (L.n >= 35))
        L.to_csv(f"{WORK}/ledger_family2_role_r3.csv", index=False)
        print(L.sort_values("p_cons").head(15)[
            ["rule", "n", "hit", "price", "edge", "p_cons", "fold_stable", "bh_pass"]].to_string())
    summary = {
        "family": "role_r3new", "n_variants": int(len(L)), "n_valid_p": int(valid.sum()),
        "bh_pass_p_cons": int(L.bh_pass.sum()) if len(L) else 0,
        "bonf_pass_p_cons": int(L.bonf_pass.sum()) if len(L) else 0,
        "candidate_pass": int(L.candidate_pass.sum()) if len(L) else 0,
        "baseline": C.cluster_stats(B, "y", "game_key"),
        "validation": val,
    }
    json.dump(summary, open(f"{WORK}/summary_family2_role_r3.json", "w"), indent=1, default=str)
    print(json.dumps({k: v for k, v in summary.items() if k != "validation"}, indent=1, default=str))
    print("validation:", json.dumps(val, default=str)[:900])


if __name__ == "__main__":
    main()

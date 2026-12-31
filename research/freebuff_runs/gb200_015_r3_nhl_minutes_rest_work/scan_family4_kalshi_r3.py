#!/usr/bin/env python3
"""GB200-015 R3 family 4: Kalshi NHL 85-95c pregame universe.

NEW vs prior passes: schedule look-ahead (team_next_b2b, team_next_g4,
team_homestand, team_roadtrip_end, team_three4_pos, game_any_next_b2b),
league slate size, weekend, ET start slot (from schedule game_time), pregame
blowout-model probability bin. Real Kalshi asks only; cluster by game;
3 date folds; BH q=0.10 and Bonferroni.
"""
import json
import numpy as np
import pandas as pd
import sched_r3 as S
import common_r3 as C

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
    bmap = S.load_blowout_map()
    tg, tg_map, gm = S.load_schedule_full(season_tag="2027", blowout_map=bmap or {})
    sfields = ["rest", "b2b", "three4", "three4_pos", "four6", "g7", "opp_b2b",
               "opp_three4", "next_b2b", "next_g4", "next_g6", "homestand",
               "roadtrip_end", "rest_diff", "pre_close10", "pre_blowout10",
               "pre_win_st", "pre_gd_st", "gd_st_gap", "win_st_gap",
               "gd_gap", "win_gap", "gno", "slate_size", "weekend"]
    gfields = ["any_b2b", "any_three4", "any_four6", "any_next_b2b",
               "min_rest", "max_rest", "rest_sum", "abs_win_gap", "abs_gd_gap",
               "exp_total", "game_margin", "p_blowout", "slate_size",
               "weekend", "start_et_hour"]
    for f in sfields:
        df["s_" + f] = np.nan
    df["s_three4_pos"] = df["s_three4_pos"].astype(object)
    for f in gfields:
        df["g_" + f] = np.nan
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
    # ---- NEW R3 dims ----
    b["team_next_b2b"] = np.where(~has_team | df.s_next_b2b.isna(), "na",
                                  np.where(df.s_next_b2b == 1, "yes", "no"))
    b["team_next_g4"] = np.where(~has_team | df.s_next_g4.isna(), "na",
                                 np.where(df.s_next_g4 <= 0, "0",
                                          np.where(df.s_next_g4 == 1, "1", "2+")))
    b["team_homestand"] = np.where(~has_team | df.s_homestand.isna(), "na",
                                   np.where(df.s_homestand <= 1, "1",
                                            np.where(df.s_homestand == 2, "2", "3+")))
    b["team_roadtrip_end"] = np.where(~has_team | df.s_roadtrip_end.isna(), "na",
                                      np.where(df.s_roadtrip_end == 1, "yes", "no"))
    b["team_three4_pos"] = np.where(~has_team | df.s_three4_pos.isna(), "na",
                                    df.s_three4_pos.astype(str))
    b["game_any_next_b2b"] = np.where(df.g_any_next_b2b.isna(), "na",
                                      np.where(df.g_any_next_b2b == 1, "yes", "no"))
    pb = df.g_p_blowout
    if pb.notna().sum() > 50:
        q1, q2 = 0.4005, 0.4266
        b["p_blowout_bin"] = np.where(pb.isna(), "na",
                                      np.where(pb < q1, "low",
                                               np.where(pb < q2, "mid", "high")))
    else:
        b["p_blowout_bin"] = "na"
    sl = df.g_slate_size
    b["slate_size"] = np.where(sl.isna(), "na",
                               np.where(sl <= 5, "small<=5",
                                        np.where(sl <= 8, "mid6-8", "big9+")))
    b["weekend"] = np.where(df.g_weekend.isna(), "na",
                            np.where(df.g_weekend == 1, "weekend", "weekday"))
    hr = df.g_start_et_hour
    b["start_slot"] = np.where(hr.isna(), "na",
                               np.where(hr < 17, "afternoon<17",
                                        np.where(hr < 19, "early_eve17-18",
                                                 np.where(hr < 21, "prime19-20", "late21+"))))
    b["team_strength_bin"] = np.where(~has_team | df.s_win_st_gap.isna(), "na",
                                      np.where(df.s_win_st_gap <= -0.12, "dog",
                                               np.where(df.s_win_st_gap < 0.12, "even", "fav")))
    return b.add_prefix("f_")


NEW_DIMS = ["f_team_next_b2b", "f_team_next_g4", "f_team_homestand",
            "f_team_roadtrip_end", "f_team_three4_pos", "f_game_any_next_b2b",
            "f_p_blowout_bin", "f_slate_size", "f_weekend", "f_start_slot"]
CTX_DIMS = ["f_stat", "f_legtype", "f_side", "f_band", "f_time", "f_width", "f_month"]
NEW_NEW = [("f_team_next_b2b", "f_stat"), ("f_team_next_b2b", "f_band"),
           ("f_team_homestand", "f_stat"), ("f_team_homestand", "f_band"),
           ("f_team_three4_pos", "f_stat"), ("f_p_blowout_bin", "f_stat"),
           ("f_game_any_next_b2b", "f_stat"), ("f_slate_size", "f_stat"),
           ("f_weekend", "f_stat"), ("f_start_slot", "f_stat"),
           ("f_start_slot", "f_band"), ("f_team_next_g4", "f_stat")]
TRIPLES = [("f_stat", "f_team_next_b2b", "f_band"),
           ("f_stat", "f_p_blowout_bin", "f_band"),
           ("f_stat", "f_team_homestand", "f_band"),
           ("f_stat", "f_start_slot", "f_band")]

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
    fi = C.fold_info(g, min_n=8)
    out.append({"family": "kalshi_r3new", "depth": depth, "rule": rule,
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
        L.to_csv(f"{WORK}/ledger_family4_kalshi_r3.csv", index=False)
        print(L.sort_values("p_cons").head(15)[
            ["rule", "n", "hit", "price", "edge", "p_cons", "fold_stable", "bh_pass"]].to_string())
    summary = {
        "family": "kalshi_r3new", "n_variants": int(len(L)), "n_valid_p": int(valid.sum()),
        "bh_pass_p_cons": int(L.bh_pass.sum()) if len(L) else 0,
        "bonf_pass_p_cons": int(L.bonf_pass.sum()) if len(L) else 0,
        "candidate_pass": int(L.candidate_pass.sum()) if len(L) else 0,
        "bonf_alpha": 0.05 / max(int(valid.sum()), 1),
        "baseline": C.cluster_stats(B, "y", "game_key"),
        "validation": val,
    }
    json.dump(summary, open(f"{WORK}/summary_family4_kalshi_r3.json", "w"), indent=1, default=str)
    print(json.dumps({k: v for k, v in summary.items() if k != "validation"}, indent=1, default=str))
    print("validation:", json.dumps(val, default=str)[:900])


if __name__ == "__main__":
    main()

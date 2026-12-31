#!/usr/bin/env python3
"""GB200-015 refill1 family 4: Kalshi NHL 85-95c pregame universe (Oct 21 - Dec 26 2026).

NEW schedule rest dims derived from NHL schedule. Real Kalshi asks (no synthetic fair).
Cluster by game; 3 date folds; BH q=0.10 and Bonferroni.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd

import common_nhl as C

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
    # team attribution: team field or ticker suffix letters
    df["team"] = df.team.map(C.canon_team)
    def parse_team(row):
        if isinstance(row.team, str) and row.team in C.NHL_TEAMS:
            return row.team
        tok = str(row.kalshi_ticker).split("-")[-1]
        letters = "".join([ch for ch in tok if ch.isalpha()])
        t = C.canon_team(letters)
        return t if t in C.NHL_TEAMS else None
    df["team2"] = [parse_team(r) for r in df.itertuples()]
    tg, tg_map, gm = C.load_schedule()
    for f in ["any_b2b", "both_b2b", "any_three4", "any_four6", "min_rest", "game_margin",
              "home_margin", "away_margin"]:
        df["g_" + f] = np.nan
    for i, r in df.iterrows():
        if isinstance(r.gkey, str):
            rec = gm.get(r.gkey)
            if rec is not None:
                for f in ["any_b2b", "both_b2b", "any_three4", "any_four6", "min_rest", "game_margin",
                          "home_margin", "away_margin"]:
                    df.at[i, "g_" + f] = rec.get(f, np.nan)
    for f in ["rest", "b2b", "three4", "four6", "opp_b2b", "rest_diff", "roadtrip"]:
        df["s_" + f] = np.nan
    for i, r in df.iterrows():
        if isinstance(r.sdate, str) and r.team2 is not None:
            rec = tg_map.get((r.sdate, r.team2))
            if rec is not None:
                for f in ["rest", "b2b", "three4", "four6", "opp_b2b", "rest_diff", "roadtrip"]:
                    df.at[i, "s_" + f] = rec.get(f, np.nan)
    df["subj_margin"] = np.nan
    for i, r in df.iterrows():
        if not isinstance(r.gkey, str) or r.team2 is None:
            continue
        rec = gm.get(r.gkey)
        if rec is None:
            continue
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
    b["band"] = pd.cut(df.ask, [0.8499, 0.88, 0.91, 0.93, 0.9501],
                       labels=["85-88", "88-91", "91-93", "93-95"]).astype(str)
    b["time"] = pd.cut(df.quote_minutes_before_start, [-1, 15, 30, 60, 180, 720, 1e9],
                       labels=["<15m", "15-30m", "30-60m", "1-3h", "3-12h", "12h+"]).astype(str)
    b["width"] = pd.cut(df.ask - df.bid, [-0.001, 0.011, 0.021, 1.0],
                        labels=["1c", "2c", "3c+"]).astype(str)
    b["month"] = df.date.str[:7].astype(str)
    # NEW schedule dims
    b["any_b2b_game"] = np.where(df.g_any_b2b.isna(), "na",
                                 np.where(df.g_any_b2b == 1, "yes", "no"))
    b["both_b2b_game"] = np.where(df.g_both_b2b.isna(), "na",
                                  np.where(df.g_both_b2b == 1, "yes", "no"))
    b["any_three4_game"] = np.where(df.g_any_three4.isna(), "na",
                                    np.where(df.g_any_three4 == 1, "yes", "no"))
    b["any_four6_game"] = np.where(df.g_any_four6.isna(), "na",
                                   np.where(df.g_any_four6 == 1, "yes", "no"))
    b["min_rest_game"] = np.where(df.g_min_rest.isna(), "na",
                                  np.where(df.g_min_rest <= 1, "b2b",
                                           np.where(df.g_min_rest == 2, "2d", "3d+")))
    has_team = df.team2.notna()
    b["team_b2b"] = np.where(~has_team, "na",
                             np.where(df.s_b2b.isna(), "na",
                                      np.where(df.s_b2b == 1, "yes", "no")))
    b["team_three4"] = np.where(~has_team, "na",
                                np.where(df.s_three4.isna(), "na",
                                         np.where(df.s_three4 == 1, "yes", "no")))
    b["team_four6"] = np.where(~has_team, "na",
                               np.where(df.s_four6.isna(), "na",
                                        np.where(df.s_four6 == 1, "yes", "no")))
    b["team_rest"] = np.where(~has_team, "na",
                              np.where(df.s_rest.isna(), "na",
                                       np.where(df.s_rest <= 1, "b2b",
                                                np.where(df.s_rest == 2, "2d", "3d+"))))
    b["rest_diff"] = np.where(~has_team, "na",
                              np.where(df.s_rest_diff.isna(), "na",
                                       np.where(df.s_rest_diff < 0, "tired",
                                                np.where(df.s_rest_diff > 0, "rested", "even"))))
    b["opp_b2b_team"] = np.where(~has_team, "na",
                                 np.where(df.s_opp_b2b.isna(), "na",
                                          np.where(df.s_opp_b2b == 1, "yes", "no")))
    b["roadtrip_team"] = np.where(~has_team, "na",
                                  np.where(df.s_roadtrip.isna(), "na",
                                           np.where(df.s_roadtrip >= 2, "road2+", "not_road2+")))
    b.columns = ["f_" + c for c in b.columns]
    return b


NEW_DIMS = ["f_any_b2b_game", "f_both_b2b_game", "f_any_three4_game", "f_any_four6_game",
            "f_min_rest_game", "f_team_b2b", "f_team_three4", "f_team_four6",
            "f_team_rest", "f_rest_diff", "f_opp_b2b_team", "f_roadtrip_team"]
CTX_DIMS = ["f_stat", "f_legtype", "f_side", "f_band", "f_time", "f_width", "f_month"]
NEW_NEW = [("f_any_b2b_game", "f_team_b2b"), ("f_team_b2b", "f_team_three4"),
           ("f_team_three4", "f_rest_diff"), ("f_any_three4_game", "f_any_b2b_game"),
           ("f_min_rest_game", "f_rest_diff"), ("f_team_b2b", "f_opp_b2b_team")]
TRIPLES = [("f_stat", "f_any_b2b_game", "f_band"), ("f_stat", "f_any_three4_game", "f_band"),
           ("f_stat", "f_team_three4", "f_band"), ("f_stat", "f_rest_diff", "f_band"),
           ("f_stat", "f_min_rest_game", "f_band"), ("f_legtype", "f_team_b2b", "f_band"),
           ("f_stat", "f_any_four6_game", "f_band"), ("f_side", "f_any_b2b_game", "f_stat")]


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
    if len(g) < 30 or g["game"].nunique() < 5:
        return
    rule = " AND ".join(f"{fn[2:]}={v}" for fn, v in zip(feat_names, vals))
    if rule in SEEN:
        return
    SEEN.add(rule)
    st = C.cluster_stats(g, "y", "game")
    fi = C.fold_info(g, min_n=10)
    out.append({"family": "kalshi_85_95", "depth": depth, "rule": rule,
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
    fdates = {f: [x for x in dates if (("F1" if x < c1 else ("F2" if x < c2 else "F3")) == f)] for f in ["F1", "F2", "F3"]}
    fold_map = {f: {"start": str(min(fdates[f])) if fdates[f] else None,
                    "end": str(max(fdates[f])) if fdates[f] else None} for f in ["F1", "F2", "F3"]}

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

    # blowout diagnostic (post-game, not a filter)
    bl = {}
    def blk(name, g):
        if len(g) == 0:
            bl[name] = {"n": 0}
            return
        st = C.cluster_stats(g, "y", "game")
        bl[name] = {k: st[k] for k in ("n", "hit", "price", "edge", "p2", "games")}
    blk("all", B)
    blk("game_margin_ge3", B[B.g_game_margin >= 3])
    blk("game_margin_le1", B[B.g_game_margin <= 1])
    blk("totals_margin_ge3", B[(B.f_stat == "Total") & (B.g_game_margin >= 3)])
    blk("spread_margin_ge3", B[(B.f_stat == "Spread") & (B.g_game_margin >= 3)])
    blk("points_margin_ge3", B[(B.f_stat == "NHL Points") & (B.g_game_margin >= 3)])
    blk("points_subject_led_ge2", B[(B.f_stat == "NHL Points") & (B.subj_margin >= 2)])
    blk("points_subject_trailed_ge2", B[(B.f_stat == "NHL Points") & (B.subj_margin <= -2)])

    val = {
        "rows": int(len(B)), "games": int(B.game.nunique()), "dates": int(B.date.nunique()),
        "date_range": [str(B.date.min()), str(B.date.max())],
        "stat_family_mix": B.stat_family.value_counts().to_dict(),
        "team_attr_rate": round(float(B.team2.notna().mean()), 4),
        "team_attr_by_stat": {k: round(float(v), 3) for k, v in
                              B.groupby("stat_family").team2.apply(lambda s: s.notna().mean()).items()},
        "game_rest_join_rate": round(float(B.g_any_b2b.notna().mean()), 4),
        "folds": fold_map, "fold_cuts": {"c1": str(c1), "c2": str(c2)},
    }
    meta = {
        "source": "kalshi_legs_85_95.csv.gz (NHL 85-95 pregame, Oct 21 - Dec 26 2026)",
        "validation": val, "folds": fold_map,
        "variants_tested": int(len(L)), "valid_p": int(L.p_cons.notna().sum()),
        "bh_pass": int(L.bh_pass.sum()), "bonf_pass": int(L.bonf_pass.sum()),
        "candidate_pass": int(L.candidate_pass.sum()),
        "bonf_alpha": 0.05 / max(int(L.p_cons.notna().sum()), 1),
        "baseline": C.cluster_stats(B, "y", "game"),
    }
    Path(f"{WORK}/summary_family4_kalshi.json").write_text(json.dumps(js(meta), indent=1, default=str))
    Path(f"{WORK}/blowout_family4_kalshi.json").write_text(json.dumps(js(bl), indent=1, default=str))
    cols = ["depth", "rule", "n", "hit", "price", "edge", "p2", "p_cons", "games", "folds_same_sign",
            "folds_valid", "fold_stable", "bh_pass", "bonf_pass", "candidate_pass"]
    print(json.dumps(js(meta), indent=1, default=str))
    print("TOP by p2:")
    print(L[L.p_cons.notna()].sort_values("p_cons").head(25)[cols].to_string(index=False))
    print("BH keep:")
    print(L[L.bh_pass & (L.edge > 0)].sort_values("edge", ascending=False)[cols].head(20).to_string(index=False))
    print("BH avoid:")
    print(L[L.bh_pass & (L.edge < 0)].sort_values("edge")[cols].head(20).to_string(index=False))
    print("BLOWOUT:", json.dumps(js(bl), default=str)[:1500])


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""GB200-015 refill1 family 2: NHL role/minutes probe (real_legs_preholdout.jsonl, Dec 1-27 2026).

Dedup by ticker, ask 0.80-0.95, hit non-void. NEW role/rest dims + red-team + blowout diagnostics.
Overlaps real discovery dates; NOT independent and NOT holdout. Discovery-only.
"""
import itertools, json
from pathlib import Path
import numpy as np
import pandas as pd

import common_nhl as C

WORK = C.WORK


def load_role():
    rows = []
    with open(f"{C.INPUTS}/real_legs_preholdout.jsonl") as f:
        for line in f:
            r = json.loads(line)
            if str(r.get("sport", "")).lower() == "nhl":
                rows.append(r)
    j = pd.DataFrame(rows)
    j["gcode"] = j.ticker.str.split("-").str[1]
    j["gkey_raw"] = j.gcode.map(C.parse_gk)
    # fallback to date based parse if needed
    df = j[(j.ask >= C.BAND_LO) & (j.ask < C.BAND_HI)].sort_values("placed").drop_duplicates("ticker").copy()
    df["hit"] = df.result.map({"hit": 1.0, "miss": 0.0, "void": np.nan})
    df = df[df.hit.notna()].copy().reset_index(drop=True)
    df["y"] = df.hit - df.ask
    df["price"] = df["ask"]
    df["game_key"] = df.gcode.map(C.gkey_of)
    df["sdate"] = df.game_key.str[:10]
    df["team"] = df.player_team.map(C.canon_team)
    tg, tg_map, gm = C.load_schedule()
    for f in ["rest", "b2b", "three4", "four6", "opp_b2b", "opp_three4", "rest_diff", "roadtrip"]:
        df["s_" + f] = np.nan
    for i, r in df.iterrows():
        if isinstance(r.sdate, str) and r.team is not None:
            rec = tg_map.get((r.sdate, r.team))
            if rec is not None:
                for f in ["rest", "b2b", "three4", "four6", "opp_b2b", "opp_three4", "rest_diff", "roadtrip"]:
                    df.at[i, "s_" + f] = rec.get(f, np.nan)
    # ticker threshold for prop line
    df["thr"] = df.ticker.str.split("-").str[-1].str.extract(r"(\d+)")[0].astype(float)
    return df


def make_feats(df):
    b = pd.DataFrame(index=df.index)
    b["market"] = df.market.astype(str)
    b["side"] = df.side.astype(str)
    b["band"] = pd.cut(df.ask, [0.80, 0.85, 0.90, 0.95], right=False,
                       labels=["80-85", "85-90", "90-95"]).astype(str)
    b["l5_min"] = pd.cut(df.l5_min, [0, 15, 17, 20, 100], right=False,
                         labels=["<15", "15-17", "17-20", "20+"]).astype(str).replace("nan", "unk")
    b["l10_rate"] = pd.cut(df.l10_side_rate, [0, 0.7, 0.9, 0.99, 1.001], right=False,
                           labels=["<0.7", "0.7-0.9", "0.9-0.99", "1.0"]).astype(str).replace("nan", "unk")
    b["l10_mean"] = pd.cut(df.l10_mean, [0, 0.5, 1.0, 2.01], right=False,
                           labels=["<0.5", "0.5-1.0", "1.0+"]).astype(str).replace("nan", "unk")
    b["l10_ppp"] = pd.cut(df.l10_ppp, [0, 1, 2, 4, 100], right=False,
                          labels=["<1", "1-2", "2-4", "4+"]).astype(str).replace("nan", "unk")
    b["n_prior"] = pd.cut(df.n_prior, [0, 20, 30, 100], right=False,
                          labels=["<20", "20-30", "30+"]).astype(str).replace("nan", "unk")
    b["in_game"] = df.placed_in_game.map({True: "in_game", False: "pregame"}).fillna("unk")

    # NEW role dims
    trend = df.l5_min - df.season_min
    ratio = df.l5_min / df.season_min
    b["trend"] = pd.cut(trend, [-10, -1, -0.25, 0.25, 1, 10],
                        labels=["lt_-1", "-1_-025", "-025_025", "025_1", "gt_1"]).astype(str).replace("nan", "na")
    b["ratio"] = pd.cut(ratio, [0, 0.92, 1.0, 1.08, 10],
                        labels=["lt_092", "092_100", "100_108", "gt_108"]).astype(str).replace("nan", "na")
    b["reach"] = pd.cut(df.l10_reach, [-0.01, 0.001, 0.1, 0.2, 0.4, 1.01], right=True,
                        labels=["0", "0_01", "01_02", "02_04", "04plus"]).astype(str).replace("nan", "na")
    b["pos"] = df.pos.fillna("na").astype(str)
    is_prop = df.market.isin(["KXNHLPTS", "KXNHLGOAL", "KXNHLAST"])
    pl = np.where(~is_prop, "na",
                  np.where(df.market == "KXNHLPTS", np.where(df.thr >= 3, "PTS_3+", "PTS_2+"),
                           np.where(df.market == "KXNHLGOAL", np.where(df.thr >= 2, "GOAL_2+", "GOAL_1+"),
                                    "AST_2+")))
    b["prop_line"] = pl
    b["l5_18"] = np.where(df.l5_min.isna(), "na", np.where(df.l5_min >= 18, "ge18", "lt18"))
    b["rest_own"] = np.where(df.s_rest.isna(), "na",
                             np.where(df.s_rest <= 1, "b2b", np.where(df.s_rest == 2, "2d", "3d+")))
    b["three4_own"] = np.where(df.s_three4.isna(), "na", np.where(df.s_three4 == 1, "yes", "no"))
    b["four6_own"] = np.where(df.s_four6.isna(), "na", np.where(df.s_four6 == 1, "yes", "no"))
    b["opp_b2b_s"] = np.where(df.s_opp_b2b.isna(), "na", np.where(df.s_opp_b2b == 1, "yes", "no"))
    b["rest_diff"] = np.where(df.s_rest_diff.isna(), "na",
                              np.where(df.s_rest_diff < 0, "tired",
                                       np.where(df.s_rest_diff > 0, "rested", "even")))
    b["roadtrip"] = np.where(df.s_roadtrip.isna(), "na",
                             np.where(df.s_roadtrip >= 2, "road2+", "not_road2+"))
    b.columns = ["f_" + c for c in b.columns]
    return b


NEW_DIMS = ["f_trend", "f_ratio", "f_reach", "f_pos", "f_prop_line", "f_l5_18", "f_rest_own",
            "f_three4_own", "f_four6_own", "f_opp_b2b_s", "f_rest_diff", "f_roadtrip"]
CTX_DIMS = ["f_market", "f_side", "f_band", "f_l5_min", "f_l10_rate", "f_l10_mean",
            "f_l10_ppp", "f_n_prior", "f_in_game"]
NEW_NEW = [("f_trend", "f_reach"), ("f_trend", "f_rest_own"), ("f_trend", "f_three4_own"),
           ("f_reach", "f_three4_own"), ("f_reach", "f_rest_own"), ("f_pos", "f_prop_line"),
           ("f_trend", "f_l5_18"), ("f_ratio", "f_rest_own"), ("f_rest_diff", "f_rest_own")]
TRIPLES = [("f_market", "f_trend", "f_band"), ("f_market", "f_reach", "f_band"),
           ("f_market", "f_rest_own", "f_band"), ("f_market", "f_three4_own", "f_band"),
           ("f_trend", "f_l5_min", "f_market"), ("f_reach", "f_l5_min", "f_market"),
           ("f_market", "f_ratio", "f_l10_rate"), ("f_market", "f_prop_line", "f_band"),
           ("f_side", "f_trend", "f_market"), ("f_rest_own", "f_market", "f_l5_min"),
           ("f_three4_own", "f_market", "f_prop_line"), ("f_four6_own", "f_market", "f_band")]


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
    if len(g) < 25 or g["game_key"].nunique() < 5:
        return
    rule = " AND ".join(f"{fn[2:]}={v}" for fn, v in zip(feat_names, vals))
    if rule in SEEN:
        return
    SEEN.add(rule)
    st = C.cluster_stats(g, "y", "game_key")
    fi = C.fold_info(g, min_n=8)
    out.append({"family": "role_probe", "depth": depth, "rule": rule,
                "dims": "|".join(f[2:] for f in feat_names), **st, **fi,
                "p_date": C.date_p(g, "date"),
                "direction": "keep" if st["edge"] > 0 else "avoid"})


def main():
    df = load_role()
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
    L.to_csv(f"{WORK}/ledger_family2_role.csv", index=False)
    L.to_json(f"{WORK}/ledger_family2_role.jsonl", orient="records", lines=True)

    # red-team of prior role candidates
    rt = {}
    rt["baseline"] = C.cluster_stats(B, "y", "game_key")
    rt["baseline_p_date"] = round(C.date_p(B, "date"), 4)
    def chk(name, mask):
        g = B[mask]
        if len(g) == 0:
            rt[name] = {"n": 0}
            return
        st = C.cluster_stats(g, "y", "game_key")
        st["p_date"] = round(C.date_p(g, "date"), 4)
        st["fold_stable"] = bool(C.fold_info(g, min_n=8)["fold_stable"])
        g1 = g[g.date <= "2026-12-12"]
        g2 = g[g.date >= "2026-12-13"]
        st["H1_Dec02_12"] = {k: C.cluster_stats(g1, "y", "game_key").get(k) for k in ("n", "hit", "price", "edge", "p2")} if len(g1) else {"n": 0}
        st["H2_Dec13_27"] = {k: C.cluster_stats(g2, "y", "game_key").get(k) for k in ("n", "hit", "price", "edge", "p2")} if len(g2) else {"n": 0}
        vc = g.date.value_counts()
        st["date_conc"] = {"n_dates": int(g.date.nunique()), "max_date_share": round(float(vc.iloc[0] / len(g)), 3), "max_date": str(vc.index[0])}
        # leave-one-date-out
        eds = []
        for dt in sorted(g.date.unique()):
            gg = g[g.date != dt]
            if len(gg) >= 10:
                eds.append(float(gg.y.mean()))
        st["loo_date_edge_minmax"] = [round(min(eds), 4), round(max(eds), 4)] if eds else None
        rt[name] = st
    chk("prior_l10_mean_ge1", B.f_l10_mean == "1.0+")
    chk("prior_l10_rate_07_09", B.f_l10_rate == "0.7-0.9")
    chk("prior_band90_95_l10_rate_07_09", (B.f_band == "90-95") & (B.f_l10_rate == "0.7-0.9"))
    chk("prior_l5_min_lt15", B.f_l5_min == "<15")
    chk("prior_l5_min_20plus", B.f_l5_min == "20+")
    chk("prior_n_prior_20_30", B.f_n_prior == "20-30")
    # new-feature confound checks on prior candidates
    for nm, msk in [("l10_mean_ge1", B.f_l10_mean == "1.0+"),
                    ("l10_rate_07_09", B.f_l10_rate == "0.7-0.9")]:
        g = B[msk]
        rt[nm + "_pts_only"] = {k: C.cluster_stats(g[g.market == "KXNHLPTS"], "y", "game_key").get(k) for k in ("n", "hit", "price", "edge", "p2")}
        rt[nm + "_nonpts"] = {k: C.cluster_stats(g[g.market != "KXNHLPTS"], "y", "game_key").get(k) for k in ("n", "hit", "price", "edge", "p2")}
        rt[nm + "_excl_H1"] = {k: C.cluster_stats(g[g.date >= "2026-12-13"], "y", "game_key").get(k) for k in ("n", "hit", "price", "edge", "p2")}
        rt[nm + "_rest3plus"] = {k: C.cluster_stats(g[g.f_rest_own == "3d+"], "y", "game_key").get(k) for k in ("n", "hit", "price", "edge", "p2")}
        rt[nm + "_non_three4"] = {k: C.cluster_stats(g[g.f_three4_own == "no"], "y", "game_key").get(k) for k in ("n", "hit", "price", "edge", "p2")}

    # post-game blowout + role realization diagnostics
    bl = {}
    props = B[B.minutes.notna()].copy()
    props["margin_abs"] = props.game_margin_abs
    def blk(name, g):
        if len(g) == 0:
            bl[name] = {"n": 0}
            return
        st = C.cluster_stats(g, "y", "game_key")
        bl[name] = {k: st[k] for k in ("n", "hit", "price", "edge", "p2", "games")}
        bl[name]["mean_minutes"] = round(float(g.minutes.mean()), 2)
        bl[name]["mean_l5_min"] = round(float(g.l5_min.mean()), 2)
        bl[name]["mean_min_minus_l5"] = round(float((g.minutes - g.l5_min).mean()), 2)
    blk("props_all_with_minutes", props)
    blk("props_team_trailed_ge2", props[props.team_margin <= -2])
    blk("props_team_led_ge2", props[props.team_margin >= 2])
    blk("props_close_margin_le1", props[props.team_margin.abs() <= 1])
    blk("props_game_margin_ge3", props[props.game_margin_abs >= 3])
    blk("props_game_margin_le1", props[props.game_margin_abs <= 1])
    blk("role_minutes_le_l5_minus3", props[props.minutes <= props.l5_min - 3])
    blk("role_minutes_lt15", props[props.minutes < 15])
    blk("role_minutes_ge_l5", props[props.minutes >= props.l5_min])
    blk("role_hit_minutes_shortfall", props[props.hit == 1])
    blk("role_miss_minutes_shortfall", props[props.hit == 0])
    # minutes shortfall by pregame l5_min bin
    for lvl in ["<15", "15-17", "17-20", "20+"]:
        g = props[props.f_l5_min == lvl]
        bl["props_" + lvl] = {"n": int(len(g)), "mean_minutes": round(float(g.minutes.mean()), 2) if len(g) else None,
                              "hit": round(float(g.hit.mean()), 4) if len(g) else None,
                              "edge": round(float(g.y.mean()), 4) if len(g) else None}

    meta = {
        "source": "real_legs_preholdout.jsonl (NHL 80-95, dedup ticker, hit non-void, Dec 1-27 2026)",
        "rows": int(len(B)), "games": int(B.game_key.nunique()), "dates": int(B.date.nunique()),
        "date_range": [str(B.date.min()), str(B.date.max())],
        "market_mix": B.market.value_counts().to_dict(),
        "role_nonnull_rows": int(B.l5_min.notna().sum()),
        "folds": fold_map, "fold_cuts": {"c1": str(c1), "c2": str(c2)},
        "variants_tested": int(len(L)), "valid_p": int(L.p_cons.notna().sum()),
        "bh_pass": int(L.bh_pass.sum()), "bonf_pass": int(L.bonf_pass.sum()),
        "candidate_pass": int(L.candidate_pass.sum()),
        "bonf_alpha": 0.05 / max(int(L.p_cons.notna().sum()), 1),
        "baseline": rt["baseline"],
        "note": "overlaps discovery dates; NOT independent, NOT holdout",
    }
    Path(f"{WORK}/summary_family2_role.json").write_text(json.dumps(js(meta), indent=1, default=str))
    Path(f"{WORK}/redteam_family2_role.json").write_text(json.dumps(js(rt), indent=1, default=str))
    Path(f"{WORK}/blowout_family2_role.json").write_text(json.dumps(js(bl), indent=1, default=str))
    cols = ["depth", "rule", "n", "hit", "price", "edge", "p2", "p_cons", "games", "folds_same_sign",
            "folds_valid", "fold_stable", "bh_pass", "bonf_pass", "candidate_pass"]
    print(json.dumps(js(meta), indent=1, default=str))
    print("TOP by p2:")
    print(L[L.p_cons.notna()].sort_values("p_cons").head(25)[cols].to_string(index=False))
    print("BH keep:")
    print(L[L.bh_pass & (L.edge > 0)].sort_values("edge", ascending=False)[cols].head(20).to_string(index=False))
    print("BH avoid:")
    print(L[L.bh_pass & (L.edge < 0)].sort_values("edge")[cols].head(20).to_string(index=False))
    print("CANDIDATES:")
    print(L[L.candidate_pass][cols].to_string(index=False))
    print("REDTEAM:", json.dumps(js(rt), default=str)[:2500])
    print("BLOWOUT:", json.dumps(js(bl), default=str)[:2000])


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""GB200-007-R3 supporting / replication (NBA only, read-only inputs).

1) Kalshi 85-95 quote universe: NEW variants + red-team of new/top cells
   (independent universe, no holdout rows Oct 21 - Dec 26 2026).
2) fs_parlay_legs NBA 0.80-0.95 translated_main_fair = SYNTHETIC ZERO-VIG
   (fair==ask): descriptive structural hit-rate comparisons ONLY; NO ROI/edge
   claims (CoS-064 guardrail).
3) real-vig consensus_main baseline reported separately (band rows only; tiny n).
4) Post-game blowout diagnostic for new schedule/role segments (not a filter).
"""
import hashlib
import json
import os

import numpy as np
import pandas as pd

import common_r5 as C
from variants_r5 import build_kalshi_variants, build_fs_descriptive

FS = f"{C.DATA}/fs_parlay_legs.parquet"
OUT = C.WORK
BASE = "/workspace/master-betting/research/freebuff_runs"


def cluster_var_mean(r, clusters):
    r = np.asarray(r, dtype=float)
    n = len(r)
    if n < 3:
        return np.nan
    mu = r.mean()
    grp = pd.Series(r).groupby(pd.Series(np.asarray(clusters)).values)
    sums = grp.sum().values
    sizes = grp.size().values
    G = len(sums)
    if G < 2:
        return np.nan
    cs = sums - sizes * mu
    return (G / (G - 1.0)) * np.sum(cs ** 2) / (n ** 2)


def two_group_diff(hit, mask, clusters):
    m = np.asarray(mask, dtype=bool)
    h = np.asarray(hit, dtype=float)
    c = np.asarray(clusters)
    h1, c1 = h[m], c[m]
    h0, c0 = h[~m], c[~m]
    if len(h1) < 2 or len(h0) < 2:
        return None, None
    d = h1.mean() - h0.mean()
    v1 = cluster_var_mean(h1, c1)
    v0 = cluster_var_mean(h0, c0)
    if pd.isna(v1) or pd.isna(v0) or (v1 + v0) <= 0:
        return float(d), None
    z = d / np.sqrt(v1 + v0)
    return float(d), float(2 * C.stats.norm.sf(abs(z)))


def fs_analysis():
    cols = ["season", "price_source", "fair", "ask", "hit", "gid", "date", "market", "side",
            "f_rest_days", "f_b2b", "f_three_in_four", "f_opp_b2b", "f_blowout_rate",
            "f_min_mean", "f_min_sd", "f_pct_min24", "f_pct_min20", "f_n_prior", "f_travel",
            "f_tz", "f_abs_spread", "f_pace", "f_dvp", "f_prior_over", "f_prior_miss"]
    fs = pd.read_parquet(FS, columns=cols, filters=[("sport", "==", "NBA")])
    tr = fs[(fs["price_source"] == "translated_main_fair") &
            (fs["ask"] >= C.BAND_LO) & (fs["ask"] < C.BAND_HI)].copy()
    cm = fs[(fs["price_source"] == "consensus_main") &
            (fs["ask"] >= C.BAND_LO) & (fs["ask"] < C.BAND_HI)].copy()

    prior_fs = set()
    for p in [f"{BASE}/00_FBQ-GB200-007-R2_work/fs_descriptive_ledger.jsonl",
              f"{BASE}/00_FBQ-GB200-007-R2_refill2_work/fs_descriptive_ledger.jsonl",
              f"{BASE}/00_FBQ-GB200-007-R2_refill3_work/fs_descriptive_ledger.jsonl"]:
        if os.path.exists(p):
            for line in open(p):
                if line.strip():
                    prior_fs.add(json.loads(line)["rule"])

    seasons = sorted(tr["season"].unique())
    rows, skipped = [], []
    seen = set()
    for v in build_fs_descriptive(tr):
        if v["rule"] in prior_fs:
            skipped.append({"rule": v["rule"], "dup_rule_name": True})
            continue
        sel = pd.Series(v["mask"], index=tr.index)
        mk = hashlib.md5(np.packbits(v["mask"].astype(np.uint8)).tobytes()).hexdigest()
        if mk in seen:
            skipped.append({"rule": v["rule"], "dup_of_new": True})
            continue
        seen.add(mk)
        sub = tr[sel]
        if len(sub) == 0:
            skipped.append({"rule": v["rule"], "empty": True})
            continue
        hit = float(sub["hit"].mean())
        diff, p_diff = two_group_diff(tr["hit"].values, sel, tr["gid"].values)
        annual = []
        for s in seasons:
            ts = tr[tr["season"] == s]
            ssel = sel[ts.index]
            a, b = ts[ssel], ts[~ssel]
            if len(a) >= 20 and len(b) >= 20:
                annual.append(float(a["hit"].mean() - b["hit"].mean()))
        rows.append({
            "source": "fs_parlay_legs.translated_main_fair",
            "synthetic_zero_vig": True, "eligible_for_edge_claim": False,
            "sport": "nba", "rule": v["rule"], "family": v["family"],
            "n": int(len(sub)), "hit": hit, "synthetic_fair": float(sub["ask"].mean()),
            "comp_hit": float(tr.loc[~sel, "hit"].mean()),
            "hit_diff_vs_comp": diff, "p_game_cluster_diff": p_diff,
            "season_same_sign": int(sum(1 for d in annual if np.sign(d) == np.sign(diff))),
            "season_valid": len(annual), "season_diffs": annual,
        })
    qv, ranked, bhp = C.bh_pass([r["p_game_cluster_diff"] for r in rows], q=0.10)
    for r, q, b in zip(rows, qv, bhp):
        r["bh_q_descriptive"] = float(q)
        r["bh_pass_descriptive"] = bool(b)

    rv = []
    if len(cm):
        rv.append({"source": "fs_parlay_legs.consensus_main", "real_vig": True,
                   "eligible_for_edge_claim": True, "sport": "nba", "rule": "baseline band 0.80-0.95",
                   "n": int(len(cm)), "games": int(cm["gid"].nunique()),
                   "hit": float(cm["hit"].mean()), "ask": float(cm["ask"].mean()),
                   "hit_minus_ask": float(cm["hit"].mean() - cm["ask"].mean())})
    return rows, rv, {"n": len(tr), "hit": float(tr["hit"].mean()),
                      "ask": float(tr["ask"].mean()) if len(tr) else None,
                      "n_consensus_band": len(cm)}, skipped


def prior_kalshi_names():
    names = set()
    for p in [f"{BASE}/00_FBQ-GB200-007-R2_work/kalshi_replication_ledger.csv",
              f"{BASE}/00_FBQ-GB200-007-R2_refill2_work/kalshi_replication_ledger.csv",
              f"{BASE}/00_FBQ-GB200-007-R2_refill3_work/kalshi_replication_ledger.csv"]:
        if os.path.exists(p):
            names.update(pd.read_csv(p, usecols=["rule"])["rule"].astype(str).tolist())
    return names


def kalshi_analysis():
    kal, tg, glev = C.load_kalshi()
    base_all = C.summarize(kal, pd.Series(True, index=kal.index), price_col="ask")
    base_all_mid = C.summarize(kal, pd.Series(True, index=kal.index), price_col="mid")
    team_known = kal["rest_s"].notna()
    base_team = C.summarize(kal, team_known, price_col="ask")

    prior_names = prior_kalshi_names()
    seen, rows, skipped = set(), [], []
    for v in build_kalshi_variants(kal):
        if v["rule"] in prior_names:
            skipped.append({"rule": v["rule"], "dup_rule_name": True})
            continue
        mk = hashlib.md5(np.packbits(v["mask"].astype(np.uint8)).tobytes()).hexdigest()
        if mk in seen:
            skipped.append({"rule": v["rule"], "dup_of_new": True})
            continue
        seen.add(mk)
        s = C.summarize(kal, pd.Series(v["mask"], index=kal.index), price_col="ask")
        sm = C.summarize(kal, pd.Series(v["mask"], index=kal.index), price_col="mid")
        if s["n"] == 0:
            skipped.append({"rule": v["rule"], "empty": True})
            continue
        rows.append({
            "variant_id": f"K5R{len(rows)+1:03d}", "sport": "nba",
            "rule": v["rule"], "family": v["family"],
            **{k: s[k] for k in ("n", "games", "dates", "hits", "hit", "price", "edge",
                                 "wilson_lo", "p_game", "p_date", "p_binom", "p_cons",
                                 "fold_n_valid", "fold_same_sign", "fold_min_edge", "fold_stable")},
            "edge_mid": sm["edge"], "price_mid": sm["price"], "p_cons_mid": sm["p_cons"],
            "fold_stable_mid": sm["fold_stable"],
            "fold1_n": s["folds"][1]["n"], "fold1_edge": s["folds"][1]["edge"],
            "fold2_n": s["folds"][2]["n"], "fold2_edge": s["folds"][2]["edge"],
            "fold3_n": s["folds"][3]["n"], "fold3_edge": s["folds"][3]["edge"],
        })
    led = pd.DataFrame(rows)
    if len(led):
        m = len(led)
        qv, ranked, bh = C.bh_pass(led["p_cons"].values, q=0.10)
        led["bh_q"] = qv
        led["bh_pass_q10"] = bh
        led["bonferroni_pass"] = led["p_cons"].values <= (0.05 / m)
        led["bonferroni_alpha"] = 0.05 / m
    meta = {
        "baseline_all": base_all, "baseline_all_mid": base_all_mid,
        "baseline_team_known": base_team,
        "variants_defined": int(len(build_kalshi_variants(kal))),
        "variants_tested": int(len(led)),
        "variants_skipped": skipped,
        "bh_pass_count": int(led["bh_pass_q10"].sum()) if len(led) else 0,
        "fold_stable_count": int(led["fold_stable"].sum()) if len(led) else 0,
        "n_rows": int(len(kal)), "n_games": int(kal["game_key"].nunique()),
        "date_min": str(kal["date"].min()), "date_max": str(kal["date"].max()),
    }
    return kal, meta, led


def kalshi_redteam(kal, led):
    rows = []
    ask = kal["ask"]
    qm = kal["quote_minutes_before_start"]
    props = kal["stat_family"].isin(["PTS", "REB", "AST", "3PM"])
    mon = pd.to_datetime(kal["date"]).dt.month
    early, dec = mon <= 11, mon == 12

    def add(kind, rule, mask, price_col="ask", extra=None, logs=False):
        m = np.asarray(mask.fillna(False) if hasattr(mask, "fillna") else mask, dtype=bool)
        s = C.summarize(kal, pd.Series(m, index=kal.index), price_col=price_col)
        sm = C.summarize(kal, pd.Series(m, index=kal.index), price_col="mid")
        row = {"kind": kind, "rule": rule, "family": "kalshi_redteam_r5",
               "n": s["n"], "games": s["games"], "dates": s["dates"],
               "hits": s["hits"], "hit": s["hit"], "price": s["price"], "edge": s["edge"],
               "edge_mid": sm["edge"], "p_cons": s["p_cons"],
               "fold_stable": s["fold_stable"]}
        if logs and s["n"] >= 5:
            idx = kal.index[m]
            base = s["edge"]
            if base is not None:
                worst_g, worst_d = base, base
                for g in kal.loc[idx, "game_key"].unique():
                    keep = (kal["game_key"] != g).values
                    ss = C.summarize(kal, pd.Series(m & keep, index=kal.index), price_col=price_col)
                    if ss["n"] >= 5 and ss["edge"] is not None:
                        worst_g = min(worst_g, ss["edge"]) if base < 0 else max(worst_g, ss["edge"])
                for dt in kal.loc[idx, "date"].unique():
                    keep = (kal["date"] != dt).values
                    ss = C.summarize(kal, pd.Series(m & keep, index=kal.index), price_col=price_col)
                    if ss["n"] >= 5 and ss["edge"] is not None:
                        worst_d = min(worst_d, ss["edge"]) if base < 0 else max(worst_d, ss["edge"])
                row["logo_worst_edge"] = worst_g
                row["lodo_worst_edge"] = worst_d
        if extra:
            row.update(extra)
        rows.append(row)

    # Red-team top 4 new cells by |edge| among p_cons < 0.30 (if any)
    top = led[led["p_cons"] < 0.30].sort_values("edge", key=lambda x: -x.abs()).head(4)
    kmasks = {v["rule"]: v["mask"] for v in build_kalshi_variants(kal)}
    for r in top.itertuples():
        m = kmasks.get(r.rule)
        if m is None:
            continue
        add("logo_lodo", f"K5: {r.rule}", m, logs=True)
        add("month_split", f"K5: {r.rule} | Oct+Nov", np.asarray(m) & np.asarray(early), logs=False)
        add("month_split", f"K5: {r.rule} | Dec", np.asarray(m) & np.asarray(dec), logs=False)
        add("complement", f"K5: not ({r.rule})", ~np.asarray(m))

    # new-feature thresholds / month splits / complements
    for nm, m in [
        ("rest_s>=5", kal["rest_s"] >= 5),
        ("rest_s==4", kal["rest_s"] == 4),
        ("next_gap>=3", kal["next_gap"] >= 3),
        ("b2b_long", kal["b2b_long"] == 1),
        ("b2b_short", kal["b2b_short"] == 1),
        ("away_streak>=4", kal["away_streak"] >= 4),
        ("tz_cross3", kal["tz_cross3"] == 1),
        ("venue_altitude", kal["venue_altitude"] == 1),
        ("slate_n_games>=10", kal["slate_n_games"] >= 10),
        ("slate_n_games<=4", kal["slate_n_games"] <= 4),
        ("et_hour>=22", kal["et_hour"] >= 22),
        ("gp_season<=10", kal["gp_season"] <= 10),
        ("home_after_road", kal["home_after_road"] == 1),
        ("first_road_game", kal["first_road_game"] == 1),
    ]:
        add("new_feature", f"K5 profile: {nm}", m, logs=True)
        add("month_split", f"K5 profile: {nm} | Oct+Nov", np.asarray(m) & np.asarray(early))
        add("month_split", f"K5 profile: {nm} | Dec", np.asarray(m) & np.asarray(dec))

    for cut in (0.90, 0.92):
        add("threshold", f"K5: rest_s>=5 & ask>={cut}", (kal["rest_s"] >= 5) & (ask >= cut))
        add("threshold", f"K5: next_gap>=3 & ask>={cut}", (kal["next_gap"] >= 3) & (ask >= cut))
    add("threshold", "K5: slate_n_games>=10 & props", (kal["slate_n_games"] >= 10) & props)
    add("threshold", "K5: venue_altitude & ask>=0.90",
        (kal["venue_altitude"] == 1) & (ask >= 0.90))
    add("threshold", "K5: et_hour>=22 & quote<60m", (kal["et_hour"] >= 22) & (qm < 60))
    return pd.DataFrame(rows)


def blowout_diag(disc):
    rows = []
    bl = disc["blowout20"].astype("boolean")
    valid = bl.notna()
    b = bl.fillna(False).astype(bool)
    am = disc["act_min"]
    segs = [
        ("all band legs", pd.Series(True, index=disc.index)),
        ("b2b_long", disc["b2b_long"] == 1),
        ("b2b_short", disc["b2b_short"] == 1),
        ("rest_days>=4", disc["rest_days"] >= 4),
        ("rest_days>=5", disc["rest_days"] >= 5),
        ("away_streak>=4", disc["away_streak"] >= 4),
        ("tz_cross3", disc["tz_cross3"] == 1),
        ("venue_altitude", disc["venue_altitude"] == 1),
        ("slate_n_games>=10", disc["slate_n_games"] >= 10),
        ("slate_n_games<=4", disc["slate_n_games"] <= 4),
        ("next_gap>=3", disc["next_gap"] >= 3),
        ("gp_season<=10", disc["gp_season"] <= 10),
        ("start_rate in (0.2,0.4]", (disc["base_start_rate_l10"] > 0.2) & (disc["base_start_rate_l10"] <= 0.4)),
        ("start_sometimes & l5>=25", ((disc["base_start_rate_l10"] > 0) &
                                      (disc["base_start_rate_l10"] <= 0.5) & (disc["base_l5_min"] >= 25))),
        ("start_sometimes & three_in_five", ((disc["base_start_rate_l10"] > 0) &
                                             (disc["base_start_rate_l10"] <= 0.5) & (disc["three_in_five"] == 1))),
        ("monotone rise", ((disc["base_l5_min"] > disc["base_l10_min"]) &
                           (disc["base_l10_min"] > disc["base_season_min"]))),
        ("abs_spread<=1", disc["abs_spread"] <= 1),
        ("abs_spread<=3 & three_in_four", (disc["abs_spread"] <= 3) & (disc["three_in_four"] == 1)),
        ("props", disc["is_prop"] == True),
    ]
    for nm, mask in segs:
        m = mask.fillna(False).astype(bool) & valid
        sub = disc[m]
        if len(sub) == 0:
            continue
        s_all = C.summarize(disc, mask.fillna(False).astype(bool))
        ss_b = sub[b.loc[sub.index]]
        ss_n = sub[~b.loc[sub.index]]
        def _e(x):
            return float(x["hit"].mean() - x["price"].mean()) if len(x) else None
        rows.append({
            "segment": nm, "n": int(len(sub)),
            "blowout_rate": float(b.loc[sub.index].mean()) if len(sub) else None,
            "hit": float(sub["hit"].mean()), "price": float(sub["price"].mean()),
            "edge": float(sub["hit"].mean() - sub["price"].mean()),
            "n_blowout": int(len(ss_b)), "hit_blowout": float(ss_b["hit"].mean()) if len(ss_b) else None,
            "edge_blowout": _e(ss_b),
            "n_nonblowout": int(len(ss_n)),
            "hit_nonblowout": float(ss_n["hit"].mean()) if len(ss_n) else None,
            "edge_nonblowout": _e(ss_n),
            "mean_act_min": float(am.loc[sub.index].mean()) if am.loc[sub.index].notna().any() else None,
            "n_valid_blowout": int(len(sub)),
        })
    return pd.DataFrame(rows)


def main():
    fs_rows, rv_rows, fs_meta, fs_skipped = fs_analysis()
    kal, kal_meta, kal_led = kalshi_analysis()
    krt = kalshi_redteam(kal, kal_led)
    real, tg, glev = C.load_real()
    band = real[C.in_band(real)]
    disc = band[band["is_holdout"] == 0].copy()
    bd = blowout_diag(disc)

    kal_led.to_csv(f"{OUT}/kalshi_replication_ledger.csv", index=False)
    krt.to_csv(f"{OUT}/kalshi_redteam_ledger.csv", index=False)
    bd.to_csv(f"{OUT}/blowout_diagnostic.csv", index=False)
    with open(f"{OUT}/fs_descriptive_ledger.jsonl", "w") as f:
        for r in fs_rows:
            f.write(json.dumps(C.clean_json(r)) + "\n")
    with open(f"{OUT}/real_vig_band_ledger.jsonl", "w") as f:
        for r in rv_rows:
            f.write(json.dumps(C.clean_json(r)) + "\n")

    with open(f"{OUT}/multiple_testing_ledger_007r3.jsonl", "a") as f:
        for r in fs_rows:
            f.write(json.dumps(C.clean_json({"lane": "GB200-007-R3",
                                             "group": "fs_descriptive_synthetic_no_edge", **r})) + "\n")
        for r in rv_rows:
            f.write(json.dumps(C.clean_json({"lane": "GB200-007-R3",
                                             "group": "real_vig_baseline", **r})) + "\n")
        for r in kal_led.to_dict("records"):
            f.write(json.dumps(C.clean_json({"lane": "GB200-007-R3",
                                             "group": "kalshi_replication", **r})) + "\n")
        for r in krt.to_dict("records"):
            f.write(json.dumps(C.clean_json({"lane": "GB200-007-R3",
                                             "group": "kalshi_redteam_diag", **r})) + "\n")
        for r in bd.to_dict("records"):
            f.write(json.dumps(C.clean_json({"lane": "GB200-007-R3",
                                             "group": "blowout_diag_postgame", **r})) + "\n")

    summary = {
        "fs_parlay_legs": {
            "warning": "translated_main_fair has fair==ask (zero-vig synthetic); descriptive "
                       "hit-rate only; banned for ROI/EDGE claims (CoS-064).",
            "band_rows": fs_meta, "skipped": fs_skipped,
            "n_variants_descriptive": len(fs_rows),
            "bh_pass_descriptive_count": int(sum(1 for r in fs_rows if r["bh_pass_descriptive"])),
            "rows": fs_rows,
        },
        "real_vig_band": {"rows": rv_rows},
        "kalshi_universe": {**kal_meta,
                            "top_by_p_cons": kal_led.sort_values("p_cons").head(12)[
                                ["variant_id", "rule", "n", "games", "hit", "price", "edge",
                                 "edge_mid", "p_cons", "bh_q", "fold_stable"]].to_dict("records")
                            if len(kal_led) else []},
        "kalshi_redteam": {"rows": len(krt), "table": krt.to_dict("records")},
        "blowout_diag": {"rows": len(bd), "table": bd.to_dict("records")},
    }
    with open(f"{OUT}/supporting_summary.json", "w") as f:
        json.dump(C.clean_json(summary), f, indent=1)

    print("FS descriptive n=", fs_meta["n"], "hit=", round(fs_meta["hit"], 4),
          "ask=", round(fs_meta["ask"], 4), "skipped", fs_skipped)
    print("FS descriptive BH passes:", summary["fs_parlay_legs"]["bh_pass_descriptive_count"],
          "of", len(fs_rows))
    for r in sorted(fs_rows, key=lambda x: -(abs(x["hit_diff_vs_comp"] or 0)))[:8]:
        print("  ", r["rule"], "n=", r["n"], "diff=", round(r["hit_diff_vs_comp"], 4),
              "p=", r["p_game_cluster_diff"], "seasons=", f"{r['season_same_sign']}/{r['season_valid']}")
    print("Real-vig band rows:", len(rv_rows))
    for r in rv_rows:
        print("  ", r["rule"], r["n"], round(r["hit"], 4), round(r["ask"], 4), round(r["hit_minus_ask"], 4))
    print("Kalshi baseline: n=", kal_meta["baseline_all"]["n"],
          "hit=", round(kal_meta["baseline_all"]["hit"], 4),
          "ask=", round(kal_meta["baseline_all"]["price"], 4),
          "edge=", round(kal_meta["baseline_all"]["edge"] * 100, 2),
          "mid edge=", round(kal_meta["baseline_all_mid"]["edge"] * 100, 2))
    print("Kalshi new variants:", kal_meta["variants_tested"], "defined:", kal_meta["variants_defined"],
          "skipped:", kal_meta["variants_skipped"],
          "BH pass:", kal_meta["bh_pass_count"], "fold stable:", kal_meta["fold_stable_count"])
    if len(kal_led):
        print(kal_led.sort_values("p_cons").head(15)[
            ["variant_id", "rule", "n", "games", "hit", "price", "edge", "edge_mid",
             "p_cons", "bh_q", "fold_stable"]].to_string(index=False))
    print("Kalshi redteam rows:", len(krt))
    for r in krt.to_dict("records"):
        print("  ", r["kind"], "|", r["rule"], "n=", r["n"], "edge=", round(r["edge"], 4) if pd.notna(r["edge"]) else None,
              "mid=", round(r["edge_mid"], 4) if pd.notna(r["edge_mid"]) else None,
              "p=", round(r["p_cons"], 4) if pd.notna(r["p_cons"]) else None,
              "logo=", round(r["logo_worst_edge"], 4) if pd.notna(r.get("logo_worst_edge")) else None,
              "lodo=", round(r["lodo_worst_edge"], 4) if pd.notna(r.get("lodo_worst_edge")) else None)
    print("Blowout diag rows:", len(bd))
    print(bd.to_string(index=False))


if __name__ == "__main__":
    main()

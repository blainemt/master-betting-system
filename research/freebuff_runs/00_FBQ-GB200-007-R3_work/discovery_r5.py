#!/usr/bin/env python3
"""GB200-007-R3 discovery scan (NBA, discovery rows only).

- Formal new-variant family: real-leg masks from variants_r5.build_real_variants,
  deduped by mask fingerprint against pass1/R2/refill2/refill3 builders AND the
  supervisor leg_filter_scan_nba.csv cells; BH q=0.10 + Bonferroni.
- Red-team diagnostics of prior-pass top signals (LOGO/LODO, thresholds, exact
  start-rate profile, month splits, price/market stratification, player/team LOO,
  complements) -- logged separately, NOT in the formal BH family.
Writes: discovery_ledger.csv, redteam_ledger.csv,
multiple_testing_ledger_007r3.jsonl (part 1), discovery_summary.json.
"""
import hashlib
import importlib.util
import json
import os

import numpy as np
import pandas as pd

import common_r5 as C
from variants_r5 import build_real_variants

OUT = C.WORK
BASE = "/workspace/master-betting/research/freebuff_runs"
NEED_COLS = ["price", "hit", "game_key", "placed_date"]


def fp(mask):
    return hashlib.md5(np.packbits(np.asarray(mask, dtype=np.uint8)).tobytes()).hexdigest()


def load_prior():
    """Return (prior_rule_names, prior_fp_dict) for dedupe."""
    names = set()
    fps = {}
    ledgers = [
        f"{BASE}/gb200_007_nba_minutes_rest/discovery_ledger.csv",
        f"{BASE}/00_FBQ-GB200-007-R2_work/discovery_ledger.csv",
        f"{BASE}/00_FBQ-GB200-007-R2_refill2_work/discovery_ledger.csv",
        f"{BASE}/00_FBQ-GB200-007-R2_refill3_work/discovery_ledger.csv",
    ]
    for p in ledgers:
        if os.path.exists(p):
            df = pd.read_csv(p, usecols=["rule"])
            names.update(df["rule"].astype(str).tolist())
    return names, fps


def prior_masks(disc):
    """Reconstruct prior formal masks (p1/p2/r2/r3 builders + supervisor sweep)."""
    out = {}
    specs = [
        ("pass1", f"{BASE}/gb200_007_nba_minutes_rest/variants.py", "build_variants"),
        ("pass2", f"{BASE}/00_FBQ-GB200-007-R2_work/variants_r2.py", "build_real_variants"),
        ("refill2", f"{BASE}/00_FBQ-GB200-007-R2_refill2_work/variants_r3.py", "build_real_variants"),
        ("refill3", f"{BASE}/00_FBQ-GB200-007-R2_refill3_work/variants_r4.py", "build_real_variants"),
    ]
    d2 = disc.copy()
    d2["any_three_in_four"] = ((d2["three_in_four"] == 1) | (d2["opp_three_in_four"] == 1)).astype(int)
    for nm, path, fn in specs:
        try:
            spec = importlib.util.spec_from_file_location("mod_" + nm, path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            vs = getattr(mod, fn)(d2)
            for v in vs:
                m = np.asarray(v["mask"].fillna(False) if hasattr(v["mask"], "fillna") else v["mask"],
                                dtype=bool)
                if m.sum() > 0:
                    out[fp(m)] = f"{nm}:{v['rule']}"
        except Exception as e:  # noqa
            print("WARN prior builder", nm, type(e).__name__, e)
    # supervisor sweep cells (16 dimensions, depth<=2)
    try:
        sw = pd.read_csv("/workspace/master-betting/research/gb200_zero_miss/outputs/leg_filter_scan_nba.csv",
                         usecols=["sport", "cell", "depth", "n"])
        sw = sw[sw["sport"].astype(str) == "nba"]
        mp = d2["cal_p"].fillna(d2["model_p"])
        gap = mp - d2["price"]
        dims = {}
        dims["band"] = pd.cut(d2["price"], [0.80, 0.85, 0.90, 0.95], right=False).astype(str)
        dims["mtype"] = d2["mtype"].astype(str)
        dims["side"] = d2["side"].astype(str)
        dims["live_s"] = d2["live"].map({True: "live", False: "pregame"}).fillna("unk")
        dims["prot_s"] = d2["prot"].map({True: "prot", False: "unprot"}).fillna("unk")
        dims["lead_b"] = pd.cut(d2["lead_h"], [-1e9, 0, 1, 3, 8, 24, 1e9],
                                labels=["after_start", "0-1h", "1-3h", "3-8h", "8-24h", "24h+"]).astype(str)
        dims["rest_b"] = d2["rest_days"].map(
            lambda x: "unk" if pd.isna(x) else ("b2b" if x <= 1 else ("2d" if x == 2 else "3d+")))
        dims["spread_b"] = pd.cut(d2["abs_spread"], [-0.01, 3, 6, 9, 13, 100],
                                  labels=["0-3", "3-6", "6-9", "9-13", "13+"]).astype(str)
        dims["l5min_b"] = pd.cut(d2["base_l5_min"], [0, 15, 20, 25, 30, 34, 60],
                                 labels=["<15", "15-20", "20-25", "25-30", "30-34", "34+"]).astype(str)
        dims["start_b"] = pd.cut(d2["base_start_rate_l10"], [-0.01, 0.01, 0.5, 0.99, 1.0],
                                 labels=["never", "sometimes", "mostly", "always"]).astype(str)
        dims["dnp_b"] = d2["base_dnp_l5"].map(
            lambda x: "unk" if pd.isna(x) else ("0" if x == 0 else "1+"))
        dims["gap_b"] = pd.cut(gap, [-1e9, -0.10, -0.05, -0.02, 0.0, 0.02, 0.05, 1e9],
                               labels=["<-10", "-10..-5", "-5..-2", "-2..0", "0..2", "2..5", "5+"]).astype(str)
        dims["gap_b"] = dims["gap_b"].where(mp.notna(), "no_model")
        dims["model_b"] = pd.cut(mp, [0, 0.8, 0.85, 0.9, 0.95, 1.01], right=False,
                                 labels=["<80", "80-85", "85-90", "90-95", "95+"]).astype(str)
        dims["model_b"] = dims["model_b"].where(mp.notna(), "no_model")
        dims["ha"] = d2["home_away"].fillna("unk")
        dims["opp_b2b_s"] = d2["opp_b2b"].map({True: "opp_b2b", False: "opp_rested"}).fillna("unk")
        dims["period_s"] = d2["period"].fillna("unk").astype(str)
        for cell in sw["cell"].astype(str).unique():
            m = np.ones(len(d2), dtype=bool)
            ok = True
            for part in cell.split("|"):
                if "=" not in part:
                    ok = False
                    break
                col, val = part.split("=", 1)
                if col not in dims:
                    ok = False
                    break
                m &= (dims[col].astype(str).values == val)
            if ok and m.sum() > 0:
                out.setdefault(fp(m), f"sweep:{cell}")
    except Exception as e:  # noqa
        print("WARN sweep masks", type(e).__name__, e)
    return out


def ledger_row(vid, v, s):
    return {
        "variant_id": vid, "sport": "nba", "rule": v["rule"], "family": v["family"],
        "n": s["n"], "games": s["games"], "dates": s["dates"], "hits": s["hits"],
        "hit": s["hit"], "price": s["price"], "edge": s["edge"], "wilson_lo": s["wilson_lo"],
        "p_game": s["p_game"], "p_date": s["p_date"], "p_binom": s["p_binom"], "p_cons": s["p_cons"],
        "fold_n_valid": s["fold_n_valid"], "fold_same_sign": s["fold_same_sign"],
        "fold_min_edge": s["fold_min_edge"], "fold_stable": s["fold_stable"],
        "fold1_n": s["folds"][1]["n"], "fold1_edge": s["folds"][1]["edge"],
        "fold2_n": s["folds"][2]["n"], "fold2_edge": s["folds"][2]["edge"],
        "fold3_n": s["folds"][3]["n"], "fold3_edge": s["folds"][3]["edge"],
    }


def discovery_scan(disc):
    prior_names, _ = load_prior()
    prior_fp = prior_masks(disc)
    variants = build_real_variants(disc)
    seen, rows, skipped = {}, [], []
    for v in variants:
        if v["rule"] in prior_names:
            skipped.append({"rule": v["rule"], "dup_rule_name": True})
            continue
        m = np.asarray(v["mask"], dtype=bool)
        if m.sum() == 0:
            skipped.append({"rule": v["rule"], "empty": True})
            continue
        mk = fp(m)
        if mk in seen:
            skipped.append({"rule": v["rule"], "dup_of_new": seen[mk]})
            continue
        if mk in prior_fp:
            skipped.append({"rule": v["rule"], "dup_of_prior": prior_fp[mk]})
            continue
        seen[mk] = v["rule"]
        s = C.summarize(disc, pd.Series(m, index=disc.index))
        rows.append(ledger_row(f"R5D{len(rows)+1:03d}", v, s))
    led = pd.DataFrame(rows)
    m = len(led)
    qv, ranked, bh = C.bh_pass(led["p_cons"].values, q=0.10)
    led["bh_q"] = qv
    led["bh_pass_q10"] = bh
    alpha = 0.05 / m if m else 1.0
    led["bonferroni_pass"] = led["p_cons"].values <= alpha
    led["bonferroni_alpha"] = alpha
    led["direction"] = np.where(led["edge"] > 0, "keep", "avoid")
    led = led.sort_values("p_cons").reset_index(drop=True)
    return led, skipped, len(prior_fp)


def _worst(sub, mask):
    idx = sub.index[mask]
    base = C.summarize(sub, pd.Series(mask, index=sub.index))["edge"]
    if base is None:
        return {}
    worst_g, worst_d = base, base
    for g in sub.loc[idx, "game_key"].unique():
        keep = (sub["game_key"] != g).values
        s = C.summarize(sub, pd.Series(mask & keep, index=sub.index))
        if s["n"] >= 5 and s["edge"] is not None:
            worst_g = min(worst_g, s["edge"]) if base < 0 else max(worst_g, s["edge"])
    for dt in sub.loc[idx, "placed_date"].unique():
        keep = (sub["placed_date"] != dt).values
        s = C.summarize(sub, pd.Series(mask & keep, index=sub.index))
        if s["n"] >= 5 and s["edge"] is not None:
            worst_d = min(worst_d, s["edge"]) if base < 0 else max(worst_d, s["edge"])
    top_g = sub.loc[idx, "game_key"].value_counts()
    top_d = sub.loc[idx, "placed_date"].value_counts()
    return {
        "logo_worst_edge": worst_g, "lodo_worst_edge": worst_d,
        "top_game_share": float(top_g.iloc[0] / len(idx)) if len(idx) else None,
        "top_date_share": float(top_d.iloc[0] / len(idx)) if len(idx) else None,
        "n_games": int(sub.loc[idx, "game_key"].nunique()),
    }


def redteam(disc):
    rows = []

    def _f(s, i, k):
        return (s.get("folds") or {}).get(i, {}).get(k)

    def add(kind, rule, mask, extra=None, logs=False):
        m = np.asarray(mask.fillna(False) if hasattr(mask, "fillna") else mask, dtype=bool)
        s = C.summarize(disc, pd.Series(m, index=disc.index))
        row = {"kind": kind, "rule": rule, "family": "redteam_r5",
               "n": s["n"], "games": s["games"], "dates": s["dates"], "hits": s["hits"],
               "hit": s["hit"], "price": s["price"], "edge": s["edge"], "p_cons": s["p_cons"],
               "fold_stable": s["fold_stable"],
               "fold1_n": _f(s, 1, "n"), "fold1_edge": _f(s, 1, "edge"),
               "fold2_n": _f(s, 2, "n"), "fold2_edge": _f(s, 2, "edge"),
               "fold3_n": _f(s, 3, "n"), "fold3_edge": _f(s, 3, "edge")}
        if logs and s["n"] >= 5:
            row.update(_worst(disc, m))
        if extra:
            row.update(extra)
        rows.append(row)

    p = disc["price"]
    sr = disc["base_start_rate_l10"]
    l5 = disc["base_l5_min"]
    l10 = disc["base_l10_min"]
    seas = disc["base_season_min"]
    sp = disc["abs_spread"]
    ha = disc["home_away"].astype(str)
    mt = disc["mtype"].astype(str)
    mt2 = disc["mtype2"].astype(str)
    is_prop = disc["is_prop"] == True
    ss = (sr > 0) & (sr <= 0.5)
    home = ha == "home"
    rest2 = disc["rest_days"] == 2
    rest3p = disc["rest_days"] >= 3
    b2b = disc["b2b"] == True
    t34 = disc["three_in_four"] == 1
    rdf = disc["rest_diff"] >= 1
    tr10p = (l10 - seas) >= 3
    tr5 = (l5 - seas) >= 3
    side_no = disc["side"].astype(str).str.lower() == "no"
    side_yes = disc["side"].astype(str).str.lower() == "yes"
    lead_h = disc["lead_h"]
    mon = pd.to_datetime(disc["placed_date"]).dt.month
    early, dec = mon <= 11, mon == 12

    # A. exact start-rate profile (rounded to 0.1)
    srb = (sr * 10).round() / 10
    for v in [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]:
        add("sr_profile", f"start_rate~={v:.1f}", srb == v)

    # B. start_sometimes stratification
    add("ss_strat", "start_sometimes (all)", ss, logs=True)
    for nm, m in [
        ("l5<20", ss & (l5 < 20)),
        ("l5 20-25", ss & (l5 >= 20) & (l5 < 25)),
        ("l5 25-30", ss & (l5 >= 25) & (l5 < 30)),
        ("l5>=30", ss & (l5 >= 30)),
        ("base_n<=15", ss & (disc["base_n"] <= 15)),
        ("base_n>15", ss & (disc["base_n"] > 15)),
        ("dnp_l5>=1", ss & (disc["base_dnp_l5"] >= 1)),
        ("dnp_l5==0", ss & (disc["base_dnp_l5"] == 0)),
        ("price 80-85", ss & (p < 0.85)),
        ("price 85-90", ss & (p >= 0.85) & (p < 0.90)),
        ("price 90-95", ss & (p >= 0.90)),
        ("home", ss & home),
        ("away", ss & ~home & disc["home_away"].notna()),
        ("Oct", ss & (mon == 10)),
        ("Nov", ss & (mon == 11)),
        ("Dec", ss & (mon == 12)),
        ("prop_pts", ss & (mt == "prop_pts")),
        ("prop_ast", ss & (mt == "prop_ast")),
        ("prop_reb", ss & (mt == "prop_reb")),
        ("prop_3pt", ss & (mt == "prop_3pt")),
        ("complement not start_sometimes", ~ss & sr.notna()),
    ]:
        add("ss_strat", nm, m)

    # player/team leave-one-out for start_sometimes
    idx_ss = disc.index[ss]
    vc = disc.loc[idx_ss, "player"].astype(str).value_counts()
    base_edge = C.summarize(disc, pd.Series(ss, index=disc.index))["edge"]
    worst_p, worst_pn = base_edge, ""
    for pl in vc.index[:25]:
        keep = (disc["player"].astype(str) != pl).values
        s = C.summarize(disc, pd.Series(np.asarray(ss) & keep, index=disc.index))
        if s["edge"] is not None and s["edge"] < worst_p:
            worst_p, worst_pn = s["edge"], pl
    rows.append({"kind": "ss_player_loo", "rule": "start_sometimes leave-one-player-out (top25)",
                 "family": "redteam_r5", "n": int(len(idx_ss)), "edge": base_edge,
                 "logo_worst_edge": worst_p, "lodo_worst_edge": worst_pn,
                 "n_players": int(disc.loc[idx_ss, "player"].nunique()),
                 "player_top5_share": float(vc.iloc[:5].sum() / len(idx_ss)) if len(idx_ss) else None})
    tc = disc.loc[idx_ss, "subject_team"].astype(str).value_counts()
    worst_t, worst_tn = base_edge, ""
    for tm in tc.index[:15]:
        keep = (disc["subject_team"].astype(str) != tm).values
        s = C.summarize(disc, pd.Series(np.asarray(ss) & keep, index=disc.index))
        if s["edge"] is not None and s["edge"] < worst_t:
            worst_t, worst_tn = s["edge"], tm
    rows.append({"kind": "ss_team_loo", "rule": "start_sometimes leave-one-team-out (top15)",
                 "family": "redteam_r5", "n": int(len(idx_ss)), "edge": base_edge,
                 "logo_worst_edge": worst_t, "lodo_worst_edge": worst_tn,
                 "n_teams": int(disc.loc[idx_ss, "subject_team"].nunique())})

    # prior top triples LOGO/LODO
    for nm, m in [
        ("R3: P8085 & home & start_sometimes", (p < 0.85) & home & ss),
        ("R3: P8085 & start_sometimes & rest2", (p < 0.85) & ss & rest2),
        ("R3: props & start_sometimes & rest3+", is_prop & ss & rest3p),
        ("R3: rest_diff>=1 & start_sometimes", rdf & ss),
        ("R3: start_sometimes & late_et", ss & (disc["late_et"] == 1)),
    ]:
        add("prior_triple_logo_lodo", nm, m, logs=True)

    # C. min_trend_l10>=3 & b2b red-team
    for cut in (2, 3, 4, 5, 6):
        add("mintrend_b2b", f"min_trend_l10>={cut} & b2b", ((l10 - seas) >= cut) & b2b)
    add("mintrend_b2b", "min_trend(l5-season)>=3 & b2b", tr5 & b2b)
    add("mintrend_b2b", "min_trend(l5-season)>=5 & b2b", ((l5 - seas) >= 5) & b2b)
    for lbl, sel in (("Oct+Nov", early), ("Dec", dec)):
        add("mintrend_b2b", f"min_trend_l10>=3 & b2b | {lbl}", tr10p & b2b & sel)
    for lbl, sel in (("80-85", p < 0.85), ("85-90", (p >= 0.85) & (p < 0.90)), ("90-95", p >= 0.90)):
        add("mintrend_b2b", f"min_trend_l10>=3 & b2b | {lbl}", tr10p & b2b & sel)
    add("mintrend_b2b", "min_trend_l10>=3 & b2b & props", tr10p & b2b & is_prop)
    add("mintrend_b2b", "min_trend_l10>=3 & not b2b", tr10p & ~b2b.fillna(False))
    add("mintrend_b2b", "min_trend_l10>=3 & b2b (all)", tr10p & b2b, logs=True)

    # D. side=no & three_in_four red-team
    snt = side_no & t34
    add("side_no_t34", "side=no & three_in_four (all)", snt, logs=True)
    add("side_no_t34", "side=yes & three_in_four", side_yes & t34)
    for lbl, sel in (("Oct+Nov", early), ("Dec", dec)):
        add("side_no_t34", f"side=no & three_in_four | {lbl}", snt & sel)
    for lbl, sel in (("80-85", p < 0.85), ("85-90", (p >= 0.85) & (p < 0.90)), ("90-95", p >= 0.90)):
        add("side_no_t34", f"side=no & three_in_four | {lbl}", snt & sel)
    for v in ["spread", "alt_spread", "total", "team_total", "moneyline"]:
        add("side_no_t34", f"side=no & three_in_four | mtype2={v}", snt & (mt2 == v))

    # E. lead_h>=6 & density_diff<=-1 red-team
    ld = lead_h >= 6
    dn = disc["density_diff"] <= -1
    add("lead_density", "lead_h>=6 & density_diff<=-1 (all)", ld & dn, logs=True)
    for cut in (3, 6, 12):
        add("lead_density", f"lead_h>={cut} & density_diff<=-1", (lead_h >= cut) & dn)
    for cut in (-1, -2):
        add("lead_density", f"lead_h>=6 & density_diff<={cut}", ld & (disc["density_diff"] <= cut))
    for lbl, sel in (("Oct+Nov", early), ("Dec", dec)):
        add("lead_density", f"lead_h>=6 & density_diff<=-1 | {lbl}", ld & dn & sel)
    add("lead_density", "lead_h>=6 & not density_diff<=-1", ld & ~dn.fillna(False))

    # F. P8590 & three_in_four & l5<25 red-team
    p3 = (p >= 0.85) & (p < 0.90) & t34 & (l5 < 25)
    add("p8590_t34_l5", "P8590 & three_in_four & l5<25 (all)", p3, logs=True)
    add("p8590_t34_l5", "P8590 & three_in_four & l5<28", (p >= 0.85) & (p < 0.90) & t34 & (l5 < 28))
    for lbl, sel in (("Oct+Nov", early), ("Dec", dec)):
        add("p8590_t34_l5", f"P8590 & three_in_four & l5<25 | {lbl}", p3 & sel)
    add("p8590_t34_l5", "P8590 & three_in_four & l5<25 & props", p3 & is_prop)

    # G. new-feature quick profile (for report readability)
    for nm, m in [
        ("venue_altitude", disc["venue_altitude"] == 1),
        ("neutral_site", disc["neutral_site"] == 1),
        ("slate_n_games>=10", disc["slate_n_games"] >= 10),
        ("slate_n_games<=4", disc["slate_n_games"] <= 4),
        ("tz_cross3", disc["tz_cross3"] == 1),
        ("rest_days>=5", disc["rest_days"] >= 5),
        ("b2b_long", disc["b2b_long"] == 1),
        ("b2b_short", disc["b2b_short"] == 1),
        ("next_gap>=3", disc["next_gap"] >= 3),
        ("gp_season<=10", disc["gp_season"] <= 10),
        ("gp_season>=25", disc["gp_season"] >= 25),
    ]:
        add("new_feature_profile", nm, m)
    return pd.DataFrame(rows)


def main():
    real, tg, glev = C.load_real()
    band = real[C.in_band(real)]
    disc = band[band["is_holdout"] == 0].copy()
    base = C.summarize(disc, pd.Series(True, index=disc.index))
    print("discovery baseline:", {k: base[k] for k in ("n", "games", "dates", "hit", "price", "edge", "p_cons")})

    led, skipped, n_prior = discovery_scan(disc)
    led.to_csv(f"{OUT}/discovery_ledger.csv", index=False)
    print("prior masks loaded:", n_prior, "| new variants tested:", len(led))
    print("skipped:", skipped)
    print("BH q=0.10 passes:", int(led["bh_pass_q10"].sum()),
          "Bonferroni passes:", int(led["bonferroni_pass"].sum()),
          "fold-stable:", int(led["fold_stable"].sum()))
    print(led.head(20)[["variant_id", "rule", "family", "n", "games", "hit", "price", "edge",
                        "p_cons", "bh_q", "fold_stable"]].to_string(index=False))

    rt = redteam(disc)
    rt.to_csv(f"{OUT}/redteam_ledger.csv", index=False)
    print("\nred-team rows:", len(rt))

    with open(f"{OUT}/multiple_testing_ledger_007r3.jsonl", "w") as f:
        for r in led.to_dict("records"):
            f.write(json.dumps(C.clean_json({"lane": "GB200-007-R3", "group": "discovery", **r})) + "\n")
        for r in rt.to_dict("records"):
            f.write(json.dumps(C.clean_json({"lane": "GB200-007-R3", "group": "redteam_diag", **r})) + "\n")

    summary = {
        "lane": "GB200-007-R3",
        "baseline_discovery": {k: base[k] for k in ("n", "games", "dates", "hit", "price", "edge", "p_cons")},
        "prior_mask_fingerprints": int(n_prior),
        "variants_defined": int(len(build_real_variants(disc))),
        "variants_tested": int(len(led)),
        "variants_skipped": skipped,
        "family_counts": led["family"].value_counts().to_dict(),
        "bh_q10_pass": int(led["bh_pass_q10"].sum()),
        "bonferroni_pass": int(led["bonferroni_pass"].sum()),
        "bonferroni_alpha": float(led["bonferroni_alpha"].iloc[0]) if len(led) else None,
        "fold_stable_count": int(led["fold_stable"].sum()),
        "redteam_rows": int(len(rt)),
        "top20": led.head(20).to_dict("records"),
    }
    with open(f"{OUT}/discovery_summary.json", "w") as f:
        json.dump(C.clean_json(summary), f, indent=1)


if __name__ == "__main__":
    main()

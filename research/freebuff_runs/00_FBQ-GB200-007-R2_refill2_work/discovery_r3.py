#!/usr/bin/env python3
"""GB200-007-R2 refill2 discovery scan (NBA, discovery rows only).

- Formal new-variant family: real-leg masks from variants_r3.build_real_variants
  (deduped by mask within the family), BH q=0.10 + Bonferroni across the family.
- Red-team diagnostics of pass2 top signals (LOGO/LODO, thresholds, price cells,
  month split, player concentration, within-mtype) -- logged separately, NOT in
  the formal BH family.
- Post-game blowout incidence diagnostic by pregame-known rest/role (not a filter).
Writes: discovery_ledger.csv, redteam_ledger.csv, blowout_incidence.csv,
multiple_testing_ledger_007r2_refill2.jsonl (part 1), discovery_summary.json.
"""
import json
import numpy as np
import pandas as pd

import common_r3 as C
from variants_r3 import build_real_variants

OUT = C.WORK


def mask_key(m):
    return np.packbits(np.asarray(m, dtype=np.uint8)).tobytes().hex()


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
    variants = build_real_variants(disc)
    seen, rows, skipped = {}, [], []
    for v in variants:
        s = C.summarize(disc, pd.Series(v["mask"], index=disc.index))
        if s["n"] == 0:
            skipped.append({"rule": v["rule"], "empty": True})
            continue
        mk = mask_key(v["mask"])
        if mk in seen:
            skipped.append({"rule": v["rule"], "dup_of": seen[mk]})
            continue
        seen[mk] = v["rule"]
        rows.append(ledger_row(f"R3D{len(rows)+1:03d}", v, s))
    led = pd.DataFrame(rows)
    m = len(led)
    qv, bh = C.bh_pass(led["p_cons"].values, q=0.10)
    led["bh_q"] = qv
    led["bh_pass_q10"] = bh
    alpha = 0.05 / m if m else 1.0
    led["bonferroni_pass"] = led["p_cons"].values <= alpha
    led["bonferroni_alpha"] = alpha
    led["direction"] = np.where(led["edge"] > 0, "keep", "avoid")
    led = led.sort_values("p_cons").reset_index(drop=True)
    return led, skipped


def _worst_logologo(sub, mask, value_col="edge"):
    """Leave-one-game-out and leave-one-date-out worst edges for a rule."""
    idx = sub.index[mask]
    base = C.summarize(sub, pd.Series(mask, index=sub.index))["edge"]
    games = sub.loc[idx, "game_key"].unique()
    worst_g = base
    for g in games:
        keep = sub["game_key"] != g
        s = C.summarize(sub, pd.Series(mask & keep.values, index=sub.index))
        if s["n"] >= 5 and s["edge"] is not None:
            worst_g = min(worst_g, s["edge"]) if base is not None and base < 0 else max(worst_g, s["edge"])
    dates = sub.loc[idx, "placed_date"].unique()
    worst_d = base
    for dt in dates:
        keep = sub["placed_date"] != dt
        s = C.summarize(sub, pd.Series(mask & keep.values, index=sub.index))
        if s["n"] >= 5 and s["edge"] is not None:
            worst_d = min(worst_d, s["edge"]) if base is not None and base < 0 else max(worst_d, s["edge"])
    top_g = sub.loc[idx, "game_key"].value_counts()
    top_d = sub.loc[idx, "placed_date"].value_counts()
    return {
        "base_edge": base,
        "logo_worst_edge": worst_g, "lodo_worst_edge": worst_d,
        "top_game_share": float(top_g.iloc[0] / len(idx)) if len(idx) else None,
        "top_date_share": float(top_d.iloc[0] / len(idx)) if len(idx) else None,
        "n_games": int(sub.loc[idx, "game_key"].nunique()),
    }


def redteam(disc, prior_rules):
    """Red-team pass2/prior top signals + threshold/price/month/mtype robustness."""
    rows = []
    p = disc["price"]
    sr = disc["base_start_rate_l10"]
    l5 = disc["base_l5_min"]
    l10 = disc["base_l10_min"]
    sp = disc["abs_spread"]
    mt = disc["mtype"].astype(str)

    def add(kind, rule, mask, extra=None):
        m = np.asarray(mask.fillna(False) if hasattr(mask, "fillna") else mask, dtype=bool)
        s = C.summarize(disc, pd.Series(m, index=disc.index))
        folds = s.get("folds") or {}
        def fk(i, k):
            return folds.get(i, {}).get(k)
        row = {"kind": kind, "rule": rule, "family": "redteam_r3",
               "n": s["n"], "games": s["games"], "hits": s["hits"], "hit": s["hit"],
               "price": s["price"], "edge": s["edge"], "p_cons": s["p_cons"],
               "fold_stable": s["fold_stable"],
               "fold1_n": fk(1, "n"), "fold1_edge": fk(1, "edge"),
               "fold2_n": fk(2, "n"), "fold2_edge": fk(2, "edge"),
               "fold3_n": fk(3, "n"), "fold3_edge": fk(3, "edge")}
        if s["n"] > 0 and s["n"] == int(m.sum()):
            row.update(_worst_logologo(disc, m))
        if extra:
            row.update(extra)
        rows.append(row)

    # A) LOGO/LODO on pass2 top signals (pass2 did NOT red-team its own top signals)
    ss = (sr > 0) & (sr <= 0.5)
    add("logo_lodo", "P2: start_rate in (0,0.5] strict", ss)
    add("logo_lodo", "P2: P08085 & start_rate in (0,0.5] strict", (p < 0.85) & ss)
    add("logo_lodo", "P2: abs_spread [6,12) & prop_pts", ((sp >= 6) & (sp < 12)) & (mt == "prop_pts"))
    add("logo_lodo", "P2: away_streak_ge2 & b2b", (disc["away_streak_ge2"] == 1) & (disc["b2b_s"] == 1))
    add("logo_lodo", "P2: min_accel (l5-l10) <= -2", (l5 - l10) <= -2)
    add("logo_lodo", "P2: RT price<0.85 & low role", (p < 0.85) & ((sr <= 0.5) | (l5 < 25)))

    # B) start_rate threshold sensitivity (is 0.5 the right cut?)
    for cut in (0.25, 0.4, 0.6, 0.75):
        add("threshold", f"start_rate in (0,{cut}] (full band)", (sr > 0) & (sr <= cut))
        add("threshold", f"P8085 & start_rate in (0,{cut}]", (p < 0.85) & (sr > 0) & (sr <= cut))

    # C) price-cell decomposition inside 80-85
    add("price_cell", "P8080-825 & start_sometimes", ((p >= 0.80) & (p < 0.825)) & ss)
    add("price_cell", "P825-85 & start_sometimes", ((p >= 0.825) & (p < 0.85)) & ss)
    add("price_cell", "P8080-825 (atom)", (p >= 0.80) & (p < 0.825))
    add("price_cell", "P825-85 (atom)", (p >= 0.825) & (p < 0.85))

    # D) month split for top signals
    mon = pd.to_datetime(disc["placed_date"]).dt.month
    early, late = mon <= 11, mon == 12
    for nm, m in [
        ("start_strict", ss),
        ("P8085 & start_strict", (p < 0.85) & ss),
        ("abs_spread[6,12) & prop_pts", ((sp >= 6) & (sp < 12)) & (mt == "prop_pts")),
        ("min_accel<=-2", (l5 - l10) <= -2),
    ]:
        for lbl, sel in (("Oct+Nov", early), ("Dec", late)):
            mm = np.asarray(m.fillna(False), dtype=bool) & np.asarray(sel, dtype=bool)
            s = C.summarize(disc, pd.Series(mm, index=disc.index))
            rows.append({"kind": "month_split", "rule": f"{nm} | {lbl}", "family": "redteam_r3",
                         "n": s["n"], "games": s["games"], "hits": s["hits"], "hit": s["hit"],
                         "price": s["price"], "edge": s["edge"], "p_cons": s["p_cons"],
                         "fold_stable": None, "fold1_n": None, "fold1_edge": None,
                         "fold2_n": None, "fold2_edge": None, "fold3_n": None, "fold3_edge": None})

    # E) player concentration of the start_sometimes signal
    idx = disc.index[ss.fillna(False).astype(bool)]
    if len(idx):
        vc = disc.loc[idx, "player"].fillna("(none)").value_counts()
        rows.append({"kind": "player_conc", "rule": "start_sometimes player concentration",
                     "family": "redteam_r3", "n": len(idx),
                     "n_players": int(disc.loc[idx, "player"].nunique()),
                     "top5_share": float(vc.head(5).sum() / len(idx)),
                     "top_player": str(vc.index[0]) if len(vc) else None,
                     "top_player_n": int(vc.iloc[0]) if len(vc) else None,
                     "games": None, "hits": None, "hit": None, "price": None, "edge": None,
                     "p_cons": None, "fold_stable": None})
        # leave-one-player-out worst edge
        base = C.summarize(disc, pd.Series(ss.fillna(False).astype(bool), index=disc.index))["edge"]
        worst = base
        worst_p = None
        for pl in vc.index[:25]:
            keep = disc["player"] != pl
            mm = ss.fillna(False).astype(bool) & keep.values
            s = C.summarize(disc, pd.Series(mm, index=disc.index))
            if s["n"] >= 30 and s["edge"] is not None:
                if (base is not None and base < 0 and s["edge"] < worst) or (base is not None and base >= 0 and s["edge"] > worst):
                    worst, worst_p = s["edge"], str(pl)
        rows.append({"kind": "player_loo", "rule": "start_sometimes leave-one-player-out (top25)",
                     "family": "redteam_r3", "n": len(idx), "base_edge": base,
                     "loo_worst_edge": worst, "loo_worst_player": worst_p,
                     "games": None, "hits": None, "hit": None, "price": None, "edge": None,
                     "p_cons": None, "fold_stable": None})

    # F) within-mtype replication of start_sometimes (is the effect just prop mix?)
    for mtype in ("prop_pts", "prop_reb", "prop_ast", "prop_3pt"):
        add("within_mtype", f"start_sometimes & {mtype}", ss & (mt == mtype))
    add("within_mtype", "start_sometimes & game lines", ss & (~disc["is_prop"].astype(bool)))

    # G) complement check
    add("complement", "start>0.5 or nan (complement of start_sometimes)", ~(ss.fillna(False).astype(bool)))

    return pd.DataFrame(rows)


def blowout_incidence(disc):
    """Pregame-known rest/role vs post-game blowout incidence (diagnostic only)."""
    rows = []
    sr = disc["base_start_rate_l10"]
    l5 = disc["base_l5_min"]
    p = disc["price"]
    segs = {
        "all band legs": pd.Series(True, index=disc.index),
        "b2b": disc["b2b"] == True,
        "rest3+": disc["rest_days"] >= 3,
        "three_in_four": disc["three_in_four"] == 1,
        "l5<25": l5 < 25,
        "start_sometimes": (sr > 0) & (sr <= 0.5),
        "P8085": p < 0.85,
        "props": disc["is_prop"] == True,
        "props & b2b": (disc["is_prop"] == True) & (disc["b2b"] == True),
        "props & rest3+": (disc["is_prop"] == True) & (disc["rest_days"] >= 3),
    }
    for nm, m in segs.items():
        mm = np.asarray(m.fillna(False), dtype=bool)
        s = disc[mm]
        if len(s) == 0:
            continue
        bo = s["blowout20"] == True
        rows.append({
            "segment": nm, "n": int(len(s)),
            "blowout_rate": float(bo.mean()) if s["blowout20"].notna().any() else None,
            "hit": float(s["hit"].mean()), "price": float(s["price"].mean()),
            "edge": float(s["hit"].mean() - s["price"].mean()),
            "hit_in_blowout": float(s.loc[bo, "hit"].mean()) if bo.sum() >= 5 else None,
            "hit_non_blowout": float(s.loc[~bo, "hit"].mean()) if (~bo).sum() >= 5 else None,
            "mean_act_min": float(s["act_min"].mean()) if s["act_min"].notna().any() else None,
        })
    return pd.DataFrame(rows)


def main():
    real, tg, glev = C.load_real()
    band = real[C.in_band(real)]
    disc = band[band["is_holdout"] == 0].copy()

    base = C.summarize(disc, pd.Series(True, index=disc.index))
    print("discovery baseline:", {k: base[k] for k in ("n", "games", "dates", "hit", "price", "edge", "p_cons")})

    led, skipped = discovery_scan(disc)
    led.to_csv(f"{OUT}/discovery_ledger.csv", index=False)
    print("discovery variants tested:", len(led), "skipped:", skipped)
    print("BH q=0.10 passes:", int(led["bh_pass_q10"].sum()),
          "Bonferroni passes:", int(led["bonferroni_pass"].sum()),
          "fold-stable:", int(led["fold_stable"].sum()))
    print(led.head(25)[["variant_id", "rule", "family", "n", "games", "hit", "price", "edge",
                        "p_cons", "bh_q", "fold_stable"]].to_string(index=False))

    rt = redteam(disc, None)
    rt.to_csv(f"{OUT}/redteam_ledger.csv", index=False)
    print("\nred-team rows:", len(rt))

    bo = blowout_incidence(disc)
    bo.to_csv(f"{OUT}/blowout_incidence.csv", index=False)
    print("blowout incidence rows:", len(bo))

    # combined multiple-testing ledger (part 1: discovery + redteam + blowout diag)
    with open(f"{OUT}/multiple_testing_ledger_007r2_refill2.jsonl", "w") as f:
        for r in led.to_dict("records"):
            f.write(json.dumps(C.clean_json({"lane": "GB200-007-R2-refill2", "group": "discovery", **r})) + "\n")
        for r in rt.to_dict("records"):
            f.write(json.dumps(C.clean_json({"lane": "GB200-007-R2-refill2", "group": "redteam_diag", **r})) + "\n")
        for r in bo.to_dict("records"):
            f.write(json.dumps(C.clean_json({"lane": "GB200-007-R2-refill2", "group": "blowout_incidence_diag", **r})) + "\n")

    fam_counts = led["family"].value_counts().to_dict()
    summary = {
        "lane": "GB200-007-R2 refill2",
        "baseline_discovery": {k: base[k] for k in ("n", "games", "dates", "hit", "price", "edge", "p_cons")},
        "variants_defined": len(build_real_variants(disc)),
        "variants_tested": int(len(led)),
        "variants_skipped": skipped,
        "family_counts": fam_counts,
        "bh_q10_pass": int(led["bh_pass_q10"].sum()),
        "bonferroni_pass": int(led["bonferroni_pass"].sum()),
        "bonferroni_alpha": float(led["bonferroni_alpha"].iloc[0]) if len(led) else None,
        "fold_stable_count": int(led["fold_stable"].sum()),
        "redteam_rows": int(len(rt)),
        "blowout_diag_rows": int(len(bo)),
        "top20": led.head(20).to_dict("records"),
    }
    with open(f"{OUT}/discovery_summary.json", "w") as f:
        json.dump(C.clean_json(summary), f, indent=1)
    print("\nwrote discovery_ledger.csv, redteam_ledger.csv, blowout_incidence.csv, ledger jsonl")


if __name__ == "__main__":
    main()

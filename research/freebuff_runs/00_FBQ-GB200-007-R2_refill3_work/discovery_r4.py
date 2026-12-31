#!/usr/bin/env python3
"""GB200-007-R2 refill3 discovery scan (NBA, discovery rows only).

- Formal new-variant family: real-leg masks from variants_r4.build_real_variants
  (deduped by mask within the family), BH q=0.10 + Bonferroni across the family.
- Red-team diagnostics of refill2 top NEW signals (LOGO/LODO, thresholds, price
  cells, month split, player LOO, complements) -- logged separately, NOT in the
  formal BH family.
Writes: discovery_ledger.csv, redteam_ledger.csv,
multiple_testing_ledger_007r2_refill3.jsonl (part 1), discovery_summary.json.
"""
import json
import numpy as np
import pandas as pd

import common_r4 as C
from variants_r4 import build_real_variants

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
        rows.append(ledger_row(f"R4D{len(rows)+1:03d}", v, s))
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
    return led, skipped


def _worst_logologo(sub, mask):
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


def _row(kind, rule, s, extra=None):
    folds = s.get("folds") or {}
    def fk(i, k):
        return folds.get(i, {}).get(k)
    row = {"kind": kind, "rule": rule, "family": "redteam_r4",
           "n": s["n"], "games": s["games"], "hits": s["hits"], "hit": s["hit"],
           "price": s["price"], "edge": s["edge"], "p_cons": s["p_cons"],
           "fold_stable": s["fold_stable"],
           "fold1_n": fk(1, "n"), "fold1_edge": fk(1, "edge"),
           "fold2_n": fk(2, "n"), "fold2_edge": fk(2, "edge"),
           "fold3_n": fk(3, "n"), "fold3_edge": fk(3, "edge")}
    if extra:
        row.update(extra)
    return row


def redteam(disc):
    rows = []
    p = disc["price"]
    sr = disc["base_start_rate_l10"]
    l5 = disc["base_l5_min"]
    l10 = disc["base_l10_min"]
    seas = disc["base_season_min"]
    sp = disc["abs_spread"]
    ha = disc["home_away"].astype(str)
    mt = disc["mtype"].astype(str)

    ss = (sr > 0) & (sr <= 0.5)
    home = ha == "home"
    is_prop = disc["is_prop"] == True
    rest2 = disc["rest_days"] == 2
    rest3p = disc["rest_days"] >= 3
    b2b = disc["b2b"] == True
    t34 = disc["three_in_four"] == 1
    rdf = disc["rest_diff"] >= 1
    tr10p = (l10 - seas) >= 3

    top = {
        "R2: P8085 & home & start_sometimes": (p < 0.85) & home & ss,
        "R2: P8085 & start_sometimes & rest2": (p < 0.85) & ss & rest2,
        "R2: props & start_sometimes & rest3+": is_prop & ss & rest3p,
        "R2: rest_diff>=1 & start_sometimes": rdf & ss,
        "R2: P8590 & start_sometimes & rest3+": (p >= 0.85) & (p < 0.90) & ss & rest3p,
        "R2: abs_spread<=4 & start_sometimes": (sp <= 4) & ss,
        "R2: min_trend_l10>=3 & b2b": tr10p & b2b,
        "R2: abs_spread<=4 & three_in_four": (sp <= 4) & t34,
    }
    for nm, m in top.items():
        m = np.asarray(m.fillna(False) if hasattr(m, "fillna") else m, dtype=bool)
        s = C.summarize(disc, pd.Series(m, index=disc.index))
        ex = _worst_logologo(disc, m) if s["n"] >= 5 else None
        rows.append(_row("logo_lodo", nm, s, ex))

    def add(kind, rule, mask):
        m = np.asarray(mask.fillna(False) if hasattr(mask, "fillna") else mask, dtype=bool)
        s = C.summarize(disc, pd.Series(m, index=disc.index))
        rows.append(_row(kind, rule, s))

    # threshold sensitivity around refill2 top signals
    for cut in (0.3, 0.4, 0.6, 0.7):
        add("threshold", f"P8085 & home & start_rate in (0,{cut}]", (p < 0.85) & home & (sr > 0) & (sr <= cut))
        add("threshold", f"props & rest3+ & start_rate in (0,{cut}]", is_prop & rest3p & (sr > 0) & (sr <= cut))
        add("threshold", f"rest_diff>=1 & start_rate in (0,{cut}]", rdf & (sr > 0) & (sr <= cut))
        add("threshold", f"P8085 & rest2 & start_rate in (0,{cut}]", (p < 0.85) & rest2 & (sr > 0) & (sr <= cut))
    for cut in (2, 4, 5):
        add("threshold", f"min_trend_l10>={cut} & b2b", ((l10 - seas) >= cut) & b2b)
    for cut in (2, 3, 5, 6):
        add("threshold", f"abs_spread<={cut} & three_in_four", (sp <= cut) & t34)

    # price-cell decomposition
    for nm, m in [
        ("min_trend_l10>=3 & b2b", tr10p & b2b),
        ("abs_spread<=4 & three_in_four", (sp <= 4) & t34),
    ]:
        for lbl, sel in (("P8085", p < 0.85), ("P8590", (p >= 0.85) & (p < 0.90)), ("P9095", p >= 0.90)):
            add("price_cell", f"{nm} & {lbl}", m & sel)
    add("price_cell", "P8080-825 & home & start_sometimes", (p >= 0.80) & (p < 0.825) & home & ss)
    add("price_cell", "P825-85 & home & start_sometimes", (p >= 0.825) & (p < 0.85) & home & ss)

    # month split
    mon = pd.to_datetime(disc["placed_date"]).dt.month
    early, late = mon <= 11, mon == 12
    for nm, m in [
        ("P8085 & home & start_sometimes", (p < 0.85) & home & ss),
        ("P8085 & start_sometimes & rest2", (p < 0.85) & ss & rest2),
        ("props & start_sometimes & rest3+", is_prop & ss & rest3p),
        ("rest_diff>=1 & start_sometimes", rdf & ss),
        ("min_trend_l10>=3 & b2b", tr10p & b2b),
        ("abs_spread<=4 & three_in_four", (sp <= 4) & t34),
    ]:
        for lbl, sel in (("Oct+Nov", early), ("Dec", late)):
            add("month_split", f"{nm} | {lbl}", np.asarray(m.fillna(False), dtype=bool) & np.asarray(sel, dtype=bool))

    # player concentration / leave-one-player-out
    for nm, m in [
        ("P8085 & home & start_sometimes", (p < 0.85) & home & ss),
        ("props & start_sometimes & rest3+", is_prop & ss & rest3p),
        ("min_trend_l10>=3 & b2b", tr10p & b2b),
    ]:
        mm = np.asarray(m.fillna(False), dtype=bool)
        idx = disc.index[mm]
        if len(idx) == 0:
            continue
        vc = disc.loc[idx, "player"].fillna("(none)").value_counts()
        rows.append({"kind": "player_conc", "rule": f"{nm} player concentration",
                     "family": "redteam_r4", "n": len(idx),
                     "n_players": int(disc.loc[idx, "player"].nunique()),
                     "top5_share": float(vc.head(5).sum() / len(idx)),
                     "top_player": str(vc.index[0]) if len(vc) else None,
                     "top_player_n": int(vc.iloc[0]) if len(vc) else None,
                     "games": None, "hits": None, "hit": None, "price": None,
                     "edge": None, "p_cons": None, "fold_stable": None})
        base = C.summarize(disc, pd.Series(mm, index=disc.index))["edge"]
        worst, worst_p = base, None
        for pl in vc.index[:25]:
            keep = disc["player"] != pl
            s = C.summarize(disc, pd.Series(mm & keep.values, index=disc.index))
            if s["n"] >= 30 and s["edge"] is not None:
                if (base is not None and base < 0 and s["edge"] < worst) or (
                        base is not None and base >= 0 and s["edge"] > worst):
                    worst, worst_p = s["edge"], str(pl)
        rows.append({"kind": "player_loo", "rule": f"{nm} leave-one-player-out (top25)",
                     "family": "redteam_r4", "n": len(idx), "base_edge": base,
                     "loo_worst_edge": worst, "loo_worst_player": worst_p,
                     "games": None, "hits": None, "hit": None, "price": None,
                     "edge": None, "p_cons": None, "fold_stable": None})

    # complements
    add("complement", "P8085 & home & not start_sometimes", (p < 0.85) & home & ~ss.fillna(False))
    add("complement", "P8085 & home & start_always_or_never", (p < 0.85) & home & ~ss.fillna(False))
    add("complement", "props & rest3+ & not start_sometimes", is_prop & rest3p & ~ss.fillna(False))
    add("complement", "rest_diff>=1 & not start_sometimes", rdf & ~ss.fillna(False))
    add("complement", "min_trend_l10>=3 & not b2b", (tr10p.fillna(False)) & ~b2b.fillna(False))
    add("complement", "abs_spread<=4 & not three_in_four", (sp <= 4) & ~t34.fillna(False))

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
    print(led.head(20)[["variant_id", "rule", "family", "n", "games", "hit", "price", "edge",
                        "p_cons", "bh_q", "fold_stable"]].to_string(index=False))

    rt = redteam(disc)
    rt.to_csv(f"{OUT}/redteam_ledger.csv", index=False)
    print("\nred-team rows:", len(rt))

    with open(f"{OUT}/multiple_testing_ledger_007r2_refill3.jsonl", "w") as f:
        for r in led.to_dict("records"):
            f.write(json.dumps(C.clean_json({"lane": "GB200-007-R2-refill3", "group": "discovery", **r})) + "\n")
        for r in rt.to_dict("records"):
            f.write(json.dumps(C.clean_json({"lane": "GB200-007-R2-refill3", "group": "redteam_diag", **r})) + "\n")

    summary = {
        "lane": "GB200-007-R2 refill3",
        "baseline_discovery": {k: base[k] for k in ("n", "games", "dates", "hit", "price", "edge", "p_cons")},
        "variants_defined": len(build_real_variants(disc)),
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

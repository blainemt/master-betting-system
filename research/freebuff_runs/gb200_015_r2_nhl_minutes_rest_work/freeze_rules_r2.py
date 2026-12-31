#!/usr/bin/env python3
"""Freeze GB200-015 R2 (refill pass 3) candidate + reference rules from discovery ledgers.

Selection is pre-declared from discovery only (no holdout read):
  - candidates: top fold-stable, |edge|>=1.5c, n>=40, games>=8 cells per family,
    deduplicated by distinct dim/rule (max 8 real, 4 role, 4 hist, 5 Kalshi)
  - references: key new one-way cells for holdout reporting.
Writes frozen_rules_r2.json.
"""
import json
import numpy as np
import pandas as pd
import common_r2 as C

WORK = C.WORK

FILES = {
    "real_r2new": "ledger_family1_real_r2.csv",
    "role_r2new": "ledger_family2_role_r2.csv",
    "hist_realvig_r2new": "ledger_family3_fs_r2.csv",
    "kalshi_r2new": "ledger_family4_kalshi_r2.csv",
}

# (family, rule_string, holdout_clauses or None, note)
CANDIDATES = [
    # --- real legs (directly holdout-scorable) ---
    ("real_r2new", "pre_close10_bin=high",
     [{"feature": "f_pre_close10_bin", "op": "==", "value": "high"}], ""),
    ("real_r2new", "tz_travel=none<=0 AND market=prop_pts",
     [{"feature": "f_tz_travel", "op": "==", "value": "none<=0"},
      {"feature": "f_market", "op": "==", "value": "prop_pts"}], ""),
    ("real_r2new", "subj_win_st_bin=mid AND three4_game=yes",
     [{"feature": "f_subj_win_st_bin", "op": "==", "value": "mid"},
      {"feature": "f_three4_game", "op": "==", "value": "yes"}], ""),
    ("real_r2new", "both_short=yes AND three4_own=yes",
     [{"feature": "f_both_short", "op": "==", "value": "yes"},
      {"feature": "f_three4_own", "op": "==", "value": "yes"}], ""),
    ("real_r2new", "subj_gf10_bin=high AND market=prop_pts",
     [{"feature": "f_subj_gf10_bin", "op": "==", "value": "high"},
      {"feature": "f_market", "op": "==", "value": "prop_pts"}], ""),
    ("real_r2new", "game_blowout10_bin=low AND home_away=away",
     [{"feature": "f_game_blowout10_bin", "op": "==", "value": "low"},
      {"feature": "f_home_away", "op": "==", "value": "away"}], ""),
    ("real_r2new", "pre_close10_bin=high AND home_away=away",
     [{"feature": "f_pre_close10_bin", "op": "==", "value": "high"},
      {"feature": "f_home_away", "op": "==", "value": "away"}], ""),
    ("real_r2new", "tz_travel=none<=0 AND b2b=no_b2b AND market=prop_pts",
     [{"feature": "f_tz_travel", "op": "==", "value": "none<=0"},
      {"feature": "f_b2b", "op": "==", "value": "no_b2b"},
      {"feature": "f_market", "op": "==", "value": "prop_pts"}], ""),
    # --- role probe (not holdout-scorable) ---
    ("role_r2new", "line_vs_l10=0.5-1.0 AND strength_bin=hi", None, "role_probe"),
    ("role_r2new", "line_pos=0.5-1.0_C", None, "role_probe"),
    ("role_r2new", "toi_strength=steady_hi", None, "role_probe"),
    ("role_r2new", "l5_18=ge18 AND strength_bin=lo", None, "role_probe"),
    # --- historical real-vig (not 2026 holdout-scorable) ---
    ("hist_realvig_r2new", "team_ga10_bin=mid AND pp_share_bin=0.50+", None, "hist_only"),
    ("hist_realvig_r2new", "toi_trend_bin=steady AND three4_own=yes", None, "hist_only"),
    ("hist_realvig_r2new", "team_ga10_bin=mid AND rate_prior_bin=2+", None, "hist_only"),
    ("hist_realvig_r2new", "backup_g=no AND close_ml_bin=<.45", None, "hist_only"),
    # --- Kalshi 85-95 universe (mapped to real-leg fields when possible) ---
    ("kalshi_r2new", "team_win_st_bin=mid AND stat=Spread",
     [{"feature": "f_subj_win_st_bin", "op": "==", "value": "mid"},
      {"feature": "f_market", "op": "in", "value": ["spread", "alt_spread"]}], "kalshi_mapped"),
    ("kalshi_r2new", "team_gd_st_gap_bin=dog AND band=85-88",
     [{"feature": "f_gd_st_gap_bin", "op": "==", "value": "dog"},
      {"feature": "price", "op": "between", "value": [0.85, 0.88]}], "kalshi_mapped"),
    ("kalshi_r2new", "game_rest_sum_bin=low<=4 AND stat=Spread",
     [{"feature": "f_rest_sum", "op": "==", "value": "low<=4"},
      {"feature": "f_market", "op": "in", "value": ["spread", "alt_spread"]}], "kalshi_mapped"),
    ("kalshi_r2new", "stat=Spread AND team_tz_travel=home AND band=85-88",
     [{"feature": "f_market", "op": "in", "value": ["spread", "alt_spread"]},
      {"feature": "f_tz_travel", "op": "==", "value": "home"},
      {"feature": "price", "op": "between", "value": [0.85, 0.88]}], "kalshi_mapped"),
    ("kalshi_r2new", "stat=Total AND game_exp_total_bin=high AND band=88-91",
     [{"feature": "f_market", "op": "==", "value": "total"},
      {"feature": "f_exp_total_bin", "op": "==", "value": "high"},
      {"feature": "price", "op": "between", "value": [0.88, 0.91]}], "kalshi_mapped"),
]

REFERENCES = [
    # real one-way new dims
    ("real_r2new", "pre_close10_bin=low", [{"feature": "f_pre_close10_bin", "op": "==", "value": "low"}]),
    ("real_r2new", "subj_win_st_bin=hi", [{"feature": "f_subj_win_st_bin", "op": "==", "value": "hi"}]),
    ("real_r2new", "subj_win_st_bin=lo", [{"feature": "f_subj_win_st_bin", "op": "==", "value": "lo"}]),
    ("real_r2new", "pre_blowout10_bin=high", [{"feature": "f_pre_blowout10_bin", "op": "==", "value": "high"}]),
    ("real_r2new", "pre_blowout10_bin=low", [{"feature": "f_pre_blowout10_bin", "op": "==", "value": "low"}]),
    ("real_r2new", "tz_travel=east2+", [{"feature": "f_tz_travel", "op": "==", "value": "east2+"}]),
    ("real_r2new", "tz_travel=east1", [{"feature": "f_tz_travel", "op": "==", "value": "east1"}]),
    ("real_r2new", "start_slot=afternoon<17", [{"feature": "f_start_slot", "op": "==", "value": "afternoon<17"}]),
    ("real_r2new", "exp_total_bin=high", [{"feature": "f_exp_total_bin", "op": "==", "value": "high"}]),
    ("real_r2new", "exp_total_bin=low", [{"feature": "f_exp_total_bin", "op": "==", "value": "low"}]),
    ("real_r2new", "rest_sum=low<=4", [{"feature": "f_rest_sum", "op": "==", "value": "low<=4"}]),
    ("real_r2new", "both_short=yes", [{"feature": "f_both_short", "op": "==", "value": "yes"}]),
    ("real_r2new", "max_rest=ge4", [{"feature": "f_max_rest", "op": "==", "value": "ge4"}]),
    ("real_r2new", "long_rest_own=ge5", [{"feature": "f_long_rest_own", "op": "==", "value": "ge5"}]),
    ("real_r2new", "home_b2b=yes", [{"feature": "f_home_b2b", "op": "==", "value": "yes"}]),
    ("real_r2new", "roadtrip3=lt3", [{"feature": "f_roadtrip3", "op": "==", "value": "lt3"}]),
    ("real_r2new", "season_gno=1-10", [{"feature": "f_season_gno", "op": "==", "value": "1-10"}]),
    ("real_r2new", "season_gno=11-20", [{"feature": "f_season_gno", "op": "==", "value": "11-20"}]),
    ("real_r2new", "game_tz_shift=east2+", [{"feature": "f_game_tz_shift", "op": "==", "value": "east2+"}]),
    ("real_r2new", "gd_gap_strong=strong", [{"feature": "f_gd_gap_strong", "op": "==", "value": "strong"}]),
    ("real_r2new", "game_abs_st_gap=high", [{"feature": "f_game_abs_st_gap", "op": "==", "value": "high"}]),
    ("role_r2new", "line_vs_l10=0.5-1.0", None),
    ("role_r2new", "win_st_bin=hi", None),
    ("hist_realvig_r2new", "backup_g=yes", None),
    ("hist_realvig_r2new", "toi_trend_bin=falling<-0.75", None),
    ("kalshi_r2new", "team_win_st_bin=mid", None),
    ("kalshi_r2new", "team_pre_close10_bin=high", None),
]


def main():
    led = {}
    for fam, fn in FILES.items():
        L = pd.read_csv(f"{WORK}/{fn}")
        led[fam] = {r["rule"]: r for r in L.to_dict("records")}

    rules = []
    idx = 1
    for role, items in [("candidate", CANDIDATES), ("reference", REFERENCES)]:
        for fam, rule, spec, *rest in items:
            row = led.get(fam, {}).get(rule)
            if row is None:
                print("MISSING RULE IN LEDGER:", fam, rule)
                continue
            note = rest[0] if rest else ""
            disc = {k: (None if pd.isna(row.get(k)) else
                        (bool(row[k]) if k in ("fold_stable", "bh_pass", "bonf_pass",
                                               "candidate_pass") else
                         (int(row[k]) if k in ("n", "hits", "games", "folds_same_sign",
                                               "folds_valid") else
                          (float(row[k]) if k not in ("rule", "dims", "direction", "family", "depth") else row[k]))))
                    for k in ("n", "hits", "hit", "price", "edge", "se", "t",
                              "p2", "p_binom", "p_cons", "games", "fold_stable",
                              "folds_same_sign", "folds_valid", "bh_pass", "bonf_pass",
                              "candidate_pass", "depth", "dims", "direction", "family")}
            rules.append({
                "variant_id": f"R2N-{idx:03d}",
                "role": role,
                "family": fam,
                "rule": rule,
                "direction": row.get("direction"),
                "note": note,
                "discovery": disc,
                "holdout_spec": ({"type": "clauses", "clauses": spec} if spec
                                 else {"type": "unscorable"}),
            })
            idx += 1

    manifest = {
        "lane": "GB200-015-R2-refill3",
        "sport": "nhl",
        "band": [0.80, 0.95],
        "frozen_before_holdout": True,
        "candidate_criteria": "fold_stable & |edge|>=1.5c & n>=40 & games>=8; top per family; dedup",
        "verdict_rule": ("CONFIRMED requires discovery BH q=0.10 on p_cons (within-family or "
                         "combined), discovery fold_stable, holdout n>=10 & games>=3, same sign, "
                         "|holdout edge|>=0.5c; INCONCLUSIVE if not scorable or holdout n<10 or "
                         "games<3; otherwise NOT CONFIRMED."),
        "n_rules": len(rules),
        "n_candidates": sum(1 for r in rules if r["role"] == "candidate"),
        "rules": rules,
    }
    json.dump(manifest, open(f"{WORK}/frozen_rules_r2.json", "w"), indent=1, default=str)
    print("frozen rules:", len(rules), "candidates:", manifest["n_candidates"])


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Print the figures quoted in the CLA-258 report from out/wf_results.json (read-only)."""
import json
import os
import sys

P = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "wf_results.json")
R = json.load(open(P))


def line(*a):
    print(" | ".join(str(x) for x in a))


print("== DESC: league drift")
for r in R["desc"]["league_drift"]:
    line(r["season"], r["n_elig"], r["qh3_rate_elig"], r["long3_rate_elig"], "oe_qh raw/c", r["oe_qh_raw"], r["oe_qh_centred"],
         "oe_long raw/c", r["oe_long_raw"], r["oe_long_centred"])
print("== DESC: tercile shares vs prior cuts and rank; flag rates")
for T, v in R["desc"]["tercile_shares_vs_prior_cuts"].items():
    line(T, "raw qh", v["log_qh3"], "cuts-centred qh", v["log_qh3_c"], "rank qh", v["rank_qh3"], "raw long", v["log_long3"],
         "cuts-centred long", v["log_long3_c"], "rank long", v["rank_long3"])
for T, v in R["desc"]["flag_rates"].items():
    line(T, "rank", list(v["rank"].values()), "prereg", list(v["uncentred_prereg"].values()))
print("== G0")
g = R["g0"]
line("pairs", g["pairs"], "sd", g["sd_between_team_seasons"])
for m, v in g["yoy"].items():
    line(m, v["pearson"], v["spearman"], v["ci95_team_boot"], v["by_pair"])
for k, v in g["new_arms"].items():
    line(k, v["pairs"], v["mean_n"], "qh", v["qh_oe"], "long", v["long_oe"])
line("split-pitcher", g["split_pitcher_same_season"])
print("== MECHANISM pooled")
for ev, v in R["mechanism"]["pooled"].items():
    line(ev, v["n"], v["rate"], "brier league", v["brier_league"], "team", v["dbrier_team"], "lpo", v["dbrier_lpo"],
         "pit", v["dbrier_pit"], "fit", v["dbrier_fit"])
    line("   terciles", [(t["n"], t["rate"], t["expected"]) for t in v["by_team_tercile"]], v["top_minus_bottom_resid"])
for r in R["mechanism"]["by_season"]:
    line(r["season"], r["event"], "coef", r["fit_coef_[int,logit_e,log_team_lpo,log_pitcher]"], "tmb", r["top_minus_bottom_resid"],
         "dteam", r["dbrier_team"], "dfit", r["dbrier_fit_lpo_plus_pitcher"])
print("== MODEL LEGS by class")
for c, v in R["legs_model"]["by_class"].items():
    line(c, v["n"], v["base_rate"], v["brier_base"], "nlock", v["n_lock_base"])
    for arm in ("cond_prereg", "cond", "pit", "pit_lpo", "uncond"):
        line("   ", arm, v["dbrier_" + arm], "lock", v.get("dbrier_lock_" + arm))
    for k, s in v["lock_calibration"].items():
        if k.split("_")[0] in ("base", "cond") and "prereg" not in k:
            line("    cal", k, s["n"], s["pred"], s["hit"], s["gap_pp"], s["se_pp"], s["brier"])
    for k, s in v["sorting"].items():
        line("    sort", k, s["n_top"], s["n_bottom"], s["hit_top"], s["hit_bottom"], s["resid_top_minus_bottom_pp"], s["se_pp"], s["z"], s["by_season_pp"])
print("== KALSHI")
K = R["kalshi"]
line(K["coverage"])
for name, c in K["cells"].items():
    a = c["all"]
    line(name, a["n"], a["pitcher_games"], a["dates"], "hit", a["hit"], "ask", a["ask"], "mid", a["mid"], "h-ask", a["hit_minus_ask_pp"],
         a["se_ask_pp"], "h-mid", a["hit_minus_mid_pp"], a["se_mid_pp"], "brier", a["brier_mid"])
    for nm in ("long3", "qh3"):
        line("    by %s third" % nm, [(t["n"], t.get("hit"), t.get("ask"), t.get("hit_minus_ask_pp"), t.get("se_ask_pp")) for t in c["by_%s_tercile" % nm]],
             "tmb resid mid", c["%s_top_minus_bottom_resid_mid_pp" % nm])
    for fl in ("long_flag", "long_flag_prereg", "quick_flag", "short_flag"):
        f = c[fl]
        line("    ", fl, f["flagged"]["n"], f["flagged"].get("hit"), f["flagged"].get("ask"), "unfl", f["unflagged"]["n"],
             f["unflagged"].get("hit"), f["unflagged"].get("ask"), f["flagged_minus_unflagged_resid_ask_pp"])
    if name.endswith("90+_tight") or name.endswith("85+_tight"):
        line("    slopes", {k: (s["b_per_sd"], s["se"], s["z"]) for k, s in c["offset_logit_slopes_on_mid"].items()
                            if k in ("log_long3_c", "log_qh3_c", "log_long3", "log_qh3", "log_long3_lpo_c", "log_p_long3_c", "log_p_qh3_c", "u_short10", "u_tto3")})
        line("    by_rung", {k: (s["n"], s["hit"], s["ask"], s["hit_minus_ask_pp"], s["se_ask_pp"]) for k, s in c["by_rung"].items()})
print("== LADDER")
for k, v in K["ladder"].items():
    line(k, v["n"], v["hit"], v["mid"], v["brier_mid"], {n: (s["b_per_sd"], s["se"], s["z"]) for n, s in v.items() if isinstance(s, dict)})
print("== POSTMORTEM")
line("no_ceiling", K["no_ceiling_postmortem"])
line("yes_floor", K["yes_floor_postmortem"])

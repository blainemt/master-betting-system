#!/usr/bin/env python3
"""CLA-203: print compact tables from out_nfl_{clean,leak,shuffle}.json (read-only)."""
import json

O = "/workspace/master-betting/research/claude_architect/reports/CLA-203_scripts/"
M = {}
for m in ("clean", "leak", "shuffle"):
    try:
        M[m] = json.load(open(O + "out_nfl_%s.json" % m))
    except Exception as e:
        print(m, "missing", e)
WINS = ["2006_2026", "2010_2026", "2017_2024_repo_window", "2025_2026_after_post"]
KEYS = ["all_games_mean_of_50", "top3_consensus", "top3_no_consensus_first_model", "hindsight_bin_filter",
        "walk_forward_bin_filter", "consensus_weeks_1_4", "consensus_weeks_5_plus"]
for m, d in M.items():
    print("=====", m, "slots", d["slots"], "features", d["features"], "games", d["games_scored"])
    for w in WINS:
        b = d[w]
        print("--", w, "brier model", b["brier_mean_of_50"], "coin", b["brier_coin"], "diff", b["brier_diff_model_minus_coin"]["mean"],
              "z", b["brier_diff_model_minus_coin"]["z_vs0"])
        for k in KEYS:
            x = b[k]
            if x.get("n"):
                print("   %-32s n %5d acc %6.2f se %5.2f z %6s units %7.1f" % (k, x["n"], x["acc_pct"], x["se_pct"], x["z_vs_50"], x["units_at_minus110"]))
            else:
                print("   %-32s n 0" % k)
        if w in ("2010_2026", "2017_2024_repo_window"):
            print("   score bins:", json.dumps(b["by_score_bin"]))
            print("   by confidence:", json.dumps(b["consensus_by_confidence"]))
    print("-- booster by consensus")
    for c, t in d["booster_by_consensus"].items():
        print("  ", c, {k: (v if not isinstance(v, dict) else (v["n"], v["hit_pct"], v["table_p0_pct"], v["gap_pp"], v["gap_se_pp"])) for k, v in t.items()})
    print("-- booster shift walk-forward")
    for c, t in d["booster_shift_walk_forward"].items():
        print("  ", c, t)
    print("-- gate p0>=0.90:", json.dumps(d.get("booster_gate_p0_ge_90")))
    bt = d["booster_shift_betas"]
    tc = [v for k, v in bt.items() if k.startswith("TC")]
    tf = [v for k, v in bt.items() if k.startswith("TF")]
    print("-- betas TC min/max", min(tc), max(tc), "positive", sum(1 for v in tc if v > 0), "of", len(tc),
          "| TF min/max", min(tf), max(tf), "positive", sum(1 for v in tf if v > 0), "of", len(tf))

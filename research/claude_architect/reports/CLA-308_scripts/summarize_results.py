#!/usr/bin/env python3
"""CLA-308: print the figures quoted in the report from out/results.json."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def pick(d, keys):
    return dict((k, d.get(k)) for k in keys)


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out", "results.json")
    with open(path) as fh:
        r = json.load(fh)
    sk = ("slope_per_sd", "se_date", "z_date", "se_team", "z_team", "n")
    print("== parity")
    print(json.dumps(r["parity"], sort_keys=True))
    print(json.dumps(r["z_constants"], sort_keys=True))
    print(json.dumps(r["kalshi_coverage"], sort_keys=True))
    m = r["mechanism"]
    print("== mechanism, test starts", m["test_starts"])
    for k in ("short10", "early18", "opener", "k_lt2", "k_lt3"):
        c = m[k]
        print(k, "rate flag/unflag", c["rate_flagged"], c["rate_unflagged"], "expected", c["expected_flagged"], c["expected_unflagged"])
        print("   raw", json.dumps(c["raw"]))
        print("   residual", json.dumps(c["after_pitcher_expected"]))
        print("   residual by season", json.dumps(c["by_season_residual_pp"]))
        print("   slope team", json.dumps(pick(c["slope_team"], sk)))
        print("   slope team, pitcher left out", json.dumps(pick(c["slope_team_pitcher_left_out"], sk)))
        print("   first start for team", json.dumps(c["new_to_team"]))
    print("== floor_box")
    for k, c in sorted(r["floor_box"].items()):
        print(k, "n90", c["n_90plus"], "pred", c["pred_90plus"], "hit", c["hit_90plus"])
        print("   flag 90+", json.dumps(c["flag_contrast_90plus"]))
        print("   slope 90+", json.dumps(pick(c["slope_90plus"], sk)))
        print("   slope all", json.dumps(pick(c["slope_all"], sk)))
        for s, v in sorted(c["by_season"].items()):
            print("    ", s, "n", v["n"], "hit f/u", v["hit_flag"], v["hit_unflag"], "pred f/u", v["pred_flag"], v["pred_unflag"],
                  "flag", json.dumps(v["flag"]), "slope", json.dumps(pick(v["slope"], sk)))
    k = r["kalshi"]
    print("== kalshi", json.dumps(k["team_table"]))
    for cn, c in sorted(k["cells"].items()):
        print("--", cn)
        print("  all", json.dumps(c["all"]))
        print("  slope frozen z", json.dumps(c["slope_frozen_z"]))
        print("  slope CLA-258 z", json.dumps(c["slope_cla258_z_parity"]))
        f = c["flag_top6"]
        print("  top6", json.dumps(dict((x, f[x]) for x in f if x not in ("flagged", "unflagged"))))
        print("     flagged", json.dumps(f["flagged"]))
        print("     unflagged", json.dumps(f["unflagged"]))
        print("  fixed 0.15", json.dumps(c["flag_fixed_015_parity"]))
        print("  permutation", json.dumps(c["permutation"]))
    c = k["cells"]["yes_floor_85_tight"]
    print("== gate cell detail")
    print("leave one team out", json.dumps(c["leave_one_team_out"]))
    print("by half", json.dumps(c["by_half"]))
    print("one per pitcher-game", json.dumps(c["one_per_pitcher_game"]))
    for b in c["by_rank_band"]:
        print("  band", json.dumps(b))
    for b in c["by_price_band_and_flag"]:
        print("  price band", json.dumps(b))
    for a, b in c["decomposition"].items():
        print("  decomposition", a, json.dumps(b))
    for lab, md in c["mediation_by_exit_class"].items():
        print("  mediation", lab, md["games"], md["loss_rate"], md["mid"])
        for e, v in md["by_exit_class"].items():
            print("      ", e, json.dumps(v))
    print("  postmortem", json.dumps(c["postmortem_all"]))
    print("== gate replay 2026")
    print(json.dumps(r["gate_replay_2026"], indent=1, sort_keys=True))
    print("== forward power", json.dumps(r["forward_power"]))
    print("== veto in sample 2026", json.dumps(r["veto_in_sample_2026"]))
    print("== ledger", json.dumps(r["ledger"]))
    print("== gate legs written", json.dumps(r["gate_legs_written"]))


if __name__ == "__main__":
    main()

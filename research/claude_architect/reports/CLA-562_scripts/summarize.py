"""Print compact tables from CLA-562 outputs."""
import json
O = "/workspace/master-betting/research/claude_architect/reports/CLA-562_scripts/out/"


def L(n):
    return json.load(open(O + n))


def g(c):
    if not c or c.get("n", 0) == 0:
        return "n=0"
    return "n=%d hit=%.4f cl=%.4f gap=%+.4f se=%s z=%s D=%d" % (c["n"], c["hit"], c["claimed"], c["gap"], c["se"], c["z"], c["clusters"])


def b(c):
    if not c or c.get("n", 0) == 0:
        return "n=0"
    return "n=%d d=%+.3f se=%s z=%s" % (c["n"], c["diff_x1e4"], c["se_x1e4"], c["z"])


a = L("a_game_lines_location_vs_shape.json")
print("== A moments")
for k, v in a["moments"].items():
    print(k, v)
print("== A by season")
for k, v in a["by_season_mean_minus_median"].items():
    print(k, {s: (x["n"], x["mean"], x["median"]) for s, x in v.items()})
print("== A cells")
for k, c in a["cells"].items():
    print("--", k, "dates", c["test_dates"])
    for arm in ("n0", "n1", "n2", "tab", "min_n1_tab"):
        print("  own90", arm, g(c["own90_" + arm]))
    for arm, x in c["common90_brier"].items():
        print("  brier", arm, b(x))
bb = L("b_ladder_inversion.json")
print("== B", bb["n_ladder_legs"], bb["n_scored"], bb["fits_last"])
for k, c in bb["cells"].items():
    print("--", k)
    print("  vs_mid", g(c["vs_mid"]))
    print("  vs_inv", g(c["vs_inv"]))
    print("  brier inv-mid", b(c["brier_inv_vs_mid"]), "| min-mid", b(c["brier_min_vs_mid"]))
    if "brier_pois_vs_mid" in c:
        print("  brier pois-mid", b(c["brier_pois_vs_mid"]), "| vs_pois", g(c["vs_pois"]))
    print("  mid90", g(c["mid90_vs_mid"]), "\n  inv90", g(c["inv90_vs_inv"]))
cc = L("c_recency_blend.json")
print("== C")
for k, c in cc.items():
    print(k, "n", c["n"], "\n moved", g(c["moved_last_mid"]), "\n movedfirst", g(c["moved_first_mid"]), "\n flat", g(c["flat_last_mid"]), "\n blend", b(c["wf_blend_vs_last"]), c["w_path"])
dd = L("d_maker_fill_sim.json")
print("== D")
for k, c in dd.items():
    if c["n"] < 40:
        continue
    print("--", k, "n", c["n"], "fill s/l", c["fill_rate_strict"], c["fill_rate_loose"])
    print("  all_vs_bid", g(c["all_vs_bid"]))
    print("  all_vs_mid", g(c["all_vs_first_mid"]))
    print("  all_vs_ask", g(c["all_vs_first_ask"]))
    print("  filledS_vs_bid", g(c["filled_strict_vs_bid"]))
    print("  filledL_vs_bid", g(c["filled_loose_vs_bid"]))
    print("  unfilled_vs_ask", g(c["unfilled_vs_first_ask"]))
    print("  net", c["net_per_contract"])
ee = L("e_move_points.json")
print("== E")
for k, c in ee.items():
    if "last_mid" in c:
        print(k, "share", c["share_of_sport"], "\n  last", g(c["last_mid"]), "\n  first", g(c["first_mid"]))
    else:
        print(k, b(c))
ff = L("f_devig_and_multiplier.json")
print("== F")
for k, c in ff["devig_by_sport_band"].items():
    print("--", k)
    for arm in ("mid", "ask", "bid", "proportional", "power"):
        print("  ", arm, g(c[arm]))
    print("   brier power-mid", b(c["brier_power_vs_mid"]), "prop-mid", b(c["brier_prop_vs_mid"]))
for k, c in ff["multiplier16"].items():
    print(k, c)

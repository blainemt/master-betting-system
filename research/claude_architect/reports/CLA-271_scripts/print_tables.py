#!/usr/bin/env python3
"""Print the tables of CLA-271_scripts/res_replay.json in a compact text form.
Usage: python3 -I CLA-271_scripts/print_tables.py CLA-271_scripts/res_replay.json"""
import json
import sys


def f(x, nd=4):
    return "None" if x is None else ("%." + str(nd) + "f") % x


def main(path):
    r = json.load(open(path))
    print("CAP: key n dates hit cal_p | raw gap(se) brier | used mean gap(se) brier dB(se) z | ask gap brier dB z"
          " | q gap dB z | mid gap dB | keep n hit | drop n hit")
    for k, c in r["cap_table"].items():
        if c["n"] == 0:
            print(k, "n=0")
            continue
        u, a, q, m, raw, s = c["used"], c["ask"], c["cap_q"], c["cap_mid"], c["raw"], c["screen"]
        print(k, c["n"], c["dates"], f(c["hit"]), f(c["mean_cal_p"]),
              "| raw", f(raw["gap"]), f(raw["gap_se"]), f(raw["brier"], 5),
              "| used", f(u["mean_p"]), f(u["gap"]), f(u["gap_se"]), f(u["brier"], 5), f(u["d_brier_vs_raw"], 5),
              f(u["d_brier_se"], 5), f(u["z"], 2),
              "| ask", f(a["gap"]), f(a["brier"], 5), f(a["d_brier_vs_raw"], 5), f(a["z"], 2),
              "| q", f(q["gap"]), f(q["d_brier_vs_raw"], 5), f(q["z"], 2),
              "| mid", f(m["gap"]), f(m["d_brier_vs_raw"], 5),
              "| keep", s["keep_n"], f(s["keep_hit"]), "| drop", s["drop_n"], f(s["drop_hit"]))
    print()
    for ck, p in r["promotion_windows"].items():
        print("PROMO", ck, dict((k, v) for k, v in p.items() if k != "detail"))
        for w in p["detail"]:
            print("  ", w["from"], w["to"], w["n"], "dB", f(w["d_brier"], 5), "z", f(w["z"], 2), "gap", f(w["gap_used"]),
                  "big", w["big_dates"], w["big_dates_lift_ok"], "5leg", w["five_leg"]["tickets"], w["five_leg"]["won"],
                  f(w["five_leg"]["predicted"], 1), "|", int(w["check1_brier"]), int(w["check2_gap"]),
                  int(w["check3_screen_lift"]), int(w["check4_five_leg"]), "eval", w["evaluable"])
    print()
    print("FIVE", json.dumps(r["five_leg"]))
    print()
    for sp, d in r["drift"].items():
        print("DRIFT", sp, json.dumps(d))
    print()
    for k, c in r["width_table"].items():
        print("W", k, c["n"], f(c["hit"]), "ask", f(c["gap_ask"]), f(c["se_ask"]), "mid", f(c.get("gap_mid")),
              "audit", f(c["gap_audit"]), f(c["se_audit"]), "brier ask/audit", f(c.get("brier_ask"), 5),
              f(c.get("brier_audit"), 5))
    print()
    for k, c in r["rfq"].items():
        print("RFQ", k, json.dumps(c))
    for k, c in r["dabble_min"].items():
        print("DAB", k, json.dumps(c))


if __name__ == "__main__":
    main(sys.argv[1])

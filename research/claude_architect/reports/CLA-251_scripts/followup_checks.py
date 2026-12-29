#!/usr/bin/env python3
"""CLA-251 follow-up checks on placed tickets and Dabble legs (reads JSONL only).

Run:  python3 -B followup_checks.py     -> followup_results.json
  a  placed-ticket join: ledger player_id route vs the name-only route CLA-161 used
  b  deep-rotation flag on placed YES legs with the placebos CLA-161 applied to the panel
  c  short-game count (n_short) on placed starter NO legs
  d  post-mortem tag base rates (hits vs misses)
  e  Dabble NBA legs by flag
"""
import json
import os
from collections import defaultdict

import bench_minutes_stability as B
from backtest_cla251 import G147, PLACED, R, summ

HERE = os.path.dirname(os.path.abspath(__file__))
DABBLE = os.path.join(R, "CLA-161_scripts", "dabble_nba161.jsonl")


def main():
    idx = B.BoxIndex.from_games(B.load_jsonl(G147))
    names = defaultdict(set)
    for g in B.load_jsonl(G147):
        for p in g["players"]:
            names[B.name_key(p["n"])].add(str(p["id"]))
    seen, rows = set(), []
    n_unique = 0
    for leg in B.load_jsonl(PLACED):
        if leg.get("sport") != "nba" or leg.get("result") not in ("hit", "miss"):
            continue
        key = (leg["ticker"], leg["side"], leg["slate_date"])
        if key in seen:
            continue
        seen.add(key)
        n_unique += 1
        c = names.get(B.name_key(leg.get("player")), set())
        by_name = list(c)[0] if len(c) == 1 else None
        pid = leg.get("player_id") or by_name
        if not pid or leg.get("ask") is None:
            continue
        ps, b, team, _ = idx.state_as_of(pid, leg["slate_date"])
        if ps is None or ps["pn"] < 5:
            continue
        fl = B.flags(ps, b)
        rows.append({"sd": leg["slate_date"], "side": leg["side"], "ask": leg["ask"],
                     "y": int(leg["result"] == "hit"), "vol": fl["flag_vol_starter"],
                     "deep": fl["flag_deep_rot"], "starter": fl["is_starter"], "has_b": b is not None,
                     "n_short": ps["n_short"], "pmm": ps["pmm"], "minutes": leg.get("minutes"),
                     "prot": B.is_prot_ticker(leg["ticker"]), "market": (leg.get("market") or "").replace("PROT", ""),
                     "by_name": by_name is not None, "has_pid": bool(leg.get("player_id")),
                     "name_null": not leg.get("player")})
    out = {"unique_graded_nba_legs": n_unique, "with_state_pn5": len(rows),
           "matched_by_name_route": sum(r["by_name"] for r in rows),
           "ledger_player_id_present": sum(r["has_pid"] for r in rows)}
    no = [r for r in rows if r["side"] == "no"]
    out["a_join_routes"] = {
        "name_route_no_flagged": summ([r for r in no if r["vol"] and r["by_name"]]),
        "name_route_no_unflagged": summ([r for r in no if not r["vol"] and r["by_name"]]),
        "id_only_no_flagged": summ([r for r in no if r["vol"] and not r["by_name"]]),
        "id_only_no_unflagged": summ([r for r in no if not r["vol"] and not r["by_name"]]),
        "all_no_flagged": summ([r for r in no if r["vol"]]),
        "all_no_unflagged": summ([r for r in no if not r["vol"]])}
    by_mk = {}
    for mk in sorted({r["market"] for r in no}):
        f = [r for r in no if r["vol"] and r["market"] == mk]
        if f:
            by_mk[mk] = "%d/%d" % (sum(r["y"] for r in f), len(f))
    out["a_join_routes"]["flagged_no_by_market"] = by_mk
    dates = sorted({r["sd"] for r in rows})
    half = dates[len(dates) // 2]
    yes = [r for r in rows if r["side"] == "yes" and r["has_b"]]
    y90 = [r for r in yes if r["ask"] >= 0.9]
    bres = {"split_date": half}
    for name, fam in (("yes90", y90), ("yes80_90", [r for r in yes if 0.8 <= r["ask"] < 0.9]),
                      ("yes90_prot", [r for r in y90 if r["prot"]]),
                      ("yes90_nonprot", [r for r in y90 if not r["prot"]]),
                      ("yes_prot_all", [r for r in yes if r["prot"]]),
                      ("yes90_first_half", [r for r in y90 if r["sd"] < half]),
                      ("yes90_second_half", [r for r in y90 if r["sd"] >= half]),
                      ("yes90_starters", [r for r in y90 if r["starter"]])):
        bres[name] = {"deep": summ([r for r in fam if r["deep"]]), "not_deep": summ([r for r in fam if not r["deep"]])}
    for mk in sorted({r["market"] for r in y90}):
        fam = [r for r in y90 if r["market"] == mk]
        bres["yes90_mk_" + mk] = {"deep": summ([r for r in fam if r["deep"]]),
                                  "not_deep": summ([r for r in fam if not r["deep"]])}
    out["b_deep_rot_placed"] = bres
    st = [r for r in no if r["starter"] and r["ask"] >= 0.8]
    out["c_n_short_placed_starter_no80"] = {
        "n_short_0": summ([r for r in st if r["n_short"] == 0]),
        "n_short_1": summ([r for r in st if r["n_short"] == 1]),
        "n_short_2plus": summ([r for r in st if r["n_short"] >= 2])}
    tags = {}
    for side, tag, test in (("no", "MIN_HIGH", lambda r: r["minutes"] - r["pmm"] >= B.MIN_DEV_TAG),
                            ("yes", "MIN_LOW", lambda r: r["minutes"] - r["pmm"] <= -B.MIN_DEV_TAG)):
        fam = [r for r in rows if r["side"] == side and r["minutes"] is not None]
        hit = [r for r in fam if r["y"] == 1]
        miss = [r for r in fam if r["y"] == 0]
        tagged = [r for r in fam if test(r)]
        tags[side + "_" + tag] = {
            "legs": len(fam), "share_of_hits": round(100 * sum(test(r) for r in hit) / len(hit), 1),
            "share_of_misses": round(100 * sum(test(r) for r in miss) / len(miss), 1),
            "hit_pct_when_tagged": round(100 * sum(r["y"] for r in tagged) / len(tagged), 1),
            "hit_pct_otherwise": round(100 * sum(r["y"] for r in fam if not test(r)) / (len(fam) - len(tagged)), 1)}
    out["d_tag_base_rates"] = tags
    dab = []
    for leg in B.load_jsonl(DABBLE):
        if not leg.get("id") or leg.get("hit") is None or leg.get("pf") is None:
            continue
        ps, b, team, _ = idx.state_as_of(leg["id"], leg["date"])
        if ps is None or ps["pn"] < 5:
            continue
        fl = B.flags(ps, b)
        dab.append({"sd": leg["date"], "side": leg["side"], "y": leg["hit"], "pf": leg["pf"],
                    "vol": fl["flag_vol_starter"], "deep": fl["flag_deep_rot"]})
    out["e_dabble"] = {
        "legs": len(dab),
        "less_vol": summ([r for r in dab if r["side"] == "less" and r["vol"]], "pf"),
        "less_not_vol": summ([r for r in dab if r["side"] == "less" and not r["vol"]], "pf"),
        "more_deep": summ([r for r in dab if r["side"] == "more" and r["deep"]], "pf"),
        "more_not_deep": summ([r for r in dab if r["side"] == "more" and not r["deep"]], "pf")}
    with open(os.path.join(HERE, "followup_results.json"), "w") as fh:
        json.dump(out, fh, indent=1)

    def s(d):
        if not isinstance(d, dict) or "n" not in d:
            return d
        if d["n"] == 0:
            return "n=0"
        return "n=%d d=%s hits=%s hit=%s price=%s diff=%s se=%s z=%s" % (
            d["n"], d.get("dates"), d.get("hits"), d.get("hit_pct"), d.get("price_pct"),
            d.get("diff_pts"), d.get("se_pts"), d.get("z"))
    for k, v in out.items():
        if isinstance(v, dict):
            print(k)
            for kk, vv in v.items():
                if isinstance(vv, dict) and "n" not in vv and all(isinstance(x, dict) for x in vv.values()):
                    print("   ", kk, " | ".join("%s: %s" % (a, s(b)) for a, b in vv.items()))
                else:
                    print("   ", kk, s(vv))
        else:
            print(k, v)


if __name__ == "__main__":
    main()

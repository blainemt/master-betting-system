#!/usr/bin/env python3
"""CLA-249: season-wide post-mortem replay. Every game is graded with the row a pregame run
would have written (features from earlier dates only). Reads games249.jsonl only."""
import json
import os
import sys

import backtest249 as bt
import foul_matchup as fm

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    games = fm.read_jsonl(os.path.join(HERE, "games249.jsonl"))
    pms, rows = [], []
    for g, m, act, _ in fm.walk(games):
        if not (g["d1"] and m["gfoul"] is not None and act and g["close_total"] is not None):
            continue
        row = dict(m, espn_event_id=g["id"], slate_date=g["day"], close_total=g["close_total"], close_spread_home=g["close_spread_home"])
        pm = fm.postmortem(row, g)
        if pm["graded"]:
            pms.append(pm)
            rows.append(row)
    sides = [p[s] for p in pms for s in ("home", "away")]
    out = {"games": len(pms),
           "exp_fta_bias": bt.mean([s["fta_surprise"] for s in sides]),
           "exp_fta_mae": bt.mean([abs(s["fta_surprise"]) for s in sides]),
           "exp_ftr_bias": bt.mean([s["real_ftr"] - s["exp_ftr"] for s in sides]),
           "tags": {t: sum(1 for s in sides if s["tag"] == t) / len(sides) for t in ("WHISTLE_HIGH", "WHISTLE_NORMAL", "WHISTLE_LOW")},
           "r_ft_surprise_vs_total_miss": bt.pearson([p["ft_pts_surprise_total"] for p in pms], [p["total_minus_close"] for p in pms]),
           "sd_ft_pts_surprise_total": (bt.mean([p["ft_pts_surprise_total"] ** 2 for p in pms]) - bt.mean([p["ft_pts_surprise_total"] for p in pms]) ** 2) ** 0.5,
           "sd_total_minus_close": (bt.mean([p["total_minus_close"] ** 2 for p in pms]) - bt.mean([p["total_minus_close"] for p in pms]) ** 2) ** 0.5}
    by_t = {}
    for p in pms:
        if p["gfoul_tercile"] is not None:
            by_t.setdefault(p["gfoul_tercile"], []).append(p)
    out["by_gfoul_tercile"] = {str(t): {"n": len(v), "ft_pts_surprise": bt.mean([p["ft_pts_surprise_total"] for p in v]),
                                        "field_part": bt.mean([p["field_pts_part"] for p in v]),
                                        "total_minus_close": bt.mean([p["total_minus_close"] for p in v]),
                                        "abs_total_miss": bt.mean([abs(p["total_minus_close"]) for p in v]),
                                        "abs_field_part": bt.mean([abs(p["field_pts_part"]) for p in v]),
                                        "abs_ft_part": bt.mean([abs(p["ft_pts_surprise_total"]) for p in v])} for t, v in sorted(by_t.items())}
    for name, sel in (("no_over_plus20_busts", lambda p: p["total_minus_close"] >= 20), ("no_over_plus25_busts", lambda p: p["total_minus_close"] >= 25),
                      ("yes_over_minus20_busts", lambda p: p["total_minus_close"] <= -20), ("yes_over_minus25_busts", lambda p: p["total_minus_close"] <= -25)):
        q = [p for p in pms if sel(p)]
        out[name] = {"n": len(q), "mean_miss": bt.mean([p["total_minus_close"] for p in q]),
                     "mean_ft_part": bt.mean([p["ft_pts_surprise_total"] for p in q]),
                     "mean_field_part": bt.mean([p["field_pts_part"] for p in q]),
                     "share_driver_free_throws": sum(1 for p in q if p.get("miss_driver") == "free_throws") / len(q) if q else None,
                     "share_any_side_whistle_high": sum(1 for p in q if "WHISTLE_HIGH" in (p["home"]["tag"], p["away"]["tag"])) / len(q) if q else None,
                     "share_any_side_whistle_low": sum(1 for p in q if "WHISTLE_LOW" in (p["home"]["tag"], p["away"]["tag"])) / len(q) if q else None}
    out["all_games_share_any_side_whistle_high"] = sum(1 for p in pms if "WHISTLE_HIGH" in (p["home"]["tag"], p["away"]["tag"])) / len(pms)
    out["all_games_share_any_side_whistle_low"] = sum(1 for p in pms if "WHISTLE_LOW" in (p["home"]["tag"], p["away"]["tag"])) / len(pms)
    edge = [p for p in pms if p.get("foul_edge_side_covered") is not None]
    out["foul_edge_side_cover_rate"] = {"n": len(edge), "rate": sum(1 for p in edge if p["foul_edge_side_covered"]) / len(edge)}
    with open(os.path.join(HERE, "pm_summary249.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

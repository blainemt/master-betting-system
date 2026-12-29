"""CLA-096 re-run: is the NBA assists YES (ask >= 0.90) shortfall a wide-quote artefact, and is it stable in time?

Source: CLA-103_scripts/panel_trk.jsonl (tracked Kalshi legs, last pre-game ask `a`, mid `m`, production cal_p `c`,
result `y`, slate date `d`, game id `g`). Width = 2 * (a - m). Read-only.
usage (repo root): python3 -I research/claude_architect/reports/CLA-096_scripts/bt_s3_width.py
"""
import json
import math
from collections import defaultdict

PANEL = "research/claude_architect/reports/CLA-103_scripts/panel_trk.jsonl"


def cl(vals, keys):
    n = len(vals)
    if n == 0:
        return None
    m = sum(vals) / n
    g = defaultdict(float)
    for v, k in zip(vals, keys):
        g[k] += v - m
    G = len(g)
    se = math.sqrt(sum(x * x for x in g.values()) / (n * n) * (G / (G - 1))) if G > 1 else None
    return m, se, G


def summ(sub):
    if not sub:
        return {"n": 0}
    ha = cl([r["y"] - r["a"] for r in sub], [r["d"] for r in sub])
    hm = cl([r["y"] - r["m"] for r in sub], [r["d"] for r in sub])
    hg = cl([r["y"] - r["a"] for r in sub], [r["g"] for r in sub])
    return {
        "n": len(sub), "dates": ha[2], "games": hg[2],
        "hit_pct": round(100 * sum(r["y"] for r in sub) / len(sub), 2),
        "ask_pct": round(100 * sum(r["a"] for r in sub) / len(sub), 2),
        "mid_pct": round(100 * sum(r["m"] for r in sub) / len(sub), 2),
        "hit_minus_ask_pp": round(100 * ha[0], 2), "se_date_pp": round(100 * ha[1], 2) if ha[1] else None,
        "se_game_pp": round(100 * hg[1], 2) if hg[1] else None,
        "hit_minus_mid_pp": round(100 * hm[0], 2), "se_mid_date_pp": round(100 * hm[1], 2) if hm[1] else None,
        "brier_ask": round(sum((r["a"] - r["y"]) ** 2 for r in sub) / len(sub), 5),
        "brier_mid": round(sum((r["m"] - r["y"]) ** 2 for r in sub) / len(sub), 5),
    }


def main():
    rows = [json.loads(l) for l in open(PANEL)]
    rows = [r for r in rows if r.get("a") is not None and r.get("m") is not None and r.get("y") is not None]
    for r in rows:
        r["w"] = round(2 * (r["a"] - r["m"]), 4)
    out = {}
    cell = [r for r in rows if r["sp"] == "nba" and r["fam"] == "player_assists" and r["sd"] == "yes" and r["a"] >= 0.90]
    out["assists_yes_090_all"] = summ(cell)
    out["by_width"] = {
        "w<=0.02": summ([r for r in cell if r["w"] <= 0.02 + 1e-9]),
        "0.02<w<0.05": summ([r for r in cell if 0.02 + 1e-9 < r["w"] < 0.05 - 1e-9]),
        "w<0.05": summ([r for r in cell if r["w"] < 0.05 - 1e-9]),
        "w>=0.05": summ([r for r in cell if r["w"] >= 0.05 - 1e-9]),
    }
    out["by_ask_band_w<0.05"] = {
        "0.90-0.93": summ([r for r in cell if r["w"] < 0.05 - 1e-9 and r["a"] < 0.93]),
        "0.93-0.96": summ([r for r in cell if r["w"] < 0.05 - 1e-9 and 0.93 <= r["a"] < 0.96]),
        "0.96+": summ([r for r in cell if r["w"] < 0.05 - 1e-9 and r["a"] >= 0.96]),
    }
    dates = sorted({r["d"] for r in cell})
    t1, t2 = dates[len(dates) // 3], dates[2 * len(dates) // 3]
    out["chronological_thirds_w<0.05"] = {
        "first": summ([r for r in cell if r["w"] < 0.05 - 1e-9 and r["d"] < t1]),
        "middle": summ([r for r in cell if r["w"] < 0.05 - 1e-9 and t1 <= r["d"] < t2]),
        "last": summ([r for r in cell if r["w"] < 0.05 - 1e-9 and r["d"] >= t2]),
        "cuts": [t1, t2],
    }
    per = {}
    for d in dates:
        s = [r for r in cell if r["d"] == d]
        per[d] = [len(s), round(100 * sum(r["y"] - r["a"] for r in s) / len(s), 1)]
    out["per_date_n_and_hit_minus_ask_pp"] = per
    out["dates_negative"] = "%d/%d" % (sum(1 for v in per.values() if v[1] < 0), len(per))
    # reference: every NBA cell at ask >= 0.90, width under 5c
    ref = {}
    for fam in ("player_points", "player_rebounds", "player_assists", "player_threes"):
        for sd in ("yes", "no"):
            s = [r for r in rows if r["sp"] == "nba" and r["fam"] == fam and r["sd"] == sd and r["a"] >= 0.90 and r["w"] < 0.05 - 1e-9]
            x = summ(s)
            ref[fam + "|" + sd] = {k: x.get(k) for k in ("n", "dates", "hit_pct", "ask_pct", "hit_minus_ask_pp", "se_date_pp", "hit_minus_mid_pp", "se_mid_date_pp")}
    out["nba_cells_090_w<0.05"] = ref
    # exploratory pooled cells (chosen after seeing the per-family table, so hypothesis only)
    tight = [r for r in rows if r["sp"] == "nba" and r["sd"] == "yes" and r["w"] < 0.05 - 1e-9]
    pa = [r for r in tight if r["fam"] in ("player_points", "player_assists")]
    out["pooled_yes_points_assists_w<0.05"] = {
        "ask 0.90-0.96": summ([r for r in pa if 0.90 <= r["a"] < 0.96]),
        "ask 0.96+": summ([r for r in pa if r["a"] >= 0.96]),
        "ask 0.80-0.90": summ([r for r in pa if 0.80 <= r["a"] < 0.90]),
    }
    out["pooled_yes_rebounds_threes_w<0.05"] = {
        "ask 0.90-0.96": summ([r for r in tight if r["fam"] in ("player_rebounds", "player_threes") and 0.90 <= r["a"] < 0.96]),
    }
    no = [r for r in rows if r["sp"] == "nba" and r["sd"] == "no" and r["w"] < 0.05 - 1e-9 and r["fam"] in ("player_points", "player_assists")]
    out["pooled_no_points_assists_w<0.05"] = {"ask 0.90-0.96": summ([r for r in no if 0.90 <= r["a"] < 0.96])}
    # width distribution across the whole panel at ask >= 0.90
    hi = [r for r in rows if r["a"] >= 0.90]
    out["panel_090_width_share"] = {"n": len(hi), "w>=0.05": sum(1 for r in hi if r["w"] >= 0.05 - 1e-9), "w>=0.08": sum(1 for r in hi if r["w"] >= 0.08 - 1e-9)}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()

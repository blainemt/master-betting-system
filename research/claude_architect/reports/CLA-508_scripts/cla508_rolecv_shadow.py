#!/usr/bin/env python3
"""CLA-508 shadow prototype: participation x usage x conversion features and tags.

Schema: cla508.rolecv.v1 (see ../cla-508_cross_sport_transfer_receiver_drops_contested_targets_and_ro.md, section 7).

STATUS: NOT EXECUTED. Python was refused in the Claude Architect runner on 2026-12-28.
The executed reference is the set of jq programs in README.md; golden values are listed there.
Run `python3 cla508_rolecv_shadow.py --selftest` before any use.

Research / shadow only. Reads saved JSONL extracts. Never opens a database, never writes
outside research/claude_architect/reports/CLA-508_scripts/shadow/, never places orders.
"""
import argparse
import json
import math
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
REPORTS = os.path.dirname(HERE)
SHADOW_DIR = os.path.join(HERE, "shadow")

LG_EFF = 1.13          # league points per true-shooting attempt
K_EFF = 150.0          # shrink weight, player conversion (TSA)
K_TM = 600.0           # shrink weight, teammate conversion (TSA)
NHL_SH = 0.10          # league shooting %
K_SH = 60.0            # shrink weight, player shooting (SOG)
K_TSH = 400.0          # shrink weight, teammate shooting (SOG)

# Frozen cuts from window A (Dec 3-13 NBA legs, Dec 3-12 NHL legs). Do not refit.
CUTS = {
    "nba_luck": (-0.193, 0.991),
    "nba_tmluck": (-0.006, 0.034),
    "nba_mcv": (0.132, 0.196),
    "nhl_tmluck": (-0.001, 0.019),
    "nhl_fluck": (-0.035, 0.108),
    "nhl_bsh": (0.192, 0.273),
}


def read_jsonl(path):
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def nba_player_games(box_rows):
    """Flatten ESPN box rows into player-game dicts with teammate totals."""
    out = []
    for g in box_rows:
        tsa_team = {t["a"]: t["fga"] + 0.44 * t["fta"] for t in g["t"]}
        pts_team = defaultdict(float)
        for p in g["p"]:
            if p["min"] > 0:
                pts_team[p["t"]] += p["pts"]
        for p in g["p"]:
            if p["min"] <= 0:
                continue
            tsa = p["fga"] + 0.44 * p["fta"]
            out.append({
                "ts": g["ts"], "g": g["g"], "t": p["t"], "n": p["n"], "min": p["min"],
                "pts": p["pts"], "ast": p["ast"], "tsa": tsa,
                "tmp": pts_team[p["t"]] - p["pts"], "tmt": tsa_team[p["t"]] - tsa,
            })
    return out


def nba_features(pg_rows, min_prior=11, window=8):
    by = defaultdict(list)
    for r in pg_rows:
        by[(r["t"], r["n"])].append(r)
    feats = {}
    for rows in by.values():
        rows.sort(key=lambda r: r["ts"])
        for i in range(min_prior, len(rows)):
            last, early = rows[i - window:i], rows[:i - window]
            t8 = sum(r["tsa"] for r in last)
            if t8 <= 0:
                continue
            p8 = sum(r["pts"] for r in last)
            eff_s = (sum(r["pts"] for r in early) + LG_EFF * K_EFF) / (sum(r["tsa"] for r in early) + K_EFF)
            mins = [r["min"] for r in last]
            m8 = sum(mins) / window
            msd = math.sqrt(sum((m - m8) ** 2 for m in mins) / (window - 1))
            tm8 = sum(r["tmp"] for r in last) / sum(r["tmt"] for r in last)
            tm_s = (sum(r["tmp"] for r in early) + LG_EFF * K_TM) / (sum(r["tmt"] for r in early) + K_TM)
            cur = rows[i]
            feats[(cur["g"], cur["n"])] = {
                "m8": m8, "mcv": msd / m8, "tsa8": t8 / window, "eff8": p8 / t8, "effS": eff_s,
                "luck": (p8 - t8 * eff_s) / window, "ast8": sum(r["ast"] for r in last) / window,
                "tm8": tm8, "tmS": tm_s, "tmluck": tm8 - tm_s,
            }
    return feats


def nhl_features(games, min_prior=13, window=10):
    rows = []
    for G in games:
        if (G["id"] // 10000) % 100 != 2:   # regular season only
            continue
        team = defaultdict(lambda: {"g": 0, "s": 0})
        for p in G["P"]:
            team[p["t"]]["g"] += p["g"]
            team[p["t"]]["s"] += p["s"]
        for p in G["P"]:
            rows.append({
                "d": G["d"], "id": G["id"], "p": p["p"], "s": p["s"], "m": p["m"], "b": p["b"],
                "g": p["g"], "a": p["a"], "tg": team[p["t"]]["g"] - p["g"], "tsog": team[p["t"]]["s"] - p["s"],
            })
    by = defaultdict(list)
    for r in rows:
        by[r["p"]].append(r)
    feats = {}
    for lst in by.values():
        lst.sort(key=lambda r: r["d"])
        for i in range(min_prior, len(lst)):
            last, early = lst[i - window:i], lst[:i - window]
            s10 = sum(r["s"] for r in last)
            att = s10 + sum(r["m"] for r in last) + sum(r["b"] for r in last)
            sh_s = (sum(r["g"] for r in early) + NHL_SH * K_SH) / (sum(r["s"] for r in early) + K_SH)
            ts10 = sum(r["tsog"] for r in last)
            tsh_s = (sum(r["tg"] for r in early) + NHL_SH * K_TSH) / (sum(r["tsog"] for r in early) + K_TSH)
            tsh10 = sum(r["tg"] for r in last) / ts10 if ts10 > 0 else None
            feats[(lst[i]["id"], lst[i]["p"])] = {
                "s10": s10 / window, "fluck": (sum(r["g"] for r in last) - s10 * sh_s) / window,
                "bsh": (sum(r["b"] for r in last) / att) if att > 0 else None,
                "tsh10": tsh10, "tshS": tsh_s, "tmluck": (tsh10 - tsh_s) if tsh10 is not None else None,
            }
    return feats


def nba_tags(leg, f):
    tags = []
    if leg["sd"] == "yes" and leg["cp"] >= 0.90 and f["tmluck"] >= CUTS["nba_tmluck"][1]:
        tags.append("TMHEAT_YES90")
    if f["mcv"] >= CUTS["nba_mcv"][1]:
        tags.append("ROLE_VOLATILE")
    if f["luck"] >= CUTS["nba_luck"][1]:
        tags.append("HOT_CONVERSION")
    return tags


def nhl_tags(f):
    tags = []
    if f.get("fluck") is not None and f["fluck"] >= CUTS["nhl_fluck"][1]:
        tags.append("HOT_CONVERSION")
    if f.get("tmluck") is not None and f["tmluck"] >= CUTS["nhl_tmluck"][1]:
        tags.append("HOT_TEAMMATES")
    if f.get("bsh") is not None and f["bsh"] >= CUTS["nhl_bsh"][1]:
        tags.append("CONTESTED_HIGH")
    return tags


def miss_label(asof, actual, market):
    """Post-settlement label. asof: m8 / tsa_per_min / tmS; actual: min, tsa, tm_eff."""
    if actual["min"] < 0.8 * asof["m8"]:
        return "VOLUME"
    if actual["min"] > 0 and actual["tsa"] / actual["min"] < 0.8 * asof["tsa8"] / asof["m8"]:
        return "ROLE"
    if market == "assists" and actual.get("tm_eff") is not None and actual["tm_eff"] < 0.85 * asof["tmS"]:
        return "CONVERSION_BY_OTHERS"
    return "CONVERSION"


def build_nba_shadow(box_path, legs_path):
    feats = nba_features(nba_player_games(read_jsonl(box_path)))
    for leg in read_jsonl(legs_path):
        if "tk" not in leg or not leg.get("nm"):
            continue
        f = feats.get((leg["g"], leg["nm"]))
        if f is None:
            continue
        yield {
            "schema": "cla508.rolecv.v1", "sport": "NBA", "ticker": leg["tk"], "side": leg["sd"],
            "player": leg["nm"], "team": leg.get("t"), "price_cp": leg["cp"],
            "participation": {"m8": f["m8"], "mcv": f["mcv"]},
            "usage": {"tsa_per_min": f["tsa8"] / f["m8"] if f["m8"] else None},
            "conversion": {"eff8": f["eff8"], "effS": f["effS"], "luck": f["luck"]},
            "conversion_by_others": {"tm8": f["tm8"], "tmS": f["tmS"], "tmluck": f["tmluck"]},
            "contest": {"bsh": None, "pd_share": None},
            "tags": nba_tags(leg, f), "miss_label": None,
            "notes": "shadow only; price is the leg probability",
        }


def selftest():
    box = [{"g": "1", "ts": "2026-11-01T00:00Z", "t": [{"a": "A", "fga": 80, "fta": 20}, {"a": "B", "fga": 80, "fta": 20}],
            "p": [{"t": "A", "n": "X", "min": 30, "pts": 20, "ast": 5, "fga": 15, "fta": 5},
                  {"t": "A", "n": "Y", "min": 30, "pts": 80, "ast": 2, "fga": 65, "fta": 15}]}]
    pg = nba_player_games(box)
    x = [r for r in pg if r["n"] == "X"][0]
    assert abs(x["tsa"] - 17.2) < 1e-9, x
    assert x["tmp"] == 80 and abs(x["tmt"] - (88.8 - 17.2)) < 1e-9, x
    # 12 identical games -> luck 0 when conversion equals the shrunk prior
    rows = []
    for k in range(12):
        rows.append({"ts": "2026-11-%02dT00:00Z" % (k + 1), "g": str(k), "t": "A", "n": "Z", "min": 30,
                     "pts": 1.13 * 20, "ast": 4, "tsa": 20.0, "tmp": 1.13 * 60, "tmt": 60.0})
    f = nba_features(rows)
    v = f[("11", "Z")]
    assert abs(v["luck"]) < 1e-9 and abs(v["tmluck"]) < 1e-9 and v["mcv"] == 0, v
    leg = {"sd": "yes", "cp": 0.93}
    assert nba_tags(leg, dict(v, tmluck=0.05)) == ["TMHEAT_YES90"]
    assert miss_label({"m8": 30, "tsa8": 20, "tmS": 1.13}, {"min": 20, "tsa": 15}, "points") == "VOLUME"
    assert miss_label({"m8": 30, "tsa8": 20, "tmS": 1.13}, {"min": 30, "tsa": 10}, "points") == "ROLE"
    assert miss_label({"m8": 30, "tsa8": 20, "tmS": 1.13}, {"min": 30, "tsa": 20, "tm_eff": 0.9}, "assists") == "CONVERSION_BY_OTHERS"
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--box", default=os.path.join(REPORTS, "CLA-501_scripts", "nba_box501.jsonl"))
    ap.add_argument("--legs", default=os.path.join(REPORTS, "CLA-504_scripts", "nba_legs_rank504.jsonl"))
    ap.add_argument("--out", default=os.path.join(SHADOW_DIR, "nba_rolecv_shadow.jsonl"))
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return 0
    out = os.path.abspath(a.out)
    if not out.startswith(os.path.abspath(SHADOW_DIR) + os.sep):
        sys.exit("refusing to write outside the shadow directory")
    os.makedirs(SHADOW_DIR, exist_ok=True)
    n = 0
    with open(out, "w") as fh:
        for row in build_nba_shadow(a.box, a.legs):
            fh.write(json.dumps(row) + "\n")
            n += 1
    print("wrote", n, "rows to", out)   # golden: 9,567 rows for the Dec 3-25 panel
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""CLA-776 a4b: game-clustered SEs and split-half stability for the a4 copy-level cells.
Reads a4_copies.jsonl. Gap is y - ask at that copy (copy level) or y - first ask (unique level).
Output: a4b_out.json"""
import json, math, collections, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import common as C

cs = [json.loads(x) for x in open(f"{C.R}/CLA-776_scripts/a4_copies.jsonl")]
cs = [c for c in cs if c["a"] is not None and not c["hand"]]
for c in cs:
    p = c["l"].split("-")
    c["game"] = p[1] if len(p) > 1 else "?"


def clustered(rows, pkey, unique=False):
    if unique:
        u = {}
        for r in sorted(rows, key=lambda r: r["t"]):
            u.setdefault((r["d"], r["l"]), r)
        rows = list(u.values())
    rows = [r for r in rows if r.get(pkey) is not None]
    n = len(rows)
    if n == 0:
        return {"n": 0}
    g = sum(r["y"] - r[pkey] for r in rows) / n
    by = collections.defaultdict(float)
    for r in rows:
        by[r["game"]] += (r["y"] - r[pkey]) - g
    se = math.sqrt(sum(v * v for v in by.values())) / n
    return {"n": n, "games": len(by), "gap_pp": round(100 * g, 2), "se_pp": round(100 * se, 2), "z": round(g / se, 2) if se else None}


cells = {
    "rank1": lambda c: c["r"] == 1,
    "rank2_3": lambda c: 2 <= c["r"] <= 3,
    "rank4plus": lambda c: c["r"] >= 4,
    "LEG_SLATE_3": lambda c: "LEG_SLATE_3" in c["cap732"],
    "LEG_WAVE_2": lambda c: "LEG_WAVE_2" in c["cap732"],
    "PLAYER_NO_2_only": lambda c: c["cap732"] == ["PLAYER_NO_2"],
    "CHASE_RISE_2C": lambda c: "CHASE_RISE_2C" in c["recert"],
    "LATE_OR_LIVE": lambda c: "LATE_OR_LIVE" in c["recert"],
    "NEW_TEAM_NEWS": lambda c: "NEW_TEAM_NEWS" in c["recert"],
    "reuse_pass_recert": lambda c: c["r"] >= 2 and not c["recert"],
    "proposed_block_L3_or_recert": lambda c: ("LEG_SLATE_3" in c["cap732"]) or ("CHASE_RISE_2C" in c["recert"]) or ("LATE_OR_LIVE" in c["recert"]),
    "proposed_keep": lambda c: not (("LEG_SLATE_3" in c["cap732"]) or ("CHASE_RISE_2C" in c["recert"]) or ("LATE_OR_LIVE" in c["recert"])),
}
out = {}
for name, f in cells.items():
    rs = [c for c in cs if f(c)]
    for c in rs:
        c["af"] = c["a_first"]
    out[name] = {"copy_level_vs_ask_now": clustered(rs, "a"),
                 "unique_vs_first_ask": clustered(rs, "af", unique=True),
                 "halves_copy": {h: clustered([c for c in rs if (c["d"] <= "2026-12-16") == (h == "Dec1-16")], "a")
                                 for h in ("Dec1-16", "Dec17-26")},
                 "by_type_copy": {lt: clustered([c for c in rs if c["lt"] == lt], "a") for lt in ("pn", "pyS", "pyP", "ly", "ln")},
                 "tickets": len({c["tk"] for c in rs})}
# price paid: for re-used copies, ask now minus first ask (cents), mean
re = [c for c in cs if c["r"] >= 2 and c["a_first"] is not None]
out["reuse_price_drift_c"] = {"n": len(re), "mean_ask_minus_first_c": round(100 * sum(c["a"] - c["a_first"] for c in re) / len(re), 2),
                              "share_rise_2c": round(sum(1 for c in re if c["a"] - c["a_first"] >= 0.02) / len(re), 3),
                              "share_fall_2c": round(sum(1 for c in re if c["a"] - c["a_first"] <= -0.02) / len(re), 3)}
fall = [c for c in re if c["a"] - c["a_first"] <= -0.02]
out["reuse_after_fall_2c"] = {"copy": clustered(fall, "a"), "unique_first": clustered([c | {"af": c["a_first"]} for c in fall], "af", unique=True)}
json.dump(out, open(f"{C.R}/CLA-776_scripts/a4b_out.json", "w"), indent=1)
for k, v in out.items():
    print(k, json.dumps(v)[:900])

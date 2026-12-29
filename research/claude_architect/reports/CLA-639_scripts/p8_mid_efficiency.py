"""CLA-639 p8: combo multiplier efficiency measured at the mid, by placement timing and quote width.

EV per $1 at the mid (gross of fee) = fill_multiple x prod(anchor), anchor = mid if bid >= 0.30 else ask
(CLA-470 empty-book rule). Also prod(ask) / prod(anchor) = the spread the posted multiple hides.
Placement-time fields only from data/real_bets/2026-12-2[678]_*.json (via rfq_input_age_d26_28.jsonl and
p6_out.json); no settlement field read. Also lists side/series mix so standing-rule compliance is visible.
"""
import json, math, statistics, collections

OUT = "/workspace/master-betting/research/claude_architect/reports/CLA-639_scripts/"
L = [json.loads(l) for l in open(OUT + "rfq_input_age_d26_28.jsonl")]
T = {t["tag"]: t for t in json.load(open(OUT + "p6_out.json"))["tickets"] if t.get("tag")}
g = collections.defaultdict(list)
for r in L:
    g[r["tag"]].append(r)
rows = []
for tag, legs in g.items():
    t = T.get(tag)
    if not t or not t.get("fill_mult") or any(r["ask"] is None for r in legs):
        continue
    la = sum(math.log(r["ask"]) for r in legs)
    lm = 0.0
    for r in legs:
        bid = r["bid"] if r["bid"] is not None else 0.0
        anchor = (r["ask"] + bid) / 2 if bid >= 0.30 else r["ask"]
        lm += math.log(anchor)
    wide = sum(1 for r in legs if r["spread"] is not None and r["spread"] >= 0.045) / len(legs)
    no_player = sum(1 for r in legs if r["side"] == "no" and len(r["t"].split("-")) >= 4)
    rows.append({"tag": tag, "day": t["file"][:10], "n": len(legs), "posted": t["posted"], "fill": t["fill_mult"],
                 "min_to_start": t["min_to_first_start"], "wide5c_share": round(wide, 2),
                 "spread_hidden": round(math.exp(lm - la), 3),
                 "fill_over_posted": round(t["fill_mult"] / t["posted"], 3) if t.get("posted") else None,
                 "ev_per_dollar_mid": round(t["fill_mult"] * math.exp(lm), 3),
                 "ev_per_dollar_ask": round(t["fill_mult"] * math.exp(la), 3),
                 "player_no_legs": no_player, "stake": t["stake"]})
rows.sort(key=lambda r: (r["day"], r["tag"]))
with open(OUT + "mid_eff_d26_28.jsonl", "w") as f:
    for r in rows:
        f.write(json.dumps(r) + "\n")
out = {"n": len(rows)}
for day in ("2026-12-26", "2026-12-27", "2026-12-28"):
    s = [r for r in rows if r["day"] == day]
    if s:
        out[day] = {"n": len(s), "ev_mid_median": statistics.median([r["ev_per_dollar_mid"] for r in s]),
                    "ev_mid_stake_weighted": round(sum(r["ev_per_dollar_mid"] * r["stake"] for r in s) / sum(r["stake"] for r in s), 3),
                    "wide_median": statistics.median([r["wide5c_share"] for r in s])}
for lo, hi, nm in ((0, 300, "posted<=300x"), (300, 3000, "300-3000x"), (3000, 1e9, "3000x+")):
    s = [r for r in rows if r["posted"] and lo < r["posted"] <= hi]
    if s:
        out[nm] = {"n": len(s), "ev_mid_median": statistics.median([r["ev_per_dollar_mid"] for r in s]),
                   "fill_over_posted_median": statistics.median([r["fill_over_posted"] for r in s]),
                   "spread_hidden_median": statistics.median([r["spread_hidden"] for r in s])}
out["rows"] = rows
json.dump(out, open(OUT + "p8_out.json", "w"), indent=1)
print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))
for r in rows:
    if r["day"] != "2026-12-26":
        print(r)

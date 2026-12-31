"""Summarise the v3 shadow rows written from the Dec 29 23:53 PT prewarm pool (prices only, no results)."""
import json, collections, os
HERE = os.path.dirname(os.path.abspath(__file__))
R = [json.loads(l) for l in open(os.path.join(HERE, "shadow_v3_pool_20261229T2353.jsonl"))]
out = {"rows": len(R),
       "v3_tiers": collections.Counter(r["tier"] for r in R),
       "v2_tiers": collections.Counter(r["v2_tier"] for r in R),
       "changed": collections.Counter(f'{r["v2_tier"]}->{r["tier"]}' for r in R if r["v2_tier"] != r["tier"]),
       "flags": collections.Counter(f for r in R for f in r["flags"]),
       "info": collections.Counter(f for r in R for f in r["info"]),
       "pass_by_group": collections.Counter(f'{r["sport"]}|{r["class_group"]}|{r["tier"]}' for r in R
                                            if r["tier"] in ("A", "B", "F", "S")),
       "nhl_cap_or_F_change": [(r["ticker"], r["side"], r["mid"], r["est"], r["v2_tier"], r["tier"], r["flags"])
                               for r in R if "NHL_DOG6_CAP" in r["info"] or (r["v2_tier"] == "F" and r["tier"] != "F")],
       "pass_games": len({r["game_key"] for r in R if r["tier"] in ("A", "B", "F")}),
       "pass_legs_A_B_F": sum(r["tier"] in ("A", "B", "F") for r in R)}
json.dump(out, open(os.path.join(HERE, "shadow_v3_summary.json"), "w"), indent=1)
print(json.dumps(out, indent=1))

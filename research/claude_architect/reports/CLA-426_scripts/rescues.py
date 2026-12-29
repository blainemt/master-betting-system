"""List the tickets each rule would have rescued, and the single-miss case files after the 8-game gate."""
import json, collections

S = "/workspace/master-betting/research/claude_architect/reports/CLA-426_scripts"
pm = {r["ticker"] + "|" + r["side"]: r for r in map(json.loads, open(f"{S}/pm426_placed_nba_points_legs_through_20261226.jsonl"))}
legs = [json.loads(l) for l in open(f"{S}/legs426.jsonl")]
tk = collections.defaultdict(list)
for r in legs:
    tk[r["tk"]].append(r)
rules = {
    "R4_yes_low_usage": lambda p: p["side"] == "yes" and p["usage_twin_l20"] is not None and p["opp_band"] != "NA" and p["usage_twin_l20"] < 0.20,
    "R6_yes_zero_ft_prone": lambda p: p["side"] == "yes" and p["opp_band"] != "NA" and (p["zero_ft_share_l20"] or 0) >= 0.25,
}
for name, pred in rules.items():
    print("==", name)
    for t, L in tk.items():
        miss = [r for r in L if r["y"] == 0]
        if not miss:
            continue
        keys = [r["m"] + "|" + r["s"] for r in miss]
        if all(k in pm and pred(pm[k]) for k in keys):
            print(t, L[0]["ld"], round(L[0]["stake"], 2), len(L), [(pm[k]["player_name"], pm[k]["series"], pm[k]["rung"], pm[k]["ask"], pm[k]["usage_twin_l20"], pm[k]["zero_ft_share_l20"], pm[k]["failure_cause"]) for k in keys])
print("== single-miss points/PRA tickets")
for t, L in tk.items():
    miss = [r for r in L if r["y"] == 0]
    if len(miss) == 1 and (miss[0]["m"] + "|" + miss[0]["s"]) in pm:
        p = pm[miss[0]["m"] + "|" + miss[0]["s"]]
        print(t, L[0]["ld"], round(L[0]["stake"], 2), len(L), p["player_name"], p["series"], p["side"], p["rung"], p["ask"], p["opp_band"], p["opp_ft_allow_idx"], p["ft_share_l20"], p["usage_twin_l20"], p["failure_cause"], p["components"])

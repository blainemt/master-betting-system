import importlib.util, json, sys
D = "/workspace/master-betting/research/claude_architect/reports/CLA-690_scripts/"
spec = importlib.util.spec_from_file_location("v2", D + "cla690_xgate_v2.py")
m = importlib.util.module_from_spec(spec); sys.modules["v2"] = m; spec.loader.exec_module(m)
with open("/workspace/master-betting/research/claude_architect/reports/CLA-661_scripts/posts661.jsonl") as f:
    txt = [json.loads(l).get("txt") for l in f]
hits = [t[:90] for t in txt if t and m.GLN_RE.search(t)]
print("v2 GLN hits", len(hits), hits)
B = json.load(open(D + "replay690_out.json")); X = json.load(open(D + "extra690_out.json")); L = json.load(open(D + "lead690_out.json"))
rows = []
def add(cid, family, cell, verdict):
    rows.append({"study": "CLA-690", "cell": cid, "family": family, "n": cell.get("n"), "games": cell.get("games"),
                 "res_pp": cell.get("res_pp"), "se_pp": cell.get("se_pp"), "t": cell.get("t"), "verdict": verdict})
for cls in ("nba90_all", "nba90_yes_floor", "nba96_yes_floor", "nba90_no_ceiling", "nba85_90"):
    for L_ in ("L0", "L8", "L15"):
        add("%s_%s_held" % (cls, L_), "x_news_hold_proxy", B["B_gate_by_lag"][cls][L_]["held"], "null")
    for w in ("wide_L0_W60_q", "wide_L15_W60_q"):
        add("%s_%s_held" % (cls, w), "x_news_hold_proxy_wide", B["B_gate_by_lag"][cls][w]["held"], "null")
add("held85_pooled_L0", "x_news_hold_proxy", X["held85_cell"], "null")
for W, c in B["C_full_sample_W"].items():
    add("wf_window_W%s_full" % W, "x_news_hold_window", c, "never selected walk-forward")
add("S690-1_tm_out_60_360_90", "teammate_out_age", L["all"], "shadow lead; WF Brier -0.0002 at k=200, worse at k=0")
for k in ("side_yes", "side_no", "H1", "H2"):
    add("S690-1_" + k, "teammate_out_age", L[k], "descriptive split")
LB = json.load(open(D + "lead690b_out.json")); LC = json.load(open(D + "lead690c_out.json"))
for k, c in LB.items():
    add("S690-split_" + k, "teammate_out_age_side_band", c, "post-hoc split")
add("S690-2_yes_tm_out_180_360_85p", "teammate_out_age_side_band", LC["S690_2_all"], "shadow lead; post-hoc; t -2.88 fails Holm over this ledger")
for b, c in X["placed_by_bucket_90"].items():
    add("placed90_" + b, "placed_leg_news_age", c, "descriptive")
with open(D + "multiple_testing_ledger.jsonl", "w") as f:
    for r in rows:
        f.write(json.dumps(r) + "\n")
print("ledger rows", len(rows))

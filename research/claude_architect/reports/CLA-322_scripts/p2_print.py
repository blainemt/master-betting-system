"""CLA-322 p2: compact print of analysis.json tables."""
import json, sys
R = "/workspace/master-betting/research/claude_architect/reports/CLA-322_scripts/"
d = json.load(open(R + "analysis.json"))
which = sys.argv[1] if len(sys.argv) > 1 else "all"
def row(k, v):
    if v is None:
        return
    s = v.get("season_n_gap")
    print("  %-22s n=%-5s g=%-5s hit=%-7s p=%-7s gap=%-6s z=%-6s br=%-7s %s" % (k, v["n"], v.get("games"), v["hit"], v["p"], v["gap_pp"], v["z"], v["brier"], s if s else ""))
if which in ("all", "a1"):
    for cls, cells in d["A1_cells"].items():
        print(cls)
        for k, v in cells.items():
            row(k, v)
    print("POOLED YES90")
    for k, v in d["A1_pooled_yes90"].items():
        row(k, v)
if which in ("all", "a3"):
    print("PAIRS")
    for k, v in d["A3_pairs"].items():
        print("  %-28s %s" % (k, v))
    print("  same player rec x recy", d["A3_same_player_rec_x_recy"])
    print("  team blocks", d["A3_team_block_clean"])
if which in ("all", "a2"):
    a2 = d["A2_role_table"]
    for k, v in a2.items():
        if k == "rung_table":
            continue
        print(k, json.dumps(v))
    for rg, t in a2["rung_table"].items():
        print(rg)
        for k, v in t.items():
            print("   %-22s %s" % (k, json.dumps(v)))
if which in ("all", "a4"):
    print("RIGHT TAIL")
    for k, v in d["A4_right_tail"].items():
        print("  %-22s %s" % (k, json.dumps(v)))
if which in ("all", "a5"):
    print("REAL", d["A5_join"])
    for k, v in d["A5_real"].items():
        print(k)
        for kk, vv in v.items():
            print("   %-9s %s" % (kk, json.dumps(vv)))

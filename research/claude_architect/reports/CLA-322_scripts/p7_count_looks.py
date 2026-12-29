"""CLA-322 p7: count cell-level looks and list |z| >= 2 cells (for the multiple-testing ledger)."""
import json
S = "/workspace/master-betting/research/claude_architect/reports/CLA-322_scripts/"
d = json.load(open(S + "analysis.json"))
n_a1 = 0
big = []
for cls, cells in d["A1_cells"].items():
    for k, v in cells.items():
        n_a1 += 1
        if v["z"] is not None and abs(v["z"]) >= 2:
            big.append((cls, k, v["n"], v["hit"], v["p"], v["z"]))
n_pool = len(d["A1_pooled_yes90"])
for k, v in d["A1_pooled_yes90"].items():
    if v["z"] is not None and abs(v["z"]) >= 2:
        big.append(("POOLED_YES90", k, v["n"], v["hit"], v["p"], v["z"]))
n_pairs = len(d["A3_pairs"]) + 1 + len(d["A3_team_block_clean"])
n_a5 = 0
big5 = []
for base, cells in d["A5_real"].items():
    for k, v in cells.items():
        if v is None:
            continue
        n_a5 += 1
        if v.get("z") is not None and abs(v["z"]) >= 2:
            big5.append((base, k, v["n"], v["hit"], v.get("ask_mean"), v["z"]))
p5 = json.load(open(S + "p5_out.json"))
n_p5 = sum(1 for k, v in p5.items() if isinstance(v, dict) and ("n" in v or "include" in v))
print("A1 cells", n_a1, "pooled", n_pool, "pairs", n_pairs, "A5 cells", n_a5, "p5 rows", n_p5, "A2 comparisons", 10, "p3 bands", 4)
print("total", n_a1 + n_pool + n_pairs + n_a5 + n_p5 + 10 + 4)
print("A1 |z|>=2:")
for b in big:
    print("  ", b)
print("A5 |z|>=2:")
for b in big5:
    print("  ", b)

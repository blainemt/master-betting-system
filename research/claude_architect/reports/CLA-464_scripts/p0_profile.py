"""CLA-464 P0: profile inputs (read-only; prior extracts only)."""
import json, re, collections as C
R = "/workspace/master-betting/research/claude_architect/reports/"

cg = [json.loads(l) for l in open(R + "CLA-300_scripts/combo_grades.jsonl")]
print("combo rows", len(cg))
print("tr", C.Counter(r["tr"] for r in cg))
print("ga month", C.Counter((r["ga"] or "None")[:7] for r in cg))
print("leg o", C.Counter(l["o"] for r in cg for l in r["legs"]))
print("leg sp", C.Counter(l["sp"] for r in cg for l in r["legs"]))
print("void combos", sum(1 for r in cg if r["nv"] > 0),
      C.Counter(r["nm"] for r in cg if r["nv"] > 0).most_common(8))
print("void no miss", [(r["tk"], r["n"], r["nh"], r["nm"], r["nv"], r["tr"], r["stake"], r["pnl"])
                       for r in cg if r["nv"] > 0 and r["nm"] == 0])
print("leg keys", sorted(cg[0]["legs"][0].keys()))
print("stake/pnl present", sum(1 for r in cg if r["stake"] is not None), sum(1 for r in cg if r["pnl"] is not None))

v4 = [json.loads(l) for l in open(R + "CLA-300_scripts/shadow_placed_ticket_legs_v4.jsonl")]
tks = set(r["ticket"] for r in v4)
print("v4 tickets", len(tks))


def tid(tk):
    m = re.search(r"(S2026[A-Z0-9]+)", tk)
    return m.group(1) if m else None


cgt = {}
for r in cg:
    cgt.setdefault(tid(r["tk"]), []).append(r)
print("cg ids", len(cgt), "dups", sum(1 for v in cgt.values() if len(v) > 1), "overlap", len(tks & set(cgt)))
st = [json.loads(l) for l in open(R + "CLA-300_scripts/shadow_tickets_placed_v2.jsonl")]
print("ticket keys", sorted(st[0].keys()))
print("ticket slates", C.Counter(r["slate"][:7] for r in st), len(st))
print("audit_check", C.Counter(r["audit_check"] for r in st))

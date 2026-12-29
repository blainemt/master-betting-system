"""CLA-464 P0c: settlement + leg_grades field profile, slates before 2026-12-27 only."""
import json, collections as C
P = "/workspace/master-betting/data/real_kalshi_combos.jsonl"
SEAL = "2026-12-27"
st, lg = [], []
for line in open(P):
    try:
        r = json.loads(line)
    except Exception:
        continue
    if r.get("event") == "settlement":
        st.append(r)
    elif r.get("row_type") == "leg_grades":
        lg.append(r)
st = [r for r in st if (r.get("slate_date") or "0") < SEAL]
print("settlements pre-seal", len(st))
print("slate months", C.Counter((r.get("slate_date") or "None")[:7] for r in st))
for k in ["prebet_audit_verdict", "preflight_status", "won", "result", "realized_result", "cashed_out_before_settlement"]:
    print(k, C.Counter(str(r.get(k))[:40] for r in st).most_common(10))
print("placement_audit_flags", C.Counter(str(f)[:60] for r in st for f in (r.get("placement_audit_flags") or [])).most_common(20))
print("receipt path set", sum(1 for r in st if r.get("prebet_receipt_path")))
print("preflight example", [str(r.get("preflight"))[:300] for r in st if r.get("preflight")][:2])
# leg grade legs
lk = C.Counter()
for r in lg:
    for l in r.get("legs") or []:
        lk.update(l.keys())
print("leg_grades legs keys", lk.most_common(60))
ex = [l for r in lg for l in (r.get("legs") or []) if l.get("outcome") == "void"][:2]
print(json.dumps(ex)[:1500])

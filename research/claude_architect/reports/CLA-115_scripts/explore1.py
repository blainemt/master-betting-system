"""CLA-115 exploration 1: production receipt log + receipt structure + fill ledger rows (read-only)."""
import json, glob, sys
from collections import Counter

ROOT = "/workspace/master-betting/"
base = ROOT + "research/preflight/receipts"
rows = [json.loads(l) for l in open(base + "/PREBET_RECEIPTS.jsonl") if l.strip()]
print(len(rows), Counter(r["verdict"] for r in rows), Counter(r["ticket_id"] for r in rows))
for r in rows:
    print(r["seq"], r["audited_at_pt"][11:19], r["ticket_id"], r["snapshot_created"], r["n_blocks"],
          r["n_flags"], r["n_unverified"], r["content_sha256"][:16])
f = sorted(glob.glob(base + "/2026-12-26/*.json"))[0]
rec = json.load(open(f))
print(f)
print(sorted(rec.keys()))
for k, v in rec.items():
    if isinstance(v, (list, dict)) and k not in ("standing",):
        print(k, type(v).__name__, len(v), json.dumps(v, default=str)[:260])
    else:
        print(k, json.dumps(v, default=str)[:300])
ts = rec["ticket_snapshot"]
print("ticket_snapshot keys", sorted(ts.keys()))
for k, v in ts.items():
    if k != "legs":
        print("  ts.", k, json.dumps(v, default=str)[:200])
print("n legs", len(ts.get("legs", [])))
print(json.dumps(ts["legs"][0], default=str)[:1800])
print("pillars", {k: (v.get("status"), len(v.get("checks", []))) for k, v in rec["pillars"].items()})
print("blocks", Counter(b["check"] for b in rec["blocks"]))
print("flags", Counter(b["check"] for b in rec["flags"]))
print("unverified", Counter(b["check"] for b in rec["unverified"]))
print(json.dumps(rec["blocks"][0], default=str)[:600])

# fill ledger: last rows
print("=== combos ledger ===")
ev = Counter()
last = []
with open(ROOT + "data/real_kalshi_combos.jsonl") as fh:
    for i, line in enumerate(fh):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            ev["_bad"] += 1
            continue
        ev[d.get("event")] += 1
        if d.get("event") == "combo_fill":
            last.append((i, d))
print(ev)
print("combo_fill rows", len(last))
i, d = last[-1]
print("last fill row line", i, sorted(d.keys()))
for k, v in d.items():
    if k != "legs":
        print("  ", k, json.dumps(v, default=str)[:220])
print("legs", len(d.get("legs") or []))
if d.get("legs"):
    print(json.dumps(d["legs"][0], default=str)[:1500])
# fills with a prebet receipt path
wr = [(i, d) for i, d in last if d.get("prebet_receipt_path")]
print("fills with prebet_receipt_path", len(wr))
for i, d in wr[-30:]:
    print(i, d.get("ts_pt"), d.get("ticket_id"), d.get("requested_stake"), d.get("stake"), d.get("n_legs"),
          d.get("prot_legs"), d.get("prebet_audit_verdict"), str(d.get("prebet_receipt_path"))[-60:], d.get("placed"), d.get("live"))
print(Counter(str(d.get("slate_date") or d.get("date"))[:10] for i, d in last).most_common(40))
print(Counter(str(d.get("placer")) for i, d in last).most_common(20))

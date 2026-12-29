import json, glob, os
from collections import Counter

# Check rfq_attempts inside 2026-12-26_D26W2_80_100X.json
p = "/workspace/master-betting/data/real_bets/2026-12-26_D26W2_80_100X.json"
d = json.load(open(p))
print("=== 2026-12-26_D26W2_80_100X.json rfq_attempts ===")
ra = d.get("rfq_attempts") or []
print("len=", len(ra))
if ra:
    a0 = ra[0]
    print("attempt[0] keys:", sorted(a0.keys()))
    qs = a0.get("quotes") or []
    print("  quotes len=", len(qs))
    if qs:
        print("  quote[0]:", json.dumps(qs[0], default=str)[:300])

# Check all_quotes in DEC09A
rc = [json.loads(l) for l in open("/workspace/master-betting/data/real_kalshi_combos.jsonl") if l.strip()]
for r in rc:
    if r.get("tag") in ("DEC09A", "DEC10B") and r.get("all_quotes"):
        print(f"=== {r.get('tag')} all_quotes (n={len(r['all_quotes'])}) ===")
        print("  sample:", json.dumps(r["all_quotes"][0], default=str)[:250])
        break

# Check data/iteration/real_combo_forensics_*.json
for fp in sorted(glob.glob("/workspace/master-betting/data/iteration/real_combo_forensics_*.json")):
    fd = json.load(open(fp))
    print(f"forensics {os.path.basename(fp)}: keys={sorted(fd.keys())[:15] if isinstance(fd, dict) else type(fd)}")

# Check preflight / shadow_arena / results_grading for any quote logs
for pat in [
    "/workspace/master-betting/research/preflight/**/*",
    "/workspace/master-betting/research/shadow_arena/**/*",
    "/workspace/master-betting/data/logs/*quote*",
    "/workspace/master-betting/data/logs/*rfq*",
    "/workspace/master-betting/data/logs/*combo*",
    "/workspace/master-betting/data/ops/**/*",
]:
    hits = sorted(glob.glob(pat, recursive=True))
    qhits = [h for h in hits if any(w in os.path.basename(h).lower() for w in ("rfq", "quote", "combo", "receipt", "decline", "refus"))]
    if qhits:
        print(f"matches in {pat}: {len(qhits)} -> {qhits[:10]}")

# Check if any file in data/real_kalshi_combos.jsonl has D25W4_45_PROT / D25W4_50_PROT (just check presence & date)
for tag_pat in ("D25W4_45_PROT", "D25W4_50_PROT"):
    matches = [(r.get("tag"), r.get("event"), r.get("ticker"), r.get("chosen_quote") is not None) for r in rc if tag_pat in str(r.get("tag",""))]
    print(f"tag {tag_pat}: {matches[:5]}")

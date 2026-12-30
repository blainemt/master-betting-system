import json,glob,collections,sys
for day in ("2026-12-27","2026-12-28","2026-12-29"):
    fs=sorted(glob.glob(f"research/preflight/receipts/{day}/*.json"))
    v=collections.Counter(); bl=collections.Counter(); un=collections.Counter(); unp=collections.Counter()
    for f in fs:
        try: d=json.load(open(f))
        except Exception: continue
        v[d.get("verdict")]+=1
        for b in d.get("blocks") or []: bl[(b.get("pillar"),b.get("check"))]+=1
        for u in d.get("unverified") or []: un[(u.get("pillar"),u.get("check"))]+=1
    print(day,len(fs),dict(v))
    print("  BLOCK checks",bl.most_common(8))
    print("  UNVERIFIED checks",un.most_common(8))

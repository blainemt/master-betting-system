#!/usr/bin/env python3
"""Schema probe: print the first row (truncated) and row count of each JSONL path given."""
import json, sys, collections
for p in sys.argv[1:]:
    n = 0
    first = None
    keys = collections.Counter()
    with open(p) as f:
        for l in f:
            l = l.strip()
            if not l:
                continue
            try:
                r = json.loads(l)
            except Exception:
                continue
            n += 1
            if first is None:
                first = r
            if isinstance(r, dict):
                for k in ("src", "label", "lab", "chg", "kind", "sport"):
                    if k in r:
                        keys[(k, str(r[k]))] += 1
    print("==", p, n)
    print(json.dumps(first)[:1400])
    if keys:
        print(dict(list(keys.most_common(24))))

#!/usr/bin/env python3
"""Print selected top-level keys of a CLA-492 result JSON compactly. Usage: show.py file key [key...]"""
import json, sys
d = json.load(open(sys.argv[1]))
for k in sys.argv[2:]:
    v = d.get(k)
    print("==", k)
    if isinstance(v, dict):
        for kk, vv in v.items():
            print(" ", kk, json.dumps(vv, separators=(",", ":")))
    else:
        print(" ", json.dumps(v))

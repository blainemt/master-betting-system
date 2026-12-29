#!/usr/bin/env python3
"""Print selected blocks of res_backtest.json. Usage: show_results.py <res_backtest.json> [key ...]"""
import json
import sys

r = json.load(open(sys.argv[1]))
keys = sys.argv[2:] or list(r)
for k in keys:
    node = r
    for part in k.split("."):
        node = node[part]
    print("==", k)
    print(json.dumps(node))

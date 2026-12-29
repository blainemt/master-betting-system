#!/usr/bin/env python3
"""Compact printer for the res_*.json files. Usage: show.py <file> [section ...]"""
import json, sys


def short(x):
    if isinstance(x, dict) and "n" in x and ("hit" in x or "p11" in x or "diff" in x or "phi" in x):
        return " ".join(f"{k}={v}" for k, v in x.items())
    return None


def walk(o, pre=""):
    s = short(o)
    if s is not None:
        print(f"{pre}: {s}")
    elif isinstance(o, dict):
        for k, v in o.items():
            walk(v, f"{pre}/{k}" if pre else k)
    else:
        print(f"{pre}: {json.dumps(o)}")


o = json.load(open(sys.argv[1]))
keys = sys.argv[2:] or list(o.keys())
for k in keys:
    node = o
    for part in k.split("/"):
        node = node[part]
    walk(node, k)

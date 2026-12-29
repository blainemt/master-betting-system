"""CLA-464 P0d: Dec 26 pre-bet receipts (pre-bet snapshots only; Dec 27 folder not opened)."""
import json, glob, collections as C
D = "/workspace/master-betting/research/preflight/receipts/2026-12-26/"
files = sorted(glob.glob(D + "*.json"))
print("files", len(files))
r0 = json.load(open(files[0]))
print("top keys", sorted(r0.keys()))
def walk(o, pre="", out=None, depth=0):
    if out is None:
        out = []
    if depth > 3:
        return out
    if isinstance(o, dict):
        for k, v in o.items():
            out.append(pre + k + ":" + type(v).__name__)
            walk(v, pre + k + ".", out, depth + 1)
    elif isinstance(o, list) and o:
        walk(o[0], pre + "[].", out, depth + 1)
    return out
print("\n".join(walk(r0)[:120]))

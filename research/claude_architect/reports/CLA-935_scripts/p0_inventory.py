"""CLA-935 pass 0: which sibling extracts still carry velocity / spin fields.

Read-only. Looks only inside research/claude_architect/reports/CLA-*_scripts and
two named research folders. Never opens a database.
"""
import glob
import json
import os

R = "/workspace/master-betting/research/claude_architect/reports"
PAT = ("vel", "d3", "spin", "d_l3", "mph")


def first_keys(p):
    if p.endswith(".jsonl"):
        with open(p) as fh:
            line = fh.readline()
        row = json.loads(line)
        return list(row.keys()) if isinstance(row, dict) else []
    if p.endswith(".parquet"):
        import pyarrow.parquet as pq
        return list(pq.ParquetFile(p).schema.names)
    return []


def main():
    dirs = sorted(glob.glob(R + "/CLA-*_scripts"))
    dirs += ["/workspace/master-betting/research/mlb_specialist",
             "/workspace/master-betting/research/freebuff_runs/fbq529_work",
             "/workspace/master-betting/research/freebuff_runs/fbq530_work",
             "/workspace/master-betting/research/freebuff_runs/fbq833_work"]
    for d in dirs:
        for root, _, files in os.walk(d):
            for f in files:
                p = os.path.join(root, f)
                if not f.endswith((".jsonl", ".parquet")):
                    continue
                sz = os.path.getsize(p)
                if sz < 100000:
                    continue
                try:
                    keys = first_keys(p)
                except Exception:
                    continue
                hits = [k for k in keys if any(s in k.lower() for s in PAT)]
                if hits:
                    print(p.replace("/workspace/master-betting/", ""), sz, hits[:16])


if __name__ == "__main__":
    main()

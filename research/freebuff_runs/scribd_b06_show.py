#!/usr/bin/env python3
"""Print full cleaned bodies of selected batch_06 chunk indices: show.py 12 18 21"""
import re, sys, textwrap, os
ROOT = "/workspace/master-betting"
text = open(os.path.join(ROOT, "research/discovery/scribd_docs/corpus/freebuff_batches/batch_06.md"), encoding="utf-8").read()
parts = re.split(r"\n## \[", text)
chunks = []
for p in parts[1:]:
    m = re.match(r"([^\]]+)\]\s*(.*)\nurl:\s*(\S+)\s*\|\s*bucket:\s*([^|]+)\|\s*score:\s*([\d.]+)\s*\|\s*formula_density:\s*([\d.]+)\s*\|\s*master_overlap:\s*([\d.]+)\n(.*)", p, re.S)
    if not m:
        chunks.append(("?", "?", "?", ""))
        continue
    cid, title, url, bucket, score, fd, ov, body = m.groups()
    chunks.append((cid.strip(), title.strip(), url.strip(), re.sub(r"\s+", " ", body.strip())))
for a in sys.argv[1:]:
    i = int(a)
    cid, title, url, body = chunks[i]
    print(f"\n\n########## [{i}] {cid} | {title}\nURL: {url}\n")
    for line in textwrap.wrap(body, 400):
        print(line)

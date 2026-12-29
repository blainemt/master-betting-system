#!/usr/bin/env python3
"""Build a wrapped condensed digest of all 139 batch_07 chunks for reading."""
import re, textwrap, os

ROOT = "/workspace/master-betting"
PATH = os.path.join(ROOT, "research/discovery/scribd_docs/corpus/freebuff_batches/batch_07.md")
text = open(PATH, encoding="utf-8").read()
parts = re.split(r"\n## \[", text)
chunks = []
for p in parts[1:]:
    m = re.match(r"([^\]]+)\]\s*(.*)\nurl:\s*(\S+)\s*\|\s*bucket:\s*([^|]+)\|\s*score:\s*([\d.]+)\s*\|\s*formula_density:\s*([\d.]+)\s*\|\s*master_overlap:\s*([\d.]+)\n(.*)", p, re.S)
    if not m:
        chunks.append({"id": "PARSEFAIL", "title": "", "url": "", "bucket": "", "score": 0, "fd": 0, "ov": 0, "body": p})
        continue
    cid, title, url, bucket, score, fd, ov, body = m.groups()
    chunks.append({"id": cid.strip(), "title": title.strip(), "url": url.strip(), "bucket": bucket.strip(),
                   "score": float(score), "fd": float(fd), "ov": float(ov), "body": body.strip()})

out = []
out.append("# batch_07 condensed digest (first ~560 cleaned chars per chunk)\n")
for i, c in enumerate(chunks):
    body = re.sub(r"\s+", " ", c["body"])
    snippet = body[:560]
    later = ""
    for m in re.finditer(r"[^.]{0,120}(?:=|∼|<=|>=|\\frac|\\sum|log|exp\(|probability|Poisson|binomial|copula|Kelly|odds|implied)[^.]{0,160}\.", body[560:], re.I):
        later += m.group(0).strip() + " "
        if len(later) > 260:
            break
    out.append(f"## [{i}] {c['id']} | {c['title']} | {c['bucket']} | s={c['score']} fd={c['fd']} ov={c['ov']} len={len(c['body'])}\nURL: {c['url']}")
    for line in textwrap.wrap(snippet, 480):
        out.append(line)
    if later:
        out.append("LATER-SNIP: " + later[:300])
    out.append("")

path = os.path.join(ROOT, "research/freebuff_runs/scribd_b07_digest.txt")
open(path, "w", encoding="utf-8").write("\n".join(out))
print("lines:", len("\n".join(out).splitlines()), "bytes:", os.path.getsize(path))

#!/usr/bin/env python3
"""Fingerprint direct prior reports, without opening frozen cohorts or grade files."""
import hashlib, json, re, subprocess
from pathlib import Path
base=Path('research/codex_buckwild_2026-11-17')
tree=subprocess.check_output(['git','ls-tree','-r','--name-only','HEAD',str(base)],text=True).splitlines()
rx=re.compile(r'^research/codex_buckwild_2026-11-17/round_(\d+)/REPORT\.md$')
tracked={int(m.group(1)):s for s in tree if (m:=rx.match(s)) and int(m.group(1)) < 1028}
work={int(m.group(1)):str(p) for p in base.glob('round_*/REPORT.md') if (m:=rx.match(str(p))) and int(m.group(1)) < 1028}
missing_git=[tracked[n] for n in sorted(tracked.keys()-work.keys())]
p=subprocess.Popen(['git','cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
p.stdin.write(''.join('HEAD:'+x+'\n' for x in missing_git).encode());p.stdin.close()
blobs={}
for name in missing_git:
 header=p.stdout.readline().split(); size=int(header[-1]); blobs[name]=p.stdout.read(size); assert p.stdout.read(1)==b'\n'
assert p.wait()==0
h=hashlib.sha256(); nbytes=0
for n in sorted(tracked.keys()|work.keys()):
 path=work.get(n,tracked.get(n)); b=Path(path).read_bytes() if n in work else blobs[path]
 h.update(path.encode()+b'\0'+b+b'\0'); nbytes+=len(b)
print(json.dumps({'as_of_head':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'worktree_reports':len(work),'git_fallback_reports':len(missing_git),'total_reports':len(tracked.keys()|work.keys()),'missing_round_numbers':len(set(range(1,1028))-(tracked.keys()|work.keys())),'report_bytes':nbytes,'path_nul_content_nul_sha256':h.hexdigest(),'method':'Mechanical read only; not an individual scientific critique.'},indent=2))

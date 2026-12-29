#!/usr/bin/env python3
"""Atomic Strategy Lab experiment-number claim (Bugs BUG-020; Blindspots passes 94-98: Exp 225/226, 228, 232 collisions).

Usage:  python3 research/strategy_lab/claim_exp.py --owner "<run id>" --title "<short title>" [--count 2]
Prints the claimed number(s), one per line. Safe under concurrent runs:
  - holds an exclusive flock on research/strategy_lab/.exp_claims.lock while choosing,
  - next number = 1 + max(exp<N>* files, "Exp N" in EXPERIMENT_LOG.md, claims in exp_claims.jsonl),
  - creates research/strategy_lab/.exp_claims/<N> with O_EXCL (a second claimer of N fails and moves on),
  - appends {n, owner, title, claimed_at} to research/strategy_lab/exp_claims.jsonl (commit it with the experiment).
Read-only on everything else; never renumbers or edits existing experiments.
"""
import argparse, fcntl, json, os, re, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent


def used_numbers(d):
    used = set()
    for p in d.iterdir():
        m = re.match(r'exp(\d+)', p.name)
        if m: used.add(int(m.group(1)))
    log = d / 'EXPERIMENT_LOG.md'
    if log.exists(): used |= {int(x) for x in re.findall(r'\bExp\.? ?(\d+)', log.read_text(errors='replace'))}
    cj = d / 'exp_claims.jsonl'
    if cj.exists():
        for line in cj.read_text().splitlines():
            try: used.add(int(json.loads(line)['n']))
            except (ValueError, KeyError, TypeError): pass
    cd = d / '.exp_claims'
    if cd.exists(): used |= {int(p.name) for p in cd.iterdir() if p.name.isdigit()}
    return used


def claim(d, owner, title, count=1):
    d = Path(d); (d / '.exp_claims').mkdir(exist_ok=True)
    got = []
    with open(d / '.exp_claims.lock', 'a') as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        n = max(used_numbers(d) or {0}) + 1
        while len(got) < count:
            try:
                fd = os.open(d / '.exp_claims' / str(n), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                n += 1; continue
            rec = dict(n=n, owner=owner, title=title, claimed_at=datetime.now(ZoneInfo('America/Los_Angeles')).isoformat(timespec='seconds'))
            os.write(fd, (json.dumps(rec) + '\n').encode()); os.close(fd)
            with open(d / 'exp_claims.jsonl', 'a') as fh: fh.write(json.dumps(rec) + '\n')
            got.append(n); n += 1
    return got


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--owner', required=True); ap.add_argument('--title', default='')
    ap.add_argument('--count', type=int, default=1); ap.add_argument('--dir', default=str(HERE))
    a = ap.parse_args()
    for n in claim(a.dir, a.owner, a.title, a.count): print(n)
    sys.exit(0)

#!/usr/bin/env python3
"""Independent receipt checks and supplemental nonblocking OS lock probe."""
import fcntl
import json
import multiprocessing as mp
import os
from pathlib import Path

base = Path(__file__).resolve().parent
fixtures = base/'fixtures'
original = json.loads((base/'results.json').read_text())
checks = {}
for case in ('nonempty','empty','interrupted','uncooperative','duplicates'):
    trace = [json.loads(s)['event'] for s in (fixtures/case/'trace.jsonl').read_text().splitlines()]
    key = {'nonempty':'cooperative_nonempty','empty':'cooperative_empty','interrupted':'interrupted','uncooperative':'uncooperative','duplicates':'duplicate_roots'}[case]
    checks['trace_'+case] = trace == original['cases'][key]['events']
checks['empty_manifest'] = json.loads((fixtures/'empty/root1/game.json').read_text()) == {'response':'A','empty':True}
checks['rogue_manifest'] = json.loads((fixtures/'uncooperative/root1/game.json').read_text())['response'] == 'B'
checks['crash_marker'] = (fixtures/'interrupted/inflight.json').exists() and not (fixtures/'interrupted/root1/game.json').exists()
checks['distinct_duplicate_files'] = all((fixtures/'duplicates'/r/'game.json').exists() for r in ('root1','root2'))

probe = fixtures/'lock_probe'
probe.mkdir(exist_ok=False)
lockpath = probe/'lock'
ready, release = mp.Event(), mp.Event()
def holder():
    with lockpath.open('a+') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        ready.set()
        if not release.wait(10): raise RuntimeError('timeout')
p = mp.Process(target=holder)
p.start(); assert ready.wait(10)
blocked = False
with lockpath.open('a+') as f:
    try:
        fcntl.flock(f,fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        blocked = True
release.set(); p.join(10)
checks['nonblocking_probe_denied_while_child_holds_lock'] = blocked and p.exitcode == 0
with lockpath.open('a+') as f:
    fcntl.flock(f,fcntl.LOCK_EX | fcntl.LOCK_NB)
    checks['nonblocking_probe_acquired_after_release'] = True

result={'checks':checks,'passed':sum(checks.values()),'total':len(checks),'note':'Trace reconstruction shares fixture files; OS lock probe is a supplemental separate process test.'}
with (base/'verification.json').open('x') as f:
    json.dump(result,f,indent=2); f.write('\n')
print(json.dumps(result,indent=2))
if not all(checks.values()): raise SystemExit(1)

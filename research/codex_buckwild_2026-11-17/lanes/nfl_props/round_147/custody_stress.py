#!/usr/bin/env python3
"""Isolated synthetic process-lock tests. Never points at a real cohort."""
import fcntl
import json
import multiprocessing as mp
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent / 'fixtures'


def syncdir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_exclusive(path, payload):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as out:
        json.dump(payload, out)
        out.flush()
        os.fsync(out.fileno())
    syncdir(path.parent)


def log(case, event):
    fd = os.open(case / 'trace.jsonl', os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(fd, (json.dumps({'event': event}) + '\n').encode())
        os.fsync(fd)
    finally:
        os.close(fd)


def worker(case_s, name, ready, release, started, empty=False, crash=False):
    case = Path(case_s)
    started.set()
    with (case / 'shared.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        log(case, name + ':lock')
        manifests = [p for root in ('root1', 'root2') for p in (case / root).glob('game.json')]
        if len(manifests) > 1:
            log(case, name + ':duplicate_quarantine'); return
        if (case / 'inflight.json').exists():
            log(case, name + ':inflight_quarantine'); return
        if manifests:
            log(case, name + ':existing_no_listing'); return
        write_exclusive(case / 'inflight.json', {'writer': name})
        log(case, name + ':listing_completed')
        ready.set()
        if crash:
            log(case, name + ':simulated_crash')
            os._exit(23)
        if not release.wait(10):
            raise RuntimeError('fixture release timed out')
        write_exclusive(case / (name + '_receipt.json'), {'response': name, 'empty': empty})
        try:
            write_exclusive(case / 'root1' / 'game.json', {'response': name, 'empty': empty})
            log(case, name + ':manifest')
        except FileExistsError:
            log(case, name + ':manifest_conflict')
        # Deliberately retain the marker: deleting files is forbidden. In these
        # fixtures a complete manifest supersedes it only for the assertions.


def rogue(case_s, done):
    case = Path(case_s)
    log(case, 'B:listing_completed_unlocked')
    write_exclusive(case / 'root1' / 'game.json', {'response': 'B', 'empty': False})
    log(case, 'B:manifest_unlocked')
    done.set()


def setup(label):
    case = ROOT / label
    case.mkdir(parents=True, exist_ok=False)
    for name in ('root1', 'root2'):
        (case / name).mkdir()
    syncdir(case)
    return case


def events(case):
    return [json.loads(x)['event'] for x in (case / 'trace.jsonl').read_text().splitlines()]


def cooperative(label, empty=False):
    case = setup(label)
    ready, release, started_a, started_b = (mp.Event() for _ in range(4))
    a = mp.Process(target=worker, args=(str(case),'A',ready,release,started_a,empty))
    b = mp.Process(target=worker, args=(str(case),'B',mp.Event(),mp.Event(),started_b))
    a.start(); assert ready.wait(10)
    b.start(); assert started_b.wait(10)
    release.set(); a.join(10); b.join(10)
    assert not a.is_alive() and not b.is_alive() and a.exitcode == b.exitcode == 0
    ev = events(case)
    chosen = json.loads((case / 'root1/game.json').read_text())
    # The retained in-flight marker makes B quarantine; this is safe but can
    # reduce availability even after successful publication.
    ok = (chosen == {'response':'A','empty':empty} and 'B:listing_completed' not in ev and
          ev.index('A:manifest') < ev.index('B:lock') and 'B:inflight_quarantine' in ev)
    return {'pass':ok, 'chosen':chosen, 'events':ev, 'exitcodes':[a.exitcode,b.exitcode]}


def interrupted():
    case = setup('interrupted')
    ready, start = mp.Event(), mp.Event()
    a = mp.Process(target=worker, args=(str(case),'A',ready,mp.Event(),start,False,True))
    a.start(); assert ready.wait(10); a.join(10)
    b = mp.Process(target=worker, args=(str(case),'B',mp.Event(),mp.Event(),mp.Event()))
    b.start(); b.join(10)
    assert not a.is_alive() and not b.is_alive()
    ev = events(case)
    return {'pass':a.exitcode == 23 and b.exitcode == 0 and 'B:inflight_quarantine' in ev and 'B:listing_completed' not in ev and not list((case/'root1').glob('game.json')), 'events':ev, 'exitcodes':[a.exitcode,b.exitcode]}


def unlocked():
    case = setup('uncooperative')
    ready, release, start, done = (mp.Event() for _ in range(4))
    a = mp.Process(target=worker, args=(str(case),'A',ready,release,start))
    a.start(); assert ready.wait(10)
    b = mp.Process(target=rogue, args=(str(case),done))
    b.start(); assert done.wait(10); b.join(10); release.set(); a.join(10)
    assert not a.is_alive() and not b.is_alive() and a.exitcode == b.exitcode == 0
    ev = events(case); chosen = json.loads((case/'root1/game.json').read_text())['response']
    return {'pass':chosen == 'B' and ev.index('A:listing_completed') < ev.index('B:listing_completed_unlocked') and 'A:manifest_conflict' in ev, 'chosen':chosen, 'events':ev}


def duplicates():
    case = setup('duplicates')
    for root in ('root1','root2'):
        write_exclusive(case/root/'game.json', {'response':root})
    p = mp.Process(target=worker, args=(str(case),'A',mp.Event(),mp.Event(),mp.Event()))
    p.start(); p.join(10); assert not p.is_alive() and p.exitcode == 0
    ev = events(case)
    return {'pass':'A:duplicate_quarantine' in ev and 'A:listing_completed' not in ev, 'events':ev}


def main():
    results = {'cooperative_nonempty':cooperative('nonempty'), 'cooperative_empty':cooperative('empty',True), 'interrupted':interrupted(), 'uncooperative':unlocked(), 'duplicate_roots':duplicates()}
    result = {'cases':results, 'passed':sum(x['pass'] for x in results.values()), 'total':len(results), 'economic_tests':0}
    write_exclusive(ROOT.parent/'results.json',result)
    print(json.dumps(result,indent=2))
    if result['passed'] != result['total']:
        raise SystemExit(1)

if __name__ == '__main__':
    main()

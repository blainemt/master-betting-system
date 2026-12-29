#!/usr/bin/env python3
"""Deterministic synthetic exclusive-create race; no real cohorts or network."""
import json
import os
from pathlib import Path
from threading import Event, Lock, Thread

ROOT = Path(__file__).resolve().parent / 'synthetic_claims'
ROOT.mkdir(exist_ok=True)


def exclusive(path, name):
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        return False
    with os.fdopen(fd, 'w') as out:
        json.dump({'response': name}, out)
        out.flush()
        os.fsync(out.fileno())
    return True


def race(label, order):
    path = ROOT / (label + '.json')
    if path.exists():
        raise RuntimeError('fixture exists; preserve it and do not overwrite')
    first_done, second_done, allow_first, allow_second = (Event() for _ in range(4))
    status = {}
    def worker(name, completed, allowed):
        completed.set()  # This event represents completion of a synthetic listing.
        if not allowed.wait(5):
            raise RuntimeError('fixture timed out')
        status[name] = exclusive(path, name)
    a = Thread(target=worker, args=('A', first_done, allow_first))
    b = Thread(target=worker, args=('B', second_done, allow_second))
    a.start(); assert first_done.wait(5)
    b.start(); assert second_done.wait(5)  # A completed before B.
    if order == 'aligned':
        allow_first.set(); a.join(5); allow_second.set()
    else:
        allow_second.set(); b.join(5); allow_first.set()
    a.join(5); b.join(5)
    assert not a.is_alive() and not b.is_alive() and len(status) == 2
    chosen = json.loads(path.read_text())['response']
    return {'completion_order': ['A', 'B'], 'claim_order': ['A', 'B'] if order == 'aligned' else ['B', 'A'], 'chosen': chosen, 'successful_claims': sum(status.values()), 'first_completion_won': chosen == 'A'}


def lock_simulations():
    # An explicit scheduler tests sequences; it is not an OS-lock integration test.
    lock = Lock()
    actions = []
    with lock:
        actions += ['A acquires', 'A completes', 'A claims', 'A releases']
    with lock:
        actions += ['B acquires', 'B completes', 'B claim rejected', 'B releases']
    cooperative = {'actions': actions, 'chosen': 'A', 'first_completion': 'A'}
    # B ignores the lock. A completes first but has not claimed when B claims.
    with lock:
        noncooperative = {'actions': ['A acquires', 'A completes', 'B completes without lock', 'B claims without lock', 'A claim rejected'], 'chosen': 'B', 'first_completion': 'A'}
    return cooperative, noncooperative


def main():
    aligned = race('aligned', 'aligned')
    inverted = race('inverted', 'inverted')
    cooperative, noncooperative = lock_simulations()
    assert aligned['successful_claims'] == inverted['successful_claims'] == 1
    assert aligned['first_completion_won'] and not inverted['first_completion_won']
    assert cooperative['chosen'] == cooperative['first_completion']
    assert noncooperative['chosen'] != noncooperative['first_completion']
    result = {'fixture_comparisons': 4, 'aligned': aligned, 'inverted': inverted, 'cooperative_simulation': cooperative, 'noncooperative_simulation': noncooperative, 'checks_passed': 4, 'economic_tests': 0}
    target = Path(__file__).resolve().parent / 'results.json'
    with target.open('x') as out:
        json.dump(result, out, indent=2)
        out.write('\n')
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()

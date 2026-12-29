#!/usr/bin/env python3
"""Bounded dispatcher for original, already-preregistered public-GET observers.

No scheduler, account, order, RFQ or ticket. Run only at the original slots.
The worker limit applies to this dispatcher; external jobs are not controlled.
"""
import argparse
import datetime as dt
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANE = HERE.parent
UTC = dt.timezone.utc
SLOTS = {'nba138': dt.datetime(2026, 12, 2, 3, 0, tzinfo=UTC),
         'nba139_140': dt.datetime(2026, 12, 2, 3, 30, tzinfo=UTC),
         'nfl138': dt.datetime(2026, 12, 7, 0, 30, tzinfo=UTC)}
ROSTER_COMMIT = '9bd91ca84d0a0c0bebab229b83ad8e435fba20f9'
SOURCES = {'138/collector.py': '115d337a5', '138/discover.py': '432416354',
           '139/observe.py': 'db288d314', '140/observe.py': 'c387ecb22'}


def now():
    return dt.datetime.now(UTC)


def git_bytes(commit, rel):
    return subprocess.check_output(['git', 'show', commit + ':' + rel], cwd=HERE)


def source_path(key):
    number, name = key.split('/')
    return LANE / ('round_' + number) / name


def verify_sources():
    hashes = {}
    for key, commit in SOURCES.items():
        path = source_path(key)
        rel = 'research/codex_buckwild_2026-11-17/lanes/nba_cashout/round_' + key
        frozen = git_bytes(commit, rel)
        current = path.read_bytes()
        if current != frozen:
            raise ValueError('observer source differs from recorded commit: ' + key)
        hashes[key] = hashlib.sha256(current).hexdigest()
    rel = 'research/codex_buckwild_2026-11-17/lanes/nba_cashout/round_140/roster.json'
    frozen_roster = git_bytes('693fa9513', rel)
    if (LANE / 'round_140/roster.json').read_bytes() != frozen_roster:
        raise ValueError('R140 roster differs from frozen commit')
    return hashes, frozen_roster


def run_sequence(studies, slot, clock, invoke):
    """No time mutation or retry: invoke original observer even late to record miss."""
    if clock() < slot:
        raise ValueError('slot too early; no requests')
    results = []
    for study in studies:
        started = clock()
        try:
            ret = invoke(study)
            results.append({'study': study, 'started': started.isoformat(),
                            'expired_at_dispatch': started > slot + dt.timedelta(seconds=10),
                            'returncode': ret})
        except Exception as exc:
            results.append({'study': study, 'started': started.isoformat(),
                            'expired_at_dispatch': started > slot + dt.timedelta(seconds=10),
                            'error': type(exc).__name__})
    return results


def child(study):
    hashes, roster = verify_sources()
    del hashes
    dest = HERE / ('capture_' + study)
    dest.mkdir(exist_ok=True)
    if study == 'r140':
        roster_file = dest / 'roster.json'
        if roster_file.exists():
            if roster_file.read_bytes() != roster:
                raise ValueError('local roster copy differs')
        else:
            with roster_file.open('xb') as f:
                f.write(roster)
    number = '138' if study.startswith('r138') else study[1:]
    key = number + ('/collector.py' if number == '138' else '/observe.py')
    path = source_path(key)
    # The original R138 collector imports its adjacent read-only discovery module.
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location('frozen_observer', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.R = dest
    if number == '138':
        sport = 'NBA' if study == 'r138_nba' else 'NFL'
        sys.argv = [str(path), '--sport', sport, '--phase', 'slot', '--roster-commit', ROSTER_COMMIT]
    else:
        sys.argv = [str(path), 'slot']
    mod.main()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('mode', choices=[*SLOTS, 'child'])
    p.add_argument('study', nargs='?')
    a = p.parse_args()
    if a.mode == 'child':
        if a.study not in ('r138_nba', 'r138_nfl', 'r139', 'r140'):
            p.error('invalid study')
        child(a.study)
        return
    slot = SLOTS[a.mode]
    if now() < slot:
        raise SystemExit('slot too early; no requests or files')
    hashes, _ = verify_sources()
    studies = {'nba138': ['r138_nba'], 'nfl138': ['r138_nfl'],
               'nba139_140': ['r139', 'r140']}[a.mode]
    # Exclusive audit file prevents an accidental duplicate dispatcher for this slot.
    log = HERE / ('dispatch_' + a.mode + '.jsonl')
    with log.open('x') as f:
        def write(record):
            f.write(json.dumps(record, sort_keys=True) + '\n')
            f.flush()
        write({'event': 'started', 'time': now().isoformat(), 'slot': slot.isoformat(),
               'sources_sha256': hashes, 'studies': studies})
        def invoke(study):
            write({'event': 'invoking', 'study': study, 'time': now().isoformat()})
            result = subprocess.run([sys.executable, '-B', str(HERE / 'dispatch.py'), 'child', study],
                                    cwd=HERE, timeout=600, check=False)
            write({'event': 'finished', 'study': study, 'time': now().isoformat(),
                   'returncode': result.returncode})
            return result.returncode
        result = run_sequence(studies, slot, now, invoke)
        write({'event': 'complete', 'results': result, 'time': now().isoformat()})
    if any(x.get('returncode') != 0 for x in result):
        raise SystemExit(1)


if __name__ == '__main__':
    main()

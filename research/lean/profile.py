"""Read /proc only: python3 -m research.lean.profile --output NEW.json."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time


TARGETS = {'recorder': ('-m recorder.run',), 'app': ('app.py',),
    'props': ('props_round_1/run.py',), 'engine': ('-m research.engine.backtest',),
    'capture': ('capture_game_lines.py',), 'watchdog': ('tip_window_watchdog.py',)}


def meminfo():
    return {k: int(v.split()[0]) for k,v in
            (line.split(':',1) for line in Path('/proc/meminfo').read_text().splitlines())}


def snapshot():
    rows = []
    for path in Path('/proc').iterdir():
        if not path.name.isdigit():
            continue
        try:
            argv = path.joinpath('cmdline').read_bytes().split(b'\0')
            if b'python' not in argv[0].split(b'/')[-1]:
                continue
            command = b' '.join(argv).decode()
            # Match Python argv, never Codex prompt text or shell command bodies.
            label = next((name for name, terms in TARGETS.items() if any(t in command for t in terms)), None)
            if label is None:
                continue
            status = dict(line.split(':',1) for line in path.joinpath('status').read_text().splitlines() if ':' in line)
            row = dict(target=label, pid=int(path.name), ppid=int(status['PPid']), command=command.strip(),
                       rss_kib=int(status['VmRSS'].split()[0]), peak_rss_kib=int(status['VmHWM'].split()[0]))
            try:
                rollup = dict(line.split(':',1) for line in path.joinpath('smaps_rollup').read_text().splitlines() if ':' in line)
                for name in ('Pss','Private_Dirty','Anonymous','Swap'):
                    row[name.lower()+'_kib'] = int(rollup[name].split()[0])
            except (OSError, KeyError):
                pass
            rows.append(row)
        except (OSError, ValueError, IndexError):
            pass
    return dict(utc=datetime.now(timezone.utc).isoformat(), meminfo_kib=meminfo(),
                processes=sorted(rows,key=lambda r:-r['rss_kib']))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--samples', type=int, default=3)
    p.add_argument('--interval', type=float, default=1)
    args = p.parse_args()
    if args.samples < 1 or not 0 <= args.interval <= 60:
        p.error('positive samples and interval between 0 and 60 required')
    result = []
    for i in range(args.samples):
        if i:
            time.sleep(args.interval)
        result.append(snapshot())
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    for row in result[-1]['processes']:
        print(row['target'], row['pid'], f"RSS {row['rss_kib']/1024:.1f} MiB", f"peak {row['peak_rss_kib']/1024:.1f} MiB")


if __name__ == '__main__':
    main()

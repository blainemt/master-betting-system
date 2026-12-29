"""Extract only verified pre-cutoff NBA/NHL boxes from the cold archive."""
import hashlib
import json
import shutil
import subprocess
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXPECTED = ('021a2fa6342fee5dbfce4d4201ef5ec1adc8e77eae9bcd3008f8b0ce5d305de7',
            '9ee478dcf10fadfef78f3fd7e4ce096f1a47c26579b2c79c5ca617778b358377')


def main():
    parts = [HERE / 'archive.part000', HERE / 'archive.part001']
    for path, expected in zip(parts, EXPECTED):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != expected:
            raise ValueError(f'archive hash mismatch: {path.name}')
    eligible = set()
    scoreboard = ROOT / 'data/raw/nba_v2/scoreboard'
    for path in scoreboard.glob('*.json'):
        if path.stem >= '2026-10-01':
            continue
        for event in json.loads(path.read_text()).get('events', []):
            eligible.add(str(event['id']))
    joined = HERE / 'archive_train.tar.zst'
    with joined.open('wb') as dest:
        for part in parts:
            with part.open('rb') as source:
                shutil.copyfileobj(source, dest)
    proc = subprocess.Popen(['zstd', '-d', '-c', str(joined)], stdout=subprocess.PIPE)
    count = {'nba': 0, 'nhl': 0}
    with tarfile.open(fileobj=proc.stdout, mode='r|') as archive:
        for member in archive:
            path = Path(member.name)
            if not member.isfile() or path.suffix != '.json':
                continue
            folder = path.parent.name
            gid = path.stem
            if folder == 'nba_box' and gid in eligible:
                sport = 'nba'
            elif folder == 'nhl_box' and gid[:4] in ('2023', '2024', '2025'):
                sport = 'nhl'
            else:
                continue
            if not gid.isdigit():
                continue
            data = archive.extractfile(member)
            if data is None:
                continue
            out = HERE / 'archive_train' / folder / path.name
            out.parent.mkdir(parents=True, exist_ok=True)
            with out.open('wb') as target:
                shutil.copyfileobj(data, target)
            count[sport] += 1
    if proc.wait() != 0:
        raise RuntimeError('zstd decompression failed')
    print(json.dumps(count, sort_keys=True))
    joined.unlink()


if __name__ == '__main__':
    main()

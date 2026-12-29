"""Collect explicitly labeled ESPN Core closing lines, never synthesize juice.

One GET per game. All books are archived, one book chosen by fixed priority
(DraftKings, ESPN BET, Caesars; numeric ID fallback), never by the result.
Raw batches are immutable, resumable, SHA256 verified, and gzip compressed.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import time

import pandas as pd
import requests

from storage import DATA, ROOT, now, save_json

BASE = 'https://sports.core.api.espn.com/v2/sports/basketball/leagues/mens-college-basketball/events/'
GUARDIAN_ODDS = ROOT / 'data/_guardian_backfill/2026-11-30/cbb_odds'


def prior_closing_receipts(season):
    """Reuse earlier season snapshots and the guardian backfill; key is game_id.

    Immutable prior batches are never rewritten. Their parsed receipts are
    copied into a new snapshot when the current-season ID list grows.
    """
    found = {}
    root = DATA / 'closing_raw' / str(season)
    if root.exists():
        for path in sorted(root.rglob('*.jsonl.gz')):
            meta = path.with_name(path.name.replace('.jsonl.gz', '.receipt.json'))
            if not meta.exists():
                continue
            raw = gzip.decompress(path.read_bytes())
            if hashlib.sha256(raw).hexdigest() != json.loads(meta.read_text())['sha256']:
                raise ValueError(f'Closing receipt checksum mismatch: {path}')
            for line in raw.splitlines():
                row = json.loads(line)
                found[int(row['game_id'])] = row
    if season == 2027 and GUARDIAN_ODDS.exists():
        for path in sorted(GUARDIAN_ODDS.glob('*.json')):
            if not path.name[0].isdigit():
                continue
            game_id = int(path.stem)
            if game_id in found:
                continue
            data = json.loads(path.read_text())
            found[game_id] = dict(
                game_id=game_id,
                url=f'{BASE}{game_id}/competitions/{game_id}/odds?limit=100',
                fetched_at=now(),
                status=200,
                data=data,
                reused_from=str(path.relative_to(ROOT)),
            )
    return found


def get_game(game_id):
    url = f'{BASE}{game_id}/competitions/{game_id}/odds?limit=100'
    for attempt in range(3):
        try:
            r = requests.get(url, timeout=40)
            if r.status_code == 404:
                return dict(game_id=game_id, url=url, fetched_at=now(), status=404, data={})
            r.raise_for_status()
            data = r.json()
            return dict(game_id=game_id, url=url, fetched_at=now(), status=200, data=data)
        except (requests.RequestException, ValueError) as e:
            if attempt == 2:
                return dict(game_id=game_id, url=url, fetched_at=now(), status=0, error=str(e), data={})
            time.sleep(1 + attempt)


def number(value):
    try:
        return float(str(value).replace('+', '').lstrip('ouOU'))
    except (TypeError, ValueError):
        return None


def field(node):
    return number(node.get('american', node.get('alternateDisplayValue', node.get('value'))))


def normalize(receipt, season):
    data = receipt['data']
    rows = []
    for item in data.get('items', []):
        home = item.get('homeTeamOdds', {}).get('close', {})
        away = item.get('awayTeamOdds', {}).get('close', {})
        total = item.get('close', {})
        if not (home or away or total):
            continue
        row = dict(game_id=receipt['game_id'], season=season,
                   provider_id=str(item.get('provider', {}).get('id', '')),
                   book=item.get('provider', {}).get('name'), phase='explicit_close',
                   home_spread=field(home.get('pointSpread', {})),
                   away_spread=field(away.get('pointSpread', {})),
                   home_spread_odds=field(home.get('spread', {})),
                   away_spread_odds=field(away.get('spread', {})),
                   home_ml=field(home.get('moneyLine', {})),
                   away_ml=field(away.get('moneyLine', {})),
                   total=field(total.get('total', {})),
                   over_odds=field(total.get('over', {})),
                   under_odds=field(total.get('under', {})),
                   fetched_at=receipt['fetched_at'], source_url=receipt['url'])
        # Reject mismatched spread thresholds. Missing prices remain NULL.
        if row['home_spread'] is not None and row['away_spread'] is not None:
            if abs(row['home_spread'] + row['away_spread']) > 1e-6:
                row['home_spread'] = row['away_spread'] = None
        for key in ('home_ml', 'away_ml', 'home_spread_odds', 'away_spread_odds', 'over_odds', 'under_odds'):
            if row[key] is not None and abs(row[key]) < 100:
                row[key] = None
        rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seasons', nargs='+', type=int, default=[2024, 2025, 2026, 2027])
    parser.add_argument('--workers', type=int, default=8)
    args = parser.parse_args()
    all_rows, coverage = [], []
    for season in args.seasons:
        if season == 2027 and (DATA/'games.parquet').exists():
            schedule = pd.read_parquet(DATA/'games.parquet')
            schedule = schedule[(schedule.season == season) & schedule.final]
        else:
            schedule = pd.read_parquet(DATA / f'schedule_{season}.parquet')
            schedule = schedule[schedule.status_type_name.str.startswith('STATUS_FINAL') & schedule.status_type_completed]
        ids = sorted(set(schedule.game_id.astype(int)))
        directory = DATA / 'closing_raw' / str(season)
        if season == 2027:
            # As the current season grows, preserve each earlier batch membership.
            directory = directory / hashlib.sha256(json.dumps(ids).encode()).hexdigest()[:16]
        directory.mkdir(parents=True, exist_ok=True)
        prior = prior_closing_receipts(season)
        n_ok = n_missing = n_error = n_reused = n_fetched = 0
        for start in range(0, len(ids), 100):
            chunk_ids = ids[start:start + 100]
            path = directory / f'{start:05d}.jsonl.gz'
            meta = directory / f'{start:05d}.receipt.json'
            if path.exists() and meta.exists():
                raw = gzip.decompress(path.read_bytes())
                if hashlib.sha256(raw).hexdigest() != json.loads(meta.read_text())['sha256']:
                    raise ValueError('Closing receipt checksum mismatch')
                chunk = [json.loads(line) for line in raw.splitlines()]
                if [c['game_id'] for c in chunk] != chunk_ids:
                    raise ValueError('Changed source schedule: use a new raw snapshot directory')
            else:
                reused, missing = [], []
                for game_id in chunk_ids:
                    if game_id in prior:
                        reused.append(prior[game_id])
                    else:
                        missing.append(game_id)
                fetched = []
                if missing:
                    with ThreadPoolExecutor(max_workers=args.workers) as pool:
                        fetched = list(pool.map(get_game, missing))
                by_id = {int(row['game_id']): row for row in reused + fetched}
                chunk = [by_id[game_id] for game_id in chunk_ids]
                raw = ('\n'.join(json.dumps(c, separators=(',', ':')) for c in chunk) + '\n').encode()
                path.write_bytes(gzip.compress(raw, mtime=0))
                save_json(meta, dict(sha256=hashlib.sha256(raw).hexdigest(), games=chunk_ids,
                                     captured_at=now(), reused=len(reused), fetched=len(fetched)))
                n_reused += len(reused)
                n_fetched += len(fetched)
            for c in chunk:
                normalized = normalize(c, season)
                all_rows.extend(normalized)
                n_ok += bool(normalized)
                n_error += c['status'] == 0
                n_missing += not normalized and c['status'] != 0
            print(season, min(start + 100, len(ids)), '/', len(ids), 'with_close', n_ok, 'errors', n_error, 'reused', n_reused, 'fetched', n_fetched, flush=True)
        coverage.append(dict(season=season, final_games=len(ids), with_explicit_close=n_ok, missing=n_missing, errors=n_error, reused=n_reused, fetched=n_fetched))
    frame = pd.DataFrame(all_rows)
    # A subset --seasons run must not erase other seasons already on disk.
    requested = set(args.seasons)
    if (DATA / 'closing_all_books.parquet').exists():
        prior_all = pd.read_parquet(DATA / 'closing_all_books.parquet')
        keep = prior_all[~prior_all.season.isin(requested)]
        if len(keep) and len(frame):
            frame = pd.concat([keep, frame], ignore_index=True)
        elif len(keep) and not len(frame):
            frame = keep
    if (DATA / 'closing_coverage.json').exists():
        prior_cov = json.loads((DATA / 'closing_coverage.json').read_text())
        coverage = [row for row in prior_cov if row.get('season') not in requested] + coverage
        coverage = sorted(coverage, key=lambda row: row.get('season', 0))
    frame.to_parquet(DATA / 'closing_all_books.parquet', index=False)
    priorities = {'100': 0, '58': 1, '59': 2, '45': 3, '52': 4}
    frame['priority'] = frame.provider_id.map(lambda x: priorities.get(x, 1000 + int(x or 999)))
    # Require paired prices/lines per market at evaluation time; no cherry-picking books.
    chosen = frame.sort_values(['game_id', 'priority']).drop_duplicates('game_id')
    chosen.to_parquet(DATA / 'closing_lines.parquet', index=False)
    save_json(DATA / 'closing_coverage.json', coverage)
    print(json.dumps(coverage), flush=True)


if __name__ == '__main__':
    main()

"""Metadata-only audit; no target outcomes, player statuses or quote values."""
import csv
import hashlib
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    files = ['research/quirky_edges/raw/pbp/cdnnba_2022.csv',
             'research/quirky_edges/raw/pbp/cdnnba_2025.csv',
             'research/quirky_edges/raw/pbp/shotdetail_2025.csv']
    headers = {}
    for name in files:
        with (ROOT / name).open(newline='') as f:
            headers[name] = next(csv.reader(f))
    db = sqlite3.connect((ROOT / 'data/lineups.db').as_uri() + '?mode=ro', uri=True)
    db.execute('PRAGMA query_only=ON')
    tables = {name: sql for name, sql in db.execute("select name, sql from sqlite_master where type='table'")}
    db.close()
    watch = ROOT / 'research/codex_buckwild_2026-11-17/round_48'
    complete = json.loads((watch / 'complete.json').read_text())
    receipts_path = watch / 'receipts.jsonl'
    records = [json.loads(line) for line in receipts_path.read_text().splitlines() if line.strip()]
    retained = []
    for record in records:
        if 'retained_file' in record:
            file = watch / record['retained_file']
            retained.append({'file': record['retained_file'], 'exists': file.is_file(),
                             'digest_matches_receipt': file.is_file() and sha(file) == record.get('sha256')})
    manifest_path = ROOT / 'research/forecast_custody/2026-11-27_nba_nhl_r384.manifest.json'
    manifest = json.loads(manifest_path.read_text())
    result = {'pbp_headers_only': headers, 'lineups_table_definitions': tables,
              'round_48': {'scope': 'one prespecified Charlotte at Atlanta game',
                           'scheduled_cycles_reported': complete['scheduled_cycles'],
                           'nonempty_receipts': len(records),
                           'receipt_digest_matches_completion': sha(receipts_path) == complete['receipt_sha256'],
                           'retained_sources': retained},
              'forecast_manifest': {'path': str(manifest_path.relative_to(ROOT)),
                                    'sha256': sha(manifest_path),
                                    'limitations': manifest['limitations']},
              'limitations': ['Headers do not establish completeness or event correctness.',
                              'Hashes establish internal consistency only, not source or clock authenticity.',
                              'No player status, outcome, native price or matching cohort was evaluated.']}
    (HERE / 'source_audit.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'receipts': len(records),
                      'receipt_digest_matches': result['round_48']['receipt_digest_matches_completion'],
                      'retained_sources': len(retained),
                      'retained_digests_match': all(x['digest_matches_receipt'] for x in retained)}, sort_keys=True))


if __name__ == '__main__': main()

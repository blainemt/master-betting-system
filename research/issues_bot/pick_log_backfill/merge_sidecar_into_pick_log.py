"""Merge data/pick_log_results_backfill_20261208plus.jsonl into master.db pick_log.

DRY-RUN BY DEFAULT: opens master.db read-only and reports what would change.
--apply writes to master.db and is ONLY for after the :8787 app is back / Blaine has approved
touching master.db. It takes a SQLite online backup of master.db first, then applies the same
guarded statement the production grader uses:
    UPDATE pick_log SET result=?, actual=?, graded_at=? WHERE id=? AND result IS NULL
so rows the app has already graded are never overwritten.
Void rows (result="void", void_reason injured|scratch|dnp) are carried by the same statement; pick_log has no
void_reason column, so void_reason / exclude_from_hit_rate stay in the sidecar only.

  python3 research/issues_bot/pick_log_backfill/merge_sidecar_into_pick_log.py            # dry run
  python3 research/issues_bot/pick_log_backfill/merge_sidecar_into_pick_log.py --apply    # writes (needs approval)
"""
import argparse, json, sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MASTER = ROOT / 'data' / 'master.db'
SIDECAR = ROOT / 'data' / 'pick_log_results_backfill_20261208plus.jsonl'
SQL = 'UPDATE pick_log SET result=?,actual=?,graded_at=? WHERE id=? AND result IS NULL'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--sidecar', type=Path, default=SIDECAR)
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    rows = [json.loads(l) for l in a.sidecar.read_text().splitlines() if l.strip()]
    ids = [r['pick_log_id'] for r in rows]
    with sqlite3.connect(MASTER.resolve().as_uri() + '?mode=ro', uri=True) as c:
        c.execute('PRAGMA query_only=ON')
        cur = {}
        for i in range(0, len(ids), 500):
            chunk = ids[i:i + 500]
            for pid, res in c.execute(f"SELECT id, result FROM pick_log WHERE id IN ({','.join('?' * len(chunk))})", chunk):
                cur[pid] = res
    todo = [r for r in rows if cur.get(r['pick_log_id'], 'missing') is None]
    already = [r for r in rows if cur.get(r['pick_log_id']) is not None]
    missing = [r for r in rows if r['pick_log_id'] not in cur]
    from collections import Counter
    by_result = Counter(r['result'] for r in todo)
    voids = Counter(r.get('void_reason') for r in todo if r['result'] == 'void')
    settlements = Counter(r.get('settlement', 'original') for r in todo)
    print(json.dumps(dict(sidecar_rows=len(rows), would_update=len(todo), already_graded_in_master=len(already),
                          missing_in_master=len(missing), would_update_by_result=dict(by_result),
                          would_update_voids_by_reason=dict(voids), would_update_by_settlement=dict(settlements),
                          apply=a.apply), indent=1))
    if not a.apply:
        return
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup = ROOT / 'data' / 'backups_pre_x2' / f'master_pre_pick_log_sidecar_merge_{stamp}.db'
    backup.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(MASTER.resolve().as_uri() + '?mode=ro', uri=True) as src, sqlite3.connect(backup) as dst:
        src.backup(dst, pages=4096)
    print('backup:', backup)
    with sqlite3.connect(MASTER, timeout=60) as w:
        n = 0
        for r in todo:
            n += w.execute(SQL, (r['result'], r['actual'], r['graded_at'], r['pick_log_id'])).rowcount
        w.commit()
    print('updated rows:', n)


if __name__ == '__main__':
    main()

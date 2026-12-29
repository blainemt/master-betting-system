"""Audit/backfill a frozen pending cohort from verified, cached ESPN finals.

Default is read-only. --apply backs up master.db using SQLite's online backup,
then calls models.iterate.grade_pick_rows. Never imports wagers or settles tickets.
Fetch public summaries separately into data/raw/grading/espn_{league}_{event}.json.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def inspect(a, rows, events, cache):
    from models.grade_evidence import explicit_dnp, matched_rows
    proposals, audit, sources = [], [], {}
    for row in rows:
        eid = row['event_id']; event = events.get(eid)
        reason, result, actual = 'missing_final_box', None, None
        path = cache / f"espn_{row['league']}_{eid}.json"
        if not event or not event['completed']:
            reason = 'not_final'
        elif path.exists():
            raw = path.read_bytes(); box = json.loads(raw)
            comp = box.get('header', {}).get('competitions', [{}])[0]
            competitors = {r['homeAway']: r for r in comp.get('competitors', [])}
            valid = (str(comp.get('id')) == eid and comp.get('status', {}).get('type', {}).get('completed') is True
                     and set(competitors) == {'home', 'away'}
                     and all(competitors[side]['team']['displayName'] == event[side]
                             and float(competitors[side]['score']) == event[side+'_score'] for side in competitors))
            if not valid:
                reason = 'final_identity_or_score_mismatch'
            else:
                sources[eid] = dict(path=str(path.relative_to(ROOT)), sha256=hashlib.sha256(raw).hexdigest(),
                                    url=f'https://site.api.espn.com/apis/site/v2/sports/{a.LEAGUES[row["league"]][0]}/summary?event={eid}')
                a._box[eid] = box
                result = a.grade(dict(row, manual_result=None), event)
                if result:
                    actual = a.box_stat(event, row['player'], row['market'][5:]) if row['market'].startswith('PROP:') else None
                    reason = 'explicit_dnp' if result == 'void' else 'verified_stat'
                    proposals.append(dict(row, proposed_result=result, proposed_actual=actual))
                elif '&' in (row.get('player') or ''):
                    reason = 'multi_player_contract_requires_source_mapping'
                elif explicit_dnp(box, row['league'], row['player']):
                    reason = 'explicit_dnp_venue_rule_unresolved'
                elif matched_rows(box, row['league'], row['player']):
                    reason = 'matched_missing_or_unsupported_stat'
                else:
                    reason = 'absent_name_or_nonplayer_contract'
        audit.append(dict(id=row['id'], league=row['league'], date=event['start_utc'][:10] if event else None,
                          market=row['market'], player=row['player'], event_id=eid, reason=reason,
                          proposed_result=result, proposed_actual=actual))
    return proposals, audit, sources


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cohort',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--apply',action='store_true')
    args=p.parse_args()
    import app
    from models.iterate import grade_pick_rows
    db=ROOT/'data/master.db'; cache=ROOT/'data/raw/grading'
    requested=json.loads(args.cohort.read_text()); ids={r['id'] for r in requested}
    with sqlite3.connect(f'file:{db}?mode=ro',uri=True) as c:
        c.row_factory=sqlite3.Row
        rows=[dict(r) for r in c.execute('SELECT * FROM pick_log WHERE result IS NULL') if r['id'] in ids]
        events={r['event_id']:dict(r) for r in c.execute('SELECT * FROM events')}
    # A missing cached box cannot trigger an implicit request or receipt write.
    with patch.object(app,'fetch',side_effect=RuntimeError('offline backfill: missing cached evidence')):
        proposals,audit,sources=inspect(app,rows,events,cache)
        backup=None
        if args.apply and proposals:
            folder=ROOT/'data/backups_pre_x2';folder.mkdir(parents=True,exist_ok=True)
            backup=folder/('master_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.db')
            print('Backing up master.db from a read-only SQLite connection',flush=True)
            with sqlite3.connect(f'file:{db}?mode=ro',uri=True) as src, sqlite3.connect(backup) as dst:
                src.backup(dst,pages=4096)
            print('Backup complete; applying verified grades through grade_pick_rows',flush=True)
            grade_pick_rows(app,proposals)
    counts=Counter((r['league'],r['reason']) for r in audit)
    result=dict(applied=args.apply,backup=str(backup) if backup else None,n_pending=len(rows),n_proposals=len(proposals),
                counts=[dict(league=k[0],reason=k[1],n=v) for k,v in sorted(counts.items())],sources=sources,rows=audit)
    args.out.write_text(json.dumps(result,indent=1))
    print(json.dumps({k:result[k] for k in ('applied','backup','n_pending','n_proposals','counts')},indent=1))


if __name__=='__main__':main()

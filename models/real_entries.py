"""Real slips: immutable source records, existing pick/ticket ledger, no inferred payouts."""
import json
import os
from pathlib import Path
from datetime import datetime, timezone
from edge_log import PICK_COLS
from models.real_voids import CHECK, FLAG, active_legs

ENTRIES = Path(__file__).resolve().parents[1] / 'data/real_entries.jsonl'
NOTE = 'Dabble Hedge partial-hit payout table UNKNOWN (do not guess)'


def load(a, path=ENTRIES):
    if not Path(path).exists():
        return
    with a.db() as c:
        for entry in map(json.loads, Path(path).read_text().splitlines()):
            if not entry.get('venue', 'Dabble').startswith('Dabble'):
                continue
            key = entry['tag'] + ':' + entry['id']
            if c.execute('SELECT 1 FROM pick_log WHERE ticket_key=?', (key,)).fetchone():
                continue
            ids, keys = [], []
            for i, leg in enumerate(entry['legs']):
                leg_key = key + ':' + str(i)
                row = dict(leg, shown_at=datetime.fromisoformat(entry['placed_at']).astimezone(timezone.utc).isoformat(),
                           page=entry['source'], ticket_key=key, leg_key=leg_key, venue='Dabble',
                           pick_id=leg_key, ranking_source=entry['source'],
                           flags=json.dumps([entry['tag'], 'source='+entry['source']] + (['moved_line'] if leg.get('moved_line') else [])))
                cur = c.execute('INSERT INTO pick_log('+','.join(PICK_COLS)+') VALUES('+','.join('?' for _ in PICK_COLS)+')', [row.get(k) for k in PICK_COLS])
                ids.append(cur.lastrowid); keys.append(leg_key)
            c.execute('INSERT INTO ticket_log(shown_at,venue,mode,size,legs_keys_json,stake,legs_ids_json,rules_json) VALUES(?,?,?,?,?,?,?,?)',
                      (row['shown_at'], 'Dabble', 'real:hedge', entry['size'], json.dumps(keys), entry['stake'], json.dumps(ids), json.dumps(entry)))


def report(a, output_dir=None):
    entries = []
    with a.db() as c:
        for t in c.execute("SELECT * FROM ticket_log WHERE mode='real:hedge'").fetchall():
            entry = json.loads(t['rules_json'])
            if not entry.get('venue', 'Dabble').startswith('Dabble'):
                c.execute("UPDATE ticket_log SET result='invalid_import_superseded',payout=NULL WHERE id=?", (t['id'],))
                continue
            legs = [dict(c.execute('SELECT * FROM pick_log WHERE id=?', (i,)).fetchone()) for i in json.loads(t['legs_ids_json'])]
            entry.update(legs=[dict(original, result=l['result'], actual=l['actual']) for original, l in zip(entry['legs'], legs)], payout=None, payout_note=NOTE)
            active = active_legs(legs)
            affected = len(active) != len(legs)
            status = FLAG if affected else 'pending' if any(l['result'] is None for l in legs) else 'graded_payout_unknown'
            entry.update(status=status, active_size=len(active), wins=sum(l['result'] == 'win' for l in active),
                         effective_mode='all_in' if len(active) < 3 else 'hedge')
            # https://help.dabblefantasy.com/en/articles/12051143-general-game-rules
            # "3 pick hedge reduces to 2 pick all-in"; absent historic payout inputs require review.
            # https://help.dabblefantasy.com/en/articles/12124973-payout-calculations-for-voided-or-adjusted-picks
            # "the entry is refunded"
            remaining_teams = [original.get('team') for original, l in zip(entry['legs'], legs)
                               if l['result'] not in ('void', 'push', CHECK)]
            one_team = bool(remaining_teams) and all(remaining_teams) and len(set(remaining_teams)) == 1
            if affected and not any(l['result'] == CHECK for l in legs) and (len(active) < 2 or one_team):
                entry.update(status='refunded', payout=t['stake'], payout_note='Void reduction violates minimum size or team requirement')
            if affected:
                c.execute('UPDATE ticket_log SET result=?,payout=? WHERE id=?',
                          ('return' if entry['status'] == 'refunded' else FLAG, entry['payout'], t['id']))
            entries.append(entry)
    dest = Path(output_dir or Path(os.environ.get('MB_DATA_DIR', ENTRIES.parent)) / 'iteration')
    dest.mkdir(parents=True, exist_ok=True)
    (dest / 'real_entries.json').write_text(json.dumps(entries, indent=2)+'\n')
    for entry in entries:
        print(f"Real Dabble entry {entry['id']}: {entry['status'].upper()} ({entry['wins']}/{entry['active_size']} active legs won): " + '; '.join(f"{l.get('player') or l.get('team') or l.get('event_id') or 'Unknown'} {str(l.get('selection') or 'unknown').upper()} {l.get('line', '—')} {str(l.get('market') or 'unknown').removeprefix('PROP:').removeprefix('player_')}: {l['result'] or 'pending'} (actual {l['actual']})" for l in entry['legs']))
        print(entry['payout_note'])
    return entries

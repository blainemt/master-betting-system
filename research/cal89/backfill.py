"""Completed-game backfill. ESPN summaries only; never imports/trades venue clients."""
import json
import sys
import time
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import app
from models.real_voids import cached_box, participation, CHECK


def resolve(row, event):
    if not event['completed']:
        return None, None
    if row['market'].startswith('PROP:'):
        state = participation(app._box.get(str(event['event_id'])), row['player'] or '')
        if state == 'dnp':
            return (CHECK if row.get('ticket_key') and row.get('venue') == 'Kalshi' else 'void' if event['league'] in ('nba','nhl') or 'injury: Out' in (row.get('flags') or '') else None), None
        if state != 'played':
            return None, None
    if event['league']=='nfl' and row['market'] in ('PROP:player_pass_attempts','PROP:player_pass_tds'):
        for team in app._box[str(event['event_id'])]['boxscore']['players']:
            for cat in team['statistics']:
                if cat.get('name')!='passing':continue
                for athlete in cat['athletes']:
                    if app.norm_name(athlete['athlete']['displayName'])!=app.norm_name(row['player']):continue
                    stats=dict(zip(cat['labels'],athlete['stats']))
                    value=float(stats['C/ATT'].split('/')[1] if row['market'].endswith('attempts') else stats['TD'])
                    return ('push' if value==row['line'] else 'win' if (value>row['line'])==(row['selection']=='over') else 'loss'),value
    result = app.grade(dict(row, manual_result=None), event)
    actual = app.box_stat(event, row['player'], row['market'][5:]) if row['market'].startswith('PROP:') else None
    return result, actual


def main():
    now = datetime.now(timezone.utc).isoformat()
    with app.db() as c:
        events = {str(r['event_id']): dict(r) for r in c.execute("SELECT * FROM events WHERE completed=1 AND start_utc<'2026-10-28'")}
        rows = [dict(r) for r in c.execute('SELECT * FROM pick_log WHERE result IS NULL') if str(r['event_id']) in events]
        snapshots = [dict(r) for r in c.execute('SELECT * FROM list_snapshots')]
        done = set(tuple(r) for r in c.execute('SELECT snapshot_id,idx FROM list_grades'))
        done.update((r[0],int(r[1])) for r in c.execute('SELECT snapshot_id,row_key FROM list_row_voids'))
    needed = {str(r['event_id']) for r in rows}
    for s in snapshots:
        needed.update(str(r['event_id']) for i,r in enumerate(json.loads(s['rows_json'])) if (s['id'],i) not in done and str(r['event_id']) in events)
    errors = []
    for eid in sorted(needed):
        e = events[eid]
        box = cached_box(app,e)
        if box is None:
            time.sleep(.21)
            url = f"https://site.api.espn.com/apis/site/v2/sports/{app.LEAGUES[e['league']][0]}/summary?event={eid}"
            try:
                with urllib.request.urlopen(url,timeout=25) as response: box=json.load(response)
                if not box.get('header',{}).get('competitions',[{}])[0].get('status',{}).get('type',{}).get('completed'):
                    errors.append([eid,'not final']);continue
                dest=ROOT/'data/raw'/f"{e['league']}_box"/f'{eid}.json'
                dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(json.dumps(box))
            except Exception as ex:
                errors.append([eid,type(ex).__name__]);continue
        app._box[eid]=box
    # Fail closed: production stat access cannot fall through to any network source.
    app.fetch=lambda *a,**k: (_ for _ in ()).throw(RuntimeError('offline only'))
    changes=[];counts={}
    for r in rows:
        e=events[str(r['event_id'])];res,actual=resolve(r,e)
        d=e['start_utc'][:10];b=counts.setdefault(d,Counter())
        b['before_pending']+=1
        if res is None:b['still_pending']+=1;continue
        with app.db() as c:
            n=c.execute('UPDATE pick_log SET result=?,actual=?,graded_at=? WHERE id=? AND result IS NULL',(res,actual,now,r['id'])).rowcount
        if n:
            b['voided' if res=='void' else 'graded']+=1
            changes.append(dict(id=r['id'],date=d,result=res,actual=actual))
    lists=Counter()
    for s in snapshots:
        for i,r in enumerate(json.loads(s['rows_json'])):
            if (s['id'],i) in done:continue
            e=events.get(str(r['event_id']))
            if not e:continue
            res,_=resolve(r,e)
            if res:
                with app.db() as c:c.execute('INSERT OR IGNORE INTO list_grades VALUES(?,?,?,?)',(s['id'],i,res,now))
                lists[res]+=1
            else:lists['pending']+=1
    # Ticket settlement is handled separately from pick grading to avoid venue calls.
    with app.db() as c:
        for t in c.execute("SELECT * FROM ticket_log WHERE result IS NULL").fetchall():
            ids=json.loads(t['legs_ids_json'] or '[]')
            legs=[c.execute('SELECT * FROM pick_log WHERE id=?',(i,)).fetchone() for i in ids]
            if not ids:
                legs=[c.execute('SELECT * FROM pick_log WHERE leg_key=? AND venue=? AND shown_at<=? ORDER BY id DESC LIMIT 1',(k,t['venue'],t['shown_at'])).fetchone() for k in json.loads(t['legs_keys_json'] or '[]')]
            if not legs or any(l is None or l['result'] is None for l in legs):continue
            active=[l for l in legs if l['result'] not in ('void','push')]
            if any(l['result']==CHECK for l in active):continue
            if t['mode']=='real:hedge':continue  # Historic payout rules unknown.
            if t['mode']=='real:kalshi_combo':
                rules=json.loads(t['rules_json'])
                payout=0 if any(l['result']=='loss' for l in active) else rules['max_payout'] if len(active)==len(legs) else None
            elif t['venue']=='Dabble':
                rules=json.loads(t['rules_json']) if t['rules_json'] else __import__('picks').load_dabble_payouts()
                mode='all_in' if t['mode']=='lock' else t['mode']
                table=rules[mode].get(str(len(active)))
                misses=sum(l['result']=='loss' for l in active)
                mult=1 if len(active)<2 else (table if not misses else 0) if mode=='all_in' else table.get(str(misses),table.get(misses,0)) if isinstance(table,dict) else None
                payout=min(50000,t['stake']*mult) if mult is not None else None
            else:
                import math
                payout=0 if any(l['result']=='loss' for l in active) else t['stake']*math.prod(1/l['venue_implied'] for l in active) if all(l['venue_implied'] for l in active) else None
            if payout is not None:c.execute('UPDATE ticket_log SET result=?,payout=?,graded_at=? WHERE id=? AND result IS NULL',('profit' if payout>t['stake'] else 'return' if payout else 'loss',payout,now,t['id']))
    with app.db() as c:
        tickets=[dict(r) for r in c.execute('SELECT id,venue,mode,result FROM ticket_log WHERE result IS NULL')]
    result=dict(generated_at=now,by_event_utc_date={d:dict(v) for d,v in counts.items()},list_changes=dict(lists),pending_tickets=tickets,errors=errors,changes=changes)
    path=ROOT/'research/cal89/backfill_2026-10-28.json'
    if path.exists():
        previous=json.loads(path.read_text())
        result['changes']=previous['changes']+changes
        for d,b in result['by_event_utc_date'].items():
            old=previous['by_event_utc_date'].get(d,{})
            b['before_pending']=old.get('before_pending',b['before_pending'])
            for key in ('graded','voided'):b[key]=b.get(key,0)+old.get(key,0)
        for d,b in previous['by_event_utc_date'].items():result['by_event_utc_date'].setdefault(d,b)
        for k,v in previous['list_changes'].items():
            if k!='pending':result['list_changes'][k]=result['list_changes'].get(k,0)+v
    path.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='changes'},indent=2))

if __name__=='__main__':main()

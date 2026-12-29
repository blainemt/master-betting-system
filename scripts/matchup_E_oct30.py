"""Freeze Oct30 pregame Model receipts, including not-yet-graded rows.

Grading occurs only inside own PBP/independent-box reconciled completed panels;
no list/pick/grade DB mutation, and no live or unknown result is inferred.
"""
import sys,json,sqlite3,math
from pathlib import Path
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from models.harness import norm_name
OUT=ROOT/'research/loop_runs/matchup_2026-10-30'
def main():
    c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True,timeout=30);c.row_factory=sqlite3.Row;c.execute('BEGIN');rows=[];excluded=Counter()
    fields="id,shown_at,league,event_id,player,market,selection,line,model_prob,cal_p,ranking_source,flags,start_utc,result,graded_at,model_version,case when json_valid(entry_snapshot_json) then json_extract(entry_snapshot_json,'$.prob_source') else null end as prob_source"
    for rr in c.execute("select "+fields+" from pick_log where league in ('nba','nhl','nfl','cfb') and model_prob is not null and start_utc>='2026-10-30' and start_utc<'2026-11-01' order by shown_at,id"):
        r=dict(rr)
        if r['ranking_source'] in ['paper_leads','paper:pinnacle_vs_dabble'] or r['prob_source'] not in [None,'model'] or 'placed_in_game' in (r['flags'] or ''):continue
        try:
            start=datetime.fromisoformat(r['start_utc'].replace('Z','+00:00'));capture=datetime.fromisoformat(r['shown_at'].replace('Z','+00:00'))
            if not start.tzinfo or not capture.tzinfo or capture>=start:continue
        except (ValueError,AttributeError):continue
        day=start.astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
        if day!='2026-10-30' or r['selection'] not in ['over','under'] or not (r['market'] or '').removeprefix('PROP:').startswith('player_'):continue
        p=r['cal_p'] if isinstance(r['cal_p'],(int,float)) else r['model_prob']
        if not math.isfinite(p) or not 0<=p<=1:continue
        rows.append(dict(route='pick_log',league=r['league'],date=day,event_id=str(r['event_id']),player=norm_name(r['player']),market=(r['market'] or '').removeprefix('PROP:'),line=r['line'],side=r['selection'],p=p,capture=r['shown_at'],graded_at=r['graded_at'],y=int(r['result']=='win') if r['result'] in ['win','loss'] else None,id=r['id'],model_version=r['model_version'],source_result=r['result']))
    c.close();unique={}
    for r in rows:unique.setdefault(tuple(r[k] for k in ['league','date','event_id','player','market','line','side']),r)
    rows=list(unique.values());base=json.loads((OUT/'E_POSTED_INPUTS.json').read_text());old={tuple(r[k] for k in ['league','date','event_id','player','market','line','side']) for r in base['rows']};extra=[r for r in rows if tuple(r[k] for k in ['league','date','event_id','player','market','line','side']) not in old]
    stamp=datetime.now(timezone.utc).isoformat();(OUT/'E_OCT30_POSTED_INPUTS.json').write_text(json.dumps(dict(extracted_at=stamp,rows=rows,count_by_sport=dict(Counter(r['league'] for r in rows)),ungraded=sum(r['y'] is None for r in rows)),indent=1));(OUT/'E_POSTED_INPUTS_WITH_OCT30.json').write_text(json.dumps(dict(extracted_at=stamp,rows=base['rows']+extra,initial_snapshot='E_POSTED_INPUTS.json',supplement='E_OCT30_POSTED_INPUTS.json',note='Ungraded receipts may be graded ONLY by completed PBP matching independent box; no DB/list mutation.'),indent=1));print('Oct30 pregame receipts',len(rows),dict(Counter(r['league'] for r in rows)),'ungraded',sum(r['y'] is None for r in rows),flush=True)
if __name__=='__main__':main()

"""Wave C read-only collector, adapted from H collect with four-sport/void/component coverage."""
import sys,json,sqlite3,math
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'research/loop_runs/gap_register_2026-10-30'))
from h_calibration import stamp,number,unique_key,PT
from scripts.model_reliability import model_source
from models.harness import norm_name
def collect():
    c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
    c.execute('BEGIN')  # One stable read-only snapshot while recorder continues.
    ev={str(r['event_id']):dict(r) for r in c.execute('select * from events')}
    picks={r['id']:dict(r) for r in c.execute('select * from pick_log')}
    grades={(r['snapshot_id'],r['idx']):dict(r) for r in c.execute('select * from list_grades')}
    voids={(r['snapshot_id'],str(r['row_key'])) for r in c.execute('select snapshot_id,row_key from list_row_voids')}
    raw=[];excluded=Counter();live=Counter()
    def add(r,route,p,capture,grade,graded_at,version=None):
        lg=r.get('league');eid=str(r.get('event_id'));e=ev.get(eid,{})
        start=r.get('start_utc') or e.get('start_utc');side=r.get('selection');market=(r.get('market') or '').removeprefix('PROP:')
        if lg not in ('nba','nhl','nfl','cfb') or not r.get('player') or not market.startswith('player_') or side not in ('over','under'):return
        if not number(p):excluded[route+':missing_p']+=1;return
        if not start or not capture or stamp(capture)>=stamp(start):excluded[route+':not_pregame']+=1;return
        date=stamp(start).astimezone(PT).date().isoformat()
        if date>'2026-10-30':return
        live[(route,lg,date,str(grade))]+=1
        m=r.get('market_nv');m=m if number(m) else r.get('fair_prob');m=m if number(m) else r.get('market_prob')
        raw.append(dict(route=route,league=lg,date=date,event_id=eid,player=norm_name(r['player']),market=market,line=r.get('line'),side=side,p=float(p),m=float(m) if number(m) else None,capture=capture,graded_at=graded_at,y=int(grade=='win') if grade in ('win','loss') else None,model_version=version or r.get('model_version'),id=r.get('id'),game_complete=bool(e.get('completed')),blowout_high=r.get('blowout_high'),known_injury=r.get('known_injury'),raw_p=r.get('model_prob') if number(r.get('model_prob')) else r.get('base_prob'),book_prices=r.get('book_prices_json'),start_utc=start))
    for r in sorted(picks.values(),key=lambda r:(r.get('shown_at') or '',r['id'])):
        if not model_source(r):continue
        # cal_p is the saved presentation probability when available; raw otherwise.
        p=r.get('cal_p') if number(r.get('cal_p')) else r.get('model_prob')
        add(r,'pick_log',p,r.get('shown_at'),r.get('result'),r.get('graded_at'))
        add(r,'pick_log_raw',r.get('model_prob'),r.get('shown_at'),r.get('result'),r.get('graded_at'))
    for s in c.execute('select * from list_snapshots order by created_at,id'):
        if not s['tag'].startswith(('list:top100_all:','list:top50_props:','list:alt50:','list:unders')):continue
        route=s['tag'].rsplit(':',1)[0] if s['tag']!='list:unders' else 'list:unders'
        for i,r in enumerate(json.loads(s['rows_json'])):
            if (s['id'],str(i)) in voids:continue
            if r.get('prob_source') not in (None,'model') or r.get('calibration')=='market_blend':continue
            # Older list rows without source are not certified model rows.
            if r.get('prob_source') is None and s['tag']!='list:unders':continue
            g=grades.get((s['id'],i),{});pk=picks.get(r.get('pick_log_id'),{})
            grade=g.get('result') or pk.get('result') or r.get('result')
            ga=g.get('graded_at') or pk.get('graded_at') or r.get('graded_at')
            p=r.get('cal_p') if route=='list:unders' and number(r.get('cal_p')) else r.get('hit_prob')
            add(r,route,p,r.get('frozen_at') or r.get('shown_at') or s['created_at'],grade,ga)
    # Locked forecasts are a separate coverage comparator, not a new ranked board.
    for r0 in c.execute('select * from forecasts order by locked_at,id'):
        r=dict(r0);r['selection']='over';r['market']='PROP:'+(r['market'] or '')
        add(r,'forecast:'+r['model'],r['prob'],r['locked_at'],'win' if r['y']==1 else 'loss' if r['y']==0 else None,r['graded_at'],r['model'])
    c.close()
    unique={}
    for r in sorted(raw,key=lambda r:(stamp(r['capture']),str(r['id']))):
        k=unique_key(r)
        if k not in unique:unique[k]=r.copy()
        elif r['y'] is not None and (unique[k]['graded_at'] is None or stamp(r['graded_at'])<stamp(unique[k]['graded_at'])):
            unique[k].update(y=r['y'],graded_at=r['graded_at'],game_complete=r['game_complete'])
    # A full-game contract only enters evaluation after terminal completion.
    rows=[r for r in unique.values() if r['y'] is not None and r['game_complete']]
    return rows,dict(excluded),[dict(route=k[0],league=k[1],date=k[2],grade=k[3],raw_n=v) for k,v in sorted(live.items())],list(unique.values())

if __name__=='__main__':
 rows,excluded,coverage,allrows=collect()
 out=ROOT/'research/loop_runs/matchup_2026-10-30'
 for name,obj in [('C_ROWS.json',rows),('C_COVERAGE.json',dict(excluded=excluded,coverage=coverage))]:
  (out/name).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
 print('C collected',len(rows),'terminal rows; separate routes overlap')

"""Read-only replay of captured offered lines, independent of shared grading."""
from collections import defaultdict,Counter
from datetime import datetime,timezone
from pathlib import Path
import json
import pickle
import sqlite3
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from zoneinfo import ZoneInfo
import numpy as np
from common import HERE,ROOT,CACHE,REFERENCE_BE,dump,read_rows,write_rows,summarize,stats
from distributions import masses
from models.harness import norm_name
from models.sport_priors.validation import paired_loss
from games import team_key
from dabble_td import parse_anytime

STAT={'shots_on_goal':'player_shots_on_goal','points':'player_points','goals':'player_goals','assists':'player_assists','saves':'player_saves',
      'rush_yds':'player_rush_yds','reception_yds':'player_reception_yds','pass_yds':'player_pass_yds','receptions':'player_receptions',
      'anytime_td':'player_anytime_td'}


def name_key(s):
    return norm_name(s).replace(' st ', ' saint ')


def historical_dabble():
    models={};idx=defaultdict(list)
    for sport in ['nhl','nfl']:
        with (CACHE/f'{sport}_models.pkl').open('rb') as f:models[sport]=pickle.load(f)
        for p in CACHE.glob(f'{sport}_player_*_means.jsonl.gz'):
            for r in read_rows(p):
                idx[(sport,r['date'],name_key(r['name']),r['market'])].append(r)
    c=sqlite3.connect(f'file:{ROOT}/data/dabble_board.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
    ec=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);ec.row_factory=sqlite3.Row
    events=defaultdict(list)
    for rr in ec.execute("select * from events where league in ('nhl','nfl')"):
        e=dict(rr);events[(e['league'],utc_event(e['start_utc']))].append(e)
    ec.close()
    unique={};excluded=Counter();now=datetime.now(timezone.utc)
    boards=[dict(r) for r in c.execute("select * from board where league in ('nhl','nfl') order by fetched_at")]
    td_receipts=0
    for path in sorted((ROOT/'data/raw/weekend_football').rglob('*.json')):
        capture=json.loads(path.read_text())
        if '/sport-fixtures' not in capture.get('url','') or not capture.get('fetched_at'):continue
        tds=parse_anytime(capture.get('data',{}))
        if tds:td_receipts+=1
        boards.extend(dict(r,fetched_at=capture['fetched_at'],player_key=r['key']) for r in tds)
    for rr in sorted(boards,key=lambda r:r['fetched_at']):
        b=dict(rr);market=STAT.get(b['stat'])
        if market is None:excluded['unsupported stat rows']+=1;continue
        start=datetime.fromisoformat(b['start_utc'].replace('Z','+00:00'))
        stamp=datetime.fromisoformat(b['fetched_at'].replace('Z','+00:00'))
        if stamp>=start:excluded['post-start board rows']+=1;continue
        if start>now:excluded['future board rows']+=1;continue
        day=start.astimezone(ZoneInfo('America/New_York')).date().isoformat()
        rs=idx.get((b['league'],day,name_key(b['player']),market),[])
        if len(rs)!=1:
            excluded['no unique played identity/date/stat row']+=1;continue
        r=rs[0]
        parts=b['game'].split(' @ ')
        ev=[e for e in events.get((b['league'],utc_event(b['start_utc'])),[]) if len(parts)==2 and name_key(parts[0])==name_key(e['away']) and name_key(parts[1])==name_key(e['home'])]
        if len(ev)!=1 or {team_key(b['league'],r['team']),team_key(b['league'],r['opp'])}!={team_key(b['league'],ev[0]['home_abbr']),team_key(b['league'],ev[0]['away_abbr'])}:
            excluded['event/team/opponent mismatch']+=1;continue
        if r['features_asof']>=r['date']:raise ValueError('Feature look-ahead')
        for side,field in [('More','over'),('Less','under')]:
            if not b[field] or market=='player_anytime_td' and side=='Less':continue
            key=(b['league'],r['gid'],r['pid'],market,b['line'],side)
            if key not in unique:unique[key]=(b,r)
    c.close();outputs=[];pushes=0
    for (sport,gid,pid,market,line,side),(b,r) in unique.items():
        if r['y']==line:pushes+=1;continue
        art=models[sport][(market,r['fold'])]
        over,under,push=masses(r['predicted_mean'],line,art['distribution'],exposure_cv=r.get('exposure_cv'))
        bo,bu,_=masses(r['mean'],line,art['baseline'])
        raw=masses(r['predicted_mean'],line,art['distribution'],False,r.get('exposure_cv'))
        pi=float(over if side=='More' else under);pb=float(bo if side=='More' else bu)
        outputs.append(dict(sport=sport,market=market,line=line,side=side,date=r['date'],fold=r['fold'],gid=gid,pid=pid,
                            name=r['name'],team=r['team'],opp=r['opp'],game=b['game'],start_utc=b['start_utc'],
                            captured_at=b['fetched_at'],p=pi,raw_p=float(raw[0] if side=='More' else raw[1]),baseline_p=pb,
                            y=int(r['y']>line if side=='More' else r['y']<line),actual=r['y'],push_p=float(push),
                            quote_age_hours=(datetime.fromisoformat(b['start_utc'].replace('Z','+00:00'))-datetime.fromisoformat(b['fetched_at'])).total_seconds()/3600,
                            selection_policy='all distinct captured offered sides; not historical selected bets'))
    write_rows(HERE/'dabble_replay.jsonl.gz',outputs)
    metrics=summarize(outputs)
    for r in metrics:
        r['hit_minus_3x_2pick_reference']=r['hit']-REFERENCE_BE
    selected=[r for r in outputs if .60<=r['p']<.75]
    earliest={}
    for r in sorted(outputs,key=lambda r:r['captured_at']):
        earliest.setdefault((r['sport'],r['gid'],r['pid'],r['market'],r['side']),r)
    first=list(earliest.values())
    # Price pair complements share outcomes; intervals cluster whole games.
    dump(HERE/'dabble_metrics.json',dict(exclusions=dict(excluded),pushes_excluded=pushes,
         unique_settled_sides=len(outputs),selection='all offered sides, deduplicated per event/player/stat/line/side',
         reference_break_even=REFERENCE_BE,metrics=metrics,model_60_75=summarize(selected),
         raw_football_td_receipts=td_receipts,
         matched_baseline=summarize([dict(r,p=r['baseline_p']) for r in outputs]),
         earliest_line_per_player_stat_side=summarize(first),
         earliest_line_model_60_75=summarize([r for r in first if .60<=r['p']<.75])))


def utc_event(s):
    return datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(timezone.utc).isoformat()


def compare_production():
    fixed={'player_receptions':3.5,'player_reception_yds':49.5,'player_pass_yds':224.5,'player_rush_yds':49.5}
    output=[]
    for sport in ['nhl','nfl']:
        selected=json.loads((ROOT/f'models/v2/{sport}/results.json').read_text())['markets']
        idx={(r['gid']+':'+r['pid'],r['line'],r['market']):r for r in read_rows(HERE/f'{sport}_oos.jsonl.gz') if r['fold']==2025 and r['side']=='More'}
        for market,sel in selected.items():
            chosen=sel['chosen'];prefix=chosen+'_' if sport=='nhl' else ''
            path=ROOT/f'models/v2/{sport}/artifacts'/('v3' if sport=='nhl' else 'p0')/(market+'_holdout.npz' if sport=='nhl' else market+'_'+chosen+'_holdout.npz')
            if not path.exists() or sport=='nfl' and market not in fixed:continue
            z=np.load(path,allow_pickle=True)
            saved_ids=z[prefix+'id'];saved_prob=z[prefix+'p'];saved_truth=z[prefix+'truth']
            lines=([1.5,2.5,3.5] if market=='player_shots_on_goal' else [.5,1.5]) if sport=='nhl' else [fixed[market]]
            before=[];after=[];truth=[];ids=[]
            for i,identity in enumerate(saved_ids):
                for j,line in enumerate(lines,1):
                    r=idx.get((str(identity),line,market))
                    if r is not None and r['y']==int(saved_truth[i,j]):
                        before.append(float(saved_prob[i,j]));after.append(r['p']);truth.append(r['y']);ids.append(r['gid'])
            if after:
                a=[dict(p=p,y=y,gid=i) for p,y,i in zip(after,truth,ids)]
                b=[dict(p=p,y=y,gid=i) for p,y,i in zip(before,truth,ids)]
                output.append(dict(sport=sport,market=market,production_family=chosen,challenger=stats(a),production=stats(b),
                                   paired=paired_loss(before,after,np.array(truth),ids)))
    dump(HERE/'production_comparison.json',output)


if __name__=='__main__':
    historical_dabble();compare_production()

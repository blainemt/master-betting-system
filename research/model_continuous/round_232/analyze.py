#!/usr/bin/env python3
import collections, datetime, gzip, hashlib, json, math, re, unicodedata
from pathlib import Path
import pandas as pd

ROOT=Path('/workspace/master-betting'); OUT=ROOT/'research/model_continuous/round_232'
SRC=Path('/workspace/scratch/blindspots_2026-12-01/p4/exp66_D.pkl')
BOX=ROOT/'research/ideas/data_dig/clean/nba_espn_player_box_2026-10-21_2026-11-30.parquet'
SCH=ROOT/'research/ideas/data_dig/clean/schedule_rest_flags_2026-27.parquet'
ATH=ROOT/'data/nba_factors/athletes'
NAMES=['Marvin Bagley III','Michael Porter Jr.','Deandre Ayton','DeMar DeRozan','Nikola Vucevic','Keldon Johnson','RJ Barrett','Brandon Miller','Miles Bridges','CJ McCollum']
def norm(s):
    a=re.findall('[a-z]+',unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower())
    if a and a[-1] in ('jr','sr','ii','iii','iv','v'): a.pop()
    return ''.join(a)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def num(x):
    try: return float(x) if math.isfinite(float(x)) else None
    except (ValueError,TypeError): return None
def positive(x):
    try:
        s=str(x)
        if ':' in s:
            a,b=s.split(':'); return int(a)*60+float(b)>0
        return float(s)>0
    except (ValueError,TypeError): return False
def legs(p):
    x=json.loads(p.read_text())
    if isinstance(x,dict): x=x.get('legs',[])
    return x if isinstance(x,list) else []
def eventdate(t):
    a=t.split('-')
    if len(a)<3: return None
    try: return datetime.datetime.strptime(a[1][:7],'%y%b%d').date().isoformat()
    except ValueError: return None

def main():
    names={norm(n):n for n in NAMES}; ids=collections.defaultdict(set)
    for f in sorted(ATH.glob('*.json')):
        x=json.loads(f.read_text()); n=norm(x.get('displayName',''))
        if n in names: ids[n].add(f.stem)
    box=pd.read_parquet(BOX,columns=['game_id','team_abbr','athlete_id','minutes','did_not_play','completed']); box['game_id']=box.game_id.astype(str);box['athlete_id']=box.athlete_id.astype(str)
    sch=pd.read_parquet(SCH,columns=['league','game_id','team','opp','board_date','completed']);sch=sch[(sch.league.str.lower()=='nba') & (sch.completed==True)].copy();sch['game_id']=sch.game_id.astype(str);sch['board_date']=sch.board_date.astype(str)
    valid=box[(box.completed==True)&(box.did_not_play==False)&box.minutes.map(positive)]
    df=pd.read_pickle(SRC); counts=collections.Counter(); selected=[]; sources={str(p):sha(p) for p in (SRC,BOX,SCH)}; cache={}
    for r in df.to_dict('records'):
        t=str(r['ticker']); date=eventdate(t); ticket=str(r['ticket']); side=str(r['side']).lower()
        if not t.startswith('KXNBAPTS-') or not date or date>='2026-11-29' or date<'2026-10-21' or 'nov29' in ticket.lower() or 'live' in Path(ticket).name.lower() or bool(r.get('live')): continue
        counts['points_prelonglist']+=1
        y=num(r.get('hit')); p=num(r.get('p')); price=None;origin=None
        for k in ('ask','price','asknow'):
            v=num(r.get(k))
            if v is not None and 0<v<1: price=v;origin=k;break
        if y not in (0,1) or p is None or not 0<=p<=1 or price is None or side not in ('yes','no'): counts['bad_price_model_outcome_or_side']+=1;continue
        path=ROOT/ticket
        if not path.is_file(): counts['missing_ticket']+=1; continue
        if ticket not in cache: cache[ticket]=legs(path);sources[str(path)]=sha(path)
        matches=[x for x in cache[ticket] if str(x.get('ticker',''))==t and str(x.get('side','')).lower()==side]
        if len(matches)!=1: counts['ticket_match_not_unique']+=1;continue
        nm=norm(matches[0].get('player',''))
        if nm not in names: counts['not_named_or_missing_player']+=1;continue
        if len(ids[nm])!=1: counts['athlete_not_unique']+=1;continue
        pid=next(iter(ids[nm])); ap=ATH/(pid+'.json');sources[str(ap)]=sha(ap)
        event=t.split('-')[1]; suffix=t.split('-')[2]; dated=sch[sch.board_date==date]
        target=dated[dated.apply(lambda z: event[7:] in (z['team']+z['opp'],z['opp']+z['team']) and suffix.startswith(z['team']),axis=1)]
        if len(target)!=1: counts['target_schedule_not_unique']+=1;continue
        team=target.iloc[0]['team']; gid=target.iloc[0]['game_id']
        hist=valid[valid.athlete_id==pid].merge(sch[['game_id','team','board_date']],left_on=['game_id','team_abbr'],right_on=['game_id','team'],how='inner')
        hist=hist[(hist.board_date>='2026-10-21')&(hist.board_date<date)]; ordinal=1+hist.game_id.nunique()
        # Require coverage for target team and every team observed in this player's prior appearances.
        observed_teams=set(hist.team.tolist())|{team}; prior_sch=sch[(sch.team.isin(observed_teams))&(sch.board_date>='2026-10-21')&(sch.board_date<date)]
        covered=set(zip(box.team_abbr,box.game_id)); missing=sorted({(str(x.team),str(x.game_id)) for x in prior_sch.itertuples() if (x.team,x.game_id) not in covered})
        if missing: counts['prior_team_box_coverage_incomplete']+=1;continue
        if ordinal>20: counts['after_20']+=1;continue
        sign=1 if side=='yes' else -1
        selected.append(dict(ticket=ticket,ticker=t,side=side,game=event,game_id=gid,day=date,team=team,name=names[nm],player_id=pid,ordinal=ordinal,prior_games=hist.game_id.nunique(),p=p,price=price,price_origin=origin,y=int(y),plus=max(.001,min(.999,p+sign*.03)),minus=max(.001,min(.999,p-sign*.03))))
        counts['included']+=1
    def scores(key):
        if not selected:return None
        vals=[r[key] for r in selected]; ys=[r['y'] for r in selected];n=len(ys)
        return {'mean':sum(vals)/n,'brier':sum((v-y)**2 for v,y in zip(vals,ys))/n,'log_loss':sum(-y*math.log(max(.001,min(.999,v)))-(1-y)*math.log1p(-max(.001,min(.999,v))) for v,y in zip(vals,ys))/n}
    games=len({r['game'] for r in selected}); results={'counts':dict(counts),'athlete_ids':{names[k]:sorted(v) for k,v in ids.items()},'n':len(selected),'unique_ticker_sides':len({(r['ticker'],r['side']) for r in selected}),'games':games,'dates':len({r['day'] for r in selected}),'hits':sum(r['y'] for r in selected),'ticket_count':len({r['ticket'] for r in selected}),'scores':{k:scores(k) for k in ('p','price','plus','minus')},'bootstrap':None,'source_hashes':sources,'rows':selected}
    if games>=10:
        import random
        rng=random.Random(232);groups={g:[r for r in selected if r['game']==g] for g in sorted({r['game'] for r in selected})};keys=list(groups);dist=collections.defaultdict(list)
        def losses(r,k):
            p=r[k]; y=r['y']; q=max(.001,min(.999,p));return (p-y)**2,-y*math.log(q)-(1-y)*math.log1p(-q)
        for _ in range(5000):
            sample=[r for _ in keys for r in groups[rng.choice(keys)]]
            for a,b in [('p','price'),('plus','p'),('minus','p')]:
                for j,metric in enumerate(('brier','log_loss')): dist[a+'-'+b+'_'+metric].append(sum(losses(r,a)[j]-losses(r,b)[j] for r in sample)/len(sample))
        results['bootstrap']={k:[sorted(v)[124],sorted(v)[4874]] for k,v in dist.items()}
    (OUT/'results.json').write_text(json.dumps(results,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:v for k,v in results.items() if k not in ('source_hashes','athlete_ids')},indent=2))
if __name__=='__main__': main()

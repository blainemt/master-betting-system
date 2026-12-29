"""Paper-only full ladder audit. Both SQLite connections are URI read-only."""
import sys,json,sqlite3,math
from pathlib import Path
from datetime import datetime,timezone
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
import numpy as np
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from models import nba,nhl
from models.harness import norm_name,nb_sf
from engine import floor_cal
from scripts.grade_plan import cached_json,final_box,box_outcome
OUT=Path(__file__).parent

def dt(s): return datetime.fromisoformat(s.replace('Z','+00:00'))
def latest(rows):
    out={}
    for r in rows:
        if r['fetched_at'] and r['start_utc'] and dt(r['fetched_at'])<dt(r['start_utc']):
            if r['ticker'] not in out or dt(r['fetched_at'])>dt(out[r['ticker']]['fetched_at']):out[r['ticker']]=r
    return list(out.values())

def summarize(rows):
    if not rows:return dict(n=0,events=0)
    y=np.array([r['y'] for r in rows]);ask=np.array([r['yes_ask'] for r in rows]);mid=np.array([r['mid'] for r in rows])
    # Resample entire events; retain all players and nested rungs together.
    groups=defaultdict(list)
    for i,r in enumerate(rows):groups[r['event_id']].append(i)
    vals=np.array([[len(ix),sum(y[ix]),sum(y[ix]-ask[ix])] for ix in groups.values()]);rng=np.random.default_rng(29)
    sums=vals[rng.integers(len(vals),size=(4000,len(vals)))].sum(axis=1)
    ci=lambda a:np.quantile(a,[.025,.975]).tolist()
    result=dict(n=len(rows),events=len(groups),hit=float(y.mean()),ask=float(ask.mean()),mid=float(np.nanmean(mid)) if np.isfinite(mid).any() else None,
                excess=float((y-ask).mean()),excess_ci=ci(sums[:,2]/sums[:,0]),hit_ci=ci(sums[:,1]/sums[:,0]),
                brier_ask=float(((y-ask)**2).mean()),brier_mid=float(np.nanmean((y-mid)**2)) if np.isfinite(mid).any() else None,
                mid_n=int(np.isfinite(mid).sum()))
    modeled=[r for r in rows if r.get('model') is not None]
    if modeled:
        result['model_n']=len(modeled);result['model']=sum(r['model'] for r in modeled)/len(modeled)
        result['brier_model']=sum((r['model']-r['y'])**2 for r in modeled)/len(modeled)
        result['brier_ask_matched']=sum((r['yes_ask']-r['y'])**2 for r in modeled)/len(modeled)
        gains=defaultdict(list)
        for r in modeled:gains[r['event_id']].append((r['yes_ask']-r['y'])**2-(r['model']-r['y'])**2)
        g=np.array([[len(v),sum(v)] for v in gains.values()]);boot=g[rng.integers(len(g),size=(4000,len(g)))].sum(axis=1)
        result['brier_gain_ci']=ci(boot[:,1]/boot[:,0])
        result['brier_gain']=result['brier_ask_matched']-result['brier_model']
        result['model_closer_n']=sum(abs(r['model']-r['y'])<abs(r['yes_ask']-r['y']) for r in modeled)
    return result

def main():
    now=datetime.now(timezone.utc);s=sqlite3.connect('file:data/snapshots.db?mode=ro',uri=True);s.row_factory=sqlite3.Row
    raw=[dict(r) for r in s.execute("SELECT * FROM kalshi_ladder_snapshot WHERE player!='' AND market LIKE 'PROP:%'")];s.close()
    c=sqlite3.connect('file:data/master.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
    events={r['event_id']:dict(r) for r in c.execute('SELECT * FROM events')};c.close()
    known={r['kalshi_event']:(r['event_id'],r['start_utc']) for r in raw if r['event_id'] and r['start_utc']}
    # Fill schedule gaps in memory only from cached public ESPN scoreboards.
    from urllib.request import urlopen
    schedule_days=set()
    for row in raw:
        if row['kalshi_event'] in known:continue
        token=row['kalshi_event'].split('-')[-1][:7]
        try:day=datetime.strptime(token,'%y%b%d').strftime('%Y%m%d');schedule_days.add((row['league'],day))
        except ValueError:continue
    for league,day in sorted(schedule_days):
        path=ROOT/f'data/raw/w29_boxes/schedule_{league}_{day}.json'
        if path.exists():schedule=json.loads(path.read_text())
        else:
            sport={'nba':'basketball','nhl':'hockey','nfl':'football'}[league]
            with urlopen(f'https://site.api.espn.com/apis/site/v2/sports/{sport}/{league}/scoreboard?dates={day}&limit=100',timeout=25) as response:schedule=json.load(response)
            path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(schedule))
        for event in schedule.get('events',[]):
            comp=event['competitions'][0];teams={x['homeAway']:x['team'] for x in comp['competitors']}
            events.setdefault(event['id'],dict(event_id=event['id'],league=league,start_utc=event['date'],home_abbr=teams['home']['abbreviation'],away_abbr=teams['away']['abbreviation']))
    unmapped=Counter(); recovered=0
    from zoneinfo import ZoneInfo
    for r in raw:
        if not r['start_utc'] or not r['event_id']:
            match=known.get(r['kalshi_event'])
            if match:r['event_id'],r['start_utc']=match;recovered+=1;continue
            token=r['kalshi_event'].split('-')[-1]
            aliases={'NY':['NY','NYK'],'SA':['SA','SAS'],'GS':['GS','GSW'],'NO':['NO','NOP'],'LAK':['LA','LAK'],'SJS':['SJ','SJS'],'NJD':['NJ','NJD'],'TBL':['TB','TBL']}
            matches=[]
            for e in events.values():
                if e['league']!=r['league'] or not e['start_utc']:continue
                date=dt(e['start_utc']).astimezone(ZoneInfo('America/New_York')).strftime('%y%b%d').upper()
                teams=[a+b for a in aliases.get(e['away_abbr'],[e['away_abbr'] or '']) for b in aliases.get(e['home_abbr'],[e['home_abbr'] or ''])]
                if any(token==date+t for t in teams):matches.append(e)
            if len(matches)==1:r['event_id']=matches[0]['event_id'];r['start_utc']=matches[0]['start_utc'];recovered+=1
            else:unmapped[r['league']]+=1
    rows=latest(raw)
    historical=[r for r in rows if dt(r['start_utc'])<now]
    pairs={(r['league'],r['event_id']) for r in historical}
    errors={};boxes={}
    def fetch(pair):
        league,eid=pair;sport={'nba':'basketball','nhl':'hockey','nfl':'football'}[league]
        try:
            box=cached_json(f'https://site.api.espn.com/apis/site/v2/sports/{sport}/{league}/summary?event={eid}',ROOT/f'data/raw/w29_boxes/{league}_{eid}.json')
            if league=='nba' and final_box(box):
                # Same schema consumed by nba.load; cache missing finals in canonical directory.
                p=ROOT/f'data/raw/nba_box/{eid}.json'
                if not p.exists():
                    d=dict(box['boxscore'],id=eid,date=box['header']['competitions'][0]['date']);p.write_text(json.dumps(d))
            return pair,box,None
        except Exception as exc:return pair,None,str(exc)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for pair,box,error in pool.map(fetch,sorted(pairs)):
            if error:errors[':'.join(pair)]=error
            else:boxes[pair]=box
    print('boxes',len(boxes),'errors',errors,flush=True)
    history=nba.load();coef=json.load(open(nba.COEF))['r'];recs=list(nba.walk(history))
    byname=defaultdict(list)
    for r in history:byname[norm_name(r['name'])].append(r)
    # Refit and select with only games before quote UTC date. Never load final current artifact.
    params={};features={}
    points={}
    for path in (ROOT/'data/raw/nhl_box').glob('*.json'):
        box=json.loads(path.read_text())
        for team in box.get('playerByGameStats',{}).values():
            for grp in ('forwards','defense'):
                for p in team.get(grp,[]):points[path.stem,p['playerId']]=int(p.get('goals',0))+int(p.get('assists',0))
    nhistory=nhl.load();nhby=defaultdict(list);ntrain=[]
    for r in nhistory:
        h=nhby[r['pid'],r['season']];prev=[x for x in h if x['date']<r['date']][-10:]
        if len(prev)>=3 and sum(x['toi'] for x in prev)/len(prev)>=16:
            ntrain.append((r['date'],(sum(points[x['gid'],x['pid']] for x in prev)+5)/(len(prev)+10),points[r['gid'],r['pid']]))
        h.append(r)
    nparams={}
    for day in sorted({r['fetched_at'][:10] for r in historical if r['league']=='nhl'}):
        tr=[x for x in ntrain if x[0]<day];v=floor_cal.evaluate([x for x in tr if x[0][:7]<day[:7]],[1],1000000)
        v['r']=floor_cal.fit_r(tr) if v['chosen_shape']=='candidate' else 1000000
        nparams[day]={'nhl:points':v}

    for day in sorted({r['fetched_at'][:10] for r in historical if r['league']=='nba'}):
        prior=[r for r in history if r['date']<day];mins=sum(r['minutes'] for r in prior)
        rates={st:sum(r[st] for r in prior)/mins for st in coef}
        params[day]={}
        for st,ks in {'points':[10,15,20],'rebounds':[2,4,6],'assists':[2,4],'threes':[1,2]}.items():
            train=[(r['date'],max(.05,f[st]),int(r[st])) for r,f in recs if r['date']<day and f['emin']>=28]
            # Month holds used for shape selection must be complete before quote date.
            selection=[x for x in train if x[0][:7]<day[:7]]
            v=floor_cal.evaluate(selection,ks,coef[st]);v['r']=floor_cal.fit_r(train) if v['chosen_shape']=='candidate' else coef[st]
            params[day]['nba:'+st]=v
        for name,h in byname.items():features[day,name]=nba.feats([r for r in h if r['date']<day],rates)
        print('asof',day,flush=True)
    graded=[];excluded=Counter()
    for r in rows:
        if dt(r['start_utc'])>=now:excluded['future_'+r['league']]+=1;continue
        box=boxes.get((r['league'],r['event_id']))
        if not box or not final_box(box):excluded['missing_or_nonfinal_'+r['league']]+=1;continue
        st=r['market'].split(':player_')[-1];k=int(math.floor(r['floor_strike'] if r['floor_strike'] is not None else r['line'])+1)
        leg=dict(player=r['player'],stat=st,floor=k,league=r['league'])
        if r['league']=='nba' and st=='points_rebounds_assists':
            parts=[box_outcome(dict(leg,stat=x),box) for x in ('points','rebounds','assists')]
            outcome=(sum(p[0] for p in parts),'win') if all(p and p[0] is not None for p in parts) else None
            if outcome:outcome=(outcome[0],'win' if outcome[0]>=k else 'loss')
        elif r['league']=='nhl':
            # ESPN hockey summaries use skater labels PTS/G; exact full-name match.
            outcome=None
            for team in box.get('boxscore',{}).get('players',[]):
                for group in team.get('statistics',[]):
                    for a in group.get('athletes',[]):
                        if norm_name(a['athlete']['displayName'])!=norm_name(r['player']):continue
                        values=dict(zip(group.get('labels',[]),a.get('stats',[])))
                        value=(str(float(values['G'])+float(values['A'])) if st=='points' and 'G' in values and 'A' in values else values.get({'goals':'G'}.get(st,'')))
                        if a.get('athlete',{}).get('scratched') or values.get('TOI') in ('0:00','00:00'):outcome=(None,'void');continue
                        if value is not None:
                            try: actual=float(value);outcome=(actual,'win' if actual>=k else 'loss')
                            except ValueError:pass
        else:outcome=box_outcome(leg,box)
        if not outcome:excluded['unresolved_'+r['league']]+=1;continue
        actual,result=outcome
        if result=='void':excluded['void_'+r['league']]+=1;continue
        ask=r['yes_ask'];bid=r['yes_bid']
        if ask is None or not 0<ask<1:excluded['invalid_ask']+=1;continue
        mid=(ask+bid)/2 if bid is not None and 0<=bid<=ask else float('nan')
        day=r['fetched_at'][:10];model=None
        if r['league']=='nba' and st in coef:
            f=features.get((day,norm_name(r['player'])))
            if f:
                v=params[day]['nba:'+st]
                # Arbitrary ladder rungs use as-of chosen shape; corrections only supported floors.
                model=floor_cal.probability('nba',st,k,max(.05,f[st]),params[day])
                if model is None:model=nb_sf(k-.5,max(.05,f[st]),v['r'])
        if r['league']=='nhl' and st=='points':
            # Native cache uses abbreviated names; require unique initial + surname and same season.
            tokens=norm_name(r['player']).split(); candidates=[]
            for (pid,season),h in nhby.items():
                if season!=r['start_utc'][:4]:continue
                name=norm_name(h[-1]['name']).split()
                if name and tokens and name[-1]==tokens[-1] and name[0][0]==tokens[0][0]:candidates.append(h)
            if len(candidates)==1:
                prev=[x for x in candidates[0] if x['date']<day][-10:]
                if len(prev)>=3:
                    mu=(sum(points[x['gid'],x['pid']] for x in prev)+5)/(len(prev)+10)
                    model=floor_cal.probability('nhl','points',k,mu,nparams[day])
                    if model is None:model=nb_sf(k-.5,mu,nparams[day]['nhl:points']['r'])
        graded.append(dict(ticker=r['ticker'],event_id=r['event_id'],league=r['league'],market=st,floor=k,date=dt(r['start_utc']).astimezone(__import__('zoneinfo').ZoneInfo('America/Los_Angeles')).date().isoformat(),fetched_at=r['fetched_at'],start_utc=r['start_utc'],player=r['player'],yes_ask=ask,mid=mid,actual=actual,y=int(result=='win'),model=model))
    tables={}
    def table(key,groups):tables[key]={str(k):summarize(v) for k,v in groups.items()}
    def group(fn,subset=graded):
        d=defaultdict(list)
        for r in subset:d[fn(r)].append(r)
        return d
    table('league',group(lambda r:r['league']));table('dates',group(lambda r:r['date']))
    buckets=[(.75,.80),(.80,.85),(.85,.90),(.90,.95),(.95,1.)]
    table('ask_buckets', {f'{lo:.2f}-{hi:.2f}':[r for r in graded if lo<=r['yes_ask']<hi] for lo,hi in buckets})
    table('market_floor_soft',group(lambda r:f"{r['league']}:{r['market']}:{r['floor']}",[r for r in graded if r['yes_ask']>=.75]));table('market_floor',group(lambda r:f"{r['league']}:{r['market']}:{r['floor']}"))
    table('bucket_date',group(lambda r:f"{r['date']}:{int(r['yes_ask']*20)*5}",[r for r in graded if r['yes_ask']>=.75]));table('date_soft',group(lambda r:r['date'],[r for r in graded if .75<=r['yes_ask']<.90]))
    table('disagreement',group(lambda r:('model_higher' if r['model']>r['yes_ask'] else 'ask_higher'),[r for r in graded if r['model'] is not None and abs(r['model']-r['yes_ask'])>=.05]))
    table('date_disagreement',group(lambda r:r['date']+':'+('model_higher' if r['model']>r['yes_ask'] else 'ask_higher'),[r for r in graded if r['model'] is not None and abs(r['model']-r['yes_ask'])>=.05]))
    table('date_market_soft',group(lambda r:f"{r['date']}:{r['league']}:{r['market']}",[r for r in graded if .75<=r['yes_ask']<.90]))
    result=dict(cutoff=now.isoformat(),snapshot_unique=len(rows),recovered_rows=recovered,unmapped_rows=dict(unmapped),unmapped_unique=len({r['ticker'] for r in raw if not r['start_utc']}),excluded=dict(excluded),fetch_errors=errors,tables=tables)
    (OUT/'W29_results.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    for r in graded:
        if not math.isfinite(r['mid']):r['mid']=None
    (OUT/'W29_rungs.json').write_text(json.dumps(graded,indent=1));(OUT/'W29_asof_params.json').write_text(json.dumps(dict(nba=params,nhl=nparams),indent=1))
    print(json.dumps(result,indent=1))
if __name__=='__main__':main()

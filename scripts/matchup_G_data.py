"""Reuse cached public panels. Only G-owned research outputs, no network or DB writes."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import sys,json,math,gzip,hashlib
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from collections import defaultdict,deque,Counter
import pandas as pd
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from engine.matchup.intensity import components,pt_date,role,sensitivity,prior_mean
OUT=ROOT/'research/loop_runs/matchup_2026-10-30'
NETWORKS={'ESPN','ESPN2','ABC','FOX','FS1','CBS','NBC','TNT','TBS','TRUTV','NBA TV','PRIME VIDEO','PEACOCK'}
def number(v):
 try:
  x=float(v);return x if math.isfinite(x) else None
 except (ValueError,TypeError):return None

def espn_event(e,sport,path):
 c=e['competitions'][0];teams=c.get('competitors',[])
 if len(teams)!=2:return None
 h=next((t for t in teams if t.get('homeAway')=='home'),None);a=next((t for t in teams if t.get('homeAway')=='away'),None)
 if not h or not a:return None
 if sport=='nba' and any(not 1<=int(t['team']['id'])<=30 for t in teams):return None
 odds=(c.get('odds') or [{}])[0];ab=h['team']['abbreviation'];spread=number(odds.get('spread'));details=odds.get('details','')
 # ESPN generic spread is favorite magnitude/sign; inspect named favorite first.
 hs=number(odds.get('homeTeamOdds',{}).get('current',{}).get('pointSpread',{}).get('american'))
 if hs is None and spread is not None and details:
  hs=-abs(spread) if details.split()[0]==ab else abs(spread)
 return dict(sport=sport,game=str(e['id']),date=pt_date(e['date']),start=e['date'],home=ab,away=a['team']['abbreviation'],home_id=str(h['team']['id']),away_id=str(a['team']['id']),home_score=number(h.get('score')),away_score=number(a.get('score')),season=int(e.get('season',{}).get('year',0)),postseason=e.get('season',{}).get('type')==3,broadcast_national_tag=float(any(b.get('market')=='national' for b in c.get('broadcasts',[]))) if 'broadcasts' in c else None,national=float(any(b.get('market')=='national' and any(n.upper() in NETWORKS for n in b.get('names',[])) for b in c.get('broadcasts',[]))) if 'broadcasts' in c else None,home_spread=hs,market_total=number(odds.get('overUnder')),completed=bool(c.get('status',{}).get('type',{}).get('completed')),source=str(path.relative_to(ROOT)))

def schedule(sport):
 out={}
 if sport in ['nba','cfb']:
  directory=ROOT/('data/raw/nba_v2/scoreboard' if sport=='nba' else 'data/raw/cfb/scoreboard')
  for p in sorted(directory.glob('*.json')):
   if 'receipt' in p.name:continue
   try:
    for e in json.loads(p.read_text()).get('events',[]):
     r=espn_event(e,sport,p)
     if r and r['date']<='2026-10-30':out[r['game']]=r
   except (ValueError,KeyError,TypeError):continue
 if sport=='cfb':
  for line in (ROOT/'data/raw/cfb/games.jsonl').open():
   g=json.loads(line);ts=g.get('teams',[])
   if len(ts)!=2:continue
   h=next((t for t in ts if t['home']),None);a=next((t for t in ts if not t['home']),None)
   if not h or not a:continue
   gid=g['event'];old=out.get(gid,{});odds=(g.get('odds') or [{}])[0];spread=number(odds.get('spread'));details=odds.get('details','')
   hs=number(odds.get('homeTeamOdds',{}).get('current',{}).get('pointSpread',{}).get('american'))
   if hs is None and spread is not None and details:hs=-abs(spread) if details.split()[0]==h['abbr'] else abs(spread)
   r=dict(sport=sport,game=gid,date=pt_date(g['kickoff']),start=g['kickoff'],home=h['abbr'],away=a['abbr'],home_id=h['id'],away_id=a['id'],home_score=number(h.get('score')),away_score=number(a.get('score')),season=g['season'],postseason=old.get('postseason',False),broadcast_national_tag=old.get('broadcast_national_tag'),national=old.get('national'),home_spread=hs,market_total=number(odds.get('overUnder')),completed=g['completed'],conference_rival=float(h.get('conference_id')==a.get('conference_id')) if h.get('conference_id') and a.get('conference_id') else None,source='data/raw/cfb/games.jsonl')
   penalties=[];plays=[]
   for t in ts:
    st=t.get('stats',{});pn=st.get('totalPenaltiesYards','').split('-');penalties.append(number(pn[0]));ca=st.get('completionAttempts','').split('/');attempts=number(ca[-1]);rush=number(st.get('rushingAttempts'));plays.append(attempts+rush if attempts is not None and rush is not None else None)
   r['penalties']=sum(penalties) if all(x is not None for x in penalties) else None;r['pace_proxy']=sum(plays) if all(x is not None for x in plays) else None
   if r['date']<='2026-10-30':out[gid]=r
 if sport=='nfl':
  d=pd.read_csv(ROOT/'data/raw/nfl_games.csv');d=d[(d.season>=2020)&(d.season<=2026)]
  for g in d.to_dict('records'):
   # nflverse gametime is Eastern, with real DST conversion; no host timezone assumptions.
   if isinstance(g.get('gametime'),str):t=datetime.fromisoformat(g['gameday']+'T'+g['gametime']).replace(tzinfo=ZoneInfo('America/New_York'));day=t.astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
   else:day=g['gameday']
   if day>'2026-10-30':continue
   out[g['game_id']]=dict(sport=sport,game=g['game_id'],date=day,home=g['home_team'],away=g['away_team'],home_score=number(g['home_score']),away_score=number(g['away_score']),season=int(g['season']),postseason=g['game_type']!='REG',national=None,home_spread=-number(g['spread_line']) if number(g['spread_line']) is not None else None,market_total=number(g['total_line']),completed=number(g['home_score']) is not None,source='data/raw/nfl_games.csv')
 if sport=='nhl':
  for p in (ROOT/'data/raw/nhl_box').glob('*.json'):
   try:
    g=json.loads(p.read_text());h=g['homeTeam'];a=g['awayTeam'];gid=str(g['id']);day=pt_date(g['startTimeUTC'])
    if day>'2026-10-30':continue
    pims=[]
    for side in ['homeTeam','awayTeam']:
     for kind in ['forwards','defense']:
      for pl in g.get('playerByGameStats',{}).get(side,{}).get(kind,[]):pims.append(number(pl.get('pim')))
    out[gid]=dict(sport=sport,game=gid,date=day,start=g['startTimeUTC'],home=h['abbrev'],away=a['abbrev'],home_id=str(h['id']),away_id=str(a['id']),home_score=number(h.get('score')),away_score=number(a.get('score')),season=int(gid[:4]),postseason=gid[4:6]=='03',national=None,home_spread=None,market_total=None,completed=g.get('gameState') in ['OFF','FINAL'],source=str(p.relative_to(ROOT)),pim=sum(pims) if pims and all(x is not None for x in pims) else None,pace_proxy=number(h.get('sog',0))+number(a.get('sog',0)))
   except (ValueError,KeyError,TypeError):continue
 return sorted(out.values(),key=lambda r:(r['date'],r['game']))

def build(sport):
 games=schedule(sport);refs=json.loads((ROOT/f'data/ref/rivalries_{sport}.json').read_text());history=[];features={};pending=[];day=None
 for g in games:
  if g['date']!=day:
   history.extend(pending);pending=[];day=g['date']
  target={k:v for k,v in g.items() if k not in ['home_score','away_score','pim','penalties','pace_proxy','completed']}
  f=components(target,history,refs);features[g['game']]=f
  if g['completed']:pending.append(g)
 (OUT/f'G_{sport.upper()}_GAMES.json').write_text(json.dumps([dict(g,**features[g['game']]) for g in games],indent=1,allow_nan=False))
 source=ROOT/f'research/loop_runs/matchup_2026-10-30/E_{sport.upper()}_FEATURES.pkl.gz';df=pd.read_pickle(source);df['game']=df.game.astype(str);df['player']=df.player.astype(str)
 # Multi-year actual strikes from P; never describe these as issued forecasts.
 if sport=='nfl':
  extra=[]
  for market in ['player_reception_yds','player_receptions','player_rush_yds']:
   real=pd.read_pickle(ROOT/f'data/raw/nfl_v4/replay_{market}.pkl.gz');real=real[(real.kind=='real')&real.incumbent.notna()&real.market_p.notna()].drop_duplicates(['game_id','player_id','strike'])
   assert (real.train_max_date<real.date).all()
   for r in real.to_dict('records'):
    for side in ['over','under']:
     extra.append(dict(sport=sport,date=r['date'],cut=r['date'],game=str(r['game_id']),player=str(r['player_id']),name=r.get('player'),stat=market.removeprefix('player_'),side=side,line=r['strike'],p=r['incumbent'] if side=='over' else 1-r['incumbent'],market_p=r['market_p'] if side=='over' else 1-r['market_p'],y=int(r['truth']) if side=='over' else 1-int(r['truth']),cohort='archived_real_counterfactual',actual=r['actual'],features_asof=r['train_max_date']))
  df=pd.concat([df,pd.DataFrame(extra)],ignore_index=True)
 # Requests keyed by capture cut; earlier-date receipt can precede game date.
 req=defaultdict(list)
 for r in df[['game','player','stat','cut']].drop_duplicates().to_dict('records'):req[(r['game'],r['player'],r['stat'])].append(r['cut'])
 panel=pd.read_pickle(ROOT/f'data/raw/matchup_E/{sport}_panel.pkl.gz');panel=panel.drop(columns=['path','cp']);panel['game']=panel.game.astype(str);panel['player']=panel.player.astype(str)
 own=defaultdict(lambda:deque(maxlen=40));league=defaultdict(lambda:deque(maxlen=256));lookup={};validated_actual={};mechanisms=[];sources={r['game']:r for r in games};count=Counter()
 for day,batch in panel.sort_values(['date','game','player','stat']).groupby('date',sort=True):
  updates=[]
  for r in batch.to_dict('records'):
   game=sources.get(r['game']);f=features.get(r['game'])
   if not game:count['missing_schedule_player_stat']+=1;continue
   key=(r['player'],r['stat']);h=list(own[key]);lg=list(league[r['stat']]);rr=role(h,day,sport,r['stat']);mn=number(r.get('minutes'));rate=r['full']/mn if mn is not None and mn>0 else None
   old=prior_mean(h,day,'full',prior=prior_mean(lg,day,'full',strength=1),strength=5) if lg else None
   oldmin=prior_mean(h,day,'minutes',prior=24 if sport=='nba' else 16,strength=5) if h and sport in ['nba','nhl'] else None
   oldrate=prior_mean(h,day,'rate',prior=prior_mean(lg,day,'rate',strength=1),strength=20) if lg and rate is not None else None
   # Conditional effects are computed only for requested rows, not every box.
   for cut in req.get((r['game'],r['player'],r['stat']),[]):
    cf=f if cut==day else components({k:v for k,v in game.items() if k not in ['home_score','away_score']},games,refs,cut)
    hh=[z for z in h if z['date']<cut];ll=[z for z in lg if z['date']<cut];pr=role(hh,cut,sport,r['stat'])
    row={k:float(cf[k] or 0.) for k in ['rivalry','division','national','playoff','revenge','series','close_intensity','score','high']}
    row.update(role=pr,star_intensity=cf['score']*int(pr=='star'),bench_intensity=cf['score']*int(pr=='bench'),exposure_sensitivity=cf['score']*sensitivity(hh,ll,cut,'minutes') if sport in ['nba','nhl'] else 0.,rate_sensitivity=cf['score']*sensitivity(hh,ll,cut,'rate' if sport in ['nba','nhl'] else 'full'),history_max=max([z['date'] for z in hh+ll],default=None),component_history_max=cf['history_max'],intensity_coverage=cf['coverage'])
    lookup[(r['game'],r['player'],r['stat'],cut)]=row
    validated_actual[(r['game'],r['player'],r['stat'],cut)]=r['full']
   if old is not None and len(h)>=5:
    mechanisms.append(dict(game=r['game'],date=day,stat=r['stat'],role=rr,high=f['high'],score=f['score'],actual=r['full'],residual=r['full']-old,minutes=mn,minutes_residual=mn-oldmin if mn is not None and oldmin is not None else None,rate_residual=rate-oldrate if rate is not None and oldrate is not None else None))
   updates.append((key,dict(date=day,full=r['full'],minutes=mn,rate=rate,high=f['high'],team=r.get('team'))))
  for key,r in updates:own[key].append(r);league[key[1]].append(r)
  if day.endswith('01'):print(sport,day,'matched',len(lookup),flush=True)
 rows=[]
 for r in df.to_dict('records'):
  z=lookup.get((r['game'],r['player'],r['stat'],r['cut']))
  if z:
   if abs(r['actual']-validated_actual[(r['game'],r['player'],r['stat'],r['cut'])])>1e-8:
    count['box_actual_mismatch']+=1;continue
   assert z['history_max'] is None or z['history_max']<r['cut'];assert z['component_history_max'] is None or z['component_history_max']<r['cut'];rows.append(dict(r,**z))
 result=pd.DataFrame(rows);result.to_pickle(OUT/f'G_{sport.upper()}_FEATURES.pkl.gz');pd.DataFrame(mechanisms).to_pickle(OUT/f'G_{sport.upper()}_MECHANISMS.pkl.gz')
 receipt=dict(sport=sport,schedule_games=len(games),input_rows=len(df),joined_rows=len(result),games=int(result.game.nunique()),dates=int(result.date.nunique()),cohorts=result.groupby('cohort').size().to_dict(),counter=dict(count),date_checks='all history_max and component_history_max strictly earlier cut PT date',unjoined_or_validation_rejected_rows=len(df)-len(result),league_prior_sampling='last256 earlier player-stat rows; own last40, 90day half-life; league sensitivity100/own20 priors',sources=[str(source.relative_to(ROOT)),f'data/raw/matchup_E/{sport}_panel.pkl.gz'])
 (OUT/f'G_{sport.upper()}_DATA.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt),flush=True)
if __name__=='__main__':build(sys.argv[1])

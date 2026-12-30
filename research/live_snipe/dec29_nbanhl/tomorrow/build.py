import json,sys,collections,glob,re,math,os
from datetime import date
sys.path.insert(0,'/workspace/master-betting')
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_nbanhl/tomorrow')
from context import *
from research.live_snipe import prewarm_pool as pw

TRADED={
'NBA':['Moses Moody','Draymond Green','Kristaps Porzingis','Anthony Davis','DeMar DeRozan','Kobe Bufkin','Chucky Hepburn','Gary Trent Jr.','Drew Peterson'],
'NHL':['Max Jones','Brennan Othmann','Cal Petersen','Calvin Petersen','Kyle Burroughs','Kalle Vaisanen','Troy Terry','Mavrik Bourque','Zack Ostapchuk','Mikey Anderson','Dylan Larkin','Viktor Arvidsson','Zach Bogosian','Cole Reinhardt','Gabriel Vilardi','Ryker Evans','Jason Robertson','Samuel Girard']}
TRADE_TEAMS={'Golden State Warriors','Washington Wizards','Denver Nuggets','Portland Trail Blazers'}
KEY_NHL={'Brandon Hagel','Rasmus Andersson'}

def goalies():
 s=BeautifulSoup(open(D+'goalies.html').read(),'html.parser')
 data=json.loads(s.find('script',id='__NEXT_DATA__').string)['props']['pageProps']['data']
 out={}
 for g in data:
  for side in ['home','away']:
   out[g[side+'TeamName']]=dict(goalie=g.get(side+'GoalieName'),status=g.get(side+'NewsStrengthName'),details=g.get(side+'NewsDetails'),save=g.get(side+'GoalieSavePercentage'))
 return out

def main():
 pool=json.load(open(D+'pool_markets.json'))
 espn={sp:json.load(open(D+'espn_'+k+'.json')) for sp,k in SP.items()}
 mapping,unmatched=build_mapping(pool,espn)
 for k in list(mapping):pass
 # manual alias for Akron/UMass
 if 'NCAAB:26DEC29AKRMASS' not in mapping:
  for e in espn['NCAAB']['events']:
   ab={t['abbreviation'] for t in teams(e)}
   if 'AKR' in ab and ('MASS' in ab or any('Mass' in t['displayName'] for t in teams(e))):
    mapping['NCAAB:26DEC29AKRMASS']=dict(id=e['id'],name=e['name'],start=e['date'],state=e['status']['type']['state'],time_valid=e['competitions'][0].get('timeValid',True),
     teams=[{k:t.get(k) for k in ['id','abbreviation','displayName','location','name','shortDisplayName']} for t in teams(e)])
 json.dump(mapping,open(D+'mapping.json','w'),indent=1)
 inj,ros,lead=load_context()
 gs=goalies();json.dump(gs,open(D+'goalies_parsed.json','w'),indent=1)
 morning=collections.Counter()
 morning_players=collections.Counter()
 for f in glob.glob('/workspace/master-betting/data/real_bets/2026-12-29_D29_*.json'):
  if not any(x in os.path.basename(f) for x in ['D29_OPEN_','D29_RETRY_']):continue
  for l in json.load(open(f)).get('legs') or []:
   morning[(l.get('ticker') or l.get('market_ticker'),l.get('side'))]+=1
   if l.get('player'):morning_players[norm(l['player'])]+=1
 models=pw.load_models([date(2026,12,30)])
 refs={}
 for fn in ['/workspace/master-betting/data/prewarm_pool/latest_pool.json','/workspace/master-betting/data/prewarm_pool/all_rungs/latest_pool.json']:
  try:doc=json.load(open(fn))
  except Exception:continue
  for l in doc.get('legs') or []:refs[(l.get('ticker'),l.get('side'))]=l
 blocked={}
 now=datetime.now(timezone.utc)
 for k,g in mapping.items():
  sp=k.split(':')[0];reasons=[]
  for t in g['teams']:
   team=t['displayName']
   if team in TRADE_TEAMS:reasons.append('recent roster transaction: '+team)
   for n,i in inj[sp].items():
    if i['team']!=team or not i.get('unresolved'):continue
    if n in lead.get(sp,{}).get(team,{}) or i['name'] in KEY_NHL:
     reasons.append('unresolved key player: '+i['name']+' ('+str(i['status'])+')')
  if reasons:blocked[k]=reasons
 # Add recent NHL sent-to-minors players to prop exclusions.
 moved={sp:{norm(n) for n in ns} for sp,ns in TRADED.items()}
 cbs=json.load(open(D+'cbs_transactions.json'))
 from datetime import datetime as DT
 for sp in ['NBA','NHL']:
  for r in cbs[SP[sp]]:
   try:dd=DT.strptime(r['date'],'%A, %B %d, %Y').date()
   except:continue
   if not (date(2026,12,22)<=dd<=date(2026,12,30)):continue
   if re.search('extension|extended|re-signed',r['transaction'],re.I):continue
   if re.search('called up',r['transaction'],re.I):continue
   slug=(r.get('links') or '').rstrip('/').split('/')[-1]
   if slug:moved[sp].add(norm(slug.replace('-',' ')))
   # also match roster names contained in text
   for n,rs in ros[sp].items():
    if n and len(n)>5 and n in norm(r['player']):moved[sp].add(n)

 legs=[];drops=collections.Counter();details=[]
 for series,ms in pool.items():
  sp=sport(series)
  for m in ms:
   if m.get('status') not in ('active','open'):continue
   game=sp+':'+m['event_ticker'].split('-')[1]
   g=mapping.get(game)
   if not g:
    drops['unmapped']+=1;continue
   if g['state']!='pre' or not g.get('time_valid',True) or (dt(g['start'])-now).total_seconds()<180:
    drops['started_or_imminent']+=1;continue
   prop='PROT' in series;player=None
   if prop:
    if 'designated as protected' not in (m.get('rules_secondary') or ''):
     drops['unprotected']+=1;continue
    player=(m.get('title') or '').split(':')[0].strip()
    n=norm(player)
    reason=None
    if n in inj[sp]:reason='injury: '+str(inj[sp][n]['status'])
    elif n in moved[sp]:reason='transaction'
    else:
     rr=ros.get(sp,{}).get(n,[])
     team_names={t['displayName'] for t in g['teams']}
     good=[r for r in rr if r['team'] in team_names and str(r['status']).lower()=='active']
     if not good:reason='not active on current game roster'
     else:
      suffix=m['ticker'].split('-')[2] if len(m['ticker'].split('-'))>2 else ''
      gcode=m['event_ticker'].split('-')[1][7:]
      # Player ticker begins with Kalshi team code; infer allowed prefixes from roster is handled below.
    if not reason and any(t['displayName'] in {'Golden State Warriors','Washington Wizards'} for t in g['teams']):
     reason='same-day blockbuster trade'
    if reason:
     drops[reason.split(':')[0]]+=1;details.append(dict(player=player,ticker=m['ticker'],reason=reason));continue
   elif game in blocked:
    drops['game uncertainty']+=1;continue

   for side in ['yes','no']:
    try:
     ask=float(m[side+'_ask_dollars']);bid=float(m[side+'_bid_dollars'])
    except (KeyError,TypeError,ValueError):continue
    if ask<.90-1e-9 or ask>.985:continue
    if bid<.88-1e-9 or ask-bid>.04001:
     drops['wide_or_weak_bid']+=1;continue
    if series.endswith('GAME') and side=='no':
     # Use the opponent's YES moneyline instead; avoids redundant duplicate markets.
     pass
    l=dict(ticker=m['ticker'],market_ticker=m['ticker'],event_ticker=m['event_ticker'],side=side,side_ask=ask,side_bid=bid,
      title=m.get('yes_sub_title') if side=='yes' else 'NO: '+str(m.get('yes_sub_title')),
      series=series,sport=sp,game=game,game_key=game,player=player,morning=(m['ticker'],side) in morning,
      start_utc=g['start'],espn_id=g['id'],game_name=g['name'],model_floor=.90)
    mp=None
    if prop:
     tail=m['ticker'].split('-')[-1]
     try:l['rung']=float(tail)
     except:l['rung']=m.get('floor_strike')
     modelleg=dict(l);modelleg['title']=m.get('title')
     try:pr=pw.model_prob_for_prop(modelleg,models)
     except Exception as e:
      raise
     if pr:
      mp=pr['model_p'] if side=='yes' else round(1-pr['model_p'],4)
      l.update(model_p=mp,model_source=pr.get('model_source'),model_generated=pr.get('model_generated'))
      if pr.get('projected_minutes') is not None:
       l['projected_minutes']=pr['projected_minutes']
       if float(pr['projected_minutes'] or 0)<15:
        drops['low projected minutes']+=1;continue
    ref=refs.get((m['ticker'],side))
    if ref:
     if ref.get('model_p') is not None:
      mp=float(ref['model_p']) if mp is None else min(mp,float(ref['model_p']))
      l['model_p']=mp
     if ref.get('sharp_p') is not None:l['sharp_p']=ref['sharp_p']
    if mp is not None and (float(m[side+'_ask_dollars'])>mp+1e-9 or mp<.90):
     drops['model disagreement']+=1;continue
    if l.get('sharp_p') is not None and float(l['sharp_p'])<.86:
     drops['sharp disagreement']+=1;continue
    if sp=='NHL':
     l['goalies']={t['abbreviation']:dict(name=gs.get(t['displayName'],{}).get('goalie'),status=gs.get(t['displayName'],{}).get('status')) for t in g['teams']}
    legs.append(l)
 # Remove equivalent moneyline duplicates: keep YES.
 yes_ml={l['game']:l for l in legs if l['series'].endswith('GAME') and l['side']=='yes'}
 json.dump(dict(legs=legs,blocked_team_games=blocked,drops=dict(drops),details=details,
   injuries=inj),open(D+'candidates.json','w'),indent=1)
 print('legs',len(legs),'drops',drops)
 print('blocked',json.dumps(blocked,indent=1))
 by=collections.defaultdict(list)
 for l in legs:by[l['game']].append(l)
 print('games',len(by),collections.Counter(k.split(':')[0] for k in by))
 print('series',collections.Counter((l['series'],l['side']) for l in legs))
 print('nonmorning',sum(not l['morning'] for l in legs),'modeled',sum('model_p' in l for l in legs))
 for k,v in sorted(by.items()):
  print(k,len(v),'min',min(l['side_ask'] for l in v),'fresh',sum(not l['morning'] for l in v),'fresh min',min([l['side_ask'] for l in v if not l['morning']],default=None))
 print('goalies')
 for t,v in gs.items():print(t,v['goalie'],v['status'],v['save'])
if __name__=='__main__':main()

"""Finalize Nov 13 Dabble 16: re-fetch board + ESPN injuries + scoreboards, re-verify each chosen leg (same line, side offered,
two-sided, pregame), write immutable slip JSON/MD. BUILD ONLY; no wager."""
import json,math,sys,subprocess,urllib.request,os
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
R='/workspace/master-betting'; sys.path.insert(0,R)
from feeds import dabble_board as db
from research.codex_nov5_spec_alts.score_spec import key
PT=ZoneInfo('America/Los_Angeles')
PICK=[('Mikal Bridges','threes'),('Desmond Bane','steals'),('Jalen Johnson','steals'),('James Harden','steals'),('Davion Mitchell','threes'),
      ('Fred VanVleet','steals'),('Keyonte George','threes'),('Zeev Buium','goals'),('Vladislav Gavrikov','goals'),('Max Sasson','goals'),
      ('Dylan Harper','steals'),('Reid Schaefer','goals'),('Marc Gatcomb','goals'),('Nic Dowd','goals'),('Isaac Wilson','pass_tds'),('Brook Lopez','threes')]
X=json.load(open('pool16.json'))
sel=[]
for n,s in PICK:
    c=sorted([x for x in X if x['player']==n and x['stat']==s],key=lambda x:-x['p_est']); assert c,(n,s); sel.append(c[0])
# fresh board
db.CODES.update(cbb=('CBB',),cfb=('CFB',))
b=db.fetch(('nba','nhl','cfb')); json.dump(b,open('board_final.json','w'))
rows={r['market_id']:r for r in b['rows']}
def get(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
sb={}
for lg,p in (('nba','basketball/nba'),('nhl','hockey/nhl'),('cfb','football/college-football')):
    for e in get(f'https://site.api.espn.com/apis/site/v2/sports/{p}/scoreboard?dates=20261113'+('&groups=80&limit=400' if lg=='cfb' else ''))['events']:
        sb[(lg,e['id'])]=e
inj={}
for lg,p in (('nba','basketball/nba'),('nhl','hockey/nhl')):
    for t in get(f'https://site.api.espn.com/apis/site/v2/sports/{p}/injuries').get('injuries',[]):
        for i in t.get('injuries',[]): inj[(lg,key(i['athlete']['displayName']))]=i.get('status')
def norm(s): return s.lower().replace('los angeles','la').replace(' at ',' @ ')
now=datetime.now(PT); legs=[]; problems=[]
for c in sel:
    r=rows.get(c['market_id'])
    if not r: problems.append((c['player'],'market gone')); continue
    side_ok=r['over'] if c['side']=='More' else r['under']
    if float(r['line'])!=c['line'] or not side_ok or not(r['over'] and r['under']): problems.append((c['player'],'line/side changed',r['line'],r['over'],r['under']))
    dec=r['over_price'] if c['side']=='More' else r['under_price']
    io,iu=1/r['over_price'],1/r['under_price']; dn=io/(io+iu); dn=dn if c['side']=='More' else 1-dn
    ev=[e for (lg,i),e in sb.items() if lg==c['league'] and all(w in norm(e['name']) for w in [norm(c['game']).split(' @ ')[0].split()[-1],norm(c['game']).split(' @ ')[1].split()[-1]])]
    if len(ev)!=1: problems.append((c['player'],'event map',len(ev))); continue
    e=ev[0]; st=e['status']['type']['name']
    if st!='STATUS_SCHEDULED': problems.append((c['player'],'status',st))
    istat=inj.get((c['league'],key(c['player'])))
    if istat: problems.append((c['player'],'ESPN injury',istat))
    mk=[v for v in (dn,c['kalshi_mid_p']) if v is not None]; mm=sum(mk)/len(mk)
    m=c['model_p']; pe=(m+mm)/2 if m is not None else mm-(0 if c['kalshi_mid_p'] is not None else .01)
    if m is not None and any(m-v>=.08 for v in mk): problems.append((c['player'],'gap>=8 after refresh'))
    amer=lambda d:(round((d-1)*100) if d>=2 else round(-100/(d-1)))
    import dabble_payouts as dp
    oth=r['under_price'] if c['side']=='More' else r['over_price']
    t=dp.leg_tier(amer(dec),amer(oth))
    legs.append(dict(player=c['player'],team=c['team'],league=c['league'],market='PROP:player_'+c['stat'],line=c['line'],side=c['side'].lower(),
        selection='over' if c['side']=='More' else 'under',game=c['game'],event_id=e['id'],espn_status_at_delivery=st,start_utc=c['start_utc'],start_pt=c['start_pt'],
        model_p=m,model_label=('cal_blend_v1 platt on production v3 pmf — gate live=False, SPECULATIVE diagnostic' if m is not None else 'no model pmf for this stat/league (market-only leg)'),
        market_p=round(mm,4),kalshi_mid_p=c['kalshi_mid_p'],kalshi_ticker=c['kalshi_ticker'],kalshi_bid_ask=c['kalshi_bid_ask'],dabble_novig_p=round(dn,4),
        p_est=round(pe,4),p_est_rule='mean(model, market_mean) if model else market_mean (-1pt if Dabble-only)',dabble_decimal_at_delivery=dec,
        dabble_board=dict(status='on',detail=f"public reference: {c['line']:g} {c['side']} @ {dec}; US app unverified",fetched_at=b['fetched_at'],fixture_id=r['fixture_id'],
            market_id=r['market_id'],selection_id=r['over_selection_id' if c['side']=='More' else 'under_selection_id'],price_id=r['over_price_id' if c['side']=='More' else 'under_price_id']),
        injury_at_delivery=istat or 'not on ESPN injury list',proj_min=c.get('proj_min'),second_in_game=sum(1 for l in legs if l['game']==c['game'])>0,
        market_only=m is None,app_multiplier='unverified (public API exposes no boost/shield)',inferred_multiplier=t['multiplier'],inferred_multiplier_status=t['status'],
        probability_label='speculative_uncalibrated'))
print('problems',problems)
json.dump(dict(legs=legs,problems=problems,board_fetched_at=b['fetched_at'],at=now.isoformat()),open('final.json','w'),indent=1)
for l in sorted(legs,key=lambda l:(l['start_utc'],l['game'])): print(l['start_pt'],l['game'][:30],l['player'],l['team'],l['side'],l['line'],l['market'],'m',l['model_p'],'d',l['dabble_novig_p'],'k',l['kalshi_mid_p'],'pe',l['p_est'],l['dabble_decimal_at_delivery'],l['inferred_multiplier'],l['event_id'])
print('joint pe',math.prod(l['p_est'] for l in legs),'joint mkt',math.prod(l['market_p'] for l in legs),'joint dabble',math.prod(l['dabble_novig_p'] for l in legs),
      'mult prod',math.prod(l['inferred_multiplier'] or float('nan') for l in legs))

import json,re
M=json.load(open('mkts.json')); D=json.load(open('/workspace/master-betting/data/predictions/nfl_2026-11-29_v4.json'))
G=json.load(open('/workspace/master-betting/data/predictions/games_2026-11-29.json'))['games']
def norm(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' ii','')).strip()
SER={'KXNFLRECYDS':'player_reception_yds','KXNFLRSHYDS':'player_rush_yds','KXNFLREC':'player_receptions','KXNFLPASSYDS':'player_pass_yds'}
EV={'NELAC':'2026_12_NE_LAC','WASARI':'2026_12_WAS_ARI','SEASF':'2026_12_SEA_SF'}
PL={}
for k,v in D['players'].items(): PL[(norm(v['display']),v['event_id'])]=v
C=[]
for m in M:
    if m['status']!='active': continue
    ser,evc=m['event_ticker'].split('-')[0],m['event_ticker'].split('-')[1][7:]
    ya=float(m['yes_ask_dollars']); 
    if ser in SER:
        name=m['yes_sub_title'].split(':')[0]; v=PL.get((norm(name),EV[evc]))
        if not v or SER[ser] not in v['markets']: continue
        mk=v['markets'][SER[ser]]; q=mk.get('quantiles')
        if not q: continue
        line=m['floor_strike']
        p=sum(1 for x in q if x>line)/len(q)
        C.append(dict(t=m['ticker'],ev=m['event_ticker'],ser=ser,game=evc,player=name,team=v['team'],line=line,side='yes',ask=ya,bid=float(m['yes_bid_dollars']),model_p=round(p,3),flags=mk.get('flags'),inj=(((mk.get('inputs') or {}).get('current_injuries') or {}).get('own') or {}).get('status')))
    elif ser=='KXNFLGAME':
        g=[x for x in G if x['league']=='NFL' and evc==x['away_abbr'].replace('WSH','WAS')+x['home_abbr']]
        if not g: continue
        g=g[0]; team=m['ticker'].split('-')[-1]; p=g['p_home_win'] if team==g['home_abbr'] else 1-g['p_home_win']
        C.append(dict(t=m['ticker'],ev=m['event_ticker'],ser=ser,game=evc,player=team+' ML',team=team,line=None,side='yes',ask=ya,bid=float(m['yes_bid_dollars']),model_p=round(p,3)))
json.dump(C,open('pool.json','w'),indent=0)
C=[c for c in C if 0.5<=c['ask']<=0.93 and c['model_p']>=0.6]
C.sort(key=lambda c:-(c['model_p']-c['ask']))
for c in C[:70]: print(c['game'],c['player'],c['ser'][4:],c['line'],'ask',c['ask'],'bid',c['bid'],'p',c['model_p'],c.get('inj'),c.get('flags'))

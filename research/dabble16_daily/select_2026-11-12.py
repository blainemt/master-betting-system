"""Nov 12 Dabble16 selection. mkt = mean(Kalshi same-strike mid, Dabble two-sided no-vig) where present.
Eligible: model>=0.58, mkt>=0.58, model-mkt in [-0.05,0.10) (model supports side, not a 10pp+ outlier), no PRA, no injury/minutes flags.
Rank by 0.5*model+0.5*mkt. 1 player once; <=1 points prop per team; pass 1: one leg per game; pass 2: second leg in a game only if
different team AND different stat family than the first leg there. Read-only."""
import json, collections, sys
L='/workspace/master-betting/research/live_snipe/nov12_dabble16'
C=json.load(open(L+'/cands.json'))['cands']
EXCL=set(sys.argv[1:])  # player names to exclude after verification
for c in C:
    ms=[v for v in (c['kalshi_mid_p'],c['dabble_novig_p']) if v is not None]
    c['mkt_p']=round(sum(ms)/len(ms),4) if ms else None
    c['score']=None if c['model_p'] is None or c['mkt_p'] is None else round(.5*c['model_p']+.5*c['mkt_p'],4)
def elig(c): return (c['score'] is not None and c['player'] not in EXCL and not c['injury_flag'] and not c['minutes_flag'] and c['stat']!='points_rebounds_assists'
    and c['model_p']>=.58 and c['mkt_p']>=.58 and -.05<=c['model_p']-c['mkt_p']<.10)
E=sorted([c for c in C if elig(c)],key=lambda c:-c['score'])
pick=[];pp=set();ptsteam=set();g=collections.defaultdict(list)
def can(c):
    if c['player'] in pp: return False
    if c['stat']=='points' and (c['league'],c['team']) in ptsteam: return False
    return True
for c in E:
    if len(pick)>=16: break
    if g[c['game']] or not can(c): continue
    pick.append(c);pp.add(c['player']);g[c['game']].append(c)
    if c['stat']=='points': ptsteam.add((c['league'],c['team']))
for c in E:
    if len(pick)>=16: break
    if not can(c) or len(g[c['game']])!=1: continue
    f=g[c['game']][0]
    if f['team']==c['team'] or f['stat']==c['stat']: continue
    c=dict(c,second_in_game=True); pick.append(c);pp.add(c['player']);g[c['game']].append(c)
    if c['stat']=='points': ptsteam.add((c['league'],c['team']))
pick.sort(key=lambda c:(c['start_utc'],c['game'],-c['score']))
json.dump(pick,open(L+'/pick.json','w'),indent=1)
j=1;jm=1
for c in pick: j*=c['mkt_p']; jm*=c['model_p']; print(c['start_pt'],c['game'][:32],'|',c['player'],c['team'],c['side'],c['line'],c['stat'],'m',c['model_p'],'k',c['kalshi_mid_p'],'dnv',c['dabble_novig_p'],c['board_decimal'],c.get('second_in_game',''))
print(len(pick),'joint mkt indep',j,'model',jm, 'eligible',len(E))

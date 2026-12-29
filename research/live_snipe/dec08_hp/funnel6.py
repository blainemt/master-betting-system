"""DRY funnel for Grok Bot 4:49 (GATE3 0.78, CAP_SINCE 16:30, tip>=18:15). No RFQ."""
import json,collections,glob,os,math
from datetime import datetime
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles'); CS=os.environ.get('CAP_SINCE','16:30'); MINTIP=os.environ.get('MINTIP_PT','18:15')
XPL=[x.strip() for x in os.environ.get('EXPLAYERS','').split(',') if x.strip()]
SHARE=collections.Counter(); used_from={}
for f in glob.glob('placed_*.json'):
    p=json.load(open(f)); t=str(p.get('ts_pt') or '')
    if len(t)>=16 and t[11:16]>=CS:
        SHARE.update({l['ticker'] for l in p['legs']}); used_from[f]=t
L=[]
for f,lg in (('pool.json',None),('cbbpool.json','cbb')):
    P=json.load(open(f)); Ls=P if isinstance(P,list) else next(v for v in P.values() if isinstance(v,list))
    for x in Ls:
        tp=datetime.fromisoformat(x['tip']).astimezone(PT).strftime('%H:%M')
        if tp<MINTIP: continue
        s=lg or x.get('sport') or ('nhl' if 'NHL' in x['ev'] else 'nba')
        L.append((s,x,tp))
print('tickets counted for 3-use cap:',used_from)
D=collections.Counter(); K=[]
def st(x,*ks): return ' '.join(str(x.get(k) or '') for k in ks).lower()
for s,x,tp in L:
    side=x.get('bet_side') or x.get('side'); ask=float(x['ask'])
    ser=x['ev'].split('-')[0]
    pre=x.get('p_cal') if s=='cbb' else x.get('p_adj')
    txt=st(x,'title','yes_sub','player','teams','t')
    if pre is None: D['no model p']+=1; continue
    if ask<0.78: D['ask<0.78']+=1; continue
    if pre<ask-0.03: D['model<ask-0.03']+=1; continue
    if pre>=ask+0.05: D['model>=ask+0.05']+=1; continue
    if s=='nhl' and 'PTS' in ser and side=='no': D['NHL points-NO (no TOI)']+=1; continue
    if s=='cbb' and ser=='KXNCAAMBTOTAL' and side=='yes' and ask<0.90: D['CBB over ask<0.90']+=1; continue
    if 'mem' in txt and side=='yes' and s=='nba' and 'memphis' in txt: D['MEM YES']+=1; continue
    if any(n in txt for n in XPL): D['player exclude (injury/MEM Q/drops)']+=1; continue
    K.append(dict(sport=s,t=x['t'],side=side,ask=ask,pre=pre,ser=ser,game=x['game'],tp=tp,
        lad=(s,x['game'],ser,x.get('player') if s!='cbb' else ('tot' if 'TOTAL' in ser else 'st')),txt=txt[:90]))
print('candidate rows (tip>=%s, before gate):'%MINTIP,len(L),'| drops',dict(D))
print('PASSING before caps:',len(K),collections.Counter((k['sport'],k['game']) for k in K))
G=collections.defaultdict(list)
for k in K: G[k['lad']].append(k)
lad=[max(g,key=lambda k:(round(k['pre'],3),k['ask'])) for g in G.values()]
print('after one-rung-per-ladder:',len(lad))
cap3=[k for k in lad if SHARE[k['t']]<3]
print('after 3-use cap:',len(cap3))
# selection: avoid CBB same-game over/over; keep NCAAB dependency: at most one total-over per game
cap3.sort(key=lambda k:((k['sport']=='cbb' and k['ser']=='KXNCAAMBTOTAL' and k['side']=='yes'),-k['ask']))
sel=[]; prod=1.0; cbb_over=collections.Counter()
seen_over=set()
for k in cap3:
    if k['sport']=='cbb' and 'TOTAL' in k['ser']:
        if k['game'] in seen_over: continue
        seen_over.add(k['game'])
    sel.append(k); prod*=k['ask']
print('BEST build legs',len(sel),'posted %.1f'%(1/prod))
for k in sel: print('  %-4s %-6s %-22s %-30s %-3s %.2f / %.3f'%(k['sport'],k['tp'],k['game'],k['t'].split('-',1)[1][:30],k['side'],k['ask'],k['pre']))

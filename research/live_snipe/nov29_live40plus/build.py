import json,re,glob,sys
M=json.load(open('mkts.json')); E=json.load(open('espn_live.json'))
DF=json.load(open('/workspace/master-betting/data/predictions/nfl_2026-11-29_v4.json'))['players']
DB=json.load(open('/workspace/master-betting/data/predictions/nba_2026-11-29.json'))['players']
def norm(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' iv','').replace(' ii','')).strip()
EXIST=set()
for f in glob.glob('/workspace/master-betting/data/real_bets/*'):
    if re.search('5AOAI5H44|Q4EMWO2IV|RNC7HEQYA|P4V5EZTML|IL252Q3NP|HAK3LIMOW|JWY7KIOGN|FHQDTPEJR',f): EXIST|=set(re.findall(r'KX[A-Z0-9]+-26NOV29[A-Z0-9\-]+',open(f).read()))
NFLS={'KXNFLRECYDS':('player_reception_yds','receiving','YDS'),'KXNFLRSHYDS':('player_rush_yds','rushing','YDS'),'KXNFLREC':('player_receptions','receiving','REC'),'KXNFLPASSYDS':('player_pass_yds','passing','YDS')}
NBAS={'KXNBAPTS':('player_points','PTS'),'KXNBAREB':('player_rebounds','REB'),'KXNBAAST':('player_assists','AST'),'KXNBA3PT':('player_threes','3PT')}
EVF={'NELAC':'2026_12_NE_LAC','WASARI':'2026_12_WAS_ARI','SEASF':'2026_12_SEA_SF'}
FP={(norm(v['display']),v['event_id']):v for v in DF.values()}
BP={}
for v in DB.values(): BP.setdefault(norm(v['display']),v)
C=[]
for m in M:
    if m['status']!='active': continue
    ser,g=m['event_ticker'].split('-')[0],m['event_ticker'].split('-')[1][7:]
    if g not in E['games'] or E['games'][g]['state']!='in': continue
    name=m['yes_sub_title'].split(':')[0].strip(); line=m['floor_strike']
    BX={norm(n):(n,v) for n,v in E['games'][g]['players'].items()}
    bx=BX.get(norm(name))
    if not bx: continue
    if ser in NFLS:
        mk,cat,col=NFLS[ser]; v=FP.get((norm(name),EVF[g]))
        if not v or mk not in v['markets'] or not v['markets'][mk].get('quantiles'): continue
        if cat not in bx[1]: continue   # role in this stat not confirmed
        cur=float(bx[1][cat].get(col) or 0); q=v['markets'][mk]['quantiles']
        pk=sum(1 for x in q if x>line)/len(q); pc=sum(1 for x in q if x>=cur)/len(q) if cur>0 else 1.0
        p=1.0 if cur>line else (pk/pc if pc>0 else 0)
        pre=pk; k=int(line+0.5)
    elif ser in NBAS:
        mk,col=NBAS[ser]; v=BP.get(norm(name))
        if not v or mk not in v['markets'] or not v['markets'][mk].get('pmf'): continue
        d=bx[1]
        if d.get('didNotPlay') or float(d.get('MIN') or 0)<=0: continue
        cur=float(str(d.get(col,'0')).split('-')[0] or 0); pmf=v['markets'][mk]['pmf']; k=int(line+0.5)
        pre=sum(pmf[k:]); pc=sum(pmf[int(cur):]) if cur>0 else 1.0
        p=1.0 if cur>=k else (pre/pc if pc>0 else 0)
    else: continue
    C.append(dict(t=m['ticker'],ev=m['event_ticker'],ser=ser,game=g,player=bx[0],line=k,side='yes',ask=float(m['yes_ask_dollars']),bid=float(m['yes_bid_dollars']),cur=cur,model_p_live=round(min(p,1),3),model_p_pre=round(pre,3),hit=cur>=k,exist=m['ticker'] in EXIST))
json.dump(C,open('pool.json','w'),indent=0)
from collections import Counter
ok=[c for c in C if c['ask']<=0.99 and c['ask']>=0.5]
print(len(C),'exist',sum(c['exist'] for c in C),'hit',sum(c['hit'] for c in C))
for th in (0.75,0.8,0.9): print(th,Counter(c['game'] for c in ok if c['model_p_live']>=th and not c['hit'] and c['bid']>=c['ask']-0.08))

# C5 (Oct 29 ~8:30 PM PT): LIVE leg pricing. Live model from ESPN box (score, clock, player stats, minutes, fouls, TOI)
# + pregame book anchors; final P = 0.5*live model + 0.5*Kalshi live mid. Keep P>=0.80 and model>=0.78.
import sys,json,math,re,sqlite3,unicodedata
from scipy.stats import poisson,nbinom,norm,skellam
MK=[m for m in json.load(open('/tmp/c5_mk.json')) if m['status']=='active']
B=json.load(open('/tmp/c5_box.json'))
c=sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro',uri=True)
def nm(s): return re.sub(r'[^a-z]','',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower())
def imp(a): return -a/(100-a) if a<0 else 100/(a+100)
# pregame anchors: P(over 0.5) for nhl props; nba line (median) per player/stat
PRE={}
for lg,mkt,pl,book,sel,line,price in c.execute("""SELECT league,market,player,book,selection,line,price FROM quotes WHERE fetched_at>='2026-10-29T14:00' AND fetched_at<'2026-10-30T02:00'
   AND league IN ('nhl','nba') AND market LIKE 'PROP:%' AND book IN ('Pinnacle','DraftKings','FanDuel') AND selection IN ('over','under') ORDER BY fetched_at"""):
    PRE.setdefault((lg,mkt,nm(pl),line),{}).setdefault(book,{})[sel]=price
def p_over(lg,mkt,pl,line):
    q=PRE.get((lg,mkt,nm(pl),line)); ps=[]
    if not q: return None
    for b,d in q.items():
        if 'over' in d and 'under' in d: o,u=imp(d['over']),imp(d['under']); ps.append(o/(o+u))
        elif 'over' in d: ps.append(imp(d['over'])/1.07)
    return sum(ps)/len(ps) if ps else None
def nba_line(pl,mkt):
    ls=[(l,p_over('nba',mkt,pl,l)) for (lg,m,p,l) in PRE if lg=='nba' and m==mkt and p==nm(pl)]
    ls=[x for x in ls if x[1] is not None]
    if not ls: return None
    l,po=min(ls,key=lambda x:abs(x[1]-.5)); return l+0.5*(po-.5)*4  # rough median
def clk(s): m,sec=(s.split(':')+['0'])[:2]; return int(m)+float(sec)/60
PL={}
for g,b in B.items():
    for p in b['players']: PL[(g,nm(p['name']))]=p
def game_state(g):
    b=B[g]; p=b['period']; cl=clk(b['clock'])
    if g=='MEMPOR': el=(p-1)*12+(12-cl); return dict(el=el,rem=max(48-el,0),sc=b['score'])
    rem=(3-p)*20+cl if p<=3 else cl; return dict(el=60-rem,rem=rem,sc=b['score'])
NBAK={'KXNBAPTS':('points','PROP:player_points',2.2),'KXNBAREB':('rebounds','PROP:player_rebounds',1.4),'KXNBAAST':('assists','PROP:player_assists',1.5),
      'KXNBA3PT':('3pm','PROP:player_threes',1.3),'KXNBASTL':('steals','PROP:player_steals',1.2),'KXNBABLK':('blocks','PROP:player_blocks',1.3)}
NHLK={'KXNHLGOAL':('goals','PROP:player_goals'),'KXNHLPTS':('pts','PROP:player_points'),'KXNHLAST':('assists','PROP:player_assists')}
def nbstat(p,k):
    s=p['stats']
    if k=='3pm': return int(s['threePointFieldGoalsMade-threePointFieldGoalsAttempted'].split('-')[0])
    return int(s[k])
rows=[]
for m in MK:
    g=m['game']; gs=game_state(g); ser=m['series']; mid_y=(m['ya']+m['yb'])/2
    if m['ya']<=0 or m['ya']>=0.995 and m['yb']>=0.98: continue
    cands=[]  # (side, model P(side), desc, player)
    if ser in NBAK or ser in NHLK:
        who,fl=m['sub'].rsplit(':',1); fl=int(fl.strip().rstrip('+')); p=PL.get((g,nm(who)))
        if not p or p.get('didNotPlay') or p.get('ejected') or not p['stats']: continue
        if ser in NBAK:
            k,mkt,disp=NBAK[ser]; cur=nbstat(p,k); mins=int(p['stats']['minutes'] or 0); pf=int(p['stats']['fouls'] or 0)
            if mins<4: continue
            need=fl-cur
            if need<=0: continue
            frac=gs['rem']/max(gs['el'],1); rmin=min(mins*frac, 40-mins) * (0.6 if pf>=5 else 0.85 if pf>=4 else 1.0)
            ln=nba_line(who,mkt); full=min(mins*48/max(gs['el'],1),40)
            r0=(ln/full) if ln else cur/mins
            r=(cur+r0*12)/(mins+12); lam=max(r*rmin,1e-6)
            n=lam/(disp-1); pp=n/(n+lam)  # NB mean lam var lam*disp
            if k=='points': py=1-nbinom.cdf(need-1,n,pp)
            else: py=1-nbinom.cdf(need-1,n,pp)
            info=f"{who} {k} {cur} in {mins}m pf{pf}, need {need} more, proj+{lam:.1f}"
        else:
            k,mkt=NHLK[ser]; s=p['stats']; cur=int(s.get('goals',0)) if k=='goals' else int(s.get('assists',0)) if k=='assists' else int(s.get('goals',0))+int(s.get('assists',0))
            toi=clk(s.get('timeOnIce','0:00'))
            if p['pos']=='G' or toi<max(3,0.2*gs['el']): continue
            need=fl-cur
            if need<=0: continue
            po=p_over('nhl',mkt,who,0.5)
            if po is None: continue
            lam=-math.log(1-po)*gs['rem']/60*1.05
            py=1-poisson.cdf(need-1,lam); info=f"{who} {k} {cur}, TOI {toi:.1f}, need {need}, pregame P(1+) {po:.2f}, lam_rem {lam:.2f}"
        cands=[('yes',py,info,who),('no',1-py,info,who)]
    elif ser=='KXNBATOTAL':
        tot=sum(int(v) for v in gs['sc'].values()); L=m['floor_strike']
        cen=231.5; sd=18*math.sqrt(gs['rem']/48)  # live center = Kalshi live median, sd from remaining time
        py=1-norm.cdf((L-cen)/sd); info=f"total {tot} now, {gs['rem']:.1f}m left, line {L}"
        cands=[('yes',py,info,None),('no',1-py,info,None)]
    elif ser in('KXNHLTOTAL',):
        tot=sum(int(v) for v in gs['sc'].values()); L=m['floor_strike']; lam=6.2*gs['rem']/60*1.08
        py=1-poisson.cdf(math.floor(L)-tot,lam) if L>=tot else 1.0
        info=f"goals {tot} now, {gs['rem']:.1f}m left, line {L}"; cands=[('yes',py,info,None),('no',1-py,info,None)]
    elif ser in('KXNHLGAME','KXNHLSPREAD'):
        sc=gs['sc']; lam=3.1*gs['rem']/60; tm=m['ticker'].split('-')[-1]; team=re.sub(r'\d','',tm); oth=[t for t in sc if t!=team]
        if not oth or team not in sc: continue
        lead=int(sc[team])-int(sc[oth[0]])
        if ser=='KXNHLGAME': py=skellam.sf(-lead,lam,lam)+0.5*skellam.pmf(-lead,lam,lam)  # P(final margin>0) + half of ties
        else: X=int(re.sub(r'\D','',tm)); py=skellam.sf(X-1-lead,lam,lam)  # wins by >= X
        info=f"{team} lead {lead}, {gs['rem']:.1f}m left"; cands=[('yes',py,info,None),('no',1-py,info,None)]
    else: continue
    for side,pm,info,who in cands:
        ask=m['ya'] if side=='yes' else m['na']; bid=m['yb'] if side=='yes' else m['nb']
        illiq = ser in NHLK and (bid<=0 or ask-bid>0.06)
        if illiq:
            # NHL prop book is a placeholder (e.g. 0.06/0.95): no live market signal; use live model only, stricter gate, fair=model
            if side!='no' or pm<0.82: continue
            mid=pm; P=pm; ask=round(pm,4)
        else:
            if ask<=0 or ask>0.97 or bid<=0 or ask-bid>0.06: continue
            mid=(ask+bid)/2; P=0.5*pm+0.5*mid
        if P>=0.80 and pm>=0.78:
            rows.append(dict(illiq=ser in NHLK and (bid<=0 or (m['ya'] if side=='yes' else m['na'])-bid>0.06),ticker=m['ticker'],event=m['event'],game=g,league=m['league'],series=ser,side=side,desc=f"{side.upper()} {m['sub']}",player=who,ask=ask,bid=bid,mid=mid,model_live=pm,cal=P,info=info))
json.dump(rows,open('/tmp/c5_cands.json','w'),indent=1)
import collections; print(len(rows),collections.Counter((r['series'],r['side']) for r in rows))
for r in sorted(rows,key=lambda r:r['ask'])[:400]: print(f"{r['game']:7}{r['desc'][:38]:40}ask {r['ask']:.2f} mid {r['mid']:.3f} live {r['model_live']:.3f} P {r['cal']:.3f} | {r['info']}")

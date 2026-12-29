if __name__ == '__main__':
    raise SystemExit('Retired uncalibrated live model. Use python3 -m research.live_snipe.rebuild_live --help (review-only PBP model).')
import json,math,re,sys
sys.path.insert(0,'../k3');exec(open('../k3/place_live.py').read().split('from datetime')[0])
import urllib.request
d=json.load(urllib.request.urlopen('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard'))
ab={'GS':'GSW','LAL':'LAL','LAC':'LAC','MIA':'MIA','TOR':'TOR','PHX':'PHX'}
G={}
for e in d['events']:
    if e['status']['type']['state']!='in': continue
    c=e['competitions'][0];st=e['status'];per=st['period'];clk=st.get('clock',0)
    rem=max(0,(4-per)*12+clk/60) if per<=4 else clk/60
    sc={ab.get(t['team']['abbreviation'],t['team']['abbreviation']):int(t['score']) for t in c['competitors']}
    home=[ab.get(t['team']['abbreviation'],t['team']['abbreviation']) for t in c['competitors'] if t['homeAway']=='home'][0]
    away=[k for k in sc if k!=home][0]
    played=48-rem if per<=4 else 48
    G[away+home]=dict(sc=sc,rem=rem,home=home,away=away,pace=(sum(sc.values())/max(played,1)),detail=st['type']['shortDetail'])
Phi=lambda x:0.5*(1+math.erf(x/math.sqrt(2)))
out=[]
for s in ['KXNBAGAME','KXNBASPREAD','KXNBATOTAL']:
    st,r=req('GET',f'/trade-api/v2/markets?series_ticker={s}&status=open&limit=500')
    for m in r.get('markets',[]):
        mm=re.match(r'.*-26NOV02([A-Z]{6})',m['event_ticker'])
        if not mm or mm.group(1) not in G: continue
        g=G[mm.group(1)];rem=g['rem']
        sd=max(0.5,1.75*math.sqrt(max(rem,0.1)))  # margin sd
        sdt=max(0.5,1.9*math.sqrt(max(rem,0.1)))
        ask=float(m.get('yes_ask_dollars') or 0);sub=m.get('yes_sub_title','')
        team=m['ticker'].split('-')[-1]
        if s=='KXNBAGAME':
            other=g['away'] if team==g['home'] else g['home']
            mg=g['sc'][team]-g['sc'][other]+(1.0 if team==g['home'] else -1.0)*rem/48
            p=Phi((mg)/sd);leg=f'{team} wins'
        elif s=='KXNBASPREAD':
            t=re.match(r'([A-Z]+?)(\d+)$',team);tm,k=t.group(1),int(t.group(2))
            if tm not in g['sc']: continue
            other=g['away'] if tm==g['home'] else g['home']
            mg=g['sc'][tm]-g['sc'][other];p=Phi((mg-(k-0.5))/sd);leg=f'{tm} wins by {k}+';team=tm
        else:
            k=int(team);cur=sum(g['sc'].values());mu=cur+g['pace']*0.97*rem
            p=1-Phi((k-0.5-mu)/sdt);leg=f'Total {k}+';team=''
        out.append(dict(ticker=m['ticker'],event=m['event_ticker'],player='GAME:'+m['event_ticker']+':'+s,team=team,game=g['away']+' @ '+g['home'],leg=leg,p=p,price=ask,ask_now=ask,rem=rem,live=True,start_utc='2099'))
json.dump(out,open('gl_cands.json','w'),indent=1)
for g,v in G.items(): print(g,v['detail'],v['sc'],round(v['rem'],1))
for c in sorted(out,key=lambda c:-c['p']):
    if 0.6<=c['ask_now']<=0.96 and c['p']>=0.75: print(c['game'],c['leg'],round(c['p'],3),c['ask_now'])

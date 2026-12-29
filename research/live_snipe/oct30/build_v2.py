# Oct 30 v2: 8-leg Kalshi/DK options at ~3x/5x/10x posted payout, one leg per game, maximizing our Model hit chance.
# Candidates: YES 'k+' floors (Model>=0.60; exp min>=28; |spread|<=10.5; assist floors only if >=93% [90-93% band overrated];
# Model >= ask - 0.02 i.e. not overpriced) and NO on threes/assists floors (= unders; the types that held up OOS),
# require Book-NB anchor with |incumbent - Book-NB| < 15pp; NO price = 1 - yes_bid, NO model = 1 - Model. Injury soft gate, pregame. Kalshi price is never a Model input.
import json,math,sys
from datetime import datetime,timezone
src=sys.argv[1]; d=json.load(open(src)); now=datetime.now(timezone.utc)
C={}
for r in d['all_list_a_rows']:
    if not r.get('injury_soft_ok') or r.get('injury_blocked') or datetime.fromisoformat(r['start_utc'])<=now+__import__('datetime').timedelta(minutes=5): continue
    if r.get('league')!='nba' or (r.get('emin') or 0)<28: continue
    if r.get('spread') is not None and abs(r['spread'])>10.5: continue
    # model-vs-book disagreement >=15pp was mostly model error (Oct 29 audit): require a book anchor and agreement
    if r.get('book_nb') is None or abs(r.get('model_incumbent',r['model'])-r['book_nb'])>=.15: continue
    m=r['model']; base=dict(game=r['game'],event_id=r['event_id'],start_pt=r['start_pt'],player=r['player'],ticker=r['ticker'],event='-'.join(r['ticker'].split('-')[:2]),fetched_at=r['fetched_at'],emin=r.get('emin'),stat=r['stat'],k=r['k'])
    a=r.get('yes_ask'); b=r.get('yes_bid')
    if a and .05<a<.99 and m>=.60 and m>=a-.02 and not (r['stat']=='assists' and m<.93):
        C.setdefault(r['event_id'],[]).append(dict(base,side='yes',leg=f"{r['strike']}",p=m,price=a))
    if b and r['stat'] in ('threes','assists') and .02<b<.95:
        pn=1-b; mn=1-m
        if mn>=.60 and mn>=pn-.02:
            C.setdefault(r['event_id'],[]).append(dict(base,side='no',leg=f"UNDER {r['k']} {r['stat']} (NO on {r['strike']})",p=mn,price=pn))
games=list(C)
def best(target,n=8,step=0.005):
    # DP over games: choose exactly n games, one leg each; maximize sum log p with sum log(1/price) >= log(target)
    T=math.log(target); S={(0,0):(0.0,[])}
    for g in games:
        N=dict(S)
        for (cnt,bk),(lp,legs) in S.items():
            if cnt>=n: continue
            for c in C[g]:
                nb=min(bk+int(-math.log(c['price'])/step),int(math.ceil(T/step)))
                key=(cnt+1,nb); val=lp+math.log(c['p'])
                if key not in N or N[key][0]<val: N[key]=(val,legs+[c])
        S=N
    ok=[(v,l) for (cnt,bk),(v,l) in S.items() if cnt==n and math.prod(1/x['price'] for x in l)>=target*0.97]
    if not ok: return None
    v,l=max(ok,key=lambda t:t[0])
    pa=math.prod(x['price'] for x in l)
    return dict(target=target,n=len(l),prod_ask=pa,posted_mult=1/pa,min_accept_mult=0.8/pa,joint_model=math.exp(v),payout_250=2.5/pa,payout_150=1.5/pa,stake=1.5,
                legs=[dict(ticker=x['ticker'],event=x['event'],side=x['side'],player=x['player'],game=x['game'],start_pt=x['start_pt'],leg=x['leg'],model=round(x['p'],4),ask=x['price'],quote_fetched_at=x['fetched_at']) for x in sorted(l,key=lambda x:x['start_pt'])])
out={}
for t in (3,5,10):
    o=best(t); out[f'{t}x']=o
    if o:
        print(f"== ~{t}x: posted {o['posted_mult']:.2f}x, Model hit {o['joint_model']*100:.1f}%, EV@posted {(o['joint_model']*o['posted_mult']-1)*100:+.0f}%")
        for l in o['legs']: print('   ',l['game'],l['start_pt'],l['player'],l['leg'],l['side'],'%.1f%%'%(l['model']*100),'%.0fc'%(l['ask']*100))
json.dump(dict(built_at=now.isoformat(),source=src,games=len(games),options=out),open('options_v2.json','w'),indent=1)
print('games',len(games),{g:len(v) for g,v in C.items()})

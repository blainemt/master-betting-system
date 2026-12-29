# Oct 30 ~3:08 PM PT DRAFT ONLY: 3rd DK YES-only slip, 150-300x (Blaine [pt448u]; parent steer: pays most of the three). Places nothing.
# Extends bet3.py pool: YES props down to Model>=0.45 (still Model>=ask-0.02, no points, assists only >=93%, same emin/spread/book/injury gates),
# + one near-50/50 spread per game and moneylines at Kalshi mid (no edge claimed; DK availability unverified).
import sys,json,math
_s=open('bet3.py').read(); exec(_s[:_s.rfind('R={}')])
pool={g:list(v) for g,v in C3.items()}
have={(c['ticker'],c['side']) for v in pool.values() for c in v}
for r in rows:
    m=Q.get(r['ticker']); 
    if not m or m.get('status')!='active' or r['player'] in ban|EXCL or r['stat']=='points' or r['stat']=='assists': continue
    ya=float(m.get('yes_ask_dollars') or 0); p=r['model']
    if (r['ticker'],'yes') in have or not (.30<ya<.99) or p<.45 or p<ya-.02: continue
    pool.setdefault(r['game'],[]).append(dict(game=r['game'],start_pt=r['start_pt'],start_utc=r['start_utc'],player=r['player'],ticker=r['ticker'],event='-'.join(r['ticker'].split('-')[:2]),stat=r['stat'],k=r['k'],book_nb=r['book_nb'],side='yes',leg=r['strike'],p=p,price=ya))
ref={c['game']:c for v in C.values() for c in v}
inv={v:k for k,v in gm.items()}
for s in ['KXNBAGAME','KXNBASPREAD']:
    st,j=req('GET',f'/trade-api/v2/markets?series_ticker={s}&status=open&limit=1000')
    best={}
    for m in j.get('markets',[]):
        if '26OCT30' not in m['ticker']: continue
        ev=m['ticker'].split('-')[1]; game=gm.get(ev[7:]); 
        if not game or game not in ref: continue
        ya=float(m['yes_ask_dollars'] or 0); yb=float(m['yes_bid_dollars'] or 0)
        if not (.25<ya<.75) or ya-yb>.03: continue
        c=dict(game=game,start_pt=ref[game]['start_pt'],start_utc=ref[game]['start_utc'],player=f'{game} side',ticker=m['ticker'],event=ev,stat='ml' if s=='KXNBAGAME' else 'spread',k='',book_nb=(ya+yb)/2,side='yes',leg=m.get('yes_sub_title') or m['ticker'],p=(ya+yb)/2,price=ya)
        if s=='KXNBAGAME': pool.setdefault(game,[]).append(c)
        else:
            if abs(ya-.5)<abs(best.get(game,{'price':9})['price']-.5): best[game]=c
    for c in best.values(): pool.setdefault(c['game'],[]).append(c)
print('pool',sum(map(len,pool.values())))
for g,v in pool.items():
    for c in v: print('  ',g,c['player'],c['leg'],round(c['p'],3),c['price'])
R={}
for lo,hi in [(150,300),(120,150)]:
    for K in (1,2,4,8):
        R[f'b3b_{lo}_{hi}_K{K}']=summ(f'b3b_{lo}_{hi}_K{K}',solve(pool,lo,hi,K))
json.dump(dict(R=R),open('bet3b.json','w'),indent=1)
for k,o in R.items():
    if not o: continue
    print(k,round(o['mult'],1),round(o['joint_model']*100,3),o['overlap_placed'])
    for l in o['legs']: print('  ',l['start_pt'],l['game'],l['player'],l['leg'],l['model'],l['price'],l['ticker'])

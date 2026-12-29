import kq,json
P='/trade-api/v2'; H='/workspace/master-betting/research/live_snipe/dec16_live/'
G=['26DEC16LALMIN','26DEC16SJVGK','26DEC16VANANA','26DEC16NYICOL','26DEC16MEMTEX','26DEC16SOUORE','26DEC16LTTROY']
SER=['KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNBASPREAD','KXNBATOTAL','KXNBAGAME','KXNHLPTS','KXNHLSOG','KXNHLGAME','KXNHLTOTAL','KXNHLSPREAD','KXNHLGOAL','KXNHLAST','KXNCAAMBSPREAD','KXNCAAMBTOTAL','KXNCAAMBGAME']
M=[]
for s in SER:
    for g in G:
        st,j=kq.req('GET',P+'/markets?event_ticker=%s-%s&limit=1000'%(s,g))
        if st==200: M+=[m for m in j.get('markets',[]) if m.get('status') in ('active','open')]
print('mkts',len(M))
C=[]
PS=('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS','KXNHLSOG','KXNHLGOAL','KXNHLAST')
for m in M:
    g=m['event_ticker'].split('-')[1]; t=m['ticker']; ser=t.split('-')[0]
    for sd in ('no','yes'):
        if ser.endswith('GAME') and sd=='no': continue
        a=float(m.get(sd+'_ask_dollars') or 0); b=float(m.get(sd+'_bid_dollars') or 0)
        mid=(a+b)/2.0
        if b>=0.80 and mid>=0.82 and 0.80<=a<=0.94 and a-b<=0.08:
            key='-'.join(t.split('-')[:-1]) if ser in PS else ser+'|'+g
            C.append(dict(t=t,ev=m['event_ticker'],side=sd,ask=a,bid=b,g=g,ser=ser,key=key,title=m.get('title','')[:70],sub=m.get('yes_sub_title','')[:50]))
json.dump(C,open(H+'cands.json','w')); print('cands',len(C))

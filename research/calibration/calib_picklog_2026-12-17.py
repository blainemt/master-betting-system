import sqlite3,pandas as pd,numpy as np
c=sqlite3.connect('file:data/master.db?mode=ro',uri=True,timeout=60)
mx=list(c.execute('select max(id) from pick_log'))[0][0]
df=pd.read_sql(f"""select id,shown_at,league,player,market,selection,line,venue,venue_implied,model_prob,cal_p,market_nv,result,start_utc,leg_key from pick_log where id>{mx-250000} and venue in ('Dabble','Kalshi') and result in ('win','loss')""",c)
df['start']=pd.to_datetime(df.start_utc,utc=True,errors='coerce'); df['shown']=pd.to_datetime(df.shown_at,utc=True,errors='coerce')
df=df[df.shown<df.start]
df['d']=df.start.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
df=df.sort_values(['shown','id']).drop_duplicates(['venue','leg_key'],keep='first')
df['y']=(df.result=='win').astype(int)
df=df[df.model_prob.notna()]
print('range',df.d.min(),df.d.max(),len(df))
W={'yday':('2026-12-16','2026-12-16'),'7d':('2026-12-10','2026-12-16'),'30d':('2026-11-17','2026-12-16')}
bins=[0,.5,.6,.65,.7,.75,.8,.85,.9,1.01]
for w,(a,b) in W.items():
    x=df[(df.d>=a)&(df.d<=b)]
    print('==',w,'n',len(x),'min date',x.d.min() if len(x) else None)
    for (v,lg),g in x.groupby(['venue','league']):
        if len(g)<30: continue
        print('  ',v,lg,'n',len(g),'hit %.1f model %.1f'%(100*g.y.mean(),100*g.model_prob.mean()),'nv %.1f (n %d)'%(100*g.market_nv.mean(),g.market_nv.notna().sum()) if g.market_nv.notna().any() else '')
        g=g.assign(b=pd.cut(g.model_prob,bins,right=False))
        for bb,h in g.groupby('b',observed=True):
            if len(h)>=20 and bb.left>=0.6: print('     band',bb,'n',len(h),'hit %.1f model %.1f gap %+.1f'%(100*h.y.mean(),100*h.model_prob.mean(),100*(h.y.mean()-h.model_prob.mean())))

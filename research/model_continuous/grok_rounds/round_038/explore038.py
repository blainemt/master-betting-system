# EXPLORATORY (post-hoc): where the 3-game 500x PAIRTRIM hits come from
import pandas as pd
t=pd.read_csv('tickets.csv'); s=t[(t.build=='G3')&(t.band==500)]
for arm in ['BASE','PAIR','PAIRTRIM']:
    x=s[s.arm==arm]; print(arm,'hits by date',x[x.hit==1].groupby('date').size().to_dict(),'| built by date (Nov 18)',int((x.date=='2026-11-18').sum()))
x=s[(s.arm=='PAIRTRIM')]; print('PAIRTRIM built dates',x.date.nunique(),'tickets/date median',int(x.groupby('date').size().median()))
y=x[x.date=='2026-11-18']; print('Nov 18 PAIRTRIM tickets',len(y),'hit rate %.3f'%y.hit.mean(),'| other dates hit rate %.4f n %d'%(x[x.date!='2026-11-18'].hit.mean(),(x.date!='2026-11-18').sum()))

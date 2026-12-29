# EXPLORATORY (post-hoc): hits by date per arm; is Nov 9 reachable at 2-game 250x?
import pandas as pd
t=pd.read_csv('tickets.csv')
for b,band in (('G2',250),('G3',500)):
    for arm in ('BASE','PAIR','PAIRHI','PAIRLO'):
        s=t[(t.build==b)&(t.band==band)&(t.arm==arm)]
        print(b,band,arm,'hits by date',s[s.hit==1].groupby('date').size().to_dict(),'| Nov 9 built',int((s.date=='2026-11-09').sum()))

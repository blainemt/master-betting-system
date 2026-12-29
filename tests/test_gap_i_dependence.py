import numpy as np
import pandas as pd
import pytest
from parlay_lab.dependence import bvnorm
from parlay_lab.walkforward_dependence import walkforward_pairs,score


def test_copula_frechet_bounds_and_independence():
 p=np.array([.1,.5,.9]);q=np.array([.2,.5,.95])
 assert bvnorm(p,q,0)==pytest.approx(p*q)
 for rho in [-.5,.4,.9]:
  joint=bvnorm(p,q,rho)
  assert np.all(joint>=np.maximum(0,p+q-1)-1e-6)
  assert np.all(joint<=np.minimum(p,q)+1e-6)
 assert bvnorm(.5,.5,.5)==pytest.approx(1/3,abs=1e-8)


def test_walkforward_fit_cannot_see_same_date_or_future_labels():
 rows=[dict(family='nba:points',game_id=str(i),date='2026-10-20' if i<20 else '2026-10-21',p1=.7,p2=.6,y1=int(i%3!=0),y2=int(i%4!=0)) for i in range(25)]
 d=pd.DataFrame(rows);a,fits=walkforward_pairs(d)
 assert a.loc[:19,'candidate'].isna().all()
 assert len(fits)==1 and fits[0]['train_max_date']=='2026-10-20'
 d.loc[20:,'y1']=1-d.loc[20:,'y1'];b,_=walkforward_pairs(d)
 assert a.loc[20:,'candidate'].to_numpy()==pytest.approx(b.loc[20:,'candidate'].to_numpy())
 assert score(a)['games']==5

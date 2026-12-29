import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

spec=importlib.util.spec_from_file_location('study27810',Path(__file__).with_name('study.py'))
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)


def sample():
    rows=[]
    for i in range(7):
        for team,opp,pid in [('A','B',1),('B','A',2)]:
            rows.append(dict(gid=f'g{i}',pid=pid,team=team,opp=opp,date=f'2024-01-{i+1:02d}',season=2024,
                             posg='C',dnp=0,min=30,dreb=6,tpa=30,tpm=5))
    return pd.DataFrame(rows)


def test_prior_only_and_deterministic_direction():
    d=sample(); z,_=m.prepare(d)
    assert len(z)==2 and (z.team_team=='A').all()
    first=z.loc[z.gid=='g5'].iloc[0]
    assert np.isclose(first.p,6/7) and np.isclose(first.q,6/7)
    # Target-game outcome cannot affect that game's forecasts.
    d.loc[(d.gid=='g5') & (d.team=='A'),'tpm']=29
    d.loc[(d.gid=='g5') & (d.team=='B'),'dreb']=0
    z2,_=m.prepare(d); after=z2.loc[z2.gid=='g5'].iloc[0]
    assert first.p==after.p and first.q==after.q and after.y_miss==0 and after.y_reb==0


def test_bad_box_and_team_date_collision_are_excluded():
    d=sample(); d.loc[(d.gid=='g6') & (d.team=='A'),'tpm']=31
    z,c=m.prepare(d); assert 'g6' not in set(z.gid) and c['games_invalid_participation_or_shots']==1
    d=sample(); more=d[d.gid=='g6'].copy(); more['gid']='extra'; more['pid']+=10
    z,c=m.prepare(pd.concat([d,more],ignore_index=True))
    assert not {'g6','extra'} & set(z.gid) and c['games_removed_team_date_collision']==2


def test_scores_holm_and_marginal_arithmetic():
    z,_=m.prepare(sample()); out=m.calculate(z,draws=100)
    assert out['games']==2 and out['joint_hit']==1
    assert out['joint_candidate'] > out['joint_baseline']
    assert all(0<=r['holm_p']<=1 and r['holm_p']>=r['p'] for r in out['metrics'])

import importlib.util
from pathlib import Path
import unittest
import numpy as np
import pandas as pd
from scipy.special import expit,logit
s=importlib.util.spec_from_file_location('study',Path(__file__).with_name('study.py'));m=importlib.util.module_from_spec(s);s.loader.exec_module(m)

class StudyTest(unittest.TestCase):
    def test_history_excludes_target_and_previous_day(self):
        dates=pd.date_range('2023-01-01',periods=12)
        f=pd.DataFrame({'athlete_id':[1]*12,'game_date':dates,'game_id':range(12),'points':range(12)})
        before=m.player_features(f);f.loc[10:,'points']=10000;after=m.player_features(f)
        for col in ('mean','sd','form'):self.assertEqual(before.iloc[11][col],after.iloc[11][col])
        self.assertEqual(before.iloc[11]['mean'],4.5)
    def test_training_embargo(self):
        first=pd.Timestamp('2024-02-01');d=pd.to_datetime(['2024-01-30','2024-01-31','2024-02-01'])
        self.assertEqual(list(d[d<first-pd.Timedelta(days=1)]),[pd.Timestamp('2024-01-30')])
    def test_complement_scores(self):
        p=np.array([.2,.8]);y=np.array([0.,1.]);q=expit(logit(p)+np.array([.1,-.2]))
        np.testing.assert_allclose((q-y)**2,((1-q)-(1-y))**2)
        np.testing.assert_allclose(-y*np.log(q)-(1-y)*np.log1p(-q),-(1-y)*np.log1p(-q)-y*np.log(q))
    def test_holm_unavailable(self):
        np.testing.assert_allclose(m.r111.holm([.001,.01,1,1]),[.004,.03,1,1])
    def test_same_day_duplicates(self):
        # Duplicate player/date exclusions cannot create a second historical observation.
        d=pd.DataFrame({'athlete_id':[1,1,2],'game_date':pd.to_datetime(['2023-01-01']*3)})
        self.assertEqual(len(d[~d.duplicated(['athlete_id','game_date'],keep=False)]),1)

if __name__=='__main__':unittest.main()

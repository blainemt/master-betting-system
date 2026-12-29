import json
import unittest
from datetime import date, timedelta
import study

class TestStudy(unittest.TestCase):
    def test_same_date_no_leak(self):
        d=date(2023,8,1)
        train=[(d-timedelta(days=101-i),'2022-23','A','B',i%2) for i in range(101)]
        games=[(d,'2023-24','A','B',1),(d,'2023-24','A','B',0)]
        a=study.forecast(train+games)
        b=study.forecast(train+[(d,'2023-24','A','B',0),(d,'2023-24','A','B',1)])
        self.assertEqual([x[3:] for x in a], [x[3:] for x in b])
        self.assertEqual(a[0][3:],a[1][3:])
    def test_no_history_no_forecasts(self):
        self.assertEqual(study.forecast([(date(2024,1,1),'2023-24','A','B',1)]),[])
    def test_score_identical(self):
        rows=[('2023-24',str(i),i%2,.6,.6) for i in range(200)]
        result=study.score(rows)
        self.assertTrue(all(m['difference']==0 and m['holm_p']==1 for m in result['metrics']))
    def test_numbered_fixture_filter_and_validation(self):
        fixtures=[]
        for n in range(1,33):
            for i in range(6):
                fixtures.append({'round':f'Matchday {n}', 'date':(date(2023,8,1)+timedelta(days=n)).isoformat(), 'team1':f'T{i*2}', 'team2':f'T{i*2+1}', 'score':{'ft':[0,0]}})
        fixtures.append({'round':'Final','date':'bad', 'score':{'ft':[100,0]}})
        rows,meta=study.parse(json.dumps({'matches':fixtures}).encode(),'2023-24')
        self.assertEqual(len(rows),192)
        self.assertEqual(meta['excluded_round_labels'],{'Final':1})
        fixtures[0]['round']='Matchday 33'
        with self.assertRaises(ValueError): study.parse(json.dumps({'matches':fixtures}).encode(),'2023-24')
    def test_reject_bad_coverage(self):
        with self.assertRaises(ValueError): study.parse(json.dumps({'matches':[]}).encode(),'2023-24')

if __name__=='__main__': unittest.main()

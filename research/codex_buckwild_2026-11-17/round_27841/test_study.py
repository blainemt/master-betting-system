import copy
import unittest
import numpy as np
import study


def payload(year, game_id, score='82', typ=2):
    return {'events':[{'id':game_id, 'season':{'year':year,'type':typ}, 'date':f'{year}-06-01T12:00Z', 'competitions':[{'status':{'type':{'completed':True}},'competitors':[{'homeAway':'home','team':{'id':'A'},'score':score},{'homeAway':'away','team':{'id':'B'},'score':'79'}]}]}]}

class Tests(unittest.TestCase):
    def test_parse_valid_duplicate_invalid(self):
        xs={y:payload(y,str(y)) for y in range(2022,2026)}
        games, _ = study.parse_sources(xs,min_games=1)
        self.assertEqual(len(games),4)
        bad=copy.deepcopy(xs); bad[2024]['events'][0]['competitions'][0]['competitors'][0]['score']='82.5'
        with self.assertRaises(ValueError): study.parse_sources(bad,min_games=1)
        bad=copy.deepcopy(xs); dup=copy.deepcopy(bad[2024]['events'][0]); dup['competitions'][0]['competitors'][0]['score']='83'; bad[2024]['events'].append(dup)
        with self.assertRaises(ValueError): study.parse_sources(bad,min_games=1)
    def test_no_same_date_or_future_leak(self):
        games=[]
        for y in range(2022,2026):
            for d in range(1,13):
                games.append((f'{y}-{d}',y,f'{y}-06-{d:02d}','A','B',150+d*d))
        base=study.forecasts(games,min_residuals=2)
        edited=list(games); edited.append(('extra',2024,'2024-06-10','A','B',260))
        edited=[(*r[:5], 290) if r[0]=='2024-10' else r for r in edited]
        again=study.forecasts(edited,min_residuals=2)
        left={r[0]:r for r in base}; right={r[0]:r for r in again}
        for key in ('2024-10','2024-09','2023-12'):
            if key in left:
                self.assertEqual(left[key][4:],right[key][4:])
    def test_score_arithmetic_and_holm(self):
        rows=[(str(i),2024 if i%2 else 2025,'date',i%2,.4,.6) for i in range(100)]
        result=study.score(rows,draws=200,seed=9)
        self.assertEqual(result['n_games'],100)
        self.assertAlmostEqual(result['metrics'][0]['baseline'],.26)
        self.assertAlmostEqual(result['metrics'][0]['candidate'],.26)
        self.assertTrue(all(0<=x['holm_p']<=1 for x in result['metrics']))
        self.assertEqual(result,study.score(rows,draws=200,seed=9))
        with self.assertRaises(ValueError):study.score(rows+[rows[0]],draws=200)

if __name__=='__main__':unittest.main()

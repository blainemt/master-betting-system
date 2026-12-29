import unittest
from datetime import date
import study

def game(gid, week, day, home, away, ot=False, yh=1, ya=0):
    return {'id':gid,'season':2024,'week':week,'day':date.fromisoformat(day),
            'home':home,'away':away,'ot':ot,'y':{home:yh,away:ya}}

class TestStudy(unittest.TestCase):
    def test_previous_overtime_and_smoothing(self):
        rows=study.features([game('1',1,'2024-09-01','A','B',True),game('2',2,'2024-09-08','A','B')])
        self.assertEqual([r['ot'] for r in rows],[1,1])
        self.assertAlmostEqual(rows[0]['x'][2],3.5/6)
        self.assertAlmostEqual(rows[1]['x'][2],2.5/6)
    def test_no_same_week_leak(self):
        with self.assertRaises(ValueError):
            study.features([game('1',1,'2024-09-01','A','B'),game('2',1,'2024-09-02','A','C')])
    def test_season_resets(self):
        g=game('1',1,'2024-09-01','A','B'); h=game('2',2,'2024-09-08','A','B'); h['season']=2025
        self.assertEqual(study.features([g,h]),[])
    def test_holm(self):
        self.assertEqual(study.holm([.01,.04]),[.02,.04])
    def test_coverage_guard(self):
        with self.assertRaises(ValueError): study.score([])

if __name__ == '__main__': unittest.main()

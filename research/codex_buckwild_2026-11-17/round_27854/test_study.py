import importlib.util, pathlib, unittest
p=pathlib.Path(__file__).with_name('study.py')
spec=importlib.util.spec_from_file_location('study',p); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
class TestStudy(unittest.TestCase):
    def test_date_isolation_and_frechet(self):
        rows=[]
        for i in range(110):
            rows.append((str(i),2023,f'2023-01-{1+i//5:02}', 'A','B',True,i%2==0))
        target=('x',2024,'2024-01-01','A','B',True,True)
        same=('y',2024,'2024-01-01','A','B',False,False)
        a=m.predictions(rows+[target]); b=m.predictions(rows+[same,target])
        self.assertEqual(a[0][4:],b[1][4:]); self.assertTrue(0<=a[0][5]<=1)
    def test_reject_unexpected_type(self):
        payloads={y:{'events':[]} for y in range(2022,2026)}
        payloads[2022]['events']=[{'season':{'year':2022,'type':2},'competitions':[{'type':{'id':'99','abbreviation':'X'}}]}]
        with self.assertRaisesRegex(ValueError,'unexpected'): m.parse(payloads)
    def test_score_arithmetic(self):
        rows=[(str(i),2024,'2024-01-01',i%2,.5,.5) for i in range(100)]
        result=m.score(rows)
        for metric in result['metrics']:
            self.assertEqual(metric['difference'],0); self.assertEqual(metric['holm_p'],1)
if __name__=='__main__': unittest.main()

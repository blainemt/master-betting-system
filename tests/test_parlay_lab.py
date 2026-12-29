import unittest
import numpy as np
import pandas as pd
from scipy.special import ndtr
from scipy.stats import nbinom
from parlay_lab.data import nb_mean,alt_legs
from parlay_lab.dependence import rho_mle,bvnorm,likelihood_grid,GRID
from parlay_lab.calib import walk_forward,bh
from parlay_lab.tickets import select_tickets,joint

class ParlayLabTests(unittest.TestCase):
    def test_nb_solver(self):
        lines=np.array([.5,3.5,15.5]);p=np.array([.3,.55,.8]);a=.2
        mu=nb_mean(lines,p,a)
        np.testing.assert_allclose(nbinom.sf(np.floor(lines),1/a,1/(1+a*mu)),p,atol=1e-7)
    def test_rho(self):
        rng=np.random.default_rng(75);n=7000;rho=.35;p=rng.uniform(.3,.8,n);q=rng.uniform(.3,.8,n)
        z=rng.multivariate_normal([0,0],[[1,rho],[rho,1]],n)
        result=rho_mle(p,q,(ndtr(z[:,0])<p).astype(int),(ndtr(z[:,1])<q).astype(int))
        self.assertAlmostEqual(result,rho,delta=.07)
        np.testing.assert_allclose(bvnorm(p[:5],q[:5],0),p[:5]*q[:5])
    def test_isotonic_no_future(self):
        rng=np.random.default_rng(12);n=1200;dates=pd.to_datetime(np.repeat(['2023-01-01','2023-02-01','2023-03-01'],400))
        d=pd.DataFrame(dict(date=dates,block_start=dates,season=2022,sport='nba',market='points',kind='MAIN',p=rng.uniform(.2,.8,n),y=rng.integers(2,size=n)))
        a=walk_forward(d);d.loc[d.date==pd.Timestamp('2023-03-01'),'y']=1;b=walk_forward(d)
        np.testing.assert_allclose(a.isotonic,b.isotonic,equal_nan=True)
        ok=a.platt.notna();self.assertTrue((a.loc[ok,'train_max_date']<a.loc[ok,'date']).all());self.assertTrue(a.iloc[:400].isotonic.isna().all())
    def test_bh(self):
        np.testing.assert_allclose(bh([.01,.04,.03,.8]),[.04,.0533333333,.0533333333,.8])
    def test_tickets(self):
        d=pd.DataFrame([dict(sport='nba',pid=str(i//2),market=str(i%2),game=str(i%5),team=str(i%2),opponent=str(1-i%2),kind='MAIN',side='over',platt=.8,p=.8) for i in range(100)])
        ts=select_tickets(d,10,'C1',dabble=True);self.assertEqual(len(ts),3)
        ids=[]
        for t in ts:
            self.assertEqual(t.pid.nunique(),10);ids.extend(zip(t.pid,t.market))
        self.assertEqual(len(ids),len(set(ids)))

    def test_negative_yard_alt_is_retained(self):
        dates=pd.to_datetime(['2023-01-01']*30+['2023-02-01'])
        d=pd.DataFrame(dict(sport='nfl',market='player_rush_yds',modal=True,date=dates,block_start=dates,season=2023,line=.5,market_p=.6,actual=[-20]*4+[1]*26+[-20],game=[str(i) for i in range(31)],pid=[str(i) for i in range(31)],contract=np.arange(31)))
        legs,_=alt_legs(d)
        negative=legs[legs.line<0]
        self.assertGreater(len(negative),0)
        self.assertTrue(((negative.p>=.6)&(negative.p<=.97)).all())
        self.assertTrue((negative.y==0).all())

    def test_grid_cdf_matches_arcsine_identity(self):
        # Phi_2(0,0;rho) has a closed form independent of the quadrature code.
        p=np.array([.5]);y=np.array([1])
        for i,ll in likelihood_grid(p,p,y,y):
            exact=.25+np.arcsin(GRID[i])/(2*np.pi)
            self.assertAlmostEqual(float(np.exp(ll[0])),exact,places=10)

    def test_independent_ticket_probability_and_misses_exact(self):
        d=pd.DataFrame([dict(sport='nba',pid=str(i),market='points',game=str(i),team=str(i),opponent='other',side='over',platt=p) for i,p in enumerate([.7,.8,.9])])
        probability,misses,repaired=joint(d,{})
        self.assertAlmostEqual(probability,.7*.8*.9,places=14)
        self.assertAlmostEqual(misses.sum(),1.,places=14)
        self.assertAlmostEqual(float(misses@np.arange(4)),.6,places=14)
        self.assertFalse(repaired)

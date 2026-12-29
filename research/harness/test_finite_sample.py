"""Exact finite-population tests of the companion's statistical boundary."""
from copy import deepcopy
from fractions import Fraction
from itertools import product
import math
import unittest
from .finite_sample import NONBINARY, tail_support


def panel(sizes=(100, 100), outcomes=(1, 1), p=.95):
    return [dict(row_id=f'{b}:{i}', game_id=f'g{b}:{i}', block=str(b),
                 p=p, state='binary', y=y)
            for b, (size, y) in enumerate(zip(sizes, outcomes)) for i in range(size)]


class SupportTests(unittest.TestCase):
    def test_two_dates_cannot_certify_two_hundred_wins(self):
        r=tail_support(panel(),comparisons=10)
        self.assertFalse(r['numerical_support_gate'])
        self.assertEqual(r['concentration_effective_blocks'],2)
        self.assertEqual(r['conditional_expected_hit_lower'],0)

    def test_replicating_games_within_each_block_gives_no_precision(self):
        a=tail_support(panel((1,1)))
        b=tail_support(panel((100,100)))
        for key in ('radius','conditional_expected_hit_lower','concentration_effective_blocks'):
            self.assertEqual(a[key],b[key])

    def test_unequal_block_sizes_use_row_weighted_estimand(self):
        r=tail_support(panel((1,3),(1,0),p=.5),min_games=1)
        self.assertEqual(r['full_cohort_hit_rate'],.25)
        self.assertAlmostEqual(r['concentration_effective_blocks'],1/.625)

    def test_all_dependence_is_one_block(self):
        rows=panel()
        for row in rows: row['block']='all'
        r=tail_support(rows)
        self.assertEqual(r['concentration_effective_blocks'],1)
        self.assertFalse(r['numerical_support_gate'])

    def test_fixed_nonidentical_probabilities(self):
        rows=panel((1,3))
        rows[0]['p']=.5
        self.assertAlmostEqual(tail_support(rows)['mean_p'],(.5+3*.95)/4)

    def test_exact_coverage_with_unequal_independent_finite_support_blocks(self):
        # Each block has an arbitrary shared latent draw. Fractions make the
        # population probabilities exact; no Monte Carlo or IID row assumption.
        support=(Fraction(0),Fraction(1,3),Fraction(1))
        probabilities=(Fraction(1,5),Fraction(3,10),Fraction(1,2))
        for sizes in ((3,6,9),(9,3,6),(3,3,3)):
            true_mean=sum(v*q for v,q in zip(support,probabilities))
            for alpha in (.05,.2,.5,.8):
                failure=Fraction(0)
                for values in product(range(3),repeat=3):
                    rows=[];prob=Fraction(1)
                    for b,k in enumerate(values):
                        prob*=probabilities[k]
                        wins=int(sizes[b]*support[k])
                        for i in range(sizes[b]):
                            rows.append(dict(row_id=f'{b}:{i}',game_id=f'{b}:{i}',block=str(b),
                                             p=.9,state='binary',y=int(i<wins)))
                    r=tail_support(rows,alpha=alpha,min_games=1)
                    if r['conditional_expected_hit_lower']>float(true_mean)+1e-12:
                        failure+=prob
                self.assertLessEqual(float(failure),alpha+1e-12)

    def test_nonvacuous_exact_simultaneous_coverage_on_overlapping_checks(self):
        failures=0
        for outcomes in product((0,1),repeat=8):
            a=tail_support(panel((1,)*8,outcomes,p=.5),comparisons=2,min_games=1)
            b=tail_support(panel((1,)*8,tuple(1-y for y in outcomes),p=.5),comparisons=2,min_games=1)
            failures+=any(r['conditional_expected_hit_lower']>.5 for r in (a,b))
        self.assertEqual(failures,2)
        self.assertLessEqual(failures/256,.05)

    def test_many_independent_blocks_positive_control(self):
        r=tail_support(panel((1,)*1000,(1,)*1000),comparisons=10)
        self.assertTrue(r['numerical_support_gate'])
        self.assertGreater(r['conditional_expected_hit_lower'],.93)
        self.assertFalse(r['certified'])
        self.assertFalse(r['statistical_validity_established'])

    def test_more_checks_and_smaller_alpha_never_help(self):
        a=tail_support(panel())
        self.assertGreater(tail_support(panel(),comparisons=100)['radius'],a['radius'])
        self.assertGreater(tail_support(panel(),alpha=.01)['radius'],a['radius'])

    def test_every_nonbinary_state_retains_denominator_and_blocks_bound(self):
        for state in NONBINARY:
            rows=panel();rows[0].update(state=state,y=None)
            r=tail_support(rows)
            self.assertEqual(r['selected_n'],200)
            self.assertEqual(r['binary_n'],199)
            self.assertIsNone(r['conditional_expected_hit_lower'])
            self.assertFalse(r['numerical_support_gate'])

    def test_no_ambiguous_labels(self):
        for state,y in [('binary',None),('binary',.5),('binary',True),('void',1),('pending',0)]:
            rows=panel();rows[0].update(state=state,y=y)
            with self.assertRaises(ValueError):tail_support(rows)

    def test_missing_and_duplicate_identity_rejected(self):
        for key in ('row_id','game_id','block'):
            for value in (None,'',' '):
                rows=panel();rows[0][key]=value
                with self.assertRaises(ValueError):tail_support(rows)
        for key in ('row_id','game_id'):
            rows=panel();rows[1][key]=rows[0][key]
            with self.assertRaises(ValueError):tail_support(rows)

    def test_invalid_probabilities_and_parameters(self):
        for p in (None,True,-.01,1.01,float('nan'),float('inf'),'0.9'):
            rows=panel();rows[0]['p']=p
            with self.assertRaises(ValueError):tail_support(rows)
        for kw in ({'alpha':0},{'alpha':1},{'alpha':True},{'comparisons':0},
                   {'comparisons':1.2},{'min_games':0},{'tolerance':-1}):
            with self.assertRaises(ValueError):tail_support(panel(),**kw)

    def test_endpoint_probabilities_valid(self):
        rows=panel();rows[0]['p']=0;rows[1]['p']=1
        self.assertEqual(tail_support(rows)['selected_n'],200)

    def test_empty_cohort_has_no_bound(self):
        r=tail_support([])
        self.assertEqual(r['states'],{'binary':0})
        self.assertFalse(r['numerical_support_gate'])
        self.assertIsNone(r['radius'])

    def test_input_immutable_and_order_invariant(self):
        rows=panel();saved=deepcopy(rows)
        self.assertEqual(tail_support(rows),tail_support(reversed(rows)))
        self.assertEqual(rows,saved)

    def test_no_resolved_subset_certificate(self):
        rows=panel((1,)*1000,(1,)*1000);rows[0].update(state='pending',y=None)
        r=tail_support(rows)
        self.assertIsNone(r['full_cohort_hit_rate'])
        self.assertFalse(r['numerical_support_gate'])


if __name__=='__main__': unittest.main()

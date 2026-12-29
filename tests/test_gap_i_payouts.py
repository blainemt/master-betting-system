import itertools
import math
import pytest
from parlay_lab.payout_math import (gross_ev,hit_distribution,symmetric_break_even,
 conditional_break_even,swap_break_even,dabble_schedule,dabble_adjusted_schedule,
 dk_predictions_break_even,prizepicks_schedule,OWNER_HEDGE_16)


def test_unequal_exact_ev_matches_enumeration():
 ps=[.3,.7,.9];pay={2:1.25,3:2.5}
 brute=sum(math.prod(p if hit else 1-p for p,hit in zip(ps,bits))*pay.get(sum(bits),0) for bits in itertools.product([0,1],repeat=3))
 assert gross_ev(ps,pay)==pytest.approx(brute)
 assert sum(hit_distribution(ps))==pytest.approx(1)


@pytest.mark.parametrize('n,mode',[(n,'all_in') for n in range(2,13)]+[(n,'hedge') for n in range(3,17)])
def test_saved_symmetric_roots(n,mode):
 table=dabble_schedule(n,mode);p=symmetric_break_even(n,table)
 assert gross_ev([p]*n,table)==pytest.approx(1,abs=1e-12)
 assert conditional_break_even([p]*(n-1),table)==pytest.approx(p)


def test_owner_hedge_is_distinct_and_exact():
 p=symmetric_break_even(16,OWNER_HEDGE_16)
 assert gross_ev([p]*16,OWNER_HEDGE_16)==pytest.approx(1)
 assert dabble_schedule(16,'hedge','owner_16')!=dabble_schedule(16,'hedge')
 assert p!=pytest.approx(symmetric_break_even(16,dabble_schedule(16,'hedge')))


def test_shield_observed_and_unknown_hedge():
 assert dabble_adjusted_schedule(2,'all_in',[.6,1])=={2:2.1}
 assert dabble_adjusted_schedule(3,'all_in',[.7,1,1]) is None
 assert dabble_adjusted_schedule(16,'hedge',[.9]+[1]*15) is None
 standard={2:3};variant={2:2.1}
 assert swap_break_even([.6],.6,standard,variant)==pytest.approx(.6*3/2.1)
 assert conditional_break_even([.2],variant) is None


def test_hedge_marginal_is_not_dividing_by_multiplier():
 t={1:.5,2:3};v={1:.2,2:2.7}
 p=conditional_break_even([.7],v)
 assert gross_ev([p,.7],v)==pytest.approx(1)
 assert p!=pytest.approx(conditional_break_even([.7],t)/.9)


def test_dk_profit_boost_and_limit():
 r=dk_predictions_break_even(.5,legs=2,nba_boost=True,leagues=['nba','nba'])
 assert r['joint_break_even']==pytest.approx(1/2.2)
 assert r['symmetric_leg_break_even']==pytest.approx(math.sqrt(1/2.2))
 assert dk_predictions_break_even(.5,nba_boost=True,leagues=['nba'],boost_basis='return')['joint_break_even']==pytest.approx(.5/1.2)
 with pytest.raises(ValueError):dk_predictions_break_even(.5,legs=9)
 with pytest.raises(ValueError):dk_predictions_break_even(.5,nba_boost=True)
 with pytest.raises(ValueError):dk_predictions_break_even(.5,selections=[{'side':'no','threshold_kind':'N+'}])


def test_prizepicks_requires_adjusted_or_flex_schedule():
 assert prizepicks_schedule(6)=={6:37.5}
 assert prizepicks_schedule(6,'flex') == {6:25.,5:2.,4:.4}
 assert prizepicks_schedule(6,adjusted=True) is None
 t={4:.4,5:2,6:25}
 assert prizepicks_schedule(6,'flex',actual_payouts=t,adjusted=True)==t
 assert gross_ev([symmetric_break_even(6,t)]*6,t)==pytest.approx(1)


@pytest.mark.parametrize('p',[float('nan'),float('inf'),-1,1.1])
def test_bad_probabilities_fail(p):
 with pytest.raises(ValueError):gross_ev([p],{1:2})


def test_nonmonotone_unknown_and_impossible():
 with pytest.raises(ValueError):symmetric_break_even(2,{1:3,2:2})
 with pytest.raises(ValueError):symmetric_break_even(2,{})
 assert symmetric_break_even(2,{2:.9}) is None
 assert conditional_break_even([0],{2:3}) is None


def test_exact_public_dabble_api_and_flex_reference():
 import dabble_payouts
 from parlay_lab.payout_math import PRIZEPICKS_FLEX_REFERENCE,qualify_leg
 for n,t in PRIZEPICKS_FLEX_REFERENCE.items():
  p=symmetric_break_even(n,t)
  assert gross_ev([p]*n,t)==pytest.approx(1)
 assert qualify_leg(.99,[.99],None)['qualified'] is False
 result=dabble_payouts.exact_leg_qualification(.8,[.7],{2:2.1})
 assert result['gross_ev']==pytest.approx(.8*.7*2.1)
 assert result['qualified'] is True

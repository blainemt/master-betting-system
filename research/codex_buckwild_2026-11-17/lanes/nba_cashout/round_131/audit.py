#!/usr/bin/env python3
"""Offline synthetic contract tests only; no network, account, or sports data."""
import copy
import datetime as dt
import importlib.util
import json
import sys
sys.dont_write_bytecode = True
from decimal import Decimal, InvalidOperation
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('historical_capture', HERE.parent / 'round_59' / 'collector.py')
collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)

def timestamp(s):
    d = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
    if d.tzinfo is None:
        raise ValueError('timezone')
    return d.astimezone(dt.timezone.utc)

def number(x):
    if isinstance(x, bool):
        raise ValueError('boolean number')
    try:
        d = Decimal(str(x))
    except InvalidOperation as e:
        raise ValueError('number') from e
    if not d.is_finite():
        raise ValueError('nonfinite')
    return d

def evaluate(r):
    """Accept normalized, externally verified assertions only; no authentication here."""
    try:
        decision = timestamp(r['decision'])
        limit = number(r['max_skew_seconds'])
        if not 0 < limit <= 10:
            raise ValueError('skew limit')
        quantity = r['quantity']
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 1:
            raise ValueError('quantity')
        if r['side'] not in ('yes', 'no') or r['book_side'] != r['side']:
            raise ValueError('side')
        forecast = r['forecast']
        if forecast['external_witness_verified'] is not True:
            raise ValueError('custody')
        if not timestamp(forecast['cutoff']) <= timestamp(forecast['issued']) <= decision:
            raise ValueError('forecast time')
        if not Decimal(0) < number(forecast['q']) < Decimal(1):
            raise ValueError('forecast q')
        legs = r['legs']
        if len(legs) < 2 or len({x['ticker'] for x in legs}) != len(legs) or r['combo_ticker'] in {x['ticker'] for x in legs}:
            raise ValueError('leg identities')
        states = []
        times = [timestamp(r['book_asof']), timestamp(r['combo_asof'])]
        if r['combo_status'] != 'active':
            raise ValueError('combo status')
        for leg in legs:
            if leg['side'] not in ('yes', 'no'):
                raise ValueError('leg side')
            asof = timestamp(leg['asof'])
            times.append(asof)
            status = leg['status']
            if status == 'selected_win_final':
                if timestamp(leg['official_final_at']) > asof:
                    raise ValueError('finality time')
            elif status != 'pending':
                raise ValueError('leg status')
            states.append(status)
        if 'selected_win_final' not in states or 'pending' not in states:
            raise ValueError('not survivor')
        if any(t > decision or (decision-t).total_seconds() > float(limit) for t in times):
            raise ValueError('time freshness')
        if (max(times)-min(times)).total_seconds() > float(limit):
            raise ValueError('whole-set skew')
        if timestamp(r['settlement_at']) <= decision or r['settlement'] not in ('win', 'loss'):
            raise ValueError('settlement')
        levels = []
        for p, size in r['bids']:
            p = number(p)
            if not 0 <= p <= 1 or isinstance(size, bool) or not isinstance(size, int) or size <= 0:
                raise ValueError('book level')
            levels.append((p, size))
        if len({p for p, _ in levels}) != len(levels):
            raise ValueError('duplicate price')
        remaining = quantity
        gross = fee = stress = stress_fee = Decimal(0)
        for p, size in sorted(levels, reverse=True):
            used = min(size, remaining)
            stressed = max(Decimal(0), p - Decimal('.01'))
            gross += used*p
            fee += used*Decimal('.07')*p*(1-p)
            stress += used*stressed
            stress_fee += used*Decimal('.07')*stressed*(1-stressed)
            remaining -= used
            if remaining == 0:
                break
        if remaining:
            raise ValueError('depth')
        return {'eligible': True, 'gross': str(gross), 'fee': str(fee),
                'net': str(gross-fee), 'stress_net': str(stress-stress_fee),
                'payout': str(Decimal(quantity) if r['settlement'] == 'win' else Decimal(0))}
    except (KeyError, TypeError, ValueError, InvalidOperation, OverflowError) as e:
        return {'eligible': False, 'reason': str(e)}

def test_plan():
    plan = {'sport':'NBA','cohort_id':'fixture','first_tip_utc':'2027-10-01T18:00:00Z',
            'slots_utc':['2027-10-01T20:00:00Z'],'quantity':2,'max_skew_seconds':10,
            'roster':[{'combo_ticker':'COMBO-A','rules_reference':'fixture',
                       'legs':[{'ticker':'LEG-A','side':'yes','start_utc':'2027-10-01T18:00:00Z'},
                               {'ticker':'LEG-B','side':'no','start_utc':'2027-10-01T19:00:00Z'}]}]}
    def altered(fn):
        p=copy.deepcopy(plan); fn(p); return p
    def duplicate_leg(p): p['roster'][0]['legs'].append(copy.deepcopy(p['roster'][0]['legs'][0]))
    def self_ref(p): p['roster'][0]['legs'][0]['ticker']='COMBO-A'
    def duplicate_combo(p): p['roster'].append(copy.deepcopy(p['roster'][0]))
    cases = [
        ('valid_control',plan,True),
        ('earlier_leg',altered(lambda p:p['roster'][0]['legs'][0].update(start_utc='2027-10-01T17:00:00Z')),False),
        ('first_tip_too_early',altered(lambda p:p.update(first_tip_utc='2027-10-01T17:00:00Z')),False),
        ('duplicate_leg',altered(duplicate_leg),False),
        ('self_reference',altered(self_ref),False),
        ('duplicate_combo',altered(duplicate_combo),False),
        ('invalid_side',altered(lambda p:p['roster'][0]['legs'][0].update(side='other')),False),
        ('boolean_skew',altered(lambda p:p.update(max_skew_seconds=True)),False),
        ('zero_quantity',altered(lambda p:p.update(quantity=0)),False),
    ]
    out=[]
    for name, p, expected in cases:
        try: collector.validate_plan(p); actual=True
        except (ValueError, KeyError, TypeError): actual=False
        out.append({'case':name,'expected_accept':expected,'actual_accept':actual,'matches_study_contract':actual==expected})
    return out

def test_evaluator():
    base = {'decision':'2027-10-01T20:00:10Z','max_skew_seconds':10,'quantity':2,
            'combo_ticker':'COMBO-A','side':'yes','book_side':'yes','combo_status':'active',
            'book_asof':'2027-10-01T20:00:08Z','combo_asof':'2027-10-01T20:00:07Z',
            'forecast':{'external_witness_verified':True,'cutoff':'2027-10-01T20:00:00Z',
                        'issued':'2027-10-01T20:00:05Z','q':'.55'},
            'legs':[{'ticker':'LEG-A','side':'yes','status':'selected_win_final',
                     'official_final_at':'2027-10-01T19:59:00Z','asof':'2027-10-01T20:00:06Z'},
                    {'ticker':'LEG-B','side':'no','status':'pending','asof':'2027-10-01T20:00:06Z'}],
            'bids':[['.50',1],['.60',1]],'settlement_at':'2027-10-01T21:00:00Z','settlement':'loss'}
    def altered(fn):
        r=copy.deepcopy(base); fn(r); return r
    def all_pending(r): r['legs'][0]['status']='pending'
    def all_final(r): r['legs'][1].update(status='selected_win_final',official_final_at='2027-10-01T19:59:00Z')
    def duplicate_leg(r): r['legs'][1]['ticker']=r['legs'][0]['ticker']
    cases=[('valid',base,True),
           ('valid_no_side',altered(lambda r:r.update(side='no',book_side='no')),True),
           ('zero_price_floor',altered(lambda r:r.update(bids=[['.00',2]])),True),
           ('no_survivor',altered(all_pending),False),('no_pending',altered(all_final),False),
           ('failed_leg',altered(lambda r:r['legs'][0].update(status='selected_loss_final')),False),
           ('void_leg',altered(lambda r:r['legs'][0].update(status='void')),False),
           ('unknown_leg',altered(lambda r:r['legs'][0].update(status='unknown')),False),
           ('duplicate_leg',altered(duplicate_leg),False),
           ('self_reference',altered(lambda r:r['legs'][0].update(ticker='COMBO-A')),False),
           ('future_book',altered(lambda r:r.update(book_asof='2027-10-01T20:00:11Z')),False),
           ('old_book',altered(lambda r:r.update(book_asof='2027-10-01T19:59:59Z')),False),
           ('over_skew',altered(lambda r:r['legs'][0].update(asof='2027-10-01T19:59:59Z')),False),
           ('insufficient_depth',altered(lambda r:r.update(quantity=3)),False),
           ('unwitnessed',altered(lambda r:r['forecast'].update(external_witness_verified=False)),False),
           ('post_decision_forecast',altered(lambda r:r['forecast'].update(issued='2027-10-01T20:00:11Z')),False),
           ('pre_decision_settlement',altered(lambda r:r.update(settlement_at='2027-10-01T20:00:09Z')),False),
           ('bad_price',altered(lambda r:r.update(bids=[['NaN',2]])),False),
           ('late_finality',altered(lambda r:r['legs'][0].update(official_final_at='2027-10-01T20:00:07Z')),False),
           ('duplicate_price',altered(lambda r:r.update(bids=[['.60',1],['.60',1]])),False),
           ('unknown_side',altered(lambda r:r.update(side='other')),False),
           ('wrong_book_side',altered(lambda r:r.update(book_side='no')),False),
           ('inactive_combo',altered(lambda r:r.update(combo_status='suspended')),False),
           ('void_settlement',altered(lambda r:r.update(settlement='void')),False)]
    results=[]
    for name, r, expected in cases:
        value=evaluate(r)
        results.append({'case':name,'expected_accept':expected,'result':value,'matches':value['eligible']==expected})
    v=evaluate(base)
    arithmetic = {'gross':Decimal(v['gross'])==Decimal('1.10'),
                  'fee':Decimal(v['fee'])==Decimal('.03430'),
                  'net':Decimal(v['net'])==Decimal('1.06570'),
                  'stress_net':Decimal(v['stress_net'])==Decimal('1.045574'),
                  'loss_payout':Decimal(v['payout'])==0,
                  'zero_stress_floor':Decimal(evaluate(altered(lambda r:r.update(bids=[['.00',2]])))['stress_net'])==0,
                  'win_payout':Decimal(evaluate(altered(lambda r:r.update(settlement='win')))['payout'])==2}
    return results, arithmetic

if __name__=='__main__':
    plans=test_plan(); cases, arithmetic=test_evaluator()
    result={'plan_cases':plans,'evaluator_cases':cases,'arithmetic_checks':arithmetic,
            'scope':'Synthetic offline checks only; not economic observations.'}
    (HERE/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'plan_cases':len(plans),'plan_contract_mismatches':sum(not x['matches_study_contract'] for x in plans),
                      'evaluator_cases':len(cases),'evaluator_passes':sum(x['matches'] for x in cases),
                      'arithmetic':arithmetic},sort_keys=True))

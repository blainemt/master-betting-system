"""Safety and inference regression checks for the paper-only research pipeline."""
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import fee, fdr, public_get, wilson
from analyze import settlement
from detect import contract, validate
from parlay import build, ticket


def leg(i=0,now=1800000000.):
    at=datetime.fromtimestamp(now,timezone.utc).isoformat()
    receipt=dict(server_date=format_datetime(datetime.fromtimestamp(now,timezone.utc)),cache_age='0')
    return dict(ticker=f'KXNBAPTS-27JAN15AWYHOM-HOMPLAYER{i}-20',event='KXNBAPTS-27JAN15AWYHOM',
        game_key=f'nba:{i}',game=f'A{i} @ H{i}',side='yes',p=.9,price=.5,qualified=True,
        status='active',depth=100,settlement_boundary_verified=True,quote_at=at,state_at=at,
        quote_receipt=receipt,state_receipt=receipt,state='pre',triggers=['test'],
        start_utc=datetime.fromtimestamp(now+3600,timezone.utc).isoformat())


def policy():
    return dict(certified_triggers=['test'],tests=[dict(trigger='test',representative_games_n=150,
        representative_games_wilson95=[.86,.98],by_q85=.01,economics={'0.05':{'roi':.3}})])


def test_wilson_and_empty_cells():
    assert wilson(0,0)==[None,None]
    lo,hi=wilson(85,100)
    assert lo==pytest.approx(.76716,abs=1e-4)
    assert hi==pytest.approx(.90694,abs=1e-4)
    assert fdr([.01,.04,1])==pytest.approx([.03,.06,1])
    assert all(a>=b for a,b in zip(fdr([.01,.04,1],True),fdr([.01,.04,1])))


def test_fees_round_at_quantity_level():
    assert fee(.5,1)==.02
    assert fee(.5,100)==.0175
    assert fee(.5,1,.14)==.04


@pytest.mark.parametrize('value',[.5,.43])
def test_scalar_is_not_binary_yes(value):
    assert settlement(dict(status='finalized',result='yes',settlement_value_dollars=value)) is None
    assert settlement(dict(status='active',result='yes')) is None
    assert settlement(dict(status='finalized',result='no',settlement_value_dollars='0'))==0


@pytest.mark.parametrize('url',[
    'https://api.elections.kalshi.com/trade-api/v2/portfolio/orders',
    'https://api.elections.kalshi.com/trade-api/v2/communications/rfqs',
    'https://attacker.invalid/trade-api/v2/markets',
    'http://api.elections.kalshi.com/trade-api/v2/markets'])
def test_public_client_rejects_non_market_urls_without_network(url):
    with pytest.raises(ValueError):public_get(url)


def test_unknown_certification_cannot_qualify():
    row=validate(leg(),dict(certified_triggers=['test']),1800000000.)
    assert not row['qualified']
    assert 'trigger_has_no_OOS_coinflip_certification' in row['rejections']
    assert not row['order_ready']


@pytest.mark.parametrize('change,reason',[
    ({'depth':0},'insufficient_displayed_depth'),
    ({'quote_at':'2099-01-01T00:00:00Z'},'quote_at_missing_stale_or_future'),
    ({'quote_at':'2000-01-01T00:00:00Z'},'quote_at_missing_stale_or_future'),
    ({'model_stale_after_news':True},'model_predates_material_news'),
    ({'state':'post'},'game_finished'),
    ({'state':'in'},'live_prefix_or_priors_unverified')])
def test_freshness_and_news_reject(change,reason):
    r=leg();r.update(change)
    out=validate(r,policy(),1800000000.)
    assert not out['qualified'] and reason in out['rejections']


def test_one_game_across_prop_series_and_payout_math():
    rows=[leg(i) for i in range(10)]
    duplicate=dict(rows[0],ticker='KXNBAREB-27JAN15AWYHOM-HOMPLAYER0-4')
    ts=build(rows+[duplicate],min_multiplier=1)
    assert ts and all(len({r['game_key'] for r in t['legs']})==len(t['legs']) for t in ts)
    t=ticket(rows)
    assert t['posted_multiplier']==1024
    assert t['joint_model']==pytest.approx(.9**10)
    assert t['frechet_lower']==pytest.approx(0)
    assert t['multiplier_after_fees']<819.2
    assert t['paper_only'] and not t['order_ready'] and t['execution_quote'] is None


def test_no_padding_or_fake_tickets():
    assert build([leg(i) for i in range(3)])==[]
    with pytest.raises(ValueError):ticket([leg(0)]*4)


def test_contract_requires_exact_game_and_boundary():
    state=dict(key='27JAN15AWYHOM',event_id='1',league='nba',state='pre',start_utc='2027-01-16T00:00Z',
        state_at='2027-01-15T20:00Z',teams={'home':dict(abbr='HOM',name='Home'), 'away':dict(abbr='AWY',name='Away')})
    m=dict(ticker='KXNBAPTS-27JAN15AWYHOM-HOMPLAYER0-20',yes_ask_dollars='.5',yes_sub_title='Player: 20+',
        strike_type='greater',floor_strike=19.5,event_ticker='KXNBAPTS-27JAN15AWYHOM')
    assert contract(m,state)['line']==19.5
    with pytest.raises(ValueError):contract(dict(m,floor_strike=20),state)
    with pytest.raises(ValueError):contract(dict(m,ticker=m['ticker'].replace('AWYHOM','AWYBAD')),state)

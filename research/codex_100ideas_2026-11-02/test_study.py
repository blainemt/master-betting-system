"""Research-contract tests: timing, true comparisons and promotion safety."""
from datetime import datetime, timezone
from pathlib import Path
import sys
import json
import numpy as np
import pytest

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1])]
from lab import metrics, losses, interval, read_rows, wilson
from extract import matching_quote
from experiments import calibrate, features
from combos import build
from games import probabilities, panel
import rejected_runtime


def fixture_row(**changes):
    return dict(id=1,sport='nba',event='a',event_id='a',player='Example Player',player_key='example player',
        market='player_points',side='over',selection='over',line=20.5,venue='Dabble',p=.65,q=.65,y=1,
        market_p=.5,cost=None,issued='2026-10-30T16:00:00+00:00',start='2026-10-31T00:00:00+00:00',
        graded='2026-10-31T04:00:00+00:00',day='2026-10-30',flags=[],n_books=2,
        history_n=20,quote_age_minutes=1,kind='prop') | changes


def test_catalog_exact_count_and_distinct_tasks():
    ideas=json.loads((HERE/'ideas.json').read_text())
    assert len(ideas)==2500
    assert len({r['id'] for r in ideas})==2500
    assert len({(r['intervention'],r['target']) for r in ideas})==2500
    assert {r['theme'] for r in ideas}==set(range(1,51))
    assert all(r['priority']==r['impact']*r['ease'] for r in ideas)


def test_fold_grades_strictly_before_cutoff():
    for name in ['folds.json','incumbent_folds.json']:
        for f in json.loads((HERE/name).read_text()):
            assert f['max_grade'] is None or datetime.fromisoformat(f['max_grade'])<datetime.fromisoformat(f['cutoff'])


def test_real_contract_keys_and_times_are_unique():
    rows=read_rows('contracts.jsonl.gz')
    keys=[]
    for r in rows:
        assert datetime.fromisoformat(r['issued'])<datetime.fromisoformat(r['start'])<=datetime.fromisoformat(r['graded'])
        assert r['day']<'2026-11-02'
        assert r['line_evidence'] in {'exact_venue_quote','historical_dabble_board','exact_reference_book'}
        if r['line_evidence']=='exact_reference_book':
            assert r['venue_verified'] is False
            assert r['cost'] is None
        assert r['market']!='targets6'
        keys.append(tuple(r[k] for k in ['sport','event','player_key','market','side','line','venue']))
    assert len(keys)==len(set(keys))


def test_captured_incumbent_is_verified_not_rebuilt():
    audit=json.loads((HERE/'incumbent_audit.json').read_text())
    final=[r for r in audit['rows'] if r['day']>='2026-10-30']
    assert len(final)==2323 and all(r['valid'] for r in final)
    assert all(datetime.fromisoformat(r['fitted_at'])<=datetime.fromisoformat(r['issued']) for r in final)


def test_no_failed_candidate_is_promoted():
    for f in ['promotion.json','incumbent_promotion.json','candidate_artifact.json','incumbent_candidate_artifact.json']:
        assert json.loads((HERE/f).read_text())['promote'] is False
    assert rejected_runtime.PROMOTED is False


def test_rejected_version_cannot_be_enabled(monkeypatch):
    monkeypatch.setenv(rejected_runtime.FLAG,rejected_runtime.VERSION)
    assert rejected_runtime.probability(.9,'nba','player_points','over',
        asof=datetime(2026,11,4,tzinfo=timezone.utc)) is None


@pytest.mark.parametrize('change',[
    {'selection':'under'}, {'line':21.5}, {'book':'Other'},
    {'event_id':'other'}, {'player':'Different Player'},
    {'captured_at':'2026-10-30T17:00:00+00:00'},
    {'captured_at':'2026-10-30T15:00:00'}, {'market':'PROP:player_rebounds'},
])
def test_quote_rejects_wrong_or_future_identity(change):
    r=fixture_row()
    r['market']='PROP:player_points'
    q=dict(book='Dabble',selection='over',line=20.5,captured_at='2026-10-30T15:00:00+00:00')
    q.update(change)
    t=datetime.fromisoformat(r['issued']);start=datetime.fromisoformat(r['start'])
    assert matching_quote(r,[q],t,start)==(None,None)


def test_valid_reference_book_proves_line_but_not_dabble():
    r=fixture_row()
    q=dict(book='DraftKings',selection='over',line=20.5,captured_at='2026-10-30T15:00:00+00:00',price=-110)
    t=datetime.fromisoformat(r['issued']);start=datetime.fromisoformat(r['start'])
    assert matching_quote(r,[q],t,start)==(None,None)
    assert matching_quote(r,[q],t,start,reference=True)[1]==q


def test_kalshi_requires_exact_ticker():
    r=fixture_row(venue='Kalshi')
    q=dict(book='Kalshi',selection='over',line=20.5,captured_at='2026-10-30T15:00:00+00:00',ask=.5)
    t=datetime.fromisoformat(r['issued']);start=datetime.fromisoformat(r['start'])
    assert matching_quote(r,[q],t,start)==(None,None)
    q['ticker']='KXNBAPTS-EXAMPLE-21'
    assert matching_quote(r,[q],t,start)[1]['ticker']==q['ticker']


def test_brier_and_logloss_are_paired_fixed_outcome_scores():
    p=[.6,.8];y=[1,0]
    assert metrics(p,y)['brier']==pytest.approx((.4**2+.8**2)/2)
    assert metrics(p,y)['logloss']==pytest.approx((-np.log(.6)-np.log(.2))/2)
    assert np.allclose(losses(p,y),losses([1-v for v in p],[1-v for v in y]))


def test_cluster_interval_does_not_count_duplicate_rows_as_games():
    a=interval([-.01]*100,['one']*50+['two']*50)
    assert a==pytest.approx([-.01,-.01])
    assert interval([-.01]*100,['one']*100) is None


def test_coherent_calibration_complements_both_sides():
    tr=[fixture_row(id=i,event=str(i%20),p=.2+.6*(i%7)/7,y=int(i%3==0),
        side='over' if i%2 else 'under') for i in range(200)]
    te=[fixture_row(p=.7,side='over'),fixture_row(p=.3,side='under')]
    q,_=calibrate(tr,te,'over_coherent')
    assert q.sum()==pytest.approx(1)


def test_insufficient_calibration_history_uses_identity():
    te=[fixture_row(p=.9)]
    q,art=calibrate([],te,'platt')
    assert q[0]==.9 and art is None


def test_game_panel_cannot_see_same_date_other_games():
    data=[dict(gid=str(i),date='2026-10-30',season=2026,home='H',away='A',home_score=100+i*20,away_score=99) for i in range(2)]
    pp=panel(data,'nba')
    assert pp[0]['x']==pp[1]['x']
    assert all(r['features_asof']<'2026-10-30' for r in pp)


def test_integer_game_push_is_conditioned_out():
    rows=[dict(market='spread',target_line=0.,sport='nba')]
    mu=np.array([[100.,100.]])
    residual=np.array([[-2,0],[-1,0],[0,0],[1,0],[2,0]])
    assert probabilities(mu,residual,rows,'empirical')[0]==pytest.approx(.5)
    assert probabilities(mu,residual,rows,'regularized_scores')[0]==pytest.approx(.5)


def test_combo_does_not_shortcut_fixed_leg_count():
    rows=[fixture_row(id=i,player_key=str(i),event=str(i)) for i in range(8)]
    assert build(rows,'baseline',[])['status']=='NO_TICKET'
    rows.append(fixture_row(id=8,player_key='8',event='8'))
    assert build(rows,'baseline',[])['n']==9


def test_combo_one_player_even_across_distinct_stats():
    rows=[fixture_row(id=i,player_key='same',market='player_'+str(i)) for i in range(20)]
    result=build(rows,'baseline',[])
    assert result['status']=='NO_TICKET' and result['selected_n']==1


def test_combo_frechet_guard_is_not_independence():
    rows=[fixture_row(id=i,player_key=str(i),event=str(i),q=.8,p=.8) for i in range(9)]
    result=build(rows,'frechet',[])
    assert result['status']=='NO_TICKET'
    assert .8**9>0


def test_missing_calibration_evidence_cannot_establish_eighty_percent():
    assert wilson(0,0) is None
    assert wilson(8,10)[0]<.8
    assert wilson(90,100)[0]>.8


def test_game_forecasts_do_not_claim_uncaptured_sports():
    cc=json.loads((HERE/'game_coverage.json').read_text())['coverage']
    assert cc['cfb']['strict_contracts']==0
    for r in read_rows('game_predictions.jsonl.gz'):
        assert datetime.fromisoformat(r['issued'])<datetime.fromisoformat(r['start'])
        assert r['features_asof']<r['game_date']<'2026-11-02'


def test_tomorrow_is_paper_and_no_bet_authorization():
    p=json.loads((HERE/'tomorrow_plan.json').read_text())
    assert p['stake']==0 and not p['recommended_real_bets']
    assert p['live_trading_authorization'] is False

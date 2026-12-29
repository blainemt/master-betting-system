import json
import math
import sqlite3
from pathlib import Path
from statistics import NormalDist
from unittest.mock import patch

import pytest
import score_forward as s


def quant(ticker='T1', side='yes', ask=.7, **updates):
    g = 1.08 if ask >= .5 else .92
    row = dict(kind='leg', ticker=ticker, side=side, event_id='game', observed_at='2026-12-03T18:00:00Z',
               quote_at='2026-12-03T17:59:00Z', tip_utc='2026-12-03T20:00:00Z', ask=ask, bid=.6,
               b2=ask**g/(ask**g+(1-ask)**g), b3=ask-.07*ask*(1-ask)-.5*(ask-.6))
    row.update(updates)
    return row


def alt(**updates):
    t='2026-12-03T18:00:00Z'
    beta, mean, sd = s.BETAS['yes']
    p=1/(1+math.exp(-(math.log(.7/.3)+beta*(.2-mean)/sd)))
    row = dict(record_type='forward_leg', ticker='A', side='yes', event_id='game', decision_at=t,
               quote_at='2026-12-03T17:59:00Z', tip_utc='2026-12-03T20:00:00Z', ask=.7, ask_size=1,
               schedule_event_at=t, betas_sha256=s.BETAS_SHA256, base_p=.7,
               features={'A2':{'known_at':t, 'source_published_at':t, 'value':.2}}, model_p_by_factor={'A2':p})
    row.update(updates)
    return row


def write_rows(tmp_path, rows):
    path=tmp_path/'capture.jsonl'
    path.write_text(''.join(json.dumps(r)+'\n' for r in rows))
    return path


def db():
    c=sqlite3.connect(':memory:')
    c.execute('CREATE TABLE kalshi_alt_cache (key TEXT, body TEXT, fetched_at TEXT)')
    return c


def insert(c, ticker, result, status='finalized'):
    c.execute('INSERT INTO kalshi_alt_cache VALUES (?, ?, ?)', ('settlement:'+ticker, json.dumps({'status':status,'result':result}), 'x'))


def test_earliest_and_no_future_quant(tmp_path):
    rows=[quant(), quant(ask=.8, observed_at='2026-12-03T18:01:00Z'), quant(ticker='T2', quote_at='2026-12-03T18:01:00Z'),
          quant(ticker='T3', tip_utc='2026-12-03T18:29:59Z'), quant(ticker='T4', b2=.9)]
    groups=s.candidates('quant',[write_rows(tmp_path,rows)])
    assert [r['ticker'] for r,p in groups['B2']] == ['T1']
    assert [r['ticker'] for r,p in groups['B3']] == ['T1','T4']
    assert all(not groups[x] for x in ('B1','B4','B5a','B5b','B6'))


def test_alt_source_time_and_frozen_artifact(tmp_path):
    rows=[alt(), alt(ticker='bad-hash', betas_sha256='bad'), alt(ticker='bad-time', features={'A2':{'known_at':'2026-12-03T18:01:00Z','source_published_at':'2026-12-03T18:00:00Z'}}), alt(ticker='late-source', schedule_event_at='2026-12-03T18:01:00Z')]
    groups=s.candidates('altcoef',[write_rows(tmp_path,rows)])
    assert [r['ticker'] for r,p in groups['A2_yes']] == ['A']
    assert all(not records for key,records in groups.items() if key != 'A2_yes')


def test_blinded_gate_binary_only_and_no_read_results():
    c=db(); insert(c,'a','yes'); insert(c,'b','no'); insert(c,'c','scalar'); insert(c,'d','yes','open')
    group={'A':[(dict(ticker=t), .7) for t in 'abcd']}
    with patch.object(s, 'binary_result', side_effect=AssertionError('must not read results')):
        assert s.counts(group,c)=={'A':2}


def test_registration_checks_exact_current_look_and_cap(tmp_path):
    path=tmp_path/'ledger'
    row=dict(sample_id='fwd_dec3_quant', round='1600',variant='frozen_family_look', effect=None,ci=None,n=None)
    path.write_text(json.dumps(row)+'\n')
    s.check_registration('quant','1600',path)
    with pytest.raises(ValueError): s.check_registration('quant','1601',path)
    path.write_text((json.dumps(row)+'\n')*4)
    with pytest.raises(ValueError): s.check_registration('quant','1600',path)


def test_holm_and_confidence_inversion():
    assert s.holm([.01,.04,1]) == pytest.approx([.03,.08,1])
    out=s.adjusted({'A':{'x':(.3,.1)}}, ['A','B'], 'x')
    assert out['A']['holm_p'] == pytest.approx(2*math.erfc(3/math.sqrt(2)))
    assert out['A']['holm_ci'][0] == pytest.approx(.3-NormalDist().inv_cdf(.9875)*.1, abs=1e-9)
    assert out['A']['holm_ci'][0] > 0
    assert out['B'] is None


def test_clustered_score_and_gate():
    c=db(); rows=[]
    for i in range(150):
        t=str(i); insert(c,t,'yes' if i%4 else 'no')
        rows.append((dict(ticker=t,side='yes',event_id=str(i//3),ask=.7), .75))
    groups={k:[] for k in s.TESTS['altcoef']}; groups['A2_yes']=rows
    gate=s.counts(groups,c); assert gate['A2_yes']==150
    output=s.score(groups,c,'altcoef',gate)
    assert output['A2_yes']['n']==150 and output['A2_yes']['games']==50
    assert output['A2_no']['status']=='NEEDS_FORWARD_DATA_OR_UNAVAILABLE'
    assert output['A2_yes']['side_descriptive']['yes']['n']==150
    assert output['A2_yes']['brier_improvement']['estimate'] == pytest.approx(sum((.7-(i%4 != 0))**2-(.75-(i%4 != 0))**2 for i in range(150))/150)


def test_prenoon_cli_opens_nothing(monkeypatch):
    class Clock:
        @staticmethod
        def now(tz):
            from datetime import datetime
            return datetime(2026,12,4,19,59,tzinfo=tz)
    monkeypatch.setattr(s,'datetime',Clock)
    monkeypatch.setattr(s,'candidates',lambda *a: pytest.fail('capture opened before noon'))
    monkeypatch.setattr(s.sys,'argv',['score_forward.py','altcoef','--gate-only'])
    with pytest.raises(SystemExit): s.main()


def test_unregistered_cannot_read_individual_outcomes(tmp_path, monkeypatch):
    from datetime import datetime, timezone
    path=write_rows(tmp_path,[alt(ticker=str(i)) for i in range(150)])
    ledger=tmp_path/'ledger'; ledger.write_text('')
    c=db()
    for i in range(150): insert(c,str(i),'yes' if i%2 else 'no')
    monkeypatch.setattr(s,'GATE',datetime(2000,1,1,tzinfo=timezone.utc))
    monkeypatch.setattr(s,'ALT',path)
    monkeypatch.setattr(s,'LEDGER',ledger)
    monkeypatch.setattr(s,'db_open',lambda _:c)
    monkeypatch.setattr(s,'binary_result',lambda *args:pytest.fail('individual outcome read without registration'))
    monkeypatch.setattr(s.sys,'argv',['score_forward.py','altcoef','--round','1600'])
    with pytest.raises(ValueError,match='registered'): s.main()


def test_no_scoring_below_minimum(tmp_path,monkeypatch):
    from datetime import datetime, timezone
    path=write_rows(tmp_path,[alt()])
    c=db(); insert(c,'A','yes')
    monkeypatch.setattr(s,'GATE',datetime(2000,1,1,tzinfo=timezone.utc))
    monkeypatch.setattr(s,'ALT',path)
    monkeypatch.setattr(s,'db_open',lambda _:c)
    monkeypatch.setattr(s,'binary_result',lambda *args:pytest.fail('individual outcome read below gate'))
    monkeypatch.setattr(s.sys,'argv',['score_forward.py','altcoef','--round','1600'])
    with pytest.raises(SystemExit): s.main()

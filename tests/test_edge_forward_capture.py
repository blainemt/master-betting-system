"""Research capture invariants; no production DB mutation."""
import importlib.util
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest

PATH = Path(__file__).resolve().parents[1]/'research/edge_lab/forward_capture.py'
spec = importlib.util.spec_from_file_location('edge_forward_capture',PATH)
f = importlib.util.module_from_spec(spec); spec.loader.exec_module(f)
AT = datetime(2026,11,1,0,0,tzinfo=timezone.utc)


def quotes():
    return [dict(event_id='event',book=b,player=p,line=.5,over_price=130.,under_price=-150.,
        snapshot_ts=(AT-timedelta(minutes=10)).isoformat(),commence_time=(AT+timedelta(minutes=10)).isoformat(),
        sport='icehockey_nhl',market='player_points',home_team='Home',away_team='Away') for b in ['a','b'] for p in ['Target','A','B','C','D']]


def test_append_preserves_bytes_and_first_capture(tmp_path):
    p=tmp_path/'ledger.jsonl'; row=dict(key='e:p',commence_time=(AT+timedelta(minutes=1)).isoformat(),candidate=.4)
    assert len(f.append_entries(p,[row,row],AT))==1
    before=p.read_bytes()
    assert f.append_entries(p,[dict(row,candidate=.9)],AT)==[]
    assert p.read_bytes()==before
    later=dict(row,key='e:q'); f.append_entries(p,[later],AT)
    assert p.read_bytes().startswith(before)
    with pytest.raises(ValueError): f.append_entries(p,[dict(row,key='bad',commence_time=AT.isoformat())],AT)
    assert len(f.read_ledger(p))==2


def test_started_future_quotes_and_five_minute_cutoff():
    qs=quotes(); assert len(f.eligible(qs,AT))==5
    assert f.eligible([dict(q,commence_time=AT.isoformat()) for q in qs],AT)=={}
    assert f.eligible([dict(q,snapshot_ts=(AT+timedelta(seconds=1)).isoformat()) for q in qs],AT)=={}
    assert f.eligible([dict(q,snapshot_ts=(AT+timedelta(minutes=6)).isoformat()) for q in qs],AT+timedelta(minutes=7))=={}


def test_exact_r7_features_prices_books_and_menu():
    qs=quotes(); model=f.frozen(); own=[q for q in qs if q['player']=='Target']
    row=f.make_entry(own,qs,dict(gid='2026020220',pid='123'),model,AT)
    assert row is not None and len(row['quotes'])==2
    assert row['features']==pytest.approx([0.,f.math.log(4),.25,f.math.log(4)])
    assert row['candidate']==f.paper.predict(model['candidatefit'],row['features'],row['p0'])
    assert row['under_decimal']==pytest.approx(1+100/150)
    assert f.make_entry(own[:1],qs,dict(gid='g',pid='p'),model,AT) is None
    assert f.make_entry(own,[q for q in qs if q['player']!='D'],dict(gid='g',pid='p'),model,AT) is None
    with pytest.raises(ValueError): f.make_entry(own,qs,{},model,AT+timedelta(minutes=10))


def test_grader_reads_separate_append_only_ledger(tmp_path,monkeypatch):
    monkeypatch.setattr(f.r5,'safe_outcomes',lambda *args:[])
    p=tmp_path/'ledger.jsonl'; row=dict(key='x',gid='g',pid='p',selected=True)
    p.write_text(json.dumps(row)+'\n'); before=p.read_bytes()
    result=f.paper.grade(folder=tmp_path,ledger=f.read_ledger(p),verify=lambda:None)
    assert result['pending']==1 and result['settled']==0
    assert p.read_bytes()==before

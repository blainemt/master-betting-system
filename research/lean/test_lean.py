"""Offline parity/resource regression tests; all writes use pytest temp paths."""
from contextlib import closing
from datetime import datetime
import importlib
import json
from pathlib import Path
import sqlite3
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from research.lean import SQLiteRows, sqlite_batches
from research.lean.bootstrap import bootstrap_means
from research.lean.cache import LRU
from research.lean.frames import narrow_exact, parquet_batches, pickle_to_parquet, write_parquet_batches
from research.lean.store import GameRecords


def test_sqlite_pruning_repeatability_and_frozen_ceiling(tmp_path):
    path = tmp_path/'input.db'
    with sqlite3.connect(path) as conn:
        conn.execute('CREATE TABLE rows(id INTEGER PRIMARY KEY,event_id TEXT,value REAL,body TEXT)')
        conn.executemany('INSERT INTO rows VALUES(?,?,?,?)', [(i,'a' if i%2 else 'b',i/2,'large'*200) for i in range(1,48)])
    rows = SQLiteRows(path,'rows',columns=['id','event_id','value'],batch_size=5)
    with sqlite3.connect(path) as conn:
        expected = [dict(zip(('id','event_id','value'),r)) for r in conn.execute('SELECT id,event_id,value FROM rows ORDER BY id')]
        conn.execute("INSERT INTO rows VALUES(100,'a',50,'late')")
    assert list(rows) == list(rows) == expected
    assert list(rows.filtered('event_id=?',('a',))) == [r for r in expected if r['event_id']=='a']
    batches = list(sqlite_batches(path,'SELECT id FROM rows WHERE id<=? ORDER BY id',(47,),batch_size=6))
    assert max(map(len,batches)) == 6
    assert [r[0] for batch in batches for r in batch] == list(range(1,48))
    with pytest.raises(sqlite3.OperationalError):
        list(sqlite_batches(path,'DELETE FROM rows'))
    assert list(SQLiteRows(path,'rows',max_id=0)) == []


def test_lru_keeps_recent_and_can_reload_identical_values():
    cache = LRU(2)
    cache['a'] = {'v':1}; cache['b'] = {'v':2}
    assert cache.get('a') == {'v':1}
    cache['c'] = {'v':3}
    assert list(cache) == ['a','c']
    assert cache.get('missing',7) == 7
    cache.clear()
    assert len(cache) == 0


def test_http_cache_uses_disk_and_preserves_ttl_receipts(tmp_path):
    from scripts.capture_game_lines import Fetcher, BASE
    class Response:
        content = b'{"events":[{"id":"001","p":0.12345678901234567}]}'
        def raise_for_status(self):
            pass
    class Session:
        calls = 0
        def get(self,*args,**kwargs):
            self.calls += 1
            return Response()
    fetch = Fetcher(tmp_path); fetch.session = Session()
    data,receipt = fetch.get(BASE+'basketball/nba/summary?event=001')
    url = receipt['url']
    assert isinstance(fetch.recent[url][1],Path)
    assert fetch.get(url) == (data,receipt) and fetch.session.calls == 1
    fetch.get(url,ttl=0)
    assert fetch.session.calls == 2
    # A missing disk cache triggers a fresh receipted GET, without altering any old file.
    cached = fetch.recent[url]
    fetch.recent[url] = (cached[0],tmp_path/'missing.json',cached[2])
    fresh,other = fetch.get(url)
    assert fresh == data and fetch.session.calls == 3
    assert json.loads(Path(receipt['receipt_path']).read_text()) == receipt


def test_narrowing_is_lossless_and_retains_nonrepresentable_float64():
    frame = pd.DataFrame({'half':[0.,-0.,.5,np.nan,np.inf],
        'rate':[.1,.2,.3,np.nan,np.inf], 'count':np.array([0,1,2,3,4],dtype='int64'),
        'team':['A','A','B','A','B']})
    result = narrow_exact(frame,categorical=['team'])
    assert result.half.dtype == 'float32'
    assert result.rate.dtype == 'float64'
    assert result['count'].dtype == 'int8'
    pd.testing.assert_frame_equal(frame,result.astype(frame.dtypes),check_exact=True)
    assert np.signbit(result.half.iloc[1])
    assert frame.half.dtype == 'float64'


@pytest.mark.parametrize('n',[1,3,17,1000])
def test_bootstrap_is_bit_exact_including_odd_batch_boundaries(n):
    values = np.random.default_rng(48).normal(size=n)
    rng = np.random.default_rng(4401)
    old = values[rng.integers(0,n,(111,n))].mean(1)
    actual = bootstrap_means(values,reps=111,batch_size=7)
    np.testing.assert_array_equal(old,actual)
    np.testing.assert_array_equal(np.quantile(old,[.025,.975]),np.quantile(actual,[.025,.975]))


def test_parquet_values_filters_dtypes_index_and_immutable_target(tmp_path, monkeypatch):
    import pyarrow.dataset as ds
    frame = pd.DataFrame({'date':['2026-01-01']*13+['2026-01-02']*4,
        'pid':['001']*17,'p':np.linspace(.001,.999,17),'count':np.arange(17),
        'ignored':['large'*500]*17},index=np.arange(100,117))
    source = tmp_path/'source.pkl'; frame.to_pickle(source)
    path = tmp_path/'cache.parquet'
    monkeypatch.setattr('research.lean.frames.require_memory',lambda:None)
    pickle_to_parquet(source,path,columns=['date','pid','p','count'])
    pd.testing.assert_frame_equal(pd.read_parquet(path),frame.drop(columns='ignored'),check_exact=True)
    frames = list(parquet_batches(path,columns=['pid','p','count'],
        filters=ds.field('date')=='2026-01-02',batch_size=3))
    actual = pd.concat(frames,ignore_index=True)
    pd.testing.assert_frame_equal(actual,frame.iloc[13:][['pid','p','count']].reset_index(drop=True),check_exact=True)
    assert max(map(len,frames)) <= 3
    with pytest.raises(FileExistsError):
        write_parquet_batches([frame],path)


def test_game_store_matches_full_label_dictionary(tmp_path):
    rows = [dict(sport='nba',gid=str(i%3),pid=str(i),stats={'points':i/10},name='José') for i in range(40)]
    store = GameRecords.build(iter(rows),tmp_path/'labels.sqlite',metadata={'source_sha':'fixture'})
    for gid in map(str,range(3)):
        assert store.for_game('nba',gid) == [r for r in rows if r['gid']==gid]
    assert store.for_game('nhl','0') == []
    assert store.metadata == {'source_sha':'fixture'}


def test_feature_stream_matches_props_original_and_parquet(tmp_path):
    from models.props_round_1.core import build_features
    from research.lean.props import feature_days, build_feature_parquet
    rows = []
    for day in range(1,8):
        for sport in ('nba','nhl'):
            for i in range(4):
                rows.append(dict(sport=sport,date=f'2025-10-{day:02d}',gid=f'{sport}{day}',
                    pid=f'{sport}{i}',team='A' if i<2 else 'B',opponent='B' if i<2 else 'A',
                    name=str(i),team_abbr='A' if i<2 else 'B',opportunity=20.+i,
                    position='G' if sport=='nba' else 'F',starter=int(i%2),
                    points=10.+i,rebounds=5.,assists=3.,threes=1.,pra=19.+i,sog=2.,
                    attempts=3.,team_margin=1.,final_margin=1.))
    panel = pd.DataFrame(rows)
    expected, old_states = build_features(panel)
    states = {}
    actual = pd.concat(feature_days(panel,states=states),ignore_index=True)
    expected = pd.DataFrame(expected)
    # Per-date pandas inference can keep a nullable count column as object;
    # the model values must still be exactly equal (no numerical tolerance).
    pd.testing.assert_frame_equal(actual,expected,check_dtype=False,check_exact=True)
    for sport in states:
        assert states[sport].history == old_states[sport].history
        assert states[sport].pool == old_states[sport].pool
    path = build_feature_parquet(panel,tmp_path/'features.parquet')
    saved = pd.read_parquet(path)[expected.columns]
    # Nullable integer columns become float when Arrow returns missing values;
    # only dtype differs. Every stored feature/target value must remain exact.
    pd.testing.assert_frame_equal(saved,expected,check_dtype=False,check_exact=True)


def test_news_scan_lazy_and_event_pruning_match_original(monkeypatch,tmp_path):
    from engine import news_opp as news
    from recorder.storage import connect, SCHEMAS
    from test_engine_news_opp import fixture, NOW
    old_read = news._read
    fixture_data = fixture(monkeypatch,tmp_path)
    path = tmp_path/'recorder.db'
    conn = connect(path)
    for table in ('news_event','event_snapshot','line_snapshot','kalshi_ladder_snapshot','injury_snapshot'):
        cols = {r[1] for r in conn.execute(f'PRAGMA table_info({table})')}
        for n,raw in enumerate(fixture_data[table],1):
            row = {k:v for k,v in raw.items() if k in cols}
            row['id'] = n; row['payload_hash'] = f'{table}{n}'
            conn.execute(f"INSERT INTO {table}({','.join(row)}) VALUES({','.join('?' for _ in row)})",tuple(row.values()))
    # Unrelated large payloads must never enter this event's quote list.
    conn.execute("INSERT INTO kalshi_ladder_snapshot(league,event_id,market,raw_json,payload_hash) VALUES('nba','unrelated','PROP:player_points',?,'other')",('x'*100000,))
    conn.close()
    monkeypatch.setattr(news,'path',lambda:path)
    with sqlite3.connect(path) as conn:
        conn.row_factory = sqlite3.Row
        eager = {t:[dict(r) for r in conn.execute('SELECT * FROM '+t)] for t in SCHEMAS if t in fixture_data}
    monkeypatch.setattr(news,'_HIST',{})
    monkeypatch.setattr(news,'_read',lambda:eager)
    expected = news.scan(NOW,dry_run=True)
    monkeypatch.setattr(news,'_read',old_read)
    lazy = news._read()
    assert {t:list(rs) for t,rs in lazy.items()} == eager
    assert news._quotes(lazy,'e') == [r for r in news._quotes(eager) if r['event_id']=='e']
    assert news.scan(NOW,dry_run=True) == expected
    assert expected['candidate_count'] == 1


def test_app_eviction_reloads_disk_with_exact_grade(monkeypatch,tmp_path):
    from models import registry
    monkeypatch.setattr(registry,'load',lambda:{})
    app = importlib.import_module('app')
    from research.lean.cache import LRU
    monkeypatch.setattr(app,'_box',LRU(2))
    monkeypatch.setenv('MB_DATA_DIR',str(tmp_path))
    folder = tmp_path/'raw/grading'; folder.mkdir(parents=True)
    payloads = {}
    for ident in ('1','2','3'):
        payload = {'header':{'competitions':[{'id':ident,'status':{'type':{'completed':True}}}]},
            'boxscore':{'players':[{'statistics':[{'labels':['PTS'],
                'athletes':[{'athlete':{'displayName':'Player'},'stats':['12']}]}]}]}}
        (folder/f'espn_nba_{ident}.json').write_text(json.dumps(payload)); payloads[ident] = payload
    monkeypatch.setattr(app,'fetch',lambda *a:pytest.fail('network attempted'))
    for ident in ('1','2','3','1'):
        assert app.box_stat(dict(league='nba',event_id=ident,completed=1),'Player','player_points') == 12
        assert len(app._box) <= 2


def test_watchdog_worker_preserves_evidence_and_decision_time(monkeypatch,tmp_path):
    from scripts import tip_window_watchdog as w
    state = dict(confirmed_in=2,database_confirmed_in=2,event_ids=['e'])
    monkeypatch.setattr(w,'evidence',lambda *a:state)
    completed = dict(state,status='VERIFIED',paper_tickets=1,orders_placed=False,at=w.TIP.isoformat())
    calls = []
    def run(argv,**kwargs):
        calls.append(argv)
        return SimpleNamespace(stdout='worker diagnostic\n'+json.dumps(completed)+'\n')
    monkeypatch.setattr(w.subprocess,'run',run)
    args = SimpleNamespace(output_dir=tmp_path,capture=tmp_path/'capture.json',date='2026-10-28',
                           tip=w.TIP,isolate_rebuild=True)
    assert w.tick(args,w.TIP) == completed
    passed = json.loads(calls[0][calls[0].index('--worker-state')+1])
    assert passed['event_ids'] == ['e'] and passed['at'] == w.TIP.isoformat()
    assert passed['orders_placed'] is False

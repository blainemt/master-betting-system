import json
import sqlite3
from types import SimpleNamespace
import edge_log
from models.real_kalshi import load, normalized_leg
from models.real_entries import load as load_dabble


def test_modern_contracts_are_resolved_and_idempotent(tmp_path):
    c = sqlite3.connect(tmp_path / 'test.db'); c.row_factory = sqlite3.Row
    edge_log.init(c)
    c.execute('CREATE TABLE events(event_id TEXT,league TEXT,start_utc TEXT,away_abbr TEXT,home_abbr TEXT)')
    c.execute("INSERT INTO events VALUES('nba1','nba','2026-10-29T02:00:00+00:00','LAL','LAC')")
    entry = dict(id='test',tag='real:kalshi_combo',venue='Kalshi',stake=2,potential=100,market_ticker='combo',
                 placed_at='2026-10-28T19:01:00-07:00',legs=[dict(who='Austin Reaves',strike='2+ Assists',
                 yes_ask=.99,ticker='KXNBAAST-26OCT28LALLAC-LALAREAVES15-2',game='LALLAC')])
    p = tmp_path / 'entries.jsonl'; p.write_text(json.dumps(entry)+'\n')
    a = SimpleNamespace(db=lambda:c)
    load_dabble(a,p)
    assert c.execute('SELECT count(*) FROM pick_log').fetchone()[0] == 0
    load(a,p);load(a,p)
    row = dict(c.execute('SELECT * FROM pick_log').fetchone())
    assert row['event_id']=='nba1' and row['player']=='Austin Reaves'
    assert row['line']==1.5 and row['selection']=='over' and row['model_prob'] is None
    assert 'placed_in_game' in json.loads(row['flags'])
    assert c.execute('SELECT count(*) FROM ticket_log').fetchone()[0] == 1
    assert normalized_leg(c,dict(entry['legs'][0],ticker='INVALID')) is None


def test_reliability_excludes_market_blended_lists(tmp_path, monkeypatch):
    from scripts import model_reliability
    monkeypatch.setattr(model_reliability, 'OUT', tmp_path)
    reliability = model_reliability.load
    c = sqlite3.connect(':memory:'); c.row_factory=sqlite3.Row
    edge_log.init(c)
    c.execute('CREATE TABLE list_snapshots(id,tag,list_date,rows_json,version)')
    c.execute('CREATE TABLE list_grades(snapshot_id,idx,result)')
    c.execute('CREATE TABLE list_row_voids(snapshot_id,row_key)')
    c.execute('CREATE TABLE forecasts(status,locked_at,start_utc,prob,y)')
    c.execute('CREATE TABLE events(event_id,start_utc)')
    row=dict(prob_source='model',hit_prob=.9,league='nba',market='PROP:player_points',event_id='e',selection='over',line=9.5)
    c.execute('INSERT INTO list_snapshots VALUES(1,?,?,?,1)',('list:top100_all:nba','2026-10-28',json.dumps([row,dict(row,calibration='market_blend')])))
    c.executemany('INSERT INTO list_grades VALUES(1,?,?)',[(0,'win'),(1,'loss')])
    rows=reliability(c)
    assert len(rows)==1 and rows[0]['y']==1


def test_game_contract_and_team_aliases(tmp_path):
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
    c.execute('CREATE TABLE events(event_id,league,start_utc,away_abbr,home_abbr)')
    c.execute("INSERT INTO events VALUES('e','nba','2026-10-22T02:00:00+00:00','GS','LAL')")
    r=normalized_leg(c,dict(ticker='KXNBASPREAD-26OCT21GSWLAL-LAL18',ask=.35))
    assert r['market']=='SPREAD' and r['selection']=='home' and r['line']==-17.5
    r=normalized_leg(c,dict(ticker='KXNBATOTAL-26OCT21GSWLAL-224',side='no',ask=.58))
    assert r['selection']=='under' and r['line']==223.5 and r['model_prob'] is None


def test_cluster_summary_uses_same_bootstrap():
    import random
    from models.pick_tracking import summary
    rows=[dict(event_id=str(i//3),profit=(i%5-2)/4,result='win',close_status='no close captured') for i in range(24)]
    by={}
    for r in rows:by.setdefault(r['event_id'],[]).append(r['profit'])
    rng=random.Random(7);boot=[]
    for _ in range(500):
        sample=[v for k in rng.choices(list(by),k=len(by)) for v in by[k]]
        boot.append(sum(sample)/len(sample))
    boot.sort()
    assert summary(rows)['roi_ci']==[boot[12],boot[487]]


def test_market_copied_model_fields_are_excluded():
    from scripts.model_reliability import model_source
    assert not model_source(dict(model_prob=.9,ranking_source='paper:pinnacle_vs_dabble'))
    assert not model_source(dict(model_prob=.9,ranking_source='paper_leads'))
    assert not model_source(dict(model_prob=.9,entry_snapshot_json='{"prob_source":"market"}'))
    assert model_source(dict(model_prob=.9,ranking_source='scheduled_pregame',entry_snapshot_json='{"prob_source":"model"}'))


def test_latest_captures_preserves_close_at_all_strikes():
    from models.pick_tracking import latest_captures,close_for
    row=dict(event_id='e',market='PROP:player_points',player='P',start_utc='2026-10-29T02:00:00+00:00',selection='over',market_nv=.5)
    qs=[dict(event_id='e',market=row['market'],player='P',book=book,fetched_at=f'2026-10-29T{hour}:00:00+00:00',selection=side,line=line,price=-110)
        for book in ['A','B','Kalshi'] for hour in ['00','01','03'] for side in ['over','under'] for line in [10.5,20.5]]
    reduced=latest_captures(qs,row['start_utc'])
    assert len(reduced)==8
    for line in [10.5,20.5,30.5]:
        assert close_for(dict(row,line=line),qs)==close_for(dict(row,line=line),reduced)


def test_moneyline_contract_has_no_invented_model_or_line():
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
    c.execute('CREATE TABLE events(event_id,league,start_utc,away_abbr,home_abbr)')
    c.execute("INSERT INTO events VALUES('e','nba','2026-10-22T02:00:00+00:00','SAC','LAC')")
    r=normalized_leg(c,dict(kalshi_ticker='KXNBAGAME-26OCT21SACLAC-LAC',yes_ask=.8))
    assert r['market']=='ML' and r['selection']=='home' and r['line'] is None and r['model_prob'] is None


def test_spaced_modern_nfl_receipt_is_imported_and_keeps_raw_model(tmp_path):
    c = sqlite3.connect(tmp_path / 'nfl.db'); c.row_factory=sqlite3.Row
    edge_log.init(c)
    c.execute('CREATE TABLE events(event_id,league,start_utc,away_abbr,home_abbr)')
    c.execute("INSERT INTO events VALUES('nfl1','nfl','2026-11-03T01:15:00+00:00','CHI','SEA')")
    entry=dict(id='confirmed',venue='Kalshi',stake=1,contracts=100,market_ticker='combo',
               placed_at='2026-11-01T00:30:00+00:00',legs=[dict(game='CHI @ SEA',
               start_utc='2026-11-03T01:15:00+00:00',player='Cooper Kupp',
               ticker='KXNFLRECYDS-26NOV02CHISEA-SEACKUPP10-10',side='yes',p_raw=.815,p_cal=.79,ask_now=.82)])
    p=tmp_path/'entries.jsonl';p.write_text(json.dumps(entry)+'\n')
    a=SimpleNamespace(db=lambda:c)
    load(a,p);load(a,p)
    rows=c.execute('SELECT * FROM pick_log').fetchall()
    assert len(rows)==1 and rows[0]['model_prob']==.815
    assert rows[0]['venue_price']==.82 and rows[0]['event_id']=='nfl1'
    assert c.execute('SELECT count(*) FROM ticket_log').fetchone()[0]==1

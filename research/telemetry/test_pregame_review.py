import json
import os
import sqlite3
import time
from pathlib import Path

import pytest

from research.telemetry import EVENT_TYPES, emit, emit_batch
from research.telemetry import background, hooks, pregame_full
from research.telemetry.pool_capture import capture, expand
from research.telemetry.pregame_full import FullPregameCache, normalized_line

TS = "2026-12-30T14:00:00-08:00"  # 22:00 UTC
TIP = "2026-12-31T00:00:00+00:00"
PROP = "KXNBAPTSPROT-26DEC30LALBOS-BOSJBROWN7-20"


def db(path, statements):
    path.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(path)
    for sql, rows in statements:
        c.executescript(sql) if rows is None else c.executemany(sql, rows)
    c.commit()
    c.close()


def events(d):
    return [json.loads(line) for p in sorted(Path(d).glob("20*.jsonl")) for line in p.read_text().splitlines()]


@pytest.fixture
def root(tmp_path):
    r = tmp_path / "repo"
    db(r / "data/snapshots.db", [
        ("""CREATE TABLE event_snapshot(event_id,league,start_utc,home,away,home_abbr,away_abbr,fetched_at);
            CREATE TABLE injury_snapshot(id INTEGER PRIMARY KEY,source,league,team,player,status,detail,report_time,fetched_at);
            CREATE TABLE lineup_snapshot(id INTEGER PRIMARY KEY,source,league,event_id,team,player,starter,status,fetched_at);
            CREATE TABLE goalie_snapshot(id INTEGER PRIMARY KEY,source,event_id,team,goalie,status,backup,fetched_at);""", None),
        ("INSERT INTO event_snapshot VALUES (?,?,?,?,?,?,?,?)", [
            ("g1","nba",TIP,"Boston Celtics","Los Angeles Lakers","BOS","LAL","2026-12-30T10:00:00+00:00"),
            ("h1","nhl","2026-12-27T23:00:00+00:00","Boston Bruins","New York Rangers","BOS","NYR","2026-12-27T10:00:00+00:00"),
            ("h2","nhl",TIP,"Boston Bruins","New York Rangers","BOS","NYR","2026-12-30T10:00:00+00:00"),
            ("c1","ncaab",TIP,"Duke Blue Devils","North Carolina Tar Heels","DUKE","UNC","2026-12-30T10:00:00+00:00"),
        ]),
        ("INSERT INTO injury_snapshot(source,league,team,player,status,detail,report_time,fetched_at) VALUES (?,?,?,?,?,?,?,?)", [
            ("test","nba","Boston Celtics","New Absence","Out","","2026-12-30T20:00:00+00:00","2026-12-30T20:01:00+00:00"),
            ("test","nba","Boston Celtics","Long Absence","Out","","2026-12-20T20:00:00+00:00","2026-12-30T20:01:00+00:00"),
            ("test","nba","Boston Celtics","Bench Player","Out","","2026-12-30T20:00:00+00:00","2026-12-30T20:01:00+00:00"),
            ("test","nba","Boston Celtics","Future Leak","Out","","2026-12-30T23:00:00+00:00","2026-12-30T23:00:00+00:00"),
            ("test","nba","Boston Celtics","Recovered Player","Out","","2026-12-30T18:00:00+00:00","2026-12-30T18:01:00+00:00"),
            ("test","nba","Boston Celtics","Recovered Player","Available","","2026-12-30T21:00:00+00:00","2026-12-30T21:01:00+00:00"),
            ("test","ncaab","Duke Blue Devils","Duke Starter","Out","","2026-12-30T20:00:00+00:00","2026-12-30T20:01:00+00:00"),
        ]),
        ("INSERT INTO lineup_snapshot(source,league,event_id,team,player,starter,status,fetched_at) VALUES (?,?,?,?,?,?,?,?)", [
            ("test","nba","g1","Boston Celtics","Jaylen Brown",1,"confirmed","2026-12-30T21:30:00+00:00"),
            ("test","nba","g1","Boston Celtics","Future Leak",1,"confirmed","2026-12-31T00:01:00+00:00"),
        ]),
        ("INSERT INTO goalie_snapshot(source,event_id,team,goalie,status,backup,fetched_at) VALUES (?,?,?,?,?,?,?)", [
            ("test","h1","BOS","Earlier Goalie","confirmed",0,"2026-12-27T22:00:00+00:00"),
            ("test","h2","BOS","","unknown",0,"2026-12-30T21:00:00+00:00"),
        ]),
    ])
    db(r / "data/nhl_goalie_pretip.sqlite3", [
        ("""CREATE TABLE goalie_pretip_snapshots(captured_at,slate_date,game_id,start_utc,away_team,home_team,
             away_goalie,away_status,home_goalie,home_status);""", None),
        ("INSERT INTO goalie_pretip_snapshots VALUES (?,?,?,?,?,?,?,?,?,?)", [
            ("2026-12-30T21:30:00Z","2026-12-30","x",TIP,"NYR","BOS","Road Goalie","Likely","Named Goalie","Confirmed"),
            ("2026-12-31T00:10:00Z","2026-12-30","x",TIP,"NYR","BOS","Road Goalie","Confirmed","Post Tip Goalie","Confirmed"),
        ]),
    ])
    box = r / "data/raw/nba_box"
    box.mkdir(parents=True)
    for idx, day in enumerate(("2026-12-26","2026-12-28","2026-12-29")):
        athletes = []
        for name in ("Jaylen Brown","New Absence","Bench Player","Future Leak","Recovered Player"):
            minutes = "5" if name == "Bench Player" else "32"
            athletes.append({"athlete":{"displayName":name},"starter":name!="Bench Player",
                             "didNotPlay":False,"stats":[minutes]})
        (box / f"{idx}.json").write_text(json.dumps({
            "id":str(idx),"date":day+"T00:00:00Z",
            "players":[{"team":{"abbreviation":"BOS"},"statistics":[{"names":["MIN"],"athletes":athletes}]}]}))
    pred = r / "data/predictions"
    pred.mkdir(parents=True)
    (pred / "nba_2026-12-30.json").write_text(json.dumps({
        "generated":"2026-12-30T21:00:00+00:00",
        "players":{"jaylen brown":{"display":"Jaylen Brown","team":"BOS","projected_minutes":35.5,
                    "markets":{"player_points":{"pmf":[0.04]*25}}}}}))
    return r


def test_prop_team_rotation_lineup_and_distribution(root):
    c = FullPregameCache(root)
    try:
        line, mins, f = c.enrich({"ticker":PROP,"side":"yes","player":"Jaylen Brown","floor_strike":19.5},
                                 "NBA",TS)
    finally:
        c.close()
    assert line == 20
    assert mins == 120
    assert f["team"] == "BOS" and f["team_source"] == "ticker"
    assert f["opponent"] == "LAL"
    assert [x["player"] for x in f["teammate_out_list"]] == ["New Absence"]
    assert f["teammate_newly_out_since_last_game"] is True
    assert f["teammate_newly_out_list"] == ["New Absence"]
    assert f["teammate_out_excluded_counts"]["non_rotation"] == 1
    assert f["pregame_lineup_status"]["status"] == "confirmed"
    assert f["pregame_lineup_status"]["starter"] is True
    assert "Future Leak" not in f["pregame_lineup_status"]["starters"]
    assert f["minutes_forecast"] == 35.5
    assert f["pmf_at_n"] == .04


@pytest.mark.parametrize("ticker,floor,want", [
    ("KXNBASPREAD-26DEC30LALBOS-BOS7",6.5,7),
    ("KXNBATOTAL-26DEC30LALBOS-225",224.5,225),
    ("KXNBATEAMTOTAL-26DEC30LALBOS-BOS111",110.5,111),
    (PROP,19.5,20),
    ("KXNBAGAME-26DEC30LALBOS-BOS",None,None),
])
def test_all_kalshi_lines_normalize(ticker,floor,want):
    assert normalized_line({"ticker":ticker,"line":floor,"floor_strike":floor}) == want


def test_goalies_are_date_specific_and_named(root):
    c=FullPregameCache(root)
    try:
        def get(day,ts):
            return c.enrich({"ticker":f"KXNHLGAME-{day}NYRBOS-BOS","side":"yes","team":"BOS"},"NHL",ts)[2]
        later=get("26DEC30",TS)
        earlier=get("26DEC27","2026-12-27T14:35:00-08:00")
        college=c.enrich({"ticker":"KXNCAAMBGAME-26DEC30UNCDUKE-DUKE","side":"yes"},"NCAAB","2026-12-30T19:00:00-08:00")[2]
    finally:
        c.close()
    assert later["pregame_goalie"]["goalie"] == "Named Goalie"
    assert later["pregame_goalie"]["status"] == "confirmed"
    assert earlier["pregame_goalie"]["goalie"] == "Earlier Goalie"
    assert college["team"] == "DUKE"
    assert college["tip_ts"] == TIP
    # No college participation history: keep the reported injury visible to the
    # player-level lookup, without inventing rotation membership.
    assert college["injury_coverage"] == "reported"


def test_injury_query_does_not_lose_old_cutoff(root):
    from research.telemetry.pregame_context import PregameSnapshotCache
    path=root/"data/snapshots.db"
    c=sqlite3.connect(path)
    c.executemany(
        "INSERT INTO injury_snapshot(source,league,team,player,status,detail,report_time,fetched_at) VALUES (?,?,?,?,?,?,?,?)",
        [("test","nba","Boston Celtics",f"Later {i}","Active","","","2026-12-30T23:00:00+00:00") for i in range(5100)])
    c.commit();c.close()
    cache=PregameSnapshotCache(path)
    try:
        rows=cache._load_injuries("nba","2026-12-30T22:00:00+00:00")
    finally:
        cache.close()
    assert any(r["player"]=="New Absence" for r in rows)
    assert not any(str(r["player"]).startswith("Later ") for r in rows)


def market(tk, ask=.5, **kw):
    d={"ticker":tk,"event_ticker":"-".join(tk.split("-")[:2]),"status":"active",
       "yes_ask_dollars":ask,"yes_bid_dollars":ask-.02,"no_ask_dollars":1-ask,
       "no_bid_dollars":.98-ask,"floor_strike":19.5,
       "yes_sub_title":"Jaylen Brown: 20+","occurrence_datetime":TIP}
    d.update(kw)
    return d


def test_every_drop_stage_is_logged_with_decision_data(root,tmp_path,monkeypatch):
    edir=tmp_path/"events"
    monkeypatch.setenv("TELEMETRY_EVENTS_DIR",str(edir))
    monkeypatch.setattr(pregame_full.FullPregameCache,"__init__",
                        _rooted(FullPregameCache.__init__,root))
    spread="KXNBASPREAD-26DEC30LALBOS-BOS7"
    total="KXNBATOTAL-26DEC30LALBOS-225"
    tail="KXNBATOTAL-26DEC30LALBOS-240"
    injury=PROP
    mbs={"KXNBASPREAD":[market(spread,.12,floor_strike=6.5)],
         "KXNBATOTAL":[market(total,.1,floor_strike=224.5),market(tail,.05,floor_strike=239.5)],
         "KXNBAPTSPROT":[market(injury)]}
    cands=[
        {"ticker":PROP,"side":"yes","player":"Jaylen Brown","sport":"NBA","kind":"prot_prop",
         "floor_strike":19.5,"rung":20,"side_ask":.5,"start_utc":TIP},
        {"ticker":total,"side":"no","sport":"NBA","kind":"game_total","floor_strike":224.5,
         "line":224.5,"side_ask":.9,"model_p":.92,"start_utc":TIP},
        {"ticker":tail,"side":"no","sport":"NBA","kind":"game_total","floor_strike":239.5,
         "line":239.5,"side_ask":.95,"model_p":.96,"start_utc":TIP},
    ]
    latest={"generated_pt":TS,"legs":[],"dropped_detail":{
        "prob_gate":[],
        "tail_vet":[{"ticker":tail,"side":"no","reasons":["first reason","second reason"],"stage":"tail_vet"}],
        "injury_out":[{"ticker":injury}],
    }}
    rejected=[{"ticker":spread,"side":"no","reason":"price outside band"}]
    collapse=[{"ticker":total,"side":"no","reason":"alternate rung"}]
    snap=capture(latest,mbs,cands,rejected,collapse,[cands[0]])
    assert hooks.emit_prewarm_pool(snap)>0
    es=events(edir)
    skipped=[e["payload"] for e in es if e["source"]=="hook:prewarm_pool_drop"]
    decisions=[e["payload"] for e in es if e["event_type"]=="leg_decision" and e["payload"]["decision"]=="skipped"]
    assert len(skipped)==len(decisions)==4
    for p in skipped+decisions:
        assert p["tip_ts"]==TIP
        assert p["line"] is not None
        assert p["ask"] is not None
        assert (p["model_p"] is None) if p["ticker"] == spread else (p["model_p"] is not None)
        assert p["agent"]=="process:prewarm_pool"
    assert next(d for d in decisions if d["stage"]=="tail_vet")["reason"]=="first reason; second reason"
    assert next(p for p in skipped if p["ticker"]==injury)["side"]=="yes"
    assert latest["dropped_detail"]["injury_out"]==[{"ticker":injury}]


def _rooted(init,root):
    def wrapped(self,*args,**kwargs):
        init(self,root)
    return wrapped


def test_unknown_tip_is_not_claimed_pregame(root):
    c=FullPregameCache(root)
    try:
        _,_,f=c.enrich({"ticker":"KXMLBGAME-26DEC30NYYBOS-BOS","side":"yes"},"MLB",TS)
        _,_,live=c.enrich({"ticker":PROP,"side":"yes","player":"Jaylen Brown","floor_strike":19.5},
                         "NBA","2026-12-31T01:00:00+00:00")
    finally:
        c.close()
    assert f["pregame_status"]=="unknown_tip"
    assert live["pregame_status"]=="not_pregame"
    assert "Future Leak" in [x["player"] for x in live["teammate_out_list"]]


def test_all_new_event_types_have_agents(tmp_path,monkeypatch):
    monkeypatch.setenv("TELEMETRY_AGENT","Ideas")
    edir=tmp_path/"e"
    for et in EVENT_TYPES:
        e=emit(et,{"agent":"unattributed"},events_dir=edir,raise_on_error=True)
        assert e["agent"] and e["agent"]!="unattributed"
        assert e["payload"]["agent"]==e["agent"]
    monkeypatch.delenv("TELEMETRY_AGENT")
    batch=[emit_batch([("leg_decision",{"ticker":PROP,"side":"yes","decision":"skipped"},
                         {"source":"backfill:prewarm_pool"})],events_dir=edir)]
    assert batch==[1]
    e=events(edir)[-1]
    assert e["payload"]["agent"]=="process:prewarm_pool"
    explicit=emit("agent_action",{"agent":"NBA Specialist"},events_dir=edir)
    assert explicit["payload"]["agent"]=="NBA Specialist"


def test_queue_returns_before_enrichment_and_worker_survives(tmp_path,monkeypatch):
    edir=tmp_path/"queued"
    monkeypatch.setenv("TELEMETRY_EVENTS_DIR",str(edir))
    def forbidden(*a,**kw):
        raise AssertionError("enrichment ran in caller")
    monkeypatch.setattr(hooks,"emit_placer_fill",forbidden)
    st=time.perf_counter()
    n=background.queue_placer_fill(
        {"ticket_id":"ASYNC","ts_pt":TS},
        [{"ticker":PROP,"side":"yes","player":"Jaylen Brown","floor_strike":19.5,"side_ask":.88,"model_p":.91}],
        "2026-12-30")
    assert n==1
    assert time.perf_counter()-st<2
    q=edir/".queue"
    deadline=time.time()+30
    while time.time()<deadline and (background.pending(q)):
        time.sleep(.1)
    assert not background.pending(q)
    es=events(edir)
    assert len(es)==4
    assert all(e["payload"]["agent"]=="Bet Placer" for e in es)


def test_queue_retains_job_if_worker_cannot_start(tmp_path,monkeypatch):
    edir=tmp_path/"recover"
    monkeypatch.setenv("TELEMETRY_EVENTS_DIR",str(edir))
    def fail(*a,**kw):
        raise OSError("cannot start")
    monkeypatch.setattr(background,"_spawn",fail)
    assert background.queue_prewarm_pool({"generated_pt":TS,"legs":[]})==1
    q=edir/".queue"
    assert len(background.pending(q))==1
    assert background.drain(q)==1
    assert len(events(edir))==1

import datetime as dt
import gzip


def test_archive_is_lossless_and_late_events_are_indexed(tmp_path):
    import sqlite3
    from research.telemetry.archive import archive_indexed
    from research.telemetry.index import sync_index
    from research.telemetry.emit import _append_lines

    edir=tmp_path/"events"
    dbp=tmp_path/"index.db"
    first=emit("agent_action",{"agent":"Ideas","action":"one"},ts_pt=TS,events_dir=edir)
    plain=edir/"2026-12-30.jsonl"
    original=plain.read_bytes()
    assert archive_indexed(edir,dbp,today=dt.date(2027,1,1))["archived"]==0
    sync_index(edir,dbp)
    # Keep today and yesterday uncompressed.
    assert archive_indexed(edir,dbp,today=dt.date(2026,12,31))["archived"]==0
    assert archive_indexed(edir,dbp,today=dt.date(2027,1,1))["archived"]==1
    assert not plain.exists()
    archived=list(edir.glob("*.jsonl.gz"))
    assert len(archived)==1 and gzip.decompress(archived[0].read_bytes())==original

    late=emit("agent_action",{"agent":"Ideas","action":"two"},ts_pt=TS,events_dir=edir)
    assert sync_index(edir,dbp)["ingested"]==1
    assert archive_indexed(edir,dbp,today=dt.date(2027,1,1))["archived"]==1
    assert len(list(edir.glob("*.jsonl.gz")))==2
    sync_index(edir,dbp,rebuild=True)
    c=sqlite3.connect(dbp)
    try:
        ids={r[0] for r in c.execute("SELECT event_id FROM events")}
    finally:
        c.close()
    assert ids=={first["event_id"],late["event_id"]}

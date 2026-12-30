import ast
import copy
import json
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from research.live_snipe import mandatory_model_gate as mmg
from research.live_snipe import live_gate_model as live
from research.live_snipe import game_line_model as glm
from research.live_snipe import fast_parlay_placer as fp
from research.live_snipe import leg_policy_v2 as v

DAY = datetime.now(live.PT).date()
TOKEN = DAY.strftime("%y%b%d").upper()
GAME = "KXNBAGAME-%sHOULAL-LAL" % TOKEN
PROP = "KXNBAPTSPROT-%sHOULAL-LALSMITH1-15" % TOKEN


@pytest.fixture
def env(monkeypatch, tmp_path):
    now = datetime.now(timezone.utc)
    home = {"id": "1", "abbreviation": "LAL", "displayName": "Los Angeles Lakers", "location": "Los Angeles", "name": "Lakers"}
    away = {"id": "2", "abbreviation": "HOU", "displayName": "Houston Rockets", "location": "Houston", "name": "Rockets"}
    player = {"id": "9", "displayName": "Test Smith"}
    state = {"phase": "in", "calls": [], "pre": [], "fail": None}

    def status():
        return {"clock": 240, "period": 4, "type": {"state": state["phase"], "name": "STATUS_IN_PROGRESS"}}

    summary = {
        "header": {"id": "100", "competitions": [{"status": status(), "competitors": [
            {"id": "1", "homeAway": "home", "team": home, "score": "110"},
            {"id": "2", "homeAway": "away", "team": away, "score": "90"}]}]},
        "boxscore": {"players": [{"team": {"id": "1"}, "statistics": [{
            "keys": ["minutes", "points", "fouls"],
            "athletes": [{"active": True, "starter": True, "athlete": player, "stats": ["36", "14", "1"]}]}]}]},
        "plays": [],
    }
    event = {"id": "100", "name": "Houston at Los Angeles", "date": (now - timedelta(hours=2)).isoformat(),
             "status": status(), "competitions": [{"competitors": [
                 {"homeAway": "home", "team": home, "score": "110"},
                 {"homeAway": "away", "team": away, "score": "90"}]}]}

    def fetch(url):
        state["calls"].append(url)
        if state["fail"] and state["fail"] in url:
            raise OSError("feed down")
        if "/scoreboard?" in url:
            event["status"] = status()
            return {"events": [copy.deepcopy(event)]}
        if "/summary?" in url:
            return copy.deepcopy(summary)
        if url.endswith("/injuries"):
            return {"injuries": []}
        raise AssertionError(url)

    monkeypatch.setattr(live, "fetch", fetch)
    monkeypatch.setattr(live, "ROOT", tmp_path)
    monkeypatch.setattr(mmg, "ROOT", tmp_path)
    monkeypatch.setattr(mmg, "_MODEL_CACHE", {})
    pred = {"league": "nba", "date": DAY.isoformat(), "generated": (now - timedelta(hours=1)).isoformat(),
            "players": {"Test Smith": {"display": "Test Smith", "event_id": "100", "projected_minutes": 36,
                                      "markets": {"player_points": {"pmf": [0] * 10 + [0.01] * 100}}}}}
    (tmp_path / "data/predictions").mkdir(parents=True)
    (tmp_path / "data/predictions" / ("nba_%s.json" % DAY.isoformat())).write_text(json.dumps(pred))
    forecast = {"home_mean": 110.0, "away_mean": 108.0, "cov": [[100, 0], [0, 100]], "source": "test_forecast"}

    def fc(self, g):
        return forecast if not state.get("no_live") else None
    monkeypatch.setattr(live.Context, "forecast", fc)

    def pregame(leg):
        state["pre"].append(leg.get("ticker"))
        return {"model_p": state.get("pre_p", 0.60), "generated": now.isoformat(), "source": "pregame_test"}
    monkeypatch.setattr(glm, "game_model_lookup", pregame)

    injuries = {"nba": {"ok": True, "players": {}}}
    trades = {"ok": True, "players": {}}
    monkeypatch.setattr(mmg, "load_injuries", lambda now: injuries)
    monkeypatch.setattr(mmg, "load_trades", lambda now, allow_refresh=False: trades)
    monkeypatch.setattr(mmg, "load_extra_filters", lambda: {"present": False, "ok": True, "filters": {}})
    state.update(summary=summary, event=event, forecast=forecast, injuries=injuries, trades=trades, now=now)
    return state


def game(ask=0.85, side="yes"):
    return {"ticker": GAME, "side": side, "side_ask": ask, "title": "Los Angeles Lakers win"}


def prop(**kw):
    d = {"ticker": PROP, "side": "yes", "side_ask": 0.75, "title": "Test Smith: 15+ points",
         "floor_strike": 14.5, "rules_secondary": "This market is designated as protected."}
    d.update(kw)
    return d


def run(legs, floor=0.85):
    return mmg.gate_legs(legs, floor=floor, log=False, live_routing=True)


def test_pregame_uses_pregame_model(env):
    env["phase"] = "pre"
    env["pre_p"] = 0.91
    r = run([game()])
    assert len(r["kept"]) == 1 and not r["rejected"]
    assert r["kept"][0]["model_gate"]["model_p"] == 0.91
    assert env["pre"] == [GAME]
    assert not any("/summary?" in u for u in env["calls"])

    env["pre_p"] = 0.60
    r = run([dict(game(), model_p=0.60, model_generated=env["now"].isoformat(), model_source="pregame")])
    assert not r["kept"]


def test_live_uses_live_model_instead_of_recorded_pregame(env):
    l = dict(game(), model_p=0.40, model_generated=env["now"].isoformat(), model_source="pregame")
    r = run([l])
    assert not r["rejected"], r["rejected"]
    mg = r["kept"][0]["model_gate"]
    assert mg["model_p"] > 0.95 and mg["game_state"] == "in"
    assert env["pre"] == []

    # A high pregame value cannot rescue a leg the live model rejects.
    opposite = dict(game(side="no"), model_p=0.99, model_generated=env["now"].isoformat(), model_source="pregame")
    r = run([opposite])
    assert not r["kept"] and r["rejected"]


def test_live_probability_thresholds(env):
    env["summary"]["header"]["competitions"][0]["competitors"][0]["score"] = "98"
    r = run([game(ask=0.85)], floor=0.999999)
    assert not r["kept"]
    assert any("floor" in x for x in r["rejected"][0]["reasons"])

    p = run([game(ask=0.85)])["kept"][0]["model_gate"]["model_p"]
    r = run([game(ask=min(1.0, p + (1.0 - p) / 2))])
    assert not r["kept"]
    assert any("side_ask" in x for x in r["rejected"][0]["reasons"])


@pytest.mark.parametrize("failure", ["scoreboard", "summary", "finished", "missing_score", "unknown", "no_live", "invalid"])
def test_live_routing_fails_closed(env, monkeypatch, failure):
    l = dict(game(), model_p=0.99, model_generated=env["now"].isoformat(), model_source="pregame")
    if failure in ("scoreboard", "summary"):
        env["fail"] = "/" + failure
    elif failure == "finished":
        env["phase"] = "post"
    elif failure == "unknown":
        env["phase"] = "unknown"
    elif failure == "missing_score":
        env["summary"]["header"]["competitions"][0]["competitors"][0].pop("score")
    elif failure == "no_live":
        env["no_live"] = True
        for c in env["summary"]["header"]["competitions"][0]["competitors"]:
            c["score"] = "100"
    elif failure == "invalid":
        monkeypatch.setattr(live, "game_probabilities", lambda *a: (float("nan"), 0.99, "live:test", True))
    r = run([l], floor=0.80)
    assert not r["kept"] and len(r["rejected"]) == 1
    assert env["pre"] == []


def test_live_prop_keeps_minutes_and_on_floor_checks(env):
    env["summary"]["header"]["competitions"][0]["competitors"][0]["score"] = "100"
    r = run([prop()], floor=0.75)
    assert not r["rejected"], r["rejected"]
    assert r["kept"][0]["model_gate"]["game_state"] == "in"

    athlete = env["summary"]["boxscore"]["players"][0]["statistics"][0]["athletes"][0]
    athlete["active"] = False
    r = run([prop()], floor=0.75)
    assert not r["kept"] and "not currently on floor" in str(r["rejected"][0]["reasons"])

    athlete["active"] = True
    athlete["stats"][0] = "10"
    r = run([prop()], floor=0.75)
    assert not r["kept"] and "low current minutes" in str(r["rejected"][0]["reasons"])

    athlete["stats"][0] = "36"
    env["injuries"]["nba"]["players"]["test smith"] = "Out"
    r = run([prop()], floor=0.75)
    assert not r["kept"] and "injury_status" in str(r["rejected"][0]["reasons"])

    env["injuries"]["nba"]["players"].clear()
    env["trades"]["ok"] = False
    r = run([prop()], floor=0.75)
    assert not r["kept"] and "trade_feed" in str(r["rejected"][0]["reasons"])


def test_live_prop_missing_player_stat_or_injury_feed_fails_closed(env):
    env["summary"]["header"]["competitions"][0]["competitors"][0]["score"] = "100"
    athlete = env["summary"]["boxscore"]["players"][0]["statistics"][0]["athletes"][0]
    athlete["stats"][1] = "--"
    assert not run([prop()], floor=0.75)["kept"]
    athlete["stats"][1] = "14"
    env["fail"] = "/injuries"
    assert not run([prop()], floor=0.75)["kept"]


def _accept_client(env, ticker=GAME, ask=0.85):
    """Load only the gate wrapper from kq.py; never load credentials or send requests."""
    import os, sys
    path = Path(fp.__file__).with_name("kq.py")
    tree = ast.parse(path.read_text())
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_gb198_gate_accept"]
    assert nodes

    def get(method, url, body=None):
        assert method == "GET"
        if "/rfqs/" in url:
            return 200, {"rfq": {"market_ticker": "COMBO"}}
        if url.endswith("/COMBO"):
            return 200, {"market": {"mve_selected_legs": [{"market_ticker": ticker, "side": "yes"}]}}
        return 200, {"market": {"ticker": ticker, "title": "Los Angeles Lakers win",
                                "yes_ask_dollars": str(ask), "no_ask_dollars": str(round(1 - ask + .01, 2)),
                                "status": "active"}}
    ns = {"os": os, "sys": sys, "__file__": str(path), "_GB198_ORIG_REQ": get}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), ns)
    return ns["_gb198_gate_accept"]


def test_kq_accept_routes_live_leg(env, tmp_path, monkeypatch):
    monkeypatch.setattr(mmg, "LOG_PATH", tmp_path / "rejections.jsonl")
    accept = _accept_client(env)
    accept("/communications/rfqs/r1/quotes/q1/accept")
    assert env["pre"] == []
    env["fail"] = "/summary"
    with pytest.raises(RuntimeError):
        accept("/communications/rfqs/r1/quotes/q1/accept")


@pytest.mark.parametrize("ask,expected", [(0.84, False), (0.85, True), (0.851, True)])
def test_v2_ask_floor_follows_requested_floors(monkeypatch, ask, expected):
    from research.live_snipe.test_college_core_sports import NOW, candidate, SPREAD
    args = SimpleNamespace(min_price=0.85, prob_floor=0.85)
    cfg = v.load_cfg()
    cfg.update(floor=0.85, fallback_floor=0.85)
    cfg["min_ask"] = fp.v2_min_ask(args, cfg)
    assert cfg["min_ask"] == 0.85
    monkeypatch.setattr(glm, "game_model_lookup", lambda l: {
        "model_p": 0.94, "generated": NOW.isoformat(), "source": "test"})
    l = candidate(SPREAD, side_ask=ask, side_bid=round(ask - .01, 3))
    kept, dropped = v.screen([l], cfg, "2026-12-30", {}, NOW)
    assert bool(kept) is expected, dropped


def test_v2_ask_floor_respects_stricter_requested_floor():
    cfg = v.load_cfg()
    assert fp.v2_min_ask(SimpleNamespace(min_price=0.88, prob_floor=0.85), cfg) == 0.88
    assert fp.v2_min_ask(SimpleNamespace(min_price=0.85, prob_floor=0.90), cfg) == 0.90
    assert fp.v2_min_ask(SimpleNamespace(min_price=0.85, prob_floor=0), cfg) == 0.85

@pytest.mark.parametrize("prob,price,expected", [("0.85", "0.85", 0.85), ("0.85", "0.87", 0.87), ("0.88", "0.85", 0.88)])
def test_placer_applies_cli_floors_to_v2(monkeypatch, prob, price, expected):
    monkeypatch.setattr(fp, "V2_CFG", None)
    args = fp.build_parser().parse_args(["--leg-policy", "v2", "--prob-floor", prob, "--min-price", price, "--dry-run"])
    with pytest.raises(SystemExit):
        fp.run(args, req=lambda *a: (200, {}))
    assert fp.V2_CFG["min_ask"] == expected
    assert v.load_cfg()["no_reuse_once"] is True

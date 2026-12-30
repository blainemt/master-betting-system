import json
from datetime import datetime, timedelta, timezone

import pytest

from research.live_snipe import fast_parlay_placer as fp
from research.live_snipe import leg_policy_v2 as v
from research.live_snipe import mandatory_model_gate as mg
from research.live_snipe import side_first_gate as sf


def market(ticker, k, mid):
    return dict(ticker=ticker, floor_strike=k, yes_bid=mid - .01, yes_ask=mid + .01)


@pytest.mark.parametrize("side,k,lean,ok", [
    ("yes", 9.5, "over", True),
    ("no", 24.5, "over", False),
    ("yes", 24.5, "over", False),
    ("no", 9.5, "over", False),
    ("no", 24.5, "under", True),
    ("yes", 9.5, "under", False),
    ("no", 9.5, "under", False),
    ("yes", 24.5, "under", False),
    ("yes", 15.5, "over", False),
])
def test_direction(side, k, lean, ok):
    assert (sf.decision(side, k, 15.5, lean) is None) is ok


def predictions(root, sport, date, player, mean):
    p = root / "data/predictions"
    p.mkdir(parents=True, exist_ok=True)
    (p / (sport + "_" + date + ".json")).write_text(json.dumps(
        {"players": {sf.norm(player): {"display": player, "markets": {"player_points": {"mean": mean}}}}}))


def test_discovers_main_line_and_uses_own_sport(tmp_path):
    predictions(tmp_path, "nba", "2026-12-30", "Player One", 18)
    predictions(tmp_path, "nhl", "2026-12-30", "Player One", 1)
    rows = [
        market("KXNBAPTS-26DEC30CHIATL-CHI1-10", 9.5, .9),
        market("KXNBAPTS-26DEC30CHIATL-CHI1-16", 15.5, .5),
        market("KXNBAPTS-26DEC30CHIATL-CHI1-25", 24.5, .1),
    ]
    calls = []

    def fetch(method, path, body):
        calls.append((method, path))
        return 200, {"markets": rows}

    ctx = sf.Context(tmp_path, "2026-12-30", fetch=fetch)
    yes = dict(ticker="KXNBAPTSPROT-26DEC30CHIATL-CHI1-10", side="yes", player="Player One", floor_strike=9.5)
    no = dict(ticker="KXNBAPTSPROT-26DEC30CHIATL-CHI1-25", side="no", player="Player One", floor_strike=24.5)
    ml = dict(ticker="KXNBAGAME-26DEC30CHIATL-CHI", side="yes")
    unknown = dict(ticker="KXNBAPTS-26DEC30ORLCHA-ORL2-10", side="yes", player="Unknown")
    kept, dropped = ctx.filter([yes, no, ml, unknown])
    assert [l["ticker"] for l in kept] == [yes["ticker"], ml["ticker"], unknown["ticker"]]
    assert dropped[0]["side"] == "no" and dropped[0]["stage"] == "side_first"
    assert kept[0]["side_first"]["main_line"] == 15.5
    assert kept[0]["side_first"]["lean"] == "over"
    assert ctx.stats["missing"] == 1
    assert len(calls) == 1 and calls[0][0] == "GET"


def test_game_totals_and_spreads(tmp_path):
    p = tmp_path / "data/model_gate_cache"
    p.mkdir(parents=True)
    (p / "gamelines_nba_2026-12-30.json").write_text(json.dumps({"games": {
        "CHIATL": {"home": {"kalshi": "ATL"}, "away": {"kalshi": "CHI"},
                   "samples": [[110, 100], [112, 102], [108, 98]]}}}))
    legs = [
        dict(ticker="KXNBATOTAL-26DEC30CHIATL-230", side="no", floor_strike=229.5, main_line=219.5),
        dict(ticker="KXNBATOTAL-26DEC30CHIATL-190", side="yes", floor_strike=189.5, main_line=219.5),
        dict(ticker="KXNBASPREAD-26DEC30CHIATL-ATL3", side="yes", floor_strike=2.5, main_line=5.5),
        dict(ticker="KXNBASPREAD-26DEC30CHIATL-ATL12", side="no", floor_strike=11.5, main_line=5.5),
    ]
    kept, dropped = sf.Context(tmp_path, "2026-12-30").filter(legs)
    assert [l["ticker"] for l in kept] == [legs[0]["ticker"], legs[2]["ticker"]]
    assert [l["ticker"] for l in dropped] == [legs[1]["ticker"], legs[3]["ticker"]]


def test_placer_default_on_for_pool_and_prebuilt(tmp_path, monkeypatch):
    now = datetime.now(timezone.utc)
    start = now + timedelta(days=2)
    day = start.astimezone(fp.PT).date().isoformat()
    tok = v.day_token(day)
    predictions(tmp_path, "nba", day, "One", 18)
    predictions(tmp_path, "nhl", day, "Unused", 1)
    legs = [
        dict(ticker=f"KXNBAPTSPROT-{tok}CHIATL-CHIONE1-10", side="yes", player="One", main_line=15.5),
        dict(ticker=f"KXNBAPTSPROT-{tok}CHIATL-CHIONE2-25", side="no", player="One", main_line=15.5),
        dict(ticker=f"KXNBAPTSPROT-{tok}ORLCHA-ORLTWO1-10", side="yes", player="Two", main_line=15.5, model_mean=18),
    ]
    markets = {}
    for l in legs:
        t = l["ticker"]
        yes = (.90, .89) if l["side"] == "yes" else (.11, .10)
        m = dict(ticker=t, status="active", floor_strike=float(t.split("-")[-1]) - .5,
                 rules_secondary="This Contract is designated as protected.",
                 yes_ask_dollars=str(yes[0]), yes_bid_dollars=str(yes[1]),
                 no_ask_dollars=str(round(1-yes[1], 2)), no_bid_dollars=str(round(1-yes[0], 2)))
        markets[t] = m
        markets[v.twin_ticker(t)] = dict(m, ticker=v.twin_ticker(t))

    def fetch(method, path, body=None):
        assert method == "GET"
        t = path.rsplit("/", 1)[-1]
        return (200, {"market": markets[t]}) if t in markets else (404, {})

    def enrich(ls, slate, repo):
        return [dict(l, model_p=.96, model_mean=18, projected_minutes=34,
                     model_generated=now.isoformat(), injury_fetched_at=now.isoformat(),
                     injury_status="Not listed", sharp_commence_utc=start.isoformat(), phase="pregame") for l in ls]

    monkeypatch.setattr(fp, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(fp, "V2_CFG", None)
    monkeypatch.setattr(v, "enrich", enrich)
    monkeypatch.setattr(v, "prior_usage", lambda *a: {})
    monkeypatch.setattr(mg, "prop_model_lookup", lambda l: dict(
        model_p=.96, generated=now, path="test", source="test",
        player_rec=dict(projected_minutes=34, foul_risk=False)))
    monkeypatch.setattr(mg, "load_injuries", lambda n: {"nba": {"ok": True, "players": {}}})
    monkeypatch.setattr(mg, "load_trades", lambda *a, **k: {"ok": True, "players": {}})
    monkeypatch.setattr(mg, "load_extra_filters", lambda: {"ok": True, "filters": {}})
    monkeypatch.setattr(mg, "LOG_PATH", tmp_path / "gate.jsonl")
    pool = tmp_path / "pool.json"
    pool.write_text(json.dumps(legs))

    def run(source, *extra):
        a = fp.build_parser().parse_args(source + ["--stake", "1", "--skip-audit", "--slate-date", day,
                                                   "--live-games", "0", "--receipt-dir", str(tmp_path / "r")] + list(extra))
        return fp.run(a, req=fetch)

    assert v.load_cfg()["side_first_gate"] is True and sf.enabled({})
    on = run(["--pool", str(pool), "--ladder", "1.2"])
    assert on["non_get_calls"] == 0
    assert on["wave_controls"]["side_first_gate"]["rejected"] == 1
    assert (legs[1]["ticker"], "no") not in [(l["ticker"], l["side"]) for r in on["rungs"] for l in r["legs"]]
    off = run(["--pool", str(pool), "--ladder", "1.2", "--side-first-gate", "off"])
    assert off["wave_controls"]["side_first_gate"] == {"enabled": False}
    yes_against = dict(legs[2], ticker=f"KXNBAPTSPROT-{tok}ORLCHA-ORLTWO1-25")
    t = yes_against["ticker"]
    m = dict(markets[legs[2]["ticker"]], ticker=t, floor_strike=24.5)
    markets[t] = m
    markets[v.twin_ticker(t)] = dict(m, ticker=v.twin_ticker(t))
    pool.write_text(json.dumps([legs[0], yes_against, legs[2]]))
    pre = run(["--rungs", "1.2=" + str(pool)])
    assert any(d.get("stage") == "side_first" for r in pre["rungs"] for d in r["dropped"]), pre
    assert all(t != l["ticker"] for r in pre["rungs"] for l in r["legs"])

    result = dict(legs=[dict(legs[1], side_first=dict(lean="over", line=24.5, main_line=15.5))],
                  side_first_gate=True, _quoted=True)
    monkeypatch.setattr(mg, "gate_legs", lambda legs, **kw: {"summary": {}, "rejected": [], "kept": legs})
    assert fp.accept_quoted_rung(fetch, result, min_fill_ratio=0)["decision"] == "refuse_side_first_gate"

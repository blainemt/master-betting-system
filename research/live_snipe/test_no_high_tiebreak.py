import json
from datetime import datetime, timedelta, timezone

import pytest

from research.live_snipe import fast_parlay_placer as fp
from research.live_snipe import leg_policy_v2 as v
from research.live_snipe import mandatory_model_gate as mg


def leg(player="CHIA", side="yes", ask=0.90, game="CHIATL", **kw):
    rung = 10 if side == "yes" else 30
    d = dict(ticker=f"KXNBAPTSPROT-26DEC30{game}-{player}1-{rung}", side=side, sport="NBA",
             player=player, side_ask=ask, side_bid=ask - 0.01, model_p=0.92, raw_model_p=0.95,
             model_mean=20, projected_minutes=34, cal_source="v2:test",
             model_gate={"ok": True, "model_p": 0.95})
    d.update(kw)
    return d


def cfg(**kw):
    return dict(v.load_cfg(), floor=0.85, fallback_floor=0.85, _tiebreak_require_gate=True, **kw)


@pytest.mark.parametrize("risk", [
    {"role": "low"}, {"pregame_starter": False}, {"role": "bench"}, {"foul_risk": True},
    {"blowout_prob": 0.6}, {"projected_minutes": 26},
])
def test_minutes_risk_switches_to_no_high_by_default(risk):
    y = leg(side="yes", **risk)
    n = leg(side="no", ask=0.90, **risk)
    other = leg("ORLB", game="ORLCHA", side="yes")
    out, n_changed = v.apply_no_high_tiebreak([y, other], [y, n, other], cfg())
    assert n_changed == 1
    assert out[0]["ticker"] == n["ticker"] and out[0]["side"] == "no"
    assert out[1] == other
    off, count = v.apply_no_high_tiebreak([y, other], [y, n, other], cfg(no_high_tiebreak=False))
    assert off == [y, other] and count == 0


def test_secure_player_price_and_wrong_shapes_unchanged():
    secure = leg()
    n = leg("ORLB", side="no", game="ORLCHA")
    assert v.apply_no_high_tiebreak([secure], [secure, n], cfg())[1] == 0
    y = leg(projected_minutes=26)
    assert v.apply_no_high_tiebreak([y], [y, dict(n, side_ask=0.93, model_gate={"ok": True, "model_p": .95})], cfg())[1] == 0
    two = dict(n, side_ask=0.88)
    assert v.apply_no_high_tiebreak([y], [y, two], cfg())[1] == 1
    wrong_no = dict(n, ticker="KXNBAPTSPROT-26DEC30ORLCHA-ORLB1-15")
    assert v.apply_no_high_tiebreak([y], [y, wrong_no], cfg())[1] == 0
    wrong_yes = dict(y, ticker="KXNBAPTSPROT-26DEC30CHIATL-CHIA1-25")
    assert v.apply_no_high_tiebreak([wrong_yes], [wrong_yes, n], cfg())[1] == 0
    nhl = dict(n, ticker="KXNHLPTS PROT".replace(" ", "") + "-26DEC30ORLCHA-ORLB1-30", sport="NHL")
    assert v.apply_no_high_tiebreak([y], [y, nhl], cfg())[1] == 0


@pytest.mark.parametrize("bad", [
    {"model_gate": {"ok": False, "model_p": .95}},
    {"model_gate": None},
    {"model_gate": {"ok": True, "model_p": .89}},
    {"model_gate": {"ok": True, "model_p": None}},
    {"side_ask": .84, "model_gate": {"ok": True, "model_p": .95}},
    {"projected_minutes": 24},
    {"projected_minutes": None},
    {"injury_status": "out"},
    {"model_p": .84},
])
def test_failed_gate_never_enters(bad):
    y = leg(projected_minutes=26)
    n = leg("ORLB", side="no", game="ORLCHA")
    n.update(bad)
    out, count = v.apply_no_high_tiebreak([y], [y, n], dict(cfg(), min_ask=.80))
    assert count == 0 and out == [y]
    y2 = dict(y, **bad)
    assert v.apply_no_high_tiebreak([y2], [y2, leg("ORLB", side="no", game="ORLCHA")], cfg())[1] == 0


def test_ladder_records_replacement_and_respects_reuse():
    y1 = leg(projected_minutes=26)
    y2 = leg("ORLB", game="ORLCHA", projected_minutes=34)
    n = leg("MIAC", side="no", game="MIADAL")
    c = cfg()
    c["ordered_ladder"] = False  # legacy tie-break builder
    built, info = v.build_ladder([y1, y2], [1.1, 1.2], c, shared_cap=2)
    built2, info2 = v.build_ladder([y1, y2], [1.1, 1.2], dict(c, _tiebreak_extra=[n]), shared_cap=2)
    first, second = built2[1.1], built2[1.2]
    assert n["ticker"] in [l["ticker"] for l in first]
    assert info2[1.1]["no_high_tiebreak_changes"] == 1
    # NO contracts are not reused across tickets.
    assert y1["ticker"] in [l["ticker"] for l in second]
    assert n["ticker"] not in [l["ticker"] for l in second]
    off, _ = v.build_ladder([y1, y2], [1.1, 1.2], dict(c, no_high_tiebreak=False, _tiebreak_extra=[n]))
    assert off == built


def test_placer_integration_uses_mandatory_gate(tmp_path, monkeypatch):
    now = datetime.now(timezone.utc)
    day = (now + timedelta(days=2)).astimezone(fp.PT).date().isoformat()
    tok = v.day_token(day)
    tip = (now + timedelta(days=2)).isoformat()

    def make(player, side, ask=.90):
        rung = 10 if side == "yes" else 30
        g = {"One": "CHIATL", "Two": "ORLCHA", "Three": "MIADAL"}[player]
        return dict(ticker=f"KXNBAPTSPROT-{tok}{g}-{g[:3]}{player.upper()}1-{rung}", side=side,
                    sport="NBA", player=player, side_ask=ask)

    one, two, three = make("One", "yes"), make("Two", "yes"), make("Three", "no")
    all_legs = [one, two, three]
    minutes = {"One": 26.0, "Two": 34.0, "Three": 34.0}
    probs = {"One": .96, "Two": .96, "Three": .96}
    protected = {"Three": True}

    def enrich(legs, slate, repo):
        out = []
        for l in legs:
            d = dict(l)
            d.update(model_p=probs[l["player"]], model_mean=20, projected_minutes=minutes[l["player"]],
                     model_generated=now.isoformat(), injury_fetched_at=now.isoformat(),
                     injury_status="Not listed", sharp_commence_utc=tip, phase="pregame")
            out.append(d)
        return out

    def lookup(l):
        p = l.get("player")
        if p not in minutes:
            return None
        return dict(model_p=probs[p], generated=now, path="test", source="test",
                    player_rec=dict(projected_minutes=minutes[p], foul_risk=False))

    monkeypatch.setattr(v, "enrich", enrich)
    monkeypatch.setattr(v, "prior_usage", lambda *a, **k: {})
    monkeypatch.setattr(mg, "prop_model_lookup", lookup)
    monkeypatch.setattr(mg, "load_injuries", lambda n: {"nba": {"ok": True, "players": {}}})
    monkeypatch.setattr(mg, "load_trades", lambda *a, **k: {"ok": True, "players": {}})
    monkeypatch.setattr(mg, "load_extra_filters", lambda: {"ok": True, "filters": {}})
    monkeypatch.setattr(mg, "LOG_PATH", tmp_path / "gate.jsonl")

    markets = {}
    for l in all_legs:
        t = l["ticker"]
        m = dict(ticker=t, status="active", floor_strike=float(t.split("-")[-1]) - .5,
                 rules_secondary="This Contract is designated as protected.")
        yes = (.90, .89) if l["side"] == "yes" else (.11, .10)
        m.update(yes_ask_dollars=str(yes[0]), yes_bid_dollars=str(yes[1]),
                 no_ask_dollars=str(round(1-yes[1], 2)), no_bid_dollars=str(round(1-yes[0], 2)))
        markets[t] = m
        markets[v.twin_ticker(t)] = dict(m, ticker=v.twin_ticker(t))

    def req(method, path, body=None):
        assert method == "GET"
        t = path.rsplit("/", 1)[-1]
        return (200, {"market": markets[t]}) if t in markets else (404, {})

    pool = tmp_path / "pool.json"
    pool.write_text(json.dumps({"legs": [one, two], "no_high_tiebreak_legs": [three]}))

    def run(*extra):
        args = fp.build_parser().parse_args([
            "--pool", str(pool), "--leg-policy", "v2", "--ladder", "1.2",
            "--model-gate-floor", ".85", "--prob-floor", ".85", "--prob-floor-fallback", ".85",
            "--min-price", ".85", "--slate-date", day, "--skip-audit", "--live-games", "0", *extra])
        s = fp.run(args, req=req)
        return [(l["ticker"], l["side"]) for l in s["rungs"][0]["legs"]]

    assert (three["ticker"], "no") in run()
    assert (one["ticker"], "yes") in run("--no-high-tiebreak", "off")
    assert (three["ticker"], "no") not in run("--no-high-tiebreak", "off")
    probs["Three"] = .89
    assert (one["ticker"], "yes") in run()
    probs["Three"] = .96
    minutes["Three"] = 20
    assert (three["ticker"], "no") not in run()
    minutes["Three"] = 34
    markets[three["ticker"]]["rules_secondary"] = "normal rules"
    assert (three["ticker"], "no") not in run()
    assert fp.standing_rule_problems(fp.refresh_leg(three, markets[v.twin_ticker(three["ticker"])]),
                                     min_price=.85, max_price=.99, max_spread=.08)


@pytest.fixture(autouse=True)
def restore_placer_policy(monkeypatch):
    monkeypatch.setattr(fp, "V2_CFG", fp.V2_CFG)

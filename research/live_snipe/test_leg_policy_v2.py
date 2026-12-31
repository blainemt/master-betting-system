import math
from datetime import datetime, timezone
from research.live_snipe import leg_policy_v2 as v

NOW = datetime(2026, 12, 29, 14, tzinfo=timezone.utc)
CFG = v.load_cfg()


def prop(pl="CHIA", stat="PTS", g="CHIATL", ask=0.94, bid=0.92, **kw):
    d = dict(ticker=f"KXNBA{stat}PROT-26DEC29{g}-{pl}1-10", side="yes", sport="NBA", side_ask=ask, side_bid=bid,
             model_p=0.88, model_generated="2026-12-29T12:00:00Z", injury_fetched_at="2026-12-29T12:00:00Z",
             injury_status="Not listed", sharp_commence_utc="2026-12-30T00:00:00Z", phase="pregame")
    d.update(kw)
    return d


def test_screen():
    l = prop()
    tw = {v.twin_ticker(l["ticker"]): {"yes_bid_dollars": "0.91", "yes_ask_dollars": "0.93"}}
    k, d = v.screen([l], CFG, "2026-12-29", tw, NOW)
    assert k and k[0]["raw_model_p"] == 0.88 and 0.90 < k[0]["model_p"] < 0.93 and k[0]["cal_source"].startswith("v2:twin")
    bad = [prop(model_p=None), prop(phase="live"), prop(injury_status="Questionable"), prop(bid=0.85),
           prop(injury_fetched_at="2026-12-27T08:00:00Z"), prop(ask=0.99, bid=0.97),
           prop(ticker="KXNBAPTSPROT-26DEC30CHIATL-CHIA1-10"), prop(sport="MLB")]
    for b in bad:
        k, d = v.screen([b], CFG, "2026-12-29", {}, NOW)
        assert not k and len(d) == 1
    k, _ = v.screen([prop()], CFG, "2026-12-29", {}, NOW, prior={v.unit(prop()): 4})
    assert not k


def test_ladder():
    CFG = dict(globals()["CFG"], ordered_ladder=False)  # legacy shared-cap builder
    gs = ["CHIATL", "ORLCHA", "LACIND", "MIADAL", "SASMEM", "MILOKC", "BKNPOR", "PHISAC"]
    c = [prop(pl=g[:3] + chr(65 + i), stat=s, g=g, ask=a, bid=a - 0.02, model_p=a - 0.01)
         for g in gs for i in range(8) for s, a in (("PTS", 0.95), ("REB", 0.92), ("AST", 0.88))]
    c, _ = v.screen(c, CFG, "2026-12-29", {}, NOW)
    r, info = v.build_ladder(c, [3, 5, 10], CFG)
    seen = {}
    for t, legs in r.items():
        assert v.combo_ok(legs, CFG) and info[t]["target_met"]
        for l in legs:
            seen[v.unit(l)] = seen.get(v.unit(l), 0) + 1
    assert max(seen.values()) <= 2
    assert math.isclose(v.posted_target(50, dict(CFG, aim_for_fill=True)) * v.fill_ratio(v.posted_target(50, dict(CFG, aim_for_fill=True)), CFG), 50, rel_tol=1e-3)

    big, bi = v.build_ladder(c, [50, 100, 250, 500, 1000], CFG)
    ms = [bi[k]["posted_target"] and math.prod(1 / l["side_ask"] for l in big[k]) for k in sorted(big)]
    assert all(v.combo_ok(x, CFG) for x in big.values()) and ms[0] >= 50


def test_nhl_and_team():
    n = dict(prop(), ticker="KXNHLSOTPROT-26DEC29CARPIT-PITS40-1", sport="NHL", injury_fetched_at=None)
    assert v.screen([n], CFG, "2026-12-29", {}, NOW)[0]
    m = dict(ticker="KXNBAGAME-26DEC29MILOKC-OKC", side="yes", sport="NBA", side_ask=0.9, side_bid=0.89,
             sharp_commence_utc="2026-12-30T01:00:00Z")
    assert not v.screen([m], CFG, "2026-12-29", {}, NOW)[0]
    k, _ = v.screen([dict(m, sharp_p=0.885, sharp_source="odds_api_h2h", sharp_age_min=5)], CFG, "2026-12-29", {}, NOW)
    assert k[0]["cal_source"] == "v2:mid+book"

def test_ensure(tmp_path):
    from research.live_snipe import ensure_forecasts as e
    assert not e.ensure("2026-12-29", root=tmp_path)["ok"]
    r = type("R", (), dict(returncode=1, stdout="", stderr="No dated NHL games"))
    assert e.ensure("2026-12-29", run=True, root=tmp_path, sports=("nhl",), runner=lambda *a, **k: r)["sports"][0]["fresh"]

def test_ncaab_allowed_with_existing_v2_checks(monkeypatch):
    from research.live_snipe import game_line_model as glm
    monkeypatch.setattr(glm, "game_model_lookup", lambda l: {
        "model_p": 0.94, "generated": "2026-12-29T13:00:00Z", "source": "test_game_model"})
    base = dict(side="yes", side_ask=0.9, side_bid=0.89, sharp_p=0.89, sharp_source="odds_api_h2h",
                sharp_age_min=5, sharp_commence_utc="2026-12-30T01:00:00Z")
    ncaab = [
        ("KXNCAAMBGAME-26DEC29DUKEUNC-DUKE", "yes"),
        ("KXNCAAMBSPREAD-26DEC29DUKEUNC-UNC25", "no"),
        ("KXNCAAMBTOTAL-26DEC29DUKEUNC-110", "no"),
    ]
    for t, side in ncaab:
        for sp in ("NCAAB", "NCAAMB", "CBB", None):
            l = dict(base, ticker=t, side=side)
            if sp is not None:
                l["sport"] = sp
            k, d = v.screen([l], CFG, "2026-12-29", {}, NOW)
            assert len(k) == 1 and not d, (t, sp, d)
            assert k[0]["cal_source"].startswith("v2:")
        missing = dict(base, ticker=t, side=side, sport="NCAAB", sharp_p=None)
        k, d = v.screen([missing], CFG, "2026-12-29", {}, NOW)
        assert len(k) == 1 and not d
        assert k[0]["raw_model_p"] == 0.94
        with monkeypatch.context() as m:
            m.setattr(glm, "game_model_lookup", lambda l: None)
            k, d = v.screen([missing], CFG, "2026-12-29", {}, NOW)
            assert not k and "no in-house game model_p" in d[0]["reasons"]

    p = dict(prop(), ticker="KXNCAAMBPTSPROT-26DEC29DUKEUNC-DUKEA1-10", sport="NCAAB")
    assert v.screen([p], CFG, "2026-12-29", {}, NOW)[0]
    k, d = v.screen([dict(p, model_p=None)], CFG, "2026-12-29", {}, NOW)
    assert not k and "no in-house model_p" in d[0]["reasons"]

    excluded = [
        ("KXNCAAWBGAME-26DEC29DUKEUNC-DUKE", "EXCLUDED"),
        ("KXNCAAWBGAME-26DEC29DUKEUNC-DUKE", "NCAAB"),
        ("KXNCAAWBGAME-26DEC29DUKEUNC-DUKE", None),
        ("KXEPLGAME-26DEC29ARSCHE-ARS", "EXCLUDED"),
        ("KXEPLGAME-26DEC29ARSCHE-ARS", None),
    ]
    for t, sp in excluded:
        l = dict(base, ticker=t)
        if sp is not None:
            l["sport"] = sp
        k, d = v.screen([l], CFG, "2026-12-29", {}, NOW)
        assert not k and any("not allowed" in w for w in d[0]["reasons"]), (t, sp, d)

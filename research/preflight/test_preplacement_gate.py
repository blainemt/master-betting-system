"""PFC-2 tests: 4-pillar pre-bet audit + immutable receipt schema.

Local only: no network (sharp payloads are supplied), no orders, receipts only in tmp_path.
Run: python3 -m pytest -q research/preflight/test_preplacement_gate.py
"""
import copy
import json
import os
import stat
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research.preflight import prebet_audit as pa  # noqa: E402
from research.live_snipe import preplacement_gate as gate  # noqa: E402

PT = timezone(timedelta(hours=-8))
NOW = datetime(2026, 12, 26, 15, 0, tzinfo=PT)
TIP = "2026-12-26T19:00:00-08:00"


def leg(ticker, side="no", ask=0.88, **kw):
    d = {"ticker": ticker, "side": side, "side_ask": ask, "model_p": 0.90, "p_cal": 0.91,
         "tip": TIP, "status": "active", "player": kw.pop("player", None)}
    d.update(kw)
    return d


def kalshi_ticket(**kw):
    t = {"ticket_id": "T_TEST_50", "slate_date": "2026-12-26", "stake": 1.0, "legs": [
        leg("KXNBAPTS-26DEC26DETORL-DETCADE1-30", "no", player="Cade X"),
        leg("KXNBAGAME-26DEC26PHXDAL-PHX", "yes"),
        leg("KXNHLGAME-26DEC26TORMTL-TOR", "yes"),
    ]}
    t.update(kw)
    return t


def dabble_slip(n=16, **kw):
    legs = [{"player": f"P{i}", "league": "nba" if i % 2 else "nhl", "stat": "points", "line": 1.5,
             "side": "less", "selection": "under", "short": "TOR @ MTL", "p_est": 0.7,
             "start_utc": "2026-12-27T03:00:00+00:00"} for i in range(n)]
    s = {"slip_id": "2026-12-26_dabble16_test", "date": "2026-12-26", "legs": legs}
    s.update(kw)
    return s


def audit(ticket, **kw):
    base = dict(now=NOW, sharp_mode="none", load_slate_history=False, prior_tickets=[],
                injury_index={}, goalie_confirmations={}, game_states={}, context={})
    base.update(kw)
    return pa.audit_ticket(ticket, **base)


def checks(rec, name, status=None):
    out = []
    for k in ("blocks", "flags", "unverified"):
        out += [c for c in rec[k] if c["check"] == name and (status is None or c["status"] == status)]
    return out


# ------------------------------------------------------------ pillar 1

def test_missing_prot_on_yes_player_prop_blocks():
    t = kalshi_ticket()
    t["legs"].append(leg("KXNBAREB-26DEC26MEMLAC-LACBLOPEZ11-4", "yes", player="Brook Lopez"))
    rec = audit(t)
    assert checks(rec, "prot_mandatory_yes_player_prop", "BLOCK")
    assert rec["pillars"]["standing_rules"]["status"] == "BLOCK"


def test_prot_yes_player_prop_passes_and_no_props_exempt():
    t = kalshi_ticket()
    t["legs"].append(leg("KXNBAREBPROT-26DEC26MEMLAC-LACBLOPEZ11-4", "yes", player="Brook Lopez"))
    rec = audit(t)
    assert not checks(rec, "prot_mandatory_yes_player_prop")
    assert rec["legs"][3]["checks"]["prot_yes_player_prop"] == "PASS"
    # NO player props do not need *PROT
    assert rec["legs"][0]["checks"].get("prot_yes_player_prop") is None


def test_protected_picks_flag_counts_as_prot():
    t = kalshi_ticket()
    t["legs"].append(leg("KXNHLPTS-26DEC26TORMTL-TORAM34-2", "yes", protected_picks=True))
    assert not checks(audit(t), "prot_mandatory_yes_player_prop")


def test_yes_game_line_does_not_need_prot():
    rec = audit(kalshi_ticket())
    assert not checks(rec, "prot_mandatory_yes_player_prop")




def test_ncaab_allowed_on_kalshi_and_dabble():
    t = kalshi_ticket()
    t["legs"].append(leg("KXNCAAMBGAME-26DEC26DUKEUNC-DUKE", "yes"))
    rec = audit(t)
    assert not checks(rec, "zero_ncaab_on_kalshi", "BLOCK")
    assert rec["pillars"]["standing_rules"]["status"] == "PASS"
    t["legs"].append(leg("KXNCAAMBPTS-26DEC26DUKEUNC-DUKEA1-10", "yes", player="A Player"))
    assert checks(audit(t), "prot_mandatory_yes_player_prop", "BLOCK")
    w = kalshi_ticket()
    w["legs"].append(leg("KXNCAAWBGAME-26DEC26UCONNSC-UCONN", "yes"))
    assert checks(audit(w), "zero_ncaawb_on_kalshi", "BLOCK")
    d = dabble_slip()
    d["legs"][0]["league"] = "ncaab"
    rec = audit(d)
    assert rec["venue"] == "dabble"
    assert rec["pillars"]["standing_rules"]["status"] == "PASS"


def test_ncaab_sport_field_allowed_but_other_audit_checks_remain():
    t = kalshi_ticket()
    t["legs"][1]["sport"] = "CBB"
    rec = audit(t)
    assert not checks(rec, "zero_ncaab_on_kalshi", "BLOCK")
    assert rec["pillars"]["standing_rules"]["status"] == "PASS"
    t["legs"][1]["p_cal"] = None
    t["legs"][1]["model_p"] = None
    rec = audit(t)
    assert checks(rec, "calibrated_model_p", "BLOCK")
    assert checks(rec, "unscreened_price_proxy", "BLOCK")


# ------------------------------------------------------------ Dabble 16

def test_dabble_exactly_16_passes():
    rec = audit(dabble_slip(16))
    assert not checks(rec, "dabble_exactly_16_legs")


@pytest.mark.parametrize("n", [6, 8, 15, 17])
def test_dabble_not_16_blocks(n):
    rec = audit(dabble_slip(n))
    assert checks(rec, "dabble_exactly_16_legs", "BLOCK")
    assert rec["pillars"]["standing_rules"]["status"] == "BLOCK"


@pytest.mark.parametrize("ticker,sport", [
    ("KXEPLGAME-26DEC26ARSCHE-ARS", None),
    ("KXATPMATCH-26DEC26SINALC-SIN", None),
    ("KXUFCFIGHT-26DEC26AAA-AAA", None),
    ("KXNBAGAME-26DEC26PHXDAL-PHX", "soccer"),
    ("KXNBAGAME-26DEC26PHXDAL-PHX", "tennis"),
    ("KXNBAGAME-26DEC26PHXDAL-PHX", "ufc"),
])
def test_non_core_sport_blocks(ticker, sport):
    t = kalshi_ticket()
    extra = leg(ticker, "yes")
    if sport:
        extra["sport"] = sport
    t["legs"].append(extra)
    assert checks(audit(t), "core_6_sports_only", "BLOCK")


def test_all_core_6_sports_allowed():
    d = dabble_slip(16)
    for i, sp in enumerate(("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")):
        d["legs"][i]["league"] = sp
    assert audit(d)["pillars"]["standing_rules"]["status"] == "PASS"


# ------------------------------------------------------------ pillar 2

def test_raw_uncalibrated_model_p_blocks():
    t = kalshi_ticket()
    t["legs"][0].pop("p_cal")
    rec = audit(t)
    assert checks(rec, "calibrated_model_p", "BLOCK")


def test_calibrated_p_variants_pass():
    t = kalshi_ticket()
    t["legs"][0].pop("p_cal")
    t["legs"][0]["model_p_basis"] = "calibrated alt_ladder"
    t["legs"][1]["cal_p"] = t["legs"][1].pop("p_cal")
    rec = audit(t)
    assert not checks(rec, "calibrated_model_p")


def test_sharp_disagreement_over_7pp_blocks():
    t = kalshi_ticket()
    t["legs"][0]["p_cal"] = 0.90
    t["legs"][0]["sharp_no_vig_p"] = 0.80  # +10 pp
    t["legs"][1]["p_cal"] = 0.85
    t["legs"][1]["sharp_no_vig_p"] = 0.80  # +5 pp -> ok
    rec = audit(t)
    hits = checks(rec, "sharp_disagreement_gt_7pp", "BLOCK")
    assert len(hits) == 1 and hits[0]["leg_index"] == 0


def test_sharp_consensus_from_odds_api_payload_and_redaction():
    payload = {"nba": {"fetched_at": NOW, "payload": [{
        "away_team": "Phoenix Suns", "home_team": "Dallas Mavericks",
        "bookmakers": [
            {"key": "pinnacle", "markets": [{"key": "h2h", "outcomes": [
                {"name": "Phoenix Suns", "price": 1.25}, {"name": "Dallas Mavericks", "price": 4.20},
            ]}]},
            {"key": "draftkings", "markets": [{"key": "h2h", "outcomes": [
                {"name": "Phoenix Suns", "price": 1.15}, {"name": "Dallas Mavericks", "price": 5.50},
            ]}]},
        ],
    }]}}
    t = kalshi_ticket(legs=[leg("KXNBAGAME-26DEC26PHXDAL-PHX", "yes", p_cal=0.90,
                                away_team="Phoenix Suns", home_team="Dallas Mavericks",
                                team_name="Phoenix Suns")])
    rec = audit(t, sharp_payloads=payload)
    sh = rec["pillars"]["probability_sharp"]["legs"][0]["sharp"]
    # pinnacle no-vig: (1/1.25)/(1/1.25+1/4.20) = 0.8 / 1.038095 = 0.770642 -> >7pp diff from 0.90
    assert sh["status"] == "PASS" and sh["books"] == ["pinnacle"]
    assert 0.76 < sh["sharp_no_vig_p"] < 0.78
    assert checks(rec, "sharp_disagreement_gt_7pp", "BLOCK")
    # redaction never leaks apiKey
    assert "SECRET" not in pa._redact("https://api.the-odds-api.com/?apiKey=SECRET&x=1")


def test_missing_sharp_marks_unverified_not_pass():
    rec = audit(kalshi_ticket())
    assert checks(rec, "sharp_consensus", "UNVERIFIED")
    assert rec["pillars"]["probability_sharp"]["status"] == "UNVERIFIED"


def test_unscreened_price_proxy_blocks_and_screened_flags():
    t = kalshi_ticket()
    t["legs"][0]["market_fallback"] = True
    t["legs"][1]["price_proxy"] = True
    t["legs"][1]["price_proxy_screened"] = True
    rec = audit(t)
    b = checks(rec, "unscreened_price_proxy", "BLOCK")
    f = checks(rec, "unscreened_price_proxy", "FLAG")
    assert len(b) == 1 and b[0]["leg_index"] == 0
    assert len(f) == 1 and f[0]["leg_index"] == 1


# ------------------------------------------------------------ pillar 3

def test_injury_freshness_and_player_status():
    fresh = {"nba": {"reported_at": (NOW - timedelta(minutes=20)).isoformat(),
                     "source": "snap", "players": {"cade x": "Out", "q guy": "Questionable"}},
             "nhl": {"reported_at": (NOW - timedelta(minutes=150)).isoformat(),
                     "source": "snap", "players": {}}}
    t = kalshi_ticket()
    t["legs"].append(leg("KXNBAPTS-26DEC26DETORL-ORLQGUY1-20", "no", player="Q Guy"))
    rec = audit(t, injury_index=fresh)
    assert checks(rec, "player_availability", "BLOCK")  # Cade X Out
    assert checks(rec, "player_availability", "FLAG")   # Q Guy Questionable
    assert checks(rec, "injury_report_fresh", "FLAG")   # NHL 150 min stale
    ir = rec["pillars"]["availability_context"]["injury_reports"]
    assert ir["nba"]["reported_at_utc"] and ir["nba"]["reported_at_pt"] and ir["nba"]["age_min"] == 20.0


def test_nhl_goalie_confirmed_vs_likely_vs_missing():
    t = kalshi_ticket(legs=[leg("KXNHLGAME-26DEC26TORMTL-TOR", "yes")])
    ok = {"TOR@MTL": {"away_status": "CONFIRMED", "home_status": "CONFIRMED", "as_of": NOW.isoformat()}}
    assert not checks(audit(t, goalie_confirmations=ok), "nhl_starting_goalies_confirmed")
    likely = {"TOR@MTL": {"away_status": "LIKELY", "home_status": "CONFIRMED", "as_of": NOW.isoformat()}}
    assert checks(audit(t, goalie_confirmations=likely), "nhl_starting_goalies_confirmed", "FLAG")
    assert checks(audit(t, goalie_confirmations={}), "nhl_starting_goalies_confirmed", "UNVERIFIED")


def test_closed_settled_and_already_started_legs_block():
    t = kalshi_ticket(legs=[
        leg("KXNBAGAME-26DEC26PHXDAL-PHX", "yes", status="settled"),
        leg("KXNBAGAME-26DEC26DETCHI-DET", "yes", tip="2026-12-26T14:00:00-08:00"),
        leg("KXNBAGAME-26DEC26LALBOS-LAL", "yes", closed=True),
    ])
    rec = audit(t)
    assert len(checks(rec, "zero_closed_settled_started", "BLOCK")) == 3
    # live leg is allowed even if tip is in the past
    t2 = kalshi_ticket(legs=[leg("KXNBAGAME-26DEC26DETCHI-DET", "yes",
                                 tip="2026-12-26T14:00:00-08:00", live=True)])
    assert not checks(audit(t2), "zero_closed_settled_started")


def test_context_fields_present_and_unverified_when_missing():
    rec = audit(kalshi_ticket())
    ctx = rec["pillars"]["availability_context"]["context"]
    assert ctx["officials"]["status"] == "UNVERIFIED"
    assert ctx["weather"]["status"] == "UNVERIFIED"
    assert ctx["pace"]["status"] == "UNVERIFIED"
    rec2 = audit(kalshi_ticket(), context={"officials": {"g": ["Ref A"]},
                                           "weather": {"g": {"temp": 55}},
                                           "pace": {"g": {"pace": 101.2}}})
    for k in ("officials", "weather", "pace"):
        assert rec2["pillars"]["availability_context"]["context"][k]["status"] == "PASS"


# ------------------------------------------------------------ pillar 4

def test_duplicate_no_leg_across_tickets_blocks(monkeypatch):
    from research.preflight import prebet_audit
    prior = [{"ticket_id": "EARLIER", "legs": [
        {"ticker": "KXNBAPTSPROT-26DEC26DETORL-DETCADE1-30", "side": "no"}]}]
    monkeypatch.setattr(prebet_audit, "_no_reuse_across_ladders_allowed", lambda: True)
    rec = audit(kalshi_ticket(), prior_tickets=prior)
    assert checks(rec, "no_duplicate_no_legs_across_tickets", "FLAG")
    assert not checks(rec, "no_duplicate_no_legs_across_tickets", "BLOCK")
    monkeypatch.setattr(prebet_audit, "_no_reuse_across_ladders_allowed", lambda: False)
    rec = audit(kalshi_ticket(), prior_tickets=prior)
    assert checks(rec, "no_duplicate_no_legs_across_tickets", "BLOCK")


def test_cross_ticket_contradiction_blocks():
    prior = [{"ticket_id": "EARLIER", "legs": [
        {"ticker": "KXNBAPTSPROT-26DEC26DETORL-DETCADE1-15", "side": "yes"}]}]
    rec = audit(kalshi_ticket(), prior_tickets=prior)
    assert checks(rec, "no_cross_ticket_contradictions", "BLOCK")


def test_maker_scare_off_99c_100c():
    stayed = leg("KXNBAGAME-26DEC26PHXDAL-PHX", "yes", ask=0.99, orderbook_snapshots=[
        {"orderbook_fp": {"yes_dollars": [["0.99", "500"]]}},
        {"orderbook_fp": {"yes_dollars": [["0.99", "450"]]}},
    ])
    scared = leg("KXNBAGAME-26DEC26DETCHI-DET", "yes", ask=0.99, orderbook_snapshots=[
        {"orderbook_fp": {"yes_dollars": [["0.99", "500"]]}},
        {"orderbook_fp": {"yes_dollars": [["0.96", "500"]]}},
    ])
    unver = leg("KXNBAGAME-26DEC26LALBOS-LAL", "yes", ask=0.99)
    rec = audit(kalshi_ticket(legs=[stayed, scared, unver]))
    assert rec["legs"][0]["maker_scare_off"]["status"] == "PASS"
    assert rec["legs"][1]["maker_scare_off"]["status"] == "BLOCK"
    assert rec["legs"][2]["maker_scare_off"]["status"] == "UNVERIFIED"
    assert checks(rec, "maker_scare_off_99c_100c", "BLOCK")


def test_rfq_quote_shopping_log():
    rfq = {"rfq_id": "rfq-1", "fair_mult": 100.0, "fill_multiple_net": 92.0,
           "chosen_quote": {"id": "q1", "creator_id": "maker-A", "multiple": 92.0},
           "quotes": [
               {"id": "q2", "creator_id": "maker-B", "multiple": 85.0},
               {"id": "q1", "creator_id": "maker-A", "multiple": 92.0},
               {"id": "q3", "creator_id": "maker-C", "multiple": 70.0},
           ]}
    rec = audit(kalshi_ticket(), rfq=rfq)
    ql = rec["pillars"]["microstructure_portfolio"]["rfq_quote_shopping"]
    assert ql["status"] == "PASS"
    assert ql["best_quote"]["quote_id"] == "q1" and ql["second_best_quote"]["quote_id"] == "q2"
    assert ql["maker_id"] == "maker-A" and ql["best_vs_second_spread"] == 7.0
    assert ql["fair_multiplier"] == 100.0 and ql["fill_multiplier"] == 92.0
    assert ql["fill_to_fair"] == 0.92 and ql["n_quotes_seen"] == 3


# -------------------------------------------------------- immutable receipt

def test_immutable_receipt_write_once_chmod444_and_hash_chain(tmp_path):
    r1 = audit(kalshi_ticket(ticket_id="T1"), write=True, receipt_dir=tmp_path)
    w1 = r1["receipt_write"]
    p1 = Path(w1["path"])
    assert w1["written"] is True and p1.exists()
    assert not (p1.stat().st_mode & 0o222)  # chmod 444 read-only
    v1 = pa.verify_receipt(p1)
    assert v1["ok"] and v1["read_only"] and v1["ticket_snapshot_ok"]

    # identical re-write does not overwrite the snapshot, still appends to chain
    r1b = audit(kalshi_ticket(ticket_id="T1"), write=True, receipt_dir=tmp_path)
    assert r1b["receipt_write"]["already_existed"] is True
    assert r1b["receipt_write"]["content_sha256"] == w1["content_sha256"]

    # second ticket chains off first
    r2 = audit(kalshi_ticket(ticket_id="T2"), write=True, receipt_dir=tmp_path)
    assert r2["receipt_write"]["seq"] == 3
    assert pa.verify_receipt_chain(tmp_path)["ok"] is True

    # tampering is caught by verify_receipt and verify_receipt_chain
    os.chmod(p1, stat.S_IRUSR | stat.S_IWUSR)
    blob = json.loads(p1.read_text(encoding="utf-8"))
    blob["verdict"] = "PASS"
    p1.write_text(json.dumps(blob), encoding="utf-8")
    assert pa.verify_receipt(p1)["ok"] is False
    assert pa.verify_receipt_chain(tmp_path)["ok"] is False


def test_gate_wrapper_matches_direct_audit(tmp_path):
    t = kalshi_ticket()
    a = audit(t)
    b = gate.audit_ticket_prebet(t, now=NOW, sharp_mode="none", load_slate_history=False,
                                 prior_tickets=[], injury_index={}, goalie_confirmations={},
                                 game_states={}, context={})
    assert pa.receipt_content_sha256(a) == pa.receipt_content_sha256(b)
    w = gate.write_prebet_receipt(b, tmp_path)
    assert gate.verify_prebet_receipt(w["path"])["ok"] is True

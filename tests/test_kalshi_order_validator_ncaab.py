"""College markets allowed by the shared validator; existing NFL prop block remains."""
import json
from pathlib import Path

import pytest

from scripts import kalshi_order_validator as V
from scripts import leg_provenance_check as LPC

ROOT = Path(__file__).resolve().parents[1]
NFL_PROPS = ("KXNFLPASSYDS", "KXNFLRECYDS", "KXNFLRSHYDS", "KXNFLREC",
             "KXNFLPASSCOMP", "KXNFLANYTD", "KXNFLRECPROT")


def make_leg(series, sport, **kw):
    row = {
        "ticker": f"{series}-26DEC30OREWASH-ORE7",
        "sport": sport,
        "side": "no",
        "model_p": 0.95,
        "side_ask": 0.88,
        "model_floor": 0.85,
    }
    row.update(kw)
    return row


@pytest.mark.parametrize("series", [
    "KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL", "KXNCAAMBTEAMTOTAL",
    "KXNCAAMB1HSPREAD", "KXNCAAMB1HTOTAL", "KXNCAAMBPTS",
])
@pytest.mark.parametrize("sport", ["cbb", "ncaab", "ncaamb", "mens-college-basketball", ""])
def test_ncaab_passes_by_default(series, sport):
    row = make_leg(series, sport)
    assert V.validate_order([row])["ok"]
    assert V.check_excluded_series([row]) == []


@pytest.mark.parametrize("sport", V.NCAAB_EXCLUDED_SPORTS)
def test_ncaab_identified_by_sport_passes_and_can_be_excluded(sport):
    row = make_leg("", sport, ticker="")
    assert V.validate_order([row])["ok"]
    rep = V.check_order([row], excluded_sports=V.NCAAB_EXCLUDED_SPORTS,
                        excluded_series_prefixes=("KXNCAAMB",))
    assert rep["codes"] == ["EXCLUDED_SERIES"]


@pytest.mark.parametrize("series", ["KXNCAAFSPREAD", "KXNCAAFTOTAL", "KXNCAAFTEAMTOTAL"])
def test_ncaaf_game_lines_pass_by_default(series):
    from research.live_snipe.ncaaf_admission import ncaaf_problem

    row = make_leg(series, "ncaaf",
                   model_source="models/sport_priors/team_scores.py:cfb:joint-team-scores-recovery-v1")
    assert V.validate_order([row])["ok"]
    assert ncaaf_problem(row) is None
    custom = V.check_order([row], excluded_series_prefixes=(series,))
    assert custom["codes"] == ["EXCLUDED_SERIES"]


def test_ncaaf_player_props_keep_existing_admission_checks():
    from research.live_snipe.ncaaf_admission import ncaaf_problem

    row = make_leg("KXNCAAFRECPROT", "ncaaf")
    row["ticker"] = "KXNCAAFRECPROT-26DEC30OREWASH-PLAYER-3"
    # The shared validator never excluded these; the separate NCAAF admission check still applies.
    assert V.check_excluded_series([row]) == []
    assert ncaaf_problem(row) is not None
    assert ncaaf_problem(dict(row, model_source="models/cfb/props.py")) is None


@pytest.mark.parametrize("series", NFL_PROPS)
@pytest.mark.parametrize("side", ["yes", "no"])
def test_nfl_props_remain_rejected(series, side):
    rules = json.loads((ROOT / "research/leg_provenance/rules.json").read_text())
    row = make_leg(series, "nfl", side=side, ask=0.88, p_cal=0.93,
                   tip="2026-12-31T03:00:00+00:00")
    row["ticker"] = f"{series}-26DEC30NYGPHI-PHIPLAYER-3"
    as_of = LPC.parse_ts("2026-12-30T09:30:00-08:00")
    ctx = {"file": "test", "ts": as_of, "mtime": as_of, "rules": rules}
    normalized = LPC.normalize(row, ctx, "kalshi")
    reasons, _, _, _ = LPC.evaluate(normalized, rules, as_of, {"ok": True, "detail": ""})
    assert "NFL_PROPS_OFF" in {r["rule"] for r in reasons}

    policy = json.loads((ROOT / "research/live_snipe/leg_policy_v2.json").read_text())
    assert "NFL" in policy["blocked_prop_sports"]


def test_explicit_exclusions_and_previous_disabling_options_still_work():
    ncaab = make_leg("KXNCAAMBSPREAD", "cbb")
    cfb = make_leg("KXNCAAFSPREAD", "ncaaf")
    rep = V.check_order([ncaab, cfb], excluded_series_prefixes=("KXNCAAMB", "KXNCAAF"))
    assert rep["codes"] == ["EXCLUDED_SERIES"]
    assert [v["leg_index"] for v in rep["violations"]] == [0, 1]
    assert V.check_order([ncaab, cfb], excluded_series_prefixes=(), excluded_sports=())["ok"]
    assert V.check_order([ncaab], excluded_series_prefixes=("KXNCAAMB",), check_excluded=False)["ok"]


def test_ncaab_still_subject_to_other_validator_checks():
    rows = [make_leg("KXNCAAMBSPREAD", "cbb",
                     ticker=f"KXNCAAMBSPREAD-26DEC30GAME{i}-TEAM7") for i in range(3)]
    assert V.check_order(rows[:2])["ok"]
    assert V.check_order(rows)["codes"] == ["PAPER_MODEL_LEG_CAP"]
    assert V.check_order(rows, approval_waiver="paper-cap waiver: test")["ok"]
    missing = make_leg("KXNCAAFTEAMTOTAL", "ncaaf", model_p=None)
    assert "MISSING_REQUIRED_FIELD" in V.check_order([missing])["codes"]


@pytest.mark.parametrize("series,sport", [
    ("KXNCAAMBSPREAD", "cbb"),
    ("KXNCAAFSPREAD", "ncaaf"),
    ("KXNCAAFTOTAL", "ncaaf"),
    ("KXNCAAFTEAMTOTAL", "ncaaf"),
])
def test_place_combo_dry_run_does_not_exclude_college_by_default(series, sport, tmp_path):
    from test_preplacement_gate import _pc, _pc_leg, _Mock

    row = _pc_leg(2, p=0.95, ask=0.88, ticker=f"{series}-26DEC23DUKEUNC-DUKE", sport=sport,
                  market=series)
    row["model_floor"] = 0.85
    client = _Mock()
    result = _pc([_pc_leg(1, p=0.95, ask=0.88), row], tmp_path, client=client)
    assert not any("EXCLUDED_SERIES" in str(reason) for reason in result.reasons), result.reasons

    client = _Mock()
    blocked = _pc([_pc_leg(1, p=0.95, ask=0.88), row], tmp_path, client=client,
                  excluded_series_prefixes=(series,))
    assert not blocked.allowed
    assert "validator:EXCLUDED_SERIES[1]" in blocked.reasons
    assert client.calls == []


def test_place_combo_explicit_ncaab_exclusion_covers_sport_only_leg(tmp_path):
    from test_preplacement_gate import _pc, _pc_leg, _Mock

    row = _pc_leg(2, p=0.95, ask=0.88, ticker="unknown-market", sport="ncaab")
    client = _Mock()
    result = _pc([_pc_leg(1, p=0.95, ask=0.88), row], tmp_path, client=client,
                 excluded_series_prefixes=("KXNCAAMB",))
    assert "validator:EXCLUDED_SERIES[1]" in result.reasons, result.reasons
    assert client.calls == []

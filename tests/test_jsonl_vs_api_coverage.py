"""Coverage-script checks: lifetime walk ties, and a fake cutoff cannot drop window tickets."""
from __future__ import annotations

import gzip
import json
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT / "scripts"))
from jsonl_vs_api_coverage import (  # noqa: E402
    WINDOW_START_DEFAULT,
    compute_book,
    label_historical_event,
    load_jsonl,
    money,
    union_by_id,
)
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "kalshi_coverage" / "pull_2026-12-01.json.gz"
JSONL = ROOT / "data" / "real_kalshi_combos.jsonl"


def load_fixture():
    with gzip.open(FIXTURE, "rt") as f:
        return json.load(f)


def load_book(fake_cutoff=None):
    data = load_fixture()
    rows = load_jsonl(JSONL) if JSONL.exists() else []
    return compute_book(
        data, rows,
        window_start=WINDOW_START_DEFAULT,
        fake_cutoff=fake_cutoff,
    )


def test_union_fills_dedupes_on_fill_id():
    a = [{"fill_id": "1", "ticker": "A"}, {"fill_id": "2", "ticker": "B"}]
    b = [{"fill_id": "2", "ticker": "B-dup"}, {"fill_id": "3", "ticker": "C"}]
    out, n_dup = union_by_id(a, b, "fill_id")
    assert n_dup == 1
    assert [r["fill_id"] for r in out] == ["1", "2", "3"]
    assert out[1]["ticker"] == "B"  # first copy kept


def test_mve_only_row_joins_api_ticket():
    data = load_fixture()
    baseline = compute_book(data, [])
    ticker = baseline["window_realized"][0]["ticker"]
    joined = compute_book(data, [{"mve": ticker}])
    assert ticker in joined["jset"]
    assert joined["matched_n"] == 1
    assert joined["api_only_n"] == baseline["api_only_n"] - 1


def test_label_world_cup_and_lebron_are_guesses_not_proof():
    wc = label_historical_event("KXWCGAME-26JUN20GERCIV")
    lb = label_historical_event("KXNEXTTEAMNBA-26LJAM")
    btc = label_historical_event("BTCMINY-24DEC31")
    combo = label_historical_event("KXMVESPORTSMULTIGAMEEXTENDED-S20267F4E6682059")
    assert wc["label"] == "looks_manual" and wc["confidence"] == "guess"
    assert lb["label"] == "looks_manual" and "LeBron" in lb["reason"]
    assert btc["label"] == "looks_manual"
    assert combo["label"] == "unlabeled" and combo["confidence"] == "unknown"


def test_lifetime_walk_equals_cash_plus_mark_minus_net_deposits_within_1():
    b = load_book()
    assert b["lifetime_ties_within_1"] is True
    assert abs(b["lifetime_gap"]) <= Decimal("1")
    # Implied lifetime is cash+mark-net deposits; realized walk uses hist net + window - overlap.
    assert money(b["implied_lifetime"], 2) == money(Decimal("-2801.0178"), 2)
    assert money(b["lifetime_pnl"], 2) == money(Decimal("-2800.9242"), 2)
    assert money(b["hist"]["net"], 2) == money(Decimal("-2172.5273"), 2)
    assert money(b["window_pnl"], 2) == money(Decimal("-629.3914"), 2)


def test_fake_nov1_cutoff_keeps_window_pnl_and_no_ticket_disappears():
    base = load_book()
    fake = load_book(fake_cutoff="2026-11-01T00:00:00Z")
    assert fake["fake_cutoff_moved_fills"] > 0
    assert fake["fake_cutoff_moved_settlements"] > 0
    # Published window stays -$629.39 and no ticket drops out of the API set.
    assert money(fake["window_pnl"], 2) == money(Decimal("-629.39"), 2)
    assert money(fake["window_pnl"], 4) == money(base["window_pnl"], 4)
    assert fake["window_ticket_set"] == base["window_ticket_set"]
    assert len(fake["window_realized"]) == 271
    assert fake["window_wins"] == 12
    missing = base["window_ticket_set"] - fake["window_ticket_set"]
    assert not missing, f"tickets disappeared after fake cutoff: {sorted(missing)[:10]}"
    assert fake["lifetime_ties_within_1"] is True


def test_sep24_is_derived_from_historical_data_not_a_hardcoded_footnote():
    import jsonl_vs_api_coverage as cov
    assert not hasattr(cov, "SEP24_PRIOR_SETTLEMENT")
    b = load_book()
    sep24 = "KXMVECROSSCATEGORY-S20262329A4453E6-68983F1FB46"
    assert sep24 in b["window_ticket_set"]
    assert sep24 in b["overlap_tickers"]
    rec = next(t for t in b["window_realized"] if t["ticker"] == sep24)
    assert money(rec["pnl"], 4) == money(Decimal("-0.9945"), 4)

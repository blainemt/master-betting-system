"""Offline tests for NCAAB pair-dependence lookup and joint adjustment."""
import json
import math
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import dep_ratio as D


def test_nearest_offset_ties_go_lower():
    assert D.nearest_offset(7.5) == 5
    assert D.nearest_offset(8) == 10
    assert D.nearest_offset(12) == 10
    assert D.nearest_offset(12.5) == 10
    assert D.nearest_offset(13) == 15
    assert D.nearest_offset(22) == 20


def test_team_is_side_today_labels():
    cases = [
        ("High Point", "High Point Panthers", "Wagner Seahawks", "home"),
        ("Duke", "Duke Blue Devils", "Harvard Crimson", "home"),
        ("Columbia", "New Haven Chargers", "Columbia Lions", "away"),
        ("New Haven", "New Haven Chargers", "Columbia Lions", "home"),
        ("UConn", "Illinois Fighting Illini", "UConn Huskies", "away"),
        ("Grambling St.", "Tennessee State Tigers", "Grambling Tigers", "away"),
        ("Tennessee St.", "Tennessee State Tigers", "Grambling Tigers", "home"),
        ("Rice", "Rice Owls", "Sam Houston Bearkats", "home"),
        ("Bradley", "North Texas Mean Green", "Bradley Braves", "away"),
        ("Hawai'i", "Loyola Marymount Lions", "Hawai'i Rainbow Warriors", "away"),
        ("Mount St. Mary's", "Niagara Purple Eagles", "Mount St. Mary's Mountaineers", "away"),
        ("Merrimack", "Siena Saints", "Merrimack Warriors", "away"),
        ("Iona", "Iona Gaels", "Quinnipiac Bobcats", "home"),
        ("Sacred Heart", "Marist Red Foxes", "Sacred Heart Pioneers", "away"),
        ("Seton Hall", "Seton Hall Pirates", "Kansas State Wildcats", "home"),
        ("Norfolk St.", "Norfolk State Spartans", "Florida A&M Rattlers", "home"),
    ]
    for label, home, away, expect in cases:
        assert D.team_is_side(label, home, away) == expect, (label, home, away, D.team_is_side(label, home, away))


def test_classify_fav_vs_dog():
    fav = D.classify_spread_no(
        "Duke Blue Devils", "Harvard Crimson", -31.5, "Duke", 39.5, 129.5, 140.5
    )
    assert fav["role"] == "favorite"
    assert fav["d_total"] == 11.0
    assert fav["d_spread"] == 8.0
    dog = D.classify_spread_no(
        "Illinois Fighting Illini", "UConn Huskies", -4.5, "UConn", 7.5, 149.5, 162.5
    )
    assert dog["role"] == "dog"
    assert dog["d_total"] == 13.0
    assert dog["d_spread"] is None


def test_real_table_does_not_trigger_apply_rule():
    # Under the measured table, no primary bucket has upper CI < 0.98.
    r, cell = D.ratio_to_apply("total_yes_spread_no_fav", 10, 10)
    assert cell is not None
    assert cell["ci_hi"] >= 0.98
    assert r == 1.0
    r, cell = D.ratio_to_apply("total_yes_spread_no_fav", 12, 9)  # exact today offset
    assert r == 1.0
    r, cell = D.ratio_to_apply("ml_yes_fav_total_yes", 12)
    assert r == 1.0
    r, cell = D.ratio_to_apply("ml_yes_fav_total_yes", 8)
    assert r == 1.0


def test_lookup_prefers_exact_today_offsets():
    cell = D.lookup("total_yes_spread_no_fav", 12, 9)
    assert cell is not None
    assert cell.get("source") == "exact"
    assert cell["d_total"] == 12
    assert cell["d_spread"] == 9
    # A grid-only point snaps
    cell = D.lookup("total_yes_spread_no_fav", 10, 10)
    assert cell["d_total"] == 10 and cell["d_spread"] == 10
    assert abs(cell["ratio"] - 1.0018) < 1e-3


def _trigger_table(tmp_path):
    # Minimal table where one fav cell triggers the 0.98 rule.
    cell = dict(mode="total_yes_spread_no_fav", d_total=10, d_spread=10, n=100,
                ratio=0.90, ci_lo=0.85, ci_hi=0.94, upper_ci_lt_0_98=True,
                p_over=0.7, p_other=0.7, p_joint=0.441, p_product=0.49)
    table = {
        "meta": {"default_cohort": "regular"},
        "offsets": [5, 10, 15, 20],
        "cells": {"regular": {
            "total_yes_spread_no_fav": [cell],
            "ml_yes_fav_total_yes": [],
            "ml_yes_dog_total_yes": [],
            "total_yes_spread_no_fav_exact_today": [],
            "total_yes_spread_no_dog_exact_today": [],
        }}
    }
    path = tmp_path / "ratios.json"
    path.write_text(json.dumps(table))
    return json.loads(path.read_text())


def test_apply_rule_multiplies_only_when_upper_ci_below_0_98(tmp_path):
    table = _trigger_table(tmp_path)
    r, cell = D.ratio_to_apply("total_yes_spread_no_fav", 10, 10, table=table)
    assert r == 0.90
    legs = [
        dict(sport="cbb", game="1", market="KXNCAAMBTOTAL", side="yes", line=140.5,
             teams="Away@Home", book_home="Home", book_away="Away",
             book_home_spread=-8.5, book_total=150.5, yes_sub="Over 140.5 points",
             leg="Away@Home TOTAL 140.5 yes (Over 140.5 points)"),
        dict(sport="cbb", game="1", market="KXNCAAMBSPREAD", side="no", line=18.5,
             teams="Away@Home", book_home="Home", book_away="Away",
             book_home_spread=-8.5, book_total=150.5, yes_sub="Home wins by over 18.5 points",
             leg="Away@Home SPREAD 18.5 no (Home wins by over 18.5 points)"),
        dict(sport="cbb", game="2", market="KXNCAAMBTOTAL", side="yes", line=130.5,
             teams="B@C", book_home="C", book_away="B",
             book_home_spread=-3.5, book_total=140.5,
             leg="B@C TOTAL 130.5 yes (Over 130.5 points)"),
    ]
    adj = D.adjust_joints(0.02, 0.01, 0.015, legs, table=table)
    assert abs(adj["pair_dependence_multiplier"] - 0.90) < 1e-12
    assert abs(adj["model_joint"] - 0.018) < 1e-12
    assert abs(adj["cal_joint"] - 0.009) < 1e-12
    assert adj["pair_dependence"]["n_applied"] == 1


def test_current_table_leaves_today_style_joints_unchanged():
    # Favorite no-blowout at a today offset, plus a dog-side pair: multiplier is 1.
    legs = [
        dict(sport="cbb", game="401909569", market="KXNCAAMBTOTAL", side="yes", line=129.5,
             teams="Harvard@Duke", book_home="Duke Blue Devils", book_away="Harvard Crimson",
             book_home_spread=-31.5, book_total=140.5,
             leg="Harvard@Duke TOTAL 129.5 yes (Over 129.5 points)"),
        dict(sport="cbb", game="401909569", market="KXNCAAMBSPREAD", side="no", line=39.5,
             teams="Harvard@Duke", book_home="Duke Blue Devils", book_away="Harvard Crimson",
             book_home_spread=-31.5, book_total=140.5,
             leg="Harvard@Duke SPREAD 39.5 no (Duke wins by over 39.5 points)"),
        dict(sport="cbb", game="401913532", market="KXNCAAMBTOTAL", side="yes", line=149.5,
             teams="UConn@Illinois", book_home="Illinois Fighting Illini", book_away="UConn Huskies",
             book_home_spread=-4.5, book_total=162.5,
             leg="UConn@Illinois TOTAL 149.5 yes (Over 149.5 points)"),
        dict(sport="cbb", game="401913532", market="KXNCAAMBSPREAD", side="no", line=7.5,
             teams="UConn@Illinois", book_home="Illinois Fighting Illini", book_away="UConn Huskies",
             book_home_spread=-4.5, book_total=162.5,
             leg="UConn@Illinois SPREAD 7.5 no (UConn wins by over 7.5 points)"),
    ]
    info = D.joint_multiplier(legs)
    roles = sorted(p["role"] for p in info["pairs"])
    assert roles == ["dog", "favorite"]
    assert info["multiplier"] == 1.0
    assert info["n_applied"] == 0


def test_ratios_json_grid_shape():
    table = D.load_table()
    assert table["meta"]["record_type"] == "descriptive_dependence_audit_not_a_model_look"
    grid = table["cells"]["regular"]["total_yes_spread_no_fav"]
    assert len(grid) == 16
    assert { (c["d_total"], c["d_spread"]) for c in grid } == {(a, b) for a in D.OFFSETS for b in D.OFFSETS}
    assert table["meta"]["cohort_n"]["regular"] == 5293
    assert table["meta"]["cohort_n"]["all"] == 6832

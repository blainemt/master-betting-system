"""NFL data-job CSV fetch: User-Agent, retries, require 200 + valid CSV, never overwrite on failure."""
import io
from pathlib import Path
from unittest.mock import patch
import urllib.error

import pytest

from models import fetch_data as fd


VALID_CSV = b"player_id,game_id,week\n00-1,2026_12_CAR_TB,12\n"
JWT_BODY = b'{"error":"jwt:expired"}\n'


class _Resp:
    def __init__(self, status, body, headers=None):
        self.status = status
        self._body = body
        self.headers = headers or {}

    def getcode(self):
        return self.status

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def close(self):
        return None

    def __exit__(self, *exc):
        return False


def test_csv_body_is_valid_accepts_header_and_row():
    assert fd.csv_body_is_valid(VALID_CSV)
    assert not fd.csv_body_is_valid(JWT_BODY)
    assert not fd.csv_body_is_valid(b"<html>618 jwt:expired</html>")
    assert not fd.csv_body_is_valid(b"only-a-header\n")
    assert not fd.csv_body_is_valid(VALID_CSV, min_bytes=10_000)


def test_failed_fetch_does_not_overwrite_existing_csv(tmp_path):
    dest = tmp_path / "nfl_games.csv"
    dest.write_bytes(VALID_CSV)
    url = "https://github.com/nflverse/nfldata/raw/master/data/games.csv"

    def boom(*args, **kwargs):
        raise urllib.error.HTTPError(url, 618, "jwt:expired", hdrs=None, fp=io.BytesIO(JWT_BODY))

    with pytest.raises(urllib.error.HTTPError, match="jwt:expired"):
        fd.fetch_csv_if_valid(url, dest, min_bytes=0, opener=boom, sleeper=lambda _: None)
    assert dest.read_bytes() == VALID_CSV


def test_invalid_200_body_does_not_overwrite_existing_csv(tmp_path):
    dest = tmp_path / "nfl_week_2026.csv"
    dest.write_bytes(VALID_CSV)

    def bad(*args, **kwargs):
        return JWT_BODY

    with pytest.raises(ValueError, match="unexpected CSV body"):
        fd.fetch_csv_if_valid("https://example.test/week.csv", dest, min_bytes=0, opener=bad, sleeper=lambda _: None)
    assert dest.read_bytes() == VALID_CSV


def test_fetch_url_bytes_retries_618_then_returns_body():
    url = "https://github.com/nflverse/nflverse-data/releases/download/stats_player/stats_player_week_2026.csv"
    n = {"i": 0}

    def urlopen(req, timeout=60):
        assert req.get_header("User-agent") or req.headers.get("User-Agent")
        n["i"] += 1
        if n["i"] < 3:
            raise urllib.error.HTTPError(url, 618, "jwt:expired", hdrs=None, fp=None)
        return _Resp(200, VALID_CSV)

    with patch("urllib.request.urlopen", side_effect=urlopen):
        raw = fd.fetch_url_bytes(url, attempts=3, sleeper=lambda _: None)
    assert raw == VALID_CSV
    assert n["i"] == 3


def test_fetch_url_bytes_rejects_non_200():
    url = "https://example.test/games.csv"

    def urlopen(req, timeout=60):
        return _Resp(500, VALID_CSV)

    with patch("urllib.request.urlopen", side_effect=urlopen):
        with pytest.raises(urllib.error.HTTPError):
            fd.fetch_url_bytes(url, attempts=1, sleeper=lambda _: None)


def test_update_nfl_csvs_writes_both_and_sends_user_agent(tmp_path):
    seen = []

    def opener(url, user_agent=None, attempts=3, timeout=60, sleeper=None):
        seen.append((url, user_agent))
        return VALID_CSV

    written = fd.update_nfl_csvs(raw_dir=tmp_path, year=2026, opener=opener, min_bytes=0, sleeper=lambda _: None)
    assert (tmp_path / "nfl_week_2026.csv").read_bytes() == VALID_CSV
    assert (tmp_path / "nfl_games.csv").read_bytes() == VALID_CSV
    assert written["nfl_week_2026.csv"]
    assert any("stats_player_week_2026.csv" in u for u, _ in seen)
    assert any(u.endswith("games.csv") for u, _ in seen)
    assert all(ua == fd.NFL_FETCH_UA for _, ua in seen)


def test_update_nfl_csvs_second_failure_leaves_first_and_existing_second(tmp_path):
    week = tmp_path / "nfl_week_2026.csv"
    games = tmp_path / "nfl_games.csv"
    games.write_bytes(b"game_id,season\nKEEP,2025\n")

    def opener(url, user_agent=None, attempts=3, timeout=60, sleeper=None):
        if "games.csv" in url:
            raise urllib.error.HTTPError(url, 618, "jwt:expired", hdrs=None, fp=None)
        return VALID_CSV

    with pytest.raises(urllib.error.HTTPError):
        fd.update_nfl_csvs(raw_dir=tmp_path, year=2026, opener=opener, min_bytes=0, sleeper=lambda _: None)
    assert week.read_bytes() == VALID_CSV
    assert games.read_bytes() == b"game_id,season\nKEEP,2025\n"

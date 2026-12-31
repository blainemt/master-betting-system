"""Regression tests for research/availability/auto_pass.py. All runs use a temp tree."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = Path(os.environ.get("INJURY_AUTO_PASS_SCRIPT", ROOT / "research/availability/auto_pass.py"))

RUNNER = r"""
import datetime, io, json, os, subprocess, sys, types, urllib.request
from pathlib import Path

root = Path(sys.argv[1])
cfg = json.loads((root / "fixture.json").read_text())
real_datetime = datetime.datetime

class Clock(real_datetime):
    @classmethod
    def now(cls, tz=None):
        value = real_datetime.fromisoformat(cfg["now"])
        return value.astimezone(tz) if tz else value.replace(tzinfo=None)

class Response(io.BytesIO):
    status = 200

def urlopen(req, timeout=None):
    url = req.full_url if hasattr(req, "full_url") else str(req)
    if "/referee/injury/" in url:
        for stamp in cfg["reports"]:
            day = cfg["now"][:10]
            if url.endswith("Injury-Report_" + day + "_" + stamp + ".pdf"):
                return Response(b"%PDF-" + cfg["reports"][stamp].encode())
        raise FileNotFoundError(url)
    if url.endswith("/basketball/nba/injuries"):
        injuries = []
        for name, status in cfg.get("espn", {}).items():
            injuries.append({"athlete": {"displayName": name}, "status": status,
                             "date": cfg["now"], "shortComment": ""})
        return Response(json.dumps({"injuries": [{"displayName": "Houston Rockets", "injuries": injuries}]}).encode())
    if "scoreboard" in url:
        return Response(json.dumps({"events": []}).encode())
    if url.endswith("/injuries"):
        return Response(json.dumps({"injuries": []}).encode())
    raise AssertionError("unexpected URL " + url)

def pdftotext(args, **kwargs):
    assert args[0] == "pdftotext"
    Path(args[3]).write_text(Path(args[2]).read_bytes()[5:].decode())
    return subprocess.CompletedProcess(args, 0)

def audit(event, args):
    if event == "open":
        path, mode, flags = args
        if isinstance(path, (str, bytes, os.PathLike)):
            writing = (isinstance(mode, str) and any(c in mode for c in "wax+")) or (
                isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            if writing:
                resolved = Path(os.fsdecode(path)).resolve()
                if resolved == (root / "data/real_kalshi_combos.jsonl").resolve():
                    raise AssertionError("ledger write")
                if root.resolve() not in resolved.parents:
                    raise AssertionError("write outside test tree: " + str(resolved))
    if event in ("socket.connect",):
        raise AssertionError("network disabled")

sys.addaudithook(audit)
clock = types.SimpleNamespace(**{k: getattr(datetime, k) for k in dir(datetime) if not k.startswith("__")})
clock.datetime = Clock
sys.modules["datetime"] = clock
urllib.request.urlopen = urlopen
subprocess.run = pdftotext
script = root / "research/availability/auto_pass.py"
exec(compile(script.read_text(), str(script), "exec"), {"__name__": "__main__", "__file__": str(script)})
"""

TICKER = "KXNBAREBPROT-26DEC30HOUGSW-HOUKDURANT7-2"
REPORT = (
    "Injury Report: 12/30/26 05:00 PM\n"
    "12/30/2026   10:00 (ET)   HOU@GSW   Houston Rockets   Durant, Kevin   Out   Rest\n"
)


def durant(**overrides):
    leg = {
        "ticker": TICKER,
        "market_ticker": TICKER,
        "side": "yes",
        "sport": "NBA",
        "title": "Kevin Durant: 2+",
        "yes_sub_title": "Kevin Durant: 2+",
        "market_title": "Kevin Durant: 2+ rebounds",
        "game_key": "26DEC30HOUGSW",
        "player": "Kevin Durant",
        "protected": True,
    }
    leg.update(overrides)
    return leg


def ticket(event="combo_fill", tag="D30_RERUN_50X", legs=None, **overrides):
    row = {
        "event": event,
        "tag": tag,
        "order_id": "order-" + tag,
        "slate_date": "2026-12-30",
        "ts_pt": "2026-12-30T08:45:30-08:00",
        "placed": True,
        "live": True,
        "legs": [durant()] if legs is None else legs,
    }
    row.update(overrides)
    return row


class Pass:
    def __init__(self, root):
        self.root = root
        self.av = root / "research/availability"
        self.av.mkdir(parents=True)
        (root / "data/prewarm_pool").mkdir(parents=True)
        source = SCRIPT.read_text()
        original = "os.chdir('/workspace/master-betting/research/availability')"
        assert source.count(original) == 1
        (self.av / "auto_pass.py").write_text(
            source.replace(original, "os.chdir(" + repr(str(self.av)) + ")")
        )
        (root / "runner.py").write_text(RUNNER)
        self.cfg = {
            "now": "2026-12-30T14:01:00-08:00",
            "reports": {
                "04_00PM": "12/30/2026   10:00 (ET)   NOP@DET   New Orleans Pelicans   Porter Jr., Michael   Questionable   Illness\n",
                "05_00PM": REPORT,
            },
        }

    def run(self, ledger=(), pools=None):
        path = self.root / "data/real_kalshi_combos.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in ledger))
        before = path.read_bytes()
        for name, legs in (pools or {}).items():
            (self.root / "data/prewarm_pool" / name).write_text(json.dumps({"legs": legs}))
        (self.root / "fixture.json").write_text(json.dumps(self.cfg))
        result = subprocess.run(
            [sys.executable, str(self.root / "runner.py"), str(self.root)],
            cwd=self.root, text=True, capture_output=True, timeout=30,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert path.read_bytes() == before
        self.output = result.stdout
        state = json.loads((self.av / "nba_edition_state.json").read_text())
        report = (self.av / (self.cfg["now"][:10] + ".md")).read_text()
        return state, report


@pytest.fixture
def auto(tmp_path):
    return Pass(tmp_path)


def test_durant_out_flags_yes_rebounds_on_placed_combo_fill(auto):
    tags = ["D30_RERUN_" + n for n in ("50X", "100X", "250X", "500X", "1000X")]
    state, report = auto.run([ticket(tag=t) for t in tags])
    assert state["last"] == "05_00PM"
    assert "OFFICIAL NBA newest edition: 05_00PM ET (2:00 PM PT)" in auto.output
    for tag in tags:
        key = "|".join(["placed", "kevindurant", "Out", tag, "order-" + tag, TICKER, "yes"])
        assert key in state["reported_hits"]
        assert "tag=" + tag + " " in auto.output
        assert "tag=" + tag + " " in report
    assert "NEW PLACED-TICKET HITS:" in auto.output
    assert "Kevin Durant Out" in auto.output


@pytest.mark.parametrize("event", [
    "combo_fill", "accept_fill", "accept_fill_reconstructed", "combo_placed", None,
])
def test_supported_placed_ticket_formats(auto, event):
    state, _ = auto.run([ticket(event=event)])
    assert any(k.startswith("placed|kevindurant|Out|") for k in state["reported_hits"])


@pytest.mark.parametrize("leg", [
    {"ticker": TICKER, "side": "yes", "sport": "NBA", "title": "Kevin Durant: 2+"},
    {"market_ticker": TICKER, "side": "yes", "sport": "NBA"},
    {"ticker": TICKER, "side": "yes", "sport": "NBA", "leg": "Durant, Kevin"},
    {"ticker": TICKER, "side": "yes", "sport": "NBA", "leg": "2+ rebounds", "player": "Kevin Durant"},
])
def test_player_fallbacks(auto, leg):
    state, _ = auto.run([ticket(legs=[leg])])
    assert any(k.startswith("placed|kevindurant|Out|") for k in state["reported_hits"])


def test_planned_prewarm_and_rungs_are_checked_once(auto):
    tomorrow = durant(
        ticker="KXNBAREB-26DEC31HOULAL-HOUKDURANT7-2",
        market_ticker=None, game_key="26DEC31HOULAL", side="no", floor_strike=1.5,
    )
    pool = [durant(player=None, floor_strike=1.5)]
    state, _ = auto.run([], pools={
        "latest_pool.json": pool,
        "placer_compat_pool.json": pool,
        "rung_50X.json": [tomorrow],
    })
    planned = [k for k in state["reported_hits"] if k.startswith("planned|kevindurant|Out|")]
    assert len(planned) == 2
    assert any("26DEC30HOUGSW" in k for k in planned)
    assert any("26DEC31HOULAL" in k for k in planned)
    assert auto.output.count("Kevin Durant Out") == 2


def test_existing_slate_pool_still_checked(auto):
    planner = auto.root / "research/slate_planner"
    planner.mkdir()
    (planner / "2026-12-30_leg_pool.csv").write_text(
        "leg_id,game,sport,player,market,side,line\n"
        + TICKER + "|yes,26DEC30HOUGSW,NBA,Kevin Durant,rebounds,YES,1.5\n"
    )
    state, _ = auto.run()
    assert "planned|kevindurant|Out|26DEC30HOUGSW|rebounds|YES|1.5" in state["reported_hits"]


def test_unchanged_report_checks_new_tickets_and_deduplicates(auto):
    state, _ = auto.run([])
    assert state["reported_hits"] == []
    # The edition cursor is already advanced; a newly placed ticket must still match.
    state, _ = auto.run([ticket()])
    assert "NEW PLACED-TICKET HITS:" in auto.output
    assert "Kevin Durant Out" in auto.output
    state, _ = auto.run([ticket()])
    assert "NEW PLACED-TICKET HITS: none" in auto.output
    assert "ALREADY REPORTED TODAY (not reprinted): 1" in auto.output


def test_ignores_nonplaced_available_and_past_legs(auto):
    past = durant(ticker="KXNBAREBPROT-26DEC29HOULAL-HOUKDURANT7-2")
    other = durant(
        ticker="KXNBAREBPROT-26DEC30HOUGSW-HOUJTHOMPSON-2",
        market_ticker=None, player="Jabari Smith Jr.", title="Jabari Smith Jr.: 2+",
        yes_sub_title=None, market_title=None,
    )
    rows = [
        ticket(event="settlement", tag="settled"),
        ticket(event="correction", tag="correction"),
        ticket(tag="refused", placed=False),
        ticket(tag="paper", paper=True),
        ticket(tag="past", legs=[past, durant()]),
        ticket(tag="other", legs=[other]),
        ticket(tag="yesterday", slate_date="2026-12-29", ts_pt="2026-12-29T10:00:00-08:00", legs=[past]),
    ]
    state, _ = auto.run(rows)
    assert state["reported_hits"] == [
        "|".join(["placed", "kevindurant", "Out", "past", "order-past", TICKER, "yes"])
    ]

    auto.cfg["reports"]["05_30PM"] = REPORT.replace("Durant, Kevin   Out   Rest", "Durant, Kevin   Available")
    state, _ = auto.run([ticket(tag="healthy")])
    assert not any("|healthy|" in k for k in state["reported_hits"])


def test_espn_fallback_and_missing_ticket_legs_warning(auto):
    auto.cfg["reports"] = {}
    auto.cfg["espn"] = {"Kevin Durant": "Out"}
    state, report = auto.run([ticket(), ticket(tag="no_legs", legs=[])])
    assert any(k.startswith("placed|kevindurant|Out|D30_RERUN_50X|") for k in state["reported_hits"])
    assert "WARNING: Placed ticket no_legs has no recorded legs" in report
    assert "WARNING: Placed ticket no_legs has no recorded legs" in auto.output


def test_new_year_ticket_date(auto):
    auto.cfg["now"] = "2027-01-01T05:00:00-08:00"
    auto.cfg["reports"] = {"08_00AM": REPORT}
    tick = "KXNBAREBPROT-27JAN01HOUGSW-HOUKDURANT7-2"
    row = ticket(
        slate_date="2026-12-31", ts_pt="2026-12-31T18:00:00-08:00",
        legs=[durant(ticker=tick, market_ticker=tick)],
    )
    state, _ = auto.run([row])
    assert any(k.startswith("placed|kevindurant|Out|") for k in state["reported_hits"])

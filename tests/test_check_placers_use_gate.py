"""check_placers_use_gate: new place*.py must import the shared entry point."""
from pathlib import Path

from scripts.check_placers_use_gate import check, folder_date, imports_gate, main
from datetime import date


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def test_folder_date_cutoff():
    assert folder_date("nov30_tonight") == date(2026, 11, 30)
    assert folder_date("nov29_750x") == date(2026, 11, 29)
    assert folder_date("dec01_foo") == date(2026, 12, 1)
    assert folder_date("oct31") == date(2026, 10, 31)


def test_imports_gate_detects_place_combo_and_placer_gate(tmp_path):
    ok1 = _write(tmp_path / "a.py", "from scripts.place_combo import place_combo\n")
    ok2 = _write(tmp_path / "b.py", "from scripts.placer_gate import assert_placeable\n")
    ok3 = _write(tmp_path / "c.py", "import scripts.place_combo as pc\n")
    bad = _write(tmp_path / "d.py", "from scripts.alt_parlay_build import build\n# place_combo\n")
    assert imports_gate(ok1) and imports_gate(ok2) and imports_gate(ok3)
    assert imports_gate(bad) is False


def test_scan_flags_new_placer_and_skips_grandfathered(tmp_path):
    repo = tmp_path / "repo"
    live = repo / "research" / "live_snipe"
    old = _write(live / "nov29_750x" / "place.py", "print('old')\n")
    grand = _write(live / "nov30_tonight" / "place.py", "print('legacy')\n")
    offender = _write(live / "dec01_night" / "place.py", "print('no gate')\n")
    good = _write(
        live / "dec01_night" / "place_combo_ticket.py",
        "from scripts.place_combo import place_combo\n",
    )
    # A comment mention is not an import.
    commented = _write(live / "dec02_night" / "place.py", "# import scripts.place_combo\nprint(1)\n")

    offenders = check(repo=repo, live_snipe=live, cutoff=date(2026, 11, 30))
    rel = {p.relative_to(repo).as_posix() for p in offenders}
    assert "research/live_snipe/dec01_night/place.py" in rel
    assert "research/live_snipe/dec02_night/place.py" in rel
    assert "research/live_snipe/dec01_night/place_combo_ticket.py" not in rel
    assert "research/live_snipe/nov30_tonight/place.py" not in rel
    assert "research/live_snipe/nov29_750x/place.py" not in rel
    # silence linters about unused locals
    assert old.exists() and grand.exists() and offender.exists() and good.exists() and commented.exists()


def test_cli_on_temp_repo_exits_nonzero(tmp_path):
    repo = tmp_path / "repo"
    live = repo / "research" / "live_snipe"
    _write(live / "dec01_night" / "place.py", "print('no')\n")
    assert main(["--repo", str(repo), "--cutoff", "2026-11-30"]) == 1
    _write(live / "dec01_night" / "place.py", "from scripts.place_combo import place_combo\n")
    assert main(["--repo", str(repo), "--cutoff", "2026-11-30"]) == 0


def test_real_repo_nov30_is_grandfathered_and_check_passes():
    # The live tree has only the grandfathered nov30_tonight/place.py at/after the cutoff.
    assert main([]) == 0

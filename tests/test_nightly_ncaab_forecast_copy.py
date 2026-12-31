import importlib.util
import os
from pathlib import Path

import pytest

P = Path(__file__).resolve().parents[1] / "research/ncaab/capture/forecast_snapshot.py"
spec = importlib.util.spec_from_file_location("nightly_forecast_snapshot", P)
fs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fs)


@pytest.mark.parametrize("kind", ["missing", "existing", "hardlink", "symlink"])
def test_scratch_copy_is_independent(tmp_path, kind):
    src = tmp_path / "src"
    dst = tmp_path / "dst"
    src.write_bytes(b"source data")
    if kind == "existing":
        dst.write_bytes(b"old")
    elif kind == "hardlink":
        os.link(src, dst)
    elif kind == "symlink":
        dst.symlink_to(src)

    fs.copy_input(src, dst)

    assert dst.read_bytes() == b"source data"
    assert not dst.is_symlink()
    assert not os.path.samefile(src, dst)
    dst.write_bytes(b"scratch only")
    assert src.read_bytes() == b"source data"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["dst", "src"]


def test_failed_copy_keeps_previous_file(tmp_path):
    src = tmp_path / "missing"
    dst = tmp_path / "dst"
    dst.write_bytes(b"old")
    with pytest.raises(FileNotFoundError):
        fs.copy_input(src, dst)
    assert dst.read_bytes() == b"old"
    assert [p.name for p in tmp_path.iterdir()] == ["dst"]

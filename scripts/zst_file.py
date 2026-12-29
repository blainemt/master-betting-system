#!/usr/bin/env python3
"""Read/write individual zstd files without requiring the zstd CLI.

Used by the PM collector cache and by scripts/compact_raw.py. Prefers the
zstandard module; falls back to the existing tools venv + scripts/zst.py.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENV_PYTHON = Path('/workspace/backups/tools/venv/bin/python')
ZST_HELPER = ROOT / 'scripts' / 'zst.py'


def zst_path(path: Path) -> Path:
    path = Path(path)
    return path if path.suffix == '.zst' else Path(str(path) + '.zst')


def decompress_bytes(path: Path) -> bytes:
    path = Path(path)
    try:
        import zstandard as zstd
        dctx = zstd.ZstdDecompressor()
        with path.open('rb') as fh, dctx.stream_reader(fh) as reader:
            return reader.read()
    except ImportError:
        pass
    if not VENV_PYTHON.exists() or not ZST_HELPER.exists():
        raise RuntimeError('zstandard is not installed and the tools venv is missing')
    with path.open('rb') as fh:
        return subprocess.check_output([str(VENV_PYTHON), str(ZST_HELPER), '-d'], stdin=fh)


def read_json_maybe_zst(path: Path):
    """Load JSON from path, or from path + '.zst' if the raw file is gone."""
    import json
    path = Path(path)
    if path.exists():
        return json.loads(path.read_text())
    zst = zst_path(path)
    if zst.exists():
        return json.loads(decompress_bytes(zst))
    return None


def compress_file(src: Path, dest: Path, level: int = 10) -> int:
    """Write dest as zstd(src). Returns compressed size."""
    import zstandard as zstd
    params = zstd.ZstdCompressionParameters.from_level(level, threads=-1)
    cctx = zstd.ZstdCompressor(compression_params=params)
    dest = Path(dest)
    tmp = dest.with_suffix(dest.suffix + '.tmp')
    with Path(src).open('rb') as inf, tmp.open('wb') as outf:
        cctx.copy_stream(inf, outf, read_size=1 << 20, write_size=1 << 20)
    os.replace(tmp, dest)
    return dest.stat().st_size

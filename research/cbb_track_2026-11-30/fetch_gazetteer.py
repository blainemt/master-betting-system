#!/usr/bin/env python3
"""Append-only public GET of a city gazetteer into this paper data dir only."""
from __future__ import annotations

import hashlib
import json
import time
import urllib.request
import zipfile
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "data"
SRC_CBB = HERE.parents[1] / "data" / "cbb"
URL = "https://download.geonames.org/export/dump/cities15000.zip"
ADMIN_URL = "https://download.geonames.org/export/dump/admin1CodesASCII.txt"
TIMEOUT = 60


def main():
    if OUT.resolve() == SRC_CBB.resolve():
        raise SystemExit("refusing to write to data/cbb")
    OUT.mkdir(parents=True, exist_ok=True)
    dest = OUT / "cities15000.txt"
    admin_dest = OUT / "admin1CodesASCII.txt"
    receipt = {"urls": [URL, ADMIN_URL], "fetched_at": datetime.now(timezone.utc).isoformat(), "timeout_sec": TIMEOUT}
    if not dest.exists():
        with urllib.request.urlopen(URL, timeout=TIMEOUT) as resp:
            raw = resp.read()
            status = getattr(resp, "status", None)
        receipt["cities_bytes"] = len(raw)
        receipt["cities_sha256"] = hashlib.sha256(raw).hexdigest()
        receipt["cities_http_status"] = status
        zf = zipfile.ZipFile(BytesIO(raw))
        name = zf.namelist()[0]
        dest.write_bytes(zf.read(name))
        receipt["cities_extracted"] = name
        receipt["cities_extracted_sha256"] = hashlib.sha256(dest.read_bytes()).hexdigest()
        time.sleep(1)
    else:
        receipt["cities_already_present"] = True
        receipt["cities_extracted_sha256"] = hashlib.sha256(dest.read_bytes()).hexdigest()
    if not admin_dest.exists():
        with urllib.request.urlopen(ADMIN_URL, timeout=TIMEOUT) as resp:
            raw = resp.read()
            status = getattr(resp, "status", None)
        receipt["admin_bytes"] = len(raw)
        receipt["admin_sha256"] = hashlib.sha256(raw).hexdigest()
        receipt["admin_http_status"] = status
        admin_dest.write_bytes(raw)
    else:
        receipt["admin_already_present"] = True
        receipt["admin_sha256"] = hashlib.sha256(admin_dest.read_bytes()).hexdigest()
    (OUT / "gazetteer_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({k: receipt[k] for k in receipt if "sha" in k or "bytes" in k or "present" in k or "fetched" in k}, indent=2))


if __name__ == "__main__":
    main()

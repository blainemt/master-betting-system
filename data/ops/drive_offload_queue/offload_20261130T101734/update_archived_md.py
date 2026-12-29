#!/usr/bin/env python3
from pathlib import Path

MD = Path("/workspace/master-betting/data/raw/ARCHIVED_TO_DRIVE.md")

SECTION = """## 2026-11-30 10:20 AM PT — data/raw cold files and research artifacts (`offload_20261130T101734`)

Offloaded after a full Drive size check. 1,387 originals (0.492 GB) deleted only after every chunk, members file, and `MANIFEST.json` matched its local byte size, then each original was re-hashed and confirmed unchanged and not open.

- Drive folder: [Master Betting - Cold archive](https://drive.google.com/drive/folders/1KUzAm48F5pS-fELFN9gnMSUl-te3wJYk)
- Manifest: [MANIFEST.json](https://drive.google.com/file/d/1OlmBoGKaAuJxYXRyNDjcRaa3FeCcM8FZ/view?usp=drivesdk)
- Members: [data_raw_game_lines_capture.members.jsonl](https://drive.google.com/file/d/17qY6sZ4SdJ0kDFsahh_l1ilXv-vBbscG/view?usp=drivesdk), [data_raw_misc.members.jsonl](https://drive.google.com/file/d/17by8cNM42DZ1rdoURJdnoJZpd63D7Pcf/view?usp=drivesdk), [research_artifacts.members.jsonl](https://drive.google.com/file/d/1JZfpaYLk0z9BHcHm3yRG2Zg_b1PKVIar/view?usp=drivesdk)
- Files moved: 1,387
- Original size: 0.492 GB
- Uploaded archives: 0.056 GB in 3 parts (tar.zst, ≤95 MB each)
- Local queue (manifest + members kept): `data/ops/drive_offload_queue/offload_20261130T101734/`
- Verification: every Drive `size` equals the local part/members/manifest size. 1,387/1,387 originals re-hashed and deleted; 0 skipped.

### What moved

| Folder / file | Files | Original size |
|---|---:|---:|
| `research/codex_buckwild_2026-11-17` | 160 | 264.4 MB |
| `data/raw/game_lines_capture` | 1,071 | 154.3 MB |
| `data/raw/weekend_football` | 120 | 51.1 MB |
| `data/raw/.ops_archives` | 8 | 20.0 MB |
| `research/codex_100ideas_2026-11-02` | 1 | 1.7 MB |
| `research/daily_grading_2026-11-22` | 8 | 0.1 MB |
| `research/daily_grading_2026-11-21` | 9 | 0.1 MB |
| `research/daily_grading_2026-11-23` | 2 | 0.1 MB |
| `research/daily_grading_2026-11-20` | 3 | 0.0 MB |
| `research/grok_work` | 5 | 0.0 MB |

`.ops_archives` (8 files) and `weekend_football` (120 files) were packed together as `data_raw_misc` because each group was under 80 MB.

### Restore

From `/workspace/master-betting`, download this batch's parts + `MANIFEST.json` from the Drive folder, then:

```bash
cat data_raw_game_lines_capture.tar.zst.part* > data_raw_game_lines_capture.tar.zst
# sha256sum should match archives[].sha256 in MANIFEST.json
zstd -d -c data_raw_game_lines_capture.tar.zst | tar -xf -

cat data_raw_misc.tar.zst.part* > data_raw_misc.tar.zst
# sha256sum should match archives[].sha256 in MANIFEST.json
zstd -d -c data_raw_misc.tar.zst | tar -xf -

cat research_artifacts.tar.zst.part* > research_artifacts.tar.zst
# sha256sum should match archives[].sha256 in MANIFEST.json
zstd -d -c research_artifacts.tar.zst | tar -xf -
```

Paths inside the tarballs are repo-relative (`data/raw/...`, `research/...`). Per-file sha256s are in the `*.members.jsonl` files in the same Drive folder.

---

"""

text = MD.read_text()
anchor = "## 2026-11-24 10:12 AM PST — logs and research artifacts (`offload_20261124T100648`)"
if "offload_20261130T101734" in text:
    raise SystemExit("section already present")
if anchor not in text:
    raise SystemExit("expected previous section anchor not found")
MD.write_text(text.replace(anchor, SECTION + anchor, 1))
print("updated", MD, "bytes", MD.stat().st_size)

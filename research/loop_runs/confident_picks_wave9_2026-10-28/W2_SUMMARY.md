# Worker 2 — Capture and confident board rebuild

Result: **0 admitted legs; 0 paper tickets** for 2026-10-28. No orders, commits, or pushes.

## Published lines capture

Attempted the existing robots-aware `recorder.http.Client` against `https://www.rotowire.com/hockey/nhl-lineups.php`. The sandbox returned `URLError: <urlopen error [Errno -3] Temporary failure in name resolution>`. No page was retrieved and **0 published-line snapshots were added**. Read-only inspection of `data/snapshots.db` found no existing `RotoWire NHL lines` lineup rows or capture runs. This direct fetch attempt did not write a `snapshot_run`; the error is recorded here.

W1 subsequently completed its parser fix and tests. Its saved fixture produces **20 projected skaters, 0 confirmed skaters** for PHI at WSH. The five confirmation markers apply to goalies. Fixture rows were not inserted as fresh live evidence. Network access and explicitly confirmed skater participation remain separate blockers.

## Rebuild

Ran the requested non-dry command successfully:

```sh
python3 scripts/confident_picks_rebuild.py --date 2026-10-28
```

Saved `research/cal89/confident_board_2026-10-28.json`, generated at **2026-10-28T19:02:46.254882+00:00**. The command reads cached inputs and writes the report; no `--write-placeable` snapshot append was requested in this invocation. No script glue changes were needed. The parser is used during capture, so its completion does not change this rebuild's inputs after the network failure.

- Frozen source rows: **346**, with **0** changed by lineup stamping.
- Cached scored candidates: **4,491**; Model ≥89%: **137**; ask ≤90¢: **3,801**; both: **30**.
- Final merged/deduplicated board considered: **396**; Model ≥89%: **101**; ask ≤90¢: **117**; both: **30**.
- Admitted legs: **0**. HC searched combinations: **0**. Paper tickets: **0**.

All **396** final board candidates fail confirmed starter/lineup evidence. Additional overlapping exclusions: **295** model-probability failures, **279** invalid/above-90¢ asks, **48** blowout exclusions, **10** bench/back-to-back exclusions, and **3** model-minus-ask gaps above 15 percentage points. The model/ask intersection is nonempty; it does not establish admissibility.

Across the larger cached pool, overlapping exclusions include **4,491** missing confirmed starter/lineup evidence, **4,354** model failures, **690** ask failures, **389** gap failures, **741** blowout exclusions, and **440** bench/back-to-back exclusions. Before scoring, **3,617** rows lacked a cached model and **34** were excluded because the player was listed Out. Counts overlap and must not be summed as unique candidates.

Validation: `python3 -m pytest -q tests/test_confident_picks_rebuild.py` — **5 passed**. The saved report parsed successfully and its admission/ticket counts were checked. Admission rules were unchanged. This is historical cached paper research, with no live quote revalidation.

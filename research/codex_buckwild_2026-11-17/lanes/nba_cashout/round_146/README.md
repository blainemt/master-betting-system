# Pending fixed slots — no scheduler installed

This is an exact copy of the round-144 dispatcher, with its output root determined by its location in round 146. Its original observers, roster, and preregistrations are unchanged. A suitable existing runner must invoke these short jobs exactly at the fixed Pacific slots; they do not schedule themselves:

```sh
# Dec 1, 2026, 7:00 PM PT
python3 -B research/codex_buckwild_2026-11-17/lanes/nba_cashout/round_146/dispatch.py nba138
# Dec 1, 2026, 7:30 PM PT
python3 -B research/codex_buckwild_2026-11-17/lanes/nba_cashout/round_146/dispatch.py nba139_140
# Dec 6, 2026, 4:30 PM PT
python3 -B research/codex_buckwild_2026-11-17/lanes/nba_cashout/round_146/dispatch.py nfl138
```

Do not launch both this copy and round 144's original for the same slot: their separate log roots cannot prevent duplicate collection. The observer's ten-second start gate, per-frame constraints and other original protocol conditions still control. R139 and R140 run sequentially; the second may miss. A display is not an execution. The script checks source/roster bytes, but no independent trusted clock or external witness. Logs and captures are created only at the slot and are exclusively created where implemented; a partial file may preclude retry. Do not delete or backfill. This has not been exercised against a real slot, and no actual scheduling is claimed.

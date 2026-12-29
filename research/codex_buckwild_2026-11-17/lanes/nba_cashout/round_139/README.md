# Round 139 observer

`observe.py` uses public GET requests only, maximum two concurrent workers; it never authenticates or sends orders, tickets or RFQs. [PREREG.md](PREREG.md) was committed as `4783ae06b319eb60b167848c34059d49005502ec` before the baseline. [capture_baseline.json.gz](capture_baseline.json.gz) contains timestamped responses and hashes; `python3 -B verify.py` independently checks their internal consistency, the pregame ordering, frozen leg identity and empty combo book. Local clocks and hashes are not an external timestamp or authentication.

The single fixed survivor slot is Dec 1, 2026 at 7:30:00 PM PT (Dec 2 03:30:00 UTC). To make the fixed observation, run from the repository root within 10 seconds after that time:

```
python3 -B research/codex_buckwild_2026-11-17/lanes/nba_cashout/round_139/observe.py slot
```

This command is **not scheduled or running**. An early invocation refuses without network calls. A late invocation writes a missed-slot record without network calls. Captures cannot be overwritten. The observer retrieves metadata and books but does not validate actual finality, fill, market rules, fees or game-start changes, does not build a model forecast, and does not compute a statistical result. Future scoring requires review of selected-side settlement, detailed fee/refund terms, actual quote size and timing, then final combo settlement. No eligible decision or entry is presumed.

# Place2 guards handoff

The minimum quote is **0.60 of the posted multiple**, per the Dec 2, 6:30 PM PT standing order. `MINPCT` can raise this floor, never lower it. `MINQ` remains a separate minimum multiple, including during the final quote selection. YES legs at 0.95 or above, or with no valid price, are blocked. A new team Out relative to the forecast, or a leg's own player Out, blocks all markets and both sides. CBB passes through the injury guard because there is no feed. An unavailable ESPN or snapshot injury report fails closed; an explicitly empty successful report is accepted only with `fresh_ok=True`.

A combo RFQ is fixed: removing a leg would create a different ticket. The guards therefore block the entire ticket and identify the leg and reason so it can be rebuilt without that leg. They run in `recheck`, immediately after it, and again after a second ESPN NBA/NHL pull just before acceptance. The last pull retains the earlier PDF and snapshot findings. The final price check uses `ask_at_place` captured during recheck; it does not obtain a second market price. The script consumes pre-existing RFQs and inspects their quotes before `recheck`; this patch does not change that ordering or create an earlier injury check at RFQ creation.

The patch is against the supplied snapshot. At the beginning of this job, snapshot and live SHA-256 were both `e2751fff49c3df3d7bb051d20b9c4e6312d4c5fd6199cd96f465d932c80774ea`. The live file subsequently changed independently to `0b46eb727cfee27ce46e7a48a537a8f49487c4cca59e92e24eb4266c1bb6a32a`, including another guards implementation. The live dry run below was verified and **failed on two hunks**. Do not apply this snapshot patch to the changed live file without reconciling those changes and repeating review and tests. The live file was not edited by this job.

Verified clean dry run on the pristine snapshot:

```sh
cd /workspace/master-betting/research/codex_manager/place2_guards && patch -p0 --dry-run place2_orig_snapshot.py < place2_guards.patch
```

For Bet Placer, after reconciling or verifying the live file is identical to the snapshot, check and apply from the live directory:

```sh
cd /workspace/master-betting/research/live_snipe/dec02_hp
sha256sum place2.py ../../codex_manager/place2_guards/place2_orig_snapshot.py
patch -p0 --dry-run place2.py < ../../codex_manager/place2_guards/place2_guards.patch
patch -p0 place2.py < ../../codex_manager/place2_guards/place2_guards.patch
```

The patch adds `/workspace/master-betting/research/codex_manager/place2_guards` to Python's import path. Alternatively, copy the module next to `place2.py` with `cp /workspace/master-betting/research/codex_manager/place2_guards/place2_guards.py /workspace/master-betting/research/live_snipe/dec02_hp/place2_guards.py` and remove the added path insertion from the reconciled patch; Python then finds the adjacent module. The module has no network or import-time side effects.

To revert an unchanged application of this exact patch, first inspect `patch -R -p0 --dry-run place2.py < ../../codex_manager/place2_guards/place2_guards.patch` from the live directory, then run the same command without `--dry-run`. If the file has changed since application, reconcile the reverse patch manually instead of overwriting later edits.

Verification:

```sh
cd /workspace/master-betting && python3 -m pytest -q research/codex_manager/place2_guards/test_place2_guards.py
```

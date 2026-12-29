# Offline Edge Lab

Run from the repository root:

```sh
MB_DATA_DIR=/workspace/master-betting/data OPENBLAS_NUM_THREADS=1 python3 -m edge_lab
python3 -m unittest discover -s tests
```

No network client is invoked. The database is opened with SQLite `mode=ro`.
Only `research/edge_lab/cache`, reports and the negative-results appendix are
written. The run reuses `odds_hist.eval` matching, safe snapshots, modal strikes,
paired devig and decimal conversion. Optional `include_quotes` and
`include_pushes` arguments preserve default behavior for existing callers.

For a long run:

```sh
nohup env MB_DATA_DIR=/workspace/master-betting/data OPENBLAS_NUM_THREADS=1 \
  python3 -m edge_lab > research/edge_lab/run.log 2>&1 < /dev/null &
```

The matched/features panel is pickled locally; source DB metadata,
preregistration and code fingerprint invalidate it. Each bootstrap result is
independently cached. Restarting the same command resumes completed tests.
Do not load pickle caches from an untrusted source. Changing definitions requires
a new timestamped hypothesis ID and preregistration commit before testing.

`results.json` contains the complete family, both p/q directions, per-season
and 2025+ results, line frequencies, coverage, pushes and mean prior-close
changes. `RESULTS.md` is the complete human-readable table. Empty populations
have p=1 and remain in the BH denominator. Underpowered means fewer than 100
bets or 30 games in either the full sample or clean OOS. A hit-rate residual
alone does not pay the vig and does not qualify an angle.

## Environment / delivery

The session exposes both real worktrees' `.git` paths read-only. Git commits
therefore use a writable local metadata copy at `/tmp/edge-lab-git/.git` with
this worktree as the working tree. The hypothesis document was committed
before the first lab execution; a subsequent metadata repair restored the
full parent tree without changing any registered definitions. No real branch
ref or main-worktree source was modified. The final delivery includes a Git
bundle so the commits can be imported when real Git metadata is writable.

The original checkout's pytest-only ingestion module could not import because
pytest was unavailable. Latest master converts those tests to unittest; the
final validation uses that upstream version. Lab tests require only unittest
and the existing NumPy scientific dependency.

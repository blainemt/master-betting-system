# CLA-574 scripts

Run from `research/claude_architect/reports/`. Input for every pass: `CLA-473_scripts/pl473.jsonl` (9,481 placed ticket-legs, Dec 3–26, 2026; built in `CLA-473_scripts/README.md`). No SQLite database, no network, no Dec 27+ rows.

Unique-leg prefix used by every pass (4,545 legs, matching CLA-473/482):

```
map(select(.mid != null and .b != null and .b >= 0.30)) | sort_by(.ts) | unique_by(.tk+"|"+.sd)
```

Helper `st` (game-clustered SE; X5 adds a date-clustered SE `sed`/`zd`):

```
def st: (length) as $n | if $n==0 then {n:0} else ((map(.y - .mid)|add)/$n) as $g | ((group_by(.game)|map(map(.y - .mid - $g)|add)|map(.*.)|add|sqrt)/$n) as $se | {n:$n, g:(map(.game)|unique|length), dd:(map(.d)|unique|length), hit:..., mid:..., ask:..., gap:($g*1000|round/10), se:($se*1000|round/10), z:($g/$se), br:(mean (y-mid)^2)} end;
```

| Pass | Output | What it does |
|---|---|---|
| X1 | `x1_cell_halves.jsonl` | sport × class cells with n ≥ 20: full sample, early (d ≤ Dec 18), late |
| X1b | `x1b_wf_selector_by_sport.json` | walk-forward per-sport class selector. On each date d, a `sport|class` cell with ≥ 30 legs on earlier dates is BOOST if earlier z ≥ 2, VETO if earlier z ≤ −2; scores day-d legs |
| X2/X3 | `x2_x3_consensus_entropy.json` | legs with `cpt` (cal_p differing from ask). X2: `pe` and `cpt` both ≥ mid + 2c (BOTH_UP), both ≤ mid − 2c (BOTH_DN), opposite (SPLIT), else FLAT. X3: model disagreement abs(pe − cpt): ZEN < 2c, DRAMA 2–6c, MELTDOWN ≥ 6c |
| X5 | `x5_tail_total_no_by_sport.json` | `cls == TAIL_TOTAL_NO` by sport, by mid band (≥ 0.90, 0.80–0.90, < 0.80), by date and by series; pooled NBA+NHL and NBA+NHL+NFL |
| X6 | `x6_tt_no_wf_shift_brier.json` | NBA/NHL/NFL TAIL_TOTAL_NO. On each date d, δ = mean(y − mid) over earlier TT-NO legs if ≥ 20 exist. p_half = min(0.99, mid + δ/2), p_full = min(0.99, mid + δ). Brier vs mid, paired by date |

The exact one-line programs are reproduced in the report's §11. They were run inline (this runner refuses `jq -f`).

`cla574_xsport_repo_shadow.py` is an **unexecuted**, standard-library-only Python port of the shadow writer in report §7 (Python needs approval in this runner). Self-test: `python3 -I cla574_xsport_repo_shadow.py --selftest`.

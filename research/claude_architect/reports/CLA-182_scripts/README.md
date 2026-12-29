# CLA-182 helper files

Everything in the CLA-182 report was computed with single-line inline `jq` (Python, DuckDB and `jq -f` are refused in this runner). No database or parquet file was read. `S` = `research/claude_architect/reports/CLA-182_scripts`.

## Files

| File | Rows | Built from | Fields |
|---|---:|---|---|
| `q.jsonl` | 220,855 | `research/forward_tracker/log.jsonl` | `l` leg (`ticker:side`), `tk`, `s` sport, `m` market, `sd` side, `thr`, `g` game id, `tip`, `t` quote time, `mg` model generated (all epoch seconds), `a` ask, `b` bid, `cp` cal_p, `mp` model_p, `inj` tracker injury label, `pmn` projected minutes, `cn` cal_n |
| `legs.jsonl` | 32,773 | `q.jsonl` + `research/forward_tracker/results.jsonl` | One row per leg. `L` last pre-game quote, `F` first, `H` last quote at least 60 min before tip (each `{t, mg, a, b, cp, ...}`), `nq` pre-game quotes, `nmg` distinct model stamps, `r` result (`yes`, `no`, `scalar` = void, null = not graded) |
| `panel.jsonl` | 31,103 | `legs.jsonl`, graded only | `d` slate date (PT), `y` hit, `a`, `b`, `mid`, `w` width, `cp`, `mp`, `ag` model age in hours at the last quote, `gp` minutes from last quote to tip, `inj`, `cn`, `fm` first-quote mid, `fcp` first-quote cal_p, `fag` model age at first quote, `fh` hours from first quote to tip, `cls` (`floor` = YES prop, `ceil` = NO prop, or the NCAAB market) |
| `placed_status.jsonl` | 4,334 | `research/loss_autopsy/legs_all.jsonl` + `q.jsonl` | Unique placed legs (earliest placement per ticker, side, slate date) with a full placement stamp: `d`, `sport`, `tk`, `sd`, `y`, `ask`, `calp`, `ps` p_source, `lsr` live note present, `pt` placement epoch, `intrk` leg appears in tracker, `hz_m` minutes to tip (negative = after tip), `qage_m` age of the latest tracker quote at or before placement, `mage_h` that quote's model age, `tmid`, `tcp`, `prot` |
| `cla182_source_status_sidecar.py` | — | — | Shadow sidecar prototype. Not executed. Run `--selftest` first |

## Conventions

- Time parsing: `def ep: (.[0:19]+"Z"|fromdateiso8601) as $e | (.[-6:]) as $o | if ($o[0:1]=="-") then ($e + (($o[1:3]|tonumber)*3600)) elif ($o[0:1]=="+") then ($e - (($o[1:3]|tonumber)*3600)) else $e end;`
- Slate date: `(.tip - 28800) | strftime("%Y-%m-%d")` (PST).
- Mid: `(a + b) / 2` when the bid is positive, else the ask.
- Date-clustered standard error of a mean (values `{d, v}`): `def cse: (length) as $n | ((map(.v)|add)/$n) as $m | (group_by(.d) | map(map(.v - $m)|add)) as $s | ($s|length) as $D | {m: $m, se: (if $D > 1 then ((($D/($D-1)) * ($s|map(.*.)|add)) | sqrt) / $n else null end), D: $D};`
- PROT match: `.ticker | gsub("PROT"; "")` gives the tracker's standard-series ticker.

## How each report table was produced

- **4.1:** quantiles of `(L.t - L.mg)/3600` and `(tip - L.t)/60` by sport on graded rows of `legs.jsonl`; per-date medians for the outage dates.
- **4.2:** `panel.jsonl`, `cp >= 0.9`, grouped by sport and model-age band.
- **4.3:** `panel.jsonl`, `mid >= 0.9`, flags `ag >= 6`, `gp > 90`, `w >= 0.045`, `inj != "Not listed"` (NBA), grouped by sport and flag.
- **4.4:** same set, composite flag, grouped by sport and `cls`; paired contrast = mean over dates (5+ legs in both groups) of flagged minus unflagged mean of `y - mid`. Floors split: group by `[cls, ag >= 6, gp > 90]`.
- **4.5:** for each sport and flag, loop test dates from the sixth onward; shift for a cell = `sum(y - mid) / (n + 200)` over strictly earlier dates; prediction = mid + shift clipped to [0.005, 0.995]; sport-wide benchmark uses one shift.
- **4.6:** `panel.jsonl`, `nq > 1`, `mid >= 0.9`; Brier of `fm` against `mid` and of `fcp` against `cp`, by `fh` band.
- **4.7:** `legs.jsonl`, NBA rows with a result, void = `r == "scalar"`, by `L.inj`, `F.inj` and side.
- **5.1:** `legs_all.jsonl`, unique legs, grouped by `p_source` class, `cal_p == null`, and the shape of `injury_at_entry`.
- **5.2, 5.3:** `placed_status.jsonl`, NFL excluded, grouped by `qage_m`, `mage_h` and `hz_m` bands.
- **6:** `CLA-088_scripts/legs_u.jsonl`, graded legs with `pf` present, by `psrc` and date fold.
- **7:** `.statuses` of the three `research/discovery/*_prefetch.json` files; verdict lines of `research/freebuff_runs/disc00N_*.md`.

## Traps found

- The tracker's `src` field is `live` on every row; it carries no information.
- "Old quote" measured from a leg's last pre-game quote is a coverage statistic, not a decision-time feature: nobody knows at quote time that no later quote will come.
- In `legs_all.jsonl`, `p_source` values and `cal_p == null` sit on almost disjoint dates, so pooled contrasts between them are date effects. Only three dates hold both kinds at ask 0.90+.
- `injury_at_entry` never records a listed status; it only shows whether a check was written down. The text "NCAAB: no injury feed in model; ..." (723 rows) is a note, not a check.
- NCAAB `cal_n` maps one-to-one onto market type.
- The `cse` helpers used in some passes scale by 100 (percentage points) or by 100 on Brier differences; check the multiplier before quoting units.

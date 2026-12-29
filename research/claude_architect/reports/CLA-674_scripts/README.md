# CLA-674 scripts: follow-through on CLA-650 "Not found"

Claude Architect worker 2, 2026-12-28. These files support `../cla-674_live_and_sharp_market_integration_follow_through_on_report_c.md`.

- Input: `../CLA-650_scripts/j650.jsonl` (10,953 placed legs, games Dec 3–26, 2026). No Dec 27+ result was opened. No SQLite database, `-wal`/`-shm` file, network call, order or RFQ was touched.
- Every number came from a one-line inline `jq -s -c` program over `j650.jsonl` (absolute path). No result JSON was saved; the values are transcribed into the report, and each program is reproduced here so it can be rerun.
- `cla674_found_live_v2.py` is a stdlib prototype. It has **not been executed** (`python3 script.py` is refused in this runner). Its `__main__` block holds 3 assertions.
- `multiple_testing_ledger.jsonl` holds 53 tests in 8 families. Nothing was promoted.

## Shared helper

```
def cl(f): (length) as $n | if $n==0 then null else (map(f)|add/$n) as $m | (group_by(.game)|map((map(f)|add) - (length*$m))|map(.*.)|add|sqrt/$n) as $se | {n:$n, g:(map(.game)|unique|length), hit:((map(.y)|add/$n)*1000|round/10), mp:((map(.p2)|add/$n)*1000|round/10), r:($m*1000|round/10), se:($se*1000|round/10)} end;
```

## Passes

1. **S650-1 decomposition.** Filter `np>29 and p2!=null and nq>0`, with `sh = (m60==null)`. Grouped by sport, class, `nq`, phase, `qc`, date, game, quote age and wave tag.
2. **S650-1 robustness.** Drop game `26DEC11SASBOS`. Contract level: `group_by(.tk+.sd)|map(min_by(.ts))`. Leave-one-game-out mean.
3. **S650-1 walk-forward.** For each test date from Dec 12 to Dec 26, `off = sum(y-p2)/(n+50)` over S650-1 legs on strictly earlier dates, then `q = clip(p2+off)`. ΔBrier = mean[(y−p)² − (y−q)²], game-clustered.
4. **Gate replay.** `lv = lead!=null and lead<=0` and `pr = cls test("PROP|PROT")`. The rules are:
   - `G2 = cls=="STD_PROP_YES"`
   - `G3 = pr and not lv and fM`
   - `G3e = pr and not lv and fI and sport=="nba"`
   - `G4 = lv and fA`
   - `G10 = fM`
   - `G8 = nq==null or nq==0`

   Each rule compares blocked with kept legs against `p2`, over all prices, then 85–97¢ and 90–97¢. G8 is also split by sport × phase.
5. **G10 at 90–97¢.** Composition by sport × class, tags and dates. Stratified flagged-minus-unflagged within `d|sport|cls`, weight `n1·n0/(n1+n0)`. Contract level.
6. **Ticket replay.** Group by `ticket` and keep tickets where every leg has `p2`. `won = all(y==1)` and `ex = prod(p2)`, grouped by any H / G2 / G8 leg and by `pp`.
7. **Lead bins.** Lead bins are > 15, 0–15, −15–0, −30 to −15 and < −30 minutes. Early-live (−15–0) results are split by sport.

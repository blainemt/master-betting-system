# P9 — bench-share cross-check for the sibling brief (run after `PROGRAMS.md` was written)

Backs the "Cross-check for the sibling brief" paragraph in report §5.4. Input `pj927.jsonl`, output `out_p9_benchshare_floor.json`. Cells are `[n, YES hit %, date-clustered SE]`.

Population: starters (`psr ≥ 0.5`) averaging 30+ minutes, points and rebounds only, floor at the second-lowest of the last 12 (rung at least 8 points or 3 rebounds). Class: team last-10 bench share `tbmm / 240`. This is not CLA-926's `bshc` (season-to-date, competitive games only).

```
jq -s -c 'def o: if length == 0 then null else length as $n | ((map(.y)|add) / $n) as $h | (((group_by(.d)|map(((map(.y)|add) - (length * $h)))|map(. * .)|add)|sqrt) / $n) as $se | [$n, (($h * 1000|round) / 10), (($se * 1000|round) / 10)] end; [.[] | select(.L != null and .psr > 0.499 and .pmm > 29.999 and .tbmm != null) | . as $p | .L[] | select(.k == "pts" or .k == "reb") | select(.kf > (if .k == "pts" then 7.5 else 2.5 end)) | {s: $p.s, d: $p.d, y: (if .y > .kf - 0.5 then 1 else 0 end), bs: ($p.tbmm / 240)}] as $R | [("A", "B") as $s | ($R|map(select(.s == $s))) as $X | {s: $s, all: ($X|o), share_ge38: ($X|map(select(.bs > 0.37999))|o), share_35_38: ($X|map(select(.bs > 0.34999 and 0.38 > .bs))|o), share_lt35: ($X|map(select(0.35 > .bs))|o), share_ge40: ($X|map(select(.bs > 0.39999))|o)}]' pj927.jsonl
```

Result: 2025-26 all 82.2% (6,052); share 0.38+ 81.5 ± 0.9% (2,488); 0.35–0.38 82.4% (1,623); under 0.35 82.9 ± 0.9% (1,941). 2026-27 all 83.4% (933); 0.38+ 83.7% (343); under 0.35 82.5% (343).

Also changed after the packaging pass: in `cla927_minutes_stability_shadow.py` the `TIGHT_OWN_WINDOW` note now requires ask ≥ 0.90 and `STABLE_STAR_FLOOR_AT_WINDOW_LOW` now fires only when the YES strike sits exactly at the window low, to match report §7. The file is still unexecuted.

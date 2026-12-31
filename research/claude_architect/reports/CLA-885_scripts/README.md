# CLA-885 scripts (worker 7, 2026-12-30, 02:30 to about 03:15 PT)

Research and shadow only. No SQLite, parquet, network, git, bet or RFQ. No result for a game on or after Dec 27 was read: every graded leg has a `26DEC16`–`26DEC26` ticker token.

`python3` needed approval in this runner, so **all Python here is unexecuted**. Every number in the report comes from inline `jq`.

`R` = `/workspace/master-betting/research/claude_architect/reports` (the runner refuses shell variables; spell the path out).

## Files

| File | Rows | Content |
|---|---:|---|
| `a0_params_early.json` | 3 | Parameter rows for Dec 17, Dec 18 (forward, `d < D`) and Dec 16 (reverse, fit on `d ≥ 2026-12-21`); `mode` field says which |
| `a1_wf_early.jsonl` | 2,444 | Every Dec 16–18 row of `w1_pr.jsonl` with `pwf` from its slate's row, plus `onb`, `osnap`, `qt` (CLA-659 e1, keyed `t:sd:src`) and `placed` (true if `t:sd` has a `plc` row) |
| `p885.jsonl` | 4,965 | Unified tracked panel, 8 slates: early rows from `a1` + late rows from `CLA-799_scripts/trk_base.jsonl`; tight (`a − b ≤ 0.0501`), never placed, `unique_by([t, sd])`; `era` early/late |
| `a2_fixed27.jsonl` | 4,965 | Same legs with `p27` (Dec 27 row applied to every slate), `pfrz` (CLA-659 frozen `pinv`), `praw8`, `praw512` |
| `b1_v1_early.json` | — | Early V1 cells, residuals, Brier |
| `b2_v1_by_date.json` | — | V1 by slate; game- and date-clustered contrasts |
| `b3_fam_gap.json` | — | Veto by era × side × family; gap bins by era |
| `b4_date_level.json` | — | Slate-level t, late miss concentration, leave-one-slate-out |
| `b5_open_age.json` | — | Open-capture age and book count by slate; V1 by age bin |
| `b6_dabble16.json` | — | 16-leg slip simulation, 6 variants × 8 slates |
| `b7_seq_resid.json` | — | Sequential cumulative z; residuals by era; Brier by era |
| `b8_minutes_mech.json` | — | Minutes join attempt: 4 legs matched (not a test) |
| `port_desk_check_cla799.md` | 32 defects | Desk-check of `CLA-799_scripts/cla799_live_sharp.py` (written by a fork; nothing executed) |
| `cla885_live_sharp.py` | — | Corrected copy of the module, schema `cla885.live_sharp_leg.v3` (unexecuted) |

## Stage programs

### a0: early parameters

CLA-684 README step 2, with the date list replaced by `[["2026-12-17","fwd"],["2026-12-18","fwd"],["2026-12-16","rev"]]` and the training filter `(if $mode == "fwd" then .d < $D else .d >= "2026-12-21" end)`. Input `R/CLA-684_scripts/w1_pr.jsonl`.

Check: Dec 17 ntrain 931, r {8, 512, 48, 512}, shifts −0.2266/+0.4920. Dec 18 ntrain 1,168, shifts −0.2634/+0.3992. Dec 16 (rev) ntrain 3,693, r {8, 32, 512, 512}, shifts −0.1426/+0.0460.

### a1: apply

`cat a0_params_early.json R/CLA-684_scripts/w1_pr.jsonl R/CLA-659_scripts/e1_legs_asof.jsonl | jq -n -c '…'`: first input is the parameter array; rows with `pr` and `d < "2026-12-21"` are legs; rows with `onb` give `{onb, osnap, qt}` keyed `t:sd:src` and the placed set. `pwf = sg(lg(clip(pr[r[fam]])) + sh[sd])`.

### p885: unified panel

```
cat a1_wf_early.jsonl R/CLA-799_scripts/trk_base.jsonl | jq -c 'select((.src == "trk" or .src == "d26") and .b != null and (.a - .b) <= 0.0501 and ((.placed // false)|not)) | {t, sd, d, g, fam, cls, a, b, mid, y, n, on0, op0, pwf, onb, osnap, qt, era:(if .d < "2026-12-21" then "early" else "late" end), mode:(.mode // "fwd")}' | jq -s -c 'unique_by([.t,.sd]) | .[]' > p885.jsonl
```

### a2: equal parameters

Same reduce as a1 over all dates, with literals `{"points":"8","rebounds":"32","assists":"512","threes":"512"}` and `{"yes":-0.1755,"no":0.124}`.

## Shared analysis definitions (prefix of every b-pass)

```
def cm: . as $R | ($R|length) as $n | if $n == 0 then {n:0, h:0} else (($R|map(.y)|add)/$n) as $m | {n:$n, h:($R|map(.y)|add), m:$m, se:(($R|group_by(.g)|map((map(.y - $m)|add) as $s | $s*$s)|add|sqrt)/$n)} end;
def cz: . as $R | ($R|map(select(.v))|cm) as $V | ($R|map(select(.v|not))|cm) as $K | if ($V.n == 0 or $K.n == 0) then {vet:[$V.h,$V.n], kept:[$K.h,$K.n]} else ((($V.se*$V.se)+($K.se*$K.se))|sqrt) as $se | {vet:[$V.h,$V.n], kept:[$K.h,$K.n], diff:(($V.m-$K.m)*1000|round/10), z:((($V.m-$K.m)/$se)*100|round/100)} end;
def rz: . as $R | ($R|length) as $n | if $n == 0 then null else (($R|map(.y - .a)|add)/$n) as $m | ((($R|group_by(.g)|map((map(.y - .a - $m)|add) as $s | $s*$s)|add|sqrt))/$n) as $se | {n:$n, h:($R|map(.y)|add), ask:((($R|map(.a)|add)/$n)*1000|round/10), res:($m*1000|round/10), z:(($m/$se)*100|round/100)} end;
```

- Band: `.a >= 0.90 and .a < 0.96`. Two-plus books: `.onb >= 2`.
- Veto: `.v = (.pwf <= (.a - 0.03 + 0.000000001))`.
- Date clustering: `map(.g = .d) | cz`.
- Slate t: per-slate `vetoed rate − kept rate`, then mean / (sd / sqrt(8)).
- Gap bins: `gap = .a - .pwf`; ≥ 0.05, ≥ 0.03, ≥ 0.01, ≥ −0.01, else.
- Open age: `(.qt - .osnap)/3600` where `qt` is not null.
- Dabble slip: `def pick(f): (sort_by(.mid)|reverse) | reduce .[] as $r ({u:{}, gc:{}, s:[]}; if ((.s|length) >= 16) or (.u[$r.pk] != null) or ((.gc[$r.g] // 0) >= 3) or ($r|f|not) then . else (.u[$r.pk] = 1 | .gc[$r.g] = ((.gc[$r.g] // 0) + 1) | .s += [$r]) end) | .s;` with `pk = (.t|split("-")[2])`, YES legs only, `flag = inband and (onb < 2 or v)`.

## Check values

- Late rows reproduce CLA-799: vetoed 60/81, kept 592/633, −19.4 pp, z −3.65.
- Early, 2+ books: 24/25 against 248/273, +5.2 pp, z +1.18. Forward Dec 17–18: 12/12 against 153/168. Reverse Dec 16: 12/13 against 95/105.
- Pooled 8 slates: 84/106 against 840/906, −13.5 pp, z −2.98 (61 games). Slate t −1.48; 4 of 8 slates negative.
- Equal parameters (`p27`): early 26/28 against 246/270; late 71/89 against 581/625 (z −2.99).
- One book: early 3/5 against 24/25; late 5/5 against 40/42.
- Dabble base (all tight YES): 105/111; swap 104/111; flagged legs in base 11, all hit. Ask < 96c: 106/111 both; flagged 16, all hit.
- Sequential cumulative z: +0.23, +0.26, +1.18, −1.52, −1.42, −2.13, −2.45, −2.98.

## Traps

- CLA-659's frozen parameters were fit on the Dec 16–18 legs (1,972), so those slates need a refit before any test.
- A z with a zero-miss cell (for example 12/12) is meaningless: the clustered SE of that cell is 0.
- `R/CLA-058_scripts/box_full.jsonl` was present at 02:39 PT and absent at 02:51 PT; this session did not delete it.
- `R/CLA-869_scripts/legs869.jsonl` joins only 4 of the 1,012 band legs by ticker.
- Dec 26 tracked rows have `qt` null.
- A jq "INVALID_CHARACTER" error was an unbalanced parenthesis; bind the SE with `as $se` first.

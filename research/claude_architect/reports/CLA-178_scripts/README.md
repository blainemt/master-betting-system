# CLA-178 scripts and extracts

Everything here was produced on 2026-12-27 with read-only, single-line inline `jq` (the runner refuses `python3`, `duckdb` and `jq -f`). No database, RFQ, order or network endpoint was touched. Paths are relative to the repo root unless they start with a file name in this folder.

## Files

| File | Rows | Content |
|---|---|---|
| `tix.jsonl` | 561 | One row per fully graded real Kalshi combo ticket (Sep 23 – Dec 26). Ticket fields `tk, tag, ts, ld` (slate), `stake, contracts, price, n, ng`; counts `L` (graded legs), `unp` (legs with no ask), `miss`, `nI` (legs that are the only leg from their game), `gS` (games holding 2+ legs), `n99` (ask 0.99+), `nlo` (ask under 0.85), `nyp` (unprotected YES player props), `nprot`, `ntail`, `nnoc`; for fully priced tickets the replay variants `V0, V1, V1lo, V2, V3, V3lo, V4`, each `{n, pa, miss}` (legs kept, product of asks, misses) |
| `wf_legs.jsonl` | 8,300 | One row per unique priced leg-side and independence flag, six core sports. `d` (game date), `sp, g` (game key), `m, s, u` (player or `T`), `cls`, `rs` (rule status), `ind` (`I` only leg from its game on that ticket, `S` otherwise), `a` (ask at placement), `y` (1 hit), `p1` (ask + rule-status offset from earlier dates), `p2` (ask + class-by-rule-status offset from earlier dates). Offsets are `sum(y - a) / (n + 200)` over strictly earlier game dates |
| `blocksA.jsonl` | 3,449 | Unique same-game leg sets from fully priced ticket-game blocks, every leg kept: `g, d, sp, key, k` (legs), `pa` (product of asks), `y` (1 if every leg hit), `mina, inband, nprot, units` |
| `blocksB.jsonl` | 2,267 | Same, after dropping legs outside 0.85–0.99 |
| `cla178_rule_audit.py` | | Prototype of the shadow audit in report section 9. **Never executed** (Python is refused in this runner). Run `python3 cla178_rule_audit.py --selftest` before any use |

Source table for all four extracts: `../CLA-175_scripts/tl.jsonl` (ticket-leg table built by the CLA-175 worker from `data/real_kalshi_combos.jsonl`; build command in `../CLA-175_scripts/README.md`). I re-ran its headline check before using it: independent legs 532, hit minus ask −0.1 pp (SE 1.5); same-game legs 4,945, −0.0 pp (SE 0.5).

Other inputs read: `../CLA-080_scripts/fills.jsonl` and `fills_raw.jsonl` (234 priced real fills), `../CLA-103_scripts/panel_trk.jsonl` (25,712 tracked legs with ask and mid), `../CLA-111_scripts/wf_slips.jsonl` and `wf_legs.jsonl` (Dabble 16-leg slips and unique legs), `../CLA-175_scripts/lg.jsonl` (grading rows, void counts).

## Definitions

- `cls` (from CLA-175): `PROT_YES` (series contains PROT, side yes), `TAIL` (series contains TOTAL, SPREAD or WINMARGIN), `ML` (other game-level series), `NO_CEIL` (player series, side no), `YES_PROP` (player series, side yes, not protected).
- `rs` rule status, first match wins: `LOW` (ask under 0.85), `HI` (ask over 0.99), `UNPROT` (`YES_PROP`), `SAMEGAME` (2+ legs from the game on that ticket), `CONFORM` (everything else).
- Folds by slate: F0 to Oct 31 (burn-in), F1 Nov 1–15, F2 Nov 16–30, F3 Dec 1–10, F4 Dec 11–20, F5 Dec 21–26. "Test" = Nov 1 or later.
- Replay variants: `V0` as placed; `V1` highest-ask leg per game; `V2` legs at 0.85–0.99; `V3` `V2` then highest-ask leg per game; `V3lo` lowest-ask leg per game; `V4` `V3` after dropping unprotected YES player props; `V5` two highest asks per game; `V6` highest ask per player. Every pick uses the ask at placement only.

## Programs (each on one line; keep apostrophes out)

Date-clustered hit minus ask (used in every leg table):

```
def cse: (group_by(.d) | map({s: (map(.y - .a)|add), n: length})) as $C | ($C|map(.n)|add) as $N | (($C|map(.s)|add)/$N) as $e | ($C|length) as $D | {n: $N, dates: $D, ask: ((map(.a)|add)/$N*1000|round/10), hit: ((map(.y)|add)/$N*1000|round/10), diff_pp: ($e*1000|round/10), se_pp: (if $D > 1 then (((($C|map((.s - $e*.n)*(.s - $e*.n))|add) * $D/($D - 1))|sqrt)/$N*1000|round/10) else null end)};
```

Walk-forward leg file (`jq -s -c '<program>' ../CLA-175_scripts/tl.jsonl > wf_legs.jsonl`):

```
def cl: if . > 0.995 then 0.995 elif . < 0.5 then 0.5 else . end; def rs: if .a < 0.85 then "LOW" elif .a > 0.99 then "HI" elif .cls == "YES_PROP" then "UNPROT" elif .k >= 2 then "SAMEGAME" else "CONFORM" end; [.[] | select(.sp != "cwbb" and .a != null) | . + {ind: (if .k == 1 then "I" else "S" end)} | . + {rs: rs}] | group_by([.m, .s, .ind]) | map(.[0]) | group_by(.d) | sort_by(.[0].d) | reduce .[] as $G ({cells: {}, out: []}; . as $st | .out += ($G | map(. as $r | ($st.cells[$r.rs] // {s: 0, n: 0}) as $c | ($st.cells[$r.cls + "|" + $r.rs] // {s: 0, n: 0}) as $c2 | {d: $r.d, sp: $r.sp, g: $r.g, m: $r.m, s: $r.s, u: ($r.m|split("-")|if length >= 4 then .[2] else "T" end), cls: $r.cls, rs: $r.rs, ind: $r.ind, a: $r.a, y: $r.y, p1: (($r.a + $c.s/($c.n + 200))|cl), p2: (($r.a + $c2.s/($c2.n + 200))|cl)})) | .cells = (reduce $G[] as $r (.cells; .[$r.rs] = ((.[$r.rs] // {s: 0, n: 0}) | .s += ($r.y - $r.a) | .n += 1) | .[$r.cls + "|" + $r.rs] = ((.[$r.cls + "|" + $r.rs] // {s: 0, n: 0}) | .s += ($r.y - $r.a) | .n += 1)))) | .out[]
```

Within-date effect of the independence flag (report 4.3): `x` = 1 for `I`, `e = y - a`, both demeaned within game date, slope with a date-clustered sandwich error:

```
def eff: (group_by(.d) | map((length) as $n | ((map(.x)|add)/$n) as $mx | ((map(.e)|add)/$n) as $me | map(. + {xd: (.x - $mx), ed: (.e - $me)}))) as $G | ($G|flatten) as $A | ($A|map(.xd*.xd)|add) as $sxx | (($A|map(.xd*.ed)|add)/$sxx) as $b | ($G|map(select((map(.xd*.xd)|add) > 0))) as $GG | ($GG|length) as $D | {effect_pp: ($b*1000|round/10), se_pp: ((($GG|map(map(.xd*(.ed - $b*.xd))|add)|map(.*.)|add)*$D/($D - 1)|sqrt)/$sxx*1000|round/10)};
```

Residual pair correlation by pair type (report 4.4), residual `r = y - p2`, unique `[m, s]`, ask 0.85–0.99, test dates:

```
def ps: {s: (map(.r)|add), q: (map(.r*.r)|add), n: length} | {pp: ((.s*.s - .q)/2), np: (.n*(.n - 1)/2)};
```

Per date: `unit` = sum over `[g, u]` groups; `game` = sum over `g` groups minus `unit`; `sport` = sum over `sp` groups minus sum over `g` groups; `xsport` = whole date minus sum over `sp` groups. Correlation = pair covariance ÷ mean squared residual; SE clustered by date.

Same-game blocks (`blocksB.jsonl`):

```
def prod: reduce .[] as $x (1; . * $x); [.[] | select(.sp != "cwbb" and .a != null and .a >= 0.85 and .a <= 0.99)] | group_by([.tk, .g]) | map({g: .[0].g, d: .[0].d, sp: .[0].sp, key: (map(.m + "|" + .s)|sort|join(",")), k: length, pa: (map(.a)|prod), y: (if all(.y == 1) then 1 else 0 end), mina: (map(.a)|min), nprot: (map(select(.cls=="PROT_YES"))|length), nyp: (map(select(.cls=="YES_PROP"))|length), units: (map(.m|split("-")|if length >= 4 then .[2] else "T" end)|unique|length)}) | unique_by(.key) | .[]
```

Walk-forward block factor: for each block size bucket (1, 2–3, 4–6, 7–10, 11+) the factor on a date is `(wins + 20) / (expected wins at asks + 20)` over earlier dates; forecast = `min(0.995, pa × factor)`.

Ticket replay on unique stripped leg sets (report 5): group `tl.jsonl` by `tk`, keep fully priced core tickets, apply the variant, keep sets of 2+ legs, `unique_by` the sorted leg list, then compare wins with the sum of ask products, SE clustered by slate.

Fill markup (report 6): `ln(P / A)` from `fills.jsonl`, `P` the buyer price and `A` the product of leg asks at placement; `posted = 1 / A`. Two-regressor fit on fills under 25x posted: `ln(P/A)` on games (`ng`) and extra same-game legs (`n − ng`), date-clustered.

Cost ratio (report 7.3): `kappa = ln(mid) / ln(ask)` from `panel_trk.jsonl`; realized value per bucket = `ln(hit rate) / ln(mean ask)`.

Dollar examples: contracts = stake ÷ (all-in cost per contract `P·(1 + 0.07·(1 − P))` rounded up to $0.0001), payout = contracts (rule from the CLA-080 memory note).

## Trap seen while checking

Filtering on the ask band *before* `group_by([.m, .s]) | map(.[0])` keeps a leg if any of its ticket appearances was in the band; filtering after assigns it by its first appearance. Protected YES legs at 85–94¢, Dec 21–23 and Dec 24–26: 302 and 163 legs (83.4%, 85.9%) by first appearance; 311 and 167 legs (83.9%, 85.6%) filtering first. The report uses first appearance throughout.

## Golden values

| Quantity | Value |
|---|---|
| Core-sport tickets / fully priced / slates | 560 / 413 / 44 |
| Clean tickets (every leg hit): all / priced | 10 / 7 |
| Unique priced legs in `wf_legs.jsonl` / test rows | 8,300 / 7,899 |
| `CONFORM` legs, all dates | 498 legs, ask 90.5, hit 90.6, diff 0.0 pp (SE 1.5) |
| `SAMEGAME` legs, all dates | 3,807 legs, ask 90.7, hit 90.6, diff −0.2 pp (SE 0.5) |
| `LOW` legs, all dates | 2,864 legs, ask 75.6, hit 74.3, diff −1.3 pp (SE 0.9) |
| Walk-forward Brier, all test legs | ask 0.1182; rule-status offset 0.1183; class × status 0.1183 |
| Walk-forward Brier, in-band test legs (n 5,265) | 0.0843 / 0.0844 / 0.0843 |
| Within-date independence effect, in-band test | −0.4 pp (SE 1.9), 513 independent legs, 24 dates |
| Pair correlation: same player / same game / other game / other sport | 0.133 (0.024) / 0.002 (0.005) / −0.003 (0.001) / 0.003 (0.002) |
| Blocks of 2+ in-band legs, joint hit ÷ product of asks | 0.978 (n 1,528); without protected legs 1.012 (n 1,169) |
| `V0` unique tickets: wins / expected at asks | 7 / 14.8 (413 tickets) |
| `V3` unique tickets: wins / expected at asks | 159 / 158.6 (298 tickets, 41 slates) |
| Fills under 25x posted, median `ln(P/A)` | +0.005 (Dec 1–20, n 18); −0.016 (Dec 26, n 6) |
| Fills under 25x, extra same-game leg coefficient | +0.0062 (SE 0.0026); first leg per game +0.0029 (SE 0.0065) |
| Tracked legs asked 99c | 783 legs, hit 97.6%, mid 97.6 |
| Dabble residual correlation: same event / other event | 0.015 (0.020) / 0.042 (0.011) |

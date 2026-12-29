# CLA-448 scripts: failure-mode and post-mortem review, velocity and spin decline (MLB-05)

Report: `../cla-448_failure_mode_and_post_mortem_review_velocity_and_spin_declin.md`. Research and shadow only.

## What ran and what did not

- **Ran (2026-12-27, parallel runner, about 22:31 to 23:10 PT):** five inline `jq` passes, listed below. `python3` is refused in this runner, so the Python prototype `cla448_ticket_counterfactual.py` was **never executed**.
- No SQLite database was opened. No game on or after 2026-12-27 was read (the newest MLB quote is 2026-09-27).

## Inputs (read-only)

| Short | Path | Use |
|---|---|---|
| KL | `../CLA-259_scripts/legs259.jsonl` | 28,034 real 2026 Kalshi strikeout quotes (`d`, `g`, `p`, `rung`, `y`, `bid`, `ask`, `mid`, `d3`) |
| EV | `../CLA-259_scripts/ev.jsonl` | as-of velocity features per start (`d3`, `d1`, `flag`) |
| SS | `../CLA-259_scripts/starts_slim.jsonl` | starter names, team id, home flag |
| RC | `data/real_kalshi_combos.jsonl` | placed-ticket ledger; one MLB ticket (2026-09-23, nine moneyline legs) |
| LA | `research/loss_autopsy/legs_all.jsonl` | 8,440 placed ticket-legs, Dec 1 to 25: zero MLB legs |

## Definitions

- `d3` = mean pooled four-seam + sinker velocity over the last three starts minus the as-of baseline of the eight starts before (mph; negative is a decline). Built strictly before the start (CLA-259 stage B).
- Class: `d3` null `MISS`; `<= -0.5` `DN`; `< 0.5` `FLAT`; else `UP`. The -0.5 threshold comes from CLA-307's 2023–2025 outcome floors (z -2.8), so it predates every 2026 quote used here.
- Candidate leg: YES floor if `0.85 <= ask <= 0.97` (price = ask, p = mid, hit = `y == 1`); NO ceiling if `0.85 <= 1 - bid <= 0.97` (price = 1 - bid, p = 1 - mid, hit = `y == 0`).
- Ticket: per date, after the policy filter, one leg per pitcher (the highest-p leg he has left), rank by p descending (tie by pitcher id), take the first N. A date counts only if every policy fills N legs, so all comparisons are paired by date.
- Policies: `base` none; `veloyes` YES floors need `d3` present and `> -0.5` (also drops MISS); `veloyesm` YES floors drop `DN` only; `velono` NO ceilings drop `UP`; `velo` = `veloyes` + `velono`; `placebo` drops legs with `(pitcher_id + day_index) % 4 == 0` (about a quarter, the same order of magnitude as the veto).
- Removed / added legs: legs in the base ticket and not the policy ticket, and the reverse. `b_only` / `x_only`: dates where only the base ticket or only the policy ticket won.

## Passes

1. `cand_legs.jsonl` (10,767 rows): KL to candidate legs (definition above).
2. Leg class table: `jq -s` group by side and class (report section 4.1).
3. `res_tickets.jsonl`: pools `yes`, `no`, `mix` x N in {3, 5, 8} x half {all, H1 before 2026-07-01, H2} x five policies: tickets won, mean product of mids, ticket Brier, leg hit rate, return per $1 at the product of asks, removed/added legs and their hits, discordant dates.
4. `res_tickets_bands.jsonl`: the same for YES 85–92c (N = 3, 5), mix 85–92c (N = 5), mix 85–97c N = 16 (the Dabble-shaped proxy), YES 85–97c N = 10; adds mean legs hit and dates with at least N - 1 legs hit.
5. `res_ticket_calibration.jsonl`: base tickets only, YES and NO pools, N in {3, 5, 8}: won against the sum of product-of-mid probabilities with a z, ticket Brier against the constant, leg hit minus mid, return per $1.
6. Placed-ticket check: `grep '"d":"2026-09-23"' SS EV | jq -s 'group_by([.g,.p]) | map(add)'` joined by hand to the nine legs of the placed ticket via MLB team ids.

Program body of pass 3 (one line in the shell; pass 4 differs only in the config generator and the extra fields):

```
def elig($pol): if $pol == "base" then true elif $pol == "velo" then (if .side == "yes" then (.d3 != null and .d3 > -0.5) else (.d3 == null or .d3 < 0.5) end) elif $pol == "veloyes" then (.side == "no" or (.d3 != null and .d3 > -0.5)) elif $pol == "velono" then (.side == "yes" or .d3 == null or .d3 < 0.5) elif $pol == "placebo" then (((.p + .di) % 4) != 0) else true end; def tick($pol; $N): map(select(elig($pol))) | group_by(.p) | map(max_by(.pm)) | sort_by([(0 - .pm), .p]) | .[0:$N]; def won: all(.[]; .hit); def prodf(f): reduce .[] as $x (1; . * ($x | f)); def key: (.p|tostring) + .side + (.rung|tostring); map(. + {di: (.d | strptime("%Y-%m-%d") | mktime / 86400 | floor)}) | ["base","velo","veloyes","velono","placebo"] as $pols | [ ("yes","no","mix") as $pool | (3,5,8) as $N | ("all","H1","H2") as $h | (map(select(($pool == "mix" or .side == $pool) and ($h == "all" or ($h == "H1" and .d < "2026-07-01") or ($h == "H2" and .d >= "2026-07-01")))) | group_by(.d) | map(. as $day | reduce $pols[] as $q ({}; . + {($q): ($day | tick($q; $N))})) | map(select(. as $t | all($pols[]; ($t[.] | length) == $N)))) as $T | {pool:$pool, N:$N, h:$h, days:($T|length)} + ( reduce $pols[] as $q ({}; . + {($q): ( ($T | map(.[$q])) as $ts | {won: ..., pred: ..., brier: ..., leghit: ..., ret: ..., vs_base: ...} ) }) ) ] | .[]
```

(The elided field bodies are spelled out in the executed command recorded in the report's appendix A.)

## Traps met

- In jq `null <= -0.5` is true: test `.d3 != null` before any threshold.
- `sort_by(-.pm)` is avoided (unary minus on input); `sort_by([(0 - .pm), .p])` works and gives a deterministic tie order.
- `tee` inside a pipeline is refused; redirect with `>` and print in a separate call.
- The quote extract has no ticker, so `*PROT` status of the 2026 strikeout quotes cannot be checked.

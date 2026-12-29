# CLA-786 scripts and reproduction

The runner requires approval for `python3`, and refuses `jq --slurpfile`, `-f` and `-L`. Every number in the report therefore comes from inline `jq -s` programs run on 2026-12-28 from `/workspace/master-betting`. `cla786_wf_exposure_gamecap.py` is a desk-checked prototype (9 self-test asserts) and **has not been executed**.

Inputs (read only, JSONL):

- `L` = `research/loss_autopsy/legs_all.jsonl` (12,418 placed ticket-legs)
- `T` = `research/claude_architect/reports/CLA-688_scripts/p688.jsonl` (32,356 tracker legs, NBA / NHL / NCAAB, Dec 3–26)

**Holdout filter, applied first in every pass:** `L`: `date < "2026-12-27"` and ticker date token `^26DEC(0[1-9]|1[0-9]|2[0-6])$`. `T`: `d < "2026-12-27"`. No Dec 27+ outcome was printed or used in any pass.

Shared jq definitions:

```
def tok: ((.ticker|[match("-(26[A-Z]{3}[0-9]{2})").captures[0].string]|.[0]) // "x");
def cls: if (.market|test("PROT")) then (if .ask>=0.96 then "prot96" else "protlo" end)
         elif (.market|test("TOTAL")) then "tot_"+.side
         elif (.market|test("GAME|ML|SPREAD")) then "team_"+.side else "p"+.side end;
def fold: if .date<"2026-12-10" then "F1" elif .date<"2026-12-19" then "F2" else "F3" end;
```

Unique legs: `group_by(.ticker+.side) | map(sort_by(.placed)|.[0])` (earliest placement, the CLA-715 copy guard). Ticket passes use every ticket-leg.

| Pass | Report § | Core | Check value |
|---|---|---|---|
| W1 lead-offset walk-forward | §2 | unique pregame legs with `lead_h`, ask 0.85–0.99; for each date D, offset = shrunk (k = 100) residual of the sport × class (and sport × class × lead bucket) on dates < D; Brier at ask, class offset, class + lead offset; first date per cell dropped | NBA pno n 1,088: 0.0740 / 0.0738 / 0.0739 |
| W2 XS-1 per date | §3.1 | non-PROT ticket-legs, ask 0.85–0.98, `lead_h > 0`; per ticket short (< 1.5 h) − long (≥ 3 h) mean of `y − ask`, weight min(n_s, n_l); grouped by date | NBA Dec 10: 5 tickets, w 79, +6.9 |
| W3 XS-1 against tracker mids | §3.2 | W2 restricted to legs joined to `T` (w0, w1 ≤ 0.05), residual against `a`, `m0`, `m1` (`jq -s` over T then L, tracker rows told apart by `.l`) | NBA k 22, +8.8 / +9.4 / +9.2 |
| W4 stat-share mechanism | §3.3 | NBA non-PROT player props, minutes ≥ 10; `rr = (actual/minutes)/(l10_mean/l5_min)`; spike `rr > 1.3`, slump `rr < 0.7` | NO, ≥ 3 h: n 286, 29 misses, spike 29.0% |
| W5 placer filter by fold | §4 | `T` legs m1 85–98c, w1 ≤ 0.05, flagged placed if `ticker:side` is in `L`; within-game placed − unplaced residual against m1 | NBA F2 +0.9 (1.3), 49 games |
| W6 band × class × fold | §5.1 | unique legs, ask ≥ 0.85, not NCAAB, pregame or no lead; residual against ask, clustered by `event_id` | pno 85–90: 699 legs, +2.0 (1.3) |
| W7 class × fold | §5.2 | as W6 by sport × class, NCAAB included | NBA protlo 412, −4.5, F3 only |
| W8 ticket replay | §6 | per ticket: original; card V = drop NCAAB, ask < 0.85, `protlo`, `pyes`, then C1 (highest ask per player) and C3 (highest ask per NHL team among NHL player NO); card S = card V ∩ {prot96, team_yes, tot_no}; tickets with ≥ 2 kept legs; W = all kept legs hit; E = Σ Π ask | card V: 164 tickets, W 52, E 46.26 |
| W9 ticket size | §6.2 | per-leg residual by ticket leg count | 50+: 56 tickets, −1.7 |
| W10 NHL NO pairs | §7.1 | within each ticket, unique pairs of NHL player NO legs; joint misses against Π(1 − ask); pairs de-duplicated across tickets | same team 1,291 pairs, 21 vs 14.2 |
| W11 overdispersion | §7.2 | unique NO legs, ask ≥ 0.85; `D = Σ(M−E)² / Σ a(1−a)` over teams or games with ≥ 2 legs | NHL game D 1.69 (38 games) |
| W11b tracker overdispersion | §7.3 | `T` NHL points NO, m1 85–98c, w1 ≤ 0.05, one rung per player (max m1), p = m1; team = player segment of `.l` starts with the first team of the game code (3-letter, with a 2-letter fallback) | team D 1.67 (213 units), game D 1.56 (110) |

The exact one-line bodies are in this session's tool transcript; the table gives the filters and a check value for each so a re-run can confirm it.

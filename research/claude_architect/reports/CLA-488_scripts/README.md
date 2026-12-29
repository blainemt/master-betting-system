# CLA-488 scripts and extracts

Worker 3, December 27, 2026, 11:30 PM to 12:15 AM PT. Research only. The runner refuses `python3`, so every number in the report comes from the inline `jq` programs below, run from `/workspace/master-betting`. Inputs are saved extracts only:

- `research/claude_architect/reports/CLA-206_scripts/tl2.jsonl` (18,202 graded ticket-legs, Sep 23 – Dec 26, 2026)
- `research/claude_architect/reports/CLA-456_scripts/wf_gate_rows.jsonl` (CLA-456 walk-forward `p_adj`)

No database was opened. Nothing dated December 27, 2026 or later was read.

## Files

| File | Content |
|---|---|
| `tix_priced.jsonl` | 403 tickets whose every graded leg has an ask in (0, 1): legs, misses, `mu = Σ(1−a)`, `v = Σa(1−a)`, `A = Πa`, `z = (m − mu)/sqrt(v)`, same-game share `sg`, fill price, stake |
| `short_tix.json` | the 57 tickets with `A ≥ 0.05` (where 12.3 of the 14.7 expected wins sit), with class calibration and every missed leg |

## Program bodies (verbatim, each one line in the shell)

P1, build `tix_priced.jsonl`:

```
jq -s -c 'map(select(.sp!="cwbb")) | group_by(.tk) | map(select(all(.[]; .a!=null and .a>0 and .a<1))) | map({tk:.[0].tk, pd:.[0].ts[0:10], price:.[0].price, ct:.[0].contracts, stake:.[0].stake, n:length, ng:([.[].g]|unique|length), m:(map(select(.y==0))|length), mu:(map(1-.a)|add), v:(map(.a*(1-.a))|add), lnA:(map(.a|log)|add), sg:((map(select(.k>1))|length)/length)}) | .[] | . + {z:((.m-.mu)/(.v|sqrt)), A:(.lnA|exp)}' tl2.jsonl > tix_priced.jsonl
```

P2, overdispersion and wins against `ΣA` by same-game share, length and period: `def agg` over `tix_priced.jsonl` (count, wins, `Σ A`, mean and variance of `z`), grouped three ways.

P3, ticket-level `Π p_adj` against `Π ask`: concatenate `tix_priced.jsonl` and `wf_gate_rows.jsonl`; key tickets by `tk`; keep tickets whose `wf_gate_rows` count equals their leg count (397); compare wins, `Σ A`, `Σ Π p_adj`, Brier and log loss.

P4, conditional kill per class. Classes: `ncaab` (sport `cbb`), `prot_lt96` (`*PROT` YES, ask < 0.96), `prot_ge96`, `std_yes_97` (standard YES prop, ask ≥ 0.97), else `c7`. For each class and ticket: D = class legs, K = the rest; among tickets with all of K hit, killed = any D miss, expected = Σ(1 − ΠD.a), variance Σ ΠD.a(1 − ΠD.a).

P5, reuse gradient. Unique key `[market, side, placement date]`; `r` = distinct tickets on that slate holding the leg; buckets 1 / 2 / 3–5 / 6+; hit − ask with date-clustered SE `sqrt(Σ_d (Σ_i (y − a − ḡ))²)/N`; repeated after excluding `prot_lt96` and NCAAB, by period, and at 90c+.

P6, X1 walk-forward. Unique legs (earliest placement per `[market, side]`) at ask ≥ 0.97, classes `std_yes_97` / `prot_yes_97` / `other_97`. Trailing (strictly earlier dates, same class) hits `h`, count `n`, ask sum `Σa`. V1 (CLA-456 X1): `p1 = min(a, (h + 19)/(n + 20))`. V2 (ask-centred): `p2 = clip(a + (h − Σa)/(n + 20), 0.5, 0.995)`. κ = `ln p / ln a`, reject if κ > 1.25. Test window Nov 1 – Dec 26. Brier difference clustered by date: `SE = sqrt(Σ_d D_d²)/N` with `D_d` the per-date sum of `(y − a)² − (y − p)²`.

P7, walk-forward dollar floor. Tickets with a fill price, sorted by date; `f_wf` = median of `price − A` over earlier-date tickets posted at 20x or more (needs ≥ 10). Report `|A + f_wf − P|/P`, `|A − P|/P` and `A/P` by posted bucket.

P8, exact Poisson-binomial tail of ticket wins:

```
def pb: reduce .[] as $p ([1] + [range(0;40)|0]; [range(0;41)] as $ix | [ $ix[] as $k | (.[$k]*(1-$p)) + (if $k>0 then .[$k-1]*$p else 0 end) ]);
```

then `map(.A)|pb|.[0:8]|add` = P(wins ≤ 7).

P9, walk-forward uniform ratio. For each ticket date d, `r_d = Σy/Σa` over unique legs first placed before d (needs ≥ 200, else 1). Ticket forecast `A·r_d^n`.

P10, flagged-class split. A ticket is flagged if it holds any `ncaab`, `prot_lt96` or `std_yes_97` leg. Wins against `ΣA` and the exact tail for each group; drop counterfactual: kept-leg product `A_keep` and wins after.

P11, X2 reuse-cap replay (all 551 non-cwbb tickets). Tickets sorted by placement time within each slate; a wave starts after a gap of more than 20 minutes. For each ticket-leg: `si` = its count on the slate so far including this ticket, `wi` = same within the wave. Over-cap if `si > 3` or `wi > 2`. Counterfactual: over-cap legs replaced by a calibrated substitute at the same ask, so the ticket wins with probability `Π a_overcap` if its within-cap legs all hit. Conditional kill = among tickets whose within-cap legs all hit, those an over-cap leg killed.

P12, `*PROT` YES 85–96c unique legs by placement date.

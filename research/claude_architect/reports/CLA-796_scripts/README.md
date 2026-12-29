# CLA-796 scripts: implementation prototype for the 2026-12-24 discovery "Findings" (pass 3)

Research only. Every number came from inline single-line `jq` run in this folder on Dec 28, 2026 (11:20–11:40 AM PT). No database was opened. Graded data stop at Dec 26, 2026, and every ticket with any leg whose ticker date token is after `26DEC26` was dropped. The Dec 28 pool was read for prices only.

`cla796_findings_shadow.py` and `tests/test_cla796.py` were **not executed**: the parallel runner refuses `python3`. The jq stage `cla796_stage.jq` is the reference. It cannot be run with `jq -f` here, so its body was pasted inline, character for character. Run `python3 -m unittest tests.test_cla796` from this folder before using the port.

## Files

| File | What |
|---|---|
| `s1_tickets.jsonl` | 264 placed Kalshi tickets (Dec 1–26) with aggregates: legs `n`, misses `k`, `e_a` = Σ(1−ask), `v_a` = Σask(1−ask), `lp_a` = Σlog ask, the same for `cal_p` and min(cal_p, 0.95), class counts |
| `s1b_ticket_legs.jsonl` | The same 264 tickets with per-leg arrays `L[] = {a, c, y, cl, sp, g}` |
| `cert_table.jsonl` | Certification table: class × ask band on unique placed legs (CLA-175 `tl.jsonl`, through Dec 26). Fields: n, games, dates, ask, hit, deff_obs, deff_used, n_eff, cert_lb (one-sided 95% Wilson on n_eff), cert_margin_pp |
| `cla796_stage.jq` | Shadow stage. Input: `cat cert_table.jsonl POOL.json \| jq -s -c '<body>'`. Output: one `cla796.findings_shadow.v1` row per leg |
| `shadow_2026-12-28.jsonl` | Stage output on `data/prewarm_pool/latest_pool.json` (generated 2026-12-28 11:21 PT, 239 legs) |
| `cla796_findings_shadow.py` | Python port: `shadow`, `leg_row`, `cert_table`, `wilson_lb`, `ticket`, `dabble16`, `haircut_fit`, `ticket_clean_logloss` |
| `tests/fixture_pool.json`, `tests/fixture_cert.jsonl` | 8 fixture legs covering every flag, and 6 certification rows |
| `tests/expected_shadow.jsonl`, `tests/expected_ticket_dabble.json` | jq outputs on the fixtures (parity targets) |
| `tests/test_cla796.py` | 14 unittest cases |

## Source and sources not used

- `research/loss_autopsy/legs_all.jsonl`: placed ticket legs with ask, cal_p and result. Only `hit` and `miss` legs are used. `void` and `unfinalized` legs are dropped, and ticket wins are rebuilt from the legs because `ticket_won` counts cash-outs (memory note: loss-autopsy ledger traps).
- `CLA-175_scripts/tl.jsonl`: unique placed legs by market + side for the certification table.
- `CLA-186_scripts/base.jsonl`: tracked legs with both ask and mid, used for the haircut-equals-half-spread check.
- `CLA-055_scripts/legs_graded.jsonl`: graded Dabble slip legs with `slip_id`.

## Pass programs (single-line jq; shortened descriptions)

1. **S1 ticket table.** Group `legs_all` by `combo`, keep hit/miss legs, drop tickets with any ticker date token after Dec 26 (`tokd` = `20YY-MM-DD` from the second ticker segment), and aggregate.
2. **Excess misses by size.** Buckets ≤10, 11–20, 21–35, 36–50, 51+. Reports `xs_per_leg_pp` = (Σk − Σe_a)/Σn, `phi` = Σ(k − e_a)²/Σv_a, clean tickets observed against Σexp(lp_a), and a date-clustered z of Σ(k − e_a).
3. **Size slope.** OLS of (k − e_a)/n on n, with a date-clustered sandwich SE.
4. **Walk-forward haircut.** Test dates from the 6th date. On training tickets (d < D): global h = Σ(1−y)/Σ(1−a), and class h (classes PLO = PROT under 96c, P96, TAIL, NO_CEIL, YES_PROP, ML) with at least 200 legs, else 1. Scores per test ticket: log loss of the all-hit indicator under independence (p clipped to [0.005, 0.995]), squared miss-count error, and leg Brier. Differences against the raw ask are date-clustered.
5. **Class table with per-ticker de-dup.** `group_by(.ticker + "|" + .side) | map(.[0])` at ask ≥ 0.90 with game-clustered z. **Trap:** an earlier de-dup on (game, class, ask, result) merged different players who shared a game, ask and result. It merged hits more often than misses and moved NO-ceiling hit rates from 93.0% to 86.4%. Never de-dup on outcome-bearing keys.
6. **Haircut against the mid.** On tracked legs at ask 0.90+: h_mid = Σ(1−m)/Σ(1−a) and h_real = Σ(1−y)/Σ(1−a).
7. **Dabble slips.** Group by `slip_id` (rows with a null `p` or `hit` dropped) and report miss counts, phi and expected clean slips.
8. **Certification table.** De-dup by market + side, ask ≥ 0.85, no `cwbb`. deff_obs = (game-clustered variance of the mean)/(binomial variance). It is null when the hit rate is 0 or 1. deff_used = max(deff_obs, mean sport deff {nba 1.09, nhl 1.35, cbb/ncaab 1.86, other 1.5}, 1). n_eff = n / deff_used. cert_lb = Wilson lower bound with z = 1.645.
9. **Shadow stage**, then the ticket and `dabble16` functions on the stage output (see `expected_ticket_dabble.json` for their exact output shape).

## Golden values

| Check | Value |
|---|---|
| Core tickets with full asks | 251 tickets, 9,779 legs, 1,394 misses vs 1,218.11 expected at ask; +1.8 pp per leg; date-clustered z 2.12 (17 dates) |
| Clean tickets | 2 observed vs 8.098 expected at ask (4.279 of them from tickets with 10 legs or fewer) |
| Size slope | +0.06 pp per 10 legs, SE 0.22, z 0.27 |
| Overdispersion | phi 1.23 at ask; 1.07 after the global haircut h = 1.144 |
| Walk-forward haircut (174 test tickets, 12 dates, 1 clean) | Σp_clean: ask 4.735, h 3.599, class-h-96 3.631. Log loss: 5.66 / 4.51 / 4.56. Class-h-96 vs ask: z −1.98. Global h clean log loss z −2.97. Leg Brier z −0.54 |
| Last-date class h | PLO 1.58, YES_PROP 1.20, TAIL 1.13, NO_CEIL 0.99, P96 1.00, ML 1.00, global 1.12 |
| Tracked legs at ask 0.90+ (9,985) | h_mid 1.186, h_real 1.157, real/mid 0.976 |
| Dabble 16-leg slips | 32 slips, 17 dates; 193 misses vs 183.56 expected; phi 1.24; 0 clean vs 0.317 expected; mean 8.3 games, mean largest game 3.4 legs |
| Cert table PROT_YES 96–98c / 98c+ | 44/44, n_eff 39.0, LB 0.935 / 49/49, n_eff 43.6, LB 0.942 |
| Dec 28 11:21 pool | 239 legs: PROT 148 (5 PASS, 143 WARN), TAIL 89 (42 PASS), ML 2. PROT 96c+ asks: 8, mean mid 0.953, 4 with mid ≥ 0.96 |

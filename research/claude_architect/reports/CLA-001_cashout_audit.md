# CLA-001: Pre-live audit of the CoS-093 automated Kalshi cash-out system

- **Auditor:** Claude (Chief Quant & Pre-Live Auditor), read-only audit, 2026-12-26 (PT)
- **Scope:** CoS-093A sell helper (`scripts/cashout_combo.py`), CoS-093B Kelly/log-wealth trigger (`research/model_researcher/cos093b_optimal_cashout_2026-12-25/`), CoS-093C monitor (`research/live_tracker/cashout_monitor/`), and the `hit_pct` / `open_legs` producer (`research/live_tracker/compute.py`)
- **Method:** source review with line citations; ran the existing tmp_path-only unit tests (`120 passed, 2 deselected`); worked the math by hand. No database, data/ tree, process, service, or trading API was touched.

## Executive summary

**Verdict: NO-GO for live cash-outs. Dry-run may continue, but only after the soak configuration is fixed.**

1. **Live is locked today, and that is verified.** With the code as shipped, `--live` cannot start. The bridge reports `is_stub=True` unless built with `allow_live=True`, `build_sell_adapter()` never does that, and the `LIVE_ENABLED` file is absent.
2. **The sale floor is not tied to the quote that triggered the sale (Critical).** CoS-093B hands `ce_hold_usd` to CoS-093A as the minimum net proceeds. That number can be far below the quote. In the Dec 25 replay at W=$8.28, the quote's net was $375.71 but the floor was $30.63, so a thin RFQ maker bidding about 3¢ instead of 37.6¢ would have been accepted. The rule's own gates (anti-lowball, minimum stake multiple, margin) are never re-checked at the price actually executed.
3. **The frozen rule R3 failed its own preregistered promotion test (Critical).** PREREG §5.2 required R3 to beat R4 on ΔE[log W] at every bankroll from <redacted> to <redacted>. It loses at $50, $250, $558 and $1,000. At the bankroll actually in use (~$558), R4 is better on both ΔE[log W] (+0.0869 vs +0.0213 nats) and geometric growth (1.228× vs 1.123×). REPORT §1.3 also documents a myopic early trigger: R3 would sell a $1,044.88 ticket for $35.60 at p≈4%.
4. **The documented kill switch does not stop a running monitor (Critical).** `LIVE_ENABLED` and `DRY_RUN` are checked only at startup, yet DESIGN.md says "Remove `LIVE_ENABLED` to stop."
5. **Sales that may have filled are treated as retryable and leave no record (High).** If CoS-093A fails after the accept call (no fill confirmed within 8 s, an exception, or a non-2xx accept reply), the monitor maps it to "rejected". It writes no receipt, ledger row or alert, and re-tries on the next cycle, which contradicts the "never blind retry" promise.
6. **The trigger mostly fires when the market disagrees with the tracker, which is where it is least reliable (High).** `hit_pct` is a product of leg mids that assumes independence, it can be up to 15 minutes old, and nothing sanity-checks it. CoS-093B's correlation penalty lowers p further, in the wrong direction for positively correlated same-game legs. At W=$558, a typical ticket only triggers when net proceeds are at or above the tracker's fair value. In practice that means selling when the tracker is stale or understates the correlated joint probability.
7. **The dry-run soak has tested nothing yet (High).** There have been 7 cycles with 0 eligible and 0 triggered tickets; every open ticket was skipped with "no cash-out quote". The documented launch command passes neither `--sell-adapter` nor `--bankroll`, and with the bridge a dry-run trigger is logged as `execute_rejected` rather than `dry_run_cashout`.

---

## 1. What was verified as correct (keep these)

| # | Property | Evidence |
|---|---|---|
| V1 | `--live` refused unless 5 conditions hold (flag, kill-switch file, non-stub adapter, non-stub rule, `DRY_RUN` explicitly false) | `monitor.py:504-518`, `monitor.py:753-759`; tests `test_cli_live_refused_by_default`, `test_live_still_refused_with_bridge_and_093b` pass |
| V2 | Shipped bridge cannot go live: `is_stub = not allow_live`; `build_sell_adapter()` returns `CoS093ABridge()` (allow_live False) | `cos093a_bridge.py:90-93`, `181-182` |
| V3 | Dry-run with a **non-stub** adapter never calls `execute_cashout` (local simulation) | `monitor.py:664-668`; `test_dry_run_never_calls_real_execute_and_writes_only_workdir` |
| V4 | Dry-run with the bridge: two independent locks. The bridge passes `dry_run=not live, live=live`; the helper only writes if `live and not dry_run` | `cos093a_bridge.py:152-158`; `cashout_combo.py:455-456`, `511-517` |
| V5 | Helper dry-run returns **before** writing its idempotency state, so dry-run keys never block a later live sale | `cashout_combo.py:511-517` vs `519-531` |
| V6 | Intent is written as `pending` before any sell, and an adapter exception leads to `unknown` (blocking) | `monitor.py:659`, `672-676` |
| V7 | Single-instance `flock`, atomic temp+fsync+`os.replace` writes, and flocked ledger appends | `monitor.py:98-160` |
| V8 | RFQs are always DELETEd (`finally`); the probe never calls `/accept` | `cashout_combo.py:756-758`, `975-984` |
| V9 | `hit_pct` units are consistent: `compute.pct = round(100*x, 4)`, and the monitor divides by 100 | `compute.py:339-340`; `monitor.py:167-172`; `test_hit_pct_is_percentage` |
| V10 | Fee formula reproduces the 3 Dec 25 fills (hand-checked, see §3.1) | `cashout_combo.py:85-109`; `cashout_trigger_rule.py:79-116` |
| V11 | Live mode refuses an adapter that reports `dry_run=True` for a fill | `monitor.py:685-687` |
| V12 | Unit tests: `pytest -p no:cacheprovider test_monitor.py -k "not compute" tests/test_cashout_combo.py .../test_cashout_trigger_rule.py` → **120 passed, 2 deselected** | run 2026-12-26; the 2 compute tests were skipped because importing `compute.py` imports the credentialed `kq` client at module load (`compute.py:23-25`) |

---

## 2. Findings

Severity scale: **Critical** = must fix before any live sale. **High** = likely to lose money or corrupt the books in live use. **Medium** = a real gap, but bounded or less likely. **Low** = cleanup or a latent issue.

| ID | Sev | Location | Description | Concrete failure scenario | Recommended fix |
|---|---|---|---|---|---|
| **C1** | Critical | `plugins/cos093b_trigger_rule.py:152-158`; `monitor.py:633-651`, `671`; `cashout_combo.py:232-235`, `604-621` | The execution floor is `min_proceeds_usd = ce_hold_usd`, the **indifference** point under the haircut probability `p_eff`. It is not tied to the quote that triggered the decision, and it ignores the rule's own gates (`min_bid_fair_ratio`, `min_stake_multiple`, `margin_nats`, `min_bankroll_frac`). The decision is priced on the order-book bid, but the sale goes through a **new RFQ**, where the helper accepts the *highest* maker quote with net ≥ floor. | Dec 25 replay (REPORT §4) at W=$8.28: quote net $375.71, CE=$30.63, so floor=$30.63. A single lowball maker bidding ~$0.032/contract on 1,044.88 contracts gives net ≈$31 ≥ floor, and it **executes**. The rule itself would reject that price as an illiquid lowball (31/397 = 0.08 < 0.70, ΔlogW ≈ 0.009 < 0.015). Under the tracker's raw p=0.38, CE_raw ≈ $43.9, so the fill also loses log-wealth. A second example: stake $60, CE floor $56.83, so a fill at $57-60 realises a loss, which `min_stake_multiple=1` forbids. | Floor = max(quote_net × (1 − s_max) with s_max ≈ 2-3%, C*_gates), where C*_gates is the smallest net that passes **every** gate: `(W+CE_eff)·e^m − W`, `stake·min_mult`, `min_bfr·p_raw·N` (unless the override applies), `min_bf·W`, `min_cash`. Better still, re-run `evaluate_cashout` on the RFQ quote itself inside the helper before `/accept`. Add a test. |
| **C2** | Critical (validation) | `PREREG.md:46-51` vs `REPORT.md:45-59`, `REPORT.md:19-21` | R3 was frozen as the default even though it **fails PREREG §5.2** ("strictly outperforms R4 on ΔE[log W] across $15..$1000"). R4 beats R3 at W=$50 (1.7756 vs 1.4951), $250 (0.3043 vs 0.1040), $558 (0.0869 vs 0.0213) and $1,000 (0.0249 vs 0.0124). §5.1 also requires a CI lower bound > 0 at W ≤ $250, but at $250 the reported CI is `[0.000, +0.275]`, and haircut sweeps were run only at W=$50. §5.3 promises "hysteresis unit tests", but there is no hysteresis anywhere in the code. REPORT §1.3 documents the myopic early trigger. | At the live bankroll (Dec 26 cash ≈ $558), the deployed rule is the *worse* of the two preregistered candidates on both stated metrics. On `D25W4_45_PROT` it would have sold for $35.60 at p≈4% instead of the $375.71 obtained later (REPORT §1.3). | Do not promote R3 for live use. Either (a) pre-register v2 with continuation value / minimum-progress gating (§3.4) and re-run Track B at W ∈ {$250, $558, $1000}, or (b) explicitly re-decide with the owner, recording that §5.2 failed. Until then, live mode should require a new, separately approved rule version. |
| **C3** | Critical (ops) | `monitor.py:753-759` (only check of `live_guard`), `monitor.py:564-602` (no per-cycle check); `DESIGN.md:128` | The `LIVE_ENABLED` kill switch and the `DRY_RUN` env are checked **once at startup**. `run_once()` never re-checks them. DESIGN.md says "Remove `LIVE_ENABLED` to stop." | An operator deletes `LIVE_ENABLED` during a bad slate expecting sales to stop. The `--loop` live process keeps selling until it is killed. | Re-check `os.path.isfile(LIVE_KILL_SWITCH)` at the top of every `run_once()` and immediately before every `execute_cashout`. If it is missing, log, skip, and drop to dry-run or exit. Add a test that deletes the file between cycles. |
| **H1** | High | `cashout_combo.py:641-649` (accept non-2xx → `refused`), `740-745` (`accept_no_fill_confirmed` → `cancelled`), `747-755` (exception → `error`); `cos093a_bridge.py:161-165`; `monitor.py:680-684`; contradicts `DESIGN.md:42` | Helper outcomes that happen **after `PUT accept` was sent** become `rejected` or `error`, and the monitor treats both as "nothing sold, re-evaluate next cycle". It writes no receipt, ledger row or alert. The helper's idempotency treats `cancelled/refused/error` as retryable under the same key (`cashout_combo.py:479`). | Kalshi takes 9 s to confirm a fill (the helper waits 8 s, `fill_poll_timeout_s`): the result is `cancelled`, the RFQ is DELETEd after the trade already happened, and the monitor marks `rejected` with no record. Next cycle: if fully filled, the positions GET shows 0 and the helper refuses (so the only protection is positions freshness); if partially filled, the **remainder is sold again** under the same key. Either way `data/real_kalshi_combos.jsonl` and `data/real_bets/` miss a real fill. | In the bridge: if `"PUT accept"` appears in `res.writes` and the decision is not `executed`/`partial_fill`, return a new status `unknown`. In the monitor: treat `error` and `unknown` as **blocking** (`state=unknown`) and queue a reconciliation alert. In the helper: after a timeout, do one final positions + fills reconciliation before deciding, and record `post_accept_uncertain` as a blocking status. |
| **H2** | High | `monitor.py:528`, `723` (`max_snapshot_age_s=900`) vs `monitor.py:529`, `724` (quote 120 s); `DESIGN.md:22` | `hit_prob` can be up to **15 minutes** older than the quote. In live sports, the bid moves first and the snapshot catches up later. Stale-low p plus a fresh bid looks like an over-generous bid, and there is no upper bound on `bid_fair_ratio`. | A leg resolves favourably, so true p goes from 0.30 to 0.60 and the bid moves to 0.55. The snapshot still says 0.30. Hand calculation at W=$558, N=250: net=$133.17, while CE(p_eff≈0.29)≈$63, so the rule says **CASH_OUT**. True fair value is $150, so the sale costs ≈ $16.8 (11%), and it is below CE under the true p (≈$138.8), so it is negative in log terms too. | Max snapshot age ≤ 60-90 s while games are live. Require \|quote time − snapshot time\| ≤ 60 s. Re-check snapshot age per ticket right before execution. Add a disagreement guard: if `C_net/(p_raw·N) > 1.25` (or < 0.5), HOLD and require confirmation on two consecutive fresh snapshots (hysteresis). |
| **H3** | High | `cos093a_bridge.py:115-148`; `cashout_combo.py:830-876`, `1045-1046` | The default quote source is `GET /markets/{ticker}` (`market_book`), but execution uses an RFQ. The book bid may be a resting order hours old, and `quoted_at` is the **fetch** time (`_now_pt_iso` at `:1046`), so the monitor's 120 s quote-age guard measures nothing about how fresh the price is. DESIGN.md:79 notes 18/21 Dec 25 RFQs got no maker quotes. | A stale high resting bid triggers CASH_OUT. The RFQ then fills at a much lower maker price, down to the C1 floor. Every gate was evaluated on a price that was never available. | For live, decide on an executable price: `allow_rfq_probe` quotes, or re-evaluate inside the helper on the chosen RFQ quote (see C1). For `market_book`, use the book's own last-update timestamp if Kalshi exposes it, otherwise treat the quote as indicative only and never as a trigger. |
| **H4** | High (model) | `compute.py:12`, `1032-1040` (`hit = Π p_now`, independence); `compute.py:311-336` (p_now = leg mid / last / ask÷2); `cashout_trigger_rule.py:236-256` (correlation penalty multiplies p **down**) | The tracker's p ignores correlation between legs. CoS-093B then *lowers* p for same-game legs (0.985^k, floor 0.90). That floor is reached by almost every same-game parlay (SGP), so they effectively get a flat 10% haircut on top of the volatility haircut. For **positively** correlated SGP legs the true joint probability is *above* the product, so the penalty has the wrong sign. Kalshi combo makers do price correlation, so bid / Π p_i > 1 is systematic on exactly these tickets. | Two legs with p=0.6, ρ=0.3: product 0.36, true 0.432. The rule uses 0.355. At W=$558, N=250, a fair combo bid of 0.42 gives net $100.74 > C*≈$87.9, so CASH_OUT. That gives up ≈$7.3 EV (true fair $108), and under the true p the sale would not clear the rule's own 0.015-nat margin. The backtest (Track B1: `bid = p_live·(1−h)` ≤ fair) never models this situation. | Make the correlation adjustment signed, or none until estimated: estimate pairwise correlation from leg type (same-team ML + player over is positive; opposing-player props can be negative), or anchor p to the combo market's own mid. At minimum, drop the downward same-game penalty until calibration data supports it, and log `bid/Π p_i` by ticket type in the soak. |
| **H5** | High (process) | `dry_run_events.jsonl` (125 lines, 2026-12-25T22:26:51 → 2026-12-26T01:00:20 PT); `DESIGN.md:126`, `130`; `cos093a_bridge.py:166-167`; `monitor.py:680-684` | The soak so far has **7 cycles, 0 eligible, 0 triggered, 0 dry-run cash-outs**. Every open ticket was skipped as "no cash-out quote" because the default stub adapter has no quotes file. The documented launch command omits `--sell-adapter` (so no quotes) and `--bankroll` (so every evaluation would HOLD with "bankroll missing"). Even with the bridge, a dry-run trigger becomes `dry_run_ready` → `status="dry_run", filled=0` → `execute_rejected`. No `dry_run_cashout` record or alert is ever produced, and the ticket re-triggers every 30 s, each time doing an authenticated positions GET. | Rollout step 4 ("review `dry_run_events.jsonl` decisions") would show nothing usable, or rows of `execute_rejected` that look like failures. | For the soak, run `--sell-adapter cos093a_bridge.py --bankroll <cash>`. In dry-run, **always simulate locally** (do not call `execute_cashout` at all, see M1), so every trigger writes a `dry_run_cashout` with the quote, floor, gates and the floor-vs-quote gap. Mark dry-run triggers as handled for some cooldown so they are not re-sent every cycle. |
| **H6** | High | `monitor.py:129-134`, `307-312`; `cashout_combo.py:326-336` | Both idempotency stores **fail open**: an unreadable or corrupt JSON file is treated as `{}`, so every `pending/sold/partial/unknown` block disappears at once. | A manual edit or partial copy corrupts `state_live.json` and the helper state. `unknown`/`pending` tickets (outcome uncertain) become eligible again. Only the Kalshi positions GET stands between that and a re-sale, and nothing reconciles the books. | On any parse error for an *existing* file: refuse to run live (exit non-zero) and alert. Keep a `.bak` of the last good state and an append-only intent journal that is replayed at start. |
| **H7** | High | `monitor.py:167-172`, `247-248`; `plugins/cos093b_trigger_rule.py:112-114` | The only check on `hit_prob` is that it lies in (0, 1). Nothing cross-checks it against `Π open_legs[].live_p`, although both are in the same row (`compute.py:1066-1087`). A units regression (a fraction written as `hit_pct`) or a bad leg price passes. | If `hit_pct` became 0.30 instead of 30 (p=0.003): W=$558, N=250, bid 0.29 gives net ≈$68.9, CE ≈$0.60, ΔlogW ≈ +0.115, so **CASH_OUT**, with a C1 floor of **$0.60**. The correct p=0.30 gives HOLD (C*≈$72.9). | HOLD unless \|hit_prob − Π live_p\| ≤ 1e-3 (or a ratio within 2%) and the legs list is complete (`len(open_legs) == legs_open`). Also HOLD if `C_net/(p·N)` is outside [0.5, 1.25] (ties into H2). |
| **M1** | Medium | `monitor.py:664-671`; `interfaces.py:270`, `282` | Dry-run safety depends on adapters correctly declaring `is_stub`. Any adapter reporting `is_stub=True` gets `execute_cashout` called in dry-run. Today that only reaches the helper with `dry_run=True`, which still performs an authenticated `GET /portfolio/positions` through `/tmp/kq.py`. | A future `plugins/cos093a_sell_adapter.py` that is live-capable but labelled `is_stub=True` during development (it is auto-discovered by default, `interfaces.py:262-263`) would execute real sales in "dry-run". | In dry-run, never call `execute_cashout` on any adapter; always build the simulated `CashoutExecution` locally. That also fixes the H5 dry-run reporting problem. |
| **M2** | Medium | `monitor.py:278-294` | Quote guards are skipped when fields are missing. `quoted_at` is optional (no age check if absent). A **future** `quoted_at` passes (no negative-age check). Spread is skipped when `ask_price is None` (all RFQ quotes, and one-sided books). Depth is skipped when `None`. | An adapter bug that drops `quoted_at` or sets it in the future, together with a cached quote, passes every guard. | Require `quoted_at` in live mode. Reject age < −5 s, as the helper already does (`cashout_combo.py:221-222`). In live mode, require either an ask (spread check) or `source=="rfq_probe"` with `n_quotes ≥ 1`. |
| **M3** | Medium (math) | `cashout_trigger_rule.py:260-395` | All-or-nothing decision. Log-wealth maximisation usually wants a **partial** sale down to the Kelly holding (§3.3). | p=0.45, net $0.36/contract, W=$558, N=1,044.88: the rule sells everything; Kelly keeps ≈365 contracts, worth +0.017 nats (≈$16 certainty-equivalent) over selling everything. | v2: compute n* (formula in §3.3), sell N − n*, with a minimum lot size and a re-quote for the partial size. |
| **M4** | Medium (math) | `monitor.py:542`, `622`, `722`; `plugins/cos093b_trigger_rule.py:126-135` | The bankroll is a static CLI number for cash only. It is not refreshed after a cash-out within the same cycle or day, and it ignores other open tickets that share legs or games (Dec 25: one steal busted 3 tickets at once). | Selling ticket A raises W, but ticket B is then evaluated with the old W. The joint risk across correlated tickets is not counted. | Read the balance each cycle (the helper has a read-only `_fetch_balance_dollars`), fail closed if it is stale, and evaluate E ln(W + Σ_j N_j X_j) jointly across tickets that share games. |
| **M5** | Medium (math) | `cashout_trigger_rule.py:184-189`, `236-256`; `PREREG.md:27-31` | The volatility penalty has no basis in log-utility theory. A binary claim's value at settlement depends only on p, and path volatility affects only the timing (option) value, where higher volatility argues for waiting, not selling. No per-leg-type calibration evidence is cited (B2 used a uniform 0.92). The effective haircut reaches 21% (0.88 × 0.90). | REPORT §4 replay: p_eff = 0.38 × 0.941 × 0.90 ≈ 0.32, so CE falls from ≈$275 to ≈$224 on the $1,044.88 ticket. That moves the threshold by ~$50. | Replace it with a calibration-based shrinkage of p (reliability curve of live `hit_pct` versus outcomes, by leg type) and pre-register it. |
| **M6** | Medium (security) | `cashout_combo.py:301-309`; `compute.py:23-25` | The authenticated Kalshi client is loaded by **executing `/tmp/kq.py`**, and `/tmp` is world-writable. `compute.py` also puts `/tmp` first on `sys.path`. | Any local process that can write `/tmp/kq.py` runs code holding the trading credentials when the monitor or bridge starts (dry-run included). | Load the client from a repo path or a root-owned path with permission and owner checks (or a hash pin). Never from `/tmp`. |
| **M7** | Medium | `cashout_combo.py:472-483`, `519-531`, `563-572`; `monitor.py:332-334`, `766`; `cos093a_bridge.py:86` | Idempotency is purely local. Kalshi's RFQ API receives no client id. The key `sha256(ticket_id\|order_id\|contracts)` is reused across every `rejected` retry. The helper's state read-modify-write is unlocked. The single-instance lock is per `--workdir`, so two live monitors with different workdirs share only the helper's unlocked file. | Two live instances race on the same ticker and both pass the helper's `pending` check before either writes. | Take an `flock` on the helper state file around check + write. Make the monitor lock global (fixed path, not workdir-relative) in live mode. Document that the key is not single-use. |
| **M8** | Medium | `monitor.py:573-575` (age checked once per cycle); `cashout_combo.py:443-447` (≤10 s quote poll + ≤8 s fill poll per sale) | A cycle with several triggers can run well past 30 s, so later tickets act on a snapshot older than the one that was checked. | 4 triggers × ~18 s ≈ 72 s of extra staleness on top of up to 900 s. | Re-validate snapshot age (and the kill switch) per ticket just before `execute_cashout`. |
| **M9** | Medium (governance) | `PREREG.md:15-20` vs `cashout_trigger_rule.py:79-116`; `PREREG.md:51`; `PREREG.md:16` | Deviations from the preregistration: the fee formula changed from cent-ceil to a centicent floor (the change in dollars is tiny, but it is undocumented as a deviation); "hysteresis" was promised but not implemented; PREREG claims 14/14 fills verified, but tests cover only 3. | Reviewers assume a hysteresis exists that does not. | Record a deviations section in REPORT.md and add the fee test on all 14 fills (read from a derived CSV/JSON, not a DB). |
| **L1** | Low | `monitor.py:349`, `688-698`; `monitor.py:243-244` | After a partial fill: `pnl = partial net − full stake` (misstated), the ticket stays blocked forever, and the remaining contracts are never managed again. | 40% fill: P&L understated by 60% of the stake, and the remaining 60% is never re-evaluated. | Pro-rate stake in the receipt and ledger. Allow a separate, explicitly approved re-evaluation of the remainder under a new key. |
| **L2** | Low | `compute.py:742-745` (`contracts = payout`, already "what is still held") vs `monitor.py:178-181` (subtracts `sold_contracts` again) | `sold_contracts` is subtracted twice. Currently hidden because sold > 0 is skipped (`monitor.py:243-244`). | Breaks as soon as the sold > 0 skip is relaxed (e.g. for L1). | Use `contracts` as-is, or confirm the semantics with Live Tracker and add a test. |
| **L3** | Low | `monitor.py:79-80` (naive → PT) vs `cashout_combo.py:116`, `128` (naive → UTC) | Naive timestamps are interpreted inconsistently between components. | A naive UTC `quoted_at` would look 8 h in the future to the monitor, which currently passes because of M2. | Require tz-aware ISO everywhere and reject naive timestamps. |
| **L4** | Low | `monitor.py:188` | `ticket_id = ticker`. Two orders on the same combo ticker share one state record and one key. | The second row is blocked after the first sells, or the quote contracts don't match the per-row contracts. | Key on (ticker, order_id), and quote the full owned position. |
| **L5** | Low | `monitor.py:431-434`, `476`, `737-740` | `--ack` writes `notifications_acked.json` without the monitor lock, so it can race with the webhook ack. | A lost ack means a duplicate alert. | Take an `flock` on the ack file. |
| **L6** | Low | `cashout_combo.py:923`, `997`; `monitor.py:276-277` | RFQ probe floors contracts to 2 dp; the monitor requires an exact match. | Holdings of 1044.885 contracts give a quote for 1044.88, so the ticket is skipped forever. This fails closed. | Compare after the same 2-dp floor. |
| **L7** | Low | `cashout_trigger_rule.py:184-189` | Volatile-token matching is by substring (`"TD"`, `"HR"`, `"STL"`). This is partly mitigated by `_sanitize_leg_for_093b` (`plugins/...:57-66`). | A series name that happens to contain `TD` gets an unwarranted haircut. | Match on exact series codes. |
| **L8** | Low (math) | `cashout_trigger_rule.py:347-352` | `min_stake_multiple ≥ 1` is a sunk-cost gate, not a log-wealth criterion. It blocks selling even when the bid is ≥ fair value and net < stake. | Small cost only, because these cases are rare. | Keep it as a policy choice, but label it as such. |
| **L9** | Low (unverified) | `compute.py:1272` | `--date` defaults to the PT date when the process starts. If compute runs as a long-lived process, the date goes stale after midnight and the monitor skips every cycle (fails closed). | Games running past midnight PT get no monitoring. | Confirm compute is re-invoked each refresh (not verified, see §6). |

---

## 3. EV and optimal-stopping math review

Notation: W = wealth excluding this ticket (the rule uses `--bankroll`, liquid cash), N = contracts held (= max payout in $), p = probability that all remaining legs hit, b = executable YES bid, fee f(N,b) = 0.07·N·b·(1−b), and net cash-out C = ⌊N·b − f⌋ to the centicent. b̃ = C/N is the net price per contract.

### 3.1 Fee schedule: correct as implemented
`net = floor_centicent(N·b − 0.07·N·b·(1−b))` (`cashout_combo.py:96-109`, identical in `cashout_trigger_rule.py:103-116`). Hand-checked:
- MZNGRATHN: 1044.88×0.376 = 392.87488; fee_raw = 0.07×392.87488×0.624 = 17.160775; net = 375.71410 → **375.7141**; fee 17.16078 ✓
- E2I2NMAUR: 247.52×0.42 = 103.9584; fee_raw = 4.220711; net 99.73769 → **99.7376**; fee 4.2208 ✓
- PSPHSHSCH: 166.66×0.463 = 77.16358; fee_raw = 2.900579; net 74.26300 → **74.2630**; fee 2.90058 ✓

The fee is applied once. The plug-in passes the **gross** bid with `bid_is_net=False` and HOLDs if the adapter's net differs by more than $0.01 (`plugins/cos093b_trigger_rule.py:117-147`). ✓

As a share of price, the fee is 0.07·(1−b): **6.7% at b=0.04, 4.4% at b=0.376, 0.7% at b=0.90**. This matters for timing (§3.4).

### 3.2 The trigger is consistent with one-shot log utility, but only that
- Linear EV: ΔEV = C − p·N = N(b − p) − f, which is < 0 whenever b ≤ p (REPORT §1.1 says the same).
- Log: ΔE[ln W] = ln(W+C) − [p·ln(W+N) + (1−p)·ln W]. The certainty equivalent is CE(p) = (W+N)^p·W^(1−p) − W (`cashout_trigger_rule.py:145-166`, closed form ✓).
- R3 fires iff ln(W+C) − ln(W+CE(p_eff)) ≥ m with m = 0.015 (`:360-361`). That is equivalent to **C ≥ C\* = (W + CE(p_eff))·e^m − W**, together with the gates. The `c_net > ce_hold` clause is implied by the margin clause and is redundant.
- The margin is measured against total wealth: the dollar hurdle ≈ (W+CE)·1.5%, about $8-13 at W=$558.

Hand-computed thresholds using raw p, with no haircut, to show how the rule scales:

| W | N | p | fair pN | CE | C\* | C\*/fair | Reading |
|---:|---:|---:|---:|---:|---:|---:|---|
| 5,000 | 1,000 | 0.50 | 500 | 477.2 | 560.0 | 1.12 | Fires only if the bid is 12% **above** fair |
| 1,000 | 1,000 | 0.50 | 500 | 414.2 | 435.6 | 0.87 | Risk reduction dominates |
| 558 | 1,044.88 | 0.38 | 397.1 | 275.3 | 287.8 | 0.72 | Large ticket: sells well below fair |
| 558 | 250 | 0.30 | 75.0 | 65.5 | 75.0 | 1.00 | Typical ticket: fires only if net ≥ fair |

**Consequence:** at the operating bankroll, most tickets trigger only when the market prices them at or above the tracker's p. For those trades the decision is really "the market disagrees with the tracker", not risk reduction. That is exactly where tracker staleness (H2), independence bias (H4) and units bugs (H7) cause harm. The OOS evidence does not cover this case, because Track B1 builds bids as `p_live·(1−h)` ≤ fair (PREREG §4).

### 3.3 Partial sale (Kelly) instead of all-or-nothing
Hold n of N contracts and sell N−n at net b̃ per contract. Total liquidation wealth is T = W + N·b̃. Maximising p·ln(T + n(1−b̃)) + (1−p)·ln(T − n·b̃) gives the Kelly fraction

  f\* = (p − b̃)/(1 − b̃),  n\* = clamp(f\*·T / b̃, 0, N).

If p ≤ b̃, sell everything. Otherwise hold n\*. Example: W=$558, N=1,044.88, b̃=0.36, p=0.45 gives T=$934.2, f\*=0.1406, so n\*≈365 contracts kept. E ln: hold-all 6.7992, sell-all 6.8396, partial 6.8568. Partial beats selling everything by **+0.017 nats (≈$16 CE)**. R3 can only sell everything (M3). The fee is linear in contracts at a fixed price, so the formula holds with b̃.

### 3.4 Optimal stopping: the rule stops too early by construction
The true problem is V_t = max( ln(W + C_t), E_t[V_{t+1}] ), with V_T = ln(W + N·1{win}). Since V_{t+1} ≥ H_{t+1} = p_{t+1}·ln(W+N) + (1−p_{t+1})·ln W, and p is a martingale, the **continuation value K_t = E_t[V_{t+1}] ≥ H_t**. R3 substitutes H_t (hold to settlement) for K_t. It therefore sells whenever H_t + m < ln(W+C_t), even when ln(W+C_t) < K_t. The gap K_t − H_t is the option value. It is largest when:
- many legs remain and p is low. Waiting through leg resolutions moves b toward 0 or 1, where the proportional fee drag 0.07(1−b) is smaller (§3.1);
- RFQ quotes are noisy or sparse, so waiting allows selling into a better future quote;
- the bankroll is large relative to the ticket, so the margin m is small relative to the timing value.

The authors' own example (REPORT §1.3): sold for $35.60 at p≈4%, against $375.71 later. That is one path, but R4 beating R3 at W ≥ $50 in Track B1 (C2) is distribution-level evidence of the same effect.

**Recommended v2:** a one-step lookahead over the next leg resolution. K̂_t = Σ_s π_s·max( ln(W + Ĉ_s), H_s ), where s ∈ {next leg wins, loses}, π_s comes from the leg's live_p, and Ĉ_s = N·p_s·(1−h) − f. Fire only if ln(W+C_t) ≥ K̂_t + m. Alternatively, add a pre-registered minimum-progress gate (e.g. no sale while p < 0.15 unless C/W ≥ 0.5).

### 3.5 Correlation among remaining legs
For two legs, P(A∩B) = p_A·p_B + ρ·√(p_A(1−p_A)p_B(1−p_B)). `compute.py` uses the product only (`compute.py:12`, `1032-1040`). Example: p=0.6, ρ=0.3 gives product 0.36 but true 0.432 (+20%). CoS-093B then applies 0.985^(k) with a floor of 0.90 (`cashout_trigger_rule.py:246-248`). For positively correlated legs this **moves p further from the truth**. The sign of the correlation is never estimated. Recommendation: see H4. Across tickets, the correct objective is E ln(W + Σ_j N_j X_j) with dependent X_j, and per-ticket evaluation against a shared static W ignores concentration (M4).

### 3.6 Time remaining
Neither the monitor nor the rule uses time to settlement, game clock, or the number and timing of the remaining events. The only time-related input is the static count of "volatile" legs (M5). Time enters correctly only through continuation value (§3.4).

### 3.7 Summary of what the trigger compares
| Item | Correct? |
|---|---|
| Cash-out side uses **net after fees** | ✓ (`cashout_trigger_rule.py:294`) |
| Fee applied exactly once | ✓ (plug-in passes gross, `bid_is_net=False`) |
| Hold side = continuation value | ✗ uses hold-to-settlement CE (a lower bound), §3.4 |
| p for hold side | ✗ independence product (stale up to 15 min) × downward haircut (H2, H4, M5) |
| Execution price constrained to the decision | ✗ floor = CE, gates not re-applied (C1) |
| Position sizing | ✗ all-or-nothing (M3) |
| Wealth definition | ⚠ static cash; ignores other open tickets (M4) |

---

## 4. Stale-quote hazards, consolidated

| Hazard | Current guard | Gap | Ref |
|---|---|---|---|
| Quote age | `quoted_at` ≤ 120 s *if present* | Optional; future timestamps pass; market_book `quoted_at` = fetch time | M2, H3 |
| Snapshot age | ≤ 900 s, date == today PT | Far too loose for in-game use; no quote/snapshot alignment; checked once per cycle | H2, M8 |
| Spread | ≤ $0.05 *if ask present* | Skipped for every RFQ quote and one-sided book | M2 |
| Depth | ≥ held *if present* | Skipped when absent | M2 |
| Price moves between quote and execution | Helper `min_net_proceeds` = CE; maker quote ≤ 20 s old | Floor can be far below the triggering quote; gates not re-checked | C1 |
| `min_proceeds` floor logic | Invalid, ≥ payout, or > quote net → no sale (`monitor.py:633-651`) ✓ | No lower bound relative to the quote | C1 |
| Already-settled legs | Lost leg → skip; hit_prob=1 → skip; `unknown`/partial → skip ✓ | A favourable resolution not yet in the snapshot gives a stale-low p and a sell-cheap trade | H2 |

---

## 5. Test gaps

Existing coverage is good for guards, idempotency on the happy path, the live-refusal paths and fee parity (120 tests pass). Missing:

1. Removing `LIVE_ENABLED` between loop cycles stops sales (C3). **Currently it would fail.**
2. Helper returns `cancelled` with `accept_no_fill_confirmed`, `error` after `PUT accept`, or `refused` with `accept_failed:5xx`. All should lead to a **blocking** `unknown` state, a reconciliation alert, and no retry (H1).
3. Execution floor ≥ every R3 gate and within the slippage cap of the triggering quote; an RFQ quote at CE+ε must be refused (C1).
4. Corrupt or empty `state_live.json` and helper state: live must refuse to start (H6).
5. Missing `quoted_at`, a future `quoted_at`, and naive timestamps (M2, L3).
6. Snapshot 600 s old with a fresh quote and bid ≫ p·N: must HOLD (H2).
7. `hit_pct` that disagrees with `Π open_legs.live_p`, or a ×0.01 units regression: must HOLD (H7).
8. Bridge in dry-run produces a `dry_run_cashout` record, not `execute_rejected` (H5).
9. Two rows with the same ticker (L4); contracts with more than 2 decimal places (L6); partial-fill P&L (L1).
10. Helper given a maker quote for fewer contracts than requested, with net ≥ a low floor (partial at a bad price).
11. Fills arriving after `fill_poll_timeout_s`; positions GET lagging the fill.
12. Two live monitors with different `--workdir` (M7).
13. Fee parity on all 14 historical sold fills, not just 3 (M9).
14. Track B rerun in which bids can exceed p_live (correlation or staleness) and RFQ availability follows the observed 3/21 rate (C2, H4).
15. The compute tests import `kq` at module load (`compute.py:25`). Inject a stub `kq` so they run without credentials.

---

## 6. What I could not verify

- **Kalshi API behaviour:** real accept→fill latency distribution, whether a non-2xx accept can still execute, positions-endpoint freshness after a fill, and whether `GET /markets` exposes book update times. All findings that depend on these are framed as scenarios.
- **Whether a monitor process is running:** `monitor.lock` contains a PID. Per the brief I did not inspect processes. The last event was at 2026-12-26T01:00:20 PT.
- **Real quote data:** `quote_probe_log.jsonl` does not exist in the monitor directory, so the bridge has never quoted there. No RFQ-probe price data was available.
- **Numbers in REPORT.md** (Track A/B tables) were taken as reported. I did not re-run `backtest_cashout.py`, and I did not open `results.json` or the history snapshots.
- **compute.py:** only the hit_pct, open_legs, price and Kalshi-row paths were reviewed. Whether compute is re-invoked per refresh (L9) is unknown.
- **Arithmetic:** the numerical examples in §2-§3 are hand calculations (ad-hoc Python was not permitted in this session). Rounding is to about ±$0.5, and none of the conclusions depend on that precision.
- The 2 compute-related unit tests were deliberately not run (credential import).

---

## 7. Go / no-go checklist for enabling live cash-outs

All items must be ✅ before Bet Placer creates `LIVE_ENABLED`. Current status in brackets.

**Safety and controls**
- [ ] ❌ Kill switch and `DRY_RUN` re-checked every cycle and before every `execute_cashout` (C3)
- [ ] ❌ Post-accept uncertain outcomes are blocking `unknown` and alert for reconciliation; never retried (H1)
- [ ] ❌ State stores fail closed on corruption; append-only intent journal (H6)
- [ ] ❌ Global live lock independent of `--workdir`; helper state RMW under `flock` (M7)
- [ ] ❌ Dry-run never calls `execute_cashout` on any adapter (M1)
- [ ] ❌ Kalshi client not loaded from `/tmp` (M6)
- [x] ✅ Live refused unless flag + kill-switch + non-stub adapter + non-stub rule + `DRY_RUN=false` (V1, V2)
- [x] ✅ Pending-before-sell, unknown-on-exception, atomic receipts and ledger (V6, V7)

**Pricing and execution**
- [ ] ❌ Execution floor = max(quote_net·(1−s_max), smallest net passing all gates); or the rule re-evaluated on the actual RFQ quote before `/accept` (C1)
- [ ] ❌ Decision made on an executable (RFQ) price, not a possibly stale book bid (H3)
- [ ] ❌ Snapshot ≤ 90 s in-game, quote/snapshot aligned, re-checked per ticket (H2, M8)
- [ ] ❌ `quoted_at` required, future timestamps rejected, spread/depth or RFQ-quote-count required (M2)
- [ ] ❌ `hit_prob` cross-checked against `Π open_legs.live_p`; disagreement band and two-cycle confirmation (H7, H2)
- [ ] ❌ Bankroll read live each cycle and updated after each sale (M4)

**Model validation**
- [ ] ❌ Owner re-decision recorded on the PREREG §5.2 failure, or a v2 rule pre-registered and passing at W ∈ {$250, $558, $1000} (C2)
- [ ] ❌ Continuation value / minimum-progress gate (§3.4)
- [ ] ❌ Correlation handling signed or removed; volatility haircut calibrated or removed (H4, M5)
- [ ] ⚠ Partial (Kelly) sizing: recommended for v2 (M3), not blocking
- [x] ✅ Fee formula matches real fills (V10)

**Evidence**
- [ ] ❌ Dry-run soak with `--sell-adapter cos093a_bridge.py --bankroll <cash>` across ≥ 2 full slates with open tickets, producing `dry_run_cashout` records; each reviewed for floor-vs-quote gap, `bid/Π p`, snapshot age and what holding would have returned (H5)
- [ ] ❌ Test gaps 1-8 in §5 closed
- [ ] ❌ Owner decision on RFQ probes (`allow_rfq_probe`, a Kalshi write) recorded
- [ ] ❌ Runbook: how to reconcile `pending/unknown` tickets against Kalshi fills/positions, and who is alerted

**Recommendation:** keep the monitor dry-run only. Fix C1, C3, H1 and H5 first; they are small, local code changes. Then run a real soak and send C2/H4 back to Model Researcher for a pre-registered v2 before any live enablement.

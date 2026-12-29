# CoS-093C — Zero-AI-credit auto-cash-out monitor (Live Tracker)

Status (Dec 26 2026, 1:05 AM PT): built and verified in **dry-run only**. CoS-093B is wired at plugins/cos093b_trigger_rule.py and now receives open_legs exported by compute.py; the opt-in cos093a_bridge.py quotes through CoS-093A probe_cashout_quote. Live mode is locked. Bet Placer owns flipping LIVE_ENABLED / --live, and only after Dec 26's dry-run soak.
Live Tracker is read-only on bets; enabling live cash-outs belongs to Bet Placer / Main Grok Bot.

Blaine's directive (t2947u, 10:19 PM PT): "Yeah I mean if you can figure out an ideal time to cash out and then cash out for me that would be huge".
Split: **CoS-093A** Bet Placer = Kalshi combo sell/cash-out helper. **CoS-093B** Model Researcher = Kelly/log-wealth trigger. **CoS-093C** Live Tracker = this monitor.

## Files
- `interfaces.py` — dataclasses, protocols, safe stubs, plugin loaders.
- `monitor.py` — CLI + polling loop + guards + receipts/ledger + notification queue.
- `cos093a_bridge.py` — optional bridge to Bet Placer's `scripts/cashout_combo.py` (not auto-loaded).
- `plugins/cos093b_trigger_rule.py` — CoS-093B trigger plug-in (auto-discovered).
- `test_monitor.py` — unit tests (tmp_path only).
- Runtime (gitignored): `dry_run_events.jsonl`, `state.json`, `state_live.json`, `live_events.jsonl`, `pending_notifications.jsonl`, `notifications_acked.json`, `monitor.lock`.
- `LIVE_ENABLED` — kill-switch file. **Absent by design.** Live mode refuses to start without it.

## Polling loop
```
loop every --interval (default 30 s), single instance (fcntl.flock monitor.lock):
  read research/live_tracker/latest.json (read-only)
  snapshot guard: readable, generated_at <= 15 min old, date == today (PT)   -> else skip whole cycle
  for each Kalshi row:
    ticket guard: not closed/lost/won/sold/busted/finalized, no lost leg, sold_contracts == 0,
                  no unpriced legs (unknown / unknown_legs / partial), 0 < hit_prob < 1,
                  contracts > 0, payout > 0, stake present
    idempotency guard: state says pending/sold/partial/unknown -> skip
    quote = sell_adapter.get_cashout_quote(ticker, contracts_held)       (CoS-093A, read-only)
    quote guard: 0 < net < payout, fee >= 0, net <= gross, 0 < bid < 1, quote contracts == held,
                 spread (ask-bid) <= 0.05 when ask given, depth >= held when given,
                 quote age <= 120 s when quoted_at given, ticker matches
    decision = trigger_rule.evaluate(ticket, quote, bankroll)           (CoS-093B)
    if decision.cash_out is True:
        state = pending (written BEFORE any sell)
        dry-run: simulate (never call execute_cashout on a non-stub adapter); log to dry_run_events.jsonl
                min_proceeds = decision.min_proceeds_usd if the rule supplies one (CoS-093B: ce_hold_usd), else quote.net;
                   invalid floor, floor >= payout, or floor > quote.net -> no sale
        live:    x = sell_adapter.execute_cashout(ticker, contracts, min_proceeds, client_order_id)
                 filled  -> atomic receipt + locked ledger append + state sold + queue alert
                 partial -> receipt/ledger for filled part + state partial (blocked)
                 rejected/0 filled -> state rejected (re-evaluate next cycle)
                 exception/unknown -> state unknown (blocked until reconciled; never blind retry)
  deliver/retry pending notifications (live mode + webhook configured only)
```
`client_order_id` is deterministic per ticket (`cos093c-<sha256[:24]>`), so CoS-093A can dedupe retries.

`hit_pct` in latest.json is a percentage (`compute.pct` = 100*x); the monitor divides by 100.

## Fail-closed live guard
`--live` is refused (exit 2) unless ALL are true:
1. explicit `--live` flag,
2. `research/live_tracker/cashout_monitor/LIVE_ENABLED` exists,
3. a non-stub CoS-093A sell adapter is loaded,
4. a non-stub CoS-093B trigger rule is loaded,
5. env `DRY_RUN` is explicitly `false` / `0` / `no`.
Default with no mode flag is dry-run. Dry-run never writes `data/real_bets/` or `data/real_kalshi_combos.jsonl` and never POSTs the webhook.

## Plug-in contract: CoS-093A (Bet Placer)
Drop a module at `plugins/cos093a_sell_adapter.py` (or pass `--sell-adapter PATH[:factory]` / env `CASHOUT_SELL_ADAPTER`).
It must expose `build_sell_adapter()` (or a class `SellAdapter` / `KalshiSellAdapter`) returning an object with:
```python
def get_cashout_quote(self, ticker: str, contracts: float) -> CashoutQuote | None
def execute_cashout(self, ticker: str, contracts: float, min_proceeds_usd: float,
                    client_order_id: str) -> CashoutExecution
```
- `CashoutQuote(ticker, contracts, bid_price, gross_proceeds_usd, fee_usd, net_proceeds_usd, quoted_at=ISO, ask_price=None, depth_contracts=None, source="", quote_id=None, raw={})`. Prices are $/contract; `net = gross - fees`. Return `None` when no executable bid exists.
- `CashoutExecution(ticker, client_order_id, status, contracts_requested, contracts_filled, avg_price, gross_proceeds_usd, fee_usd, net_proceeds_usd, order_id=None, executed_at=None, dry_run=False, error=None, raw={})`; `status` in `filled | partial | rejected | error`.
- `execute_cashout` must never accept less than `min_proceeds_usd` net, must be idempotent on `client_order_id`, and must set `dry_run=False` only for a real fill.
- Set `is_stub = True` on any non-executing implementation; the live guard treats stubs as missing.

### What CoS-093A actually delivered (Dec 25, 10:25 PM PT)
- `research/execution/cos093a_cashout_api_spec.md` + `scripts/cashout_combo.py` (+ `tests/test_cashout_combo.py`). Cash-outs go through the RFQ flow: POST sell RFQ -> poll quotes -> PUT accept `{"accepted_side": "yes"}` -> poll fills; always DELETE the RFQ afterwards.
- Public API is `cashout_combo(market_ticker, *, contracts=None, min_yes_bid=None, min_net_proceeds=None, idempotency_key=None, dry_run=True, live=False, ...) -> CashoutResult` plus fee helpers. It does **not** implement `get_cashout_quote` / `execute_cashout`, and it has **no read-only quote**: `dry_run=True` only checks the owned position and returns no price; a price only appears after a sell RFQ is created (a Kalshi write).
- `cos093a_bridge.py` adapts it: `execute_cashout` -> `cashout_combo(..., idempotency_key=client_order_id, min_net_proceeds=...)`, mapping decisions `executed|partial_fill|refused|cancelled|duplicate_blocked|dry_run_*|error` to `filled|partial|rejected|dry_run|error`. The bridge calls the helper live only if built with `allow_live=True`. `get_cashout_quote` needs a separate `quote_provider`; without one it returns None and reports `is_stub=True`, so live stays refused.
- **Quote source delivered (Bet Placer `67a268f21`):** `probe_cashout_quote(ticker, contracts, *, allow_rfq_probe=False, client=None, ...) -> dict` (always a dict). Default is a read-only `GET /markets/{ticker}` (`source="market_book"`). `allow_rfq_probe=True` runs a quote-only RFQ (POST, poll, always DELETE in `finally`, never `/accept`; `source="rfq_probe"`), rate-limited to one per ticker per 15 s.
- **Bridge wiring (Dec 25, 10:58 PM PT):** `cos093a_bridge.py` takes `allow_rfq_probe: bool = False` next to `allow_live: bool = False`. `get_cashout_quote(ticker, contracts)` calls `probe_cashout_quote(ticker, contracts, allow_rfq_probe=self.allow_rfq_probe)`. `available=False`, a non-dict, or an exception maps to `None`, and the monitor skips the ticket. `available=True` maps to `CashoutQuote`. `ask_price` None or <= 0 becomes None, so an RFQ quote with `spread=None` skips the spread guard instead of failing it. `monitor.py` needed no change: it only checks the spread when `ask_price` is not None.
- Every probe result is appended to `quote_probe_log.jsonl` (gitignored) with availability, source, rfq_available, n_quotes, reason, writes, quoted_at, ticker, prices, proceeds, depth and the mapped outcome, for Model Researcher v2 calibration.
- The bridge stays opt-in (`--sell-adapter .../cos093a_bridge.py`). It reports `is_stub=True` while `allow_live=False`, so `--live` is still refused. Caveat: in dry-run the monitor calls `execute_cashout` on stub adapters, and the bridge forwards that to `cashout_combo(dry_run=True)`, which sends no writes but does a read-only positions GET.
- Caveat: the default `market_book` quote is the combo order-book bid. Combo books are often thin, and CoS-093A found 18/21 Dec 25 cash-out RFQs got no maker quotes, so book bids may not be executable at RFQ prices. If the probe reports `depth_contracts` below the contracts held, or fewer `contracts` than held, the monitor skips the ticket (fail-closed).
- Note: the helper loads its Kalshi client from `/tmp/kq.py` by default.

- Mechanics to verify against the Dec 25 fills: MZNGRATHN (1044.88 ct @ YES $0.376, fee $17.16, net $375.71), E2I2NMAUR (247.52 ct @ $0.42, fee $4.22, net $99.74), PSPHSHSCH (166.66 ct @ $0.463, fee $2.90, net $74.26). Fills show the close as `sell no` on the YES position.

## Plug-in contract: CoS-093B (Model Researcher)
Drop a module at `plugins/cos093b_trigger_rule.py` (or `--trigger-rule PATH[:factory]` / env `CASHOUT_TRIGGER_RULE`).
It must expose `build_trigger_rule()` (or class `TriggerRule` / `CashoutTriggerRule`) returning:
```python
def evaluate(self, ticket: TicketSnapshot, quote: CashoutQuote, bankroll_usd: float | None) -> TriggerDecision
```
- `TicketSnapshot` fields: ticket_id, name, ticker, order_id, status, bucket, stake_usd, payout_usd, contracts (held), contracts_total, sold_contracts, hit_prob (0..1, the tracker's live chance), n_legs, legs_won, legs_lost, legs_open, unpriced_legs, snapshot_generated_at, raw (full latest.json row).
- `TriggerDecision(cash_out: bool, reason: str, rule_name: str = "", metrics: dict = {})`. Only `cash_out is True` triggers; any exception or other return type holds.
- `TriggerDecision` also has optional `min_proceeds_usd` (default None).
- **Wired (Dec 25, 10:50 PM PT):** `plugins/cos093b_trigger_rule.py` wraps Model Researcher's `research/model_researcher/cos093b_optimal_cashout_2026-12-25/cashout_trigger_rule.py` (`6ded7ea47`, frozen `R3_CONSERVATIVE_KELLY_VOL_PENALTY`, config `cashout_trigger_config.json`). `is_stub = False`; auto-discovered by default.
  - Calls `evaluate_cashout(bankroll_usd, stake_usd, max_payout_usd, live_bid_usd, remaining_legs, config=load_config(), p_rem_override=ticket.hit_prob, bid_is_net=False)`.
  - `live_bid_usd` is the GROSS bid (`quote.gross_proceeds_usd`, else `bid_price * contracts`), with `bid_is_net=False`, so CoS-093B applies the CoS-093A fee formula exactly once. If the adapter's `net_proceeds_usd` differs from CoS-093B's computed net by more than $0.01, the plug-in HOLDs.
  - `max_payout_usd` = contracts held. `p_rem_override` = `hit_pct / 100` (REPORT.md section 5).
  - remaining_legs: TicketSnapshot.open_legs, parsed from the open_legs list that compute.py now writes on every Kalshi row in latest.json (Dec 26 2026). Fallback for older snapshots: raw remaining_legs / open_legs / legs; otherwise []. With open_legs present, CoS-093B's volatility and same-game correlation penalties are active. open_legs is never written into page_slot (Canvas 65,536-byte limit).
  - Bankroll comes from `--bankroll`. Missing or non-positive bankroll, stake, contracts, quote gross/bid, or hit_prob outside (0, 1) -> HOLD. Any exception -> HOLD.
  - Only `action == "CASH_OUT"` triggers, and then `min_proceeds_usd = ce_hold_usd` (unrounded) is passed to `execute_cashout`, per the handoff requirement.
- The rule should compare holding (hit_prob x payout, log-wealth / Kelly with bankroll) against locking `quote.net_proceeds_usd`.

## Receipt + ledger schema (live mode only)
Receipt: `data/real_bets/<TICKET>_cashout_<YYYYmmdd_HHMMSS>.json`, written temp + fsync + `os.replace`:
`event=cashout, mode, dry_run, ticket_id, name, ticker, entry_order_id, client_order_id, close_order_id, ts_pt, executed_at, contracts_requested, contracts_filled, yes_price, gross_proceeds_usd, fees, net_proceeds_usd, stake, payout_if_won, pnl, hit_prob_at_cashout, legs{n,won,lost,open}, quote, trigger{reason,rule,metrics}, execution_status, snapshot_generated_at, source`.

Ledger: one line appended to `data/real_kalshi_combos.jsonl` under flock + fsync, matching the existing `close`/`sold` rows (e.g. `rg_dec25night_MZNGRATHN_cashout`):
`event=close, result=sold, side=yes, ref_id=cos093c_<suffix>_cashout, tag, ticker, revenue=net, payout=net, pnl, stake, contracts=filled, max_payout, yes_price, fees, closed_pt, close_order_id, client_order_id, legs_hit_at_close, legs_open_at_close, legs_missed_at_close, mode, source`.

Dry-run writes the same receipt + ledger objects inside `dry_run_events.jsonl` (`event=dry_run_cashout`) only.

## Notification hook
Decision (Main Grok Bot, via Chief of Staff, Dec 26 2026): alerts stay in pending_notifications.jsonl; no external webhook is needed.
Every cash-out (real, or simulated in dry-run) appends an alert to pending_notifications.jsonl:
{id, to_agent_id: 041a0dab-dbbb-4af6-927e-23848804a48a, to: "Main Grok Bot", for: "Blaine", kind: cashout_locked_in, mode, created_at, text, ticket, ticker, net_proceeds_usd, pnl_usd, stake_usd}.
Dry-run alert text starts with "DRY RUN (no sale)". Main Grok Bot (or its routine) reads python3 monitor.py --list-pending and acks with python3 monitor.py --ack <id>, so no alert is lost. The optional webhook POST remains disabled unless CASHOUT_NOTIFY_WEBHOOK_URL is set in live mode; it is not required.

## open_legs export (compute.py)
Each Kalshi row in latest.json carries open_legs: one dict per leg still open (state open, live or not started):
{"ticker", "series", "game", "side", "state": "open", "live_p", "title"}.
series and ticker feed CoS-093B's volatility check (tokens STL, BLK, TD, 3PT, HR, ...); game (the ticker's date+matchup segment, e.g. 26DEC25DENGSW) feeds the same-game correlation count. Closed tickets carry open_legs: [].

## Rollout checklist
1. [done] Build monitor + stubs; unit tests pass; dry-run on real latest.json clean, no data/ writes.
2. [done] CoS-093A delivered `probe_cashout_quote` (`67a268f21`), wired into the opt-in bridge (read-only by default). Whether to opt into RFQ probes (a Kalshi write) is still an owner decision.
3. [done] CoS-093B delivered (`6ded7ea47`) and wired at `plugins/cos093b_trigger_rule.py`.
4. [ ] Dec 26 dry-run soak across a full slate with open tickets (`--dry-run --loop --interval 30`), review `dry_run_events.jsonl` decisions.
5. [done] Notifications: alerts stay in pending_notifications.jsonl; Main Grok Bot polls --list-pending and acks (no webhook needed).
6. [ ] Live enablement: **Bet Placer owns** flipping `LIVE_ENABLED` / `--live`, only after Dec 26's dry-run soak. Remove `LIVE_ENABLED` to stop.
```
nohup python3 research/live_tracker/cashout_monitor/monitor.py --dry-run --loop --interval 30 >> research/live_tracker/cashout_monitor/monitor.out 2>&1 &
```

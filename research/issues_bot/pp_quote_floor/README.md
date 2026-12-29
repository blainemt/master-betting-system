# pp3.py / pp4.py minimum-quote floor gap (Issues Bot, Dec 9 2026 ~12:15 AM PT)

Source findings: research/blindspots/2026-12-08_pp3-no-quote-floor-6pm-wave.md (Blindspots pass 84)
and research/blindspots/2026-12-08_pp4-no-quote-floor-fx2-41pct.md (pass 86). Order: BLAINE_STANDING_ORDERS.md
line 286 (Dec 2 6:30 PM PT coaching): placement scripts must enforce in code a minimum accepted quote
(MINQ / >=60% of posted) that no env override can bypass.

**Status: `pp_quote_floor.patch` prepared, NOT applied, declined by Bet Placer (see UPDATE below).** pp3.py, pp4.py and preplacement_check.py are git-tracked and
pp3/pp4 are Bet Placer's real-money placers (ACTIVE_PLACER.txt: OWNER=betplacer-dec08). Bet Placer decides
whether and when to apply it. No orders were placed, cancelled or modified.

## Root cause (file:line, current HEAD)
- `research/live_snipe/dec08_hp/pp3.py:12`: `MINALLIN=float(os.environ.get('MINALLIN','1'))`, an *absolute*
  multiple floor that defaults to 1x and is set per run by env.
- `research/live_snipe/dec08_hp/pp3.py:122`: candidate quotes are filtered only by
  `1.0<=c['allin']<=1.10 and c['mult']>=MINALLIN`. There is no test of the quote against the posted multiple.
- `research/live_snipe/dec08_hp/pp3.py:134`: the accept PUT has no guard before it.
- `research/live_snipe/dec08_hp/pp4.py:12`, `:139`, `:151`: the same. pp4 only adds env `ALLIN_LO/ALLIN_HI`
  for the stake window.
- Neither script imports `guards` (whose `quote_policy` itself defaults to 0.40, see Blindspots
  2026-12-02_place2-minpct-guard-bypassable.md) or `quote_accept.py` (0.80 floor, also bypassable by env).
- Basis trap: the per-quote `pct` computed at pp3:113 / pp4:130 is `(1/y)/posted`, i.e. *pre-fee*. The receipts'
  `pct_of_posted` and Results & Grading's flags use the *all-in* multiple `contracts/(cost+fee)`. For FW3 the
  pre-fee ratio was 0.612 (passes 0.60) while the all-in ratio was 0.5723 (fails). The floor must use all-in.
- What happened: the runs set MINALLIN to 25/25/20 (FW1-3), 250 (FX1) and 5 (FX2). Relative to posted 90.01,
  109.17, 102.16, 768.23 and 30.64x that is 28-57% of posted, so every one of those quotes was accepted.

## Evidence (receipts placed_<TAG>.json, rfq_quotes.jsonl, data/real_kalshi_combos.jsonl lines 783-785, 792-794)
| tag | placer (LEDGER) | posted x | filled all-in x | all-in % posted | MINALLIN set | stake |
|---|---|---|---|---|---|---|
| FW1 | pp3 | 90.01 | 25.32 | 28.1% | 25 | $1.05 |
| FW2 | pp3 | 109.17 | 39.00 | 35.7% | 25 | $1.05 |
| FW3 | pp3 | 102.16 | 58.47 | 57.2% | 20 | $1.04 |
| FX1 | pp3 | 768.23 | 333.84 | 43.5% | 250 | $2.30 |
| FX2 | pp4 | 30.64 | 12.69 | 41.4% | 5 | $2.45 |
| FX3 | pp4 | 13.07 | 10.45 | 80.0% | 4 | $2.35 |
All six settled as losses (results_grading_evening_20261208 rows).

## The fix: `pp_quote_floor.patch` (3 files, additive)
1. `research/live_snipe/preplacement_check.py` (shared, already imported by pp3/pp4 for the fee): adds
   `QUOTE_FLOOR_PCT = 0.60`, `quote_floor_pct()`, `quote_meets_floor()`, `assert_quote_ok()` and
   `QuoteFloorRefusal`. All-in basis. It reads no env var and takes no floor argument, so nothing can lower it.
2. pp3.py / pp4.py: the candidate filter gets `and quote_meets_floor(posted,c['mult'])` (c['mult'] is the
   all-in multiple n/allin), and a pre-accept recheck `assert_quote_ok(posted,chosen['mult'])` runs right
   before the accept PUT. On refusal it deletes the RFQ, logs `quote floor: ...` to rfq_quotes.jsonl and exits 13.
   No stake resize: a quote's pct of posted doesn't depend on stake except through the fee, so a thin quote
   is refused, not resized.

## Test: `python3 research/issues_bot/pp_quote_floor/test_quote_floor.py`
It copies the 3 files to a temp dir, applies the patch there, imports the patched shared module, and replays the
saved quote logs and receipts. It also evaluates the old vs patched candidate-filter expressions with the stake
window and MINALLIN neutralised, and checks that env QUOTE_FLOOR_PCT=0 / MINPCT=0 cannot lower the floor.
Result (Dec 9 12:15 AM PT):
```
tag   posted  allin_x    pct floor  MINALLIN_used any_quote_passes  pp3 old->new  pp4 old->new
FW1    90.01    25.32 0.2813 REJECT          25.0            False  3->0          3->0
FW2   109.17    39.00 0.3572 REJECT          25.0            False  4->0          4->0
FW3   102.16    58.47 0.5723 REJECT          20.0            False  4->0          4->0
FX1   768.23   333.84 0.4346 REJECT         250.0            False  3->0          3->0
FX2    30.64    12.69 0.4142 REJECT           5.0            False  4->0          4->0
FX3    13.07    10.45 0.7995 ACCEPT           4.0             True  3->1          3->1
PASS
```
The floor would have refused FW1, FW2, FW3, FX1 and FX2 (none of their RFQ quotes reached 60% all-in) and kept FX3.

## Apply (Bet Placer only)
`cd /workspace/master-betting && git apply --check research/issues_bot/pp_quote_floor/pp_quote_floor.patch && git apply research/issues_bot/pp_quote_floor/pp_quote_floor.patch`
Not wired: place2.py (uses guards with a 0.40 default) and any future placer clone; the Blindspots lint
(grep every placer for assert_quote_ok) is still open.

## UPDATE Dec 9 2026 ~12:40 AM PT: hard-floor patch declined; log-only patch prepared
Bet Placer declined `pp_quote_floor.patch` (425e97d6c). The reason given is Blaine's Dec 3 instruction: take the
best real fill and never skip a placement because of the posted fraction. Bet Placer will apply a separate
LOG-ONLY patch instead: **`pp_pct_logging.patch`** (touches only pp3.py and pp4.py, not preplacement_check.py).

What `pp_pct_logging.patch` changes (logging only):
1. `qlist()` (pp3.py:113, pp4.py:130): each quote dict gets `pct_allin=(n/allin)/posted`, the all-in multiple
   (fee included) over posted. The old pre-fee `pct=(1/y)/posted` is kept unchanged.
2. `logq()` (pp3.py:117, pp4.py:134): each entry in `all_quotes` in rfq_quotes.jsonl gets a new field
   `pct_of_posted_allin` (4 dp) next to the existing pre-fee `pct_of_posted`.
3. Right before the accept PUT (pp3.py:134, pp4.py:151): a try/except block appends one row to rfq_quotes.jsonl
   with `event='pre_accept'`, `log_only=True`, the chosen quote's all-in multiple, posted multiple,
   `pct_of_posted_allin` and `pct_of_posted_prefee`. Any logging error is printed and swallowed.
It adds no refusal, exit, RFQ delete, resize or change to quote selection. The candidate filter and `chosen=`
lines are byte-identical to HEAD.

Replay test: `python3 research/issues_bot/pp_quote_floor/test_pct_logging.py`
- A. The selection statements are identical in the original and patched source, and the same quote is chosen in
  12/12 saved Dec 8 FW/FX quote rounds for both pp3 and pp4. The counts of sys.exit, DELETE, accept and return
  statements are unchanged.
- B. The patched pre-accept block, run on the saved accepted quote, logs an all-in pct equal to the receipt's
  `pct_of_posted` for FW1 0.2813, FW2 0.3572, FW3 0.5723, FX1 0.4346, FX2 0.4143 and FX3 0.799. The old logged
  `pct_of_posted` was pre-fee: 0.300, 0.382, 0.612, 0.465, 0.441 and 0.850.

Apply (Bet Placer only): `git apply --check research/issues_bot/pp_quote_floor/pp_pct_logging.patch && git apply research/issues_bot/pp_quote_floor/pp_pct_logging.patch`

## UPDATE Dec 9 2026 ~1:15 AM PT: receipt-fields log-only patch + sidecar backfill
Kalshi Market Scout's execution audit (85d48d931) listed missing receipt fields: chosen_quote (id, created/received time),
fills[], order (status, filled vs requested), per-leg ESPN game id + tip, posted_mult on pre-Dec-1 rows, and a
requote_rule_active flag. Meanwhile Bet Placer committed `research/live_snipe/dec08_hp/exec_log_fields.py` and hooks in
pp3/pp4 (86fb16268). That module already logs chosen_quote, fills (by order_id), order, quote_age_s and per-leg
espn_game_id/tip_time, but it sets `requote_rule_active = True` unconditionally and has no received_ts, source_game_id
or tip_time_utc.

**`pp_receipt_fields.patch`** (against current HEAD, touches only `exec_log_fields.py`; pp3.py/pp4.py untouched; NOT applied):
- chosen_quote: adds `received_ts` (UTC time of the first quote poll in this run that saw the quote) and `allin_mult`.
- fills[]: adds `requote_rule_active` per fill.
- order: adds `pct_filled` = fill_count_fp / initial_count_fp (on a copy of the order dict).
- legs: adds `source_game_id` (the placer's own game id, e.g. USCUSD / LIVE_*) and `tip_time_utc`.
- ticket `requote_rule_active` = (ticket fill time >= cutover 2026-12-09T01:10:00-08:00) AND requote path ran.
  Cutover source: TEAM_CHARTER 10.x "Grok Bot decisions on pass 2 (Dec 9 ~1:10 AM PT)": "Quote floor: no hard floor, per
  Blaine's Dec 3 instruction. Bet Placer requotes toward a fill/fair ratio of 0.85 or better and logs it." (same constant as
  execution_audit RULE_TS). pp3/pp4 open one RFQ and poll it, so `REQUOTE_PATH_RAN = False` and the flag is False for them.
- Log-only: setdefault for new keys; no exit/DELETE/accept added; quote selection untouched.

Test: `python3 research/issues_bot/pp_quote_floor/test_receipt_fields.py` -> PASS. On FW1-3/FX1-3 (saved receipts + read-only
Kalshi GET cache of quote/order/fills): chosen_quote id/created_ts/received_ts/allin_mult populated 6/6, order 6/6 with
pct_filled 1.0, fills 6/6 with flag False, legs espn_game_id / tip_time_utc / source_game_id 270/270. HEAD module had
requote_rule_active=True for these Dec 8 fills; patched = False. Truth table: pre-cutover+ran F, post+ran T, post+no path F.

**Sidecar backfill:** `data/real_kalshi_combos_backfill.jsonl`, regenerated by
`python3 research/issues_bot/pp_quote_floor/backfill_receipt_fields.py` (add `--fetch-kalshi` to refresh the read-only GET
cache). The ledger `data/real_kalshi_combos.jsonl` is not edited. 237 sidecar rows = 231 pre-Dec-1 placement rows missing
posted_mult (227 of them have no inline legs: the "227") + FW1-3/FX1-3.
- posted_mult: filled 46/231 (227-set 42/227); null 185 (227-set 185): 167 have no legs recorded at all, 18 have legs files
  without side-specific asks. Sources: row.prod_ask (1/prod_ask) 39, legs-file asks 7.
- FW/FX chosen_quote / order / fills: 6/6 each (received_ts null: not recorded on Dec 8).
- espn_game_id + tip_time_utc: FW/FX legs 270/270; pre-Dec-1 legs 1166/1676 (rows with any legs 64, all legs resolved 41).
- requote_rule_active: False on all 237 rows.

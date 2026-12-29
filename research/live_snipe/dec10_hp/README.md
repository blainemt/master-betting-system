# dec10_hp (Dec 10 2026) — copy of dec09_hp, prepared 9:40-10:00 AM PT by Bet Placer (executor). NOTHING PLACED.

Copied from `dec09_hp/` (not dec08_hp): code files only. NOT copied (so nothing can double-place or reuse stale state):
`placed_*.json`, `rfq_quotes.jsonl`, `transfers.jsonl`, `*.log`, `*.lock`, Dec 9 `cbbpool.json` / `fw_pool*.json`.
Carried over unchanged: `no_contracts_fp` quote guard (pp3/pp4), slate-date logic (`slate_of.py`, `SLATE_DATE` / `--date`), `ASK_CEIL` 0.95,
CBB totals YES exclusion, BUG-017 ascending-band assembly (>=0.825 band first, then lowest ask), `gate09.py`, MINPOSTED default (`0.5*TGT` in pp3/pp4, `MINPOSTED_FRAC` 0.8 in build5), anchor sd 11.17 (untouched).

## Changes vs dec09_hp
1. **CBB one-game-line-per-ticket cap is ON by default.** pp4.py already had it (`CBB_ONE_LINE` default `'1'`; the Dec 9 docstring said it was lifted via env). **pp3.py had no cap at all; added with the same default `'1'`.**
   Do NOT set `CBB_ONE_LINE=0`. The cap counts CBB spread + total legs (not moneylines): max 1 per ticket.
2. **CBB alt-spread NO rule** (`guards.pool_filter_reason`, applied by pp3, pp4, build5 `pool_filter`, plus explicit calls in `fwpool.py` and `gate09.py`):
   a CBB `KXNCAAMBSPREAD` leg on the NO side is dropped ("cbb alt-spread NO: no non-raw edge source") unless it carries a certified non-raw edge strictly above ask + taker fee:
   (a) `dk_devig_p` (DraftKings no-vig probability of the same side/line) set by the pool builder, or
   (b) the frozen CALIBRATION_PREREG_V3 `q = ask + w*(p_cal - ask)` with `w` read from `research/model_continuous/nightly_2026-12-10/frozen_refits_v3.json` (`ncaab|spread`, w = 0.01).
   No builder sets `dk_devig_p`, and w = 0.01 means q - ask = 0.01*(p_cal - ask) < fee, so **every CBB alt-spread NO leg is dropped today** (CBB spread YES, moneylines, totals NO unaffected).
   Kill switch (log it if used): `CBB_SPREAD_NO_EDGE_REQUIRE=0`. Tests: `tests/test_dec10_hp_rules.py`.
3. **Receipt `source` / `placer`** = `script_name(__file__)` = `research/live_snipe/dec10_hp/pp4.py` (the real path). The BUG-024 fix is inherited from dec09_hp's `leg_log_fields.script_name` (DEC09A's receipt predated that fix and said dec08_hp). Verified by test.
4. `pp4.py`: receipt-slate default for the `share()` filter is `SLATE` (was hard-coded '2026-12-08'). `cbbpool.py`: sys.path now this folder; no longer crashes on `p_cal=None` in its final print (the JSON was already written before the crash).
5. `fwpool.py`: optional `FW_EXCLUDE_LG=nba` (default none) drops a whole league, e.g. NBA until the 2:45 PM PT injury run.
6. No separate cap on 40+ NO legs. No MINPOSTED change. Any gate lowered at run time must be logged by the runner.

## Run order (read-only until pp3/pp4 without DRY)
```
cd research/live_snipe/dec10_hp && export SLATE_DATE=2026-12-10
python3 cbbpool.py                      # writes cbbpool.json (CBB model p, DK book lines) - GETs only
FW_EXCLUDE_LG=nba python3 fwpool.py     # writes fw_pool.json  (~3 min, GETs only); drop FW_EXCLUDE_LG after the 2:45 PM PT NBA injury run
python3 ../../../scripts/leg_provenance_check.py --date 2026-12-10 --wave kalshi_wN --venue kalshi --candidates fw_pool.json
DRY=1 MAXLEGS=20 python3 pp4.py TAG TARGET POSTED   # prints selection only, no RFQ
```
Pre-Flight staged mode does NOT cover CBB legs; CBB legs have no official injury feed (ESPN NCAAB feed is thin), so recheck CBB legs manually before accepting.
NHL points NO stays dropped in fwpool/build5 ("no TOI") and the standing 1-leg NHL-points-NO-per-ticket cap still applies.

## Dry run (9:42-9:55 AM PT): see `DRY_RUN_2026-12-10.md`

## Dec 10 3:50 PM PT: fun_250x/500x/1000x candidates (BUILD ONLY, nothing quoted/placed)
fun_build.py (public GET price refresh, no auth/RFQ) -> fun_candidates.json; fun_assemble.py {compact|high} -> fun_*_all.json; fun_{250x,500x,1000x}.{json,md} primary (compact); *_alt_highask = highest-ask-first variant.

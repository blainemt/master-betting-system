# Pre-Flight Audit — 2026-12-26

Updated: Dec 26, 2026 ~10:25 PM PT (Results & Grading evening check, read-only Kalshi API snapshot 10:13 PM PT + `leg_grades` rows through index 2172; deduped by latest `ref_id` per ticker).

## Sources checked
- `research/preflight/REJECT_LOG.jsonl`: **0** entries dated `2026-12-26` or referencing `26DEC26` (latest line is `2026-12-23`, 625 lines total).
- `research/preflight/2026-12-26_*.md`: **6** files found (`cos089_morning`, `wave2_80_85_90`, `wave2b_cos101`, `wave3_500_1000`, `wave4_afternoon_100_1000`, `wave5_grid_50_100`).
- Settled tickets graded on the Dec 26 slate: **38** `slate_date=2026-12-26` settlement rows (stake **$203.6477**, P&L **-$203.6477**), plus **2** `BOWL20` tickets placed Dec 25 / settled Dec 26 (`BOWL20_ML` `4Y2WL4CGT`, `BOWL20_SPREAD80` `XKABV3R2D`, stake **$1.8537**, P&L **-$1.8537** — total **40** settled LOST tickets, stake **$205.5014**, P&L **-$205.5014**), plus **2** cashed-out winning tickets (both passed PF):
  - `D26_80_250X` (`NTDGYIK6W`, stake **$4.9289**, net realized **+$3.2825**; formally settled NO at 7:02:52 PM PT).
  - `D26_COS089_10` (`FI7VAYTV7`, stake **$4.9965**, net realized **+$5.4505** at 8:58:52 PM PT; **formally settled YES 10/10 at 10:10:26 PM PT** — Brook Lopez 2 REB in 22 MIN, Keaton Wagler 4 REB / 5 PF in 17 MIN; holding to settlement would have paid $11.25 / +$6.2535 net, so early cash-out left **$0.8030** on the table).
- **0** leg slots remain unfinalized across all **38/38** `slate_date=2026-12-26` settled LOST tickets (`graded_complete: true` on every ticket).

## Counts (`slate_date=2026-12-26`, 38 settled LOST tickets — 100% finalized)
- **Tickets that passed Pre-Flight:** **18** (`D26_COS089_15/20/25`, `D26_80_50/100/500/1000X`, `D26_85_50X`, `D26W2_80_100/250/500X`, `D26W2B_F80_17X/F85_15X`, `D26W3_80/85/90_MAX`, `D26W4_100X/MAX99X`). *(Plus both cashed-out winners `D26_80_250X` and `D26_COS089_10` passed PF.)*
  - **False passes** (passed Pre-Flight, then missed): **82** instances across **19** distinct legs (+16 instances / +3 distinct legs from `MEM@LAC` finalizing since 9:12 PM PT).
- **Tickets that skipped Pre-Flight:** **20** (`D26_ELYH3Y`, `D26_PROT_250/500/1000X`, `D26EVE_PROT_100/250/500/1000X/MAX`, `D26LIVE_PROT_100X_B/500X/1000X`, `D26LATE_PROT_100X/250X/500X/1000X`, `blaine_manual_20261226_VKA5VBCUX`, `untracked_20261226_J433D7LNP`, `untracked_20261226_32KXFZM2M`, `untracked_20261226_ODN7H3D7K`).
  - **Missed legs on skipped-PF tickets:** **166** instances across **49** distinct legs (+71 instances / +14 distinct legs since 9:12 PM PT).
- **False rejects** (rejected/swapped out by Pre-Flight, then hit): **0** *(incomplete — `REJECT_LOG.jsonl` has 0 Dec 26 rows)*.
- **UNVERIFIED checks:** **0** *(incomplete — `REJECT_LOG.jsonl` has 0 Dec 26 rows)*.

## False passes — PF-passed tickets (19 distinct legs / 82 instances)
| Leg ticker | Side | Instances | Verified box / note |
|---|---|---:|---|
| `KXNBAREB-26DEC26DETCHI-CHINCLAXTON9-10` | NO | 11 | Claxton 13 REB (Kalshi `expv=13`, DET 115–CHI 106 Final) |
| `KXNBAREB-26DEC26INDUTA-UTAABAILEY19-8` | NO | 10 | 9 REB (Kalshi `expv=9`) |
| `KXNBAREB-26DEC26MEMLAC-LACBMILLER18-8` | NO | 10 | **NEW final:** Baba Miller 10 REB, 30 MIN (MEM 122–LAC 100 Final) |
| `KXNBAREB-26DEC26TORORL-ORLWCARTER34-12` | NO | 10 | Wendell Carter Jr. 12 REB (ORL 94–TOR 84) |
| `KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-12` | NO | 8 | 14 REB (Kalshi `expv=14`) |
| `KXNBAPTS-26DEC26CHAATL-CHANREID0-25` | NO | 4 | 29 PTS (Kalshi `expv=29`) |
| `KXNBA3PT-26DEC26MEMLAC-MEMJGRANT9-1` | YES | 3 | **NEW final:** Jerami Grant 0-0 3PT, 19 MIN (MEM 122–LAC 100 Final) |
| `KXNBAAST-26DEC26DETCHI-DETDJENKINS24-8` | NO | 3 | Daniss Jenkins 10 AST (Kalshi `expv=10`, Cade Cunningham Out) |
| `KXNBAAST-26DEC26MEMLAC-MEMCBOOZER27-2` | YES | 3 | **NEW final:** Cameron Boozer 1 AST, 20 MIN off bench (MEM 122–LAC 100 Final) |
| `KXNBAPTS-26DEC26DETCHI-DETIJOESF-25` | NO | 3 | Isaiah Joe 28 PTS (7-13 3PT) |
| `KXNBA3PT-26DEC26DETCHI-DETDJENKINS24-1` | YES | 2 | Daniss Jenkins 0-3 3PT |
| `KXNBA3PT-26DEC26DETCHI-DETJCOLLINS20-1` | YES | 2 | John Collins 0-0 3PT, left after 1 MIN (Out) |
| `KXNBA3PT-26DEC26NOPBKN-BKNDWOLF2-1` | YES | 2 | Danny Wolf 0-5 3PT, 29 MIN, 5 PF |
| `KXNBAPTS-26DEC26PORWAS-WASADYBANTSA4-25` | NO | 2 | 25 PTS (Kalshi `expv=25`) |
| `KXNBAPTS-26DEC26TORORL-TORRBARRETT9-25` | NO | 2 | RJ Barrett 28 PTS, 38 MIN |
| `KXNBAREB-26DEC26PHXDAL-DALMJOHNSON14-10` | NO | 2 | 10 REB (DAL 117–PHX 109 Final) |
| `KXNBAREB-26DEC26PORWAS-PORDCLINGAN23-14` | NO | 2 | Donovan Clingan 14 REB (Kalshi `expv=14`) |
| `KXNBAREB-26DEC26TORORL-ORLNVUCEVIC9-12` | NO | 2 | Nikola Vučević 12 REB, 28 MIN |
| `KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-4` | YES | 1 | Ausar Thompson 3 REB, 24 MIN, 4 PF (`D26W3_90_MAX`: 26/27 hit) |

## Missed legs on skipped-Pre-Flight tickets (49 distinct legs / 166 instances)
- **Newly finalized — `MEM@LAC` (MEM 122–LAC 100 Final), `VGK@SJ` (SJ 4–VGK 3 Final/SO), `UTA@LA` (LA 4–UTA 0 Final):**
  - `KXNBAASTPROT-26DEC26MEMLAC-LACBINGRAM7-2` YES Protected (**x16**) — Brandon Ingram **0 AST**, 19 PTS, 29 MIN (`KGEE5C5VK` ask 0.75, `U34RVJH5J` ask 0.75, `ONLYYUGFD` ask 0.72).
  - `KXNBAASTPROT-26DEC26MEMLAC-MEMCBOOZER27-2` YES Protected (**x13**) — Cameron Boozer **1 AST**, 11 PTS, 20 MIN off bench (`KGEE5C5VK`/`ONLYYUGFD` ask 0.78).
  - `KXNBAREBPROT-26DEC26MEMLAC-LACBINGRAM7-2` YES Protected (**x13**) — Brandon Ingram **1 REB**, 29 MIN.
  - `KXNBAASTPROT-26DEC26MEMLAC-LACKWAGLER1-2` YES Protected (**x4**) — Keaton Wagler **1 AST**, 17 MIN, 5 PF.
  - `KXNBAPTSPROT-26DEC26MEMLAC-LACKWAGLER1-10` YES Protected (**x4**) — Keaton Wagler **7 PTS**, 17 MIN, 5 PF.
  - `KXNBAPTSPROT-26DEC26MEMLAC-MEMJWELLS0-5` YES Protected (**x4**) — Jaylen Wells **4 PTS**, 25 MIN.
  - `KXNHLSPREAD-26DEC26UTALA-LA3` NO (**x4**) — LA 4–0 UTA (`U34RVJH5J` ask 0.76).
  - `KXNHLGAME-26DEC26VGKSJ-VGK` YES (**x3**) — SJ 4–3 VGK Final/SO (`U34RVJH5J` ask 0.76, `ONLYYUGFD` ask 0.62).
  - `KXNHLTEAMTOTAL-26DEC26UTALA-UTA2` YES (**x3**) — UTA **0 goals**.
  - `KXNBA3PTPROT-26DEC26MEMLAC-MEMCCOWARD23-3` YES Protected (**x2**) — Cedric Coward **2-8 3PT**, 15 PTS, 28 MIN (`KGEE5C5VK`/`U34RVJH5J` ask 0.84).
  - `KXNBAPTSPROT-26DEC26MEMLAC-LACKSANDERS4-5` YES Protected (**x2**) — Kobe Sanders **4 PTS**, 18 MIN.
  - `KXNBA1HSPREAD-26DEC26MEMLAC-MEM21` NO (**x1**) — HT MEM 68–LAC 47 (+21; `6M3ZTAONS` ask 0.76).
  - `KXNBA3PTPROT-26DEC26MEMLAC-LACKWAGLER1-1` YES Protected (**x1**) — Keaton Wagler **0-2 3PT**.
  - `KXNHLSPREAD-26DEC26UTALA-LA2` NO (**x1**) — LA 4–0 UTA (`ONLYYUGFD` ask 0.61).
  - `KXNHLTEAMTOTAL-26DEC26UTALA-LA4` NO (**x1**) — LA **4 goals**.
- **WSH@MIN NFL (WSH 17–MIN 10 Final; unchanged counts):**
  - `WASSDIGGS3-2` REC PROT (x12), `-15` RECYDS PROT (x7), `-20` (x1), `-25` (x1); `MINKCOUSINS8-1` PASSTDS PROT (x4); `WASJDANIELS5-10` RSHYDS PROT (x3); `WASCOKONKWO85-3` REC PROT (x1), `-30` RECYDS PROT (x1); `WAS5` NO (x3), `WAS4` NO (x1), `MIN15` YES (x3).
- **DET@CHI / PHX@DAL / CBJ@WSH / TOR@ORL / IND@UTA / NOP@BKN / CIN@IND (unchanged counts):**
  - `DETATHOMPSON9-4` REB PROT (x9), `TORIQUICKLEY5-1` 3PT PROT (x7), `PHXDMURRAY5-2` AST PROT (x6) & REB PROT (x6), `DETDJENKINS24-1` 3PT PROT (x5) & `-10` PTS PROT (x1), `ORLJSUGGS4-10` PTS PROT (x3), `INDANESMITH23-2` REB PROT (x3), `UTABSENSABAUGH28-2` REB PROT (x3), `NOPJGREEN4-2` AST PROT (x1) & REB PROT (x1), `ATLNALEXANDERWALKER7-15` PTS PROT (x1), `DETIJOESF-25` PTS NO (x1), `DALCFLAGG32-40` PTS NO (x1), `CBJWSH-10` TOTAL NO (x1), plus 8 CIN@IND legs on `VKA5VBCUX` (x1 each).

## Notes
- `REJECT_LOG.jsonl` has not been written since 2026-12-23, so false-reject and UNVERIFIED counts are incomplete until Pre-Flight Checker resumes writing Dec 26 rejects/swaps there.
- All 18 PF-passed settled LOST tickets (plus both cashed-out winners `D26_80_250X` and `D26_COS089_10`) carry wave Pre-Flight logs. All 20 PF-skipped settled LOST tickets include `*PROT YES` legs (bypassing CoS-085C/086/094 hard-deny), unprotected live/1H legs inside `PROT` tickets (`6M3ZTAONS`, `KGEE5C5VK`, `U34RVJH5J`, `ONLYYUGFD`), or untracked manual placements (`32KXFZM2M`, `ODN7H3D7K`, `J433D7LNP`, `VKA5VBCUX`).
- All 3 newly settled `D26LATE_PROT_*` tickets (`KGEE5C5VK`, `U34RVJH5J`, `ONLYYUGFD`) were placed via `fast_parlay_placer.py` with **0 model_p/p_cal/sharp_p** on any leg and **`fill_to_fair < 0.60`** audit flags (`0.5673`, `0.3399`, `0.3789`).
- Only open position remaining: `D26LATE_BIG_PROT_5` (`CB3VL4OFU`, 45 legs: 1 hit / 0 miss / 44 pending Dec 27 slate; no `2026-12-26` PF log; `fill_to_fair=0.7603`).


## Update — Dec 27, 2026 ~3:10 PM PT (`D26LATE_BIG_PROT_5` settled)
- **`D26LATE_BIG_PROT_5` (`CB3VL4OFU`, 45 legs, stake $4.9784, settled LOST 1:38:57 PM PT, `graded_complete: false` — 16 hit / 3 missed / 26 unfinalized):**
  - Pre-Flight status: **`BLOCK` overridden** (receipt `research/preflight/receipts/2026-12-26/D26LATE_BIG_PROT_5_80894ab895dd1df7.json`: **91** blocking findings — `unscreened_price_proxy`: 45, `calibrated_model_p`: 45, `zero_closed_settled_started`: 1; **55** `UNVERIFIED` checks — `sharp_consensus`: 45, `nhl_starting_goalies_confirmed`: 6, `officials_context`: 1, `weather_context`: 1, `pace_context`: 1, `rfq_quote_shopping_log`: 1).
  - Missed legs so far (all 3 flagged `BLOCK` by `prebet_audit.py`): `KXNBAGAME-26DEC27OKCHOU-HOU` YES (ask 0.88, sharp 0.8677, OKC 119–102 HOU), `KXNFLRECPROT-26DEC27ARINO-ARITMCBRIDE85-4` YES (ask 0.89, vol 0.0, actual 2 rec / 9 tgts), `KXNFLRECYDSPROT-26DEC27CARPIT-CARTTREMBLE82-10` YES (ask 0.92, vol 0.0, actual 0 rec / 3 tgts).

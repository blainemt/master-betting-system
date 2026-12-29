# Pre-Flight Audit — 2026-12-27

Updated: Dec 27, 2026 ~9:10 PM PT (Results & Grading evening settlement check; **ALL 29/29 `slate_date=2026-12-27` tickets are now 100% finalized** with 0 unfinalized legs — voids are Kalshi `scalar` settlements).

## Sources checked
- `research/preflight/REJECT_LOG.jsonl`: **0** entries dated `2026-12-27` or referencing `26DEC27` (file stale since `2026-12-23`, 625 lines total).
- `research/preflight/2026-12-27_*.md`: **0** files found.
- `research/preflight/receipts/2026-12-27/*.json`: **32** automated `prebet_audit.py` receipts found (**28/28** tracked Dec 27 tickets matched).
- Graded `slate_date=2026-12-27` tickets: **29** (**2 WON**, **27 LOST**; stake **$90.8366**, proceeds **$523.3150**, net P&L **+$432.4784**). Plus `D26LATE_BIG_PROT_5` (`slate_date=2026-12-26`, `CB3VL4OFU`, 36/9/0/0, -$4.9784, logged in `preflight_audit_2026-12-26.md`).
- Also discovered 1 new open untracked ticket for Dec 28 (`untracked_20261227_36ZKWPHWD`, 2 legs BOS wins + TOR wins, $0.9967 all-in, **no Pre-Flight receipt**).

## Counts (`slate_date=2026-12-27`, 29/29 FINAL)
- **Tickets that passed Pre-Flight:** **0**
  - **False passes** (passed Pre-Flight, then missed): **0**
- **Tickets that FAILED Pre-Flight (`verdict: BLOCK`) and were placed anyway (`blocked_override`):** **28** (**26 LOST**, **2 WON**: `D27_NBA_YES90_100X` 77/77 & `D27_NBA_YES90_250X` 97/97)
  - **Missed legs on BLOCK-overridden tickets:** **140** instances across **41** unique legs (**41/41** explicitly flagged BLOCK in receipts).
  - **Receipt BLOCK check totals (28 receipts):** **3222** blocking findings (calibrated_model_p: 2069, unscreened_price_proxy: 649, no_duplicate_no_legs_across_tickets: 341, no_cross_ticket_contradictions: 163).
- **Tickets that skipped Pre-Flight entirely (no receipt):** **1** (`untracked_20261227_AIZXQXLK5`, stake **$9.9569**, 35 hit / 9 miss / 0 void / 0 unfinalized).
  - **Missed legs on skipped-PF ticket:** **9** instances across **9** unique legs.
- **False rejects** (rejected/swapped out by Pre-Flight, then hit): **0** *(incomplete — REJECT_LOG.jsonl stale since Dec 23)*.
- **UNVERIFIED checks (28 BLOCK receipts):** **3551** total (sharp_consensus: 2069, player_availability: 1277, injury_report_fresh: 38, nhl_starting_goalies_confirmed: 35, officials_context: 28, weather_context: 28, pace_context: 28, rfq_quote_shopping_log: 28, maker_scare_off_99c_100c: 20).

## Notable BLOCK-overridden outcomes
- **2 full-ticket WINNERS** (both cashed out 7:23 PM PT, both settled yes 8:50:31 PM PT): `D27_NBA_YES90_100X` (`BM6WDKTFF`, 77/77, ftf 0.7537, +$257.3245 net cashout / +$463.1663 if held) and `D27_NBA_YES90_250X` (`Y6MBY3JXX`, 97/97, ftf 0.3517, +$259.0929 net cashout / +$1,057.1961 if held).
- **2 single-miss YES90 near-misses**: `D27_NBA_YES90_500X` (`6D5Z722WZ`, 109/110) and `D27_NBA_YES90_1000X` (`F3OXVAPQU`, 128/129) — both killed solely by `KXNBA3PTPROT-26DEC27BKNNYK-BKNTMURPHY25-1` (Trey Murphy III 1+ threes YES, 0-4 3PT in 26 MIN).
- **fill_to_fair < 0.60 flags:** **12/28** tracked Dec 27 tickets (7 earlier + 5 new: PROT_A_1000X 0.0128, YES90_1000X 0.1684, PROT_B_500X 0.1947, YES90_500X 0.3268, YES90_250X 0.3517).

## Missed legs on BLOCK-overridden tickets (140 instances / 41 unique)
| Leg ticker | Side | Instances | In PF BLOCK | Verified stat / score |
|---|---|---:|---|---|
| `KXNFLRECYDSPROT-26DEC27JACDAL-JACPWASHINGTON11-25` | YES | 14 | YES | receiving={'REC': '1', 'YDS': '4', 'AVG': '4.0', 'TD': '0', 'LONG': '4', 'TGTS': '7'} |
| `KXNBAGAME-26DEC27OKCHOU-HOU` | YES | 8 | YES | see leg_grades |
| `KXNFLPASSTDSPROT-26DEC27TENLV-LVFMENDOZA15-1` | YES | 8 | YES | passing={'C/ATT': '29/35', 'YDS': '241', 'AVG': '6.9', 'TD': '0', 'INT': '0', 'SACKS': '2- |
| `KXNBA3PTPROT-26DEC27BKNNYK-BKNTMURPHY25-1` | YES | 7 | YES | MIN=26 PTS=9 REB=3 AST=0 3PT=0-4 STL=1 BLK=0 DNP=False COACH'S DECISION |
| `KXNBASPREAD-26DEC27CHAMIA-CHA5` | NO | 6 | YES | SCORE=CHA 129 @ MIA 123 exp_val=6 |
| `KXNFLSPREAD-26DEC27SFKC-KC10` | NO | 6 | YES | SCORE=SF 9 @ KC 20 exp_val=spread |
| `KXNBAREBPROT-26DEC27UTASAC-SACDACUFF5-2` | YES | 5 | YES | MIN=36 PTS=37 REB=0 AST=5 3PT=4-7 STL=1 BLK=0 DNP=False COACH'S DECISION |
| `KXNHLSPREAD-26DEC27BOSNJ-BOS3` | NO | 5 | YES | SCORE=BOS 4 @ NJ 1 exp_val=yes |
| `KXNFLRECYDSPROT-26DEC27TENLV-LVTTUCKER1-10` | YES | 5 | YES | receiving={'REC': '1', 'YDS': '8', 'AVG': '8.0', 'TD': '0', 'LONG': '8', 'TGTS': '2'} |
| `KXNBAPRAPROT-26DEC27WASCLE-CLEPWATSON8-10` | YES | 4 | YES | MIN=23 PTS=3 REB=3 AST=0 3PT=1-2 STL=1 BLK=1 DNP=False COACH'S DECISION |
| `KXNBAREBPROT-26DEC27BKNNYK-NYKMBRIDGES25-2` | YES | 4 | YES | MIN=36 PTS=27 REB=0 AST=2 3PT=3-13 STL=2 BLK=1 DNP=False COACH'S DECISION |
| `KXNFLPASSTDSPROT-26DEC27SFKC-SFBPURDY13-1` | YES | 4 | YES | passing={'C/ATT': '20/33', 'YDS': '206', 'AVG': '6.2', 'TD': '0', 'INT': '2', 'SACKS': '3- |
| `KXNFLRSHYDSPROT-26DEC27SFKC-SFCMCCAFFREY23-30` | YES | 4 | YES | rushing={'CAR': '10', 'YDS': '20', 'AVG': '2.0', 'TD': '0', 'LONG': '5'}; receiving={'REC' |
| `KXNFLRECYDSPROT-26DEC27TENLV-TENGHELM84-15` | YES | 4 | YES | receiving={'REC': '1', 'YDS': '7', 'AVG': '7.0', 'TD': '0', 'LONG': '7', 'TGTS': '4'} |
| `KXNBASPREAD-26DEC27ATLSAS-SAS21` | NO | 4 | YES | SCORE=ATL 96 @ SA 132 exp_val=36 |
| `KXNHLTEAMTOTAL-26DEC27BOSNJ-NJ2` | YES | 4 | YES | SCORE=BOS 4 @ NJ 1 exp_val=1 |
| `KXNBASPREAD-26DEC27OKCHOU-OKC2` | NO | 3 | YES | see leg_grades |
| `KXNBA3PTPROT-26DEC27ATLSAS-ATLLDORT0-1` | YES | 3 | YES | MIN=23 PTS=2 REB=3 AST=1 3PT=0-5 STL=0 BLK=1 DNP=False COACH'S DECISION |
| `KXNBAREBPROT-26DEC27ATLSAS-ATLNALEXANDERWALKER7-2` | YES | 3 | YES | MIN=26 PTS=7 REB=1 AST=1 3PT=1-9 STL=0 BLK=0 DNP=False COACH'S DECISION |
| `KXNBAPTSPROT-26DEC27BKNNYK-BKNTMURPHY25-10` | YES | 3 | YES | MIN=26 PTS=9 REB=3 AST=0 3PT=0-4 STL=1 BLK=0 DNP=False COACH'S DECISION |
| `KXNBABLKPROT-26DEC27MEMLAL-MEMZEDEY14-3` | NO | 3 | YES | MIN=23 PTS=12 REB=11 AST=0 3PT=0-0 STL=0 BLK=3 DNP=False COACH'S DECISION |
| `KXNBASTLPROT-26DEC27MEMLAL-LALMTHYBULLE26-4` | NO | 3 | YES | MIN=29 PTS=4 REB=1 AST=2 3PT=1-4 STL=5 BLK=0 DNP=False COACH'S DECISION |
| `KXNBASTLPROT-26DEC27MINGSW-GSWBPODZIEMSKI2-3` | NO | 3 | YES | MIN=36 PTS=12 REB=3 AST=4 3PT=2-11 STL=3 BLK=0 DNP=False COACH'S DECISION |
| `KXNFLPASSTDSPROT-26DEC27TENLV-TENCWARD1-1` | YES | 2 | YES | passing={'C/ATT': '20/35', 'YDS': '225', 'AVG': '6.4', 'TD': '0', 'INT': '1', 'SACKS': '4- |
| `KXNBAREBPROT-26DEC27UTASAC-UTAKGEORGE3-2` | YES | 2 | YES | MIN=38 PTS=21 REB=1 AST=14 3PT=1-10 STL=1 BLK=0 DNP=False COACH'S DECISION |
| `KXNFLRECPROT-26DEC27TENLV-TENGHELM84-2` | YES | 2 | YES | see leg_grades |
| `KXNBAPTSPROT-26DEC27PORDET-DETDJENKINS24-10` | YES | 2 | YES | MIN=29 PTS=9 REB=0 AST=5 3PT=1-3 STL=1 BLK=0 DNP=False COACH'S DECISION |
| `KXNBA3PTPROT-26DEC27MILORL-MILRROLLINS13-1` | YES | 2 | YES | MIN=25 PTS=6 REB=3 AST=5 3PT=0-3 STL=0 BLK=0 DNP=False COACH'S DECISION |
| `KXNBA3PTPROT-26DEC27PHILAC-PHITMAXEY0-5` | NO | 2 | YES | MIN=39 PTS=39 REB=5 AST=8 3PT=7-14 STL=3 BLK=1 DNP=False COACH'S DECISION |
| `KXNBASTLPROT-26DEC27ATLSAS-ATLKFLEMINGS4-3` | NO | 2 | YES | MIN=30 PTS=13 REB=1 AST=5 3PT=0-2 STL=3 BLK=0 DNP=False COACH'S DECISION |
| `KXNBA1HSPREAD-26DEC27PORDET-DET16` | NO | 2 | YES | SCORE=POR 97 @ DET 104 exp_val=25 |
| `KXNBA3PTPROT-26DEC27WASCLE-WASTYOUNG3-5` | NO | 2 | YES | MIN=34 PTS=24 REB=5 AST=13 3PT=5-11 STL=1 BLK=0 DNP=False COACH'S DECISION |
| `KXNBAASTPROT-26DEC27ATLSAS-ATLDDANIELS5-4` | YES | 1 | YES | see leg_grades |
| `KXNBAASTPROT-26DEC27INDDEN-DENJMURRAY27-4` | YES | 1 | YES | see leg_grades |
| `KXNBAASTPROT-26DEC27MEMLAL-MEMCCOWARD23-2` | YES | 1 | YES | see leg_grades |
| `KXNBAREBPROT-26DEC27INDDEN-DENNJOKIC15-8` | YES | 1 | YES | see leg_grades |
| `KXNBAREBPROT-26DEC27WASCLE-WASBCOULIBALY0-2` | YES | 1 | YES | see leg_grades |
| `KXNFLRECYDSPROT-26DEC27JACDAL-JACPWASHINGTON11-30` | YES | 1 | YES | see leg_grades |
| `KXNBAPTSPROT-26DEC27MILORL-ORLJSUGGS4-10` | YES | 1 | YES | MIN=31 PTS=9 REB=2 AST=3 3PT=1-6 STL=3 BLK=1 DNP=False COACH'S DECISION |
| `KXNBAASTPROT-26DEC27MILORL-ORLJSUGGS4-4` | YES | 1 | YES | MIN=31 PTS=9 REB=2 AST=3 3PT=1-6 STL=3 BLK=1 DNP=False COACH'S DECISION |
| `KXNBABLKPROT-26DEC27PHILAC-PHIABONA30-3` | NO | 1 | YES | MIN=14 PTS=2 REB=5 AST=0 3PT=0-0 STL=0 BLK=3 DNP=False COACH'S DECISION |

## Missed legs on skipped-PF ticket (AIZXQXLK5, 9 instances)
| Leg ticker | Side |
|---|---|
| `KXNBAGAME-26DEC27OKCHOU-HOU` | YES |
| `KXNBASPREAD-26DEC27CHAMIA-CHA5` | NO |
| `KXNFLPASSTDSPROT-26DEC27SFKC-SFBPURDY13-1` | YES |
| `KXNFLPASSTDSPROT-26DEC27TENLV-LVFMENDOZA15-1` | YES |
| `KXNFLPASSYDSPROT-26DEC27JACDAL-JACTLAWRENCE16-175` | YES |
| `KXNFLRECPROT-26DEC27ARINO-ARITMCBRIDE85-4` | YES |
| `KXNFLRECPROT-26DEC27JACDAL-JACPWASHINGTON11-3` | YES |
| `KXNFLRECYDSPROT-26DEC27CARPIT-CARTTREMBLE82-10` | YES |
| `KXNHLSPREAD-26DEC27BOSNJ-BOS3` | NO |

# CoS-066 audit: KXNCAAMBSPREAD NO legs and the YES-side `ask_at_place`

Results & Grading, Dec 23 2026 ~7:30 PM PT. Read-only. `data/real_kalshi_combos.jsonl` was not modified (sha256 `1661d77a...ead4e` before and after, 1,705 lines). Nothing appended.

## How the bug is defined

Source: NCAAB Specialist commit `f6c1f7290` (Dec 23 5:58 PM PT), `research/ncaab/LOOP_2026-12-23_1746.md` section 3 and `research/ncaab/cos065_ncaab_fattail_spec/REPORT.md` line 27.

The REPORT says `ask`/`ask_at_place` logged the YES-side ask. The rows themselves are narrower than that:

- The wrong field is **`ask_at_place`** (and `bid_at_place`). On every one of the 263 affected legs, `ask_at_place == yes_ask_at_place` and `bid_at_place == yes_bid_at_place`.
- **`ask`, `live_ask` and `side_ask` on the same legs hold the NO-side ask** (0.61 to 0.97). No KXNCAAMBSPREAD NO leg has `ask` or `side_ask` below 0.50.
- The artifact comes from the reader. `run_analysis.py` line 592 reads `ask = leg.get("ask_at_place") if leg.get("ask_at_place") is not None else leg.get("ask")`, so it prefers the YES quote whenever `ask_at_place` exists.
- This is a known field convention, documented Dec 3: `research/strategy_lab/IDEA212_ASK_SIDE_AUDIT_2026-12-03.md` (place scripts store `yes_ask_dollars`/`yes_bid_dollars` into `ask_at_place`/`bid_at_place` for every leg) and `research/forward_checks/fc_common.py` ("Never use raw ask_at_place as the NO-leg ask"). Correct NO ask at placement = `side_ask`, else `1 - bid_at_place`.

Detection rule used here: leg market KXNCAAMBSPREAD, side NO, `ask_at_place` present, and `ask_at_place` differs from `side_ask` by more than 1c with `ask_at_place < 0.5 < side_ask`.

## Counts

- KXNCAAMBSPREAD NO leg records in `legs[]`: 758 across 136 rows. 396 of them are `leg_grades` rows, which carry only `side_ask`.
- **Affected: 263 ticket-leg records on 42 rows, 133 unique leg tickers.**
  - dec03_hp: 75 legs, lines 630-637, 640-641, 647-662
  - dec04_hp: 79 legs, lines 747-753
  - dec08_hp: 109 legs, lines 771-778, 782
- Stored `ask_at_place` ranges 0.07 to 0.40. Corrected NO ask (`side_ask`) ranges 0.61 to 0.97.
- Corrected NO ask check: `1 - yes_bid_at_place == side_ask` on 263 of 263. Build-time `ask` equals `side_ask` on 245; the other 18 differ by 1c (17) or 3c (1), which is the market moving between build and placement. Use `side_ask` as the placement NO ask.
- Independent check: `settled_last_pretip.parquet` pre-tip NO ask is within 3c of `side_ask` on 260 of 263 occurrences (median gap 1c) and equals `ask_at_place` on 0 of 263.
- Kalshi public `/markets` for all 133 tickers: all finalized, books empty (yes_ask 1.00, no_ask 1.00), so the historical placement ask is **not available** from the API. Results were used only for hit/miss.
- Not affected: the other 99 placement-row KXNCAAMBSPREAD NO legs (dec08 pp3/pp4, Dec 16, Dec 17, Dec 21) have no `ask_at_place`, and their `ask`/`side_ask` are NO-side. `missed_legs` / `missed_legs_final` entries store `side_ask` (NO-side). Row-level `side_ask` lists match leg `side_ask` on all 73 compared.
- Same field pattern outside this scope (NO legs where `ask_at_place` holds the YES quote): KXNHLPTS 515, KXNBAPTS 92, KXNBA3PT 62, KXNBAREB 52, KXNBAAST 41. Any reader that prefers `ask_at_place` is wrong on those too.

## Grading outcomes

Only price/ROI fields are affected. Hit/miss does not use the ask.

- Kalshi results for the 133 tickers: 115 finalized NO (hit for the NO leg), 18 finalized YES (miss). By occurrence: 240 hit, 23 miss.
- Our `leg_grades` rows cover all 263 affected ticket-legs, agree with the Kalshi result on 263 of 263, and store the NO-side `side_ask` on 263 of 263.
- All 42 affected tickets settled NO (lost), from their settlement rows. Ticket P&L comes from settlement cost and revenue, not leg asks.

## Reports that used the bad ask

Checked `research/results_grading` and `research/calibration` by listing and searching those directories only.

- No file in either directory reads `ask_at_place`. Leg grading (`LEG_GRADES.md`), the CoS-065 bust autopsy, the Dec 3 missed-leg autopsy, and the Kalshi calibration scripts use `side_ask`.
- `cos065_bust_autopsy/bust_catalog.csv` has 17 of the affected spread NO legs; all 17 carry the NO-side ask (0.75 to 0.95). No KXNCAAMBSPREAD NO row in it has an ask below 0.50.
- `research/forward_checks/cbb_at_ask_legs.jsonl` has 27 affected legs, all resolved from `side_ask`.
- So no Results & Grading or calibration number found here used the bad ask.

## The +58.67% figure

Recomputed from the jsonl as of commit `ef72602a7` (1,691 lines, the state before the 5:50 PM PT analysis; the current file is that prefix plus 14 appended lines). Reproduced exactly: `uniq_cal_ge_95` n=46, 6 busts, mean ask 0.5378, ceil-fee ROI **+58.67%**, CI [+20.40%, +182.98%]. The REPORT text says n=47; its own `results.json` says 46.

Of the 46 unique legs, 22 are KXNCAAMBSPREAD NO legs carrying the YES-side `ask_at_place` (0.07 to 0.18).

Corrected (same legs, `side_ask` for those NO legs):

| Slice | As published | Corrected |
|---|---|---|
| uniq cal_p>=0.95 | n=46, mean ask 0.5378, ceil ROI **+58.67%** [+20.40, +182.98] | n=46, mean ask 0.9159, ceil ROI **-6.08%** [-14.42, +8.57] |
| uniq cal_p>=0.90 | n=144, mean ask 0.7651, ceil ROI +8.37% | n=144, mean ask 0.9149, ceil ROI -9.17% [-13.53, -3.73] |
| occ ask>=0.80 (report headline) | n=684, bust 16.23%, ceil ROI -7.47% | n=901, bust 14.10%, ceil ROI -5.20% |
| uniq ask>=0.80 | n=353, ceil ROI -5.32% | n=458, ceil ROI -4.58% |

The ask>=0.80 slices were also distorted, in the other direction: the mispriced spread NO legs looked cheap (0.07 to 0.40) and fell out of the >=0.80 filter. The report's "KXNCAAMBSPREAD no, ask>=0.80" cell (n=59 uniq) becomes n=164 after correction.

## Correction record

None proposed for the jsonl. The correct NO ask is already stored on every affected leg in `side_ask`, and the grading rows already use it. The fix belongs in readers: use `side_ask`, else `1 - bid_at_place` for NO legs, never raw `ask_at_place`.

## Confidence

- High: which field is wrong, the 263/42/133 counts, the corrected NO asks, and that hit/miss is unaffected.
- High: the +58.67% reproduction and the corrected -6.08%.
- Moderate: that no other report used the bad ask. Only `research/results_grading` and `research/calibration` were searched, as scoped.

## Affected rows (line, tag, source, legs: stored YES-side ask_at_place -> corrected NO side_ask)

| line | tag | source | legs | detail |
|---|---|---|---|---|
| 630 | Bd | dec03_hp | 12 | 26DEC03COPPVCU-VCU46 0.14 -> 0.88; 26DEC03MOSUARST-ARST27 0.1 -> 0.93; 26DEC03EWUPRST-EWU12 0.08 -> 0.94; 26DEC03GRAMHOW-HOW23 0.13 -> 0.88; 26DEC03SDAKUNF-SDAK13 0.14 -> 0.88; 26DEC03NIUGB-GB14 0.14 -> 0.88; 26DEC03UCRVUCI-UCI24 0.12 -> 0.9; 26DEC03UTRGVNICH-NICH13 0.1 -> 0.92; 26DEC03UCDNDSU-UCD13 0.08 -> 0.94; 26DEC03WIUIND-IND57 0.09 -> 0.94; 26DEC03UVULBSU-UVU23 0.08 -> 0.94; 26DEC03MONTNAU-MONT16 0.09 -> 0.95 (miss) |
| 631 | QDa | dec03_hp | 1 | 26DEC03WSUSIU-WSU14 0.13 -> 0.89 |
| 632 | QNa | dec03_hp | 4 | 26DEC03CPCSN-CP2 0.34 -> 0.68; 26DEC03JMUELON-ELON6 0.27 -> 0.75 (miss); 26DEC03WEBUTU-WEB3 0.25 -> 0.76; 26DEC03SDAKUNF-SDAK8 0.24 -> 0.77 (miss) |
| 633 | QPa | dec03_hp | 1 | 26DEC03JMUELON-ELON2 0.4 -> 0.61 (miss) |
| 634 | QRa | dec03_hp | 1 | 26DEC03IDHOUNCO-UNCO9 0.24 -> 0.79 |
| 635 | QVa | dec03_hp | 3 | 26DEC03BINGLMC-BING8 0.23 -> 0.79; 26DEC03IDSTSUU-IDST8 0.2 -> 0.81 (miss); 26DEC03UCSBCSB-CSB2 0.19 -> 0.83 (miss) |
| 636 | QXa | dec03_hp | 5 | 26DEC03IDSTSUU-SUU11 0.24 -> 0.78; 26DEC03UVULBSU-UVU18 0.17 -> 0.84; 26DEC03WRSTMILW-MILW8 0.18 -> 0.84; 26DEC03EWUPRST-EWU7 0.17 -> 0.84; 26DEC03MONTNAU-MONT11 0.17 -> 0.85 (miss) |
| 637 | GAa | dec03_hp | 13 | 26DEC03WIUIND-IND52 0.14 -> 0.88; 26DEC03JMUELON-ELON11 0.14 -> 0.88; 26DEC03WEBUTU-WEB8 0.13 -> 0.89; 26DEC03WRSTMILW-MILW13 0.09 -> 0.93; 26DEC03UCDNDSU-NDSU22 0.08 -> 0.94; 26DEC03UVULBSU-LBSU7 0.15 -> 0.87 (miss); 26DEC03CBUUCSD-UCSD26 0.13 -> 0.88; 26DEC03BINGLMC-BING13 0.11 -> 0.9; 26DEC03PRINUVM-UVM13 0.1 -> 0.92; 26DEC03UCRVUCI-UCRV7 0.1 -> 0.92; 26DEC03IDSTSUU-IDST13 0.1 -> 0.92 (miss); 26DEC03GRAMHOW-GRAM7 0.09 -> 0.93; 26DEC03NIUGB-NIU16 0.09 -> 0.93 |
| 640 | GFa | dec03_hp | 1 | 26DEC03WIUIND-IND47 0.25 -> 0.77 |
| 641 | GJa | dec03_hp | 8 | 26DEC03SACCSF-SAC2 0.25 -> 0.77; 26DEC03GRAMHOW-HOW18 0.23 -> 0.78; 26DEC03UCRVUCI-UCI19 0.22 -> 0.8; 26DEC03UTRGVNICH-NICH8 0.2 -> 0.83; 26DEC03UCDNDSU-NDSU17 0.16 -> 0.85; 26DEC03PRINUVM-PRIN16 0.14 -> 0.88; 26DEC03WRSTMILW-WRST17 0.14 -> 0.88 (miss); 26DEC03IDHOUNCO-IDHO16 0.09 -> 0.94 |
| 647 | JAa | dec03_hp | 5 | 26DEC03COPPVCU-VCU46 0.14 -> 0.87; 26DEC03SDAKUNF-SDAK13 0.15 -> 0.87; 26DEC03GRAMHOW-HOW23 0.13 -> 0.88; 26DEC03NIUGB-GB14 0.13 -> 0.88; 26DEC03JMUELON-ELON11 0.13 -> 0.89 |
| 648 | MAa | dec03_hp | 2 | 26DEC03EWUPRST-EWU12 0.09 -> 0.93; 26DEC03MOSUARST-ARST27 0.09 -> 0.93 |
| 649 | MFa | dec03_hp | 2 | 26DEC03EWUPRST-EWU12 0.09 -> 0.93; 26DEC03MOSUARST-ARST27 0.09 -> 0.93 |
| 650 | MGa | dec03_hp | 2 | 26DEC03EWUPRST-EWU12 0.09 -> 0.93; 26DEC03MOSUARST-ARST27 0.09 -> 0.93 |
| 651 | PBa | dec03_hp | 2 | 26DEC03CPCSN-CP7 0.21 -> 0.82; 26DEC03WEBUTU-WEB3 0.24 -> 0.77 |
| 652 | QAa | dec03_hp | 1 | 26DEC03WEBUTU-WEB3 0.24 -> 0.77 |
| 653 | RBa | dec03_hp | 1 | 26DEC03WEBUTU-WEB3 0.24 -> 0.77 |
| 654 | RDa | dec03_hp | 1 | 26DEC03WEBUTU-WEB3 0.24 -> 0.77 |
| 655 | RFa | dec03_hp | 1 | 26DEC03WEBUTU-WEB3 0.24 -> 0.77 |
| 656 | RHa | dec03_hp | 1 | 26DEC03WEBUTU-WEB3 0.24 -> 0.77 |
| 657 | SAa | dec03_hp | 2 | 26DEC03MOSUARST-ARST27 0.08 -> 0.93; 26DEC03EWUPRST-EWU12 0.08 -> 0.94 |
| 658 | TDa | dec03_hp | 1 | 26DEC03WEBUTU-WEB3 0.24 -> 0.77 |
| 659 | TFa | dec03_hp | 1 | 26DEC03WEBUTU-WEB3 0.24 -> 0.77 |
| 660 | VAa | dec03_hp | 1 | 26DEC03WEBUTU-WEB3 0.24 -> 0.77 |
| 661 | VCa | dec03_hp | 1 | 26DEC03WEBUTU-WEB3 0.24 -> 0.77 |
| 662 | WAa | dec03_hp | 2 | 26DEC03WEBUTU-WEB3 0.24 -> 0.77; 26DEC03CPCSN-CP7 0.21 -> 0.82 |
| 747 | ACa | dec04_hp | 5 | 26DEC04WAGHP-HP36 0.25 -> 0.76; 26DEC04BRWNBRY-BRY10 0.25 -> 0.77; 26DEC04CLMBNHC-CLMB23 0.1 -> 0.92; 26DEC04HARVDUKE-DUKE40 0.29 -> 0.72; 26DEC04CONNILL-CONN5 0.24 -> 0.78 |
| 748 | AEa | dec04_hp | 15 | 26DEC04KSUHALL-KSU2 0.23 -> 0.78; 26DEC04HARVDUKE-DUKE40 0.29 -> 0.72; 26DEC04WAGHP-HP36 0.25 -> 0.76; 26DEC04BRWNBRY-BRY10 0.25 -> 0.77; 26DEC04HAWLMU-HAW8 0.21 -> 0.82; 26DEC04QUINIONA-IONA16 0.15 -> 0.86; 26DEC04MSMNIAG-MSM11 0.16 -> 0.86; 26DEC04SHUMRST-SHU13 0.11 -> 0.9; 26DEC04RIDCAN-RID13 0.1 -> 0.92; 26DEC04SHSURICE-RICE16 0.1 -> 0.92; 26DEC04CLMBNHC-CLMB23 0.1 -> 0.92; 26DEC04MANFAIR-MAN9 0.08 -> 0.94; 26DEC04BRADUNT-BRAD8 0.09 -> 0.94; 26DEC04TNSTGRAM-GRAM9 0.09 -> 0.94; 26DEC04MRMKSIE-MRMK13 0.09 -> 0.94 |
| 749 | AIa | dec04_hp | 12 | 26DEC04CONNILL-CONN8 0.17 -> 0.85; 26DEC04CLMBNHC-NHC7 0.1 -> 0.92; 26DEC04HAWLMU-HAW8 0.21 -> 0.82; 26DEC04MSMNIAG-MSM11 0.16 -> 0.85; 26DEC04QUINIONA-IONA16 0.15 -> 0.86; 26DEC04SHUMRST-SHU13 0.11 -> 0.9; 26DEC04RIDCAN-RID13 0.1 -> 0.92; 26DEC04SHSURICE-RICE16 0.1 -> 0.92; 26DEC04MANFAIR-MAN9 0.08 -> 0.94; 26DEC04BRADUNT-BRAD8 0.09 -> 0.94; 26DEC04TNSTGRAM-GRAM9 0.09 -> 0.94; 26DEC04MRMKSIE-MRMK13 0.09 -> 0.94 |
| 750 | AJa | dec04_hp | 12 | 26DEC04HAWLMU-HAW8 0.21 -> 0.82; 26DEC04CONNILL-CONN8 0.17 -> 0.85; 26DEC04MSMNIAG-MSM11 0.16 -> 0.85; 26DEC04QUINIONA-IONA16 0.15 -> 0.86; 26DEC04SHUMRST-SHU13 0.11 -> 0.9; 26DEC04RIDCAN-RID13 0.1 -> 0.92; 26DEC04SHSURICE-RICE16 0.1 -> 0.92; 26DEC04CLMBNHC-NHC7 0.1 -> 0.92; 26DEC04MANFAIR-MAN9 0.08 -> 0.94; 26DEC04BRADUNT-BRAD8 0.09 -> 0.94; 26DEC04TNSTGRAM-GRAM9 0.09 -> 0.94; 26DEC04MRMKSIE-MRMK13 0.09 -> 0.94 |
| 751 | AKa | dec04_hp | 15 | 26DEC04HARVDUKE-DUKE40 0.29 -> 0.72; 26DEC04WAGHP-HP36 0.25 -> 0.76; 26DEC04BRWNBRY-BRY10 0.25 -> 0.77; 26DEC04HAWLMU-HAW8 0.21 -> 0.82; 26DEC04CONNILL-CONN8 0.17 -> 0.85; 26DEC04MSMNIAG-MSM11 0.16 -> 0.85; 26DEC04QUINIONA-IONA16 0.15 -> 0.86; 26DEC04SHUMRST-SHU13 0.11 -> 0.9; 26DEC04RIDCAN-RID13 0.1 -> 0.92; 26DEC04SHSURICE-RICE16 0.1 -> 0.92; 26DEC04CLMBNHC-NHC7 0.1 -> 0.92; 26DEC04MANFAIR-MAN9 0.08 -> 0.94; 26DEC04BRADUNT-BRAD8 0.09 -> 0.94; 26DEC04TNSTGRAM-GRAM9 0.09 -> 0.94; 26DEC04MRMKSIE-MRMK13 0.09 -> 0.94 |
| 752 | ALa | dec04_hp | 14 | 26DEC04MSMNIAG-MSM6 0.29 -> 0.73; 26DEC04SHUMRST-SHU8 0.22 -> 0.79 (miss); 26DEC04RIDCAN-RID8 0.2 -> 0.82 (miss); 26DEC04BRADUNT-BRAD3 0.19 -> 0.84; 26DEC04TNSTGRAM-TNST20 0.16 -> 0.85; 26DEC04MANFAIR-MAN4 0.16 -> 0.86; 26DEC04SHSURICE-SHSU14 0.13 -> 0.89; 26DEC04QUINIONA-QUIN13 0.1 -> 0.92; 26DEC04HARVDUKE-DUKE40 0.29 -> 0.72; 26DEC04WAGHP-HP36 0.25 -> 0.76; 26DEC04BRWNBRY-BRY10 0.25 -> 0.77; 26DEC04KSUHALL-KSU2 0.23 -> 0.78; 26DEC04CONNILL-CONN8 0.17 -> 0.85; 26DEC04CLMBNHC-NHC7 0.1 -> 0.92 |
| 753 | APa | dec04_hp | 6 | 26DEC04KSUHALL-KSU2 0.23 -> 0.78; 26DEC04CONNILL-CONN5 0.23 -> 0.78; 26DEC04SHUMRST-SHU8 0.22 -> 0.79 (miss); 26DEC04BRADUNT-BRAD3 0.19 -> 0.84; 26DEC04SHSURICE-SHSU14 0.13 -> 0.89; 26DEC04CLMBNHC-CLMB23 0.1 -> 0.92 |
| 771 | BAa | dec08_hp | 3 | 26DEC08EVANBALL-EVAN6 0.24 -> 0.77 (miss); 26DEC08COOKUVA-UVA46 0.21 -> 0.8; 26DEC08MEDEP-DEP41 0.22 -> 0.79 |
| 772 | BBa | dec08_hp | 14 | 26DEC08IUINKSU-KSU28 0.18 -> 0.83; 26DEC08SUUWASH-WASH32 0.18 -> 0.84; 26DEC08NEOMTTU-TTU45 0.19 -> 0.82; 26DEC08NDSUIDHO-NDSU11 0.17 -> 0.84; 26DEC08BRYUK-UK41 0.16 -> 0.85; 26DEC08UGADUKE-DUKE26 0.14 -> 0.87; 26DEC08COLGSYR-SYR27 0.13 -> 0.88; 26DEC08PREETSU-PRE7 0.13 -> 0.89; 26DEC08FAIRPROV-PROV40 0.12 -> 0.9; 26DEC08BUCKUMBC-BUCK12 0.11 -> 0.9; 26DEC08BELUAB-UAB22 0.1 -> 0.91; 26DEC08PURWIS-PUR13 0.1 -> 0.91; 26DEC08COOKUVA-UVA51 0.1 -> 0.92; 26DEC08MERASU-ASU37 0.09 -> 0.93 |
| 773 | BCb | dec08_hp | 19 | 26DEC08EVANBALL-EVAN11 0.13 -> 0.88; 26DEC08MEDEP-DEP47 0.1 -> 0.91; 26DEC08OAKARK-ARK43 0.09 -> 0.92; 26DEC08HOFCLMB-HOF12 0.08 -> 0.93; 26DEC08USCUSD-USC28 0.08 -> 0.93; 26DEC08BUJOES-BU7 0.08 -> 0.93; 26DEC08MORGGMU-GMU48 0.08 -> 0.93; 26DEC08ILLMINN-MINN6 0.07 -> 0.94; 26DEC08HOUALA-ALA6 0.08 -> 0.94; 26DEC08LASMONM-MONM19 0.08 -> 0.94; 26DEC08LBSUSJSU-SJSU26 0.07 -> 0.94; 26DEC08NEBPSU-PSU9 0.09 -> 0.94; 26DEC08LMDMAN-LMD12 0.09 -> 0.94; 26DEC08HAMPWAKE-WAKE42 0.09 -> 0.94 (miss); 26DEC08SDAKMONT-MONT22 0.09 -> 0.94; 26DEC08MILWSDST-MILW12 0.09 -> 0.94; 26DEC08DENUMKC-UMKC19 0.09 -> 0.94; 26DEC08COOKUVA-UVA46 0.21 -> 0.8; 26DEC08NEOMTTU-TTU45 0.19 -> 0.82 |
| 774 | BFa | dec08_hp | 7 | 26DEC08WAGSJU-SJU46 0.29 -> 0.72; 26DEC08GBBRAD-GB6 0.28 -> 0.75 (miss); 26DEC08COLGSYR-SYR23 0.21 -> 0.8 (miss); 26DEC08JKSTTEX-TEX52 0.21 -> 0.8; 26DEC08NWSTGC-GC36 0.19 -> 0.83; 26DEC08ALSTTCU-TCU46 0.18 -> 0.85; 26DEC08IUINKSU-KSU28 0.18 -> 0.83 |
| 775 | BGa | dec08_hp | 22 | 26DEC08PURWIS-WIS20 0.09 -> 0.94; 26DEC08COLGSYR-SYR23 0.22 -> 0.8 (miss); 26DEC08SUUWASH-WASH32 0.17 -> 0.84; 26DEC08NDSUIDHO-NDSU11 0.17 -> 0.84; 26DEC08BRYUK-UK41 0.16 -> 0.85; 26DEC08UGADUKE-DUKE26 0.14 -> 0.87; 26DEC08EVANBALL-EVAN11 0.13 -> 0.88; 26DEC08MEDEP-DEP47 0.1 -> 0.91; 26DEC08BELUAB-UAB22 0.1 -> 0.92; 26DEC08OAKARK-ARK43 0.09 -> 0.92; 26DEC08MERASU-ASU37 0.09 -> 0.93; 26DEC08USCUSD-USC28 0.08 -> 0.93; 26DEC08BUJOES-BU7 0.08 -> 0.93; 26DEC08HAMPWAKE-WAKE42 0.09 -> 0.94 (miss); 26DEC08ILLMINN-MINN6 0.07 -> 0.94; 26DEC08HOFCLMB-HOF12 0.08 -> 0.94; 26DEC08HOUALA-ALA6 0.07 -> 0.95; 26DEC08MORGGMU-GMU48 0.08 -> 0.94; 26DEC08LASMONM-MONM19 0.08 -> 0.94; 26DEC08LBSUSJSU-SJSU26 0.07 -> 0.94; 26DEC08NEBPSU-PSU9 0.09 -> 0.94; 26DEC08LMDMAN-LMD12 0.09 -> 0.94 |
| 776 | CBa | dec08_hp | 13 | 26DEC08NDSUIDHO-NDSU16 0.09 -> 0.93; 26DEC08GBBRAD-GB11 0.15 -> 0.86; 26DEC08NWSTGC-GC41 0.11 -> 0.91; 26DEC08JKSTTEX-TEX57 0.09 -> 0.94; 26DEC08PREETSU-ETSU23 0.09 -> 0.94; 26DEC08UGADUKE-DUKE30 0.09 -> 0.94; 26DEC08BINGDSU-DSU13 0.16 -> 0.86 (miss); 26DEC08LMDMAN-LMD7 0.17 -> 0.84; 26DEC08NEBPSU-PSU9 0.09 -> 0.93; 26DEC08HOFCLMB-HOF12 0.09 -> 0.93; 26DEC08MEDEP-DEP47 0.1 -> 0.92; 26DEC08BELUAB-UAB22 0.1 -> 0.92; 26DEC08MERASU-ASU37 0.09 -> 0.92 |
| 777 | CCa | dec08_hp | 14 | 26DEC08MEDEP-DEP46 0.1 -> 0.92; 26DEC08BUJOES-BU8 0.07 -> 0.97; 26DEC08NEBPSU-PSU5 0.15 -> 0.86; 26DEC08HOFCLMB-HOF7 0.15 -> 0.86 (miss); 26DEC08ALSTTCU-TCU48 0.12 -> 0.9; 26DEC08NDSUIDHO-NDSU16 0.09 -> 0.94; 26DEC08COOKUVA-UVA51 0.11 -> 0.91; 26DEC08COLGSYR-SYR27 0.13 -> 0.88; 26DEC08NWSTGC-GC41 0.11 -> 0.91; 26DEC08OAKARK-ARK43 0.1 -> 0.92; 26DEC08MILWSDST-MILW12 0.08 -> 0.93; 26DEC08USCUSD-USC28 0.08 -> 0.94; 26DEC08LASMONM-MONM19 0.07 -> 0.94; 26DEC08HAMPWAKE-WAKE42 0.08 -> 0.94 (miss) |
| 778 | DAa | dec08_hp | 15 | 26DEC08QUCCSU-QUC2 0.13 -> 0.89; 26DEC08UTRGVTXST-UTRGV4 0.1 -> 0.93; 26DEC08NDSUIDHO-NDSU16 0.09 -> 0.94; 26DEC08NWSTGC-GC41 0.11 -> 0.91; 26DEC08MEDEP-DEP46 0.1 -> 0.92; 26DEC08UGADUKE-DUKE30 0.09 -> 0.94; 26DEC08JKSTTEX-TEX57 0.09 -> 0.94; 26DEC08SDAKMONT-MONT22 0.09 -> 0.94; 26DEC08NEBPSU-PSU5 0.15 -> 0.86; 26DEC08BINGDSU-DSU13 0.16 -> 0.86 (miss); 26DEC08GBBRAD-GB11 0.15 -> 0.86; 26DEC08SUUWASH-WASH32 0.17 -> 0.84; 26DEC08ALSTTCU-TCU48 0.12 -> 0.9; 26DEC08PURWIS-PUR13 0.1 -> 0.91; 26DEC08LBSUSJSU-SJSU26 0.07 -> 0.94 |
| 782 | QBa | dec08_hp | 2 | 26DEC08SUUWASH-WASH37 0.11 -> 0.9; 26DEC08NDSUIDHO-NDSU11 0.16 -> 0.85 |

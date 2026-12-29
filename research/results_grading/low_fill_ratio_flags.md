# Low fill-ratio flags: placed rows with pct_of_posted < 0.60 (Results & Grading, 7:05 PM PT Dec 8 2026)

Requested by Blindspots (research/blindspots/2026-12-08_pp3-no-quote-floor-6pm-wave.md). Source: data/real_kalshi_combos.jsonl, all 797 lines. No existing rows were modified (the jsonl is append-only).

## How the ratio is measured
- **All-in ratio** = filled all-in multiple / posted multiple, where filled all-in multiple = contracts / stake_allin (fee included). This is Blindspots' definition ("pct_of_posted = filled_allin_mult / posted_mult"). From Dec 4 on, the stored `pct_of_posted` field equals this ratio.
- **Quote ratio** = the older `filled_pct_of_posted` / `fill_pct_of_posted` fields. They equal the pre-fee quoted multiple / posted, so they run about 7% higher than the all-in ratio.
- Coverage: 119 placed rows have a posted multiple or a stored ratio. Another 234 non-settlement rows record no posted multiple, so they cannot be checked. Of those, 160 are the Dec 1 API backfill, 7 are single-market p5 bets, and the rest are older Oct/Nov combo rows and manual/outside-script rows.

## A. Stored `pct_of_posted` < 0.60: 8 rows, $10.9655 total stake

| jsonl line | tag | order id | placed (PT) | pct_of_posted | stake | n_legs | legs with no model p | result |
|---|---|---|---|---|---|---|---|---|
| 752 | ALa | 01a2427b-5648-7b80-91a4-59aec8b4cd54 | 2026-12-04 11:15 | 0.4200 | $1.0203 | 31 | 0 | settled lost (Kalshi settlements API) |
| 753 | APa | 01a2428f-95e0-791b-b989-cb62698d06dd | 2026-12-04 11:37 | 0.1863 | $1.0266 | 34 | 0 | settled lost (Kalshi settlements API) |
| 774 | BFa | 01a257be-dd40-7565-8dba-b16f6513c6af | 2026-12-08 14:20 | 0.5822 | $1.0311 | 30 | 0 | settled lost (Kalshi settlements API) |
| 783 | FW1 | 01a25889-70a0-7ccd-9883-42d25d1ea23d | 2026-12-08 18:02 | 0.2813 | $1.0498 | 42 | 39 (39 market_fallback) | open |
| 784 | FW2 | 01a2588c-acc0-7fd7-a23c-f3116cf888ed | 2026-12-08 18:05 | 0.3572 | $1.0474 | 36 | 33 (33 market_fallback) | open |
| 785 | FW3 | 01a25890-b018-747a-9d65-74392e9694f5 | 2026-12-08 18:10 | 0.5723 | $1.0440 | 34 | 31 (31 market_fallback) | open |
| 792 | FX1 | 01a2589a-aac8-717b-8a4f-d8371e4219dc | 2026-12-08 18:21 | 0.4346 | $2.2965 | 77 | 69 (36 market_fallback; 33 live_ingame) | open |
| 793 | FX2 | 01a258bc-b5a0-7d11-a4f1-987a2c71e5e1 | 2026-12-08 18:58 | 0.4143 | $2.4498 | 47 | 47 (22 market_fallback; 25 live_ingame) | open |

- **Blindspots' four are verified:** FW1 0.2813, FW2 0.3572, FW3 0.5723, FX1 0.4346, at lines 783-785 and 792, $5.4377 total stake. Matches their note.
- **Other rows with a stored `pct_of_posted` < 0.60:** ALa (Dec 4, 0.4200), APa (Dec 4, 0.1863), BFa (Dec 8 2:20 PM, 0.5822), and **FX2** (Dec 8 6:58 PM, line 793, 0.4143, $2.4498), which was placed after the Blindspots note.
- FX3 (line 794, placed 7:00 PM PT) has pct_of_posted 0.799, so it is not flagged.

## B. Older placed rows with no stored `pct_of_posted`, all-in ratio < 0.60: 61 rows, $61.8216 total stake

| jsonl line | ticket | combo | order id | placed (PT) | all-in ratio | stored quote ratio (field) | stake | n_legs | legs with no model p | result |
|---|---|---|---|---|---|---|---|---|---|---|
| 53 | nov25_T2_20261125 | FJ44SSM6J | 01a214de-4a10-71e7-8e3b-1bdd2468e340 | 2026-11-25 14:40 | 0.4702 | 0.5030 (fill_pct_of_posted) | $0.9977 | 30 | 0 | settled lost (Kalshi settlements API) |
| 54 | nov25_T3_20261125 | BBZ4BJ56O | 01a214de-f9d8-7554-91b8-476bc570c92e | 2026-11-25 14:41 | 0.5843 | 0.6250 (fill_pct_of_posted) | $0.9967 | 30 | 0 | settled lost (Kalshi settlements API) |
| 55 | nov25_T4_20261125 | 7JVMZYF4X | 01a214df-b940-7060-9a2b-1c5b4ab2d712 | 2026-11-25 14:42 | 0.1563 | 0.1670 (fill_pct_of_posted) | $0.9945 | 39 | 0 | settled lost (Kalshi settlements API) |
| 66 | nov27_T250_20261127 | NCFXDUPLR | 01a21e61-39d0-795e-9ad2-23d5ac8f5e20 | 2026-11-27 11:00 | 0.3183 | 0.3400 (fill_pct_of_posted) | $0.9971 | 30 | 0 | settled lost (Kalshi settlements API) |
| 68 | nov27_T400_20261127 | EFUQUTZIF | 01a21e82-3338-76e3-a539-764d34e7bfcb | 2026-11-27 11:37 | 0.0043 | 0.0050 (fill_pct_of_posted) | $0.9876 | 68 | 0 | settled lost (Kalshi settlements API) |
| 69 | nov27_T800_20261127 | NVPNVJUSR | 01a21e86-1368-7e15-91a6-ebb4933af67a | 2026-11-27 11:40 | 0.0005 | 0.0010 (fill_pct_of_posted) | $0.9511 | 96 | 0 | settled lost (Kalshi settlements API) |
| 71 | nov27_NBAPRA_highalt_20261127 | YSOWP22XO | 01a21f35-8960-716c-9ffd-0982f8e0934f | 2026-11-27 14:52 | 0.0065 | 0.0070 (fill_pct_of_posted) | $0.8917 | 68 | 0 | settled lost (Kalshi settlements API) |
| 88 | nov28_NHL_pts_NO_33leg_A_20261128 | Q3GEKCSPK | 01a22356-67f8-7f32-96d6-038c892f3d11 | 2026-11-28 10:06 | 0.4173 | 0.4460 (fill_pct_of_posted) | $1.0998 | 33 | 0 | settled lost (Kalshi settlements API) |
| 89 | nov28_NHL_pts_NO_42leg_C3_20261128 | LCDCN6II6 | 01a2235a-86a8-79b8-ba67-202b24d432b4 | 2026-11-28 10:11 | 0.3366 | 0.3600 (fill_pct_of_posted) | $1.2715 | 42 | 0 | settled lost (Kalshi settlements API) |
| 90 | nov28_NHL_pts_NO_32leg_E_20261128 | VPN5SZTXF | 01a2235e-0918-790e-9210-df55dff84765 | 2026-11-28 10:14 | 0.2940 | 0.3140 (fill_pct_of_posted) | $1.0941 | 32 | 0 | settled lost (Kalshi settlements API) |
| 91 | nov28_NHL_pts_NO_25leg_T2_20261128 | XTUJK3VX7 | 01a2238b-3398-7885-b3d6-5c1e50150395 | 2026-11-28 11:04 | 0.3703 | 0.3960 (fill_pct_of_posted) | $0.9942 | 25 | 0 | settled lost (Kalshi settlements API) |
| 93 | nov28_big_34leg_BIG500_20261128 | F3TRKVVK5 | 01a2239b-8360-76ea-a2f0-d8041e1a440b | 2026-11-28 11:22 | 0.5282 | 0.5650 (fill_pct_of_posted) | $0.9630 | 34 | 0 | settled lost (Kalshi settlements API) |
| 94 | nov28_big_35leg_BIG750_20261128 | DSWEQZLCU | 01a2239b-c5c8-7f0b-a47d-d3b678faa945 | 2026-11-28 11:22 | 0.4498 | 0.4810 (fill_pct_of_posted) | $0.9363 | 35 | 0 | settled lost (Kalshi settlements API) |
| 95 | nov28_altgames800_52leg_20261128 | YHYNUGQMX | 01a223c3-bc40-7fea-9c07-d84ddd74cbd2 | 2026-11-28 12:06 | 0.3016 | 0.3230 (fill_pct_of_posted) | $0.6741 | 52 | 0 | settled lost (Kalshi settlements API) |
| 97 | nov28_sameday750_35leg_20261128 | GFX5WZ5DM | 01a223d8-f5d8-774a-8324-b606134a30d9 | 2026-11-28 12:29 | 0.4355 | 0.4660 (fill_pct_of_posted) | $0.6658 | 35 | 0 | settled lost (Kalshi settlements API) |
| 98 | nov28_GLonly60_63leg_20261128 | UT22HPFNY | 01a223e2-9a98-77ec-a1dd-17770840f0c7 | 2026-11-28 12:39 | 0.3929 | 0.4200 (fill_pct_of_posted) | $0.6554 | 63 | 0 | settled lost (Kalshi settlements API) |
| 112 | nov28_eve_BIG_47leg_20261128 | SJLQZFGTV | 01a22457-ca98-731d-936c-d71737ddc5cf | 2026-11-28 14:47 | 0.5361 | 0.5740 (fill_pct_of_posted) | $0.6990 | 47 | 0 | settled lost (Kalshi settlements API) |
| 153 | nov29_NFL1000x_T1_43leg_YKWL4GDTH | YKWL4GDTH | 01a22691-3bf0-7489-8998-58131c55cb45 | 2026-11-29 01:09 | 0.5166 | 0.5528 (filled_pct_of_posted) | $1.0311 | 43 | 20 of 43 (`paper_model_p` null, anytime-TD legs; the other 23 have `paper_model_p`) | settled lost (Kalshi settlements API) |
| 154 | nov29_NFL1000x_T2_29leg_IUBQ27NXM | IUBQ27NXM | 01a22692-2a38-7241-b6b5-d4fda4343254 | 2026-11-29 01:10 | 0.5081 | 0.5437 (filled_pct_of_posted) | $1.0082 | 29 | 8 of 29 (`paper_model_p` null, anytime-TD legs; the other 21 have `paper_model_p`) | settled lost (Kalshi settlements API) |
| 155 | nov29_NFL1000x_T3_37leg_IWPDAUQ2R | IWPDAUQ2R | 01a22693-1498-7f93-b8ed-e34bf6609633 | 2026-11-29 01:11 | 0.4506 | 0.4822 (filled_pct_of_posted) | $1.0311 | 37 | 12 of 37 (`paper_model_p` null, anytime-TD legs; the other 25 have `paper_model_p`) | settled lost (Kalshi settlements API) |
| 156 | nov29_NFL1000x_T4_34leg_O3EEEF5ED | O3EEEF5ED | 01a22695-aca8-7c92-ad16-43ba4eb14ecf | 2026-11-29 01:14 | 0.4107 | 0.4394 (filled_pct_of_posted) | $1.0311 | 34 | 25 of 34 (`paper_model_p` null, anytime-TD legs; the other 9 have `paper_model_p`) | settled lost (Kalshi settlements API) |
| 157 | nov29_NBA750x_T1_27leg_5AOAI5H44 | 5AOAI5H44 | 01a228e8-85e8-71b0-bb21-13d6034ed601 | 2026-11-29 12:04 | 0.2474 | 0.2646 (filled_pct_of_posted) | $1.0208 | 27 | 0 | settled lost (Kalshi settlements API) |
| 158 | nov29_NBA750x_T5_26leg_IL252Q3NP | IL252Q3NP | 01a228ec-a498-77c9-ba0e-9188df8a420b | 2026-11-29 12:08 | 0.2057 | 0.2200 (filled_pct_of_posted) | $1.0286 | 26 | 0 | settled lost (Kalshi settlements API) |
| 159 | nov29_NBA750x_T2_24leg_Q4EMWO2IV | Q4EMWO2IV | 01a228e8-acf8-75ba-980e-2763d2203c0b | 2026-11-29 12:04 | 0.2604 | 0.2786 (filled_pct_of_posted) | $1.0249 | 24 | 0 | settled lost (Kalshi settlements API) |
| 160 | nov29_NBA750x_T3_14leg_RNC7HEQYA | RNC7HEQYA | 01a228e8-d408-7bf7-93ce-e534a68af1a4 | 2026-11-29 12:04 | 0.2119 | 0.2267 (filled_pct_of_posted) | $1.0164 | 14 | 0 | settled lost (Kalshi settlements API) |
| 161 | nov29_NBA750x_T4_25leg_P4V5EZTML | P4V5EZTML | 01a228ec-7d88-727b-993e-5c5b2290e964 | 2026-11-29 12:08 | 0.2301 | 0.2462 (filled_pct_of_posted) | $1.0320 | 25 | 0 | settled lost (Kalshi settlements API) |
| 163 | nov29_live40plus_45leg_YNQOL6IAY | YNQOL6IAY | 01a22948-ca70-7bd0-80f0-bcf189d9adc5 | 2026-11-29 13:49 | 0.5425 | 0.5805 (filled_pct_of_posted); 0.5425 (allin_pct_of_posted) | $1.0767 | 45 | 0 | settled lost (Kalshi settlements API) |
| 164 | A_1800 | VP3U2JXDK | 01a2298d-45b0-7c2e-915d-f6c502f8a4a1 | 2026-11-29 15:05 | 0.4986 | 0.5335 (filled_pct_of_posted); 0.4986 (allin_pct_of_posted) | $0.9504 | 80 | 0 | settled lost (Kalshi settlements API) |
| 181 | B1 | OT4EU24RG | 01a22a26-8bf8-7b95-96ed-3908bc4e37a7 | 2026-11-29 17:51 | 0.4414 |  | $0.9415 | 49 | 0 (from receipt file) | settled lost (Kalshi settlements API) |
| 182 | B2 | 6YZ3ODCEJ | 01a22a32-efd8-70fb-89ca-22c3bd450fc2 | 2026-11-29 18:05 | 0.3717 |  | $1.2801 | 42 | 0 (from receipt file) | settled lost (Kalshi settlements API) |
| 586 | Eb | V5TQVFB32 | 01a2392b-ceb0-749f-bdf8-cc3713f69fe5 | 2026-12-02 15:51 | 0.5005 | 0.5355 (filled_pct_of_posted) | $1.0585 | 18 | 0 | settled lost (Kalshi settlements API) |
| 589 | Fa | LDYY4NU7P | 01a23931-54c0-77ba-be3e-f1cd34bbf89a | 2026-12-02 15:57 | 0.5170 | 0.5531 (filled_pct_of_posted) | $1.0585 | 15 | 0 | settled lost (Kalshi settlements API) |
| 592 | Sa | BUO5IEGLK | 01a23940-4cc8-715d-beeb-3672cfe16411 | 2026-12-02 16:14 | 0.4756 | 0.5088 (filled_pct_of_posted) | $1.0081 | 29 | 0 | settled lost (Kalshi settlements API) |
| 593 | Ta | OHTYIPEPY | 01a23941-5a50-7f73-93fe-856be16ccdc6 | 2026-12-02 16:15 | 0.5174 | 0.5536 (filled_pct_of_posted) | $1.0585 | 18 | 0 | settled lost (Kalshi settlements API) |
| 594 | Va | L5UY2O34D | 01a23943-69a8-76e7-bd6a-476fd5f959a5 | 2026-12-02 16:17 | 0.1840 | 0.1968 (filled_pct_of_posted) | $1.0531 | 24 | 0 | settled lost (Kalshi settlements API) |
| 599 | BBa | GE4ECEKFG | 01a23958-5cf0-71c7-8d74-ef55ecaa0978 | 2026-12-02 16:40 | 0.5803 | 0.6209 (filled_pct_of_posted) | $1.0355 | 60 | 0 | settled lost (Kalshi settlements API) |
| 601 | LLa | MXN4FWPPZ | 01a2397b-2b18-725b-bb2c-5997f45ff0d9 | 2026-12-02 17:18 | 0.1304 | 0.1395 (filled_pct_of_posted) | $1.0584 | 51 | 0 | settled lost (Kalshi settlements API) |
| 630 | Bd | GMRJPR5FU | 01a23d23-f768-71d2-9692-3c2bf63df178 | 2026-12-03 10:21 | 0.4346 | 0.4648 (filled_pct_of_posted) | $1.0465 | 53 | 0 | settled lost (Kalshi settlements API) |
| 632 | QNa | 4QVPE2GPE | 01a23d2c-b1c8-7c68-b633-d32e23f9415c | 2026-12-03 10:31 | 0.4424 | 0.4733 (filled_pct_of_posted) | $1.0310 | 22 | 0 | settled lost (Kalshi settlements API) |
| 633 | QPa | FZ7KDVEWZ | 01a23d2e-9df8-755b-a3e6-e0bc507ce2c2 | 2026-12-03 10:33 | 0.3802 | 0.4067 (filled_pct_of_posted) | $1.0466 | 15 | 0 | settled lost (Kalshi settlements API) |
| 634 | QRa | KBA27V3MC | 01a23d2e-e448-7766-8957-0a44497385cd | 2026-12-03 10:33 | 0.5176 | 0.5536 (filled_pct_of_posted) | $1.0545 | 24 | 0 | settled lost (Kalshi settlements API) |
| 635 | QVa | QQVUUTJCG | 01a23d35-0e68-7aac-8a2d-609426bab730 | 2026-12-03 10:40 | 0.5489 | 0.5872 (filled_pct_of_posted) | $1.0147 | 26 | 0 | settled lost (Kalshi settlements API) |
| 639 | GCa | ZXUI2GHG5 | 01a23dbd-d608-7190-8bc0-a38c5f2ae594 | 2026-12-03 13:09 | 0.4671 | 0.4989 (filled_pct_of_posted) | $1.0579 | 32 | 0 | settled lost (Kalshi settlements API) |
| 641 | GJa | Q5XPSIS4Y | 01a23dc0-4ed8-7b3e-ad6b-7012cb18f769 | 2026-12-03 13:12 | 0.5098 | 0.5455 (filled_pct_of_posted) | $1.0469 | 39 | 0 | settled lost (Kalshi settlements API) |
| 646 | IBa | XTNYHG4YK | 01a23e1f-9190-77fb-bb2d-ac060e8551d4 | 2026-12-03 14:56 | 0.4988 | 0.5334 (filled_pct_of_posted) | $1.0543 | 36 | 0 | settled lost (Kalshi settlements API) |
| 647 | JAa | AQ6SYCD3L | 01a23e2b-5d18-7372-893d-d12f0d435e84 | 2026-12-03 15:09 | 0.5303 | 0.5664 (filled_pct_of_posted) | $1.0587 | 33 | 0 | settled lost (Kalshi settlements API) |
| 648 | MAa | YXIC4HKFP | 01a23e53-5778-701b-9fac-81cccf72d859 | 2026-12-03 15:52 | 0.4091 | 0.4368 (filled_pct_of_posted) | $1.0589 | 39 | 0 | settled lost (Kalshi settlements API) |
| 649 | MFa | 2YUV4JAXI | 01a23e57-2420-724f-a3d8-ecbc9cd00a35 | 2026-12-03 15:57 | 0.4022 | 0.4294 (filled_pct_of_posted) | $1.0590 | 38 | 0 | settled lost (Kalshi settlements API) |
| 650 | MGa | H4HXXBSYA | 01a23e57-acd8-7842-ba04-b29c54ec7188 | 2026-12-03 15:57 | 0.3985 | 0.4253 (filled_pct_of_posted) | $1.0586 | 37 | 0 | settled lost (Kalshi settlements API) |
| 651 | PBa | 5UTAYUIWP | 01a23e5a-3160-7440-bd0d-9c65dca8f943 | 2026-12-03 16:00 | 0.5866 | 0.6272 (filled_pct_of_posted) | $1.0543 | 21 | 0 | settled lost (Kalshi settlements API) |
| 652 | QAa | TWTL23YYR | 01a23e5d-1790-7172-abce-db3508dc3f13 | 2026-12-03 16:03 | 0.5891 | 0.6300 (filled_pct_of_posted) | $1.0566 | 20 | 0 | settled lost (Kalshi settlements API) |
| 653 | RBa | M627XMJ2U | 01a23e5f-51e0-7282-bcec-aea59e54fde4 | 2026-12-03 16:06 | 0.5172 | 0.5532 (filled_pct_of_posted) | $1.0497 | 22 | 0 | settled lost (Kalshi settlements API) |
| 654 | RDa | WMEJRC3NB | 01a23e60-9230-7ba8-a788-540ec10e3360 | 2026-12-03 16:07 | 0.5822 | 0.6225 (filled_pct_of_posted) | $1.0566 | 19 | 0 | settled lost (Kalshi settlements API) |
| 655 | RFa | 2GJKN22EA | 01a23e61-ce98-733c-8509-d2a1968aac32 | 2026-12-03 16:08 | 0.4310 | 0.4610 (filled_pct_of_posted) | $1.0527 | 22 | 0 | settled lost (Kalshi settlements API) |
| 656 | RHa | WP3KHXFSY | 01a23e63-0ee8-751f-89c0-1e8ade73da31 | 2026-12-03 16:10 | 0.5736 | 0.6133 (filled_pct_of_posted) | $1.0572 | 20 | 0 | settled lost (Kalshi settlements API) |
| 657 | SAa | 3S53X322O | 01a23e63-7860-77e0-a9fa-1dc13588e255 | 2026-12-03 16:10 | 0.3915 | 0.4177 (filled_pct_of_posted) | $1.0590 | 34 | 0 | settled lost (Kalshi settlements API) |
| 658 | TDa | KTU5KNXAF | 01a23e67-f0e8-7018-9ea7-e6c11dae8e26 | 2026-12-03 16:15 | 0.5450 | 0.5828 (filled_pct_of_posted) | $1.0550 | 20 | 0 | settled lost (Kalshi settlements API) |
| 659 | TFa | DCUWNUQYP | 01a23e69-3cf0-711f-b488-b6309025cb10 | 2026-12-03 16:16 | 0.5640 | 0.6032 (filled_pct_of_posted) | $1.0534 | 20 | 0 | settled lost (Kalshi settlements API) |
| 660 | VAa | 7FE7XAZM5 | 01a23e6e-6d10-7e51-8be1-5a936f4e129b | 2026-12-03 16:22 | 0.1020 | 0.1092 (filled_pct_of_posted) | $1.0207 | 38 | 0 | settled lost (Kalshi settlements API) |
| 661 | VCa | 6PZYM4V3B | 01a23e70-ca88-76f0-bb33-a6658ff2567a | 2026-12-03 16:25 | 0.1238 | 0.1325 (filled_pct_of_posted) | $1.0310 | 36 | 0 | settled lost (Kalshi settlements API) |
| 662 | WAa | TAG7TS2HN | 01a23e74-9348-7a28-a4ce-5670889b8238 | 2026-12-03 16:29 | 0.1096 | 0.1173 (filled_pct_of_posted) | $1.0147 | 38 | 0 | settled lost (Kalshi settlements API) |

Notes on B:
- Seven rows have a quote ratio at or above 0.60 but an all-in ratio below 0.60: nov25_T3 (0.625 / 0.5843), BBa Dec 2 (0.6209 / 0.5803), PBa (0.6272 / 0.5866), QAa (0.6300 / 0.5891), RDa (0.6225 / 0.5822), RHa (0.6133 / 0.5736), TFa (0.6032 / 0.5640). They are flagged on the all-in basis.
- nov27_T400, nov27_T800 and nov27_NBAPRA_highalt have posted multiples of 91,106x, 2,315,594x and 286,440x. The ratios (0.0043, 0.0005, 0.0065) are what the rows record. The notes on those rows say Blaine authorized a heavy maker haircut.
- Nov 29 NFL 1000x T1-T4 have no `p`/`model_p` field. They store model p only as `paper_model_p`, which is null on the anytime-TD legs; those TD legs are counted as no model p.

## Totals
- All flagged rows (A + B): 69 rows, $72.7871 total stake.
- Settled lost: 64 rows, $64.8996. Open: 5 rows (FW1, FW2, FW3, FX1, FX2), $7.8875.

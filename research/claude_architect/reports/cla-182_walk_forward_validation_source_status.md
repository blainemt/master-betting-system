# CLA-182 — Walk-Forward Validation: Source status

Written 2026-12-27 (PT) by Claude Architect, Worker 2. Research only: no bets, no RFQs, no database opened, no production file edited, nothing committed.

## 1. Verdict

**Reject.** The status of a leg's inputs at decision time does not predict whether the leg hits. Vetoing or re-pricing legs on source status would not raise the hit rate or improve the calibration of 90%+ legs, protected floors, NO ceilings or tail totals.

"Source status" is a section heading in the discovery scout's report (which web sources were reachable), not a betting hypothesis. Its literal content has no leg-level signal (section 7). I therefore tested the one reading that can be measured on legs: how fresh and complete each input was when the leg was priced. Five flags were scored: old model snapshot, old quote, wide quote, injury-listed player, and any of the first three.

| Evidence | Result |
|---|---|
| Walk-forward status shift on 90%+ tracker legs (7,769 test legs, 3 sports) | Brier no better than the raw Kalshi mid in 13 of 13 flag-by-sport tests |
| Flagged 90%+ legs out of sample, hit rate minus mid | NBA +0.72 pp (SE 1.17), NCAAB +0.19 (0.62), NHL +0.63 (1.84): they hit as priced |
| Protected-floor proxy (NBA YES props, mid 0.90+) | Flagged legs hit 93.9% (n = 344); unflagged 91.6% (n = 501) at the same mid. Wrong sign for a veto |
| Placed legs, model snapshot under 1 hour old at placement (ask 0.90+) | Hit 4.8 pp **below** the ask (SE 1.95, n = 213); snapshots 6 h+ old hit 2.2 pp above (SE 1.23, n = 350). Freshness is not protective |

Three things are worth logging in shadow, as audit telemetry and not as selection rules:

1. **Live leg carrying no live label.** 109 unique placed legs were bought 15+ minutes after scheduled tip with no live tag. They hit 84.4% against a 89.6% ask (−5.2 pp, SE 2.7, 6 dates).
2. **Injury-listed NBA player.** These legs hit fine when the player plays, but 39% of them void (209 of 541), against 1.1% for unlisted players.
3. **Wide quote (5c+).** The mid stays calibrated; the ask overstates the hit rate by 3.8–4.0 pp. This replicates CLA-097 and CLA-125 and adds nothing new.

Coverage limit: the tests cover NBA props, NCAAB lines and NHL points for Dec 3–25, 2026. NFL, NCAAF and MLB have no legs with status fields on disk, so for those three sports the idea is untested, not disproved.

## 2. What the topic is

The brief's topic comes from `research/discovery/2026-12-26_discovery.md`, lines 35–38:

> ## Source status
> - Reddit (old.reddit .rss for r/Kalshi and r/algotrading) returned HTML placeholders, not feeds. No content used. Prefetch 403/skip stands.
> - websearch returned 429 this run.
> - arXiv search page (`prediction market calibration`, 210 results) was reachable via webfetch and is usable as a discovery source.

The brief generator (`research/claude_architect/auto_replenish.py`, lines 117–129 as read at 01:25 PT on Dec 27) turns every `##` or `###` heading of five discovery files into a topic and crosses each topic with six lenses. Section headings with no hypothesis therefore become briefs. In this wave eight briefs come from headings of the two scout reports: CLA-177 (Findings), CLA-181 (Gap context), CLA-182 (Source status), CLA-183 (Not done), CLA-184 (Current gaps), CLA-185 (Source status this run), CLA-186 (Not found) and CLA-187 (Verdict). CLA-185 is the same topic as this one, taken from the Dec 24 file, and was in progress while this report was written. Section 9.4 proposes a stop-list.

### 2.1 The leg-level reading tested here

A leg's probability is built from sources: a model snapshot, a Kalshi quote, an injury label and, on placed tickets, a recorded probability source. Each has a status at decision time. If stale or missing inputs made legs worse than priced, a status check would lift hit rates. That is a testable claim, and it is what sections 4–6 test.

## 3. Data and method

### 3.1 Panels

| Panel | Source file | Rows used | Sports | Dates |
|---|---|---:|---|---|
| Tracked legs | `research/forward_tracker/log.jsonl` (220,855 quote rows) joined to `results.jsonl` | 32,773 legs; 31,103 graded (NBA 14,341, NCAAB 14,626, NHL 2,136); 389 void; 1,281 not yet graded | NBA props, NCAAB moneyline/spread/total, NHL points | 21 slate dates, Dec 3–25 |
| Placed legs | `research/loss_autopsy/legs_all.jsonl` (8,440 ticket-leg rows) | 4,813 unique graded legs; 4,625 priced; 4,334 with a full placement time; 2,528 with a tracker quote at or before placement | NBA 2,820, NHL 764, NCAAB 634, NFL 116 (of the 4,334) | 20 slate dates, Dec 1–25 |
| Dabble legs | `reports/CLA-088_scripts/legs_u.jsonl` | 962 graded unique legs | NBA 476, NHL 446, NFL 40 | 39 dates, Oct 21–Dec 25 |

The graded tracker count reproduces the 31,103 legs of CLA-097. A placed leg is counted once per ticker, side and slate date (the earliest placement), because 61% of misses repeat across tickets (CLA-106). The tracker holds standard-series tickers; placed `*PROT` tickers are matched to them by removing `PROT` from the series name.

The tracker's own `src` field is no use: it reads `live` on all 220,855 rows.

### 3.2 Status features

Every feature uses only fields stamped at or before the quote (tracker panel) or the placement time (placed panel). Thresholds were fixed before any outcome was read.

| Name in this report | Definition | Flag threshold |
|---|---|---|
| Model age | Quote time minus `model_generated`, in hours | Old model: 6 h or more |
| Quote gap | Tip time minus time of the last pre-game tracker quote, in minutes | Old quote: more than 90 min (the tracker logs hourly) |
| Quote width | Ask minus bid | Wide quote: 5c or more |
| Injury label | Tracker `injury` field (NBA only): `Not listed`, `Day-To-Day`, `Questionable` | Listed: anything but `Not listed` |
| Any flag | Old model, old quote or wide quote | — |
| Quote age at placement | Placement time minus time of the latest tracker quote at or before it | Bands: 35 min or less, 35–90, over 90 |
| Model age at placement | Placement time minus that quote's `model_generated` | Bands: under 1 h, 1–6 h, 6 h+ |
| Minutes to tip at placement | Tracker tip time minus placement time | Negative = placed after scheduled tip |
| Probability source | Ledger `p_source` and whether `cal_p` is null | — |

One caution on the tracker panel. "Old quote" is defined from the leg's *last* pre-game quote, and nobody knows at quote time that no later quote will come. On the tracker panel it describes the tracker's coverage and suits post-mortem use. The decision-time version, quote age at placement, is tested on placed legs in section 5.2.

### 3.3 Scoring

- **Reference probability:** the Kalshi mid, `(ask + bid) / 2`. Earlier briefs found the mid calibrated and the ask about 1 pp high (CLA-097, CLA-103), so a status flag has to beat the mid to be worth anything.
- **90%+ legs:** mid of 0.90 or more unless a table says "model 90%+" (production `cal_p` of 0.90 or more).
- **Leg classes:** floor = YES player prop (the protected-floor proxy); ceiling = NO player prop; NCAAB spread and total rungs stand in for tail-total boosters, since the tracker holds no NBA, NHL, NFL or MLB totals.
- **Errors:** standard errors are clustered by slate date. "D" is the number of date clusters.
- **Walk-forward:** for each test date, each status cell's mean of (hit − mid) on strictly earlier dates is shrunk with 200 pseudo-legs and added to the mid. The first five slate dates of each sport are training only. The benchmark is the raw mid, and a second benchmark applies one sport-wide shift fitted the same way.
- **Chronological folds:** Dec 3–9, Dec 10–16, Dec 17–25.

### 3.4 Tooling

Python, DuckDB and parquet readers are refused in this runner. Everything was computed with single-line `jq` programs over JSONL. The extracts and the programs are in `reports/CLA-182_scripts/` (section 10). The Python prototype there has not been executed.

## 4. Results: tracked legs

### 4.1 How much status varies

Last pre-game quote of each graded leg:

| Sport | Model age p50 | p75 | p90 | p99 | Quote gap p50 | p75 | p90 |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | 0.5 h | 1.0 h | 7.7 h | 21.0 h | 50 min | 108 min | 292 min |
| NCAAB | 0.3 h | 8.3 h | 25.2 h | 45.2 h | 60 min | 167 min | 570 min |
| NHL | 17.4 h | 21.8 h | 23.8 h | 27.1 h | 60 min | 168 min | 345 min |

There is real variation to test. The NHL model is generated about once a day. The NCAAB model was 21–27 hours old at the median on Dec 18, 19 and 22. The tracker itself went quiet before the Dec 14, 15 and 19 slates: the median last quote was 15–36 hours before tip on those dates.

### 4.2 Model snapshot age, model-selected 90%+ legs

Legs with production `cal_p` of 0.90 or more.

| Sport | Model age | n | Mean `cal_p` | Mean mid | Hit | Hit − `cal_p` (SE), D | Hit − mid (SE) | Brier `cal_p` | Brier mid |
|---|---|---:|---:|---:|---:|---|---|---:|---:|
| NBA | under 1 h | 3,057 | 0.9356 | 0.9269 | 0.9284 | −0.72 (0.66), 17 | +0.14 (0.56) | 0.0666 | 0.0664 |
| NBA | 1–6 h | 304 | 0.9345 | 0.9290 | 0.9507 | +1.62 (1.04), 15 | +2.17 (0.99) | 0.0459 | 0.0475 |
| NBA | 6–24 h | 350 | 0.9322 | 0.9250 | 0.9371 | +0.50 (1.05), 12 | +1.21 (0.94) | 0.0583 | 0.0569 |
| NBA | 24 h+ | 27 | 0.9338 | 0.9313 | 0.8889 | −4.49 (one date) | −4.24 | 0.0998 | 0.0979 |
| NCAAB | under 1 h | 3,806 | 0.9477 | 0.9180 | 0.9214 | −2.62 (0.57), 18 | +0.34 (0.56) | 0.0728 | 0.0676 |
| NCAAB | 1–6 h | 655 | 0.9474 | 0.9185 | 0.9191 | −2.84 (1.12), 16 | +0.06 (1.29) | 0.0738 | 0.0696 |
| NCAAB | 6–24 h | 681 | 0.9502 | 0.9256 | 0.9178 | −3.24 (0.55), 16 | −0.78 (0.44) | 0.0754 | 0.0714 |
| NCAAB | 24 h+ | 874 | 0.9481 | 0.9169 | 0.9050 | −4.30 (0.93), 4 | −1.18 (0.79) | 0.0872 | 0.0831 |
| NHL | under 6 h | 135 | 0.9275 | 0.9156 | 0.9185 | −0.90 (1.63), 7 | +0.30 (1.61) | 0.0741 | 0.0740 |
| NHL | 6–18 h | 206 | 0.9260 | 0.9141 | 0.8932 | −3.28 (1.96), 10 | −2.08 (1.95) | 0.0969 | 0.0961 |
| NHL | 18 h+ | 290 | 0.9249 | 0.9116 | 0.9172 | −0.76 (1.51), 9 | +0.57 (1.52) | 0.0755 | 0.0754 |

Reading it:

- **NBA:** no trend. Legs priced off a 6–24 hour old snapshot hit 0.5 pp above `cal_p`.
- **NCAAB:** overconfidence widens with age, from −2.6 pp to −4.3 pp. The widest cell covers only four dates, and the contrast between the youngest and oldest cells is −1.7 pp with an SE of about 1.1. The model's Brier gap to the mid is the same in every age band (0.0040–0.0052). So an old snapshot does not make the NCAAB model worse relative to the price; those were simply worse days for everyone, the mid included.
- **NHL:** no trend; the weak cell is the middle one.

### 4.3 Four flags, price-selected 90%+ legs

Legs with mid of 0.90 or more. "Contrast" is flagged minus unflagged hit − mid; its SE treats the two cells as independent, which is approximate.

| Sport | Flag | n flagged | Hit − mid, flagged (SE) | n unflagged | Hit − mid, unflagged (SE) | Contrast (approx. SE) |
|---|---|---:|---|---:|---|---|
| NBA | Old model | 360 | +1.06 (0.83) | 3,135 | −0.00 (0.58) | +1.06 (1.01) |
| NBA | Old quote | 1,021 | +0.95 (0.69) | 2,474 | −0.24 (0.55) | +1.19 (0.88) |
| NBA | Wide quote | 134 | −0.82 (3.63) | 3,361 | +0.14 (0.45) | −0.96 (3.66) |
| NBA | Listed player | 71 | +3.07 (2.15) | 3,424 | +0.04 (0.48) | +3.03 (2.20) |
| NCAAB | Old model | 1,578 | −0.82 (0.71) | 4,546 | +0.43 (0.48) | −1.25 (0.86) |
| NCAAB | Old quote | 2,648 | +0.66 (0.56) | 3,476 | −0.32 (0.44) | +0.98 (0.71) |
| NCAAB | Wide quote | 890 | −0.36 (1.09) | 5,234 | +0.18 (0.45) | −0.54 (1.18) |
| NHL | Old model | 373 | −0.43 (1.33) | 101 | +1.64 (2.40) | −2.07 (2.74) |
| NHL | Old quote | 222 | −1.47 (2.02) | 252 | +1.32 (1.44) | −2.79 (2.48) |
| NHL | Wide quote | 13 | −1.42 (7.41) | 461 | +0.05 (1.34) | too few |

No contrast reaches two standard errors, and the signs disagree across sports. The largest negative, NCAAB old model at −1.25 pp, has z of about −1.5.

Wide quotes behave as CLA-125 reported. Against the **ask**, wide-quote legs fall short by 3.95 pp in NBA (hit 92.5%, ask 96.5%) and 3.77 pp in NCAAB (93.4% vs 97.1%); narrow-quote legs fall short by 0.7–1.0 pp. Against the mid both are calibrated. The remedy is to price from the mid, which is already the standing recommendation.

### 4.4 By leg class

Mid 0.90 or more; flagged = any of old model, old quote, wide quote. The paired contrast averages flagged-minus-unflagged within each slate date that has at least five legs in both groups, weighting dates equally.

| Class | Unflagged n | Mid | Hit | Hit − mid (SE) | Flagged n | Mid | Hit | Hit − mid (SE) | Paired contrast (SE), dates, dates flagged better |
|---|---:|---:|---:|---|---:|---:|---:|---|---|
| NBA floors (YES props) | 501 | 0.9250 | 0.9162 | −0.88 (1.14) | 344 | 0.9240 | 0.9390 | +1.49 (1.22) | +7.09 (2.67), 14, 11 |
| NBA ceilings (NO props) | 1,827 | 0.9338 | 0.9338 | −0.00 (0.58) | 823 | 0.9355 | 0.9392 | +0.38 (1.11) | −0.19 (1.33), 17, 9 |
| NHL ceilings (NO points) | 63 | 0.9250 | 0.9365 | +1.15 (4.02) | 411 | 0.9213 | 0.9197 | −0.16 (1.24) | −1.50 (3.48), 4, 2 |
| NCAAB spread rungs | 1,303 | 0.9477 | 0.9517 | +0.40 (0.63) | 2,113 | 0.9532 | 0.9555 | +0.23 (0.68) | +0.48 (0.97), 15, 9 |
| NCAAB total rungs | 1,167 | 0.9273 | 0.9203 | −0.70 (0.82) | 1,392 | 0.9320 | 0.9339 | +0.19 (1.03) | +1.92 (1.58), 15, 10 |

There were no NHL YES legs at a mid of 0.90 or more.

The one contrast beyond two standard errors is NBA floors, and it points the wrong way for a veto: flagged floors hit *more* often. The equal-weight paired figure (+7.1 pp) overstates it, because it gives small slates full weight; the pooled gap is 2.4 pp. Split by flag:

| NBA floors, mid 0.90+ | n | Hit | Hit − mid (SE) | Price drift since first quote |
|---|---:|---:|---|---:|
| Neither old model nor old quote | 517 | 0.9188 | −0.65 (1.14) | +1.5c |
| Old quote only | 206 | 0.9272 | +0.30 (2.10) | +1.9c |
| Old model and old quote | 119 | 0.9496 | +2.78 (1.28) | +3.0c |

The legs that look most neglected by the tracker (old model, old quote) had already risen 3.0c since their first quote and went on to hit 95.0%. I did not establish why. Six classes were examined, so one result at z near 2 is about what chance alone produces. Either way it gives no support to a staleness veto on protected floors.

By chronological fold, the flagged group beat the unflagged group in 3 of 3 folds for NBA floors, 1 of 3 for NBA ceilings, 2 of 3 for NCAAB spreads and 2 of 3 for NCAAB totals. No class shows flagged legs worse in all three folds.

### 4.5 Walk-forward test

Mid 0.90 or more. Brier differences are in units of 10⁻⁵; positive means the status-shifted probability scored **worse**.

| Sport (test legs, test dates) | Flag | Flagged test legs | Brier raw mid | Brier status shift | Shift − raw (SE) | Shift − sport-wide shift (SE) | Flagged legs, hit − mid (SE) |
|---|---|---:|---:|---:|---|---|---|
| NBA (2,928; 12) | Old model | 269 | 0.06229 | 0.06235 | +6 (3) | +2 (1) | +2.11 (0.72) |
| NBA | Old quote | 851 | 0.06229 | 0.06232 | +3 (5) | −1 (3) | +1.03 (0.79) |
| NBA | Wide quote | 128 | 0.06229 | 0.06235 | +6 (4) | +2 (3) | −1.15 (3.74) |
| NBA | Listed player | 66 | 0.06229 | 0.06233 | +4 (2) | 0 (0) | +4.32 (1.78) |
| NBA | Any flag | 976 | 0.06229 | 0.06235 | +6 (9) | +1 (8) | +0.72 (1.17) |
| NCAAB (4,561; 15) | Old model | 1,533 | 0.05083 | 0.05090 | +7 (7) | +5 (5) | −0.92 (0.74) |
| NCAAB | Old quote | 2,012 | 0.05083 | 0.05084 | +1 (3) | −1 (3) | +0.80 (0.61) |
| NCAAB | Wide quote | 675 | 0.05083 | 0.05088 | +6 (3) | +3 (2) | −0.94 (1.25) |
| NCAAB | Any flag | 2,900 | 0.05083 | 0.05089 | +6 (6) | +3 (5) | +0.19 (0.62) |
| NHL (280; 9) | Old model | 183 | 0.06366 | 0.06387 | +21 (23) | −5 (12) | +0.29 (2.16) |
| NHL | Old quote | 116 | 0.06366 | 0.06394 | +27 (18) | +2 (27) | +1.16 (1.77) |
| NHL | Wide quote | 4 | 0.06366 | 0.06390 | +24 (31) | −2 (3) | too few |
| NHL | Any flag | 220 | 0.06366 | 0.06392 | +25 (23) | 0 (13) | +0.63 (1.84) |

The status shift scored worse than the raw mid in all 13 rows. Against a plain sport-wide shift it is level: every difference is within two standard errors of zero except NBA old model, which is two standard errors *worse*. Out of sample, legs carrying any flag hit at or slightly above their mid in all three sports.

**Power.** The flagged-versus-unflagged contrast has an SE of about 0.9–1.3 pp in NBA and NCAAB. This panel would detect a true penalty of roughly 2.5–3.5 pp or more with 80% power. It cannot rule out a penalty of 1 pp. For scale: on a $10 ten-leg ticket paid at the product of mids, a 1 pp change in every leg's hit rate (93% to 94%) moves the ticket's hit chance from 48.4% to 53.9%, worth about $1.13 of expected return.

### 4.6 A fresher quote helps; a fresher model does not

Same legs, first tracker quote against last pre-game quote. Legs are selected on the last mid (0.90+), which favours the last quote somewhat; the direction matches CLA-090 and CLA-113 on unselected legs.

| Sport | First quote taken | n | Brier, last mid | Brier, first mid | First − last, mid (SE) | First − last, `cal_p` (SE) | Mean absolute price move |
|---|---|---:|---:|---:|---|---|---:|
| NBA | under 3 h before tip | 505 | 0.05446 | 0.05448 | +0.00002 (0.00033) | −0.00043 (0.00029) | 1.0c |
| NBA | 3–12 h | 1,335 | 0.06257 | 0.06305 | +0.00048 (0.00045) | +0.00004 (0.00021) | 1.1c |
| NBA | 12 h+ | 1,189 | 0.06823 | 0.07157 | +0.00333 (0.00109) | +0.00008 (0.00047) | 2.5c |
| NCAAB | 3–12 h | 797 | 0.04439 | 0.04484 | +0.00045 (0.00040) | −0.00017 (0.00010) | 1.3c |
| NCAAB | 12 h+ | 4,784 | 0.05574 | 0.09209 | +0.03635 (0.00776) | −0.00033 (0.00016) | 11.0c |
| NHL | 3–12 h | 385 | 0.07668 | 0.08134 | +0.00467 (0.00141) | +0.00116 (0.00058) | 2.2c |

A quote more than 12 hours old costs real accuracy, most of all in NCAAB, where overnight quotes move 11c on average before tip. The model column is flat to within about 0.001 Brier in every row, and in NCAAB the first probability scores marginally better than the last. Model refreshes between the first and last quote add nothing useful, which is why model age carries no signal.

### 4.7 Injury label: no hit-rate penalty, large void rate

NBA legs with a result, by the tracker's label at the last pre-game quote:

| Label | Legs resolved | Void | Void rate |
|---|---:|---:|---:|
| Not listed | 14,163 | 154 | 1.1% |
| Day-To-Day | 444 | 185 | 41.7% |
| Questionable | 97 | 24 | 24.7% |
| Listed (both) | 541 | 209 | 38.6% |

At a mid of 0.90 or more the void rate for listed players is 41.7% on YES legs (15 of 36) and 32.4% on NO legs (24 of 74), against 1.0–1.1% for unlisted players. By the label at the *first* quote the rates are 27.7% (162 of 584) and 1.4% (201 of 14,120).

Listed-player legs that did settle hit at or above the mid in every 75%+ price band: +3.0 pp (SE 3.1, n = 50) for 90%+ ceilings, +3.2 pp (SE 4.1, n = 21) for 90%+ floors. These are survivors: the player played. A void is a contract settled at a scalar value instead of yes or no; how a void leg settles inside a Protected Picks combo is a venue rule I did not verify from files on disk. So the label is a void-exposure measure, not a hit-rate signal.

### 4.8 Calibration support (`cal_n`)

Untestable. In NCAAB `cal_n` maps one-to-one onto market type (moneyline under 2,000, spread 2,000–10,000, total above 10,000), so it has no variation within a market. NBA and NHL rows carry no `cal_n`.

## 5. Results: placed legs

### 5.1 Recorded probability source and injury check

Unique priced placed legs (4,625), hit rate against the ask paid.

| Field | Value | n | Sports | Mean ask | Hit | Hit − ask (SE), D | n at ask 0.90+ | Hit − ask at 0.90+ (SE) |
|---|---|---:|---|---:|---:|---|---:|---|
| `p_source` | none recorded | 3,397 | NBA 2,230, NCAAB 545, NHL 506, NFL 116 | 0.8637 | 0.8537 | −1.00 (0.68), 11 | 1,477 | −1.31 (0.72) |
| `p_source` | model re-run file | 517 | NBA | 0.8864 | 0.8839 | −0.25 (1.71), 4 | 255 | −0.16 (1.67) |
| `p_source` | `leg_grades` | 231 | NBA 165, NFL 66 | 0.8605 | 0.8918 | +3.13, 1 | 76 | −2.21 |
| `p_source` | `market_fallback` | 219 | NHL 132, NBA 46, NCAAB 41 | 0.9058 | 0.9041 | −0.17 (1.33), 2 | 137 | −2.23 (1.21) |
| `p_source` | 50/50 model and book blend | 128 | NHL 105, NBA 23 | 0.8342 | 0.7891 | −4.52 (0.38), 2 | 19 | −7.74 |
| `p_source` | `combo_fill` | 61 | NFL 38, NBA 23 | 0.8989 | 0.9836 | +8.48, 1 | 34 | +5.12 |
| `p_source` | `live_ingame` | 54 | NCAAB 34, NHL 17, NBA 3 | 0.9078 | 0.9444 | +3.67, 1 | 29 | +2.66 |
| `cal_p` | null | 1,116 | NBA 722, NHL 191, NCAAB 140, NFL 63 | 0.8741 | 0.8826 | +0.85 (0.40), 6 | 568 | +0.89 (0.39) |
| `cal_p` | present | 3,509 | NBA 2,285, NHL 573, NCAAB 494, NFL 157 | 0.8663 | 0.8558 | −1.05 (0.77), 14 | 1,464 | −1.92 (0.51) |
| Injury check | none recorded | 3,485 | NBA 2,565 and others | 0.8834 | 0.8789 | −0.44 (0.76), 12 | 1,713 | −1.13 (0.69) |
| Injury check | official NBA report, not listed | 455 | NBA 442, NHL 13 | 0.8060 | 0.8132 | +0.72 (2.27), 4 | 136 | −1.04 (1.72) |
| Injury check | ESPN-only or "no injury feed" note | 685 | NCAAB 406, NHL 279 | 0.8322 | 0.8102 | −2.19 (3.02), 4 | 183 | −1.22 (2.14) |

None of this identifies a status effect, for three reasons.

- **Source labels sit on separate dates.** Most `p_source` values cover one to four slate dates. The legs with no model probability (`cal_p` null) look 2.8 pp better at 0.90+ than legs with one, but only three dates hold ten or more legs of both kinds; on those the within-date gap is +1.27 pp with an SE of 2.83. This is a between-date difference.
- **The injury check never varies in outcome.** Every recorded check says "not listed" or "Available". The ledger can show whether a check was written down, not whether a listed status hurt. Recorded or not, legs at 0.90+ run 1.0–1.2 pp under the ask, the usual ask overstatement.
- **`leg_grades` and `combo_fill` are bookkeeping tags** for how the row was rebuilt, not decision-time inputs.

The one cell far from zero, the model-and-book blend at −4.5 pp, is 128 legs on two dates, 105 of them NHL.

### 5.2 Quote and model status at the moment of placement

Core-sport placed legs before scheduled tip, by the status of the latest tracker quote at or before placement. NFL legs have no tracker quote and are left out. "Tracker mid" is the mid of that quote. The 174 legs placed after tip are in section 5.3; a further 219 legs entered the tracker only after they were placed (−2.41 pp against the ask, SE 0.55, 3 dates).

| Status at placement | n | Ask | Hit | Hit − ask (SE), D | Hit − tracker mid (SE) | n at ask 0.90+ | Hit − ask at 0.90+ (SE), D |
|---|---:|---:|---:|---|---|---:|---|
| Quote 35 min old or less | 724 | 0.8666 | 0.8370 | −2.96 (1.46), 12 | −1.84 (1.49) | 304 | −2.39 (1.43), 11 |
| Quote 35–90 min old | 792 | 0.8772 | 0.8687 | −0.85 (1.39), 12 | +0.13 (1.37) | 338 | −0.78 (1.77), 10 |
| Quote over 90 min old | 838 | 0.8688 | 0.8819 | +1.30 (1.09), 11 | +2.13 (1.10) | 347 | +0.82 (1.79), 10 |
| Never in the tracker | 1,471 | 0.8591 | 0.8593 | +0.02 (0.49), 13 | — | 683 | −0.47 (0.58), 13 |
| Model under 1 h old | 479 | 0.8710 | 0.8434 | −2.76 (1.85), 12 | −1.68 (1.89) | 213 | −4.78 (1.95), 11 |
| Model 1–6 h old | 922 | 0.8792 | 0.8655 | −1.36 (0.64), 12 | −0.28 (0.61) | 426 | −1.03 (0.73), 11 |
| Model 6 h+ old | 953 | 0.8630 | 0.8720 | +0.90 (1.04), 10 | +1.70 (1.06) | 350 | +2.15 (1.23), 9 |

On real tickets the ordering runs **against** a freshness rule. Legs bought off the freshest model snapshot did worst; legs bought off the oldest did best. At ask 0.90+ the gap between the youngest and oldest model bands is 6.9 pp, about three standard errors if the two bands are treated as independent. NBA alone shows the same order: −4.87 (SE 2.67, n = 156), +0.27 (1.14, n = 286), +1.82 (1.31, n = 303).

It is not just placement timing. Splitting 0.90+ legs by minutes to tip:

| Placed | Model age | n | Hit − ask (SE), D |
|---|---|---:|---|
| Within 60 min of tip | 1 h or more | 279 | +2.41 (0.95), 8 |
| Within 60 min of tip | under 1 h | 123 | −2.69 (1.80), 7 |
| More than 60 min before tip | 1 h or more | 497 | −0.72 (0.68), 10 |
| More than 60 min before tip | under 1 h | 90 | −7.64 (3.13), 9 |

I have not established the cause. One candidate is selection: a model run that has just finished produces new apparent edges, and legs picked straight off it are picked partly on that run's noise. That is a hypothesis and these tables do not test it. Model age here is the tracker's snapshot age, which may differ from the run the placer actually used. With 7–11 date clusters per cell this is exploratory. What it does show is that a recent model stamp is not evidence of a safer leg, so a status rule that marks fresh-model legs as clean would be marking the worst-performing group.

### 5.3 Minutes to tip and phase

Placed legs with a tracker tip time, ask 0.90+:

| Placed | n | Ask | Hit | Hit − ask (SE), D |
|---|---:|---:|---:|---|
| More than 180 min before tip | 318 | 0.9216 | 0.8899 | −3.16 (1.93), 10 |
| 60–180 min before | 363 | 0.9211 | 0.9091 | −1.20 (1.54), 8 |
| 15–60 min before | 262 | 0.9208 | 0.9275 | +0.67 (1.63), 9 |
| 0–15 min before | 140 | 0.9240 | 0.9357 | +1.17 (0.54), 6 |
| 0–15 min after scheduled tip | 37 | 0.9273 | 0.7838 | −14.35 (one date) |
| 15+ min after scheduled tip | 68 | 0.9338 | 0.8971 | −3.68 (4.82), 7 |

Across all prices, 122 unique legs were placed 15 or more minutes after scheduled tip. Thirteen carry the ledger's `live_ingame` source and all 13 hit. The other 109 have no live tag: mean ask 0.896, hit 84.4%, **−5.2 pp against the ask** (SE 2.7, 6 dates). Their last pre-game tracker mid averaged 0.839, and the hit rate matches that figure (+0.5 pp, SE 3.7), not the in-game ask paid.

This is the outcome side of a fault CLA-099 reported from the provenance files, where the live-leg check fired on zero rows. It is a phase label problem rather than a staleness problem, and it is the one status item with a case for a hard audit check (section 9.3).

Protected YES props placed at ask 0.90+ number 210 unique legs on at most four dates. Their cells range from −16.0 pp (after tip, n = 21) to +6.8 pp (quote over 90 min old, n = 19, one date). That is too few dates to read anything about status.

## 6. Results: Dabble legs

The Dabble leg table records where each leg's probability came from (`psrc`).

| Probability source | n with a stored probability | Mean probability | Hit | Hit − probability (SE), D | Brier |
|---|---:|---:|---:|---|---:|
| Raw model (`manifest_model_p`), to Nov 9 | 285 | 0.676 | 0.5965 | −7.95 (4.84), 10 | 0.2506 |
| Raw model, Nov 10–30 | 57 | 0.630 | 0.5789 | −5.05 (6.87), 2 | 0.2412 |
| Builder estimate (`p_est`), Nov 10–30 | 203 | 0.805 | 0.7931 | −1.23 (2.69), 14 | 0.1460 |
| Builder estimate, December | 280 | 0.610 | 0.6393 | +2.91 (3.62), 11 | 0.2306 |
| Blend (`blend_p`), one December date | 64 | 0.574 | 0.6563 | +8.22 | — |

Legs whose probability was the raw model's ran 5–8 pp below it in both early folds. Legs carrying the builder estimate were calibrated within error in both later folds; a Dabble no-vig price is stored beside 486 of the 503 graded builder-estimate legs and averages 0.690 against the estimate's 0.694 (16 December legs and 4 early ones are outside the two rows shown). The two sources barely overlap in time (one fold, 57 against 203 legs), so this cannot separate source from era. It agrees with CLA-088, which found the market price to be the calibrated number on Dabble legs, and adds no new rule for the 16-leg builder.

## 7. The literal topic: discovery-scout source status

For completeness, the record the heading actually describes.

**Reachability across three scout runs** (`research/discovery/*_prefetch.json`, 13 prefetch sources):

| Source | Dec 17 | Dec 24 | Dec 26 |
|---|---|---|---|
| Reddit, 10 subreddits | 2 blocked (403), 8 skipped after blocks | same | same |
| Hacker News | 200 | 200 | 200 |
| arXiv | 200 | timeout | 200 |
| GitHub | 200 | 200 | 200 |

- Reddit was unreachable in 30 of 30 source-runs and contributed nothing to any finding.
- Status was unchanged in 24 of 26 run-to-run transitions; both changes were arXiv.
- Manual fetches told the same story: Reddit JSON and RSS returned placeholder pages on all three dates, the arXiv export endpoint timed out once and throttled once on Dec 24, the web search tool was throttled on Dec 26, and the arXiv search page worked.

**Yield.** The three reports list 15 findings from 12 distinct sources: 7 arXiv papers, 2 GitHub pages, 1 Hacker News thread, 1 Kaggle competition, 1 journal article. They proposed 8 experiments, and Freebuff ran all 8 (`research/freebuff_runs/disc001`–`disc008`):

| Study | Verdict | Reason given |
|---|---|---|
| disc001 time-to-tip calibration | Inconclusive | Quote timestamps and tip times missing for all multi-season legs |
| disc002 leg-count markup, season holdout | No edge | Leg count does not beat same-game concentration out of sample |
| disc003 parlay leg-count markup curve | Inconclusive | No pre-2026 multi-leg quote rows exist |
| disc004 horizon slope for 90%+ legs | Inconclusive | No historical 90%+ legs beyond 24 hours |
| disc005 NCAAB ask-shrink, season-grouped | Inconclusive | Point gain on both held-out seasons; breaks under a different selection definition |
| disc006 base-rate prior shift | No edge | Brier and ECE gains too small to pass |
| disc007 volume-weighted calibration | No edge | Weighting changes gap size, not the conclusion |
| disc008 Learn-Then-Test filter selection | No edge | The one selected filter was negative |

Zero promotions from eight. Three of the four inconclusive studies stopped on missing history, not on a result. The scout's source status therefore has no measurable path to leg accuracy: every source that was reachable has been mined into experiments, and none produced a rule. Nothing on disk can say what a reachable Reddit would have added.

## 8. Promote or reject, by target

| Target | Evidence | Verdict |
|---|---|---|
| 90%+ legs (NBA, NCAAB, NHL) | Status shift worse than the raw mid in 13 of 13 walk-forward rows; flagged legs hit +0.2 to +0.7 pp above mid out of sample | **Reject** |
| Protected star floors | NBA YES props at 0.90+: flagged 93.9% against unflagged 91.6% at equal mid; flagged better in 3 of 3 folds | **Reject** (a veto would remove the better group) |
| NO ceilings | NBA: flagged +0.38 (SE 1.11) against −0.00 (0.58). NHL: −0.16 (1.24) against +1.15 (4.02, n = 63) | **Reject** |
| Tail-total boosters | NCAAB total rungs: flagged +0.19 against −0.70; spread rungs +0.23 against +0.40. No NBA, NHL, NFL, NCAAF or MLB totals in the tracker | **Reject** for NCAAB; untested elsewhere |
| Right-tail breakouts | No status field bears on them; not tested | No claim |
| Dabble 16-leg accuracy | Raw-model probabilities 5–8 pp overconfident, builder estimates calibrated; confounded with era; restates CLA-088 | No new rule |
| Combo multiplier efficiency | Wide quotes: ask overstates by 3.8–4.0 pp, mid calibrated | Keep the existing price-from-mid rule; nothing added |
| Pre-bet and post-mortem auditing | Unlabelled live legs −5.2 pp (SE 2.7, n = 109); listed-player void rate 38.6% | **Shadow telemetry only** (section 9) |
| NFL, NCAAF, MLB | No legs with status fields on disk | Untested |

## 9. Implementable output

Nothing here changes which legs are picked or how they are priced. The standing rules are untouched: Protected Picks on every Kalshi parlay, `*PROT` on every YES player prop, Dabble slips of exactly 16 legs, and a switch of player rather than a tighter rung when a ceiling rung is at its exposure cap. Shadow stake is $0.

### 9.1 Feature definitions and thresholds

```
asof            = decision time (UTC)
row             = latest tracker row for the leg with logged_at <= asof
mid             = (ask + bid) / 2          if bid > 0, else ask
width_c         = (ask - bid) * 100
model_age_h     = (asof - row.model_generated) / 3600
quote_age_min   = (asof - row.logged_at) / 60
min_to_tip      = (row.tip - asof) / 60
phase           = "pre"      if min_to_tip >= 0
                  "tipping"  if -15 <= min_to_tip < 0
                  "live"     if min_to_tip < -15
inj_class       = "clean" if row.injury == "Not listed" else "listed"   (NBA; "unknown" elsewhere)

flags:
  MODEL_STALE_6H         model_age_h >= 6
  QUOTE_STALE_90M        quote_age_min > 90 or no quote
  QUOTE_WIDE_5C          width_c >= 5
  QUOTE_ONE_SIDED        bid missing or 0
  INJ_LISTED             inj_class == "listed"
  NO_MODEL_P             cal_p is null
  PHASE_LIVE_NO_LIVE_P   phase == "live" and the leg has no live probability

status:
  RED    if PHASE_LIVE_NO_LIVE_P
  AMBER  if any other flag
  GREEN  otherwise
action: "none"   (always, while in shadow)
```

Sport labels `cbb` and `cfb` are normalised to `ncaab` and `ncaaf`; any sport outside the six core sports is dropped.

### 9.2 Prototype and shadow schema

`reports/CLA-182_scripts/cla182_source_status_sidecar.py` implements the block above, with a `--selftest` of eight cases (clean leg, old model, wide quote, listed player, a later quote ignored, live leg with a pre-game number, college label, non-core sport). **It has not been run**; Python is refused in this runner. Run the self-test before using it.

One JSON object per leg per decision, schema `cla182.source_status.v1`:

| Field | Type | Meaning |
|---|---|---|
| `schema`, `asof_utc` | string | Version and decision time |
| `leg`, `ticker`, `sport`, `market`, `side` | string | Leg identity; `leg` is `ticker:side` |
| `prot` | bool | Ticker is a `*PROT` series |
| `tip_utc`, `min_to_tip`, `phase` | string, number, string | Scheduled tip and phase |
| `model_generated_utc`, `model_age_h` | string, number | Model snapshot stamp and age |
| `quote_logged_utc`, `quote_age_min` | string, number | Quote stamp and age |
| `ask`, `bid`, `mid`, `width_c` | number | Quote |
| `p_ref` | number | The mid; the number to score against |
| `p_model` | number or null | Production `cal_p` |
| `inj_label`, `inj_class` | string | Tracker label and class |
| `p_source` | string | `model`, `market_fallback` or `none` |
| `flags` | list of strings | From 9.1 |
| `status` | string | `GREEN`, `AMBER` or `RED` |
| `action` | string | Always `none` |
| `result`, `void` | filled at settlement | For the post-mortem join |

Suggested location: `research/shadow/source_status/<date>_<wave>.jsonl`. The post-mortem needs three counts per ticket: legs flagged `INJ_LISTED`, legs flagged `PHASE_LIVE_NO_LIVE_P`, and legs with any `QUOTE_*` flag.

### 9.3 Promotion criteria

**For any flag to become a veto or a re-pricing rule** in a given sport and leg class, all of the following on data settled after 2026-12-27:

1. At least 30 slate dates and 1,500 flagged graded legs at mid 0.90+.
2. Flagged legs hit at least 1.5 pp below their mid, date-clustered z of −2.5 or lower.
3. Within-date contrast against unflagged legs of −1.5 pp or lower, z of −2.0 or lower.
4. The walk-forward status shift of section 3.3 beats the raw mid on Brier with clustered z of −2.0 or lower over the last 15 test dates.
5. Same sign in each chronological third.
6. Holm correction across the whole family of flag, sport and class tests.

**Stop rule:** if after 30 dates the contrast is inside ±1 pp with an SE of 0.6 pp or less, close the flag for good.

**`PHASE_LIVE_NO_LIVE_P` is different.** It marks a wrong input, not a statistical tilt, so it should not wait on these thresholds. Recommended ticket for the audit owners: confirm whether the pre-bet audit now blocks a leg whose game has started when no live probability is attached (CLA-099 reported the check firing on zero rows). Evidence so far is 109 legs on 6 dates at −5.2 pp; I have not changed any code.

**`INJ_LISTED`** stays a count. Before anyone acts on it, establish from the venue rules how a void leg settles inside a Protected Picks combo.

### 9.4 Brief generator stop-list (proposal only)

`auto_replenish.py` should skip headings that name a report section instead of a subject. A one-line guard after the length test at line 126 would do it:

```python
BOILERPLATE = re.compile(r"^(source status|not done|not found|not used|verdict|findings|confidence|"
                         r"gap context|current gaps|gaps pulled|status at)\b", re.I)
# inside the heading loop:
if len(h) < 6 or OFF_SCOPE.search(h) or BOILERPLATE.search(h):
    continue
```

I did not edit the file. With six lenses per topic, the five empty headings named in section 2 can generate up to 30 briefs.

## 10. Limits

- **Sports.** NBA props, NCAAB lines and NHL points only. No NFL, NCAAF or MLB leg on disk carries a model stamp or quote time.
- **Window.** 21 slate dates. Clustered errors rest on 4–20 date clusters per cell; cells with fewer than 6 are marked and should not be read as estimates.
- **Outages are few.** The old-model evidence in NCAAB comes mostly from three dates, and the tracker gaps from three dates.
- **Tracker "old quote" is not a decision-time field** (section 3.2); the decision-time version exists only for 2,354 placed legs.
- **Placed legs are a selected sample,** chosen by the production pipeline. Section 5.2's reverse ordering may reflect that selection.
- **Model age is the tracker's snapshot age,** not necessarily the run the placer used.
- **Independence approximation** in the section 4.3 contrast SEs; section 4.4 gives the within-date version.
- **Not graded:** 1,281 tracker legs from the Dec 26 slate had no result yet. They are the first forward slice for the shadow log.
- **Prototype unexecuted.**

## 11. Files

All under `research/claude_architect/reports/CLA-182_scripts/`:

| File | Rows | Contents |
|---|---:|---|
| `q.jsonl` | 220,855 | Slim tracker quotes: leg, sport, market, side, tip, quote time, model time (epoch seconds), ask, bid, `cal_p`, `model_p`, injury label, `cal_n` |
| `legs.jsonl` | 32,773 | One row per leg: first, last and hour-before pre-game quotes, quote counts, result |
| `panel.jsonl` | 31,103 | Graded legs with mid, width, model age, quote gap, class, first-quote fields |
| `placed_status.jsonl` | 4,334 | Unique placed legs with quote age, model age, minutes to tip and tracker mid at placement |
| `cla182_source_status_sidecar.py` | — | Shadow sidecar prototype (not executed) |
| `README.md` | — | Field notes and the `jq` programs behind each table |

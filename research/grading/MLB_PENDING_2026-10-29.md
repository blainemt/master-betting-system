# MLB pending review: 2026-10-29 UTC

## Decision

Classify, leave pending: **scheduled postseason event; settlement not yet available**.
No rows graded or voided and no database values changed by this review.
The offseason/bad-slate hypothesis is not supported by the event evidence below.
This is a point-in-time review, not confirmation that any offered line is valid.

## Scope and evidence

Read-only snapshot of `data/master.db`, selected by MLB league and UTC
`start_utc` date, with NULL, empty, or pending result. All selected rows have
NULL results and event ID `401908046`. No pending MLB rows have a `shown_at`
date of 2026-10-29 in this snapshot. The UTC event date corresponds to
**October 28, 2026, 5 p.m. America/Los_Angeles**, not the next Pacific slate.

Local `events` identifies Milwaukee Brewers away at Tampa Bay Rays home,
`state=pre`, `completed=0`, no scores, and status `10/28 - 8:00 PM EDT`
(updated `2026-10-28T16:38:30.535945+00:00`).
The public [ESPN event summary](https://site.api.espn.com/apis/site/v2/sports/baseball/mlb/summary?event=401908046)
was retrieved directly over HTTPS, with these selected fields preserved:

```json
{
  "retrieved_at_utc": "2026-10-28T16:40:51.859468+00:00",
  "event_id": "401908046",
  "date": "2026-10-29T00:00Z",
  "gameNote": "World Series - Game 5",
  "status": {
    "id": "1",
    "name": "STATUS_SCHEDULED",
    "state": "pre",
    "completed": false,
    "description": "Scheduled",
    "detail": "Scheduled",
    "shortDetail": "10/28 - 8:00 PM EDT"
  },
  "boxscoreAvailable": false,
  "teams": [
    {
      "side": "home",
      "name": "Tampa Bay Rays"
    },
    {
      "side": "away",
      "name": "Milwaukee Brewers"
    }
  ]
}
```

The source reports a scheduled World Series Game 5, not a final, canceled,
or unneeded game. There is no final score or cancellation/settlement evidence
here to justify a win/loss/push/void. Recheck event status after the scheduled
start; grade only from verified final scores and the exact recorded market.
If cancellation occurs, verify applicable settlement rules before voiding.

## Row classification

Repeated observations are distinct pick-log rows, not evidence of multiple games
or actual wagers. Unusual totals (especially under 1.5) and alternate spreads
need line/period/source verification: `TOTAL` alone does not establish whether
a quote is full-game or another period. Existing stale-line/default-blend flags
are review signals, not settlement evidence. No price or period repair is made.
Every row below has the same scheduled/unsettled classification; line concerns
remain unresolved even when event identity is supported.

Snapshot: **111 rows**, IDs 51437–58359 (noncontiguous).

| Market | Selection | Line | Rows |
| --- | --- | --- | --- |
| TOTAL | under | 1.5 | 9 |
| SPREAD | away | -1.5 | 18 |
| ML | away | — | 9 |
| TOTAL | over | 6.5 | 18 |
| SPREAD | home | 1.5 | 18 |
| ML | home | — | 9 |
| TOTAL | under | 6.5 | 18 |
| TOTAL | under | 2.5 | 1 |
| SPREAD | home | -3.5 | 1 |
| SPREAD | home | -2.5 | 1 |
| TOTAL | under | 3.5 | 1 |
| TOTAL | over | 10.5 | 1 |
| SPREAD | away | -3.5 | 1 |
| TOTAL | over | 9.5 | 1 |
| SPREAD | home | -1.5 | 1 |
| TOTAL | under | 4.5 | 1 |
| SPREAD | away | -2.5 | 1 |
| TOTAL | over | 8.5 | 1 |
| TOTAL | under | 5.5 | 1 |

Exact reviewed IDs (new rows added after this snapshot require review):

```text
51437, 51547, 52220, 52284, 52285, 52286, 52287, 52288, 52289, 52290, 52291, 52292
52293, 52943, 53007, 53008, 53009, 53010, 53011, 53012, 53013, 53014, 53015, 53016
53666, 53730, 53731, 53732, 53733, 53734, 53735, 53736, 53737, 53738, 53739, 54074
54075, 54076, 54077, 54078, 54079, 54080, 54081, 54082, 54083, 54731, 54795, 54796
54797, 54798, 54799, 54800, 54801, 54812, 54813, 54814, 55229, 55230, 55231, 55232
55233, 55234, 55235, 55236, 55237, 55238, 55239, 55240, 55281, 55530, 56310, 56311
56312, 56313, 56314, 56315, 56316, 56317, 56318, 56319, 57193, 57194, 57195, 57196
57197, 57198, 57199, 57200, 57201, 57202, 57848, 58006, 58007, 58008, 58009, 58010
58011, 58012, 58013, 58014, 58015, 58350, 58351, 58352, 58353, 58354, 58355, 58356
58357, 58358, 58359
```

Reproduce the scope (read-only connection recommended):

```sql
SELECT * FROM pick_log WHERE lower(league)='mlb'
AND substr(start_utc,1,10)='2026-10-29'
AND (result IS NULL OR lower(result) IN ('','pending')) ORDER BY id;
```

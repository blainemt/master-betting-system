# Dec 23 Dabble capture blocker (no slip)

Logged Wed Dec 23, 2026, 9:35 AM PT. Status: blocked, no slip built, not delivered, not placed.

**Why:** the Dabble public feed returns HTTP 403 from this box. No live Dabble lines are available, so no lines were invented and no stale or non-Dabble feed was used.

## dabble_1q_capture status (after Bugs' e3c3d4ed0)
- `data/nba_1q/capture_status.json` does not exist.
- The loop (PID 3112790, started Tue Dec 22 1:23 AM PT) is still running the old code from before e3c3d4ed0. That code has no backoff, no structured status and retries every 20 min from 10:00 AM to 7:30 PM PT. The Chief of Staff log says the live loop needs a restart to pick up the new code.
- `data/logs/dabble_1q_capture.log` was last written Dec 22 7:25 PM PT and ends with 31 consecutive `<HTTPError 403: Forbidden>` lines.
- Last good capture: raw snapshot at Dec 19 3:46 PM PT. The Dec 17 3:20 PM PT builder fetch still worked.
- No pause flag present.

## Live fetch test
- 9:34:05 AM PT, `GET https://api.dabble.com/competitions/active`: HTTP 403, server cloudflare, cf-ray a6e91d71f8281de9-IAD, HTML "Attention Required!" page saying "Sorry, you have been blocked. You are unable to access dabble.com".
- 9:34 AM PT, repo fetcher `fetch_dabble.py`: `HTTP Error 403: Forbidden`.
- An earlier probe at 8:47 AM PT today also got 403.

## Today's slate
- NBA: 15 games. First tip 4:00 PM PT (DET @ ATL, CHA @ ORL, CLE @ WSH); then 4:30 PM PT POR @ BOS, SA @ BKN, CHI @ MIA, UTAH @ NY, HOU @ PHI; 5:00 PM PT TOR @ MEM, MIN @ MIL, OKC @ NO; 6:00 PM PT IND @ PHX; 7:00 PM PT DEN @ LAL, DAL @ SAC; 7:30 PM PT GS @ LAC.
- NHL: no games Dec 23-25 (holiday break); resumes Dec 26.

## Dec 17
- `2026-12-17_dabble16_1523` is still held, never delivered, and has no grade.

## What unblocks it
1. Cloudflare lifting the block on this box's IP. One probe around 3:00-3:30 PM PT is worth doing.
2. Fetching from an IP Dabble does not block (Grok Bot/Blaine decision; not attempted).
3. Lines read by hand from the Dabble app, if Blaine supplies them.
4. Restarting the capture loop on the new code adds backoff/status but does not lift the 403 (not done).

## Update 3:37 PM PT: still blocked

### Re-probes
- 10:54 AM PT: no saved re-probe result found in the repo or /tmp. The restarted capture loop's own attempts nearby both got HTTP 403: 10:37:10 AM PT (consecutive 403 = 1) and 10:58:16 AM PT (consecutive 403 = 2).
- 3:35:23 PM PT, `GET https://api.dabble.com/competitions/active` (curl): HTTP 403, server cloudflare, cf-ray a6eb2eb3cb932d20-IAD, HTML "Sorry, you have been blocked. You are unable to access dabble.com".
- 3:35:23 PM PT, repo fetcher `fetch_dabble.py`: `HTTP Error 403: Forbidden`.

### dabble_1q_capture
- Now PID 1506728, started Wed Dec 23 10:38 AM PT by the box supervisor. The old PID 3112790 is gone.
- It is running the e3c3d4ed0 code: it writes structured backoff lines and `capture_status.json`, and the Chief of Staff 10:48 AM PT note confirms the restart.
- `capture_status.json` (12:58:16 PM PT): event capture_failed, level alert, kind http_403, consecutive_failures 4, consecutive_403 4, next_attempt_in_s 9600, last_success null, server cloudflare.
- Log tail (3:18 PM PT): backoff_skip, retry in 1199 s, consecutive_403 4. Next real attempt due about 3:38 PM PT; backoff grows toward the 6 h cap if still 403.
- No pause flag. I did not restart or stop anything.

### Slate and next step
- Today: 15 NBA games, all still scheduled at 3:35 PM PT, first tip 4:00 PM PT. No Dec 23 slip was built.
- No NBA or NHL games Dec 24-25. Next slate Dec 26: 8 NBA games (first 2:00 PM PT) and 11 NHL games.
- Probe Dabble again before the Dec 26 slate.

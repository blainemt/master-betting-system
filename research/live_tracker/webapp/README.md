# Live slip tracker web app (read-only)

Phone page of today's tracker, rendered from `../latest.json` (`page_slot`). Stdlib Python, no dependencies.
Nothing here places bets or writes anything except by running `../compute.py` (the same read-only refresh as the Page).
**Do not push this folder to GitHub** (it shows real positions; `.gitignore` excludes the secret, logs, pids, tunnel URL, screenshots).

## Files
- `server.py` serves `127.0.0.1:8815` (env `TRACKER_PORT`). Only `/t/<secret>/...` exists, everything else is 404. Secret is in `.secret` (chmod 600).
  - `GET /t/<secret>/` page, `/data.json` raw slot, `/status` compute state, `POST /refresh` runs compute.py (max once per 60 s, one at a time).
  - `python3 server.py --static out.html` writes a self-contained snapshot file (see `tracker.html`).
- `restart.sh [server|tunnel|all]` restarts the server and/or the cloudflared quick tunnel and writes the phone URL to `tunnel_url.txt`.
  The tunnel step retries for ~30 min because trycloudflare.com can answer 429 (rate limit); it uses `--protocol http2` because QUIC/UDP is blocked from this box.
- `ensure_up.sh [--tunnel]` idempotent keep-alive: starts the server if :8815 is not answering, with `--tunnel` (or TRACKER_TUNNEL=1) also restarts the cloudflared tunnel in the background if dead, and starts `supervise.sh` (a loop that re-runs ensure_up.sh every 2 min). Prints the current phone URL.
- `tracker.html` fallback snapshot (data embedded, not live); `screenshot_*_390.png` phone-width screenshots.

## Daily rollover (no editing needed)
- The server re-reads `latest.json` on every request and shows whatever date it holds.
- A background thread checks every 60 s: if `latest.json`'s date is not today (PT) or it is over 30 min old, it runs `compute.py` (default date = today PT). A page load with numbers over 10 min old, or from a prior day, also triggers it. Until the new day is built the page shows a banner saying so.
- The page auto-refreshes every 10 min (calls /refresh then reloads); the Refresh button does the same on demand.

## What the daily routine should run
```
cd /workspace/master-betting/research/live_tracker/webapp && ./ensure_up.sh
```
Run it once a day (and after any box restart/replacement). It brings back the server and the supervisor (add `--tunnel` if a tunnel ever becomes possible) and prints the phone URL if one exists.
## Tunnel status (Dec 10 2026): NOT WORKING from this box
cloudflared can create a trycloudflare URL (API call goes through the sandbox proxy) but cannot reach Cloudflare's edge: QUIC times out and `--protocol http2` fails with `TLS handshake with edge error: EOF` (the box's egress is proxy-only). So the public URL returns 530 and the tunnel is off by default. The app itself is fine on 127.0.0.1:8815. Use `tracker.html` (static snapshot) or another host until a route out exists.

The quick-tunnel hostname changes every time the tunnel is recreated (read `tunnel_url.txt`); the secret path stays the same.
If a routine only needs the server: `./restart.sh server`.
To refresh numbers without a browser: `cd /workspace/master-betting && python3 research/live_tracker/compute.py`.

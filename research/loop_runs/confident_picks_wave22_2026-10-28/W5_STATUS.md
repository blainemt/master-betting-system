# Wave22 W5 status tip accuracy

/status uses America/Los_Angeles for the render clock, displayed tip times, and slate date. Countdown subtraction uses UTC instants to handle DST folds and floors elapsed minutes symmetrically. Cached NHL tips now show explicit minutes to/since tip. Watchdog lifetime-lock liveness is displayed alongside the collector lock.

Validation: 103 tests passed (countdown, status, route performance, watchdog, collector). Cached countdown render: 0.0045s.

Collector and Wave19 watchdog lifetime locks were held during verification. Latest saved Odds API remaining: 10,255; no Odds API requests made. Admission/model/ask/starter rules unchanged. No orders or push.

Live smoke limitation: curl --max-time 3 to localhost:8787 failed to connect from this restricted shell. App startup was attempted, but socket creation raised PermissionError (Operation not permitted). Live HTTP latency and serving the updated module cannot be verified here; an app restart in the serving environment is required. Existing collector/watchdog processes were left running.

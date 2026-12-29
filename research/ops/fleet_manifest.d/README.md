Drop-in registry files for fleet_supervisor.py. Any *.json here shaped {"daemons": [...], "queues": [...]}
(same fields as ../fleet_manifest.json) is merged every cycle. A daemon with the same "name" overrides the base entry.
Use this to register new loops/feeders (e.g. Agent37/Runpod auto-feeders) without editing the base manifest.
For paid lanes, set queue "feeder_cmd" to the feeder command; the supervisor runs it (never launches paid jobs itself).

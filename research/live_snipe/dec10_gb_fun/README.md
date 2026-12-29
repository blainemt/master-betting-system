# dec10_gb_fun: provenance snapshot of the Dec 10 2026 GB50/100/250/500/1000 "fun" ladder placer

Unmodified copies of /workspace/gb_fun/{build.py, build_late.py, place.py} (written 3:52-3:59 PM PT Dec 10 2026 by the
Grok Bot session; build.py is a copy of dec10_hp/fun2_build.py). They were NOT in the repo when the GB tickets were placed
(Blindspots pass 130/131 could not find them). Snapshot added by Bugs (BUG-032..034) so the placer is auditable.

The running copy is still /workspace/gb_fun/. Patches under research/bugs/ (gb_ladder_*.patch) apply to THESE files; Grok Bot
copies the patched files to /workspace/gb_fun/ (or runs them from here) if it adopts them.

Not used by the GB tickets: dec10_hp/fun_build.py, fun_assemble.py (earlier 250x/500x/1000x candidate lists that were never
placed) and fund.py (a shard-transfer helper). fun2_build.py produced fun2_tickets.json (never placed); build.py is the same
logic writing gb_tickets.json, which place.py read.

ladder_rules.py (new) holds the pure rules the patches use: fee screen, no-padding rung builder, one-order/$1.10 budget,
realized model floor, receipt asserts. It is not imported by any live path until the patches are applied.

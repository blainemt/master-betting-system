# Idea tree (internal)

Internal working tool for the betting model. Not for Blaine. Goal at the center: **Hit big parlays for a lot of money**.
Shaped like Daymaker's "Full map": a center goal, topic branches, idea nodes under them, findings and test results with sources, colored by evidence.

## Files
- `tree.jsonl`: source of truth, one node per line. Fields: id, parent, depth, kind (goal/topic/person/idea/build), title, idea, why, test, status (untested/testing/won/lost/inconclusive), evidence (supported/partly/hint), result, sources, feeds_build, sibling_angle, open, created, updated, history.
- `TREE.md`: readable outline, regenerated from tree.jsonl.
- `grow.py`: lists leaves to branch next; adds children; records results; renders TREE.md; checks integrity. No network, no paid API.
- `seed_tree.py`: wrote the first tree. It refuses to overwrite an existing tree.
- `quick_checks.py`, `checks/quick_checks.json`: quick checks on graded legs (reads only data/real_kalshi_combos.jsonl and the OT736F study cache).
- `full_map.png`: plain radial picture of the tree (internal). `render_map.py` redraws it.
- `GROWTH_LOG.md`: one line per growth pass.

## How each run grows the tree
1. `python3 research/idea_tree/grow.py --check` then `python3 research/idea_tree/grow.py --top 12`. It ranks open leaves: won and testing leaves first, untested leaves, and lost leaves that name a sibling angle. It favors leaves that feed a ticket build and thin topics.
2. For each chosen leaf, write 1-3 concrete children (vary leg type, player signal, live state, correlation, timing, pricing, or combine two branches). Every child needs title, idea, why and test. For a lost leaf, add the sibling angle next to it (same parent) or under it.
3. Save the children as a JSON list and run `python3 grow.py --add children.json`. Ids and depths are filled in.
4. Test what is cheap, using existing graded data (never master.db, odds_hist.db, pm.db, snapshots.db). Record with `python3 grow.py --record ID --status ... --evidence ... --result "real numbers" --source PATH`. The old values go into the node's history.
5. After each slate, update nodes touched by settled tickets: leg-type nodes by hit vs ask, build nodes by ticket outcomes. Evidence moves hint -> partly -> supported only with real numbers, and moves back if later slates contradict it.
6. Add a line to GROWTH_LOG.md. Commit locally; never push.

Never ending: leaves are never closed (`open` stays true), lost branches stay in the tree with a sibling angle, and every pass can add children at any depth.
Evidence colors: supported = tested with a clear result; partly = direction seen but small sample or not yet price/cluster checked; hint = untested or anecdotal.

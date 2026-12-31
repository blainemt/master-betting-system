# Paste-ready block for research routine and executor prompts

Prepared Dec 30, 2026. Not applied to any routine; the manager said they will edit routines themselves.

```text
Before writing ideas or briefs, dedupe against earlier work:
  python3 research/ideas/context_lookup.py ideas <keywords> --limit 10
  python3 research/ideas/context_lookup.py findings <keywords> --source master --limit 10
  (also check --source playbook; add --status lost to see failed ideas)
Treat a close match as already tried: extend it and name its ID instead of logging it as new.
Build new briefs from research/freebuff_runs/BRIEF_TEMPLATE.md: copy it, fill every placeholder, remove the comment.
Then check the brief:
  python3 research/freebuff_runs/validate_queue_brief.py --strict <brief>
  python3 research/ideas/regression/run_regression.py <brief>
Open the full source record before quoting any number, and still read the current rules first.
```

`context_lookup.py --help` lists all commands. Each command ran in under 0.1 s on Dec 30, 2026.

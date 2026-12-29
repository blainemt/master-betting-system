# Fold-in proposals for `CLAUDE_TWIN_RUNBOOK.md` and `ORG_CHART_AND_KPIS.md` (Dec 28, 2026)

Source: seed video `WAgDpy3XecM` — *Claude Engineering Lead (Felix Rieseberg): Stop Using Claude Like It's 2026*.
Details: `vp_learner/VIDEO_LESSONS_DIGEST.md`.

**Why these are separate files:** both root documents are git-tracked
(`git ls-files --error-unmatch CLAUDE_TWIN_RUNBOOK.md ORG_CHART_AND_KPIS.md` succeeds),
so the NO-OVERWRITE GUARD forbids editing them from this run. The blocks below are
ready to append verbatim by a run that is allowed to modify root docs.

---

## A. Append to `CLAUDE_TWIN_RUNBOOK.md`

```markdown
## Video & Podcast Learning Engine (FBQ-VIDEO-PODCAST-LEARNING — Dec 28, 2026)
- **Learner:** `research/alpha_scanner/video_podcast_learner.py` (zero Grok, stdlib + optional `youtube-transcript-api`; writes under `research/alpha_scanner/vp_learner/`).
- **Watchlist:** AI-agent engineering channels (Nate Herk, Anthropic, OpenAI, xAI, Latent Space, Dwarkesh, American Optimist) + sharp sports-betting/quant channels (BetBash, Unabated, Circles Off, Pinnacle).
- **Outputs:** append-only `vp_learner/VIDEO_LESSONS_DIGEST.md`, compact `lessons_index.json`, and `learned_upgrades.jsonl` (status `PENDING_AUDIT`, queued for `sora_nightly_dreamer` and `daily_board_meeting`).
- **Sora's Nightly Dreamer:** read the new rows of `learned_upgrades.jsonl` each night; promote at most 1–2 to hypotheses for Devon and Maya.
- **Board Meeting:** review the top 1–2 new lesson candidates and record accept/reject with a reason.
- **Safety:** no live code edits, no protected DBs, no Dec 27+ holdout, no bets.

## Ambition Protocol (Seed Video WAgDpy3XecM — Dec 28, 2026)
Apply to every prompt compiled by the Automatic Prompt Upgrader (`Freebuff`, `Claude`, `Agent37`, `DAEX`):
1. **Altitude — Goal Beyond the Goal:** every task states the higher-level goal next to the requested deliverable; the worker may propose a better path to that goal. Do not make the human a conveyor belt — when a capability is missing, log a concrete ability/tool request.
2. **Depth — Unreasonable Goal:** every research spec names one unreasonable target (e.g., 10x speedup, 10x coverage) and tells the worker it is reasonable. Report how far it got, not only pass/fail.
3. **Outside Judge — No Self-Grading:** the session that produced a result must not grade it. Use a frozen evaluator script or a fresh audit session (Maya / `blind_recompute.py` / `frozen_evaluator.py`). Self-graded "EDGE" or ROI claims are invalid.
4. **Judge Building:** for subjective reviews, log human/board rulings and feed examples to the judge. Blind A/B grading (neither side sees the other's grade) beats prose rubrics.
5. **Range — Replace Nouns With Verbs:** each proposal states its verb deliverable ("a deliverable that enables X to decide Y in Z minutes"), not a noun artifact. Add a Range pass: "what perspectives are we not considering?"
6. **Prompt Hygiene:** remove credential role prompts ("You are an expert X"); state the quality wanted as explicit criteria/verbs. Do not hard-code sub-agent rosters unless a measured reason exists.
7. **Human Value:** for every major workstream, state where the human provides unique value; prioritize work that would be impossible otherwise over pure speedups.
```

## B. Append to `ORG_CHART_AND_KPIS.md`

```markdown
## Video & Podcast Transcript Learning KPI (Dec 28, 2026)
- **Owner:** Nadia (Intel, Data & Tool-Scout Team). **Consumer:** Sora (Nightly Dreamer) + Daily Agent Board Meeting.
- **Tool:** `research/alpha_scanner/video_podcast_learner.py`, output in `research/alpha_scanner/vp_learner/`.
- **KPI:** video/podcast lessons extracted per week >= 10 from >= 2 watched sources; >= 1 lesson per week converted into an audited hypothesis; 0 Grok tokens.
- **Cadence check:** weekly Meta-Audit verifies the learner daemon is alive and the digest/queue have new entries.

## Standing Board Questions (from Seed Video WAgDpy3XecM — Dec 28, 2026)
- **Blaine-CEO Proxy / every lead:** "What is the goal beyond the goal?" — state the verb deliverable, not the noun artifact.
- **Maya (Red-Team):** outside judge only — the producing session never grades itself; use frozen evaluator or fresh audit session.
- **Sora (Dreamer):** each night apply the Ambition Check to pitches: which axis (altitude, depth, range — not just speed) and what serious unreasonable target?
- **Nadia:** run the video/podcast learner; send top lessons to Sora's queue.
- **All leads:** name where the human provides unique value; prefer work that would be impossible otherwise.
- **Prompt hygiene:** no "You are an expert X" role prompts; use explicit criteria.
```

---

## Verification before applying

- `git ls-files --error-unmatch CLAUDE_TWIN_RUNBOOK.md ORG_CHART_AND_KPIS.md` — both tracked; do not overwrite.
- Append only; keep existing sections unchanged.
- Do not commit or push unless Blaine asks.

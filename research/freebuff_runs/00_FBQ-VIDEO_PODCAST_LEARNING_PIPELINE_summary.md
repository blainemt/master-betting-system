# 00_FBQ-VIDEO_PODCAST_LEARNING_PIPELINE — Summary (Dec 28, 2026)

Owner: Nadia (Intel/Scanner) + Sora (Roadmap/Dreamer)
Mode: research only, zero Grok burn, no DBs opened, no live code touched, no git commit.

## Delivered (inside `research/freebuff_runs/`)

| File | Purpose |
|---|---|
| `video_podcast_learner.py` | Reusable zero-Grok YouTube/podcast watcher. Watchlist of 12 AI-agent + sports-betting/quant channels (all 12 handles resolve to channel IDs; override via `vp_learner/watchlist.json`), seed-video support, caption fetch (`youtube-transcript-api` or stdlib fallback), rule-based lesson extraction, append-only digest, candidate queue for Sora's Dreamer + Board Meeting. Modes: `--video`, `--once`, `--seed-only`, `--dry-run`, `--daemon --interval`, `--resolve-watchlist`. |
| `vp_learner/VIDEO_LESSONS_DIGEST.md` | Curated digest of seed video `WAgDpy3XecM` (all 9 chapters, 7 sections of lessons, 12 mapped upgrades U1–U12). |
| `vp_learner/CLAUDE_TWIN_RUNBOOK_and_ORG_CHART_FOLD_IN_DEC28.md` | Ready-to-append markdown blocks for `CLAUDE_TWIN_RUNBOOK.md` and `ORG_CHART_AND_KPIS.md`. |
| `vp_learner/transcripts/WAgDpy3XecM.json.gz` | Compact gzipped caption cache (24 KB). |
| `vp_learner/seen_videos.json` | Dedupe ledger, pre-seeded with the seed video. |
| `_vp_learner_deps/` | Local pip target for `youtube-transcript-api` (keeps system Python untouched). |

## Seed video result — `WAgDpy3XecM`

*Claude Engineering Lead: Stop Using Claude Like It's 2026* — Felix Rieseberg (Anthropic), Nate Herk | AI Automation.
Full English captions: 1,217 segments / 42,875 chars; 9 chapters extracted from the description:
Be More Ambitious With AI; Meet Felix Rieseberg; The Ambition Gap; Four Kinds of Ambition;
The Goal Beyond the Goal; Pick Unreasonable Goals; Don't Let the Model Grade Itself;
Replace Nouns With Verbs; Where the Real Gap Is.

Core lessons: four ambition axes (speed, depth, altitude, range); the goal beyond the goal
(ask why, let the model reason about the goal, give it new abilities instead of queueing tasks);
pick unreasonable goals and tell the model they are reasonable; the producing session must not
grade itself (external tool or fresh session; blind A/B grading, learn from examples rather than
prose rules); replace nouns with verbs and ask what perspectives are missing; drop "You are an
expert X" role prompts; ask where the human adds unique value.

## Not applied (guardrails)

- `research/alpha_scanner/VIDEO_LESSONS_DIGEST.md`, `research/alpha_scanner/video_podcast_learner.py`:
  not written because this run's hard rule limits all new files to `research/freebuff_runs/`.
  Copy files there when allowed.
- `CLAUDE_TWIN_RUNBOOK.md` and `ORG_CHART_AND_KPIS.md`: both git-tracked; NO-OVERWRITE GUARD
  forbids modifying them. Proposed append blocks are in the fold-in file.
- No daemon launched (no background process left running). Start later with:
  `python3 research/alpha_scanner/video_podcast_learner.py --daemon --interval 3600`
  (or the copy in `research/freebuff_runs/`).

## Checks run

- `--video WAgDpy3XecM --dry-run`: 1,217 segments, 18 lessons extracted, exit 0.
- `--resolve-watchlist`: see run log (channel handle resolution health).
- `--once --seed-only` into a temporary self-test dir: digest, `learned_upgrades.jsonl`,
  `lessons_index.json`, `seen_videos.json`, `state.json` written; self-test dir deleted.

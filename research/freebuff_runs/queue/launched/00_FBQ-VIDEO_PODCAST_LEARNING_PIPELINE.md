# 00_FBQ-VIDEO_PODCAST_LEARNING_PIPELINE: Continuous YouTube & Podcast Transcript Learning Engine (Starting with WAgDpy3XecM)

## Owner: Nadia (Intel/Scanner) + Sora (Roadmap/Dreamer)
## Goal
Build a zero-Grok-burn continuous **YouTube & Podcast Transcript Watcher** (`research/alpha_scanner/video_podcast_learner.py`) that regularly pulls transcripts from top AI-agent engineering podcasts (e.g., Nate Herk, Joe Lonsdale/American Optimist, Anthropic/xAI/OpenAI engineering talks, Latent Space, Dwarkesh) AND sharp sports-betting/quant podcasts (e.g., BetBash, Unabated, Circles Off, Pinnacle, sharp analytics channels), extracts actionable structural upgrades, and feeds them straight into Sora's Nightly Dreamer & Board Meeting!

## Immediate First Target (Seed Video from Blaine — Dec 28, 2026)
- **Video:** `https://www.youtube.com/watch?v=WAgDpy3XecM` — *Claude Engineering Lead (Felix Rieseberg): Stop Using Claude Like It's 2026* (Nate Herk, AI Automation Society Podcast).
- Pull full captions/transcript (via `youtube-transcript-api`, `yt-dlp`, or public transcript API), extract every concrete architectural lesson (especially *The Ambition Gap*, *The Goal Beyond the Goal*, *Pick Unreasonable Goals*, *Don't Let the Model Grade Itself*, *Replace Nouns With Verbs*, and all later chapters), save to `research/alpha_scanner/VIDEO_LESSONS_DIGEST.md`, and fold any immediate upgrades into `CLAUDE_TWIN_RUNBOOK.md` and `ORG_CHART_AND_KPIS.md`.

## Hard Safety Locks
- Zero Grok token burn; never edit live betting production code or touch protected DBs (`master.db`, `pm.db`, `snapshots.db`, `:8787`) or Dec 27+ holdout.

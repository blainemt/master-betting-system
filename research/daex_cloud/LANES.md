# DAEX Cloud lanes — tracking

Updated: Dec 26, 2026, 9:32 PM PT

## Repo
- Live repo: `blainemt/daex-cloud-bundles` (PRIVATE, https://github.com/blainemt/daex-cloud-bundles), local copy `/workspace/daex-cloud-bundles`.
- Contents: `README.md` + `bundles/` (COMMON_RULES.md, LANE1..LANE5 markdown briefs only). No DBs, no secrets, no code from master-betting.
- `/workspace/master-betting` still has no git remote and was not pushed.
- Registered on DAEX: local project `project_e604fd3d65ed7404868cf06b`; account project `ap_91006c98ada2ed7ac53541ae42e84071`.
- Stale local probe `daex-probe` (/workspace/daex-setup/probe) left registered locally; it is not on the account and does not block anything.

## Account (live CLI, 9:32 PM PT)
- Pro: 6,000 of 6,000 credits left (resets 2027-01-27); plus 100 earned credits.
- Computers: 3 of 10 in use, 3 awake. Small Linux (2 CPU / 4 GB) free, uses no credits.
- Agent CLI launches: 0 of 3 left today (all 3 used).

## Lanes (3 Small Linux cloud computers, all awake)
| Lane | Lane ID | Computer | Branch | Working chat | Model that did the work | Result |
|---|---|---|---|---|---|---|
| 1 Placement-path audit | 058327d1-a77c-4984-800b-695a46c1689d | lane1-placement-audit (tisa1c3qka) | main checkout (Claude launch never created its lane) | 66f87676-109e-4238-bf63-1ce43e557071 | copilot / github-copilot/auto | done: outputs/lane1_placement_audit.md + lane1_audit_tests.py, local commit e826ae7 |
| 2 Combo-multiplier math CLA-122/123 | 5fb10a73-2817-4612-9847-9378ac65507d | lane2-combo-multiplier (00rgvozd9z) | daex/lane2-combo-multiplier | 3a2851f2-4714-4f12-a75f-86bd45d896f5 | copilot / github-copilot/auto | done: outputs/ under lane 2, 7 tests pass, local commit c9dadfb |
| 3 NBA ceiling risk CLA-109 | e373458f-0c04-4dc5-9717-4f83f06da4af | lane3-nba-ceiling-risk (6z9sbpegsu) | daex/lane3-nba-ceiling-risk | 55eb1066-0143-4670-94d1-8d2b7d7d9099 | copilot / github-copilot/auto | done: outputs/, 4 tests pass, local commit b354438 |

Failed first attempts (kept as saved chats):
- Lane 1 Claude Opus 5.6 launch d794ba31-9e23-4a41-aa79-8ce82e223e30: stalled at "fetch" waiting for a Claude sign-in on the cloud computer (Claude Code not signed in there), later failed. Claude is not usable on DAEX Cloud until it is signed in there.
- Codex GPT-6 Luna chats (lane 2 d8dc4e77-..., lane 3 71bee29a-..., lane 1 717b6bce-...): every turn failed with "You've hit your usage limit ... try again at Jan 10th, 2027 1:40 AM" (Codex account is ChatGPT Free).
- OpenCode free model fb89c513-...: "Turn on DAEX Free Models in DAEX first."
- Copilot runs in ask mode (full-auto was lowered), so each file read/edit/shell command needed an approval; approvals for reads/edits were granted for the session and shell commands one at a time after checking they were local and harmless.

## Output location
- Lane commits are local on the cloud computers only (agents were told not to push). Remote branches daex/lane2-combo-multiplier and daex/lane3-nba-ceiling-risk still point at the initial commit bac92c3. Deliverables must be pulled back separately (e.g. via chat transcripts or a later explicit fetch) before they are lost if a computer is deleted.

## Not launched
- Lane 4 NHL goalie tail, Lane 5 NFL PFF: no agent CLI launch slots left today.


## Update: Dec 26, 2026, 10:14 PM PT (Wave 1 harvest, Wave 2, Lane 7)

### Wave 1 harvested
All Wave 1 files are in `research/daex_cloud/outputs/wave1/` (lane1/, lane2/, lane3/, transcripts/, README.md).
They were rebuilt from the saved chat transcripts. Local test runs: lane 1 11/11, lane 2 7/7, lane 3 4/4. No computer was deleted.

### Sizing and credits
- `daex cloud resize <machine> --shape medium` exists, but DAEX lists resize among the actions that need the person's yes (native approval card / phone push). It was not run, so Blaine would not be asked. All 3 computers stay Small (free).
- Limits: machinesPerDay 3, maxShape 4x16, unattendedSpend true. Raising the daily new-computer limit also needs the person's yes. Agents have 0 of 3 new computers left today. Existing computers can still take new chats, which is how Wave 2 was launched.
- Credits: 6,000 of 6,000 plan credits plus 100 earned. Small computers use none, so the balance does not move while lanes run on Small.
- Sizes: Medium 4 CPU / 8 GB at 10 credits/hr; Large 4 CPU / 8 GB at 25 credits/hr; X-Large 4 CPU / 16 GB at 40 credits/hr. These lanes are small stdlib Python jobs, so a bigger size would spend credits without making them finish sooner.

### Bundles repo
- Added `bundles/LANE6_ncaab_ncaaf_late_season.md` and `bundles/LANE7_mlb_2027_umpire_park.md`. Pushed only to private `blainemt/daex-cloud-bundles` main, commit 4340613.
- `/workspace/master-betting` still has no git remote.

### Wave 2 (copilot / github-copilot/auto, Small, free) — all three finished
| Lane | Computer | Chat | Branch | Result |
|---|---|---|---|---|
| 4 NHL goalie tail (CLA-110/120) | lane1-placement-audit (tisa1c3qka) | f9312cd6-4318-4cc1-8329-b508e00fcc83 | daex/lane4-nhl-goalie-tail | done, commit d35132b, 8/8 lane tests |
| 5 NFL PFF splits (CLA-118) | lane2-combo-multiplier (00rgvozd9z) | 6f513ad2-5974-4ece-9b04-2daf36145c4d | daex/lane5-nfl-pff-splits | done, commit 8d60b88, 7/7 tests |
| 6 NCAAB/NCAAF late season (CLA-105/119) | lane3-nba-ceiling-risk (6z9sbpegsu) | 1eaa0031-7625-465a-b43f-3e14ee08e8e5 | daex/lane6-ncaab-ncaaf-late-season | done, commit ad3ab68, 8/8 tests |

Wave 2 transcripts: `research/daex_cloud/outputs/wave2/transcripts/`. Some Wave 2 file diffs were saved empty, so the file contents still need harvesting from the computers.

Copilot runs in ask mode. File reads and edits were approved for the session. Each shell command (git, python3 tests, commits) had to be approved one at a time, and it was approved only after checking it was local and harmless. A lane left waiting on a shell approval sits idle until someone approves it.

### Wave 3 started
| Lane | Computer | Chat | Branch | Status |
|---|---|---|---|---|
| 7 MLB 2027 umpire/park/weather (CLA-121/095) | lane2-combo-multiplier (00rgvozd9z) | fb9d2ed8-ba74-4248-84be-459900282c18 | daex/lane7-mlb-umpire-park | running at 10:13 PM PT |

lane1-placement-audit and lane3-nba-ceiling-risk are idle after finishing Wave 2. No further briefs are queued.

### Port 8787
Any `daex` command can restart the local brain, and it binds 0.0.0.0:8787. At about 10:04 PM PT `ade serve` (pid 2003361) was holding 8787 and nothing else was listening there. `daex brain stop` was run then, and it must be run again at the end of every DAEX session.


## Update: Dec 26, 2026, 10:25 PM PT (Wave 3 done, Wave 4 launched on all 3 computers)

### Account & capacity (live CLI, 10:25 PM PT)
- Pro plan: 6,000 of 6,000 credits left (resets 2027-01-27); plus 100 earned credits.
- Cloud computers: 3 of 10 in use, **3 of 3 awake** (all Small Linux 2 CPU / 4 GB, free).
- Agent CLI new-computer launches: 0 of 3 left today (`machinesPerDay: 3`, `unattendedSpend: true`, `maxShape: 4x16`).

### Wave 3 finished & harvested
| Lane | Computer | Chat | Branch | Commit | Result |
|---|---|---|---|---|---|
| 7 MLB 2027 umpire/park/weather (CLA-121/095) | lane2-combo-multiplier (00rgvozd9z) | fb9d2ed8-ba74-4248-84be-459900282c18 | daex/lane7-mlb-umpire-park | 9cd7592 | **done**, 23/23 tests pass; transcript saved at `outputs/wave3/transcripts/lane7_fb9d2ed8.json` (471 KB), `lane7_mlb_umpire_bum.py` reconstructed; other files retained on computer + `daex cloud backups` |

### New briefs added (local commit only — NO push)
- `/workspace/daex-cloud-bundles` local commit `bfef9a6` (zero push to remote, `/workspace/master-betting` untouched with no remote):
  - `bundles/LANE8_nfl_walkforward_features_cla129_137.md` (NFL walk-forward validation & PIT leakage audit, avoiding overlap with Freebuff `fbq777`)
  - `bundles/LANE9_nba_walkforward_features_cla138_148.md` (NBA walk-forward validation & PIT leakage audit, avoiding overlap with Lane 3 CLA-109)
  - `bundles/LANE10_nhl_walkforward_features_cla149_152.md` (NHL walk-forward validation & arena-bias/PP1 PIT audit, avoiding overlap with Lane 4)
- Covers **all 24 queued CLA items (CLA-129..152)** while CLA itself is in rate-limit backoff. Zero overlap with active Agent37 (`afl3/afl4`), Runpod (`batch02..05`), or Freebuff (`fbq777/778/781/782/831`).

### Wave 4 running (copilot / github-copilot/auto, Small, free — all 3 computers active)
| Lane | Computer | Chat | Target Branch | Status at 10:25 PM PT |
|---|---|---|---|---|
| 8 NFL WF features (CLA-129..137) | lane1-placement-audit (tisa1c3qka, Main checkout `52b27a4c`) | c0a7c0e3-abc0-4438-8ada-614e67eaf802 | daex/lane8-nfl-wf-features | running; session read & edit approvals granted, branch switch approved |
| 9 NBA WF features (CLA-138..148) | lane3-nba-ceiling-risk (6z9sbpegsu) | 2b608ea6-263b-4a63-85e7-fb5a1460d8b5 | daex/lane9-nba-wf-features | running; branch switch `daex/lane9-nba-wf-features` approved |
| 10 NHL WF features (CLA-149..152) | lane2-combo-multiplier (00rgvozd9z) | 7d83b94a-3fd3-46c6-8b8d-e1f74a68ac03 | daex/lane10-nhl-wf-features | running; session read approval granted |

### Note for next wave run
- Copilot runs in `ask` mode; next fire should approve safe local file edits/reads/Python tests/local commits (NEVER git push, PRs, or external DB/network access) for Lanes 8, 9, and 10, harvest any finished outputs, and pull remaining Wave 2/3 files with empty transcript diffs from the cloud computers if needed.
- Always run `daex` mutations sequentially against the local brain socket (parallel calls can trigger transient `brain_connection_lost`).
- Once daily CLI launch slots reset (3/day), launch Medium (4 CPU / 8 GB, 10 credits/hr) or Large (25 credits/hr) DAEX Cloud lanes to put the 6,000 monthly Pro credits to work.

## Update: Dec 27, 2026, 12:35 AM PT (Wave 4 finished & harvested, Wave 5 launched)

### Account, usage limits & capacity (live CLI, Dec 27 2026 ~12:20–12:34 AM PT)
- Pro plan: **6,000 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**.
- Cloud computers: 3 of 10 in use, **3 of 3 awake** (all Small Linux 2 CPU / 4 GB, free — 0 credits/hr).
- Agent CLI new-computer launches: **0 of 3 left today** (`machinesPerDay: 3`, `unattendedSpend: true`, `maxShape: 4x16`). Cannot spin up new Medium/Large computers until daily quota resets.
- Provider usage snapshot (`daex usage limits --text`):
  - **Claude** (`<redacted-email>`, Claude Max): Weekly 78% left (Fable 60%), resets in 3d. (Still requires cloud sign-in before use on cloud computers.)
  - **Codex** (`<redacted-email>`, ChatGPT Free): Monthly 0% left, resets in 13d 17h.
  - **Copilot** (`individual`): Monthly 0% reported on quota bar (resets in 4d 15h), **but `github-copilot/auto` continues to execute Wave 4 & Wave 5 normally**.
  - **OpenCode**: 5-hour 99% left (resets 2h 39m), Weekly 53% left (resets 15h 39m), Monthly 50% left (resets 20d 20h). Note: `daex chat models --provider opencode --json` returned `[]` on the current CLI context.

### Wave 4 finished & harvested (25/25 unit tests pass, local commits only — NO push)
| Lane | Computer | Chat | Branch | Commit | Result |
|---|---|---|---|---|---|
| 8 NFL WF features (CLA-129..137) | lane1-placement-audit (`tisa1c3qka`) | `c0a7c0e3-abc0-4438-8ada-614e67eaf802` | `daex/lane8-nfl-wf-features` | `0cb323a` | **done**, 9/9 tests pass; transcript saved at `outputs/wave4/transcripts/lane8_c0a7c0e3.json` |
| 9 NBA WF features (CLA-138..148) | lane3-nba-ceiling-risk (`6z9sbpegsu`) | `2b608ea6-263b-4a63-85e7-fb5a1460d8b5` | `daex/lane9-nba-wf-features` | `cfd9ea7` | **done**, 9/9 tests pass; Brier 0.1675 → 0.1653, log loss 0.5069 → 0.5005; leaked row rejected; transcript saved at `outputs/wave4/transcripts/lane9_2b608ea6.json` |
| 10 NHL WF features (CLA-149..152) | lane2-combo-multiplier (`00rgvozd9z`) | `7d83b94a-3fd3-46c6-8b8d-e1f74a68ac03` | `daex/lane10-nhl-wf-features` | `98a1d258` | **done**, 7/7 tests pass; backed up via `daex cloud backups` (14.8 KB bundle / 44.7 KB patch); transcript saved at `outputs/wave4/transcripts/lane10_7d83b94a.json` |

Wave 4 summary: `research/daex_cloud/outputs/wave4/README.md`.
`daex cloud backups` confirms cloud-saved unpushed bundles exist for: `lane1-placement-audit` (`e826ae72`), `daex/lane4-nhl-goalie-tail` (`d35132bd`), `daex/lane6-ncaab-ncaaf-late-season` (`ad3ab689`), `daex/lane7-mlb-umpire-park-kept` (`9cd75927`), and `daex/lane10-nhl-wf-features` (`98a1d258`). (Note: `daex/lane8-nfl-wf-features` backup still showed `bac92c39` before sync caught up.)

### New Wave 5 briefs added (local commit only — NO push)
- `/workspace/daex-cloud-bundles` local commit `e1eab9d` (zero push to remote; `/workspace/master-betting` untouched with no remote):
  - `bundles/LANE11_ncaab_tempo_pace_cla162_164.md` (NCAAB tempo suppression, pace control & possession-type WF harness — CLA-162..164)
  - `bundles/LANE12_mlb_pitch_matchup_cla165_170.md` (MLB 2027 pitch-matchup, CSW%, chase, barrel/pull-air, TTO quick-hook survival, velo/spin decline & umpire called-strike WF harness — CLA-165..170)
  - `bundles/LANE13_kalshi_booster_engine_cla171_179.md` (Core-6-sport Kalshi combo booster-leg engine, `*PROT` & exposure-cap guards, tight-liquidity filter, RFQ best-of-K multiplier simulator — CLA-171..179)
- Covers **all 18 queued CLA items (CLA-162..179)** with zero overlap against CLA-153..161, Freebuff, Agent37, or Runpod.

### Wave 5 running (copilot / `github-copilot/auto`, Small, free — all 3 computers active)
| Lane | Computer | Chat | Target Branch | Status at 12:35 AM PT |
|---|---|---|---|---|
| 11 NCAAB tempo/pace (CLA-162..164) | lane1-placement-audit (`tisa1c3qka`, lane `52b27a4c`) | `d3380e97-1033-4a5a-bfa6-a1111deb7a4f` | `daex/lane11-ncaab-tempo` | running; session read & write approved, branch created |
| 12 MLB 2027 pitch matchup (CLA-165..170) | lane2-combo-multiplier (`00rgvozd9z`, lane `5fb10a73`) | `66304aec-5a01-4ce5-ada7-ef6b4632867a` | `daex/lane12-mlb-matchup` | running; initial git status/skill-list command approved |
| 13 Kalshi booster engine (CLA-171..179) | lane3-nba-ceiling-risk (`6z9sbpegsu`, lane `e373458f`) | `2a62f86b-f95d-40a6-a1c1-df0542cbf88a` | `daex/lane13-booster-engine` | running; session read approved, branch created, note approved |

### Note for next wave run
- Pump safe local approvals (read/edit session-wide inside `daex-cloud-bundles`, safe local shell/python3/git/daex-note commands once) for Wave 5 Lanes 11, 12, and 13; save transcripts & commit hashes into `outputs/wave5/` once idle.
- Once daily CLI launch slots reset (`0 of 3 left` as of 12:34 AM PT; likely resets ~24h from first Wave 1 launches on Dec 26 ~9 PM PT or UTC day rollover), launch Medium (4 CPU / 8 GB, 10 credits/hr) or Large (25 credits/hr) DAEX Cloud lanes to actively use the 6,000 monthly Pro credits.

## Update: Dec 27, 2026, ~2:55 AM PT (Wave 5 finished & harvested, Wave 6 launched)

### Account, usage limits & capacity (live CLI, Dec 27 2026 ~2:25–2:55 AM PT)
- Pro plan: **6,000 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**.
- Cloud computers: 3 of 10 in use, **3 of 3 awake** (all Small Linux 2 CPU / 4 GB, free — 0 credits/hr).
- Agent CLI new-computer launches: **0 of 3 left today** (`machinesPerDay: 3`, `unattendedSpend: true`, `maxShape: 4x16`). Cannot spin up new Medium/Large computers until daily quota resets.
- Provider usage snapshot (`daex usage limits --text`):
  - **Claude** (`<redacted-email>`, Claude Max): Weekly 58% left (Fable 20%), resets in 2d 22h. (Still requires cloud sign-in before use on cloud computers.)
  - **Codex** (`<redacted-email>`, ChatGPT Free): Monthly 0% left, resets in 13d 15h.
  - **Copilot** (`individual`): Monthly 0% reported on quota bar (resets in 4d 13h), **but `github-copilot/auto` continues to execute Wave 5 & Wave 6 normally**.
  - **OpenCode**: 5-hour 95% left (resets 37m), Weekly 51% left (resets 13h 37m), Monthly 49% left (resets 20d 18h).

### Wave 5 finished & harvested (20/20 unit tests pass, local commits only — NO push)
| Lane | Computer | Chat | Branch | Commit | Result |
|---|---|---|---|---|---|
| 11 NCAAB tempo/pace (CLA-162..164) | lane1-placement-audit (`tisa1c3qka`) | `d3380e97-1033-4a5a-bfa6-a1111deb7a4f` | `daex/lane11-ncaab-tempo` | `db8119d` | **done**, 6/6 tests pass; CRLF normalized in CSV; backed up in `daex cloud backups` (1 commit not pushed); transcript saved at `outputs/wave5/transcripts/lane11_d3380e97.json` (9.9 KB) |
| 12 MLB 2027 pitch matchup (CLA-165..170) | lane2-combo-multiplier (`00rgvozd9z`) | `66304aec-5a01-4ce5-ada7-ef6b4632867a` | `daex/lane12-mlb-matchup` | `80fb4cc` | **done**, 7/7 tests pass; synthetic Brier **0.1485 → 0.1306**; future-dated velocity/injury row rejected; 10 files in `daex cloud backups`; transcript saved at `outputs/wave5/transcripts/lane12_66304aec.json` (9.7 KB) |
| 13 Kalshi booster engine (CLA-171..179) | lane3-nba-ceiling-risk (`6z9sbpegsu`) | `2a62f86b-f95d-40a6-a1c1-df0542cbf88a` | `daex/lane13-booster-engine` | `760d8d4` | **done**, 7/7 tests pass; 720 synthetic chronological slates through 2026-12-21 (pre-holdout); calibration-bound bug fixed; 7 files in `daex cloud backups`; transcript saved at `outputs/wave5/transcripts/lane13_2a62f86b.json` (9.7 KB) |

Wave 5 summary: `research/daex_cloud/outputs/wave5/README.md`. Cumulative Waves 1–5: **113/113 unit tests pass** across Lanes 1–13.

### New Wave 6 briefs added (local commit only — NO push)
- `/workspace/daex-cloud-bundles` local commit `9722bfc` (`main...origin/main [ahead 3]`, zero push to remote; `/workspace/master-betting` untouched with no remote):
  - `bundles/LANE14_nfl_qb_pressure_prototypes_cla217_222.md` (NFL QB accuracy, directional misses, pressure/blitz response & scramble vs man — CLA-217..222)
  - `bundles/LANE15_nfl_skill_usage_prototypes_cla223_227.md` (NFL WR/RB/TE first-read share, RZ snap share, 8+ box rate, YBC/contact & drop/route role — CLA-223..227)
  - `bundles/LANE16_nba_tracking_shot_prototypes_cla228_235.md` (NBA player-tracking rebound-chance conversion, contested reb, potential assists, wide-open 3PA, opp 3 allowance, drives & self-created shot share conservation — CLA-228..235)
- Covers **all 19 queued implementation prototypes (CLA-217..235)** from `research/claude_architect/queue.json` (remaining queued items CLA-213..216 are follow-through notes on CLA-170/171/172/174). Zero overlap with active Freebuff/Agent37/Runpod lanes.

### Wave 6 running (copilot / `github-copilot/auto`, Small, free — all 3 computers active)
| Lane | Computer | Chat | Target Branch | Status at ~2:55 AM PT |
|---|---|---|---|---|
| 14 NFL QB prototypes (CLA-217..222) | lane1-placement-audit (`tisa1c3qka`, lane `52b27a4c`) | `9fc48711-5ea3-4eb7-a29f-97b17dd362a1` | `daex/lane14-nfl-qb-prototypes` | running; session read & initial `daex-lanes-git` skill approved |
| 15 NFL skill prototypes (CLA-223..227) | lane2-combo-multiplier (`00rgvozd9z`, lane `5fb10a73`) | `8c156efd-2cd4-4205-89a4-473528bd1540` | `daex/lane15-nfl-skill-prototypes` | running; session read & initial `daex-lanes-git` skill approved |
| 16 NBA tracking prototypes (CLA-228..235) | lane3-nba-ceiling-risk (`6z9sbpegsu`, lane `e373458f`) | `2b1d7576-9ed7-47f0-b3ae-48bc7a62c8e7` | `daex/lane16-nba-tracking-prototypes` | running; initial skill list approved |

### Note for next wave run
- Pump safe local approvals (session read/write inside `daex-cloud-bundles`, safe local `python3` / `git` / `rm outputs/__pycache__` / `daex skill` / `daex chat note` commands once — NEVER `git push`, PRs, or external DB/network) for Wave 6 Lanes 14, 15, and 16.
- Remember: `daex chat status` returns exit code `1` for `IDLE` and `2` for `BLOCKED` — parse stdout text directly rather than treating non-zero exit code as timeout.
- Once daily CLI launch slots reset (`0 of 3 left` as of ~2:55 AM PT), spin up Medium (4 CPU / 8 GB, 10 credits/hr) or Large (25 credits/hr) DAEX Cloud lanes to put the 6,000 monthly Pro credits to work.

## Update: Dec 27, 2026, ~4:38 AM PT (Wave 6 finished & harvested, Wave 7 launched)

### Account & capacity (live CLI, Dec 27 2026 ~4:35 AM PT)
- Pro plan: **6,000 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**.
- Cloud computers: 3 of 10 in use, **3 of 3 awake** (all Small Linux 2 CPU / 4 GB, free — 0 credits/hr; woken from asleep at start of run).
- Agent CLI new-computer launches: **0 of 3 left today** (`machinesPerDay: 3`, `unattendedSpend: true`, `maxShape: 4x16`). Cannot launch new Medium/Large computers until daily quota resets.

### Wave 6 finished & harvested (27/27 unit tests pass, local commits only — NO push)
| Lane | Computer | Chat | Branch | Commit | Result |
|---|---|---|---|---|---|
| 14 NFL QB prototypes (CLA-217..222) | lane1-placement-audit (`tisa1c3qka`) | `9fc48711-5ea3-4eb7-a29f-97b17dd362a1` | `daex/lane14-nfl-qb-prototypes` | `3c1bd29` | **done**, 10/10 tests pass; 160 pre-holdout OOS rows; both leakage traps rejected; synthetic Brier **0.221631 → 0.217832** (ECE worsened, CI crossed 0 → honest no-promote); transcript saved at `outputs/wave6/transcripts/lane14_9fc48711.json` (8.6 KB) |
| 15 NFL skill prototypes (CLA-223..227) | lane2-combo-multiplier (`00rgvozd9z`) | `8c156efd-2cd4-4205-89a4-473528bd1540` | `daex/lane15-nfl-skill-prototypes` | `ac4ad07` | **done**, 9/9 tests pass; 560 synthetic legs strictly pre-holdout; future-dated snap-share row rejected; shrinkage trap verified; transcript saved at `outputs/wave6/transcripts/lane15_8c156efd.json` (7.8 KB) |
| 16 NBA tracking prototypes (CLA-228..235) | lane3-nba-ceiling-risk (`6z9sbpegsu`) | `2b1d7576-9ed7-47f0-b3ae-48bc7a62c8e7` | `daex/lane16-nba-tracking-prototypes` | `dc27411` | **done**, 8/8 tests pass; 180 examples through 2026-12-22 (pre-holdout); leakage & CLA-235 conservation failures demonstrated; mixed synthetic metrics reported honestly; backed up in `daex cloud backups`; transcript saved at `outputs/wave6/transcripts/lane16_2b1d7576.json` (9.4 KB) |

Wave 6 summary: `research/daex_cloud/outputs/wave6/README.md`. Cumulative Waves 1–6: **140/140 unit tests pass** across Lanes 1–16.

### New Wave 7 briefs added (local commit only — NO push)
- `/workspace/daex-cloud-bundles` local commit `c777b90` (`main...origin/main [ahead 4]`, zero push to remote; `/workspace/master-betting` untouched with no remote):
  - `bundles/LANE17_nba_foul_ft_referee_cla236_238.md` (NBA foul-trouble rate, opponent FT drawing & CTG usage, referee crew whistle rate — **CLA-236..238**)
  - `bundles/LANE18_nhl_sog_pp1_penalty_cla239_244.md` (NHL shot-attempt-to-SOG conversion, opponent shot-blocking rate, arena official-scorer SOG bias, PP1 TOI share, pregame projected PP1 unit changes, team/player penalty-drawing rate — **CLA-239..244**)
  - `bundles/LANE19_kalshi_prot_calibration_and_slip_guards.md` (Cross-sport core-6 `*PROT` & Protected Picks validator, exposure-cap player-substitution router, Dabble 16-leg correlation-penalty estimator, dollar-only stakes, PIT/holdout gate & recalibration harness)
- Covers **all 9 newly queued implementation prototypes (CLA-236..244)** from `research/claude_architect/queue.json` plus end-to-end slip-level portfolio guardrails.

### Wave 7 running (copilot / `github-copilot/auto`, Small, free — all 3 computers active)
| Lane | Computer | Chat | Target Branch | Status at ~4:38 AM PT |
|---|---|---|---|---|
| 17 NBA foul/FT/ref prototypes (CLA-236..238) | lane1-placement-audit (`tisa1c3qka`, lane `52b27a4c`) | `909c3b09-6c8f-430b-85ff-3911fd3d7886` | `daex/lane17-nba-foul-ref-prototypes` | running; session rw approved, branched from local `main` |
| 18 NHL SOG/PP1/penalty prototypes (CLA-239..244) | lane2-combo-multiplier (`00rgvozd9z`, lane `5fb10a73`) | `d40673a9-2b1a-4a83-b7ee-f76817ebc0d3` | `daex/lane18-nhl-sog-pp1-prototypes` | running; session rw approved, branched from local `main` |
| 19 Cross-sport *PROT & slip guards | lane3-nba-ceiling-risk (`6z9sbpegsu`, lane `e373458f`) | `1d51e329-3b67-449e-a203-b1879131ce35` | `daex/lane19-slip-guardrails` | running; session rw approved, branched from local `main` |

### Note for next wave run
- Pump safe local approvals (session read/write inside `daex-cloud-bundles`, safe local `python3` / `git` excluding push/remote/PR / `rm outputs/__pycache__` / `daex skill` / `daex chat note`) for Wave 7 Lanes 17, 18, and 19.
- Wake any asleep cloud computers before checking chat status.
- Export transcripts to `outputs/wave7/transcripts/` and verify `daex cloud backups` once idle.
- Re-check `daex cloud status --text` for daily CLI launch slot reset (`0 of 3 left` as of ~4:35 AM PT) to spin up Medium/Large DAEX Cloud lanes once available.


## Update: Dec 27, 2026, ~6:28 AM PT (Wave 7 finished & harvested, Wave 8 launched)

### Account, usage limits & capacity (live CLI, Dec 27 2026 ~6:15–6:28 AM PT)
- Pro plan: **6,000 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**.
- Cloud computers: 3 of 10 in use, **3 of 3 awake** (all Small Linux 2 CPU / 4 GB, free — 0 credits/hr; woken from asleep at start of run and updated to `ade@302 stable, up to date`).
- Headless Medium launch test (`daex chat create --machine cloud --size medium`): returned `cloud_declined` ("A new computer starts only with the person's yes. Start it in the DAEX app ... or ask for it in a DAEX chat"). Same confirmation policy applies to `resize`, so all 3 existing awake Small computers stay in continuous rotation with zero interruption to Blaine.
- Provider usage snapshot (`daex usage limits --text`):
  - **Claude** (`<redacted-email>`, Claude Ultra): Weekly **89% left** (Fable 81%), resets in 2d 18h. (Requires cloud sign-in before use on cloud computers.)
  - **Codex** (`<redacted-email>`, ChatGPT Free): Monthly 0% left, resets in 13d 11h.
  - **Copilot** (`individual`): Monthly 0% reported on quota bar (resets in 4d 9h), **but `github-copilot/auto` continues to execute Wave 7 & Wave 8 normally**.

### Wave 7 finished & harvested (27/27 unit tests pass, local commits only — NO push)
| Lane | Computer | Chat | Branch | Commit | Result |
|---|---|---|---|---|---|
| 17 NBA foul/FT/ref prototypes (CLA-236..238) | lane1-placement-audit (`tisa1c3qka`) | `909c3b09-6c8f-430b-85ff-3911fd3d7886` | `daex/lane17-nba-foul-ref-prototypes` | `c0dc58a` | **done**, 8/8 tests pass; 2,560 pre-holdout rows; leakage/signal checks pass; honest no-promote (log loss & ECE worsened, CI crosses 0); backed up in `daex cloud backups` (4 files not pushed); transcript saved at `outputs/wave7/transcripts/lane17_909c3b09.json` (13 KB) |
| 18 NHL SOG/PP1/penalty prototypes (CLA-239..244) | lane2-combo-multiplier (`00rgvozd9z`) | `d40673a9-2b1a-4a83-b7ee-f76817ebc0d3` | `daex/lane18-nhl-sog-pp1-prototypes` | `7459fea` | **done**, 10/10 tests pass; 6,720 LF-only rows; Dec 28–Feb 25 holdout excluded; transcript saved at `outputs/wave7/transcripts/lane18_d40673a9.json` (14 KB) |
| 19 Cross-sport *PROT & slip guards | lane3-nba-ceiling-risk (`6z9sbpegsu`) | `1d51e329-3b67-449e-a203-b1879131ce35` | `daex/lane19-slip-guardrails` | `47fa4e1` | **done**, 9/9 tests pass; 1,440 pre-cutoff rows across all 6 core sports; transcript saved at `outputs/wave7/transcripts/lane19_1d51e329.json` (13 KB) |

Wave 7 summary: `research/daex_cloud/outputs/wave7/README.md`. Cumulative Waves 1–7: **167/167 unit tests pass** across Lanes 1–19.

### New Wave 8 briefs added (local commit only — NO push)
- `/workspace/daex-cloud-bundles` local commit `a754584` (`main...origin/main [ahead 5]`, zero push to remote; `/workspace/master-betting` untouched with no remote):
  - `bundles/LANE20_nhl_penalty_ref_oz_en_cla245_248.md` (NHL penalty/PP value, ref whistle rate, O-zone start % conservation, empty-net TOI share — **CLA-245..248**)
  - `bundles/LANE21_ncaab_foul_bench_tempo_cla249_254.md` (NCAAB foul drawing vs opp foul rate, bench depth & continuity, minutes stability, tempo suppression, possession length & transition freq, charted possession types — **CLA-249..254**)
  - `bundles/LANE22_nfl_ncaaf_mlb_combo_tail_audit.md` (Cross-sport core-6 placement-path gate, RFQ best-of-K EV-vs-hit-probability calibration comparator, post-mortem leg attribution engine)
- Covers **all 10 newly queued CLA prototypes (CLA-245..254)** from `research/claude_architect/queue.json` plus end-to-end placement-path & post-mortem attribution.

### Wave 8 running (copilot / `github-copilot/auto`, Small, free — all 3 computers active)
| Lane | Computer | Chat | Target Branch | Status at ~6:27 AM PT |
|---|---|---|---|---|
| 20 NHL penalty/ref/OZ/EN (CLA-245..248) | lane1-placement-audit (`tisa1c3qka`, lane `52b27a4c`) | `8cadf089-5cb1-438c-9d10-7b55922de132` | `daex/lane20-nhl-penalty-oz-en` | running; session rw approved, branched from local `main` |
| 21 NCAAB micro prototypes (CLA-249..254) | lane2-combo-multiplier (`00rgvozd9z`, lane `5fb10a73`) | `3da998a9-5353-4786-9048-b6f866fd01c6` | `daex/lane21-ncaab-micro-prototypes` | running; session rw approved, branched from local `main` |
| 22 Core-6 placement/tail/post-mortem | lane3-nba-ceiling-risk (`6z9sbpegsu`, lane `e373458f`) | `dbfee9c6-4add-4cff-bca1-2cfc01a65826` | `daex/lane22-placement-tail-postmortem` | running; session read approved, branched from local `main` |

### Note for next wave run
- Pump safe local approvals (session read/write inside `daex-cloud-bundles`, safe local `python3` / `git` excluding push/remote/PR, `rm outputs/__pycache__`, `daex chat note`) for Wave 8 Lanes 20, 21, and 22.
- Wake any asleep cloud computers before checking chat status (use `--working-directory /workspace/daex-cloud-bundles`).
- Export transcripts to `outputs/wave8/transcripts/` and verify `daex cloud backups` once idle.
- Note: headless `daex chat create --machine cloud --size medium` returns `cloud_declined` (requires user yes in DAEX app/chat), so reuse the 3 existing awake Small computers unless Blaine starts a Medium/Large computer in the DAEX app.


## Update: Dec 27, 2026, ~12:27 PM PT (Wave 8 finished & harvested, Wave 9 launched)

### Account, usage limits & capacity (live CLI, Dec 27 2026 ~12:20–12:27 PM PT)
- Pro plan: **6,000 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**.
- Cloud computers: 3 of 10 in use, **3 of 3 awake** (all Small Linux 2 CPU / 4 GB, free — 0 credits/hr; woken from asleep at start of run).
- `alwaysAllow`: empty (`[]`). Headless new Medium/Large cloud launches still require user yes in DAEX app/chat, so all 3 existing awake Small computers stay in continuous rotation.
- Provider usage snapshot (`daex usage limits --text`):
  - **Claude** (`<redacted-email>`, Claude Ultra): Weekly **47% left** (Fable 0%), resets in 2d 12h.
  - **Codex** (`<redacted-email>`, ChatGPT Free): Monthly 0% left, resets in 13d 5h.
  - **Copilot** (`individual`): Monthly 0% reported on quota bar (resets in 4d 3h), **but `github-copilot/auto` continues to execute Wave 8 & Wave 9 normally**.
  - **OpenCode**: 5-hour **93% left** (resets 1h 16m), Weekly **47% left** (resets 3h 39m), Monthly **47% left** (resets 20d 8h).

### Wave 8 finished & harvested (41/41 unit tests pass, local commits only — NO push)
| Lane | Computer | Chat | Branch | Commit | Result |
|---|---|---|---|---|---|
| 20 NHL penalty/ref/OZ/EN (CLA-245..248) | lane1-placement-audit (`tisa1c3qka`) | `8cadf089-5cb1-438c-9d10-7b55922de132` | `daex/lane20-nhl-penalty-oz-en` | `380a1e8` | **done**, 12/12 tests pass; 7 files (+1,607 lines); clean worktree; transcript saved at `outputs/wave8/transcripts/lane20_8cadf089.json` (463 KB) |
| 21 NCAAB micro prototypes (CLA-249..254) | lane2-combo-multiplier (`00rgvozd9z`) | `3da998a9-5353-4786-9048-b6f866fd01c6` | `daex/lane21-ncaab-micro-prototypes` | `3b92484` | **done**, 13/13 tests pass; LF-only exports; clean worktree; transcript saved at `outputs/wave8/transcripts/lane21_3da998a9.json` (422 KB) |
| 22 Core-6 placement/tail/post-mortem | lane3-nba-ceiling-risk (`6z9sbpegsu`) | `dbfee9c6-4add-4cff-bca1-2cfc01a65826` | `daex/lane22-placement-tail-postmortem` | `06a9098` | **done**, 16/16 tests pass; 7 files (+1,240 lines), 360 conserved attribution rows across all 6 core sports; clean worktree; transcript saved at `outputs/wave8/transcripts/lane22_dbfee9c6.json` (289 KB) |

Wave 8 summary: `research/daex_cloud/outputs/wave8/README.md`. Cumulative Waves 1–8: **208/208 unit tests pass** across Lanes 1–22.

### New Wave 9 briefs added (local commit only — NO push)
- `/workspace/daex-cloud-bundles` local commit `7063825` (zero push to remote; `/workspace/master-betting` untouched with no remote):
  - `bundles/LANE23_mlb_fatigue_tto_bum_cla307_308_289.md` (MLB pitcher velo/spin decline, TTO quick-hook index & BUM umpire metric — **CLA-307, CLA-308, CLA-289**)
  - `bundles/LANE24_kalshi_booster_curve_cla295_306.md` (Kalshi combo eligibility, booster-leg marginal curve & all-sport booster engine — **CLA-295..306**)
  - `bundles/LANE25_devig_copula_calib_cla280_282.md` (Cross-sport devigging benchmark, tail-copula correlation & walk-forward calibration suite — **CLA-280..282**)

### Wave 9 running (copilot / `github-copilot/auto`, Small, free — all 3 computers active)
| Lane | Computer | Chat | Target Branch | Status at ~12:27 PM PT |
|---|---|---|---|---|
| 23 MLB fatigue/TTO/BUM (CLA-307/308/289) | lane1-placement-audit (`tisa1c3qka`, lane `52b27a4c`) | `1c13c6ca-d5cb-4495-a631-b620fcd6db32` | `daex/lane23-mlb-fatigue-tto-bum` | running; session read & `git switch -c` approved |
| 24 Kalshi booster curve (CLA-295..306) | lane2-combo-multiplier (`00rgvozd9z`, lane `5fb10a73`) | `d9203587-7b91-46c1-9ad0-2341e7cfc969` | `daex/lane24-kalshi-booster-curve` | running; session read & `git switch -c` approved |
| 25 Devig/copula/calib (CLA-280..282) | lane3-nba-ceiling-risk (`6z9sbpegsu`, lane `e373458f`) | `e31e7c74-d8f4-4058-bef5-9c35c094cf87` | `daex/lane25-devig-copula-calib` | running; session read & `git switch -c` approved |

### Note for next wave run
- Pump safe local approvals (session read/write inside `daex-cloud-bundles`, safe local `python3` / `git switch` / `git add` / `git commit` excluding push/remote/PR, `rm -rf outputs/__pycache__`, `daex chat note`) for Wave 9 Lanes 23, 24, and 25.
- Wake any asleep cloud computers before checking chat status.
- Export transcripts to `outputs/wave9/transcripts/` and verify `daex cloud backups` once idle.
- Keep reusing the 3 existing awake Small computers unless Blaine starts a Medium/Large computer in the DAEX app (headless `--machine cloud --size medium` still requires user confirmation).


## Update: Dec 27, 2026, ~10:18 PM PT (daex_247 harvest + Copilot HTTP 402 BLOCKER)

### Account, credits & provider usage (live CLI, Dec 27 2026 ~10:14 PM PT)
- Pro plan: **6,000 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits** (never expire). Ads ON (20% discount: Medium 8 cr/hr, Large 20 cr/hr).
- Cloud computers: 3 of 10 in use, **3 of 3 awake** (all Small Linux 2 CPU / 4 GB, free — 0 cr/hr, `ade@304 stable, up to date`, disk/memory/route healthy).
- Headless new Medium/Large cloud launch remains gated by DAEX app confirmation (`cloud_declined`).
- Provider usage limits (`daex usage limits --text`):
  - **Copilot** (`individual`): **Monthly 0% left (resets in 3d 17h) — NOW HARD-BLOCKED with HTTP 402 `quota_exceeded` on all 3 lanes as of ~10:13 PM PT Dec 27!**
  - **Codex** (`<redacted-email>`, ChatGPT Free): Monthly **0%**, resets in 12d 19h (used up).
  - **Claude** (`<redacted-email>`, Claude Ultra): Weekly **38% left (Fable 0%)**, resets in 2d 2h (requires cloud sign-in before use on DAEX Cloud computers).
  - **OpenCode**: 5-hour **99%**, Weekly **100%**, Monthly **47%** (local `providers status` reports: *"OpenCode's provider list was not read yet. Open its model picker once."* Cloud free models previously required enabling DAEX Free Models in the app.)

### Wave 10 summary (backfilled from `outputs/wave10/README.md`)
- Redirected from Wave 9 chats onto real Kalshi/aggregate audits; **45/45 unit tests pass** (Lanes 26–28: commits `875102a`, `553edfe`, `2ae60a0`; cumulative Waves 1–10: **253/253 tests pass**). Transcripts in `outputs/wave10/transcripts/`.

### 24/7 Daemon (`daex_247_daemon.py`, pid 344906) & Harvest (`outputs/daex247_harvest/`)
- Active since ~8:55 PM PT Dec 27 using isolated `ade --role cto serve --port 8788 --no-sync` (pid 3652635, bound to `127.0.0.1:8788` only — port 8787 remains cleanly owned by `app.py`, pid 218574).
- Progress before Copilot HTTP 402: **27 tasks completed**, **638 safe approvals**, **7 out-of-scope requests denied**.
- Read-only harvest digest saved at `outputs/daex247_harvest/digest_20261227_2215.md` (plus latest transcript JSONs: lane1 3.25 MB, lane2 6.92 MB, lane3 4.98 MB).
- Latest verified local commits harvested (NO push to remote, NO PRs, NO live DBs):
  - **Lane 1** (`tisa1c3qka`, chat `1c13c6ca`): `b791304` (19/19 tests), `be65f22` (17/17 tests), `fc77b39` (18/18 tests), `0163db0` (16/16 tests) — sharp-discounts proxy 0/18 survived BH; winning-side paired ML unevaluable; maker-fills 4/48 modeled BH pass (not observed fills).
  - **Lane 2** (`00rgvozd9z`, chat `d9203587`): `da7a364` (12/12 tests), `9d48989` (12/12 tests), `6cc604c` (14/14 tests), `c8c8171` (14/14 tests) — no train-selected NCAAB/NFL/NCAAF rule profitable in both test and holdout; 8/12-leg RFQ ratio 0.862 lost money OOS; train-selected policy no-trade.
  - **Lane 3** (`6z9sbpegsu`, chat `e31e7c74`): `a3d810b` (12/12 tests), `a395226` (11/11 tests), `4c2ef3d` (13/13 tests), `222e0af` (10/10 tests), sharp-discounts Wave 13 (14/14 tests) — KILL on `edge_2pp_spread_le_2pp` (−1.642% test / −0.458% holdout) and `market_player_ask_85_90` (−0.586% test / −1.001% holdout); observed residual correlation NFL same-player 0.271 (n=11,580), NBA same-game 0.127 (n=41,613).
- **Queued standalone briefs awaiting capacity**: `bundles/LANE29..31` (CLA-302..308, CLA-312..320) and `outputs/wave11_prompts/` (do NOT mix into `daex_247_daemon.py` Kalshi CSV queue).

### Active Blocker — Blaine Action Needed
All 3 Copilot lanes hit hard monthly quota exhaustion at ~10:13 PM PT Dec 27, 2026:
- `lane3-nba-ceiling-risk` (`e31e7c74`): `daex247_00026` failed at **10:13:04 PM PT** (`HTTP 402 · quota_exceeded`)
- `lane2-combo-multiplier` (`d9203587`): `daex247_00028` failed at **10:13:39 PM PT** (`HTTP 402 · quota_exceeded`)
- `lane1-placement-audit` (`1c13c6ca`): `daex247_00027` failed at **10:13:41 PM PT** (`HTTP 402 · quota_exceeded`)

Note: `daex_247_daemon.py` (pid 344906) and its isolated port-8788 `--no-sync` brain (pid 3652635) were left untouched to avoid killing pre-existing processes. To resume continuous DAEX Cloud throughput before Copilot resets (~Dec 31, 3 PM PT), Blaine needs to do one of:
1. Sign in to **Claude Code** on the DAEX Cloud computers (38% weekly Claude Ultra left), OR
2. Enable **DAEX Free Models / OpenCode** in the DAEX app (OpenCode shows 99% 5h / 100% weekly / 47% monthly left), OR
3. Start/authorize Medium/Large cloud computers or top up Copilot/Codex quota in the DAEX app.

## Update: Dec 28, 2026, ~12:22 AM PT (Wave 11 launched on 2x 32GB cloud computers — 4 parallel non-Copilot lanes)

### Account, credits & provider usage (live CLI, Dec 28 2026 ~12:17 AM PT)
- Pro plan: **5,967 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits** (never expire). Ads ON (20% discount: Standard 4 CPU / 32 GB = 23 cr/hr with ads, 29 no ads).
- Cloud computers: **5 of 10 in use, 5 of 5 awake**:
  - 2x **Standard 4 CPU / 32 GB** (`owdxcbmeb7`, `tilsgsykn9`, currently named `Ready Check Print Cpu Ram`, 23 cr/hr each with ads)
  - 3x **Small 2 CPU / 4 GB** (`tisa1c3qka`, `00rgvozd9z`, `6z9sbpegsu`, free — 0 cr/hr)
- `daex usage limits --text` (Dec 28 ~12:13 AM PT):
  - **Claude** (`<redacted-email>`, Claude Ultra / `pass-7a18efd33504` on cloud): Weekly **31% left** (Fable 0%), resets in 2d — **WORKS in `bypassPermissions` on `owdxcbmeb7`!**
  - **OpenCode** (`opencode/opencode-go/deepseek-v4.1-flash`): 5h **99%**, Weekly **100%**, Monthly **47%** — **WORKS in `full-auto` on both `owdxcbmeb7` and `tilsgsykn9`!**
  - **Grok** (`xai/grok-4.7`): **WORKS in `full-auto` on `owdxcbmeb7`!**
  - **Copilot** (`individual`): Monthly **0%**, resets in 3d 15h (~Dec 31 3 PM PT) — **CONFIRMED HARD-BLOCKED HTTP 402 `quota_exceeded`** (verified on `lane1` seq 27–32 through `2026-12-28T08:16:44Z`).
  - **Codex** (`<redacted-email>`, ChatGPT Free): Monthly **0%**, resets in 12d 17h.

### Wave 11 running in parallel on 32 GB computers (zero Copilot dependency, zero permission stalls)
Prior Copilot attempts on Lanes 29–31 (`e772ea64`, `5a27a00f`, `08c19e8e`) stalled before completion. All 4 Wave 11 lanes dispatched & verified actively streaming (`phase: running`, `requests: []`, elapsed ~141–146s, lastActivity 34ms–19.8s ago):

| Lane | Computer (Size) | Chat | Provider / Model | Mode | Output Dir / Branch | Topic |
|---|---|---|---|---|---|---|
| 29 NFL QB leg-selection rules (CLA-312..317) | `owdxcbmeb7` (4 CPU / 32 GB) | `d99e40b1-f791-4465-b846-bc9508e2983b` | `claude` / `claude-sonnet-5-6` (`pass-7a18efd33504`) | `bypassPermissions` | `outputs/lane29/` (shared worktree, no git write) | QB accuracy/misses/catchable/pressure/blitz/scramble rules + `*PROT` & Dabble 16-leg |
| 30 NFL skill leg-selection rules (CLA-318..320) | `owdxcbmeb7` (4 CPU / 32 GB) | `dc89a570-d563-4857-9eff-054a5e71232a` | `opencode` / `deepseek-v4.1-flash` | `full-auto` | `outputs/lane30/` (shared worktree, no git write) | WR/RB/TE usage, RZ, box rate, exposure-cap substitution + `*PROT` & Dabble 16-leg |
| 31 Kalshi marginal-leg & MLB hook (CLA-302..308) | `owdxcbmeb7` (4 CPU / 32 GB) | `2c4f44c0-1cd1-4dab-8ede-8869039da866` | `grok` / `grok-4.7` | `full-auto` | `outputs/lane31/` (shared worktree, no git write) | Marginal-leg EV/hit-prob delta & MLB fatigue/TTO quick-hook prototype |
| 32 Cross-sport transfer & walk-forward (CLA-520..534) | `tilsgsykn9` (4 CPU / 32 GB) | `1268827b-c010-4729-b51b-1ba59142005c` | `opencode` / `deepseek-v4.1-flash` | `full-auto` | `outputs/lane32/` on branch `daex/lane32-cross-sport-transfer-cla520-534` | NHL shot/SOG/PP1/penalty/ref/OZ/EN & NCAAB foul/bench/tempo/possession transfer + >=6k-row walk-forward BH-FDR stress test |

### New brief added (local commit only — NO push)
- `/workspace/daex-cloud-bundles` local commit `df1ca2e` (`main...origin/main [ahead 8]`, zero push to remote; `/workspace/master-betting` has no remote):
  - `bundles/LANE32_cross_sport_transfer_cla520_534.md` (covers 15 newly queued `CLA-520..534` items from `research/claude_architect/queue.json`).

### Operational notes for next wave run
- **Harvest Wave 11** (`d99e40b1`, `dc89a570`, `2c4f44c0` on `owdxcbmeb7`, and `1268827b` on `tilsgsykn9`) once idle: export transcripts to `outputs/wave11/transcripts/` and pull/verify `outputs/lane29..32/`.
- **Note on `owdxcbmeb7` shared worktree**: Lanes 29–31 were explicitly instructed NOT to run `git switch/checkout/add/commit` so they don't collide. Commit/archive harvested files cleanly once all 3 are idle.
- **Note on `daex_247_daemon.py` (pid 657840)**: still running pre-existing; note two issues for future maintenance (not killed here): (1) Lanes 1–3 (`tisa1c3qka`, `00rgvozd9z`, `6z9sbpegsu`) keep bouncing off Copilot HTTP 402 `quota_exceeded` (seq 27–32); (2) `check_lane()` passes display name `lane4-32gb-claude` / `lane5-32gb-opencode` to `chat list --machine <name>`, causing `machine_not_found` against `owdxcbmeb7` / `tilsgsykn9`. Fix requires renaming or using `instanceId` once safe to restart.
- **Note on `~/.ade/sock` vs `~/.daex/sock`**: both share the same socket (`gh-token-3652635.sock`). Running `/home/box/.ade/bin/daex brain stop` at end of routine stops the local port-8788 server; port 8787 remains cleanly owned by `app.py` (pid 218574).


## Update: Dec 28, 2026, ~2:46 AM PT (Wave 11 harvested, Wave 12 launched on the two 32 GB computers)

### Account, credits & capacity (live CLI, Dec 28 2026 ~2:44 AM PT)
- Pro plan: **5,889 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**. Ads on (Standard 4 CPU / 32 GB = 23 credits/hr with ads, 29 at full price).
- Cloud computers: **5 of 10 in use, 5 awake** after waking the two asleep 32 GB computers (`owdxcbmeb7`, `tilsgsykn9`) and the small lanes.
  - 2x Standard 4 CPU / 32 GB: `owdxcbmeb7`, `tilsgsykn9`
  - 3x Small 2 CPU / 4 GB: `tisa1c3qka`, `00rgvozd9z`, `6z9sbpegsu`
- `daex cloud status` says a new lane can start now. No new computer was launched, because earlier headless Medium/Large launches required Blaine's confirmation in the DAEX app. Existing 32 GB computers were reused instead.
- Provider limits: Claude weekly **26% left**; OpenCode 5-hour **93%**, weekly **98%**, monthly **46%**; Copilot monthly **0%** (still HTTP 402 on the small Copilot chats); Codex monthly **0%**.

### Wave 11 harvested
Files are in `research/daex_cloud/outputs/wave11/` (lane29/, lane30/, lane31/, lane32/, transcripts/, README.md). **98/98 unit tests pass** locally.

| Lane | Computer | Chat | Provider | Result |
|---|---|---|---|---|
| 29 NFL QB leg-selection (CLA-312..317) | owdxcbmeb7 | d99e40b1-f791-4465-b846-bc9508e2983b | claude / claude-sonnet-5-6 | done, **20/20**, no commit (shared worktree). Synthetic only; thresholds not shown to improve hit rate. |
| 30 NFL skill leg-selection (CLA-318..320) | owdxcbmeb7 | dc89a570-d563-4857-9eff-054a5e71232a | opencode / deepseek-v4.1-flash | done, **30/30**, no commit. Harvested byte sizes match the lane report. |
| 31 Kalshi marginal-leg & MLB hook (CLA-302..308) | owdxcbmeb7 | 2c4f44c0-1cd1-4dab-8ede-8869039da866 | grok / grok-4.7 | done, **19/19**. Exact files recovered; SHA-256 matches cloud copies. 27-day synthetic lattice does not support promotion. |
| 32 Cross-sport transfer (CLA-520..534) | tilsgsykn9 | 1268827b-c010-4729-b51b-1ba59142005c | opencode / deepseek-v4.1-flash | done, **29/29**, local commit `95d1a01256bcba1f249a4af30c408be5f73d2c77`. Baseline Brier 0.236064; all15_full Brier 0.227822; 18/29 BH survivors at q=0.10. Synthetic. |

### Small Copilot lanes
- `daex_247_daemon.py` is still running and still dispatching to the three Small computers. Those Copilot turns still fail immediately with HTTP 402 `quota_exceeded` (lane 2 task daex247_00085 and lane 3 task daex247_00086 at about 2:15 AM PT). The daemon was left running and was not restarted.
- No pending approvals on the Wave 11/12 chats.

### Wave 12 launched (existing chats, no new computers)
Local bundles commit `5fe84c6` (ahead of origin, **not pushed**). `/workspace/master-betting` still has no git remote.

| Lane | Computer | Chat | Provider | Output | Topic | Status ~2:45 AM PT |
|---|---|---|---|---|---|---|
| 33 GB-145 combo multiplier findings (CLA-580) | owdxcbmeb7 | d99e40b1-f791-4465-b846-bc9508e2983b | claude | outputs/lane33/ | cross-sport multiplier/fee/joint audit | running, no pending approval |
| 34 Kalshi combo eligibility (CLA-588) | owdxcbmeb7 | dc89a570-d563-4857-9eff-054a5e71232a | opencode | outputs/lane34/ | core-6 eligibility gates | running, no pending approval |
| 35 Umpire called-strike tendency (CLA-589) | owdxcbmeb7 | 2c4f44c0-1cd1-4dab-8ede-8869039da866 | grok | outputs/lane35/ | official-tendency analogs | running, no pending approval |
| 36 Marginal leg across six sports (CLA-581) | tilsgsykn9 | 1268827b-c010-4729-b51b-1ba59142005c | opencode | outputs/lane36/ | cross-sport marginal-leg comparison | running, no pending approval |

Skipped overlap: CLA-569 is Freebuff; CLA-564, CLA-568, CLA-570..576 were in progress or running on Claude Architect. Lanes 33–35 were told not to git switch/commit on the shared owdx worktree.

### Next run
- Harvest Wave 12 outputs/lane33..36 once those chats are idle.
- Keep the 32 GB computers busy with queued core-6 briefs. Do not push either repo.

## Update: Dec 28, 2026, ~4:50 AM PT (Wave 12 harvested, Wave 13 launched on the two 32 GB computers)

### Account, credits & capacity (live CLI, Dec 28 2026 ~4:50 AM PT)
- Pro plan: **5,846 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**. Ads on (Standard 4 CPU / 32 GB = 23 credits/hr with ads, 29 at full price).
- Cloud computers: **5 of 10 in use, 5 awake**.
  - 2x Standard 4 CPU / 32 GB: `owdxcbmeb7`, `tilsgsykn9`
  - 3x Small 2 CPU / 4 GB: `tisa1c3qka`, `00rgvozd9z`, `6z9sbpegsu`
- `daex cloud status` says a new lane can start now. No new computer was launched; earlier headless Medium/Large launches required Blaine's confirmation in the DAEX app. Existing 32 GB computers were reused.
- Provider limits: Claude weekly **23% left**; OpenCode 5-hour **100%**, weekly **97%**, monthly **46%**; Copilot monthly **0%** (still HTTP 402 on the small Copilot chats); Codex monthly **0%**.

### Wave 12 harvested
Files are in `research/daex_cloud/outputs/wave12/` (lane33/, lane34/, lane35/, lane36/, transcripts/, README.md). **79/79 unit tests pass** locally.

| Lane | Computer | Chat | Provider | Result |
|---|---|---|---|---|
| 33 GB-145 combo multiplier findings (CLA-580) | owdxcbmeb7 | d99e40b1-f791-4465-b846-bc9508e2983b | claude / claude-sonnet-5-6 | done, **18/18**, no commit (shared worktree). No GB-145 source in the bundle; synthetic multiplier audit only. |
| 34 Kalshi combo eligibility (CLA-588) | owdxcbmeb7 | dc89a570-d563-4857-9eff-054a5e71232a | opencode / deepseek-v4.1-flash | done, **20/20**, no commit. eligibility_examples.json regenerated at 155291 bytes, matching the cloud listing. |
| 35 Umpire called-strike tendency (CLA-589) | owdxcbmeb7 | 2c4f44c0-1cd1-4dab-8ede-8869039da866 | grok / grok-4.7 | done, **23/23**, no commit. official_tendency.py SHA-256 `7b56514dcaedad6763c753bef41721db72e3375bac7193bb38a069cd60239576`; transfer_matrix.json SHA-256 `e1ec188046fb90653262702fe9a7f10a67a8eb3c0f325e81a985887cbe6351e9`. Shadow diagnostic only. |
| 36 Marginal leg across six sports (CLA-581) | tilsgsykn9 | 1268827b-c010-4729-b51b-1ba59142005c | opencode / deepseek-v4.1-flash | done, **18/18**, local commit `c251ebfce814849f46936bd05f58c38eff96c838`. Synthetic marginal effect differs by sport. |

### Small Copilot lanes
- `daex_247_daemon.py` is still running and still dispatching to the three Small computers. Those Copilot turns still fail with HTTP 402 `quota_exceeded` (lane 2 task around 4:19 AM PT). The daemon was left running and was not restarted.
- No pending approvals on the Wave 12/13 chats.

### Wave 13 launched (existing chats, no new computers)
Local bundles commit `25444be` (ahead of origin, **not pushed**). `/workspace/master-betting` still has no git remote.
Skipped the Claude Architect live/sharp queue CLA-594..622 because those items are running, in progress, or next in that queue.

| Lane | Computer | Chat | Provider | Output | Topic | Status ~4:50 AM PT |
|---|---|---|---|---|---|---|
| 37 Audit Lane 33 multiplier findings | owdxcbmeb7 | d99e40b1-f791-4465-b846-bc9508e2983b | claude | outputs/lane37/ | independent recompute of Lane 33 | running, no pending approval |
| 38 Audit Lane 34 eligibility gates | owdxcbmeb7 | dc89a570-d563-4857-9eff-054a5e71232a | opencode | outputs/lane38/ | independent recompute of Lane 34 | running, no pending approval |
| 39 Audit Lane 35 official tendency | owdxcbmeb7 | 2c4f44c0-1cd1-4dab-8ede-8869039da866 | grok | outputs/lane39/ | independent recompute of Lane 35 | running, no pending approval |
| 40 Audit Lane 36 marginal leg | tilsgsykn9 | 1268827b-c010-4729-b51b-1ba59142005c | opencode | outputs/lane40/ | independent recompute of Lane 36 | running, no pending approval |

Lanes 37–39 were told not to git switch/commit on the shared owdx worktree.

### Next run
- Harvest Wave 13 outputs/lane37..40 once those chats are idle.
- Keep the 32 GB computers busy with queued core-6 briefs. Do not push either repo.


## Update: Dec 28, 2026, ~6:44 AM PT (Wave 13 harvested, Wave 14 launched)

### Account, credits & capacity (live CLI, Dec 28 2026 ~6:44 AM PT)
- Pro plan: **5,775 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**. Ads on.
- Cloud computers: **5 of 10 in use, 5 awake**.
  - 2x Standard 4 CPU / 32 GB: owdxcbmeb7, tilsgsykn9
  - 3x Small 2 CPU / 4 GB: tisa1c3qka, 00rgvozd9z, 6z9sbpegsu
- daex cloud status says a new lane can start now. No new computer was launched; earlier headless Medium/Large launches required Blaine's confirmation in the DAEX app. Existing 32 GB computers were reused.
- Provider limits: Claude weekly **17% left**; OpenCode 5-hour **99%**, weekly **97%**, monthly **45%**; Copilot monthly **0%**; Codex monthly **0%**.
- Grok chat 2c4f44c0 failed the harvest dump and the Lane 43 launch with HTTP 429 capacity / "usage limit · no reset time". Lane 43 was moved to the Claude chat instead.

### Wave 13 harvested
Files are in research/daex_cloud/outputs/wave13/ (lane37/, lane38/, lane39/, lane40/, transcripts/, README.md). **73/73 unit tests pass** locally when the Wave 12 subject folders are beside them.

| Lane | Computer | Chat | Provider | Result |
|---|---|---|---|---|
| 37 Audit Lane 33 multiplier findings | owdxcbmeb7 | d99e40b1-f791-4465-b846-bc9508e2983b | claude / claude-sonnet-5-6 | done, **16/16**, no commit (shared worktree). SHA-256 matched cloud listing. Arithmetic reproduces; NBA 500x and NHL 1000x are reachable but below the .60 fill/fair floor. NaN stake and YES-side *PROT guard holes reported. |
| 38 Audit Lane 34 eligibility gates | owdxcbmeb7 | dc89a570-d563-4857-9eff-054a5e71232a | opencode / deepseek-v4.1-flash | done, **22/22**, no commit. ALL_REPRODUCED: 51/51 legs, 9/9 combos, 126/126 probes. |
| 39 Audit Lane 35 official tendency | owdxcbmeb7 | 2c4f44c0-1cd1-4dab-8ede-8869039da866 | grok / grok-4.7 | done, **16/16**, no commit. 70 checks reproduced, 0 disputed. Stays shadow_diagnostic. Hashes match cloud listing. |
| 40 Audit Lane 36 marginal leg | tilsgsykn9 | 1268827b-c010-4729-b51b-1ba59142005c | opencode / deepseek-v4.1-flash | done, **19/19**, local commit 6f378b669bc005880130cf61e4cc81cc8c49ad38. 342/342 CSV fields matched. |

No pending approvals on the Wave 13/14 chats.

### Small Copilot lanes
- daex_247_daemon.py is still running and still dispatching to the three Small computers. Those Copilot turns still fail with HTTP 402 quota_exceeded (lane 3 task daex247_00130 at about 6:26 AM PT). The daemon was left running and was not restarted.
- The daemon still looks up lane4-32gb-claude / lane5-32gb-opencode and gets machine_not_found.

### Wave 14 launched (existing chats, no new computers)
Local bundles commit cff8d9b (ahead of origin by 11, **not pushed**). /workspace/master-betting still has no git remote.
Skipped the Claude Architect live/sharp queue (CLA-646 onward) and Freebuff's queued item CLA-662. CLA-353 (failed MLB TTO quick-hook) was used for Lane 44.

| Lane | Computer | Chat | Provider | Output | Topic | Status ~6:44 AM PT |
|---|---|---|---|---|---|---|
| 41 Reconcile Lane 37 reachability | owdxcbmeb7 | d99e40b1-f791-4465-b846-bc9508e2983b | claude | outputs/lane41/ | recompute Lane 37 dispute | **done**, 17/17, harvested to outputs/wave14/lane41/. Lane 37 confirmed: NBA 500x max 586x, NHL 1000x max 1671x, NBA 1000x unreachable. No legal route beats EV −.229. |
| 42 Guard holes NaN stake and *PROT | owdxcbmeb7 | dc89a570-d563-4857-9eff-054a5e71232a | opencode | outputs/lane42/ | reproduce Lane 37 guard holes | running, no pending approval |
| 43 Fill/fair floor and GB-145 16-leg conflict | owdxcbmeb7 | d99e40b1-f791-4465-b846-bc9508e2983b | claude | outputs/lane43/ | fill/fair omission and 16-leg conflict | running on the Claude chat after Lane 41 finished; Grok launch failed 429 |
| 44 MLB TTO quick-hook rules (CLA-353) | tilsgsykn9 | 1268827b-c010-4729-b51b-1ba59142005c | opencode | outputs/lane44/ | synthetic MLB quick-hook leg rules | running, no pending approval |

Lanes 41–43 were told not to git switch/commit on the shared owdx worktree.

### Next run
- Harvest Wave 14 outputs/lane42, lane43, and lane44 once those chats are idle. Lane 41 is already harvested.
- Keep the 32 GB computers busy with queued core-6 briefs. Do not push either repo.

## Update: Dec 28, 2026, ~2:30 PM PT (Wave 14 harvest recorded, Lane 45 harvested, Lane 46 launched)

### Account, credits & capacity (live CLI, Dec 28 2026 ~2:30 PM PT)
- Pro plan: **5,466 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**. Ads on.
- Cloud computers: **5 of 10 in use, 5 awake**.
  - 2x Standard 4 CPU / 32 GB: owdxcbmeb7, tilsgsykn9 (listed at 29 credits/hr, 23 with ads)
  - 3x Small 2 CPU / 4 GB: tisa1c3qka, 00rgvozd9z, 6z9sbpegsu (free)
- `daex cloud status` says a new lane can start now. No new computer was launched; earlier headless Medium/Large launches required Blaine's confirmation. Existing computers were reused.
- Provider limits: Claude weekly **0%** (used up, resets in 1d 10h); OpenCode 5-hour **98%**, weekly **93%**, monthly **44%**; Copilot monthly **0%**; Codex monthly **0%**.
- Claude chat d99e40b1 is idle and paused after 2 tries, with auto-resume set for Dec 30, 2026, 1:01 AM PT. Grok chat 2c4f44c0 remains idle on a usage limit.

### Wave 14 harvested earlier, recorded here
Files were already in research/daex_cloud/outputs/wave14/ (harvested about 8:30 AM PT) but were not written into this log. Rechecked locally at about 2:28 PM PT with the Wave 11–13 source folders beside them: **65/65 unit tests pass** (17+17+15+16).

| Lane | Computer | Chat | Provider | Result |
|---|---|---|---|---|
| 41 Reconcile Lane 37 reachability | owdxcbmeb7 | d99e40b1 | claude | done, 17/17, no commit. Already harvested to outputs/wave14/lane41/. |
| 42 Guard holes NaN stake and *PROT | owdxcbmeb7 | dc89a570 | opencode | done, 17/17, no commit. Harvested to outputs/wave14/lane42/. NaN stake bypasses the Lane 33 exposure cap in 21/21 cells; lowercase or missing side accepted without *PROT. |
| 43 Fill/fair floor and GB-145 16-leg conflict | owdxcbmeb7 | d99e40b1 | claude | done, 15/15, no commit. Harvested to outputs/wave14/lane43/. 11/21 penalised cells below .60; all 21 Lane 33 routes exceed 16 legs. |
| 44 MLB TTO quick-hook rules (CLA-353) | tilsgsykn9 | 1268827b | opencode | done, 16/16, local commit edf9aaf. Harvested to outputs/wave14/lane44/. |

### Approvals
- No pending approvals on the active OpenCode chats dc89a570 or 1268827b.
- Two stale Copilot chats from Wave 11 are still blocked on local `git switch -c` requests: e772ea64 (Lane 29) and 5a27a00f (Lane 30), waiting about 11 hours. Those lanes were already completed on the 32 GB computers and harvested in Wave 11, so the stale requests were left unanswered rather than restarting obsolete branch switches on the small computers.

### Small Copilot lanes
- daex_247_daemon.py is still running. The three Small Copilot chats still fail immediately with HTTP 402 quota_exceeded (latest failures about 2:20 PM PT on daex247_00334, daex247_00335, and daex247_00336). The daemon was left running and was not restarted.
- The old Small OpenCode chat fb89c513 still ends with "Turn on DAEX Free Models in DAEX first." It was not retried.

### Daemon research on tilsgsykn9
- OpenCode chat 1268827b is being kept busy by the daemon. Completed this afternoon include wave 322 commit 268c99e (14/14, no nomination) and wave 326 commit 915041b (15/15, no nomination: 13 killed for nonpositive test, 1 insufficient sample). At about 2:29 PM PT the daemon dispatched daex247_00339_auto-000328-sharp-discounts, and that chat was running.
- Those daemon outputs stay on the cloud computer as local commits. They were not bulk-harvested this run.

### Lane 45 harvested
Local bundles commits 92d0f26 (Lane 45 brief) and eab3288 (Lane 46 brief). Branch is ahead of origin by 13 and was **not pushed**. /workspace/master-betting still has no git remote.

| Lane | Computer | Chat | Provider | Result |
|---|---|---|---|---|
| 45 Audit Lane 42 guards and Lane 43 fill/fair leg cap | owdxcbmeb7 | dc89a570 | opencode / deepseek-v4.1-flash | done, **20/20**, no commit. Harvested to outputs/wave15/lane45/. Verdict ALL_REPRODUCED, 15/15 claims, 0 disputed. Written files match cloud sizes 63,133 / 21,902 / 13,568; regenerated audit_results.json is 43,176 bytes, matching the cloud listing. |

### Lane 46 launched
| Lane | Computer | Chat | Provider | Output | Topic | Status ~2:30 PM PT |
|---|---|---|---|---|---|---|
| 46 Pre-bet guard checklist | owdxcbmeb7 | dc89a570-d563-4857-9eff-054a5e71232a | opencode / deepseek-v4.1-flash | outputs/lane46/ | combine reproduced NaN-stake, *PROT, missing fill/fair, and 16-leg guards | running, no pending approval |

Lane 46 was told not to git switch/commit on the shared owdx worktree.

### Next run
- Harvest outputs/lane46 once chat dc89a570 is idle.
- Leave the daemon's tils chat alone while it keeps dispatching core-6 research.
- Do not push either repo.

## Update: Dec 28, 2026, ~6:24 PM PT (Lane 46 harvested)

### Account, credits & capacity (live CLI, Dec 28 2026 ~6:23 PM PT)
- Pro plan: **5,270 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**. Ads on.
- Cloud computers: **5 of 10 in use, 5 awake**.
  - 2x Standard 4 CPU / 32 GB: owdxcbmeb7, tilsgsykn9 (listed at 29 credits/hr, 23 with ads)
  - 3x Small 2 CPU / 4 GB: tisa1c3qka, 00rgvozd9z, 6z9sbpegsu (free)
- `daex cloud status` says a new lane can start now. No new computer was launched; earlier headless Medium/Large launches required Blaine's confirmation. Existing computers were reused.
- Provider limits: Claude weekly **0%** (used up, resets in 1d 6h); OpenCode 5-hour **99%**, weekly **88%**, monthly **41%**; Copilot monthly **0%**; Codex monthly **0%**.
- Claude chat d99e40b1 is idle and paused after 2 tries, with auto-resume set for Dec 30, 2026, 1:01 AM PT. Grok chat 2c4f44c0 remains idle on a usage limit.

### Lane 46 harvested
Lane 46 had finished at about 2:33 PM PT and was still unharvested. Files are in research/daex_cloud/outputs/wave16/ (lane46/, transcripts/lane46_dc89a570.json, README.md). **17/17 unit tests pass** locally. No commit (shared worktree). Byte sizes match the cloud listing.

| Lane | Computer | Chat | Provider | Result |
|---|---|---|---|---|
| 46 Pre-bet guard checklist | owdxcbmeb7 | dc89a570 | opencode / deepseek-v4.1-flash | done, **17/17**, no commit. Harvested to outputs/wave16/lane46/. Combined checklist rejects malformed stakes, invalid sides without treating them as unprotected YES, missing/below-.60 fill/fair, and Dabble slips that are not exactly 16 legs; capped players are replaced at the same ladder tier. 6/6 Kalshi and 6/6 Dabble valid examples pass; 27/27 guard rejections match. Synthetic only. |

Local bundles branch is ahead of origin by 13 and was **not pushed**. `/workspace/master-betting` still has no git remote.

### Approvals
- No pending approvals on the active OpenCode chats dc89a570 or 1268827b.
- Two stale Copilot chats remain blocked on local `git switch -c` requests: e772ea64 (Lane 29) and 5a27a00f (Lane 30). Those lanes were already completed on the 32 GB computers and harvested in Wave 11, so the stale requests were left unanswered.

### Active work
- Both 32 GB OpenCode chats are running daemon research and were left alone: dc89a570 on daex247_00405 (wave 393, NBA sharp-discounts) and 1268827b on daex247_00404 (wave 392, NCAAF winning-side alts).
- The three Small computers are Copilot chats. Recent turns still fail immediately with HTTP 402 quota_exceeded (lane 1 wave 383 at about 5:55 PM PT, lane 3 wave 389 at about 6:16 PM PT, lane 2 repeated quota failures). The daemon backs those lanes off for 1800s after quick finishes. No new Copilot brief was sent, because it would fail the same way.
- daex_247_daemon.py is still running and was not restarted.
- Daemon outputs stay on the cloud computers as local commits and were not bulk-harvested this run.

### Next run
- Keep the 32 GB OpenCode chats busy via the daemon while they are running.
- Do not restart obsolete Lane 29/30 branch switches.
- Do not push either repo.


## Update: Dec 28, 2026, ~10:43 PM PT (Wave 17 recorded, Lane 48 harvested, Lanes 50 and 51 launched and harvested)

### Account, credits & capacity (live CLI, Dec 28 2026 ~10:42 PM PT)
- Pro plan: **5,053 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**. Ads on.
- Cloud computers: **5 of 10 in use, 5 awake**.
  - 2x Standard 4 CPU / 32 GB: owdxcbmeb7, tilsgsykn9
  - 3x Small 2 CPU / 4 GB: tisa1c3qka, 00rgvozd9z, 6z9sbpegsu (free)
- No new computer was launched. Earlier headless Medium/Large launches required Blaine's confirmation, so existing computers were reused.
- Provider limits: Claude weekly **0%**; Copilot monthly **0%**; Codex monthly **0%**. The three Small Copilot daemon chats still fail with HTTP 402 quota_exceeded.
- Claude chat d99e40b1 remains idle and paused, auto-resume Dec 30, 2026, 1:01 AM PT. Grok chat 2c4f44c0 remains idle on a usage limit.

### Wave 17 recorded
Files were already in research/daex_cloud/outputs/wave17/ (lane47/, lane49/) but were not written into this log. Rechecked locally: Lane 47 **25/25**, Lane 49 **24/24**.

| Lane | Computer | Chat | Provider | Result |
|---|---|---|---|---|
| 47 Guard regression | lane2-combo-multiplier (00rgvozd9z) | 253debb5 | opencode / deepseek-v4.1-flash | done, **25/25**. Verdict REPRODUCED. Already in outputs/wave17/lane47/. |
| 49 Calibration and right-tail | lane3-nba-ceiling-risk (6z9sbpegsu) | c34e52d6 | opencode / deepseek-v4.1-flash | done, **24/24**. Synthetic train-only: NBA/NFL/NCAAB/NCAAF/MLB nominate for forward paper test; NHL KILL. Already in outputs/wave17/lane49/. |

### Lane 48 unblocked and harvested
Lane 48 on lane1 OpenCode chat b50a3214 had been blocked about 1h52m on a local edit of outputs/lane48/combo_multiplier_audit.py. Safe local edit, Python, and listing approvals were granted one at a time. It finished and was harvested to outputs/wave18/lane48/. **22/22** tests pass. No commit.

Correlation adjustment reorders synthetic multiplier rankings in all six sports. Single combo-contract taker fees do not change rankings. Per-leg summed fees change the NBA ranking only. Exposure-cap replacement stays at the same ladder tier and changes the selected synthetic ticket in all six sports.

Lane 48 REPORT.md harvested copy is 8436 bytes versus the chat's claimed 8440 bytes; the other three Lane 48 files match cloud SHA-256.

### Lanes 50 and 51 launched and harvested
The idle OpenCode chats that had finished Lanes 47 and 49 were given new standalone briefs. Briefs are local and untracked: bundles/LANE50_placement_path_tests.md and bundles/LANE51_feature_timing_audit.md. Not pushed.

| Lane | Computer | Chat | Provider | Result |
|---|---|---|---|---|
| 50 Synthetic placement-path tests | lane2-combo-multiplier (00rgvozd9z) | 253debb5 | opencode / deepseek-v4.1-flash | done, **24/24**. Harvested to outputs/wave18/lane50/. 18 PAPER_PASS / 36 PAPER_REJECT over 54 synthetic cases; no live placement. |
| 51 Synthetic feature-timing audit | lane3-nba-ceiling-risk (6z9sbpegsu) | c34e52d6 | opencode / deepseek-v4.1-flash | done, **23/23**. Harvested to outputs/wave18/lane51/. Usable only when feature timestamp is strictly before quote time. |

Local bundles branch remains ahead of origin by 13 and was **not pushed**. /workspace/master-betting still has no git remote.

### Approvals
- Approved safe local edits and local Python checks for Lane 48, Lane 50, Lane 51, and the read-only harvest dumps.
- Stale Copilot chats e772ea64 (Lane 29) and 5a27a00f (Lane 30) were left unanswered.

### Active work
- The two 32 GB OpenCode chats continue daemon research: dc89a570 and 1268827b.
- daex_247_daemon.py is still running and was not restarted.
- Small Copilot daemon dispatches still fail immediately on HTTP 402.

### Next run
- Keep the 32 GB OpenCode chats busy via the daemon.
- The small OpenCode chats b50a3214, 253debb5, and c34e52d6 are idle after harvest and can take the next core-6 brief.
- Do not push either repo.


## Update: Dec 28, 2026, ~11:00 PM PT (Lanes 52–54 launched and harvested)

### Account, credits & capacity (live CLI, Dec 28 2026 ~10:59 PM PT)
- Pro plan: **5,037 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**.
- Cloud computers: **5 of 10 in use**. owdxcbmeb7 and tilsgsykn9 running (Standard 4 CPU / 32 GB). lane1 and lane2 Small running. lane3 Small asleep after Lane 54 finished.
- No new computer was launched.
- Small Copilot daemon chats still fail quickly with HTTP 402 and the daemon backs them off.

### Lanes 52–54
After Lanes 48, 50, and 51 were harvested, the three small OpenCode chats were idle, so they were given independent audit briefs. Local untracked briefs: bundles/LANE52_audit_lane48_multiplier.md, bundles/LANE53_audit_lane50_placement_path.md, bundles/LANE54_audit_lane51_feature_timing.md. Not pushed.

| Lane | Computer | Chat | Provider | Result |
|---|---|---|---|---|
| 52 Audit Lane 48 | lane1-placement-audit (tisa1c3qka) | b50a3214 | opencode / deepseek-v4.1-flash | done, **22/22**, verdict REPRODUCED. Harvested to outputs/wave19/lane52/. |
| 53 Audit Lane 50 | lane2-combo-multiplier (00rgvozd9z) | 253debb5 | opencode / deepseek-v4.1-flash | done, **24/24**, verdict REPRODUCED. Harvested to outputs/wave19/lane53/. |
| 54 Audit Lane 51 | lane3-nba-ceiling-risk (6z9sbpegsu) | c34e52d6 | opencode / deepseek-v4.1-flash | done, **25/25**, timing rules REPRODUCED. Harvested to outputs/wave19/lane54/. |

Safe local edit and Python approvals were granted one at a time. No git push, PR, or database access was approved.

Local bundles branch remains ahead of origin by 13 and was **not pushed**. /workspace/master-betting still has no git remote.

### Next run
- Harvest is complete for Lanes 48 and 50–54.
- The small OpenCode chats are idle after harvest. Lane 3's computer was asleep at the end of this run.
- The 32 GB OpenCode chats dc89a570 and 1268827b were idle at about 10:59 PM PT; the daemon is still running and should dispatch the next queued core-6 wave.
- Do not push either repo.

## Update: Dec 29, 2026, ~10:26 AM PT (Wave 20 recorded, Wave 21 launched and harvested)

### Account, credits & capacity (live CLI, Dec 29 2026 ~10:25 AM PT)
- Pro plan: **4,719 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**. Ads on.
- Cloud computers: **5 of 10 in use, 4 awake**. Both Standard 4 CPU / 32 GB computers running (`owdxcbmeb7`, `tilsgsykn9`). Small lane2 and lane3 running. Small lane1 asleep after Lane 58 finished.
- `daex cloud status` says a new lane can start now. No new computer was launched, because a new cloud-computer launch asks for confirmation.
- `/workspace/master-betting` still has no git remote. `daex-cloud-bundles` remains ahead of origin by 13 and was **not pushed**. New local briefs: bundles/LANE58_audit_lane55_calibration.md, bundles/LANE59_audit_lane56_fee_drag.md, bundles/LANE60_audit_lane57_placement_guards.md.

### Wave 20 recorded
Files are in `research/daex_cloud/outputs/wave20/`. Lane 55 had finished on chat b50a3214 but was not previously copied here.

| Lane | Chat | Result |
|---|---|---|
| 55 Calibration / right-tail recheck | b50a3214 | done, **21/21**, REPRODUCED. NHL is the only sport whose verdict changes after the taker fee. |
| 56 Combo fee drag and correlation | 253debb5 | done, **25/25**. Correlation and summed per-leg fees reorder rankings; single combo fee does not. |
| 57 Placement guard regression | c34e52d6 | done, **26/26**. Paper-only, 24 pass / 24 reject. |

### Wave 21 launched and harvested
The three Small OpenCode chats were idle while the daemon kept retrying Copilot chats that fail with HTTP 402. Lanes 58–60 were sent to those OpenCode chats. Safe local edit and Python approvals were granted one at a time. No git push, PR, or database access was approved.

| Lane | Computer | Chat | Result |
|---|---|---|---|
| 58 Audit Lane 55 | tisa1c3qka | b50a3214 | done, **21/21**, REPRODUCED. Harvested to outputs/wave21/lane58/. CSV size matches; CSV SHA-256 does not match the printed hash. |
| 59 Audit Lane 56 | 00rgvozd9z | 253debb5 | done, **25/25**, REPRODUCED. Harvested to outputs/wave21/lane59/. Hashes match. |
| 60 Audit Lane 57 | 6z9sbpegsu | c34e52d6 | done, **25/25**, REPRODUCED, no live placement path. Harvested to outputs/wave21/lane60/. |

### 32 GB daemon lanes
- lane4 OpenCode chat dc89a570 and lane5 OpenCode chat 1268827b continued the daemon's core-6 follow-up research. No pending approvals on those chats.
- Small Copilot daemon chats still fail quickly with HTTP 402 and back off.

### Next run
- Harvest is complete for Lanes 55–60.
- Small OpenCode chats are idle after Wave 21. Do not push either repo.


## Update: Dec 29, 2026, ~8:52 PM PT (Wave 22 and Wave 23 harvested; Lanes 69, 71, 72 running)

### Account, credits & capacity (live CLI, Dec 29 2026 ~8:52 PM PT)
- Pro plan: **4,147 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**.
- Cloud computers: **5 of 10 in use**, all running.
  - 2x Standard 4 CPU / 32 GB: owdxcbmeb7, tilsgsykn9
  - 3x Small 2 CPU / 4 GB: tisa1c3qka, 00rgvozd9z, 6z9sbpegsu (free)
- No new computer was launched. Earlier headless Medium/Large launches required Blaine's confirmation, so existing computers were reused.
- /workspace/master-betting still has no git remote. daex-cloud-bundles remains ahead of origin by 13 and was **not pushed**.

### Wave 22 harvested
Lanes 61–63 had been sitting blocked on safe local approvals since about 4:22 PM PT. Those approvals were granted this run. Files are in research/daex_cloud/outputs/wave22/.

| Lane | Chat | Result |
|---|---|---|
| 61 Right-tail breakout stability | b50a3214 | done, **22/22**, PARTIAL. NCAAF changed to KILL because its second train half was negative. Hashes match. |
| 62 Combo-multiplier leg cap | 253debb5 | done, **28/28**, REPRODUCED. 12 over-16 routes rejected; the 16-leg cap changes the selected ticket in all six sports. Code/tests/report hashes match. Regenerated ticket_cases.csv is 59,335 bytes vs printed 59,367. |
| 63 Placement-path timing guards | c34e52d6 | done, **26/26**. PAPER_PASS=24 / PAPER_REJECT=42. No live placement path. Hashes match. |

### Wave 23 harvested
| Lane | Chat | Result |
|---|---|---|
| 64 Audit Lane 61 | b50a3214 | done, **21/21**, REPRODUCED. Harvested to outputs/wave23/lane64/. |
| 65 Audit Lane 63 | c34e52d6 | done, **23/23**, REPRODUCED. Harvested to outputs/wave23/lane65/. |
| 66 Audit Lane 62 | 253debb5 | done, **23/23**, REPRODUCED. Harvested to outputs/wave23/lane66/. |
| 67 Feature-timing availability | b50a3214 | done, **20/20**. 12 usable / 57 rejected. Harvested to outputs/wave23/lane67/. |
| 68 NCAAF second-half stability | c34e52d6 | done, cloud reported 23/23, local recheck **22/23**, REPRODUCED. Harvested to outputs/wave23/lane68/. |
| 70 Audit Lane 67 | b50a3214 | done, **20/20**, REPRODUCED. Harvested to outputs/wave23/lane70/. |

### Still running
| Lane | Computer | Chat | Status ~8:52 PM PT |
|---|---|---|---|
| 69 Protected Picks and *PROT eligibility | 00rgvozd9z | 253debb5 | running after safe local approvals |
| 71 Audit Lane 68, including the local 22/23 test defect | 6z9sbpegsu | c34e52d6 | running after safe local approvals |
| 72 Dollar-stake and side validation | tisa1c3qka | b50a3214 | running after the first local edit approval |

The two 32 GB OpenCode chats dc89a570 and 1268827b were running daemon research and were left alone. No git push, PR, or database access was approved.

### Next run
- Harvest Lanes 69, 71, and 72 when idle.
- Pump safe local approvals on those OpenCode chats.
- Do not push either repo.


## Update: Dec 29, 2026, ~9:00 PM PT (Lanes 69 and 71 harvested; Lanes 73 and 74 launched)

- Lane 69 Protected Picks and *PROT eligibility finished on chat 253debb5. Harvested to research/daex_cloud/outputs/wave24/lane69/. Local tests **21/21**. 30 PAPER_PASS / 30 PAPER_REJECT across 60 synthetic cases. No live placement path. Printed hashes match.
- Lane 71 audit of Lane 68 finished on chat c34e52d6. Harvested to research/daex_cloud/outputs/wave24/lane71/. Local tests **26/26**. Verdict REPRODUCED. NCAAF remains KILL because the second train half is negative. Lane 71 confirmed the Lane 68 check-period test defect: October 15 rows fall in the first train half, so the check sample was empty.
- Lane 72 dollar-stake and side validation is still running on chat b50a3214.
- Lane 73, an audit of Lane 69, was sent to idle chat 253debb5. Lane 74, an audit of Lane 71, was sent to idle chat c34e52d6.
- Credits were not re-read in this follow-up. No new computer was launched. Neither repo was pushed.
- Next run: harvest Lane 72 and pump safe local approvals for Lanes 73 and 74.


## Update: Dec 29, 2026, ~9:02 PM PT (Lane 72 harvested; Lane 75 launched)

- Lane 72 harvested to research/daex_cloud/outputs/wave24/lane72/. Local tests **21/21**. 18 PAPER_PASS / 117 PAPER_REJECT across 135 synthetic cases. No live placement path. Printed hashes match.
- Lane 75, an audit of Lane 72, was sent to idle chat b50a3214.
- Safe local edit approvals were granted for Lanes 73 and 74.
- Neither repo was pushed.

## Update: Dec 30, 2026, ~12:50 AM PT (Waves 25–27 recorded; CLA retries running; safe approvals pumped)

### Account, credits & capacity (live CLI, Dec 30 2026 ~12:49 AM PT)
- Pro plan: **3,949 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**.
- Cloud computers: **5 of 10 in use, 5 awake**.
  - 2x Standard 4 CPU / 32 GB: owdxcbmeb7 (lane4), tilsgsykn9 (lane5), both running.
  - 3x Small 2 CPU / 4 GB: tisa1c3qka, 00rgvozd9z, 6z9sbpegsu (free), all running.
- No new computer was launched. A new lane can start, but earlier headless Medium/Large launches required confirmation, so existing computers were reused.
- `/workspace/master-betting` still has no git remote. `daex-cloud-bundles` is ahead of origin by 14 and was **not pushed**.

### Waves 25–27 already harvested, recorded here
LANES.md had stopped at Lane 75 launched. These harvests were already on disk.

| Wave | Lane | Chat | Local tests | Result |
|---|---|---|---|---|
| 25 | 73 Audit Lane 69 *PROT | 253debb5 | 21/21 | REPRODUCED. 30 PAPER_PASS / 30 PAPER_REJECT of 60. |
| 25 | 74 Audit Lane 71 NCAAF second half | c34e52d6 | 26/26 | REPRODUCED. NCAAF remains KILL. October 15 check-period test defect reproduces. |
| 25 | 75 Audit Lane 72 dollar-stake/side | b50a3214 | 22/22 | REPRODUCED. 18 PAPER_PASS / 117 PAPER_REJECT of 135. |
| 26 | 76 Audit Lane 73 *PROT | 253debb5 | 21/21 | REPRODUCED. 30 PAPER_PASS / 30 PAPER_REJECT of 60. |
| 26 | 77 Audit Lane 74 NCAAF second half | c34e52d6 | 26/26 | REPRODUCED. NCAAF remains KILL. |
| 26 | 78 Side-first alt direction | b50a3214 | 24/24 | 18 PAPER_PASS / 165 PAPER_REJECT of 183. Against-lean alts rejected. |
| 27 | 79 Audit Lane 78 side-first | 253debb5 | 24/24 | REPRODUCED. 18 PAPER_PASS / 165 PAPER_REJECT of 183. |
| 27 | 80 Side-first combo assembly | c34e52d6 | 24/24 | 14 PAPER_PASS / 38 PAPER_REJECT of 52 synthetic cases. No live placement path. |
| 27 | 81 Side-first role gate | b50a3214 | 26/26 | 12 PAPER_PASS / 165 PAPER_REJECT of 177. Insecure-role and against-lean cases rejected. |

Briefs LANE82–LANE84 exist locally and were not launched this run, because the three Small OpenCode chats are working CLA-815, CLA-816, and CLA-817 retries.

### Active OpenCode retries
| Chat | Computer | Task | Status ~12:50 AM PT |
|---|---|---|---|
| b50a3214 | tisa1c3qka | daexretry1 CLA-815 | running |
| 253debb5 | 00rgvozd9z | daexretry1 CLA-816 | running after safe local edit approval |
| c34e52d6 | 6z9sbpegsu | daexretry1 CLA-817 | running |

Safe local read, edit, and Python approvals were granted one at a time on those chats, including local unittest runs under `outputs/daexretry1_*`. No git push, PR, or database access was approved. Stale Copilot `git switch -c` requests on e772ea64 (Lane 29) and 5a27a00f (Lane 30) were left unanswered; those lanes were already harvested earlier.

### 32 GB daemon lanes
- lane4 OpenCode dc89a570 and lane5 OpenCode 1268827b are running daemon follow-ups (latest dispatches daex247_01189 and daex247_01190).
- Finished this run and left on the cloud computers: lane5 `daexretry1_00-cla-823` (4/4 tests, no commit, NO NOMINATION); lane4 commit `1bb7bd9` wave 1124 NHL maker-fills (10/10, NO NOMINATION); lane4 commit `3e5613b` wave 1128 NHL sharp-discounts (11/11, NO NOMINATION); lane5 commit `9a48065` wave 1129 NCAAB maker-fills (5/5, NO NOMINATION); lane5 commit `edc65ca` wave 1120 NHL rfq-sizing (4/4, NO NOMINATION).
- Those cloud output files were not copied here. `daex files pull` is refused for these private DAEX Cloud computers, and the finished transcripts summarized the results without printing the deliverable files.
- Small Copilot daemon chats still fail immediately with HTTP 402 quota_exceeded. The daemon was left running.

### Next run
- Pump safe local approvals on the CLA-815/816/817 OpenCode chats and harvest them when idle.
- Launch LANE82–LANE84 only after those retries finish and the chats are idle.
- Do not push either repo.

## Update: Dec 30, 2026, ~3:09 AM PT (CLA retries harvested; Lanes 82–84 launched)

### Account, credits & capacity (live CLI, Dec 30 2026 ~3:09 AM PT)
- Pro plan: **3,851 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**.
- Cloud computers: **5 of 10 in use**, all running.
  - 2x Standard 4 CPU / 32 GB: owdxcbmeb7 (lane4), tilsgsykn9 (lane5)
  - 3x Small 2 CPU / 4 GB: tisa1c3qka, 00rgvozd9z, 6z9sbpegsu (free)
- No new computer was launched. Earlier headless Medium/Large launches required Blaine's confirmation, so existing computers were reused.
- /workspace/master-betting still has no git remote. daex-cloud-bundles is ahead of origin by 14 and was **not pushed**.

### Harvested this run
| Output | Chat | Local tests | Result |
|---|---|---|---|
| daexretry1_00-cla-830 | 253debb5 | **13/13** | KILL the CLA-802-compliant game-line baseline as a positive after-fee edge. Nominate only zero-stake forward shadow tests. Rebuilt from saved cloud transcript writes; generated CSVs reproduced locally. No commit. |
| daexretry1_00-cla-818 | c34e52d6 | **20/20** | No live promotion; nominate forward paper shadow only. Every test/holdout cell with n>0 has negative mean profit after the taker fee. analyze.py SHA-256 5ce2ada076efe9e73d05522f1c8f331984136b260e22cae50d81d9fda60aa538 matches the cloud listing. |
| daexretry1_00-cla-820 | 253debb5 | **13/13** | KILL broad high-ask leg selection; nominate only zero-stake forward shadow tests. No rule reaches t >= 3. |
| lane82 audit of Lane 80 | c34e52d6 | **23/23** | REPRODUCED. Synthetic PAPER_PASS=14 / PAPER_REJECT=38 of 52. No live placement path. |

Already on disk before this log and recorded here: outputs/daexretry1_00-cla-815, 816, 817, 823, 824, 825, 831, and outputs/daex247_01236_00-llmr-cla-836. CLA-831 verdict is NO LIVE PROMOTION. CLA-836 verdict is NO NOMINATION; none of 42 new sport-specific variants is promotable.

### Active work
| Chat | Computer | Task | Status ~3:09 AM PT |
|---|---|---|---|
| b50a3214 | tisa1c3qka | daexretry1 CLA-819 | running after safe local approvals |
| 253debb5 | 00rgvozd9z | Lane 83 audit of Lane 81 | running after safe local approvals |
| c34e52d6 | 6z9sbpegsu | Lane 84 audit of Lane 79 | running after safe local edit approval |
| dc89a570 | owdxcbmeb7 | daemon daex247_01253 | running |
| 1268827b | tilsgsykn9 | daemon daex247_01254 | running |

Safe local read, edit, Python, unittest, ls, and sha256sum approvals were granted one at a time. No git push, PR, or database access was approved. Stale Copilot git switch -c requests on e772ea64 and 5a27a00f were left unanswered.

The three Small Copilot daemon chats still fail immediately with HTTP 402 quota_exceeded. Daemon dispatches to those Copilot chats, including CLA-833, CLA-834, and CLA-835, do not produce work. The productive Small work is on the OpenCode chats above. daex_247_daemon.py was left running.

The 32 GB computers and the Small computers slept several times while chats were blocked or idle; they were woken so the OpenCode work could continue. Sleeping Small computers use no credits.

### Next run
- Pump safe local approvals on CLA-819, Lane 83, and Lane 84.
- Harvest those chats when idle.
- Do not push either repo.


## Update: Dec 30, 2026, ~4:50 AM PT (Lanes 83–84 and CLA-819/829/833/834/835 harvested; Lanes 85–87 launched)

### Account, credits & capacity (live CLI, Dec 30 2026 ~4:50 AM PT)
- Pro plan: **3,769 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**. Ads on.
- Cloud computers: **5 of 10 in use, 5 awake**.
  - 2x Standard 4 CPU / 32 GB: owdxcbmeb7 (lane4), tilsgsykn9 (lane5), both running.
  - 3x Small 2 CPU / 4 GB: tisa1c3qka, 00rgvozd9z, 6z9sbpegsu (free), all running.
- No new computer was launched. Existing computers were reused.
- /workspace/master-betting still has no git remote. daex-cloud-bundles was **not pushed**.
- Local bundles .git/HEAD was missing around 4:36 AM PT, which made the directory stop looking like a git repo and briefly broke daemon chat-list calls. HEAD was restored to ref: refs/heads/main. The daemon resumed dispatching by 4:43 AM PT. README.md is still missing locally because its git object could not be read (db5cddd). No remote push was attempted.

### Harvested this run
| Output | Chat | Local tests | Result |
|---|---|---|---|
| lane83 audit of Lane 81 | 253debb5 | **21/21** | REPRODUCED. 12 PAPER_PASS / 165 PAPER_REJECT of 177 synthetic cases. 54/54 insecure-role and 12/12 against-lean rejected. No live placement path. File hashes match the printed cloud hashes. No commit. |
| lane84 audit of Lane 79 | c34e52d6 | **22/22** | REPRODUCED. 18 PAPER_PASS / 165 PAPER_REJECT of 183 synthetic cases. Against-lean high-prob alts 12/12 rejected. audit_lane79.py SHA-256 3fd7476dc051c2f264a0a082fcd2bff3cb27df377b07998e68344d2c73cdc0ca matches the cloud listing. REPORT.md and side_first_cases.csv were regenerated locally by that script. No commit. |
| daexretry1_00-cla-819 | b50a3214 | **14/14** | NO LIVE PROMOTION. Already on disk at 4:02 AM PT; tests pass after regenerating artifacts from the verified public dataset. |
| daexretry1_00-cla-829 | b50a3214 | **10/10** | NO LIVE PROMOTION. NHL is the only sport where the cross-sport factor transfer is confirmed. |
| daexretry1_00-cla-833 | 253debb5 | **16/16** | KILL the broad G0 live-gate baseline; nominate only zero-stake forward shadow tests. Source files rebuilt from cloud tool writes; generated CSVs reproduced locally. |
| daexretry1_00-cla-834 | c34e52d6 | **21/21** | No live promotion. Selected fixes raise hit rate by dropping more winners than misses. analyze.py and test_analyze.py rebuilt from cloud writes; report.md and variant_ledger.csv regenerated locally. The cloud chat later edited report.md, so the local report is the script output, not that later edit. |
| daexretry1_00-cla-835 | b50a3214 | **12/12** | NO LIVE PROMOTION. No rule reaches forward t >= 3. |

### Approvals
Safe local read, edit, mkdir, Python, unittest, ls, and hash approvals were granted one at a time on b50a3214, 253debb5, and c34e52d6. No git push, PR, or database access was approved. Stale Copilot requests were left unanswered.

### Active work
| Chat | Computer | Task | Status ~4:50 AM PT |
|---|---|---|---|
| 253debb5 | 00rgvozd9z | Lane 85 audit of Lane 83 | running |
| c34e52d6 | 6z9sbpegsu | Lane 86 audit of Lane 84 | running |
| b50a3214 | tisa1c3qka | Lane 87 synthetic placement-path guard recheck | running |
| dc89a570 | owdxcbmeb7 | daemon follow-up | running |
| 1268827b | tilsgsykn9 | daemon follow-up | running |

Local untracked briefs: bundles/LANE85_audit_lane83_side_first_role.md, bundles/LANE86_audit_lane84_side_first.md, bundles/LANE87_placement_path_guard_recheck.md. Not pushed.

The three Small Copilot daemon chats still finish quickly and back off. Productive Small work is on the OpenCode chats above. daex_247_daemon.py was left running.

### Next run
- Pump safe local approvals on Lanes 85, 86, and 87.
- Harvest those chats when idle.
- Do not push either repo.


## Update: Dec 30, 2026, ~4:55 AM PT (Lanes 85 and 86 harvested; Lanes 88 and 89 launched)

- Lane 85 audit of Lane 83 finished on chat 253debb5. Harvested to research/daex_cloud/outputs/lane85/. Local tests **20/20**. Verdict REPRODUCED. 12 PAPER_PASS / 165 PAPER_REJECT across 177 synthetic cases. No live placement path.
- Lane 86 audit of Lane 84 finished on chat c34e52d6. Harvested to research/daex_cloud/outputs/lane86/. Local tests **22/22**. Verdict REPRODUCED. 18 PAPER_PASS / 165 PAPER_REJECT across 183 synthetic cases. Against-lean high-prob rejected 12/12. No live placement path.
- Lane 88, an audit of Lane 85, was sent to idle chat 253debb5. Lane 89, an audit of Lane 86, was sent to idle chat c34e52d6. Lane 87 placement-path guard recheck is still running on chat b50a3214.
- Safe local mkdir, edit, and Python approvals were granted. No git push, PR, or database access was approved.
- Credits: **3,765 of 6,000** left. The two 32 GB computers were running daemon follow-ups again after a short idle gap. Neither repo was pushed.
- Next run: pump safe local approvals on Lanes 87, 88, and 89 and harvest them when idle.

## Update: Dec 30, 2026, ~8:48 AM PT (Lanes 98–108 harvested; Lanes 109–111 running)

### Account, credits & capacity (live CLI, Dec 30 2026 ~8:47 AM PT)
- Pro plan: **3,574 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**.
- Cloud computers: **5 of 10 in use**, all running.
  - 2x Standard 4 CPU / 32 GB: owdxcbmeb7, tilsgsykn9.
  - 3x Small 2 CPU / 4 GB: tisa1c3qka, 00rgvozd9z, 6z9sbpegsu (free).
- No new computer was launched. Existing computers were reused. New Medium/Large launches ask for confirmation, so they were not started.
- /workspace/master-betting still has no git remote. daex-cloud-bundles was **not pushed**.

### Harvested this run
LANES.md had not been updated since ~4:55 AM PT. Lane 98 had finished earlier and was still unharvested.

| Output | Chat | Local tests | Result |
|---|---|---|---|
| lane98 audit of Lane 95 | b50a3214 | **20/20** | REPRODUCED. 12 PAPER_PASS / 32 PAPER_REJECT across 44 synthetic cases. No live placement path. Printed hashes match. No commit. |
| lane100 audit of Lane 96 | 253debb5 | **21/21** | REPRODUCED. 12 PAPER_PASS / 165 PAPER_REJECT across 177 synthetic cases. 54/54 insecure-role and 12/12 against-lean rejected. Transcript redacted one ticker-token assignment; restored as TOKEN.get(sport), after which the printed SHA-256 matched. |
| lane101 audit of Lane 99 | c34e52d6 | **22/22** | REPRODUCED. 18 PAPER_PASS / 165 PAPER_REJECT across 183 synthetic cases. 12/12 against-lean high-probability alts rejected. Hashes match. |
| lane102 audit of Lane 98 | b50a3214 | **22/22** | REPRODUCED. 12 PAPER_PASS / 32 PAPER_REJECT across 44 synthetic cases. No live placement path. Hashes match. |
| lane103 audit of Lane 100 | 253debb5 | **21/21** | REPRODUCED. Same 12/165 of 177 counts. Redacted assignment restored as TOK.get(sport); printed hash matched. |
| lane104 audit of Lane 101 | c34e52d6 | **22/22** | REPRODUCED. 18 PAPER_PASS / 165 PAPER_REJECT across 183 synthetic cases. Hashes match. |
| lane105 audit of Lane 102 | b50a3214 | **23/23** | REPRODUCED. 12 PAPER_PASS / 32 PAPER_REJECT across 44 synthetic cases. No live placement path. Hashes match. |
| lane106 audit of Lane 104 | c34e52d6 | **22/22** | REPRODUCED. 18 PAPER_PASS / 165 PAPER_REJECT across 183 synthetic cases. Hashes match. |
| lane107 audit of Lane 103 | 253debb5 | **21/21** | REPRODUCED. Same 12/165 of 177 counts. Redacted assignment restored as SPORT_TOKEN.get(sport); printed hash matched. |
| lane108 audit of Lane 106 | c34e52d6 | **22/22** | REPRODUCED. 18 PAPER_PASS / 165 PAPER_REJECT across 183 synthetic cases. Hashes match. |

Harvested under research/daex_cloud/outputs/lane98, lane100, lane101, lane102, lane103, lane104, lane105, lane106, lane107, and lane108.

### Active work
| Chat | Computer | Task | Status ~8:48 AM PT |
|---|---|---|---|
| b50a3214 | tisa1c3qka | Lane 109 audit of Lane 105 placement guard | running after safe local approvals |
| 253debb5 | 00rgvozd9z | Lane 110 audit of Lane 107 side-first role | running after safe local report edit approval |
| c34e52d6 | 6z9sbpegsu | Lane 111 audit of Lane 108 side-first | running after safe local edit approval |
| dc89a570 | owdxcbmeb7 | daemon research | daemon-managed |
| 1268827b | tilsgsykn9 | daemon research | running |

Safe local read, edit, mkdir, Python, unittest, ls, and hash approvals were granted one at a time. No git push, PR, or database access was approved.

### Next run
- Pump safe local approvals on Lanes 109, 110, and 111.
- Harvest those chats when idle.
- Do not push either repo.

## Update: Dec 30, 2026, ~8:50 AM PT (Lane 109 harvested; Lane 112 launched)

- Lane 109 audit of Lane 105 finished on chat b50a3214. Harvested to research/daex_cloud/outputs/lane109/. Local tests **24/24**. Verdict REPRODUCED. 12 PAPER_PASS / 32 PAPER_REJECT across 44 synthetic cases. No live placement path. Printed hashes match.
- Lane 112, an audit of Lane 109, was sent to idle chat b50a3214.
- Safe local Python and hash approvals were granted on Lane 111. Lane 110 is still running on chat 253debb5.
- Neither repo was pushed.


## Update: Dec 30, 2026, ~10:28 AM PT (Lanes 110 and 111 harvested; small OpenCode chats cannot take new work)

### Account, credits & capacity (live CLI, Dec 30 2026 ~10:28 AM PT)
- Pro plan: **3,477 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**.
- Cloud computers: **5 of 10 in use**, all running.
  - 2x Standard 4 CPU / 32 GB: owdxcbmeb7, tilsgsykn9, both running daemon research.
  - 3x Small 2 CPU / 4 GB: tisa1c3qka, 00rgvozd9z, 6z9sbpegsu (free).
- No new computer was launched. New Medium/Large launches ask for confirmation, so they were not started.
- /workspace/master-betting still has no git remote. daex-cloud-bundles was **not pushed**.

### Harvested this run
| Output | Chat | Local tests | Result |
|---|---|---|---|
| lane110 audit of Lane 107 | 253debb5 | **21/21** | REPRODUCED. 12 PAPER_PASS / 165 PAPER_REJECT across 177 synthetic cases. 54/54 insecure-role and 12/12 against-lean rejected. No live placement path. Printed SHA-256 values match. No commit. |
| lane111 audit of Lane 108 | c34e52d6 | **22/22** | REPRODUCED. 18 PAPER_PASS / 165 PAPER_REJECT across 183 synthetic cases. 12/12 against-lean high-probability alts rejected. No live placement path. Printed SHA-256 values match. No commit. |

Harvested under research/daex_cloud/outputs/lane110 and research/daex_cloud/outputs/lane111. Files were rebuilt from the saved chat transcripts.

### Blocked
- Lane 112 audit of Lane 109 is still blocked on chat b50a3214, waiting about 1h20m on a safe local edit of outputs/lane112/audit_lane109.py. Approving and denying that item both fail with: "DAEX restarted while this waited, and the chat could not go on." Interrupt did not clear it.
- Sending new briefs to idle OpenCode chats 253debb5 and c34e52d6 failed: "Reconnect this chat with an OpenCode Console key before sending."
- Provider status on the three Small computers: OpenCode needs sign-in (only free models run) and GitHub Copilot needs sign-in. The two 32 GB computers still show OpenCode signed in through OpenCode Zen and are running daemon tasks.
- Creating a replacement OpenCode chat on lane1 failed: "Choose an OpenCode Console API key for Zen or Go in Settings."
- Prepared but not dispatched: bundles/LANE113_nfl_qb_offtarget_cla986.md and bundles/LANE114_nba_rebound_chance_cla997.md. Not pushed.

### Active work
| Chat | Computer | Task | Status ~10:28 AM PT |
|---|---|---|---|
| b50a3214 | tisa1c3qka | Lane 112 audit of Lane 109 | blocked on stale edit approval |
| 253debb5 | 00rgvozd9z | Lane 110 finished and harvested | idle; new send refused, OpenCode key missing |
| c34e52d6 | 6z9sbpegsu | Lane 111 finished and harvested | idle; new send refused, OpenCode key missing |
| dc89a570 | owdxcbmeb7 | daemon research | running |
| 1268827b | tilsgsykn9 | daemon research | running |

Stale Copilot git switch -c requests on e772ea64 and 5a27a00f were left unanswered. No git push, PR, or database access was approved.

### Next run
- If the Small computers have OpenCode signed in again, dispatch LANE113 and LANE114 and retry the Lane 112 approval.
- Leave the 32 GB daemon chats running.
- Do not push either repo.

## Update: Dec 30, 2026, ~12:25 PM PT (approvals checked; cloud providers blocked; 32 GB transcript harvest)

### Account, credits & capacity (live CLI, Dec 30 2026 ~12:22 PM PT)
- Pro plan: **3,393 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**.
- Cloud computers: **5 of 10 in use**. Both Standard 4 CPU / 32 GB computers (owdxcbmeb7, tilsgsykn9) were awake, and the three Small computers were cycling awake/asleep under the daemon.
- No new computer was launched. A new Medium/Large launch asks for confirmation, and the existing computers cannot take new model work until provider sign-in is restored.
- /workspace/master-betting still has no git remote. daex-cloud-bundles was **not pushed**.

### Approvals
- Lane 112 on chat b50a3214 is still blocked on the safe local edit outputs/lane112/audit_lane109.py (about 3h12m). Approving it again failed: "DAEX restarted while this waited, and the chat could not go on."
- No other active lane chat had a pending approval. No git push, PR, or database access was approved.

### Blocked providers
- Small Copilot daemon chats 1c13c6ca, d9203587, and e31e7c74 accept dispatches and then fail in about 2 minutes: "Session was not created with authentication info or custom provider." Those quick finishes are failures, not completed research.
- OpenCode chats 253debb5 and c34e52d6 remain idle. Earlier sends failed because the OpenCode Console key is missing.
- The two 32 GB OpenCode chats dc89a570 and 1268827b are idle. New sends fail: "Reconnect this chat with an OpenCode Console key before sending." The daemon keeps waking those paid computers and returning the specs to the queue.
- Claude chat d99e40b1 refused Lane 113: the Claude pass was removed, and Claude subscriptions on DAEX Cloud can only run in a CLI session. A Claude CLI start on lane4 returned a session id, but no saved session or lane113 output appeared afterward.
- Prepared briefs LANE113 and LANE114 were not dispatched.

### Harvested from transcripts
Finished 32 GB daemon waves were not copied as files. Transcript summaries are in research/daex_cloud/outputs/daex247_32gb_transcript_harvest_20261230/SUMMARY.md.

| Task | Chat | Commit | Result |
|---|---|---|---|
| daex247_01455 NCAAF maker-fills | dc89a570 | 56d8e71 | NO NOMINATION |
| daex247_01456 NBA rfq-sizing | dc89a570 | 1a34c5f | NO NOMINATION |
| daex247_01458 NCAAB winning-side-alts | dc89a570 | 9cd6d8e | NO NOMINATION |
| daex247_01460 NBA maker-fills | dc89a570 | 9c6df30 | NO NOMINATION |
| daex247_01464 NBA sharp-discounts | 1268827b | 1438509 | NO NOMINATION, 5/5 tests |
| daex247_01467 NCAAF profitable-pregame | 1268827b | ee5f010 | NO NOMINATION, 5/5 tests |
| daex247_01469 NFL sharp-discounts | 1268827b | f39e514 | NO NOMINATION, 5/5 tests |
| daex247_01470 NHL rfq-sizing | 1268827b | 387ea4b | NO NOMINATION, 5/5 tests |

### Next run
- Dispatch LANE113 and LANE114 only after OpenCode or Copilot can actually run on a cloud computer.
- Retry the Lane 112 edit approval only if the stale approval can be answered.
- Do not push either repo.


## Update: Dec 30, 2026, ~2:20 PM PT (providers still blocked; no new harvest)

### Account, credits & capacity (live CLI, Dec 30 2026 ~2:20 PM PT)
- DAEX account is signed in as <redacted-email>. This is not a DAEX account-auth expiry.
- Pro plan: **3,319 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**. Down from 3,393 at ~12:22 PM PT while the two Standard 4 CPU / 32 GB computers kept being woken by the daemon and could not take new OpenCode work.
- Cloud computers: **5 of 10 in use**. Both 32 GB computers (owdxcbmeb7, tilsgsykn9) and the three Small computers (tisa1c3qka, 00rgvozd9z, 6z9sbpegsu) were awake at this check; the daemon keeps cycling the Small computers and rewaking the 32 GB computers.
- No new computer was launched. A new cloud launch asks for confirmation, and existing chats still cannot run model work until provider sign-in is restored.
- /workspace/master-betting still has no git remote. daex-cloud-bundles was **not pushed**.

### Approvals
- Lane 112 on chat b50a3214 is still blocked on the safe local edit outputs/lane112/audit_lane109.py (about 5h08m). Approving it again failed: "DAEX restarted while this waited, and the chat could not go on."
- Stale Copilot requests to run git switch -c on e772ea64 (lane 29) and 5a27a00f (lane 30) were left unanswered, same as earlier runs.
- No other checked active chat had a pending approval: 253debb5, c34e52d6, d9203587, 1c13c6ca, e31e7c74, dc89a570, 1268827b, d99e40b1, 2c4f44c0.
- No git push, PR, or database access was approved.

### Blocked providers
- Small Copilot daemon chats 1c13c6ca, d9203587, and e31e7c74 still accept dispatches and then fail within seconds: "Session was not created with authentication info or custom provider." Daemon finished lines after 12:20 PM PT are those failures, not completed research.
- OpenCode chats 253debb5, c34e52d6, dc89a570, and 1268827b are idle. New sends to the 32 GB OpenCode chats still fail: "Reconnect this chat with an OpenCode Console key before sending." The daemon returns those specs to the queue.
- Queue still holds auto-001432, auto-001435, auto-001437, auto-001438, auto-001439, and auto-001440.
- Prepared briefs LANE113 and LANE114 were not dispatched.
- Nothing new was harvested. Lane 112 has no local output folder.

### Next run
- Dispatch LANE113 and LANE114 only after OpenCode or Copilot can actually run on a cloud computer.
- Retry the Lane 112 edit approval only if the stale approval can be answered.
- Do not push either repo.


## Update: Dec 30, 2026, ~4:24 PM PT (providers still blocked; two earlier 32 GB results harvested)

### Account, credits & capacity (live CLI, Dec 30 2026 ~4:24 PM PT)
- DAEX account is signed in as <redacted-email>. This is not a DAEX account-auth expiry.
- Pro plan: **3,231 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**. Down from 3,319 at ~2:20 PM PT while the daemon kept waking the two Standard 4 CPU / 32 GB computers.
- Cloud computers: **5 of 10 in use**, all running at this check.
  - 2x Standard 4 CPU / 32 GB: owdxcbmeb7 (lane4-32gb-claude), tilsgsykn9 (lane5-32gb-opencode).
  - 3x Small 2 CPU / 4 GB: tisa1c3qka, 00rgvozd9z, 6z9sbpegsu (free).
- No new computer was launched. A new Medium/Large launch asks for confirmation, so it was not started.
- /workspace/master-betting still has no git remote. daex-cloud-bundles was **not pushed**.

### Approvals
- Lane 112 on chat b50a3214 is still blocked on the safe local edit outputs/lane112/audit_lane109.py (about 7h15m). Approving it again failed: "DAEX restarted while this waited, and the chat could not go on."
- Stale Copilot requests to run git switch -c on e772ea64 (lane 29) and 5a27a00f (lane 30) were left unanswered. Those chats are about 41 hours old, and Copilot on the Small computers needs sign-in.
- No other checked active chat had a pending approval.
- No git push, PR, or database access was approved.

### Blocked providers
- Small Copilot daemon chats 1c13c6ca, d9203587, and e31e7c74 are idle after failed turns. Latest failures: "Session was not created with authentication info or custom provider" (d9203587 at 4:20 PM PT, 1c13c6ca at 4:10 PM PT, e31e7c74 at 4:08 PM PT).
- OpenCode chats 253debb5, c34e52d6, dc89a570, and 1268827b are idle. Existing OpenCode sessions still report recovery state reconnect.
- Lane4 provider status says OpenCode is signed in through OpenCode Zen, but creating a new OpenCode chat there for Lane 113 failed: "Choose an OpenCode Console API key for Zen or Go in Settings."
- A new free-model OpenCode chat fc74e8ad was created on lane2 and sent LANE114. The turn failed immediately: "Turn on DAEX Free Models in DAEX first."
- Prepared briefs LANE113 and LANE114 were not successfully dispatched.

### Harvested from transcripts
Two completed 32 GB results that were missing from the ~12:25 PM PT summary were copied into research/daex_cloud/outputs/daex247_32gb_transcript_harvest_20261230/.

| Task | Chat | Commit | Result |
|---|---|---|---|
| daex247_01463 auto-001392 NCAAF winning-side-alts | dc89a570 | f49cc74 | NO NOMINATION. 6 unit tests passed. All 9 midpoint-bracket variants UNTESTABLE. |
| daex247_01471 00-llmr-bet-check-10am-20261230-1000 | 1268827b | 1e1c04e | 2/2 tests. Referenced derived inputs were absent locally, so ticket status and exposure checks were unavailable. |

Lane 112 still has no local output folder.

### Next run
- Dispatch LANE113 and LANE114 only after OpenCode, Copilot, or DAEX Free Models can actually run on a cloud computer.
- Retry the Lane 112 edit approval only if the stale approval can be answered.
- Do not push either repo.


## Update: Dec 30, 2026, ~6:16 PM PT (providers still blocked; no new harvest)

### Account, credits & capacity (live CLI, Dec 30 2026 ~6:15 PM PT)
- DAEX account is signed in as <redacted-email>. This is not a DAEX account-auth expiry.
- Pro plan: **3,155 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**. Down from 3,231 at ~4:24 PM PT while the two Standard 4 CPU / 32 GB computers stayed running.
- Cloud computers: **5 of 10 in use**, all 5 awake.
  - 2x Standard 4 CPU / 32 GB: owdxcbmeb7, tilsgsykn9.
  - 3x Small 2 CPU / 4 GB: tisa1c3qka, 00rgvozd9z, 6z9sbpegsu (free).
- No new computer was launched. A new Medium/Large launch asks for confirmation, so it was not started.
- /workspace/master-betting still has no git remote. daex-cloud-bundles was **not pushed**.
- Usage limits: Claude weekly **48% left** (Fable 0%), resets in 6d 6h. Codex monthly **0%**, resets in 9d 23h. Copilot monthly **0%**, resets in 21h 44m.

### Approvals
- Lane 112 on chat b50a3214 is still blocked on the safe local edit outputs/lane112/audit_lane109.py (about 9h08m). Approving it again failed: "DAEX restarted while this waited, and the chat could not go on."
- Stale Copilot requests to run git switch -c on e772ea64 (lane 29) and 5a27a00f (lane 30) were left unanswered. Those chats are about 43 hours old, and Copilot monthly quota is used up.
- No other checked active chat had a pending approval.
- No git push, PR, or database access was approved.

### Blocked providers
- Small Copilot daemon chats are idle after failed turns. Latest failures: "Session was not created with authentication info or custom provider" (e31e7c74 at 6:07 PM PT, d9203587 at 6:02 PM PT, 1c13c6ca at 5:52 PM PT). Those quick finishes are failures, not completed research.
- OpenCode chats 253debb5, c34e52d6, dc89a570, and 1268827b are idle. Lane 114 chat fc74e8ad is still the failed free-model turn: "Turn on DAEX Free Models in DAEX first."
- Grok chat 2c4f44c0 remains idle on a usage limit with no reset time.
- Claude CLI sessions 795c9742 and b5588258 on owdxcbmeb7 still say Claude Code isn't signed in on that machine. Lane 113 did not run there.
- Prepared briefs LANE113 and LANE114 were not successfully dispatched.
- Nothing new was harvested. Lane 112 still has no local output folder. The 32 GB transcript harvest from ~4:24 PM PT is unchanged.

### Next run
- Dispatch LANE113 and LANE114 only after OpenCode, Copilot, Claude on the cloud computers, or DAEX Free Models can actually run.
- Retry the Lane 112 edit approval only if the stale approval can be answered.
- Do not push either repo.

## Update: Dec 30, 2026, ~8:20 PM PT (providers still blocked; no new harvest)

### Account, credits & capacity (live CLI, Dec 30 2026 ~8:20 PM PT)
- DAEX account CLI still works for cloud status and chat reads. This is not a DAEX account-auth expiry.
- Pro plan: **3,117 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**. Down from 3,155 at ~6:15 PM PT. Unchanged during this check.
- Cloud computers: **5 of 10 in use**.
  - 2x Standard 4 CPU / 32 GB: owdxcbmeb7, tilsgsykn9, both **asleep**. Not woken, so they would not burn credits while providers cannot run.
  - 3x Small 2 CPU / 4 GB: tisa1c3qka, 00rgvozd9z, 6z9sbpegsu (free). lane1 was asleep and was woken for this check; all three Small computers were running afterward.
- No new computer was launched. A new Medium/Large launch asks for confirmation, and the cloud computers still have no signed-in model provider.
- /workspace/master-betting still has no git remote. daex-cloud-bundles was **not pushed**.

### Approvals
- Lane 112 on chat b50a3214 is still blocked on the safe local edit outputs/lane112/audit_lane109.py (about 11h10m). Approving it again failed: "DAEX restarted while this waited, and the chat could not go on."
- Stale Copilot requests to run git switch -c on e772ea64 (lane 29) and 5a27a00f (lane 30) were left unanswered. Those chats are about 45 hours old, and Copilot on the Small computers needs sign-in.
- No other checked active chat had a pending approval: 1c13c6ca, d9203587, e31e7c74, fc74e8ad, 253debb5, c34e52d6.
- No git push, PR, or database access was approved.

### Blocked providers
- Provider status on lane1, lane2, and lane3: Claude, Codex, OpenCode, and GitHub Copilot all need sign-in on the cloud computers. OpenCode says only its free models run, and those still fail with "Turn on DAEX Free Models in DAEX first."
- Small Copilot daemon chats failed again within about 2 minutes: "Session was not created with authentication info or custom provider" (1c13c6ca at 8:07 PM PT, e31e7c74 at 8:00 PM PT, d9203587 at 8:15 PM PT on daex247_01603 auto-001474). Those quick finishes are failures, not completed research.
- Lane 114 chat fc74e8ad is still the failed free-model turn from ~4:23 PM PT.
- The two 32 GB computers stayed asleep. Earlier daemon logs still show OpenCode sends refused: "Reconnect this chat with an OpenCode Console key before sending."
- Queue holds auto-001475 through auto-001480.
- Prepared briefs LANE113 and LANE114 were not successfully dispatched.
- Nothing new was harvested. Lane 112 still has no local output folder. The newest harvested folder remains daex247_32gb_transcript_harvest_20261230 from ~4:24 PM PT.

### Next run
- Dispatch LANE113 and LANE114 only after a model provider is signed in on a cloud computer, or DAEX Free Models is turned on.
- Retry the Lane 112 edit approval only if the stale approval can be answered.
- Do not wake the paid 32 GB computers while their providers cannot run.
- Do not push either repo.


## Update: Dec 30, 2026, ~10:26 PM PT (providers still blocked; no new harvest)

### Account, credits & capacity (live CLI, Dec 30 2026 ~10:26 PM PT)
- DAEX account CLI still works for cloud status, saved-chat reads, and live chat status. This is not a DAEX account-auth expiry.
- Pro plan: **3,117 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**. Unchanged from ~8:20 PM PT.
- Cloud computers: **5 of 10 in use**.
  - 2x Standard 4 CPU / 32 GB: owdxcbmeb7, tilsgsykn9, both **asleep**. Not woken, so they would not burn credits while providers cannot run.
  - 3x Small 2 CPU / 4 GB: tisa1c3qka, 00rgvozd9z, 6z9sbpegsu (free). The daemon keeps waking them; all three were running at this check.
- New lane: daex cloud status says a new lane can start now. No new computer was launched. A new Medium/Large launch asks for confirmation, and the existing cloud computers still have no signed-in model provider that can run the work.
- /workspace/master-betting still has no git remote. daex-cloud-bundles was **not pushed**.
- Usage limits: Claude weekly **48% left**. Codex monthly **0%**, resets in 9 days. Copilot monthly **0%**, resets in 17 hours.

### Approvals
- Lane 112 on chat b50a3214-f2b0-4c4a-accf-e7975a420b89 is still blocked on the safe local edit outputs/lane112/audit_lane109.py (about 13h18m). Approving it again failed: "DAEX restarted while this waited, and the chat could not go on."
- Stale Copilot requests to run git switch -c on e772ea64 (lane 29) and 5a27a00f (lane 30) were left unanswered. Those chats are about 47 hours old, and the briefs forbid git switch on the shared worktree.
- No other checked active chat had a pending approval: 1c13c6ca, d9203587, e31e7c74, fc74e8ad, 253debb5, c34e52d6.
- No git push, PR, or database access was approved.

### Blocked providers
- Provider status on lane1, lane2, and lane3: Claude, Codex, OpenCode, and GitHub Copilot all need sign-in on the cloud computers. OpenCode says only its free models run, and those previously failed with "Turn on DAEX Free Models in DAEX first."
- Small Copilot daemon chats are idle after quick finishes, which are failures, not completed research. Latest saved prompts: 1c13c6ca daex247_01615 auto-001486, d9203587 daex247_01613 auto-001484, e31e7c74 daex247_01616 auto-001487. The saved transcripts contain the prompts and no assistant result.
- Lane 114 chat fc74e8ad is still the failed free-model turn. OpenCode chats 253debb5 and c34e52d6 remain idle on already harvested Lane 110 and Lane 111.
- The two 32 GB computers stayed asleep. Their latest saved results are still daex247_01463 commit f49cc74 and daex247_01471 commit 1e1c04e, both already harvested.
- Queue holds auto-001488 through auto-001492.
- Prepared briefs LANE113 and LANE114 were not successfully dispatched.
- Nothing new was harvested. Lane 112 still has no local output folder. The newest harvested folder remains daex247_32gb_transcript_harvest_20261230 from ~4:24 PM PT.

### Next run
- Dispatch LANE113 and LANE114 only after a model provider is signed in on a cloud computer, or DAEX Free Models is turned on.
- Retry the Lane 112 edit approval only if the stale approval can be answered.
- Do not wake the paid 32 GB computers while their providers cannot run.
- Do not push either repo.


## Update: Dec 31, 2026, ~12:27 AM PT (providers still blocked; no new harvest)

### Account, credits & capacity (live CLI, Dec 31 2026 ~12:21 AM PT)
- DAEX account is signed in as <redacted-email>. This is not a DAEX account-auth expiry.
- Pro plan: **3,114 of 6,000 credits left** (resets 2027-01-27); plus **100 earned credits**. Down from 3,117 at ~10:26 PM PT.
- Cloud computers: **5 of 10 in use**.
  - 2x Standard 4 CPU / 32 GB: owdxcbmeb7, tilsgsykn9, both **asleep**. Not woken, so they would not burn credits while providers cannot run.
  - 3x Small 2 CPU / 4 GB: tisa1c3qka, 00rgvozd9z, 6z9sbpegsu (free). The daemon keeps waking them; they were running during this check.
- New lane: daex cloud status says a new lane can start now. No new computer was launched. A new Medium/Large launch asks for confirmation, and the existing cloud computers still have no signed-in model provider that can run the work.
- /workspace/master-betting still has no git remote. daex-cloud-bundles was **not pushed**.
- Usage limits: Claude weekly **48% left** (Fable 0%). Codex monthly **0%**, resets in 9d 17h. Copilot monthly **0%**, resets in 15h 35m.

### Approvals
- Lane 112 on chat b50a3214-f2b0-4c4a-accf-e7975a420b89 is still blocked on the safe local edit outputs/lane112/audit_lane109.py (about 15h19m). Approving it again failed: "DAEX restarted while this waited, and the chat could not go on."
- Stale Copilot requests to run git switch -c on e772ea64 (lane 29) and 5a27a00f (lane 30) were left unanswered. Those chats are about 49 hours old, and the briefs forbid git switch on the shared worktree.
- No other checked active chat had a pending approval: 1c13c6ca, d9203587, e31e7c74, fc74e8ad, 253debb5, c34e52d6.
- No git push, PR, or database access was approved.

### Blocked providers
- Small Copilot daemon chats failed again within seconds: "Session was not created with authentication info or custom provider" (1c13c6ca daex247_01645 auto-001508 at 12:18 AM PT, d9203587 daex247_01646 auto-001509 at 12:18 AM PT, e31e7c74 daex247_01647 auto-001510 at 12:18 AM PT). Those quick finishes are failures, not completed research.
- Sending LANE113 to idle OpenCode chat 253debb5 failed: "Reconnect this chat with an OpenCode Console key before sending." A new OpenCode chat on lane2 failed: "Choose an OpenCode Console API key for Zen or Go in Settings."
- A Claude chat create on lane2 failed: "Claude subscriptions on DAEX Cloud can only run in a CLI session." A Claude CLI start on lane2 opened shell session abbffb7d and printed: "DAEX did not start Claude Code: it isn't signed in on this machine."
- Lane 114 chat fc74e8ad is still the failed free-model turn: "Turn on DAEX Free Models in DAEX first."
- Queue holds auto-001511 through auto-001516.
- Prepared briefs LANE113 and LANE114 were not successfully dispatched.
- Nothing new was harvested. Lane 112 still has no local output folder. The newest harvested folder remains daex247_32gb_transcript_harvest_20261230 from ~4:24 PM PT.

### Next run
- Dispatch LANE113 and LANE114 only after a model provider is signed in on a cloud computer, an OpenCode Console key is chosen there, or DAEX Free Models is turned on.
- Retry the Lane 112 edit approval only if the stale approval can be answered.
- Do not wake the paid 32 GB computers while their providers cannot run.
- Do not push either repo.


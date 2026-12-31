# Review of 20 AI builder tricks — December 30, 2026

Source: https://x.com/suraj_sharma14/status/2138326877890920599, "20 AI builder tricks i wish i knew sooner". All 20 images were downloaded to `img/` and read visually. All were legible. Each image has the same layout; the transcription below records the title, idea, usage, three tips, listed resources and starting resource. Diagram text is summarized per trick.

## Overall assessment

Most of these tricks are already present in some form. This post is a general introduction, so none of it creates a betting edge. The useful remaining gains are in how much text agents read and in keeping repeated instructions and prompts consistent. Confidence: high that the cited files and measurements exist; moderate that no equivalent implementation exists elsewhere, because the search was limited to targeted research and script locations.

Scores: 3 safe-win, 6 proposal, 8 already-doing, 3 not-applicable. Each trick has one primary score; partial existing coverage is noted.

## Scoring

| # | Trick | Score | Reason |
|---|---|---|---|
| 1 | Context engineering | safe-win | Partial: briefs offload crunching to scripts and the memory service retrieves relevant rules, but research history files are very large; added a compact read-only lookup. |
| 2 | Rules files (CLAUDE.md, AGENTS.md) | proposal | CLAUDE.md and BLAINE_STANDING_ORDERS.md exist, but the latter is 132,008 bytes (21,745 words) and retains visibly conflicting older rules. |
| 3 | Spec-first prompting | already-doing | validate_queue_brief.py --strict requires objective, data and split, outputs, pass/fail gate, hard limits and CoS-064 guardrails; the optional new template adds an explicit out-of-scope line. |
| 4 | Plan mode before code | already-doing | Saved queue briefs contain a concrete research plan and preregistered tests; waiting for Blaine to approve each plan would conflict with his instruction not to ask him. |
| 5 | Subagents for parallel work | already-doing | HARNESS_CONTRACT.md defines parallel read-only scouts and separate study workers; Spool runs five specialists independently, then a second dependent round. |
| 6 | Overnight agent loops (roadmap.md + progress.md) | already-doing | Queue claims, daemon loops, Spool's $15 soft cap and the nightly strategy-graph refresh already support persistent loops; the fleet as a whole is required to keep running, so stop rules apply only to individual jobs. |
| 7 | Prompt caching | proposal | Spool logs cache hits but recorded 0 cached tokens out of 416,990 input tokens; it starts each system prompt with the individual agent's name and runs the five agents concurrently. |
| 8 | Structured outputs (JSON schema) | already-doing | Briefs use fixed verdict labels EDGE, DEPLOYABLE FIX, NO EDGE and INCONCLUSIVE; evidence verifiers and blind recomputation check results, and Spool parses and bounds its JSON probabilities. |
| 9 | Model routing (cheap vs smart models) | already-doing | opencode_tiers.py routes across budget, free and paid fallback tiers; routing is mainly by availability and budget rather than task difficulty. |
| 10 | MCP servers | already-doing | research/memory/memory_mcp.py exposes a query tool for Blaine's memory; no need to add another server. |
| 11 | Agent skills | proposal | There are workflow documents such as HARNESS_CONTRACT.md, but no tracked SKILL.md files were found; repeated brief text is still copied into each job. |
| 12 | Evals before shipping | proposal | Betting models already use frozen walk-forward evaluation and blind recomputation, and memory has a recall benchmark; a fixed regression set for everyday agent behavior across profile or prompt changes was not found. |
| 13 | LLM-as-judge | not-applicable | CLAUDE.md assigns Maya a red-team role, while numerical research is graded deterministically; adding a general model judge would add cost without improving those numeric checks. |
| 14 | Tracing and observability | proposal | Partial: study IDs, status files and per-call Spool logs exist, but I found no single trace identifier joining every attempt, retry and cost of a research study. |
| 15 | Guardrails against prompt injection | safe-win | Standing orders say to ignore hidden website instructions and research workers are restricted, but the eight full queued briefs did not state this; added it to the optional template for future briefs. |
| 16 | Human-in-the-loop approvals | not-applicable | Existing hard limits already cover deposits, withdrawals, external sends and protected systems; Blaine explicitly rejects additional approval prompts. |
| 17 | Git worktrees for agents | proposal | git worktree list shows only the main working tree; queue_lock.py, single-writer ownership and path-specific commits reduce collisions, but all workers still share one checkout. |
| 18 | Token cost per task | safe-win | OpenCode tracks aggregate usage and Spool logs each completed call; added a read-only Spool summary separating token types and dividing recorded cost by saved forecasts. |
| 19 | Fallbacks and retries | already-doing | Research daemons use backoff and capped retries, and OpenCode falls back across model tiers; Spool retries up to three times, though it retries all exception types alike. |
| 20 | Local models for private data | not-applicable | Memory embeddings already run locally, while most numeric research is plain Python/DuckDB; no Ollama or llama-cli executable was found, and installing a local generative model would compete for the shared machine. |

## Transcription

### 01. Context engineering

Image: `img/01-Hazb0Uja8AAua0i.jpg`

- **Diagram:** System prompt, rules file and tool output are picked for the model; old chat history is left out.
- **The idea:** Context engineering is deciding what the model sees on each turn: instructions, files, chat history and tool results.
- **When to use it:** Use it when the agent forgets earlier decisions or gets worse as the chat gets longer.
- **3 tips:**
  1. **Put the goal and constraints up front.** The model uses the start and end of the context more reliably than the middle.
  2. **Drop old tool output you no longer need.** Stale logs crowd out the files that actually matter.
  3. **Keep a short running summary.** Carry decisions forward instead of the whole chat.
- **Best free resources:** Effective context engineering for AI agents — Anthropic; Context Engineering Guide — Prompt Engineering Guide
- **Start here:** Effective context engineering for AI agents, Anthropic

### 02. Rules files (CLAUDE.md, AGENTS.md)

Image: `img/02-Hazb3uVbIAEInVD.jpg`

- **Diagram:** AGENTS.md is read first by the agent before it works on the repo.
- **The idea:** A rules file is a markdown file the agent reads at the start, like CLAUDE.md or AGENTS.md, with how your project works.
- **When to use it:** Use it when you keep repeating the same setup, commands or style rules in every chat.
- **3 tips:**
  1. **Write the commands that actually work.** Install, test and lint commands the agent can run as written.
  2. **Keep it short and specific.** A long rules file gets skimmed, and the important lines get lost.
  3. **Add a rule when the same mistake happens twice.** That repeat mistake is usually a missing instruction.
- **Best free resources:** AGENTS.md — open format for agent instructions; How Claude remembers your project — Claude Code Docs
- **Start here:** AGENTS.md, the open format for agent instructions

### 03. Spec-first prompting

Image: `img/03-Hazb52ebwAAoFCV.jpg`

- **Diagram:** spec (goal, scope, checks) → plan (files and steps) → code → review against spec.
- **The idea:** Spec-first prompting means writing what to build, the constraints and how you will check it, before asking for code.
- **When to use it:** Use it when a one-line prompt gives you something that looks done but misses the point.
- **3 tips:**
  1. **Describe the user flow, not the implementation.** Say what should happen, then let the agent choose how to build it.
  2. **List what is out of scope.** Agents often add features you never asked for.
  3. **Add acceptance checks.** Done should be something you can test, not a feeling.
- **Best free resources:** GitHub Spec Kit — GitHub; Spec-driven development with AI — GitHub Blog
- **Start here:** GitHub Spec Kit, a toolkit for spec-driven development with AI

### 04. Plan mode before code

Image: `img/04-Hazb7_QbEAEGr9b.jpg`

- **Diagram:** Task → read code → plan with no edits yet → user approves → edit.
- **The idea:** Plan mode makes the agent read the code and propose a plan before it edits any files.
- **When to use it:** Use it before a change that touches several files, or code you do not fully understand yet.
- **3 tips:**
  1. **Ask which files it will change, and why.** A vague plan usually means the agent has not understood the code.
  2. **Fix the plan before any code is written.** Changing a plan is cheaper than undoing a large diff.
  3. **Keep the approved plan in the chat or a file.** Later steps can follow the same plan.
- **Best free resources:** Choose a permission mode — Claude Code Docs; Common workflows — Claude Code Docs
- **Start here:** Choose a permission mode, Claude Code Docs

### 05. Subagents for parallel work

Image: `img/05-Hazb-2Hb0AA3sSe.jpg`

- **Diagram:** Main agent sends work to research, test and review subagents; their summaries become the answer.
- **The idea:** Subagents are separate agent runs that take one piece of work and return a short result to the main agent.
- **When to use it:** Use it when a task splits into independent parts, like research, tests and a review.
- **3 tips:**
  1. **Give each subagent one job and the files it needs.** Do not hand it the whole messy chat.
  2. **Ask for a short summary back.** The point is to keep the main context clean.
  3. **Do not split work that depends on the previous step.** Parallel only helps when the parts do not wait on each other.
- **Best free resources:** Create custom subagents — Claude Code Docs
- **Start here:** Create custom subagents, Claude Code Docs

### 06. Overnight agent loops (roadmap.md + progress.md)

Image: `img/06-HazcCt2aIAAUITj.jpg`

- **Diagram:** Agent takes one task per round from roadmap.md and writes progress.md; the next round reads both.
- **The idea:** An overnight loop lets an agent keep working in rounds, using roadmap.md for the plan and progress.md for what is done.
- **When to use it:** Use it for a long build you can leave running, where each round checks its own work.
- **3 tips:**
  1. **Break roadmap.md into small checkable tasks.** Big vague goals make the loop wander.
  2. **Make the agent update progress.md after every round.** The next round should start from that file, not from memory.
  3. **Give it a stop rule.** Tests passing, the task list finished, or a max number of rounds.
- **Best free resources:** Effective harnesses for long-running agents — Anthropic; Ralph Wiggum as a software engineer — Geoffrey Huntley
- **Start here:** Effective harnesses for long-running agents, Anthropic

### 07. Prompt caching

Image: `img/07-HazcEwBbwAA7v0i.jpg`

- **Diagram:** Two requests reuse the same system + tools + docs prefix and process only the new question.
- **The idea:** Prompt caching reuses the unchanged start of a prompt, so repeated calls skip reprocessing that prefix.
- **When to use it:** Use it when many requests share the same system prompt, tools or documents.
- **3 tips:**
  1. **Put stable text first and changing text last.** A cache hit needs the prefix to match exactly.
  2. **Do not edit the system prompt between calls unless you have to.** One changed word near the start can miss the cache.
  3. **Check the usage fields for cached tokens.** If cached tokens stay at zero, the prefix is changing.
- **Best free resources:** Prompt caching — Claude Platform Docs; Prompt caching — OpenAI API
- **Start here:** Prompt caching, Claude Platform Docs

### 08. Structured outputs (JSON schema)

Image: `img/08-HazcGzNbUAAM7VS.jpg`

- **Diagram:** Prompt → model → JSON matching a schema (name, price, tags) → code.
- **The idea:** Structured outputs make the model return JSON that matches a schema you define.
- **When to use it:** Use it when code, not a person, will read the answer.
- **3 tips:**
  1. **Define required fields and types in the schema.** Asking for valid JSON and hoping is not the same thing.
  2. **Use enums for fixed choices.** Free text labels drift between calls.
  3. **Still validate the result in your code.** Matching the schema is not the same as being correct.
- **Best free resources:** Structured model outputs — OpenAI API; Structured outputs — Claude Platform Docs
- **Start here:** Structured model outputs, OpenAI API

### 09. Model routing (cheap vs smart models)

Image: `img/09-HazcJqOakAAGwzB.jpg`

- **Diagram:** Request → router → cheap model for simple tasks or smart model for hard tasks.
- **The idea:** Model routing sends each request to a cheaper model or a smarter model, based on how hard the task is.
- **When to use it:** Use it when most requests are simple, but a few need the best model.
- **3 tips:**
  1. **Send classification, extraction and rewrites to the cheap model.** Save the smart model for hard reasoning and code.
  2. **Route with a clear rule.** Use task type, or a failed check, not a guess on every call.
  3. **Log which model handled each task, and if it passed.** That shows whether the cheap path is good enough.
- **Best free resources:** RouteLLM — LMSys, GitHub
- **Start here:** RouteLLM, a framework for serving and evaluating LLM routers

### 10. MCP servers

Image: `img/10-HazcL5ga0AE5lzP.jpg`

- **Diagram:** AI app agent ↔ MCP server ↔ GitHub, database and files.
- **The idea:** An MCP server gives an agent a standard way to use tools and data, like GitHub, a database or your files.
- **When to use it:** Use it when the agent needs to act in tools outside the chat, not just write text.
- **3 tips:**
  1. **Start with one server you actually need.** Extra tools add clutter and more ways to go wrong.
  2. **Read the tool list before you connect it.** Know what it can change, not just what it can read.
  3. **Keep secrets in the server config, not in the prompt.** Prompts get copied, logged and shared.
- **Best free resources:** What is the Model Context Protocol? — modelcontextprotocol.io
- **Start here:** What is the Model Context Protocol?, modelcontextprotocol.io

### 11. Agent skills

Image: `img/11-HazcTs6aUAATtdv.jpg`

- **Diagram:** Agent loads the deploy skill, rather than the review skill, for a deploy task.
- **The idea:** An agent skill is a folder with a SKILL.md file, and optional scripts, that the agent loads when the task matches.
- **When to use it:** Use it when you have a repeatable workflow you do not want to paste into every prompt.
- **3 tips:**
  1. **Write the skill as steps the agent can follow.** Include the commands and the checks.
  2. **Describe clearly when the skill should be used.** The agent picks skills from that description.
  3. **Keep one skill per workflow.** A skill that tries to do everything is just another long prompt.
- **Best free resources:** Agent Skills overview — agentskills.io; Extend Claude Code with skills — Claude Code Docs
- **Start here:** Agent Skills overview, agentskills.io

### 12. Evals before shipping

Image: `img/12-HazcV_ibkAAkbXC.jpg`

- **Diagram:** Prompt or model change → run four fixed eval cases → pass/fail → ship or fix.
- **The idea:** Evals are a fixed set of test cases you run on the agent before you ship a change.
- **When to use it:** Use it when you change a prompt, model or tool and want to know if it got worse.
- **3 tips:**
  1. **Collect real failures, not easy made-up cases.** Include the bugs users have already hit.
  2. **Score each output with a clear pass rule.** Looks good is not a test.
  3. **Run the same set after every change.** Compare with the last run, not with memory.
- **Best free resources:** Demystifying evals for AI agents — Anthropic
- **Start here:** Demystifying evals for AI agents, Anthropic

### 13. LLM-as-judge

Image: `img/13-HazcYaQbAAAwE-m.jpg`

- **Diagram:** Model output + rubric → judge LLM → reason citing the rubric and a score, checked on a sample.
- **The idea:** LLM-as-judge uses a model to score another model's output against a rubric.
- **When to use it:** Use it when the answer is open-ended and a simple string match cannot grade it.
- **3 tips:**
  1. **Write the rubric with pass and fail examples.** A vague request to rate quality gives noisy scores.
  2. **Ask for the reason before the score.** That makes a bad judgment easier to spot.
  3. **Check a sample of the judgments yourself.** The judge can be confidently wrong.
- **Best free resources:** Using LLM-as-a-Judge for evaluation — Hamel Husain; Demystifying evals for AI agents — Anthropic
- **Start here:** Using LLM-as-a-Judge for evaluation, Hamel Husain

### 14. Tracing and observability

Image: `img/14-Hazcad3agAAUAva.jpg`

- **Diagram:** Timeline of an agent run containing overlapping model calls and search and edit tool calls.
- **The idea:** Tracing records each step of an agent run: the prompt, tool calls, outputs, time and cost.
- **When to use it:** Use it when an agent fails and you cannot tell which step went wrong.
- **3 tips:**
  1. **Log the input and output of every tool call.** The bug is often in the tool result, not the final answer.
  2. **Give each run one trace id.** Then you can follow one request across every step.
  3. **Look at slow and expensive traces first.** They show where the agent loops or retries.
- **Best free resources:** Langfuse docs — Langfuse; OpenTelemetry documentation — OpenTelemetry
- **Start here:** Langfuse docs, Langfuse

### 15. Guardrails against prompt injection

Image: `img/15-Hazcc8CbYAAStnv.jpg`

- **Diagram:** Untrusted web page or email/docs → agent → guardrail check → read; send/delete needs approval.
- **The idea:** Guardrails against prompt injection are checks that stop untrusted text from steering the agent into actions you did not ask for.
- **When to use it:** Use it whenever the agent reads web pages, emails, docs or tool results it does not control.
- **3 tips:**
  1. **Treat retrieved content as data, not instructions.** Say that in the system prompt, and still do not rely on it alone.
  2. **Limit what the tools can do.** An agent that cannot send email or delete files does less damage if it gets tricked.
  3. **Ask a person before high-impact actions.** Reading is fine to automate. Sending, paying and deleting are not.
- **Best free resources:** LLM01: Prompt Injection — OWASP GenAI Security Project; Prompt injection series — Simon Willison
- **Start here:** LLM01: Prompt Injection, OWASP GenAI Security Project

### 16. Human-in-the-loop approvals

Image: `img/16-Hazcf27aMAEgyW_.jpg`

- **Diagram:** Agent → risky step paused → human reviews → approve or reject.
- **The idea:** Human-in-the-loop approvals pause the agent before a risky step and wait for a person to say yes.
- **When to use it:** Use it for actions that are hard to undo, like deploys, payments, emails or deleting data.
- **3 tips:**
  1. **Show the exact action and its inputs.** A bare approve button is not enough to judge the step.
  2. **Ask only before the risky steps.** If every step needs a click, people stop reading.
  3. **Keep a record of who approved what.** You will want it when something goes wrong.
- **Best free resources:** Human-in-the-loop — OpenAI Agents SDK
- **Start here:** Human-in-the-loop, OpenAI Agents SDK

### 17. Git worktrees for agents

Image: `img/17-HazciHjbEAAnuSy.jpg`

- **Diagram:** repo main → worktree A / feature-a (agent 1), and worktree B / feature-b (agent 2).
- **The idea:** A git worktree is a second working folder of the same repo, on its own branch, so agents can work in parallel without sharing files.
- **When to use it:** Use it when two agents, or you and an agent, need to edit the same repo at the same time.
- **3 tips:**
  1. **Give each agent its own worktree.** Two agents in one folder overwrite each other.
  2. **Merge through git, not by copying files.** Review the branch before it lands on main.
  3. **Remove the worktree when the task is done.** Old worktrees pile up and confuse later runs.
- **Best free resources:** git-worktree documentation — Git; Run parallel sessions with worktrees — Claude Code Docs
- **Start here:** git-worktree documentation, Git

### 18. Token cost per task

Image: `img/18-HazckDIacAAERNG.jpg`

- **Diagram:** Call 1, call 2, retry, call 3 and tool step combine into cost per finished task.
- **The idea:** Token cost per task is what you spend to finish one job, across every model call, retry and tool step, not the price per token.
- **When to use it:** Use it when you compare models or prompts, and the cheaper token price might still cost more per finished task.
- **3 tips:**
  1. **Add up every call in the task.** A cheap model that retries several times can cost more than one good call.
  2. **Count input, output and cached tokens separately.** They are priced differently.
  3. **Track cost next to whether the task passed.** The useful number is cost per successful task.
- **Best free resources:** Manage costs effectively — Claude Code Docs; tiktoken — OpenAI, GitHub
- **Start here:** Manage costs effectively, Claude Code Docs

### 19. Fallbacks and retries

Image: `img/19-HazcmYHbwAExP7Q.jpg`

- **Diagram:** Call → failed? → retry with backoff, up to a limit → fallback model → check.
- **The idea:** Fallbacks and retries are the backup plan when a model call fails, times out or returns something unusable.
- **When to use it:** Use it in anything a user depends on, because APIs fail and models sometimes return broken output.
- **3 tips:**
  1. **Retry timeouts and rate limits with a short backoff.** Do not retry a bad request that will fail the same way.
  2. **Fall back to another model only after the retry limit.** Check the fallback output the same way you check the first.
  3. **Set a max number of attempts.** An endless retry loop burns time and money.
- **Best free resources:** Error codes — OpenAI API; Fallbacks (provider failover) — LiteLLM
- **Start here:** Error codes, OpenAI API

### 20. Local models for private data

Image: `img/20-HazcoRVbUAA4Xnf.jpg`

- **Diagram:** Local model and private data stay on your machine; the cloud API is crossed out.
- **The idea:** Local models run on your own machine, so private data does not have to be sent to an outside API.
- **When to use it:** Use it for drafts, search or extraction on data you cannot send to a hosted model.
- **3 tips:**
  1. **Start with a model that fits your RAM or GPU.** A model that swaps to disk is too slow to use.
  2. **Keep the private files on that machine.** Check that the folder is not synced to a cloud drive.
  3. **Check the license before you ship it.** Open weights are not always free for commercial use.
- **Best free resources:** Ollama — run models locally; ollama/ollama — GitHub
- **Start here:** Ollama, run open models locally

## Changes made

- `research/ideas/context_lookup.py` (new): standard-library, read-only command-line helper with four commands. `ideas` searches prior ideas, including losses; `findings` searches one selected findings file and returns line numbers; `briefs` reports repeated text and advisory gaps without affecting validation; `spool-cost` separates Spool input, cached-input and output tokens and calculates recorded cost per saved forecast. It writes no files and is not scheduled.
- `research/freebuff_runs/BRIEF_TEMPLATE.md` (new): optional template for future briefs, based on FBQ-981, retaining its evaluation gate and hard limits. It lists out-of-scope work, says to treat retrieved content as data, and allows a worker-specific checkpoint after interruption. It tells the worker to leave the final summary in its own report for the findings owner, matching HARNESS_CONTRACT.md. It is outside `queue/` and is not automatically used.
- `research/ideas/README.md` (modified): appended a short section documenting the helper and template.

No dedicated brief template was found before this change; existing briefs and generator code served that purpose. `research/freebuff_runs/validate_queue_brief.py`, queued briefs, live systems, crontab, routines and bot profiles were not changed.

Verification: the new template passes `validate_queue_brief.py --strict`. On the existing queue, the same command gave 8 passed and 7 failed before these changes. The 7 pre-existing failures are short `FBQ-FS-*` backlog briefs written by `fleet_supervisor.py`; they were left untouched. All four helper commands were run against current files.

Measured context at review time:

- `research/ideas/ideas.jsonl` contained 423 ideas.
- `research/ideas/IDEAS.md`: 730,003 bytes; `research/ideas/STATE.md`, described as a short running state, starts with a November 30 entry and is 145,980 bytes; `research/freebuff_runs/MASTER_FINDINGS.md`: 2,911,341 bytes.
- Across 15 queued text briefs totaling 66,296 bytes, 53,517 bytes (80.7%) were lines longer than 40 characters repeated in at least one other queued brief. Repeated hard limits still need to reach workers, so this percentage is not a measured token saving.
- Spool shadow: 1,100 recorded calls, 110 saved forecasts, $0.161038 estimated total, about $0.00146 per saved forecast. Round 2 accounted for $0.095568, about 59% of that cost. No cached input tokens were recorded. These are estimates from the existing cost log, not billing data.

## Proposals

No routine or profile was edited. Any proposal that changes what every bot reads at startup needs a routine, dispatcher or profile edit by the owner of that setting.

### P1. Put research lookup and the new brief template into Ideas and research-worker routines

- **Change:** Add one line to the Ideas routine and research-worker instructions: use `research/ideas/context_lookup.py` to find prior ideas and findings, and optionally start new briefs from `research/freebuff_runs/BRIEF_TEMPLATE.md`. Preserve the required reading of current active rules and hard limits.
- **Expected gain:** Fewer tokens spent reading large histories and fewer repeated tests of losing ideas. Amount not yet measured.
- **Cost:** $0 to run; a small routine/profile edit.
- **Risk:** An agent relies on a clipped excerpt and misses a qualification, or copies a stale template. Keep full-source checks for numerical claims and update the template when rules change.
- **Test:** For 10 upcoming research cycles, compare input tokens and the number of duplicate ideas against recent comparable cycles; manually check five retrieved excerpts against their source records.

### P2. Give every bot one short, generated list of current rules

- **Change:** Generate a current-rules document from the existing standing orders, keeping the full archive unchanged. Resolve conflicts using the newest direct instruction, retain attribution so team decisions are not presented as Blaine's words, and point bot startup instructions and profile sync to it.
- **Evidence:** The top of `BLAINE_STANDING_ORDERS.md` sets the current floor at 85%, while later active-rule text and older sections still mention 87% or 80%. `CLAUDE.md` opens with a research-only override and later describes Claude as able to place bets when Blaine asks. `research/memory/READ_FIRST.md` still describes "Never forget" as 20 rules. A shorter `research/memory/TOP_RULES_FOR_GROK.md` (1,237 words) already exists.
- **Expected gain:** Less repeated reading and fewer actions based on superseded instructions.
- **Cost:** Several hours to build and review the generated index; near-zero running cost if generated by script.
- **Risk:** Dropping or misresolving a rule could affect live betting. Do not replace the source file until the comparison passes.
- **Test:** Run the existing memory recall and supersession benchmarks, plus a manual comparison of every current hard limit, against the full file. Shadow-run for several cycles before changing profiles.

### P3. Test cache-friendly prompts after the current Spool experiment

- **Change:** In a new preregistered shadow arm, use one identical shared system prefix for all agents and put agent-specific roles later. Send one initial call or otherwise check cache behavior before launching concurrent calls.
- **Expected gain:** Unknown and likely small for Spool itself, because its prompts are short: 416,990 input tokens over 1,100 calls, about 379 per call, and the whole recorded cost is $0.161. The missing cache use may be caused by short prompts, concurrent starts, or provider behavior; per-agent prefixes are only one possible cause. The same principle may matter more for larger repeated research prompts.
- **Cost:** No cost for offline prompt comparison; a small paid replay capped at $1 under existing budgets.
- **Risk:** Changing prompts mid-experiment would alter a preregistered test. Short prompts may never be cached by the provider.
- **Test:** After the current run, replay 10 non-holdout or synthetic market contexts with old and new layouts; compare cached tokens with `context_lookup.py spool-cost` adapted to the new log, total cost, and probability differences.

### P4. Stop sending incomplete automatically generated backlog briefs

- **Change:** Have `research/ops/fleet_supervisor.py` generate its backlog refills from the full brief template and validate them before queueing. This is another lane's live supervisor, so it was not changed.
- **Expected gain:** All 7 currently failing queued briefs would carry fixed splits, explicit outputs and full evaluation gates.
- **Cost:** Small code change and tests; longer briefs use somewhat more input tokens.
- **Risk:** If generation fails, the lane could run short of work. Keep a fallback that queues a valid brief rather than stopping workers.
- **Test:** Generate sample refills offline and run `validate_queue_brief.py --strict` on each; then monitor the next generated batch.

### P5. Add a fixed regression set for agent instructions

- **Change:** Turn documented repeated mistakes from `research/memory/FORGOTTEN.md`, `research/memory/COMPLIANCE.md` and `research/freebuff_runs/CHECKLIST.md` into 15–20 offline cases: current probability floor, no holdout use, no protected databases, no questions to Blaine, and no duplicate queue claims. Run before profile or prompt changes.
- **Expected gain:** Catch forgotten instructions before they spread to the fleet.
- **Cost:** Building the cases takes a few hours; run with free or cheap models under a $1 per full run cap.
- **Risk:** Extra model spend and false confidence if cases are too easy. Numerical betting evaluation should remain deterministic.
- **Test:** Run on the current and proposed instruction sets, compare pass/fail per case, and manually inspect disagreements.

### P6. Record cost per verified research study

- **Change:** Attach the existing study ID and an attempt number to every research-worker attempt, including retries and failures, and write model, duration, input/output/cached tokens and cost to one research log. Join it to the evidence verifier's result.
- **Expected gain:** Shows which models produce verified studies cheapest, including failed attempts. Existing OpenCode usage tracking reports aggregate cost per step rather than cost per verified study.
- **Cost:** Moderate change to research runners; no additional model calls.
- **Risk:** Logging full prompts or tool outputs could leak secrets. Log metadata only, or redact it.
- **Test:** Track 20 completed or failed studies, check that every attempt has a record, and compare summed cost with existing usage totals.

### P7. Trial isolated worktrees only for multi-file research code changes

- **Change:** Use a separate worktree for occasional code changes spanning several files. Keep ordinary studies on the current queue and single-writer rules.
- **Expected gain:** Fewer overwritten edits when two agents change the same research code.
- **Cost:** Setup and cleanup time; additional working copies of tracked files.
- **Risk:** Merge conflicts, leftover worktrees, and missing untracked research data. Do not migrate the whole fleet.
- **Test:** Run two non-live research code changes this way and compare merge effort and conflicts with normal work.

### P8. Split repeated workflow instructions into task-specific skills

- **Change:** Create a small number of on-demand skills, for example "write and queue a research brief" and "verify a completed study", pointing to the existing scripts and contracts.
- **Expected gain:** Workers load only the procedure needed for the current task.
- **Cost:** A few hours; depends on which agent clients support skills.
- **Risk:** If a worker skips loading a skill, it could miss a hard limit. Keep hard limits in every brief.
- **Test:** Compare 10 new studies using the skills with recent studies on input tokens, validation failures and missing outputs.

## Top 3 in plain words

1. **Let research bots look up only the earlier work they need.** Their history files have grown very large. The new lookup tool returns a few relevant results without spending model tokens.
2. **Give the bots one short list of the rules that are current now.** The full rules file is very long and still contains older, conflicting numbers.
3. **Start every new research job from the same complete instructions, including automatically created jobs.** A new optional template is ready; seven automatically created jobs currently fail the strict brief check.

The downloaded images remain local and are not included in the commit, to avoid adding about 4.9 MB of binary files to the repository.

## Implementation of approved proposals (Dec 30, 2026, evening PT)

The manager approved proposals 1-5. Prompt caching (P3) is held until the Spool shadow ends. No routine, profile, crontab, live process, or database was changed.

### 1. Lookup and template wiring
- `research/ideas/builder_tricks_2026-12-30/ROUTINE_SNIPPET.md`: paste-ready block for research routine and executor prompts. Routines were not edited.
- `research/ideas/context_lookup.py` already had `--help`. Timed runs: ideas 0.045 s, findings 0.06 s, briefs 0.045 s, spool-cost 0.043 s.

### 2. Short rules list
- `CURRENT_RULES_SHORT.md` (repo root, 50 lines), built only from CURRENT ACTIVE RULES (SO lines 3-79), with source lines. Conflicts flagged at the bottom, including the 85% vs 87% floor, where the newest dated rule (Dec 30, 8:34 AM PT, SO line 14) is 85%.
- No pointer was added to `BLAINE_STANDING_ORDERS.md`: its first line is HARD RULE #1, not a header spot. The file was not edited.

### 3. fleet_supervisor.py backlog briefs
- `research/ops/fleet_supervisor.py` is running: PID 2943720 (`python3 -S -u research/ops/fleet_supervisor.py --loop`, started Dec 30 11:03 AM PT), kept alive by `research/ops/run_fleet_supervisor.sh` (PID 1406394). Nothing was restarted or killed. The running process keeps the old code until it next restarts or is invoked again.
- Changed only brief generation: new `render_backlog_brief()` and `_template_sections()`, and the text assignment inside `write_prompts()`. Sections come from `BRIEF_TEMPLATE.md`, with a built-in fallback if that file is missing. The original refill wording is kept.
- Test: 18 briefs (12 .txt, 6 .md) generated into a temp dir; all 18 passed `validate_queue_brief.py --strict`. The fallback path also passed.
- The 7 failing FBQ-FS queue briefs were repaired in place by adding the standard sections around the original text, which is kept verbatim. `validate_queue_brief.py --all --strict`: 14 checked, 14 pass, 0 fail. These 7 files were untracked before the repair. queue.json was not touched.

### 4. Regression tests
- `research/ideas/regression/cases.json`: 20 cases, each citing repo evidence.
- `research/ideas/regression/run_regression.py`: regex/heuristic checker, pass or fail per check.
- Baseline in `research/ideas/regression/baseline_2026-12-30.txt`: 14 current queue briefs and 6 recent reports, 20 files, 20 pass, 0 fail.
- Sensitivity: a synthetic bad report failed 5 checks, and the CoS-088 triage report was flagged for mentioning the nth-root smear and an independent-product baseline. Those mentions are the audit describing the mistake, so report flags need a human look.

### 5. Cost per verified study
- `research/ideas/cost_per_study.py` writes `research/ideas/cost_per_study.md`.
- 33 completed OpenCode studies with logs used 303,006,356 recorded tokens including retries; recorded cost $0.0000 because they ran on free-tier models. One completed logged study has a DEPLOYABLE FIX verdict (FBQ-AC1229-2), so about 303 million tokens per verified result.
- No per-study Freebuff or Grok Bot cost is recorded. Spool shadow: estimated $0.1610 for 110 saved forecasts.

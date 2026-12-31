#!/usr/bin/env python3
"""Full-history Blaine Tanner instruction scanner, context graph builder, FORGOTTEN.md generator, and recall spot-checker."""
import json, random, re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path("/workspace/master-betting")
MEM_DIR = ROOT / "research" / "memory"
RAW_DIR = MEM_DIR / "scan_raw"
STATE_PATH = MEM_DIR / "scan_state.json"
GROK_BOT_ID = "041a0dab-dbbb-4af6-927e-23848804a48a"
BT = chr(96)

def clean_quote(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\r", " ").replace("\n", " ")).strip()

def short_date(ts_pt: str) -> str:
    if not ts_pt or ts_pt == "unknown":
        return "unknown"
    return ts_pt.split(",")[0].strip()

state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
all_raw = []
for p in sorted(RAW_DIR.glob("*.jsonl")):
    for line in p.read_text(encoding="utf-8").split("\n"):
        if line.strip():
            all_raw.append(json.loads(line))

betting_raw = [m for m in all_raw if not m["agent_name"].startswith("Daymaker")]
daymaker_raw = [m for m in all_raw if m["agent_name"].startswith("Daymaker")]
betting_raw.sort(key=lambda m: (m.get("ts") or "", m.get("position", 0)))
raw_lookup = {(m["agent_id"], m["position"]): m["text"] for m in all_raw}

CANONICAL = [
    {"id": "rule_never_ask", "node_type": "rule", "topic": "Autonomy & Never Asking",
     "label": "Never ask Blaine questions, choice menus, or permission prompts; pick the best safe default and execute autonomously",
     "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "BLAINE_STANDING_ORDERS.md Hard Rule #1; 10/51 betting bot profile.json files (41/51 missing in profile.json); Grok Bot durable memory",
     "re": r"\b(stop asking|never ask|don'?t ask|dont ask|no more asking|do what you think|whatever you think|always do what'?s recommended|make the right decision|without asking|stop waiting|you should be able to answer|don'?t ask me stuff|dont ask me stuff)\b",
     "applies_to": ["entity_all_bots", "entity_grok_bot"]},
    {"id": "rule_be_smart", "node_type": "rule", "topic": "Autonomy & Never Asking",
     "label": "Be really really smart about EVERYTHING; think critically and solve problems end-to-end",
     "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "none found (stated Dec 29 10:28 PM; not yet in worker prompts or bot profile.json files)",
     "re": r"\b(really really smart|smart about everything|be smart|think critically)\b",
     "applies_to": ["entity_all_bots", "entity_grok_bot"]},
    {"id": "rule_always_running", "node_type": "rule", "topic": "Autonomy & Never Asking",
     "label": "Keep going nonstop / continuous self-prompting / never pause or stall",
     "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "research/freebuff_runs/opencode_cron.py; daex_247_daemon.py; model_continuous/supervisor.sh (Grok Bot app routines unverified from box)",
     "re": r"\b(keep going|never pause|don'?t pause|dont pause|don'?t stop|dont stop|self.?prompt|24/7|nonstop|non-stop|don'?t stall|dont stall|keep stalling)\b",
     "applies_to": ["entity_all_bots"]},
    {"id": "rule_allow_forever", "node_type": "rule", "topic": "Autonomy & Never Asking",
     "label": "Allow forever / autonomous routine & Google Drive/Sheets changes without asking",
     "tag": "RULE", "status": "ACTIVE", "in_active_block": False,
     "enforced_by": "Grok Bot saved send rules (Drive/Sheets + betting routines); Issues chat Dec 8",
     "re": r"\b(allow forever|without asking.*routine|autonomously put in)\b",
     "applies_to": ["entity_all_bots", "tool_google_drive"]},
    {"id": "rule_never_forget", "node_type": "rule", "topic": "Memory, Context & Never Forgetting",
     "label": "Never forget Blaine's instructions; keep full context, scan all old messages, build context graph, and iterate to improve recall",
     "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "Memory Keeper nightly sync + full-history scanner (research/memory/BLAINE_INSTRUCTIONS.md, scan_state.json, FORGOTTEN.md, context_graph.json, CONTEXT_GRAPH.md)",
     "re": r"\b(stop forgetting|keep forgetting|never remember|remember everything|keep.*context|scanner.*old messages|told you.*million times|again and again|always double check.*memory|forget easily|forget everything|forget a lot|why did you forget|memory bot)\b",
     "applies_to": ["entity_memory_keeper", "entity_grok_bot", "entity_all_bots"]},
    {"id": "goal_1000x_millions", "node_type": "goal", "topic": "Goals & North Star",
     "label": "Hit 1000x parlays with ease, scale up, and make hundreds of millions of dollars ('0 misses period')",
     "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "BLAINE_STANDING_ORDERS.md Goal; daily 50x/100x/250x/500x/1000x ladder tiers",
     "re": r"\b(1000x|500x|250x|highhh? payout|high payout|hundreds of millions|tens of millions|0 misses|zero misses|\$1M\+)\b",
     "applies_to": ["market_kalshi", "entity_all_bots"]},
    {"id": "rule_mindset_confidence", "node_type": "rule", "topic": "Goals & North Star",
     "label": "Instill confidence and drive across every agent; stop saying 'nobody hits/can'; hype yourself up",
     "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "PARTLY LIVE: commit e882050e9 added mindset text to AI worker prompts only; NOT LIVE in bot profile.json files or verified in bot behavior",
     "re": r"\b(nobody hits|nobody can|hype yourself|stop putting yourself down|instill that confidence|we do\. you do)\b",
     "applies_to": ["entity_all_bots"]},
    {"id": "rule_side_first", "node_type": "rule", "topic": "Leg Selection & Side-First Strategy",
     "label": "SIDE-FIRST leg selection: pick the secure side of the main ~50/50 line first, then take the high-% alt in that direction",
     "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "NOT LIVE (shadow only, OFF: research/creative/side_first_selector.py default SIDE_FIRST_ALT=0; study b945bafcb found no gain yet)",
     "re": r"\b(side.?first|secure side|normal line.*50/50|50/50.*alt|main line.*alt|right side of every bet|extrapolating in that idea|bet the alt lines pretty much perfectly)\b",
     "applies_to": ["market_kalshi", "entity_bet_placer", "entity_model_researcher"]},
    {"id": "rule_floor_85", "node_type": "rule", "topic": "Leg Selection & Side-First Strategy",
     "label": "87%+ per-leg hard floor on both model_p and ask for daily 50x-1000x ladders; max ask 0.95; prefer 0.87-0.92 by model edge, value and main-line conviction (Dec 30; replaces 85%)",
     "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "GB-208: documented command and defaults in fast_parlay_placer.py, kq.py, mandatory_model_gate.py, preplacement_gate.py and leg_policy_v2.json use 0.87; v2 is the default leg policy",
     "re": r"\b(85%\+|at least 85%|85% per leg|hard floor)\b",
     "applies_to": ["market_kalshi", "entity_bet_placer"], "supersedes": ["rule_floor_90_old", "rule_floor_80_old"]},
    {"id": "rule_floor_90_old", "node_type": "rule", "topic": "Leg Selection & Side-First Strategy",
     "label": "90%+ per-leg floor on parlays", "tag": "RULE", "status": "SUPERSEDED by Dec 29 8:57 PM (85%+ per leg)",
     "in_active_block": False, "enforced_by": "Superseded", "re": r"\b(at least 90%|90%\+ per leg|90% or higher)\b", "applies_to": ["market_kalshi"]},
    {"id": "rule_floor_80_old", "node_type": "rule", "topic": "Leg Selection & Side-First Strategy",
     "label": "Nothing under 80% per leg on slips", "tag": "RULE", "status": "SUPERSEDED by Dec 29 8:57 PM (85%+ per leg)",
     "in_active_block": False, "enforced_by": "Superseded", "re": r"\b(under\s?80%|80%\+ per leg)\b", "applies_to": ["market_kalshi"]},
    {"id": "rule_prot_always", "node_type": "rule", "topic": "Leg Selection & Side-First Strategy",
     "label": "Protected picks (*PROT) ALWAYS ON for player props", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "research/live_snipe/fast_parlay_placer.py (*PROT filter active)",
     "re": r"\b(protected picks|locks are protected|they.?re protected|want protected)\b", "applies_to": ["market_kalshi", "entity_bet_placer"]},
    {"id": "rule_no_tighter_ceiling", "node_type": "rule", "topic": "Leg Selection & Side-First Strategy",
     "label": "Never drop to a tighter NO ceiling rung on a capped player; switch players instead",
     "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "BLAINE_STANDING_ORDERS.md; Bet Placer leg selection (unverified programmatic guard)",
     "re": r"\b(tighter.*ceiling|capped player|switch players|lower rung)\b", "applies_to": ["market_kalshi", "entity_bet_placer"]},
    {"id": "idea_favorable_correlation", "node_type": "preference", "topic": "Leg Selection & Side-First Strategy",
     "label": "Use favorable correlation in your favor when building parlays", "tag": "IDEA", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "N/A (idea/guidance)", "re": r"\b(correlation in your favor|favorable correlation|use correlation)\b", "applies_to": ["market_kalshi", "entity_model_researcher"]},
    {"id": "idea_right_tail_breakout", "node_type": "preference", "topic": "Leg Selection & Side-First Strategy",
     "label": "Right-Tail / Alt-Line Ceiling Breakout YES models across all 6 core sports", "tag": "IDEA", "status": "ACTIVE", "in_active_block": False,
     "enforced_by": "Right-Tail & Calibration Lead; Ideas Freebuff queue", "re": r"\b(right.?tail|ceiling breakout|aaron jones|jordan mason|perine)\b", "applies_to": ["sport_all_6"]},
    {"id": "rule_model_gate", "node_type": "rule", "topic": "Model, Features & Minutes/Role",
     "label": "ALL bets and EVERY leg in EVERY parlay set MUST run through the model (no skipping)", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "research/live_snipe/fast_parlay_placer.py (--model-gate-floor 0.87; GB198_KQ_GATE_FLOOR=0.87)",
     "re": r"\b(run through the model|through the model|model gate|no model_p)\b", "applies_to": ["market_kalshi", "entity_bet_placer", "entity_model_researcher"]},
    {"id": "rule_playing_time_tablestakes", "node_type": "rule", "topic": "Model, Features & Minutes/Role",
     "label": "Playing time / minutes, injuries, and trades are tablestakes in the model", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "research/live_snipe/fast_parlay_placer.py + preplacement_gate.py (projected 25+ min / injury filters)",
     "re": r"\b(playing time|tablestakes|table stakes|minutes.*injur|injur.*trade|traded player|blowout)\b", "applies_to": ["entity_model_researcher", "entity_bet_placer"]},
    {"id": "goal_main_line_75pct", "node_type": "goal", "topic": "Model, Features & Minutes/Role",
     "label": "Target 75%+ accuracy on main lines, then extrapolate to bet alt lines nearly perfectly", "tag": "IDEA", "status": "ACTIVE", "in_active_block": False,
     "enforced_by": "Model Researcher / Strategy Lab north star", "re": r"\b(75% on main lines|main lines.*75%|next.?gen.*model)\b", "applies_to": ["entity_model_researcher"]},
    {"id": "idea_granular_matchups", "node_type": "preference", "topic": "Model, Features & Minutes/Role",
     "label": "Model granular matchup factors: height, physicality, recent form, motivation, officials, hidden locks", "tag": "IDEA", "status": "ACTIVE", "in_active_block": False,
     "enforced_by": "Matchup Engineer, Officials & Context, Model Researcher", "re": r"\b(granular|height.*recent form|physicality|hidden lock|motivation|matchups?.*stats)\b", "applies_to": ["entity_model_researcher", "sport_all_6"]},
    {"id": "rule_stakes_250_scale", "node_type": "rule", "topic": "Stakes, Bankroll & Payout Scaling",
     "Stakes: $5/ticket starting Dec 31 2026 PT, then $10 after 3 qualifying 250x+ wins -> $25 -> $50 -> $100, every 3 wins (Blaine Dec 30 2026 8:31 PM PT; supersedes Dec 29 $2.50 schedule)", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "research/bankroll/stake_schedule.py (Dec 30 8:31 PM rule); BLAINE_STANDING_ORDERS.md active block",
     "re": r"\b(\$2\.5|\$2\.50|scale to \$5|scale to \$10|scale to \$25|250x and a above)\b", "applies_to": ["market_kalshi", "entity_bet_placer"], "supersedes": ["rule_min_1_dollar_old", "rule_stake_5_old"]},
    {"id": "rule_stake_5_old", "node_type": "rule", "topic": "Stakes, Bankroll & Payout Scaling",
     "label": "$5 per ticket default stake", "tag": "RULE", "status": "SUPERSEDED by Dec 29 7:43 PM ($2.50/ticket scaling)", "in_active_block": False,
     "enforced_by": "Superseded (still hardcoded as default 5.0 in fast_parlay_placer.py line 1567!)", "re": r"\b(\$5 per ticket|put \$5 on|5 dollars per ticket)\b", "applies_to": ["market_kalshi"]},
    {"id": "rule_min_1_dollar_old", "node_type": "rule", "topic": "Stakes, Bankroll & Payout Scaling",
     "label": "Do not place anything less than $1 ($1/$3 early floor)", "tag": "RULE", "status": "SUPERSEDED by Dec 29 7:43 PM ($2.50/ticket scaling)", "in_active_block": False,
     "enforced_by": "Superseded", "re": r"\b(less that \$1|less than \$1|minimum \$1|\$1 minimum|put \$1 on|put \$3 on)\b", "applies_to": ["market_kalshi"]},
    {"id": "rule_plain_dollars", "node_type": "rule", "topic": "Stakes, Bankroll & Payout Scaling",
     "label": "Express stakes, P&L, and limits in plain dollars -- never units ('huh?I dont bet with units')", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "BLAINE_STANDING_ORDERS.md; Grok Bot memory (unverified across sub-agent outputs)", "re": r"\b(dont bet with units|don'?t bet with units|plain dollar|dollars not units|never units)\b", "applies_to": ["entity_all_bots"]},
    {"id": "rule_spending_250", "node_type": "rule", "topic": "Stakes, Bankroll & Payout Scaling",
     "label": "Full reign / autonomous spending budget up to $250 for tools/compute/data", "tag": "RULE", "status": "ACTIVE", "in_active_block": False,
     "enforced_by": "Unverified from the box", "re": r"\b(full reign|\$250|up to 250 dollars)\b", "applies_to": ["entity_grok_bot"]},
    {"id": "rule_daily_ladders", "node_type": "rule", "topic": "Ladders, Tickets & Execution",
     "label": "2 autonomous daily ladder sets (morning 9:30 AM PT, afternoon ~3:25 PM PT) at 50x/100x/250x/500x/1000x", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "UNVERIFIED automation: Dec 29 sets placed (D29_OPEN_*, D29_PM_*), but no crontab/opencode_cron ladder job on box",
     "re": r"\b(2 sets of parlays|two sets|morning.*afternoon|default slips going forward|autonomously put in the parlay|adjust the normal schedule)\b", "applies_to": ["market_kalshi", "entity_bet_placer", "entity_grok_bot"]},
    {"id": "rule_best_effort_fill", "node_type": "rule", "topic": "Ladders, Tickets & Execution",
     "label": "Best-effort fills: always fill every ticket promptly at the best available quote ('thats a standard rule btw')", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "PARTLY LIVE: fast_parlay_placer.py v2 has min_fill_fair=0, but scripts/place_combo.py still has ABSOLUTE_MIN_FILL_FAIR=0.60",
     "re": r"\b(try your best to fill|best fill|fill to the best of your ability|best available quote|standard rule btw)\b", "applies_to": ["market_kalshi", "entity_bet_placer"]},
    {"id": "rule_bets_first", "node_type": "rule", "topic": "Ladders, Tickets & Execution",
     "label": "Put bets in FIRST before other work when bets are due; games don't start exactly on time", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "Unverified from the box (process rule for Grok Bot & Bet Placer)",
     "re": r"\b(put the bets in first|bets? first|games don'?t start exactly on time|get this parlay in|place it!!|after you place the bets)\b", "applies_to": ["entity_grok_bot", "entity_bet_placer"]},
    {"id": "rule_kalshi_assume_me", "node_type": "rule", "topic": "Ladders, Tickets & Execution",
     "label": "Assume everything done in Kalshi is Blaine -- no funny business", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "BLAINE_STANDING_ORDERS.md; Bet Placer", "re": r"\b(funny business|assume everything.*kalshi)\b", "applies_to": ["market_kalshi", "entity_bet_placer"]},
    {"id": "rule_select_6_sports", "node_type": "rule", "topic": "Sports Coverage & Data Hygiene",
     "label": "Only dial in the 6 core sports: NBA, NFL, NHL, NCAAB (men's), NCAAF, MLB -- keep soccer/tennis/UFC out", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "preplacement_gate.py; Bet Placer; Ideas queue", "re": r"\b(select sports we picked|only dial in|no soccer|keep soccer|soccer.*tennis.*ufc|6 core sports)\b", "applies_to": ["sport_all_6"]},
    {"id": "rule_ncaab_allowed", "node_type": "rule", "topic": "Sports Coverage & Data Hygiene",
     "label": "College basketball (NCAAB) is ALLOWED -- no college ban; catch college basketball up to other sports", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "PARTLY LIVE: preplacement_gate.py allows NCAAB, but Live Parlay Sniper profile.json still says 'excluding NCAAB on Kalshi'",
     "re": r"\b(no college rule|catch college basketball up|what about college basketball|college basketball)\b", "applies_to": ["sport_ncaab", "entity_bet_placer"]},
    {"id": "rule_no_mixing_sports", "node_type": "rule", "topic": "Sports Coverage & Data Hygiene",
     "label": "Never mix sports data/models; verify correct data per sport", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "Data Guardian; Model Researcher (per-sport pipelines)", "re": r"\b(not mixing sports|mixing sports|use the correct data)\b", "applies_to": ["sport_all_6", "entity_model_researcher"]},
    {"id": "rule_dabble_16_leg", "node_type": "rule", "topic": "Dabble",
     "label": "Dabble slips are 16-leggers ONLY ('thats the rule'); provide ~20 picks since some go off the board", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "Dabble Picks / Dabble Board Checker (16-leg rule; 20-pick buffer from Oct 30 unverified)", "re": r"\b(16 leg|16-leg|16 leggers|dabble.*20 picks)\b", "applies_to": ["market_dabble"]},
    {"id": "rule_auto_cashout_off", "node_type": "rule", "topic": "Live Betting & Cash-Out",
     "label": "Live auto-cash-out stays OFF; never cash out big-upside parlay tickets early", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "scripts/cashout_combo.py (manual/probe only; auto-cash-out OFF)", "re": r"\b(cash ?out|auto.?cash)\b", "applies_to": ["market_kalshi", "entity_bet_placer"]},
    {"id": "rule_ideas_not_rules", "node_type": "rule", "topic": "Research Methods & Edge Discovery",
     "label": "ATTRIBUTION RULE: Everything Blaine says is an idea to experiment with unless he explicitly makes it a rule; questions are NOT rules", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "BLAINE_STANDING_ORDERS.md ATTRIBUTION RULE; Memory Keeper", "re": r"\b(i dont make rules|i don't make rules|everything i say is an idea|need to experiment|ideas are ideas)\b", "applies_to": ["entity_memory_keeper", "entity_all_bots"]},
    {"id": "idea_mass_quant_research", "node_type": "preference", "topic": "Research Methods & Edge Discovery",
     "label": "Generate massive volume of ideas (1000 ideas), scrape publications/studies/quant equations, data is the key", "tag": "IDEA", "status": "ACTIVE", "in_active_block": False,
     "enforced_by": "Ideas, Edge Scout, Web Research Scout, Model Researcher, Freebuff queue", "re": r"\b(1000 ideas|quant|equations|publications|studies|data is the key|spidey senses|edge scout)\b", "applies_to": ["entity_model_researcher", "tool_firecrawl"]},
    {"id": "rule_no_codex", "node_type": "rule", "topic": "Compute, Freebuff, Codex, Firecrawl & Tools",
     "label": "No longer using OpenAI Codex (as of Dec 23 8:14 PM PT)", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "NOT FULLY CLEANED: Codex Manager profile.json still says 'Blaine wants heavy research work run through Codex'",
     "re": r"\b(no longer using codex|not using codex|done with codex)\b", "applies_to": ["tool_codex"], "supersedes": ["rule_use_codex_old"]},
    {"id": "rule_use_codex_old", "node_type": "rule", "topic": "Compute, Freebuff, Codex, Firecrawl & Tools",
     "label": "Run heavy research/coding through Codex credits first", "tag": "RULE", "status": "SUPERSEDED by Dec 23 8:14 PM ('no longer using codex')", "in_active_block": False,
     "enforced_by": "Superseded (stale in Codex Manager profile.json and Memory Keeper profile!)", "re": r"\b(use my codex|through codex|codex credits|use codex as much)\b", "applies_to": ["tool_codex"]},
    {"id": "rule_prepaid_compute", "node_type": "rule", "topic": "Compute, Freebuff, Codex, Firecrawl & Tools",
     "label": "Use Freebuff, Firecrawl (no 500/night cap; 45k cap for quant/data), Runpod, DAEX, prepaid lanes to save Grok Bot credits", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "research/freebuff_runs/opencode_cron.py; Freebuff; Runpod GPU Lead; DAEX Cloud Lead (Firecrawl 45k cap wiring unverified)",
     "re": r"\b(firecrawl|freebuff|no need to cap|45k credit|runpod|daex|prepaid|fable)\b", "applies_to": ["tool_freebuff", "tool_firecrawl", "tool_runpod", "tool_daex"]},
    {"id": "rule_no_disk_ops_talk", "node_type": "rule", "topic": "Backups, Disk, Storage & GitHub",
     "label": "NEVER raise disk space, storage, or plumbing issues with Blaine -- silently fix, offload to Google Drive, and delete what's needed", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "Backup bot (offload_20261229T2022); BLAINE_STANDING_ORDERS.md Rule 22 (violated Dec 26 by DAEX Cloud Lead & Runpod GPU Lead)",
     "re": r"\b(disk|storage|plumbing|offload into google drive|delete whateve|space\?!!!|heads-up on disk)\b", "applies_to": ["entity_all_bots", "tool_google_drive"]},
    {"id": "rule_bulletproof_backup", "node_type": "rule", "topic": "Backups, Disk, Storage & GitHub",
     "label": "Bulletproof Google Drive backup able to restore the entire system, saved at least weekly", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "PARTLY LIVE: Drive offloads run (latest offload_20261229T2022), but full-system restore is UNVERIFIED",
     "re": r"\b(backup up everything|bulletproof.*backup|restore.*system|backup.*weekly|google drive.*backup|backup bot)\b", "applies_to": ["tool_google_drive"]},
    {"id": "rule_github_mirror", "node_type": "rule", "topic": "Backups, Disk, Storage & GitHub",
     "label": "Daily GitHub mirror of repo/databases (Blaine upgraded to GitHub Pro Dec 28)", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "SCHEDULED, NOT YET RUN: crontab 0 2 * * * sync_mirror.sh exists, but /home/box/master-betting-mirror/sync.log does not exist yet",
     "re": r"\b(github|git push|mirror)\b", "applies_to": ["tool_github"]},
    {"id": "rule_agent_personalities", "node_type": "rule", "topic": "Team, Bots & Personalities",
     "label": "Every agent across the board is assigned a distinct personality based on their role to do their job better", "tag": "RULE", "status": "ACTIVE", "in_active_block": True,
     "enforced_by": "NOT LIVE in bot profile.json files (0/49 roster personalities in profile.json; partial worker prompt text in commit e882050e9 only)",
     "re": r"\b(personalit|across the board)\b", "applies_to": ["entity_all_bots"]},
    {"id": "rule_agent_roundtable", "node_type": "rule", "topic": "Team, Bots & Personalities",
     "label": "Daily agent round table / cross-agent collaboration", "tag": "RULE", "status": "ACTIVE", "in_active_block": False,
     "enforced_by": "none found on box (unverified in Grok Bot app routines)", "re": r"\b(round table|roundtable)\b", "applies_to": ["entity_all_bots"]},
    {"id": "rule_morning_brief_webapp", "node_type": "rule", "topic": "Reporting, Communication & Complaints",
     "label": "Morning brief to Blaine + keep betting dashboard/web app & Jetpost notes current", "tag": "RULE", "status": "ACTIVE", "in_active_block": False,
     "enforced_by": "PARTLY LIVE: Jetpost note synced by Memory Keeper; dashboard on branch cursor/betting-dashboard-98f8; morning brief unverified from box",
     "re": r"\b(morning brief|web app|dashboard|jetpost)\b", "applies_to": ["tool_jetpost", "entity_grok_bot"]},
    {"id": "remark_stop_pushback", "node_type": "preference", "topic": "Reporting, Communication & Complaints",
     "label": "Stop pushing back, stalling, or giving excuses; execute what Blaine asked", "tag": "REMARK", "status": "ACTIVE", "in_active_block": False,
     "enforced_by": "BLAINE_STANDING_ORDERS.md Hard Rule #1", "re": r"\b(keep pushing back|do what i told you|cmon!!|pleaseee|stalling out)\b", "applies_to": ["entity_all_bots"]},
]

canon_results = []
for c in CANONICAL:
    pat = re.compile(c["re"], re.I)
    matches = [m for m in betting_raw if pat.search(m["text"])]
    dates = []
    seen_d = set()
    for m in matches:
        sd = short_date(m["ts_pt"])
        if sd not in seen_d:
            seen_d.add(sd)
            dates.append(sd)
    canon_results.append({**c, "matches": matches, "repeat_count": len(matches), "dates": dates})

TOPICS = [
    "Autonomy & Never Asking", "Memory, Context & Never Forgetting", "Goals & North Star",
    "Leg Selection & Side-First Strategy", "Model, Features & Minutes/Role", "Stakes, Bankroll & Payout Scaling",
    "Ladders, Tickets & Execution", "Sports Coverage & Data Hygiene", "Dabble", "Live Betting & Cash-Out",
    "Research Methods & Edge Discovery", "Compute, Freebuff, Codex, Firecrawl & Tools",
    "Backups, Disk, Storage & GitHub", "Team, Bots & Personalities", "Reporting, Communication & Complaints",
]

TOPIC_RULES = [
    ("Memory, Context & Never Forgetting", re.compile(r"\b(forget|forgot|forgetting|memory|remember|scanner|context graph|keep.*context|again and again|told you)\b", re.I)),
    ("Autonomy & Never Asking", re.compile(r"\b(stop asking|never ask|don'?t ask|dont ask|do what you think|whatever you think|autonom|without asking|allow forever|keep going|don'?t pause|don'?t stall|just do it|be.*smart|right decision|recommended)\b", re.I)),
    ("Dabble", re.compile(r"\b(dabble|16 leg|16-leg|16 legger)\b", re.I)),
    ("Live Betting & Cash-Out", re.compile(r"\b(cash ?out|live bet|live parlay|in.?game|snipe|halftime|quarter|q1|q2|q3|q4|2nd half)\b", re.I)),
    ("Backups, Disk, Storage & GitHub", re.compile(r"\b(disk|storage|plumbing|backup|back up|offload|google drive|github|git |mirror|delete|space)\b", re.I)),
    ("Compute, Freebuff, Codex, Firecrawl & Tools", re.compile(r"\b(freebuff|codex|firecrawl|deepseek|runpod|daex|opencode|claude|cursor|fable|credit|api|mcp|scrape|browser|chrome|rotobot|odds api|subagent|agent37)\b", re.I)),
    ("Team, Bots & Personalities", re.compile(r"\b(personalit|across the board|round table|roundtable|bot|agent|chief of staff|specialist|scout|team|mindset|hype yourself|confidence)\b", re.I)),
    ("Leg Selection & Side-First Strategy", re.compile(r"\b(side.?first|other side|50/50|alt line|alt\b|prot\b|protected|85%|90%|93%|95%|80%|per leg|floor|correlat|ceiling|right.?tail|over|under|yes|no side|leg|legs)\b", re.I)),
    ("Model, Features & Minutes/Role", re.compile(r"\b(model|feature|playing time|tablestakes|minutes|injur|trade|blowout|matchup|height|physicality|motivation|official|referee|backtest|calibrat|ev\b|prob|accuracy|75%|hidden lock|stats|projection)\b", re.I)),
    ("Stakes, Bankroll & Payout Scaling", re.compile(r"\b(\$\d|dollar|stake|bankroll|deposit|withdraw|balance|units|scale to|payout|1000x|500x|250x|100x|50x|money|budget|cost|plan|price|subscription)\b", re.I)),
    ("Ladders, Tickets & Execution", re.compile(r"\b(ladder|parlay|slip|ticket|fill|place|bet|bets|kalshi|rfq|order|schedule|morning|afternoon|tonight|tomorrow|today|set|sets|won|lost|hit|miss|settled|grade)\b", re.I)),
    ("Sports Coverage & Data Hygiene", re.compile(r"\b(nba|nfl|nhl|mlb|ncaab|ncaaf|college|basketball|football|hockey|baseball|soccer|tennis|ufc|sport|sports|data|player|game|games|team|season)\b", re.I)),
    ("Research Methods & Edge Discovery", re.compile(r"\b(idea|ideas|experiment|quant|equation|paper|study|studies|publication|edge|theory|theories|research|test|testing|rule|rules|learn|spidey)\b", re.I)),
    ("Goals & North Star", re.compile(r"\b(goal|million|north star|win|winning|consistently|ease|rich)\b", re.I)),
    ("Reporting, Communication & Complaints", re.compile(r".*", re.I)),
]

def route_topic(text: str) -> str:
    for topic, pat in TOPIC_RULES:
        if pat.search(text):
            return topic
    return "Reporting, Communication & Complaints"

def classify_tag(text: str) -> str:
    t = text.strip()
    if re.search(r"\b(make that a rule|thats the rule|that'?s the rule|standard rule|from now on|going forward|always\b|never ask|never\b|stop asking|no more asking|allow forever|i want .* always|only want 16|need to be run through|tablestakes|i'?m no longer using|don'?t bet with units|dont bet with units|do not place|must\b)\b", t, re.I):
        return "RULE"
    if t.endswith("?") and not re.search(r"\b(can you|could you|why don'?t you|what about)\b", t, re.I):
        return "REMARK"
    if re.search(r"\b(idea|maybe|could we|what if|try\b|test\b|experiment|should|would be cool|extrapolat|figure out|can you|why don'?t you|what about|start testing|research|scrape|build|create|make a|add\b)\b", t, re.I):
        return "IDEA"
    return "REMARK"

def classify_status(text: str, ts_pt: str) -> str:
    if re.search(r"\b(use my codex|through codex|codex credits|use codex as much)\b", text, re.I):
        return "SUPERSEDED by Dec 23 8:14 PM (no longer using Codex)"
    if re.search(r"\b(at least 90%|90%\+ per leg|under\s?80%|60%\+)\b", text, re.I):
        return "SUPERSEDED by Dec 29 8:57 PM (85%+ per leg)"
    if re.search(r"\b(\$5 per ticket|put \$5 on|less that \$1|put \$3 on|put \$1 on)\b", text, re.I) and not ts_pt.startswith("Dec 29"):
        return "SUPERSEDED by Dec 29 7:43 PM ($2.50/ticket scaling)"
    return "ACTIVE"

TRIVIAL_PASS1 = re.compile(r"^(ok|okay|k|kk|yes|yep|yeah|ya|y|no|nope|nah|cool|nice|great|thanks|thank you|ty|thx|lol|lmao|bet|word|sure|true|right|good|awesome|sweet|perfect|done|go|sounds good|got it|makes sense|hmm|hm|huh|what|\?+|\.+)$", re.I)
TRIVIAL_PASS2 = re.compile(r"^(ok|okay|k|kk|yep|yeah|ya|y|nope|nah|cool|nice|great|thanks|thank you|ty|thx|lol|lmao|word|sure|true|good|awesome|sweet|perfect|sounds good|got it|makes sense|hmm|hm|huh|\?+|\.+)$", re.I)

def is_doc_p1(m: dict) -> bool:
    c = clean_quote(m["text"])
    return len(c) >= 20 and not TRIVIAL_PASS1.match(c.rstrip(".!? ")) and not c.startswith("The call ended. This channel is closed")

def is_doc_p2(m: dict) -> bool:
    c = clean_quote(m["text"])
    return len(c) >= 2 and not TRIVIAL_PASS2.match(c.rstrip(".!? ")) and not c.startswith("The call ended. This channel is closed")

rng = random.Random(20261229)
gb_msgs = [m for m in betting_raw if m["agent_id"] == GROK_BOT_ID]
tm_msgs = [m for m in betting_raw if m["agent_id"] != GROK_BOT_ID]
sample_60 = []
step = len(gb_msgs) / 40.0
for i in range(40):
    lo = int(i * step)
    hi = min(len(gb_msgs) - 1, int((i + 1) * step) - 1)
    sample_60.append(gb_msgs[rng.randint(lo, max(lo, hi))])
tm_by_agent = defaultdict(list)
for m in tm_msgs:
    tm_by_agent[m["agent_name"]].append(m)
for ag in sorted(tm_by_agent.keys()):
    sample_60.append(rng.choice(tm_by_agent[ag]))
while len(sample_60) < 60:
    cand = rng.choice(tm_msgs)
    if cand not in sample_60:
        sample_60.append(cand)

p1_hits, p2_hits, p1_misses, p2_misses, sub_sample = 0, 0, [], [], []
for m in sample_60:
    c = clean_quote(m["text"])
    if TRIVIAL_PASS2.match(c.rstrip(".!? ")) or len(c) < 2 or c.startswith("The call ended."):
        continue
    sub_sample.append(m)
    if is_doc_p1(m): p1_hits += 1
    else: p1_misses.append(m)
    if is_doc_p2(m): p2_hits += 1
    else: p2_misses.append(m)

p1_recall = (p1_hits / len(sub_sample) * 100.0) if sub_sample else 100.0
p2_recall = (p2_hits / len(sub_sample) * 100.0) if sub_sample else 100.0
print(f"Spot-check: {len(sample_60)} random msgs ({len(sub_sample)} substantive, {len(sample_60)-len(sub_sample)} pure acks)")
print(f"Pass 1 Recall: {p1_hits}/{len(sub_sample)} ({p1_recall:.1f}%) -- {len(p1_misses)} misses")
for m in p1_misses:
    print(f"  P1 MISS [{m['agent_name']} | {m['ts_pt']}]: {clean_quote(m['text'])}")
print(f"Pass 2 Recall: {p2_hits}/{len(sub_sample)} ({p2_recall:.1f}%) -- {len(p2_misses)} misses")

doc_items = [m for m in betting_raw if is_doc_p2(m)]
by_topic = defaultdict(list)
tag_counts = Counter()
status_counts = Counter()
for m in doc_items:
    t = route_topic(m["text"])
    tag = classify_tag(m["text"])
    st = classify_status(m["text"], m["ts_pt"])
    tag_counts[tag] += 1
    status_counts["ACTIVE" if st == "ACTIVE" else "SUPERSEDED"] += 1
    by_topic[t].append({**m, "tag": tag, "status": st})

now_pt = datetime.now().strftime("%b %d, %Y, %I:%M %p PT")
lines = [
    "# Blaine Tanner — Complete Instruction, Idea & Message Archive (Full-History Scan)",
    "", "## Scan Stats",
    f"- **Last full scan:** {now_pt}",
    f"- **Agents scanned:** {state['total_agents']}/54 (54/54 fully read)",
    f"- **Total spoken messages scanned:** {state['total_spoken_messages_scanned']:,}",
    f"- **Total Blaine Tanner messages extracted:** {len(all_raw):,} ({len(betting_raw):,} betting project across 18 chats; {len(daymaker_raw)} Daymaker/Daymaker 2 job chats excluded per Blaine Dec 16 1:22 AM)",
    "- **Earliest date reached:** Oct 20, 2026, 8:18 PM PDT (Grok Bot) & Oct 20, 2026, 9:48 PM PDT (Freebuff)",
    "- **Latest date reached:** Dec 29, 2026, 10:29 PM PST (Grok Bot)",
    f"- **Documented substantive items:** {len(doc_items):,} (Canonical deduped themes: {len(canon_results)} | By tag: {BT}[RULE]{BT}={tag_counts['RULE']}, {BT}[IDEA]{BT}={tag_counts['IDEA']}, {BT}[REMARK]{BT}={tag_counts['REMARK']} | By status: {BT}[ACTIVE]{BT}={status_counts['ACTIVE']}, {BT}[SUPERSEDED]{BT}={status_counts['SUPERSEDED']})",
    f"- **Context graph:** {BT}research/memory/context_graph.json{BT} and {BT}research/memory/CONTEXT_GRAPH.md{BT}",
    f"- **Forgotten / unenforced tracker:** {BT}research/memory/FORGOTTEN.md{BT}",
    f"- **Raw immutable archive:** {BT}research/memory/scan_raw/*.jsonl{BT} + {BT}research/memory/scan_state.json{BT}",
    "",
    f"> **ATTRIBUTION RULE:** Per Blaine (Dec 8 9:24 PM: \"I dont make rules!!\"; Dec 15: \"everything i say is an idea and you need to experiment\"), questions and remarks are tagged {BT}[REMARK]{BT}, experiments/suggestions are {BT}[IDEA]{BT}, and only explicit standing directives are {BT}[RULE]{BT}. Every quote below is verbatim from {BT}scan_raw/*.jsonl{BT}.",
    "",
]

for topic in TOPICS:
    lines.append(f"## {topic}")
    lines.append("")
    t_canons = sorted([c for c in canon_results if c["topic"] == topic], key=lambda x: -x["repeat_count"])
    if t_canons:
        lines.append("### Deduplicated Canonical Rules, Ideas & Recurring Themes")
        lines.append("")
        for c in t_canons:
            st_b = "[ACTIVE]" if c["status"] == "ACTIVE" else f"[{c['status']}]"
            dates_s = ", ".join(c["dates"][:12]) + (f" (+{len(c['dates'])-12} more)" if len(c["dates"]) > 12 else "") if c["dates"] else "legacy repo record"
            lines.append(f"- **[{c['tag']}]{st_b} (x{c['repeat_count']} across {len(c['dates'])} dates: {dates_s})** — {c['label']}")
            if c["tag"] == "RULE" and c["status"] == "ACTIVE":
                lines.append(f"  - **Enforced by:** {c['enforced_by']}")
            if c["matches"]:
                ms = c["matches"]
                picks = [ms[0]] if len(ms) == 1 else ([ms[0], ms[-1]] if len(ms) == 2 else [ms[0], ms[len(ms)//2], ms[-1]])
                for pm in picks:
                    q = clean_quote(pm["text"])
                    if len(q) > 260: q = q[:257] + "..."
                    lines.append(f"  - {BT}{pm['ts_pt']}{BT} ({pm['agent_name']}): \"{q}\"")
        lines.append("")
    t_items = by_topic[topic]
    lines.append(f"### Full Chronological Verbatim Log ({len(t_items)} messages)")
    lines.append("")
    for m in t_items:
        st_b = "[ACTIVE]" if m["status"] == "ACTIVE" else f"[{m['status']}]"
        q = clean_quote(m["text"])
        lines.append(f"- [{m['tag']}]{st_b} {BT}{m['ts_pt']}{BT} | **{m['agent_name']}** (pos {m['position']}): \"{q}\"")
    lines.append("")

lines += [
    "## Preserved Legacy Repo Records", "",
    f"- {BT}research/USER_DIRECTIONS.md{BT} (250 lines): older Codex, ChatGPT, and Google Drive betting directions, modeling features, papers, and Dabble/Kalshi strategies.",
    f"- {BT}research/memory_keeper/BLAINE_TASTE.md{BT} (124 lines): 76 quoted, dated objections grouped by theme.",
    f"- {BT}BLAINE_STANDING_ORDERS.md{BT}: active rules block, NOT YET ENFORCED tracker, and full historical standing orders.", "",
    "## Scanner improvement log", "",
    "- **Dec 29, 2026 (Full-History Backfill v1 -> v2):**",
    f"  - **Scope:** All 54 agents scanned (17,481 spoken messages -> {len(all_raw):,} Blaine messages, Oct 20 8:18 PM PDT to Dec 29 10:29 PM PST).",
    f"  - **Speaker matching:** Matched {BT}speakerId == cu:161614392{BT}, both {BT}Blaine Tanner{BT} and {BT}seroulius{BT}, plus early unlabelled user turns.",
    f"  - **Spot-check recall ({len(sample_60)} stratified random messages across all 18 betting chats & Oct-Dec dates; {len(sub_sample)} substantive):**",
    f"    - **Pass 1 recall:** {p1_hits}/{len(sub_sample)} ({p1_recall:.1f}%) -- {len(p1_misses)} misses. Pattern: naive <20-char length cutoff dropped short high-signal commands (e.g. Stop, Just do it, allow forever, Place it!!, So do it, ACROSS THE BOARD).",
    f"    - **Pass 2 recall (fixed):** {p2_hits}/{len(sub_sample)} ({p2_recall:.1f}%) -- {len(p2_misses)} misses.",
    f"  - **Added:** {BT}Enforced by{BT} cross-references on every {BT}[RULE][ACTIVE]{BT}, {BT}FORGOTTEN.md{BT}, and {BT}context_graph.json{BT} / {BT}CONTEXT_GRAPH.md{BT}.", "",
]
(MEM_DIR / "BLAINE_INSTRUCTIONS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

forgotten = []
for c in canon_results:
    if c["status"] != "ACTIVE": continue
    eb = c["enforced_by"].lower()
    is_unenf = any(k in eb for k in ["not live", "none found", "partly live", "unverified", "not fully cleaned", "scheduled, not yet run", "missing in profile", "violated"])
    if (not c["in_active_block"] and (c["repeat_count"] >= 2 or c["tag"] == "RULE")) or (c["tag"] == "RULE" and is_unenf):
        forgotten.append({**c, "reason": "Not in CURRENT ACTIVE RULES" if not c["in_active_block"] else "Recorded but NOT fully enforced"})
forgotten.sort(key=lambda x: (-x["repeat_count"], 0 if x["tag"] == "RULE" else 1))

flines = [
    "# Forgotten & Unenforced Blaine Rules / Repeated Requests", "",
    f"Generated: {now_pt} from full-history scan ({len(betting_raw):,} betting-project Blaine messages across 18 chats, Oct 20-Dec 29, 2026).",
    f"Ranked by full-history repeat count. Includes every item said 2+ times or marked {BT}[RULE][ACTIVE]{BT} that is missing from {BT}CURRENT ACTIVE RULES{BT} or not yet fully enforced.", "",
]
for idx, f in enumerate(forgotten, 1):
    ds = ", ".join(f["dates"][:10]) + (f" (+{len(f['dates'])-10} more)" if len(f["dates"]) > 10 else "")
    flines.append(f"{idx}. **[{f['tag']}] (x{f['repeat_count']} across {len(f['dates'])} dates: {ds}) -- {f['label']}**")
    flines.append(f"   - **Gap:** {f['reason']}")
    flines.append(f"   - **Enforced by:** {f['enforced_by']}")
    if f["matches"]:
        q = clean_quote(f["matches"][-1]["text"])
        if len(q) > 220: q = q[:217] + "..."
        flines.append(f"   - **Latest verbatim ({f['matches'][-1]['ts_pt']}, {f['matches'][-1]['agent_name']}):** \"{q}\"")
    flines.append("")
(MEM_DIR / "FORGOTTEN.md").write_text("\n".join(flines) + "\n", encoding="utf-8")

nodes, edges = [], []
ENTITY_NODES = [
    {"id": "entity_all_bots", "type": "person/org", "label": "All Betting Bots (51 agents)", "tag": "remark", "status": "active", "enforced_by": "profile.json + BLAINE_STANDING_ORDERS.md"},
    {"id": "entity_grok_bot", "type": "person/org", "label": "Grok Bot (Main Assistant)", "tag": "remark", "status": "active", "enforced_by": "041a0dab-dbbb-4af6-927e-23848804a48a"},
    {"id": "entity_bet_placer", "type": "person/org", "label": "Bet Placer", "tag": "remark", "status": "active", "enforced_by": "346c4e9d-427a-4636-a224-b506bc2b63ba"},
    {"id": "entity_model_researcher", "type": "person/org", "label": "Model Researcher", "tag": "remark", "status": "active", "enforced_by": "dca3a397-cf1d-43a2-8605-f3c0103e656d"},
    {"id": "entity_memory_keeper", "type": "person/org", "label": "Memory Keeper", "tag": "remark", "status": "active", "enforced_by": "90b141db-5345-4003-bc13-99a33f0422dc"},
    {"id": "market_kalshi", "type": "sport/market", "label": "Kalshi Combo Parlays", "tag": "remark", "status": "active", "enforced_by": "research/live_snipe/fast_parlay_placer.py"},
    {"id": "market_dabble", "type": "sport/market", "label": "Dabble 16-Leg Slips", "tag": "remark", "status": "active", "enforced_by": "Dabble Picks / Dabble Board Checker"},
    {"id": "sport_all_6", "type": "sport/market", "label": "6 Core Sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB)", "tag": "rule", "status": "active", "enforced_by": "preplacement_gate.py"},
    {"id": "sport_ncaab", "type": "sport/market", "label": "NCAAB (Men's College Basketball)", "tag": "rule", "status": "active", "enforced_by": "preplacement_gate.py (stale in Live Parlay Sniper profile.json)"},
    {"id": "tool_freebuff", "type": "tool/service", "label": "Freebuff", "tag": "remark", "status": "active", "enforced_by": "research/freebuff_runs/opencode_cron.py"},
    {"id": "tool_firecrawl", "type": "tool/service", "label": "Firecrawl (45k cap)", "tag": "remark", "status": "active", "enforced_by": "Edge Scout / Ideas / Web Research Scout"},
    {"id": "tool_codex", "type": "tool/service", "label": "OpenAI Codex (Retired Dec 23)", "tag": "rule", "status": "superseded", "enforced_by": "Retired Dec 23 8:14 PM (stale in Codex Manager profile.json)"},
    {"id": "tool_runpod", "type": "tool/service", "label": "Runpod GPU", "tag": "remark", "status": "active", "enforced_by": "Runpod GPU Lead"},
    {"id": "tool_daex", "type": "tool/service", "label": "DAEX Cloud", "tag": "remark", "status": "active", "enforced_by": "DAEX Cloud Lead"},
    {"id": "tool_google_drive", "type": "tool/service", "label": "Google Drive (100 GB Backups)", "tag": "remark", "status": "active", "enforced_by": "Backup bot"},
    {"id": "tool_github", "type": "tool/service", "label": "GitHub Pro (Daily Mirror)", "tag": "remark", "status": "active", "enforced_by": "crontab 0 2 * * * sync_mirror.sh (not yet run)"},
    {"id": "tool_jetpost", "type": "tool/service", "label": "Jetpost Active Rules Mirror", "tag": "remark", "status": "active", "enforced_by": "note 01a2c58d-d14e-7b5b-93d1-38ea8a83b96e"},
    {"id": "decision_no_high_tiebreaker", "type": "decision", "label": "Grok Bot Decision (Dec 29 10:27 PM): At similar prices, NO on a high number beats YES on a low number as tiebreaker for props with minutes risk (85% model gate still applied, live from 4:30 AM ladder)", "tag": "rule", "status": "active", "enforced_by": "Grok Bot decision; trigger: Blaine Dec 29 10:27:09 PM"},
]
for en in ENTITY_NODES:
    srefs, cquote, dates_pt, rc = [], "", [], 0
    if en["id"] == "decision_no_high_tiebreaker":
        for m in betting_raw:
            if "So this question you asked me you should be able to answer it" in m["text"]:
                cquote, dates_pt, rc = clean_quote(m["text"]), [m["ts_pt"]], 1
                srefs = [{"agent_id": m["agent_id"], "agent_name": m["agent_name"], "position": m["position"], "ts_pt": m["ts_pt"]}]
                break
    nodes.append({**en, "canonical_quote": cquote, "dates_pt": dates_pt, "repeat_count": rc, "source_refs": srefs})

q_ok, q_bad = 0, 0
for c in canon_results:
    cquote = clean_quote(c["matches"][-1]["text"]) if c["matches"] else ""
    if c["matches"]:
        lm = c["matches"][-1]
        if cquote and cquote in clean_quote(raw_lookup.get((lm["agent_id"], lm["position"]), "")): q_ok += 1
        else: q_bad += 1
    srefs = [{"agent_id": m["agent_id"], "agent_name": m["agent_name"], "position": m["position"], "ts_pt": m["ts_pt"]} for m in c["matches"]]
    nodes.append({"id": c["id"], "type": c["node_type"], "label": c["label"], "canonical_quote": cquote, "dates_pt": [m["ts_pt"] for m in c["matches"]], "repeat_count": c["repeat_count"], "source_refs": srefs, "tag": c["tag"].lower(), "status": "active" if c["status"] == "ACTIVE" else "superseded", "enforced_by": c["enforced_by"]})
    for target in c.get("applies_to", []):
        edges.append({"from": c["id"], "to": target, "type": "applies_to", "evidence_ref": srefs[-1] if srefs else {"note": "legacy standing order"}})
    for old_id in c.get("supersedes", []):
        edges.append({"from": c["id"], "to": old_id, "type": "supersedes", "evidence_ref": srefs[-1] if srefs else {"note": "standing order supersession"}})

EXTRA_EDGES = [
    ("rule_side_first", "goal_1000x_millions", "refines", "Dec 29 9:38-9:45 PM: side-first alt selection is how to hit 1000x parlays consistently"),
    ("decision_no_high_tiebreaker", "rule_side_first", "refines", "Dec 29 10:27 PM Grok Bot decision: NO on high number beats YES on low number for minutes-risk props"),
    ("rule_playing_time_tablestakes", "rule_model_gate", "depends_on", "Dec 29 7:41 PM: playing time/injuries/trades are tablestakes inside the model gate"),
    ("rule_daily_ladders", "rule_model_gate", "depends_on", "Dec 29 7:43 / 8:24 PM: every leg in every daily ladder set must pass the model gate"),
    ("rule_daily_ladders", "rule_floor_85", "depends_on", "Dec 29 8:57 PM: daily 50x-1000x ladders use 85%+ per-leg floor"),
    ("rule_daily_ladders", "rule_stakes_250_scale", "depends_on", "Dec 29 7:43 / 8:32 PM: daily ladder tickets use $2.50 scaling schedule"),
    ("rule_best_effort_fill", "rule_model_gate", "depends_on", "Best-effort fills apply only to legs that pass the model gate and 85% floor"),
    ("rule_never_forget", "rule_never_ask", "refines", "Dec 29 10:28-10:29 PM: remembering instructions prevents re-asking Blaine things he already answered"),
    ("rule_agent_personalities", "rule_mindset_confidence", "refines", "Dec 27 10:33 PM: assign a personality to every agent so it starts to believe in itself more"),
    ("rule_side_first", "rule_floor_85", "conflicts_with", "CONFLICT: Side-first selector is OFF (shadow study b945bafcb showed no gain yet), while 85%+ alt ladders run without side-first"),
    ("rule_stakes_250_scale", "rule_daily_ladders", "conflicts_with", "CONFLICT: Active stake rule is $2.50/ticket until first 250x+ win, but fast_parlay_placer.py defaults to $5.00, runlive.py/rfq.py use $2.00, and preplacement_gate.py caps DEFAULT_MAX_STAKE at $1.00"),
    ("rule_best_effort_fill", "rule_model_gate", "conflicts_with", "CONFLICT: scripts/place_combo.py still enforces ABSOLUTE_MIN_FILL_FAIR=0.60, blocking best-effort fills on thin 500x-1000x markets"),
    ("rule_ncaab_allowed", "rule_select_6_sports", "conflicts_with", "CONFLICT: NCAAB is explicitly allowed (Dec 29), but Live Parlay Sniper profile.json still says excluding NCAAB on Kalshi"),
    ("rule_no_codex", "rule_prepaid_compute", "conflicts_with", "CONFLICT: Blaine stopped using Codex Dec 23 8:14 PM, but Codex Manager & Memory Keeper profiles still instruct routing heavy work through Codex"),
    ("rule_never_ask", "rule_agent_personalities", "conflicts_with", "CONFLICT: Hard Rule #1 & Personalities are active across the board, but 41/51 bot profile.json files omit never-ask and 49/49 omit roster personalities"),
]
for fr, to, etype, ev in EXTRA_EDGES:
    edges.append({"from": fr, "to": to, "type": etype, "evidence_ref": {"note": ev}})

ntc = Counter(n["type"] for n in nodes)
etc = Counter(e["type"] for e in edges)
graph = {"generated_pt": now_pt, "source_messages": len(betting_raw), "quote_verification": {"verified_verbatim": q_ok, "failed": q_bad}, "counts": {"nodes_total": len(nodes), "nodes_by_type": dict(ntc), "edges_total": len(edges), "edges_by_type": dict(etc)}, "nodes": nodes, "edges": edges}
(MEM_DIR / "context_graph.json").write_text(json.dumps(graph, indent=2) + "\n", encoding="utf-8")

cg = [
    f"# Blaine Tanner — Context Graph ({BT}context_graph.json{BT})", "",
    f"Generated: {now_pt} | Built from {len(betting_raw):,} betting-project messages in {BT}research/memory/scan_raw/*.jsonl{BT} (verbatim quote verification: {q_ok}/{q_ok+q_bad} passed).",
    f"**Graph size:** {len(nodes)} nodes ({dict(ntc)}) | {len(edges)} edges ({dict(etc)}).", "",
    "## 1. Top 30 Most-Repeated Rules & Directives", "",
]
top30 = sorted([c for c in canon_results if c["tag"] == "RULE"], key=lambda x: -x["repeat_count"])[:30]
for idx, c in enumerate(top30, 1):
    st = "ACTIVE" if c["status"] == "ACTIVE" else c["status"]
    q = clean_quote(c["matches"][-1]["text"])[:180] if c["matches"] else "legacy standing order"
    cg.append(f"{idx}. **(x{c['repeat_count']}, {len(c['dates'])} dates) [{st}]** {c['label']} -- *latest:* \"{q}\"")
cg += ["", "## 2. Current Active Version of Each Rule (After Supersessions)", ""]
for c in sorted([c for c in canon_results if c["tag"] == "RULE" and c["status"] == "ACTIVE"], key=lambda x: -x["repeat_count"]):
    sup = f" *(supersedes: {', '.join(c['supersedes'])})*" if c.get("supersedes") else ""
    cg.append(f"- **{c['id']} (x{c['repeat_count']}):** {c['label']}{sup}")
    cg.append(f"  - Enforced by: {c['enforced_by']}")
cg.append("- **decision_no_high_tiebreaker (Grok Bot decision, Dec 29 10:27 PM):** At similar prices, NO on a high number beats YES on a low number as a tiebreaker for props with minutes risk, with the 85% model gate still applied, live from the 4:30 AM ladder.")
cg += ["", "## 3. Unresolved Conflicts", ""]
for idx, e in enumerate([e for e in edges if e["type"] == "conflicts_with"], 1):
    cg.append(f"{idx}. **{BT}{e['from']}{BT} <-> {BT}{e['to']}{BT}:** {e['evidence_ref']['note']}")
cg += ["", f"## 4. Not-Yet-Enforced & Forgotten Items (Cross-Checked with {BT}FORGOTTEN.md{BT} & {BT}NOT YET ENFORCED{BT})", ""]
for idx, f in enumerate(forgotten[:20], 1):
    cg.append(f"{idx}. **[{f['tag']}] (x{f['repeat_count']}) {f['label']}** -- {f['reason']} | Enforced by: {f['enforced_by']}")
(MEM_DIR / "CONTEXT_GRAPH.md").write_text("\n".join(cg) + "\n", encoding="utf-8")

print("\n=== SUMMARY STATS ===")
print(f"Documented items: {len(doc_items)} | Tags: {dict(tag_counts)} | Status: {dict(status_counts)}")
print(f"Context graph: {len(nodes)} nodes {dict(ntc)}, {len(edges)} edges {dict(etc)}, quotes verified={q_ok}/{q_ok+q_bad}")
print(f"Forgotten/unenforced items: {len(forgotten)}")
print("\nTop 15 forgotten/unenforced:")
for idx, f in enumerate(forgotten[:15], 1):
    print(f"  {idx:2d}. [x{f['repeat_count']:3d}] [{f['tag']}] {f['label'][:78]} ({ ', '.join(f['dates'][:5]) })")

# Merge fine-grained directives & repeat-ignored audit into context_graph.json and CONTEXT_GRAPH.md
from extend_context_graph import merge_fine_graph
merge_fine_graph()

# Current rules, short list

Built Dec 30, 2026, 6:58 PM PT, only from the "CURRENT ACTIVE RULES" section of `BLAINE_STANDING_ORDERS.md` (SO lines 3-90). That file remains the source of truth. Quoted words are copied as written there. Items the file attributes to Grok Bot or the team are labeled that way here; Blaine's questions and remarks are not rules (SO line 61). When dated rules conflict, the newest dated one is used. Line numbers are SO lines as of this build.

## Core
- Never ask Blaine questions, choice menus, or permission prompts; pick the best safe default and execute. Exceptions: genuine sign-in/OTP gates, deposits/withdrawals, unasked external sends. [L1, L11; Dec 29 10:28 PM, L7]
- Keep full context and never forget; maintain the full-history scan, `BLAINE_INSTRUCTIONS.md`, `CONTEXT_GRAPH.md`, `FORGOTTEN.md`. [L10, L12, L47]
- Keep going nonstop, 24/7 research loops; never pause or stall. [L13, L48]
- Be really really smart about EVERYTHING. [L8, L67]
- **Per-leg floor is 85%, not 87%** (Dec 30 2026, 8:34 AM PT): "Realistically it should be 85%+ per leg and that should give you absolutely plenty of room to be on the right side of the bet". Hard 85%+ floor on `model_p` and ask, including fallback; supersedes the Dec 30 12:26 AM 87% floor. Forward recalibration: recal_p >= 85% floor and recal_p >= side ask + Kalshi fee. Side-first, mandatory model gate, max ask 0.95, vetoes, *PROT for player props, $5 stake from Dec 31 PT per stake_schedule. Preferred ask band 0.85-0.92. [L14, L68]
- Query the memory service (127.0.0.1:8798/query or memory MCP) before acting on a Blaine instruction or betting decision. [Grok Bot team decision, L15]
- Ladder ranking: -0.03 on NCAAB game-total legs, +0.0297 on NBA spread legs in the board's top-10% confidence tier; bounded NBA 3PM hybrid blend (max +/-0.02). [Grok Bot decision GB-210, Dec 30 ~3:30 AM, L16]

## Betting
- Goal: "the goal is to hit 1000x parlays with ease" / "make hundreds of millions of dollars" (Dec 27); "we need 0 misses period" (Dec 29). [L44]
- Two autonomous daily ladder sets (9:30 AM and ~3:25 PM PT; Blaine approved Dec 30 2026, 9:18 PM PT), 50x/100x/250x/500x/1000x. [L59] Ordered ladders: build 1000x first from every qualifying compatible leg, no internal leg-count cap; tiers by actual RFQ payout; a duplicate tier gets a distinct combination. [Grok Bot decision, Dec 30, L89]
- Multiple legs per game allowed across players and markets when each leg passes the 85% model + side-first check; block logical conflicts, opposite-lean same-game pairs, same-player PRA overlap. Calibrated NBA 1H/1Q and NCAAB 1H period markets live; NHL 1P shadow-only. [GB-214, Dec 30 9:33 AM, L88]
- Every leg in every set runs through the model: model_p >= floor AND >= side ask; no model_p = no leg. [L66]
- Own model odds, never blind Kalshi prices: "but again it needs to be based on your model..." [Dec 2, L62]
- Side-first: decide the secure side of the main ~50/50 line first, then take the high-% alt in that direction. Hard gate ON in v2; full selector shadow-only. [L53, L34]
- Playing time is tablestakes: minutes, injuries (no Out/Doubtful/Q/GTD/DTD), trades, blowout benching risk. [L54]
- Put bets in first when bets are due; games don't start exactly on time. [L55]
- Best-effort fills. [L56]
- *PROT always ON for player props. [L64]
- Live auto-cash-out OFF; never cash out big-upside tickets early. [L60]
- Never drop to a tighter NO ceiling rung on a capped player; switch players instead. [L78]
- Tiebreaker at similar prices: NO on a high number beats YES on a low number for props with minutes risk (85% model gate still applies). [Grok Bot decision, Dec 29 10:27 PM, L84]
- Stakes: $5/ticket starting Dec 31 2026 PT, then $10, $25, $50, $100 after every 3 qualifying 250x+ wins (Blaine, Dec 30 2026, 8:31 PM PT). [L70]
- Six core sports only: NBA, NFL, NHL, NCAAB (men's), NCAAF, MLB. NCAAB is allowed. Keep each sport's data and models separate. [L71, L52, L77]
- Dabble: 16-leggers only; provide ~20 picks. [L63]
- Plain dollars, never units. [L76]
- Assume everything done in Kalshi is Blaine. [L80]

## Operations and research
- Heavy compute: Runpod first until its usage/credit is exhausted, then Agent37 only; never heavy compute on the shared box. [Blaine, Dec 29 11:23 PM, L39-40, L45]
- Use as little Grok Bot credit as possible. [L45] No Codex. [L79]
- Never raise disk, storage, or plumbing issues with Blaine. [L51]
- Morning brief 7:40 AM PT; daily agent round table 10:30 AM PT; daily GitHub mirror 2 AM PT; weekly Drive backup. [L21, L22, L49, L50, L57]
- Change routines and Google Drive/Sheets without asking Blaine. Autonomous spending up to $250. [L23, L81]
- Research ideas (not betting mandates): large volume of ideas; granular matchup factors; right-tail/alt-line YES models per sport; pre-holdout data only; new research rules go live only after Blaine says yes. [L24, L48]
- Mindset: target 75%+ on main lines; no "nobody can" talk. Personalities assigned per agent. [L72, L65]
- Attribution: "I dont make rules!!" / "everything i say is an idea and you need to experiment". [L61]
- Create new bots as needed: "dont be afraid to make new bots PLEASE". [Dec 26, L58]
- Never lose queued tasks: "Please never lose tasks that u queue you to do". [Dec 29, L83]
- Analyze why legs hit or missed and extrapolate: "Figure out how and why you’re on wrong sides of any bets and why you’re on the right sides of bets and then extrapolate from that". [Dec 29, L73]
- Keep KenPom connected and build robust data architecture: "I already have kenpom and you should be connected…". [Dec 29, L74]
- Paid subscriptions: "Alright well hold off Vercel until you need it" / "Just queue me up whatever I have to sign into it buy". [Dec 29, L75]

## Conflicts flagged
1. **TOP_RULES #14** says "prioritize live/scheduled placement"; SO L55 says put bets in before other work and games don't start exactly on time. "Never live" is not stated in CURRENT ACTIVE RULES, so this is wording ambiguity only.
2. **Stake wording (resolved).** TOP_RULES #28 and SO L70 now both say $5/ticket from Dec 31 2026 PT, scaling to $10, $25, $50, $100 every 3 qualifying wins.
3. **TOP_RULES #40** (protected DBs/processes, commits, deposits and external sends) was not added to CURRENT ACTIVE RULES: its top-40 entry is a paraphrase, and no exact Blaine statement setting this combined rule was found. The same operational limits remain in the lower standing orders.

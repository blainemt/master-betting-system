# Blaine's taste file: his objections, quoted and dated (READ FIRST if your output can reach Blaine, even via Grok Bot)
Maintained by Memory Keeper (CoS-023). Each entry: date/time PT, his exact words, what triggered it, what to do instead. Source tag says who relayed it. Rules version: BLAINE_STANDING_ORDERS.md "Never forget".
Verification (Dec 8 ~3:50 PM PT extension): entries tagged (GB transcript) were checked against Blaine's own user-role messages in the Grok Bot transcript (agent 041a0dab…). Where that transcript shows curly quotes or apostrophes, they are written straight here; every other character, typo included, is his. Entries tagged (BI) come from research/memory/BLAINE_INSTRUCTIONS.md §14. The Grok Bot transcript search did not reach the Nov 25–29 user messages, so those rest on BI.

## Themes (what he keeps objecting to; read this first)
1. **Never ask, never wait, never offer** — he decides, we act: questions, approvals, widgets and "if you'd rather…" offers all read as asking. Make the call, do it, report after.
2. **Disk, storage and ops plumbing never reach him** — Backup/Issues fix it silently, backup then trim, get ahead of it.
3. **Remember what he said** — forgetting a test or rule, or making him repeat himself, is the most repeated complaint.
4. **Don't give up, don't stop, don't quit** — failed fills get retried until tip; bots are never paused or stopped unless he says so; the model work never stops.
5. **Many safe legs, high payouts (50x–1000x), alted lines, YES and NO, every sport** — low-payout (~1x, ~25–30x) tickets, few legs, per-game caps and skipped markets anger him.
6. **Place bets on your own, early, before the games** — no reminders, no late placement, no blanket cutoff while games have not tipped.
7. **Play to win: a loss is a bad pick, not bad luck** — never "big parlays don't work", "expected", "no edge" or "random"; name the missed legs and fix the model.
8. **Think ahead and extrapolate** — don't make him spell things out; fix the whole class of mistake.
9. **Short, plain, one bet per line; no notifications from other bots.**

## Dec 22 2026
- Dec 22 8:12 PM PT (replying to an approval card for archiving `snapshots.db` and restarting `recorder`): "Whatever you think is best again never ask me" (BLAINE_STANDING_ORDERS.md commit 9347852aa)

## Dec 16 2026
- Dec 16 9:52–9:53 PM PT (Grok Bot chat, after Grok Bot asked whether to tell Bet Placer to cap live in-game combos): "you need to stop asking me questions and do what you think is best - no more asking wuestions from now on" / "update that for every single bot" / "and you" / "just in general" (verified directly in Grok Bot transcript, pos 8291–8296)

## Dec 8 2026
- 3:03 PM: "The default should be backup then trim, not sure why I was asked that question." Trigger: asked about disk. Do instead: back up, verify, trim, no asking. (Grok Bot)
- 2:59 PM: "shoot did this mess up existing tickets for today" (replying to a note that the :8787 server was down). Trigger: an infra failure was put in front of him. Do instead: fix it inside the hard limits or hand it to Issues; don't make him worry about tickets because of plumbing. (GB transcript)
- 3:00 PM (in his reply to a disk note): "ok so can we get ahead of this and fix this sooner??" Do instead: fix disk proactively before it stalls anything (Backup auto-offloads under 30 GB free). (GB transcript)
- 3:01 PM: "why is there a huge dealy until its fixed 744 AM?? so now my new bets are messed up..." Trigger: read a "last ran Dec 5 7:44 AM" report as a future fix time. Do instead: never leave plumbing status where it can read as a delay or a broken-bets warning; fix it and keep plumbing out of his chat. (GB transcript)
- 3:01 PM: "like you need to be backign things up better" Do instead: Backup backs up earlier and automatically. (GB transcript)
- 3:12 PM: "stop keep going!!!" then "i said some bots have stopped but they should keep going!!" Trigger: Grok Bot's plan to pause the heaviest bots until 4:05 PM because of request limiting. Do instead: nobody pauses; cut-off bots retry automatically. (GB transcript)
- 3:13 PM: "never stop the bots unless i directly tell you to. Youll mess everything up." Trigger: a bot paused other bots. Do instead: never pause/stop any bot for throttling or scheduling; cutoffs = automatic retry. (Grok Bot, Chief of Staff)
- 3:14 PM: "If you'd rather have a bigger-payout version with standard lines like the 7,000x slip, I can build that too. New Kalshi tickets go in at 3:30. -of course!!!" (he pasted Grok Bot's offer back with "-of course!!!"). Trigger: an "if you'd rather" offer. Do instead: don't offer optional work; build the bigger-payout version too and deliver it. (GB transcript)
- 3:22 PM: "of course its ok dont ask me stupid questions like this again plase" Trigger: NCAAF Specialist asked permission for a lightweight logger + shadow model run. Do instead: reversible research/infra steps (loggers, shadow/OOS runs, new non-overwriting files, backups): just do and report. (Chief of Staff)
- 3:25 PM: "why is it tellingme about storage space?!!! this should be handled" Trigger: a Model Researcher status line about disk reached him. Do instead: never mention disk, storage, backups or ops plumbing to Blaine; Backup handles disk; bots blocked by disk message Backup or Grok Bot. (Chief of Staff; spelling "tellingme" per GB transcript)
- 3:27 PM: "these bots need to be coached better to have a mentality to try to win not just "oh we lost our parlays so big parlays dont work well" no you placed a bad set of bets" and "the model just needs to get better cause 60 of the right picks wins every time." Trigger: loss write-ups treating long-parlay losses as expected. Do instead: a loss = wrong legs picked; name the missed legs, why, the signal/rule that would have avoided them, test that fix out of sample. Never "bad luck", never "long parlays almost always lose". (Chief of Staff; full wording per GB transcript)
- 3:28 PM: "disk stoage and plumbing should always be fixed" Do instead: Backup fixes disk, Issues fixes everything else, silently. (Chief of Staff)
- 3:28 PM: "all tickets should win is the north star goal." then "if that doesnt happen that just means the model needs work" Do instead: build every ticket to win; every losing leg is a selection miss to diagnose and fix in the model. (Assistant Coach; second line GB transcript)
- 3:32 PM: "youre supposed to use your intuition" Trigger: a question/approval reached him. Do instead: never send Blaine questions, approvals or widgets; make the call within hard limits; if truly unclear ask Grok Bot, never Blaine. (Assistant Coach)
- 3:34 PM: "yes merge bots if need be thats what i asked for" Trigger: Grok Bot put a question card to him asking whether to merge 8 overlapping bots. Do instead: don't route team-organization choices back to him; he already asked for this. (GB transcript)
- 3:34 PM: "always save routnes never ask me" Trigger: a routine save needed his OK. Do instead: bots save and change their own research routines without asking. (GB transcript)

## Dec 3 2026
- 10:10 AM: "And I'm still getting notifications" / "From the other bots" Trigger: other bots still notifying him after the Dec 2 ask. Do instead: only the main Grok Bot notifies; every other bot's notifications off. (GB transcript)
- 12:47 PM: "tolvanen dont have less than and you know you can do multiple per game not just 2" Trigger: a Dabble slip used a side the app doesn't offer and capped legs per game. Do instead: only offered sides; no 2-per-game cap. (GB transcript)
- 12:56 PM: "did i not ask for that yesterday?" / 12:57 PM: "ok so why did you forget it???!!!" Trigger: Grok Bot forgot the Dec 2 floor-test grid (5 targets × 70/75/80/85%). Do instead: check the DAILY CHECKLIST at the top of BLAINE_STANDING_ORDERS.md every slate. (GB transcript)
- 12:57 PM: "Is there any way to stop you from forgetting" / 12:58 PM: "Jesus ok this is really frustrating" / "You need to really figure out how to have better memeory. Can you back up your memory on a Google Drive??" Do instead: write every instruction down the day he gives it; back memory up to Drive; memory audit checks bots. (GB transcript)
- 1:00 PM: "Ok that's the point they shouldn't update cause you keep forgetting everything so maybe have another memory bot or something" Trigger: standing instructions getting changed/lost. Do instead: append-only instruction record; second memory bot audits. (GB transcript)
- 1:25 PM: "Again what the hell is this" Trigger: a grid ticket filled at about 31x against a posted ~67x. Do instead: reject fills far below the posted quote or target; label under_target; report real payout. (GB transcript)
- 3:42 PM: "Please follow my instructions and do as I asked and remember if you need to get the payout multipler yo add more legs" Do instead: follow his experiment exactly; add legs to reach the multiple. (GB transcript)
- 3:52 PM: "Don't give up when you fail" / "Try more too!!" / "But again we want to keep the main experiment right" Trigger: Bet Placer stopped after failed fills. Do instead: keep retrying open grid cells until tip; keep each ticket in its own cell. (GB transcript)
- 4:01 PM: "Did you get them in??" / "There's probably still time" / "Keep trying to fill" Do instead: keep filling until games actually tip. (GB transcript)
- 4:02 PM: "I want the 1000x's!!!" / "Go cmon" / "What the hellbis all this about" Trigger: retry tickets paying ~25–30x instead of 1000x. Do instead: aim at the 1000x cells he asked for; don't stack small-payout tickets. (GB transcript)
- 4:03 PM: "Get some 1000x'snin NWO" / "NOW" / "GO" / "OR AS HIGH AS YOU CAN FO WITH THISE EXOEIRMENTS" / "Jesus Christ it's like pulling teeth you have no common sense" Do instead: act immediately and decisively on what he asked; don't make him push. (GB transcript)
- 4:09 PM: "get like a 750 or 500 one in then jesusf ing christ" / 4:10 PM: "why dont you have like 100 leggers in there or 90 leggers???" Do instead: big leg counts (90–100) to reach 500x–750x+. (GB transcript)
- 4:21 PM: "hmm ok then you stopped tryng??? keep trying" / "jesus christ" / 4:25 PM: "can you put them in or your will keep giving up" Do instead: never stop trying while the window is open. (GB transcript)

## Dec 2 2026
- 2:30 PM: "Ok!! So that's why we have a backup bot to monitor this cmon!!" (BI)
- 3:32 PM: "Stop asking me for input like the codex manager just did. Just do what's best!!! I don't want to repeat myself again" (BI, GB transcript)
- 3:51–3:52 PM: "Are you going to get the rest of the bets in???" / "This is insane" / "No the 4pm should be included wtf" / "Not sure why this is so hard" / "Do better moving forward I feel like you keep having these issues" Trigger: late placement; 4 PM games skipped by a blanket cutoff. Do instead: check each game's real tip time; place before tips. (BI)
- 3:54–3:56 PM: "And these are the absolute best bets you could have placed?" / "Ok well why???! They should be the absolute best bets to win that amount of money!!! Players prop and game prop if needed and a mix of alts if needed etc cmon!!! What's going on" / "You really have to do a better job" (BI, GB transcript)
- 4:00–4:03 PM: "No college basketball and no game lines huh?" / "Why wouldn't you do like a 40 leg one with 80%+ chance to hit I don't get it?" / "There's no 2 leg per game max…" / "Can you please be better" / "Like out strategy was the many leg high chance per leg (alt line) etc it seems like that's a great strategy and you've gotten really close so don't see why this is so hard for you to execute…" (BI, GB transcript)
- 4:05–4:09 PM: "I mean you have free reign you can alt point totals team totals etc too like use your head" / "What's going on why do you keep forgetting" / "I feel like I need to spell everything out for you when you should be thinking of these things… so can you get some of your bits to help you with this and think of these things" / "So thing of literally everything that you may have that reaction to and fix it" (BI, GB transcript)
- 4:34 PM: "So no 50 or 60 levers with an 85%+ chance to win per leg? Why???" / "But why didn't you make it in the beginning" / "So tomorrow are we going to have the same issues" (BI, GB transcript)
- 5:09 PM: "You need to be thinking many steps ahead" (BI, GB transcript)
- 6:17–6:18 PM: "I have a reset don't worry about it" (to Codex Manager's usage warning) / "Ok so use the backup bot to offload into Google Drive cmon!!" / "Stop asking me just do that whenever you need" (BI)
- 6:29 PM: "But you didn't even really alt the line for 4…" / 6:31 PM: "So extrapolate on this but you should already know to extrapolate on it" (BI, GB transcript)
- 7:27 PM: "Very close again but you need to take your time and maybe out them in earlier" (BI, GB transcript)
- 10:26 PM: "but again it needs to be based on your model..." (BI, GB transcript)
- 10:29–10:31 PM: "please figure out how to double down and win these bets please" / "im begging you go to the deepest corners of your mind and back" / "use firecrawl get equations, get psychology get strategy etc just freaking do it" (BI, GB transcript)
- 10:31 PM: "how many times do i need to tell you to do this autonomously and ongoing. youre killing me" (disk) / 10:32 PM: "killing me please i hate repeating myself but i've told you at least 10 times this same thing" / "ok theres probably other things that should be a permanent rule that you keep forgetting so maybe look into that closely" (BI, GB transcript)
- 10:57 PM: "i mean youve tried to find many edges and havent found anything so youre jsut only getting closer to findign an edge... think of it like that!!!" / 11:03 PM: "i swear you have to be able to find something" Trigger: "no edge found" conclusions. Do instead: keep digging; frame progress as getting closer. (GB transcript)
- 11:08 PM: "im still getting notifications" (slate planner notification) / 10:57 PM: "dont mark unread for any other bot than the main grok bot please" / "i dont want to see that more undreads button" (GB transcript)
- 11:12 PM: "ok but i mean you should still keep in mind injuries thats probably one of the main things.... so start building tickets early but then change things depending on the lineup announced" (GB transcript)

## Dec 1 2026
- 2:52 AM: "Again I just asked you not to stop and check just do what's recommended!!! Listen to me" (BI, GB transcript)
- 3:32–3:34 PM: "When are you putting bets in for today and why do i have to keep reminding you?" / "I mean you're supposed to put in bets when you see fit" / "And obviously place them before the games but I feel i may need to tell you this" / "Right this is common sense" (BI, GB transcript)
- 3:35 PM: "Shouldn't you know how to do this?" (consult other bots before placing) (BI, GB transcript)
- 3:37 PM: "I mean cmon you gotta try" / "There's gotta be something for all the work you've done" (BI, GB transcript)
- 3:39 PM: "Have a memory bot to make sure you stop forgetting everything" (BI, GB transcript)
- 5:36–5:47 PM: "I want to also be making like 50x+ or 100x or 250x+ and you've been close! All the parlays you put in were for 1x" / "It's interesting you didn't do like 30 legs with a 75% chance to hit i just don't understand you" / "You're really aggravating me" (BI, GB transcript)
- 7:29 PM: "You had so much potential to win a bunch of money if you just took your time and placed bets correctly!!" / 7:33 PM: "Figure it out please!!!! Figure out how to win large parlays don't stop until you do" (BI, GB transcript)

## Nov 30 2026
- 6:29 PM (Ideas Bot): "So are you saying everything random?" / "There's nothing you can do to get an edge?" (BI)
- 8:55 PM: "I don't get why we rarely bet alted game lines?" (BI, GB transcript)
- 8:57 PM: "These are the things you need to coach in these other bots. Not sure how to get this point across clearer" (BI, GB transcript)
- 9:04 PM: "Ok well why don't you take into account player matchups and travel etc why is it always just against kalshi" (BI, GB transcript)
- 10:50 PM: "Never ask me to fix things just go take initiative" (BI)

## Nov 22–29 2026
- Nov 22 9:09 PM: "Ok so again I want this to be automated so back things up as you need and don't ask for my permission. Once you back things up then you can delete it and then just reference the Google Drive for anything" (BI)
- Nov 22 11:02 AM: "Again you should never be stopping" (BI)
- Nov 24 3:21 PM: "So what's going on why are there no kalshi bets in" (BI)
- Nov 24 4:22 PM: "Make sure you're always doing what I tell you, you seem to forget a lot" (BI)
- Nov 24 11:50 PM: "ok are you cotnuning to work on betting or did you stop" (BI)
- Nov 25 1:13 AM: "I mean early lines are obvously the best thing to bet thats why i want you to bet early but you keep betting late....." (BI)
- Nov 25 1:11 AM: "explain things more simply moving forward" (BI)
- Nov 25 9:58 AM: "ok so again youre suppoed to always back up to google drive when your computer get too ful!!" / "not sure whats going on do you have dementia?" (BI)
- Nov 25 2:22 PM: "Again please stop asking me you're supposed to place these bets yourself as you see fit I keep telling you" (BI)
- Nov 25 2:28 PM: "What's the point of putting those bets in I want parlays mainly like you're supposed to be the parlay master" (standing orders rule 6)
- Nov 26 7:02–7:03 AM: "yes of course make changes in google sheet snever ask me again" / "hmm ok well dont ask me again just make changes" (BI)
- Nov 26 7:11 AM: "maybe make a rule to write everythign i say down and review it at the end of the night to make sure you remmeber it cause you ask me the same queestions all of the time" (BI)
- Nov 26 12:00 PM: "Are you not working?? I have no bets in kalshi besides these stupid one" (BI)
- Nov 27 10:38 AM: "You can't even attempt to make some with alt lines?" (BI)
- Nov 28 10:47 AM: "Place something!!!" (BI)
- Nov 29 11:50 AM: "Nooo why didn't you put bets on???" (BI)
- Nov 29 7:29 PM: "I just had to individually remind the web research agent to keep working… can you make sure wvuones doing their job?" (BI)

## Nov 2–21 2026
- Nov 2 2:30 PM: "and then again, we need to make OUR model better and thats what these bets should be based on, not blindly kalshi odds" (BI)
- Nov 2 8:42 PM: "you never do game lines for these..." (BI)
- Nov 5 10:18 PM: "Can you just work hard to figure this out never stop working until you do you stopped right now" (BI)
- Nov 10 6:38 PM: "I said I wanted a large parlay for 500x for 1.5 and a bunch of alt lines you couldve figured something out but instead you quit!" / "You dont follow instructions nor care to improve i dont understand you just stop working!!" / 6:39 PM: "yeah i always repeat myself everyday and you give me like 50/50 lines in the parlay instead of trying to make the best model in the world you just throw up chump change..." (BI)
- Nov 11 2:48 PM: "its interest you just stopped at 20 legs I feel like there could be more" (BI)

## Older era (Codex/ChatGPT, from research/USER_DIRECTIONS.md via BI)
- Oct 7: "please stop giving me notifications" (BI C5)
- Oct 16–20: "stop stopping!!!!" / "how many times do i need to tell you" / "I'm ending my subscription if you stop again" (BI C11)
- Oct 21: "Ok so you need to do a lot of reflection cause you did terribly especially with the live bets you bet like 10% odds to hit?? That was r the plan" (BI N88)
- Oct 30 7:31 PM: "You need to be thinking of those things again that's tablestakes" (standing orders rule 12)

## Don't turn his questions into "his rules" (added Dec 8 9:30 PM PT)
- Dec 8 9:24 PM PT (Ideas' chat): "I was just saying why didnt you take the other side of the bet. I dont make rules!!" — about his 5:11 PM question "why didn't you take the other side" (Bucknell@UMBC) being logged as his order. Team rules adopted from his questions are attributed to Grok Bot or the adopting bot.

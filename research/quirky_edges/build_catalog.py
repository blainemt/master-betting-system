"""Build QUIRKS_CATALOG.csv and REGIME_CHANGES.csv. Source URLs are taken from the saved Firecrawl search results
(raw/firecrawl/s_*.json) for the named query, first result matching the keywords."""
import json, hashlib, os, csv
def res(q):
    fn='raw/firecrawl/s_'+hashlib.sha1((q+'False').encode()).hexdigest()[:12]+'.json'
    if not os.path.exists(fn): return []
    o=json.load(open(fn))['out'] or {}; return (o.get('data') or {}).get('web') or []
Q={}
for f in ['queries_quirks.txt','queries_regime.txt','queries_video.txt','queries_followup.txt','queries_extra.txt']:
    for i,q in enumerate(open(f).read().strip().split('\n')): Q[f[8:11]+f'{i:02d}']=q
def src(qid, kws):
    if qid.startswith('http'): return qid
    rs=res(Q[qid]); kws=[k.lower() for k in kws]
    for r in rs:
        t=(r.get('url','')+' '+(r.get('title') or '')+' '+(r.get('description') or '')).lower()
        if any(k in t for k in kws) and not any(b in r.get('url','') for b in ['facebook','instagram','tiktok']): return r['url']
    return rs[0]['url'] if rs else ''
F='FOUND_ONLINE'; O='ORIGINAL'
# id, origin, sport, name, claim, mechanism, qid, kws, era, testable, test_id, verdict, priority
rows=[
('V0',F,'NBA','Voulgaris basket choice (bench-side) half totals','Most road teams put offense in front of own bench in 1H; 3-4 coaches (Sloan UTA, E. Jordan WAS, B. Scott NJ) flipped -> 1H unders / 2H overs; ~9 1H overs vs 32-33 2H overs per 41 games','coach barks instructions/defense set from bench; late fouls+OT inflate 2H','https://www.youtube.com/watch?v=eQF1oLwdWcM',[], '~2000-2008 edge; told publicly 2025-02-07 (MFM #674)','yes (PBP court side 2022-26)','QV1,QV2,QV3','Pattern still exists in points (flip visitors: 2H-1H +7.9 pts primary, +5.1 2025-26) but is a stable team habit already visible in team road half splits; adds ~0 beyond them in 2025-26 -> priced/patched as a betting edge','high (forward: 1H/2H lines)'),
('V0b',F,'NBA','Spilker & Deutscher 2024: offense in front of own bench scores more','Both home and away score more with offense at own bench; standard away strategy is offense at bench in 1H; flipping is better for away team','proximity of coach/bench','vid04',['spilker','bench'],'2024-05-25 (8 seasons, 9,308 games)','yes','QV1','Consistent with our D gap; 43% of road games now use the nonstandard (flip) choice in 2022-26 vs a minority in his era','info'),
('Q1',F,'NBA','Arena backdrop / basket-end shooting','Shooting differs by basket end in some arenas (backdrop/depth perception)','visual background behind basket','qui00',['backdrop','depth','background'],'1981-2015 studies','yes','QV4','NULL: arena end effects do not persist season to season (r=0.16, p=0.14); earlier bench_side study also rejected','low'),
('Q2',F,'NBA','Referee crew foul tendency -> totals','High-foul crews push overs (refwatch, BettingPros referee report, Donaghy-effect sites)','more FTs, stopped clock','qui03',['ref','foul'],'ongoing (sites 2024-26)','yes (PBP officials)','QO3','Passed BH in 2022-25 (55.7% overs, +6.2% ROI) but FAILED 2025-26 OOS (49.4%) -> not an edge; books/markets now price crews','med (re-test w/ published assignments)'),
('Q3',F,'NBA','Body clock: East teams in late West tips','East teams at West Coast 10 PM ET+ tips underperform (Sportico 2026: 39% -> 36% road win% for later tips)','circadian misalignment','qui06',['sportico','body clock','eastern'],'1997 (Deddens) .. 2026','yes','QO1,QO2','NULL vs closing spread/total (50.6% / 53.1%, OOS reversed)','low'),
('Q4',F,'NBA','Altitude (DEN/UTA) visitors on B2B','Visitors fade at altitude especially on 0 days rest','hypoxia + fatigue','qui12',['altitude','denver'],'folk / NBA.com','yes','QO7','NULL (n=44, 52.3%)','low'),
('Q5',F,'NBA','First home game after long road trip','Home teams flat in first game back (pregame forum: 5-11 ATS after 5+ trips)','distractions/rest','qui10',['road','trip'],'forums 2010s','yes','QO5','NULL (away covers 52.0%)','low'),
('Q6',F,'NBA','Christmas/marquee-day totals','Marquee national games play differently vs total','effort/attention','qui08',['christmas'],'guides 2020s','yes','QO12','NULL (48.5% overs); old era 38.5% overs (unders hit) -> decayed','low'),
('Q7',F,'NBA','DST clock change performance','Clock-change weeks disrupt performance (Ozdalyan 2024; Devine 2022 found none)','circadian phase shift','qui09',['pubmed','sleep','daylight'],'2022-2024 papers','yes','QO4','NULL','low'),
('Q8',F,'NBA','Scorekeeper bias (assists/blocks by arena)','Home scorekeepers differ in generosity for assists/blocks (van Bommel; arXiv 1602.08754: Jazz scorekeeper generous)','subjective stat recording','ext00',['scorekeeper'],'2016 paper','yes (PBP 2022-26)','QS1,QS2,QS3','CONFIRMED & PERSISTENT 10 yrs later: arena assist share r=0.62 (OOS 0.64), visitor-assist share r=0.49 (OOS 0.68), blocks r=0.51 (OOS 0.50). UTA +6.8 pts assisted share, HOU -5.1. Prop-line ROI untested','HIGH (assist/block props)'),
('Q9',F,'NHL','Rink scorer bias (shots/hits)','Arena scorers inflate hits/shots (edgehalla: hit inflation has mostly vanished)','subjective counting','ext01',['scorer','rink'],'2014 arXiv .. 2026','partly (needs NHL PBP)','-','UNTESTED; source says largely gone','med (SOG/hits props)'),
('Q10',F,'NHL/NFL','Black jerseys draw more penalties','Teams in black uniforms penalized more (Frank & Gilovich 1988; NPR 2012)','referee perception','ext02',['black'],'1988, 2012','no (needs uniform data)','-','UNTESTED','low'),
('Q11',F,'NBA','Crowd and referee home bias','Crowd support affects home whistle (COVID empty arenas natural experiment)','social pressure','ext03',['crowd','home bias'],'2020-22','partly','-','UNTESTED here; lit finds crowd does not drive NBA ref bias much','low'),
('Q12',F,'NFL','Wind unders','Outdoor wind >=10 mph -> unders','passing/kicking','qui22',['wind'],'classic','yes','historical_trends NFL09','Already PERSISTED in historical_trends lane (forward paper test running)','high'),
('Q13',F,'NFL','London/international game unders','International games go under (>55%)','travel/neutral','qui24',['london','international'],'2007-2026','partly (neutral flag)','-','UNTESTED (n small); lane to test','med'),
('Q14',F,'NFL','Dome team in cold outdoor games','Dome teams fail ATS in cold weather','acclimatization','qui17',['dome'],'folk','yes','QO24','NULL (48.7%, n=39); old era 58.9% -> decayed','low'),
('Q15',F,'NFL','Turf vs grass totals','Surface type shifts scoring','speed/footing','qui18',['turf','grass'],'folk','yes','QO15','NULL after correction (grass unders 54.0%, OOS 49.0%)','low'),
('Q16',F,'NFL','West Coast teams in night games','Pacific teams have circadian edge at night (Smith 1997)','body clock peak','qui19',['west','circadian','night'],'1997 study','yes','QO25','NULL (n=10)','low'),
('Q17',F,'NFL','Referee crew chief totals','Crew chiefs push overs/unders','penalty rate','qui21',['referee','crew'],'sites 2010s-2026','yes (nflverse referee)','QO16','NULL; high-residual chiefs went 45.7% over (mean reversion)','low'),
('Q18',F,'NFL','Thursday night unders','Short week -> unders','fatigue/prep','ext09',['thursday'],'folk','yes','historical_trends','NULL in historical_trends lane','low'),
('Q19',F,'NHL','Ice quality in warm arenas / late season','Soft ice in warm climates (Oct/Apr) lowers scoring','puck bounce','qui26',['ice'],'folk','yes','QO17','NULL (54.2% unders p=0.18; OOS 50.0%)','low'),
('Q20',F,'NHL','Matinee games','Afternoon NHL games play differently','routine disruption','qui29',['afternoon','matinee','morning'],'folk','yes (ESPN times 2023+)','QO18','NULL in primary (48.9%); 2025-26 62.7% unders is a single-season blip','watch'),
('Q21',F,'NHL','Goalie B2B fatigue','Goalies on B2B save worse','fatigue','qui28',['goalie','back'],'studies','needs goalie data','-','UNTESTED here (NHL lanes cover)','med'),
('Q22',F,'MLB','Umpire zone -> totals','Tight/large-zone umps shift totals','walks/K','qui32',['umpire'],'2010s-2025','needs ump assignments','-','UNTESTED; 2026 ABS challenges shrink this','med'),
('Q23',F,'MLB','Wrigley wind / park weather','Wind out at Wrigley -> overs','carry','qui33',['wrigley','wind'],'classic','needs weather','-','UNTESTED (no weather archive yet)','med'),
('Q24',F,'MLB','Day game after night game','Hitters worse in day-after-night games','sleep','qui34',['day game','night'],'studies','yes (ESPN times 2022+)','QO19','FAILED HOLDOUT: unders 53.1% (p=0.025, q=0.18 - not BH-significant) 2022-24, 55.7% in 2025 (+6.2% ROI), but 50.5% (-3.7% ROI, n=553) in the 2026 holdout','low (watch)'),
('Q25',F,'MLB','Coors Field humidor era totals','Market over/under-adjusts Coors','altitude','qui35',['coors','humidor'],'2002 humidor ..','yes','QO20','NULL now (54.7% unders p=0.13; OOS 48.1%; 2026 51.9%); old era overs hit 57.7%','low'),
('Q26',F,'MLB','Eastward travel jet lag','Eastward travel hurts more than westward (PNAS 2017)','circadian','qui37',['jet','east'],'2017 paper','partly','-','UNTESTED (lane)','med'),
('Q27',F,'CFB','Late-night kickoffs (Pac-12 after dark)','Late games go over','fatigue/defense','qui40',['night'],'folk','yes','QO21','NULL (unders 57% primary ns; OOS overs 53.7%)','low'),
('Q28',F,'CFB','Altitude programs (AF, WYO, CSU, UTST)','Altitude home edge','hypoxia','qui39',['altitude'],'folk','needs team mapping','-','UNTESTED','low'),
('Q29',F,'CBB','Early-season neutral-site tournament unders','Unfamiliar arenas/backdrops -> unders','sightlines','qui45',['neutral','early'],'2000s system','yes','QO22','DECAYED: old era 54.6% unders (p=0.002) -> 49.2% in 2021-24','low'),
('Q30',F,'CBB','Dome/stadium shooting (Final Four backdrops)','TS% drops 3.7 pts in big venues (ELDORADO)','depth perception','qui01',['dome','venue'],'2010s','partly','-','UNTESTED (March only)','low'),
('Q31',F,'ALL','Kalshi pregame bias vs books','Prediction-market prices show systematic bias before tip (arXiv 2607.14430)','retail flow/longshot bias','ext05',['arxiv','prediction'],'2026 paper','yes (k_legs)','-','UNTESTED here -> feed to nba_microstructure lane','HIGH'),
# ORIGINAL
('O1',O,'NBA','East visitor at Pacific arena (any tip) ATS','visitor fails to cover','10 PM ET body clock','ORIGINAL',[],'-','yes','QO1','NULL','low'),
('O2',O,'NBA','East visitor at Pacific arena totals','under','fatigue','ORIGINAL',[],'-','yes','QO2','NULL','low'),
('O3',O,'NBA','Crew whistle index from PBP foul calls','over when crew prior FTA high','FT volume','ORIGINAL',[],'-','yes','QO3','FAILED OOS (see Q2)','med'),
('O4',O,'NBA','DST week unders','under','sleep loss','ORIGINAL',[],'-','yes','QO4','NULL','low'),
('O5',O,'NBA','Home after 5+ game road trip','home fails ATS','letdown','ORIGINAL',[],'-','yes','QO5','NULL','low'),
('O6',O,'NBA','Last game of 5+ road trip (getaway)','visitor covers','going-home motivation','ORIGINAL',[],'-','yes','QO6','NULL (47.1%)','low'),
('O7',O,'NBA','Altitude x 0 rest','home covers','hypoxia+fatigue','ORIGINAL',[],'-','yes','QO7','NULL','low'),
('O8',O,'NBA','NBA Cup point-differential tiebreaker -> favorites run it up','favorite covers','tiebreaker incentive','ORIGINAL',[],'2023+ format','yes (ESPN Cup notes)','QO8','NULL (47.5%; OOS 51.7%; 2026-27 46%)','low'),
('O9',O,'NBA','NBA Cup group games totals','over','effort','ORIGINAL',[],'2023+','yes','QO9','NULL','low'),
('O10',O,'NBA','Big spreads (>=13) -> garbage-time overs','over','bench minutes, pace','ORIGINAL',[],'-','yes','QO10','OPEN: 56.2% (p=0.03, q=0.18) 2021-24, 54.3% 2025-26, but 8-15 in 2026-27; old era 44.8% (opposite) -> emerged recently','med'),
('O11',O,'NBA','Matinee tips (<4 PM local)','under','routine','ORIGINAL',[],'-','yes','QO11','NULL (55.0% p=0.16; OOS 52.3%)','low'),
('O12',O,'NBA','Marquee days','over','effort/attention','ORIGINAL',[],'-','yes','QO12','NULL','low'),
('O13',O,'NBA','First game after All-Star break','under (rust)','rust','ORIGINAL',[],'-','yes','QO13','WATCH: 60.9% (n=46, p=0.14), OOS 57.9% (n=19) - too small','low'),
('O14',O,'NFL','Thanksgiving/Christmas','under','short week','ORIGINAL',[],'-','yes','QO14','NULL (n=22)','low'),
('O15',O,'NFL','Grass fields','under','slower footing','ORIGINAL',[],'-','yes','QO15','NULL after BH','low'),
('O16',O,'NFL','Crew chief prior total residual','over','penalty flow','ORIGINAL',[],'-','yes','QO16','NULL (mean reversion)','low'),
('O17',O,'NHL','Warm-arena shoulder-month ice','under','soft ice','ORIGINAL',[],'-','yes','QO17','NULL','low'),
('O18',O,'NHL','Matinee start','under','routine','ORIGINAL',[],'-','yes','QO18','NULL primary','watch'),
('O19',O,'MLB','Both teams day-after-night','under','sleep debt both sides','ORIGINAL',[],'-','yes','QO19','FAILED HOLDOUT (see Q24)','low'),
('O20',O,'MLB','Coors totals now over-corrected','under','market overreaction','ORIGINAL',[],'-','yes','QO20','NULL','low'),
('O21',O,'CFB','Kick >=10 PM ET','over','tired defenses','ORIGINAL',[],'-','yes','QO21','NULL','low'),
('O22',O,'CBB','November neutral-site','under','backdrop','ORIGINAL',[],'-','yes','QO22','DECAYED','low'),
('O23',O,'NBA','Pacific home matinee vs East visitor','visitor covers (body clock favors East)','body clock','ORIGINAL',[],'-','yes','QO23','NULL (n=19)','low'),
('O24',O,'NBA','Visitor basket-choice habit predicts half split','2H-heavy games when visitor habitually flips','bench proximity','ORIGINAL',[],'-','yes','QV2','Real in points (+7.6 / +8.6 pts D) but captured by team road half splits; bet test needs 1H/2H lines','high'),
('O25',O,'NBA','High-whistle 1H -> lower 2H share','2H regresses','whistle regression','ORIGINAL',[],'-','yes','QO26','Mechanical (1H inflated by FTs); useful only for live 2H totals - needs live lines','med'),
('O26',O,'ALL','Early-season regime lag (predictive)','bet direction of early scoring shift days 15-45','books slow to update','ORIGINAL',[],'-','yes','R6','NULL (49.1%; OOS 48.6%) - books update fast','low'),
('O27',O,'NBA','Scorekeeper-adjusted assist props (visitors)','visitor assists over at generous arenas (UTA, DEN, GSW, BKN), under at stingy (HOU, IND, ORL)','recording generosity','ORIGINAL',[],'-','yes (needs prop lines)','QS3','Arena factor CONFIRMED persistent; prop pricing untested -> forward paper test','HIGH'),
('O28',O,'NBA','Arena block-recording generosity -> block props','block overs at generous arenas','recording','ORIGINAL',[],'-','yes (needs prop lines)','QS2','Arena factor persistent (r=0.51/0.50)','med'),
('O29',O,'ALL','Kalshi late-night drift: overnight quotes on next-day games stale vs morning injury news','maker edge after news','stale quotes','ORIGINAL',[],'-','needs k_legs bid/ask','-','UNTESTED (needs R5 bid/mid capture)','med'),
('O30',O,'NBA','Rivalry/division crowd games totals','under (intensity, defense)','crowd/rivalry','ORIGINAL',[],'-','yes','-','UNTESTED (lane next round)','low'),
]
cols=['id','origin','sport','name','claim','mechanism','source_url','era_or_pub_date','testable_with_our_data','test_id','verdict','priority']
with open('QUIRKS_CATALOG.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(cols)
    for r in rows:
        url='ORIGINAL (no source)' if r[6]=='ORIGINAL' else src(r[6],r[7])
        w.writerow([r[0],r[1],r[2],r[3],r[4],r[5],url,r[8],r[9],r[10],r[11],r[12]])
reg=[
('RC1','NBA','65-game award eligibility rule','2023-24','Fewer star rest games -> fewer surprise DNPs; props/sides less exposed to load mgmt','reg00',['65'],'needs player-games/props','-','UNTESTED'),
('RC2','NBA','In-Season Tournament / NBA Cup (point-diff tiebreaker)','2023-24','Favorites may run up score; effort up','reg01',['cup'],'yes','QO8/QO9','NULL: no favorite-cover or over effect'),
('RC3','NBA','Mid-season officiating shift (fewer fouls) after 2024 All-Star','Feb 2024','Post-ASG scoring dip -> unders if market lagged','reg02',['foul','scoring'],'yes','R1','NULL: post-ASG 2023-24 unders 51.2%; 2024-25 47.6% -> market adjusted'),
('RC4','NBA','Record 3PA volume / scoring swings 2024-25','2024-25','Totals lag scoring trend early season','reg03',['three','scoring'],'yes','R6','NULL: no early-season lag'),
('RC5','NBA','Coach challenge changes (second challenge if first successful)','2023-24','More reviews, slightly longer games; negligible totals','reg04',['challenge'],'no','-','UNTESTED (tiny expected effect)'),
('RC6','NBA','Play-in incentives / tanking (Utah 2025 "losing from ahead")','2020-21+','Late-season tank games: unders/dogs mispriced','reg05',['tank','play-in'],'partly','-','UNTESTED -> lane (late-season tank flags)'),
('RC7','NBA','2025-26/2026-27 rule changes (offensive foul emphasis, Sportico 2026)','2026-27','More offensive fouls called early 2026-27 (screens) -> fewer points?','qui03',['sportico','offensive'],'yes (2026-27 data)','-','UNTESTED; 2026-27 overs 48.1% YTD (descriptive)'),
('RC8','NFL','Dynamic kickoff','2024','Better field position -> overs early 2024 if unpriced','reg08',['dynamic','kickoff'],'yes','R2','NULL: weeks 1-6 2024 overs 51.6% (priced)'),
('RC9','NFL','Touchback to 35','2025','More scoring','reg09',['35','touchback'],'yes','R3','NULL: weeks 1-6 2025 overs 50.5%'),
('RC10','NFL','Hip-drop tackle ban','2024','Minor','reg10',['hip'],'no','-','UNTESTED'),
('RC11','NFL','Playoff-style OT in regular season','2025','Both teams possess -> more OT points -> overs in close games','reg11',['overtime'],'partly','-','UNTESTED (few OT games)'),
('RC12','NFL','4th-down / 2-pt aggression growth','2018-2026','Higher scoring variance; totals','reg12',['fourth','aggress'],'partly','-','UNTESTED'),
('RC13','NFL','Guardian caps','2024','Injuries','reg14',['guardian'],'no','-','UNTESTED'),
('RC14','NHL','Goalie equipment size changes','2024-25','More goals if unpriced','reg15',['goalie','equipment','pad'],'yes','R6','NULL (no early lag); NHL overs 48.7% in 2024-25'),
('RC15','NHL','3-on-3 OT tendencies','2015+','Totals with OT; puckline','reg16',['3-on-3','overtime'],'partly','-','UNTESTED'),
('RC16','NHL','Scoring rise 2023','2023-24','Overs early','reg17',['scoring'],'yes','R6','NULL'),
('RC17','CFB','Clock runs after first downs','2023','Fewer plays -> unders if unpriced','reg18',['clock'],'yes','R4','NULL: weeks 1-5 2023 unders 48.5%; matches UNLV/UWF papers (market slightly over-anticipated)'),
('RC18','CFB','2-minute warning added','2024','Slightly more late scoring','reg19',['two minute','2-minute'],'yes','R6','NULL (no lag)'),
('RC19','CFB','12-team playoff & bowl opt-outs','2024-25','Bowl games with opt-outs mispriced','reg20',['opt','playoff'],'partly','-','UNTESTED -> lane (bowl season Dec 2026)'),
('RC20','CFB','Transfer portal/NIL roster churn','2021+','Early-season ratings stale for high-churn teams','reg21',['portal'],'needs roster continuity','-','UNTESTED (data gap)'),
('RC21','CBB','Portal churn + rule tweaks','2021+','Early-season lines stale','reg23',['portal','transfer'],'partly','R6','NULL for generic early lag'),
('RC22','MLB','Pitch clock + shift ban + bigger bases','2023','More runs early 2023 if unpriced','reg24',['pitch clock'],'yes','R5','NULL: Apr-May 2023 overs 51.0% (partial data)'),
('RC23','MLB','Ghost runner permanent','2023','Extra-inning totals','reg26',['ghost','runner'],'partly','-','UNTESTED'),
('RC24','MLB','ABS challenge system','2026','Fewer missed strikes -> umpire-zone angles shrink; walks/K shift','reg27',['abs'],'yes once 2026 odds backfilled','-','UNTESTED directly; MLB 2026 unders 49.5% overall (n=2,321) -> totals not systematically off in ABS year 1'),
]
with open('REGIME_CHANGES.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['id','sport','change','date','expected_effect','source_url','testable','test_id','verdict'])
    for r in reg: w.writerow([r[0],r[1],r[2],r[3],r[4],src(r[5],r[6]),r[7],r[8],r[9]])
print(len(rows),len(reg))

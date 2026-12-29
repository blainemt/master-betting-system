import json,hashlib,datetime,os,shutil
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet');J=F/'jobs';W=J/'afl18_work'
I=J/'afl18_inputs';O=F/'outputs/afl18_unseen_sharpsoft_confirmation'
I.mkdir(exist_ok=True);O.mkdir(exist_ok=True)
p=I/'preregistration.json'
assert not p.exists(),'Preregistration already frozen'
plan=json.load(open(W/'fetch_plan.json'))
inv=json.load(open(W/'inventory.json'))
H=[
('P01','unseen','Total+Spread','overall','contemporaneous'),
('P02','unseen','Total+Spread','overall','next'),
('P03','unseen','Total+Spread','non_draftkings','next'),
('P04','unseen','Total','overall','next'),
('P05','pooled','Total+Spread','overall','next'),
('P06','pooled','Total+Spread','non_draftkings','next')]
books=['pinnacle','betonlineag','lowvig','draftkings','fanduel','betmgm','williamhill_us','betrivers','bovada','fanatics']
pre=dict(
 version='AFL-18',frozen_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
 research_only=True,max_game_date='2026-12-26',
 core_sports=['NBA','NFL','NHL','NCAAB','NCAAF','MLB'],shadow_sports=['NCAAB'],
 unseen_definition='NBA and NHL starting-year seasons 2021-22, 2022-23, 2023-24. The 2024-25 seasons were already present in the previous Odds API archive and AFL-17 and are excluded from unseen tests. MLB 2022-2026. Previously observed sport-dates and isolated MLB probe dates excluded.',
 pooled_definition='Disjoint union of new unseen bets and AFL-17 all_pregame clean bets for CORE5, 2020-2026, through 2026-12-26.',
 frozen_rule=dict(source='AFL-17 afl17_stage_sports.py and afl17_worker.py',selection='all_pregame|{overall,non_draftkings}|clean',
  sharp='Pinnacle primary; if no fresh Pinnacle quote, modal-line sharp consensus with median fair probability.',
  sharp_books=['pinnacle','circasports','circa','bookmaker','bookmakereu','betonlineag','lowvig'],
  selectable_soft_books=['draftkings','fanduel','betmgm','williamhill_us','caesars','fanatics','betrivers','espnbet'],
  bovada='As in AFL-17, Bovada contributes to closing consensus only; Bovada-only bets are exploratory.',
  line_lag='Favorable line difference >= 1.0 point.',
  edge='Sharp fair probability shifted to the soft line minus soft implied probability >= 0.03.',
  freshness='Soft and sharp market updates between 0 and 600 seconds before snapshot, and within 600 seconds of each other.',
  anomaly='Exclude edge > .15, soft overround < -.01 or > .15, absolute line difference / sigma > .35, soft quote differing from >=2 peer median by > .08, or Pinnacle differing from other sharp books by > .08.',
  dedup='First qualifying snapshot per game and market; within snapshot highest edge, then book ascending, then first side. Overall and non-DraftKings selected independently.',
  delayed='Same book and side at first subsequent game-market snapshot; fill only if fresh and pregame. No skipping unavailable snapshots and no requirement that the edge persist.',
  closing='Recorded near-close consensus, otherwise latest later pregame snapshot, using AFL-17 consensus and settlement.',
  stake='Flat $1 paper bets.'),
 primary_hypotheses=[dict(id=i,track='T1',description=f'{sc}|{mk}|{bk}|{ex}',scope=sc,market=mk,book=bk,execution=ex) for i,sc,mk,bk,ex in H],
 inference='Two-sided p-values; conservative p = max(game-clustered p, date-clustered p). BH and Bonferroni within primary family and across full AFL-18 ledger.',
 promotion='Preregistered primary, non-shadow core sport, >=30 games, >=5 dates, game and date clustered t>=3, BH q<=.05 and Bonferroni p<=.05 in both primary-6 and full ledger, positive net ROI, positive excluding single top payout. Pooled P05/P06 additionally require positive ROI on the unseen subset.',
 sampling=dict(slates=inv['selected_slates'],games=inv['selected_games'],requests=inv['requests'],expected_credits=inv['expected_credits'],
   hard_cap_credits=120000,bookmakers=books,markets=['spreads','totals'],
   cost_note='Ten bookmakers equal one region, costing 20 credits for two historical markets. Full us,eu regions cost 40 credits.',
   schedule='Only sport-dates with verified final scores and at least 3 graded games. Evenly spaced dates within each sport-season, independent of scores and odds. Anchor is the latest distinct start time at which at least 80% of slate games have not started. Early snapshot 7 hours before anchor, delayed +60 minutes, near-close 10 minutes before anchor.',
   fetch_plan_sha256=hashlib.sha256((W/'fetch_plan.json').read_bytes()).hexdigest()),
 bankroll=dict(initial_usd=100,flat_usd=1,kelly=[.25,.5],caps=[.02,.05],
   daily='All bets on a date are sized from start-of-day bankroll; if total stakes exceed bankroll, scale proportionally. Settle at end of date.',
   rollover='Daily equal-weight basket and first daily single; reinvest full proceeds, reset to $1 after a net losing day. Reset capital is tracked as external contributions.',
   parlay='First two distinct games at the same book and same signal time on a date; decimal odds multiplied. Push legs pay 1.',
   bootstrap='1000 date-block bootstrap paths per configuration.'),
 shards={'T1':'0-15','T2':'16-25','T3':'26-35'})
p.write_text(json.dumps(pre,indent=2))
os.chmod(p,0o444)
shutil.copy2(p,O/'preregistration.json')
print(hashlib.sha256(p.read_bytes()).hexdigest(),pre['frozen_at_utc'])

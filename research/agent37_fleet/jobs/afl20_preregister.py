import json,hashlib,datetime
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet');I=F/'jobs/afl20_inputs'
I.mkdir(exist_ok=True)
p=I/'preregistration.json'
assert not p.exists(),'Preregistration already frozen'
H=[
dict(id='P01',track='T1',policy='gate+leg1',description='Forward 265 tickets: frozen AFL-19 gate plus at most one ticket per Kalshi leg per placement date; incremental dollar savings versus the frozen gate.'),
dict(id='P02',track='T1',policy='gate+leg2+legs8',description='Forward 265 tickets: frozen AFL-19 gate plus at most two tickets per leg and at most eight legs per ticket; incremental dollar savings versus the frozen gate.'),
dict(id='P03',track='T1',policy='gate+leg2+mult50',description='Forward 265 tickets: frozen AFL-19 gate plus at most two tickets per leg and posted multiplier <=50x; incremental dollar savings versus the frozen gate.'),
dict(id='P04',track='T2',label='T2|forward|sb_consensus_fair|0.15-0.85|spread<=0.03|edge>=0.03|one_per_player_game',description='Forward CORE5 player props, ask 0.15-0.85, spread <=0.03, consensus fair minus all-in ask >=0.03; one bet per player-game.'),
dict(id='P05',track='T2',label='T2|forward|sharpest_available_fair|0.20-0.80|spread<=0.05|edge>=0.05|one_per_player_game',description='Forward CORE5 player props, ask 0.20-0.80, spread <=0.05, sharpest available fair minus all-in ask >=0.05; one bet per player-game.'),
dict(id='P06',track='T2',label='T2|forward|inverse|CORE5|sb_consensus_fair|gap>=0.03|one_per_player_game',description='Forward CORE5 player props with ask >=0.80: difference in bust rate between Kalshi ask minus consensus fair >=0.03 and other matched props.')]
for h in H:
 if h['track']=='T1':h['label']='T1|forward265|'+h['policy']
pre=dict(version='AFL-20',frozen_at_pt=datetime.datetime.now().astimezone().isoformat(),cutoff='2026-12-26',research_only=True,odds_api_credits=0,
 sports=['NBA','NFL','NHL','NCAAF','MLB'],shadow=['NCAAB'],primary_hypotheses=H,
 tickets=dict(
 gate='Exact saved AFL-19 enhanced whole-ticket decisions; no refitting.',
 order='Chronological placement time within Pacific placement date; ties broken by original staged order. Each policy is simulated once across all 574 tickets and the same decisions are evaluated in each cohort.',
 counting='Only earlier retained tickets consume exposure. A sensitivity test counts all earlier historical tickets.',
 leg='Specific leg = Kalshi ticker + side.',
 game='Canonical game grouping from AFL-19.',
 missing='Tickets with missing leg count, multiplier, or placement time are skipped only when the policy requires that field.',
 multiplier='Recorded posted multiplier, then recorded pre-fill joint ask, then archived RFQ posted multiplier, then reconstruction from recorded leg asks. No settlement outcome is used.',
 cohorts='All 574; exact AFL-19 forward 265 CORE5; exact AFL-19 Dec 26 cohort of tickets containing a Dec 26 game.',
 drawdown='Daily P&L by Pacific placement date. Worst-day reduction = retained worst daily P&L minus baseline worst daily P&L.'),
 props=dict(
 matching='Exact AFL-16 game, player, stat, and line matching; two-sided same-book, same-snapshot Over and Under prices.',
 causality='t_sb_prop <= t_kalshi_quote < canonical_tipoff_utc. Only canonical tipoffs are used.',
 fair='Proportional two-sided de-vigging. Latest observation per book, retaining books within 30 minutes of the latest available sportsbook snapshot. Consensus is the median. Sharpest available follows Pinnacle, Circa, Bookmaker, LowVig, BetOnline, then falls back to the minimum-vig book. Minimum-vig book has the smallest overround.',
 entry='First chronological quote satisfying each rule; deduplicate to one bet per player-game. All-contract diagnostic takes the first qualifying quote per ticker and side.',
 fees='Equal $1 stake per bet; all-in cost = ask + 0.07*ask*(1-ask); return = hit/cost - 1.',
 forward='Earliest 20% of distinct CORE5 dates are warm-up; later dates are forward, excluding games also present in warm-up.',
 inverse='First high-probability quote (ask >=0.80, spread <=0.05) per player-game, or per contract side for the diagnostic; compare flagged and unflagged realized bust rates.'),
 inference='Two-sided p-values; conservative p = max(game-clustered p, date-clustered p). BH and Bonferroni within the six primary hypotheses and across the full ledger.',
 promotion='Preregistered primary; non-shadow core sport; >=30 forward games; >=5 dates; game- and date-clustered t>=3; BH q<=0.05 and Bonferroni p<=0.05 in both primary and full families; positive net ROI or dollar savings; positive excluding top payout/ticket and largest single contribution; positive LODO.',
 limitation='All historical dates through 2026-12-26 were available to earlier batches; forward periods are retrospective, not an untouched prospective holdout.')
for n in ['props20.parquet','tickets20.parquet','ticket_legs20.parquet']:
 pre.setdefault('input_sha256',{})[n]=hashlib.sha256((I/n).read_bytes()).hexdigest()
p.write_text(json.dumps(pre,indent=2));p.chmod(0o444)
print('frozen',hashlib.sha256(p.read_bytes()).hexdigest())

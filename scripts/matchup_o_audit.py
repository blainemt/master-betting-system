"""Generate evidence-linked NHL table-stakes audit and data availability ledger."""
import json,sqlite3,hashlib
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'research/loop_runs/matchup_2026-10-30'
rows=[]
def add(item,level,status,file,needle,availability,result='Not newly tested; incumbent retained'):
    p=ROOT/file;lines=p.read_text().splitlines();matches=[i+1 for i,l in enumerate(lines) if needle.lower() in l.lower()]
    assert matches,(file,needle)
    rows.append(dict(input=item,level=level,status=status,evidence=f'{file}:{matches[0]}',evidence_text=lines[matches[0]-1].strip(),data_availability=availability,test_result=result))
core='models/v2/nhl/core.py';v3='models/v2/nhl/v3_features.py';daily='models/v2/nhl/predict_daily.py';cap='scripts/capture_gap_loop.py';prior='research/loop_runs/gap_register_2026-10-30/K_SUMMARY.md';form='research/loop_runs/form_audit_2026-10-30/A_SUMMARY.md';own='engine/matchup/nhl_o_features.py';pbp='engine/matchup/nhl_o_pbp.py'
box='Cached NHL native boxes/complete_stats; public api-web.nhle.com and api.nhle.com adapters exist; no paid calls'
raw='Cached public PBP/shifts; current observation is postgame history only; no historical pregame confirmation implied'
blocked='No timestamp-safe pregame covariate found in serving feature builders; capture required before outcome testing'
# basic
add('Player baseline shot/point production and season sample','basic','present-live',core,'shrunk_points',box)
add('Recent player production and TOI trend','basic','present-live',core,'(3,5,10,20)',box)
add('Position F/D and home/away','basic','present-live',core,"'defense':",box)
add('Pace of BOTH teams: shots for and against','basic','present-live',core,"('team',a),('opp',b)",box+'; shots are proxy, not true possession pace')
add('Team/opponent goal environment','basic','present-live',core,"('gf',3)",box)
add('Team and opponent B2B/rest','basic','present-live',core,"+'_b2b'",box)
add('Injury status and scratch gate','basic','present-live',daily,'prepare_daily', 'Existing injury_snapshot and injury gate; availability is not causal redistribution')
add('Player availability vs final-box participation censoring','basic','blocked-no-data',form,'untestable' if 'untestable' in (ROOT/form).read_text() else 'Missing timestamped',blocked)
add('Starter/bench role change translated to NHL line promotion/demotion','basic','blocked-no-data',prior,'forward lines / D pairs','Full line/D-pair source subscriber-only; past box TOI proxy is not announced role')
add('Implied team total: correct home spread sign','basic','present-research-only',own,'def implied_total','Game lines captured since Oct30; helper tested; no native retrospective event join used for feature scoring')
add('Home moneyline/spread/total posted-market environment','basic','present-research-only',prior,'NBA/NHL game lines','Read-only gap_capture/game_lines.sqlite3; source receipt timing and exact joins needed')
add('Travel distance and eastward time zones','basic','present-live',v3,"f['travel_km']",box+'; arena/previous-game approximation; not team itinerary')
add('Schedule density 3-in-4 and 4-in-6','basic','absent',core,"+'_b2b'",'Schedules/box dates cached; serving has rest/B2B but no 3-in-4/4-in-6 terms')
add('Altitude COL/UTA venue interaction','basic','absent',v3,'venue=team', 'Venue known; geographic travel code has COL/UTA coordinates but altitude exposure not modeled')
add('Minutes restriction after injury return','basic','blocked-no-data',daily,'prepare_daily',blocked+'; timestamped coach/reporter restrictions absent')
add('Load management/rest patterns and prior workload','basic','present-research-only',v3,'toi_chain_h',box+'; historical exposure known, future coach rest decision not known')
add('Coaching change/system change','basic','absent',core,'def feature',blocked+'; public announcement archive could supply dated events')
add('Motivation: revenge','basic','absent',core,'def feature',blocked+'; no subjective narrative coefficient invented')
add('Motivation: rivalry/division','basic','absent',core,'def feature','Schedule/team metadata could be derived free; no validated feature')
add('Motivation: standings/playoff incentives','basic','absent',core,'def feature','Public dated standings needed; current standings must not backfill old games')
add('Motivation: lookahead/trap spots','basic','absent',core,'def feature','Future known schedule derivable; no validated interaction')
add('Contract-year effect','basic','blocked-no-data',core,'def feature',blocked+'; contract terms/expiry history not cached')
add('New-team/trade effects','basic','present-research-only',v3,"hh[-1]['team']==team",'Prior team membership cached; peer pool changes, explicit transition adaptation missing')
# advanced
add('Opposing goalie shrunk save percentage history','advanced','present-research-only',v3,'goalie_prior_sv',box+'; daily predictor supplies goalie=None, so identity-specific feature is cold')
add('Confirmed starting goalie vs projected/backup','advanced','present-research-only',cap,"market='starting_goalie'",'Prospective public Rotowire goalie capture since Oct30; confirmed/projected labels preserved; not serving-wired')
add('Opposing goalie B2B/workload','advanced','blocked-no-data',daily,'goalie=None',blocked+'; prior goalie starts can be derived, future starter receipt missing historically')
add('Goalie goals saved above expected (GSAx)','super-advanced','blocked-no-data',v3,'goalie_prior_sv','Raw coordinates could support train-only xG research; no certified public GSAx archive cached; commercial feeds may be paid')
add('Opponent shots allowed by F vs D with shrink/time-decay','advanced','tested-failed',own,'shot=ratio','Native final boxes free/cached; O position_shots residual vs aggregate','position_shots')
add('Opponent points allowed by F vs D with shrink/time-decay','advanced','tested-failed',own,"point=ratio",box,'position_points')
add('Player vs opponent high/low shot-volume archetype','advanced','tested-failed',own,"arch='high'",box+'; archetype based strictly earlier per-minute rate','archetype_shots')
add('Rate × exposure × opponent-position interaction','super-advanced','tested-failed',own,'rate_exposure=shot',box+'; prior rate/TOI and opponent residual only','rate_exposure')
add('Finisher vs distributor opponent-position points interaction','super-advanced','tested-failed',own,'finisher_points=point',box+'; shrunk prior goals/points ratio','finisher_points')
add('TOI EV/PP/SH split role and missing split conservation','advanced','present-live',v3,'split_fallback',box+'; approved Wave E repair starts Oct31; not retested as new candidate')
add('PP1/PP2 inferred from prior peer PP TOI','advanced','present-live',v3,"f['pp1']",box+'; proxy does not confirm future unit')
add('Published PP1/PP2 membership with receipt','advanced','present-research-only',cap,"market='published_role'",'Free public projected PP memberships captured Oct30 onward; no historical issued sample')
add('Full forward line combinations and D pairs','advanced','blocked-no-data',prior,'forward lines / D pairs','Subscriber-only source detail; no bypass. Cached shifts describe past overlaps, not future assignment')
add('Lineup redistribution from announced teammate absence/on-off','advanced','tested-failed','models/lab/vacated.py','PROXY ASSUMPTION', 'Cached injury snapshots and historical box absences; prior generic increments failed; no repeat')
add('Home last-change opponent archetype interaction','advanced','tested-failed',own,"if name=='last_change'",box+'; away-only archetype proxy, not actual head-to-head shift match','last_change')
add('Home last-change actual line vs line matching','super-advanced','blocked-no-data',prior,'forward lines / D pairs',raw+'; next-game deployment requires projected line identities and opponent coach policy')
add('Usage/shot-rate vs defender quality','advanced','blocked-no-data',prior,'forward lines / D pairs',raw+'; no graded defender-quality model tied to projected assignment')
add('Opponent PK quality','advanced','absent',v3,'allowed=self.th',raw+'; public situation codes support PK outcomes, but serving uses overall opposition shots')
add('Opponent penalty taken/drawn rate','advanced','absent',v3,'allowed=self.th',raw+'; penalties available in PBP, no timestamp-safe referee/crew projection')
add('Referee crew foul/penalty/PP-call tendency','advanced','blocked-no-data',core,'def feature','No dated pregame crew assignment archive; past game reports possible free source; exact availability unverified')
add('Foul-trouble translated to PIM/ejection/suspension risk','advanced','absent',core,'def feature','NBA personal-foul disqualification N/A to NHL; relevant PIM/misconduct exposure not modeled')
add('Blowout/score differential vs player TOI','advanced','tested-failed',form,'No live promotion', 'Prior generic recipe failed; no future realized score is used')
add('Garbage time / score effects and empty-net exposure','advanced','absent',v3,'toi_chain_h',raw+'; historical score states available; prospective state mixture missing')
add('Empty-net goal / point scorer share','advanced','absent',core,'def feature',raw+'; EN state parse and deployment needed, no final goalie absence used pregame')
add('Shot quality/location: slot vs perimeter player × defense','super-advanced','tested-failed',pbp,"slot_archetype=",raw+'; coordinates |x|>=69 |y|<=20 definition predeclared, no fitted xG claim','slot_archetype')
add('Corsi attempts and on-target suppression by position','advanced','tested-failed',pbp,"attempt_suppression=",raw+'; all shot/miss/block/goal events; goalie identity independent','attempt_suppression')
add('Fenwick unblocked shot attempts','advanced','present-research-only',pbp,"typ not in",raw+'; parse types retained; no separate Fenwick candidate tested')
add('PP exposure player × opponent PP attempt share','super-advanced','tested-failed',pbp,"pp_context=",raw+'; realized historical PP-attempt proxy, not confirmed PP units or penalty rate','pp_context')
add('Assist opportunity from teammate shooting/finishing','advanced','absent',core,'def feature',raw+'; public assists/shots available but no teammate-quality-specific future line mixture')
add('Rebound opportunity analog: rebound shots/rebounds conceded','advanced','absent',pbp,'def extract',raw+'; PBP shot timing/location could define rebounds; NBA rebounding metric itself N/A')
add('Free throw rate / rim-three profile','advanced','absent',pbp,'def extract','NHL has no free throws/rim/3PT; analogous PP rate, slot/perimeter and rebound chances audited separately')
add('Line movement / steam from same native contract','advanced','present-research-only',prior,'Closing observations','Timestamped Kalshi/Dabble and new gap snapshots; not incrementally calibrated')
add('CLV at exact posted strike and side','advanced','present-research-only','models/pick_tracking.py','clv','RO pick_log/quotes; source-specific close definition and dedup required; no guarantee of historical closing receipt')
# super
add('Score/strength adjusted opponent possession defense','super-advanced','absent',pbp,'def extract',raw+'; current parser PP flag only; no future score conditioning')
add('Rush vs cycle/forecheck shot archetypes','super-advanced','blocked-no-data',pbp,'def extract','Tracking/puck-movement labels not cached; coordinates alone do not identify rush/cycle reliably')
add('Dangerous chance xG model and shooter finishing residual','super-advanced','absent',pbp,'def extract',raw+'; train-only public xG possible, need goalie-pull and score exclusions')
add('Defensive pair/center matchup × handedness','super-advanced','blocked-no-data',prior,'forward lines / D pairs','Past overlaps free via shifts; expected pair, handedness and player handedness archive not joined')
add('Shift overlap on/off with teammate/defender','super-advanced','present-research-only',prior,'forward lines / D pairs','32MB cached nhl_shifts; no complete next-game lineup/time receipts; no causal claim')
add('Zone starts/offensive deployment and faceoff possession','super-advanced','absent',pbp,'def extract',raw+'; faceoffs public; per-player on-ice shift join needed')
add('Rest × travel × altitude × role interaction','super-advanced','absent',v3,'venue=team','Constituents partly cached; no validated combined effect')
add('Goalie handedness/rebound control vs shooter archetype','super-advanced','blocked-no-data',daily,'goalie=None','No pregame identity-joined shot/rebound model or handedness receipts')
add('PP quarterback vs net-front/bumper specialist','super-advanced','blocked-no-data',cap,"market='published_role'",'Published unit membership is not within-unit role; shot/assist zones could research archetype with priors')
add('Player-specific injury return adaptation/load trajectory','super-advanced','blocked-no-data',daily,'prepare_daily',blocked+'; need dated injury start/return, restrictions, projected line')
add('Same-game and same-team dependence / nested ladders','super-advanced','tested-failed','research/loop_runs/gap_register_2026-10-30/H_SUMMARY.md','independence','Existing safeguards present; prior marginal/joint calibration failed; no joint EV certification')
add('Venue payout/rules and adjusted Dabble leg break-even','basic','present-live','engine/leg_floor.py','def ', 'LEG_FLOOR_GUARD preserved; policy guard not proof of 85% accuracy; exact adjusted payout remains unverified')
add('More and Less calibration separately by 60–70/70–85/85+','basic','tested-failed','scripts/matchup_o_replay.py',"tiers=[cell",'Real matched rows tested in O; tiers are actual probability memberships, not advertised guarantees','all_candidates')
add('Distribution overdispersion and zero-point event mass','advanced','present-live','models/v2/market/v3_common.py','class Distribution', 'Train-fitted NB count distribution; market-specific calibration still requires fresh results')
add('Exact pregame forecast numeric receipt/version parity','basic','present-research-only','research/loop_runs/form_audit_2026-10-30/E_SUMMARY.md','exact raw-distribution matches','E matched1735 rows; current reconstructed recipe not a complete immutable issued-probability archive')
add('As-of market/capture/PT cutoff and strictly prior fits','basic','present-research-only','scripts/matchup_o_replay.py','train_max_date<day','O asserts artifact cutoff and feature-asof; same-date/future outcome invariance tests pass')

# Existing research already covers several inputs absent from serving. Keep those
# distinctions explicit; these are not newly discovered live feature gaps.
updates={
 'Schedule density 3-in-4 and 4-in-6':('models/nhl_situ/features.py','three_in_four'),
 'Opponent PK quality':('models/nhl_r2/features.py',"('pk','pk_seconds')"),
 'Opponent penalty taken/drawn rate':('models/nhl_situ/features.py',"e20.up('pens_drawn'"),
 'Garbage time / score effects and empty-net exposure':('models/nhl_r2/granular.py',"'icf_state_exp'"),
 'Empty-net goal / point scorer share':('models/nhl_situ/features.py',"'en_gf'"),
 'Assist opportunity from teammate shooting/finishing':('models/nhl_r2/features.py',"linemate_{partner_pos}_{name}"),
 'Score/strength adjusted opponent possession defense':('models/nhl_r2/granular.py',"opp_dpair_ca_60"),
 'Zone starts/offensive deployment and faceoff possession':('models/nhl_r2/granular.py',"oz_start_share"),
 'Shift overlap on/off with teammate/defender':('models/nhl_r2/features.py',"for partner_pos"),
}
for r in rows:
 if r['input'] in updates:
  file,needle=updates[r['input']];lines=(ROOT/file).read_text().splitlines();hits=[i for i,l in enumerate(lines) if needle in l]
  if hits:
   r.update(status='present-research-only',evidence=f'{file}:{hits[0]+1}',evidence_text=lines[hits[0]].strip(),test_result='Existing R2/situ research, not serving. Prior NO-GO; not rerun as new generic increment. O candidates test fixed residual interactions against repaired incumbent.')
for r in rows:
 if r['input']=='Referee crew foul/penalty/PP-call tendency':
  r['data_availability']+=' Existing models/nhl_situ/features.py:91 computes research ref_rate from target report crew; no dated pregame crew receipt, so predictive as-of claim remains blocked.'
 if r['input']=='Schedule density 3-in-4 and 4-in-6':r['data_availability']+=' Existing research three_in_four is present; 4-in-6 remains absent. Neither is in serving v3.'
 if r['input']=='Opposing goalie B2B/workload':r['data_availability']+=' Existing models/nhl_situ/features.py:58 uses target-box CTK goalie identity for research; not valid confirmation.'
 if r['input']=='Corsi attempts and on-target suppression by position':r['status']='present-research-only'
add('Rink shot-count scorer bias / venue effect','advanced','present-research-only','models/nhl_r2/features.py',"x['rink_factor']",raw+'; historical research estimator, not serving')
add('Goalie saves: opponent shot exposure × shrunk save probability','advanced','blocked-no-data','models/registry.py',"if lg == \"nhl\" and market == \"player_shots_on_goal\"",'No saved/current certified goalie-save consumer in primary panel; identity-joined confirmed starter and pull/relief exposure required')
add('Standalone goals and assists probability consumers','basic','blocked-no-data','research/loop_runs/form_audit_2026-10-30/E_SUMMARY.md','Goals/assists/saves/blocks','Existing saved small cohorts not v3 exposure consumers; O does not pretend points adjustments apply to goals/assists')
add('Blocked shots: opponent attempt exposure × defender block role','advanced','blocked-no-data','research/loop_runs/form_audit_2026-10-30/E_SUMMARY.md','Goals/assists/saves/blocks',raw+'; no certified incumbent contract panel for this wave')
add('Faceoff volume/win rate and center deployment','advanced','present-research-only','models/nhl_situ/features.py',"fo_pct",raw+'; no dedicated faceoff prop consumer tested')
add('Scorekeeper/rink hit and block counting tendency','advanced','absent','models/nhl_r2/features.py',"rink_factor",raw+'; shot scorer bias research exists, hit/block scorer model absent')
add('Shootout/regulation-only settlement and overtime exposure','basic','present-research-only','models/nhl_r2/granular.py',"!='SO'",'R2 parser excludes shootouts; O PBP parser explicitly excludes SO with a regression test; rules-specific overtime contract receipt remains needed before promotion')

results={}
for p in ['O_RESULTS.json','O_PBP_RESULTS.json']:
    if (OUT/p).exists():results.update(json.loads((OUT/p).read_text())['candidates'])
for r in rows:
    key=r['test_result']
    if key in results:
        x=results[key]['pooled'];r['test_result']=json.dumps(dict(n=x['before']['n'],games=x['before'].get('games'),dates=x['before'].get('dates'),gain=x['gain'],decision='NOT PROMOTED'),separators=(',',':'))
    elif key=='all_candidates':r['test_result']='All nine candidates fail promotion or remain exploratory; see O_RESULTS.json / O_PBP_RESULTS.json and O_RELIABILITY.md'
counts=Counter(r['status'] for r in rows)
(OUT/'O_AUDIT.json').write_text(json.dumps(dict(sport='NHL',wave='O',rows=rows,status_counts=counts),indent=2))
text='# NHL table-stakes audit — Wave O\n\nOne row per input, grouped by level. Present means implemented, not proven useful. Absent means absent from the reviewed serving feature builders, not that nobody has ever researched it. Rows that are basketball-specific are translated explicitly rather than pretending NHL has free throws. Source availability is based on cached receipts/adapters, not new provider promises.\n\n'
for level in ['basic','advanced','super-advanced']:
    text+=f'## {level}\n\n| Input | Status | file:line evidence | Data availability | Test result |\n|---|---|---|---|---|\n'
    for r in rows:
        if r['level']==level:text+='| '+' | '.join(str(r[k]).replace('|','/') for k in ['input','status','evidence','data_availability','test_result'])+' |\n'
(OUT/'O_AUDIT.md').write_text(text)
print(len(rows),'audit inputs',dict(counts))

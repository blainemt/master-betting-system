"""Independently verify the selected review files and write their honest report."""
from pathlib import Path
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from collections import Counter
import gzip
import hashlib
import json
import math
import re
import sys
sys.dont_write_bytecode=True
ROOT=Path('/workspace/master-betting');sys.path.insert(0,str(ROOT))
from models.sport_priors.team_scores import score_samples,masses,calibrated_masses
from research.codex_nov4_safe.build_safe import exposures_ok
from research.codex_nov4_kalshi.score import canon
BASE=ROOT/'research/codex_nov4_safe';DEST=ROOT/'research/live_snipe/nov4';PT=ZoneInfo('America/Los_Angeles')
def read(p):return json.loads(p.read_text())
def dt(s):return datetime.fromisoformat(s.replace('Z','+00:00'))
def save(p,d):p.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')
def main():
    now=datetime.now(timezone.utc);selection=read(BASE/'selection.json');inputs=read(BASE/'model_inputs.json')
    col=read(BASE/'capture/final_collection.json')['multivariate_contract'];assoc={e['ticker']:e for e in col['associated_events']}
    markets={m['ticker']:m for m in read(BASE/'capture/final_markets.json')}
    forecasts=read(BASE/'game_model_forecasts.json');a=inputs['research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json']
    games={};names={};public={}
    for sport in ('nba','nhl'):
        capture=read(BASE/f'capture/espn_{sport}.json');public[sport]=capture
        for g in capture['payload']['events']:
            games[sport,g['id']]=g
            for c in g['competitions'][0]['competitors']:names[canon(c['team']['abbreviation'])]=c['team']['displayName']
    docs={t:read(DEST/f'chosen_{t}.json') for t in ('SAFE30','SAFE50')};required={'ticker','event','price','ask_now','p','player','team','leg','game','start_utc'}
    selected=set();summaries={}
    for tag,d in docs.items():
        L=d['legs'];assert len(L)>=col['size_min'];assert len({r['ticker'] for r in L})==len(L)
        assert [r['start_utc'] for r in L]==sorted(r['start_utc'] for r in L)
        for game in {r['game'] for r in L}:assert exposures_ok([r for r in L if r['game']==game])
        for e,n in Counter(r['event'] for r in L).items():
            assert e in assoc
            cap=assoc[e].get('size_max',0)
            if cap:assert n<=cap
        for r in L:
            assert required<=r.keys();m=markets[r['ticker']];selected.add(r['ticker'])
            assert m['status']=='active' and m['event_ticker']==r['event']
            assert r['price']==r['ask_now']==float(m['yes_ask_dollars'])
            assert .85<=r['p']<=1 and 0<r['price']<=r['p'] and r['p']-r['price']<=.15+1e-12
            assert float(m.get('yes_ask_size_fp')or 0)>=1
            assert re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z',r['start_utc'])
            g=games[r['sport'],r['event_id']]
            assert dt(r['start_utc'])==dt(g['date'])>=now+timedelta(minutes=45)
            assert dt(r['start_utc']).astimezone(PT).date().isoformat()=='2026-11-04'
            assert g['status']['type']['state']=='pre'
            # These alternatives cannot acquire an unmodelled prop dependency.
            assert r['kind']!='PROP'
            sides={canon(c['team']['abbreviation']):c['homeAway'] for c in g['competitions'][0]['competitors']}
            f=forecasts[r['sport']+':'+r['event_id']];artifact=a[r['sport']]
            sim=score_samples([f['home_mean'],f['away_mean']],artifact);kind=r['kind']
            kwargs=dict(selection='over' if kind in ('TOTAL','TEAM_TOTAL') else sides[r['team']])
            if kind=='TEAM_TOTAL':kwargs['team']=sides[r['team']]
            line=float(m.get('floor_strike')or 0)
            raw=masses(sim,kind,-line if kind=='SPREAD' else line,**kwargs)
            p=calibrated_masses(raw,artifact['calibrators'][kind])['win']
            assert math.isclose(r['p'],p,abs_tol=1e-12)
        assert math.isclose(d['prod_ask'],math.prod(r['price'] for r in L),rel_tol=1e-12)
        stat=selection['tickets'][tag]
        assert math.isclose(stat['posted_multiplier'],1/d['prod_ask'],rel_tol=1e-12)
        assert stat['nominal_range_met']==(stat['nominal_range'][0]<=1/d['prod_ask']<=stat['nominal_range'][1])
        summaries[tag]=dict(legs=len(L),posted_multiplier=1/d['prod_ask'],min_p=min(r['p'] for r in L),
             min_minutes_to_start=min((dt(r['start_utc'])-now).total_seconds()/60 for r in L),
             ticket_sha256=hashlib.sha256((DEST/f'chosen_{tag}.json').read_bytes()).hexdigest())
    receipts=read(BASE/'capture/final_receipts.json')
    assert all(r['method']=='GET' and r['status']==200 for r in receipts)
    assert all('event_ticker=' in r['path'] and ',' not in r['path'].split('event_ticker=')[1].split('&')[0] for r in receipts if '/markets?' in r['path'])
    baseline=read(BASE/'protected_before.json');changed=[]
    for path,h in baseline.items():
        p=ROOT/path
        if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=h:changed.append(path)
    model_changes=[p for p,h in read(BASE/'model_hashes.json').items() if hashlib.sha256((ROOT/p).read_bytes()).hexdigest()!=h]
    assert not model_changes,model_changes
    validation=dict(validated_at=now.isoformat(),status='PASS_LEG_AND_SCHEMA_CHECKS',tickets=summaries,
       mixed_prop_requirement_met=False,all_nominal_payout_targets_met=all(s['nominal_range_met'] for s in selection['tickets'].values()),
       requests=len(receipts),all_requests_get=True,protected_paths_compared=len(baseline),concurrent_protected_changes=changed,
       model_input_changes=model_changes,earliest_quote=min(markets[t]['_capture_utc'] for t in selected),
       latest_quote=max(markets[t]['_capture_utc'] for t in selected))
    save(BASE/'validation.json',validation)
    save(BASE/'selected_market_evidence.json',dict(collection=col,markets=[markets[t] for t in sorted(selected)],receipts=receipts))
    bundle=dict(inputs=inputs,forecasts=forecasts,schedules=read(BASE/'schedules.json'),public=public,
        calibration_hashes=read(BASE/'model_hashes.json'),all_markets=list(markets.values()),collection=col)
    with gzip.open(BASE/'evidence_bundle.json.gz','wt') as f:json.dump(bundle,f,separators=(',',':'),allow_nan=False)
    cal=inputs['data/iteration/cal_blend_v1.json']
    lines=['# Nov 4 SAFE30 / SAFE50 review','',
      f'Validated {now.astimezone(PT).strftime("%B %-d, %Y, %-I:%M:%S %p PT")}. **Game-line alternatives only: the requested mixed NBA/NHL prop tickets are infeasible at the retained calibrated 85% floor and current asks.** No threshold was lowered. SAFE50 is below its requested nominal 50–70x band if flagged below.','',
      '| File | Legs / games | Posted multiplier | Independent marginal-model hit | Same-game dependence scenario | Nominal band met |',
      '|---|---:|---:|---:|---:|---|']
    for tag,s in selection['tickets'].items():
        lines.append(f'| [{tag}](../live_snipe/nov4/chosen_{tag}.json) | {s["legs"]} / {s["games"]} | {s["posted_multiplier"]:.2f}x | {s["independent_model_hit"]:.2%} | {s["residual_copula_scenario_hit"]:.2%} | {"yes" if s["nominal_range_met"] else "NO — closest admissible alternative"} |')
    lines += ['',f'Exact overlap: **{selection["shared_exact_legs"]} legs**. All selected probabilities are at least 85%, every ask is at most its calibrated model probability, and no game contains more than three legs. The largest feasible posted product under the documented screening and dependence rules is **{selection["maximum_posted_under_rules"]:.2f}x**. These alternatives are not a completed mixed-prop request.','',
      'Posted multiplier means `1 / product(YES asks)`, before fees. It is not a firm maker combo quote. No combination was created and no RFQ, order or acceptance was sent. A maker discount can put the executable multiplier materially below the posted product.','',
      '## Calibration and missing prop coverage','',
      f'Props were repriced at exact Kalshi floor strikes from the production NBA/NHL PMFs, then calibrated with the model-only Platt coefficients fitted {cal["fitted_at"]}. No ask, sportsbook implied probability or market blend enters p. Raw NBA 85% maps to {__import__("research.codex_nov4_kalshi.score",fromlist=["calibrate"]).calibrate(.85,cal["platt"]["over|nba"]):.2%}; retaining raw numbers would violate the requested correction for overconfidence. The blended forward gate does not independently certify the model-only branch.','',
      'The refreshed collection contains no NHL SOG event for this slate; NHL points do not clear the calibrated floor. The available NBA point ladder begins at 10+, rather than 4+. Low rebound/assist rungs were inspected, including protected variants; none passes both calibrated p ≥85% and ask ≤p. `prop_audit.json` records the high-probability exclusions and their actual asks. No lower-quality player was added to reach a payout target.','',
      'The November 3 restricted rebound finding (160/165, 97.0%) concerns in-game starters on court, one or two rebounds still needed, controlled margin/fouls and remaining time. It does not transfer to pregame 2+ rebound probabilities. There are no player legs here, so no starter at blowout risk is admitted. Unsupported CBB/CFB, partial-game models and synthetic NHL SOG contracts are excluded.','',
      'Game p uses the existing `joint-team-scores-recovery-v1` model and frozen 2024-season monotone CDF calibration, with game features strictly before Nov 4. The exact market threshold is recomputed independently in validation. These game-line artifacts are **research_only**: selected easy-tail team totals lack adequate current Kalshi out-of-sample trading validation, and the model does not explicitly model today’s player availability. High numerical p is not demonstrated safety or a proven edge.','',
      '## Dependence and overlap','',
      'The selection permits at most one rung per team total, no ML plus its nested winning spread, and no full-game total together with either team total. Positive same-game binary correlation above 0.35 is rejected using a deterministic residual-copula scenario. Opposing-team totals share pace but have distinct scoring exposure. A three-leg group, where present, is explicitly listed below.','',
      'The independent hit chance multiplies marginal p values. The dependence scenario retains paired historical home/away residuals, jitters integer ties, and rank-transforms each outcome to preserve its calibrated marginal p; it then multiplies game-level joint hits across games. This is a scenario, not a separately validated joint calibration. Shared model errors and across-game dependence remain. The dependence-free lower bound across the entire ticket is zero.','']
    for tag,d in docs.items():
        s=selection['tickets'][tag]
        lines += [f'## {tag}: {s["posted_multiplier"]:.2f}x posted','',
          f'Minimum p {s["min_p"]:.2%}; {s["above88"]}/{s["legs"]} legs at 88%+. Independent hit chance {s["independent_model_hit"]:.2%}; residual dependence scenario {s["residual_copula_scenario_hit"]:.2%}. Within-game Fréchet bounds, assuming games independent: {s["same_game_dependence_lower_assuming_independent_games"]:.2%}–{s["same_game_dependence_upper_assuming_independent_games"]:.2%}.','']
        for game in sorted({(r['start_utc'],r['game']) for r in d['legs']}):
            rr=[r for r in d['legs'] if (r['start_utc'],r['game'])==game]
            lines += [f'### {dt(game[0]).astimezone(PT).strftime("%-I:%M %p PT")} — {game[1]}','',
                '| Team(s) | YES leg | Calibrated p | Current ask | Edge | Ticker |',
                '|---|---|---:|---:|---:|---|']
            for r in rr:
                teams=' / '.join(names.get(t,t) for t in r['team'].split('/'))
                lines.append(f'| {teams} ({r["team"]}) | {r["leg"]} | {r["p"]:.2%} | {r["price"]:.2%} | {100*(r["p"]-r["price"]):.2f} pp | `{r["ticker"]}` |')
            lines.append('')
    lines += ['## Evidence and boundaries','',
      f'Final YES asks were captured {dt(validation["earliest_quote"]).astimezone(PT).strftime("%-I:%M:%S %p")}–{dt(validation["latest_quote"]).astimezone(PT).strftime("%-I:%M:%S %p PT")}. ESPN independently verifies the exact UTC starts, pregame status and Nov 4 Pacific date. Every leg exceeds the 45-minute gate at validation; the earliest start is 4:00 PM PT (2026-11-05T00:00:00Z). Recheck current asks and the time gate before manual use.','',
      '- [NBA official ESPN feed](https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261104&limit=1000) and [NHL feed](https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates=20261104&limit=1000). Timestamped direct captures succeeded. The Firecrawl cross-check failed for insufficient credits; web-tool access to these JSON endpoints also failed. Neither failure was treated as verification.',
      '- `selected_market_evidence.json` contains the selected full market payloads, collection eligibility and final GET receipts. `evidence_bundle.json.gz` retains all refreshed markets, model inputs, model hashes, forecasts and ESPN schedules. `prop_audit.json`, `selection.json` and `validation.json` expose exclusions, assumptions and any unmet requirement.',
      f'- All {len(receipts)} final Kalshi calls were GET; each market query used a single event_ticker. Collection and explicit positive per-event caps passed. Market creation and executable maker acceptance remain untested.',
      f'- Protected audit compared {len(baseline)} existing files and observed {len(changed)} concurrent differences, listed in validation. This task wrote only its own research files and the two requested new ticket JSONs. No protected file was restored, staged or edited. No deletion, bet, push, server restart or recorder restart occurred.',
      '- The run exceeded the requested 35-minute time box; this is disclosed rather than claimed as an on-time completion.',
      '', 'Reproduce with `python3 -B research/codex_nov4_safe/refresh_safe.py`, `python3 -B research/codex_nov4_safe/score_safe.py`, `OPENBLAS_NUM_THREADS=1 python3 -B research/codex_nov4_safe/build_safe.py`, then `python3 -B research/codex_nov4_safe/validate_report.py`. These write review artifacts only.']
    (BASE/'REPORT.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(validation,indent=2))
if __name__=='__main__':main()

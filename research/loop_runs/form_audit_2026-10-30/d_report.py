"""Primary-season reporting for Wave D; no live/source-history mutations."""
import csv,json,sys
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[3];RUN=Path(__file__).resolve().parent
sys.path.insert(0,str(RUN))
import d_audit as a

def main():
 all_result=json.loads((RUN/'D_RESULTS.json').read_text());pred=pd.DataFrame(json.loads((RUN/'D_PREDICTIONS.json').read_text()))
 # Independent provenance restriction fixed before candidate results were inspected.
 pred=pred[pred.date.ge('2025-07-01')].copy()
 primary={};rows=[];reliability=[]
 for stat,entry in all_result.items():
  primary[stat]=dict(reference=entry['reference'],incumbent_certified=False,features={})
  for feature in a.FEATURES:
   d=pred[pred.stat.eq(stat)&pred.feature.eq(feature)].copy()
   if d.empty:
    primary[stat]['features'][feature]=dict(n=0,games=0,dates=0,status='no affected eligible primary-season contracts',promoted=False,incumbent_certified=False)
    rows.append(f'| {stat} / {feature} | 0 / 0 / 0 | unavailable | unavailable | unavailable | unavailable | unavailable | No promotion |')
    continue
   assert (d.train_max_date<d.date).all()
   m=a.metrics(d);primary[stat]['features'][feature]=m
   more=m['sides']['More'];less=m['sides']['Less']
   def gain(name):return f"{more[name]:+.8f} [{more[name+'_ci'][0]:+.8f}, {more[name+'_ci'][1]:+.8f}]"
   def hit(s):return f"{100*s['top20_before']:.3f}% → {100*s['top20_after']:.3f}% (ΔCI {100*s['top20_gain_ci'][0]:+.3f}, {100*s['top20_gain_ci'][1]:+.3f}pp)"
   rows.append(f"| {stat} / {feature} | {m['n']} / {m['games']} / {m['dates']} | {gain('brier_gain')} | {gain('logloss_gain')} | {more['reliability_before']['ece']:.6f} → {more['reliability_after']['ece']:.6f} | {hit(more)} | {hit(less)} | No promotion |")
   for side,s in m['sides'].items():
    for phase in ['before','after']:
     for b in s['reliability_'+phase]['deciles']:
      reliability.append(dict(stat=stat,feature=feature,side=side,phase=phase,**b))
 a.dump('D_PRIMARY_RESULTS.json',primary)
 with (RUN/'D_RELIABILITY.csv').open('w') as f:
  w=csv.DictWriter(f,fieldnames=['stat','feature','side','phase','decile','n','predicted','hit']);w.writeheader();w.writerows(reliability)
 inventory=json.loads((RUN/'D_INVENTORY.json').read_text());coverage=json.loads((RUN/'D_COVERAGE.json').read_text())
 saved=pd.DataFrame(json.loads((RUN/'D_SAVED_FORECASTS.json').read_text()));saved_metrics={}
 for (market,side),d in saved.groupby(['market','side']):
  import numpy as np
  y=d.y.to_numpy(float);p=d.p.to_numpy(float)
  saved_metrics[market+'|'+side]=dict(n=len(d),games=d.event_id.nunique(),dates=sorted(d.date.unique()),brier=float(np.mean((y-p)**2)),logloss=float(np.mean(-y*np.log(p)-(1-y)*np.log(1-p))),hit=float(y.mean()),reliability=a.reliability(y,p))
 a.dump('D_SAVED_METRICS.json',saved_metrics)
 summary='''# Wave D — NFL then CFB table-stakes audit, 2026-10-30 PT

**NO PROMOTION.** Eight independently specified NFL increments were implemented as offline diagnostics. Current-incumbent OOS gains remain unavailable: the saved pregame history contains only 120 distinct graded Model contracts across two NFL games / two PT dates (Oct22/29), and zero CFB rows. No feature has the required earlier-game training cohort against certified current-served forecasts. No live model, selection rule, kill switch, changelog or existing list was changed.

The larger table below is **retained chosen-family raw OOF research reference → candidate**, not current live incumbent → candidate. It cannot authorize promotion even where both intervals improve. Original family selection used pre-2025 CV, so primary reporting is restricted to the 2025 NFL season (dates >=2025-07-01); Jan2025 belongs to 2024 CV and is excluded. All-date auxiliary results are retained for transparency. The offset fits use only strictly earlier PT dates with a three-day embargo. Family/architecture reused holdouts, current daily signal/vacated adjustments, export quantization and downstream calibration lack complete historical replay. These are material provenance limitations, not statistical passes.

Fixed protocol and outcome-independent provenance amendment: `D_PREREG.md`. Fixed parameters: season-reset L3/L5 shrunk contrasts n/(n+5), defense 50 exposure pseudo count, logistic-offset ridge L2=20 without intercept, max correction ±0.5 logits, probability bounds .001/.999, min100 earlier contracts/20 earlier games, weekly refits with 3-day embargo. No parameter/recipe choice uses a test outcome. 5,000 paired event(game)-clustered percentile bootstrap draws, seed10302026, 95% marginal CIs, positive gain = reduced loss. The same formulas and standards apply to both directions. More/Less are two views of the same nonpush contract, never independent sample expansion. Intervals condition on fitted forecasts; no multiple-testing guarantee or execution-profit claim.

## Per-feature primary diagnostic results

All metrics are on the affected cohort (absolute change >1e-12). Each row's n/games/dates counts unique contracts, not doubled sides. Brier/LL gains are identical for complementary More/Less at these half-point strikes. ECE shown for More; both directions' exact before/after reliability deciles and ECE are in D_PRIMARY_RESULTS.json and D_RELIABILITY.csv. Top20 is per PT date and per side within the affected diagnostic cohort, with event-clustered paired CI on the realized hit-rate change; it is not a complete live admission/board replay.

| Market / feature | n / games / dates | Brier gain [95% CI] | Log-loss gain [95% CI] | ECE before → after | More top20 hit before → after [change CI] | Less top20 hit before → after [change CI] | Decision |
|---|---:|---|---|---|---|---|---|
'''+ '\n'.join(rows)+'''

For fixed contracts, realized hit rates are unchanged by probability adjustment. D_PRIMARY_RESULTS.json records fixed-hit before/after separately for More/Less, all loss levels and deltas, CI bounds, exact date ranges and reliability. Unaffected/no-data cells have unavailable metrics; they are not zero-gain successes. D_PREDICTIONS.json preserves per-row forecasts and training maximum dates. D_RESULTS.json is the all-date auxiliary diagnostic and includes the invalid-for-family-selection 2024 test period; use D_PRIMARY_RESULTS.json for the table above.

## Missing / previously failed features — no promotion

- Teammate injury/WR1-out redistribution: already a live vacated adjustment; no timestamp-certified historical injury/publication and adjustment replay. Prior situational family had 0/207 survivors, including injury/context; no identical recipe rerun. Eligible new test n/games/dates=0/0/0, Brier/LL CIs, ECE, hit comparisons unavailable.
- Actual routes: unavailable in cached round2 feature panel; snap×dropback proxy is already used live and is not measured route participation. n/games/dates=0/0/0 for actual-route test; metrics unavailable.
- Game total/spread/implied total: existing live inputs, but historical nflverse closing values lack capture-time provenance. Previous round2 had 0/22 survivors. No hindsight line substitution. New timing-certified test n/games/dates=0/0/0, metrics unavailable.
- Weather/roof: no issued-before-capture wind, precipitation, temperature or roof-status receipts. Realized weather/modern archive observations cannot certify a pregame forecast. Old T-WIND +4.9% ROI on 242 bets, p=.22, 2025+ -9.4%, was a failed realized-weather proxy; not repeated. New valid weather cohort n/games/dates=0/0/0, metrics unavailable.
- Travel: previous factor study had no survivor across its 207 tests; clock rush proxy +11.4% on 156 contracts / 56 games, p=.050, did not survive family adjustment. No retuned itinerary/clock recipe. Rest is tested separately above; actual team itineraries unavailable.
- Current QB change: final actual starter in games CSV is hindsight, and prior-game QB experience is a different already studied feature. No pregame announcement receipts: n/games/dates=0/0/0, metrics unavailable.
- Passing-yard/TD props: weekly outcomes exist, but retained historical exact-contract cache has zero passing/TD markets. Saved current-history passing rows are descriptive only (two games total). No pseudo-lines or synthetic TD rows. Valid incremental test cohort n/games/dates=0/0/0, metrics unavailable.
- 2026 movers: no new 2026 exact-strike OOF contract panel; saved live forecasts have two games. Historical new-team diagnostic is reported explicitly above; no 2026-mover validation claimed. Its indicator has no effective variation in the retained eligible cohort because the incumbent requires three same-team prior appearances; zero affected rows is not evidence that trades do not matter.

## CFB — same standard, missing model and validation panel

No native CFB prop model, CFB daily payload, graded CFB event in master or CFB historical prop market exists in these sources. CFB third-party game boards under outside_models and an assumed 16-point margin SD do not constitute a calibrated prop model. This is not a validated market-copy baseline either. No honest calibrated baseline can be validated from these inputs. Each requested CFB feature (form, participation, injury usage, defense, game script, weather, rest/travel, home, transfer, QB) has n/games/dates=0/0/0; OOS Brier/log-loss gains/CIs, before/after ECE/decile reliability and topN hit-rate comparisons are unavailable. None promoted.

To unblock: retain multi-season exact player/game identities and actual prop outcomes, exact lines and both sides' pregame forecasts/quote timestamps, dated roster/transfer/QB/injury evidence, and publication-time-safe game-line/weather forecasts. Outcome-only logs cannot create missing historical strikes or current-incumbent predictions. CFB weather and game-script priority remains explicit once those inputs exist.

## History and prior-art audit

D_PRIOR.txt contains the required search across NEGATIVE_RESULTS, CHANGELOG and all prior loop summaries. Previous projection-v4 NFL gains vs market were receptions LL -0.04429 [-0.06530,-0.02327], receiving yards -0.02572 [-0.04639,-0.00505], rushing yards -0.07680 [-0.12706,-0.02655], all failures; those recipes were not revived. This wave pivots to fixed model-error increments against retained selected-family raw probabilities. No claim the earlier measured dead ends were flawed. Legacy models/nfl.py already uses L3/L8; it is not the current list model. D_PATH_AUDIT.md traces current paths and every requested gap.

D_COVERAGE.json inventories all data/*.db schemas (all opened URI mode=ro), 41,038 historical graded exact contracts, projection_v4, accuracy, legacy backtest, factor results, prediction payloads and iteration-ledger candidates. The full prior-season weekly/snap logs enter strictly lagged features. Oct29 final has 232 NFL board contracts / one game / 215 binary rows, overlapping source snapshots/pick_log; it is not extra independent history. D_SAVED_FORECASTS.json inventories all available graded pregame saved Model records from pick_log and immutable snapshots; D_SAVED_METRICS.json gives descriptive archived raw-model reliability and loss by market/side. Model versions vary and these are not certified current-incumbent OOS results. A minimum of 20 earlier games cannot be met on either current-history date.

## Validation and constraints

Research implementation has unit tests for training-only offset use, bounded corrections, constant-feature identity, within-game bootstrap cancellation and decile boundaries. Full-suite final result is appended below. No DB, frozen list, real bet record, Oct30 live_snipe workspace, routine/cron or running service was modified. No network, paid API, orders/RFQs/authenticated calls, process restart/kill, commit or push. NEGATIVE_RESULTS receives dated append-only entries; no PROMOTED changelog line is appropriate.

## Exact files changed

See D_FILES_CHANGED.txt (only Wave D created/modified files), also embedded below after validation. Existing concurrent changes remain outside this manifest.
'''
 (RUN/'D_SUMMARY.md').write_text(summary)
 print('primary reporting complete',len(pred),'affected feature-contract observations')
if __name__=='__main__':main()

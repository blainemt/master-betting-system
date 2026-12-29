import json
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'research/loop_runs/matchup_2026-10-30'

def selections(df,name):
    out={}
    for n in (5,10,20):
        chosen=[]
        for col in ('incumbent',name):
            ix=df.sort_values([col,'gid','pid','line'],ascending=[False,True,True,True],kind='stable').groupby('date',sort=True).head(n).index
            chosen.append(df.loc[ix])
        ids=sorted(set(chosen[0].gid)|set(chosen[1].gid));idx={g:i for i,g in enumerate(ids)};v=np.zeros((len(ids),4))
        for j,z in enumerate(chosen):
            for g,a in z.groupby('gid'):v[idx[g],2*j]=a.y.sum();v[idx[g],2*j+1]=len(a)
        rng=np.random.default_rng(103015);boots=[]
        for _ in range(50):
            b=rng.integers(0,len(ids),(100,len(ids)));a=v[b].sum(1);ok=(a[:,1]>0)&(a[:,3]>0);boots.extend((a[ok,2]/a[ok,3]-a[ok,0]/a[ok,1]).tolist())
        out[str(n)]=dict(n_before=len(chosen[0]),n_after=len(chosen[1]),hit_before=float(chosen[0].y.mean()),hit_after=float(chosen[1].y.mean()),delta_ci95=np.quantile(boots,[.025,.975]).tolist())
    return out

def fmt(v):return 'NA' if v is None else f'{v:.6f}'
def gainfmt(g):return f"{g['gain']:+.6f} [{g['ci95'][0]:+.6f}, {g['ci95'][1]:+.6f}]"
def tierfmt(m):return '; '.join(f"{int(t['lo']*100)}–{min(100,int(t['hi']*100))}: {t['n']} / {fmt(t['hit'])}" for t in m['tiers'])

def main():
    combined={};selectors={};reliability='# NHL More/Less reliability — Wave O\n\nEach cell uses probability membership at that stage. Changes in tier hit rate can reflect reassignment, not a changed outcome. Empty tier hit/pred is NA. More=over; Less=under. Deciles report both stages, including empty bins.\n\n'
    for result,preds in [('O_RESULTS.json','O_PREDICTIONS.json'),('O_PBP_RESULTS.json','O_PBP_PREDICTIONS.json')]:
        data=json.load(open(OUT/result));df=pd.read_json(OUT/preds,convert_dates=False)
        for name,res in data['candidates'].items():
            a=df[abs(df[name]-df.incumbent)>1e-10];selectors[name]=selections(a,name)
            combined[name]=res
            for side in ('over','under'):
                b,c=res[side]['before'],res[side]['after'];reliability+=f"## {name} / {'More' if side=='over' else 'Less'}\n\nECE {fmt(b['ece'])} → {fmt(c['ece'])}.\n\nTiers (n / hit): before {tierfmt(b)}; after {tierfmt(c)}.\n\n| Decile | Before n / pred / hit | After n / pred / hit |\n|---|---|---|\n"
                for u,v in zip(b['deciles'],c['deciles']):reliability+=f"| {u['lo']:.1f}–{u['hi']:.1f} | {u['n']} / {fmt(u['pred'])} / {fmt(u['hit'])} | {v['n']} / {fmt(v['pred'])} / {fmt(v['hit'])} |\n"
                reliability+='\n'
    (OUT/'O_SELECTOR_RESULTS.json').write_text(json.dumps(selectors,indent=2))
    (OUT/'O_RELIABILITY.md').write_text(reliability)
    table='| Item | n rows / games / PT dates | Brier gain CI95 | LL gain CI95 | ECE More before→after / Less before→after | Hit by tier before→after (n/hit) | Decision |\n|---|---|---|---|---|---|---|\n'
    for name,res in combined.items():
        pooled=res['pooled'];b=pooled['before'];g=pooled['gain'];more=res['over'];less=res['under']
        e=f"{fmt(more['before']['ece'])}→{fmt(more['after']['ece'])} / {fmt(less['before']['ece'])}→{fmt(less['after']['ece'])}"
        tiers='More: '+tierfmt(more['before'])+' → '+tierfmt(more['after'])+'; Less: '+tierfmt(less['before'])+' → '+tierfmt(less['after'])
        passed=all(g[k]['ci95'][0]>0 for k in ('brier','ll'))
        decision='Useful loss-screen pass; unpromoted' if passed else 'FAILED; OFF'
        table+=f"| {name} | {b['n']} / {b['games']} / {b['dates']} | {gainfmt(g['brier'])} | {gainfmt(g['ll'])} | {e} | {tiers} | {decision} |\n"
    summary='''# Wave O — NHL granular matchup layer

No live probability, selection or list changes. Built and tested **nine** distinct granular candidates; all NHL_MATCHUP_O_* switches stay DEFAULT OFF and are not called by production. Injury gate, split-TOI repair and LEG_FLOOR_GUARD are untouched. No git commit/push, process/routine action, paid/authenticated fetch or bet/order.

The audit has79 evidence-linked inputs, each with basic/advanced/super-advanced level, availability and final test status. The largest remaining gaps are identity-joined pregame goalies/units/lines, role-specific teammate/defender exposure, PK/penalty/referee opportunities, injury-return restrictions, and exact issued-probability receipts. Free past boxes/shifts are not future lineup news.

The primary panel is the inherited1735 exact-distribution-matched real posted contract/side rows,24 native games,3 PT dates (Oct22,28,29). Alternative strikes and opposite sides remain correlated; 5000 whole-game paired draws use seed103015. Incumbent is the approved Wave E repaired mean/distribution with current top_lists tail recipe and captured market quote. Original captured pre-repair probability is retained separately as captured_incumbent; no gain is credited to rediscovering Mantha's repaired split-TOI bug. Models trained throughOct19 are used only on later cuts; feature histories use strictly earlier PT dates than both capture and start, including PBP. This is current-recipe chronological replay on previously inspected dates, not an immutable historical issued-probability certification or a blind prospective sample. Ranked-Less calibration routes and other venues are not falsely pooled as identical serving paths.

Existing models/nhl_r2 and nhl_situ research already implements shift overlap, zone starts, positional EV/PK attempt defense, score-state shot rates, linemate finishing and rink effects, with prior NO-GO results. These are research-only, not newly discovered absences. That older R2 recipe explicitly assumes target-box goalie identity and retrospective odds, so it was not rerun or treated as an as-of incumbent here. O tests fixed positional/archetype residual adjustments against the repaired current recipe, not another generic refit of that failed recipe.\n\nBox candidates residualize position/archetype defense against aggregate opponent defense already in the incumbent. Expectations use prior rate×prior TOI, never actual target-game minutes. Histories decay30 calendar days; rate priors300TOI minutes, opponent600TOI minutes, archetype100expected shots. The initial prereg text also mentioned20team-game league shrink; implemented tests use the explicit TOI priors instead, and **no20team-game term was implemented**. This protocol discrepancy is disclosed and further prevents certification. Fixed quarter-log multipliers bounded.85–1.15 were never tuned on outcomes.

After the six first-family tests, three separately preregistered exploratory PBP hypotheses test positional attempt suppression, slot-shot archetype and PP-context interaction. PBP archive4084games ends before the October primary cohorts; exact source range in O_PBP_RESULTS.json. Slot boundary is a geometric proxy, not fitted xG. PP opportunity is historical attempt share, not projected PP1 confirmation or opponent PK efficiency. An initial pandas-null→NaN quote bug caused invalid extreme anchors; those outputs are retained as *_INVALID_NAN* and excluded from all conclusions. Corrected missing quotes take the same None/no-market path as the primary replay; regression test added. A further parser audit excluded shootout events from official shot counts and added a test. PRE_SO_FIX artifacts are retained but superseded; neither parser correction changes candidate weights or thresholds.

'''+table+'''

The attempt-suppression candidate passes the two pooled loss CIs by a very small margin, but remains useful research only: it is an exploratory second-family hypothesis on three previously inspected dates, with stale recent PBP and no fresh issued-forecast validation. It does not establish a deployable85% tail. There was no after-outcome weight/threshold retuning. Remaining candidates fail the score screen; position-points and finisher-points are significantly worse on this small cohort. No candidate can be called profitable from these scores.

O_RELIABILITY.md contains More/Less ten-decile reliability and all three required probability tiers with n, before/after, for every candidate. O_SELECTOR_RESULTS.json reports probability top5/10/20 per PT date sensitivities with5000 paired game draws. This captured-pool ranking does not reconstruct venue payout qualification, injury history or one-game ticket eligibility, and is not a claim of executable ticket performance. No selector is changed. O_RESULTS.json and O_PBP_RESULTS.json retain side-specific proper scores and absolute scores; O_PREDICTIONS.json and O_PBP_PREDICTIONS.json preserve paired rows/as-of evidence.

O_DATA_GAPS.md gives free/cached/paywalled distinctions and a concrete collection budget. The new goalie/PP capture has218unique memberships/10upcoming games, not218independent graded examples;3/20goalies confirmed. Existing worker alone should accumulate fresh outcomes and exact forecast receipts. No additional collector was started.

Verification: initial full suite1803passed,1skipped,58subtests in116.49s. Own feature tests cover future/same-day outcome mutation invariance, default-OFF switches, cold priors, home spread sign, PBP shooter-team attribution, coordinates/PP code and missing quote handling. Final suite results are recorded below after completion. O_SHARED_HOOK.diff is empty: no shared hook is requested for failed/unconfirmed research. Existing frozen lists and real bet files were not intentionally written or regenerated by this wave; full-suite inherited write side effects are not claimed to be comprehensively attributable across concurrent workers.
'''
    (OUT/'O_SUMMARY.md').write_text(summary)
    print('NHL Wave O: 79 audit inputs; nine granular candidates tested; no promotion. Attempt suppression has small positive pooled score CIs but lacks fresh certification. Incumbent retained; all new flags OFF. Reports: '+str(OUT/'O_SUMMARY.md'))
if __name__=='__main__':main()

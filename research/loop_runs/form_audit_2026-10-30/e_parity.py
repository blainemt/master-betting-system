"""Production parity after release plumbing; no daily output generation."""
from e_audit import *
from models import nhl_split_toi
raw=State();fixed=State(split_toi=True);games,stats,summary=core.load()
for game in games:
 raw.update(game,stats,summary);fixed.update(game,stats,summary)
assert dict(raw.ph)==dict(fixed.incumbent.ph)
assert dict(raw.th)==dict(fixed.incumbent.th)
repaired=[r for h in fixed.ph.values() for r in h if r['split_toi_fallback']]
assert len(repaired)==2376
assert all(abs(sum(r[k] for k in ('es','pp','sh'))-r['toi'])<1e-9 for r in repaired)
p=dict(playerId=8477511,position='R');fs=[]
for state in [raw,fixed,fixed.incumbent]:
 f,asof=state.make(p,'NJD','VGK','2026-10-30','2026',False,None);assert asof<'2026-10-30';fs.append(f)
# Position in the cached last Mantha box is R; verify both make() paths preserve it.
m=pickle.load(open(ROOT/'models/v2/nhl/artifacts/p0/player_points.pkl','rb'))
means=[float(m.mean(pd.DataFrame([f]))[0]) for f in fs]
old=json.load(open(OUT/'E_RESULTS.json'))['mantha']
assert abs(means[0]-old['mu'])<1e-10
assert abs(means[1]-old['mu_candidate'])<1e-10
assert means[0]==means[2]
checks=dict(shadow_all_player_history_equal=True,shadow_all_team_history_equal=True,repaired_player_games=len(repaired),all_exposure_conserved=True,mantha_means=means,mantha_probability=[float(1-m.dist.sf(np.array([0]),np.array([v]))[0]) for v in means],old_dates_unchanged=not nhl_split_toi.enabled('2026-10-30'),live_from=nhl_split_toi.LIVE_FROM,promoted=nhl_split_toi.PROMOTED)
dump('E_LIVE_PARITY.json',checks);print(json.dumps(checks,indent=1))

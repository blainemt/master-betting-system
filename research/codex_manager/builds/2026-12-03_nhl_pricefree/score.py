"""One fixed model specification, expanding earlier-season training, annual OOS."""
import csv, math
from collections import Counter
import numpy as np
from model import load_games,rows_and_state,fit,predict,ROOT

def metrics(y,p):
    y=np.asarray(y); p=np.clip(np.asarray(p),1e-9,1-1e-9)
    return np.mean(-(y*np.log(p)+(1-y)*np.log(1-p))),np.mean((y-p)**2)

def main():
    games=load_games(); rows,_=rows_and_state(games); seasons=sorted({r['season'] for r in rows}); out=[]
    for season in seasons[1:]:
        train=[r for r in rows if r['season']<season]; test=[r for r in rows if r['season']==season]
        models=fit(train); p,mu,o55,o65=predict(models,[r['x'] for r in test]); base=models[2]
        for r,pw,mean,p5,p6 in zip(test,p,mu,o55,o65):
            out.append(dict(id=r['id'],date=r['date'],season=season,win=r['win'],total=r['total'],model=pw,elo=r['elo'],home_base=base['home'],mean_goals=mean,over55=p5,over65=p6,base55=base['over55'],base65=base['over65']))
    with open(ROOT/'oos_predictions.csv','w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=out[0].keys(),lineterminator='\n');writer.writeheader();writer.writerows(out)
    lines=['# Price-free NHL game model: walk-forward results','',
           'Paper research only. Lower log loss and Brier are better; the market was not consulted. These retrospective results do not establish an edge against a closing price.', '',
           '## Data and design','',
           f"{len(games):,} completed regular-season games from {games[0]['date']} through {games[-1]['date']}; season counts: {dict(sorted(Counter(int(str(g['id'])[:4]) for g in games).items()))}. Local NHL boxes supplemented by public NHL schedule and box-score results. All games in a date are featurized before any of that date is incorporated. The first season warms up features and trains the first scored season.",
           'Logistic win model and Poisson total model (regularized, fixed specification) are fit on all earlier seasons only at each season boundary. Team state updates daily within the scored season. Features: Elo (K=20; 50 home points), 10-game goal and shot form shrunk by five prior games, rest and back-to-back, and save percentage of each team’s most recent prior starter, shrunk by 500 shots at .900. There is no actual game-day starting goalie input; this is a lagged proxy, not confirmation. Shot volume is not an xG estimate; no xG or travel feed was available. Raw NHL team IDs reset the Arizona/Utah franchise state at its 2024 and 2025 ID changes; this is a known rating and form limitation. No odds or prices enter.',
           'Outcomes use NHL final score including overtime and the official one-goal shootout adjustment. Poisson is fit directly to final total goals, so totals are not derived from independent team goals and may be miscalibrated by the shootout convention. P(under) is one minus P(over) at these half-goal thresholds.',
           'Listed closed ledger samples concern NBA/CBB/NFL or player-prop tails, not this game-level NHL result sample. The historical analysis is retrospective and exploratory, not a virgin prospective holdout.', '',
           '## Moneyline scores','', '| Season | Games | Model log loss / Brier | Home-rate log loss / Brier | Plain Elo log loss / Brier |','|---|---:|---:|---:|---:|']
    def scoreline(sub):
        y=[r['win'] for r in sub]; vals=[metrics(y,[r[k] for r in sub]) for k in ('model','home_base','elo')]
        return ' | '.join(f'{a:.4f} / {b:.4f}' for a,b in vals)
    for s in sorted(set(r['season'] for r in out)):
        sub=[r for r in out if r['season']==s]; lines.append(f'| {s}-{str(s+1)[-2:]} | {len(sub)} | {scoreline(sub)} |')
    lines.append(f'| All OOS | {len(out)} | {scoreline(out)} |')
    lines += ['', 'Home-rate baseline is each training set’s empirical home win fraction. Plain Elo is the fixed pregame Elo formula with home advantage; no fitting on test outcomes.', '', '## Moneyline calibration: both team sides','', 'One side per game can enter each bin; both sides together are complementary and not independent. Wilson intervals are descriptive, treating games as independent; small bins are very uncertain.', '', '| Forecast bin | Sides | Mean forecast | Wins | Hit rate | 95% Wilson interval |','|---|---:|---:|---:|---:|---:|']
    sides=[(r['model'],r['win']) for r in out]+[(1-r['model'],1-r['win']) for r in out]
    for low in np.arange(0,1,.1):
        vals=[(p,y) for p,y in sides if low<=p<low+.1 or (low>.89 and p==1)]
        if not vals: lines.append(f'| {low:.0%}–{low+.1:.0%} | 0 | — | — | — | — |');continue
        n=len(vals); wins=sum(y for _,y in vals); q=wins/n; z=1.96; denom=1+z*z/n; center=(q+z*z/(2*n))/denom; half=z*math.sqrt(q*(1-q)/n+z*z/(4*n*n))/denom
        lines.append(f'| {low:.0%}–{low+.1:.0%} | {n} | {np.mean([p for p,_ in vals]):.1%} | {wins} | {q:.1%} | {center-half:.1%}–{center+half:.1%} |')
    lines += ['', '## Total-goals probabilities','', '| Season | Line | Games | Observed over | Poisson log loss / Brier | Earlier-season rate log loss / Brier |','|---|---|---:|---:|---:|---:|']
    for season in sorted(set(r['season'] for r in out))+['All OOS']:
        sub=out if season=='All OOS' else [r for r in out if r['season']==season]
        for line,pk,bk in [(5.5,'over55','base55'),(6.5,'over65','base65')]:
            y=[int(r['total']>line) for r in sub]; model=metrics(y,[r[pk] for r in sub]); base=metrics(y,[r[bk] for r in sub]); label=season if season=='All OOS' else f'{season}-{str(season+1)[-2:]}'
            lines.append(f'| {label} | {line} | {len(sub)} | {np.mean(y):.1%} | {model[0]:.4f} / {model[1]:.4f} | {base[0]:.4f} / {base[1]:.4f} |')
    lines += ['', '## Total calibration: over probabilities', '', '| Line | Forecast bin | Games | Mean forecast | Observed over |', '|---|---|---:|---:|---:|']
    for line,key in [(5.5,'over55'),(6.5,'over65')]:
        for low in np.arange(0,1,.1):
            sub=[r for r in out if low<=r[key]<low+.1]
            if sub:
                lines.append(f"| {line} | {low:.0%}–{low+.1:.0%} | {len(sub)} | {np.mean([r[key] for r in sub]):.1%} | {np.mean([r['total']>line for r in sub]):.1%} |")
    lines += ['', '## Reproduce','', '`python3 fetch_data.py` refreshes the compact public results snapshot (network required); `python3 score.py` scores it; `python3 -m unittest -v test_model.py` checks temporal isolation. `predict_today.py` creates a timestamped paper cohort. Python packages: numpy, scipy, scikit-learn.', '', 'The game-level database starts in 2022; the early season has cold-start team and goalie priors. In-season schedule corrections or missing API records can affect coverage. OOS model choices were specified before examining these scores, but data and research choices are still exploratory.']
    lines += ['', "The first, immutable Dec 3 forward snapshot was produced before scheduled next-day rest was added to the generator. All four Dec 4 games include at least one team playing on Dec 3, so their captured forecasts use too-long rest for five such teams (SJS, NYI, CHI, BUF, SEA). Keep those forecasts as originally recorded for the preregistered cohort. The generator now counts a known prior scheduled game for rest/back-to-back without using its result; other form, Elo and goalie features still use completed prior-date games only. Tomorrow's forecast is a snapshot as of today, not an updated forecast after today's games."]
    (ROOT/'REPORT.md').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))
if __name__=='__main__': main()

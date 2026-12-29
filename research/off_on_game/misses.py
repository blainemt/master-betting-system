import pandas as pd, numpy as np
P=pd.read_pickle('cache/profiles.pkl')
want=[('Anfernee Simons','tpm',1,'yes'),('Sidy Cissoko','tpm',4,'no'),('Kevin Durant','tpm',4,'no'),('Tre Jones','ast',2,'yes'),('Isaiah Joe','ast',6,'no'),
('Zaccharie Risacher','reb',2,'yes'),('Karl-Anthony Towns','pts',30,'no'),('Trae Young','pts',25,'no'),('Mikal Bridges','pts',20,'no'),('Tristan da Silva','reb',2,'yes'),('Ryan Rollins','reb',2,'yes'),
('Connor McDavid','a',1,'more'),('Quinn Hughes','p',1,'more'),('Sam Reinhart','p',1,'more'),('Jack Eichel','p',1,'more'),('Tim Stützle','p',1,'more'),('Evan Mobley','tpm',1,'more'),
('Nick Suzuki','p',2,'less'),('Kyle Connor','p',2,'less'),('Bobby Portis','tpm',2,'less')]
seen=set(); rows=[]
for w in want:
    for r in P:
        if (r['player'],r['stat'],float(r['k']),r['side'])==(w[0],w[1],float(w[2]),w[3]) and w not in seen:
            seen.add(w); rows.append(r)
for w in want:
    if w not in seen: print('MISSING',w)
def f(v): return round(float(v),2) if isinstance(v,(float,np.floating)) else v
for r in rows:
    print(f"## {r['player']} ({r['team']}) {r['stat']} {'≥' if r['side'] in('yes','more') else '<'}{r['k']:g} [{r['side']}] price {f(r['ask'])} model {f(r.get('model_p'))}")
    print(f"  n={r['n']} season reach≥k {f(r['season_rate_ge_k'])} L10 {f(r['l10_rate_ge_k'])} L5 {f(r['l5_rate_ge_k'])} mean {f(r['mean'])} sd {f(r['sd'])}  last10 {r['last10']}")
    print(f"  min season {f(r['min_season'])} L3 {f(r['min_l3'])} last10 {r['min_last10']} {'pptoi %s/%s'%(f(r.get('pptoi_season')),f(r.get('pptoi_l3'))) if r.get('pptoi_season') is not None else 'starter L5 %s'%f(r.get('starter_share_l5'))}")
    print(f"  tonight: {'home' if r.get('t_home') else 'away'} vs {r.get('t_opp')} spread {r.get('t_spread')} total {r.get('t_total')} rest {r.get('rest_days')} starter {r.get('t_starter')} keyout {r.get('t_key_teammates_out')} -> actual {r.get('t_actual')} in {f(r.get('t_min'))} margin {r.get('t_margin')}")
    print(f"  bust rate season {f(r['bust_rate_season'])} ({r['n_busts']}/{r['n']}); splits {{{', '.join(f'{k}:{v[0]}g/{f(v[1])}' for k,v in r['splits'].items())}}}")
    print(f"  vs opp: {r.get('vs_opp_this_season')}; bust games: {r['bust_games']}")
    print(f"  flags: {r['flags']}")

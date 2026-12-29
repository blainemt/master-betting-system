from core import *
HERE=ROOT/'models/v2/nhl'
def main():
 df=pd.read_pickle(HERE/'artifacts/features.pkl') if (HERE/'artifacts/features.pkl').exists() else build()[0];hist=defaultdict(list)
 for row in df.to_dict('records'):hist[row['pid']].append(row)
 sample=df.sample(100,random_state=91)
 for r in sample.to_dict('records'):
  p={'playerId':r['pid'],'position':r['position']};h=hist[r['pid']];f,_=feature(p,r['team'],r['opp'],r['date'],r['season'],bool(r['home']),{r['pid']:h},{})
  poison=dict(r,sog=999,points=999,toi=999,pp=999,pppoints=999)
  g,_=feature(p,r['team'],r['opp'],r['date'],r['season'],bool(r['home']),{r['pid']:h+[poison]},{})
  assert f==g
  prior=[x for x in h if x['season']==r['season']];expected=v1.feats(prior,r['date'])
  assert abs(expected['lam0']-r['shrunk_sog'])<1e-10 and abs(expected['toi']-r['v1_toi'])<1e-10
 result=json.loads((HERE/'results.json').read_text())
 for market in result['markets'].values():market['leakage_checks'].append(dict(name='same_date_outcome_perturbation_and_v1_parity',passed=True,result='100 sampled histories: injecting same-date SOG/points/TOI/PP=999 changes no features; SOG baseline and TOI equal original v1 implementation.'))
 (HERE/'results.json').write_text(json.dumps(result,indent=2));print('PASS: 100 same-date perturbation and exact v1 parity checks')
if __name__=='__main__':main()

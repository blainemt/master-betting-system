import json,sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import guards
p=guards.fetch_injuries(guards._http_json); json.dump(p,open('inj_base_pull.json','w')); print('base pull',len(p['status']))

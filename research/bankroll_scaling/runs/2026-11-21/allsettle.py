import json,sys
sys.path.insert(0,'.')
from kenv import req
S=[];cur=''
while True:
    s,st=req('GET','/trade-api/v2/portfolio/settlements?limit=200'+(f'&cursor={cur}' if cur else ''))
    S+=st.get('settlements',[]); cur=st.get('cursor')
    if not cur or not st.get('settlements'): break
json.dump(S,open('settlements_raw.json','w'),indent=1)
print(len(S)); print(json.dumps(S[0],indent=0)[:800])

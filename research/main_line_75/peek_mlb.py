import glob, gzip, json
f = sorted(glob.glob('/workspace/master-betting/data/odds_api_historical/afl18_unseen/MLB_*_close.json.gz'))[10]
with gzip.open(f, 'rt') as fh:
    d = json.load(fh)
e0 = d['events'][0]
print('ev keys:', list(e0.keys()))
b0 = e0['bookmakers'][0]
print('bm keys:', list(b0.keys()))
m0 = b0['markets'][0]
print('m0:', json.dumps(m0)[:500])

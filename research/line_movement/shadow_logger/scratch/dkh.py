import urllib.request
r=urllib.request.urlopen(urllib.request.Request('https://sportsbook-nash.draftkings.com/api/sportscontent/dkusnj/v1/leagues/42133',headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'}),timeout=20)
for k,v in r.getheaders():
    if k.lower() in('age','cache-control','date','x-cache','cf-cache-status','last-modified','etag','server','via'): print(k,v)

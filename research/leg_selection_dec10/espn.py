import json,os,hashlib,time,urllib.request
D=os.path.dirname(os.path.abspath(__file__))+'/cache/'
UA={'User-Agent':'Mozilla/5.0 (leg_selection research; read-only)'}
def get(url,fresh=False):
    fn=D+hashlib.sha1(url.encode()).hexdigest()[:20]+'.json'
    if not fresh and os.path.exists(fn): return json.load(open(fn))
    for i in range(3):
        try:
            d=json.loads(urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=25).read().decode())
            json.dump(d,open(fn,'w')); time.sleep(0.1); return d
        except Exception as e: err=e; time.sleep(1.5)
    print('FAIL',url,err); return None

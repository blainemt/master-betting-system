
def main():
 global SHARD
 ap=argparse.ArgumentParser();ap.add_argument('--shard',type=int,default=int(os.environ.get('AGENT37_SHARD_INDEX','0')))
 SHARD=ap.parse_args().shard
 start=time.time()
 prepath=find('preregistration.json')
 pre=json.load(open(prepath));assert len(pre['primary_hypotheses'])<=12
 if SHARD<14:details=track1(SHARD)
 elif SHARD<20:details=track2(SHARD)
 elif SHARD<36:details=track3(SHARD)
 else:raise ValueError(SHARD)
 names=[r['hypothesis'] for r in LEDGER]
 assert len(names)==len(set(names)),[n for n,c in collections.Counter(names).items() if c>1][:10]
 dump(OUT/'ledger.json',LEDGER)
 dump(OUT/'details.json',details)
 dump(OUT/'verification.json',dict(shard=SHARD,version='AFL-15',seconds=time.time()-start,
   preregistration_sha256=hashlib.sha256(prepath.read_bytes()).hexdigest(),
   checks=CHECKS,max_game_date=max([v['max'] for v in CHECKS.values() if v.get('max')] or [None]) if CHECKS else None,
   rows_ge_2026_12_27=sum(v['rows_ge_2026_12_27'] for v in CHECKS.values()),tests=len(LEDGER)))
 print('AFL-15 shard',SHARD,'tests',len(LEDGER),'seconds',round(time.time()-start,1),flush=True)

if __name__=='__main__':main()

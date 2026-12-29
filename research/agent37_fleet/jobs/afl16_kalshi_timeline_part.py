def build_sharp_timeline16():
 B=opening()
 b=B[(B.game_date>='2026-08-01')&B.bookmaker.isin(SHARP)].copy()
 H=history()
 h=H[(H.game_date>='2026-08-01')&H.bookmaker.isin(SHARP)].copy()
 cols=['sport','gid','game_date','market','bookmaker','line','fair','t','u','canonical_start']
 S=pd.concat([b[cols],h[cols]],ignore_index=True)
 S=S[S.t.notna()&(S.t<S.canonical_start)].copy()
 S=S.sort_values('u',na_position='last').drop_duplicates(['sport','gid','market','bookmaker','t'])
 tmp=Path('/tmp/afl16_generated');tmp.mkdir(exist_ok=True)
 S.to_parquet(tmp/'sharp_timeline.parquet',index=False)
 global find
 original=find
 def find2(n):
  if n=='sharp_timeline.parquet':return tmp/n
  return original(n)
 find=find2
 print('sharp timeline',len(S),flush=True)

if __name__=='__main__':
 build_sharp_timeline16()
 a=stage_kalshi()
 dump(OUT/'kalshi_stage_audit.json',dict(audit=a,checks=CHECKS))

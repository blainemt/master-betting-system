import pyarrow.parquet as pq, glob, os, sys, time
base='/workspace/master-betting/'
files=sorted(glob.glob(base+'research/model_continuous/quote_time_log/log/*.parquet'))
for i,f in enumerate(files):
    try:
        pf=pq.ParquetFile(f)
        n=pf.metadata.num_rows
    except Exception as e:
        print('ERR', f, e, flush=True); continue
    if n>20000: print('BIG', f, n, flush=True)
print('meta done', flush=True)

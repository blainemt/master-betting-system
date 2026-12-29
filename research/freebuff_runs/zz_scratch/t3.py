import pyarrow.parquet as pq, glob, os, sys, time
base='/workspace/master-betting/'
files=sorted(glob.glob(base+'research/model_continuous/quote_time_log/log/*.parquet'))
for i,f in enumerate(files):
    t0=time.time()
    t=pq.read_table(f)
    print(i, os.path.basename(f), t.num_rows, round(time.time()-t0,2), flush=True)

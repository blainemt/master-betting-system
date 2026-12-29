import pyarrow.parquet as pq, glob, os, sys, time
base='/workspace/master-betting/'
files=sorted(glob.glob(base+'research/model_continuous/quote_time_log/log/*.parquet'))
t0=time.time()
t=pq.read_table(files, columns=None)
print('rows', t.num_rows, 'cols', t.column_names, 'time', time.time()-t0, flush=True)

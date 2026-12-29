#!/usr/bin/env python3
"""zstd stream compressor/decompressor (no zstd CLI on box). usage: zst.py [-d] [-L level] < in > out"""
import sys,zstandard as z,argparse
a=argparse.ArgumentParser();a.add_argument('-d',action='store_true');a.add_argument('-L',type=int,default=19);a.add_argument('-T',type=int,default=0);a.add_argument('--window-log',type=int,default=27)
o=a.parse_args()
i,w=sys.stdin.buffer,sys.stdout.buffer
if o.d:
    z.ZstdDecompressor(max_window_size=1<<31).copy_stream(i,w,read_size=1<<20,write_size=1<<20)
else:
    p=z.ZstdCompressionParameters.from_level(o.L,window_log=o.window_log,enable_ldm=True,threads=o.T or -1)
    z.ZstdCompressor(compression_params=p).copy_stream(i,w,read_size=1<<20,write_size=1<<20)

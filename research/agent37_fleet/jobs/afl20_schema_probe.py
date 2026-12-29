import struct, re, sys, json
for p in sys.argv[1:]:
 with open(p,'rb') as f:
  f.seek(-8,2); n=struct.unpack('<I',f.read(4))[0]; f.seek(-8-n,2); b=f.read(n)
 print('=== ',p,n)
 i=b.find(b'"name"')
 j=b.find(b'{"index_columns"')
 if j>=0:
  try:
   d,_=json.JSONDecoder().raw_decode(b[j:].decode('utf8','ignore'))
   print(', '.join(c['name'] for c in d['columns']))
   continue
  except Exception as e: pass
 print(' '.join(dict.fromkeys(x.decode() for x in re.findall(rb'[A-Za-z_][A-Za-z0-9_]{2,}',b)))[:3000])

s=open('build.py').read()
old="    d=json.load(open('/workspace/master-betting/data/predictions/'+f))\n"
assert old in s
s=s.replace(old,"    import os\n    if not os.path.exists('/workspace/master-betting/data/predictions/'+f): print('NO MODEL FILE',f); continue\n"+old)
open('build.py','w').write(s)

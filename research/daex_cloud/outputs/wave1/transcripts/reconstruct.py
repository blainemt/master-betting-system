import json,sys,os,re
NL=chr(10)
src, outdir = sys.argv[1], sys.argv[2]
d=json.load(open(src))
files={}
log=[]
for p in d['parts']:
    for line in p['text'].splitlines():
        try: e=json.loads(line)
        except: continue
        ev=e.get('event',e)
        if ev.get('type')!='file_change': continue
        path=ev['path']
        diff=ev['diff']
        if 'shortened' in diff: log.append(('SHORT',path))
        lines=diff.split(NL)
        idx=[i for i,l in enumerate(lines) if l.startswith('@@')]
        if not idx: log.append(('nohunk',path)); continue
        body=lines[idx[0]+1:]
        if ev['kind']=='create':
            content=[l[1:] for l in body if l.startswith('+')]
            files[path]=NL.join(content)+NL
            log.append(('create',path))
        else:
            cur=files.get(path)
            if cur is None: log.append(('modify-missing',path)); continue
            curlines=cur.split(NL)
            if curlines and curlines[-1]=='': curlines=curlines[:-1]
            out=[]; pos=0
            hunks=[]
            i=idx[0]
            while i < len(lines):
                m=re.match(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', lines[i])
                if m:
                    hunks.append([int(m.group(1)), int(m.group(2) or 1), []]); i+=1; continue
                if hunks: hunks[-1][2].append(lines[i])
                i+=1
            for start,count,hl in hunks:
                s = start-1 if count>0 else start
                out.extend(curlines[pos:s]); pos=s
                for l in hl:
                    if l.startswith(chr(92)): continue
                    if l.startswith(' '):
                        out.append(l[1:]); pos+=1
                    elif l.startswith('-'):
                        pos+=1
                    elif l.startswith('+'):
                        out.append(l[1:])
            out.extend(curlines[pos:])
            files[path]=NL.join(out)+NL
            log.append(('modify',path))
for path,content in files.items():
    rel=path.split('/outputs/',1)[-1] if '/outputs/' in path else os.path.basename(path)
    dst=os.path.join(outdir,rel)
    os.makedirs(os.path.dirname(dst) or '.',exist_ok=True)
    open(dst,'w').write(content)
for l in log: print(l[0], l[1].split('worktrees/')[-1])

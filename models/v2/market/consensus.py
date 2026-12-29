"""Nonnegative book weights fit on earlier paired contract probabilities."""
import math

def loss(rows,weights):
 total=0.;n=0
 for r in rows:
  pairs=[(weights.get(b,0),p) for b,p in r['books'].items() if weights.get(b,0)>0]
  mass=sum(w for w,p in pairs)
  if not mass:continue
  p=max(1e-6,min(1-1e-6,sum(w*p for w,p in pairs)/mass));y=r['y'];total+=-y*math.log(p)-(1-y)*math.log1p(-p);n+=1
 return total/n if n else math.inf

def fit(train,validation):
 books=sorted(set.intersection(*(set(r['books']) for r in train+validation))) if train and validation else []
 if len(train)<1000 or len({r['cluster'] for r in train})<100 or len(validation)<200 or not books:return {'promoted':False,'reason':'insufficient matched paired-book contracts'}
 equal={b:1/len(books) for b in books};weights=dict(equal)
 # Coordinate simplex search; w=0 remains eligible for every book.
 for _ in range(5):
  options=[weights]
  for b in books:
   for share in (0,.1,.25,.5,.75,1):
    other=sum(v for k,v in weights.items() if k!=b)
    if other:options.append({k:share if k==b else (1-share)*v/other for k,v in weights.items()})
  best=min(options,key=lambda w:loss(train,w))
  if best==weights:break
  weights=best
 accepted=loss(validation,weights)<loss(validation,equal)
 return {'promoted':accepted,'weights':weights if accepted else equal,'validation_logloss':loss(validation,weights),'equal_logloss':loss(validation,equal),'train_n':len(train),'validation_n':len(validation)}

import pandas as pd
def md(df):
    cols=list(df.columns); s='| '+' | '.join(cols)+' |\n|'+'---|'*len(cols)+'\n'
    for r in df.itertuples(index=False): s+='| '+' | '.join('' if (isinstance(x,float) and x!=x) else str(x) for x in r)+' |\n'
    return s

import pandas as pd,numpy as np,io,urllib.request
def get(u):
    r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=40);b=r.read();print(u.split('.uk/')[1],r.status,len(b),r.headers.get('Last-Modified'))
    return pd.read_csv(io.BytesIO(b),encoding='latin1',on_bad_lines='skip')
P=pd.read_csv('preds.csv',dtype={'season':str});fr=[]
for s in sorted(P.season.unique()):
    try:d=get(f'https://www.football-data.co.uk/mmz4281/{s}/E0.csv')
    except Exception as e:print(s,repr(e));continue
    d['season']=s;fr.append(d)
F=pd.concat(fr);print([c for c in fr[-1].columns if c.startswith(('Avg','B365','Max','BF','PS'))][:40]);print('latest',fr[-1].Date.iloc[-1],len(fr[-1]))
def tri(a,b):
    return [F[x].combine_first(F[y]) if x in F and y in F else F.get(x,F.get(y)) for x,y in zip(a,b)]
for n,(a,b) in {'pre':(['AvgH','AvgD','AvgA'],['BbAvH','BbAvD','BbAvA']),'close':(['AvgCH','AvgCD','AvgCA'],['PSCH','PSCD','PSCA'])}.items():
    H=pd.concat(tri(a,b),axis=1).astype(float);I=1/H.values;I=I/I.sum(1,keepdims=True)
    for i,c in enumerate('hda'):F[f'{n}_{c}']=I[:,i]
M=P.merge(F[['season','HomeTeam','AwayTeam']+[f'{n}_{c}' for n in('pre','close') for c in 'hda']],left_on=['season','home','away'],right_on=['season','HomeTeam','AwayTeam'],how='left')
print('unmatched teams',sorted(set(P.home)-set(F.HomeTeam)));print('coverage',M.groupby('season')[['pre_h','close_h']].agg(lambda v:v.notna().mean()).round(2).to_string())
M['r']=np.where(M.hg>M.ag,0,np.where(M.hg==M.ag,1,2));M=M.dropna(subset=['pre_h'])
Q={'main':M[['ph','pd','pa']].values,'xg':M[['ph_x','pd_x','pa_x']].values,'odds':M[['pre_h','pre_d','pre_a']].values,'close':M[['close_h','close_d','close_a']].values}
r=M.r.values;ll=lambda p,k:-np.log(p[k,r[k]]);acc=lambda p,k:(p[k].argmax(1)==r[k]).mean()
def mix(a,b,w):
    z=np.exp((1-w)*np.log(a)+w*np.log(b));return z/z.sum(1,keepdims=True)
s=M.season.values

C=mix(Q['main'],Q['odds'],.7);x=~np.isnan(Q['xg']).any(1);C[x]=mix(Q['xg'][x],Q['odds'][x],.7)
c=C.max(1);h=C.argmax(1)==r;dc=(C.argmin(1)!=r)
for nm,k in(('tune 17-20',s<='1920'),('TEST 20-21 on',s>='2021')):
    print('\n',nm,k.sum(),'acc %.3f'%h[k].mean(),'expected by own probs %.3f'%c[k].mean(),'double chance %.3f'%dc[k].mean(),'draw share %.3f'%(r[k]==1).mean(),'picked draw',(C[k].argmax(1)==1).sum())
    kk=k&~np.isnan(Q['close']).any(1);print('closing odds acc %.3f n %d'%(acc(Q['close'],np.where(kk)[0]),kk.sum()))
    for t in(.5,.55,.58,.6,.62,.64,.65,.66,.68,.7,.75):
        q=k&(c>=t);print('  >=%.2f n %d share %.3f right %.3f se %.3f avg conf %.3f'%(t,q.sum(),q.sum()/k.sum(),h[q].mean(),(h[q].mean()*(1-h[q].mean())/q.sum())**.5,c[q].mean()))
k=s>='2021'
for y in sorted(set(s[k])):
    q=s==y;print(y,q.sum(),'all %.3f'%h[q].mean(),'double %.3f'%dc[q].mean(),' '.join('>=%.2f: %d %.3f'%(t,(q&(c>=t)).sum(),h[q&(c>=t)].mean()) for t in(.6,.65,.7)))

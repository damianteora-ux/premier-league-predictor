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
M=P.merge(F[['season','HomeTeam','AwayTeam','AvgH','AvgD','AvgA','MaxH','MaxD','MaxA','B365H','B365D','B365A']+[f'{n}_{c}' for n in('pre','close') for c in 'hda']],left_on=['season','home','away'],right_on=['season','HomeTeam','AwayTeam'],how='left')
print('unmatched teams',sorted(set(P.home)-set(F.HomeTeam)));print('coverage',M.groupby('season')[['pre_h','close_h']].agg(lambda v:v.notna().mean()).round(2).to_string())
M['r']=np.where(M.hg>M.ag,0,np.where(M.hg==M.ag,1,2));M=M.dropna(subset=['pre_h'])
Q={'main':M[['ph','pd','pa']].values,'xg':M[['ph_x','pd_x','pa_x']].values,'odds':M[['pre_h','pre_d','pre_a']].values,'close':M[['close_h','close_d','close_a']].values}
r=M.r.values;ll=lambda p,k:-np.log(p[k,r[k]]);acc=lambda p,k:(p[k].argmax(1)==r[k]).mean()
def mix(a,b,w):
    z=np.exp((1-w)*np.log(a)+w*np.log(b));return z/z.sum(1,keepdims=True)
s=M.season.values

C=mix(Q['main'],Q['odds'],.7);x=~np.isnan(Q['xg']).any(1);C[x]=mix(Q['xg'][x],Q['odds'][x],.7)
c=C.max(1);h=C.argmax(1)==r;dc=(C.argmin(1)!=r)

O={n:M[[n+'H',n+'D',n+'A']].values.astype(float) for n in('Avg','Max','B365')}
T=s>='2021';n_=np.arange(len(r));pk=C.argmax(1);mainp=Q['main'].copy();mainp[x]=Q['xg'][x]
won=np.eye(3)[r]
def rep(nm,pr):
    pr=np.asarray(pr,float);pr=pr[~np.isnan(pr)]
    if len(pr)<5:print('  %-44s n %d'%(nm,len(pr)));return
    print('  %-44s n %5d win%% %.1f return per 100: %+.1f (se %.1f)'%(nm,len(pr),(pr>0).mean()*100,pr.mean()*100,pr.std()/len(pr)**.5*100))
for b in('Avg','B365','Max'):
    o=O[b];ret=won*o-1;print('\nODDS',b,'margin %.3f'%(np.nanmean((1/o[T]).sum(1))))
    for t in(0,.6,.65,.7,.75):
        q=T&(c>=t);rep('back favourite >=%.2f'%t,ret[n_,pk][q])
    for i,l in enumerate(('home','draw','away')):rep('every '+l,ret[T,i])
    dro=C.argmin(1);keep=np.ones((len(r),3),bool);keep[n_,dro]=False
    dco=1/np.where(keep,1/o,0).sum(1);rep('win or draw every game',np.where(r!=dro,dco,0)[T]-1)
    q=T&(c>=.5);
    for e in(0,.03,.05,.1,.2):
        rep('our model only says value > %.2f'%e,ret[T][(mainp*o-1)[T]>e])
        rep('combined says value > %.2f'%e,ret[T][(C*o-1)[T]>e])
    if b=='Max':
        for e in(0,.02,.05,.08):
            v=(Q['odds']*o-1);rep('best price vs average fair > %.2f'%e,ret[T][v[T]>e])
            for y in sorted(set(s[T])):
                if e==.02:z=s==y;rep('    '+y,ret[z][v[z]>e])
        for y in sorted(set(s[T])):z=(s==y)&(c>=.65);rep('  fav>=.65 '+y,ret[n_,pk][z])
    wk=pd.to_datetime(M.date).dt.strftime('%G%V').values
    d=pd.DataFrame(dict(wk=wk,c=c,o=o[n_,pk],w=h,do=dco,dw=r!=dro,dc=1-C.min(1)))[T]
    for k_ in(2,3,4,5):
        a=[];
        for _,g in d.groupby('wk'):
            g=g.nlargest(k_,'c')
            if len(g)==k_:a.append((g.o.prod() if g.w.all() else 0)-1)
        rep('weekly acca, top %d picks'%k_,a)
    for k_ in(2,3,5):
        a=[]
        for _,g in d.groupby('wk'):
            g=g.nlargest(k_,'dc')
            if len(g)==k_:a.append((g.do.prod() if g.dw.all() else 0)-1)
        rep('weekly win-or-draw acca, top %d'%k_,a)

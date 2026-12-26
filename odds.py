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
for nm,k,base in(('tune 17-20',np.where(s<='1920')[0],'main'),('TEST 20-21 on',np.where(s>='2021')[0],'main'),('xG era 23-24 on',np.where((s>='2324')&~np.isnan(M.ph_x.values))[0],'xg')):
    b=ll(Q[base],k);print('\n',nm,len(k),base,'ll %.4f acc %.3f'%(b.mean(),acc(Q[base],k)))
    for n in('odds','close'):
        kk=k[~np.isnan(Q[n][k]).any(1)];b=ll(Q[base],kk)
        for w in(.3,.5,.7,.8,.9,1):
            p=mix(Q[base],Q[n],w);d=ll(p,kk)-b;print('  ',n,'weight',w,'n',len(kk),'ll %.4f diff x1000 %.1f se %.1f acc %.3f'%(ll(p,kk).mean(),d.mean()*1e3,d.std()/len(kk)**.5*1e3,acc(p,kk)))
    if nm.startswith('xG'):
        kk=k;print('   main (no xG) ll %.4f'%ll(Q['main'],kk).mean())
k=np.where(s>='2021')[0];a=Q['main'][k].argmax(1);o=Q['odds'][k].argmax(1);z=a!=o;print('\nfavourite differs',z.sum(),'main right',(a[z]==r[k][z]).mean().round(3),'odds right',(o[z]==r[k][z]).mean().round(3),'| same',(a[~z]==r[k][~z]).mean().round(3))
for u in('https://www.football-data.co.uk/fixtures.csv',):
    f=get(u);f.columns=[c.replace('\ufeff','').replace('ï»¿','') for c in f.columns];e=f[f['Div']=='E0'];print('fixtures rows',len(f),'E0',len(e),'dates',sorted(set(f.Date))[:6]);print(e[[c for c in('Date','Time','HomeTeam','AwayTeam','AvgH','AvgD','AvgA','B365H','B365D','B365A') if c in e]].to_string())

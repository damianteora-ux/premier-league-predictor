"""Rebuild site/data.json: collect results, refit the ratings, forecast the fixtures.
Run from the project folder: python3 model/update.py
managers.csv: name|club|from|until ('*' = caretaker, 'present' = current). extra.csv: results to add by hand.
FOOTBALL_DATA_KEY (optional environment variable) adds quicker results from football-data.org."""
import unicodedata,hashlib,time,random
from concurrent.futures import ThreadPoolExecutor
import pandas as pd,numpy as np,json,os,io,datetime as dt,urllib.request,urllib.error,urllib.parse,sys,warnings
from scipy.stats import poisson
warnings.filterwarnings('ignore')
CUR='2627';SE=['1617','1718','1819','1920','2021','2122','2223','2324','2425','2526',CUR]
G='https://raw.githubusercontent.com/';F=G+'olbauday/FPL-Core-Insights/main/data/2026-2027/'
# The source refreshes twice a day, so copies are kept for 2 hours. If it's busy: wait and retry, then use the last good copy.
CACHE='cache';os.makedirs(CACHE,exist_ok=True);fell_back=[]
def get(u):
    f=os.path.join(CACHE,hashlib.md5(u.encode()).hexdigest()+'.csv')
    if os.path.exists(f) and time.time()-os.path.getmtime(f)<7200:
        try:return pd.read_csv(f)
        except Exception:pass
    for w_ in(0,2,5,10,20):
        time.sleep(w_*(1+random.random()))
        try:
            raw=urllib.request.urlopen(u,timeout=40).read();d=pd.read_csv(io.BytesIO(raw))
            with open(f,'wb') as o_:o_.write(raw)
            return d
        except Exception as e:err=e
    if os.path.exists(f):fell_back.append(u);return pd.read_csv(f)
    raise SystemExit(f'Could not download {u}: {err}')
# --- load results
h=pd.read_csv('model/history.csv',dtype={'season':str})
t=get(F+'teams.csv');fix={'Coventry City':'Coventry','Hull City':'Hull','Ipswich Town':'Ipswich','Man Utd':'Man United','Spurs':'Tottenham'}
nm={c:fix.get(n,n) for c,n in zip(t.code,t.name)}
KEEP=('match_id','tournament','kickoff_time','home_team','away_team','home_score','away_score','finished','home_shots_on_target','away_shots_on_target','home_expected_goals_xg','away_expected_goals_xg')
def gw(z):
    x=get(F+urllib.parse.quote(f'By Gameweek/GW{z[0]}/{z[1]}.csv'));return x[[a for a in KEEP if a in x]].assign(gw=z[0])
with ThreadPoolExecutor(3) as ex:c=list(ex.map(gw,[(g,k) for g in range(1,39) for k in('matches','fixtures')]))
c=pd.concat(c);every=c.drop_duplicates('match_id')[['kickoff_time','home_team','away_team','tournament']];c=c[c.tournament=='prem'];c['home']=c.home_team.map(nm);c['away']=c.away_team.map(nm);c=c.dropna(subset=['home','away'])
c['fin']=(c.finished.astype(str)=='True').astype(int);c=c.sort_values('fin',ascending=False,kind='stable').drop_duplicates(['home','away'])
p=c[c.fin==1]
q=pd.DataFrame(dict(season=CUR,date=p.kickoff_time.astype(str).str[:10],home=p.home,away=p.away,hg=p.home_score,ag=p.away_score,hst=p.get('home_shots_on_target'),ast=p.get('away_shots_on_target'),hxg=p.get('home_expected_goals_xg'),axg=p.get('away_expected_goals_xg')))
# quicker results and kick-off changes from football-data.org; the page still works without them
WORD={'arsenal':'Arsenal','villa':'Aston Villa','bournemouth':'Bournemouth','brentford':'Brentford','brighton':'Brighton','chelsea':'Chelsea','coventry':'Coventry','crystal':'Crystal Palace','everton':'Everton','fulham':'Fulham','hull':'Hull','ipswich':'Ipswich','leeds':'Leeds','liverpool':'Liverpool','manchester city':'Man City','manchester united':'Man United','newcastle':'Newcastle','nottingham':"Nott'm Forest",'sunderland':'Sunderland','tottenham':'Tottenham'}
def club(n):
    n=unicodedata.normalize('NFKD',n or '').lower();return next((v for k,v in WORD.items() if k in n),None)
service='no key';live=[];api=[];key=os.environ.get('FOOTBALL_DATA_KEY','').strip()
if key:
    try:
        rq=urllib.request.Request('https://api.football-data.org/v4/competitions/PL/matches?season=2026',headers={'X-Auth-Token':key})
        js=json.load(urllib.request.urlopen(rq,timeout=40));ko={}
        for x in js['matches']:
            a,z=club(x['homeTeam'].get('name')),club(x['awayTeam'].get('name'))
            if not a or not z:continue
            ko[(a,z)]=x['utcDate'].rstrip('Z');ft=(x.get('score') or {}).get('fullTime') or {}
            if x['status'] in('IN_PLAY','PAUSED','LIVE','SUSPENDED'): # late on the free plan, so the page shows when it was checked
                live.append(dict(home=a,away=z,h=ft.get('home'),a=ft.get('away'),half=x['status']=='PAUSED'))
            if x['status'] in('FINISHED','AWARDED') and ft.get('home') is not None and ft.get('away') is not None:api.append(dict(season=CUR,date=x['utcDate'][:10],home=a,away=z,hg=ft['home'],ag=ft['away']))
        c['kickoff_time']=[ko.get((a,z),v) for a,z,v in zip(c.home,c.away,c.kickoff_time)];service=f'ok ({len(ko)} fixtures, {len(api)} results)'
    except urllib.error.HTTPError as x:service=f'refused (HTTP {x.code})'
    except Exception as x:service='failed ('+type(x).__name__+')'
api=pd.DataFrame(api,columns='season date home away hg ag'.split())
e=pd.read_csv('model/extra.csv');bad=(set(e.home)|set(e.away))-set(nm.values())
if bad:raise SystemExit(f'Unknown club names in extra.csv: {bad}. Use: {sorted(nm.values())}')
e['season']=CUR
# results saved last time, in case a service briefly drops some; anything newer above takes priority
old=json.load(open('site/data.json')) if os.path.exists('site/data.json') else {}
prev=pd.DataFrame(old.get('results',[]),columns='date home away hg ag'.split()).assign(season=CUR)
m=pd.concat([h,q,api,e,prev],ignore_index=True).drop_duplicates(['season','home','away'],keep='first')
m[['hg','ag','hst','ast','hxg','axg']]=m[['hg','ag','hst','ast','hxg','axg']].astype(float);m['date']=pd.to_datetime(m.date);m=m.sort_values(['date','home']).reset_index(drop=True)
# --- ratings model: Poisson attack/defence, 70% goals + 30% shots on target (or expected goals), recent games weigh more
B=dict(xi=.001,w=.3,lam=2.,brk=.6,prom=.3);RHO=-.05
k=(m.hg.sum()+m.ag.sum())/((m.hst.sum()+m.ast.sum())*len(m)/m.hst.notna().sum())
T=sorted(set(m.home)|set(nm.values()));ix={a:i for i,a in enumerate(T)};n=len(T);P=2*n+2
H=m.home.map(ix).values;A=m.away.map(ix).values;day=(m.date-m.date.min()).dt.days.values;si=m.season.map({s:i for i,s in enumerate(SE)}).values
tr=np.where(day>day.max()-1300)[0];W=np.exp(-B['xi']*(day.max()+1-day[tr]))*B['brk']**(len(SE)-1-si[tr])
# where expected goals are known: 40% goals, 10% shots on target, 50% expected goals
xk=m.hxg.notna()&m.axg.notna();kx=float((m.hg[xk].sum()+m.ag[xk].sum())/(m.hxg[xk].sum()+m.axg[xk].sum()))
def mix(g,s,x):
    sg=np.where(np.isnan(s),g,k*np.nan_to_num(s));return np.where(np.isnan(x),(1-B['w'])*g+B['w']*sg,.4*g+.1*sg+.5*kx*np.nan_to_num(x))
y=np.r_[mix(m.hg.values[tr],m.hst.values[tr],m.hxg.values[tr]),mix(m.ag.values[tr],m.ast.values[tr],m.axg.values[tr])]
pr=np.zeros(P)
for a in set(nm.values())-set(m[m.season==SE[-2]].home):pr[ix[a]]=-B['prom'];pr[n+ix[a]]=B['prom']
N=len(tr);r=np.arange(N);X=np.zeros((2*N,P));X[r,H[tr]]=1;X[r,n+A[tr]]=1;X[r,2*n]=1;X[r,2*n+1]=1;X[N+r,A[tr]]=1;X[N+r,n+H[tr]]=1;X[N+r,2*n]=1
w=np.r_[W,W];R=np.full(P,B['lam']);R[2*n:]=1e-3;b=pr.copy();b[2*n:]=.2
for _ in range(30):
    mu=np.exp(X@b);I=(X*(w*mu)[:,None]).T@X+np.diag(R);d=np.linalg.solve(I,X.T@(w*(y-mu))-R*(b-pr));b+=d
    if abs(d).max()<1e-7:break
# the same model using only this season's games
tc=np.where(si==len(SE)-1)[0];sh=lambda g,q_:np.where(np.isnan(q_),g,.4*g+.6*k*np.nan_to_num(q_))
yc=np.r_[sh(m.hg.values[tc],m.hst.values[tc]),sh(m.ag.values[tc],m.ast.values[tc])];Nc=len(tc);rc=np.arange(Nc);Xc=np.zeros((2*Nc,P))
Xc[rc,H[tc]]=1;Xc[rc,n+A[tc]]=1;Xc[rc,2*n]=1;Xc[rc,2*n+1]=1;Xc[Nc+rc,A[tc]]=1;Xc[Nc+rc,n+H[tc]]=1;Xc[Nc+rc,2*n]=1
Rc=np.full(P,3.);Rc[2*n:]=1e-3;b2=np.zeros(P);b2[2*n:]=.2
for _ in range(30):
    mu2=np.exp(Xc@b2);d2=np.linalg.solve((Xc*mu2[:,None]).T@Xc+np.diag(Rc),Xc.T@(yc-mu2)-Rc*b2);b2+=d2
    if abs(d2).max()<1e-7:break
def grid(l,a,K=11):
    g=np.outer(poisson.pmf(np.arange(K),l),poisson.pmf(np.arange(K),a));g[0,0]*=1-l*a*RHO;g[0,1]*=1+l*RHO;g[1,0]*=1+a*RHO;g[1,1]*=1-RHO;return g/g.sum()
def lam(x,z,b=b):x,z=ix[x],ix[z];return np.exp(b[2*n]+b[2*n+1]+b[x]+b[n+z]),np.exp(b[2*n]+b[z]+b[n+x])
def fc(x,z):
    l,a=lam(x,z);g=grid(l,a);hh,aa=round(np.tril(g,-1).sum()*100),round(np.triu(g,1).sum()*100);s=np.unravel_index(g.argmax(),g.shape)
    g2=grid(*lam(x,z,b2));h2,a2=round(np.tril(g2,-1).sum()*100),round(np.triu(g2,1).sum()*100)
    return dict(season=[int(h2),int(100-h2-a2),int(a2)],home=x,away=z,h=int(hh),d=int(100-hh-aa),a=int(aa),score=f'{s[0]}-{s[1]}',over25=int(round(100*(1-sum(g[i,j] for i in range(3) for j in range(3-i))))))
# --- season so far, upcoming games, track record
cur=m[m.season==CUR];done={(a,z):(int(x),int(v)) for a,z,x,v in zip(cur.home,cur.away,cur.hg,cur.ag)};cl=sorted(nm.values())
u=c[[(a,z) not in done for a,z in zip(c.home,c.away)]].sort_values('kickoff_time')
now=dt.datetime.now(dt.timezone.utc)
track=old.get('track',[]);seen={(x['home'],x['away']) for x in track}
for f in old.get('fixtures',[]):
    z=(f['home'],f['away'])
    if z in done and z not in seen:
        s=done[z];o='h' if s[0]>s[1] else 'a' if s[1]>s[0] else 'd';pk=max('hda',key=lambda v:f[v]);tr_={**{v:f[v] for v in('ko','home','away','h','d','a')},'result':f'{s[0]}-{s[1]}','pick':pk,'right':pk==o}
        if f.get('season'):sp_='hda'[int(np.argmax(f['season']))];tr_.update(season=f['season'],spick=sp_,sright=sp_==o)
        if f.get('comb'):cp_='hda'[int(np.argmax(f['comb']))];tr_.update(comb=f['comb'],cpick=cp_,cright=cp_==o)
        track.append(tr_)
fx=[dict(ko=a.kickoff_time,gw=int(a.gw),**fc(a.home,a.away)) for a in u.itertuples() if isinstance(a.kickoff_time,str)][:45]
kick={(f['home'],f['away']):f for f in old.get('fixtures',[])}
# bookmakers' average odds (football-data.co.uk), turned into chances and blended 70/30 with the model
odds={};bookies='ok'
try:
    rq=urllib.request.Request('https://www.football-data.co.uk/fixtures.csv',headers={'User-Agent':'Mozilla/5.0'})
    od=pd.read_csv(io.BytesIO(urllib.request.urlopen(rq,timeout=40).read()),encoding='latin1',on_bad_lines='skip');od.columns=[v.replace('ï»¿','').replace('\ufeff','') for v in od.columns]
    for z in od[od['Div']=='E0'].dropna(subset=['AvgH','AvgD','AvgA']).itertuples():
        v=np.array([1/float(z.AvgH),1/float(z.AvgD),1/float(z.AvgA)]);odds[(z.HomeTeam,z.AwayTeam)]=v/v.sum()
    bookies=f'ok ({len(odds)} games)'
except Exception as x:bookies='failed ('+type(x).__name__+')'
def whole(v):
    v=np.asarray(v,float)/np.sum(v);h_,a_=int(round(v[0]*100)),int(round(v[2]*100));return [h_,100-h_-a_,a_]
for f in fx:
    v=odds.get((f['home'],f['away']))
    if v is None: # keep the last odds seen for this game
        o_=(kick.get((f['home'],f['away'])) or {}).get('odds');v=None if not o_ else np.array(o_)/100
    if v is not None:
        g=grid(*lam(f['home'],f['away']));q_=np.array([np.tril(g,-1).sum(),np.trace(g),np.triu(g,1).sum()]);f['odds']=whole(v);f['comb']=whole(np.exp(.3*np.log(q_)+.7*np.log(np.clip(v,.005,1))))
for i,f in enumerate(fx): # once a game has kicked off, keep the forecast made before it
    if f['ko']<now.strftime('%Y-%m-%dT%H:%M:%S') and (f['home'],f['away']) in kick:fx[i]=kick[(f['home'],f['away'])]
# --- simulate the rest of the season
S=20000;rg=np.random.default_rng(1);D=rg.multivariate_normal(b,np.linalg.inv(I),S)
kk=np.arange(11);lf=np.array([float(np.prod(np.arange(1,i+1))) for i in kk]);lt=np.tril(np.ones((11,11)),-1)
def rng(x,z,N=1500): # 8-in-10 range for each win chance, from the uncertainty in the ratings
    E=D[:N];i,j=ix[x],ix[z];l=np.exp(E[:,2*n]+E[:,2*n+1]+E[:,i]+E[:,n+j])[:,None];a=np.exp(E[:,2*n]+E[:,j]+E[:,n+i])[:,None]
    G=(np.exp(-l)*l**kk/lf)[:,:,None]*(np.exp(-a)*a**kk/lf)[:,None,:];hw=(G*lt).sum((1,2));aw=(G*lt.T).sum((1,2))
    return [int(round(v*100)) for v in(*np.percentile(hw,[10,90]),*np.percentile(aw,[10,90]))]
for f in fx:
    if 'range' not in f:f['range']=rng(f['home'],f['away']);ci={a:i for i,a in enumerate(cl)};pts=np.zeros((S,20));gd=pts.copy();gf=pts.copy()
def add(i,j,g,v):
    pts[:,i]+=3*(g>v)+(g==v);pts[:,j]+=3*(v>g)+(g==v);gd[:,i]+=g-v;gd[:,j]+=v-g;gf[:,i]+=g;gf[:,j]+=v
for(a,z),(g,v) in done.items():add(ci[a],ci[z],np.int64(g),np.int64(v))
p0,g0=pts[0].copy(),gd[0].copy()
for a in cl:
    for z in cl:
        if a!=z and(a,z) not in done:
            i,j=ix[a],ix[z];add(ci[a],ci[z],rg.poisson(np.exp(D[:,2*n]+D[:,2*n+1]+D[:,i]+D[:,n+j])),rg.poisson(np.exp(D[:,2*n]+D[:,j]+D[:,n+i])))
rk=(-(pts*1e6+gd*1e3+gf+rg.random(pts.shape)*.5)).argsort(1).argsort(1)+1;pct=lambda v:round(float(v.mean()*100),1)
tb=[dict(team=a,played=sum(a in z for z in done),pts=int(p0[i]),gd=int(g0[i]),proj=int(round(pts[:,i].mean())),lo=int(np.percentile(pts[:,i],10)),hi=int(np.percentile(pts[:,i],90)),title=pct(rk[:,i]==1),top4=pct(rk[:,i]<=4),releg=pct(rk[:,i]>=18)) for a,i in ci.items()]
tb.sort(key=lambda x:(-x['proj'],-x['pts']))
# --- days since each club's last game, in any competition
G={a:set() for a in cl}
for x in every.itertuples():
    for v in(x.home_team,x.away_team):
        if v==v and nm.get(v) in G and isinstance(x.kickoff_time,str) and x.tournament!='prem':G[nm[v]].add(x.kickoff_time[:10])
for d_,a,z in zip(cur.date,cur.home,cur.away):G[a].add(str(d_)[:10]);G[z].add(str(d_)[:10])
for f in fx:G[f['home']].add(f['ko'][:10]);G[f['away']].add(f['ko'][:10])
for f in fx:
    f['rest']=[]
    for a in(f['home'],f['away']):
        v=[y_ for y_ in G[a] if y_<f['ko'][:10]];f['rest'].append((dt.date.fromisoformat(f['ko'][:10])-dt.date.fromisoformat(max(v))).days if v else None)
# --- team news and usual players (Fantasy Premier League status, minutes and price)
squads=old.get('squads',{});news='ok';GS_A=0.8
try:
    ps=get(F+'playerstats.csv');pl=get(F+'players.csv');gl=int(ps.gw.max());ps=ps.drop_duplicates(['id','gw'],keep='last')
    x=ps[ps.gw==gl].merge(pl[['player_id','player_code','position','team_code','web_name']].rename(columns={'web_name':'nm_'}),left_on='id',right_on='player_id')
    x['club']=x.team_code.map(nm);past=ps[ps.gw==max(gl-6,1)].set_index('id').minutes;x['rec']=x.minutes-x.id.map(past).fillna(0)
    # chance of scoring: last season and this season's expected goals, pulled towards what's normal for the position and price
    GS={"w": 0.6, "k": 8, "z": 0.15, "a": 0.8, "prior": [-2.7346, -1.6366, -0.9244, 0.2412, 0.4955, 0.3672], "f": {"2": 0.837868281391141, "3": 0.897463011530945, "4": 0.8944476006588862}}
    ls=pd.read_csv('model/players_last_season.csv').set_index('code');PO={'Goalkeeper':1,'Defender':2,'Midfielder':3,'Forward':4}
    lg=lambda col,cd:float(ls[col].get(cd,0.))
    usual={a:float(np.mean([v for z in cl if z!=a for v in(lam(a,z)[0],lam(z,a)[1])])) for a in cl}
    def scorer(y_,a):
        po=PO.get(y_.position,1)
        if po==1:return 0.
        lq=np.log(max(y_.now_cost*10-(35 if po==2 else 40),2)/20);prior=np.exp(GS['prior'][po-2]+GS['prior'][po+1]*lq);w_,k_,z_=GS['w'],GS['k'],GS['z'];cd=y_.player_code
        r_=((w_*lg('xg',cd)+float(y_.expected_goals))*(1-z_)+(w_*lg('g',cd)+y_.goals_scored)*z_+k_*prior)/((w_*lg('minutes',cd)+y_.minutes)/90+k_)
        mn=min(90,max(60,y_.minutes/y_.starts)) if y_.starts>=3 else 80
        return round(float(r_*mn/90*GS['f'][str(po)]/usual[a]**GS['a']),4) # times (team's expected goals)**a = his expected goals
    new={}
    for a in cl:
        z=x[(x.club==a)&(x.status!='u')].copy();gm=sum(a in q_ for q_ in done);z['sh']=(.5*z.minutes/(gm*90)+.5*z.rec/max(z.rec.max(),1)).clip(0,1);z['q']=(z.now_cost*10-37).clip(lower=1).round(1)
        z=z.sort_values('sh',ascending=False);rest_=z.iloc[11:][z.iloc[11:].sh>.05];rp=float(rest_.q.median()) if len(rest_) else 10.
        P_=[]
        for y_ in z.itertuples():
            ch=y_.chance_of_playing_next_round;ch=100 if y_.status=='a' else 0 if ch!=ch else int(ch);nw=y_.news if isinstance(y_.news,str) else ''
            big=y_.minutes>=.15*90*gm or y_.now_cost>=6
            if len(P_)<15 or(ch<100 and big) or(y_.now_cost>=6.5 and y_.minutes>=.15*90*gm):P_.append(dict(n=y_.nm_,s=round(float(y_.sh),2),q=float(y_.q),c=ch,st=y_.status,why=nw[:90],big=bool(big),r=scorer(y_,a),pr=float(y_.now_cost),gl=int(y_.goals_scored)))
        new[a]=dict(rep=round(rp,1),players=P_)
    if all(len(v['players'])>=11 for v in new.values()):squads=new
    else:news='incomplete'
except (Exception,SystemExit) as x_:news='failed ('+type(x_).__name__+')'
# --- fantasy football: if anything goes wrong here, the rest of the page still updates
fantasy=old.get('fantasy')
try:
    import fantasy as ff
    fantasy=ff.build(get(F+'playerstats.csv'),get(F+'players.csv'),get(F+'gameweek_summaries.csv'),[(int(z.gw),z.home,z.away,z.kickoff_time) for z in u.itertuples() if isinstance(z.kickoff_time,str)],lam,cl,nm,now)
    print('fantasy: gameweek',fantasy and fantasy['gw'],'players',fantasy and len(fantasy['players']))
except (Exception,SystemExit) as x_:print('fantasy failed:',repr(x_))
# --- family scoreboard, from the private FANTASY_FAMILY setting
family=old.get('family')
if os.environ.get('FANTASY_FAMILY','').strip():
    try:
        import family as fam
        family=fam.build(os.environ['FANTASY_FAMILY'],now);print('family scoreboard:',len(family['people']) if family else 'nobody recognised in the setting','| not found:',len(family['missing']) if family else 0,'| not started yet:',len(family['waiting']) if family else 0)
    except Exception as x_:print('family scoreboard kept from last time:',type(x_).__name__,str(x_)[:12] if isinstance(x_,RuntimeError) else '')
else:family=None
# --- each club's strength: main forecast against this season only (average points a game against the other 19)
def strength(bb):
    w_={a:[] for a in cl}
    for a in cl:
        for z in cl:
            if a!=z:
                g=grid(*lam(a,z,bb));hw,dr,aw=np.tril(g,-1).sum(),np.trace(g),np.triu(g,1).sum();w_[a].append(3*hw+dr);w_[z].append(3*aw+dr)
    return {a:float(np.mean(v)) for a,v in w_.items()}
s1,s2=strength(b),strength(b2);r1={a:i+1 for i,a in enumerate(sorted(cl,key=lambda v:-s1[v]))};r2={a:i+1 for i,a in enumerate(sorted(cl,key=lambda v:-s2[v]))}
compare=sorted([dict(club=a,main=round(s1[a],2),mrank=r1[a],season=round(s2[a],2),srank=r2[a],diff=round(s2[a]-s1[a],2)) for a in cl],key=lambda x_:-x_['diff'])
share=round(float(100*W[si[tr]==len(SE)-1].sum()/W.sum()))
# --- managers
s=pd.read_csv('model/managers.csv',sep='|',names=['mgr','club','a','b'],quoting=3);s['care']=s.mgr.str.endswith('*');s['mgr']=s.mgr.str.rstrip('*');s['a']=pd.to_datetime(s.a);s['b']=pd.to_datetime(s.b.replace('present','2099-01-01'))
sp={a:v.sort_values('a') for a,v in s.groupby('club')};rows=[]
for x in m.itertuples():
    for a,g,v in((x.home,x.hg,x.ag),(x.away,x.ag,x.hg)):
        z=sp[a];z=z[z.a<=x.date];y_=z[z.b>=x.date];z=y_.head(1) if len(y_) else z.tail(1)
        if len(z):rows.append((z.index[0],z.mgr.iloc[0],a,3 if g>v else int(g==v)))
L=pd.DataFrame(rows,columns='sp mgr club pt'.split());M=[]
AC={'Fabian Hurzeler':'Fabian Hürzeler','Sergej Jakirovic':'Sergej Jakirović','Alvaro Arbeloa':'Álvaro Arbeloa','Regis Le Bris':'Régis Le Bris'}
for a in cl:
    z=s[(s.club==a)&(s.b.dt.year==2099)]
    if not len(z):M.append(dict(club=a,manager='Vacant'));continue
    z=z.sort_values('a').iloc[-1];d=L[L.mgr==z.mgr];o=d[d.sp==z.name];f=lambda q:round(float(q.pt.mean()),2) if len(q) else None
    M.append(dict(club=a,manager=AC.get(z.mgr,z.mgr)+(' (interim)' if z.care else ''),since=z.a.strftime('%b %Y'),games=len(d),win=int(round((d.pt==3).mean()*100)) if len(d) else None,ppg=f(d),hgames=len(o),hppg=f(o),before=', '.join(q for q in d.club.unique() if q!=a) or '–'))
M.sort(key=lambda x:-(x.get('ppg') or 0))
Y=[dict(season=f'20{a[:2]}-{a[2:]}',home=int(round((d.hg>d.ag).mean()*100)),draw=int(round((d.hg==d.ag).mean()*100)),away=int(round((d.hg<d.ag).mean()*100)),goals=round(float((d.hg+d.ag).mean()),2)) for a,d in m.groupby('season')]
# scores during games: if the service goes quiet or sends old data, keep the last score seen
stamp=now.strftime('%Y-%m-%dT%H:%M:%SZ');was={(v['home'],v['away']):v for v in old.get('live',[]) if v.get('h') is not None};new_={(v['home'],v['away']):v for v in live if v.get('h') is not None};shown=[]
for f in fx:
    z=(f['home'],f['away']);h_=(now-dt.datetime.fromisoformat(f['ko']).replace(tzinfo=dt.timezone.utc)).total_seconds()/3600
    if not 0<h_<5:continue
    a,b_=new_.get(z),was.get(z)
    if a:shown.append({**a,'at':stamp})
    elif b_:shown.append({**b_,'half':False,'at':b_.get('at',old.get('updated'))})
out=dict(family=family,fantasy=fantasy,results=[[str(d_)[:10],a,z,int(x),int(v)] for d_,a,z,x,v in zip(cur.date,cur.home,cur.away,cur.hg,cur.ag)],updated=now.strftime('%Y-%m-%dT%H:%M:%SZ'),service=service,bookies=bookies,live=shown,news=news,squads=squads,xi_weight=.48,scorer_power=GS_A,matches=len(m),played=len(done),fixtures=fx,projection=tb,managers=M,seasons=Y,track=track,compare=compare,season_share=share,ratings2=dict(base=round(float(b2[2*n]),4),home=round(float(b2[2*n+1]),4),rho=RHO,att={a:round(float(b2[ix[a]]),4) for a in cl},dfn={a:round(float(b2[n+ix[a]]),4) for a in cl}),ratings=dict(base=round(float(b[2*n]),4),home=round(float(b[2*n+1]),4),rho=RHO,att={a:round(float(b[ix[a]]),4) for a in cl},dfn={a:round(float(b[n+ix[a]]),4) for a in cl}),**json.load(open('model/static.json')))
if len(done)<old.get('played',0):raise SystemExit('Fewer results than last time: not writing data.json')
json.dump(out,open('site/data.json','w'),ensure_ascii=False,indent=0)
print('results this season',len(done),'was',old.get('played'));print('table',[(a,int(p0[i])) for a,i in sorted(ci.items(),key=lambda x:-p0[x[1]])])
print('kicked off, no result yet:',[(f['home'],f['away'],f['ko']) for f in fx if f['ko']<now.strftime('%Y-%m-%dT%H:%M:%S')]);print('next',[(f['home'],f['away'],f['h'],f['d'],f['a']) for f in fx[:4]])
print('top',[(x['team'],x['title']) for x in tb[:3]],'track',len(track))
if family and old.get('family'):
    if {**family,'at':0}=={**old['family'],'at':0}:old['family']=family
skip=('updated','service','news','live','bookies');same={k:v for k,v in out.items() if k not in skip}=={k:v for k,v in old.items() if k not in skip}
print('files from the last good copy:',len(fell_back));print('odds:',bookies,'| team news:',news,'| scores service:',service,'| anything new:',not same)
# keep checking while a game is on, awaiting its result (up to 5 hours after kick-off) or about to start (within 2 hours)
hrs=[(dt.datetime.fromisoformat(f['ko']).replace(tzinfo=dt.timezone.utc)-now).total_seconds()/3600 for f in fx]
soon=min([h_ for h_ in hrs if h_>=2],default=99);busy=any(-5<h_<2 for h_ in hrs);watch=busy or soon<72 # a game within three days: wait for it, checking in at least every 5 hours
waiting=any(0<h_<36 and not f.get('comb') for h_,f in zip(hrs,fx));on=any(-2.5<h_<0 for h_ in hrs);print('keep watching:',watch,'| next game in %.1f hours'%soon,'| live:',live)
if os.environ.get('GITHUB_OUTPUT'):open(os.environ['GITHUB_OUTPUT'],'a').write(f"watch={'true' if watch else 'false'}\nwait={300 if on else 900 if busy else int(min(1 if waiting else 5,max(soon-2,.25))*3600)}\n")
if os.environ.get('GITHUB_OUTPUT'):open(os.environ['GITHUB_OUTPUT'],'a').write(f"changed={'false' if same and old.get('service')==service else 'true'}\n")

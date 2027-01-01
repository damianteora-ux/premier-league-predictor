"""Fantasy Premier League: expected points for every player over the next five gameweeks, and the best squad for 100m.
Tested by replaying past seasons, one free transfer a week, no chips and no injury news: see the page."""
import re,datetime as dt,numpy as np,pandas as pd
from scipy.stats import poisson,norm
# A: dict of arrays per player: pos, price, games(club), mins,starts,xg,g,xa,a,bonus,saves,yc,dc(total) this season; L_*: same last season; rm,rs,rn: recent minutes, starts, games
D=dict(wl=.5,k=6.,z=.15,ka=8.,kb=8.,rec=.65,e=.8,af=1.0,ks=5.,kd=5.,sd=.42)
def project(A,lf,lo,us,ud,o=D):
    """expected points for each row. lf/lo: goals expected for/against; us/ud: the club's usual for/against"""
    p=A['pos'];g=lambda n:(A[n]+o['wl']*A['L_'+n]);m90=(A['mins']+o['wl']*A['L_mins'])/90
    lq=np.log(np.maximum(A['price']-np.where(p<=2,3.5,4.0),.2)/2)
    pg=np.select([p==2,p==3,p==4],[np.exp(-2.7346+.2412*lq),np.exp(-1.6366+.4955*lq),np.exp(-.9244+.3672*lq)],0.)
    pa=np.select([p==2,p==3,p==4],[np.exp(-2.5+.5*lq),np.exp(-1.75+.5*lq),np.exp(-2.1+.3*lq)],0.003)
    rg=(g('xg')*(1-o['z'])+g('g')*o['z']+o['k']*pg)/(m90+o['k']);ra=(g('xa')*(1-o['z'])*1.25+g('a')*o['z']+o['ka']*pa)/(m90+o['ka'])
    pb=np.select([p==1,p==2,p==3],[.22,.2,.25],.35)*np.clip(1+.6*lq,.5,2.5);rb=(g('bonus')+o['kb']*pb)/(m90+o['kb'])
    rs=(g('saves')+o['ks']*2.9)/(m90+o['ks'])*(p==1);ry=(g('yc')+6*np.select([p==1,p==4],[.06,.14],.19))/(m90+6)
    # chance of starting and minutes: recent games count most
    ss=A['starts']/np.maximum(A['games'],1);rr=A['rs']/np.maximum(A['rn'],1);ps=np.clip(o['rec']*rr+(1-o['rec'])*ss,0,1)*.97
    sm=np.maximum(A['games']-A['starts'],0);sub=np.clip((A['mins']-A['starts']*82)/np.maximum(sm,1)/25,0,.8)
    ms=np.clip((A['mins']-sub*sm*20+80*3)/(A['starts']+3),60,90);p60=ps*np.clip((ms-45)/40,.4,.97);pl=ps+(1-ps)*sub;em=(ps*ms+(1-ps)*sub*20)/90
    f=(lf/us)**o['e'];cs=np.exp(-lo);Z=poisson.cdf;c2=sum(1-Z(k-1,lo) for k in(2,4,6))
    pts=pl+p60+em*f*(rg*np.select([p==1,p==2,p==3],[10,6,5],4)+ra*3)+p60*cs*np.select([p<=2,p==3],[4,1],0)-(p<=2)*c2*em-ry*em
    pts=pts+em*np.where(p==1,np.maximum(rs*(lo/ud)**.6/3-.33*.0-.25,.1),0)+em*rb*np.where(p<=2,(.45+.55*cs/np.exp(-ud)),f)
    if 'dc' in A: # tackles, blocks, clearances (and recoveries): 2 points for reaching 10 (defenders) or 12
        ok=p>=2;rd=(A['dc']+o['wl']*A['L_dc']+o['kd']*np.select([p==2,p==3],[8.,7.5],4.))/(m90+o['kd']);th=np.where(p==2,10,12);mu=rd*ms/90;pts=pts+ok*2*ps*(1-norm.cdf((th-.5-mu)/(o['sd']*np.maximum(mu,1)+.8)))
    return pts,ps
from scipy.optimize import milp,LinearConstraint,Bounds
from scipy.sparse import lil_matrix
def xi(pos,e):
    """best eleven: returns indices, captain first is the highest"""
    o=np.argsort(-e);by={p:[i for i in o if pos[i]==p] for p in(1,2,3,4)};best=(-1e9,None)
    for d in(3,4,5):
        for m in(2,3,4,5):
            f=10-d-m
            if 1<=f<=3 and len(by[2])>=d and len(by[3])>=m and len(by[4])>=f and by[1]:
                s=by[1][:1]+by[2][:d]+by[3][:m]+by[4][:f];v=e[s].sum()
                if v>best[0]:best=(v,s)
    return best
def value(pos,E,w):
    """E players x weeks: weighted best eleven + captain + a little for the bench"""
    t=0
    for j,ww in enumerate(w):
        v,s=xi(pos,E[:,j])
        if s is None:return -1e9
        t+=ww*(v+E[s,j].max()+.12*(E[:,j].sum()-v))
    return t
def squad(pos,club,price,E,w,budget=100.,bench=.12):
    n,H=E.shape;nv=n*(1+2*H);c=np.zeros(nv);rows=[];lo=[];hi=[]
    for j in range(H):
        c[:n]-=w[j]*bench*E[:,j];c[n*(1+2*j):n*(2+2*j)]=-w[j]*(1-bench)*E[:,j];c[n*(2+2*j):n*(3+2*j)]=-w[j]*E[:,j]
    def add(cols,vals,a,b):rows.append((cols,vals));lo.append(a);hi.append(b)
    a=np.arange(n);add(a,np.ones(n),15,15);add(a,price,0,budget+1e-6)
    for p,k in((1,2),(2,5),(3,5),(4,3)):add(a[pos==p],np.ones((pos==p).sum()),k,k)
    for q in set(club):add(a[club==q],np.ones((club==q).sum()),0,3)
    for j in range(H):
        x=n*(1+2*j);y=n*(2+2*j);add(x+a,np.ones(n),11,11);add(y+a,np.ones(n),1,1)
        for p,l,h in((1,1,1),(2,3,5),(3,2,5),(4,1,3)):add(x+a[pos==p],np.ones((pos==p).sum()),l,h)
        for i in range(n):add([x+i,i],[1,-1],-1,0);add([y+i,x+i],[1,-1],-1,0)
    M=lil_matrix((len(rows),nv))
    for r,(co,v) in enumerate(rows):M[r,co]=v
    r=milp(c,constraints=LinearConstraint(M.tocsr(),lo,hi),integrality=np.ones(nv),bounds=Bounds(0,1),options=dict(time_limit=60,mip_rel_gap=.002));return np.where(r.x[:n]>.5)[0]
H_=5;W_=.85**np.arange(H_)
COL=dict(mins='minutes',starts='starts',xg='expected_goals',g='goals_scored',xa='expected_assists',a='assists',bonus='bonus',saves='saves',yc='yellow_cards',dc='defensive_contribution')
MON={m:i+1 for i,m in enumerate('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split())}
def back(news,now):
    """the date a player is due back, if the news gives one"""
    z=re.search(r'(?:back|until) (\d{1,2}) ([A-Z][a-z]{2})',news or '')
    if not z or z[2] not in MON:return None
    d=dt.date(now.year,MON[z[2]],int(z[1]));return d.replace(year=d.year+1) if (now.date()-d).days>150 else d
def build(ps,pl,gs,fixtures,lam,cl,nm,now):
    """ps: season totals by gameweek; gs: gameweeks; fixtures: (gw,home,away,kick-off) still to play"""
    gs=gs.drop_duplicates('id',keep='last').set_index('id');dl=pd.to_datetime(gs.deadline_time,utc=True);nxt=dl[dl>now]
    if not len(nxt):return None
    nx=int(nxt.idxmin());weeks=[w for w in range(nx,nx+H_) if w<=38]
    ps=ps.sort_values('gw').drop_duplicates(['id','gw'],keep='last');gl=int(ps.gw.max());x=ps[ps.gw==gl].merge(pl[['player_id','player_code','position','team_code','web_name']].rename(columns={'web_name':'nm_'}),left_on='id',right_on='player_id')
    x['club']=x.team_code.map(nm);x=x[x.club.isin(cl)&(x.status!='u')&x.position.isin(['Goalkeeper','Defender','Midfielder','Forward'])].reset_index(drop=True)
    # games each club has played in each gameweek, worked out from its players' minutes
    M=ps.pivot(index='id',columns='gw',values='minutes').ffill(axis=1);S=ps.pivot(index='id',columns='gw',values='starts').ffill(axis=1)
    new=M.fillna(0).diff(axis=1);new.iloc[:,0]=M.iloc[:,0];tm=pl.set_index('player_id').team_code.map(nm);played=(new.groupby(new.index.map(tm)).sum()/990).round()
    here=ps.groupby('id').gw.min();gw_=list(M.columns);r0=gw_[-5] if len(gw_)>5 else None
    g_=lambda i,c,f:float(sum(played.loc[c,w] for w in gw_ if w>=f));games=np.array([max(g_(i,c,here[i]),1) for i,c in zip(x.id,x.club)])
    rn=np.array([g_(i,c,max(here[i],(r0+1) if r0 else gw_[0])) for i,c in zip(x.id,x.club)])
    st0=x.id.map(S[r0]).fillna(0).values if r0 else 0.;rs=x.starts.values-st0
    # games missed while injured or banned don't count against a player: on 826 past returns this cut the error in predicting who starts by about a quarter
    Q=ps.pivot(index='id',columns='gw',values='status');V=ps.pivot(index='id',columns='gw',values='chance_of_playing_next_round');ns=S.fillna(0).diff(axis=1);ns.iloc[:,0]=S.iloc[:,0].fillna(0)
    ot=Q.isin(['i','s','n','u'])|((V==0)&(Q!='a'));ms=(ot|ot.shift(1,axis=1).fillna(False).astype(bool))&(ns<=0)
    lost=lambda i,c,f:float(sum(played.loc[c,w] for w in gw_ if w>=f and ms.loc[i,w]))
    ma=np.array([lost(i,c,here[i]) for i,c in zip(x.id,x.club)]);mi=np.array([lost(i,c,max(here[i],(r0+1) if r0 else gw_[0])) for i,c in zip(x.id,x.club)])
    games=np.maximum(games-ma,1);own=np.minimum(x.starts.values/games,.93);hurt=mi>0;rs=np.where(hurt,rs+2*own,rs);rn=np.where(hurt,rn-mi+2,rn)
    ls=pd.read_csv('model/fantasy_last_season.csv').set_index('code');A={k:x[v].fillna(0).values.astype(float) for k,v in COL.items()};A.update({'L_'+k:x.player_code.map(ls[k]).fillna(0).values.astype(float) for k in COL})
    pos=x.position.map({'Goalkeeper':1,'Defender':2,'Midfielder':3,'Forward':4}).values;price=x.now_cost.values.astype(float)
    A.update(pos=pos,price=price,games=games,rs=np.minimum(rs,rn),rn=rn)
    us={a:np.mean([v for z in cl if z!=a for v in(lam(a,z)[0],lam(z,a)[1])]) for a in cl};ud={a:np.mean([v for z in cl if z!=a for v in(lam(a,z)[1],lam(z,a)[0])]) for a in cl}
    E=np.zeros((len(x),len(weeks)));opp={a:['']*len(weeks) for a in cl};first={}
    for w,h,a,ko in fixtures:
        if w not in weeks:continue
        j=weeks.index(w);l,m=lam(h,a);first.setdefault((h,j),ko[:10]);first.setdefault((a,j),ko[:10])
        for c,o_,s,lf,lo in((h,a,'H',l,m),(a,h,'A',m,l)):
            opp[c][j]+=(' + ' if opp[c][j] else '')+f'{o_} ({s})';k=(x.club==c).values
            if k.any():E[k,j]+=project({q:v[k] for q,v in A.items()},np.full(k.sum(),lf),np.full(k.sum(),lo),np.full(k.sum(),us[c]),np.full(k.sum(),ud[c]))[0]
    ch=[]
    for i,y in enumerate(x.itertuples()): # injuries and bans: out until the date given, otherwise a cautious guess
        c=y.chance_of_playing_next_round;c=100 if y.status=='a' else 0 if c!=c else int(c);b=back(y.news if isinstance(y.news,str) else '',now);ch.append(c)
        for j in range(len(weeks)):
            if c==100:break
            d=first.get((y.club,j))
            if b and d:f=0. if d<b.isoformat() else 1. if y.status=='s' else max(c/100,.7)
            elif c==0:f=(0,0,.15,.3,.4)[j]
            else:f=c/100 if j==0 else .5+c/200
            E[i,j]*=f
    ch=np.array(ch);E=np.nan_to_num(E);w=W_[:len(weeks)];tv=E@w;keep=np.zeros(len(x),bool)
    for p_ in(1,2,3,4):
        k=np.where(pos==p_)[0];keep[k[np.argsort(-tv[k])[:45]]]=1;keep[k[np.argsort(price[k]-tv[k]/50)[:8]]]=1
    k=np.where(keep)[0];z=k[squad(pos[k],x.club.values[k],price[k],E[k],w)]
    P_=[[int(y.id),y.nm_,cl.index(y.club),int(pos[i]),round(float(price[i]),1),int(ch[i]),[round(float(v),1) for v in E[i]],int(y.total_points),(y.news if isinstance(y.news,str) else '')[:80]] for i,y in enumerate(x.itertuples())]
    return dict(gw=nx,deadline=dl[nx].strftime('%Y-%m-%dT%H:%M:%SZ'),weeks=weeks,w=[round(float(v),3) for v in w],clubs=cl,opp=opp,best=[int(v) for v in x.id.values[z]],players=P_)

"""Experiment readout, robustness checks and bonus analysis. Run after run_pipeline.py."""
import json, pathlib, duckdb, numpy as np, pandas as pd
from scipy import stats
root = pathlib.Path(__file__).parent
con = duckdb.connect(str(root/"outputs/zippto.duckdb"), read_only=True)
R = {}
# One row per ASSIGNED customer (users with zero orders stay in: "intention to treat")
u = con.execute("""
SELECT e.customer_id, e.experiment_group='free_delivery' AS t, c.city, c.signup_date,
 count(o.order_id) FILTER (o.since_launch AND o.is_night) n_orders,
 coalesce(sum(o.gmv) FILTER (o.since_launch AND o.is_night),0) n_gmv,
 coalesce(sum(o.variable_margin) FILTER (o.since_launch AND o.is_night),0) n_margin,
 count(o.order_id) FILTER (o.since_launch AND NOT o.is_night) d_orders,
 coalesce(sum(o.variable_margin) FILTER (o.since_launch AND NOT o.is_night),0) d_margin,
 count(o.order_id) FILTER (NOT o.since_launch) pre_orders,
 coalesce(sum(o.gmv) FILTER (NOT o.since_launch),0) pre_gmv
FROM experiment e JOIN customers c USING(customer_id) LEFT JOIN orders o USING(customer_id)
GROUP BY ALL ORDER BY 1""").df()
u['conv'] = (u.n_orders>0).astype(float); u['rep']=(u.n_orders>1).astype(float)
u['tot_margin'] = u.n_margin+u.d_margin; u['any_pre']=(u.pre_orders>0).astype(float)
T, C = u[u.t], u[~u.t]; nT, nC = len(T), len(C)
def diff(a,b):
    d=a.mean()-b.mean(); va,vb=a.var()/len(a),b.var()/len(b); se=np.sqrt(va+vb)
    df=se**4/(va**2/(len(a)-1)+vb**2/(len(b)-1)); k=stats.t.ppf(.975,df)
    # CI for % lift (delta method)
    r=a.mean()/b.mean(); rs=np.sqrt(va/b.mean()**2+a.mean()**2*vb/b.mean()**4)
    return dict(free=a.mean(),control=b.mean(),diff=d,lo=d-k*se,hi=d+k*se,p=2*stats.t.sf(abs(d/se),df),lift=100*(r-1),lift_lo=100*(r-1-1.96*rs),lift_hi=100*(r-1+1.96*rs))
def ratio(num,den):   # per-order averages, clustered by customer
    def f(g):
        r=g[num].sum()/g[den].sum(); e=g[num]-r*g[den]; return r, np.sqrt(len(g)*e.var())/g[den].sum()
    (a,sa),(b,sb)=f(T),f(C); se=np.hypot(sa,sb); d=a-b
    return dict(free=a,control=b,diff=d,lo=d-1.96*se,hi=d+1.96*se,p=2*stats.norm.sf(abs(d/se)))
R['srm']=dict(free=nT,control=nC,p=stats.binomtest(nT,nT+nC,.5).pvalue)
R['balance']={k:diff(T[k],C[k]) for k in ['pre_orders','pre_gmv','any_pre']}
R['city_p']=stats.chi2_contingency(pd.crosstab(u.city,u.t))[1]
sd=pd.to_datetime(u.signup_date); R['signup_p']=stats.ttest_ind(sd[u.t].astype('int64')/8.64e10,sd[~u.t].astype('int64')/8.64e10,equal_var=False).pvalue
R['effects']={'conversion':diff(T.conv,C.conv),'night_orders_per_user':diff(T.n_orders,C.n_orders),
 'orders_per_night_buyer':ratio('n_orders','conv'),'aov':ratio('n_gmv','n_orders'),
 'margin_per_night_order':ratio('n_margin','n_orders'),'night_margin_per_user':diff(T.n_margin,C.n_margin),
 'repeat_rate':ratio('rep','conv'),'day_orders_per_user':diff(T.d_orders,C.d_orders),'day_margin_per_user':diff(T.d_margin,C.d_margin),'total_margin_per_user':diff(T.tot_margin,C.tot_margin)}
# Same test adjusted for pre-launch orders (CUPED), a robustness check
for k in ['n_orders','d_orders','tot_margin']:
    x=u.pre_orders; th=np.cov(u[k],x)[0,1]/x.var(); a=u[k]-th*(x-x.mean()); R['effects'][k+'_cuped']=diff(a[u.t],a[~u.t])
# Regression with every pre-launch covariate, because two of them were slightly unbalanced
import statsmodels.formula.api as smf
u['tenure']=(pd.Timestamp('2026-09-28')-sd).dt.days; u['tt']=u.t.astype(int)
f=smf.ols('n_orders ~ tt + pre_orders + any_pre + tenure + city',u).fit(cov_type='HC1')
R['adjusted']=dict(diff=f.params['tt'],lo=f.conf_int().loc['tt',0],hi=f.conf_int().loc['tt',1],lift=100*f.params['tt']/C.n_orders.mean())
R['tenure']=dict(free=u.tenure[u.t].mean(),control=u.tenure[~u.t].mean())
# Novelty: lift by week
wk=con.execute("""SELECT customer_id, week_no-8 w, count(*) n FROM orders WHERE since_launch AND is_night GROUP BY ALL""").df()
P=wk.pivot(index='customer_id',columns='w',values='n').reindex(u.customer_id).fillna(0)
P.index=u.index; rows=[]
for w in range(1,9): rows.append({'week':w,**diff(P.loc[u.t,w],P.loc[~u.t,w])})
R['weekly']=rows
e=P[[1,2,3,4]].sum(axis=1);l=P[[5,6,7,8]].sum(axis=1)
R['first4']=diff(e[u.t],e[~u.t]);R['last4']=diff(l[u.t],l[~u.t])
rng=np.random.default_rng(1)
Pt,Pc=P[u.t].to_numpy(),P[~u.t].to_numpy()
def slope(a,b): return np.polyfit(range(1,9),100*(a.mean(0)/b.mean(0)-1),1)[0]
bs=[slope(Pt[rng.integers(0,nT,nT)],Pc[rng.integers(0,nC,nC)]) for _ in range(1000)]
R['trend']=dict(slope=slope(Pt,Pc),lo=np.percentile(bs,2.5),hi=np.percentile(bs,97.5))
def l4(a,b): return 100*(a[:,4:].sum()/len(a)/(b[:,4:].sum()/len(b))-a[:,:4].sum()/len(a)/(b[:,:4].sum()/len(b)))
b2=[l4(Pt[rng.integers(0,nT,nT)],Pc[rng.integers(0,nC,nC)]) for _ in range(1000)]
R['late_minus_early']=dict(pp=l4(Pt,Pc),lo=np.percentile(b2,2.5),hi=np.percentile(b2,97.5))
# Per city
R['city']={c:diff(T.n_orders[T.city==c],C.n_orders[C.city==c]) for c in sorted(u.city.unique())}
# Habit: day orders before vs after launch for night buyers and everyone else
u['nb']=u.n_orders>0
R['habit']={('night_buyers' if k else 'others'):dict(users=len(g),day_before=g.pre_orders.mean(),day_after=g.d_orders.mean()) for k,g in u.groupby('nb')}
ch=u.d_orders-u.pre_orders; R['habit_did']=diff(ch[u.nb],ch[~u.nb])
json.dump(R,open(root/'outputs/experiment.json','w'),indent=1,default=float)
if __name__=='__main__':
    p=lambda d:{k:round(float(v),4) for k,v in d.items()}
    for k,v in R.items():
        if isinstance(v,list): [print(k,p(x)) for x in v]
        elif isinstance(v,dict) and isinstance(next(iter(v.values())),dict): [print(k,kk,p(x)) for kk,x in v.items()]
        elif isinstance(v,dict): print(k,p(v))
        else: print(k,v)

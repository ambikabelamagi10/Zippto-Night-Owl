"""Decision scenarios, sensitivities and 4-week night forecast."""
import json, pathlib, duckdb, numpy as np, pandas as pd
root=pathlib.Path(__file__).parent; con=duckdb.connect(str(root/"outputs/zippto.duckdb"),read_only=True); q=lambda s:con.execute(s).df()
B={}
# Scenario: every user behaves like the control group (Rs 25 night fee)
c=q("""WITH u AS (SELECT c.city,e.experiment_group g,count(*) users FROM experiment e JOIN customers c USING(customer_id) GROUP BY ALL),
 n AS (SELECT city,experiment_group g,count(*) orders,sum(variable_margin) m FROM orders WHERE is_night GROUP BY ALL)
 SELECT * FROM u JOIN n USING(city,g)""")
rows=[]
for city,g in c.groupby('city'):
    U=g.users.sum(); ctl=g[g.g=='control'].iloc[0]; fix=4*56*2300
    o,m=ctl.orders/ctl.users*U, ctl.m/ctl.users*U
    rows.append(dict(city=city,now_orders=g.orders.sum(),now_total=g.m.sum()-fix,fee_orders=o,fee_total=m-fix,fee_per_order=(m-fix)/o,fee_orders_per_store_night=o/224,breakeven_orders_per_store_night=2300/(ctl.m/ctl.orders),two_store_total=m-fix/2))
s=pd.DataFrame(rows); B['scenario']=s.to_dict('records'); print(s.round(2).to_string()); print(s.sum(numeric_only=True).round(0).to_dict())
# Uncertainty of the fee scenario: resample control customers by city
cu=q("""SELECT c.city,coalesce(sum(o.variable_margin) FILTER (o.is_night),0) m FROM experiment e JOIN customers c USING(customer_id) LEFT JOIN orders o USING(customer_id)
 WHERE e.experiment_group='control' GROUP BY c.city,e.customer_id""")
B['fee_ci']={}
for city,g in cu.groupby('city'):
    U=c[c.city==city].users.sum(); se=U*g.m.std()/np.sqrt(len(g)); B['fee_ci'][city]=[U*g.m.mean()-515200-1.96*se,U*g.m.mean()-515200+1.96*se]
print(B['fee_ci'])
# Sensitivities
B['late_refund']=q("SELECT avg(refund_amount) r FROM orders WHERE is_night").r[0]
B['signup_gap_days']=q("SELECT avg(date_diff('day',signup_date,DATE '2026-09-28')) FILTER (experiment_group='free_delivery')-avg(date_diff('day',signup_date,DATE '2026-09-28')) FILTER (experiment_group='control') d FROM experiment JOIN customers USING(customer_id)").d[0]
print(B['late_refund'],B['signup_gap_days'])
# Forecast: launch bump excluded; rolling-origin backtest picks the method
d=q("SELECT order_date dt,count(*) n FROM orders WHERE is_night GROUP BY 1 ORDER BY 1"); y=d.n.to_numpy(float); w=y.reshape(8,7).sum(1)
B['weekly']=w.tolist()
def f_mean(h):return h[-28:].mean()*7
def f_last(h):return h[-7:].sum()
def f_trend(h):
    b=np.polyfit(np.arange(len(h)),h,1);return np.polyval(b,np.arange(len(h),len(h)+7)).sum()
B['backtest_mape']={k:float(np.mean([abs(f(y[:7*i])-w[i])/w[i] for i in (4,5,6,7)])*100) for k,f in dict(mean_4w=f_mean,last_week=f_last,trend=f_trend).items()}
h=y[-28:]; mu=h.mean(); sd=h.std(ddof=1); half=2.05*sd*np.sqrt(7+49/28)   # noise in the coming week + error in the mean
B['forecast']=dict(per_week=mu*7,lo=mu*7-half,hi=mu*7+half,four_weeks=mu*28,lo4=mu*28-2.05*sd*np.sqrt(28+28),hi4=mu*28+2.05*sd*np.sqrt(56))
print(B['weekly'],B['backtest_mape'],B['forecast'])
json.dump(B,open(root/'outputs/bonus.json','w'),indent=1,default=float)

"""Second, independent calculation of all 12 answers in plain pandas (shares no code with the SQL).
Usage: python verify.py <raw_data_folder>"""
import sys, json, pandas as pd, numpy as np
d = (sys.argv[1] if len(sys.argv) > 1 else "raw") + "/"
o = pd.read_csv(d+"orders.csv"); cs = json.load(open(d+"cost_sheet.json"))
print("Q10 duplicates", o.order_id.duplicated().sum()); utc = o.created_at.str.endswith("Z"); print("Q11 UTC rows", utc.sum())
ist = pd.concat([pd.to_datetime(o.created_at[utc]).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None), pd.to_datetime(o.created_at[~utc])])
o["ist"] = ist.sort_index(); o = o.drop_duplicates("order_id")
ref = o[o.status == "REFUNDED"].assign(k=lambda x: x.order_id.str[:-2]).set_index("k").gmv.mul(-1)
s = pd.read_csv(d+"stores.csv").set_index("store_id")
x = o[(o.status == "DELIVERED") & (o.customer_id != "C_TEST_QA")].copy()   # test orders found by customer, not by flag
x["city"] = x.store_id.map(s.city)                                         # city from the store, not from the messy text
x["refund"] = x.order_id.map(ref).fillna(0); print("Q1 delivered", len(x))
x = x[x.ist >= "2026-09-28"]; x["night"] = x.ist.dt.hour.lt(4)
rc = pd.read_csv(d+"cost_rider_by_hour.csv").set_index("hour").iloc[:, 0]
x["m"] = .22*(x.gmv-x.discount)+x.delivery_fee-x.ist.dt.hour.map(rc)-7
print("Q2\n", (x.gmv-x.refund).groupby(x.city).sum().sort_values(ascending=False).round(2)); print("Q3", round(100*x.night.mean(), 2))
g = x.groupby("night"); print("Q4", g.gmv.mean().round(2).to_dict())
print("Q5", (100*(x.delivered_minutes <= x.promised_minutes).groupby(x.night).mean()).round(2).to_dict())
n = x[x.night]; days = 56; print("Q6 night", round((n.m.sum()-16*days*2300)/len(n), 2), "day", round(x[~x.night].m.mean(), 2))
print("Q7", ((n.groupby("city").m.sum()-4*days*2300)/n.groupby("city").size()).round(2).to_dict())
k = n.customer_id.value_counts(); print("Q8", round(100*(k >= 2).mean(), 2)); print("Q9", (100*g.refund.sum()/g.gmv.sum()).round(2).to_dict())
e = pd.read_csv(d+"experiment_assignment.csv").set_index("customer_id").experiment_group
pu = n.customer_id.map(e).value_counts()/e.value_counts(); print("Q12", pu.round(4).to_dict(), "lift", round(100*(pu["free_delivery"]/pu["control"]-1), 2))

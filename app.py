import json, pathlib
import numpy as np, pandas as pd, plotly.graph_objects as go, streamlit as st
import ask

ROOT = pathlib.Path(__file__).parent
st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")
BLUE, ORANGE, GREY = "#257de0", "#f47230", "#9c9c9c"
GCOL = {"free_delivery": BLUE, "control": ORANGE}; GNAME = {"free_delivery": "Free delivery", "control": "Control"}
BANDS = ["00-04 Night", "06-12 Morning", "12-17 Afternoon", "17-22 Evening", "22-24 Late evening"]
METRICS = ["Orders", "GMV", "AOV", "Margin per order", "Repeat rate %", "On-time %"]

@st.cache_data
def load():
    d = pd.read_parquet(ROOT / "data/orders_clean.parquet")
    for c in ["city", "store_id", "hour_band", "experiment_group"]: d[c] = d[c].astype("category")
    return d, json.load(open(ROOT / "outputs/experiment.json")), json.load(open(ROOT / "outputs/bonus.json"))
df, X, B = load()

def inr(v, dec=0):
    if v is None or pd.isna(v): return "–"
    s, a = ("-" if v < 0 else ""), abs(v)
    if a >= 1e7: return f"{s}₹{a/1e7:.2f} Cr"
    if a >= 1e5: return f"{s}₹{a/1e5:.2f} L"
    return f"{s}₹{a:,.{dec}f}"
def show(m, v):
    if v is None or pd.isna(v): return "–"
    return inr(v) if m in ("GMV",) else inr(v, 2) if m in ("AOV", "Margin per order") else f"{v:.1f}%" if "%" in m else f"{v:,.0f}"
def table(d, by):
    g = d.groupby(by, observed=True)
    t = pd.DataFrame({"Orders": g.size(), "GMV": g.gmv.sum().round(), "AOV": g.gmv.mean(), "Margin per order": g.margin.mean(), "On-time %": 100 * g.on_time.mean()})
    k = d.groupby([by, "customer_id"], observed=True).size()
    t.insert(4, "Repeat rate %", 100 * (k >= 2).groupby(level=0, observed=True).mean()); return t
FMT = {"Orders": st.column_config.NumberColumn(format="localized"), "GMV": st.column_config.NumberColumn("GMV (₹)", format="localized", step=1),
       "AOV": st.column_config.NumberColumn("AOV (₹)", format="%.2f"), "Margin per order": st.column_config.NumberColumn("Margin per order (₹)", format="%.2f"),
       "Repeat rate %": st.column_config.NumberColumn(format="%.1f"), "On-time %": st.column_config.NumberColumn(format="%.1f")}
def style(f, h=320, y="", x=""):
    f.update_layout(height=h, margin=dict(l=10, r=10, t=30, b=10), plot_bgcolor="white", legend=dict(orientation="h", y=1.12, x=0), yaxis_title=y, xaxis_title=x, bargap=.35, hoverlabel=dict(bgcolor="white"))
    f.update_yaxes(gridcolor="#ececec", zerolinecolor="#888"); f.update_xaxes(showgrid=False); return f

st.title("🌙 Zippto Night Owl")
st.caption("Night = 00:00–04:00 IST · launched 28 Sep 2026 (week 9) · cleaned, delivered orders only")
t1, t2, t3, t4 = st.tabs(["Dashboard", "Experiment", "Decision & forecast", "Ask the data"])

with t1:
    a, b, c, e = st.columns([1.2, 1.4, 1.2, 1])
    cities = a.multiselect("City", sorted(df.city.cat.categories), placeholder="All cities")
    bands = b.multiselect("Hour band (IST)", BANDS, placeholder="All hours")
    weeks = c.slider("Week", 1, 16, (9, 16), help="Weeks 9–16 are after the night launch")
    grp = e.selectbox("Experiment group", ["All", "Free delivery", "Control"])
    d = df[df.week_no.between(*weeks)]
    if cities: d = d[d.city.isin(cities)]
    if bands: d = d[d.hour_band.isin(bands)]
    if grp != "All": d = d[d.experiment_group == {v: k for k, v in GNAME.items()}[grp]]
    if d.empty: st.warning("No orders match these filters. Night orders only exist from week 9."); st.stop()
    m = ask.measure(d)
    for col, k in zip(st.columns(6), METRICS): col.metric(k, show(k, m[k]))
    st.caption("Margin per order = 22% of (GMV − discount) + delivery fee − rider − packaging − night store cost share. Repeat rate = customers with 2+ orders in the selection. "
               "Night promises 15 minutes and day promises 10, so on-time % is not like for like.")
    metric = st.selectbox("Metric to chart", METRICS, index=3)
    l, r = st.columns(2)
    for col, by, ttl in [(l, "hour_band", "hour band"), (r, "week_no", "week")]:
        t = table(d, by); vals = t[metric]
        f = go.Figure()
        if by == "week_no":
            f.add_scatter(x=vals.index, y=vals, mode="lines+markers", line=dict(color=BLUE, width=2), marker_size=8, hovertemplate="Week %{x}: %{y:,.2f}<extra></extra>")
            if weeks[0] < 9 <= weeks[1]: f.add_vline(x=8.5, line_dash="dot", line_color=GREY, annotation_text="Night launch")
            f.update_xaxes(dtick=1)
        else:
            f.add_bar(x=vals.index.astype(str), y=vals, marker_color=BLUE, text=[show(metric, v) for v in vals], textposition="outside", cliponaxis=False, hovertemplate="%{x}: %{y:,.2f}<extra></extra>")
        col.subheader(f"{metric} by {ttl}"); col.plotly_chart(style(f), width="stretch", key=by)
    st.subheader("Drill down")
    st.caption("Click a city row to see its stores, then a store row to see its orders.")
    ct = table(d, "city").reset_index()
    s1 = st.dataframe(ct, hide_index=True, width="stretch", column_config=FMT, on_select="rerun", selection_mode="single-row", key="city_tbl").selection.rows
    if s1 and s1[0] < len(ct):
        city = ct.city[s1[0]]; stt = table(d[d.city == city], "store_id").reset_index(); st.markdown(f"**Stores in {city}**")
        s2 = st.dataframe(stt, hide_index=True, width="stretch", column_config=FMT, on_select="rerun", selection_mode="single-row", key=f"st_{city}").selection.rows
        if s2 and s2[0] < len(stt):
            sid = stt.store_id[s2[0]]; st.markdown(f"**Latest 500 orders at {sid}**")
            st.dataframe(d[d.store_id == sid].sort_values("created_ist", ascending=False).head(500)[["order_id", "created_ist", "hour_band", "experiment_group", "gmv", "discount", "delivery_fee", "rider_cost", "store_cost_share", "margin", "refund_amount", "promised_minutes", "delivered_minutes"]].round(2), hide_index=True, width="stretch")

with t2:
    E = X["effects"]; n = E["night_orders_per_user"]
    st.subheader("Free delivery raised night orders, but the lift faded to zero and it cost margin")
    c1, c2, c3 = st.columns(3)
    c1.metric("Night orders per user", f"+{n['lift']:.1f}%", f"95% CI {n['lift_lo']:.1f}% to {n['lift_hi']:.1f}%", delta_color="off", delta_arrow="off")
    w = E["night_margin_per_user"]; c2.metric("Night margin per user", f"-₹{abs(w['diff']):.2f}", f"95% CI -₹{abs(w['lo']):.2f} to -₹{abs(w['hi']):.2f}", delta_color="off", delta_arrow="off")
    k = X["weekly"][-1]; c3.metric("Lift in week 8", f"{abs(k['lift']):.1f}%", f"95% CI {k['lift_lo']:.1f}% to {k['lift_hi']:.1f}%", delta_color="off", delta_arrow="off")
    W = pd.DataFrame(X["weekly"]); l, r = st.columns(2)
    f = go.Figure()
    for g, key in [("free_delivery", "free"), ("control", "control")]:
        f.add_scatter(x=W.week, y=W[key], name=GNAME[g], mode="lines+markers", line=dict(color=GCOL[g], width=2), marker_size=8, hovertemplate="%{y:.4f}")
    f.update_layout(hovermode="x unified"); f.update_yaxes(rangemode="tozero"); f.update_xaxes(dtick=1)
    l.markdown("**Night orders per assigned user, by week since launch**"); l.plotly_chart(style(f), width="stretch", key="wk")
    f = go.Figure(go.Scatter(x=W.week, y=W.lift, mode="lines+markers", line=dict(color=BLUE, width=2), marker_size=8, error_y=dict(type="data", array=W.lift_hi - W.lift, arrayminus=W.lift - W.lift_lo, color=GREY, thickness=1.5), hovertemplate="Week %{x}: %{y:.1f}%<extra></extra>"))
    f.add_hline(y=0, line_color="#666"); f.update_xaxes(dtick=1)
    r.markdown("**Lift by week (%), with 95% confidence interval**"); r.plotly_chart(style(f), width="stretch", key="lift")
    names = {"conversion": "Placed any night order", "night_orders_per_user": "Night orders per user", "orders_per_night_buyer": "Night orders per night buyer", "aov": "Night AOV (₹)", "margin_per_night_order": "Margin per night order, before store cost (₹)", "night_margin_per_user": "Night margin per user, before store cost (₹)", "day_orders_per_user": "Day orders per user", "total_margin_per_user": "Total margin per user, day + night (₹)"}
    st.dataframe(pd.DataFrame([{"Metric": v, "Free delivery": round(E[k]["free"], 4), "Control": round(E[k]["control"], 4), "Difference": round(E[k]["diff"], 4), "95% low": round(E[k]["lo"], 4), "95% high": round(E[k]["hi"], 4), "p-value": "<0.001" if E[k]["p"] < .001 else f"{E[k]['p']:.3f}"} for k, v in names.items()]), hide_index=True, width="stretch")
    st.caption(f"Groups: {X['srm']['free']:,.0f} free delivery and {X['srm']['control']:,.0f} control users (50/50 check p = {X['srm']['p']:.2f}). Full experiment, not affected by the dashboard filters.")

with t3:
    S = pd.DataFrame(B["scenario"]).sort_values("fee_total", ascending=False)
    st.subheader("Night result over 8 weeks: today versus charging everyone the ₹25 fee")
    f = go.Figure()
    f.add_bar(x=S.city, y=S.now_total, name="Today (half get free delivery)", marker_color=BLUE, text=[inr(v) for v in S.now_total], textposition="outside", cliponaxis=False, hovertemplate="%{x}: ₹%{y:,.0f}")
    f.add_bar(x=S.city, y=S.fee_total, name="Everyone pays ₹25", marker_color=ORANGE, text=[inr(v) for v in S.fee_total], textposition="outside", cliponaxis=False, hovertemplate="%{x}: ₹%{y:,.0f}")
    st.plotly_chart(style(f, 380, "Contribution after store cost (₹)"), width="stretch", key="scn")
    st.dataframe(S[["city", "fee_orders_per_store_night", "breakeven_orders_per_store_night", "fee_per_order"]].round(1).rename(columns={"city": "City", "fee_orders_per_store_night": "Orders per store-night (with fee)", "breakeven_orders_per_store_night": "Orders needed to break even", "fee_per_order": "Margin per order (₹)"}), hide_index=True, width="stretch")
    F = B["forecast"]; st.subheader("Night demand, next 4 weeks")
    f = go.Figure(); x = list(range(9, 17)); fx = list(range(17, 21))
    f.add_scatter(x=fx + fx[::-1], y=[F["hi"]] * 4 + [F["lo"]] * 4, fill="toself", fillcolor="rgba(37,125,224,.15)", mode="lines", line_width=0, name="95% range", hoverinfo="skip")
    f.add_scatter(x=x, y=B["weekly"], name="Actual", mode="lines+markers", line=dict(color=BLUE, width=2), marker_size=8)
    f.add_scatter(x=fx, y=[F["per_week"]] * 4, name="Forecast", mode="lines+markers", line=dict(color=BLUE, width=2, dash="dash"), marker_size=8)
    f.update_yaxes(rangemode="tozero"); f.update_xaxes(dtick=1); st.plotly_chart(style(f, 320, "Night orders", "Week"), width="stretch", key="fc")
    st.caption(f"About {F['per_week']:,.0f} orders a week if nothing changes (average of the last 4 weeks; tested on past weeks, error about {B['backtest_mape']['mean_4w']:.1f}%). Ending free delivery or closing stores would lower it.")

with t4:
    st.subheader("Ask the data")
    st.caption("Understands orders, GMV, AOV, margin, repeat rate, on-time and refunds, by city, store, hour, week or experiment group. It matches keywords and calculates from the cleaned data; it is not an AI model.")
    ex = st.pills("Try one", ["Margin per night order by city", "On-time % night vs day", "Which store has the lowest night margin?", "Night orders by week in Mumbai"])
    q = st.chat_input("e.g. What is the night refund rate in Hyderabad?") or ex
    if q:
        st.chat_message("user").write(q); metric, scope, t = ask.answer(q, df)
        with st.chat_message("assistant"):
            if metric is None: st.write("I could not find a metric in that question. Try orders, GMV, AOV, margin, repeat rate, on-time or refund rate.")
            elif isinstance(t, pd.DataFrame):
                st.write(f"**{metric}** · {scope}")
                if t.empty: st.write("No orders match.")
                else:
                    if t.columns[0] != "week_no": t = t.sort_values(metric)
                    f = go.Figure(go.Bar(x=t.iloc[:, 0].astype(str), y=t[metric], marker_color=BLUE, hovertemplate="%{x}: %{y:,.2f}<extra></extra>")); f.update_xaxes(type="category")
                    st.plotly_chart(style(f, 280), width="stretch", key="ask"); st.dataframe(t.round(2), hide_index=True)
            else: st.write(f"**{metric}: {show(metric, t)}** · {scope}")

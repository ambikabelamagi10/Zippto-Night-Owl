"""Ask the data: turns a plain question into a filter + metric. Rule-based (no LLM), so every number is computed, never invented."""
import re
CITIES = {"bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru", "mumbai": "Mumbai", "bombay": "Mumbai",
          "gurugram": "Gurugram", "gurgaon": "Gurugram", "hyderabad": "Hyderabad", "hyd": "Hyderabad"}
METRICS = [("Repeat rate %", r"repeat|come back|loyal"), ("On-time %", r"on.?time|late\b|punctual"),
           ("Refund rate %", r"refund"), ("Margin per order", r"margin|profit|loss|lose|losing|money|contribution"),
           ("AOV", r"aov|average order|basket|order value"), ("GMV", r"gmv|sales|revenue"), ("Orders", r"orders?\b|demand|how many|volume")]
GROUPS = [("city", r"(by|per|each|which|every) cit|cities"), ("hour", r"(by|per|each|which) hour\b"), ("hour_band", r"hour band|time of day|night (vs|and|versus|or) day|day (vs|and|versus|or) night"),
          ("week_no", r"(by|per|each|which|every) week|weekly|trend|over time"), ("experiment_group", r"free delivery|experiment|control"), ("store_id", r"(by|per|each|which) store|stores")]

def measure(d):
    n = len(d)
    if n == 0: return dict.fromkeys([m for m, _ in METRICS])
    k = d.groupby("customer_id").size()
    return {"Orders": n, "GMV": d.gmv.sum(), "AOV": d.gmv.mean(), "Margin per order": d.margin.mean(),
            "Repeat rate %": 100 * (k >= 2).mean(), "On-time %": 100 * d.on_time.mean(), "Refund rate %": 100 * d.refund_amount.sum() / d.gmv.sum()}

def parse(q):
    q = q.lower()
    metric = next((m for m, p in METRICS if re.search(p, q)), None)
    group = next((g for g, p in GROUPS if re.search(p, q)), None)
    f = {"cities": sorted({v for k, v in CITIES.items() if re.search(rf"\b{k}\b", q)}), "part": None, "week": None, "all_weeks": bool(re.search(r"16 weeks|all weeks|before launch", q))}
    if group is None and len(f["cities"]) > 1: group = "city"
    night, day = bool(re.search(r"\bnights?\b", q)), bool(re.search(r"\b(day|daytime)\b", q))
    if night != day: f["part"] = "night" if night else "day"
    w = re.search(r"\bweek (\d+)\b", q)
    if w: f["week"] = int(w[1])
    return metric, group, f

def answer(q, df):
    metric, group, f = parse(q)
    if metric is None: return None, None, None
    if f["week"]: d = df[df.week_no == f["week"]]; said = [f"week {f['week']}"]
    elif f["all_weeks"]: d, said = df, ["all 16 weeks"]
    else: d, said = df[df.since_launch], ["since launch"]
    if f["cities"]: d = d[d.city.isin(f["cities"])]; said.append(", ".join(f["cities"]))
    if f["part"]: d = d[d.is_night == (f["part"] == "night")]; said.append(f["part"] + " orders")
    if group:
        t = d.groupby(group, observed=True)[["customer_id", "gmv", "margin", "on_time", "refund_amount"]].apply(lambda x: measure(x)[metric]).rename(metric).reset_index()
    else: t = measure(d)[metric]
    return metric, " · ".join(said), t

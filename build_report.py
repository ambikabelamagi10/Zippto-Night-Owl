"""Builds report/Zippto Night Owl Report.pdf from outputs/*.json and the SQL answers."""
import json, pathlib, re, html
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt, matplotlib as mpl
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle as PS
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics; from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import *
from reportlab.platypus.flowables import HRFlowable
root=pathlib.Path(__file__).parent; X=json.load(open(root/"outputs/experiment.json")); B=json.load(open(root/"outputs/bonus.json")); E=X["effects"]
fd=pathlib.Path(mpl.get_data_path())/"fonts/ttf"
# Calibri on Windows, otherwise Carlito (same letter widths as Calibri), otherwise DejaVu Sans
pairs=[("C:/Windows/Fonts/calibri.ttf","C:/Windows/Fonts/calibrib.ttf"),("/usr/share/fonts/truetype/crosextra/Carlito-Regular.ttf","/usr/share/fonts/truetype/crosextra/Carlito-Bold.ttf"),(str(fd/"DejaVuSans.ttf"),str(fd/"DejaVuSans-Bold.ttf"))]
reg,bold=next(x for x in pairs if pathlib.Path(x[0]).exists())
pdfmetrics.registerFont(TTFont("D",reg)); pdfmetrics.registerFont(TTFont("DB",bold)); pdfmetrics.registerFont(TTFont("M",str(fd/"DejaVuSansMono.ttf")))
pdfmetrics.registerFontFamily("D",normal="D",bold="DB",italic="D",boldItalic="DB")
from matplotlib import font_manager as fm
fm.fontManager.addfont(reg); fm.fontManager.addfont(bold); plt.rcParams["font.family"]=fm.FontProperties(fname=reg).get_name()
NAVY=colors.HexColor("#17365d")
INK=colors.HexColor("#1f1f1f"); BL="#257de0"; OR="#f47230"
P_=PS("p",alignment=4,fontName="D",fontSize=11,leading=15,textColor=INK,spaceAfter=7); H1=PS("h1",alignment=0,keepWithNext=1,parent=P_,fontName="DB",fontSize=18,leading=22,spaceAfter=4,textColor=NAVY,borderWidth=0)
H2=PS("h2",alignment=0,keepWithNext=1,parent=P_,fontName="DB",fontSize=13,leading=17,spaceBefore=8,spaceAfter=4,textColor=NAVY); CAP=PS("cap",parent=P_,alignment=1,fontSize=9.5,leading=12,spaceBefore=3,spaceAfter=9,textColor=colors.HexColor("#555555"))
SM=PS("s",alignment=0,parent=P_,fontSize=9.5,leading=12,spaceAfter=0); SB=PS("sb",parent=SM,fontName="DB")
CD=PS("c",alignment=0,parent=P_,fontName="M",fontSize=7.4,leading=10,spaceAfter=0)
p=lambda t,s=P_:Paragraph(t,s)
def tbl(rows,w,right=()):
    R=PS("r",parent=SM,alignment=2); RB=PS("rb",parent=SB,alignment=2)
    d=[[p(str(c),(RB if j in right else SB) if i==0 else (R if j in right else SM)) for j,c in enumerate(r)] for i,r in enumerate(rows)]
    t=Table(d,colWidths=[x*174/sum(w)*mm for x in w],repeatRows=1); t.setStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#eef3fb")),("LINEBELOW",(0,0),(-1,-1),.4,colors.HexColor("#d5d5d5")),("VALIGN",(0,0),(-1,-1),"MIDDLE"),("TOPPADDING",(0,0),(-1,-1),3),("BOTTOMPADDING",(0,0),(-1,-1),4)]); return t
def bl(items): return ListFlowable([ListItem(p(i),leftIndent=14) for i in items],bulletType="bullet",bulletFontSize=11,leftIndent=14,start="•")
plt.rcParams.update({"font.size":9.5,"axes.spines.top":False,"axes.spines.right":False,"axes.edgecolor":"#999","axes.grid":True,"axes.grid.axis":"y","grid.color":"#e8e8e8","axes.axisbelow":True})
fg=root/"report/figs"; fg.mkdir(parents=True,exist_ok=True)
def save(f,n): f.tight_layout(); f.savefig(fg/n,dpi=200); plt.close(f)
# margin waterfall
f,a=plt.subplots(figsize=(6.7,2.5)); st=[("Goods margin\n(22%)",102.13),("Delivery\nfee",11.58),("Rider",-58),("Packaging",-7),("Night store",-70.23)]; run=0
for i,(n,v) in enumerate(st): a.bar(i,v,bottom=run,color=BL if v>0 else OR,width=.55); a.text(i,max(run,run+v)+3,f"{v:+.2f}",ha="center"); run+=v
a.bar(5,run,color="#555",width=.55); a.text(5,4,f"{run:.2f}",ha="center",weight="bold"); a.axhline(0,color="#666",lw=.8); a.set_xticks(range(6),[s[0] for s in st]+["Margin per\nnight order"]); a.set_ylabel("₹ per order"); a.set_ylim(-32,132); save(f,"margin.png")
W=X["weekly"]; f,(a,b)=plt.subplots(1,2,figsize=(6.7,2.4)); w=[r["week"] for r in W]
a.plot(w,[r["free"] for r in W],"o-",color=BL,ms=4); a.plot(w,[r["control"] for r in W],"o-",color=OR,ms=4); a.set_ylim(0,.125); a.set_title("Night orders per assigned user",fontsize=10,loc="left"); a.text(2.2,.109,"Free delivery"); a.text(2.2,.066,"Control"); a.set_xlabel("Week since launch")
b.errorbar(w,[r["lift"] for r in W],yerr=[[r["lift"]-r["lift_lo"] for r in W],[r["lift_hi"]-r["lift"] for r in W]],fmt="o-",color=BL,ecolor="#999",ms=4,capsize=2); b.axhline(0,color="#666",lw=.8); b.set_title("Lift %, with 95% confidence interval",fontsize=10,loc="left"); b.set_xlabel("Week since launch"); a.set_xticks(w); b.set_xticks(w); save(f,"weekly.png")
S={r["city"]:r for r in B["scenario"]}; cs=["Bengaluru","Mumbai","Hyderabad","Gurugram"]
f,a=plt.subplots(figsize=(6.7,2.2))
for k,(key,c,l) in enumerate([("now_total",BL,"Today"),("fee_total",OR,"Everyone pays ₹25")]):
    v=[S[c_][key]/1000 for c_ in cs]; q=a.bar([i+(k-.5)*.36 for i in range(4)],v,.33,color=c,label=l); a.bar_label(q,[f"{x:,.0f}" for x in v],padding=2)
a.axhline(0,color="#666",lw=.8); a.set_xticks(range(4),cs); a.set_ylabel("₹ thousand, 8 weeks"); a.set_ylim(-310,125); a.legend(frameon=False,ncol=2,loc="upper right"); save(f,"scenario.png")
img=lambda n,h:Image(str(fg/n),width=174*mm,height=174*mm*h/6.7)
# ---------- CFO memo ----------
MEMO=[p("6. CFO memo (M6): keep two cities, end free delivery",H1),
p("<b>To:</b> CFO, Zippto &nbsp;&nbsp; <b>From:</b> Ambika &nbsp;&nbsp; <b>Data:</b> 28 Sep to 22 Nov 2026 (8 weeks since launch)"),
p("<b>Decision.</b> Stop free night delivery everywhere now. Keep nights in Bengaluru and Mumbai with the ₹25 fee. Pause full nights in Gurugram and Hyderabad. If you want one more try there first, test 12 to 1 AM only (section 8)."),
p("You are right that nights lose money: <b>₹21.52 per order, ₹6.32 lakh in 8 weeks</b>. Growth is right that customers come back: 85.7% of night buyers ordered at night again. But free delivery is not what builds that habit, and two cities are too quiet to pay for their stores."),
p("Three pieces of evidence",H2),
p("<b>1. The loss comes from the store bill, not the order.</b> A night order earns ₹48.71 after rider and packaging. The ₹2,300 nightly cost per store then takes ₹70.23 per order. With the fee, a store needs about 37 orders a night to break even. Bengaluru would get 43, Mumbai 37, and Gurugram and Hyderabad only 21."),
p("<b>2. Free delivery stopped working.</b> It raised night orders per user by 14.9% overall (95% interval 10.0% to 19.7%), but the lift fell from 37% in week 1 to 0% in week 8. It brought no clear gain in new night buyers, and it cost ₹12.48 of night margin per user."),
p("<b>3. The new plan roughly breaks even or better.</b> Bengaluru and Mumbai with the fee would have made about ₹0.69 lakh in these 8 weeks (95% interval ₹0.24 to ₹1.14 lakh), against the ₹6.32 lakh loss."),
img("scenario.png",2.2),p("Figure 4. Night result after store cost, by city.",CAP),
p("Risks",H2),
bl(["<b>Refunds are not in this margin.</b> They average ₹12.92 per night order. If Zippto bears them in full, the two-city plan loses about ₹1.7 lakh instead. Please confirm who pays.",
"<b>The plan assumes</b> everyone will behave like the control group, and that pausing a store really saves its ₹2,300 a night.",
"<b>Mumbai is on the line.</b> Its 95% interval runs from a ₹37,000 loss to a ₹25,000 profit. Review it after 4 weeks and pause it if it stays under 37 orders per store-night."])]
# ---------- M1 ----------
DQ=[p("1. Data quality (M1)",H1),p("The raw file has 340,249 rows. The clean table has 316,981 delivered orders."),
tbl([["Issue","Rows affected","Fix"],
["Duplicate rows","3,702 (3,579 orders and 123 refunds)","Keep one row per order_id. Only 1,133 copies are exact. The other 2,569 differ in time format or city spelling, so a simple “remove identical rows” misses them."],
["UTC and IST mixed","102,224 in UTC (all from legacy_pos)","Add 5 h 30 min to rows ending in Z. Without this, only 27,289 orders look like night orders instead of 29,343, and some fall before the night launch."],
["City spellings","102,359 rows, 13 spellings","Map to 4 names. Every order's city matches its store's city after the fix."],
["Refunds as negative rows","10,128 (10,005 after removing copies)","Move to a separate table. The refund ID is the order ID plus “-R”, so remove the suffix before joining. All 10,005 then match a delivered order."],
["Refund time","10,005","Refund rows are stamped exactly 6 hours after the order. Count each refund in the original order's hour, or evening refunds look like night refunds."],
["Test orders","917 (900 after removing copies)","Remove. All use customer C_TEST_QA and a GMV of ₹1."],
["Cancelled orders","8,793 (8,661 after the steps above)","Remove, because the questions ask for delivered orders."]],[34,46,94]),Spacer(1,8),
p("Row counts before and after",H2),
tbl([["Step","Rows left","Removed"],["Raw file","340,249",""],["Remove duplicates","336,547","3,702"],["Remove test orders","335,647","900"],["Move refunds to their own table","325,642","10,005"],["Remove cancelled orders","316,981","8,661"]],[90,40,40],(1,2)),Spacer(1,8),
p("<b>Also checked, with no problem found:</b> missing IDs, customers or stores not in the lookup files, discounts larger than the order, and two different orders placed by one customer in the same second. Blank delivery times appear only on cancelled and refund rows.")]
# ---------- M2 ----------
UE=[p("2. Unit economics (M2)",H1),p("<b>Are night orders margin-positive? No.</b> They earn ₹48.71 before the night store cost and lose ₹21.52 after it. Day orders make ₹97.17."),
p("Margin = 22% × (GMV − discount) + delivery fee − rider − packaging − night store cost. The store cost is ₹2,300 × 16 stores × 56 nights = ₹20,60,800, spread over 29,343 night orders. All 896 store-nights had at least 10 orders, so there were no empty nights."),
img("margin.png",2.5),p("Figure 1. How a night order goes from revenue to loss.",CAP),
tbl([["₹ per order, since launch","Net revenue","Rider","Packaging","Night store","Margin"],["Night","113.71","58.00","7.00","70.23","<b>−21.52</b>"],["Day","138.99","34.81","7.00","0.00","<b>97.17</b>"]],[54,24,24,24,24,24],(1,2,3,4,5)),Spacer(1,8),p("Margin per order by hour band and city (₹)",H2),
tbl([["Hour band (IST)","Bengaluru","Mumbai","Gurugram","Hyderabad"],["00-04 Night","<b>−1.77</b>","<b>−9.41</b>","<b>−50.65</b>","<b>−52.14</b>"],["06-12 Morning","97.70","97.62","98.13","96.94"],["12-17 Afternoon","99.50","98.39","99.33","98.11"],["17-22 Evening","96.97","97.74","98.04","98.00"],["22-24 Late evening","88.85","90.41","90.26","91.37"]],[54,30,30,30,30],(1,2,3,4)),Spacer(1,6),
p("There are no orders from 04:00 to 06:00. Before the store cost, all four cities earn about the same per night order (₹48 to ₹50). The whole city gap comes from volume: 45 orders per store-night in Bengaluru, 40 in Mumbai and 23 in the other two."),
p("<b>A warning on on-time %.</b> Night looks better (80.3% against 66.6%), but night promises 15 minutes and day promises 10. Night delivery is actually slower: 12.5 minutes on average against 9.1.")]
# ---------- M4 ----------
def row(n,k,d=2,pct=False):
    e=E[k]; m=100 if pct else 1; u="%" if pct else ""; q=lambda v:f"{v*m:.{d}f}{u}".replace("-","−")
    return [n,q(e["free"]),q(e["control"]),q(e["diff"]),f"{q(e['lo'])} to {q(e['hi'])}","&lt;0.001" if e["p"]<.001 else f"{e['p']:.3f}"]
ad=X["adjusted"]
EX=[p("4. Experiment readout (M4)",H1),p("<b>Result: free delivery raised night orders by 14.9%, but the effect faded to zero by week 8, and it lost money.</b>"),
p("Every assigned customer is counted, including those who never ordered. Tests use one row per customer (Welch t-test). Per-order averages use errors grouped by customer, because one person's orders are not independent."),
tbl([["Metric","Free","Control","Difference","95% interval","p-value"],row("Conversion: placed any night order","conversion",2,True),row("Frequency: night orders per user","night_orders_per_user",3),row("Night orders per night buyer","orders_per_night_buyer"),row("Night AOV (₹)","aov"),row("Margin per night order, before store cost (₹)","margin_per_night_order"),row("Night margin per user, before store cost (₹)","night_margin_per_user"),row("Day orders per user","day_orders_per_user",3),row("Total margin per user, day and night (₹)","total_margin_per_user")],[58,20,20,22,36,18],(1,2,3,4,5)),Spacer(1,6),
p("Free delivery did not clearly bring in new night buyers. It made existing night buyers order more often, at a cost of about ₹25 per order."),
p("Novelty effect",H2),img("weekly.png",2.4),p("Figure 2. Night orders and lift by week since launch.",CAP),
p(f"The lift averaged 22.4% in weeks 1 to 4 and 7.5% in weeks 5 to 8. That drop of 14.9 points is larger than chance would explain (95% interval {-X['late_minus_early']['hi']:.1f} to {-X['late_minus_early']['lo']:.1f} points). The 14.9% average therefore overstates what to expect in future."),
PageBreak(),p("Was the randomisation fair?",H2),
bl(["<b>Group sizes are fine:</b> 21,098 and 20,902 (p = 0.34). City mix is balanced (p = 0.49), and so are orders per user before launch (3.41 in both, p = 0.83).",
"<b>Two small gaps showed up.</b> 86.8% of the free group had ordered before launch, against 85.8% of control (p = 0.002). The free group also signed up 3 days later on average (p = 0.009).",
f"<b>They do not change the result.</b> After adjusting for both, city and earlier orders, the lift is still {ad['lift']:.1f}% (0.097 orders per user, 95% interval {ad['lo']:.3f} to {ad['hi']:.3f})."]),
p("Could this result be wrong?",H2),
bl(["The week 8 lift of 0% has a wide interval (−7.5% to +7.4%). A small lasting lift is still possible. Paying for itself is not: free delivery earns ₹37.26 per order against ₹61.99, so it would need about 66% more orders.",
"The test compares free and paid delivery. Both groups could order at night, so it <b>cannot</b> prove that having nights at all builds a habit.",
"Several metrics were tested. The order and night margin results are far too strong to be luck, but the total margin result (p = 0.020) is weaker evidence."])]
# ---------- bonus ----------
F=B["forecast"]; h=X["habit"]; dd=X["habit_did"]
BO=[p("8. Bonus analysis",H1),p("Do night users order more during the day too?",H2),
p(f"<b>No sign of it.</b> The {h['night_buyers']['users']:,.0f} customers who tried nights placed {h['night_buyers']['day_before']:.2f} day orders each in the 8 weeks before launch and {h['night_buyers']['day_after']:.2f} in the 8 weeks after. Everyone else went from {h['others']['day_before']:.2f} to {h['others']['day_after']:.2f}. The gap in change is {dd['diff']:.2f} orders (95% interval {dd['lo']:.2f} to {dd['hi']:.2f}), which includes zero.".replace("-0.","−0.")),
p("This cuts both ways. Nights do not lift daytime orders, so Growth cannot count on that. But they do not clearly take orders away from the day either, so night orders look mostly extra. Night buyers chose themselves, so this is a comparison and not proof."),
p("Night demand for the next 4 weeks",H2),
p(f"If nothing changes, expect about <b>{F['per_week']:,.0f} night orders a week</b> (95% range {F['lo']:,.0f} to {F['hi']:,.0f}), or {F['four_weeks']:,.0f} over 4 weeks ({F['lo4']:,.0f} to {F['hi4']:,.0f}). This is the average of the last 4 weeks, because demand has been flat since week 4 of the launch. On past weeks its average error was {B['backtest_mape']['mean_4w']:.1f}%, against {B['backtest_mape']['trend']:.1f}% for a trend line and {B['backtest_mape']['last_week']:.1f}% for repeating the last week. With only 4 test weeks, these are too close to call, and the 4-week average is steadier."),
p("Ending free delivery would lower demand somewhat, by up to 7% using the 8-week average and less if the lift has already gone. Eight weeks of data cannot show seasonal changes."),
p("Two ideas to test in Gurugram and Hyderabad",H2),
p("These two ideas are mine. The numbers behind them were worked out with Claude."),
bl(["<b>Open only from 12 to 1 AM.</b> This one hour already brings about 41% of night orders in these cities. With the ₹25 fee, a store would earn about ₹510 to ₹570 in that hour before store cost. A full night costs ₹2,300, so an hour's share is ₹575. If the cost really falls with the hours, the loss almost disappears. If the store must still pay for the full night, the idea does not work.",
"<b>Give nearby orders to one rider.</b> If two orders share a trip, the ₹58 rider cost could drop to ₹29 each. This alone is not enough: even if every order were shared, a full night would earn about ₹1,900 to ₹2,000 against the ₹2,300 cost. It could help together with the shorter hours. The data has no customer locations, so we cannot yet say how many orders are close enough."]),
p("I would not move to fewer stores without checking distances, because riders may have to travel further and deliver late."),
p("Ask the data",H2),p("The dashboard has a chat tab that answers questions such as “margin per night order by city”. It matches keywords to filters and calculates from the clean data. It is not a language model, so it cannot make up a number, but it only understands the listed metrics."),
] 
AI=[p("7. AI judgment (M7)",H1),
p("<b>Where AI helped.</b> I used Claude for most of the build: the SQL and Python, the dashboard code, the statistics, and the first draft of this report and memo. When I was stuck, I also asked it to explain things in simple words, such as what an A/B test is and why the order times had to be changed to IST. I set up the GitHub repo and put the dashboard online myself, following its steps."),
p("<b>How it was checked.</b> I opened the live dashboard, filtered it to night orders and compared it with this report. Orders (29,343), average order value (₹475.08) and margin per order (−₹21.52) all matched. I also tested the city filter and opened the dashboard in an incognito window. My checks are in my_checks.md in the repo."),
p("I also worked out the margin of one night order by hand (O0324040). My first try gave ₹13.43, because I added ₹5 instead of the ₹25 delivery fee. Corrected, it is ₹33.43, the same as the dashboard."),
p("Claude also calculated all 12 answers a second time in separate pandas code (verify.py), which finds test orders by customer and city by store instead of using the same cleaning steps. All 12 match."),
p("<b>Where it was wrong.</b> The first AI check of refunds joined refund rows to orders directly on order_id, because the data notes say they are linked that way. It matched <b>0 of 10,128</b> refunds. Looking at the rows showed that refund IDs end in “-R” (O0306630-R). Without that check, Q2 and Q9 would have shown zero refunds and still looked tidy. After removing the suffix, all 10,005 unique refunds match an order.")]
# ---------- answers ----------
A=["316,981 delivered orders","1. Bengaluru ₹3,21,23,771.74<br/>2. Mumbai ₹2,91,64,027.49<br/>3. Gurugram ₹1,70,17,372.66<br/>4. Hyderabad ₹1,68,15,852.52","16.89% (29,343 of 173,726)","Night ₹475.08<br/>Day ₹575.30","Night 80.31%<br/>Day 66.58%","Night −₹21.52<br/>Day ₹97.17","Hyderabad, −₹52.14 per night order","85.72% (7,687 of 8,968 customers)","Night 2.72%<br/>Day 1.81%","3,702 (3,579 order rows and 123 refund rows)","102,224","Free delivery 0.7467<br/>Control 0.6501<br/>Lift +14.85%"]
rows=[["Question and answer","Query (DuckDB SQL)"]]; parts=re.split(r"\n(?=-- Q\d+ )",(root/"sql/02_answers.sql").read_text())
data=[[p(c,SB) for c in rows[0]]]
for a_,t in zip(A,parts):
    ti,sql=t.strip().split("\n",1); code=html.escape(sql.strip()).replace("  ","&nbsp;&nbsp;").replace("\n","<br/>"); data.append([[p(html.escape(ti[3:]),SB),Spacer(1,2),p(a_,SM)],p(code,CD)])
t=Table(data,colWidths=[48*mm,126*mm],repeatRows=1); t.setStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#eef3fb")),("LINEBELOW",(0,0),(-1,-1),.4,colors.HexColor("#d5d5d5")),("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),7)])
AN=[p("3. The 12 questions (M3)",H1),p("Queries run on the clean tables made by sql/01_clean.sql. Q2 and Q9 count a refund against the original order's time."),t]
from reportlab.platypus.tableofcontents import TableOfContents
DB=[p("5. Dashboard (M5)",H1),p("Live link: <link href=\"https://zippto-night-owl-6xckvbsmdzbtsbbscxhgvj.streamlit.app/\" color=\"#1b64be\">zippto-night-owl-6xckvbsmdzbtsbbscxhgvj.streamlit.app</link>"),p("The dashboard is a Streamlit app that reads the same cleaned table as this report, so its numbers match the answers in section 3."),
Image(str(root/"report/dashboard.png"),width=174*mm,height=174*mm*880/1300),p("Figure 3. Main dashboard page.",CAP),
tbl([["What the brief asks for","Where it is"],["Orders, GMV, AOV, margin per order, repeat rate, on-time %","Six numbers at the top of the Dashboard tab"],["Filters: city, hour band, week, experiment group","One row above the numbers. They change every number, chart and table on that tab"],["Drill-down","Click a city to see its stores, then a store to see its orders"],["Extra tabs","Experiment, Decision and forecast, Ask the data"]],[70,104])]
toc=TableOfContents(); toc.levelStyles=[PS("t1",parent=P_,alignment=0,fontSize=11.5,leading=20,spaceAfter=0)]; toc.dotsMinLevel=0
FRONT=[p("Zippto Night Delivery Analysis",PS("ti",parent=H1,fontSize=24,leading=30,spaceAfter=6)),
p("<b>Submitted by:</b> Ambika",PS("by",parent=P_,alignment=0,spaceAfter=1)),
p("<b>Contest:</b> India AI Open, Round 2 (Data Analyst)",PS("by2",parent=P_,alignment=0,spaceAfter=1)),
p("<b>Date:</b> 26 December 2026",PS("by3",parent=P_,alignment=0,spaceAfter=8)),
HRFlowable(width="100%",thickness=1,color=NAVY,spaceBefore=0,spaceAfter=8),
p("Summary",H2),p("Night orders lose ₹21.52 each, or ₹6.32 lakh over the 8 weeks since launch. Each order earns money before the night store cost, but Gurugram and Hyderabad are too quiet to cover that cost. Free delivery raised night orders by 14.9% overall, but the lift faded to zero by week 8 and it reduced margin."),
p("<b>Decision:</b> end free night delivery, keep nights in Bengaluru and Mumbai with the ₹25 fee, and pause Gurugram and Hyderabad."),Spacer(1,4),
tbl([["Key number, since launch","Night","Day"],["Orders","29,343","144,383"],["Average order value","₹475.08","₹575.30"],["Margin per order","−₹21.52","₹97.17"],["On time (night promises 15 minutes, day 10)","80.31%","66.58%"],["Refund rate","2.72%","1.81%"]],[94,40,40],(1,2)),Spacer(1,14),p("Contents",H2),toc]
class Doc(BaseDocTemplate):
    def afterFlowable(self,f):
        if isinstance(f,Paragraph) and f.style.name=="h1" and f.getPlainText()[0].isdigit():
            k="s"+f.getPlainText()[0]; self.canv.bookmarkPage(k); self.canv.addOutlineEntry(f.getPlainText(),k); self.notify("TOCEntry",(0,html.escape(f.getPlainText()),self.page,k))
def foot(c,d):
    c.setStrokeColor(colors.HexColor("#d5d5d5")); c.setLineWidth(.4); c.line(18*mm,14*mm,192*mm,14*mm)
    c.setFont("D",9); c.setFillColor(colors.HexColor("#666666")); c.drawString(18*mm,10*mm,"Zippto Night Owl"); c.drawRightString(192*mm,10*mm,f"Page {d.page}")
L=FRONT[:]
for sec in (DQ,UE,AN,EX,DB,MEMO,AI,BO): L+=[PageBreak(),sec[0],HRFlowable(width="100%",thickness=1,color=NAVY,spaceBefore=0,spaceAfter=9)]+sec[1:]
doc=Doc(str(root/"report/Zippto Night Owl Report.pdf"),pagesize=A4,title="Zippto Night Owl Report",author="Ambika")
doc.addPageTemplates(PageTemplate(id="a",frames=[Frame(18*mm,18*mm,174*mm,264*mm,leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0)],onPage=foot))
doc.multiBuild(L)

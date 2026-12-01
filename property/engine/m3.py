"""Month stock (generated 1 Dec 2026). Districts: DLD ready office medians (2020, 2025, 2026 to 27 Nov) + Ejari new-lease rent 2026.
Buildings: ready office medians 2020-21 vs 2025, 8+ deals each side. All statistics, no listings."""
import json, pandas as pd, itertools
from c3 import SRC, FOOT, TAGS, cap
D=json.load(open('/home/claude/p3/districts.json')); B=pd.read_csv('/home/claude/p3/bld_growth.csv')
SRCB="Source: DLD registered sales, ready offices, 2020-21 vs 2025"
SRCR="Source: DLD sales and Ejari new leases, offices, 2026"
CT=["osnova.property · link in bio","Follow @osnova.property · new data daily","Comment PRICE for the full table"]
AREA={"Al Thanyah Fifth":"JLT","Business Bay":"Business Bay","Nadd Hessa":"Silicon Oasis","Al Thanyah Third":"The Greens","Al Thanyah First":"Barsha Heights","Burj Khalifa":"Downtown","Al Barsha South Fourth":"JVC",
      "Trade Center First":"Sheikh Zayed Rd","Al Barshaa South Third":"Arjan","Al Warsan First":"International City","Marsa Dubai":"Dubai Marina","Dubai Investment Park First":"DIP","Port Saeed":"Port Saeed","Al Hebiah First":"Motor City"}
def nice(n):
    s=n.title().replace(" By "," by ").replace("Aa1","AA1").replace("Bb1","BB1").replace("Bb2","BB2").replace("Jbc4","JBC4").replace("Hds","HDS").replace("B2B","B2B").replace("T1","T1").replace("Blvd","Blvd")
    return s.replace("Jumeira ","Jumeirah ").replace(" - "," ").replace("Business Center","Business Centre")
i0=lambda v:f"{v:,.0f}"
R={};C={};S={}; RO=[];PO=[]
GOOD=["Business Bay","JLT","Barsha Heights","Silicon Oasis","JVC","Arjan","Motor City","DIP","Downtown","The Greens"]
X={}
for k in GOOD:
    v=D[k]; p20=v["p20"][0] or v["p21"][0]; base="2021" if not v["p20"][0] else "2020"
    X[k]=dict(p26=v["p26"][0],n26=v["p26"][1],p25=v["p25"][0],p20=p20,base=base,g1=(v["p26"][0]/v["p25"][0]-1)*100,g5=(v["p26"][0]/p20-1)*100,rent=v["rent26"][0],nr=v["rent26"][1],
              y=v["rent26"][0]/v["p26"][0]*100,deals=v["deals26"],tr=(v["p26"][0]/v["p25"][0]-1)*100+v["rent26"][0]/v["p25"][0]*100)
n=0
def cta(): 
    global n; n+=1; return CT[n%3]
# --- district cards (reel + carousel + single)
for k in GOOD:
    x=X[k]; thin=f" Thin market: {x['n26']} ready deals." if x['n26']<30 else ""
    R[f"d_{k}"]=dict(tag=k.upper()+" · OFFICES",src=SRCR,cta=cta(),beats=[
        dict(kick=f"{k} offices, price paid in 2026",big=f"{i0(x['p26'])} AED per sq ft",color="sand",size=130),
        dict(big=f"+{x['g1']:.0f}% in a year",small=f"+{x['g5']:.0f}% since {x['base']}",color="white"),
        dict(kick="Rent tenants pay",big=f"{x['rent']} AED",small=f"per sq ft a year. Gross yield {x['y']:.1f}%",color="white")],
        cap=cap(f"{k} offices in numbers, 2026.\n\nPrice paid, ready offices: {i0(x['p26'])} AED per sq ft\nOne year: +{x['g1']:.0f}%\nSince {x['base']}: +{x['g5']:.0f}% (from {i0(x['p20'])})\nRent by Ejari: {x['rent']} AED per sq ft a year\nGross yield: {x['y']:.1f}%, before service charge and vacancy\nOffice sales registered this year: {i0(x['deals'])}.{thin}","PRICE"))
    v=D[k]; rows=[(y,v[f"p{y[2:]}"][0],i0(v[f"p{y[2:]}"][0]),y=="2026") for y in ("2020","2023","2024","2025","2026") if v[f"p{y[2:]}"][0]]
    C[f"dc_{k}"]=dict(tag=k.upper()+" · OFFICES",word="PRICE",src=SRCR,title=f"{k} offices in numbers",sub="Prices paid, rents and yield, 2026",cta2=None,slides=[
        dict(head="Price paid for a ready office",big=i0(x['p26']),line=f"AED per sq ft in 2026, median of {x['n26']} deals. Up {x['g1']:.0f}% in a year."),
        dict(head="Price per sq ft by year",rows=rows,note="Median price paid, ready offices, DLD."),
        dict(head="Rent tenants actually pay",big=f"{x['rent']} AED",line=f"per sq ft a year, median of {i0(x['nr'])} new Ejari leases in 2026."),
        dict(head="Gross rental yield",big=f"{x['y']:.1f}%",line="Rent divided by price paid. Before service charge, fees and vacancy.")],
        cap=cap(f"{k} offices in numbers.\n\nPrice paid: {i0(x['p26'])} AED per sq ft, +{x['g1']:.0f}% in a year\nSince {x['base']}: +{x['g5']:.0f}%\nRent: {x['rent']} AED per sq ft a year\nGross yield: {x['y']:.1f}%\n\nSave it for your next negotiation.","PRICE"))
    del C[f"dc_{k}"]["cta2"]
    S[f"ds_{k}"]=dict(tag=k.upper()+" · OFFICES",big=f"{x['y']:.1f}%",line=f"gross yield on a ready office in {k}",sub=f"Rent {x['rent']} ÷ price {i0(x['p26'])} AED per sq ft, 2026",src=SRCR,cta=["Full data: osnova.property · link in bio","Follow @osnova.property · new data daily","Comment YIELD and we will send the table"][len(S)%3],
        cap=cap(f"{x['y']:.1f}% gross yield on a ready office in {k}.\n\nRent tenants pay: {x['rent']} AED per sq ft a year (Ejari, 2026)\nPrice buyers paid: {i0(x['p26'])} AED per sq ft (DLD, 2026)\nGross, before service charge, fees and vacancy.","YIELD"))
# --- duels
PAIRS=[("Business Bay","JLT"),("Downtown","Business Bay"),("JLT","Barsha Heights"),("DIP","Silicon Oasis"),("JVC","Arjan"),("Downtown","The Greens"),("Business Bay","Motor City"),("JLT","Silicon Oasis")]
for a,b in PAIRS:
    A,Bb=X[a],X[b]; k=f"{a}_vs_{b}"
    R[f"v_{k}"]=dict(tag="DISTRICT VS DISTRICT",src=SRCR,cta=cta(),beat_frames=[60,62,62,66],beats=[
        dict(big=f"{a} vs {b}",small="Offices, 2026",size=120,lines=3,color="white"),
        dict(kick="Price per sq ft",big=f"{i0(A['p26'])} vs {i0(Bb['p26'])}",color="sand",size=130),
        dict(kick="Price growth in a year",big=f"+{A['g1']:.0f}% vs +{Bb['g1']:.0f}%",color="white",size=130),
        dict(kick="Gross rental yield",big=f"{A['y']:.1f}% vs {Bb['y']:.1f}%",color="sand",size=130)],
        cap=cap(f"{a} vs {b}: offices, 2026.\n\nPrice paid per sq ft: {i0(A['p26'])} vs {i0(Bb['p26'])}\nOne-year growth: +{A['g1']:.0f}% vs +{Bb['g1']:.0f}%\nRent per sq ft a year: {A['rent']} vs {Bb['rent']}\nGross yield: {A['y']:.1f}% vs {Bb['y']:.1f}%\n\nWhich would you pick?","PRICE"))
    C[f"vc_{k}"]=dict(tag="DISTRICT VS DISTRICT",word="PRICE",src=SRCR,title=f"{a} vs {b}: which office market wins?",sub="Price, growth, rent and yield, 2026",slides=[
        dict(head="Price paid per sq ft, ready offices",rows=[(a,A['p26'],i0(A['p26']),A['p26']>=Bb['p26']),(b,Bb['p26'],i0(Bb['p26']),Bb['p26']>A['p26'])]),
        dict(head="Price growth in one year",rows=[(a,A['g1'],f"+{A['g1']:.0f}%",A['g1']>=Bb['g1']),(b,Bb['g1'],f"+{Bb['g1']:.0f}%",Bb['g1']>A['g1'])]),
        dict(head="Rent per sq ft a year",rows=[(a,A['rent'],str(A['rent']),A['rent']>=Bb['rent']),(b,Bb['rent'],str(Bb['rent']),Bb['rent']>A['rent'])],note="Median of new Ejari leases, 2026."),
        dict(head="Gross rental yield",rows=[(a,A['y'],f"{A['y']:.1f}%",A['y']>=Bb['y']),(b,Bb['y'],f"{Bb['y']:.1f}%",Bb['y']>A['y'])],note="Rent divided by price paid, before costs.")],
        cap=cap(f"{a} vs {b}: which office market wins in 2026?\n\nPrice per sq ft: {i0(A['p26'])} vs {i0(Bb['p26'])}\nOne-year growth: +{A['g1']:.0f}% vs +{Bb['g1']:.0f}%\nGross yield: {A['y']:.1f}% vs {Bb['y']:.1f}%\n\nTell us your pick in the comments.","PRICE"))
# --- buildings
B["nm"]=B.bn.map(nice); B["ar"]=B.area_name.map(AREA); Bt=B.sort_values("g",ascending=False)
for r in Bt.head(10).itertuples():
    k="b_"+"".join(ch for ch in r.nm.lower() if ch.isalnum())[:24]
    R[k]=dict(tag=r.ar.upper()+" · TOWER",src=SRCB,cta=cta(),beats=[
        dict(big=f"One {r.ar} office tower is up {r.g:.0f}% in five years",size=120,lines=4,color="white"),
        dict(big=r.nm,small=r.ar,color="sand",size=130,lines=3),
        dict(big=f"{i0(r.median0)} to {i0(r.median1)}",small="AED per sq ft, 2020-21 to 2025",color="white",size=130)],
        cap=cap(f"{r.nm}, {r.ar}: office prices up {r.g:.0f}% in five years.\n\n2020-21: {i0(r.median0)} AED per sq ft ({int(r.size0)} deals)\n2025: {i0(r.median1)} AED per sq ft ({int(r.size1)} deals)\n\nMedian price paid for ready offices. The district sets the floor, the building decides how far above it you land.","PRICE"))
    S["bs_"+k[2:]]=dict(tag=r.ar.upper()+" · TOWER",big=f"+{r.g:.0f}%",line=f"{r.nm}: office prices in five years",sub=f"{i0(r.median0)} to {i0(r.median1)} AED per sq ft, 2020-21 to 2025",src=SRCB,cta="Comment PRICE and we will send the table",
        cap=cap(f"+{r.g:.0f}% in five years: office prices in {r.nm}, {r.ar}.\n\n2020-21: {i0(r.median0)} AED per sq ft\n2025: {i0(r.median1)} AED per sq ft\nMedian price paid for ready offices, {int(r.size1)} deals in 2025.","PRICE"))
def L(rows): return [(f"{len(rows)-i}. {a}",b) for i,(a,b) in enumerate(rows[::-1])][::-1][::-1]
def top5(key,tag,title,rows,src,capt,word="PRICE"):
    rr=rows[:5][::-1]; R[key]=dict(tag=tag,src=src,cta=cta(),beat_frames=[210],beats=[dict(title=title,list=[(f"{5-i}. {a}",b) for i,(a,b) in enumerate(rr)],step=0.9)],cap=cap(capt+"\n\n"+"\n".join(f"{i+1}. {a}: {b}" for i,(a,b) in enumerate(rows[:5])),word))
def car_rank(key,tag,title,sub,head,rows,note,src,word="PRICE"):
    C[key]=dict(tag=tag,word=word,src=src,title=title,sub=sub,slides=[dict(head=head,rows=[(a,v,t,i==0) for i,(a,v,t) in enumerate(rows[:5])],note=note),dict(head=head+", 6 to 10",rows=[(a,v,t,False) for a,v,t in rows[5:10]],note=note)] if len(rows)>=8 else [dict(head=head,rows=[(a,v,t,i==0) for i,(a,v,t) in enumerate(rows)],note=note)],
        cap=cap(title+".\n\n"+"\n".join(f"{i+1}. {a}: {t}" for i,(a,v,t) in enumerate(rows[:8])),word))
for ar,key in (("JLT","jlt"),("Business Bay","bb")):
    q=Bt[Bt.ar==ar]; rows=[(r.nm,f"+{r.g:.0f}%") for r in q.itertuples()]
    top5(f"l_tow_{key}",f"TOP 5 · {ar.upper()}",f"{ar} towers: price growth in 5 years",rows,SRCB,f"The 5 {ar} office towers where prices grew most in five years.")
    car_rank(f"lc_tow_{key}",f"{ar.upper()} · TOWERS",f"The {ar} office towers that grew most in 5 years","Median price paid per sq ft, 2020-21 vs 2025","Price growth in five years",[(r.nm,r.g,f"+{r.g:.0f}%") for r in q.itertuples()][:10],"Ready offices, towers with 8+ deals in both periods.",SRCB)
slow=B.sort_values("g"); rows=[(f"{r.nm}",f"+{r.g:.0f}%") for r in slow.itertuples()]
top5("l_slowest","SLOWEST 5 · DUBAI","Office buildings that grew least in 5 years",rows,SRCB,"Not every Dubai office building tripled. The 5 that grew least in five years.")
car_rank("lc_slowest","THE SLOWEST","The Dubai office buildings that grew least in 5 years","While the top tower rose 312%","Price growth in five years",[(r.nm,r.g,f"+{r.g:.0f}%") for r in slow.itertuples()][:10],"Ready offices, 8+ deals in both periods. No building in the sample fell.",SRCB)
car_rank("lc_top_all","TOP 10 · DUBAI","The 10 Dubai office towers that grew most in 5 years","Median price paid per sq ft, 2020-21 vs 2025","Price growth in five years",[(r.nm,r.g,f"+{r.g:.0f}%") for r in Bt.itertuples()][:10],"Ready offices, towers with 8+ deals in both periods.",SRCB)
def srt(f,rev=True): return sorted(GOOD,key=lambda k:f(X[k]),reverse=rev)
for key,tag,title,f,fm,rev,src,word,capt in [
    ("yield","TOP 5 · YIELD","Highest office yield in Dubai, 2026",lambda x:x['y'],lambda x:f"{x['y']:.1f}%",True,SRCR,"YIELD","The 5 Dubai districts with the highest gross office yield in 2026. Gross, before costs."),
    ("cheap","TOP 5 · CHEAPEST","Cheapest office districts in Dubai",lambda x:x['p26'],lambda x:i0(x['p26']),False,SRCR,"PRICE","The 5 cheapest districts to buy a ready office in Dubai, AED per sq ft paid in 2026."),
    ("pricey","TOP 5 · MOST EXPENSIVE","Most expensive office districts",lambda x:x['p26'],lambda x:i0(x['p26']),True,SRCR,"PRICE","The 5 most expensive office districts in Dubai, AED per sq ft paid for ready offices in 2026."),
    ("rent","TOP 5 · RENT","Highest office rents in Dubai, 2026",lambda x:x['rent'],lambda x:f"{x['rent']} AED",True,SRCR,"RENT","The 5 districts with the highest office rents in Dubai, AED per sq ft a year, Ejari 2026."),
    ("g5","TOP 5 · SINCE 2020","Office price growth since 2020",lambda x:x['g5'],lambda x:f"+{x['g5']:.0f}%",True,SRCR,"PRICE","Where Dubai office prices grew most since 2020 (DIP since 2021). Ready offices, median price paid."),
    ("tr","TOP 5 · 2026","Price growth plus rent yield, one year",lambda x:x['tr'],lambda x:f"{x['tr']:.0f}%",True,SRCR,"YIELD","Price growth plus gross rent yield over one year, by district. Before all costs, past figures only.")]:
    ks=srt(f,rev); top5(f"l_{key}",tag,title,[(k,fm(X[k])) for k in ks],src,capt,word)
    car_rank(f"lc_{key}",tag,title,"All 10 districts we track, 2026",title,[(k,f(X[k]),fm(X[k])) for k in ks],"Ready offices, DLD sales and Ejari leases." if key!="tr" else "One-year price change plus rent ÷ last year's price. Gross, before costs. Past figures, not a forecast.",src,word)
# --- since 2009
H9=[("Silicon Oasis",730,850),("Business Bay",1355,1927),("Barsha Heights",1270,1830),("Downtown",3590,5110),("JLT",911,1441)]
R["f_since2009"]=dict(tag="16 YEARS",src="Source: DLD registered sales, office units, 2009 vs 2025",cta=cta(),beats=[
    dict(big="An office bought in Silicon Oasis in 2009",size=120,lines=3,color="white"),
    dict(big="+16% in 16 years",small="730 to 850 AED per sq ft",color="red"),
    dict(big="JLT: +58%",small="Business Bay: +42%. Same 16 years",color="white")],
    cap=cap("Not every Dubai office made money. Silicon Oasis: +16% in 16 years.\n\nMedian price paid per sq ft, 2009 to 2025:\nSilicon Oasis: 730 to 850 (+16%)\nBusiness Bay: 1,355 to 1,927 (+42%)\nDowntown: 3,590 to 5,110 (+42%)\nBarsha Heights: 1,270 to 1,830 (+44%)\nJLT: 911 to 1,441 (+58%)\n\nEntry point decides the return.","PRICE"))
C["lc_since2009"]=dict(tag="16 YEARS",word="PRICE",src="Source: DLD registered sales, office units, 2009 vs 2025",title="Bought a Dubai office in 2009? Here is where you stand",sub="Price per sq ft, 2009 vs 2025",slides=[
    dict(head="Price growth, 2009 to 2025",rows=[(a,(z/b-1)*100,f"+{(z/b-1)*100:.0f}%",i==0) for i,(a,b,z) in enumerate(sorted(H9,key=lambda t:-(t[2]/t[1])))],note="Median price paid, all office sales, DLD."),
    dict(head="The slowest",big="+16%",line="Silicon Oasis in 16 years: 730 to 850 AED per sq ft."),
    dict(head="Same market, bought in 2020",big="x2.7",line="Silicon Oasis from the 2020 low: 386 to 1,049 AED per sq ft. Entry point decides the return.")],
    cap=cap("Bought a Dubai office in 2009? Where you stand in 2025.\n\nJLT +58%\nBarsha Heights +44%\nBusiness Bay +42%\nDowntown +42%\nSilicon Oasis +16%\n\nA 2020 buyer in the same Silicon Oasis is up 2.7x.","PRICE"))
# --- guesses
for k,opts,ans in [("JLT",["1,124 AED","1,724 AED","2,324 AED"],1),("Downtown",["3,720 AED","4,720 AED","5,720 AED"],2),("DIP",["739 AED","1,139 AED","1,539 AED"],0),("Silicon Oasis",["649 AED","1,049 AED","1,449 AED"],1)]:
    x=X[k]; R[f"g_{k}"]=dict(tag="GUESS THE PRICE",src=SRCR,cta="Comment your answer · osnova.property",beat_frames=[150,75],beats=[
        dict(q=f"What does a ready office in {k} cost per sq ft?",opts=opts,ans=ans,why=f"Median of {x['n26']} ready deals in 2026",reveal=3.2),
        dict(big=f"{i0(x['p26'])} AED per sq ft",small=f"Up {x['g1']:.0f}% in a year",color="sand",size=130)],
        cap=cap(f"Guess the price: a ready office in {k}, per sq ft.\n\nAnswer: {i0(x['p26'])} AED, the median of {x['n26']} ready office deals registered in 2026, up {x['g1']:.0f}% in a year.\n\nDid you get it? Write A, B or C in the comments.","PRICE"))
R["g_yield_dip"]=dict(tag="GUESS THE YIELD",src=SRCR,cta="Follow @osnova.property · new data daily",beat_frames=[150,75],beats=[
    dict(q="Which Dubai district has the highest office yield?",opts=["Downtown","Business Bay","DIP"],ans=2,why=f"Rent {X['DIP']['rent']} ÷ price {X['DIP']['p26']} AED per sq ft",reveal=3.2),
    dict(big=f"DIP: {X['DIP']['y']:.1f}%",small=f"Downtown: {X['Downtown']['y']:.1f}%. Gross, before costs",color="sand")],
    cap=cap(f"Which Dubai district has the highest office yield?\n\nDIP: {X['DIP']['y']:.1f}% gross\nBusiness Bay: {X['Business Bay']['y']:.1f}%\nDowntown: {X['Downtown']['y']:.1f}%\n\nCheaper districts yield more: rents fall more slowly than prices as you leave the core.","YIELD"))
t=Bt.iloc[0]; R["g_tower"]=dict(tag="GUESS THE TOWER",src=SRCB,cta="Comment your answer · osnova.property",beat_frames=[150,75],beats=[
    dict(q="Which office tower grew most in Dubai in five years?",opts=["The Opus, Business Bay",nice(t.bn)[:26]+", JLT","Blvd Plaza, Downtown"],ans=1,why=f"{i0(t.median0)} to {i0(t.median1)} AED per sq ft",reveal=3.2),
    dict(big=f"+{t.g:.0f}%",small=f"{nice(t.bn)}, JLT",color="sand")],
    cap=cap(f"Which Dubai office tower grew most in five years?\n\n{nice(t.bn)}, JLT: +{t.g:.0f}%, from {i0(t.median0)} to {i0(t.median1)} AED per sq ft\nThe Opus by Omniyat, Business Bay: +232%\nBlvd Plaza T1, Downtown: +199%","PRICE"))
RO=[f"d_{k}" for k in GOOD]+[f"v_{a}_vs_{b}" for a,b in PAIRS]+[k for k in R if k.startswith("b_")]+[k for k in R if k.startswith("l_")]+["f_since2009"]+[k for k in R if k.startswith("g_")]
PO=[f"dc_{k}" for k in GOOD]+[f"vc_{a}_vs_{b}" for a,b in PAIRS]+[k for k in C if k.startswith("lc_")]+list(S)
# interleave so formats alternate
def mix(keys,pref):
    g={}; 
    for k in keys: g.setdefault(k.split("_")[0],[]).append(k)
    out=[]; 
    while any(g.values()):
        for p in list(g):
            if g[p]: out.append(g[p].pop(0))
    return out
RO=mix(RO,None); PO=mix(PO,None)
_f=lambda k:k.replace(" ","")
R={_f(k):v for k,v in R.items()}; C={_f(k):v for k,v in C.items()}; S={_f(k):v for k,v in S.items()}; RO=[_f(k) for k in RO]; PO=[_f(k) for k in PO]
if __name__=="__main__":
    print(len(RO),len(PO)); print(RO[:12]); print(PO[:12])
    for k in GOOD: print(k,{a:(round(b,1) if isinstance(b,float) else b) for a,b in X[k].items()})

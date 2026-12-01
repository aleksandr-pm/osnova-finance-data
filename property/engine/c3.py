"""Iteration 1 content. All numbers: DLD registered office sales, 2025 full year vs 2026 (1 Jan to 27 Nov), computed in facts.py."""
SRC="Source: DLD registered sales, office units, 2026 to 27 Nov"
FOOT="Market statistics, not an offer or investment advice."
TAGS="#dubairealestate #dubaioffice #dubaiproperty #dubaiinvestment #commercialrealestate"
def cap(body,word="DATA"):
    return body.strip()+f"\n\nFull data by district and building: osnova.property, link in bio. Or comment {word} and we will send you the table.\n\n{SRC}. {FOOT}\n\n{TAGS}"
i0=lambda v:f"{v:,.0f}"
R={}; C={}
R["f_24x"]=dict(tag="DUBAI OFFICES",src=SRC,beats=[
  dict(kick="Dubai office sales in 2020",big="AED 1 billion",color="white"),
  dict(kick="2026, with a month to go",big="AED 23.8 billion",color="sand",count=23.8,fmt=lambda v:f"AED {v:.1f} billion"),
  dict(big="24x in six years",small="4,667 offices sold this year",color="white")],
  cap=cap("Dubai sold AED 1 billion of offices in 2020. In 2026 it is AED 23.8 billion, with a month still to go.\n\n2020: 912 deals, AED 1.0bn\n2025: 4,563 deals, AED 13.2bn\n2026 to 27 Nov: 4,667 deals, AED 23.8bn"))
R["f_biggest"]=dict(tag="BIGGEST DEAL OF 2026",src=SRC,beats=[
  dict(kick="The most expensive office sold in Dubai this year",big="AED 70.4 million",color="sand",count=70.4,fmt=lambda v:f"AED {v:.1f} million"),
  dict(big="13,768 sq ft",small="one office in Business Bay",color="white"),
  dict(big="5 deals above AED 60M",small="in Dubai offices in 2026",color="white")],
  cap=cap("AED 70.4 million for one office. The biggest office deal registered in Dubai in 2026.\n\nEnara by Omniyat, Business Bay: AED 70.4M, 13,768 sq ft\nLumena by Omniyat: AED 69.0M\nBureau Lamar: AED 68.0M and AED 66.1M\nShahrukhz by Danube: AED 62.4M\n\n21% of all office deals this year are above AED 5 million."))
R["f_offplan_gap"]=dict(tag="OFF-PLAN VS READY",src=SRC,beats=[
  dict(kick="Dubai office prices, one year",big="Off-plan +67%",color="sand"),
  dict(big="Ready +13%",small="same city, same year",color="white"),
  dict(big="3,154 vs 1,774",small="AED per sq ft paid in 2026",color="white")],
  cap=cap("Off-plan office prices in Dubai rose 67% in a year. Ready offices rose 13%.\n\nOff-plan: 1,889 to 3,154 AED per sq ft\nReady: 1,574 to 1,774 AED per sq ft\nOff-plan share of sales: 31% in 2025, 64% in 2026\n\nPart of the gap is location: new towers go up on prime plots.","CHECK"))
R["f_under1m"]=dict(tag="DUBAI OFFICES · 2026",src=SRC,beats=[
  dict(kick="Dubai offices sold for under AED 1M",big="Only 8%",color="sand"),
  dict(big="21% cost over AED 5M",small="of 4,667 office deals this year",color="white"),
  dict(kick="The median office deal",big="AED 2.4 million",small="a year ago: AED 1.8 million",color="white")],
  cap=cap("Only 8% of Dubai offices sold in 2026 cost under AED 1 million.\n\nUnder AED 1M: 8%\nAED 1M to 2M: 29%\nAED 2M to 5M: 41%\nOver AED 5M: 21%\nMedian deal: AED 2.41M, against AED 1.80M in 2025","PRICE"))
R["f_district_rise"]=dict(tag="2026 VS 2025",src=SRC,beat_frames=[66,60,60,60,66],beats=[
  dict(big="Which Dubai office district rose most in 2026?",size=120,lines=3,color="white"),
  dict(kick="Ready offices, price per sq ft",big="Business Bay +7%",color="white"),
  dict(big="JLT +21%",small="Barsha Heights +21%",color="white"),
  dict(big="Silicon Oasis +23%",small="DIP +24%",color="white"),
  dict(big="Motor City +46%",small="1,065 to 1,551 AED per sq ft",color="sand")],
  cap=cap("Which Dubai office district rose most in 2026? Not Business Bay.\n\nReady offices, median price paid, 2025 to 2026:\nMotor City +46% (1,065 to 1,551, 12 deals)\nDIP +24% (595 to 739)\nSilicon Oasis +23% (850 to 1,049)\nJLT +21% (1,425 to 1,724)\nBarsha Heights +21% (1,650 to 2,000)\nBusiness Bay +7% (1,820 to 1,955)","PRICE"))
R["f_district_fall"]=dict(tag="2026 VS 2025",src=SRC,beats=[
  dict(big="One Dubai district where office prices fell this year",size=120,lines=3,color="white"),
  dict(kick="International City, ready offices",big="−23%",color="red"),
  dict(big="851 to 659",small="AED per sq ft. Thin market: 14 deals",color="white")],
  cap=cap("Office prices rose in almost every Dubai district in 2026. One went the other way.\n\nInternational City, ready offices: 851 to 659 AED per sq ft, −23%\nIt is a thin market: 14 ready deals this year, 20 last year, so one building can move the median.\n\nEverywhere else we track, prices rose: from +7% in Business Bay to +46% in Motor City.","PRICE"))
R["f_november"]=dict(tag="NOVEMBER 2026",src=SRC,beats=[
  dict(kick="Dubai office sales, 1 to 27 November",big="547 deals",color="sand",count=547,fmt=lambda v:f"{v:,.0f} deals"),
  dict(big="+18%",small="on the same days of November 2025",color="white"),
  dict(kick="Median price paid",big="2,025 AED per sq ft",small="up 10% on a year ago",color="white",size=130)],
  cap=cap("547 office sales in Dubai in the first 27 days of November, 18% more than a year ago.\n\nNovember 2026, 1 to 27: 547 deals, AED 1.84bn\nSame days of November 2025: 463 deals\nMedian price paid: 2,025 AED per sq ft, against 1,840 a year ago\nThe busiest month since February","MARKET"))
R["f_ticket"]=dict(tag="DUBAI OFFICES",src=SRC,beats=[
  dict(kick="Same number of offices sold",big="80% more money",color="sand"),
  dict(big="AED 13.2bn in 2025",small="4,563 deals",color="white",size=130),
  dict(big="AED 23.8bn in 2026",small="4,667 deals. Offices got bigger tickets",color="white",size=130)],
  cap=cap("Dubai sold about the same number of offices in 2026 as in 2025. Buyers paid 80% more for them.\n\n2025: 4,563 deals, AED 13.2bn\n2026 to 27 Nov: 4,667 deals, AED 23.8bn\nMedian deal: AED 1.80M to AED 2.41M\nThe driver: off-plan towers at 3,154 AED per sq ft, now 64% of sales"))

C["c_rose_fell"]=dict(tag="2026 VS 2025",word="PRICE",src=SRC,title="Dubai offices: what rose and what fell in 2026",sub="Ready offices, price paid per sq ft, by district",slides=[
  dict(head="Ready office prices, 2025 to 2026",rows=[("Motor City",46,"+46%",True),("DIP",24,"+24%",False),("Silicon Oasis",23,"+23%",False),("JLT",21,"+21%",False),("Barsha Heights",21,"+21%",False),("JVC",12,"+12%",False),("Business Bay",7,"+7%",False),("Arjan",7,"+7%",False),("International City",-23,"−23%",False)],note="Median AED per sq ft, districts with 10+ ready deals in both years."),
  dict(head="The biggest riser",big="+46%",line="Motor City: 1,065 to 1,551 AED per sq ft. Small sample, 12 ready deals this year."),
  dict(head="The two deepest markets",rows=[("JLT",21,"+21%  1,724",True),("Business Bay",7,"+7%  1,955",False)],note="JLT: 599 ready deals in 2026. Business Bay: 658. Together they are most of the ready market."),
  dict(head="The one that fell",big="−23%",neg=True,line="International City: 851 to 659 AED per sq ft. A thin market, 14 deals.")],
  cap=cap("Dubai office prices in 2026: what rose and what fell.\n\nReady offices, median price paid per sq ft, 2025 to 2026:\nMotor City +46%\nDIP +24%\nSilicon Oasis +23%\nJLT +21%\nBarsha Heights +21%\nBusiness Bay +7%\nInternational City −23%\n\nSave this for your next negotiation.","PRICE"))
C["c_five_numbers"]=dict(tag="DUBAI OFFICES · 2026",word="DATA",src=SRC,title="The Dubai office market in 5 numbers",sub="2026, with one month to go",slides=[
  dict(head="Money spent on offices",big="AED 23.8bn",line="Up 80% on all of 2025, with a month still to go."),
  dict(head="Offices sold",big="4,667",line="Already more than the 4,563 sold in all of 2025."),
  dict(head="Sold before they are built",big="64%",line="Off-plan share of office sales. It was 31% a year ago and 6% in 2024."),
  dict(head="The median deal",big="AED 2.4M",line="Up from AED 1.8M in 2025. Only 8% of offices now sell under AED 1M."),
  dict(head="Price paid for a ready office",big="1,774",line="AED per sq ft, up 13% in a year. Off-plan: 3,154, up 67%.")],
  cap=cap("The Dubai office market in 5 numbers, 2026.\n\n1. AED 23.8bn spent on offices, +80% on 2025\n2. 4,667 offices sold\n3. 64% sold off-plan, against 31% a year ago\n4. Median deal AED 2.4M\n5. Ready office: 1,774 AED per sq ft, +13%"))
C["c_offplan"]=dict(tag="OFF-PLAN VS READY",word="CHECK",src=SRC,title="Off-plan offices now cost 78% more than ready ones",sub="Dubai, price paid per sq ft, 2025 vs 2026",slides=[
  dict(head="Price paid per sq ft in 2026",rows=[("Off-plan",3154,"3,154 AED",True),("Ready",1774,"1,774 AED",False)],note="Median of 4,667 registered office sales."),
  dict(head="A year ago the gap was 20%",rows=[("Off-plan 2025",1889,"1,889",False),("Ready 2025",1574,"1,574",False),("Off-plan 2026",3154,"3,154",True),("Ready 2026",1774,"1,774",False)]),
  dict(head="Share of offices sold off-plan",rows=[("2024",6,"6%",False),("2025",31,"31%",False),("2026",64,"64%",True)]),
  dict(head="Before you pay the premium",big="Compare",line="the off-plan price with what buyers paid for ready offices in the same district. Part of the gap is location, part is the payment plan.")],
  cap=cap("Off-plan offices in Dubai now cost 78% more per sq ft than ready ones. A year ago the gap was 20%.\n\n2025: off-plan 1,889, ready 1,574 AED per sq ft\n2026: off-plan 3,154, ready 1,774\nOff-plan share of sales: 6% (2024), 31% (2025), 64% (2026)","CHECK"))
C["c_biggest"]=dict(tag="BIGGEST DEALS · 2026",word="DATA",src=SRC,title="The 5 biggest office deals in Dubai this year",sub="All above AED 60 million",slides=[
  dict(head="Biggest office deals of 2026, AED million",rows=[("Enara by Omniyat",70.4,"70.4M",True),("Lumena by Omniyat",69.0,"69.0M",False),("Bureau Lamar",68.0,"68.0M",False),("Bureau Lamar",66.1,"66.1M",False),("Shahrukhz by Danube",62.4,"62.4M",False)],note="Single registered office sales. Four of five are in Business Bay."),
  dict(head="Number one",big="AED 70.4M",line="Enara by Omniyat, Business Bay. 13,768 sq ft at 5,112 AED per sq ft. Registered 14 January."),
  dict(head="Price per sq ft at the top",rows=[("Bureau Lamar",6415,"6,415",True),("Lumena",6084,"6,084",False),("Enara",5112,"5,112",False),("Shahrukhz",4837,"4,837",False),("Ready office, Dubai",1774,"1,774",False)]),
  dict(head="How rare is it",big="21%",line="of Dubai office deals in 2026 are above AED 5 million. Only 8% are under AED 1 million.")],
  cap=cap("The 5 biggest office deals in Dubai in 2026. All above AED 60 million.\n\n1. Enara by Omniyat, Business Bay: AED 70.4M\n2. Lumena by Omniyat: AED 69.0M\n3. Bureau Lamar: AED 68.0M\n4. Bureau Lamar: AED 66.1M\n5. Shahrukhz by Danube: AED 62.4M"))
C["c_top_projects"]=dict(tag="MOST TRADED · 2026",word="REVIEW",src=SRC,title="Where Dubai bought offices in 2026",sub="The 8 most traded office projects",slides=[
  dict(head="Office sales by project, 2026",rows=[("Shahrukhz by Danube",569,"569",True),("HQ by ROVE",252,"252",False),("RAW District 2",218,"218",False),("Samana Business Hub",198,"198",False),("RAW District",181,"181",False),("Lumena Alta",155,"155",False),("Burj Capital",121,"121",False),("ASPIRZ by Danube",115,"115",False)],note="All eight are off-plan."),
  dict(head="Number one",big="569",line="offices sold in Shahrukhz by Danube. One in eight office deals in Dubai this year."),
  dict(head="What buyers paid, AED per sq ft",rows=[("Lumena Alta",6122,"6,122",True),("HQ by ROVE",4699,"4,699",False),("Shahrukhz",4141,"4,141",False),("Burj Capital",3551,"3,551",False),("ASPIRZ",2369,"2,369",False),("RAW District",2112,"2,112",False),("Samana Hub",1925,"1,925",False)]),
  dict(head="A new office district",big="597",line="office sales in Downtown Jebel Ali this year. None were registered there before June.")],
  cap=cap("Where Dubai bought offices in 2026: the 8 most traded projects. All off-plan.\n\nShahrukhz by Danube: 569 sales, 4,141 AED per sq ft\nHQ by ROVE: 252, 4,699\nRAW District 2 by Imtiaz: 218, 2,080\nSamana Business Hub: 198, 1,925\nLumena Alta by Omniyat: 155, 6,122","REVIEW"))
C["c_since_2020"]=dict(tag="2020 TO 2026",word="DATA",src=SRC,title="From AED 1bn to AED 23.8bn: Dubai office sales since 2020",sub="Registered office sales by year",slides=[
  dict(head="Office sales, AED billion",rows=[("2020",1.0,"1.0",False),("2021",2.0,"2.0",False),("2022",3.2,"3.2",False),("2023",4.7,"4.7",False),("2024",6.5,"6.5",False),("2025",13.2,"13.2",False),("2026",23.8,"23.8",True)],note="2026 is 1 January to 27 November."),
  dict(head="Number of deals",rows=[("2020",912,"912",False),("2022",2239,"2,239",False),("2024",2958,"2,958",False),("2025",4563,"4,563",False),("2026",4667,"4,667",True)]),
  dict(head="Money grew faster than deals",big="24x",line="the value of office sales since 2020. The number of deals grew 5x."),
  dict(head="Why",big="64%",line="of 2026 sales are off-plan towers, at 3,154 AED per sq ft. Ready offices trade at 1,774.")],
  cap=cap("Dubai office sales: AED 1bn in 2020, AED 23.8bn in 2026.\n\n2020: AED 1.0bn, 912 deals\n2022: AED 3.2bn\n2024: AED 6.5bn\n2025: AED 13.2bn, 4,563 deals\n2026 to 27 Nov: AED 23.8bn, 4,667 deals"))
C["c_2m_buys"]=dict(tag="WHAT AED 2M BUYS",word="PRICE",src=SRC,title="What AED 2 million buys in Dubai offices",sub="Sq ft of ready office by district, at 2026 prices",slides=[
  dict(head="Sq ft of ready office for AED 2M",rows=[("DIP",2706,"2,706",True),("Silicon Oasis",1907,"1,907",False),("Arjan",1748,"1,748",False),("JVC",1330,"1,330",False),("Motor City",1289,"1,289",False),("JLT",1160,"1,160",False),("Business Bay",1023,"1,023",False),("Barsha Heights",1000,"1,000",False)],note="AED 2M divided by the median price paid per sq ft for ready offices in 2026."),
  dict(head="Most space",big="2,706 sq ft",line="in DIP, at 739 AED per sq ft."),
  dict(head="In the core",big="1,023 sq ft",line="in Business Bay, at 1,955 AED per sq ft. JLT: 1,160 sq ft."),
  dict(head="The median Dubai office deal",big="AED 2.4M",line="for about 1,077 sq ft in 2026.")],
  cap=cap("What AED 2 million buys in Dubai offices, at prices paid in 2026.\n\nDIP: 2,706 sq ft\nSilicon Oasis: 1,907\nArjan: 1,748\nJVC: 1,330\nJLT: 1,160\nBusiness Bay: 1,023\nBarsha Heights: 1,000","PRICE"))
C["c_november"]=dict(tag="NOVEMBER 2026",word="MARKET",src=SRC,title="Dubai office market: November in numbers",sub="1 to 27 November, registered with DLD",slides=[
  dict(head="Office sales in November",big="547",line="deals in 27 days. 18% more than the same days of November 2025."),
  dict(head="Office sales per month, 2026",rows=[("Jun",334,"334",False),("Jul",382,"382",False),("Aug",326,"326",False),("Sep",423,"423",False),("Oct",422,"422",False),("Nov",547,"547",True)],note="November is 1 to 27. The busiest month since February."),
  dict(head="Median price paid",big="2,025",line="AED per sq ft, up 10% on November 2025."),
  dict(head="Money spent",big="AED 1.84bn",line="on offices in 27 days.")],
  cap=cap("Dubai office market, November 2026 in numbers.\n\n547 office sales in 27 days, +18% on a year ago\nMedian price paid: 2,025 AED per sq ft, +10%\nAED 1.84bn spent\nThe busiest month since February","MARKET"))
RO=["f_24x","f_district_rise","f_biggest","f_under1m","f_offplan_gap","f_district_fall","f_november","f_ticket"]
CO=["c_rose_fell","c_five_numbers","c_biggest","c_2m_buys","c_offplan","c_top_projects","c_since_2020","c_november"]

FOLLOW="Follow @osnova.property · new data daily"
for k,ct in {"f_24x":FOLLOW,"f_district_rise":"Comment PRICE for the full table","f_under1m":FOLLOW,"f_district_fall":"Comment PRICE for the full table","f_ticket":FOLLOW}.items(): R[k]["cta"]=ct
for k in ("c_five_numbers","c_since_2020","c_november"): C[k]["cta2"]="Follow @osnova.property for new Dubai data every day"
R["g_guess_bb"]=dict(tag="GUESS THE PRICE",src=SRC,cta="Comment your answer · osnova.property",beat_frames=[150,75],beats=[
  dict(q="What does a ready office in Business Bay cost per sq ft?",opts=["1,255 AED","1,955 AED","2,955 AED"],ans=1,why="Median of 658 ready deals in 2026",reveal=3.2),
  dict(big="1,955 AED per sq ft",small="Off-plan in the same district: 4,797",color="sand",size=130)],
  cap=cap("Guess the price: a ready office in Business Bay, per sq ft.\n\nAnswer: 1,955 AED, the median of 658 ready office deals registered in 2026.\nOff-plan offices in the same district: 4,797 AED per sq ft.\n\nDid you get it? Write A, B or C in the comments.","PRICE"))
R["g_guess_share"]=dict(tag="GUESS THE NUMBER",src=SRC,cta=FOLLOW,beat_frames=[150,75],beats=[
  dict(q="How many Dubai offices are sold before they are built?",opts=["1 in 4","1 in 2","2 in 3"],ans=2,why="64% of 4,667 office sales in 2026",reveal=3.2),
  dict(big="64% off-plan",small="A year ago: 31%. In 2024: 6%",color="sand")],
  cap=cap("How many Dubai offices are sold before they are built?\n\nAnswer: about 2 in 3. Off-plan is 64% of office sales in 2026.\n2025: 31%\n2024: 6%\n\nWrite your guess in the comments before you watch to the end."))
R["l_top5_projects"]=dict(tag="TOP 5 · 2026",src=SRC,cta="Comment REVIEW for our project reviews",beat_frames=[210],beats=[
  dict(title="Most sold office projects in Dubai, 2026",list=[("5. RAW District","181"),("4. Samana Business Hub","198"),("3. RAW District 2","218"),("2. HQ by ROVE","252"),("1. Shahrukhz by Danube","569")],step=0.9)],
  cap=cap("The 5 most sold office projects in Dubai in 2026.\n\n1. Shahrukhz by Danube: 569 sales\n2. HQ by ROVE: 252\n3. RAW District 2 by Imtiaz: 218\n4. Samana Business Hub: 198\n5. RAW District by Imtiaz: 181\n\nAll five are off-plan.","REVIEW"))
R["l_top5_risers"]=dict(tag="TOP 5 · 2026 VS 2025",src=SRC,cta="osnova.property · link in bio",beat_frames=[210],beats=[
  dict(title="Where ready office prices rose most",list=[("5. Barsha Heights","+21%"),("4. JLT","+21%"),("3. Silicon Oasis","+23%"),("2. DIP","+24%"),("1. Motor City","+46%")],step=0.9)],
  cap=cap("Where ready office prices rose most in Dubai in 2026.\n\n1. Motor City +46%\n2. DIP +24%\n3. Silicon Oasis +23%\n4. JLT +21%\n5. Barsha Heights +21%\n\nMedian price paid per sq ft, 2025 to 2026, districts with 10+ ready deals.","PRICE"))
S={}
S["s_64"]=dict(tag="STAT OF THE DAY",big="64%",line="of Dubai offices sold in 2026 were not built yet",sub="Off-plan share of office sales. It was 31% in 2025",src=SRC,cta="Follow @osnova.property · new data daily",
  cap=cap("64% of Dubai offices sold in 2026 were not built yet.\n\nOff-plan share of office sales:\n2024: 6%\n2025: 31%\n2026: 64%","CHECK"))
S["s_70m"]=dict(tag="STAT OF THE DAY",big="AED 70.4M",line="The most expensive office sold in Dubai this year",sub="13,768 sq ft in Business Bay",src=SRC,
  cap=cap("AED 70.4 million: the most expensive office sold in Dubai in 2026.\n\nEnara by Omniyat, Business Bay, 13,768 sq ft, 5,112 AED per sq ft.\nFive office deals this year are above AED 60 million."))
S["s_24m"]=dict(tag="STAT OF THE DAY",big="AED 2.4M",line="The median Dubai office deal in 2026",sub="A year ago: AED 1.8M",src=SRC,cta="Comment PRICE and we will send the table",
  cap=cap("AED 2.4 million: the median office deal in Dubai in 2026. A year ago it was AED 1.8 million.\n\nUnder AED 1M: 8% of deals\nAED 1M to 2M: 29%\nAED 2M to 5M: 41%\nOver AED 5M: 21%","PRICE"))
S["s_547"]=dict(tag="NOVEMBER 2026",big="547",line="office sales in Dubai in 27 days of November",sub="18% more than a year ago",src=SRC,
  cap=cap("547 office sales in Dubai in the first 27 days of November, 18% more than a year ago.\n\nMedian price paid: 2,025 AED per sq ft\nAED 1.84bn spent\nThe busiest month since February","MARKET"))
RO=["f_24x","g_guess_bb","f_district_rise","l_top5_projects","f_biggest","f_under1m","g_guess_share","f_offplan_gap","l_top5_risers","f_district_fall","f_november","f_ticket"]
PO=["c_rose_fell","s_64","c_five_numbers","c_biggest","s_70m","c_2m_buys","c_offplan","s_24m","c_top_projects","c_since_2020","s_547","c_november"]

import sys, os, json, random
sys.path.insert(0,'/home/claude/s8'); import s8
from s8 import K
D=json.load(open('d8.json')); L=D["lines"]; d20=D["deals"]["2020"]; d26=D["deals2026"]
NM={"THEBINARYBYOMNIYAT":"The Binary","JUMEIRAHBUSINESSCENTRE4":"JBC 4","JUMEIRAHBUSINESSCENTRE1":"JBC 1","AGTOWER":"AG Tower","JUMEIRAHBUSINESSCENTRE2":"JBC 2","AUTOWER":"AU Tower",
    "JUMEIRAHBUSINESSCENTRE5":"JBC 5","THEOPUSBYOMNIYAT":"The Opus","THEONYX":"The Onyx","SILVERTOWER":"Silver Tower","REGALTOWER":"Regal Tower","BAYSQUARE":"Bay Square","BDBOULEVARDPLAZA":"Boulevard Plaza","ALMASTOWER":"Almas Tower"}
AR={"Al Thanyah Fifth":"JLT","Business Bay":"Business Bay","Al Thanyah Third":"The Greens","Burj Khalifa":"Downtown"}
FOOT="Market statistics, not an offer or investment advice."; TAGS="#dubairealestate #dubaioffice #dubaiproperty #dubaiinvestment #commercialrealestate"
OPEN=[dict(big="Nobody wanted offices.",small=f"{d20:,} office deals in the whole city that year."),
      dict(big="Six years ago this tower was cheap.",small=f"Dubai sold {d20:,} offices in 2020. In 2026: {d26:,}."),
      dict(big="Buy an office, or wait?",small=f"In 2020 most people waited. Only {d20:,} offices sold all year.")]
TOW=["k1","k11","k14","k16","k17","k12","k6","k8","k9","k10","k5","k2"]; MOOD=["k15","k7","k4","k3"]
ST={}
for j,k in enumerate(NM):
    v=L[k]; nm=NM[k]; ar=AR[v["area"]]; rnd=random.Random(j*7+1)
    worst=("Business Tower, Business Bay",78) if (ar=="Business Bay" and j%2==0) else ("Indigo Optima, International City",0)
    c=s8.tower_story(v,nm,ar,worst,d20,d26); sc=c["scenes"]
    sc[0].update(OPEN[j%3]); 
    if worst[1]==0: sc[4].update(big="0%",small="Six years, no growth. The building decides, not the city.")
    tw=rnd.sample(TOW,3); sc[0]["clip"]=MOOD[j%4]; sc[1]["clip"]=tw[0]; sc[2]["clip"]=tw[1]; sc[3]["clip"]="k13" if j%2==0 else tw[2]; sc[4]["clip"]="k20" if j%2==0 else MOOD[(j+2)%4]; sc[5]["clip"]="k18" if j%2==0 else "k19"
    a,b=v["vs"][0],v["vs"][-1]
    c["cap"]=(f"In 2020 a 1,000 sq ft office in {nm}, {ar}, cost about AED {K(a*1000)}. Today the same space is about AED {K(b*1000)}.\n\n"+
      "\n".join(f"{y}: AED {p:,} per sq ft ({n} deals)" for y,p,n in zip(v["ys"],v["vs"],v["ns"]))+
      f"\n\nSame years, {worst[0]}: {worst[1]:+d}%. The building decides, not the city.\n\nWhat did offices in your building sell for? osnova.property, link in bio. Or comment PRICE with the building name and we will send you the deals.\n\nSource: DLD ready office sales, median price per sq ft, 2026 to 4 Dec. One year's median, not one specific unit. {FOOT}\n\n{TAGS}")
    c["voice"]=(f"Dubai, twenty twenty. {sc[0]['big']} One thousand square feet in {nm}, {ar}, cost about {round(a*1000/1e3)} thousand dirhams. "
      f"Then prices started to climb, year after year. Today the same office is worth about {b*1000/1e6:.1f} million. "
      f"But in the same years, {worst[0].split(',')[0]} {'did not grow at all' if worst[1]==0 else 'grew only '+str(worst[1])+' percent'}. The building decides, not the city. "
      f"Check what offices in your building really sold for. Link in bio.")
    ST[f"st_{nm.lower().replace(' ','_')}"]=c
if __name__=="__main__":
    part,parts=int(sys.argv[1]),int(sys.argv[2]); TR=sorted(os.listdir(s8.MUSIC)); os.makedirs("out",exist_ok=True)
    for i,(k,c) in enumerate(ST.items()):
        if i%parts!=part or os.path.exists(f"out/{k}.mp4"): continue
        s8.render(c,f"out/{k}.tmp.mp4",os.path.join(s8.MUSIC,TR[i%len(TR)]),seed=i); os.rename(f"out/{k}.tmp.mp4",f"out/{k}.mp4"); print("done",k,flush=True)

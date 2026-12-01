import pandas as pd, numpy as np, json
d=pd.read_csv('/tmp/claude-0/dld_sales.csv'); d=d[d.GROUP_EN=='Sales'].drop_duplicates('TRANSACTION_NUMBER'); d['m']=d.INSTANCE_DATE.str[:7]
d['sqft']=d.ACTUAL_AREA*10.764; d['psf']=d.TRANS_VALUE/d.sqft
u=d[d.PROP_TYPE_EN=='Unit']; o=u[u.PROP_SB_TYPE_EN=='Office']; s=u[u.PROP_SB_TYPE_EN.isin(['Shop','Show Rooms'])]
h=pd.read_csv('/mnt/user-data/uploads/office_sales_dld.csv',low_memory=False); h=h[(h.trans_group=='Sales')&(h.property_type=='Unit')&(h.property_sub_type=='Office')].drop_duplicates('transaction_id')
h['y']=h.txn_date.str[:4]; h['m']=h.txn_date.str[:7]; h25=h[h.y=='2025']
F={}
F['o26']=dict(n=len(o),val=o.TRANS_VALUE.sum()/1e9,psf=o.psf.median(),off=(o.IS_OFFPLAN_EN=='Off-Plan').mean()*100,ready=o[o.IS_OFFPLAN_EN=='Ready'].psf.median(),offpsf=o[o.IS_OFFPLAN_EN=='Off-Plan'].psf.median(),ticket=o.TRANS_VALUE.median(),last=d.INSTANCE_DATE.max())
F['o25']=dict(n=len(h25),val=h25.price_aed.sum()/1e9,psf=h25.price_per_sqft.median(),off=(h25.reg_type=='off_plan').mean()*100,ready=h25[h25.reg_type=='ready'].price_per_sqft.median(),offpsf=h25[h25.reg_type=='off_plan'].price_per_sqft.median(),ticket=h25.price_aed.median())
F['o25_jan_nov27']=dict(n=len(h25[h25.txn_date<='2025-11-27']),val=h25[h25.txn_date<='2025-11-27'].price_aed.sum()/1e9)
F['nov']=dict(n26=len(o[o.m=='2026-11']),n25=len(h25[(h25.m=='2025-11')&(h25.txn_date<='2025-11-27')]),psf26=o[o.m=='2026-11'].psf.median(),psf25=h25[h25.m=='2025-11'].price_per_sqft.median())
MAP={'BUSINESS BAY':('Business Bay','Business Bay'),'JUMEIRAH LAKES TOWERS':('Al Thanyah Fifth','JLT'),'BARSHA HEIGHTS':('Al Thanyah First','Barsha Heights'),'SILICON OASIS':('Nadd Hessa','Silicon Oasis'),
     'JUMEIRAH VILLAGE CIRCLE':('Al Barsha South Fourth','JVC'),'ARJAN':('Al Barshaa South Third','Arjan'),'MOTOR CITY':('Al Hebiah First','Motor City'),'INTERNATIONAL CITY PH 1':('Al Warsan First','International City'),
     'DUBAI INVESTMENT PARK FIRST':('Dubai Investment Park First','DIP')}
print(sorted(o.AREA_EN.unique())[:80])
R=[]
for a,(dn,en) in MAP.items():
    x=o[(o.AREA_EN.str.upper()==a)&(o.IS_OFFPLAN_EN=='Ready')]; y=h25[(h25.area_name==dn)&(h25.reg_type=='ready')]
    if len(x)>=10 and len(y)>=10: R.append((en,round(y.price_per_sqft.median()),round(x.psf.median()),len(y),len(x)))
F['ready_yoy']=R
F['top_proj']=[(k,int(v.psf.size),round(v.psf.median())) for k,v in sorted(o.groupby('PROJECT_EN'),key=lambda kv:-len(kv[1]))[:10]]
F['months26']=o.groupby('m').psf.size().to_dict()
F['shop26']=dict(n=len(s),psf=s.psf.median(),val=s.TRANS_VALUE.sum()/1e9)
big=o.sort_values('TRANS_VALUE',ascending=False).head(6)[['INSTANCE_DATE','AREA_EN','PROJECT_EN','TRANS_VALUE','sqft','psf']]
F['big']=[(r.INSTANCE_DATE[:10],r.AREA_EN,r.PROJECT_EN,round(r.TRANS_VALUE/1e6,1),round(r.sqft),round(r.psf)) for r in big.itertuples()]
F['tick_dist']=dict(under1=(o.TRANS_VALUE<1e6).mean()*100,m1_2=((o.TRANS_VALUE>=1e6)&(o.TRANS_VALUE<2e6)).mean()*100,m2_5=((o.TRANS_VALUE>=2e6)&(o.TRANS_VALUE<5e6)).mean()*100,over5=(o.TRANS_VALUE>=5e6).mean()*100)
F['size']=dict(med=o.sqft.median(),med25=h25.area_sqft.median())
F['hist']={y:(len(g),round(g.price_aed.sum()/1e9,2),round(g.price_per_sqft.median())) for y,g in h[h.y>='2019'].groupby('y')}
json.dump(F,open('facts.json','w'),default=str,indent=1)
for k,v in F.items(): print(k,v)

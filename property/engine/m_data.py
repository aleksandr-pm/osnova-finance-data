import pandas as pd, numpy as np, json
h=pd.read_csv('/mnt/user-data/uploads/office_sales_dld.csv',low_memory=False); h=h[(h.trans_group=='Sales')&(h.property_type=='Unit')&(h.property_sub_type=='Office')].drop_duplicates('transaction_id'); h['y']=h.txn_date.str[:4].astype(int)
d=pd.read_csv('/tmp/claude-0/dld_sales.csv'); d=d[d.GROUP_EN=='Sales'].drop_duplicates('TRANSACTION_NUMBER'); o=d[(d.PROP_TYPE_EN=='Unit')&(d.PROP_SB_TYPE_EN=='Office')].copy(); o['psf']=o.TRANS_VALUE/(o.ACTUAL_AREA*10.764)
r=pd.read_csv('/home/claude/inv/rent_area.csv'); r=r[(r.segment=='Office')&(r.version=='New')]
MAP={'Business Bay':('BUSINESS BAY','Business Bay'),'JLT':('JUMEIRAH LAKES TOWERS','Al Thanyah Fifth'),'Barsha Heights':('BARSHA HEIGHTS','Al Thanyah First'),'Silicon Oasis':('SILICON OASIS','Nadd Hessa'),
     'JVC':('JUMEIRAH VILLAGE CIRCLE','Al Barsha South Fourth'),'Arjan':('ARJAN','Al Barshaa South Third'),'Motor City':('MOTOR CITY','Al Hebiah First'),'DIP':('DUBAI INVESTMENT PARK FIRST','Dubai Investment Park First'),
     'International City':('INTERNATIONAL CITY PH 1','Al Warsan First'),'Downtown':('BURJ KHALIFA','Burj Khalifa'),'Dubai Marina':('DUBAI MARINA','Marsa Dubai'),'The Greens':('THE GREENS','Al Thanyah Third'),'Sheikh Zayed Rd':('Trade Center First','Trade Center First'),'Sports City':('DUBAI SPORTS CITY','Al Hebiah Fourth')}
D={}
for en,(mk,dn) in MAP.items():
    hh=h[(h.area_name==dn)&(h.reg_type=='ready')]; x=o[(o.AREA_EN==mk)&(o.IS_OFFPLAN_EN=='Ready')]
    def med(y):
        g=hh[hh.y==y]; return (round(g.price_per_sqft.median()),len(g)) if len(g)>=5 else (None,len(g))
    rr=r[r.area_name==dn].set_index('year')
    D[en]=dict(p20=med(2020),p21=med(2021),p23=med(2023),p24=med(2024),p25=med(2025),p26=(round(x.psf.median()),len(x)) if len(x)>=5 else (None,len(x)),
        rent26=(round(rr.median_psf[2026]),int(rr.contracts_physical[2026])) if 2026 in rr.index else None, rent25=round(rr.median_psf[2025]) if 2025 in rr.index else None,rent20=round(rr.median_psf[2020]) if 2020 in rr.index else None,
        deals26=int((o.AREA_EN==mk).sum()),deals25=int(((h.area_name==dn)&(h.y==2025)).sum()),ticket26=round(o[o.AREA_EN==mk].TRANS_VALUE.median()) if (o.AREA_EN==mk).sum()>=5 else None)
for k,v in D.items(): print(k,v)
# buildings: ready-era growth 2020-21 -> 2025, >=5 deals each side
b=h[h.reg_type=='ready'].copy(); b['bn']=b.building_name.fillna(b.project_name)
a=b[b.y.isin([2020,2021])].groupby(['bn','area_name']).price_per_sqft.agg(['size','median']); z=b[b.y==2025].groupby(['bn','area_name']).price_per_sqft.agg(['size','median'])
j=a.join(z,lsuffix='0',rsuffix='1').dropna(); j=j[(j.size0>=8)&(j.size1>=8)]; j['g']=(j.median1/j.median0-1)*100
print(j.sort_values('g',ascending=False).round(0).head(25).to_string()); print(j.sort_values('g').round(0).head(12).to_string()); print(len(j))
j.reset_index().to_csv('bld_growth.csv',index=False); json.dump(D,open('districts.json','w'),indent=1)

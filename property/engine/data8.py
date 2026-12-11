import pandas as pd, re, json
N=lambda s: re.sub(r'[^A-Z0-9]','',str(s).upper())
d=pd.read_csv('live.csv',low_memory=False); d=d[d.GROUP_EN=='Sales'].drop_duplicates('TRANSACTION_NUMBER')
print('live to',d.INSTANCE_DATE.max() if 'INSTANCE_DATE' in d else [c for c in d.columns if 'DATE' in c])
of=d[(d.PROP_TYPE_EN=='Unit')&(d.PROP_SB_TYPE_EN=='Office')]
o=of[of.IS_OFFPLAN_EN=='Ready'].copy(); o['psf']=o.TRANS_VALUE/(o.ACTUAL_AREA*10.764); o['k']=o.PROJECT_EN.map(N)
live=o.groupby('k').psf.agg(['size','median'])
h0=pd.read_csv('/mnt/user-data/uploads/office_sales_dld.csv',low_memory=False); h0=h0[(h0.trans_group=='Sales')&(h0.property_type=='Unit')&(h0.property_sub_type=='Office')].drop_duplicates('transaction_id'); h0['y']=h0.txn_date.str[:4].astype(int)
yc=h0.groupby('y').size(); print(yc.loc[2018:].to_dict(), 'live2026',len(of))
h=h0[(h0.reg_type=='ready')&(h0.price_per_sqft>100)&(h0.price_per_sqft<20000)&(h0.y<2026)].copy(); h['k']=h.project_name.map(N)
nm=h.groupby('k').agg(p=('project_name','first'),a=('area_name','first'))
G=h.groupby(['k','y']).price_per_sqft.agg(['size','median'])
out={}
for k in live.index:
    if k=='NAN' or k not in nm.index or live.loc[k,'size']<8: continue
    ys=list(range(2020,2026)); vs=[];ns=[];ok=True
    for y in ys:
        if (k,y) not in G.index or G.loc[(k,y),'size']<5: ok=False;break
        vs.append(int(G.loc[(k,y),'median'])); ns.append(int(G.loc[(k,y),'size']))
    if not ok: continue
    vs.append(int(live.loc[k,'median'])); ns.append(int(live.loc[k,'size'])); ys.append(2026)
    if vs[0]<400 or max(max(b/a,a/b) for a,b in zip(vs,vs[1:]))>2.0: continue
    out[k]=dict(name=nm.loc[k,'p'],area=nm.loc[k,'a'],ys=ys,vs=vs,ns=ns,g=vs[-1]/vs[0])
json.dump(dict(lines=out,deals={int(k):int(v) for k,v in yc.items()},deals2026=int(len(of))),open('d8.json','w'))
for k,v in sorted(out.items(),key=lambda x:-x[1]['g']): print(v['name'],'|',v['area'],v['vs'],round(v['g'],2))

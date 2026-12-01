"""append items to property/queue.json: reels (R, order RO) and posts (C carousels / S singles, order PO)"""
import sys, json, shutil, os, glob
sys.path.insert(0,'/home/claude/p3')
def add(mod, RO, PO, prefix=""):
    R="/home/claude/osnova-finance-data/property"; q=json.load(open(f"{R}/queue.json",encoding="utf-8")); have={x["id"] for x in q}; n=0
    for k in RO:
        if k in have: continue
        shutil.copy(f"/home/claude/p3/out/{k}.mp4",f"{R}/media/{k}.mp4"); c=mod.R[k]["cap"]; assert len(c)<2200 and "—" not in c,k
        q.append(dict(id=k,type="reel",file=f"media/{k}.mp4",caption=c,thumb_ms=1500,format="fact")); n+=1
    for k in PO:
        if k in have: continue
        if k in mod.C:
            fs=sorted(glob.glob(f"/home/claude/p3/out/{k}/*.jpg"),key=lambda f:int(os.path.basename(f)[:-4])); os.makedirs(f"{R}/media/{k}",exist_ok=True); out=[]
            for f in fs: shutil.copy(f,f"{R}/media/{k}/{os.path.basename(f)}"); out.append(f"media/{k}/{os.path.basename(f)}")
            c=mod.C[k]["cap"]; q.append(dict(id=k,type="carousel",files=out,caption=c))
        else:
            shutil.copy(f"/home/claude/p3/out/{k}.jpg",f"{R}/media/{k}.jpg"); c=mod.S[k]["cap"]; q.append(dict(id=k,type="post",file=f"media/{k}.jpg",caption=c))
        assert len(c)<2200 and "—" not in c,k; n+=1
    json.dump(q,open(f"{R}/queue.json","w",encoding="utf-8"),ensure_ascii=False,indent=1); print("added",n,"queue",len(q))
if __name__=="__main__":
    import c3; add(c3,c3.RO,c3.PO)

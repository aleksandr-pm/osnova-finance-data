import sys, os; sys.path.insert(0,'/home/claude/p3')
import e3, m3
TR=sorted(os.listdir(e3.MUSIC)); mode=sys.argv[1]
if mode=="render":
    part,parts=int(sys.argv[2]),int(sys.argv[3])
    for i,k in enumerate(m3.RO):
        if i%parts!=part or os.path.exists(f"/home/claude/p3/out/{k}.mp4"): continue
        r=e3.FactReel(m3.R[k]); bg=e3.build_bg(k,r.L,sum(map(ord,k))); e3.render(r,bg,os.path.join(e3.MUSIC,TR[i%len(TR)]),f"/home/claude/p3/out/{k}.tmp.mp4"); os.rename(f"/home/claude/p3/out/{k}.tmp.mp4",f"/home/claude/p3/out/{k}.mp4"); print("done",k,flush=True)
else:
    for i,k in enumerate(m3.PO):
        if k in m3.C: e3.carousel(m3.C[k],f"/home/claude/p3/out/{k}",i+2)
        else: e3.single(m3.S[k],f"/home/claude/p3/out/{k}.jpg",i+1)
    print("posts",len(m3.PO))

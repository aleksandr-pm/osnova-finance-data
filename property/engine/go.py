import sys, os; sys.path.insert(0,'/home/claude/p3')
import e3, c3
TR=sorted(os.listdir(e3.MUSIC))
def reel(k): return e3.FactReel(c3.R[k])
mode=sys.argv[1]
if mode=="stills":
    for k in sys.argv[2:]:
        r=reel(k); bg=e3.build_bg(k,r.L,sum(map(ord,k)))
        acc=0; fr=[]
        for n in r.L: fr.append(acc+n-8); acc+=n
        e3.stills(r,bg,fr,f"/home/claude/p3/st_{k}.png")
elif mode=="render":
    os.makedirs("/home/claude/p3/out",exist_ok=True)
    for k in sys.argv[2:]:
        r=reel(k); bg=e3.build_bg(k,r.L,sum(map(ord,k))); i=c3.RO.index(k)
        e3.render(r,bg,os.path.join(e3.MUSIC,TR[i%len(TR)]),f"/home/claude/p3/out/{k}.mp4"); print("done",k,flush=True)
else:
    for i,k in enumerate(c3.CO): print(k,len(e3.carousel(c3.C[k],f"/home/claude/p3/out/{k}",i*3+1)))
    for i,k in enumerate(c3.S): e3.single(c3.S[k],f"/home/claude/p3/out/{k}.jpg",i*2+2)

"""Story reels (11 Dec 2026): 20-24 s, six scenes with a plot: setup, entry price, growth chart, payoff, twist, CTA.
Footage cut per scene, segmented progress bar, text built line by line."""
import sys, os, subprocess, random, json
sys.path.insert(0,'/home/claude/r10')
from fg import font
from PIL import Image, ImageDraw
W,H,FPS=1080,1920,30
NAVY=(27,47,74); MID=(14,24,38); SAND=(201,178,138); WHITE=(255,255,255); BRICK=(190,84,66); DIM=(205,211,220)
CL="/home/claude/s8/clips"; MUSIC="/home/claude/osnova-finance-data/assets/music"
def ease(x): x=max(0.0,min(1.0,x)); return 1-(1-x)**3
def A(c,a): return c+(int(255*max(0,min(1,a))),)
def wrap(d,s,f,mw):
    out=[];cur=""
    for w in s.split():
        t=(cur+" "+w).strip()
        if d.textlength(t,font=f)<=mw: cur=t
        else: out.append(cur); cur=w
    if cur: out.append(cur)
    return out
def fitwrap(d,s,wt,size,mw,maxlines,mn=44):
    while size>mn:
        f=font(wt,size); L=wrap(d,s,f,mw)
        if len(L)<=maxlines and all(d.textlength(l,font=f)<=mw for l in L): return f,L
        size-=4
    f=font(wt,mn); return f,wrap(d,s,f,mw)
def K(v): return f"{v/1e6:.2f}M" if v>=1e6 else f"{v/1e3:,.0f}K"

class Story:
    def __init__(s,c):
        s.c=c; s.sc=c["scenes"]; s.t0=[]; t=0
        for x in s.sc: s.t0.append(t); t+=x["dur"]
        s.dur=t; s.N=int(round(t*FPS))
    def scene_at(s,t):
        for i in range(len(s.sc)-1,-1,-1):
            if t>=s.t0[i]: return i,t-s.t0[i]
        return 0,t
    def frame(s,fi):
        t=fi/FPS; i,lt=s.scene_at(t); x=s.sc[i]; c=s.c
        im=Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(im)
        # readability gradients: top band, lower half
        for y in range(0,420): d.line([(0,y),(W,y)],fill=A(MID,0.78*(1-y/420)**1.2))
        g0=760
        for y in range(g0,H): d.line([(0,y),(W,y)],fill=A(MID,min(0.86,0.86*((y-g0)/420))))
        # progress segments
        n=len(s.sc); gap=10; x0=70; x1=W-70; sw=(x1-x0-gap*(n-1))/n
        for j in range(n):
            a=x0+j*(sw+gap); d.rectangle([a,150,a+sw,156],fill=A(WHITE,0.28))
            p=1 if j<i else (lt/x["dur"] if j==i else 0)
            if p>0: d.rectangle([a,150,a+sw*p,156],fill=A(SAND,1))
        d.ellipse([70,196,100,226],outline=A(SAND,1),width=6); d.text((114,211),"osnova.property",font=font(500,30),fill=A(SAND,1),anchor="lm")
        if x.get("tag"): d.text((W-70,211),x["tag"],font=font(500,24),fill=A(DIM,1),anchor="rm")
        fin=ease(lt/0.35); up=lambda k:(1-ease((lt-0.12*k)/0.4))*40; al=lambda k:ease((lt-0.12*k)/0.4)
        getattr(s,"sc_"+x["type"])(d,x,lt,up,al)
        src=c["src"]+" · Statistics only, not advice"; fz=24
        while d.textlength(src,font=font(400,fz))>W-140 and fz>16: fz-=1
        d.text((W/2,1650),src,font=font(400,fz),fill=A(DIM,0.9),anchor="mm")
        return im
    def sc_text(s,d,x,lt,up,al):
        y=1010
        if x.get("kick"):
            d.text((80,y+up(0)),x["kick"],font=font(500,40),fill=A(DIM,al(0)),anchor="ls"); y+=30
        col={"sand":SAND,"white":WHITE,"red":BRICK}[x.get("color","white")]
        big=x["big"]
        if x.get("count") is not None:
            p=ease((lt-0.25)/1.5); big=x["fmt"](x["count"][0]+(x["count"][1]-x["count"][0])*p)
        f,L=fitwrap(d,big,700 if x.get("heavy") else 600,x.get("size",118),W-160,x.get("lines",3))
        for k,l in enumerate(L):
            y+=f.size*1.12; d.text((80,y+up(1+k)),l,font=f,fill=A(col,al(1+k)),anchor="ls")
        if x.get("small"):
            f2,L2=fitwrap(d,x["small"],500,44,W-160,3,mn=34); y+=26
            for k,l in enumerate(L2):
                y+=f2.size*1.3; d.text((80,y+up(3+k)),l,font=f2,fill=A(WHITE,al(3+k)),anchor="ls")
    def sc_chart(s,d,x,lt,up,al):
        ys=x["years"]; vs=x["vals"]; n=len(ys); sq=1000
        px0,py0,px1,py1=60,760,W-60,1590
        d.rectangle([px0,py0,px1,py1],fill=A(MID,0.90*al(0)))
        d.text((px0+40,py0+62),x["label"],font=font(500,34),fill=A(SAND,al(0)),anchor="ls")
        p=ease((lt-0.5)/(x["dur"]-1.6)); pos=p*(n-1); i=min(int(pos),n-1); fr=pos-i
        cur=vs[i]+((vs[i+1]-vs[i])*fr if i<n-1 else 0)
        cx0,cx1=px0+70,px1-70; cy0=py1-340; cy1=py0+190
        vmax=max(vs)*1.08; vmin=0
        Y=lambda v:cy0-(cy0-cy1)*(v-vmin)/(vmax-vmin); X=lambda j:cx0+(cx1-cx0)*j/(n-1)
        d.line([cx0,cy0,cx1,cy0],fill=A(WHITE,0.25),width=2)
        for j,yr in enumerate(ys):
            on=j<=i; d.text((X(j),cy0+36),str(yr) if n<=7 else str(yr)[2:],font=font(500 if on else 400,28),fill=A(WHITE if on else DIM,0.95 if on else 0.5),anchor="mm")
        pts=[(X(j),Y(vs[j])) for j in range(i+1)]
        if i<n-1: pts.append((X(i+fr),Y(cur)))
        poly=[(pts[0][0],cy0)]+pts+[(pts[-1][0],cy0)]
        if len(pts)>1: d.polygon(poly,fill=A(SAND,0.16)); d.line(pts,fill=A(SAND,1),width=9,joint="curve")
        for j in range(i+1):
            d.ellipse([X(j)-9,Y(vs[j])-9,X(j)+9,Y(vs[j])+9],fill=A(SAND,1))
            if j in (0,) or (j==n-1 and p>=0.999): pass
        tx,ty=pts[-1]; d.ellipse([tx-24,ty-24,tx+24,ty+24],fill=A(MID,1),outline=A(SAND,1),width=6)
        d.text((tx,ty-44),f"{cur:,.0f}",font=font(600,36),fill=A(WHITE,1),anchor="mb")
        d.text((px0+40,py1-165),f"{ys[i]}",font=font(600,60),fill=A(SAND,1),anchor="ls")
        d.text((px0+40,py1-50),f"AED {cur*sq:,.0f}",font=font(700,96),fill=A(WHITE,1),anchor="ls")
        g=(cur/vs[0]-1)*100; d.text((px1-40,py1-165),f"{g:+.0f}%",font=font(600,60),fill=A(SAND,1),anchor="rs")
        d.text((px1-40,py0+62),"AED per sq ft",font=font(400,26),fill=A(DIM,al(0)),anchor="rs")
    def sc_cta(s,d,x,lt,up,al):
        f,L=fitwrap(d,x["big"],600,92,W-160,4); y=960
        for k,l in enumerate(L):
            y+=f.size*1.14; d.text((80,y+up(k)),l,font=f,fill=A(WHITE,al(k)),anchor="ls")
        y+=70; a=al(3)
        d.rectangle([80,y,W-80,y+110],fill=A(SAND,a)); d.text((W/2,y+55),x["btn"],font=font(600,44),fill=A(MID,a),anchor="mm")
        d.text((W/2,y+170),x["alt"],font=font(500,36),fill=A(WHITE,al(5)),anchor="mm")

def clipdur(k): return float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f"{CL}/{k}.mp4"]))
def build_bg(st,out,seed,pool):
    rnd=random.Random(seed); ks=pool[:]; rnd.shuffle(ks); parts=[]; ins=[]; fl=[]
    for j,x in enumerate(st.sc):
        k=x.get("clip") or ks[j%len(ks)]; L=clipdur(k); du=x["dur"]; ss=rnd.uniform(0,max(0,L-du-0.3))
        ins+=["-ss",f"{ss:.2f}","-t",f"{du:.3f}","-i",f"{CL}/{k}.mp4"]
        z="1+0.0006*on" if j%2==0 else "1.06-0.0006*on"
        fl.append(f"[{j}:v]fps=30,zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=30,trim=duration={du:.3f},setpts=PTS-STARTPTS,eq=saturation=1.08:contrast=1.04[v{j}]")
    fl.append("".join(f"[v{j}]" for j in range(len(st.sc)))+f"concat=n={len(st.sc)}:v=1:a=0[v]")
    subprocess.run(["ffmpeg","-y","-loglevel","error",*ins,"-filter_complex",";".join(fl),"-map","[v]","-c:v","libx264","-preset","veryfast","-crf","18","-pix_fmt","yuv420p",out],check=True)
def render(c,out,music,seed=1,pool=None):
    st=Story(c); pool=pool or sorted(f[:-4] for f in os.listdir(CL) if f.endswith(".mp4"))
    bg=out+".bg.mp4"; build_bg(st,bg,seed,pool); du=st.N/FPS
    p=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-i",bg,"-f","rawvideo","-pix_fmt","rgba","-s",f"{W}x{H}","-r",str(FPS),"-i","-","-ss","4","-i",music,
        "-filter_complex",f"[0:v][1:v]overlay=0:0:format=auto,format=yuv420p[v];[2:a]atrim=0:{du},asetpts=PTS-STARTPTS,afade=t=in:d=0.3,afade=t=out:st={du-0.8}:d=0.8,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]",
        "-map","[v]","-map","[a]","-frames:v",str(st.N),"-c:v","libx264","-preset","medium","-crf","20","-pix_fmt","yuv420p","-profile:v","high","-c:a","aac","-b:a","128k","-movflags","+faststart",out],stdin=subprocess.PIPE)
    for fi in range(st.N): p.stdin.write(st.frame(fi).tobytes())
    p.stdin.close(); assert p.wait()==0; os.remove(bg)

def tower_story(v,nm,ar,worst,deals20,deals26):
    a,b=v["vs"][0],v["vs"][-1]; g=(b/a-1)*100; wn,wg=worst
    src="DLD ready office sales, median AED per sq ft, 2026 to 4 Dec"
    return dict(src=src,scenes=[
        dict(type="text",dur=3.4,tag="DUBAI · 2020",clip="k15",kick="Dubai, 2020",big="Nobody wanted offices.",small=f"{deals20:,} office deals in the whole city that year.",size=112),
        dict(type="text",dur=3.4,tag=ar.upper(),clip="k11",kick=f"1,000 sq ft in {nm}, {ar}",big=f"AED {K(a*1000)}",small=f"That was the median price paid in 2020: AED {a:,} per sq ft.",color="sand",heavy=True,size=170,lines=1),
        dict(type="chart",dur=6.4,tag="YEAR BY YEAR",clip="k4",years=v["ys"],vals=v["vs"],label=nm.upper()),
        dict(type="text",dur=3.6,tag="TODAY",clip="k13",kick="The same office today",big=f"AED {K(b*1000)}",count=(a*1000,b*1000),fmt=lambda x:f"AED {K(x)}",small=f"{g:+.0f}% in six years. Before rent.",color="sand",heavy=True,size=170,lines=1),
        dict(type="text",dur=3.4,tag="THE CATCH",clip="k20",kick=f"Same years, {wn}",big=f"only {wg:+.0f}%",small="The building decides. Not the city.",color="white",size=150,lines=1),
        dict(type="cta",dur=3.4,tag="YOUR BUILDING",clip="k18",big="What did offices in your building really sell for?",btn="osnova.property · link in bio",alt="or comment PRICE + building name"),
    ])
if __name__=="__main__":
    D=json.load(open('/home/claude/s8/d8.json')); L=D["lines"]; v=L["THEBINARYBYOMNIYAT"]
    c=tower_story(v,"The Binary","Business Bay",("Business Tower, Business Bay",78),D["deals"]["2020"],D["deals2026"])
    if sys.argv[1]=="stills":
        st=Story(c); ims=[]
        for t in (2.6,6.0,9.5,13.0,16.0,19.5,22.8):
            bgc=Image.new("RGBA",(W,H),(95,120,140,255)); bgc.alpha_composite(st.frame(int(t*FPS))); ims.append(bgc.convert("RGB").resize((270,480)))
        s=Image.new("RGB",(278*len(ims),480),"black")
        for i,im in enumerate(ims): s.paste(im,(i*278,0))
        s.save("/home/claude/s8/st.jpg",quality=88); print(st.dur)
    else:
        render(c,"/home/claude/s8/story_binary.mp4",os.path.join(MUSIC,"nastelbom-cinematic-cinematic-music-623748.mp3"),seed=3)

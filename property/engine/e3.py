"""Iteration 1 (1 Dec 2026): footage-first fact reels (8 s, loopable, no end card) + 1080x1350 carousels."""
import sys, os, subprocess, random, glob
sys.path.insert(0,'/home/claude/r10')
from fg import font, ease, tw
from PIL import Image, ImageDraw, ImageFilter
W,H,FPS=1080,1920,30
NAVY=(27,47,74); MID=(14,24,38); PAPER=(241,236,227); SAND=(201,178,138); STONE=(156,138,106); SLATE=(91,104,120); WHITE=(255,255,255); INK=(22,38,61); BRICK=(154,63,48); RED=(226,120,100)
CL={os.path.basename(f)[:-4]:float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f])) for f in sorted(glob.glob('/home/claude/p3/clips/*.mp4'))}
MUSIC="/home/claude/osnova-finance-data/assets/music"
def fit(d,s,w,size,mn=40,wt=600):
    while size>mn and tw(d,s,font(wt,size))>w: size-=4
    return font(wt,size)
def wrapfit(d,s,w,size,maxlines=3,mn=60,wt=600):
    """largest size at which text wraps into <= maxlines"""
    while True:
        f=font(wt,size); lines=[]; cur=""
        for word in s.split():
            t=(cur+" "+word).strip()
            if tw(d,t,f)<=w: cur=t
            else:
                if cur: lines.append(cur)
                cur=word
        lines.append(cur)
        if (len(lines)<=maxlines and all(tw(d,l,f)<=w for l in lines)) or size<=mn: return f,lines
        size-=4
def TX(d,xy,s,f,col,a=1.0,anchor="mm",stroke=0):
    if a<=0: return
    d.text(xy,s,font=f,fill=col+(int(255*min(1,a)),),anchor=anchor,stroke_width=stroke,stroke_fill=(8,14,24,int(200*min(1,a))))
# gradient overlay (static): dark band in the middle + bottom
_G=Image.new("RGBA",(W,H),(0,0,0,0)); _gd=ImageDraw.Draw(_G)
for y in range(H):
    m=max(0,1-abs(y-900)/520); b=max(0,(y-1500)/420); t=max(0,(260-y)/260)
    a=int(255*min(0.62,0.50*m**1.3+0.55*b+0.35*t)); _gd.line([(0,y),(W,y)],fill=MID+(a,))

class FactReel:
    """beats: [dict(kick, big, small, color)], each ~80 frames. tag: persistent top chip."""
    def __init__(self,c):
        self.c=c; self.B=c["beats"]; self.L=c.get("beat_frames",[78]*len(self.B)); self.TOTAL=sum(self.L)
    def render(self,fi):
        img=_G.copy(); d=ImageDraw.Draw(img); acc=0
        for k,(b,n) in enumerate(zip(self.B,self.L)):
            if fi<acc+n: t=(fi-acc)/FPS; break
            acc+=n
        # top chip + ring
        chip=self.c["tag"]; f=font(600,30); w_=tw(d,chip,f)+44
        d.rectangle([60,250,60+w_,306],fill=SAND+(255,)); TX(d,(60+w_/2,278),chip,f,MID)
        d.ellipse([W-60-56,250,W-60,306],outline=WHITE+(255,),width=11)
        # progress dots
        for j in range(len(self.B)):
            x=W/2+(j-(len(self.B)-1)/2)*34; d.ellipse([x-7,1512,x+7,1526],fill=(SAND if j==k else WHITE)+(255 if j==k else 110,))
        a=ease(t/0.22); pop=0.88+0.12*a
        col={"sand":SAND,"white":WHITE,"red":RED}[b.get("color","white")]
        y=900
        if b.get("kick"): TX(d,(W/2,y-300),b["kick"],fit(d,b["kick"],W-160,54,34,500),SAND,a,stroke=2)
        if b.get("list"):
            L_=b["list"]; TX(d,(W/2,560),b["title"],fit(d,b["title"],W-160,64,40),SAND,1,stroke=3)
            for j,(lab,val) in enumerate(L_):
                e=ease((t-0.15-j*b.get("step",0.55))/0.25); yy=690+j*118
                if e<=0: continue
                top=j==len(L_)-1
                TX(d,(90,yy),lab,fit(d,lab,W-180-tw(d,val,font(600,66))-30,60,36,600),SAND if top else WHITE,e,"lm",3)
                TX(d,(W-90,yy),val,font(600,66),SAND if top else WHITE,e,"rm",3)
            ct=self.c.get("cta","osnova.property · link in bio"); TX(d,(W/2,1580),ct,fit(d,ct,W-160,46,30),SAND,1,stroke=2)
            TX(d,(W/2,1638),self.c["src"],fit(d,self.c["src"],W-160,26,18,400),WHITE,0.85); TX(d,(W/2,1674),"Statistics only · Not an offer or advice",font(400,24),WHITE,0.7)
            return img
        if b.get("opts"):
            fq,ql=wrapfit(d,b["q"],W-160,84,3,50)
            for j,ln in enumerate(ql): TX(d,(W/2,560+j*fq.size*1.1),ln,fq,WHITE,a,stroke=3)
            rev=t>=b.get("reveal",3.0)
            for j,op in enumerate(b["opts"]):
                e=ease((t-0.3-j*0.15)/0.25); yy=900+j*150; ok=j==b["ans"]
                fill=(SAND if ok else (60,70,86)) if rev else (27,47,74)
                d.rectangle([110,yy-58,W-110,yy+58],fill=fill+(int((255 if (not rev or ok) else 130)*e),))
                TX(d,(160,yy),"ABC"[j],font(600,54),MID if (rev and ok) else SAND,e,"lm"); TX(d,(250,yy),op,fit(d,op,W-110-250-30,56,34),MID if (rev and ok) else WHITE,e,"lm")
            if not rev and t>0.9:
                n=3-int((t-0.9)/((b.get("reveal",3.0)-0.9)/3)); TX(d,(W/2,1400),str(max(1,n)),font(600,110),SAND,1,stroke=3)
            if rev: TX(d,(W/2,1400),b["why"],fit(d,b["why"],W-160,50,30,500),WHITE,ease((t-b.get("reveal",3.0))/0.25),stroke=3)
            ct=self.c.get("cta","osnova.property · link in bio"); TX(d,(W/2,1580),ct,fit(d,ct,W-160,46,30),SAND,1,stroke=2)
            TX(d,(W/2,1638),self.c["src"],fit(d,self.c["src"],W-160,26,18,400),WHITE,0.85); TX(d,(W/2,1674),"Statistics only · Not an offer or advice",font(400,24),WHITE,0.7)
            return img
        big=b["big"]
        if b.get("count") is not None and t<0.9:
            v=b["count"]*ease(t/0.85); big=b["fmt"](v)
        f,lines=wrapfit(d,big,W-140,int(b.get("size",190)*pop),b.get("lines",2))
        lh=f.size*1.06; y0=y-lh*(len(lines)-1)/2-(40 if b.get("small") else 0)
        for j,ln in enumerate(lines): TX(d,(W/2,y0+j*lh),ln,f,col,a,stroke=4)
        if b.get("small"):
            e=ease((t-0.25)/0.3); fs,sl=wrapfit(d,b["small"],W-180,60,3,40,500); ys=y0+lh*(len(lines)-1)+f.size*0.62+50
            for j,ln in enumerate(sl): TX(d,(W/2,ys+j*fs.size*1.2),ln,fs,WHITE,e,stroke=3)
        # persistent footer
        ct=self.c.get("cta","osnova.property · link in bio"); TX(d,(W/2,1580),ct,fit(d,ct,W-160,46,30),SAND,1,stroke=2)
        TX(d,(W/2,1638),self.c["src"],fit(d,self.c["src"],W-160,26,18,400),WHITE,0.85)
        TX(d,(W/2,1674),"Statistics only · Not an offer or advice",font(400,24),WHITE,0.7)
        return img

def build_bg(name,frames_list,seed,dark=0.22):
    rnd=random.Random(seed); keys=list(CL); rnd.shuffle(keys); dd=f"/home/claude/p3/bg/{name}"; os.makedirs(dd,exist_ok=True); fs=[]
    for i,n in enumerate(frames_list):
        k=keys[i%len(keys)]; dur=n/FPS; st=rnd.uniform(0,max(0,CL[k]-dur-0.2)); fn=f"{dd}/{i}.mp4"
        subprocess.run(["ffmpeg","-y","-loglevel","error","-ss",f"{st:.2f}","-i",f"/home/claude/p3/clips/{k}.mp4","-frames:v",str(n),"-vf",f"zoompan=z='1+0.0006*on':d=1:s=1080x1920:fps=30,eq=saturation=1.15:contrast=1.05,drawbox=c=0x0E1826@{dark}:t=fill","-an","-c:v","libx264","-preset","veryfast","-crf","18","-pix_fmt","yuv420p",fn],check=True); fs.append(fn)
    open(f"{dd}/l.txt","w").write("".join(f"file '{f}'\n" for f in fs)); out=f"{dd}/bg.mp4"
    subprocess.run(["ffmpeg","-y","-loglevel","error","-f","concat","-safe","0","-i",f"{dd}/l.txt","-c","copy",out],check=True); return out
def render(reel,bg,music,out,mstart=8.0):
    dur=reel.TOTAL/FPS
    p=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-i",bg,"-f","rawvideo","-pix_fmt","rgba","-s",f"{W}x{H}","-r",str(FPS),"-i","-","-ss",str(mstart),"-i",music,
        "-filter_complex",f"[0:v][1:v]overlay=0:0:format=auto,format=yuv420p[v];[2:a]atrim=0:{dur:.2f},asetpts=PTS-STARTPTS,afade=t=in:d=0.2,afade=t=out:st={dur-0.5:.2f}:d=0.5,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]",
        "-map","[v]","-map","[a]","-frames:v",str(reel.TOTAL),"-t",f"{dur:.2f}","-c:v","libx264","-preset","medium","-crf","20","-maxrate","8M","-bufsize","16M","-pix_fmt","yuv420p","-profile:v","high","-c:a","aac","-b:a","128k","-ar","48000","-movflags","+faststart",out],stdin=subprocess.PIPE)
    for fi in range(reel.TOTAL): p.stdin.write(reel.render(fi).tobytes())
    p.stdin.close(); assert p.wait()==0
def stills(reel,bg,frames,out):
    ims=[]
    for f in frames:
        subprocess.run(["ffmpeg","-y","-loglevel","error","-i",bg,"-vf",f"select=eq(n\\,{f})","-frames:v","1","/home/claude/p3/bgf.png"])
        b=Image.open("/home/claude/p3/bgf.png").convert("RGBA"); b.alpha_composite(reel.render(f)); ims.append(b.convert("RGB").resize((360,640)))
    s=Image.new("RGB",(370*len(ims),640),"white")
    for i,im in enumerate(ims): s.paste(im,(i*370,0))
    s.save(out)

# ---------------- carousels 1080x1350 ----------------
PW,PH=1080,1350
def _ring(d,x,y,r,col,w=9): d.ellipse([x-r,y-r,x+r,y+r],outline=col,width=w)
def _foot(d,src,n,N,dark=False):
    c=(200,205,212) if dark else SLATE
    d.text((80,PH-70),src,font=fit(d,src,PW-330,22,16,400),fill=c,anchor="lm")
    d.text((PW-80,PH-70),f"{n}/{N}",font=font(500,24),fill=c,anchor="rm")
def cover(c,N,frame_clip,seed):
    BR=['c5','c6','c8','c9','c1','c3','c10']; k=BR[seed%len(BR)]
    subprocess.run(["ffmpeg","-y","-loglevel","error","-ss",str(CL[k]*0.4),"-i",f"/home/claude/p3/clips/{k}.mp4","-frames:v","1","/home/claude/p3/cv.png"],check=True)
    im=Image.open("/home/claude/p3/cv.png").convert("RGB"); im=im.resize((PW,1920)).crop((0,200,PW,200+PH)).convert("RGBA")
    g=Image.new("RGBA",(PW,PH),(0,0,0,0)); gd=ImageDraw.Draw(g)
    for y in range(PH): gd.line([(0,y),(PW,y)],fill=MID+(int(255*min(0.88,0.30+0.62*max(0,(y-330)/700))),))
    im.alpha_composite(g); d=ImageDraw.Draw(im)
    f=font(600,28); w_=tw(d,c["tag"],f)+40; d.rectangle([80,80,80+w_,134],fill=SAND); d.text((80+w_/2,107),c["tag"],font=f,fill=MID,anchor="mm"); _ring(d,PW-108,107,26,WHITE)
    ft,lines=wrapfit(d,c["title"],PW-160,112,4,60); y=PH-250-len(lines)*ft.size*1.08
    for j,ln in enumerate(lines): d.text((80,y+j*ft.size*1.08),ln,font=ft,fill=WHITE)
    d.text((80,PH-205),c["sub"],font=fit(d,c["sub"],PW-160,40,26,500),fill=SAND)
    d.rectangle([80,PH-140,80+250,PH-84],fill=SAND); d.text((205,PH-112),"Swipe  >>",font=font(600,30),fill=MID,anchor="mm")
    d.text((PW-80,PH-112),"osnova.property",font=font(600,30),fill=WHITE,anchor="rm")
    return im.convert("RGB")
def stat_slide(s,c,n,N):
    im=Image.new("RGB",(PW,PH),PAPER); d=ImageDraw.Draw(im)
    d.text((80,96),c["tag"],font=font(500,26),fill=SLATE,anchor="lm"); _ring(d,PW-108,96,24,NAVY)
    fh,hl=wrapfit(d,s["head"],PW-160,60,3,40); y=190
    for ln in hl: d.text((80,y),ln,font=fh,fill=MID); y+=fh.size*1.15
    nh=0
    if s.get("note"):
        fn,nl=wrapfit(d,s["note"],PW-160,34,3,24,400); nh=len(nl)*fn.size*1.3+40
    if s.get("rows"):
        R=s["rows"]; y+=50; vmax=max(abs(r[1]) for r in R); rh=min(170,(PH-150-nh-y)/len(R)); bh=rh*0.52; lw=min(470,max(240,max(tw(d,r_[0],font(500,32)) for r_ in R))); x0=80+lw+24; xm=PW-80-200
        fz=int(min(46,max(30,rh*0.36)))
        for lab,v,txt,hl_ in R:
            d.text((80,y+bh/2),lab,font=fit(d,lab,lw,min(fz,40),22,500),fill=INK,anchor="lm")
            bw=max(6,(xm-x0)*abs(v)/vmax); col=BRICK if v<0 else (NAVY if hl_ else SAND)
            d.rectangle([x0,y,x0+bw,y+bh],fill=col); d.text((x0+bw+16,y+bh/2),txt,font=fit(d,txt,PW-80-(x0+bw+16),fz+4,24),fill=BRICK if v<0 else (NAVY if hl_ else INK),anchor="lm"); y+=rh
    else:
        fb=fit(d,s["big"],PW-160,300,120); d.text((80,640),s["big"],font=fb,fill=BRICK if s.get("neg") else NAVY,anchor="lm")
        fs_,sl=wrapfit(d,s["line"],PW-160,58,4,36,500); yy=640+fb.size*0.62+30
        for ln in sl: d.text((80,yy),ln,font=fs_,fill=INK); yy+=fs_.size*1.25
    if s.get("note"):
        fn,nl=wrapfit(d,s["note"],PW-160,34,3,24,400); yy=PH-150-len(nl)*fn.size*1.3
        for ln in nl: d.text((80,yy),ln,font=fn,fill=SLATE); yy+=fn.size*1.3
    _foot(d,c["src"],n,N); return im
def cta_slide(c,n,N):
    im=Image.new("RGB",(PW,PH),NAVY); d=ImageDraw.Draw(im); _ring(d,PW/2,330,70,SAND,24)
    d.text((PW/2,560),"Every district.",font=font(600,84),fill=WHITE,anchor="mm"); d.text((PW/2,660),"Every deal.",font=font(600,84),fill=WHITE,anchor="mm")
    d.text((PW/2,830),"osnova.property",font=font(600,100),fill=SAND,anchor="mm"); d.text((PW/2,940),"link in bio",font=font(500,48),fill=WHITE,anchor="mm")
    fs_,sl=wrapfit(d,c.get("cta2",f"Comment {c['word']} and we will send you the table"),PW-200,40,2,28,500)
    for j,ln in enumerate(sl): d.text((PW/2,1060+j*52),ln,font=fs_,fill=SAND,anchor="mm")
    d.text((PW/2,PH-120),"Statistics only · Not an offer or advice",font=font(400,26),fill=(200,205,212),anchor="mm"); _foot(d,c["src"],n,N,True); return im
def carousel(c,outdir,seed):
    os.makedirs(outdir,exist_ok=True); N=len(c["slides"])+2; ims=[cover(c,N,None,seed)]+[stat_slide(s,c,i+2,N) for i,s in enumerate(c["slides"])]+[cta_slide(c,N,N)]
    fs=[]
    for i,im in enumerate(ims): fn=f"{outdir}/{i+1}.jpg"; im.save(fn,quality=92); fs.append(fn)
    return fs

def single(c,out,seed):
    """one-number post on a photo: tag, giant number, one line, CTA strip"""
    im=cover(dict(tag=c["tag"],title=c["line"],sub=c["sub"]),1,None,seed).convert("RGBA"); d=ImageDraw.Draw(im)
    fb=fit(d,c["big"],PW-160,260,110); d.text((80,330),c["big"],font=fb,fill=SAND,anchor="lm",stroke_width=3,stroke_fill=(8,14,24))
    d.rectangle([80,PH-140,80+250,PH-84],fill=MID); d.rectangle([60,PH-150,PW-60,PH-70],fill=MID)
    ct=c.get("cta","Full data: osnova.property · link in bio"); d.text((PW/2,PH-110),ct,font=fit(d,ct,PW-180,34,24),fill=SAND,anchor="mm")
    d.text((PW/2,PH-40),c["src"]+" · Statistics only, not an offer or advice",font=fit(d,c["src"]+" · Statistics only, not an offer or advice",PW-120,20,14,400),fill=(210,214,220),anchor="mm")
    im.convert("RGB").save(out,quality=92); return out

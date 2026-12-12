"""OSNOVA Property: Dubai stock footage from Pixabay for voiced reels (free Pixabay licence).
Runs in GitHub Actions (secret PIXABAY_KEY). 4 clips per topic, cut to 1080x1920, 12 s, no audio -> <out>/<topic>_<n>.mp4 + credits.json"""
import json, os, sys, time, subprocess, requests
TOPICS = {
 "hills":"dubai hills aerial","marina":"dubai marina aerial","palm":"palm jumeirah","downtown":"burj khalifa downtown dubai",
 "bbay":"business bay dubai","szr":"sheikh zayed road","night":"dubai skyline night","cranes":"dubai construction crane",
 "build":"skyscraper construction timelapse","glass":"office building glass facade","officein":"modern office interior",
 "meeting":"business meeting office","workers":"office workers computers","cowork":"coworking space","airport":"dubai airport",
 "metro":"dubai metro","handshake":"business handshake","sign":"signing contract","keys":"house keys","shop":"shop storefront",
 "cafe":"coffee shop interior","emptyoff":"empty office space","creek":"dubai creek","desert":"dubai desert road",
 "port":"container port","plane":"airplane takeoff","money":"money counting","villa":"luxury villa pool","apart":"apartment building",
 "timelapse":"dubai timelapse","walk":"businessman walking city","laptop":"stock chart laptop","jlt":"dubai lakes towers",
 "frame":"dubai frame","museum":"museum of the future dubai","traffic":"city traffic night","window":"businessman office window",
}
def main(out):
    key=os.environ["PIXABAY_KEY"]; os.makedirs(out,exist_ok=True); cred={}
    for name,q in TOPICS.items():
        try:
            r=requests.get("https://pixabay.com/api/videos/",params={"key":key,"q":q,"per_page":20,"safesearch":"true"},timeout=60); r.raise_for_status()
        except Exception as e: print(name,"err",e); continue
        hits=sorted(r.json().get("hits",[]),key=lambda h:-(h["videos"].get("large",{}).get("height",0)>h["videos"].get("large",{}).get("width",1)))
        n=0
        for h in hits:
            v=h["videos"].get("large") or h["videos"].get("medium")
            if not v or not v.get("url") or h.get("duration",0)<6: continue
            raw=os.path.join(out,"_raw.mp4"); dst=os.path.join(out,f"{name}_{n}.mp4")
            try:
                with requests.get(v["url"],stream=True,timeout=180) as d:
                    d.raise_for_status()
                    with open(raw,"wb") as f:
                        for ch in d.iter_content(1<<20): f.write(ch)
                ss=max(0,min(2,h["duration"]-12))
                subprocess.run(["ffmpeg","-y","-loglevel","error","-ss",str(ss),"-t","12","-i",raw,"-an","-vf","scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30","-c:v","libx264","-preset","veryfast","-crf","25","-pix_fmt","yuv420p",dst],check=True)
            except Exception as e: print(name,"skip",e); continue
            finally:
                if os.path.exists(raw): os.remove(raw)
            cred[f"{name}_{n}"]={"source":"Pixabay","id":h["id"],"user":h.get("user"),"page":h.get("pageURL"),"query":q,"vertical":v.get("height",0)>v.get("width",1)}
            n+=1
            if n==4: break
        print(name,n,flush=True); time.sleep(1)
    json.dump(cred,open(os.path.join(out,"credits.json"),"w"),ensure_ascii=False,indent=1)
if __name__=="__main__": main(sys.argv[1])

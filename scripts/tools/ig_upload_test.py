"""06.12: проверка, почему Instagram не принимает минутный ролик (ProcessingFailedError на загрузке).
Создаёт контейнеры Reels и грузит варианты файла, НЕ публикует. Неопубликованные контейнеры Instagram удаляет сам через 24 часа."""
import os
import subprocess
import sys
import time

import requests

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import reel  # noqa: E402

T = os.environ["IG_TOKEN"]
uid = reel.ig_user_id(T)
src = "/tmp/cty.mp4"
r = dict(next(x for x in reel.load_country() if x["id"] == "cty_kz"), fmt="country")
reel.render(r, src, 0)


def ff(out, *a):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, *a, out], check=True)
    return out


variants = {
    "A_original": src,
    "B_first45s": ff("/tmp/b.mp4", "-t", "45", "-c", "copy"),
    "C_bitrate4M": ff("/tmp/c.mp4", "-c:v", "libx264", "-b:v", "4M", "-minrate", "3M", "-maxrate", "6M", "-bufsize", "8M",
                      "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart"),
    "D_no_intro": ff("/tmp/d.mp4", "-ss", "4", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart"),
    "E_30fps_cfr_reencode": ff("/tmp/e.mp4", "-c:v", "libx264", "-crf", "18", "-r", "30", "-g", "60", "-pix_fmt", "yuv420p",
                               "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart"),
}
for name, path in variants.items():
    pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,bit_rate", "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip()
    c = requests.post(f"{reel.IG}/{uid}/media", data={"media_type": "REELS", "upload_type": "resumable", "caption": "test",
                                                     "share_to_feed": "false", "access_token": T}, timeout=60).json()
    cid = c.get("id")
    size = os.path.getsize(path)
    up = requests.post(f"https://rupload.facebook.com/ig-api-upload/{reel.IG.rsplit('/', 1)[1]}/{cid}", data=open(path, "rb"),
                       headers={"Authorization": f"OAuth {T}", "offset": "0", "file_size": str(size), "Content-Type": "application/octet-stream"}, timeout=600)
    st = ""
    if up.status_code == 200:
        for _ in range(30):
            time.sleep(10)
            st = requests.get(f"{reel.IG}/{cid}", params={"fields": "status_code,status", "access_token": T}, timeout=30).json()
            if st.get("status_code") in ("FINISHED", "ERROR", "EXPIRED"):
                break
    print(f"{name}: {pr} upload {up.status_code} {up.text[:160]} status {st}", flush=True)

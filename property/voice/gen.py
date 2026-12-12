"""ElevenLabs TTS for story reels: every property/voice/<id>.txt without <id>.mp3 gets one. Errors go to property/voice/log.txt."""
import os, glob, json, urllib.request, urllib.error
D = os.path.dirname(os.path.abspath(__file__))
key = os.environ.get("ELEVENLABS_API_KEY", "")
vid = open(os.path.join(D, "voice_id.txt")).read().strip()
log = []
if not key:
    log.append("Нет секрета ELEVENLABS_API_KEY")
else:
    only = os.path.join(D, "only.txt")
    pick = [l.strip() for l in open(only)] if os.path.exists(only) else None
    for t in sorted(glob.glob(os.path.join(D, "st_*.txt"))):
        if pick and os.path.basename(t)[:-4] not in pick:
            continue
        out = t[:-4] + ".mp3"
        if os.path.exists(out):
            continue
        body = json.dumps({"text": open(t, encoding="utf-8").read().strip(), "model_id": "eleven_multilingual_v2",
                           "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}}).encode()
        req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}?output_format=mp3_44100_128", data=body,
                                     headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                open(out, "wb").write(r.read())
            log.append(f"ok {os.path.basename(out)}")
        except urllib.error.HTTPError as e:
            log.append(f"ошибка {os.path.basename(t)}: {e.code} {e.read()[:300].decode('utf-8', 'replace')}")
            break
        except Exception as e:
            log.append(f"ошибка {os.path.basename(t)}: {e}")
            break
open(os.path.join(D, "log.txt"), "w", encoding="utf-8").write("\n".join(log) + "\n")
print("\n".join(log))

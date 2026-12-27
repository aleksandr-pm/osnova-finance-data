"""ElevenLabs TTS for story reels. property/voice/<id>.json = {"voice": id, "speed": 0.9, "parts": [text, ...]}
-> <id>_<n>.mp3 for each part not yet generated. Errors go to log.txt."""
import os, glob, json, urllib.request, urllib.error
D = os.path.dirname(os.path.abspath(__file__))
key = os.environ.get("ELEVENLABS_API_KEY", "")
log = []
def tts(text, vid, speed, out):
    body = json.dumps({"text": text, "model_id": "eleven_multilingual_v2",
                       "voice_settings": {"stability": 0.55, "similarity_boost": 0.75, "style": 0.15, "speed": speed}}).encode()
    req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}?output_format=mp3_44100_128", data=body,
                                 headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    with urllib.request.urlopen(req, timeout=120) as r:
        open(out, "wb").write(r.read())
if not key:
    log.append("Нет секрета ELEVENLABS_API_KEY")
else:
    try:
        for j in sorted(glob.glob(os.path.join(D, "st10_*.json")) + glob.glob(os.path.join(D, "sx_*.json"))):
            spec = json.load(open(j, encoding="utf-8")); base = j[:-5]
            for n, text in enumerate(spec["parts"]):
                out = f"{base}_{n}.mp3"
                if os.path.exists(out): continue
                tts(text, spec["voice"], spec.get("speed", 0.9), out)
            log.append(f"ok {os.path.basename(base)} ({len(spec['parts'])} parts)")
    except urllib.error.HTTPError as e:
        log.append(f"ошибка {os.path.basename(j)}: {e.code} {e.read()[:300].decode('utf-8','replace')}")
    except Exception as e:
        log.append(f"ошибка: {e}")
open(os.path.join(D, "log.txt"), "w", encoding="utf-8").write("\n".join(log) + "\n")
print("\n".join(log))

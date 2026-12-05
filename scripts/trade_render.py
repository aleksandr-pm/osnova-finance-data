"""OSNOVA Trade: монтаж вертикальных клипов (1080x1920, русская речь) в ролики для @osnova.trade.

Запускается вручную у Claude, не в GitHub Actions: клипы лежат у Александра, готовые ролики
уходят в ветку trade-media, расписание в bank/trade_plan.json публикует scripts/trade_publish.py.

python scripts/trade_render.py <клип.mp4> <расшифровка.json> <заголовок> <выход.mp4> [музыка.mp3]
Расшифровка: {"segs": [{"s","e","t","w": [[start, end, word], ...]}]} (faster-whisper, word_timestamps).

Ролик: клип целиком; первые 5 с плашка с заголовком, дальше маленькая плашка аккаунта; маленькие
субтитры внизу; в середине на 4 с вставка «Новости рынков 24/7 в Telegram @osnovafin»; полоса
прогресса; финальный экран 3 с. Голос оригинала, музыка на 27 дБ ниже и ещё тише, когда говорят.
"""
import json
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, "fonts")
W, H, FPS = 1080, 1920, 30
END = 3.0
HOOK_T = 5.0
MUSIC_DB = -27

GRAPHITE = (0x17, 0x17, 0x1A)
OX = (0x7E, 0x3A, 0x44)
BONE = (0xF2, 0xEF, 0xEA)
ROSE = (0xE2, 0xB8, 0xA4)
BLUSH = (0xD3, 0xB9, 0xB6)
MUTED = (0xAC, 0x8C, 0x8A)

_fc = {}


def font(w, size):
    if (w, size) not in _fc:
        name = {400: "Rubik_400Regular", 500: "Rubik_500Medium", 600: "Rubik_600SemiBold"}[w]
        _fc[(w, size)] = ImageFont.truetype(os.path.join(FONTS, name + ".ttf"), size)
    return _fc[(w, size)]


def wrap(d, text, f, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    return lines + ([cur] if cur else [])


def ring(d, cx, cy, R, color, bg):
    r = R * 30 / 46
    d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=color)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=bg)


def chip(d, x, y):
    """Маленькая плашка аккаунта: кольцо + OSNOVA Trade."""
    d.rectangle([x, y, x + 330, y + 64], fill=GRAPHITE + (215,))
    d.ellipse([x + 12, y + 10, x + 56, y + 54], fill=OX)
    ring(d, x + 34, y + 32, 11, BONE, OX)
    d.text((x + 70, y + 12), "OSNOVA Trade", font=font(600, 32), fill=BONE)


def hook_png(hook, path):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = font(600, 60)
    lines = wrap(d, hook, f, W - 150)[:4]
    top = 262
    h = 64 + 14 + len(lines) * 74 + 34
    d.rectangle([40, top, W - 40, top + h], fill=GRAPHITE + (230,))
    d.ellipse([70, top + 26, 70 + 52, top + 78], fill=OX)
    ring(d, 96, top + 52, 13, BONE, OX)
    d.text((136, top + 30), "OSNOVA Trade · трейдинг и рынки", font=font(500, 30), fill=BLUSH)
    y = top + 100
    for ln in lines:
        d.text((72, y), ln, font=f, fill=BONE)
        y += 74
    im.save(path)


def chip_png(path):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    chip(ImageDraw.Draw(im), 40, 262)
    im.save(path)


def cta_png(path):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    t1, t2 = "Новости рынков 24/7", "Telegram @osnovafin"
    f1, f2 = font(500, 34), font(600, 44)
    w = max(d.textlength(t1, font=f1), d.textlength(t2, font=f2)) + 70
    x0, y0 = (W - w) / 2, 1150
    d.rectangle([x0, y0, x0 + w, y0 + 130], fill=ROSE + (245,))
    d.text(((W - d.textlength(t1, font=f1)) / 2, y0 + 16), t1, font=f1, fill=GRAPHITE)
    d.text(((W - d.textlength(t2, font=f2)) / 2, y0 + 62), t2, font=f2, fill=GRAPHITE)
    im.save(path)


def sub_png(text, path):
    im = Image.new("RGBA", (W, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = font(500, 40)
    lines = wrap(d, text, f, W - 200)[:2]
    y = 0
    for ln in lines:
        tw = d.textlength(ln, font=f)
        d.rectangle([(W - tw) / 2 - 16, y, (W + tw) / 2 + 16, y + 54], fill=GRAPHITE + (200,))
        d.text(((W - tw) / 2, y + 4), ln, font=f, fill=BONE)
        y += 58
    im.save(path)


def end_png(path):
    im = Image.new("RGB", (W, H), OX)
    d = ImageDraw.Draw(im)
    ring(d, W / 2, 700, 120, BONE, OX)
    for i, (t, f, c) in enumerate([("Новости рынков 24/7", font(600, 64), BONE), ("в Telegram", font(500, 52), BONE),
                                   ("@osnovafin", font(600, 76), ROSE)]):
        d.text(((W - d.textlength(t, font=f)) / 2, 920 + i * 100), t, font=f, fill=c)
    t = "Ссылка в профиле"
    d.text(((W - d.textlength(t, font=font(400, 36))) / 2, 1260), t, font=font(400, 36), fill=BLUSH)
    im.save(path)


def chunks(segs, D, maxw=5, maxdur=2.6):
    """Субтитры по 3-5 слов по таймкодам слов."""
    out = []
    for s in segs:
        words = [w for w in s.get("w", []) if w[2].strip()]
        if not words:
            out.append((s["s"], s["e"], s["t"]))
            continue
        cur = []
        for w in words:
            cur.append(w)
            txt = " ".join(x[2].strip() for x in cur)
            end_p = w[2].strip()[-1:] in ".,?!;:"
            if len(cur) >= maxw or (w[1] - cur[0][0]) >= maxdur or (end_p and len(cur) >= 3):
                out.append((cur[0][0], w[1], txt))
                cur = []
        if cur:
            out.append((cur[0][0], cur[-1][1], " ".join(x[2].strip() for x in cur)))
    res = []
    for i, (a, b, t) in enumerate(out):
        nb = out[i + 1][0] if i + 1 < len(out) else D
        b = min(max(b, a + 0.6), nb, D)  # держим до следующей строки, без наложений
        if b > a:
            res.append((a, b, t.replace("—", ",").replace("!", ".")))
    return res


def render(src, tr, hook, out, music):
    D = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                       "-of", "default=nw=1:nk=1", src]).decode())
    tmp = tempfile.mkdtemp()
    p = {k: os.path.join(tmp, k + ".png") for k in ("hook", "chip", "cta", "end")}
    hook_png(hook, p["hook"])
    chip_png(p["chip"])
    cta_png(p["cta"])
    end_png(p["end"])
    T = D + END
    inputs = ["-i", src, "-stream_loop", "-1", "-i", music,
              "-i", p["hook"], "-i", p["chip"], "-i", p["cta"], "-i", p["end"]]  # одиночные кадры: overlay держит последний
    ca = max(HOOK_T + 2, D * 0.45)
    fc = [f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS},"
          f"tpad=stop_mode=clone:stop_duration={END}[v0]",
          f"[v0][2:v]overlay=0:0:enable='lt(t,{HOOK_T})'[v1]",
          f"[v1][3:v]overlay=0:0:enable='between(t,{HOOK_T},{D})'[v2]",
          f"[v2][4:v]overlay=0:0:enable='between(t,{ca:.2f},{ca + 4:.2f})'[v3]"]
    last, n = "v3", 6
    for k, (a, b, t) in enumerate(chunks(tr["segs"], D)):
        sp = os.path.join(tmp, f"s{k}.png")
        sub_png(t, sp)
        inputs += ["-i", sp]
        fc.append(f"[{last}][{n}:v]overlay=0:1370:enable='between(t,{a:.2f},{b:.2f})'[s{k}]")
        last, n = f"s{k}", n + 1
    fc.append(f"color=c=0xE2B8A4:s={W}x8:r={FPS}:d={T:.2f}[bar]")
    fc.append(f"[{last}][bar]overlay=x='-W+W*min(t/{D:.2f}\\,1)':y=246[pb]")
    fc.append("[5:v]format=rgb24[endv]")
    fc.append(f"[pb][endv]overlay=0:0:enable='gte(t,{D:.2f})',format=yuv420p[vout]")
    fc.append(f"[0:a]aresample=48000,loudnorm=I=-15:TP=-1.5:LRA=11,apad=pad_dur={END}[voice]")
    fc.append("[voice]asplit=2[vmix][vsc]")
    fc.append(f"[1:a]aresample=48000,volume={MUSIC_DB}dB,atrim=0:{T:.2f},afade=t=in:d=1,afade=t=out:st={T - 1.5:.2f}:d=1.5[mus]")
    fc.append("[mus][vsc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[duck]")
    fc.append(f"[vmix][duck]amix=inputs=2:duration=first:normalize=0,atrim=0:{T:.2f}[aout]")
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"] + inputs + [
        "-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "25", "-maxrate", "4M", "-bufsize", "8M",
        "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
        "-movflags", "+faststart", "-t", f"{T:.2f}", out], check=True)
    return T


if __name__ == "__main__":
    a = sys.argv[1:]
    music = a[4] if len(a) > 4 else os.path.join(ROOT, "assets", "music", sorted(os.listdir(os.path.join(ROOT, "assets", "music")))[0])
    print(render(a[0], json.load(open(a[1])), a[2], a[3], music))

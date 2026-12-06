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


TOPIC_RE = [
    (r"биткоин|крипт", ["bitcoin", "money"]), (r"золот", ["gold", "coins"]), (r"со[яеию]|фьючерс", ["farm", "trading"]),
    (r"ветрян", ["wind"]), (r"General Motors|завод|автомоб", ["factory"]),
    (r"депресси|1933|1930|Омах|бедност|нищет", ["vintage", "city"]),
    (r"кризис|Lehman|ипотеч|облигаци|рейтинг|обвал|1974", ["stocks", "bank", "documents", "storm"]),
    (r"образовани|университет|Гарвард|MIT|Стэнфорд|студент|книг|Грэм", ["university", "library"]),
    (r"квант|математ|алгоритм|Medallion|модел|данн", ["math", "tech", "trading"]),
    (r"кредит|долг", ["calculator", "money", "documents"]), (r"Китай|Китая", ["china", "ship"]),
    (r"торговл", ["ship", "city"]), (r"технолог", ["tech", "factory"]), (r"валют|трейд", ["trading", "stocks"]),
    (r"Berkshire|Беркшир|бизнес|компан|руководител|сотрудник|управляющ|частн", ["office", "wallstreet", "chess"]),
    (r"дисциплин|цел|успех|удач|репутац|мышлен", ["chess", "clock", "office"]),
]
BASE_TOPICS = ["money", "stocks", "newyork", "graph", "wallstreet"]


def topics_for(text):
    import re
    found = []
    for rx, cats in TOPIC_RE:
        if re.search(rx, text, re.I):
            found += [c for c in cats if c not in found]
    return found + [c for c in BASE_TOPICS if c not in found]


def plan_inserts(D, start=5.0, seg=3.8, share=0.5):
    """Чередование: спикер / вставка, вставок около половины времени; конец на спикере."""
    res, t, k = [], start, 0
    speak = seg * (1 - share) / share
    while t + seg < D - 1.5:
        res.append((t, t + seg, "broll" if k % 2 == 0 else "card"))
        t += seg + speak
        k += 1
    return res


def card_png(text, path, dark):
    import re
    bg = GRAPHITE if dark else OX
    im = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(im)
    num = re.search(r"\$?\d[\d\s.,]*\s?(%|млрд|млн|тысяч|тыс\.?|долларов|лет|года|год)?", text)
    y = 640
    d.text((80, 520), "OSNOVA TRADE", font=font(500, 30), fill=ROSE)
    d.rectangle([80, 570, 200, 576], fill=ROSE)
    if num and len(num.group(0).strip()) >= 2:
        big = num.group(0).strip()
        f = font(600, 150 if len(big) < 8 else 110)
        d.text((80, y), big, font=f, fill=BONE)
        y += f.size + 40
        f2 = font(500, 54)
        for ln in wrap(d, text, f2, W - 160)[:4]:
            d.text((80, y), ln, font=f2, fill=BLUSH)
            y += 68
    else:
        f = font(600, 84)
        for ln in wrap(d, text, f, W - 160)[:5]:
            d.text((80, y), ln, font=f, fill=BONE)
            y += 100
    im.save(path)


RISE = (0x2F, 0x5D, 0x4E)
FALL = (0xC4, 0x43, 0x2F)
BAR = (0x7E, 0x3A, 0x44)


def anim_kind(text):
    import re
    if re.search(r"(?<!\d)(?!(?:19|20)\d\d(?!\d))\d[\d\s.,]*", text):
        return "counter"
    if re.search(r"кризис|обвал|депресс|паден|потер|убыт|крах|банкрот|долг|беду|разор|паршив", text, re.I):
        return "down"
    if re.search(r"рост|выр[оа]|зараб|доход|богат|успех|прибыл|сложн|инвест|капитал|дисциплин", text, re.I):
        return "up"
    return "candles"


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def anim_card(text, path, L, seed, dark):
    """Анимированная вставка по теме фразы: рост / падение / свечи / счётчик + фраза по словам."""
    import random
    import re
    rnd = random.Random(seed)
    kind = anim_kind(text)
    bg = GRAPHITE if dark else OX
    fps = 15
    nfr = int(L * fps) + 2
    words = text.split()
    ftxt = font(600, 70)
    tmp_d = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    lines = wrap(tmp_d, text, ftxt, W - 160)[:4]
    # данные графика: форма без чисел (иллюстрация, не реальный ряд)
    n = 40
    ys, v = [], 0.0
    drift = {"up": 0.6, "down": -0.6}.get(kind, 0.15)
    for i in range(n):
        v += drift + rnd.uniform(-1.2, 1.2)
        if kind == "down" and i == n * 2 // 3:
            v -= 6
        ys.append(v)
    lo, hi = min(ys), max(ys)
    cx0, cx1, cy0, cy1 = 80, W - 80, 1050, 1450
    pts = [(cx0 + (cx1 - cx0) * i / (n - 1), cy1 - (cy1 - cy0) * (y - lo) / ((hi - lo) or 1)) for i, y in enumerate(ys)]
    candles = []
    o = 0.0
    for i in range(18):
        c = o + rnd.uniform(-1.5, 1.8)
        candles.append((o, c, max(o, c) + rnd.uniform(0, .8), min(o, c) - rnd.uniform(0, .8)))
        o = c
    clo, chi = min(x[3] for x in candles), max(x[2] for x in candles)
    num = re.search(r"(?<!\d)(?!(?:19|20)\d\d(?!\d))(\d[\d\s.,]*)\s*(\S+)?", text)
    target = None
    if num:
        try:
            target = float(num.group(1).strip().replace(" ", "").replace(",", ".").rstrip("."))
        except ValueError:
            target = None
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                             "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                             "-pix_fmt", "yuv420p", "-r", str(FPS), path], stdin=subprocess.PIPE)
    for fi in range(nfr):
        t = fi / fps
        p = t / L
        im = Image.new("RGB", (W, H), bg)
        d = ImageDraw.Draw(im)
        d.text((80, 470), "OSNOVA TRADE", font=font(500, 30), fill=ROSE)
        d.rectangle([80, 520, 80 + int(120 * ease(p * 3)), 526], fill=ROSE)
        # фраза по словам за первые 55% времени
        shown = int(len(words) * ease(p / 0.55)) if p < 0.55 else len(words)
        cnt, y = 0, 570
        for ln in lines:
            lw = ln.split()
            take = max(0, min(len(lw), shown - cnt))
            if take:
                d.text((80, y), " ".join(lw[:take]), font=ftxt, fill=BONE)
            cnt += len(lw)
            y += 86
        q = ease(p / 0.85)
        if kind in ("up", "down"):
            col = RISE if kind == "up" else FALL
            k = max(2, int(n * q))
            seg = pts[:k]
            poly = seg + [(seg[-1][0], cy1), (seg[0][0], cy1)]
            d.polygon(poly, fill=tuple(int(c * 0.35 + b * 0.65) for c, b in zip(col, bg)))
            d.line(seg, fill=col, width=10, joint="curve")
            ex, ey = seg[-1]
            d.ellipse([ex - 16, ey - 16, ex + 16, ey + 16], fill=BONE)
            d.line([(cx0, cy1 + 4), (cx1, cy1 + 4)], fill=MUTED, width=2)
            ax, ay = cx1 - 50, cy0 - 70
            tri = [(ax - 30, ay + 26), (ax + 30, ay + 26), (ax, ay - 26)] if kind == "up" else \
                [(ax - 30, ay - 26), (ax + 30, ay - 26), (ax, ay + 26)]
            d.polygon(tri, fill=col)
        elif kind == "candles":
            k = int(len(candles) * q)
            bw = (cx1 - cx0) / len(candles)
            for i, (o_, c_, h_, l_) in enumerate(candles[:k]):
                def Y(v_):
                    return cy1 - (cy1 - cy0) * (v_ - clo) / ((chi - clo) or 1)
                col = RISE if c_ >= o_ else FALL
                xm = cx0 + bw * (i + .5)
                d.line([(xm, Y(h_)), (xm, Y(l_))], fill=col, width=4)
                d.rectangle([xm - bw * .32, min(Y(o_), Y(c_)), xm + bw * .32, max(Y(o_), Y(c_)) + 2], fill=col)
        else:  # счётчик
            val = (target or 100) * ease(p / 0.7)
            txt = f"{val:,.0f}".replace(",", " ") if (target or 100) >= 10 else f"{val:.1f}"
            d.text((80, 1080), txt, font=font(600, 200), fill=ROSE)
            unit = (num.group(2) or "") if num else ""
            if unit and not unit[0].isdigit():
                d.text((80, 1310), unit.strip(".,"), font=font(500, 56), fill=BLUSH)
            d.rectangle([80, 1400, 80 + int((W - 160) * ease(p / 0.7)), 1420], fill=BONE)
        proc.stdin.write(im.tobytes())
    proc.stdin.close()
    proc.wait()


def window_text(chs, a, b, maxwords=12):
    words = " ".join(t for s, e, t in chs if e > a and s < b).split()
    return " ".join(words[:maxwords]).strip(" ,")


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


def render(src, tr, hook, out, music, broll_dir=None, seed=0, specs=None, broll_files=None):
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
    chs = chunks(tr["segs"], D)
    ins = plan_inserts(D) if broll_dir else []
    cats = topics_for(hook + " " + " ".join(s["t"] for s in tr["segs"]))
    files = []
    if broll_files:
        files = [f + ".mp4" for f in broll_files]
    elif broll_dir:
        for c in cats:
            files += sorted(f for f in os.listdir(broll_dir) if f.startswith(c + "_") and f.endswith(".mp4"))
    fc = [f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS},"
          f"tpad=stop_mode=clone:stop_duration={END}[v0]"]
    last, n = "v0", 6
    cards = []
    bi = seed
    for k, (a, b, kind) in enumerate(ins):
        L = b - a
        if kind == "broll" and files:
            f = os.path.join(broll_dir, files[bi % len(files)])
            bi += 1
            fd = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                                "-of", "default=nw=1:nk=1", f]).decode())
            off = max(0.0, min(fd - L - 0.2, (fd - L) * ((k * 37 + seed) % 10) / 10))
            inputs += ["-ss", f"{off:.2f}", "-t", f"{L + 0.1:.2f}", "-i", f]
            fc.append(f"[{n}:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS},"
                      f"eq=brightness=-0.06,setpts=PTS-STARTPTS+{a:.2f}/TB[b{k}]")
            fc.append(f"[{last}][b{k}]overlay=0:0:eof_action=pass:enable='between(t,{a:.2f},{b:.2f})'[i{k}]")
        else:
            mid = (a + b) / 2
            seg = next((x for x in tr["segs"] if x["s"] <= mid <= x["e"]), None)
            txt = (" ".join(seg["t"].split()[:14]).rstrip(",") if seg else window_text(chs, a, b)) or hook
            cp = os.path.join(tmp, f"card{k}.mp4")
            if specs:
                import trade_anim
                trade_anim.render_spec(specs[len(cards) % len(specs)], cp, L + 0.2, dark=len(cards) % 2 == 0)
            else:
                anim_card(txt, cp, L + 0.2, seed * 31 + k, dark=(k // 2) % 2 == 0)
            inputs += ["-i", cp]
            fc.append(f"[{n}:v]setsar=1,setpts=PTS-STARTPTS+{a:.2f}/TB[c{k}]")
            fc.append(f"[{last}][c{k}]overlay=0:0:eof_action=pass:enable='between(t,{a:.2f},{b:.2f})'[i{k}]")
            cards.append((a, b))
        last, n = f"i{k}", n + 1
    fc += [f"[{last}][2:v]overlay=0:0:enable='lt(t,{HOOK_T})'[v1]",
           f"[v1][3:v]overlay=0:0:enable='between(t,{HOOK_T},{D})'[v2]",
           f"[v2][4:v]overlay=0:0:enable='between(t,{ca:.2f},{ca + 4:.2f})'[v3]"]
    last = "v3"
    for k, (a, b, t) in enumerate(chs):
        if any(x <= (a + b) / 2 <= y for x, y in cards):
            continue  # на графической карточке текст уже крупно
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
    # 06.12: с crf 25 / 4M и цветовыми метками Instagram отклонял загрузку (ProcessingFailedError)
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"] + inputs + [
        "-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]",
        "-map_metadata", "-1", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-maxrate", "8M", "-bufsize", "16M",
        "-pix_fmt", "yuv420p", "-profile:v", "high", "-r", str(FPS), "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
        "-movflags", "+faststart", "-t", f"{T:.2f}", out], check=True)
    return T


if __name__ == "__main__":
    a = sys.argv[1:]
    music = a[4] if len(a) > 4 else os.path.join(ROOT, "assets", "music", sorted(os.listdir(os.path.join(ROOT, "assets", "music")))[0])
    print(render(a[0], json.load(open(a[1])), a[2], a[3], music, a[5] if len(a) > 5 else None))

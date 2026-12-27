"""Ролики-сюжеты для Instagram @osnovatrade без диктора (образцы 27.12.2026, вторая версия).

python scripts/trade_story.py <сюжет> <файл.mp4> [папка с подложками]     сюжеты: tepper, alphabet
1080x1920, 30 кадров/с, 18 с:
  0-3 с     крючок на видео-подложке, крупный логотип компании
  3-6,2 с   «Кто это»: две-три строки фактов о человеке или фондах
  6,2-14,5  столбцы растут по одному, у каждой строки логотип; сверху полоса видео с заголовком
  14,5-18   вывод на бордовой плашке и строка Telegram
Подложки: assets/stock и ветка trade-media/broll (Pixabay). Логотипы: assets/logos и am/research/cmclogos.
Числа из bank/gurus.json (SEC 13F). ИИ в числах не участвует. Кодирование: crf 20, maxrate 8M, profile high.
"""
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H, FPS, DUR = 1080, 1920, 30, 18.0
BG, OX, INK, SUB, LINE, BAR, ROSE = "#F2EFEA", "#5C1A23", "#17171A", "#6B6462", "#DDD7CE", "#1E1B1C", "#E2B8A4"
M = 80
T_BIO, T_CHART, T_END = 3.0, 6.2, 14.5
STRIP = 560
_f, _l = {}, {}
LOGO = {"SpaceX": "SPCX", "Micron": "MU", "Oracle": "ORCL", "Alphabet": "GOOG", "Intel": "INTC", "NVIDIA": "NVDA", "Meta": "META"}


def F(size, w=600):
    k = (size, w)
    if k not in _f:
        name = {400: "Rubik_400Regular", 500: "Rubik_500Medium", 600: "Rubik_600SemiBold", 700: "Rubik_700Bold"}[w]
        _f[k] = ImageFont.truetype(os.path.join(ROOT, "fonts", name + ".ttf"), size)
    return _f[k]


def ease(u):
    u = max(0.0, min(1.0, u))
    return 1 - (1 - u) ** 3


def mix(c1, c2, a):
    a = max(0.0, min(1.0, a))
    p = lambda c: [int(c[i:i + 2], 16) for i in (1, 3, 5)]  # noqa: E731
    x, y = p(c1), p(c2)
    return "#%02x%02x%02x" % tuple(round(x[i] + (y[i] - x[i]) * a) for i in range(3))


def wrap(d, s, f, maxw):
    out, cur = [], ""
    for w in s.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw:
            cur = t
        else:
            out.append(cur)
            cur = w
    return out + [cur]


def tile(name, size):
    """Белая плитка с логотипом; нет логотипа: тёмная плитка с первыми буквами."""
    k = (name, size)
    if k in _l:
        return _l[k]
    im = Image.new("RGB", (size, size), BG)
    t = LOGO.get(name, "")
    path = next((p for p in (os.path.join(ROOT, "assets", "logos", t + ".png"),
                             os.path.join(ROOT, "am", "research", "cmclogos", t + "_256.webp")) if t and os.path.exists(p)), None)
    if path:
        lg = Image.open(path).convert("RGBA")
        lg.thumbnail((int(size * 0.72), int(size * 0.72)))
        im.paste(lg, ((size - lg.width) // 2, (size - lg.height) // 2), lg)
    else:
        im = Image.new("RGB", (size, size), BAR)
        ini = "".join(w[0] for w in name.split()[:2]).upper()
        ImageDraw.Draw(im).text((size / 2, size / 2), ini, font=F(int(size * 0.42), 700), fill=BG, anchor="mm")
    _l[k] = im
    return im


class Video:
    """Кадры подложки по кругу: ffmpeg режет центр под нужный размер и затемняет."""

    def __init__(self, path, w, h, dark):
        self.w, self.h = w, h
        vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},eq=brightness=-{dark}:saturation=0.75,fps={FPS}"
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-stream_loop", "-1", "-i", path, "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                  stdout=subprocess.PIPE)

    def next(self):
        b = self.p.stdout.read(self.w * self.h * 3)
        return Image.frombytes("RGB", (self.w, self.h), b)

    def close(self):
        self.p.kill()


def brand(d, fg, bg, y=128):
    d.ellipse([M, y - 18, M + 36, y + 18], fill=fg)
    d.ellipse([M + 9, y - 9, M + 27, y + 9], fill=bg)
    d.text((M + 54, y), "O S N O V A   T R A D E", font=F(24, 500), fill=fg, anchor="lm")


def money(v):
    return f"${v / 1e9:.1f} млрд".replace(".", ",") if v >= 1e9 else f"${v / 1e6:.0f} млн"


def frame(st, t, full, strip):
    if t < T_CHART:  # крючок и «кто это» на видео
        im = full.next()
        d = ImageDraw.Draw(im)
        brand(d, BG, INK)
        if t < T_BIO:
            a = ease(t / 0.5)
            s = 300
            im.paste(tile(st["hero"], s), (M, int(470 - (1 - a) * 30)))
            y = 840
            for i, (line, big) in enumerate(st["hook"]):
                a = ease((t - 0.2 - 0.18 * i) / 0.5)
                f = F(112 if big else 78, 700 if big else 600)
                for ln in wrap(d, line, f, W - 2 * M):
                    if a > 0:
                        d.text((M, y + (1 - a) * 40), ln, font=f, fill=ROSE if big else BG)
                    y += f.size + 18
                y += 20
        else:
            d.text((M, 520), st["bio_title"], font=F(44, 500), fill=ROSE)
            y = 620
            for i, line in enumerate(st["bio"]):
                a = ease((t - T_BIO - 0.15 - 0.55 * i) / 0.5)
                for ln in wrap(d, line, F(66, 600), W - 2 * M):
                    if a > 0:
                        d.text((M + (1 - a) * 40, y), ln, font=F(66, 600), fill=BG)
                    y += 84
                y += 44
        return im
    im = Image.new("RGB", (W, H), BG)
    im.paste(strip.next(), (0, 0))
    d = ImageDraw.Draw(im)
    brand(d, BG, INK)
    y = 250
    for ln in wrap(d, st["title"], F(68, 700), W - 2 * M):
        d.text((M, y), ln, font=F(68, 700), fill=BG)
        y += 84
    d.text((M, y + 8), st["sub"], font=F(32, 400), fill="#D9D2C8")
    rows = st["rows"]
    top, bottom = STRIP + 70, 1440
    rh = (bottom - top) / len(rows)
    span = T_END - T_CHART - 2.0
    mx = max(abs(v) for _, v, _ in rows)
    ts = 120
    for i, (name, v, tag) in enumerate(rows):
        a = ease((t - T_CHART - 0.3 - i * span / len(rows)) / 1.0)
        if a <= 0:
            continue
        yy = top + i * rh
        im.paste(tile(st.get("row_logo", {}).get(name, name), ts), (M, int(yy)))
        x = M + ts + 30
        d.text((x, yy + 2), name, font=F(42, 600), fill=INK)
        w = (W - x - M - 290) * abs(v) / mx * a
        d.rectangle([x, yy + 62, x + max(4, w), yy + 62 + 56], fill=OX if i == 0 else BAR)
        d.text((x + max(4, w) + 20, yy + 62 + 28), ("−" if v < 0 else "") + money(abs(v) * a), font=F(42, 700), fill=INK, anchor="lm")
        if tag:
            d.text((x, yy + 128), tag, font=F(28, 400), fill=SUB)
    a = ease((t - T_END) / 0.5)
    if a > 0:  # вывод на бордовой плашке
        d.rectangle([0, 1470, W * a, 1690], fill=OX)
        if a > 0.6:
            y = 1500
            for ln, big in st["end"]:
                f = F(56 if big else 38, 700 if big else 500)
                for part in wrap(d, ln, f, W - 2 * M):
                    d.text((M, y), part, font=f, fill=BG if big else ROSE)
                    y += f.size + 12
    d.text((M, 1730), st["source"], font=F(26, 400), fill=SUB)
    d.text((M, 1768), "Не индивидуальная инвестиционная рекомендация.", font=F(26, 400), fill=SUB)
    d.text((M, 1830), "Рынки и разборы 24/7 · Telegram @osnovafin", font=F(34, 600), fill=OX)
    return im


def stories(broll):
    g = json.load(open(os.path.join(ROOT, "bank", "gurus.json"), encoding="utf-8"))
    by = {x["name"]: x for x in g["funds"]}
    names = {"Space Exploration Techn": "SpaceX", "Micron Technology": "Micron", "Applied Matls": "Applied Materials", "Alphabet (Google)": "Alphabet"}
    f = by["Appaloosa"]
    buys = [(names.get(c["name"], c["name"]), c["dv"], "новая позиция" if c["new"] else f"+{c['pct']:,.0f}% акций".replace(",", " ")) for c in f["buys"]]
    tot = sum(v for _, v, _ in buys)
    sellers = sorted([(x["name"].replace(" Management", ""), c["dv"], f"−{abs(c['pct']):.0f}% акций", x["name"])
                      for x in g["funds"] for c in x["sells"] if names.get(c["name"], c["name"]) == "Alphabet"], key=lambda r: r[1])
    holders = sum(1 for x in g["funds"] if any(names.get(v, v) == "Alphabet" for v in x["cusips"].values()))
    stock = lambda n: os.path.join(ROOT, "assets", "stock", n)  # noqa: E731
    return {
        "tepper": {"hero": "SpaceX", "full": os.path.join(broll, "newyork_0.mp4"), "strip": os.path.join(broll, "chips_0.mp4"),
                   "hook": [("SpaceX Илона Маска:", False), (f"ставка выросла в {1 + f['buys'][0]['pct'] / 100:.0f} раз", True), ("Миллиардер из США докупил акций на " + money(f["buys"][0]["dv"]), False)],
                   "bio_title": "Кто этот миллиардер: Дэвид Теппер",
                   "bio": ["Основал фонд Appaloosa в 1993 году после Goldman Sachs", "Известен ставками на проблемные долги",
                           "Владеет клубом НФЛ «Каролина Пантерз»"],
                   "title": "Куда ещё он вложил деньги за квартал", "sub": "Третий квартал 2026, отчёт SEC 13F", "rows": buys,
                   "end": [(f"Всего за квартал: {money(tot)}", True),
                           (f"Портфель его фонда Appaloosa: {money(f['total'])}", False)],
                   "source": "Источник: SEC, отчёт 13F на 30.09.2026."},
        "alphabet": {"hero": "Alphabet", "full": stock("trading.mp4"), "strip": os.path.join(broll, "stocks_0.mp4"),
                     "hook": [("Крупные фонды США продают", False), ("Google", True), (f"минимум {len(sellers)} из {len(g['funds'])} известных фондов за один квартал", False)],
                     "bio_title": "Кто продавал",
                     "bio": ["Tiger Global: фонд Чейза Коулмана", "Фонд Джорджа Сороса",
                             "Bridgewater, один из крупнейших хедж-фондов мира"],
                     "title": "Кто продавал акции Google", "sub": "Третий квартал 2026, отчёты SEC 13F",
                     "rows": [(n, v, tag) for n, v, tag, _ in sellers[:4]], "row_logo": {},
                     "end": [(f"Google всё ещё в {holders} портфелях из {len(g['funds'])}", True), ("Считаем позиции от 1% портфеля", False)],
                     "source": "Источник: SEC, отчёты 13F на 30.09.2026."},
    }


def main():
    key, out = sys.argv[1], sys.argv[2]
    broll = sys.argv[3] if len(sys.argv) > 3 else os.path.join(ROOT, "broll")
    st = stories(broll)[key]
    full, strip = Video(st["full"], W, H, 0.5), Video(st["strip"], W, STRIP, 0.34)
    music = os.path.join(ROOT, "assets", "music", "mixkit-driving-ambition-32.mp3")
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-stream_loop", "-1", "-i", music, "-t", str(DUR), "-filter:a", f"volume=0.18,afade=t=out:st={DUR - 1.2}:d=1.2",
           "-c:v", "libx264", "-profile:v", "high", "-crf", "20", "-maxrate", "8M", "-bufsize", "16M", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(int(DUR * FPS)):
        p.stdin.write(frame(st, i / FPS, full, strip).tobytes())
    p.stdin.close()
    full.close()
    strip.close()
    return p.wait()


if __name__ == "__main__":
    sys.exit(main())

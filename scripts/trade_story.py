"""Короткие ролики-сюжеты для Instagram @osnovatrade без диктора (образцы 27.12.2026).

python scripts/trade_story.py <сюжет> <файл.mp4>     сюжеты: tepper, rollins
1080x1920, 30 кадров/с, 16 с: крючок 2,6 с, график с растущими столбцами, итог и строка Telegram.
Числа берутся из bank/deals.json (покупки фондов, SEC 13F) и companies/data (отчётность). ИИ в числах не участвует.
Кодирование как в trade_render.py: crf 20, maxrate 8M, profile high. Музыка из assets/music, тихо.
"""
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H, FPS, DUR = 1080, 1920, 30, 16.0
BG, OX, INK, SUB, LINE, BAR = "#F2EFEA", "#5C1A23", "#17171A", "#6B6462", "#DDD7CE", "#1E1B1C"
M = 80
_f = {}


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


def brand(d, fg, bg):
    d.ellipse([M, 110, M + 36, 146], fill=fg)
    d.ellipse([M + 9, 119, M + 27, 137], fill=bg)
    d.text((M + 54, 128), "O S N O V A   T R A D E", font=F(24, 500), fill=fg, anchor="lm")


def money(v):
    return (f"${v / 1e9:.2f} млрд".replace(".", ",") if v >= 1e9 else f"${v / 1e6:.0f} млн")


def frame(st, t):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    T_HOOK, T_END = 2.6, 12.6
    if t < T_HOOK:  # крючок на бордовом
        d.rectangle([0, 0, W, H], fill=OX)
        brand(d, BG, OX)
        y = 620
        for i, (line, big) in enumerate(st["hook"]):
            a = ease((t - 0.15 * i) / 0.5)
            f = F(100 if big else 76, 700 if big else 600)
            for ln in wrap(d, line, f, W - 2 * M):
                d.text((M, y + (1 - a) * 40), ln, font=f, fill=mix(OX, "#F2EFEA" if not big else "#E2B8A4", a))
                y += f.size + 18
            y += 22
        return im
    brand(d, OX, BG)
    y = 230
    for ln in wrap(d, st["title"], F(64, 600), W - 2 * M):
        d.text((M, y), ln, font=F(64, 600), fill=INK)
        y += 78
    d.text((M, y + 6), st["sub"], font=F(32, 400), fill=SUB)
    top, bottom = y + 110, 1380
    rows = st["rows"]
    span = T_END - T_HOOK - 2.2
    mx = max(v for _, v in rows)
    if st["kind"] == "bars":  # горизонтальные столбцы, по одному
        rh = (bottom - top) / len(rows)
        for i, (name, v) in enumerate(rows):
            a = ease((t - T_HOOK - 0.3 - i * span / len(rows)) / 1.1)
            if a <= 0:
                continue
            yy = top + i * rh
            d.text((M, yy + 8), name, font=F(44, 600), fill=mix(BG, INK, a))
            w = (W - 2 * M - 300) * v / mx * a
            d.rectangle([M, yy + 78, M + max(4, w), yy + 78 + 66], fill=OX if i == 0 else BAR)
            d.text((M + max(4, w) + 22, yy + 78 + 33), money(v * a), font=F(44, 700), fill=INK, anchor="lm")
    else:  # колонки по годам
        cw = (W - 2 * M) / len(rows)
        base = bottom
        for i, (name, v) in enumerate(rows):
            a = ease((t - T_HOOK - 0.3 - i * span / len(rows)) / 1.1)
            x0 = M + i * cw + cw * 0.16
            x1 = M + (i + 1) * cw - cw * 0.16
            d.text(((x0 + x1) / 2, base + 30), name, font=F(38, 500), fill=SUB, anchor="mt")
            if a <= 0:
                continue
            h = (base - top - 90) * v / mx * a
            d.rectangle([x0, base - h, x1, base], fill=OX if i == len(rows) - 1 else BAR)
            d.text(((x0 + x1) / 2, base - h - 18), st["fmt"](v * a), font=F(40, 700), fill=INK, anchor="mb")
        d.rectangle([M, base, W - M, base + 2], fill=LINE)
    # итог и Telegram
    a = ease((t - T_END) / 0.6)
    if a > 0:
        y = 1480
        for ln, big in st["end"]:
            f = F(58 if big else 40, 700 if big else 500)
            for part in wrap(d, ln, f, W - 2 * M):
                d.text((M, y), part, font=f, fill=mix(BG, OX if big else INK, a))
                y += f.size + 14
    d.rectangle([M, 1716, W - M, 1717], fill=LINE)
    d.text((M, 1740), st["source"], font=F(26, 400), fill=SUB)
    d.text((M, 1778), "Не индивидуальная инвестиционная рекомендация.", font=F(26, 400), fill=SUB)
    d.text((M, 1834), "Рынки и разборы 24/7 · Telegram @osnovafin", font=F(34, 600), fill=OX)
    return im


def stories():
    deals = {p["id"]: p for p in json.load(open(os.path.join(ROOT, "bank", "deals.json"), encoding="utf-8"))["posts"]}
    g = json.load(open(os.path.join(ROOT, "bank", "gurus.json"), encoding="utf-8"))
    f = next(x for x in g["funds"] if x["name"] == "Appaloosa")
    assert "deal_buys_1656456_2026-09-30" in deals
    names = {"Space Exploration Techn": "SpaceX", "Micron Technology": "Micron", "Applied Matls": "Applied Materials"}
    buys = [(names.get(c["name"], c["name"]), c["dv"]) for c in f["buys"]]
    tot = sum(v for _, v in buys)
    rol = json.load(open(os.path.join(ROOT, "companies", "data", "ROL.json"), encoding="utf-8"))
    years = sorted(rol["revenue"])
    rev, ni = rol["revenue"], rol["net_income"]
    return {
        "tepper": {"kind": "bars", "hook": [("Куда Дэвид Теппер вложил", False), (money(tot).replace(",10", ",1"), True), ("за один квартал", False)],
                   "title": "Крупнейшие покупки фонда Appaloosa", "sub": "Третий квартал 2026, отчёт SEC 13F", "rows": buys,
                   "end": [(f"Позиция в SpaceX выросла в {1 + f['buys'][0]['pct'] / 100:.0f} раз", True), ("Это 7,4% портфеля фонда", False)],
                   "source": "Источник: SEC, отчёт 13F на 30.09.2026."},
        "rollins": {"kind": "cols", "hook": [("Компания травит тараканов и зарабатывает", False), (f"${ni[years[-1]] / 1e6:.0f} млн в год", True)],
                    "title": "Rollins: служба борьбы с вредителями", "sub": "Выручка по годам, млрд долларов",
                    "rows": [(y, rev[y]) for y in years], "fmt": lambda v: f"${v / 1e9:.2f}".replace(".", ","),
                    "end": [(f"Чистая прибыль: ${ni[years[-1]] / 1e6:.0f} млн", True),
                            (f"Выручка за три года: +{(rev[years[-1]] / rev[years[0]] - 1) * 100:.0f}%", False)],
                    "source": "Источник: Yahoo Finance, годовая отчётность."},
    }


def main():
    key, out = sys.argv[1], sys.argv[2]
    st = stories()[key]
    music = os.path.join(ROOT, "assets", "music", "mixkit-driving-ambition-32.mp3")
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-stream_loop", "-1", "-i", music, "-t", str(DUR), "-filter:a", f"volume=0.18,afade=t=out:st={DUR - 1.2}:d=1.2",
           "-c:v", "libx264", "-profile:v", "high", "-crf", "20", "-maxrate", "8M", "-bufsize", "16M", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(int(DUR * FPS)):
        p.stdin.write(frame(st, i / FPS).tobytes())
    p.stdin.close()
    return p.wait()


if __name__ == "__main__":
    sys.exit(main())

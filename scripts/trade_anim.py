"""OSNOVA Trade: анимированные графические вставки по смыслу фразы (схемы, графики, сравнения).

Спецификации пишет Claude по расшифровке клипа: bank/trade_graphics.json, {"<номер клипа>": [spec, ...]}.
Виды: flow (схема шагов), vs (сравнение двух вариантов), list (список), num (реальное число),
line (линия: up/down/crash/wave), timeline (годы), bars (реальные значения), formula (A + B = C), pie (доля).
Числа только из речи спикера; формы линий иллюстративные, без чисел на осях.
"""
import math
import subprocess

from PIL import Image, ImageDraw

from trade_render import (BLUSH, BONE, FPS, GRAPHITE, H, MUTED, OX, ROSE, W, font, wrap)

RISE = (0x2F, 0x5D, 0x4E)
FALL = (0xC4, 0x43, 0x2F)
X0, X1 = 80, W - 80


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def stage(p, i, n, span=0.8):
    """Прогресс i-го элемента из n при общем прогрессе p."""
    a = span * i / max(n, 1)
    return ease((p - a) / (span / max(n, 1) * 1.2))


def mix(c, bg, k):
    return tuple(int(x * k + y * (1 - k)) for x, y in zip(c, bg))


def head(d, title, p, bg):
    d.text((X0, 470), "OSNOVA TRADE", font=font(500, 30), fill=ROSE)
    d.rectangle([X0, 520, X0 + int(120 * ease(p * 3)), 526], fill=ROSE)
    f = font(600, 64)
    y = 560
    for ln in wrap(d, title, f, X1 - X0)[:3]:
        d.text((X0, y), ln, font=f, fill=mix(BONE, bg, ease(p * 4)))
        y += 78
    return max(y + 40, 820)


def ctext(d, cx, cy, text, f, fill, maxw):
    lines = wrap(d, text, f, maxw)[:2]
    lh = f.size + 8
    y = cy - lh * len(lines) / 2
    for ln in lines:
        d.text((cx - d.textlength(ln, font=f) / 2, y), ln, font=f, fill=fill)
        y += lh


def check(d, x, y, s, col, k):
    if k <= 0:
        return
    pts = [(x, y + s * .5), (x + s * .38, y + s * .88), (x + s, y + s * .1)]
    if k < 0.5:
        e = pts[0][0] + (pts[1][0] - pts[0][0]) * k * 2, pts[0][1] + (pts[1][1] - pts[0][1]) * k * 2
        d.line([pts[0], e], fill=col, width=8)
    else:
        e = pts[1][0] + (pts[2][0] - pts[1][0]) * (k - .5) * 2, pts[1][1] + (pts[2][1] - pts[1][1]) * (k - .5) * 2
        d.line([pts[0], pts[1], e], fill=col, width=8, joint="curve")


def cross(d, x, y, s, col, k):
    if k <= 0:
        return
    d.line([(x, y), (x + s * min(1, k * 2), y + s * min(1, k * 2))], fill=col, width=8)
    if k > .5:
        q = (k - .5) * 2
        d.line([(x + s, y), (x + s - s * q, y + s * q)], fill=col, width=8)


def grid(d, p, bg):
    """Медленно плывущая сетка фона."""
    col = mix(BONE, bg, 0.06)
    off = int(p * 60)
    for x in range(-60 + off, W, 60):
        d.line([(x, 0), (x, H)], fill=col, width=1)
    for y in range(-60 + off, H, 60):
        d.line([(0, y), (W, y)], fill=col, width=1)


def window(d, x0, y0, x1, y1, addr, bg):
    """Окно приложения: рамка, точки, адресная строка."""
    d.rectangle([x0, y0, x1, y1], fill=(0xF7, 0xF5, 0xF1))
    d.rectangle([x0, y0, x1, y0 + 56], fill=(0xE6, 0xE1, 0xD9))
    for i in range(3):
        d.ellipse([x0 + 22 + i * 30, y0 + 20, x0 + 38 + i * 30, y0 + 36], fill=(0xC9, 0xC2, 0xB8))
    d.text((x0 + 130, y0 + 14), addr, font=font(400, 26), fill=(0x6B, 0x64, 0x62))


def terminal(spec, d, p, bg, y0):
    """Торговый терминал: вкладки, график рисуется, бегущая цена."""
    x0, x1, wy0, wy1 = 60, W - 60, y0, y0 + 760
    slide = (1 - ease(p * 4)) * 120
    wy0 += slide
    wy1 += slide
    window(d, x0, wy0, x1, wy1, "terminal.osnova", bg)
    tabs = ["M1", "M5", "M15", "H1", "H4", "D1"]
    act = 3 + int(p > 0.5)
    for i, tb in enumerate(tabs):
        tx = x0 + 30 + i * 92
        if i == act:
            d.rectangle([tx - 10, wy0 + 76, tx + 62, wy0 + 116], fill=OX)
        d.text((tx, wy0 + 80), tb, font=font(500, 28), fill=BONE if i == act else (0x6B, 0x64, 0x62))
    kind = spec.get("dir", "up")
    n = 60
    ys = []
    for i in range(n):
        x = i / (n - 1)
        if kind == "up":
            v = x ** 1.5 + 0.05 * math.sin(i * 1.3) + 0.03 * math.sin(i * 3.1)
        elif kind == "down":
            v = 1 - x ** 0.8 + 0.05 * math.sin(i * 1.7)
        elif kind == "crash":
            v = (0.5 + 0.5 * x / 0.6 + 0.04 * math.sin(i * 2.3)) if x < 0.6 else max(0.03, 1 - (x - 0.6) * 2.3 + 0.03 * math.sin(i * 3))
        else:
            v = 0.5 + 0.3 * math.sin(x * 8) + 0.15 * x + 0.04 * math.sin(i * 2.9)
        ys.append(v)
    lo, hi = min(ys), max(ys)
    cx0, cx1, cy0, cy1 = x0 + 30, x1 - 150, wy0 + 160, wy1 - 90
    for gy in range(5):
        yy = cy0 + (cy1 - cy0) * gy / 4
        d.line([(cx0, yy), (cx1, yy)], fill=(0xE6, 0xE1, 0xD9), width=1)
    pts = [(cx0 + (cx1 - cx0) * i / (n - 1), cy1 - (cy1 - cy0) * (v - lo) / (hi - lo)) for i, v in enumerate(ys)]
    col = RISE if kind == "up" else FALL if kind in ("down", "crash") else OX
    k = max(2, int(n * ease(p / 0.85)))
    seg = pts[:k]
    d.polygon(seg + [(seg[-1][0], cy1), (seg[0][0], cy1)], fill=mix(col, (0xF7, 0xF5, 0xF1), 0.15))
    d.line(seg, fill=col, width=7, joint="curve")
    ex, ey = seg[-1]
    for xx in range(int(cx0), int(cx1), 24):
        d.line([(xx, ey), (xx + 12, ey)], fill=mix(col, (0xF7, 0xF5, 0xF1), 0.5), width=2)
    d.rectangle([cx1 + 10, ey - 24, x1 - 20, ey + 24], fill=col)
    tag = spec.get("tag", "")
    d.text((cx1 + 22, ey - 18), tag or ("+" if kind == "up" else "−" if kind in ("down", "crash") else "~"), font=font(600, 30), fill=BONE)
    d.ellipse([ex - 12, ey - 12, ex + 12, ey + 12], fill=col)
    if spec.get("from"):
        d.text((cx0, cy1 + 24), spec["from"], font=font(500, 30), fill=(0x6B, 0x64, 0x62))
    if spec.get("to") and k >= n:
        tw = d.textlength(spec["to"], font=font(500, 30))
        d.text((cx1 - tw, cy1 + 24), spec["to"], font=font(500, 30), fill=(0x6B, 0x64, 0x62))
    if spec.get("label") and p > 0.7:
        q = ease((p - 0.7) * 5)
        lx, ly = cx0 + 20, cy0 + 10
        lw = d.textlength(spec["label"], font=font(600, 34)) + 40
        d.rectangle([lx, ly, lx + lw * q, ly + 56], fill=GRAPHITE)
        if q > 0.8:
            d.text((lx + 20, ly + 10), spec["label"], font=font(600, 34), fill=BONE)


def app(spec, d, p, bg, y0):
    """Экран приложения: счётчик от нуля до числа из речи, мини-график, кнопки."""
    x0, x1 = 170, W - 170
    wy0 = y0 + (1 - ease(p * 4)) * 140
    wy1 = wy0 + 820
    d.rectangle([x0, wy0, x1, wy1], fill=(0xF7, 0xF5, 0xF1))
    d.rectangle([x0, wy0, x1, wy0 + 70], fill=(0xE6, 0xE1, 0xD9))
    d.text((x0 + 30, wy0 + 20), spec.get("app", "портфель"), font=font(500, 28), fill=(0x6B, 0x64, 0x62))
    d.text((x0 + 40, wy0 + 120), spec.get("caption", spec.get("title", "")).upper()[:28], font=font(500, 26), fill=(0x6B, 0x64, 0x62))
    v = spec["value"] * ease(p / 0.7)
    dec = spec.get("dec", 0)
    s = f"{spec.get('prefix', '')}{v:,.{dec}f}".replace(",", " ") + (f" {spec['suffix']}" if spec.get("suffix") else "")
    f = font(600, 96 if len(s) < 10 else 72)
    d.text((x0 + 40, wy0 + 170), s, font=f, fill=GRAPHITE)
    n = 30
    pts = [(x0 + 40 + (x1 - x0 - 80) * i / (n - 1), wy0 + 520 - 180 * ((i / (n - 1)) ** 1.4) - 15 * math.sin(i * 1.9)) for i in range(n)]
    k = max(2, int(n * ease(p / 0.7)))
    d.line(pts[:k], fill=RISE, width=6, joint="curve")
    if spec.get("note"):
        for m, ln in enumerate(wrap(d, spec["note"], font(400, 30), x1 - x0 - 80)[:2]):
            d.text((x0 + 40, wy0 + 570 + m * 40), ln, font=font(400, 30), fill=(0x6B, 0x64, 0x62))
    by = wy1 - 130
    d.rectangle([x0 + 40, by, (x0 + x1) / 2 - 10, by + 80], outline=GRAPHITE, width=3)
    d.text((x0 + 70, by + 20), "Подробнее", font=font(500, 32), fill=GRAPHITE)
    pulse = 0.5 + 0.5 * math.sin(p * 12)
    d.rectangle([(x0 + x1) / 2 + 10, by, x1 - 40, by + 80], fill=mix(OX, GRAPHITE, 0.7 + 0.3 * pulse))
    d.text(((x0 + x1) / 2 + 40, by + 20), "Telegram", font=font(500, 32), fill=BONE)


def draw(spec, d, p, bg):
    grid(d, p, bg)
    t = spec["t"]
    y0 = head(d, spec.get("title", ""), p, bg)
    soft = mix(BONE, bg, 0.12)
    if t == "line":
        terminal(spec, d, p, bg, y0)
        return
    if t == "num":
        app(spec, d, p, bg, y0)
        return
    if t == "flow":
        steps = spec["steps"][:4]
        n = len(steps)
        bh, gap = 120, 70
        for i, s in enumerate(steps):
            k = stage(p, i, n)
            if k <= 0:
                continue
            y = y0 + i * (bh + gap) + (1 - k) * 40
            last = i == n - 1
            d.rectangle([X0, y, X1, y + bh], fill=ROSE if last else mix(soft, bg, k), outline=mix(BONE, bg, k), width=3)
            ctext(d, W / 2, y + bh / 2, s, font(600, 46), mix(GRAPHITE if last else BONE, bg, k), X1 - X0 - 60)
            if i < n - 1 and stage(p, i + 1, n) > 0:
                ay = y + bh + 10
                d.line([(W / 2, ay), (W / 2, ay + gap - 26)], fill=ROSE, width=6)
                d.polygon([(W / 2 - 16, ay + gap - 30), (W / 2 + 16, ay + gap - 30), (W / 2, ay + gap - 10)], fill=ROSE)
    elif t == "vs":
        cols = [(spec["a"], spec.get("a_pts", []), X0), (spec["b"], spec.get("b_pts", []), W / 2 + 20)]
        cw = W / 2 - X0 - 20
        items = max(len(cols[0][1]), len(cols[1][1]))
        for j, (name, pts, x) in enumerate(cols):
            k = stage(p, j, 2, 0.3)
            d.rectangle([x, y0, x + cw, y0 + 110], fill=mix(ROSE if spec.get("win") == "ab"[j] else soft, bg, k))
            ctext(d, x + cw / 2, y0 + 55, name, font(600, 44),
                  mix(GRAPHITE if spec.get("win") == "ab"[j] else BONE, bg, k), cw - 30)
            for i, s in enumerate(pts[:4]):
                kk = stage(p - 0.25, i * 2 + j, items * 2, 0.5)
                if kk > 0:
                    yy = y0 + 150 + i * 120
                    ctext(d, x + cw / 2, yy + 45, s, font(500, 44), mix(BLUSH, bg, kk), cw - 20)
        if spec.get("win"):
            x = cols["ab".index(spec["win"])][2]
            check(d, x + cw / 2 - 40, y0 + 150 + max(1, items) * 120, 80, ROSE, ease((p - 0.75) * 5))
    elif t == "list":
        its = spec["items"][:4]
        for i, s in enumerate(its):
            k = stage(p, i, len(its))
            if k <= 0:
                continue
            y = y0 + i * 150 + (1 - k) * 30
            d.rectangle([X0, y + 18, X0 + 56, y + 74], outline=mix(ROSE, bg, k), width=4)
            mark = spec.get("mark", "check")
            (cross if mark == "cross" else check)(d, X0 + 10, y + 26, 38, ROSE, ease((k - .4) * 2))
            for m, ln in enumerate(wrap(d, s, font(500, 48), X1 - X0 - 100)[:2]):
                d.text((X0 + 90, y + 10 + m * 58), ln, font=font(500, 48), fill=mix(BONE, bg, k))
    elif t == "num":
        v = spec["value"] * ease(p / 0.7)
        dec = spec.get("dec", 0)
        s = f"{spec.get('prefix', '')}{v:,.{dec}f}".replace(",", " ") + (f" {spec['suffix']}" if spec.get("suffix") else "")
        f = font(600, 170 if len(s) < 9 else 120)
        d.text((X0, y0 + 40), s, font=f, fill=ROSE)
        d.rectangle([X0, y0 + 300, X0 + int((X1 - X0) * ease(p / 0.7)), y0 + 318], fill=BONE)
        if spec.get("note"):
            for m, ln in enumerate(wrap(d, spec["note"], font(500, 46), X1 - X0)[:3]):
                d.text((X0, y0 + 370 + m * 58), ln, font=font(500, 46), fill=mix(BLUSH, bg, ease((p - .5) * 3)))
    elif t == "line":
        kind = spec.get("dir", "up")
        n = 50
        ys = []
        for i in range(n):
            x = i / (n - 1)
            if kind == "up":
                v = x ** 1.6 + 0.04 * math.sin(i * 1.7)
            elif kind == "down":
                v = 1 - x ** 0.8 + 0.04 * math.sin(i * 1.9)
            elif kind == "crash":
                v = (0.55 + 0.45 * x / 0.6 + 0.03 * math.sin(i * 2.1)) if x < 0.6 else max(0.02, 1 - (x - 0.6) * 2.4)
            else:
                v = 0.5 + 0.35 * math.sin(x * 9) + 0.1 * x
            ys.append(v)
        lo, hi = min(ys), max(ys)
        cy0, cy1 = y0 + 120, y0 + 560
        pts = [(X0 + (X1 - X0) * i / (n - 1), cy1 - (cy1 - cy0) * (v - lo) / (hi - lo)) for i, v in enumerate(ys)]
        col = RISE if kind == "up" else FALL if kind in ("down", "crash") else ROSE
        k = max(2, int(n * ease(p / 0.8)))
        seg = pts[:k]
        d.polygon(seg + [(seg[-1][0], cy1), (seg[0][0], cy1)], fill=mix(col, bg, 0.3))
        d.line(seg, fill=col, width=10, joint="curve")
        d.ellipse([seg[-1][0] - 16, seg[-1][1] - 16, seg[-1][0] + 16, seg[-1][1] + 16], fill=BONE)
        d.line([(X0, cy1 + 6), (X1, cy1 + 6)], fill=MUTED, width=2)
        if spec.get("from"):
            d.text((X0, cy1 + 24), spec["from"], font=font(500, 40), fill=BLUSH)
        if spec.get("to") and k >= n:
            tw = d.textlength(spec["to"], font=font(500, 40))
            d.text((X1 - tw, cy1 + 24), spec["to"], font=font(500, 40), fill=BLUSH)
        if spec.get("label") and p > 0.8:
            d.text((X0, y0 + 10), spec["label"], font=font(600, 52), fill=mix(col if kind != "wave" else ROSE, bg, ease((p - .8) * 5)))
    elif t == "timeline":
        pts = spec["points"][:4]
        ly = y0 + 260
        d.line([(X0, ly), (X0 + (X1 - X0) * ease(p / 0.5), ly)], fill=BONE, width=4)
        for i, (yr, cap) in enumerate(pts):
            k = stage(p - 0.1, i, len(pts), 0.7)
            if k <= 0:
                continue
            x = X0 + 40 + (X1 - X0 - 80) * i / max(1, len(pts) - 1)
            r = 18 * k
            d.ellipse([x - r, ly - r, x + r, ly + r], fill=ROSE)
            ctext(d, x, ly - 90, yr, font(600, 56), mix(BONE, bg, k), 260)
            ctext(d, x, ly + 110, cap, font(500, 36), mix(BLUSH, bg, k), 240)
    elif t == "bars":
        its = spec["items"][:4]
        mx = max(v for _, v in its) or 1
        for i, (lab, v) in enumerate(its):
            k = stage(p, i, len(its))
            y = y0 + 20 + i * 150
            d.text((X0, y), lab, font=font(500, 40), fill=mix(BLUSH, bg, k))
            w = (X1 - X0 - 180) * v / mx * k
            d.rectangle([X0, y + 54, X0 + w, y + 110], fill=ROSE if i == spec.get("hi", -1) else BONE)
            if k > 0.3:
                d.text((X0 + w + 20, y + 54), f"{spec.get('prefix', '')}{v:,.0f}".replace(",", " ") + spec.get("suffix", ""),
                       font=font(600, 46), fill=mix(BONE, bg, k))
    elif t == "formula":
        parts = spec["parts"][:3]
        n = len(parts) + 1
        y = y0
        for i, s in enumerate(parts):
            k = stage(p, i, n)
            if k > 0:
                if i:
                    d.text((X0, y - 8), "+", font=font(600, 70), fill=mix(ROSE, bg, k))
                d.text((X0 + 80, y), s, font=font(600, 60), fill=mix(BONE, bg, k))
            y += 110
        k = stage(p, n - 1, n)
        if k > 0:
            d.text((X0, y + 4), "=", font=font(600, 70), fill=mix(ROSE, bg, k))
            d.rectangle([X0 + 80, y, X0 + 80 + (X1 - X0 - 80) * k, y + 100], fill=ROSE)
            if k > 0.6:
                d.text((X0 + 110, y + 18), spec["result"], font=font(600, 56), fill=GRAPHITE)
    elif t == "pie":
        pct = spec["pct"]
        cx, cy, R = W / 2, y0 + 300, 260
        d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=mix(BONE, bg, 0.15))
        ang = 360 * pct / 100 * ease(p / 0.7)
        if ang > 0:
            d.pieslice([cx - R, cy - R, cx + R, cy + R], -90, -90 + ang, fill=ROSE)
        r = R * 0.62
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=bg)
        s = f"{pct * ease(p / 0.7):.0f}%"
        f = font(600, 110)
        d.text((cx - d.textlength(s, font=f) / 2, cy - 70), s, font=f, fill=BONE)
        if spec.get("note"):
            ctext(d, W / 2, cy + R + 90, spec["note"], font(500, 44), mix(BLUSH, bg, ease((p - .5) * 3)), X1 - X0)


def render_spec(spec, path, L, dark):
    bg = GRAPHITE if dark else OX
    fps = 30
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                             "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                             "-pix_fmt", "yuv420p", "-r", str(FPS), path], stdin=subprocess.PIPE)
    for fi in range(int(L * fps) + 2):
        im = Image.new("RGB", (W, H), bg)
        draw(spec, ImageDraw.Draw(im), fi / fps / L, bg)
        proc.stdin.write(im.tobytes())
    proc.stdin.close()
    proc.wait()

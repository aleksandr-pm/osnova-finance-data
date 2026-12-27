"""Ролики-сюжеты для Instagram @osnovatrade без диктора (27.12.2026, третья версия).

python scripts/trade_story.py build                          собрать bank/trade_stories.json (сюжеты и подписи)
python scripts/trade_story.py render <id> <файл.mp4> <папка с подложками>
python scripts/trade_story.py renderall <папка для mp4> <папка с подложками>

1080x1920, 30 кадров/с, 18 с:
  0-3 с     крючок на видео-подложке, крупный логотип; в первой строке бренд, который знают все
  3-6,2 с   «Кто это» или «Чем зарабатывает»: две-три строки фактов
  6,2-14,5  столбцы растут по одному; сверху полоса видео с заголовком
  14,5-18   вывод на бордовой плашке и строка Telegram
Два вида сюжетов:
  сделки фондов из bank/gurus.json (SEC 13F), только со знакомым брендом в главной роли;
  известные компании из companies/data и companies/posts.json (строка «чем зарабатывает» написана вручную, числа сверены с SEC).
Подложки: ветка trade-media/broll (Pixabay). Логотипы: assets/logos, am/research/cmclogos. ИИ в числах не участвует.
Кодирование: crf 20, maxrate 8M, profile high (при меньшем качестве Instagram отклонял загрузку).
"""
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
OUT = os.path.join(ROOT, "bank", "trade_stories.json")
W, H, FPS, DUR = 1080, 1920, 30, 18.0
BG, OX, INK, SUB, LINE, BAR, ROSE = "#F2EFEA", "#5C1A23", "#17171A", "#6B6462", "#DDD7CE", "#1E1B1C", "#E2B8A4"
M = 80
T_BIO, T_CHART, T_END = 3.0, 6.2, 14.5
STRIP = 560
_f, _l = {}, {}
LOGO = {"SpaceX": "SPCX", "Micron": "MU", "Oracle": "ORCL", "Alphabet": "GOOG", "Intel": "INTC", "NVIDIA": "NVDA", "Meta": "META",
        "Microsoft": "MSFT", "Apple": "AAPL", "Amazon": "AMZN", "Tesla": "TSLA", "Netflix": "NFLX", "Coca-Cola": "KO", "Nike": "NKE",
        "Uber": "UBER", "Walmart": "WMT", "IBM": "IBM", "Costco": "COST", "Mondelez": "MDLZ", "Bank of America": "BAC",
        "TSMC": "TSM", "Alibaba": "BABA", "Broadcom": "AVGO", "Visa": "V"}
# видео под крючок по главной компании; остальное из запасных
THEME = {"SpaceX": "tech", "Alphabet": "smartphone", "Intel": "chips", "NVIDIA": "chips", "AMD": "chips", "Micron": "chips", "Meta": "social",
         "Microsoft": "office", "Amazon": "warehouse", "Tesla": "evcar", "Netflix": "cinema", "Ferrari": "carplant", "Bank of America": "wallstreet",
         "Warner Bros Discovery": "cinema", "Apple": "smartphone", "Coca-Cola": "supermarket", "Nike": "running", "Uber": "city",
         "Walmart": "supermarket", "IBM": "datacenter", "Oracle": "datacenter", "Costco": "warehouse", "Mondelez": "supermarket",
         "Disney": "cinema", "Roblox": "smartphone", "Duolingo": "smartphone", "Mattel": "shop", "Domino's": "fastfood", "Monster": "supermarket",
         "Crocs": "shop", "WD-40": "factory", "Harley-Davidson": "carplant", "Spotify Technology": "smartphone", "Electronic Arts": "tech"}
SPARE_FULL = ["newyork", "wallstreet", "city", "dollars"]
SPARE_STRIP = ["stocks", "nyse", "dollars", "cash", "money"]
# известные компании: тикер, как назвать, как назвать в крючке
COMPANIES = [("AAPL", "Apple"), ("NVDA", "NVIDIA"), ("KO", "Coca-Cola"), ("TSLA", "Tesla"), ("NFLX", "Netflix"), ("MSFT", "Microsoft"),
             ("AMZN", "Amazon"), ("META", "Meta"), ("NKE", "Nike"), ("WDFC", "WD-40"), ("UBER", "Uber"), ("DIS", "Disney"), ("WMT", "Walmart"),
             ("MDLZ", "Mondelez"), ("RBLX", "Roblox"), ("INTC", "Intel"), ("DPZ", "Domino's"), ("MAT", "Mattel"), ("DUOL", "Duolingo"),
             ("COST", "Costco"), ("MNST", "Monster"), ("CROX", "Crocs"), ("HOG", "Harley-Davidson"), ("IBM", "IBM")]
CAPTION_TAIL = ("\n\nКого разобрать следующим? Пишите в комментариях.\n\nРынки и разборы каждый день: Telegram @osnovafin, ссылка в профиле.\n\n"
                "Источник: {src}. Не индивидуальная инвестиционная рекомендация.\n\n#инвестиции #акции #фондовыйрынок #бизнес #финансы")


def F(size, w=600):
    k = (size, w)
    if k not in _f:
        name = {400: "Rubik_400Regular", 500: "Rubik_500Medium", 600: "Rubik_600SemiBold", 700: "Rubik_700Bold"}[w]
        _f[k] = ImageFont.truetype(os.path.join(ROOT, "fonts", name + ".ttf"), size)
    return _f[k]


def ease(u):
    u = max(0.0, min(1.0, u))
    return 1 - (1 - u) ** 3


def wrap(d, s, f, maxw):
    out, cur = [], ""
    for w in s.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw:
            cur = t
        else:
            if cur:
                out.append(cur)
            cur = w
    return out + [cur]


def tile(name, size):
    """Светлая плитка с логотипом; нет логотипа: тёмная плитка с первыми буквами."""
    k = (name, size)
    if k in _l:
        return _l[k]
    im = Image.new("RGB", (size, size), BG)
    t = LOGO.get(name, name if name.isupper() else "")
    path = next((p for p in (os.path.join(ROOT, "assets", "logos", t + ".png"),
                             os.path.join(ROOT, "am", "research", "cmclogos", t + "_256.webp")) if t and os.path.exists(p)), None)
    if path:
        lg = Image.open(path).convert("RGBA")
        lg.thumbnail((int(size * 0.72), int(size * 0.72)))
        im.paste(lg, ((size - lg.width) // 2, (size - lg.height) // 2), lg)
    else:
        im = Image.new("RGB", (size, size), BAR)
        ini = "".join(w[0] for w in name.replace("-", " ").split()[:2]).upper()
        ImageDraw.Draw(im).text((size / 2, size / 2), ini, font=F(int(size * 0.4), 700), fill=BG, anchor="mm")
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
        return Image.frombytes("RGB", (self.w, self.h), self.p.stdout.read(self.w * self.h * 3))

    def close(self):
        self.p.kill()


def brandmark(d, fg, bg, y=128):
    d.ellipse([M, y - 18, M + 36, y + 18], fill=fg)
    d.ellipse([M + 9, y - 9, M + 27, y + 9], fill=bg)
    d.text((M + 54, y), "O S N O V A   T R A D E", font=F(24, 500), fill=fg, anchor="lm")


def money(v):
    a = abs(v)
    s = f"${a / 1e9:.1f} млрд".replace(".0 ", " ").replace(".", ",") if a >= 1e9 else f"${a / 1e6:.0f} млн"
    return ("−" if v < 0 else "") + s


def frame(st, t, full, strip):
    if t < T_CHART:  # крючок и факты на видео
        im = full.next()
        d = ImageDraw.Draw(im)
        brandmark(d, BG, INK)
        if t < T_BIO:
            a = ease(t / 0.5)
            im.paste(tile(st["hero"], 300), (M, int(430 - (1 - a) * 30)))
            y = 800
            for i, (line, big) in enumerate(st["hook"]):
                a = ease((t - 0.2 - 0.18 * i) / 0.5)
                f = F(108 if big else 70, 700 if big else 600)
                for ln in wrap(d, line, f, W - 2 * M):
                    if a > 0:
                        d.text((M, y + (1 - a) * 40), ln, font=f, fill=ROSE if big else BG)
                    y += f.size + 16
                y += 20
        else:
            d.text((M, 500), st["bio_title"], font=F(44, 500), fill=ROSE)
            y = 600
            for i, line in enumerate(st["bio"]):
                a = ease((t - T_BIO - 0.15 - 0.55 * i) / 0.5)
                for ln in wrap(d, line, F(62, 600), W - 2 * M):
                    if a > 0:
                        d.text((M + (1 - a) * 40, y), ln, font=F(62, 600), fill=BG)
                    y += 80
                y += 44
        return im
    im = Image.new("RGB", (W, H), BG)
    im.paste(strip.next(), (0, 0))
    d = ImageDraw.Draw(im)
    brandmark(d, BG, INK)
    y = 250
    for ln in wrap(d, st["title"], F(66, 700), W - 2 * M):
        d.text((M, y), ln, font=F(66, 700), fill=BG)
        y += 82
    d.text((M, y + 8), st["sub"], font=F(32, 400), fill="#D9D2C8")
    rows = st["rows"]
    top, bottom = STRIP + 70, 1440
    span = T_END - T_CHART - 2.0
    mx = max(abs(r[1]) for r in rows)
    if st["kind"] == "cols":  # колонки по годам
        cw = (W - 2 * M) / len(rows)
        base = bottom - 70
        for i, (name, v, _) in enumerate(rows):
            a = ease((t - T_CHART - 0.3 - i * span / len(rows)) / 1.0)
            x0, x1 = M + i * cw + cw * 0.16, M + (i + 1) * cw - cw * 0.16
            d.text(((x0 + x1) / 2, base + 26), name, font=F(40, 500), fill=SUB, anchor="mt")
            if a <= 0:
                continue
            h = (base - top - 80) * abs(v) / mx * a
            d.rectangle([x0, base - h, x1, base], fill=OX if i == len(rows) - 1 else BAR)
            lab = (f"${v * a / 1e9:.1f}".replace(".0", "").replace(".", ",") if mx >= 1e9 else f"${v * a / 1e6:.0f}")  # одна единица на весь график
            d.text(((x0 + x1) / 2, base - h - 16), lab, font=F(42, 700), fill=INK, anchor="mb")
        d.rectangle([M, base, W - M, base + 2], fill=LINE)
    else:  # строки с логотипами
        rh = (bottom - top) / len(rows)
        ts = 120
        for i, (name, v, tag) in enumerate(rows):
            a = ease((t - T_CHART - 0.3 - i * span / len(rows)) / 1.0)
            if a <= 0:
                continue
            yy = top + i * rh
            im.paste(tile(name, ts), (M, int(yy)))
            x = M + ts + 30
            d.text((x, yy + 2), name, font=F(42, 600), fill=INK)
            w = (W - x - M - 290) * abs(v) / mx * a
            d.rectangle([x, yy + 62, x + max(4, w), yy + 62 + 56], fill=OX if i == 0 else BAR)
            d.text((x + max(4, w) + 20, yy + 62 + 28), money(v * a), font=F(42, 700), fill=INK, anchor="lm")
            if tag:
                d.text((x, yy + 128), tag, font=F(28, 400), fill=SUB)
    a = ease((t - T_END) / 0.5)
    if a > 0:  # вывод на бордовой плашке
        d.rectangle([0, 1470, W * a, 1690], fill=OX)
        if a > 0.6:
            y = 1500
            for ln, big in st["end"]:
                f = F(54 if big else 38, 700 if big else 500)
                for part in wrap(d, ln, f, W - 2 * M):
                    d.text((M, y), part, font=f, fill=BG if big else ROSE)
                    y += f.size + 12
    d.text((M, 1730), "Источник: " + st["source"] + ".", font=F(26, 400), fill=SUB)
    d.text((M, 1768), "Не индивидуальная инвестиционная рекомендация.", font=F(26, 400), fill=SUB)
    d.text((M, 1830), "Рынки и разборы 24/7 · Telegram @osnovafin", font=F(34, 600), fill=OX)
    return im


# ───────── сюжеты ─────────

def cap(x):
    return x[0].upper() + x[1:]


def deal_stories():
    import build_deals as bd
    g = json.load(open(os.path.join(ROOT, "bank", "gurus.json"), encoding="utf-8"))
    funds, out = g["funds"], []
    for f in funds:
        buys = [c for c in f["buys"] if bd.ok(c)]
        sells = [c for c in f["sells"] if bd.ok(c)]
        if buys:
            buys = [c for c in buys if c["dv"] >= max(25e6, 0.03 * buys[0]["dv"])]
        desc, dshort = bd.DESC.get(f["name"], f"фонд {f['name']}"), bd.DESC_SHORT.get(f["name"], f"Фонд {f['name']}")
        bio = [x.strip().rstrip(".") for x in bd.BIO.get(f["name"], "").replace("Кто это: ", "").split(". ") if x.strip()]
        src = f"SEC, отчёт 13F на {bd.date_dot(f['period'])}"
        sub = f"{bd.quarter(f['period']).capitalize()}, отчёт SEC 13F"
        base = {"bio_title": "Кто это", "bio": bio, "sub": sub, "source": src, "kind": "bars"}
        end2 = (f"Портфель фонда {f['name']}: {money(f['total'])}", False)
        row = lambda c: (bd.short(c["name"]), c["dv"], bd.note(c))  # noqa: E731
        c = bd.best([x for x in buys if x["new"] or x["pct"] >= 100])
        if c and bd.short(c["name"]) in bd.KNOWN:
            nm = bd.short(c["name"])
            b = bd.brand(nm).split(" (")[0]
            rest = [x for x in buys if x is not c][:2] + sells[:2]
            if c["new"]:
                hook = [(b + ":", False), (money(c["dv"]), True), (f"{cap(desc)} впервые купил акции", False)]
                capt = f"{b}: {desc} впервые купил акции, сразу на {money(c['dv'])}."
            else:
                hook = [(b + ":", False), (f"ставка выросла {bd.times(c['pct'])}", True), (f"{cap(desc)} докупил акций на {money(c['dv'])}", False)]
                capt = f"{b}: {desc} увеличил ставку {bd.times(c['pct'])} за квартал. Докупил на {money(c['dv'])}."
            if rest:
                out.append({**base, "id": f"st_one_{f['cik']}", "hero": nm, "hook": hook, "title": "Что ещё он купил и продал за квартал",
                            "rows": [row(x) for x in rest], "end": [(f"{b}: {money(c['dv'])} за квартал", True), end2], "caption_head": capt})
        s = bd.best(sells)
        if s and bd.short(s["name"]) in bd.KNOWN and len(sells) >= 2:
            nm = bd.short(s["name"])
            b = bd.brand(nm).split(" (")[0]
            allout = s["closed"] or s["pct"] <= -99.5
            big = "проданы все акции" if allout else f"продано {abs(s['pct']):.0f}% пакета"
            out.append({**base, "id": f"st_exit_{f['cik']}", "hero": nm, "hook": [(b + ":", False), (big, True), (f"{cap(desc)}, на {money(abs(s['dv']))}", False)],
                        "title": "Что он продал за квартал", "rows": [row(x) for x in sells],
                        "end": [(f"{b}: {money(s['dv'])}", True), end2],
                        "caption_head": f"{b}: {desc} продал {'все акции' if allout else str(round(abs(s['pct']))) + '% пакета'}, на {money(abs(s['dv']))}."})
        if len(buys) >= 3 and bd.short(bd.best(buys)["name"]) in bd.KNOWN:
            lead = bd.best(buys)
            nm = bd.short(lead["name"])
            b = bd.brand(nm).split(" (")[0]
            tot = sum(x["dv"] for x in buys)
            out.append({**base, "id": f"st_buys_{f['cik']}", "hero": nm,
                        "hook": [(f"{b} и ещё {len(buys) - 1} компании:", False), (money(tot), True), (f"вложил за квартал {desc}", False)],
                        "title": "Куда он вложил деньги за квартал", "rows": [row(x) for x in sorted(buys, key=lambda x: x is not lead)],
                        "end": [(f"Всего за квартал: {money(tot)}", True), end2],
                        "caption_head": f"{b} и ещё {len(buys) - 1} компании: куда за квартал вложил {money(tot)} {desc}."})
    # одну бумагу продавали или покупали несколько фондов
    period = max(f["period"] for f in funds)
    for side, word, verb in (("sells", "продают", "продавал"), ("buys", "покупают", "покупал")):
        by = {}
        for f in funds:
            for c in f[side]:
                if bd.ok(c):
                    by.setdefault(bd.short(c["name"]), []).append((f, c))
        for nm, lst in by.items():
            if len(lst) < 3 or nm not in bd.KNOWN:
                continue
            lst = sorted(lst, key=lambda fc: -abs(fc[1]["dv"]))[:4]
            b = bd.brand(nm).split(" (")[0]
            holders = sum(1 for f in funds if any(bd.short(v) == nm for v in f["cusips"].values()))
            out.append({"kind": "bars", "id": f"st_cross_{side}_{nm.replace(' ', '_')}", "hero": nm,
                        "hook": [(f"Известные фонды США {word}", False), (b, True), (f"минимум {len(lst)} из {len(funds)} за один квартал", False)],
                        "bio_title": f"Кто {verb}", "bio": [cap(bd.DESC.get(f["name"], f["name"])) for f, _ in lst[:3]],
                        "title": f"Кто {verb} акции {b}", "sub": f"{bd.quarter(period).capitalize()}, отчёты SEC 13F",
                        "rows": [(bd.FUND_SHORT.get(f["name"], f["name"]), c["dv"], bd.note(c)) for f, c in lst],
                        "end": [(f"{b} всё ещё в {holders} портфелях из {len(funds)}", True), ("Считаем позиции от 1% портфеля", False)],
                        "source": f"SEC, отчёты 13F на {bd.date_dot(period)}",
                        "caption_head": f"{b}: акции {word} как минимум {len(lst)} из {len(funds)} известных фондов США за один квартал."})
    for s in out:
        rows = "\n".join(f"• {n}: {money(v)}" + (f" ({t})" if t else "") for n, v, t in s["rows"])
        s["caption"] = s.pop("caption_head") + "\n\n" + rows + CAPTION_TAIL.format(src=s["source"])
    return out


def company_stories():
    posts = {p.get("ticker"): p for p in json.load(open(os.path.join(ROOT, "companies", "posts.json"), encoding="utf-8"))}
    out = []
    for t, name in COMPANIES:
        path = os.path.join(ROOT, "companies", "data", t + ".json")
        if not os.path.exists(path) or t not in posts:
            continue
        d = json.load(open(path, encoding="utf-8"))
        years = sorted(d["revenue"])[-4:]
        rev, ni = d["revenue"], d["net_income"]
        if len(years) < 3 or any(y not in ni for y in years):
            continue
        y1, y0 = years[-1], years[0]
        descr = posts[t]["text"].split("\n")[0].strip().rstrip(".")
        gr = (rev[y1] / rev[y0] - 1) * 100
        per100 = ni[y1] / rev[y1] * 100
        if ni[y1] > 0:
            big, line3 = f"{money(ni[y1])} прибыли за год", f"Из каждых $100 выручки остаётся ${per100:.0f}"
        else:
            big, line3 = f"убыток {money(abs(ni[y1]))} за год", f"При выручке {money(rev[y1])}"
        head = f"{name}: {big}. {line3}."
        facts = [f"• Выручка за год: {money(rev[y1])}, за {len(years) - 1} года {'+' if gr >= 0 else '−'}{abs(gr):.0f}%",
                 f"• Чистая прибыль: {money(ni[y1])}" if ni[y1] > 0 else f"• Чистый убыток: {money(abs(ni[y1]))}"]
        if d.get("market_cap"):
            facts.append(f"• Капитализация: {money(d['market_cap'])}")
        out.append({"kind": "cols", "id": f"st_co_{t.lower()}", "hero": t, "hero_name": name,
                    "hook": [(name + ":", False), (big, True), (line3, False)],
                    "bio_title": f"Чем зарабатывает {name}", "bio": [x.strip().rstrip(".") for x in descr.split(". ")][:2] + [f"Выручка за год: {money(rev[y1])}"],
                    "title": f"Выручка {name} по годам", "sub": "Миллиарды долларов, финансовые годы компании" if rev[y1] >= 1e9 else "Миллионы долларов, финансовые годы компании",
                    "rows": [(y, rev[y], "") for y in years],
                    "end": [(f"За {len(years) - 1} года выручка {'выросла' if gr >= 0 else 'упала'} на {abs(gr):.0f}%", True),
                            (f"Чистая прибыль: {money(ni[y1])}" if ni[y1] > 0 else f"Чистый убыток: {money(abs(ni[y1]))}", False)],
                    "source": "Yahoo Finance, годовая отчётность, сверка с SEC",
                    "caption": head + "\n\n" + descr + ".\n\n" + "\n".join(facts) + CAPTION_TAIL.format(src="Yahoo Finance, годовая отчётность, сверка с SEC")})
    return out


def build():
    deals, cos = deal_stories(), company_stories()
    order = []  # сделки и компании по очереди
    while deals or cos:
        if cos:
            order.append(cos.pop(0))
        if deals:
            order.append(deals.pop(0))
    for i, s in enumerate(order):  # подложки: по теме главной компании, иначе запасные по кругу
        key = s.get("hero_name") or s["hero"]
        s["full"] = THEME.get(key, SPARE_FULL[i % len(SPARE_FULL)])
        s["strip"] = SPARE_STRIP[i % len(SPARE_STRIP)]
    json.dump(order, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for s in order:
        print(s["id"], "|", " ".join(x for x, _ in s["hook"]), "|", s["full"], s["strip"])
    print("сюжетов:", len(order))
    return 0


def render(st, out, broll):
    full = Video(os.path.join(broll, st["full"] + "_0.mp4"), W, H, 0.5)
    strip = Video(os.path.join(broll, st["strip"] + "_0.mp4"), W, STRIP, 0.36)
    music = os.path.join(ROOT, "assets", "music", "mixkit-driving-ambition-32.mp3")
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-stream_loop", "-1", "-i", music, "-t", str(DUR), "-filter:a", f"volume=0.18,afade=t=out:st={DUR - 1.2}:d=1.2",
           "-c:v", "libx264", "-preset", "veryfast", "-profile:v", "high", "-crf", "20", "-maxrate", "8M", "-bufsize", "16M", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(int(DUR * FPS)):
        p.stdin.write(frame(st, i / FPS, full, strip).tobytes())
    p.stdin.close()
    full.close()
    strip.close()
    return p.wait()


def main():
    mode = sys.argv[1]
    if mode == "build":
        return build()
    stories = json.load(open(OUT, encoding="utf-8"))
    if mode == "render":
        return render(next(s for s in stories if s["id"] == sys.argv[2]), sys.argv[3], sys.argv[4])
    if mode == "renderall":
        os.makedirs(sys.argv[2], exist_ok=True)
        for s in stories:
            out = os.path.join(sys.argv[2], s["id"] + ".mp4")
            if not os.path.exists(out):
                rc = render(s, out + ".tmp.mp4", sys.argv[3])
                if rc == 0:
                    os.replace(out + ".tmp.mp4", out)
                print(s["id"], "готов" if rc == 0 else "ошибка", flush=True)
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())

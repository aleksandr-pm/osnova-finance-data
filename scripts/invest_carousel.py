"""Карусель «Если бы вы вложили $10 000» для Instagram (05.12.2026).

По образцу datahabibi: обложка с крупным заголовком и выделенными суммами, дальше один слайд на одну мысль
(огромное число и простой график), последний слайд ведёт в Telegram. Данные: bank/invest.json (build_invest.py).

Слайды 1080x1350:
1. Обложка: «Если бы вы вложили $10 000 в … в … году, сегодня у вас было бы $X» и весь путь линией.
2. Доходность по календарным годам: столбцы вверх и вниз, крупно средняя доходность в год.
3. Худшая просадка: с какой суммы до какой упали вложения и сколько месяцев шло восстановление.
4. Те же $10 000 за тот же срок в S&P 500, золоте, биткоине, облигациях США.
5. Telegram @osnovafin.

Запуск: python scripts/invest_carousel.py [--dry-run] [--id inv_aapl_5y]
Ролики берут сначала 10 лет, карусели сначала 5 лет: один и тот же расчёт не выходит дважды подряд.
"""
import datetime as dt
import json
import math
import os
import re
import subprocess
import sys
import time

import requests
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reel  # noqa: E402  шрифт, цвета, логотипы
from reel import C, F, NB, fit, hexa, label, num1, tile, usd  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BANK = os.path.join(ROOT, "bank")
STATE = os.path.join(BANK, "state_carousel.json")
OUT_DIR = os.path.join(BANK, "carousel")
IG = "https://graph.facebook.com/v25.0"
W, H, LX = 1080, 1350, 72
MON_PREP = reel.MON_PREP
MON_NOM = reel.MON_NOM
MON_GEN = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]
ORDER = reel.INV_ORDER


def log(*a):
    print(*a, flush=True)


def ym_text(k, forms=MON_NOM):
    return f"{forms[int(k[5:]) - 1]} {k[:4]}"


def minus(s):
    return re.sub(r"-(?=\d)", "−", s)


def months_word(n):
    w = "месяц" if n % 10 == 1 and n % 100 != 11 else "месяца" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "месяцев"
    return f"{n}{NB}{w}"


# ---------- общие элементы ----------
def base(n, total):
    im = Image.new("RGBA", (W, H), C["bone"])
    d = ImageDraw.Draw(im)
    d.text((LX, 64), "OSNOVA FINANCE", font=F(24, 600), fill=C["smoke"])
    d.text((W - LX, 64), f"{n}/{total}", font=F(24, 500), fill=C["smoke"], anchor="ra")
    return im, d


def footer(d, text="Yahoo Finance, с учётом дивидендов и сплитов, без налогов и комиссий"):
    d.line([LX, H - 120, W - LX, H - 120], fill=C["line"], width=2)
    d.text((LX, H - 96), "Источник: " + text, font=fit(d, "Источник: " + text, 22, 400, W - 2 * LX), fill=C["smoke"])
    d.text((LX, H - 64), "Не индивидуальная инвестиционная рекомендация.", font=F(22, 400), fill=C["smoke"])


def swipe(d):
    """Значок «листайте» справа внизу: текст и шеврон, нарисованный линиями (в Rubik нет стрелки)."""
    x, y = W - LX, H - 168
    d.line([x - 22, y - 16, x, y, x - 22, y + 16], fill=C["graphite"], width=5, joint="curve")
    d.text((x - 40, y), "Листайте", font=F(30, 500), fill=C["graphite"], anchor="rm")


def line_chart(d, im, pts, box, amount, hl=None, tip_logo=None):
    """Линия стоимости вложения по месяцам. hl=(i0, i1): участок, который выделяется (просадка)."""
    x0, y0, x1, y1 = box
    n = len(pts) - 1
    vals = [v for _, v in pts]
    lo, hi = min(min(vals), amount), max(vals)
    pad = (hi - lo) * 0.06 or 1
    lo, hi = lo - pad, hi + pad

    def X(i):
        return x0 + (x1 - x0) * i / n

    def Y(v):
        return y1 - (y1 - y0) * (v - lo) / (hi - lo)
    d.line([x0, Y(amount), x1, Y(amount)], fill=C["line"], width=2)
    d.text((x0, Y(amount) - 8), usd(amount), font=F(22, 500), fill=C["smoke"], anchor="lb")
    y_first = int(pts[0][0][:4])
    step = max(1, round((len(pts) / 12) / 5))
    for i, (k, _) in enumerate(pts):
        if k[5:] == pts[0][0][5:] and (int(k[:4]) - y_first) % step == 0:
            d.text((min(max(X(i), x0 + 30), x1 - 30), y1 + 14), k[:4], font=F(22, 500), fill=C["smoke"], anchor="mt")
    line = [(X(i), Y(v)) for i, v in enumerate(vals)]
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(ov).polygon(line + [(x1, Y(amount)), (x0, Y(amount))], fill=hexa(C["graphite"], 0.14))
    im.alpha_composite(ov)
    d.line(line, fill=C["graphite"] if not hl else hexa(C["graphite"], 0.45), width=6, joint="curve")
    if hl:
        d.line(line[hl[0]:hl[1] + 1], fill=C["ink"], width=8, joint="curve")
        for i in hl:
            d.ellipse([X(i) - 10, Y(vals[i]) - 10, X(i) + 10, Y(vals[i]) + 10], fill=C["ink"])
    hx, hy = line[-1]
    if tip_logo:
        im.alpha_composite(tip_logo, (int(hx - tip_logo.width / 2), int(hy - tip_logo.height / 2)))
    else:
        d.ellipse([hx - 12, hy - 12, hx + 12, hy + 12], fill=C["graphite"])
    return X, Y


# ---------- слайды ----------
def s_cover(r, total):
    im, d = base(2, total)
    when = ym_text(r["start"], MON_PREP)
    cat = {"index": "ИНДЕКС", "metal": "МЕТАЛЛ", "crypto": "КРИПТА", "stock": "АКЦИИ", "bonds": "ОБЛИГАЦИИ"}.get(r["category"], "АКТИВ")
    label(d, (LX, 150), f"{cat} · {r['years']} ЛЕТ" + (" · С ДИВИДЕНДАМИ" if r["category"] in ("index", "stock") else ""), 26, C["smoke"])
    parts = [("Если бы вы вложили", False), (r["amount_text"], True), (f"в {r['acc']} в {when},", False),
             ("сегодня у вас было бы", False), (r["value_text"], True)]
    y = reel.hl_text(d, LX, 196, parts, 64, W - 2 * LX, line_h=84) + 30
    big = r["growth"].replace(NB, " ")
    d.text((LX, y), minus(big), font=F(92, 600), fill=C["graphite"])
    d.text((LX, y + 112), f"за {r['years']} лет, {ym_text(r['start'])} · {ym_text(r['end'])}", font=F(30, 400), fill=C["smoke"])
    logo = tile("company", r["name"], "", 72, 72) if r["category"] == "stock" else None
    line_chart(d, im, r["points"], (LX + 10, y + 210, W - LX - 40, H - 230), r["amount"], tip_logo=logo)
    swipe(d)
    footer(d)
    return im


def s_years(r, total):
    im, d = base(3, total)
    st = r["stats"]
    label(d, (LX, 150), "ДОХОДНОСТЬ ПО ГОДАМ", 26, C["smoke"])
    d.text((LX, 190), minus(f"{num1(st['cagr'])}%"), font=F(150, 600), fill=C["ink"])
    d.text((LX, 370), "в среднем в год с учётом сложного процента", font=F(34, 400), fill=C["smoke"])
    # календарные годы: доход за год по концу декабря (первый и последний годы неполные, они подписаны)
    pts = r["points"]
    ends = {}
    for k, v in pts:
        ends[int(k[:4])] = (k, v)
    years = sorted(ends)
    rows, prev = [], pts[0][1]
    for y_ in years:
        k, v = ends[y_]
        if y_ == years[0] and k == pts[0][0]:
            prev = v
            continue
        rows.append((y_, v / prev - 1, k[5:] != "12"))
        prev = v
    rows = rows[-10:]
    x0, x1, yt, yb = LX + 20, W - LX - 20, 470, H - 260
    mx = max(abs(p) for _, p, _ in rows) or 1
    zero = yt + (yb - yt) * (max(p for _, p, _ in rows) / (max(p for _, p, _ in rows) - min(0, min(p for _, p, _ in rows)) or 1))
    zero = min(max(zero, yt + 60), yb - 60)
    up_h, dn_h = zero - yt - 50, yb - zero - 50
    bw = (x1 - x0) / len(rows)
    d.line([x0, zero, x1, zero], fill=C["line"], width=2)
    for j, (y_, p, part) in enumerate(rows):
        cx = x0 + bw * (j + 0.5)
        h = (up_h if p >= 0 else dn_h) * abs(p) / mx
        top, bot = (zero - h, zero) if p >= 0 else (zero, zero + h)
        d.rectangle([cx - bw * 0.34, top, cx + bw * 0.34, bot], fill=C["graphite"] if not part else hexa(C["graphite"], 0.45))
        t = minus(("+" if p > 0 else "") + f"{p * 100:.0f}%")
        d.text((cx, top - 10 if p >= 0 else bot + 10), t, font=F(24 if len(rows) > 7 else 28, 600), fill=C["ink"], anchor="mb" if p >= 0 else "mt")
        d.text((cx, (zero + 12) if p >= 0 else (zero - 12)), str(y_)[2:] if len(rows) > 7 else str(y_), font=F(22, 500),
               fill=C["smoke"], anchor="mt" if p >= 0 else "mb")
    if any(part for _, _, part in rows):
        d.text((LX, H - 170), "Бледный столбец: неполный год, по последний месяц", font=F(24, 400), fill=C["smoke"])
    swipe(d)
    footer(d)
    return im


def s_drawdown(r, total):
    im, d = base(4, total)
    st = r["stats"]
    pts = r["points"]
    keys = [k for k, _ in pts]
    i0, i1 = keys.index(st["dd_from"]), keys.index(st["dd_to"])
    rec = next((i for i in range(i1, len(pts)) if pts[i][1] >= pts[i0][1]), None)
    label(d, (LX, 150), "ХУДШАЯ ПРОСАДКА ПО ПУТИ", 26, C["smoke"])
    d.text((LX, 190), minus(f"{num1(st['max_drawdown'])}%"), font=F(150, 600), fill=C["ink"])
    t1 = f"С {usd(st['dd_from_value'])} в {ym_text(st['dd_from'], MON_PREP)} до {usd(st['dd_to_value'])} в {ym_text(st['dd_to'], MON_PREP)}."
    t2 = (f"Обратно к {usd(st['dd_from_value'])} вложения вернулись через {months_word(rec - i1)} после дна."
          if rec else "К прежнему максимуму вложения пока не вернулись.")
    y = 380
    for t in (t1, t2):
        for ln in reel.wrap(d, t, F(34, 400), W - 2 * LX):
            d.text((LX, y), ln, font=F(34, 400), fill=C["ink"])
            y += 46
        y += 10
    line_chart(d, im, pts, (LX + 10, y + 40, W - LX - 40, H - 230), r["amount"], hl=(i0, i1))
    swipe(d)
    footer(d)
    return im


def s_compare(r, total):
    im, d = base(5, total)
    label(d, (LX, 150), f"ТЕ ЖЕ {r['amount_text'].replace(NB, ' ')} ЗА ТЕ ЖЕ {r['years']} ЛЕТ", 26, C["smoke"])
    rows = [(r["name"], r["value"], True)] + [(c["name"], c["value"], False) for c in r.get("compare", [])]
    rows.sort(key=lambda x: -x[1])
    best = rows[0]
    d.text((LX, 190), "Больше всего вырос" if best[1] > r["amount"] else "Меньше всего потерял", font=F(40, 400), fill=C["smoke"])
    d.text((LX, 240), best[0], font=fit(d, best[0], 96, 600, W - 2 * LX), fill=C["ink"])
    y0, row_h = 430, min(150, (H - 300 - 430) / len(rows))
    mx = max(v for _, v, _ in rows)
    log_scale = mx / max(1, min(v for _, v, _ in rows)) > 30  # биткоин в 46 раз: без логарифма остальные столбцы невидимы
    for j, (name, v, me) in enumerate(rows):
        y = y0 + j * row_h
        d.text((LX, y), name, font=F(32, 600 if me else 400), fill=C["ink"])
        w_max = W - 2 * LX - 230
        frac = (math.log10(max(v, 1)) / math.log10(mx)) if log_scale else v / mx
        d.rectangle([LX, y + 48, LX + max(6, w_max * frac), y + 48 + row_h * 0.38], fill=C["graphite"] if me else C["bar"])
        d.text((W - LX, y + 48 + row_h * 0.19), usd(v), font=F(34, 600), fill=C["ink"], anchor="rm")
    if log_scale:
        d.text((LX, H - 170), "Длина столбцов в логарифмической шкале", font=F(24, 400), fill=C["smoke"])
    swipe(d)
    footer(d)
    return im


def s_cta(total):
    reel.set_theme("dark")
    im, d = base(total, total)
    icon = reel.tg(160, C["bone"], C["graphite"])
    im.alpha_composite(icon, (LX, 260))
    y = 470
    for ln in ["Главное на рынках", "утром и вечером", "в 6 строк"]:
        d.text((LX, y), ln, font=F(78, 600), fill=C["ink"])
        y += 96
    d.rectangle([LX, y + 40, W - LX, y + 170], fill=C["graphite"])
    d.text((LX + 32, y + 105), "Telegram @osnovafin", font=F(60, 600), fill=C["bone"], anchor="lm")
    d.text((LX, y + 220), "Ссылка в профиле. Там же акции, крипта,", font=F(34, 400), fill=C["smoke"])
    d.text((LX, y + 266), "облигации и сделки инсайдеров за сутки.", font=F(34, 400), fill=C["smoke"])
    footer(d, "расчёты OSNOVA Finance по данным Yahoo Finance")
    reel.set_theme("light")
    return im


def photo(r):
    """05.12: фото для обложки с Pixabay по теме актива (тег проверяется). Нет ключа или фото: None."""
    key = os.environ.get("PIXABAY_KEY", "")
    q = r.get("photo") or ""
    if not key or not q:
        return None
    try:
        js = requests.get("https://pixabay.com/api/", params={"key": key, "q": q, "per_page": 30, "image_type": "photo",
                                                              "orientation": "vertical", "safesearch": "true"}, timeout=30).json()
        # 05.12: «wall street» дал граффити (совпал тег «wall»): теперь в тегах должны быть все слова запроса
        hits = [h for h in js.get("hits", []) if all(w in h.get("tags", "").lower() for w in q.lower().split())]
        if not hits:
            log("Фото: нет подходящего по запросу", q)
            return None
        h = max(hits[:10], key=lambda h: h.get("likes", 0))
        im = Image.open(__import__("io").BytesIO(requests.get(h["largeImageURL"], timeout=60).content)).convert("RGB")
        log("Фото:", h["pageURL"])
        sc = max(W / im.width, H / im.height)
        im = im.resize((int(im.width * sc) + 1, int(im.height * sc) + 1))
        x, y = (im.width - W) // 2, (im.height - H) // 2
        return im.crop((x, y, x + W, y + H))
    except Exception as e:  # noqa: BLE001
        log("Фото не скачалось:", repr(e)[:120])
        return None


def s_photo(r, total, ph):
    """Обложка на фото: красное затемнение, крупный вопрос с выделенной суммой, как в ролике."""
    reel.set_theme("dark")
    im = ph.convert("RGBA")
    im.alpha_composite(Image.new("RGBA", (W, H), hexa(C["bone"], 0.6)))
    d = ImageDraw.Draw(im)
    d.text((LX, 64), "OSNOVA FINANCE", font=F(24, 600), fill=C["ink"])
    d.text((W - LX, 64), f"1/{total}", font=F(24, 500), fill=C["ink"], anchor="ra")
    label(d, (LX, 470), f"{r['years']} ЛЕТ · {r['name'].upper()}", 26, C["ink"])
    y = reel.hl_text(d, LX, 520, [("Если бы вы вложили", False), (r["amount_text"], True), (f"в {r['acc']} {r['years']} лет назад,", False),
                                 ("сколько было бы сейчас?", False)], 76, W - 2 * LX, line_h=104)
    d.rectangle([LX, y + 30, LX + 300, y + 36], fill=C["graphite"])
    swipe(d)
    d.text((LX, H - 80), "Фото: Pixabay", font=F(22, 400), fill=C["ink"])
    reel.set_theme("light")
    return im


def render(r, out):
    # 05.12: белое с красным: слайды с графиками на светлом фоне, обложка на фото, последний слайд красный
    reel.set_theme("light")
    ph = photo(r)
    total = 6
    slides = ([s_photo(r, total, ph)] if ph else [Image.new("RGBA", (W, H))]) + [s_cover(r, total), s_years(r, total),
                                                                              s_drawdown(r, total), s_compare(r, total), s_cta(total)]
    if not ph:  # без фото обложкой служит слайд с графиком, нумерация от 2: такого не допускаем, перерисовываем
        total = 5
        slides = [s_cover(r, total), s_years(r, total), s_drawdown(r, total), s_compare(r, total), s_cta(total)]
        for i, sl in enumerate(slides[:-1]):
            dd = ImageDraw.Draw(sl)
            dd.rectangle([W - LX - 80, 60, W - LX, 92], fill=C["bone"])
            dd.text((W - LX, 64), f"{i + 1}/{total}", font=F(24, 500), fill=C["smoke"], anchor="ra")
    os.makedirs(out, exist_ok=True)
    paths = []
    for i, im in enumerate(slides, 1):
        p = os.path.join(out, f"{i}.jpg")
        im.convert("RGB").save(p, quality=92)
        paths.append(p)
    return paths


def caption(r):
    st = r["stats"]
    lines = [f"{r['hook_text']}: {r['growth']} за {r['years']} лет.",
             f"В среднем {num1(st['cagr'])}% в год. Худшая просадка по пути {num1(st['max_drawdown'])}%: "
             f"с {usd(st['dd_from_value'])} до {usd(st['dd_to_value'])}.",
             "Листайте: доходность по годам, просадка и сравнение с S&P 500, золотом, биткоином и облигациями."]
    if r.get("compare"):
        lines.append(f"Те же {r['amount_text']} за тот же срок:\n" + "\n".join(f"• {c['name']}: {c['text']}" for c in r["compare"]))
    lines += ["Прошлая доходность не гарантирует будущую. Расчёт без налогов и комиссий.",
              reel.CTA_TEXT.replace(", там же полная таблица этого выпуска", ""),
              f"Источник: {r['source_full']}. Расчёт с {r['start_text']} года по {ym_text(r['end'])} года. "
              "Не индивидуальная инвестиционная рекомендация.",
              "#инвестиции #акции #финансоваяграмотность #деньги #фондовыйрынок #сложныйпроцент #инфографика"]
    return minus("\n\n".join(lines).replace(NB, " "))


# ---------- выбор и публикация ----------
def load_state():
    return json.load(open(STATE, encoding="utf-8")) if os.path.exists(STATE) else {"posted": []}


def pick(st, reel_state):
    items = reel.load_invest()
    used = {p["id"] for p in st["posted"]} | {p["id"] for p in reel_state["posted"][-15:]}
    recent = {p["id"].rsplit("_", 1)[0] for p in st["posted"][-10:]}
    pool = [r for r in items if r["id"] not in used and r["id"].rsplit("_", 1)[0] not in recent and r.get("compare")]
    rank = {s: i for i, s in enumerate(ORDER)}
    yr = {5: 0, 10: 1, 3: 2}
    pool.sort(key=lambda r: (yr.get(r["years"], 3), rank.get(r["symbol"], 99)))
    return pool[0] if pool else None


def git_push(paths, msg):
    g = ["git", "-C", ROOT, "-c", "user.name=osnova-bot", "-c", "user.email=osnova-bot@users.noreply.github.com"]
    subprocess.run(g + ["add"] + paths, check=True)
    subprocess.run(g + ["commit", "-m", msg], check=True)
    for _ in range(3):
        if subprocess.run(g + ["pull", "--rebase", "origin", "main"]).returncode == 0 and subprocess.run(g + ["push"]).returncode == 0:
            break
        time.sleep(5)
    return subprocess.check_output(g + ["rev-parse", "HEAD"]).decode().strip()


def check(resp, what):
    js = resp.json()
    if resp.status_code != 200 or "error" in js:
        raise RuntimeError(f"{what}: HTTP {resp.status_code} {json.dumps(js.get('error', js), ensure_ascii=False)[:400]}")
    return js


def wait(token, cid):
    for _ in range(24):
        time.sleep(5)
        s = check(requests.get(f"{IG}/{cid}", params={"fields": "status_code", "access_token": token}, timeout=30), "статус")
        if s.get("status_code") == "FINISHED":
            return
        if s.get("status_code") == "ERROR":
            raise RuntimeError(f"Instagram: контейнер с ошибкой {s}")


def post(token, uid, urls, cap):
    kids = []
    for u in urls:
        k = check(requests.post(f"{IG}/{uid}/media", data={"image_url": u, "is_carousel_item": "true", "access_token": token}, timeout=60), "слайд")
        wait(token, k["id"])
        kids.append(k["id"])
    c = check(requests.post(f"{IG}/{uid}/media", data={"media_type": "CAROUSEL", "children": ",".join(kids), "caption": cap,
                                                        "access_token": token}, timeout=60), "карусель")
    wait(token, c["id"])
    return check(requests.post(f"{IG}/{uid}/media_publish", data={"creation_id": c["id"], "access_token": token}, timeout=60), "публикация")["id"]


def main():
    args = sys.argv[1:]
    dry = "--dry-run" in args
    if not dry and reel.ig_paused():
        log("Instagram на паузе")
        return 0
    st = load_state()
    want = args[args.index("--id") + 1] if "--id" in args else ""
    today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=4)).date()
    if not dry and not want and any(p.get("post") != "error" and (dt.datetime.fromisoformat(p["at"]) + dt.timedelta(hours=4)).date() == today
                                    for p in st["posted"]):
        log("Пропуск: карусель сегодня уже вышла")  # 06.12: запуск может прийти дважды (воркер и опоздавший cron)
        return 0
    r = next((x for x in reel.load_invest() if x["id"] == want), None) if want else pick(st, reel.load_state())
    if not r:
        log("Нет расчёта для карусели")
        return 1
    out = os.path.join(OUT_DIR, r["id"])
    paths = render(r, out)
    cap = caption(r)
    log(f"Карусель {r['id']}\n---\n{cap}\n---")
    token, uid = os.environ.get("IG_TOKEN", ""), os.environ.get("IG_USER_ID", "")
    if dry or not token or not uid:
        log("Публикации нет: " + ("dry-run" if dry else "нет токена"))
        if os.environ.get("GITHUB_ACTIONS"):  # слайды в репозиторий, чтобы их можно было открыть
            sha = git_push([os.path.relpath(p, ROOT) for p in paths], f"carousel: проба {r['id']} [skip ci]")
            repo = os.environ.get("GITHUB_REPOSITORY", "aleksandr-pm/osnova-finance-data")
            log("\n".join(f"https://raw.githubusercontent.com/{repo}/{sha}/{os.path.relpath(p, ROOT)}" for p in paths))
        return 0
    sha = git_push([os.path.relpath(p, ROOT) for p in paths], f"carousel: слайды {r['id']} [skip ci]")
    repo = os.environ.get("GITHUB_REPOSITORY", "aleksandr-pm/osnova-finance-data")
    urls = [f"https://raw.githubusercontent.com/{repo}/{sha}/{os.path.relpath(p, ROOT)}" for p in paths]
    time.sleep(10)
    try:
        pid = post(token, uid, urls, cap)
    except RuntimeError as e:
        log(f"Ошибка: {e}")
        st["posted"].append({"id": r["id"], "at": dt.datetime.now(dt.timezone.utc).isoformat(), "post": "error"})
        json.dump(st, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        git_push([os.path.relpath(STATE, ROOT)], "carousel: ошибка [skip ci]")
        raise
    st["posted"].append({"id": r["id"], "at": dt.datetime.now(dt.timezone.utc).isoformat(), "post": pid})
    json.dump(st, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    git_push([os.path.relpath(STATE, ROOT)], f"carousel: опубликовано {r['id']} [skip ci]")
    log(f"Опубликовано: {pid}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

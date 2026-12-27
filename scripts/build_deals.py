"""Сделки инвесторов для Threads @osnova_finance (27.12.2026): посты по образцу Eaves и stockstoearn.

Читает bank/gurus.json (его собирает scripts/build_gurus.py из отчётов SEC 13F), сети не требует.
Пишет bank/deals.json и карточки bank/cards_deals/<id>.jpg (1080x1350, палитра R, Rubik, логотип компании вместо портрета).

Типы постов:
  buys   «Крупнейшие покупки <кого> за квартал, всего $X» списком до 4 строк
  deal   одна покупка: позиция выросла в N раз или новая позиция
  exit   одна продажа: сократил или вышел полностью
  cross  одну бумагу продавали или покупали сразу несколько фондов

Первая строка поста это имя, действие и сумма. Оговорка про 13F уходит в первый ответ (scripts/publish_deals.py).
ИИ в числах не участвует: все числа из gurus.json.
"""
import json
import os
import sys
import time

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render import M, W, H, draw_hook, font, plane, ring, spaced  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "bank", "gurus.json")
OUT = os.path.join(ROOT, "bank", "deals.json")
CARDS = os.path.join(ROOT, "bank", "cards_deals")
LOGOS = os.path.join(ROOT, "assets", "logos")

BG, OX, INK, SUB, LINE, BAR, MUTE = "#F2EFEA", "#5C1A23", "#17171A", "#6B6462", "#DDD7CE", "#1E1B1C", "#B5ABA2"
T = {"hook": INK, "accent": OX}

# короткое привычное название бумаги и файл логотипа в assets/logos
SHORT = {"Space Exploration Techn": "SpaceX", "Micron Technology": "Micron", "Applied Matls": "Applied Materials",
         "Alphabet (Google)": "Alphabet", "Meta Platforms": "Meta", "Taiwan Semiconductor": "TSMC",
         "Advanced Micro Devices": "AMD", "Space Exploration Technologies": "SpaceX", "Tencent Music Entertainm": "Tencent Music",
         "Norfolk Southn": "Norfolk Southern", "Global Pmts": "Global Payments", "Jetblue Airways": "JetBlue"}
LOGO = {"SpaceX": "SPCX", "Micron": "MU", "Intel": "INTC", "Alphabet": "GOOG", "NVIDIA": "NVDA", "Amazon": "AMZN",
        "Meta": "META", "Microsoft": "MSFT", "Apple": "AAPL", "Tesla": "TSLA", "TSMC": "TSM", "Uber": "UBER",
        "Netflix": "NFLX", "Broadcom": "AVGO", "Alibaba": "BABA", "Coca-Cola": "KO", "Visa": "V", "Walmart": "WMT",
        "Costco": "COST", "Chevron": "CVX", "Boeing": "BA", "JPMorgan": "JPM", "DoorDash": "DASH", "Airbnb": "ABNB",
        "Starbucks": "SBUX", "Nike": "NKE", "Home Depot": "HD", "Eli Lilly": "LLY", "UnitedHealth": "UNH"}
# Кто это: одна строка устойчивых фактов о фонде и управляющем. Пишется вручную, без чисел, которые быстро устаревают.
BIO = {
    "Appaloosa": "Кто это: Дэвид Теппер основал Appaloosa в 1993 году после Goldman Sachs. Известен ставками на проблемные долги, владеет клубом НФЛ «Каролина Пантерз».",
    "Third Point": "Кто это: Дэн Лоэб основал Third Point в 1995 году. Инвестор-активист: покупает доли и публично требует перемен от руководства компаний.",
    "Himalaya Capital": "Кто это: Ли Лу управляет Himalaya Capital. Ему доверял свои деньги Чарли Мангер, партнёр Уоррена Баффета.",
    "Icahn": "Кто это: Карл Айкан, инвестор-активист. С 1980-х скупает доли в компаниях и добивается смены стратегии.",
    "ARK Investment": "Кто это: Кэти Вуд основала ARK Invest в 2014 году. Ставит на технологии: искусственный интеллект, роботов, биотех.",
    "Bridgewater": "Кто это: Bridgewater, один из крупнейших хедж-фондов мира. Его основал Рэй Далио в 1975 году.",
    "Soros Fund Management": "Кто это: фонд основал Джордж Сорос. Сейчас управляет деньгами его семьи и фондов «Открытое общество».",
    "Tiger Global": "Кто это: Tiger Global основал Чейз Коулман в 2001 году. Фонд известен ставками на технологические компании.",
    "Coatue": "Кто это: Coatue основал Филипп Лаффон в 1999 году. Фонд специализируется на технологических компаниях.",
    "Berkshire Hathaway": "Кто это: Berkshire Hathaway, компания Уоррена Баффета. С 2026 года ею руководит Грег Абель, Баффет умер 1 декабря 2026 года.",
}
QUARTER = {"03": "первый", "06": "второй", "09": "третий", "12": "четвёртый"}
MON = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]
# не берём по правилам проекта
BAN = ("reit", "realty", "real estate", "propert", "недвижим",
       "lennar", "horton", "pulte", "toll brothers", "nvr", "kb home", "taylor morrison", "meritage", " homes")
FUND_SHORT = {"Soros Fund Management": "Soros Fund", "Berkshire Hathaway": "Berkshire"}


def short(name):
    return SHORT.get(name, name)


def money(v, sign=False):
    a = abs(v)
    s = f"{a / 1e9:.1f} млрд".replace(".0 ", " ").replace(".", ",") if a >= 1e9 else f"{a / 1e6:.0f} млн"
    pre = ("+" if v > 0 else "−") if sign else ""
    return f"{pre}${s}"


def times(pct):
    """Рост числа акций в процентах → «в N раз» (только от двукратного)."""
    x = 1 + pct / 100
    return f"в {x:.0f} раз" if x >= 10 else "в " + f"{x:.1f}".replace(".", ",").replace(",0", "") + " раза"


def quarter(period):
    y, m, _ = period.split("-")
    return f"{QUARTER[m]} квартал {y}"


def date_ru(s):
    y, m, d = s.split("-")
    return f"{int(d)} {MON[int(m) - 1]} {y}"


def date_dot(s):
    y, m, d = s.split("-")
    return f"{d}.{m}.{y}"


def whose(f):
    """Родительный падеж: «Дэвида Теппера» или «фонда Bridgewater»."""
    return f["gen"] or f"фонда {f['name']}"


def subject(f):
    """Подлежащее мужского рода, чтобы глагол не зависел от пола управляющего."""
    return f"Фонд {f['name']} ({f['who']})" if f["who"] else f"Фонд {f['name']}"


def sub_line(f):
    return f"Фонд {f['name']} · {quarter(f['period'])}"


def note(c):
    if c["new"]:
        return "новая позиция"
    if c["closed"]:
        return "вышел полностью"
    if c["pct"] <= -99.5:
        return "продано почти всё"
    return f"{'+' if c['pct'] > 0 else '−'}{abs(c['pct']):.0f}% акций"


def ok(c):
    n = c["name"].lower()
    return c["name"] and not any(b in n for b in BAN) and not n.startswith("фонд")


# ───────── карточка ─────────

def logo_of(name):
    p = os.path.join(LOGOS, LOGO.get(name, "") + ".png")
    return p if os.path.exists(p) else None


def header(d, im, hero, compact=False):
    """Шапка: с логотипом компании бордовая панель, без него строка бренда на светлом. Возвращает y начала заголовка."""
    lp = logo_of(hero) if hero else None
    if not lp:
        ring(d, M + 16, 96, 16, OX, BG)
        spaced(d, M + 46, 85, "OSNOVA · СДЕЛКИ ИНВЕСТОРОВ", font(20, 500), OX, 3)
        return 170
    ph = 330 if compact else 430
    d.rectangle([0, 0, W, ph], fill=OX)
    ring(d, M + 16, 70, 16, BG, OX)
    spaced(d, M + 46, 59, "OSNOVA · СДЕЛКИ ИНВЕСТОРОВ", font(20, 500), BG, 3)
    s = 190 if compact else 270
    x0, y0 = (W - s) // 2, 112 if compact else 120
    d.rectangle([x0, y0, x0 + s, y0 + s], fill=BG)
    lg = Image.open(lp).convert("RGBA")
    lg.thumbnail((s - 56, s - 56))
    im.paste(lg, (x0 + (s - lg.width) // 2, y0 + (s - lg.height) // 2), lg)
    return ph + 46


def footer(d, source):
    foot = H - 150
    d.rectangle([M, foot, W - M, foot], fill=LINE)
    d.text((M, foot + 30), source, font=font(22), fill=SUB)
    d.text((M, foot + 92), "Рынки и данные 24/7 в Telegram @osnovafin", font=font(30, 600), fill=OX, anchor="lm")
    plane(d, W - M - 52, foot + 92, 52, OX, BG)
    return foot


def bars(d, y, foot, rows, lead=None):
    """rows: (название, сумма со знаком, подпись). Покупки тёмные, продажи приглушённые, ведущая строка бордовая."""
    mx = max(abs(v) for _, v, _ in rows)
    rh = max(84, min(104, (foot - 30 - y) / len(rows)))
    mid, span = M + 360, W - M - (M + 360) - 200
    for name, v, tag in rows:
        nm = name if len(name) <= 21 else name[:20] + "…"
        d.text((M, y + rh / 2), nm, font=font(30, 500), fill=INK, anchor="lm")
        w = max(6, span * abs(v) / mx)
        d.rectangle([mid, y + rh * 0.24, mid + w, y + rh * 0.76], fill=OX if name == lead else BAR if v > 0 else MUTE)
        ty = y + rh / 2 - (14 if tag else 0)
        d.text((mid + w + 16, ty), money(v, sign=any(r[1] < 0 for r in rows)), font=font(28, 600), fill=INK, anchor="lm")
        if tag:
            d.text((mid + w + 16, ty + 32), tag, font=font(20), fill=SUB, anchor="lm")
        y += rh


def card(pid, hook, sub, rows, source, hero=None, facts=None, rows_title=None):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    y = header(d, im, hero, compact=bool(facts))
    y = draw_hook(d, y, hook, T)
    d.text((M, y + 10), sub, font=font(28), fill=SUB)
    y += 84
    foot = footer(d, source)
    if facts:
        cw = (W - 2 * M) / len(facts)
        for i, (val, lab) in enumerate(facts):
            d.text((M + cw * i, y), val, font=font(46, 600), fill=INK)
            d.text((M + cw * i, y + 62), lab, font=font(24), fill=SUB)
        y += 122
    if rows:
        if rows_title:
            d.rectangle([M, y, W - M, y], fill=LINE)
            d.text((M, y + 24), rows_title, font=font(28, 500), fill=INK)
            y += 80
        bars(d, y, foot, rows, lead=hero)
    os.makedirs(CARDS, exist_ok=True)
    im.save(os.path.join(CARDS, pid + ".jpg"), quality=90)
    return f"cards_deals/{pid}.jpg"


# ───────── посты ─────────

def build(funds):
    out = {"buys": [], "deal": [], "exit": [], "cross": []}
    for f in funds:
        src = f"Источник: SEC, отчёт 13F на {date_dot(f['period'])} · портфель {money(f['total'])}"
        tail = f"SEC, отчёт 13F на {date_ru(f['period'])}."
        buys = [c for c in f["buys"] if ok(c)]
        sells = [c for c in f["sells"] if ok(c)]
        if buys:  # покупка в десятки раз меньше первой в списке «крупнейших» выглядит ошибкой
            buys = [c for c in buys if c["dv"] >= max(25e6, 0.03 * buys[0]["dv"])]
        key = f"{f['cik']}_{f['period']}"

        if len(buys) >= 2:
            tot = sum(c["dv"] for c in buys)
            n = {2: "Две", 3: "Три", 4: "Четыре"}[len(buys)]
            head = f"{n} крупнейшие покупки {whose(f)} за квартал, всего {money(tot)}:"
            lines = [f"{i}. {short(c['name'])}: {money(c['dv'])}" + (" (новая позиция)" if c["new"] else "") for i, c in enumerate(buys, 1)]
            hero = short(buys[0]["name"])
            pid = f"deal_buys_{key}"
            out["buys"].append({"id": pid, "kind": "buys", "fund": f["name"], "text": "\n".join([head] + lines) + "\n\n" + tail,
                                "card": card(pid, [(f"Крупнейшие покупки {whose(f)}:", False), (f"{money(tot)} за квартал", True)],
                                             sub_line(f), [(short(c["name"]), c["dv"], "новая позиция" if c["new"] else "") for c in buys], src, hero=hero),
                                "link": f["link"]})

        # одна покупка: сначала рост позиции от двукратного, иначе крупнейшая новая позиция
        grown = sorted([c for c in buys if not c["new"] and c["pct"] >= 100], key=lambda c: -c["pct"])
        fresh = sorted([c for c in buys if c["new"]], key=lambda c: -c["dv"])
        c = (grown or fresh or [None])[0]
        if c:
            nm = short(c["name"])
            pid = f"deal_one_{key}"
            if c["new"]:
                head = f"{subject(f)} открыл новую позицию в {nm}: {money(c['dv'])}."
                hook = [(f"Новая позиция {whose(f)}:", False), (f"{nm}, {money(c['dv'])}", True)]
                facts = [(money(c["dv"]), "куплено за квартал"), (f"{c['dv'] / f['total'] * 100:.1f}%".replace(".", ","), "доля в портфеле")]
            else:
                head = f"Позиция {whose(f)} в {nm} выросла {times(c['pct'])} за квартал. Докуплено на {money(c['dv'])}."
                hook = [(f"Позиция {whose(f)} в {nm} выросла", False), (times(c["pct"]), True)]
                facts = [(money(c["dv"], sign=True), "докуплено за квартал"), (f"+{c['pct']:,.0f}%".replace(",", " "), "число акций")]
            rest = [x for x in buys if x is not c][:1] + sells[:2]
            extra = ""
            if sells:
                s = sells[0]
                extra = f"\nКрупнейшая продажа: {short(s['name'])}, {money(s['dv'], sign=True)} ({note(s)})."
            out["deal"].append({"id": pid, "kind": "deal", "fund": f["name"], "text": head + extra + "\n\n" + tail,
                                "card": card(pid, hook, sub_line(f), [(short(x["name"]), x["dv"], note(x)) for x in rest], src, hero=nm,
                                             facts=facts, rows_title="Остальные сделки квартала" if rest else None),
                                "link": f["link"]})

        if sells:
            s = sells[0]
            nm = short(s["name"])
            pid = f"deal_exit_{key}"
            if s["closed"]:
                head = f"{subject(f)} полностью вышел из {nm}: продано на {money(s['dv'])}."
                hook = [(f"{subject(f).split(' (')[0]} вышел из {nm}:", False), (money(s["dv"], sign=True), True)]
            else:
                head = f"{subject(f)} сократил позицию в {nm} на {abs(s['pct']):.0f}%: продано на {money(s['dv'])}."
                hook = [(f"{subject(f).split(' (')[0]} сократил {nm}", False), (f"на {abs(s['pct']):.0f}%", True)]
            lines = [f"• {short(x['name'])}: {money(x['dv'], sign=True)} ({note(x)})" for x in sells[1:4]]
            body = ("\nДругие продажи квартала:\n" + "\n".join(lines)) if lines else ""
            out["exit"].append({"id": pid, "kind": "exit", "fund": f["name"], "text": head + body + "\n\n" + tail,
                                "card": card(pid, hook, sub_line(f), [(short(x["name"]), x["dv"], note(x)) for x in sells], src, hero=nm),
                                "link": f["link"]})

    # одну бумагу продавали или покупали сразу несколько фондов
    period = max(f["period"] for f in funds)
    for side, word, verb in (("sells", "продавали", "Продавали"), ("buys", "покупали", "Покупали")):
        by = {}
        for f in funds:
            for c in f[side]:
                if ok(c):
                    by.setdefault(short(c["name"]), []).append((f, c))
        for nm, lst in sorted(by.items(), key=lambda kv: -len(kv[1])):
            if len(lst) < 3:
                continue
            lst = sorted(lst, key=lambda fc: fc[1]["dv"] if side == "sells" else -fc[1]["dv"])
            holders = sum(1 for f in funds if any(short(v) == nm for v in f["cusips"].values()))
            # в gurus.json у фонда только 4 крупнейшие покупки и продажи, поэтому счёт это нижняя граница
            num = {3: "три крупных фонда", 4: "четыре крупных фонда"}.get(len(lst), f"{len(lst)} крупных фондов")
            head = f"Как минимум {num} из {len(funds)} {word} {nm} в одном квартале."
            lines = [f"• {f['name']}: {money(c['dv'], sign=True)} ({note(c)})" for f, c in lst[:5]]
            last = f"\n{nm} остаётся в {holders} портфелях из {len(funds)} с долей от 1%." if holders else ""
            pid = f"deal_cross_{side}_{nm.replace(' ', '_')}_{period}"
            out["cross"].append({"id": pid, "kind": "cross", "fund": "", "text": head + "\n" + "\n".join(lines) + last + f"\n\nSEC, отчёты 13F на {date_ru(period)}.",
                                 "card": card(pid, [(f"{verb} {nm}:", False), (f"минимум {len(lst)} из {len(funds)} фондов", True)],
                                              f"Крупные фонды · {quarter(period)}", [(FUND_SHORT.get(f["name"], f["name"]), c["dv"], note(c)) for f, c in lst[:6]],
                                              f"Источник: SEC, отчёты 13F на {date_dot(period)}", hero=nm),
                                 "link": ""})

    # строка «кто это» перед источником; если пост не влезает в 500 знаков, убираем строки списка с конца
    for kind in ("buys", "deal", "exit"):
        for p in out[kind]:
            bio = BIO.get(p["fund"])
            if not bio:
                continue
            body, tail = p["text"].rsplit("\n\n", 1)
            lines = body.split("\n")
            while len("\n".join(lines) + "\n\n" + bio + "\n\n" + tail) > 500 and len(lines) > 2:
                lines.pop()
            p["text"] = "\n".join(lines) + "\n\n" + bio + "\n\n" + tail
    # очередь: типы по кругу, чтобы два одинаковых не шли подряд и один фонд не повторялся рядом
    # сдвиги по списку фондов, чтобы посты одного фонда не шли подряд
    def rot(lst, k):
        k = k % len(lst) if lst else 0
        return lst[k:] + lst[:k]
    order, pools = [], [rot(out["buys"], 1), out["cross"], rot(out["deal"], 5), rot(out["exit"], 8)]
    while any(pools):
        for p in pools:
            if p:
                order.append(p.pop(0))
    return order


def main():
    g = json.load(open(SRC, encoding="utf-8"))
    posts = build(g["funds"])
    bad = [p["id"] for p in posts if len(p["text"]) > 500]
    if bad:
        print("длиннее 500 знаков:", bad)
        return 1
    json.dump({"built": time.strftime("%Y-%m-%d"), "source": "bank/gurus.json от " + g["built"], "posts": posts},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for p in posts:
        print("---", p["id"], len(p["text"]), "\n" + p["text"])
    print("постов:", len(posts))
    return 0


if __name__ == "__main__":
    sys.exit(main())

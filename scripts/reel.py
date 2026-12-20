"""Reels для Instagram: рейтинг из банка → ролик 1080×1920 с музыкой → публикация.

python scripts/reel.py                 собрать следующий ролик и опубликовать
python scripts/reel.py --dry-run       только собрать ролик (reel.mp4) и показать подпись
python scripts/reel.py --id <id>       взять конкретный рейтинг
python scripts/reel.py --theme dark    принудительно тёмная тема

Данные: bank/rankings.json (Всемирный банк, ФАО) и bank/rankings_markets.json
(companiesmarketcap.com, Forbes Real-Time). Музыка: assets/music.
Ключи: IG_TOKEN, IG_USER_ID (секреты GitHub). Состояние: bank/state_reels.json.
"""
import csv
import datetime as dt
import functools
import glob
import html
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time

import requests
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from publish import IG, check, ig_user_id, tag  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BANK = os.path.join(ROOT, "bank")
ASSETS = os.path.join(ROOT, "assets")
STATE = os.path.join(BANK, "state_reels.json")
REPEAT_DAYS = 90

W, H, FPS = 1080, 1920, 30
LX = 72
NB = " "
LIGHT = dict(bone="#F2EFEA", graphite="#5C1A23", ink="#1E1B1C", smoke="#6B6462",
             line="#DDD7CE", bar="#C9C1B6", blush="#D3B9B6")
DARK = dict(bone="#5C1A23", graphite="#F2EFEA", ink="#EFE4E0", smoke="#AC8C8A",
            line="#7E3A44", bar="#7E3A44", blush="#5C1A23")
C = dict(LIGHT)
CONTENT_BOTTOM, SRC_Y, CTA_Y = 1286, 1300, 1366


def log(*a):
    print(*a, flush=True)


# ---------- шрифты и мелочи ----------
_fc = {}


def F(size, w):
    if (size, w) not in _fc:
        f = ImageFont.truetype(os.path.join(ASSETS, "Rubik.ttf"), size)
        f.set_variation_by_axes([w])
        _fc[(size, w)] = f
    return _fc[(size, w)]


def hexa(h, a=1.0):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (int(255 * max(0, min(1, a))),)


def ease(u):
    u = max(0, min(1, u))
    return 1 - (1 - u) ** 3


def fade(t, a):
    if a >= 1:
        return t
    t = t.copy()
    t.putalpha(t.getchannel("A").point(lambda p: int(p * max(0, a))))
    return t


def num1(v):
    t = f"{v:.1f}".replace(".", ",")
    return t[:-2] if t.endswith(",0") else t


def times(r):
    """«в 2,4 раза», «в 5 раз», «в 22 раза»."""
    if r < 10:
        s = num1(r)
        if "," in s:
            return f"в{NB}{s}{NB}раза"
        n = int(s)
    else:
        n = int(round(r))
    w = "раза" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "раз"
    return f"в{NB}{n}{NB}{w}"


def fmt(v, unit):
    """Сумма для итоговой плашки в том же формате, что и тексты банка."""
    def k(x):
        return f"{x:,.1f}".replace(",", " ").replace(".", ",").replace(",0", "").replace(" ", NB)
    if unit == "usd":
        for d, s in ((1e12, "трлн"), (1e9, "млрд"), (1e6, "млн")):
            if v >= d:
                return f"${k(v / d)}{NB}{s}"
        return f"${k(v)}"
    if unit == "t":
        if v >= 1e6:
            return f"{k(v / 1e6)}{NB}млн т"
        return f"{k(v / 1e3)}{NB}тыс. т"
    if unit == "usd_pc":
        return f"${k(v)}"
    if unit == "num":
        if v >= 1e9:
            return f"{k(v / 1e9)}{NB}млрд чел."
        if v >= 1e6:
            return f"{k(v / 1e6)}{NB}млн чел."
        return f"{k(v / 1e3)}{NB}тыс. чел."
    return k(v)


def wrap(d, s, f, maxw):
    words, lines, cur = s.split(), [], ""
    for w_ in words:
        t = (cur + " " + w_).strip()
        if d.textlength(t, font=f) > maxw and cur:
            lines.append(cur)
            cur = w_
        else:
            cur = t
    lines.append(cur)
    return lines


def fit(d, s, size, w, maxw, minsize=18):
    while size > minsize and d.textlength(s, font=F(size, w)) > maxw:
        size -= 2
    return F(size, w)


def label(d, xy, s, size, color, track=4):
    f = F(size, 500)
    x, y = xy
    for ch in s:
        d.text((x, y), ch, font=f, fill=color)
        x += d.textlength(ch, font=f) + track


# ---------- иконки ----------
def ring(px, color):
    s = px * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c, ro, ri = s / 2, s * .46, s * .30
    d.ellipse([c - ro, c - ro, c + ro, c + ro], fill=color)
    d.ellipse([c - ri, c - ri, c + ri, c + ri], fill=(0, 0, 0, 0))
    return im.resize((px, px), Image.LANCZOS)


def tg(px, color, bg):
    s = px * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([0, 0, s - 1, s - 1], fill=color)
    u = s / 100
    d.polygon([(x * u, y * u) for x, y in [(22, 49), (74, 28), (66, 71), (49, 59), (40, 67), (41, 56), (63, 37), (36, 54)]], fill=bg)
    d.polygon([(x * u, y * u) for x, y in [(36, 54), (63, 37), (41, 56), (40, 67)]], fill=color)
    d.polygon([(x * u, y * u) for x, y in [(36, 54), (41, 56), (40, 67)]], fill=bg)
    return im.resize((px, px), Image.LANCZOS)


ICON = {}


def set_theme(name):
    C.update(DARK if name == "dark" else LIGHT)
    C["seg"] = (["#F2EFEA", "#E2B8A4", "#C08A80", "#A2646C", "#D3B9B6"] if name == "dark"
                else ["#17171A", "#5C1A23", "#A9786A", "#6B6462", "#C9C1B6"])
    C["rest"] = "#7E3A44" if name == "dark" else "#DDD7CE"
    ICON.update(ring=ring(48, C["graphite"]), tg_m=tg(60, C["bone"], C["graphite"]),
                tg_cta=tg(72, C["bone"], C["graphite"]), tg_huge=tg(220, C["bone"], C["graphite"]),
                tg_end=tg(96, C["bone"], C["graphite"]), ring_cta=ring(72, C["bone"]))
    flag.cache_clear()
    tile.cache_clear()


# ---------- флаги, логотипы, монограммы ----------
RU_COUNTRY = {"US": "США", "KR": "Южная Корея", "HK": "Гонконг", "MO": "Макао", "AE": "ОАЭ",
              "GB": "Великобритания", "CZ": "Чехия", "CD": "ДР Конго", "TW": "Тайвань"}


def country_ru(iso2):
    if iso2 in RU_COUNTRY:
        return RU_COUNTRY[iso2]
    try:
        from babel import Locale
        return Locale("ru").territories.get(iso2, iso2)
    except Exception:  # noqa: BLE001
        return iso2


@functools.lru_cache(maxsize=None)
def flag(iso2, h):
    p = os.path.join(ASSETS, "flags", f"{iso2}.png")
    w = int(h * 4 / 3)
    out = Image.new("RGBA", (w + 4, h + 4), hexa(C["line"]))
    if os.path.exists(p):
        out.alpha_composite(Image.open(p).convert("RGBA").resize((w, h), Image.LANCZOS), (2, 2))
    return out


SYMBOLS = None


def symbol(name):
    global SYMBOLS
    if SYMBOLS is None:
        SYMBOLS = {}
        for p in sorted(glob.glob(os.path.join(BANK, "raw_markets", "cmc_*.csv"))):
            try:
                with open(p, encoding="utf-8") as f:
                    for row in csv.DictReader(f):
                        SYMBOLS.setdefault(row["Name"].strip(), row["Symbol"].strip())
            except Exception:  # noqa: BLE001
                pass
        # 05.12: имена из банка «Если бы вы вложили», которых нет в выгрузках companiesmarketcap под этим названием
        for k_, v_ in {"Alphabet": "GOOG", "Meta": "META", "McDonald's": "MCD", "Disney": "DIS"}.items():
            SYMBOLS.setdefault(k_, v_)
    return SYMBOLS.get(name)


LOGO_LOG = []


def logo_img(name):
    """Логотип компании: кэш assets/logos, иначе companiesmarketcap.com."""
    sym = symbol(name)
    if not sym:
        return None
    key = "".join(ch for ch in sym if ch.isalnum() or ch in ".-_")
    p = os.path.join(ASSETS, "logos", f"{key}.png")
    if not os.path.exists(p):
        try:
            r = requests.get(f"https://companiesmarketcap.com/img/company-logos/256/{sym}.webp", timeout=20,
                             headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                                                    "(KHTML, like Gecko) Chrome/126 Safari/537.36"})
            if r.status_code != 200 or len(r.content) < 200:
                LOGO_LOG.append(f"{name}: HTTP {r.status_code}")
                return None
            im = Image.open(io.BytesIO(r.content)).convert("RGBA")
            os.makedirs(os.path.dirname(p), exist_ok=True)
            im.save(p)
        except Exception as e:  # noqa: BLE001
            LOGO_LOG.append(f"{name}: {e}")
            return None
    return Image.open(p).convert("RGBA")


def on_white(im, w, h, pad):
    """Логотип на белой плашке; белые логотипы перекрашиваются в графит."""
    bb = im.getbbox()
    im = im.crop(bb) if bb else im
    px = im.load()
    tot = ws = 0
    for y in range(0, im.height, 2):
        for x in range(0, im.width, 2):
            r, g, b, a = px[x, y]
            if a > 128:
                tot += 1
                ws += min(r, g, b) > 225
    if tot and ws / tot > 0.3:
        for y in range(im.height):
            for x in range(im.width):
                r, g, b, a = px[x, y]
                if a and min(r, g, b) > 200:
                    px[x, y] = (23, 23, 26, a)
    t = Image.new("RGBA", (w, h), "#FFFFFF")
    im.thumbnail((w - 2 * pad, h - pad), Image.LANCZOS)
    t.alpha_composite(im, ((w - im.width) // 2, (h - im.height) // 2))
    return t


def initials(name):
    parts = [p for p in name.replace("&", " ").split() if p[:1].isalpha()]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:2].upper()
    stop = {"с", "семьёй", "family", "and", "и"}
    parts = [p for p in parts if p.lower() not in stop] or parts
    return (parts[0][0] + parts[-1][0]).upper() if len(parts) > 1 else parts[0][:2].upper()


@functools.lru_cache(maxsize=None)
def tile(kind, name, iso2, w, h):
    """Визуальный знак строки: флаг страны, логотип компании, монограмма человека."""
    if kind == "country":
        fh = h - 4
        fl = flag(iso2, fh)
        t = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        t.alpha_composite(fl, (0, (h - fl.height) // 2))
        return t
    if kind == "company":
        im = logo_img(name)
        if im is not None:
            return on_white(im, w, h, max(4, h // 6))
        t = Image.new("RGBA", (w, h), "#FFFFFF")
        d = ImageDraw.Draw(t)
        f = fit(d, name, int(h * 0.42), 600, w - h // 3, 8)
        d.text((w / 2, h / 2), name, font=f, fill="#17171A", anchor="mm")
        return t
    s = min(w, h) * 4
    t = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(t)
    d.ellipse([0, 0, s - 1, s - 1], fill=C["graphite"])
    d.text((s / 2, s / 2), initials(name), font=F(int(s * 0.38), 600), fill=C["bone"], anchor="mm")
    t = t.resize((min(w, h), min(w, h)), Image.LANCZOS)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.alpha_composite(t, (0, (h - t.height) // 2))
    return out


# ---------- данные ----------
DONE_BY_HAND = [  # уже вышли роликами вручную до запуска автоматики
    "mkt_sector_semis", "mkt_sector_pharma", "mkt_sector_airlines", "mkt_sector_banks", "mkt_sector_auto",
    "mkt_world_cap", "mkt_world_rev", "mkt_world_earn", "mkt_world_emp", "bil_world", "bil_country_ru",
    "wdi_fi_res_totl_cd_desc", "wdi_sl_uem_totl_zs_asc", "wdi_ny_gdp_mktp_cd_desc", "cis_fp_cpi_totl_zg",
]
BANNED = ("недвиж", "real estate", "realestate")
BAD_DATA = {  # ошибки или дубли в источнике
    "mkt_world_div",       # доходности 20%+ у Apple и др.: в выгрузке не дивиденды
    "mkt_sector_ai",       # совпадает с технологическими компаниями
    "mkt_sector_gaming",   # Microsoft целиком на первом месте
}


def load_rankings():
    out = []
    for fn in ("rankings_stocks.json", "rankings_markets.json", "rankings.json"):
        p = os.path.join(BANK, fn)
        if not os.path.exists(p):
            continue
        with open(p, encoding="utf-8") as f:
            for r in json.load(f):
                t = r.get("type", "bars")
                if t not in ("bars", "line", "donut"):
                    continue
                if t == "line" and len(r.get("series", [])) < (2 if r.get("duel") else 3):
                    continue
                if t != "line" and len(r.get("top", [])) < 5:
                    continue
                if r["id"] in BAD_DATA or any(b in (r["id"] + r["title"]).lower() for b in BANNED):
                    continue
                for x in r.get("top", []) + r.get("top10", []) + r.get("series", []) + r.get("series_all", []):
                    x["name"] = html.unescape(x["name"])
                r["fmt"] = t
                out.append(r)
    return out


def kind_of(r):
    return {"companies": "company", "stocks": "company", "billionaires": "person"}.get(r["block"], "country")


def is_asc(r):
    v = [x["value"] for x in r["top"]]
    return r["id"].endswith("_asc") or v[0] < v[-1]


def load_state():
    if os.path.exists(STATE):
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    t = dt.datetime.now(dt.timezone.utc).isoformat()
    return {"posted": [{"id": i, "block": "manual", "at": t, "post": "manual"} for i in DONE_BY_HAND]}


def save_state(st):
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)


# 14.11: по просмотрам YouTube 7-14.11 рейтинги отраслей компаний 42-68 просмотров (страховщики, ритейл, нефтегаз),
# а СНГ, сырьё, экономика стран, резервы и миллиардеры 950-1300. Компании из Reels убраны, СНГ чаще всех.
ORDER = ["cis", "agro", "economy", "billionaires", "cis", "money", "agro", "economy"]
SKIP_BLOCKS = {"companies"}
CIS_NAMES = {"Россия", "Казахстан", "Узбекистан", "Беларусь", "Азербайджан", "Армения", "Грузия", "Киргизия",
             "Кыргызстан", "Таджикистан", "Туркменистан", "Молдова", "Литва", "Латвия", "Эстония"}


def cis_hit(r):
    """Есть ли в ролике страна бывшего СССР: такие ролики набирали больше просмотров."""
    names = {x.get("name") for x in r.get("series_all", []) + r.get("series", []) + r.get("top", [])}
    return bool(names & CIS_NAMES) or r["block"] == "cis"
FORMATS = ["line", "columns", "race", "bignum", "slope", "line", "table", "radial", "donutyr", "line", "compare", "donut"]  # 14.11: линии и гонки главные, рейтинги-полосы Instagram отклоняет


def compare_k(r):
    """Сколько следующих мест №1 перекрывает в одиночку (для ролика-сравнения)."""
    if r.get("type", "bars") != "bars" or r["unit"] not in ("usd", "t", "num") or is_asc(r):
        return 0
    v = [x["value"] for x in r["top"]]
    k, acc = 0, 0.0
    for x in v[1:7]:
        if acc + x >= v[0]:
            break
        acc += x
        k += 1
    return k


def variants(rankings):
    out = list(rankings)
    for r in rankings:
        if compare_k(r) >= 2:
            out.append(dict(r, id="cmp_" + r["id"], fmt="compare"))
        if r["fmt"] == "line" and all(len(x.get("points", [])) >= 5 for x in r.get("series_all", [])) and len(r.get("series_all", [])) >= 6:
            out.append(dict(r, id="race_" + r["id"], fmt="race"))
            out.append(dict(r, id="rad_" + r["id"], fmt="radial"))
            out.append(dict(r, id="tbl_" + r["id"], fmt="table"))
            out.append(dict(r, id="dyr_" + r["id"], fmt="donutyr"))
            out.append(dict(r, id="slp_" + r["id"], fmt="slope"))
        if r["fmt"] == "line":
            out.append(dict(r, id="col_" + r["id"], fmt="columns"))
            if not r.get("duel"):
                out.append(dict(r, id="one_" + r["id"], fmt="bignum"))
    return out


def topic(r):
    """Тема для разнообразия: у сырья общий товар (пшеница в рейтинге, долях и линиях одна тема)."""
    b = r["id"]
    for pre in ("cmp_", "race_", "rad_", "tbl_", "col_", "one_", "dyr_", "slp_", "line_"):
        b = b.removeprefix(pre)
    if r["block"] == "stocks" and b.rsplit("_", 1)[-1] in ("10", "15", "20"):
        return b.rsplit("_", 1)[0]  # «лидеры США» за 10, 15 и 20 лет одна тема: один лидер, NVIDIA
    if r["block"] == "agro":
        tail = b.rsplit("_", 1)[-1]
        if tail.isdigit():
            return "agro:" + tail
    return b


# ---------- программы и самообучение (13.12.2026) ----------
# Решение Александра 13.12: в @osnova_finance страны 50%, компании 25%, прочие финансы 25%.
# Каждая рубрика дня относится к категории, внутри категории программа выбирается по весам из bank/learn.json
# (scripts/learn.py раз в неделю считает их по статистике Instagram: просмотры, репосты, подписки с ролика).
# Сильная программа выходит чаще, слабая реже, но не реже LEARN_FLOOR от лучшей: иначе новое не проверить.
CATEGORY = {"world": "countries", "markets": "countries", "cis": "countries", "stocks": "companies", "insiders": "finance"}
PROGRAMS = {"countries": ["country", "overtake", "growth", "race"],
            "companies": ["stocks1000", "invest_stock", "company_top"],
            "finance": ["invest_asset", "bil_region", "billionaires"]}  # 20.12: самые богатые люди регионов отдельной программой
LEARN = os.path.join(BANK, "learn.json")
LEARN_FLOOR = 0.2
INV_ASSET = {"index", "metal", "crypto", "bonds"}


def prog_of(pid, fmt, block, hook=""):
    """Программа ролика по его записи. Общая для выбора (reel.py) и статистики (learn.py)."""
    if fmt == "country":
        return "country"
    if fmt == "invest" or pid.startswith("inv_"):
        cat = next((x.get("category") for x in load_invest() if x["id"] == pid), "stock")
        return "invest_asset" if cat in INV_ASSET else "invest_stock"
    if fmt in ("markets", "insiders"):
        return fmt
    if block == "stocks":
        return "stocks1000"
    if block == "companies":
        return "company_top"
    if block == "billionaires":
        return "bil_region" if pid.startswith("bil_region_") else "billionaires"
    if fmt == "race":
        return "race"
    if "обогнал" in hook:
        return "overtake"
    if "вырос" in hook:
        return "growth"
    return "other"


def learn_weights():
    try:
        return {k: float(v.get("weight", 1)) for k, v in json.load(open(LEARN, encoding="utf-8")).get("programs", {}).items()}
    except Exception:  # noqa: BLE001  файла нет до первого замера: все программы равны
        return {}


def program_order(cat, st, by_id):
    """Программы категории по очереди показа: меньше всех получила относительно своего веса за 14 дней, та и выходит."""
    w = learn_weights()
    now = dt.datetime.now(dt.timezone.utc)
    served = {}
    for p in st["posted"]:
        if p.get("post") == "failed" or dt.datetime.fromisoformat(p["at"]) < now - dt.timedelta(days=14):
            continue
        g = p.get("prog") or prog_of(p["id"], p.get("fmt") or "", p.get("block") or "", (by_id.get(p["id"]) or {}).get("hook_text") or "")
        served[g] = served.get(g, 0) + 1
    return sorted(PROGRAMS[cat], key=lambda g: (served.get(g, 0) / max(LEARN_FLOOR, w.get(g, 0.6)), PROGRAMS[cat].index(g)))


def slot_now():
    """Рубрика ролика. 02.12: GitHub запускает расписание с опозданием 2-3 часа (cron 04:47 UTC сработал в 06:50),
    поэтому рубрику задаёт сам cron через REEL_SLOT (reels.yml), а не часы. Часы остаются для ручного запуска."""
    if os.environ.get("REEL_SLOT") in ("world", "markets", "stocks", "insiders", "cis"):
        return os.environ["REEL_SLOT"]
    h = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=4))
    m = h.hour * 60 + h.minute
    return "world" if m < 11 * 60 + 30 else "markets" if m < 14 * 60 + 30 else "stocks" if m < 17 * 60 + 30 else "insiders" if m < 20 * 60 + 30 else "cis"


def pick(rankings, st):
    """Вид ролика по кругу (рейтинг, линии, рейтинг, сравнение, рейтинг, гонка, рейтинг, доли).
    Блок не как у двух прошлых роликов, тема не повторяется 14 дней, рейтинг 90 дней."""
    now = dt.datetime.now(dt.timezone.utc)
    # 13.11: ролики «миллиардеры по отраслям» Instagram отклоняет при загрузке (3 из 4, ProcessingFailedError), в Reels не берём
    # 30.11: компании возвращены (просьба Александра: самые дорогие, прибыльные, работодатели, лидеры стран),
    # кроме рейтингов по отраслям: страховщики, ритейл, нефтегаз набирали 42-68 просмотров
    allv = [r for r in variants(rankings) if not r["id"].startswith(("bil_ind_", "mkt_sector_", "cmp_mkt_sector_"))]
    order = {r["id"]: i for i, r in enumerate(allv)}
    by_id = {r["id"]: r for r in allv}
    recent, near = set(), set()
    for p in st["posted"]:
        at = dt.datetime.fromisoformat(p["at"])
        if at > now - dt.timedelta(days=REPEAT_DAYS):
            recent.add(p["id"])
        if at > now - dt.timedelta(days=14):
            near.add(topic(by_id[p["id"]]) if p["id"] in by_id else p["id"])
    pool = [r for r in allv if r["id"] not in recent and topic(r) not in near]
    if not pool:
        return None
    # 30.11: лайки и комментарии в Instagram почти только у роликов со странами бывшего СССР
    # (Узбекистан 37 и 8 лайков, Швейцария 10, Россия 7, остальные 0-1). Пока есть такие темы, берём только их.
    # Сильные темы: блок «бывший СССР» или крючок начинается со страны бывшего СССР («Узбекистан: экономика выросла...»).
    # Рейтинги, где Россия просто есть в списке (картофель, яблоки), сюда не входят.
    pool_all = pool
    pool = [r for r in pool if r["fmt"] in FORMATS]
    # 30.11: ролики по кругу из трёх: страны бывшего СССР, деньги и компании (акции за 10-20 лет, самые дорогие
    # компании, миллиардеры), снова страны бывшего СССР. Если в нужной группе пусто, берём из всего запаса.
    # 01.12: 5 роликов в день, у каждого времени своя рубрика (просьба Александра: не только экономика СНГ,
    # больше финансовой темы). Время по Дубаю:
    # 08:47 мировая экономика, сначала сравнения с Россией; 12:47 «Рынки за день» (или мир); 15:47 акции и компании;
    # 18:47 «Инсайдеры за сутки» (или сырьё и еда); 21:47 страны бывшего СССР.
    slot = slot_now()
    # 01.12 (вечер): рейтинги с логотипами возвращены (просьба Александра: самые прибыльные и убыточные компании, самые
    # богатые люди мира, США, России). Их Instagram отклонял 08-14.11, до ограничения битрейта; при отказе сработает замена.
    # 15:47: по дням акции ($1 000 за 10 лет) / компании / миллиардеры. 18:47 без сводки инсайдеров: миллиардеры или компании.
    tops = [r for r in pool_all if r["fmt"] == "bars" and r["block"] in ("companies", "billionaires")]
    yday = dt.datetime.now(dt.timezone.utc).timetuple().tm_yday
    # 13.12: «Экономика страны за минуту» с диктором через день в вечерней рубрике (21:47), в остальные дни очередь программ.
    # 13.12 (решение Александра): каждый день один ролик с диктором на одном из двух аккаунтов. @osnovatrade: 13, 15, 17.12 и далее
    # через день (bank/trade_plan.json), @osnova_finance: 14, 16, 18.12 и далее. Чётность по номеру дня, а не по дню года,
    # чтобы в январе дни не совпали.
    # 20.12 (решение Александра): ролики с диктором из @osnova_finance убраны, они выходят только в @osnovatrade.
    # Замер за 28 дней: «Экономика страны за минуту» с диктором 14-23 просмотра (Германия, Япония, Великобритания),
    # без диктора 653-1 245 (США, Россия, Китай). Формат остаётся здесь без голоса, обычной программой очереди.
    want_block = None  # 13.12: рубрику stocks ведут программы (stocks1000, invest_stock, company_top); было: по дням по кругу  # 10.12: insiders больше не берёт рейтинги-полосы
    if want_block == "invest":
        iv = invest_pick(st)
        if iv:
            return dict(iv, fmt="invest")
        want_block = "stocks"
    if want_block in ("companies", "billionaires"):
        c = [r for r in tops if r["block"] == want_block] or tops
        if c:
            home = ("_world", "_us", "_ru", "_kz")  # сначала мир, США, Россия, Казахстан
            return min(c, key=lambda r: (0 if r["id"].endswith(home) or "_world_" in r["id"] else 1, order[r["id"]]))
    is_cis = lambda r: r["block"] == "cis" or (r.get("hook_text") or "").split(":")[0].split(" ")[0] in CIS_NAMES  # noqa: E731
    # 10.12: замер 53 Reels за 24.11-08.12. Медиана просмотров: «X обогнал Y» 1 364, рост показателя страны бывшего СССР 1 288,
    # линии по годам 1 206; рейтинги-полосы 139, «Рынки за день» 126, «Инсайдеры» 126. Три рубрики из пяти (world, markets, cis)
    # теперь берут только сюжет с движением во времени: кто кого обогнал и во сколько раз выросло. Рубрика insiders проверяет
    # «гонку по годам» (лучший ролик, 3 038 просмотров, был один). Акции (stocks) без изменений.
    def tier(r):
        h = r.get("hook_text") or ""
        if r["fmt"] not in ("line", "columns", "race", "bignum") or r["block"] in ("stocks", "companies", "billionaires"):
            return None
        # 20.12: гонки экспортёров и импортёров из FAO идут и без страны бывшего СССР в крючке (просьба Александра);
        # линии и столбцы по сырью без СНГ по-прежнему не берём (какао, рис: 0-1 лайк)
        if r["block"] == "agro" and not is_cis(r) and not (r["fmt"] == "race" and ("_exp_" in r["id"] or "_imp_" in r["id"])):
            return None
        if "обогнал" in h:
            return 0 if cis_hit(r) else 2
        if "вырос" in h:
            return 1 if is_cis(r) else 3
        return None
    # 13.12: категория рубрики → программа по весам (program_order). Если у программы нет свежих тем, берётся следующая,
    # если пусто у всех, работает прежняя логика ниже.
    cat = CATEGORY.get(slot)
    if slot == "markets":  # ровно 50/25/25 за 4 дня: дневная рубрика 12:47 два дня страны, день компании, день финансы
        cat = ["countries", "companies", "countries", "finance"][yday % 4]
    last_block = {p["block"] for p in st["posted"][-1:]}
    for g in (program_order(cat, st, by_id) if cat else []):
        c = []
        if g == "country":
            day = lambda a: (dt.datetime.fromisoformat(a) + dt.timedelta(hours=4)).date()  # noqa: E731
            today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=4)).date()
            if any(p.get("fmt") == "country" and p.get("post") != "failed" and day(p["at"]) >= today - dt.timedelta(days=1) for p in st["posted"]):
                continue  # не чаще раза в два дня
            cr = country_pick(st)
            if cr:
                return cr
        elif g in ("overtake", "growth", "race"):
            c = [r for r in pool if tier(r) is not None and prog_of(r["id"], r["fmt"], r["block"], r.get("hook_text") or "") == g]
            if c and g == "race":
                # 20.12: гонки по кругу из трёх: страны (Всемирный банк), экспортёры и импортёры мира (FAO), сельское
                # хозяйство стран бывшего СССР (FAO); внутри сначала темы, где есть страна бывшего СССР
                n_race = sum(1 for p in st["posted"] if (p.get("prog") == "race" or p.get("fmt") == "race") and p.get("post") != "failed")
                want_cls = ("wb", "fao", "cisagro")[n_race % 3]
                cls = lambda r: "fao" if r["block"] == "agro" else "cisagro" if "cis_agro" in r["id"] else "wb"  # noqa: E731
                return min(c, key=lambda r: (0 if cls(r) == want_cls else 1, 0 if cis_hit(r) else 1, order[r["id"]]))
            if c:
                return min(c, key=lambda r: (tier(r) % 2 if slot != "cis" else 1 - tier(r) % 2, 1 if r["block"] in last_block else 0, order[r["id"]]))
        elif g in ("invest_stock", "invest_asset"):
            used = {p["id"] for p in st["posted"]}
            recent_inv = {p["id"].rsplit("_", 1)[0] for p in st["posted"][-40:] if p["id"].startswith("inv_")}
            c = [x for x in load_invest() if x["id"] not in used and x["id"].rsplit("_", 1)[0] not in recent_inv
                 and (x.get("category") in INV_ASSET) == (g == "invest_asset")]
            if c:
                rank = {s_: i for i, s_ in enumerate(INV_ORDER)}
                return dict(min(c, key=lambda x: (-x["years"], rank.get(x["symbol"], 99))), fmt="invest")
        elif g == "stocks1000":
            c = [r for r in pool if r["block"] == "stocks"]
        elif g in ("company_top", "billionaires", "bil_region"):
            c = [r for r in tops if r["block"] == ("companies" if g == "company_top" else "billionaires")
                 and (g == "company_top" or r["id"].startswith("bil_region_") == (g == "bil_region"))]
            if c:
                home = ("_world", "_us", "_ru", "_kz")
                return min(c, key=lambda r: (0 if r["id"].endswith(home) or "_world_" in r["id"] else 1, order[r["id"]]))
        if c:
            return min(c, key=lambda r: order[r["id"]])
    if slot in ("world", "markets", "cis", "insiders"):
        tiers = {"world": [0, 2, 1, 3], "markets": [2, 0, 3, 1], "cis": [1, 0, 3, 2], "insiders": [1, 3, 0, 2]}[slot]
        cand = [r for r in pool if tier(r) is not None]
        if slot == "insiders":
            cand = [r for r in cand if r["fmt"] == "race"] or cand
        last_ids = {p["block"] for p in st["posted"][-1:]}
        if cand:
            return min(cand, key=lambda r: (tiers.index(tier(r)), 1 if r["block"] in last_ids else 0, order[r["id"]]))
    if slot in ("world", "markets"):
        grp = [r for r in pool if r["block"] in ("economy", "money") and r["fmt"] in ("line", "columns", "race", "bignum", "slope", "table", "radial", "donutyr")]
        ru = [r for r in grp if any(x.get("name") in ("Россия", "США") for x in r.get("series", []))]
        ru1 = [r for r in ru if any(x.get("name") == "Россия" for x in r.get("series", []))]
        grp = ru1 or ru or grp or [r for r in pool if r["block"] in ("economy", "money")]
    elif slot == "stocks":
        grp = [r for r in pool if r["block"] in ("stocks", "companies", "billionaires")]
        stk = [r for r in grp if r["block"] == "stocks"]
        grp = stk if stk and dt.datetime.now(dt.timezone.utc).timetuple().tm_yday % 2 == 0 else grp  # через день именно акции
    elif slot == "insiders":
        grp = [r for r in pool if r["block"] == "agro"]
    else:
        grp = [r for r in pool if is_cis(r)]
    if grp:
        pool = grp
    auto = [p for p in st["posted"] if p.get("block") != "manual"]
    last_blocks = {p["block"] for p in auto[-2:]}
    n = len(auto)
    fp, first = [], []
    for j in range(len(FORMATS)):
        fp = [r for r in pool if r["fmt"] == FORMATS[(n + j) % len(FORMATS)]]
        first = first or fp
        fresh = [r for r in fp if r["block"] not in last_blocks]
        if fresh:
            fp = fresh
            break
    else:
        fp = first  # все темы из одного блока: берём ближайший вид ролика, блок может повториться
    cand = fp
    for k in range(len(ORDER)):
        c = [r for r in fp if r["block"] == ORDER[(n + k) % len(ORDER)]]
        if c:
            cand = c
            break
    pri = {"mkt_world": 0, "mkt_sector": 1, "bil_ind": 1, "bil_country": 2, "mkt_country_cap": 2, "wdi": 0, "cis": 0}

    def score(r):
        b = r["id"].removeprefix("cmp_").removeprefix("race_").removeprefix("line_")
        return (0 if (cis_hit(r) or slot != "cis") else 1, next((v for k, v in pri.items() if b.startswith(k)), 3), order[r["id"]])
    return min(cand, key=score)


# ---------- тексты ----------
def story(r):
    """Главная мысль ролика: обложка, пояснение, плашка, подпись."""
    top = r["top"]
    v = [x["value"] for x in top]
    unit = r["unit"]
    asc = is_asc(r)
    additive = unit in ("usd", "t", "num") and not asc
    n1 = top[0]["name"]
    stat = ""
    if additive and len(v) >= 4 and v[0] > v[1] + v[2] + v[3]:
        stat = "Больше, чем №2, №3 и №4 вместе"
    elif additive and len(v) >= 3 and v[0] > v[1] + v[2]:
        stat = "Больше, чем №2 и №3 вместе"
    elif not asc and v[1] > 0 and v[0] / v[1] >= 1.3:
        stat = f"{times(v[0] / v[1]).capitalize()} больше, чем у №2"
    elif not asc and v[-1] > 0 and v[0] / v[-1] >= 1.3:
        stat = f"{times(v[0] / v[-1]).capitalize()} больше, чем у №{len(v)}"
    # пояснение метрики
    i = r["id"].removeprefix("cmp_")
    if i.startswith("bil_"):
        what = f"Состояние по оценке Forbes в реальном времени, {r.get('note', '')}."
    elif "_rev" in i:
        what = "Выручка за последние 12 месяцев."
    elif "_earn" in i:
        what = "Прибыль за последние 12 месяцев."
    elif "_emp" in i:
        what = "Число сотрудников по последней отчётности."
    elif "_div" in i:
        what = "Дивиденды за год в процентах от цены акции."
    elif i.startswith("mkt_"):
        what = "Капитализация: сколько стоят все акции компании на бирже."
    else:
        what = f"Данные: {r['source_full']}, {r['year']} год." + (f" Учтены {r['note']}." if r.get("note") else "")
    # итоговая плашка
    cis = [c for c in r.get("cis", []) if not c.get("in_top10")]
    if cis and kind_of(r) == "country":
        punch = ["Страны бывшего СССР вне топа:",
                 ", ".join(f"{c['name']} {c['rank']}-е место" for c in cis[:3])]
    elif cis:
        c = cis[0]
        punch = ["Первый в списке из России или Казахстана:", f"{c['name']}, {c['rank']}-е место"]
    elif additive:
        punch = [f"Топ-{len(v)} вместе:", fmt(sum(v), unit)]
    elif v[-1] > 0 and v[0] != v[-1]:
        a, b = (v[-1], v[0]) if asc else (v[0], v[-1])
        punch = [f"№1 и №{len(v)}:", f"разница {times(a / b)}"]
    else:
        punch = [f"№1: {n1}", top[0]["text"]]
    return dict(stat=stat, what=what, punch=punch)


METRIC = (("bil_", "Состояние"), ("_rev", "Выручка за 12 мес."), ("_earn", "Прибыль за 12 мес."),
          ("_emp", "Сотрудники"), ("mkt_", "Капитализация"))


def sub_line(r):
    if r["block"] in ("companies", "billionaires"):
        i = r["id"].removeprefix("cmp_")
        m = next((v for k, v in METRIC if k in i), "")
        return f"{m} · {r['source']} · {r.get('note', '')}".lstrip(" ·")
    if r["block"] == "stocks":
        return f"$1 000 в {r['start']} году · с учётом дивидендов · {r['source']}"
    return f"{r['source']} · {r['year']} год"


def kicker(r):
    k = {"companies": "КОМПАНИИ", "billionaires": "МИЛЛИАРДЕРЫ", "economy": "ЭКОНОМИКА",
         "cis": "СТРАНЫ БЫВШЕГО СССР", "money": "ДЕНЬГИ", "agro": "СЫРЬЁ И ЕДА"}.get(r["block"], "РЕЙТИНГ")
    return f"ТОП-{len(r['top'])} · {k}"


QUESTIONS = {
    "stocks": ["Какую компанию вы бы купили 10 лет назад?", "Кто вырастет сильнее за следующие 10 лет?",
               "Какая компания удивила в этом списке?"],
    "companies": ["Какую компанию вы ожидали увидеть выше?", "Кто будет №1 через пять лет?",
                  "Кого не хватает в этом списке?"],
    "billionaires": ["Кто из списка удивил?", "Кто поднимется выше через пять лет?",
                     "Кого вы ожидали увидеть в топе?"],
}
Q_DEFAULT = ["Какая страна удивила?", "Где ваша страна в этом рейтинге?", "Что удивило в этом списке?"]
TAGS = {
    "stocks": ["акции", "инвестиции", "фондовыйрынок", "компании", "финансы"],
    "companies": ["акции", "компании", "капитализация", "фондовыйрынок", "бизнес"],
    "billionaires": ["миллиардеры", "forbes", "богатство", "бизнес", "успех"],
    "economy": ["экономика", "мироваяэкономика", "ввп", "макроэкономика"],
    "money": ["деньги", "капитал", "мироваяэкономика"],
    "cis": ["снг", "экономикаснг", "казахстан", "узбекистан"],
    "agro": ["сельскоехозяйство", "агро", "экспорт", "продовольствие"],
}
TAG_BASE = ["инвестиции", "финансы", "статистика", "рейтинг", "топ10", "рилс"]


def caption_bars(r, n):
    s = story(r)
    top = r["top"]
    hook = f"{r['title']}: №1 {top[0]['name']}, {top[0]['text']}."
    if s["stat"]:
        hook += f" {s['stat']}."
    rows = "\n".join(f"{x['rank']}. {x['flag']} {x['name']}: {x['text']}" for x in top)
    q = (QUESTIONS.get(r["block"]) or Q_DEFAULT)[n % 3]
    tags, seen = [], set()
    for t in TAGS.get(r["block"], []) + [top[0]["name"]] + TAG_BASE:
        h = tag(t)
        if len(h) > 2 and h not in seen:
            seen.add(h)
            tags.append(h)
    return "\n\n".join([
        hook, CTA_TOP.format(n + 1), rows, q, CTA_TEXT,
        f"Источник: {r['source_full']}" + (f", {r['note']}" if r["block"] in ("companies", "billionaires") else f", {r['year']} год")
        + ". Не индивидуальная инвестиционная рекомендация.",
        " ".join(tags[:12]),
    ]).replace(NB, " ")


# ---------- кадр ----------
# Без обложки: данные с первого кадра. Плашка Telegram вверху, где её не закрывает
# интерфейс Instagram; контент до y=1490; ниже только источник (зона подписи Instagram).
T_COV, T_EX = 0, 0
T_IT, T_FIN, T_END = int(3.0 * FPS), int(6.5 * FPS), int(3.0 * FPS)
TOP_CTA = (150, 290)
HEAD_Y = 322
BOTTOM = 1490
SRC_Y2 = 1508
ROWH = 1490


# 21.11: подписчиков на площадках почти нет (YouTube 24, TikTok 10 при 18 тыс. и 5 тыс. просмотров), а ролики звали
# только в Telegram на «сделки инсайдеров», хотя смотрят графики экономики стран. Теперь серия с номером выпуска и
# призыв подписаться там, где смотрят; Telegram в финальном кадре как канал новостей рынков.
# 01.12: цель роликов подписчики Telegram. За 10 дней с плашкой «подписывайтесь» Instagram вырос с 21 до 47, YouTube с 24 до 32,
# Telegram остался на 6: его в ролике видели только 3 секунды в конце. Теперь плашка каждые 8 секунд на 3 секунды
# показывает Telegram с конкретным обещанием (сводка утром и вечером), финальный кадр целиком про Telegram.
EPISODE = {"n": 0, "l1": None, "l2": None, "end": None}
TG_L1 = "Главное на рынках утром и вечером"
TG_L2 = "Telegram @osnovafin"


def chrome(im, d, n, total, src):
    d.rectangle([0, 0, int(W * n / (total - 1)), 8], fill=C["graphite"])
    y0, y1 = TOP_CTA
    d.rectangle([LX, y0, W - LX, y1], fill=C["graphite"])
    if (n / FPS) % 8 >= 5:
        im.alpha_composite(ICON["tg_cta"], (LX + 26, (y0 + y1) // 2 - 36))
        l1, l2 = TG_L1, TG_L2
    else:
        im.alpha_composite(ICON["ring_cta"], (LX + 26, (y0 + y1) // 2 - 36))
        l1 = EPISODE["l1"] or f"Выпуск №{EPISODE['n']} · подписывайтесь"
        l2 = EPISODE["l2"] or "Экономика в графиках"
    d.text((LX + 122, y0 + 42), l1, font=fit(d, l1, 32, 500, W - 2 * LX - 150), fill=C["blush"], anchor="lm")
    d.text((LX + 122, y0 + 96), l2, font=fit(d, l2, 58, 600, W - 2 * LX - 150), fill=C["bone"], anchor="lm")
    ff = F(22, 400)
    d.text((LX, SRC_Y2), src, font=ff, fill=C["smoke"])
    d.text((LX, SRC_Y2 + 28), "Не индивидуальная инвестиционная рекомендация.", font=ff, fill=C["smoke"])


def end_card(im, d, a):
    d.rectangle([0, TOP_CTA[1] + 10, W, BOTTOM], fill=hexa(C["bone"], a))
    d.rectangle([LX, TOP_CTA[1] + 40, W - LX, BOTTOM], fill=hexa(C["graphite"], a))
    im.alpha_composite(fade(ICON["tg_huge"], a), ((W - 220) // 2, 400))
    d.text((W / 2, 720), "@osnovafin", font=F(124, 600), fill=hexa(C["bone"], a), anchor="mm")
    d.text((W / 2, 818), "канал в Telegram", font=F(44, 400), fill=hexa(C["blush"], a), anchor="mm")
    d.rectangle([LX + 80, 900, W - LX - 80, 902], fill=hexa(C["blush"], a))
    lines = EPISODE["end"] or ["Утром и вечером:", "главное на рынках в 6 строк", "Полная таблица этого выпуска уже там"]
    for i, l in enumerate(lines[:3]):
        big = i < 2
        d.text((W / 2, 990 + i * 78 + (30 if i == 2 else 0)), l, font=fit(d, l, 52 if big else 38, 600 if big else 400, W - 2 * LX - 80),
               fill=hexa(C["bone"] if big else C["blush"], a), anchor="mm")
    d.text((W / 2, 1380), "Ссылка в профиле", font=F(38, 500), fill=hexa(C["blush"], a), anchor="mm")


def draw_header(d, r, kick=None, sub=None, title=None):
    """Заголовок экрана; возвращает y, с которого начинается контент."""
    label(d, (LX, HEAD_Y), kick or kicker(r), 26, C["smoke"])
    title = title or r["title"]
    f = F(60, 600)
    lines = wrap(d, title, f, W - 2 * LX)
    if len(lines) > 1:
        f = F(52, 600)
        lines = wrap(d, title, f, W - 2 * LX)[:2]
    y = HEAD_Y + 36
    for l in lines:
        d.text((LX, y), l, font=f, fill=C["ink"])
        y += int(f.size * 1.14)
    sf = F(32, 400)
    for l in wrap(d, sub or sub_line(r), sf, W - 2 * LX)[:2]:
        d.text((LX, y + 4), l, font=sf, fill=C["smoke"])
        y += 40
    return y + 30


def punch_box(d, a, lines, y=1350):
    d.rectangle([LX, y, W - LX, BOTTOM], fill=hexa(C["graphite"], a))
    h = BOTTOM - y
    for j, l in enumerate(lines[:2]):
        fl = fit(d, l, 34, 400, W - 2 * LX - 56) if j == 0 else fit(d, l, 42, 600, W - 2 * LX - 56)
        d.text((LX + 28, y + h * (0.3 if j == 0 else 0.68)), l, font=fl, fill=hexa(C["bone"], a), anchor="lm")


def short(v, unit):
    """Подписи осей и бегущие значения."""
    if unit == "usd_pc":
        return "$" + f"{v:,.0f}".replace(",", NB)
    if unit == "pct":
        return num1(v) + "%"
    return fmt(v, unit)


def src_line(r):
    if r["block"] in ("companies", "billionaires"):
        return f"Источник: {r['source_full']}, {r['note']}."
    if r["fmt"] in ("line", "race", "columns", "bignum", "radial", "table", "donutyr", "slope"):
        return f"Источник: {r['source_full']}, {r['start']}-{r['year']}."
    return f"Источник: {r['source_full']}, {r['year']} год."


def end_phase(im, d, r, f, total, kick=None):
    draw_header(d, r, kick=kick)
    end_card(im, d, ease((f - (total - T_END)) / 6))


def table(im, d, rows, kind, y0, y1, a_fn, hl0=True, right=None):
    """Итоговая таблица на всю высоту: [(name, iso2, value, text)]."""
    n = len(rows)
    step = (y1 - y0) // n
    th = min(64, step - 20)
    vmax = max(v for _, _, v, _ in rows) or 1
    for i, (nm, iso, v, txt) in enumerate(rows):
        al = a_fn(i)
        y = y0 + i * step
        d.text((LX, y + step / 2 - 4), str(i + 1), font=F(36, 600), fill=hexa(C["smoke"], al), anchor="lm")
        tw = int(th * 2.4) if kind == "company" else int(th * 1.33)
        t = tile(kind, nm, iso, tw, th) if kind != "country" else flag(iso, th - 4)
        im.alpha_composite(fade(t, al), (LX + 56, int(y + step / 2 - th / 2 - 4)))
        tx = LX + 56 + tw + 22
        d.text((tx, y + 2), nm, font=fit(d, nm, 32, 500, W - LX - tx - (200 if right else 0), 16),
               fill=hexa(C["ink"], al), anchor="lt")
        if right:
            d.text((W - LX, y + 2), right[i], font=F(30, 600 if i == 0 else 400), fill=hexa(C["smoke"], al), anchor="rt")
        bw = int((W - LX - tx - 190) * abs(v) / vmax * ease(al))
        by = y + 42
        d.rectangle([tx, by, tx + max(bw, 3), y + step - 14], fill=hexa(C["graphite"] if (i == 0 and hl0) else C["bar"], al))
        d.text((tx + max(bw, 3) + 14, (by + y + step - 14) / 2), txt, font=F(32, 600), fill=hexa(C["ink"], al), anchor="lm")


# ---------- рейтинг: обратный отсчёт ----------
def make_frames(r):
    top = r["top"]
    n = len(top)
    kind = kind_of(r)
    st = story(r)
    asc = is_asc(r)
    vals = [abs(x["value"]) for x in top]
    total = n * T_IT + T_FIN + T_END

    def compare(i):
        if i == 0:
            return st["stat"]
        a, b = vals[0], vals[i]
        if a <= 0 or b <= 0:
            return ""
        q = (b / a) if asc else (a / b)
        if q < 1.1:
            return "Почти вровень с №1"
        return f"{times(q).capitalize()} {'больше' if asc else 'меньше'}, чем у №1"

    def frame(f):
        im = Image.new("RGBA", (W, H), C["bone"])
        d = ImageDraw.Draw(im)
        if f < n * T_IT:  # обратный отсчёт: одно место на экране, крупно
            k, m = f // T_IT, f % T_IT
            idx = n - 1 - k
            x = top[idx]
            a = ease(m / 6)
            y0 = draw_header(d, r)
            # точки прогресса отсчёта
            for j in range(n):
                cx = LX + j * 52
                on = j >= idx
                d.rectangle([cx, y0, cx + 40, y0 + 10], fill=C["graphite"] if j == idx else (C["bar"] if on else C["line"]))
            y = y0 + 60
            nf = F(110, 600)
            ns = f"№{NB}{idx + 1}"
            d.text((LX, y), ns, font=nf, fill=hexa(C["smoke"], a))
            y += 140
            d.text((LX, y), x["name"], font=fit(d, x["name"], 76, 600, W - 2 * LX), fill=hexa(C["ink"], a))
            y += 110
            if kind == "company":
                t = tile(kind, x["name"], x["iso2"], W - 2 * LX, 230)
            elif kind == "country":
                t = flag(x["iso2"], 300)
            else:
                t = tile(kind, x["name"], x["iso2"], 300, 300)
            im.alpha_composite(fade(t, a), (LX, y))
            y += t.height + 30
            sl = ease((m - 3) / 12)
            d.text((LX - int(40 * (1 - sl)), y), x["text"], font=fit(d, x["text"], 170, 600, W - 2 * LX),
                   fill=hexa(C["graphite"], a * sl))
            y += 210
            info = []
            if kind != "country":
                info.append(country_ru(x["iso2"]))
            c = compare(idx)
            if c:
                info.append(c)
            for j, l in enumerate(wrap(d, " · ".join(info), F(44, 400), W - 2 * LX)[:2]):
                if y + j * 56 < BOTTOM - 40:
                    d.text((LX, y + j * 56), l, font=F(44, 400), fill=hexa(C["ink"], a))
        elif f < n * T_IT + T_FIN:  # итоговая таблица
            m = f - n * T_IT
            y0 = draw_header(d, r)
            table(im, d, [(x["name"], x["iso2"], x["value"], x["text"]) for x in top], kind, y0, 1330,
                  lambda i: ease((m - i * 2) / 8))
            punch_box(d, ease((m - 36) / 8), st["punch"])
        else:
            end_phase(im, d, r, f, total)
        chrome(im, d, f, total, src_line(r))
        return im.convert("RGB")
    return total, frame


# ---------- линии: как менялись лидеры ----------
def make_frames_line(r):
    ser = r["series"][:5]
    allr = r.get("series_all", ser)
    unit = r["unit"]
    hl = next((x for x in ser if x.get("hl")), ser[0])
    y0r, y1r = r["start"], r["year"]
    vmax = max(v for x in ser for _, v in x["points"]) * 1.08
    T_D, T_TB = int(20 * FPS), int(7.5 * FPS)
    total = T_D + T_TB + T_END
    order = sorted(range(len(ser)), key=lambda i: -ser[i]["value"])
    col = {i: (C["graphite"] if ser[i] is hl else C["seg"][1 + (k % 4)]) for k, i in enumerate(order)}
    sub = r["hook_text"]

    def upto(pts, t, X, Y):
        out = [(X(a), Y(b)) for a, b in pts if a <= t]
        nxt = next(((a, b) for a, b in pts if a > t), None)
        if out and nxt:
            a0, b0 = next((a, b) for a, b in reversed(pts) if a <= t)
            v = b0 + (nxt[1] - b0) * (t - a0) / (nxt[0] - a0)
            out.append((X(t), Y(v)))
            return out, v
        return out, (pts[-1][1] if out else None)

    def frame(f):
        im = Image.new("RGBA", (W, H), C["bone"])
        d = ImageDraw.Draw(im)
        if f < T_D:
            hy0 = draw_header(d, r, sub=sub)
            for k, i in enumerate(order):  # легенда в 2 колонки
                lx = LX + (k % 2) * ((W - 2 * LX) // 2)
                ly = hy0 + (k // 2) * 50
                d.rectangle([lx, ly + 18, lx + 34, ly + 28], fill=col[i])
                im.alpha_composite(flag(ser[i]["iso2"], 30), (lx + 46, ly + 4))
                d.text((lx + 98, ly + 23), ser[i]["name"], font=fit(d, ser[i]["name"], 32, 500, (W - 2 * LX) // 2 - 110, 14),
                       fill=C["ink"], anchor="lm")
            cx0, cx1 = LX, W - LX - 210
            cy0, cy1 = hy0 + ((len(ser) + 1) // 2) * 50 + 50, BOTTOM - 50

            def X(yr):
                return cx0 + (cx1 - cx0) * (yr - y0r) / max(1, y1r - y0r)

            def Y(v):
                return cy1 - (cy1 - cy0) * max(0, v) / vmax
            p = ease(min(1, f / (T_D - 2 * FPS)) ** 0.9) if f < T_D - 2 * FPS else 1
            t = y0r + (y1r - y0r) * p
            for k in range(5):
                v = vmax / 1.08 * k / 4
                y = Y(v)
                d.line([cx0, y, W - LX, y], fill=C["line"], width=2)
                if k:
                    d.text((cx0, y - 6), short(v, unit), font=F(26, 400), fill=C["smoke"], anchor="lb")
            for yr in (y0r, (y0r + y1r) // 2, y1r):
                d.text((X(yr), cy1 + 12), str(yr), font=F(30, 500), fill=C["smoke"], anchor="mt")
            d.text((cx0 + 4, cy0 - 10), str(int(t)), font=F(120, 600), fill=hexa(C["smoke"], 0.4), anchor="lt")
            heads = []
            for i in sorted(range(len(ser)), key=lambda i: ser[i] is hl):
                pts, v = upto(ser[i]["points"], t, X, Y)
                if len(pts) >= 2:
                    d.line(pts, fill=col[i], width=12 if ser[i] is hl else 7, joint="curve")
                if pts:
                    hx, hy = pts[-1]
                    d.ellipse([hx - 12, hy - 12, hx + 12, hy + 12], fill=col[i])
                    heads.append([hy, i, v, hx])
            heads.sort()
            for j in range(1, len(heads)):
                heads[j][0] = max(heads[j][0], heads[j - 1][0] + 48)
            for ly, i, v, hx in heads:
                lx = hx + 20
                im.alpha_composite(flag(ser[i]["iso2"], 30), (int(lx), int(ly - 17)))
                d.text((lx + 50, ly), short(v, unit), font=F(32, 600), fill=C["ink"], anchor="lm")
        elif f < T_D + T_TB:
            m = f - T_D
            yy = draw_header(d, r, sub=f"{y1r} год и рост с {y0r}")
            rows = [(x["name"], x["iso2"], x["value"], x["text"]) for x in allr]
            right = [x.get("growth") or (f"−{(1 - x['ratio']) * 100:.0f}%" if x.get("ratio", 1) < 1 else "") for x in allr]
            table(im, d, rows, "country", yy, 1330, lambda i: ease((m - i * 2) / 8), right=right)
            punch_box(d, ease((m - 36) / 8), ["Главное:", r["hook_text"]])
        else:
            end_phase(im, d, r, f, total)
        chrome(im, d, f, total, src_line(r))
        return im.convert("RGB")
    return total, frame


# ---------- линии v2 (14.11): по образцам «дуэль с событиями», «камера идёт за линиями» ----------
DUEL_COL = ["#E2B8A4", "#F2EFEA", "#C08A80", "#A2646C"]  # выделенная линия всегда первая (персик), остальные светлые


def duel_events(ser, y0r, y1r, unit):
    """События для плашек: обгон одной страны другой, резкое годовое падение. Только из данных."""
    ev = []
    for a in ser:
        for b in ser:
            if a is b:
                continue
            va, vb = dict(map(tuple, a["points"])), dict(map(tuple, b["points"]))
            yrs = [y for y in range(y0r, y1r + 1) if y in va and y in vb]
            if len(yrs) < 3 or not vb[yrs[0]] < va[yrs[0]]:
                continue
            cross = next((y for y in yrs if vb[y] > va[y]), None)
            if cross:
                ev.append((cross, f"{cross} · {b['name']} впереди: {short(vb[cross], unit)} против {short(va[cross], unit)}", 0))
    for x in ser:
        pts = x["points"]
        drops = [(b[0], b[1] / a[1] - 1) for a, b in zip(pts, pts[1:]) if a[1] > 0]
        if drops:
            y, ch = min(drops, key=lambda z: z[1])
            if ch <= -0.15:
                ev.append((y, f"{y} · {x['name']}: −{abs(ch) * 100:.0f}% за год", 1))
    hl = next((x for x in ser if x.get("hl")), ser[0])
    p0 = hl["points"][0][1]
    for k in (2, 5, 10, 20):
        y = next((yy for yy, v in hl["points"] if p0 > 0 and v >= k * p0), None)
        if y:
            ev.append((y, f"{y} · {hl['name']}: ×{k} к {hl['points'][0][0]} году", 2))
    ev.sort(key=lambda e: (e[2], e[0]))  # сначала обгоны, потом падения, потом кратный рост
    out = []
    for y, t, _ in ev:
        if all(abs(y - y2) >= 3 for y2, _ in out):
            out.append((y, t))
    return sorted(out)[:3]


def make_frames_line2(r):
    allr = r.get("series_all", r["series"])
    ser = list(r["series"])
    hl = next((x for x in ser if x.get("hl")), ser[0])
    if len(ser) > 4:  # на экране не больше 4 линий: выделенная + крупнейшие
        ser = [hl] + [x for x in sorted(ser, key=lambda x: -x["value"]) if x is not hl][:3]
    ser.sort(key=lambda x: x is not hl)
    col = {id(x): DUEL_COL[i] for i, x in enumerate(ser)}
    unit = r["unit"]
    y0r, y1r = r["start"], r["year"]
    events = duel_events(ser, y0r, y1r, unit)
    nyrs = max(1, y1r - y0r)
    PER, PAUSE = min(1.0, 22.0 / nyrs), 1.6
    # время → год с паузами на событиях
    marks = [(0.0, float(y0r))]
    tcur, ycur = 0.0, float(y0r)
    for ey, _ in events + [(y1r, None)]:
        tcur += (ey - ycur) * PER
        ycur = float(ey)
        marks.append((tcur, ycur))
        if ey != y1r:
            tcur += PAUSE
            marks.append((tcur, ycur))
    T_IN = int(1.8 * FPS)
    T_RUN = int(tcur * FPS) + int(0.8 * FPS)
    T_RES = int(5 * FPS)
    total = T_IN + T_RUN + T_RES + T_END

    def year_at(sec):
        for (t0, y0), (t1, y1) in zip(marks, marks[1:]):
            if sec <= t1:
                return y0 if t1 == t0 else y0 + (y1 - y0) * (sec - t0) / (t1 - t0)
        return float(y1r)

    def val(x, t):
        pts = x["points"]
        if t <= pts[0][0]:
            return pts[0][1]
        for (a, b), (c, e) in zip(pts, pts[1:]):
            if a <= t <= c:
                return b + (e - b) * (t - a) / (c - a)
        return pts[-1][1]

    vmax_all = max(v for x in ser for _, v in x["points"])
    kick = f"{'ДУЭЛЬ' if len(ser) == 2 else 'СРАВНЕНИЕ'} · {y0r}-{y1r}"

    def head(d, t):
        label(d, (LX, HEAD_Y), kick, 26, C["smoke"])
        f = F(54, 600)
        lines = wrap(d, r["title"], f, W - 2 * LX - 230)[:2]
        y = HEAD_Y + 40
        for l in lines:
            d.text((LX, y), l, font=f, fill=C["ink"])
            y += 62
        d.text((W - LX, HEAD_Y + 36), str(int(t)), font=F(92, 600), fill=C["graphite"], anchor="ra")
        y += 24
        cw = (W - 2 * LX) // len(ser)
        for i, x in enumerate(ser):
            cx = LX + i * cw
            d.text((cx, y), x["name"], font=fit(d, x["name"], 30, 500, cw - 20, 18), fill=col[id(x)])
            d.text((cx, y + 40), short(val(x, t), unit), font=fit(d, short(val(x, t), unit), 50, 600, cw - 16, 26), fill=C["ink"])
        return y + 120

    def chart(im, d, t, y_top):
        y_box = y_top
        ev_on = next(((ey, tx) for ey, tx in events if ey <= t < ey + 2.2), None)
        if ev_on:
            fl = fit(d, ev_on[1], 34, 600, W - 2 * LX - 60, 22)
            ls = wrap(d, ev_on[1], fl, W - 2 * LX - 60)[:2]
            bh = 30 + 44 * len(ls)
            d.rectangle([LX, y_box, W - LX, y_box + bh], fill=C["graphite"])
            for j, l in enumerate(ls):
                d.text((LX + 28, y_box + 18 + j * 44), l, font=fl, fill=C["bone"])
        cy0, cy1 = y_top + 150, BOTTOM - 70
        cx0, cx1 = LX + 140, W - LX - 170
        x_hi = max(t, y0r + min(4, nyrs))  # камера: окно растёт вместе с линиями
        vis = [v for x in ser for yy, v in x["points"] if yy <= t] + [val(x, t) for x in ser]
        vmax = max(vis) * 1.15 if t < y1r else vmax_all * 1.1
        vmin = 0

        def X(yr):
            return cx0 + (cx1 - cx0) * (yr - y0r) / max(0.001, x_hi - y0r)

        def Y(v):
            return cy1 - (cy1 - cy0) * (v - vmin) / max(1e-9, vmax - vmin)
        for k in range(5):
            v = vmax / 1.15 * k / 4 if t < y1r else vmax / 1.1 * k / 4
            yy = Y(v)
            d.line([cx0, yy, cx1 + 30, yy], fill=C["line"], width=2)
            if k:
                d.text((LX, yy), short(v, unit), font=F(24, 400), fill=C["smoke"], anchor="lm")
        step = max(1, round((x_hi - y0r) / 4))
        for yr in range(y0r, int(x_hi) + 1, step):
            d.text((X(yr), cy1 + 14), str(yr), font=F(26, 500), fill=C["smoke"], anchor="mt")
        # заливка под выделенной линией, как в образце «одна линия с крупной цифрой»
        hp = [(X(a), Y(b)) for a, b in hl["points"] if a <= t] + [(X(min(t, y1r)), Y(val(hl, t)))]
        if len(hp) >= 2:
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(ov).polygon(hp + [(hp[-1][0], cy1), (hp[0][0], cy1)], fill=hexa(col[id(hl)], 0.16))
            im.alpha_composite(ov)
        heads = []
        for x in reversed(ser):
            pts = [(X(a), Y(b)) for a, b in x["points"] if a <= t]
            v = val(x, t)
            pts.append((X(min(t, y1r)), Y(v)))
            if len(pts) >= 2:
                d.line(pts, fill=col[id(x)], width=10 if x is hl else 7, joint="curve")
            hx, hy = pts[-1]
            d.ellipse([hx - 13, hy - 13, hx + 13, hy + 13], fill=col[id(x)])
            d.ellipse([hx - 6, hy - 6, hx + 6, hy + 6], fill=C["bone"])
            heads.append([hy, x, hx])
        heads.sort(key=lambda h: h[0])
        for j in range(1, len(heads)):
            heads[j][0] = max(heads[j][0], heads[j - 1][0] + 44)
        for hy, x, hx in heads:
            d.text((hx + 24, hy), x["name"], font=fit(d, x["name"], 30, 600, W - hx - 30, 16), fill=col[id(x)], anchor="lm")

    def result(im, d, a):
        g = max(ser, key=lambda x: x["ratio"])
        big = times(g["ratio"]) if g["ratio"] >= 1.5 else (f"+{(g['ratio'] - 1) * 100:.0f}%" if g["ratio"] >= 1 else f"−{(1 - g['ratio']) * 100:.0f}%")
        d.rectangle([LX, HEAD_Y, W - LX, BOTTOM], fill=hexa(C["graphite"], a))
        d.text((LX + 40, HEAD_Y + 60), big, font=fit(d, big, 150, 600, W - 2 * LX - 80, 60), fill=hexa(C["bone"], a))
        yy = HEAD_Y + 260
        for l in wrap(d, f"{g['name']}: рост с {y0r} по {y1r} год", F(46, 600), W - 2 * LX - 80)[:2]:
            d.text((LX + 40, yy), l, font=F(46, 600), fill=hexa(C["bone"], a))
            yy += 58
        yy += 40
        for x in sorted(ser, key=lambda x: -x["value"]):
            d.text((LX + 40, yy), x["name"], font=F(38, 500), fill=hexa(C["bone"], a))
            d.text((W - LX - 40, yy), f"{x['text']}", font=F(38, 600), fill=hexa(C["bone"], a), anchor="ra")
            ch = x["growth"] or (f"−{(1 - x['ratio']) * 100:.0f}%" if x["ratio"] < 1 else "")
            if ch:
                d.text((W - LX - 40, yy + 46), f"рост {ch}" if x["growth"] else ch, font=F(28, 400), fill=hexa(C["blush"], a), anchor="ra")
            yy += 104
        for l in wrap(d, r["hook_text"], F(34, 400), W - 2 * LX - 80)[:3]:
            d.text((LX + 40, yy + 20), l, font=F(34, 400), fill=hexa(C["blush"], a))
            yy += 44

    def frame(f):
        im = Image.new("RGBA", (W, H), C["bone"])
        d = ImageDraw.Draw(im)
        if f < T_IN:  # обложка: крупный вывод
            a = ease(f / 8)
            label(d, (LX, HEAD_Y), kick, 26, C["smoke"])
            y = HEAD_Y + 80
            for part, accent in r["hook"]:
                fl = F(84 if accent else 64, 600)
                for l in wrap(d, part, fl, W - 2 * LX):
                    d.text((LX, y), l, font=fl, fill=hexa(C["graphite"] if accent else C["ink"], a))
                    y += int(fl.size * 1.15)
            d.text((LX, y + 30), r["title"], font=fit(d, r["title"], 38, 400, W - 2 * LX, 22), fill=hexa(C["smoke"], a))
        elif f < T_IN + T_RUN:
            t = min(float(y1r), year_at((f - T_IN) / FPS))
            yt = head(d, t)
            chart(im, d, t, yt)
        elif f < T_IN + T_RUN + T_RES:
            head(d, y1r)
            chart(im, d, y1r, head(d, y1r))
            result(im, d, ease((f - T_IN - T_RUN) / 8))
        else:
            end_phase(im, d, r, f, total, kick=kick)
        chrome(im, d, f, total, src_line(r))
        return im.convert("RGB")
    return total, frame


# ---------- новые форматы 14.11 по образцам: столбцы по годам, одна линия с крупной цифрой, радиальная, таблица по годам ----------
def metric(r):
    t = r["title"]
    if ":" in t:
        t = t.split(":")[0]
    if t.startswith("Как росли"):
        t = t.split(",")[-1].strip()
    return t[:1].upper() + t[1:]


def pts_val(pts, t):
    if t <= pts[0][0]:
        return pts[0][1]
    for (a, b), (c, e) in zip(pts, pts[1:]):
        if a <= t <= c:
            return b + (e - b) * (t - a) / (c - a)
    return pts[-1][1]


def simple_head(d, kick, l1, l2, sub=None):
    label(d, (LX, HEAD_Y), kick, 26, C["smoke"])
    y = HEAD_Y + 40
    for l in wrap(d, l1, F(56, 600), W - 2 * LX)[:2]:
        d.text((LX, y), l, font=F(56, 600), fill=C["ink"])
        y += 64
    if l2:
        d.text((LX, y), l2, font=fit(d, l2, 56, 600, W - 2 * LX, 30), fill=C["graphite"])
        y += 64
    if sub:
        for l in wrap(d, sub, F(30, 400), W - 2 * LX)[:2]:
            d.text((LX, y + 6), l, font=F(30, 400), fill=C["smoke"])
            y += 38
    return y + 24


def growth_str(x):
    r_ = x["ratio"]
    return times(r_) if r_ >= 1.5 else (f"+{(r_ - 1) * 100:.0f}%" if r_ >= 1 else f"−{(1 - r_) * 100:.0f}%")


def col_scale(vmax, unit):
    """Подписи столбцов в одном масштабе: делитель и подпись единиц над графиком."""
    if unit in ("usd", "usd_pc"):
        for dv, nm in ((1e12, "трлн $"), (1e9, "млрд $"), (1e6, "млн $"), (1e3, "тыс. $")):
            if vmax >= dv * 1.5:
                return dv, nm
        return 1, "$"
    if unit == "t":
        return (1e6, "млн т") if vmax >= 1.5e6 else (1e3, "тыс. т")
    if unit == "num":
        return (1e9, "млрд чел.") if vmax >= 1.5e9 else (1e6, "млн чел.")
    return 1, ""


def make_frames_columns(r):
    x = next((s for s in r["series"] if s.get("hl")), r["series"][0])
    pts = x["points"]
    n = len(pts)
    PER = min(1.0, 24.0 / n)
    T_RUN, T_HOLD = int(n * PER * FPS), int(3.5 * FPS)
    total = T_RUN + T_HOLD + T_END
    vmax = max(v for _, v in pts) * 1.12
    kick = f"{metric(r).upper()} · {pts[0][0]}-{pts[-1][0]}"
    # 28.11: было «Россия: ввп на человека / в 9,9 раза» (аббревиатура строчными, без глагола). Берём готовый крючок с глаголом.
    hook = r.get("hook_text", "")
    if hook.startswith(x["name"] + ":"):
        l1, l2 = hook, None
    else:
        m = metric(r)
        l1 = f"{x['name']}: {m if m[1:2].isupper() else m[:1].lower() + m[1:]}"
        l2 = f"{growth_str(x)} с {pts[0][0]} года"
    sc_d, sc_name = col_scale(vmax, r["unit"])

    def frame(f):
        im = Image.new("RGBA", (W, H), C["bone"])
        d = ImageDraw.Draw(im)
        if f < T_RUN + T_HOLD:
            y = simple_head(d, kick, l1, l2, r["source_full"])
            k = min(n - 1, int(f / (PER * FPS)))
            u = ease((f - k * PER * FPS) / (0.6 * PER * FPS)) if f < T_RUN else 1
            yr, v = pts[k]
            label(d, (LX, y), "ГОД", 24, C["smoke"])
            d.text((W - LX, y), metric(r).upper()[:28], font=F(24, 500), fill=C["smoke"], anchor="ra")
            d.text((LX, y + 34), str(yr), font=F(96, 600), fill=C["ink"])
            d.text((W - LX, y + 34), short(v, r["unit"]), font=fit(d, short(v, r["unit"]), 96, 600, 560, 40), fill=C["ink"], anchor="ra")
            cy0, cy1 = y + 220, BOTTOM - 60
            cw = (W - 2 * LX) / n
            for i in range(n):
                bx = LX + i * cw
                yy_, vv = pts[i]
                if i <= k:
                    hgt = (cy1 - cy0) * vv / vmax * (u if i == k else 1)
                    fill = C["graphite"] if i == k else C["bar"]
                    d.rectangle([bx + cw * 0.12, cy1 - hgt, bx + cw * 0.88, cy1], fill=fill)
                    if n <= 16 or i % 2 == (n - 1) % 2 or i == k:
                        d.text((bx + cw / 2, cy1 - hgt - 8), num1(vv / sc_d) if vv / sc_d < 100 else f"{vv / sc_d:.0f}",
                               font=F(22 if n > 16 else 26, 600 if i == k else 500), fill=C["ink"], anchor="mb")
                if n <= 14 or i % 3 == 0 or i == n - 1:
                    d.text((bx + cw / 2, cy1 + 12), str(yy_)[-2:] if n > 14 else str(yy_), font=F(22, 600 if i == k else 400),
                           fill=C["ink"] if i <= k else hexa(C["smoke"], 0.5), anchor="mt")
            d.line([LX, cy1, W - LX, cy1], fill=C["ink"], width=2)
            d.text((W - LX, cy0 - 50), sc_name, font=F(24, 500), fill=C["smoke"], anchor="ra")
            if f >= T_RUN:
                a = ease((f - T_RUN) / 8)
                d.text((LX, cy0 - 10), f"{growth_str(x)} за {pts[-1][0] - pts[0][0]} лет", font=F(48, 600), fill=hexa(C["graphite"], a))
        else:
            end_phase(im, d, r, f, total, kick=kick)
        chrome(im, d, f, total, src_line(r))
        return im.convert("RGB")
    return total, frame


def make_frames_bignum(r):
    x = max(r.get("series_all", r["series"]), key=lambda s: s["value"])  # лидер, а не выделенная линия
    pts = x["points"]
    y0r, y1r = pts[0][0], pts[-1][0]
    PER = min(1.0, 22.0 / max(1, y1r - y0r))
    T_RUN, T_HOLD = int((y1r - y0r) * PER * FPS) + FPS, int(3.5 * FPS)
    total = T_RUN + T_HOLD + T_END
    vmax = max(v for _, v in pts) * 1.15
    kick = f"{metric(r).upper()} · {y0r}-{y1r}"

    def frame(f):
        im = Image.new("RGBA", (W, H), C["bone"])
        d = ImageDraw.Draw(im)
        if f < T_RUN + T_HOLD:
            t = min(float(y1r), y0r + f / (PER * FPS))
            y = simple_head(d, kick, f"{x['name']}: {metric(r).lower()}", f"{growth_str(x)} с {y0r} года", r["source_full"])
            v = pts_val(pts, t)
            d.text((W - LX, y + 10), short(v, r["unit"]), font=fit(d, short(v, r["unit"]), 130, 600, W - 2 * LX, 60), fill=C["graphite"], anchor="ra")
            cx0, cx1, cy0, cy1 = LX + 110, W - LX - 40, y + 230, BOTTOM - 60

            def X(yr):
                return cx0 + (cx1 - cx0) * (yr - y0r) / max(1, y1r - y0r)

            def Y(vv):
                return cy1 - (cy1 - cy0) * vv / vmax
            for k in range(1, 5):
                vv = vmax / 1.15 * k / 4
                d.line([cx0, Y(vv), cx1, Y(vv)], fill=C["line"], width=2)
                d.text((LX, Y(vv)), short(vv, r["unit"]), font=F(22, 400), fill=C["smoke"], anchor="lm")
            for yr in range(y0r, y1r + 1, max(1, (y1r - y0r) // 5)):
                d.text((X(yr), cy1 + 12), str(yr), font=F(24, 500), fill=C["smoke"], anchor="mt")
            line = [(X(a), Y(b)) for a, b in pts if a <= t] + [(X(t), Y(v))]
            if len(line) >= 2:
                ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                ImageDraw.Draw(ov).polygon(line + [(line[-1][0], cy1), (line[0][0], cy1)], fill=hexa(C["graphite"], 0.18))
                im.alpha_composite(ov)
                d.line(line, fill=C["graphite"], width=8, joint="curve")
            hx, hy = line[-1]
            d.ellipse([hx - 12, hy - 12, hx + 12, hy + 12], fill=C["graphite"])
            d.text((hx, hy - 24), short(v, r["unit"]), font=F(34, 600), fill=C["ink"], anchor="mb" if hx < cx1 - 80 else "rb")
        else:
            end_phase(im, d, r, f, total, kick=kick)
        chrome(im, d, f, total, src_line(r))
        return im.convert("RGB")
    return total, frame


def make_frames_radial(r):
    import math
    ents = sorted(r["series_all"], key=lambda s: -s["value"])[:8]
    y0r, y1r = r["start"], r["year"]
    PER = min(0.9, 20.0 / max(1, y1r - y0r))
    T_RUN, T_HOLD = int((y1r - y0r) * PER * FPS) + FPS, int(3.5 * FPS)
    total = T_RUN + T_HOLD + T_END
    vmax = max(v for e in ents for _, v in e["points"])
    kick = f"{metric(r).upper()} · {y0r}-{y1r}"
    hl = next((e for e in ents if e.get("hl")), ents[0])

    def frame(f):
        im = Image.new("RGBA", (W, H), C["bone"])
        d = ImageDraw.Draw(im)
        if f < T_RUN + T_HOLD:
            t = min(float(y1r), y0r + f / (PER * FPS))
            y = simple_head(d, kick, metric(r), f"лидеры {y1r} года", r["source_full"])
            CX, CY = W // 2, (y + BOTTOM) // 2 + 20
            R0, R1 = 95, 330
            d.ellipse([CX - R0 + 6, CY - R0 + 6, CX + R0 - 6, CY + R0 - 6], outline=C["line"], width=3)
            d.text((CX, CY), str(int(t)), font=F(64, 600), fill=C["ink"], anchor="mm")
            n = len(ents)
            for i, e in enumerate(ents):
                ang = -math.pi / 2 + 2 * math.pi * i / n
                v = pts_val(e["points"], t) if t >= e["points"][0][0] else 0
                L = R0 + (R1 - R0) * math.sqrt(max(0, v) / vmax)
                wdt = 2 * math.pi * R0 / n * 0.62
                c, s_ = math.cos(ang), math.sin(ang)
                px, py = -s_ * wdt / 2, c * wdt / 2
                k2 = L / R0
                poly = [(CX + c * R0 + px, CY + s_ * R0 + py), (CX + c * R0 - px, CY + s_ * R0 - py),
                        (CX + c * L - px * k2 * 0.9, CY + s_ * L - py * k2 * 0.9), (CX + c * L + px * k2 * 0.9, CY + s_ * L + py * k2 * 0.9)]
                d.polygon(poly, fill=C["graphite"] if e is hl else C["bar"])
                lx, ly = CX + c * (R1 + 60), CY + s_ * (R1 + 50)
                anc = "mm" if abs(c) < 0.3 else ("lm" if c > 0 else "rm")
                d.text((lx, ly - 18), e["name"], font=fit(d, e["name"], 28, 600, 220, 16), fill=C["graphite"] if e is hl else C["ink"], anchor=anc)
                d.text((lx, ly + 16), short(v, r["unit"]) if v else "—", font=F(24, 400), fill=C["smoke"], anchor=anc)
        else:
            end_phase(im, d, r, f, total, kick=kick)
        chrome(im, d, f, total, src_line(r))
        return im.convert("RGB")
    return total, frame


def make_frames_table(r):
    ents = sorted(r["series_all"], key=lambda s: -s["value"])[:10]
    y0r, y1r = r["start"], r["year"]
    PER = min(1.0, 22.0 / max(1, y1r - y0r))
    T_RUN, T_HOLD = int((y1r - y0r) * PER * FPS) + FPS, int(3.5 * FPS)
    total = T_RUN + T_HOLD + T_END
    kick = f"РОСТ · {y0r}-{y1r}"

    def growth(e, t):
        p0 = e["points"][0][1]
        return (pts_val(e["points"], t) / p0 - 1) * 100 if p0 > 0 else 0

    def order_at(t):
        return {id(e): i for i, e in enumerate(sorted(ents, key=lambda e: -growth(e, t)))}

    def frame(f):
        im = Image.new("RGBA", (W, H), C["bone"])
        d = ImageDraw.Draw(im)
        if f < T_RUN + T_HOLD:
            t = min(float(y1r), y0r + f / (PER * FPS))
            y = simple_head(d, kick, f"{metric(r)}:", f"кто вырос сильнее с {y0r} года", r["source_full"])
            d.text((W - LX, y - 10), str(int(t)), font=F(110, 600), fill=C["ink"], anchor="ra")
            y += 120
            label(d, (LX, y), "СТРАНА", 22, C["smoke"])
            d.text((W - LX, y), f"РОСТ К {y0r}", font=F(22, 500), fill=C["smoke"], anchor="ra")
            y += 40
            o0, o1 = order_at(math_floor(t)), order_at(min(y1r, math_floor(t) + 1))
            u = ease(t - math_floor(t))
            rowh = (BOTTOM - 40 - y) / len(ents)
            gmax = max(abs(growth(e, t)) for e in ents) or 1
            for e in ents:
                pos = o0[id(e)] + (o1[id(e)] - o0[id(e)]) * u
                yy = y + pos * rowh
                g = growth(e, t)
                lead = pos < 0.5
                d.text((LX, yy + rowh * 0.32), e["name"], font=fit(d, e["name"], 32, 600, 300, 16), fill=C["graphite"] if lead else C["ink"], anchor="lm")
                bx0, bx1 = LX + 320, W - LX - 170
                d.rectangle([bx0, yy + rowh * 0.2, bx1, yy + rowh * 0.44], fill=C["line"])
                if g > 0:
                    d.rectangle([bx0, yy + rowh * 0.2, bx0 + (bx1 - bx0) * g / gmax, yy + rowh * 0.44], fill=C["graphite"] if lead else C["bar"])
                d.text((W - LX, yy + rowh * 0.32), f"{'+' if g >= 0 else '−'}{abs(g):,.0f}%".replace(",", NB), font=F(32, 600), fill=C["ink"], anchor="rm")
        else:
            end_phase(im, d, r, f, total, kick=kick)
        chrome(im, d, f, total, src_line(r))
        return im.convert("RGB")
    return total, frame


def make_frames_donutyr(r):
    """Доли по годам (образец 07): кольцо внутри группы стран, год в центре."""
    import math
    ents = sorted(r["series_all"], key=lambda s: -s["value"])[:7]
    y0r, y1r = r["start"], r["year"]
    PER = min(0.9, 20.0 / max(1, y1r - y0r))
    T_RUN, T_HOLD = int((y1r - y0r) * PER * FPS) + FPS, int(4 * FPS)
    total = T_RUN + T_HOLD + T_END
    kick = f"ДОЛИ · {y0r}-{y1r}"
    cols = ["#5C1A23", "#17171A", "#A9786A", "#6B6462", "#C08A80", "#A2646C", "#C9C1B6"] if C["bone"] == LIGHT["bone"] \
        else ["#E2B8A4", "#F2EFEA", "#C08A80", "#A2646C", "#D3B9B6", "#8E4A54", "#7E3A44"]

    def shares(t):
        v = [max(0, pts_val(e["points"], t)) if t >= e["points"][0][0] else 0 for e in ents]
        tot = sum(v) or 1
        return [x / tot for x in v]

    def frame(f):
        im = Image.new("RGBA", (W, H), C["bone"])
        d = ImageDraw.Draw(im)
        if f < T_RUN + T_HOLD:
            t = min(float(y1r), y0r + f / (PER * FPS))
            y = simple_head(d, kick, f"{metric(r)}:", f"доли {len(ents)} крупнейших", f"Доля каждой страны в сумме этих {len(ents)} стран. {r['source_full']}")
            CX, CY, R, RI = W // 2, (y + BOTTOM) // 2 - 40, 300, 185
            sh = shares(t)
            SS = 2
            img = Image.new("RGBA", ((2 * R + 8) * SS,) * 2, (0, 0, 0, 0))
            dd = ImageDraw.Draw(img)
            a0 = -90.0
            mids = []
            for i, x in enumerate(sh):
                if x > 0:
                    dd.pieslice([4 * SS, 4 * SS, img.width - 4 * SS, img.height - 4 * SS], a0, a0 + 360 * x, fill=cols[i])
                mids.append(a0 + 180 * x)
                a0 += 360 * x
            c = img.width / 2
            dd.ellipse([c - RI * SS, c - RI * SS, c + RI * SS, c + RI * SS], fill=C["bone"])
            img = img.resize((img.width // SS, img.height // SS), Image.LANCZOS)
            im.alpha_composite(img, (CX - img.width // 2, CY - img.height // 2))
            d.text((CX, CY), str(int(t)), font=F(80, 600), fill=C["ink"], anchor="mm")
            for i, e in enumerate(ents):
                if sh[i] < 0.025:
                    continue
                ang = math.radians(mids[i])
                lx, ly = CX + math.cos(ang) * (R + 40), CY + math.sin(ang) * (R + 34)
                anc = "lm" if math.cos(ang) > 0.15 else ("rm" if math.cos(ang) < -0.15 else "mm")
                d.text((lx, ly - 16), e["name"], font=fit(d, e["name"], 28, 600, 230, 16), fill=C["ink"], anchor=anc)
                d.text((lx, ly + 16), f"{sh[i] * 100:.0f}%", font=F(26, 500), fill=C["smoke"], anchor=anc)
            if f >= T_RUN:
                a = ease((f - T_RUN) / 8)
                s0, s1 = shares(y0r), shares(y1r)
                k = max(range(len(ents)), key=lambda i: s1[i] - s0[i])
                txt = f"{ents[k]['name']}: доля {s0[k] * 100:.0f}% в {y0r} году, {s1[k] * 100:.0f}% в {y1r}"
                punch_box(d, a, ["Сильнее всех выросла доля", txt])
        else:
            end_phase(im, d, r, f, total, kick=kick)
        chrome(im, d, f, total, src_line(r))
        return im.convert("RGB")
    return total, frame


def make_frames_slope(r):
    """Места в начале и в конце периода: кто поднялся, кто опустился."""
    ents = [e for e in r["series_all"] if e["points"][0][0] <= r["start"] + 2][:10]
    y0r, y1r = r["start"], r["year"]
    first = sorted(ents, key=lambda e: -e["points"][0][1])
    last = sorted(ents, key=lambda e: -e["points"][-1][1])
    r0 = {id(e): i for i, e in enumerate(first)}
    r1 = {id(e): i for i, e in enumerate(last)}
    T_A, T_B, T_HOLD = int(2.5 * FPS), int(len(ents) * 1.3 * FPS), int(4 * FPS)
    total = T_A + T_B + T_HOLD + T_END
    kick = f"МЕСТА · {y0r} И {y1r}"
    up = max(ents, key=lambda e: r0[id(e)] - r1[id(e)])

    def frame(f):
        im = Image.new("RGBA", (W, H), C["bone"])
        d = ImageDraw.Draw(im)
        if f < T_A + T_B + T_HOLD:
            y = simple_head(d, kick, f"{metric(r)}:", f"кто поднялся с {y0r} года", r["source_full"])
            d.text((LX, y), str(y0r), font=F(56, 600), fill=C["smoke"])
            d.text((W - LX, y), str(y1r), font=F(56, 600), fill=C["ink"], anchor="ra")
            ty = y + 90
            rowh = (1330 - 20 - ty) / len(ents)  # ниже 1350 итоговая плашка
            xl, xr = LX + 300, W - LX - 300
            for e in ents:
                ya = ty + r0[id(e)] * rowh + rowh / 2
                d.text((xl - 20, ya), f"{r0[id(e)] + 1}. {e['name']}", font=fit(d, f"{r0[id(e)] + 1}. {e['name']}", 28, 500, 270, 14), fill=C["smoke"], anchor="rm")
            order = sorted(ents, key=lambda e: r1[id(e)], reverse=True)
            step = T_B / len(ents)
            for j, e in enumerate(order):
                u = ease((f - T_A - j * step) / (0.7 * step))
                if u <= 0:
                    continue
                ya = ty + r0[id(e)] * rowh + rowh / 2
                yb = ty + r1[id(e)] * rowh + rowh / 2
                mv = r0[id(e)] - r1[id(e)]
                colr = C["graphite"] if e is up else (C["ink"] if mv > 0 else C["bar"])
                xb = xl + (xr - xl) * u
                d.line([xl, ya, xb, ya + (yb - ya) * u], fill=colr, width=8 if e is up else 5)
                d.ellipse([xl - 9, ya - 9, xl + 9, ya + 9], fill=colr)
                if u >= 1:
                    d.ellipse([xr - 9, yb - 9, xr + 9, yb + 9], fill=colr)
                    lab = f"{r1[id(e)] + 1}. {e['name']}"
                    d.text((xr + 20, yb - 12), lab, font=fit(d, lab, 28, 600, 270, 14), fill=colr if e is up else C["ink"], anchor="lm")
                    tag_ = (f"+{mv}" if mv > 0 else (str(mv) if mv < 0 else "=")) + " · " + e["text"]
                    d.text((xr + 20, yb + 18), tag_, font=fit(d, tag_, 22, 400, 270, 12), fill=C["smoke"], anchor="lm")
            if f >= T_A + T_B:
                a = ease((f - T_A - T_B) / 8)
                punch_box(d, a, ["Сильнее всех поднялась", f"{up['name']}: с {r0[id(up)] + 1}-го на {r1[id(up)] + 1}-е место"])
        else:
            end_phase(im, d, r, f, total, kick=kick)
        chrome(im, d, f, total, src_line(r))
        return im.convert("RGB")
    return total, frame


def math_floor(t):
    return int(t // 1)


# ---------- доли: круговая диаграмма ----------
def make_frames_donut(r):
    segs = r["top"][:5]
    t10 = r.get("top10", r["top"])
    shares = [x["share"] for x in segs] + [r["rest"]]
    T_S, T_TB = int(2.8 * FPS), int(7 * FPS)
    total = len(segs) * T_S + int(2 * FPS) + T_TB + T_END
    R, RI = 360, 205
    SS = 2

    def donut(prog):
        S = (2 * R + 8) * SS
        img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        dd = ImageDraw.Draw(img)
        a0 = -90.0
        box = [4 * SS, 4 * SS, S - 4 * SS, S - 4 * SS]
        for i, sh in enumerate(shares):
            u = max(0, min(1, prog - i))
            if u <= 0:
                break
            dd.pieslice(box, a0, a0 + 360 * sh / 100 * ease(u),
                        fill=C["rest"] if i == len(segs) else C["seg"][i % 5])
            a0 += 360 * sh / 100
        c = S / 2
        dd.ellipse([c - RI * SS, c - RI * SS, c + RI * SS, c + RI * SS], fill=C["bone"])
        return img.resize((S // SS, S // SS), Image.LANCZOS)

    def frame(f):
        im = Image.new("RGBA", (W, H), C["bone"])
        d = ImageDraw.Draw(im)
        if f < total - T_TB - T_END:
            hy = draw_header(d, r, sub=r["hook_text"])
            CX, CY = W // 2, hy + R
            k = min(len(segs), f // T_S)
            u = (f - k * T_S) / (0.6 * T_S)
            prog = k + min(1, u) if k < len(segs) else len(segs) + min(1, (f - len(segs) * T_S) / FPS)
            dn = donut(prog)
            im.alpha_composite(dn, (CX - dn.width // 2, CY - dn.height // 2))
            if k < len(segs):
                x = segs[k]
                a = ease(u)
                im.alpha_composite(fade(flag(x["iso2"], 80), a), (CX - 55, CY - 150))
                d.text((CX, CY + 10), x["text"], font=F(110, 600), fill=hexa(C["graphite"], a), anchor="mm")
                d.text((CX, CY + 100), x["name"], font=fit(d, x["name"], 40, 500, 2 * RI - 40), fill=hexa(C["ink"], a), anchor="mm")
            else:
                d.text((CX, CY - 30), f"{num1(r['rest'])}%", font=F(110, 600), fill=C["graphite"], anchor="mm")
                d.text((CX, CY + 54), "все остальные", font=F(40, 500), fill=C["ink"], anchor="mm")
                d.text((CX, CY + 104), f"{r['countries'] - len(segs)} стран", font=F(36, 400), fill=C["smoke"], anchor="mm")
            ly0 = CY + R + 24
            for i in range(min(k, len(segs))):
                x = segs[i]
                cx = LX + (i % 2) * ((W - 2 * LX) // 2 + 10)
                y = ly0 + (i // 2) * 54
                d.rectangle([cx, y + 10, cx + 28, y + 38], fill=C["seg"][i % 5])
                im.alpha_composite(flag(x["iso2"], 30), (cx + 40, y + 4))
                d.text((cx + 92, y + 24), x["name"], font=fit(d, x["name"], 32, 500, 220, 14), fill=C["ink"], anchor="lm")
                d.text((cx + (W - 2 * LX) // 2 - 20, y + 24), x["text"], font=F(32, 600), fill=C["ink"], anchor="rm")
        elif f < total - T_END:
            m = f - (total - T_TB - T_END)
            yy = draw_header(d, r, sub=f"Топ-{len(t10)} экспортёров · {r['year']} год")
            table(im, d, [(x["name"], x["iso2"], x["share"], x["text"]) for x in t10], "country", yy, 1330,
                  lambda i: ease((m - i * 2) / 8))
            punch_box(d, ease((m - 36) / 8), [f"Топ-5 вместе: {num1(r['top_sum'])}%",
                                              f"Остальные {r['countries'] - len(segs)} стран: {num1(r['rest'])}%"])
        else:
            end_phase(im, d, r, f, total)
        chrome(im, d, f, total, src_line(r))
        return im.convert("RGB")
    return total, frame


# ---------- сравнение: №1 против следующих вместе ----------
def make_frames_compare(r):
    top = r["top"]
    k = compare_k(r)
    others = top[1:1 + k]
    v0 = top[0]["value"]
    acc = sum(x["value"] for x in others)
    unit = r["unit"]
    kind = kind_of(r)
    rng = f"№2–№{k + 1}"
    STEP = int(2.0 * FPS)
    T_B = int(1.2 * FPS) + k * STEP
    T_R = int(6 * FPS)
    total = T_B + T_R + T_END
    BW = W - 2 * LX
    kick = "СРАВНЕНИЕ · " + kicker(r).split(" · ")[1]
    sub = f"№1 против {k} следующих мест вместе"

    def frame(f):
        im = Image.new("RGBA", (W, H), C["bone"])
        d = ImageDraw.Draw(im)
        if f < total - T_END:
            y = draw_header(d, r, kick=kick, sub=sub) + 10
            a = ease(f / 8)
            tw = 170 if kind == "company" else 90
            im.alpha_composite(fade(tile(kind, top[0]["name"], top[0]["iso2"], tw, 68), a), (LX, y))
            d.text((LX + tw + 22, y + 34), f"№1 {top[0]['name']}", font=fit(d, f"№1 {top[0]['name']}", 48, 600, 500),
                   fill=hexa(C["ink"], a), anchor="lm")
            d.text((W - LX, y + 34), top[0]["text"], font=F(50, 600), fill=hexa(C["ink"], a), anchor="rm")
            bw = int(BW * ease(f / 24))
            d.rectangle([LX, y + 90, LX + max(bw, 3), y + 250], fill=C["graphite"])
            y2 = y + 300
            t0 = int(1.2 * FPS)
            shown = min(k, (f - t0) // STEP + 1) if f >= t0 else 0
            part = (f - t0 - (shown - 1) * STEP) / 12 if shown else 0
            cur = sum(x["value"] for x in others[:max(0, shown - 1)]) + (others[shown - 1]["value"] * ease(part) if shown else 0)
            d.text((LX, y2 + 34), f"{rng} вместе", font=F(48, 600), fill=C["ink"], anchor="lm")
            d.text((W - LX, y2 + 34), short(cur, unit) if shown else "", font=F(50, 600), fill=C["ink"], anchor="rm")
            x0 = LX
            for i in range(shown):
                w_ = BW * others[i]["value"] / v0 * (ease(part) if i == shown - 1 else 1)
                d.rectangle([int(x0), y2 + 90, max(int(x0), int(x0 + w_) - 4), y2 + 250], fill=C["seg"][1 + i % 4])
                x0 += w_
            d.rectangle([LX, y2 + 90, W - LX, y2 + 250], outline=C["line"], width=3)
            ly = y2 + 300
            if f < T_B:
                row = min(84, (BOTTOM - ly) // max(1, k))
                for i in range(shown):
                    x = others[i]
                    yy = ly + i * row
                    d.rectangle([LX, yy + 14, LX + 34, yy + 48], fill=C["seg"][1 + i % 4])
                    tw2 = 120 if kind == "company" else 64
                    im.alpha_composite(tile(kind, x["name"], x["iso2"], tw2, 48), (LX + 50, yy + 7))
                    nx = LX + 50 + tw2 + 18
                    d.text((nx, yy + 31), f"№{i + 2} {x['name']}", font=fit(d, f"№{i + 2} {x['name']}", 40, 500, W - LX - nx - 230),
                           fill=C["ink"], anchor="lm")
                    d.text((W - LX, yy + 31), x["text"], font=F(40, 600), fill=C["ink"], anchor="rm")
            else:
                b = ease((f - T_B) / 8)
                d.text((LX, ly), f"{top[0]['name']} больше,", font=fit(d, f"{top[0]['name']} больше,", 84, 600, BW),
                       fill=hexa(C["graphite"], b))
                d.text((LX, ly + 100), f"чем {rng} вместе", font=F(84, 600), fill=hexa(C["graphite"], b))
                d.text((LX, ly + 230), f"Разница: {short(v0 - acc, unit)}", font=F(56, 500), fill=hexa(C["ink"], b))
        else:
            end_phase(im, d, r, f, total, kick=kick)
        chrome(im, d, f, total, src_line(r))
        return im.convert("RGB")
    return total, frame


# ---------- гонка: как менялись места по годам ----------
def make_frames_race(r):
    ents = r["series_all"][:10]
    unit = r["unit"]
    y0r, y1r = r["start"], r["year"]
    nyrs = y1r - y0r
    PER = min(1.15, 25.0 / max(1, nyrs))
    T_RUN, T_HOLD, T_RES = int(nyrs * PER * FPS), int(1.2 * FPS), int(5 * FPS)
    total = T_RUN + T_HOLD + T_RES + T_END
    hl = next((x for x in ents if x.get("hl")), None)
    kick = f"ГОНКА · {y0r}-{y1r}"
    sub = f"{r['source']} · нынешняя десятка · кто выйдет вперёд?"

    def val(e, t):
        pts = e["points"]
        if t <= pts[0][0]:
            return pts[0][1] if t >= pts[0][0] - 0.01 else 0.0
        for (a, b), (c, d_) in zip(pts, pts[1:]):
            if a <= t <= c:
                return b + (d_ - b) * (t - a) / (c - a)
        return pts[-1][1]

    def ranks(yr):
        order = sorted(range(len(ents)), key=lambda i: -val(ents[i], yr))
        return {i: k for k, i in enumerate(order)}

    RK = {yr: ranks(yr) for yr in range(y0r, y1r + 1)}
    leader0 = ents[min(RK[y0r], key=RK[y0r].get)]
    leader1 = ents[min(RK[y1r], key=RK[y1r].get)]

    def board(im, d, t, top_y, bottom):
        ROW = (bottom - top_y) // len(ents)
        bh = ROW - 18
        NX, BX0, BX1 = LX, LX + 300, W - LX - 190
        yr = int(min(t, y1r - 1)) if t < y1r else y1r
        u = ease((t - yr) / 0.6) if t < y1r else 0
        ra, rb = RK[yr], RK[min(yr + 1, y1r)]
        vals = [val(e, t) for e in ents]
        vmax = max(vals) * 1.03 or 1
        for i, e in enumerate(ents):
            pos = ra[i] + (rb[i] - ra[i]) * u
            y = top_y + pos * ROW
            im.alpha_composite(flag(e["iso2"], 40), (NX, int(y + bh / 2 - 21)))
            d.text((NX + 68, y + bh / 2), e["name"], font=fit(d, e["name"], 34, 500, BX0 - NX - 78, 14), fill=C["ink"], anchor="lm")
            bw = int((BX1 - BX0) * vals[i] / vmax)
            colr = C["graphite"] if (e is hl or (hl is None and ra[i] == 0)) else C["bar"]
            d.rectangle([BX0, int(y), BX0 + max(bw, 3), int(y + bh)], fill=colr)
            d.text((BX0 + max(bw, 3) + 12, y + bh / 2), short(vals[i], unit), font=F(32, 600), fill=C["ink"], anchor="lm")

    def frame(f):
        im = Image.new("RGBA", (W, H), C["bone"])
        d = ImageDraw.Draw(im)
        if f < T_RUN + T_HOLD:
            ty = draw_header(d, r, kick=kick, sub=sub)
            t = y0r + min(1, f / T_RUN) * nyrs
            board(im, d, t, ty, 1370)
            # шкала времени под гонкой
            d.text((LX, 1478), str(int(t)), font=F(110, 600), fill=C["graphite"], anchor="ls")
            x0, x1, yy = LX + 300, W - LX, 1405
            d.line([x0, yy, x1, yy], fill=C["line"], width=6)
            d.line([x0, yy, x0 + (x1 - x0) * (t - y0r) / max(1, nyrs), yy], fill=C["graphite"], width=6)
            d.text((x0, yy + 18), str(y0r), font=F(26, 500), fill=C["smoke"], anchor="lt")
            d.text((x1, yy + 18), str(y1r), font=F(26, 500), fill=C["smoke"], anchor="rt")
        elif f < total - T_END:
            m = f - T_RUN - T_HOLD
            ty = draw_header(d, r, kick=kick, sub=sub)
            board(im, d, y1r, ty, 1320)
            first = (f"Лидер весь период: {leader1['name']}" if leader0 is leader1
                     else f"Лидер в {y0r}: {leader0['name']}, в {y1r}: {leader1['name']}")
            punch_box(d, ease(m / 8), [first, r["hook_text"]])
        else:
            end_phase(im, d, r, f, total, kick=kick)
        chrome(im, d, f, total, src_line(r))
        return im.convert("RGB")
    return total, frame


# ---------- подписи ----------
# ---------- «Рынки за день» ----------
# 01.12: соцсети смотрят графики экономики, а Telegram про новости рынков, и зритель не видел, что его там ждёт.
# Этот ролик показывает сам продукт канала: итоги торгов и три главные новости из утренней сводки. Данные пишет
# scripts/market.py в tg/evening.json (вторник-суббота, 01:20 по Дубаю), новости берутся из поста «Главное за ночь».
EVENING = os.path.join(ROOT, "tg", "evening.json")
RISE, FALL = "#2F5D4E", "#C4432F"
MKT_NAMES = {"^GSPC": "S&P 500", "^IXIC": "Nasdaq", "^DJI": "Dow Jones", "^GDAXI": "Германия, DAX", "^N225": "Япония, Nikkei",
             "^HSI": "Гонконг, Hang Seng", "BZ=F": "Нефть Brent", "GC=F": "Золото", "SI=F": "Серебро", "BTC-USD": "Биткоин", "^TNX": "Доходность UST 10 лет"}
MKT_ORDER = ["^GSPC", "^IXIC", "^DJI", "^GDAXI", "^N225", "^HSI", "BZ=F", "GC=F", "BTC-USD", "^TNX"]


def pct_ru(v, d=2):
    return ("+" if v > 0 else "−" if v < 0 else "") + f"{abs(v):.{d}f}".replace(".", ",") + "%"


def digest_lines():
    """Три первые строки свежей сводки «Главное за ночь» из открытого канала. Нет сводки: ролик выходит без этого экрана."""
    try:
        from tg_dump import dump
        now = dt.datetime.now(dt.timezone.utc)
        for m in reversed(dump(4)):
            if not m["text"].startswith("☀️ Главное за ночь"):
                continue
            if now - dt.datetime.fromisoformat(m["t"]).replace(tzinfo=dt.timezone.utc) > dt.timedelta(hours=30):
                return []
            return [l.lstrip("• ").strip() for l in m["text"].split("\n") if l.strip().startswith("•")][:3]
    except Exception as e:  # noqa: BLE001
        log(f"Сводка из Telegram не прочитана: {e!r}")
    return []


def markets_reel(st, max_age_h=17):
    """Ролик по итогам вчерашних торгов, если данные свежие и такого ролика ещё не было."""
    if not os.path.exists(EVENING):
        return None
    ev = json.load(open(EVENING, encoding="utf-8"))
    rid = "mkt_day_" + ev["day"]
    if time.time() - ev.get("t", 0) > max_age_h * 3600 or any(p["id"] == rid for p in st["posted"]):
        return None
    by = {x["t"]: x for x in ev["rows"]}
    rows = [dict(by[t], name=MKT_NAMES[t]) for t in MKT_ORDER if t in by]
    if len(rows) < 6:
        return None
    return {"id": rid, "block": "markets", "fmt": "markets", "label": ev["label"], "wd": ev.get("wd", ""), "rows": rows,
            "news": digest_lines(), "source_full": "Yahoo Finance, цены закрытия"}


def mkt_change(x):
    if "bp" in x:
        return ("+" if x["bp"] > 0 else "−" if x["bp"] < 0 else "") + f"{abs(x['bp'])} б.п."
    return pct_ru(x["chg"])


def mkt_hook(r):
    """Самое сильное движение дня и S&P 500: «Нефть Brent −7,76%, S&P 500 +0,65%»."""
    rows = [x for x in r["rows"] if "bp" not in x]
    top = max(rows, key=lambda x: abs(x["chg"]))
    sp = next((x for x in rows if x["t"] == "^GSPC"), rows[0])
    parts = [f"{top['name']} {pct_ru(top['chg'])}"] + ([f"{sp['name']} {pct_ru(sp['chg'])}"] if sp is not top else [])
    return ", ".join(parts)


def make_frames_markets(r):
    rows, news = r["rows"], r["news"]
    n = len(rows)
    PER = 0.75
    T_ROWS, T_HOLD = int((0.6 + n * PER) * FPS), int(3.0 * FPS)
    T_NEWS = int((2.4 * len(news) + 2.0) * FPS) if news else 0
    total = T_ROWS + T_HOLD + T_NEWS + T_END
    kick = f"ИТОГИ ТОРГОВ · {r['label'].upper()}"
    top = max((x for x in rows if "bp" not in x), key=lambda x: abs(x["chg"]))
    vmax = max(abs(x["chg"]) for x in rows if "bp" not in x) or 1
    src = f"Источник: {r['source_full']}."

    def frame(f):
        im = Image.new("RGBA", (W, H), C["bone"])
        d = ImageDraw.Draw(im)
        if f < T_ROWS + T_HOLD:
            y = simple_head(d, kick, "Рынки за день", mkt_hook(r), None)
            rh = min(96, (BOTTOM - 150 - y) / n)
            for i, x in enumerate(rows):
                t0 = (0.6 + i * PER) * FPS
                if f < t0:
                    continue
                u = ease((f - t0) / (0.5 * FPS))
                ry = y + i * rh
                colr = C["smoke"] if x["chg"] == 0 else (RISE if x["chg"] > 0 else FALL)
                d.line([LX, ry + rh - 1, W - LX, ry + rh - 1], fill=C["line"], width=2)
                d.text((LX, ry + rh / 2), x["name"], font=fit(d, x["name"], 40, 500, 430), fill=C["ink"], anchor="lm")
                d.text((W - LX - 250, ry + rh / 2), x["value"], font=F(36, 400), fill=C["smoke"], anchor="rm")
                d.text((W - LX, ry + rh / 2 - 6), mkt_change(x), font=F(44, 600), fill=colr, anchor="rm")
                if "bp" not in x:  # полоска под изменением: длина по размеру движения
                    bw = 220 * min(1, abs(x["chg"]) / vmax) * u
                    d.rectangle([W - LX - bw, ry + rh - 14, W - LX, ry + rh - 8], fill=colr)
            if f >= T_ROWS:
                a = ease((f - T_ROWS) / 8)
                punch_box(d, a, ["Сильнее всего за день", f"{top['name']} {pct_ru(top['chg'])}"], y=BOTTOM - 130)
        elif f < T_ROWS + T_HOLD + T_NEWS:
            g = f - T_ROWS - T_HOLD
            y = simple_head(d, kick, "Главное за ночь", "три новости из ленты @osnovafin", None) + 10
            fn = F(42, 500)
            for i, t in enumerate(news):
                t0 = (0.3 + i * 2.4) * FPS
                if g < t0:
                    break
                d.rectangle([LX, y + 8, LX + 10, y + 46], fill=C["graphite"])
                lines = wrap(d, t, fn, W - 2 * LX - 40)[:5]
                for l in lines:
                    d.text((LX + 40, y), l, font=fn, fill=C["ink"])
                    y += 56
                y += 44
        else:
            simple_head(d, kick, "Рынки за день", mkt_hook(r), None)
            end_card(im, d, ease((f - (total - T_END)) / 6))
        chrome(im, d, f, total, src)
        return im.convert("RGB")
    return total, frame


# ---------- «Экономика страны за минуту» ----------
# 05.12: длинный формат около 55 секунд. Заставка на стоковом видео города (Pixabay), затем 6 глав по 7,5 секунды
# со сменой фона (светлый и тёмный по очереди, шторка снизу вверх), итоговая сетка из 6 чисел и финальная карточка.
# Данные: bank/country.json (scripts/build_country.py, Всемирный банк).
COUNTRY = os.path.join(BANK, "country.json")
STOCK = os.path.join(ASSETS, "stock")
RISE, FALL = "#2F5D4E", "#C4432F"  # только рост и падение (раздел 15 проекта)


def load_country():
    if not os.path.exists(COUNTRY):
        return []
    return json.load(open(COUNTRY, encoding="utf-8"))


def country_pick(st, cis=None):
    """cis=None: любая страна по порядку банка (13.12: формат дал больше всего подписок, идёт с диктором)."""
    recent = {p["id"] for p in st["posted"][-150:]}
    pool = [r for r in load_country() if (cis is None or r["cis"] == cis) and r["id"] not in recent]
    used = {p["id"]: p["at"] for p in st["posted"]}
    # сначала страны, которых ещё не было, по размеру экономики (место по ВВП), затем давно не выходившие
    gdp_rank = lambda r: next((c.get("rank") or 999 for c in r["chapters"] if c["code"] == "NY.GDP.MKTP.CD"), 999)  # noqa: E731
    pool.sort(key=lambda r: (used.get(r["id"], ""), gdp_rank(r)))
    return dict(pool[0], fmt="country") if pool else None


class StockVideo:
    """Кадры стокового ролика по порядку через ffmpeg; при запросе кадра назад поток открывается заново."""

    def __init__(self, path):
        self.path, self.p, self.k, self.last = path, None, -1, None

    def frame(self, k):
        if not os.path.exists(self.path):
            return None
        if self.p is None or k < self.k:
            if self.p:
                self.p.kill()
            # 13.12: горизонтальные вставки обрезаются по центру до 9:16 (раньше растягивались), короткие зацикливаются
            self.p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-stream_loop", "-1", "-i", self.path, "-an", "-f", "rawvideo",
                                       "-pix_fmt", "rgb24", "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS}",
                                       "-"], stdout=subprocess.PIPE)
            self.k = -1
        while self.k < k:
            buf = self.p.stdout.read(W * H * 3)
            if len(buf) < W * H * 3:
                return self.last
            self.last = Image.frombytes("RGB", (W, H), buf)
            self.k += 1
        return self.last


def c_val(ch, v):
    u = {"people": "num"}.get(ch["unit"], ch["unit"])
    if u == "usd100":  # «из $100 выручки»
        return "$" + str(int(round(v)))
    if u == "usd_int":
        return "$" + f"{int(round(v)):,}".replace(",", NB)
    if u == "pct":
        return ("+" if v > 0 and ch["kind"] == "cols" and "Рост" in ch["title"] else "") + num1(round(v, 1)).replace("-", "−") + "%"
    return fmt(round(v) if u == "usd_pc" else v, u)


def c_sub(ch):
    if ch.get("sub"):
        return ch["sub"]
    pts = ch["points"]
    if ch.get("rank"):
        return f"{ch['rank']}-е место в мире · {ch['rank_year']} год"
    return f"{ch['year']} год"


def c_note(ch):
    if "note" in ch:
        return ch["note"]
    pts = ch["points"]
    if ch["kind"] == "line":
        y0, v0 = pts[0]
        r = ch["value"] / v0 if v0 else 0
        if r >= 1.15:
            return f"С {y0} года выросло {times(r)}"
        if r <= 0.87:
            return f"С {y0} года снизилось на {num1((1 - r) * 100)}%"
        return f"С {y0} года почти без изменений"
    last = [v for _, v in pts[-10:]]
    return f"В среднем за {len(last)} лет: {num1(round(sum(last) / len(last), 1)).replace('-', '−')}% в год"


def make_frames_country(r):
    chs = r["chapters"]
    # 06.12: Instagram API не принимает ролик длиннее примерно 50 секунд (проверено: 45 с проходит, 52 и 56 с нет,
    # ProcessingFailedError на загрузке). Поэтому 6 глав по 5,5 с, всего около 44 с.
    T_IN, T_SUM = int(3.5 * FPS), int(3 * FPS)
    T_CHS = [int(5.5 * FPS)] * len(chs)
    # 13.12: с голосом диктора (scripts/voice.py) длина заставки, глав и финала подстраивается под реплики.
    vd = r.get("_voice")
    if vd and len(vd) == len(chs) + 2:
        T_IN = max(int(3.0 * FPS), int((vd[0] + 0.45) * FPS))
        T_CHS = [max(int(3.6 * FPS), int((x + 0.55) * FPS)) for x in vd[1:-1]]
        T_SUM = max(int(2.5 * FPS), int((vd[-1] + 0.5) * FPS) - T_END)
    CH0 = [T_IN + sum(T_CHS[:j]) for j in range(len(chs) + 1)]  # кадр начала каждой главы, последний: начало итога
    total = CH0[-1] + T_SUM + T_END
    r["_voice_at"] = [0.25] + [(c + 8) / FPS for c in CH0]  # когда звучит каждая реплика, секунды
    # 13.12: тот же движок глав собирает «Как зарабатывает компания» (bank/company.json): тексты заставки и итога,
    # логотип вместо флага и стоковые вставки приходят из записи. broll: видео под тёмными главами, затемнённые цветом фона.
    broll = [StockVideo(p_) for p_ in (r.get("broll") or [os.path.join(STOCK, f"{r.get('iso2', '')}.mp4")]) if os.path.exists(p_)]
    vid = broll[0] if broll else StockVideo("")
    src = r.get("src_line") or f"Источник: {r['source_full']}, 2000-{max(c['year'] for c in chs)}."
    state = {"theme": None, "prev": None}
    WIPE = 10

    def theme(name):
        if state["theme"] != name:
            set_theme(name)
            state["theme"] = name

    def intro(f):
        theme("dark")
        bg = vid.frame(f)
        im = Image.new("RGBA", (W, H), C["bone"])
        if bg:
            im = bg.convert("RGBA")
            im.alpha_composite(Image.new("RGBA", (W, H), hexa(C["bone"], 0.62)))
        d = ImageDraw.Draw(im)
        a = ease(f / 12)
        label(d, (LX, HEAD_Y + 20), r.get("intro_label") or f"ЭКОНОМИКА ЗА МИНУТУ · {len(chs)} ГРАФИКОВ", 28, hexa(C["ink"], a))
        lg = logo_img(r["logo"]) if r.get("logo") else None
        fl = on_white(lg, 150, 150, 18) if lg else flag(r["iso2"], 96) if r.get("iso2") else None
        if fl:
            im.alpha_composite(fade(fl, a), (LX, 500 if lg else 560))
        big = F(132, 600)
        for i, ln in enumerate(r.get("intro_lines") or ["Экономика", r["gen"]]):
            d.text((LX, 700 + i * 150), ln, font=fit(d, ln, 132, 600, W - 2 * LX), fill=hexa(C["ink"], ease((f - 6 - i * 6) / 12)))
        d.rectangle([LX, 1030, LX + 420 * ease((f - 20) / 20), 1036], fill=C["graphite"])
        d.text((LX, 1070), r.get("intro_sub") or "ВВП, доходы, инфляция, экспорт, резервы", font=F(36, 400), fill=hexa(C["ink"], ease((f - 26) / 12)))
        chrome(im, d, f, total, src)
        return im

    def chapter(j, f):
        ch = chs[j]
        theme("light" if j % 2 == 0 else "dark")
        im = Image.new("RGBA", (W, H), C["bone"])
        if j % 2 == 1 and len(broll) > 0:  # вставка: стоковое видео под тёмной главой
            bgv = broll[(j // 2 + 1) % len(broll)].frame(f)
            if bgv:
                im = bgv.convert("RGBA")
                im.alpha_composite(Image.new("RGBA", (W, H), hexa(C["bone"], 0.80)))
        d = ImageDraw.Draw(im)
        label(d, (LX, HEAD_Y + 10), f"{j + 1:02d} / {len(chs):02d} · {r['name'].upper()}", 26, C["smoke"])
        d.text((LX, HEAD_Y + 50), ch["title"], font=fit(d, ch["title"], 60, 600, W - 2 * LX), fill=C["ink"])
        u = ease(f / (1.1 * FPS))
        v = ch["value"] * u
        d.text((LX - 6, HEAD_Y + 140), c_val(ch, v), font=fit(d, c_val(ch, ch["value"]), 150, 600, W - 2 * LX), fill=C["ink"])
        d.text((LX, HEAD_Y + 330), c_sub(ch), font=F(36, 400), fill=C["smoke"])
        x0, x1, y0, y1 = LX, W - LX, HEAD_Y + 430, BOTTOM - 150
        pts = ch["points"] if ch["kind"] == "line" else ch.get("points", [])[-12:]
        vals = [p[1] for p in pts] or [0]
        g = ease((f - 8) / (2.6 * FPS))
        if ch["kind"] == "split":
            # из $100 выручки: строки «куда ушло», последняя (прибыль) выделена
            parts_ = ch["parts"]
            rh_ = min(230, (y1 - y0) / len(parts_))
            mx = max(abs(p_[1]) for p_ in parts_) or 1
            for i, (lab_, val_) in enumerate(parts_):
                a = ease(g * len(parts_) * 1.4 - i)
                if a <= 0:
                    continue
                yy = y0 + i * rh_
                last = i == len(parts_) - 1
                d.text((x0, yy + 6), lab_, font=F(44, 600 if last else 400), fill=hexa(C["ink"], a))
                bw_ = (x1 - x0 - 230) * abs(val_) / mx * a
                col = (RISE if val_ >= 0 else FALL) if last else C["smoke"]
                d.rectangle([x0, yy + 74, x0 + max(6, bw_), yy + 74 + 84], fill=hexa(col, 1))
                d.text((x0 + max(6, bw_) + 22, yy + 116), ("−$" if val_ < 0 else "$") + str(int(round(abs(val_) * a))), font=F(64, 600), fill=hexa(C["ink"], a), anchor="lm")
        elif ch["kind"] == "line":
            lo, hi = min(0, min(vals)), max(vals)
            X = lambda i: x0 + (x1 - x0) * i / (len(pts) - 1)  # noqa: E731
            Y = lambda v_: y1 - (y1 - y0) * (v_ - lo) / ((hi - lo) or 1)  # noqa: E731
            t = g * (len(pts) - 1)
            i0 = int(t)
            line = [(X(i), Y(vals[i])) for i in range(i0 + 1)]
            if i0 < len(pts) - 1:
                line.append((X(t), Y(vals[i0] + (vals[i0 + 1] - vals[i0]) * (t - i0))))
            if len(line) > 1:
                ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                ImageDraw.Draw(ov).polygon(line + [(line[-1][0], y1), (x0, y1)], fill=hexa(C["graphite"], 0.10))
                im.alpha_composite(ov)
                d.line(line, fill=C["graphite"], width=8, joint="curve")
                hx, hy = line[-1]
                d.ellipse([hx - 13, hy - 13, hx + 13, hy + 13], fill=C["graphite"])
            d.line([x0, y1, x1, y1], fill=C["line"], width=2)
            for i in (0, len(pts) - 1):
                d.text((X(i), y1 + 14), str(pts[i][0])[:4], font=F(26, 500), fill=C["smoke"], anchor="lt" if i == 0 else "rt")
        else:
            y1 = y1 - 40  # место под подписи отрицательных столбцов
            pos, neg = max(0, max(vals)), max(0, -min(vals))
            zero = y0 + (y1 - y0) * pos / ((pos + neg) or 1)
            bw = (x1 - x0) / len(pts)
            growth = "Рост" in ch["title"] or ch.get("signed")
            for i, (yr, val) in enumerate(pts):
                a = ease(g * len(pts) - i)
                if a <= 0:
                    continue
                h = (y1 - y0) * abs(val) / ((pos + neg) or 1) * a
                cx = x0 + bw * (i + 0.5)
                col = (RISE if val >= 0 else FALL) if growth else C["graphite"]
                top, bot = (zero - h, zero) if val >= 0 else (zero, zero + h)
                d.rectangle([cx - bw * 0.36, top, cx + bw * 0.36, bot], fill=hexa(col, 1))
                lab = c_val(ch, val) if growth else num1(round(val, 1)).replace("-", "−")
                d.text((cx, top - 8 if val >= 0 else bot + 8), lab, font=F(22, 600), fill=hexa(C["ink"], a), anchor="mb" if val >= 0 else "mt")
                d.text((cx, y1 + 54), f"'{str(yr)[2:]}", font=F(22, 500), fill=C["smoke"], anchor="mt")
            d.line([x0, zero, x1, zero], fill=C["smoke"], width=2)
        a = ease((f - min(2.9 * FPS, T_CHS[j] - 1.6 * FPS)) / 10)
        note = c_note(ch)
        if a > 0 and note:
            d.rectangle([LX, BOTTOM - 96, LX + d.textlength(note, font=F(38, 600)) + 48, BOTTOM - 20], fill=hexa(C["graphite"], a))
            d.text((LX + 24, BOTTOM - 58), note, font=F(38, 600), fill=hexa(C["bone"], a), anchor="lm")
        chrome(im, d, CH0[j] + f, total, src)
        return im

    def summary(f):
        theme("dark")
        im = Image.new("RGBA", (W, H), C["bone"])
        d = ImageDraw.Draw(im)
        label(d, (LX, HEAD_Y + 10), f"{r['name'].upper()} · ИТОГ", 26, C["smoke"])
        st_ = r.get("sum_title") or f"Экономика {r['gen']} в цифрах"
        d.text((LX, HEAD_Y + 50), st_, font=fit(d, st_, 58, 600, W - 2 * LX), fill=C["ink"])
        cw, rh = (W - 2 * LX - 24) / 2, 250
        for j, ch in enumerate(chs):
            a = ease((f - j * 4) / 10)
            x, y = LX + (j % 2) * (cw + 24), HEAD_Y + 170 + (j // 2) * (rh + 20)
            d.rectangle([x, y, x + cw, y + rh], outline=hexa(C["line"], a), width=2)
            d.text((x + 24, y + 28), ch["title"], font=fit(d, ch["title"], 28, 400, cw - 48), fill=hexa(C["smoke"], a))
            d.text((x + 24, y + 80), c_val(ch, ch["value"]), font=fit(d, c_val(ch, ch["value"]), 64, 600, cw - 48), fill=hexa(C["ink"], a))
            d.text((x + 24, y + 175), c_sub(ch).replace(" · ", ", "), font=fit(d, c_sub(ch).replace(" · ", ", "), 24, 400, cw - 48), fill=hexa(C["smoke"], a))
        chrome(im, d, CH0[-1] + f, total, src)
        return im

    def frame(f):
        if f < T_IN:
            im = intro(f)
        elif f < CH0[-1]:
            j = max(i for i in range(len(chs)) if CH0[i] <= f)
            k, T_CH = f - CH0[j], T_CHS[j]
            im = chapter(j, k)
            if k < WIPE and state["prev"] is not None:  # шторка: новая глава поднимается снизу
                cut = int(H * (1 - ease((k + 1) / WIPE)))
                old = state["prev"].crop((0, 0, W, cut))
                im.paste(old, (0, 0))
            if k == T_CH - 1:
                state["prev"] = im.copy()
        elif f < total - T_END:
            im = summary(f - CH0[-1])
        else:
            theme("dark")
            im = Image.new("RGBA", (W, H), C["bone"])
            d = ImageDraw.Draw(im)
            end_card(im, d, ease((f - (total - T_END)) / 6))
            chrome(im, d, f, total, src)
        if f == T_IN - 1:
            state["prev"] = im.copy()
        if f == total - 1:
            for b_ in broll:
                if b_.p:
                    b_.p.kill()
        return im.convert("RGB")
    return total, frame


def caption_country(r, n):
    lines = [f"Экономика {r['gen']} за минуту: {len(r['chapters'])} графиков Всемирного банка.", CTA_TOP.format(n + 1)]
    rows = []
    for ch in r["chapters"]:
        t = f"• {ch['title']}: {c_val(ch, ch['value'])} ({ch['year']})"
        if ch.get("rank"):
            t += f", {ch['rank']}-е место в мире"
        rows.append(t + ". " + c_note(ch) + ".")
    lines.append("\n".join(rows))
    lines += ["Какую страну разобрать следующей? Пишите в комментариях.", CTA_TEXT.replace(", там же полная таблица этого выпуска", ""),
              f"Источник: {r['source_full']}. Видео: Pixabay. Не индивидуальная инвестиционная рекомендация.",
              "#экономика #ввп #инфляция #финансы #инвестиции #мироваяэкономика #статистика"]
    return re.sub(r"-(?=\d)", "−", "\n\n".join(lines).replace(NB, " "))


def caption_company(r):
    """Подпись ролика «Как зарабатывает компания» (@osnovatrade): крючок, цифры глав, вопрос, Telegram."""
    rows = []
    for ch in r["chapters"]:
        rows.append(f"• {ch['title']}: {c_val(ch, ch['value'])}" + (f". {ch['note']}" if ch.get("note") else "") + ".")
    lines = [r["hook_text"] + ".", "\n".join(rows), "Какую компанию разобрать следующей? Пишите в комментариях.",
             "Разборы компаний и главное на рынках утром и вечером: Telegram @osnovafin, ссылка в профиле.",
             "Источник: Yahoo Finance, годовая отчётность и цены с учётом дивидендов. Прошлая доходность не гарантирует будущую. "
             "Не индивидуальная инвестиционная рекомендация.",
             "#инвестиции #акции #фондовыйрынок #бизнес #финансы"]
    return re.sub(r"-(?=\d)", "−", "\n\n".join(lines).replace(NB, " "))


# ---------- «Если бы вы вложили $10 000» ----------
# 05.12: по образцу datahabibi («If you'd put AED 7.0M into a villa in 2021, you'd be sitting on AED 21.7M today»):
# заголовок с выделенными суммами, одна линия растёт по месяцам, у кончика бегущая сумма, по пути отметка худшей просадки.
# Данные: bank/invest.json (scripts/build_invest.py, Yahoo Finance с учётом дивидендов).
INVEST = os.path.join(BANK, "invest.json")
MON_PREP = ["январе", "феврале", "марте", "апреле", "мае", "июне", "июле", "августе", "сентябре", "октябре", "ноябре", "декабре"]
CAT_RU = {"index": "ИНДЕКС", "metal": "МЕТАЛЛ", "crypto": "КРИПТА", "stock": "АКЦИИ", "bonds": "ОБЛИГАЦИИ"}
MON_NOM = ["январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август", "сентябрь", "октябрь", "ноябрь", "декабрь"]
MON_RU = ["янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]


def load_invest():
    if not os.path.exists(INVEST):
        return []
    return json.load(open(INVEST, encoding="utf-8"))


def usd(v):
    return "$" + f"{v:,.0f}".replace(",", NB)


def hl_text(d, x0, y, parts, size, maxw, line_h=None):
    """Текст с выделенными кусками: [(текст, выделить)]. Выделение: плашка акцентного цвета, текст цветом фона."""
    f = F(size, 600)
    line_h = line_h or int(size * 1.28)
    words = []
    for t, h in parts:
        for i, w_ in enumerate(t.split(" ") if not h else [t]):
            if w_:
                words.append((w_, h))
    x, lines, cur = x0, [], []
    for w_, h in words:
        ww = d.textlength(w_, font=f) + (24 if h else 0)
        if cur and x + ww > x0 + maxw:
            lines.append(cur)
            cur, x = [], x0
        cur.append((w_, h, ww))
        x += ww + d.textlength(" ", font=f)
    lines.append(cur)
    for ln in lines:
        x = x0
        for w_, h, ww in ln:
            if h:
                d.rectangle([x, y + 4, x + ww, y + size * 1.18], fill=C["graphite"])
                d.text((x + 12, y), w_, font=f, fill=C["bone"])
            else:
                d.text((x, y), w_, font=f, fill=C["ink"])
            x += ww + d.textlength(" ", font=f)
        y += line_h
    return y


INV_ORDER = ["^SP500TR", "NVDA", "BTC-USD", "GC=F", "AAPL", "NKE", "TSLA", "QQQ", "KO", "INTC", "MSFT", "SI=F", "AMZN",
             "BA", "META", "TLT", "LLY", "DIS", "GOOGL", "ETH-USD", "NFLX", "PFE", "MCD", "COST", "BRK-B", "V", "URTH", "EEM"]


def invest_pick(st):
    """Чередуем рост и провалы: индекс, лидер, биткоин, золото, Apple, Nike... Сначала 10 лет, потом 5 и 3."""
    items = load_invest()
    used = {p["id"] for p in st["posted"]}
    recent = {p["id"].rsplit("_", 1)[0] for p in st["posted"][-40:] if p["id"].startswith("inv_")}
    pool = [r for r in items if r["id"] not in used and r["id"].rsplit("_", 1)[0] not in recent]
    if not pool:
        return None
    rank = {s_: i for i, s_ in enumerate(INV_ORDER)}
    pool.sort(key=lambda r: (-r["years"], rank.get(r["symbol"], 99)))
    return pool[0]


def make_frames_invest(r):
    pts = r["points"]
    n = len(pts) - 1
    T_RUN, T_HOLD = int(15 * FPS), int(4.0 * FPS)
    total = int(0.8 * FPS) + T_RUN + T_HOLD + T_END
    vmax = max(v for _, v in pts)
    vmin = min(v for _, v in pts)
    st = r["stats"]
    dd_i = next((i for i, (k_, _) in enumerate(pts) if k_ == st["dd_to"]), None)
    dd_from_i = next((i for i, (k_, _) in enumerate(pts) if k_ == st["dd_from"]), None)
    kind = "company" if r["category"] == "stock" else None
    src = f"Источник: {r['source_full']}."
    kick = f"{CAT_RU.get(r['category'], 'АКТИВ')} · {r['years']} ЛЕТ · С ДИВИДЕНДАМИ" if r["category"] in ("index", "stock") else f"{CAT_RU.get(r['category'], 'АКТИВ')} · {r['years']} ЛЕТ"
    when = f"{MON_PREP[int(r['start'][5:]) - 1]} {r['start'][:4]}"

    def head(d):
        label(d, (LX, HEAD_Y), kick, 26, C["smoke"])
        parts = [("Если бы вы вложили", False), (r["amount_text"], True), (f"в {r['acc']} в {when},", False),
                 ("сегодня у вас было бы", False), (r["value_text"], True)]
        return hl_text(d, LX, HEAD_Y + 44, parts, 50, W - 2 * LX)

    def frame(f):
        im = Image.new("RGBA", (W, H), C["bone"])
        d = ImageDraw.Draw(im)
        if f < total - T_END:
            y = head(d) + 18
            d.line([LX, y, W - LX, y], fill=C["line"], width=2)
            cx0, cx1, cy0, cy1 = LX + 120, W - LX - 30, y + 90, BOTTOM - 330
            lo = min(0.0, vmin / r["amount"] - 1)
            hi = vmax / r["amount"] - 1
            span = (hi - lo) or 1

            def X(i):
                return cx0 + (cx1 - cx0) * i / n

            def Y(v):
                return cy1 - (cy1 - cy0) * ((v / r["amount"] - 1) - lo) / span
            # шкала в процентах к вложенному
            step = max(0.2, round(span / 5, 1)) if span < 3 else max(1, round(span / 5))
            k_ = math.ceil(lo / step - 1e-9) * step if lo < 0 else 0
            while k_ <= hi + 1e-9:
                yy = Y(r["amount"] * (1 + k_))
                d.line([cx0, yy, cx1, yy], fill=C["line"], width=1)
                pc = round(k_ * 100)
                lab = ("+" if pc > 0 else "−" if pc < 0 else "") + f"{abs(pc):,.0f}".replace(",", NB) + "%"
                d.text((cx0 - 16, yy), lab, font=F(22, 400), fill=C["smoke"], anchor="rm")
                k_ += step
            y0 = int(pts[0][0][:4])
            for i, (k2, _) in enumerate(pts):
                if k2.endswith(pts[0][0][4:]) and (int(k2[:4]) - y0) % max(1, r["years"] // 5) == 0:
                    d.text((max(X(i), cx0 + 30), cy1 + 16), k2[:4], font=F(24, 500), fill=C["smoke"], anchor="mt")
            u = max(0.0, min(1.0, (f - 0.8 * FPS) / T_RUN))
            t = ease(u) * n if u < 1 else n
            i0 = int(t)
            fr = t - i0
            v = pts[i0][1] + (pts[min(n, i0 + 1)][1] - pts[i0][1]) * fr
            line = [(X(i), Y(pv)) for i, (_, pv) in enumerate(pts[:i0 + 1])] + [(X(t), Y(v))]
            if len(line) >= 2:
                ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                ImageDraw.Draw(ov).polygon(line + [(line[-1][0], Y(r["amount"])), (line[0][0], Y(r["amount"]))], fill=hexa(C["graphite"], 0.16))
                im.alpha_composite(ov)
                d.line(line, fill=C["graphite"], width=7, joint="curve")
            hx, hy = line[-1]
            # просадка: отметка на пути после её дна
            if dd_i is not None and st["max_drawdown"] <= -15 and t >= dd_i and dd_i < n * 0.85:
                a = ease((t - dd_i) / 6)
                px, py = X(dd_i), Y(pts[dd_i][1])
                d.ellipse([px - 9, py - 9, px + 9, py + 9], outline=hexa(C["ink"], a), width=3)
                ym = pts[dd_i][0]
                txt = f"Просадка {num1(st['max_drawdown']).replace('-', '−')}% к {MON_RU[int(ym[5:]) - 1]} {ym[:4]}"
                fw = d.textlength(txt, font=F(28, 500)) + 28
                bx = min(max(cx0, px - fw / 2), cx1 - fw)
                by = py + 26 if py < (cy0 + cy1) / 2 else py - 70
                d.rectangle([bx, by, bx + fw, by + 44], fill=hexa(C["ink"], a))
                d.text((bx + 14, by + 22), txt, font=F(28, 500), fill=hexa(C["bone"], a), anchor="lm")
            # кончик: значок компании и прирост
            if kind:
                tl = tile("company", r["name"], "", 64, 64)
                im.alpha_composite(tl, (int(hx - 32), int(hy - 32)))
            else:
                d.ellipse([hx - 14, hy - 14, hx + 14, hy + 14], fill=C["graphite"])
            gain = v - r["amount"]
            gt = ("+" if gain >= 0 else "−") + usd(abs(gain))
            gxy, gan = ((hx - 30, hy - 40), "rb") if hx > cx0 + 260 else ((hx + 30, hy - 40), "lb")
            bb = d.textbbox(gxy, gt, font=F(32, 600), anchor=gan)
            d.rectangle([bb[0] - 10, bb[1] - 8, bb[2] + 10, bb[3] + 8], fill=C["bone"])
            d.text(gxy, gt, font=F(32, 600), fill=C["graphite"], anchor=gan)
            # бегущая сумма
            done = f >= 0.8 * FPS + T_RUN
            if not done:
                d.text((W / 2, BOTTOM - 150), usd(v), font=F(104, 600), fill=C["ink"], anchor="mm")
                mk = pts[i0][0]
                d.text((W / 2, BOTTOM - 70), f"{MON_RU[int(mk[5:]) - 1]} {mk[:4]}", font=F(30, 400), fill=C["smoke"], anchor="mm")
            else:
                a = ease((f - 0.8 * FPS - T_RUN) / 8)
                l1 = f"{r['amount_text']} стали {r['value_text']}: {r['growth']} за {r['years']} лет"
                l2 = f"В среднем {num1(st['cagr']).replace('-', '−')}% в год. Худшая просадка {num1(st['max_drawdown']).replace('-', '−')}%"
                punch_box(d, a, [l2, l1], y=BOTTOM - 230)
        else:
            head(d)
            end_card(im, d, ease((f - (total - T_END)) / 6))
        chrome(im, d, f, total, src)
        return im.convert("RGB")
    return total, frame


INV_STOCK = {"index": "wallstreet", "stock": "trading", "metal": "gold", "crypto": "crypto", "bonds": "bonds"}


CITY_STOCK = {"moscow": "RU", "shanghai": "CN", "tashkent": "UZ", "almaty": "KZ", "new york": "US", "mumbai": "IN",
              "baku": "AZ", "dushanbe": "TJ", "bishkek": "KG", "dubai": "AE"}
GENERIC = {"city", "skyline", "field", "night", "farm", "harvest", "plantation", "old", "town", "pasture", "grove", "orchard"}
BLOCK_STOCK = {"companies": "wallstreet", "billionaires": "money", "stocks": "trading", "markets": "trading",
               "insiders": "wallstreet", "money": "money", "economy": "wallstreet"}


def stock_path(r):
    """05.12: видео для заставки. Готовые файлы assets/stock (города, биржа, золото, биткоин), иначе Pixabay по запросу
    фото рейтинга (пшеница, кофе, порт) с проверкой тегов. Нет подходящего: без заставки."""
    if r.get("fmt") == "invest":
        return os.path.join(STOCK, INV_STOCK.get(r["category"], "money") + ".mp4")
    q = ((r.get("photo") or {}).get("query") or "").lower()
    for k, iso in CITY_STOCK.items():
        if k in q and os.path.exists(os.path.join(STOCK, f"{iso}.mp4")):
            return os.path.join(STOCK, f"{iso}.mp4")
    if "gold" in q:
        return os.path.join(STOCK, "gold.mp4")
    key = os.environ.get("PIXABAY_KEY", "")
    words = [w for w in q.split() if w not in GENERIC and len(w) > 2]
    if q and key and words:
        out = os.path.join("/tmp", "stock_" + "_".join(words) + ".mp4")
        if os.path.exists(out):
            return out
        try:
            js = requests.get("https://pixabay.com/api/videos/", params={"key": key, "q": q, "per_page": 30, "safesearch": "true"}, timeout=30).json()
            hits = [h for h in js.get("hits", []) if all(w in h.get("tags", "").lower() for w in words)]
            hits.sort(key=lambda h: (h["videos"]["large"]["height"] > h["videos"]["large"]["width"], h.get("likes", 0)), reverse=True)
            if hits:
                v = hits[0]["videos"]["large"] if hits[0]["videos"]["large"]["url"] else hits[0]["videos"]["medium"]
                raw = out + ".raw.mp4"
                open(raw, "wb").write(requests.get(v["url"], timeout=120).content)
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1", "-i", raw, "-t", "4", "-an", "-vf",
                                "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30",
                                "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p", out], check=True)
                log(f"Заставка: Pixabay {hits[0]['pageURL']}")
                return out
            log(f"Заставка: нет видео с тегом «{words[0]}» по запросу «{q}»")
        except Exception as e:  # noqa: BLE001
            log(f"Заставка не скачалась: {e!r}")
    b = BLOCK_STOCK.get(r.get("fmt")) or BLOCK_STOCK.get(r.get("block"))
    return os.path.join(STOCK, f"{b}.mp4") if b else None


def with_stock_intro(r, total, frame, parts, path):
    """05.12: первые 2,5 секунды на стоковом видео: красное затемнение, крупный крючок с выделенными цифрами.
    parts: [(текст, выделить)]."""
    if not path or not os.path.exists(path):
        return total, frame
    T_IN = int(2.5 * FPS)
    vid = StockVideo(path)
    main_theme = "dark" if C["bone"] == DARK["bone"] else "light"
    cur = {"t": main_theme}

    def f2(f):
        if f >= T_IN:
            if cur["t"] != main_theme:
                set_theme(main_theme)
                cur["t"] = main_theme
                if vid.p:
                    vid.p.kill()
            return frame(f - T_IN)
        if cur["t"] != "dark":
            set_theme("dark")
            cur["t"] = "dark"
        bg = vid.frame(f)
        im = bg.convert("RGBA") if bg else Image.new("RGBA", (W, H), C["bone"])
        im.alpha_composite(Image.new("RGBA", (W, H), hexa(C["bone"], 0.58)))
        d = ImageDraw.Draw(im)
        label(d, (LX, 600), "OSNOVA FINANCE · " + ("ДЕНЬГИ В ГРАФИКАХ" if r.get("fmt") == "invest" else "ЭКОНОМИКА В ГРАФИКАХ"), 26, C["ink"])
        a = ease(f / 8)
        y_end = hl_text(d, LX, 660, parts, 76, W - 2 * LX, line_h=104)
        d.rectangle([LX, y_end + 30, LX + 300 * ease((f - 10) / 25), y_end + 36], fill=C["graphite"])
        if a < 1:
            im.alpha_composite(Image.new("RGBA", (W, H), hexa(C["bone"], 1 - a)))
        return im.convert("RGB")
    return total + T_IN, f2


def caption_invest(r, n):
    st = r["stats"]
    lines = [f"{r['hook_text']}: {r['growth']} за {r['years']} лет.",
             CTA_TOP.format(n + 1),
             f"Как это было по пути:\n"
             f"• в среднем {num1(st['cagr'])}% в год\n"
             f"• худшая просадка {num1(st['max_drawdown'])}%: с {usd(st['dd_from_value'])} до {usd(st['dd_to_value'])}"
             + (f"\n• лучший год {st['best_year'][0]}: {num1(st['best_year'][1])}%, худший {st['worst_year'][0]}: {num1(st['worst_year'][1])}%" if st.get("best_year") else "")]
    if r.get("compare"):
        lines.append("Те же " + r["amount_text"] + " за тот же срок:\n" + "\n".join(f"• {c['name']}: {c['text']}" for c in r["compare"]))
    lines += ["Прошлая доходность не гарантирует будущую. Расчёт без налогов и комиссий.",
              CTA_TEXT, f"Источник: {r['source_full']}. Расчёт с {r['start_text']} года по {MON_NOM[int(r['end'][5:]) - 1]} {r['end'][:4]} года. Не индивидуальная инвестиционная рекомендация.",
              "#инвестиции #акции #финансоваяграмотность #деньги #фондовыйрынок #сложныйпроцент #финансы"]
    return re.sub(r"-(?=\d)", "−", "\n\n".join(lines).replace(NB, " "))


# ---------- «Инсайдеры за сутки» ----------
# 01.12: сделки руководителей компаний из отчётов SEC это то, чем канал отличается от других. Данные берутся из поста
# «Инсайдеры за сутки: топ продаж» (16:00 по Дубаю, будни), числа там собраны из форм 4 без ИИ.
def insiders_reel(st, max_age_h=8):
    try:
        from tg_dump import dump
        now = dt.datetime.now(dt.timezone.utc)
        post = next((m for m in reversed(dump(5)) if m["text"].startswith("🔍 Инсайдеры за сутки")), None)
    except Exception as e:  # noqa: BLE001
        log(f"Сводка инсайдеров не прочитана: {e!r}")
        return None
    if not post:
        return None
    at = dt.datetime.fromisoformat(post["t"]).replace(tzinfo=dt.timezone.utc)
    rid = "ins_day_" + (at + dt.timedelta(hours=4)).date().isoformat()
    if now - at > dt.timedelta(hours=max_age_h) or any(p["id"] == rid for p in st["posted"]):
        return None
    rows = []
    for l in post["text"].split("\n"):
        m = re.match(r"^\d+\.\s+(.+?)\s+\(([A-Z.\-]+)\):\s+(.+?),\s+\$([\d\s,]+)\s+(млн|млрд|тыс\.)(\s+·\s+по плану)?", l.strip())
        if not m:
            continue
        v = float(m.group(4).replace(" ", "").replace(NB, "").replace(",", ".")) * {"млн": 1e6, "млрд": 1e9, "тыс.": 1e3}[m.group(5)]
        name = re.sub(r"\s+(/De/|Holdings|Co|Inc|Corp)\b.*$", "", m.group(1)).strip()
        rows.append({"name": name, "ticker": m.group(2), "role": m.group(3), "text": f"${m.group(4).strip()} {m.group(5)}", "value": v, "plan": bool(m.group(6))})
    tot = re.search(r"Всего продаж: (\d+) на (\$[\d\s,]+ (?:млн|млрд))", post["text"])
    if len(rows) < 3:
        return None
    d = (at + dt.timedelta(hours=4)).date()
    months = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]
    return {"id": rid, "block": "insiders", "fmt": "insiders", "label": f"{d.day} {months[d.month - 1]}", "rows": rows[:5],
            "total": (tot.group(1), tot.group(2)) if tot else None, "source_full": "SEC, отчёты по форме 4"}


def make_frames_insiders(r):
    rows = r["rows"]
    n = len(rows)
    PER = 1.6
    T_ROWS, T_HOLD = int((1.0 + n * PER) * FPS), int(3.5 * FPS)
    total = T_ROWS + T_HOLD + T_END
    kick = f"СДЕЛКИ ИНСАЙДЕРОВ · {r['label'].upper()}"
    vmax = max(x["value"] for x in rows)
    src = f"Источник: {r['source_full']}."
    sub = "Инсайдеры: руководители и директора. О сделках со своими акциями они обязаны сообщать в SEC"

    def frame(f):
        im = Image.new("RGBA", (W, H), C["bone"])
        d = ImageDraw.Draw(im)
        if f < T_ROWS + T_HOLD:
            y = simple_head(d, kick, "Инсайдеры за сутки:", "кто из руководителей продал акции", sub) + 6
            rh = min(170, (BOTTOM - 150 - y) / n)
            for i, x in enumerate(rows):
                t0 = (1.0 + i * PER) * FPS
                if f < t0:
                    continue
                u = ease((f - t0) / (0.6 * FPS))
                ry = y + i * rh
                d.text((LX, ry + 14), f"{x['name']} ({x['ticker']})", font=fit(d, f"{x['name']} ({x['ticker']})", 44, 600, 600), fill=C["ink"])
                d.text((LX, ry + 70), x["role"] + (" · продажа по плану" if x["plan"] else ""), font=F(30, 400), fill=C["smoke"])
                d.text((W - LX, ry + 14), x["text"], font=F(48, 600), fill=C["ink"], anchor="ra")
                bw = (W - 2 * LX) * x["value"] / vmax * u
                d.rectangle([LX, ry + rh - 34, W - LX, ry + rh - 22], fill=C["line"])
                d.rectangle([LX, ry + rh - 34, LX + bw, ry + rh - 22], fill=C["graphite"])
            if f >= T_ROWS and r["total"]:
                punch_box(d, ease((f - T_ROWS) / 8), ["Всего продаж инсайдеров за сутки", f"{r['total'][0]} на {r['total'][1]}"], y=BOTTOM - 130)
        else:
            simple_head(d, kick, "Инсайдеры за сутки:", "кто из руководителей продал акции", None)
            end_card(im, d, ease((f - (total - T_END)) / 6))
        chrome(im, d, f, total, src)
        return im.convert("RGB")
    return total, frame


def caption_insiders(r, n):
    top = r["rows"][0]
    rows = "\n".join(f"{i + 1}. {x['name']} ({x['ticker']}): {x['role']}, {x['text']}" + (", по плану" if x["plan"] else "") for i, x in enumerate(r["rows"]))
    parts = [f"Инсайдеры за сутки, {r['label']}: {top['role']} {top['name']} продал акций на {top['text']}.",
             "Инсайдеры это руководители и директора компаний. О каждой сделке со своими акциями они обязаны сообщать в SEC. «По плану» значит, что продажа назначена заранее.",
             "Топ продаж:\n" + rows]
    if r["total"]:
        parts.append(f"Всего продаж за сутки: {r['total'][0]} на {r['total'][1]}.")
    parts += ["Сделки инсайдеров выходят в Telegram @osnovafin каждый день, там же главное на рынках утром и вечером. Ссылка в профиле.",
              f"Источник: {r['source_full']}. Не индивидуальная инвестиционная рекомендация.",
              "#инсайдеры #акции #инвестиции #финансы #биржа #фондовыйрынок #sec #компании"]
    return "\n\n".join(parts).replace(NB, " ")


def caption_markets(r, n):
    rows = "\n".join(f"{x['name']}: {x['value']} ({mkt_change(x)})" for x in r["rows"])
    parts = [f"Рынки за день, {r['label']}: {mkt_hook(r)}.", "Итоги торгов:\n" + rows]
    if r["news"]:
        parts.append("Главное за ночь:\n" + "\n".join("• " + t for t in r["news"]))
    parts += ["Такая сводка выходит в Telegram @osnovafin каждое утро и вечер, между ними новости рынков без повторов. Ссылка в профиле.",
              f"Источник: {r['source_full']}. Не индивидуальная инвестиционная рекомендация.",
              "#рынки #акции #инвестиции #финансы #биржа #нефть #золото #биткоин #экономика"]
    return "\n\n".join(parts).replace(NB, " ")


def tags_for(r, lead):
    tags, seen = [], set()
    for t in TAGS.get(r["block"], []) + [lead] + TAG_BASE:
        h = tag(t)
        if len(h) > 2 and h not in seen:
            seen.add(h)
            tags.append(h)
    return " ".join(tags[:12])


CTA_TOP = "Экономика в графиках, выпуск №{}. Подписывайтесь: новые выпуски каждый день."
CTA_TEXT = "В Telegram @osnovafin утром и вечером главное на рынках в 6 строк, там же полная таблица этого выпуска. Ссылка в профиле."  # 01.12: конкретное обещание вместо «новости 24/7»
# 20.12: когда заработала отправка ссылки в личные сообщения (scripts/ig_dm.py создаёт bank/dm_on.txt), подпись зовёт написать слово.
# Ссылка в профиле за всё время дала 1 вступление в Telegram при 74 тыс. просмотров за 28 дней.
if os.path.exists(os.path.join(BANK, "dm_on.txt")):
    CTA_TEXT = "Напишите в комментарии слово ТАБЛИЦА: пришлём в личные сообщения ссылку на Telegram @osnovafin, там полная таблица этого выпуска и главное на рынках утром и вечером."


def caption(r, n):
    if r["fmt"] == "markets":
        return caption_markets(r, n)
    if r["fmt"] == "insiders":
        return caption_insiders(r, n)
    if r["fmt"] == "invest":
        return caption_invest(r, n)
    if r["fmt"] == "company":
        return caption_company(r)
    if r["fmt"] == "country":
        return caption_country(r, n)
    if r["fmt"] == "bars":
        return caption_bars(r, n)
    q = (QUESTIONS.get(r["block"]) or Q_DEFAULT)[n % 3]
    if r["fmt"] in ("line", "race", "columns", "bignum", "radial", "table", "donutyr", "slope"):
        hook = r["hook_text"] + "."
        rows = f"{r['title']}, {r['year']} год и рост с {r['start']}:\n" + "\n".join(
            f"{i + 1}. {x['flag']} {x['name']}: {x['text']}" + (f", рост {x['growth']}" if x.get("growth") else "")
            for i, x in enumerate(r.get("series_all", r["series"])))
        lead = next((x for x in r["series"] if x.get("hl")), r["series"][0])["name"]
        # 10.12: вопрос на спор, а не общий: на 53 ролика было 16 комментариев и 30 репостов
        if " обогнал" in r["hook_text"]:
            q = f"{r['hook_text'].split(' обогнал')[0]} впереди. Кого удастся обогнать следующим?"
        elif "вырос" in r["hook_text"] and r["block"] not in ("stocks", "companies", "billionaires"):
            q = ["Удержится ли такой рост ещё 10 лет?", "Какая страна вырастет сильнее за следующие 10 лет?",
                 "Это заслуга экономики или эффект низкой базы?"][n % 3]
    elif r["fmt"] == "donut":
        hook = r["hook_text"] + f". На остальные {r['countries'] - 5} стран приходится {num1(r['rest'])}%."
        rows = "Доли лидеров:\n" + "\n".join(f"{x['rank']}. {x['flag']} {x['name']}: {x['text']}" for x in r.get("top10", r["top"]))
        lead = r["top"][0]["name"]
    else:
        k = compare_k(r)
        top = r["top"]
        acc = sum(x["value"] for x in top[1:1 + k])
        hook = (f"{r['title']}: №1 {top[0]['name']}, {top[0]['text']}. Это больше, чем №2–№{k + 1} вместе "
                f"({short(acc, r['unit'])}), разница {short(top[0]['value'] - acc, r['unit'])}.")
        rows = "Топ-10:\n" + "\n".join(f"{x['rank']}. {x['flag']} {x['name']}: {x['text']}" for x in top)
        lead = top[0]["name"]
        q = "Кто, по-вашему, догонит №1?"
    src = src_line(r).replace("Источник: ", "Источник: ", 1)
    return "\n\n".join([hook, CTA_TOP.format(n + 1), rows, q, CTA_TEXT, src + " Не индивидуальная инвестиционная рекомендация.",
                        tags_for(r, lead)]).replace(NB, " ")




# ---------- видео ----------
def tracks():
    return sorted(glob.glob(os.path.join(ASSETS, "music", "*.mp3")))


def render(r, out, n, theme=None):
    mk, ins = r.get("fmt") == "markets", r.get("fmt") == "insiders"
    EPISODE.update(n=n + 1, l1=f"Итоги торгов · {r['label']}" if mk else f"Отчёты SEC · {r['label']}" if ins else None,
                   l2="Рынки за день" if mk else "Сделки инсайдеров" if ins else None,
                   end=["Утром и вечером:", "главное на рынках в 6 строк", "Итоги дня и новости рынков уже там"] if mk
                   else ["Каждый день:", "сделки инсайдеров из отчётов SEC", "и главное на рынках утром и вечером"] if ins else None)
    if r.get("fmt") == "company":
        EPISODE.update(l1=f"Как зарабатывает · {r['name']}", l2="Компания за минуту",
                       end=["Разборы компаний и рынки:", "утром и вечером главное в 6 строк", "Акции, крипта, облигации: всё там"])
    if r.get("fmt") == "country":
        EPISODE.update(l1=f"{len(r['chapters'])} графиков · {r['name']}", l2="Экономика за минуту",
                       end=["Утром и вечером:", "главное на рынках в 6 строк", "Акции, крипта, облигации: всё там"])
    if r.get("fmt") == "invest":
        EPISODE.update(l1=f"Если бы вы вложили · {r['name']}", l2="Деньги в графиках",
                       end=["Утром и вечером:", "главное на рынках в 6 строк", "Акции, крипта, облигации: всё там"])
    # 05.12: просьба Александра: белое с красным преобладает. 2 ролика из 3 на светлом фоне с красным акцентом.
    theme = {"country": "dark", "company": "dark"}.get(r.get("fmt"), theme)
    set_theme(theme or ("dark" if n % 3 == 2 else "light"))
    voice_parts = []
    # Голос включён, когда есть файл assets/voice/on.txt (ставится после того, как Александр утвердит голос), либо VOICE_ON=1 (пробная сборка).
    # 20.12: в @osnova_finance голоса нет. Диктор включается только через VOICE_ON=1 (сборка роликов для @osnovatrade).
    if r.get("fmt") in ("country", "company") and os.environ.get("VOICE_ON"):
        # 13.12: «Экономика страны за минуту» с диктором (ElevenLabs). Без ключа или при ошибке ролик выходит с музыкой, как раньше.
        try:
            import voice
            for speed in (1.08, 1.18):
                voice_parts = voice.speak(r["id"], r.get("script") or voice.country_script(r), speed)
                if sum(x[1] for x in voice_parts) <= 41.5:  # Instagram API не принимает ролики длиннее ~50 с
                    break
            r["_voice"] = [x[1] for x in voice_parts]
            log(f"Голос: {len(voice_parts)} реплик, {sum(r['_voice']):.1f} с")
        except Exception as e:  # noqa: BLE001
            voice_parts = []
            r.pop("_voice", None)
            log(f"Голос пропущен: {e!r}")
    total, frame = {"bars": make_frames, "line": make_frames_line2, "donut": make_frames_donut,
                    "compare": make_frames_compare, "race": make_frames_race, "columns": make_frames_columns,
                    "bignum": make_frames_bignum, "radial": make_frames_radial, "table": make_frames_table,
                    "donutyr": make_frames_donutyr, "slope": make_frames_slope, "markets": make_frames_markets, "insiders": make_frames_insiders, "invest": make_frames_invest, "country": make_frames_country, "company": make_frames_country}[r.get("fmt", "bars")](r)
    if r.get("fmt") == "invest":
        parts = [("Если бы вы вложили", False), (r["amount_text"], True), (f"в {r['acc']} {r['years']} лет назад,", False),
                 ("сколько было бы сейчас?", False)]
    elif r.get("hook"):
        parts = [(t.strip(), h) for t, h in r["hook"] if t.strip()]
    else:
        parts = [(r.get("hook_text") or r.get("title") or "", False)]
    if r.get("fmt") not in ("country", "company"):
        try:
            total, frame = with_stock_intro(r, total, frame, parts, stock_path(r))
        except Exception as e:  # noqa: BLE001  заставка не должна ломать ролик
            log(f"Заставка пропущена: {e!r}")
    dur = total / FPS
    music = tracks()[n % len(tracks())]
    log(f"Рендер {r['id']}: {dur:.1f} с, тема {'dark' if C['bone'] == DARK['bone'] else 'light'}, музыка {os.path.basename(music)}")
    mus = (f"[1:a]atrim=0:{dur:.2f},asetpts=PTS-STARTPTS,afade=t=in:d=0.4,"
           f"afade=t=out:st={dur - 2.5:.2f}:d=2.5,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000")
    vin, fc = [], mus + "[a]"
    if voice_parts:
        # голос поверх музыки: музыка на 14 дБ тише, реплики стоят на начале своих глав
        at = r["_voice_at"]
        fc = mus + ",volume=-14dB[m];"  # 13.12: было −20 дБ, Александр попросил музыку громче
        for i, (vf, _) in enumerate(voice_parts):
            vin += ["-i", vf]
            fc += f"[{i + 2}:a]aresample=48000,adelay={int(at[i] * 1000)}:all=1[v{i}];"
        fc += "".join(f"[v{i}]" for i in range(len(voice_parts))) + f"amix=inputs={len(voice_parts)}:normalize=0,loudnorm=I=-15:TP=-1.5:LRA=11,aresample=48000[vv];"
        fc += "[m][vv]amix=inputs=2:normalize=0:duration=first[a]"
    p = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", music, *vin,
        "-filter_complex", fc,
        "-map", "0:v", "-map", "[a]", "-t", f"{dur:.2f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-maxrate", "8M", "-bufsize", "16M",  # 13.11: Instagram отклонял ролики с пиковым битрейтом выше 25 Мбит/с
        "-pix_fmt", "yuv420p", "-profile:v", "high",
        "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    for k in range(total):
        p.stdin.write(frame(k).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg: ошибка кодирования")
    log(f"Файл: {os.path.getsize(out) / 1e6:.1f} МБ, {os.path.getsize(out) * 8 / dur / 1e6:.1f} Мбит/с в среднем")
    if LOGO_LOG:
        log("Логотипы не загрузились: " + "; ".join(LOGO_LOG[:10]))
    return os.path.basename(music)


# ---------- публикация ----------
def publish_reel(token, path, cap):
    uid = ig_user_id(token)
    c = check(requests.post(f"{IG}/{uid}/media", data={
        "media_type": "REELS", "upload_type": "resumable", "caption": cap,
        "share_to_feed": "true", "thumb_offset": "1500", "access_token": token,
    }, timeout=60), "Instagram контейнер Reels")
    cid = c["id"]
    size = os.path.getsize(path)
    log(f"Загрузка: {size / 1e6:.1f} МБ")
    with open(path, "rb") as f:
        up = requests.post(f"https://rupload.facebook.com/ig-api-upload/{IG.rsplit('/', 1)[1]}/{cid}", data=f, headers={
            "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size),
            "Content-Type": "application/octet-stream"}, timeout=600)
    check(up, "Instagram загрузка видео")  # 13.11: загрузка по ссылке пробовалась, Instagram отклоняет те же ролики (код 2207076)
    for _ in range(60):  # до 10 минут на обработку
        time.sleep(10)
        s = check(requests.get(f"{IG}/{cid}", params={
            "fields": "status_code,status", "access_token": token}, timeout=30), "Instagram статус")
        if s.get("status_code") == "FINISHED":
            break
        if s.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram: обработка видео не прошла {s}")
    else:
        raise RuntimeError("Instagram: видео не обработалось за 10 минут")
    p = check(requests.post(f"{IG}/{uid}/media_publish", data={
        "creation_id": cid, "access_token": token}, timeout=60), "Instagram публикация Reels")
    return p["id"]



SAFE_TAGS = {"#инвестиции", "#финансы", "#статистика", "#рейтинг", "#топ10", "#рилс", "#экономика", "#акции", "#бизнес",
             "#компании", "#капитализация", "#фондовыйрынок", "#миллиардеры", "#богатство", "#агро", "#экспорт", "#ввп"}


def safe_caption(cap):
    """Оставляет в строке хэштегов только общие теги."""
    lines = cap.split("\n")
    return "\n".join(" ".join(t for t in ln.split() if t in SAFE_TAGS) if ln.startswith("#") else ln for ln in lines)


def reel_by_url(token, uid, path, cap):
    rel = f"bank/reels_tmp/{int(time.time())}.mp4"
    dst = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy(path, dst)
    g = ["git", "-C", ROOT, "-c", "user.name=osnova-bot", "-c", "user.email=osnova-bot@users.noreply.github.com"]
    subprocess.run(g + ["add", rel], check=True)
    subprocess.run(g + ["commit", "-m", "reels: файл для загрузки по ссылке [skip ci]"], check=True)
    for _ in range(3):
        if subprocess.run(g + ["pull", "--rebase", "origin", "main"]).returncode == 0 and subprocess.run(g + ["push"]).returncode == 0:
            break
        time.sleep(5)
    sha = subprocess.check_output(g + ["rev-parse", "HEAD"]).decode().strip()
    repo = os.environ.get("GITHUB_REPOSITORY", "aleksandr-pm/osnova-finance-data")
    time.sleep(10)
    c = check(requests.post(f"{IG}/{uid}/media", data={
        "media_type": "REELS", "video_url": f"https://raw.githubusercontent.com/{repo}/{sha}/{rel}", "caption": cap,
        "share_to_feed": "true", "thumb_offset": "1500", "access_token": token}, timeout=60), "Instagram контейнер Reels по ссылке")
    return c["id"]


# ---------- зеркало в Telegram ----------
# 14.11: каждый опубликованный Reel уходит в канал @osnovafin постом: карточка + полная таблица + источник, #рейтинг.
# Ролик кладёт запись в tg_pending_reel.json, шаг Save state после git pull переносит её в tg/outbox_report.json
# (его уже читает воркер ленты, отправка не позже 6 часов после записи).
PENDING = os.path.join(ROOT, "tg_pending_reel.json")
TG_OUTBOX = os.path.join(ROOT, "tg", "outbox_report.json")


def tg_caption(r):
    e = html.escape
    if r["fmt"] == "country":
        cap = f"📈 <b>Экономика {e(r['gen'])} за минуту</b>\n\n"
        for ch in r["chapters"]:
            cap += f"{e(ch['title'])}: {e(c_val(ch, ch['value']))} ({ch['year']})" + (f", {ch['rank']}-е место в мире" if ch.get("rank") else "") + "\n"
        cap += f"\nИсточник: {e(r['source_full'])}\n#рейтинг"
        return re.sub(r"-(?=\d)", "−", cap.replace(NB, " "))
    if r["fmt"] == "invest":
        st_ = r["stats"]
        cap = (f"📈 <b>{e(r['hook_text'])}</b>\n\n"
               f"В среднем {num1(st_['cagr'])}% в год, худшая просадка {num1(st_['max_drawdown'])}%.\n")
        if r.get("compare"):
            cap += f"\n<b>Те же {e(r['amount_text'])} за тот же срок</b>\n" + "".join(f"{e(c['name'])}: {e(c['text'])}\n" for c in r["compare"])
        cap += f"\nИсточник: {e(r['source_full'])}. Прошлая доходность не гарантирует будущую.\n#рейтинг"
        return re.sub(r"-(?=\d)", "−", cap.replace(NB, " "))
    if r["fmt"] in ("line", "race", "columns", "bignum", "radial", "table", "donutyr", "slope"):
        head = r["hook_text"]
        sub = f"{r['title']}, {r['year']} год и рост с {r['start']}"
        rows = [f"{i + 1}. {x['flag']} {x['name']}: {x['text']}" + (f", рост {x['growth']}" if x.get("growth") else "")
                for i, x in enumerate(r.get("series_all", r["series"]))]
    elif r["fmt"] == "donut":
        head = r["hook_text"]
        sub = "Доли в мировом экспорте"
        rows = [f"{x['rank']}. {x['flag']} {x['name']}: {x['text']}" for x in r.get("top10", r["top"])]
    else:
        top = r["top"]
        head = f"{r['title']}: №1 {top[0]['name']}, {top[0]['text']}"
        sub = f"Топ-{len(top)}"
        rows = [f"{x['rank']}. {x['flag']} {x['name']}: {x['text']}" for x in top]
    src = src_line(r).removeprefix("Источник: ")
    tail = f"\n\nИсточник: {e(src)}\n#рейтинг"
    cap = f"📈 <b>{e(head)}</b>\n\n<b>{e(sub)}</b>\n"
    for row in rows:  # подпись к фото в Telegram не длиннее 1024 знаков
        if len(cap) + len(row) + len(tail) > 1000:
            break
        cap += e(row) + "\n"
    return (cap.rstrip() + tail).replace(NB, " ")


def queue_telegram(r):
    card = r.get("card", "")
    jpg = os.path.splitext(card)[0] + ".jpg"
    card = jpg if os.path.exists(os.path.join(BANK, jpg)) else card
    repo = os.environ.get("GITHUB_REPOSITORY", "aleksandr-pm/osnova-finance-data")
    item = {"id": "reel-" + r["id"], "t": int(time.time()), "caption": tg_caption(r)}
    if card and os.path.exists(os.path.join(BANK, card)):
        item["photo"] = f"https://raw.githubusercontent.com/{repo}/main/bank/{card}"
    with open(PENDING, "w", encoding="utf-8") as f:
        json.dump(item, f, ensure_ascii=False, indent=1)
    log("В Telegram: " + item["id"] + (" с карточкой" if "photo" in item else " без карточки"))


def tg_flush():
    """Переносит ожидающий пост в tg/outbox_report.json (вызывается после git pull)."""
    if not os.path.exists(PENDING):
        return 0
    item = json.load(open(PENDING, encoding="utf-8"))
    box = json.load(open(TG_OUTBOX, encoding="utf-8")) if os.path.exists(TG_OUTBOX) else []
    if not any(x["id"] == item["id"] for x in box):
        box = (box + [item])[-20:]
        with open(TG_OUTBOX, "w", encoding="utf-8") as f:
            json.dump(box, f, ensure_ascii=False, indent=1)
    os.remove(PENDING)
    log("Поставлено в очередь Telegram: " + item["id"])
    return 0


def ig_paused():
    """12.11: Instagram ограничил действия аккаунта (код 4, подкод 2207051). Пауза до даты в bank/ig_pause_until.txt."""
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bank", "ig_pause_until.txt")
    try:
        until = dt.datetime.fromisoformat(open(p).read().strip())
    except Exception:  # noqa: BLE001
        return None
    return until if dt.datetime.now(dt.timezone.utc) < until else None


def main():
    args = sys.argv[1:]
    if "--tg-flush" in args:
        return tg_flush()
    dry = "--dry-run" in args
    if not dry and ig_paused():
        log(f"Instagram на паузе до {ig_paused().isoformat()}, ролик не публикуется")
        return 0
    want = args[args.index("--id") + 1] if "--id" in args else ""
    theme = args[args.index("--theme") + 1] if "--theme" in args else None
    out = args[args.index("--out") + 1] if "--out" in args else os.path.join(ROOT, "reel.mp4")
    rankings = load_rankings()
    st = load_state()
    auto = [p for p in st["posted"] if p.get("block") != "manual" and p.get("post") != "failed"]
    if auto and not dry and not want and "--force" not in args:
        gap = dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(auto[-1]["at"])
        if gap < dt.timedelta(minutes=45):  # 02.12: запуски опаздывают неравномерно, 100 минут срезали бы рубрики  # GitHub иногда запускает расписание с опозданием
            log(f"Пропуск: прошлый ролик вышел {int(gap.total_seconds() // 60)} мин назад")
            return 0
    # 06.12: запуск рубрики может прийти дважды (воркер Cloudflare по точному времени и опоздавший cron GitHub).
    # Рубрика выходит один раз в сутки по Дубаю.
    slot_env = os.environ.get("REEL_SLOT", "")
    today_dxb = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=4)).date().isoformat()
    if slot_env and not want and not dry and any(
            p.get("slot") == slot_env and p.get("post") != "failed"
            and (dt.datetime.fromisoformat(p["at"]) + dt.timedelta(hours=4)).date().isoformat() == today_dxb for p in st["posted"]):
        log(f"Пропуск: рубрика {slot_env} сегодня уже вышла")
        return 0
    if want == "markets":  # ручной запуск: --id markets
        r = markets_reel(st, max_age_h=10 ** 6) or None
    elif want == "insiders":
        r = insiders_reel(st, max_age_h=10 ** 6) or None
    elif want and want.startswith("cty_"):
        r = next((dict(x, fmt="country") for x in load_country() if x["id"] == want), None)
    elif want and want.startswith("how_"):
        r = next((dict(x, fmt="company") for x in json.load(open(os.path.join(BANK, "company.json"), encoding="utf-8")) if x["id"] == want), None)
        if r:  # вставки: по одному ролику на тему из ветки trade-media (папка broll), путь в TRADE_BROLL
            bd = os.environ.get("TRADE_BROLL", os.path.join(ROOT, "..", "trade-media", "broll"))
            r["broll"] = [f_ for t_ in r.get("topics", []) for f_ in [os.path.join(bd, f"{t_}_0.mp4")] if os.path.exists(f_)]
    elif want and want.startswith("inv_"):
        r = next((dict(x, fmt="invest") for x in load_invest() if x["id"] == want), None)
    elif want:
        r = next((x for x in variants(rankings) if x["id"] == want), None)
    else:
        # 01.12: в 12:47 «Рынки за день» (после торгового дня США), в 18:47 «Инсайдеры за сутки» (в будни), иначе рубрика по времени
        # 10.12: «Рынки за день» и «Инсайдеры за сутки» из Reels убраны (медиана 126 просмотров против 1 200-1 400 у сюжетов
        # про страны), в Telegram они остаются. Ручной запуск --id markets / insiders работает.
        r = pick(rankings, st)
    if not r:
        log("Нет рейтинга для ролика: " + (f"{want} не найден" if want else "все публиковались за 90 дней"))
        return 1
    n = len([p for p in st["posted"] if p.get("block") != "manual"])
    for attempt in range(3):  # ошибка сборки не должна блокировать очередь
        try:
            music = render(r, out, n, theme)
            break
        except Exception as e:  # noqa: BLE001
            log(f"Ошибка сборки {r['id']}: {e!r}")
            if (want and attempt >= 1) or attempt == 2:
                raise
            st["posted"].append({"id": r["id"], "block": r["block"], "fmt": r["fmt"], "post": "failed",
                                 "at": dt.datetime.now(dt.timezone.utc).isoformat()})
            save_state(st)
            r = pick(rankings, st)
            if not r:
                return 1
    cap = caption(r, n)
    log(f"reels: {r['id']} ({r['block']}, {r['fmt']})\n---\n{cap}\n---")
    if r["fmt"] not in ("markets", "insiders", "company"):
        log("Telegram:\n" + tg_caption(r) + "\n---")
    token = os.environ.get("IG_TOKEN", "")
    if dry or not token:
        log("Публикации нет: " + ("dry-run" if dry else "токен не задан"))
        save_state(st) if not os.path.exists(STATE) else None
        return 0
    # 08.11: Instagram дважды отклонил один и тот же ролик (ProcessingFailedError), очередь встала.
    # Теперь: одна повторная загрузка, затем ролик помечается failed и публикуется следующий рейтинг.
    pid = None
    # 16.11: сбой загрузки на rupload случайный: col_duel_ny_gdp_mktp_cd_ru_br_ca 15.11 отклонён, 16.11 тот же файл прошёл.
    # Загрузка не публикует, поэтому повтор безопасен: до 3 попыток одного ролика с паузой 90 с, потом одна замена.
    for swap in range(2):
        for attempt in range(3):
            try:
                pid = publish_reel(token, out, cap)
                break
            except RuntimeError as e:
                log(f"Ошибка публикации {r['id']} (попытка {attempt + 1}): {e}")
                if "загрузка видео" not in str(e) or attempt == 2:
                    break
                time.sleep(90)
        if pid or want or swap == 1:
            break
        st["posted"].append({"id": r["id"], "block": r["block"], "fmt": r["fmt"], "post": "failed",
                             "at": dt.datetime.now(dt.timezone.utc).isoformat()})
        save_state(st)
        r = pick(rankings, st)
        if not r:
            break
        music = render(r, out, n, theme)
        cap = caption(r, n)
        log(f"reels (замена): {r['id']} ({r['block']}, {r['fmt']})")
    if not pid:
        raise RuntimeError("Reels: Instagram не принял ролик и замену")
    st["posted"].append({"id": r["id"], "block": r["block"], "fmt": r["fmt"], "at": dt.datetime.now(dt.timezone.utc).isoformat(),
                         "post": pid, "music": music, "slot": slot_env or None,
                         "prog": prog_of(r["id"], r["fmt"], r["block"], r.get("hook_text") or ""), "voice": bool(r.get("_voice"))})
    save_state(st)
    log(f"Опубликовано: {pid}")
    try:
        if r["fmt"] not in ("markets", "insiders"):  # итоги дня и сводка инсайдеров в канале уже есть
            queue_telegram(r)
    except Exception as e:  # noqa: BLE001  зеркало в Telegram не должно ломать публикацию
        log(f"Пост в Telegram не поставлен: {e!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Банк «Экономика страны за минуту» (05.12.2026).

Для каждой страны 6 показателей Всемирного банка за 2000-2025: ВВП, ВВП на человека, рост экономики, инфляция,
экспорт, резервы (или население). Для ВВП и ВВП на человека считается место в мире.
Для заставки ролика качается вертикальное стоковое видео города с Pixabay (5 секунд, без звука) в assets/stock/.

Запуск в GitHub Actions (workflow build-country): python scripts/build_country.py → bank/country.json
"""
import json
import os
import subprocess
import time
from collections import defaultdict

import requests

BANK, STOCK = "bank", "assets/stock"
KEY = os.environ.get("PIXABAY_KEY", "")
LOG = []

# iso2: (именительный, родительный, запрос для стокового видео)
COUNTRIES = {
    "RU": ("Россия", "России", "moscow city"),
    "KZ": ("Казахстан", "Казахстана", "almaty"),
    "UZ": ("Узбекистан", "Узбекистана", "samarkand"),
    "BY": ("Беларусь", "Беларуси", "minsk"),
    "AZ": ("Азербайджан", "Азербайджана", "baku"),
    "GE": ("Грузия", "Грузии", "tbilisi"),
    "AM": ("Армения", "Армении", "yerevan"),
    "KG": ("Киргизия", "Киргизии", "kyrgyzstan"),
    "TJ": ("Таджикистан", "Таджикистана", "tajikistan"),
    "US": ("США", "США", "new york skyline"),
    "CN": ("Китай", "Китая", "shanghai"),
    "AE": ("ОАЭ", "ОАЭ", "dubai skyline"),
    "TR": ("Турция", "Турции", "istanbul"),
    "DE": ("Германия", "Германии", "frankfurt skyline"),
    "IN": ("Индия", "Индии", "mumbai"),
    "JP": ("Япония", "Японии", "tokyo"),
    # 13.12: формат дал больше всего подписок с ролика, банк расширен до 42 стран (очередь на 2-3 месяца)
    "GB": ("Великобритания", "Великобритании", "london"),
    "FR": ("Франция", "Франции", "paris"),
    "SA": ("Саудовская Аравия", "Саудовской Аравии", "riyadh"),
    "KR": ("Южная Корея", "Южной Кореи", "seoul"),
    "BR": ("Бразилия", "Бразилии", "rio de janeiro"),
    "CH": ("Швейцария", "Швейцарии", "zurich"),
    "IL": ("Израиль", "Израиля", "tel aviv"),
    "PL": ("Польша", "Польши", "warsaw"),
    "IT": ("Италия", "Италии", "milan"),
    "ES": ("Испания", "Испании", "madrid"),
    "CA": ("Канада", "Канады", "toronto"),
    "AU": ("Австралия", "Австралии", "sydney"),
    "MX": ("Мексика", "Мексики", "mexico city"),
    "ID": ("Индонезия", "Индонезии", "jakarta"),
    "IR": ("Иран", "Ирана", "tehran"),
    "EG": ("Египет", "Египта", "cairo"),
    "SG": ("Сингапур", "Сингапура", "singapore"),
    "NO": ("Норвегия", "Норвегии", "oslo"),
    "VN": ("Вьетнам", "Вьетнама", "vietnam city"),
    "TH": ("Таиланд", "Таиланда", "bangkok"),
    "AR": ("Аргентина", "Аргентины", "buenos aires"),
    "RS": ("Сербия", "Сербии", "belgrade"),
    "MD": ("Молдавия", "Молдавии", "chisinau"),
    "TM": ("Туркмения", "Туркмении", "ashgabat"),
    "MN": ("Монголия", "Монголии", "mongolia"),
    "QA": ("Катар", "Катара", "doha"),
}
CIS = {"RU", "KZ", "UZ", "BY", "AZ", "GE", "AM", "KG", "TJ", "MD", "TM"}
# код: (название главы, единица, вид графика)
IND = [
    ("NY.GDP.MKTP.CD", "Размер экономики, ВВП", "usd", "line"),
    ("NY.GDP.PCAP.CD", "ВВП на человека", "usd_pc", "line"),
    ("NY.GDP.MKTP.KD.ZG", "Рост экономики за год", "pct", "cols"),
    ("FP.CPI.TOTL.ZG", "Инфляция за год", "pct", "cols"),
    ("NE.EXP.GNFS.CD", "Экспорт товаров и услуг", "usd", "line"),
    ("FI.RES.TOTL.CD", "Резервы, включая золото", "usd", "line"),
    ("SP.POP.TOTL", "Население", "people", "line"),
]
RANKED = {"NY.GDP.MKTP.CD", "NY.GDP.PCAP.CD"}


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.append(s)


def get(url, **kw):
    for i in range(4):
        try:
            r = requests.get(url, timeout=60, **kw)
            if r.status_code == 200:
                return r
        except requests.RequestException as e:  # noqa: PERF203
            log("повтор", url[:80], repr(e)[:80])
        time.sleep(3 * (i + 1))
    return None


def real_countries():
    js = get("https://api.worldbank.org/v2/country?format=json&per_page=400").json()[1]
    return {c["iso2Code"] for c in js if c["region"]["value"] != "Aggregates"}


def series_all(code, real):
    r = get(f"https://api.worldbank.org/v2/country/all/indicator/{code}?format=json&per_page=20000&date=2000:2025")
    by = defaultdict(dict)
    if r is None or len(r.json()) < 2 or r.json()[1] is None:
        log("пусто", code)
        return by
    for row in r.json()[1]:
        iso = row["country"]["id"]
        if iso in real and row["value"] is not None:
            by[iso][int(row["date"])] = float(row["value"])
    return by


def rank(by, iso):
    """Место страны в мире в последнем году, где у страны есть данные и отчитались хотя бы 150 стран."""
    if iso not in by or not by[iso]:
        return None, None
    for y in sorted(by[iso], reverse=True):
        vals = [v[y] for v in by.values() if y in v]
        if len(vals) >= 150:
            return 1 + sum(1 for v in vals if v > by[iso][y]), y
    return None, None


def stock(iso, q):
    """Вертикальный ролик города с Pixabay: 5 секунд, 1080x1920, без звука."""
    out = os.path.join(STOCK, f"{iso}.mp4")
    if iso in NO_VIDEO:
        return False
    if os.path.exists(out) or not KEY:
        return os.path.exists(out)
    r = get("https://pixabay.com/api/videos/", params={"key": KEY, "q": q, "per_page": 30, "safesearch": "true"})
    hits = (r.json().get("hits", []) if r else [])
    if not hits:
        log("нет видео", iso, q)
        return False
    # 05.12: по одному запросу Pixabay отдавал случайные ролики (мех на «yerevan», клоун на «wall street»).
    # Берём только ролики, у которых в тегах есть нужное слово; иначе заставки нет.
    need = MUST.get(iso, [q.split()[0]])
    hits = [h for h in hits if any(w in h.get("tags", "").lower() for w in need)]
    if not hits:
        log("нет подходящего видео", iso, q, need)
        return False
    hits.sort(key=lambda h: (h["videos"]["large"]["height"] > h["videos"]["large"]["width"], h.get("likes", 0)), reverse=True)
    h = hits[0]
    v = h["videos"]["large"] if h["videos"]["large"]["url"] else h["videos"]["medium"]
    raw = os.path.join(STOCK, "_raw.mp4")
    open(raw, "wb").write(get(v["url"]).content)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1", "-i", raw, "-t", "5", "-an", "-vf",
                    "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p", out], check=True)
    os.remove(raw)
    meta = json.load(open(os.path.join(STOCK, "credits.json"))) if os.path.exists(os.path.join(STOCK, "credits.json")) else {}
    meta[iso] = {"source": "Pixabay", "id": h["id"], "user": h["user"], "page": h["pageURL"], "query": q}
    json.dump(meta, open(os.path.join(STOCK, "credits.json"), "w"), ensure_ascii=False, indent=1)
    log("видео", iso, h["pageURL"])
    return True


def safe_stock(iso, q):
    try:
        return stock(iso, q)
    except Exception as e:  # noqa: BLE001  без видео ролик начнётся с тёмной заставки
        log("видео не скачалось", iso, repr(e)[:120])
        return False


# темы для заставок других роликов («Если бы вы вложили»): файл assets/stock/<тема>.mp4
# 05.12: проверено глазами, на Pixabay нет подходящего видео этих городов (мех, лес, поле, ночные горы).
# Заставка у них без видео, на тёмном фоне с флагом.
NO_VIDEO = {"AM", "BY", "DE", "GE"}
MUST = {"BR": ["rio", "brazil"], "IL": ["tel aviv", "israel"], "MX": ["mexico"], "VN": ["vietnam", "saigon", "hanoi"],
        "AR": ["buenos", "argentina"], "MN": ["mongolia", "ulaanbaatar"], "SA": ["riyadh", "saudi"],
        "US": ["new york", "manhattan"], "DE": ["frankfurt"], "IN": ["mumbai"], "AM": ["yerevan", "armenia"],
        "AZ": ["baku"], "BY": ["minsk"], "GE": ["tbilisi"], "KG": ["kyrgyz", "bishkek"], "TJ": ["tajik", "dushanbe"],
        "wallstreet": ["skyscraper", "skyline", "downtown"], "gold": ["gold bar", "bullion", "gold bars"],
        "bonds": ["business", "office", "city"], "money": ["money", "dollar"], "crypto": ["bitcoin", "crypto"],
        "trading": ["stock", "trading", "chart", "finance"]}
TOPICS = {"wallstreet": "financial district skyscrapers", "trading": "stock market", "gold": "gold bars", "crypto": "bitcoin",
          "money": "dollar money", "bonds": "office business"}


def main():
    os.makedirs(STOCK, exist_ok=True)
    for t, q in TOPICS.items():
        safe_stock(t, q)
    real = real_countries()
    data = {code: series_all(code, real) for code, *_ in IND}
    out = []
    for iso, (name, gen, q) in COUNTRIES.items():
        ch = []
        for code, title, unit, kind in IND:
            pts = sorted(data[code].get(iso, {}).items())
            if len(pts) < 8:
                continue
            item = {"code": code, "title": title, "unit": unit, "kind": kind, "points": [[y, v] for y, v in pts],
                    "year": pts[-1][0], "value": pts[-1][1]}
            if code in RANKED:
                item["rank"], item["rank_year"] = rank(data[code], iso)
            ch.append(item)
        # 6 глав: резервы, если есть, иначе население
        if any(c["code"] == "FI.RES.TOTL.CD" for c in ch):
            ch = [c for c in ch if c["code"] != "SP.POP.TOTL"]
        ch = ch[:6]
        if len(ch) < 5:
            log("мало данных", iso, len(ch))
            continue
        out.append({"id": f"cty_{iso.lower()}", "block": "country", "fmt": "country", "iso2": iso, "name": name, "gen": gen,
                    "cis": iso in CIS, "chapters": ch, "stock": safe_stock(iso, q),
                    "source": "World Bank", "source_full": "World Bank, World Development Indicators"})
        log(iso, [f"{c['code']}:{c['year']}" for c in ch], "ранг ВВП", ch[0].get("rank"))
    json.dump(out, open(f"{BANK}/country.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("Итого:", len(out))
    open(f"{BANK}/logs/country_log.txt", "w", encoding="utf-8").write("\n".join(LOG) + "\n")


if __name__ == "__main__":
    main()

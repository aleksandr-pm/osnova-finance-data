"""OSNOVA Finance: сборка банка рейтингов из открытых данных.

Источники: World Bank WDI (API), FAOSTAT (bulk-выгрузки).
Результат:
  bank/rankings.json   все рейтинги
  bank/threads.md      готовые тексты Threads
  bank/cards/*.png     карточки 1080x1350
"""
import io
import json
import os
import sys
import time
import zipfile
from collections import defaultdict

import pandas as pd
import pycountry
import requests
from babel import Locale

sys.path.insert(0, os.path.dirname(__file__))
from fmt import fmt_value, flag  # noqa: E402
from render import render_card, render_cover  # noqa: E402
import photos  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "bank")
CACHE = os.path.join(ROOT, ".cache")
os.makedirs(os.path.join(OUT, "cards"), exist_ok=True)
os.makedirs(CACHE, exist_ok=True)

MIN_YEAR = 2022  # старее данные в банк не берём
UA = {"User-Agent": "osnova-finance-data-builder/1.0"}

# ---------------------------------------------------------------- страны
RU_NAMES = Locale("ru").territories
OVERRIDE = {
    "US": "США", "GB": "Великобритания", "AE": "ОАЭ", "RU": "Россия",
    "KR": "Южная Корея", "KP": "КНДР", "CD": "ДР Конго", "CG": "Республика Конго",
    "HK": "Гонконг", "MO": "Макао", "TW": "Тайвань", "CZ": "Чехия",
    "BA": "Босния и Герцеговина", "CI": "Кот-д’Ивуар", "MM": "Мьянма",
    "VN": "Вьетнам", "LA": "Лаос", "IR": "Иран", "SY": "Сирия", "TZ": "Танзания",
    "BO": "Боливия", "VE": "Венесуэла", "MK": "Северная Македония",
    "MD": "Молдова", "PS": "Палестина", "DO": "Доминиканская Республика",
    "CF": "ЦАР", "SA": "Саудовская Аравия", "NZ": "Новая Зеландия",
    "ZA": "ЮАР", "PG": "Папуа-Новая Гвинея",
    "TL": "Восточный Тимор", "XK": "Косово", "CV": "Кабо-Верде",
    "SZ": "Эсватини", "TR": "Турция", "KG": "Киргизия", "BY": "Беларусь",
}
# аудитория: страны, чьё место показываем отдельной строкой
CIS_HOOK = ["RU", "KZ", "UZ", "BY", "AZ", "AM", "GE", "KG", "TJ", "MD", "TM"]
EX_USSR = ["RU", "UA", "BY", "MD", "KZ", "UZ", "KG", "TJ", "TM",
           "AZ", "AM", "GE", "LT", "LV", "EE"]


def ru_name(iso2, fallback=""):
    if iso2 in OVERRIDE:
        return OVERRIDE[iso2]
    return RU_NAMES.get(iso2, fallback or iso2)


def m49_to_iso2(m49):
    m49 = str(m49).strip().strip("'").zfill(3)
    c = pycountry.countries.get(numeric=m49)
    return c.alpha_2 if c else None


# ---------------------------------------------------------------- утилиты
def log(*a):
    print(*a, flush=True)


def get(url, **kw):
    for attempt in range(4):
        try:
            r = requests.get(url, headers=UA, timeout=kw.pop("timeout", 120), **kw)
            if r.status_code == 200:
                return r
            log(f"  HTTP {r.status_code} {url}")
        except Exception as e:  # noqa: BLE001
            log(f"  ошибка {e} {url}")
        time.sleep(5 * (attempt + 1))
    return None


def pick_year(by_year):
    """Последний год, где стран не меньше 70% от максимума за период."""
    if not by_year:
        return None
    mx = max(len(v) for v in by_year.values())
    for y in sorted(by_year, reverse=True):
        if len(by_year[y]) >= 0.7 * mx and len(by_year[y]) >= 10:
            return y
    return None


def make_ranking(rid, block, title, unit, year, source, source_full, values,
                 asc=False, note="", hook=True):
    """values: dict iso2 -> number (или name -> number при отсутствии iso)."""
    rows = sorted(values.items(), key=lambda kv: kv[1], reverse=not asc)
    full = [{"iso2": k, "name": ru_name(k), "value": v, "flag": flag(k),
             "text": fmt_value(v, unit)} for k, v in rows]
    for i, r in enumerate(full, 1):
        r["rank"] = i
    cis = []
    if hook:
        for r in full[5:60]:
            if r["iso2"] in CIS_HOOK:
                cis.append({"name": r["name"], "rank": r["rank"], "in_top10": r["rank"] <= 10})
            if len(cis) == 3:
                break
    return {
        "id": rid, "block": block, "title": title, "unit": unit, "year": int(year),
        "source": source, "source_full": source_full, "note": note,
        "countries": len(full), "top": full[:10], "cis": cis,
    }


# ---------------------------------------------------------------- World Bank
WDI = [
    # код, блок, заголовок, единица, asc, фильтр населения
    ("NY.GDP.MKTP.CD", "economy", "Крупнейшие экономики мира по ВВП", "usd", False, False),
    ("NY.GDP.MKTP.PP.CD", "economy", "Крупнейшие экономики по ВВП с учётом паритета покупательной способности", "usd", False, False),
    ("NY.GDP.PCAP.CD", "economy", "Самый высокий ВВП на душу населения", "usd_pc", False, True),
    ("NY.GDP.MKTP.KD.ZG", "economy", "Самый быстрый рост экономики", "pct", False, True),
    ("SL.UEM.TOTL.ZS", "economy", "Самая высокая безработица", "pct", False, True),
    ("SL.UEM.TOTL.ZS", "economy", "Самая низкая безработица", "pct", True, True),
    ("NY.GNS.ICTR.ZS", "economy", "Больше всех сберегают: валовые сбережения в % от ВВП", "pct", False, True),
    ("GC.TAX.TOTL.GD.ZS", "economy", "Самая высокая налоговая нагрузка: налоги в % от ВВП", "pct", False, True),
    ("FI.RES.TOTL.CD", "money", "Крупнейшие резервы страны, включая золото", "usd", False, False),
    ("CM.MKT.LCAP.CD", "money", "Крупнейшие фондовые рынки по капитализации компаний", "usd", False, False),
    ("BX.KLT.DINV.CD.WD", "money", "Больше всего прямых иностранных инвестиций", "usd", False, False),
    ("BX.TRF.PWKR.CD.DT", "money", "Больше всего денег получают от мигрантов", "usd", False, False),
    ("BM.TRF.PWKR.CD.DT", "money", "Больше всего денег мигранты отправляют из этих стран", "usd", False, False),
    ("BX.TRF.PWKR.DT.GD.ZS", "money", "Переводы мигрантов в % от ВВП: самые зависимые экономики", "pct", False, True),
    ("NE.EXP.GNFS.CD", "economy", "Крупнейшие экспортёры товаров и услуг", "usd", False, False),
    ("TX.VAL.TECH.CD", "economy", "Крупнейшие экспортёры высоких технологий", "usd", False, False),
    ("BN.CAB.XOKA.GD.ZS", "economy", "Самый большой профицит внешней торговли и доходов, % ВВП", "pct", False, True),
]
WDI_CIS = [
    ("NY.GDP.PCAP.CD", "Страны бывшего СССР: ВВП на душу населения", "usd_pc"),
    ("NY.GDP.MKTP.CD", "Страны бывшего СССР: размер экономики", "usd"),
    ("FP.CPI.TOTL.ZG", "Страны бывшего СССР: инфляция", "pct"),
    ("NY.GDP.MKTP.KD.ZG", "Страны бывшего СССР: рост экономики", "pct"),
    ("BX.TRF.PWKR.DT.GD.ZS", "Страны бывшего СССР: переводы мигрантов в % от ВВП", "pct"),
    ("BX.KLT.DINV.CD.WD", "Страны бывшего СССР: прямые иностранные инвестиции", "usd"),
    ("FI.RES.TOTL.CD", "Страны бывшего СССР: резервы, включая золото", "usd"),
    ("SL.UEM.TOTL.ZS", "Страны бывшего СССР: безработица", "pct"),
]


def wdi_countries():
    r = get("https://api.worldbank.org/v2/country?format=json&per_page=400")
    data = r.json()[1]
    return {c["iso2Code"] for c in data if c["region"]["value"] != "Aggregates"}


def wdi_series(code, real):
    r = get(f"https://api.worldbank.org/v2/country/all/indicator/{code}"
            f"?format=json&per_page=20000&date=2000:2025")
    if r is None:
        return {}
    js = r.json()
    if len(js) < 2 or js[1] is None:
        log(f"  WDI {code}: пусто")
        return {}
    by_year = defaultdict(dict)
    for row in js[1]:
        iso = row["country"]["id"]
        if iso in real and row["value"] is not None:
            by_year[int(row["date"])][iso] = float(row["value"])
    return by_year


WDI_CACHE = {}


def build_wdi():
    out = []
    real = wdi_countries()
    log(f"WDI: стран {len(real)}")
    pop_y = wdi_series("SP.POP.TOTL", real)
    py = max(pop_y) if pop_y else None
    pop = pop_y.get(py, {})
    cache = WDI_CACHE
    for code, block, title, unit, asc, popf in WDI:
        by_year = cache.setdefault(code, wdi_series(code, real))
        y = pick_year(by_year)
        if not y or y < MIN_YEAR:
            log(f"  WDI {code}: нет свежего года ({y})")
            continue
        vals = by_year[y]
        note = ""
        if popf:
            vals = {k: v for k, v in vals.items() if pop.get(k, 0) >= 1_000_000}
            note = "страны с населением от 1 млн"
        rid = f"wdi_{code}_{'asc' if asc else 'desc'}".replace(".", "_").lower()
        out.append(make_ranking(rid, block, title, unit, y, "World Bank",
                                "World Bank, World Development Indicators", vals,
                                asc=asc, note=note))
        log(f"  {rid}: {y}, стран {len(vals)}")
    for code, title, unit in WDI_CIS:
        by_year = cache.setdefault(code, wdi_series(code, real))
        # год, где есть данные хотя бы по 10 из 15
        y = None
        for yy in sorted(by_year, reverse=True):
            if sum(1 for k in EX_USSR if k in by_year[yy]) >= 10:
                y = yy
                break
        if not y or y < MIN_YEAR:
            log(f"  CIS {code}: нет свежего года ({y})")
            continue
        vals = {k: by_year[y][k] for k in EX_USSR if k in by_year[y]}
        rid = f"cis_{code}".replace(".", "_").lower()
        out.append(make_ranking(rid, "cis", title, unit, y, "World Bank",
                                "World Bank, World Development Indicators", vals,
                                hook=False))
        log(f"  {rid}: {y}, стран {len(vals)}")
    for code, *_ in WDI_TRENDS:
        if code not in cache:
            cache[code] = wdi_series(code, real)
    return out


# ---------------------------------------------------------------- FAOSTAT
# код товара FAO: родительный падеж
FAO_PROD = {
    15: "пшеницы", 56: "кукурузы", 27: "риса", 44: "ячменя", 236: "соевых бобов",
    656: "кофе", 661: "какао-бобов", 667: "чая", 156: "сахарного тростника",
    116: "картофеля", 515: "яблок", 486: "бананов", 560: "винограда",
    388: "томатов", 267: "подсолнечника", 270: "рапса", 257: "пальмового масла",
    261: "оливкового масла", 564: "вина", 867: "говядины", 1058: "курятины",
    882: "коровьего молока", 1062: "куриных яиц", 767: "хлопка", 572: "авокадо",
    490: "апельсинов", 1182: "мёда", 403: "лука", 221: "миндаля", 225: "фундука",
    223: "фисташек", 268: "подсолнечного масла", 1035: "свинины",
}
FAO_TRADE = {
    15: "пшеницы", 56: "кукурузы", 31: "риса", 44: "ячменя", 236: "соевых бобов",
    656: "кофе", 661: "какао-бобов", 667: "чая", 162: "сахара-сырца",
    268: "подсолнечного масла", 257: "пальмового масла", 261: "оливкового масла",
    564: "вина", 486: "бананов", 515: "яблок", 572: "авокадо",
    767: "хлопка", 270: "рапса",
}
FAO_FILES = {
    "QCL": "https://bulks-faostat.fao.org/production/Production_Crops_Livestock_E_All_Data_(Normalized).zip",
    "TCL": "https://bulks-faostat.fao.org/production/Trade_CropsLivestock_E_All_Data_(Normalized).zip",
}


def fao_url(code):
    r = get("https://fenixservices.fao.org/faostat/static/bulkdownloads/datasets_E.json")
    if r is not None:
        def walk(o):
            if isinstance(o, dict):
                if o.get("DatasetCode") == code and o.get("FileLocation"):
                    return o["FileLocation"]
                for v in o.values():
                    x = walk(v)
                    if x:
                        return x
            elif isinstance(o, list):
                for v in o:
                    x = walk(v)
                    if x:
                        return x
            return None
        try:
            u = walk(r.json())
            if u:
                return u
        except Exception as e:  # noqa: BLE001
            log(f"  datasets_E.json: {e}")
    return FAO_FILES[code]


def fao_load(code, items, elements, min_year=2015):
    path = os.path.join(CACHE, f"{code}.zip")
    if not os.path.exists(path):
        url = fao_url(code)
        log(f"FAO {code}: скачиваю {url}")
        with requests.get(url, headers=UA, stream=True, timeout=900) as r:
            r.raise_for_status()
            with open(path, "wb") as f:
                for ch in r.iter_content(1 << 20):
                    f.write(ch)
    log(f"FAO {code}: {os.path.getsize(path) // (1 << 20)} МБ")
    zf = zipfile.ZipFile(path)
    name = max((n for n in zf.namelist() if n.endswith(".csv")),
               key=lambda n: zf.getinfo(n).file_size)
    cols = ["Area Code", "Area Code (M49)", "Area", "Item Code", "Item",
            "Element Code", "Year", "Value"]
    parts = []
    for ch in pd.read_csv(zf.open(name), usecols=cols, chunksize=2_000_000,
                          encoding="utf-8", encoding_errors="replace",
                          dtype={"Area Code (M49)": str}, low_memory=False):
        ch = ch[ch["Item Code"].isin(items) & ch["Element Code"].isin(elements)
                & (ch["Year"] >= min_year) & (ch["Area Code"] < 5000)
                & (ch["Area Code"] != 351)]
        parts.append(ch)
    df = pd.concat(parts)
    log(f"FAO {code}: строк после фильтра {len(df)}")
    names = df.groupby("Item Code")["Item"].first().to_dict()
    for k in sorted(names):
        log(f"    товар {k}: {names[k]}")
    return df


def fao_by_year(df, item, element, mult):
    d = df[(df["Item Code"] == item) & (df["Element Code"] == element) & (df["Value"] > 0)]
    by_year = defaultdict(dict)
    for m49, y, v in zip(d["Area Code (M49)"], d["Year"], d["Value"]):
        iso = m49_to_iso2(m49)
        if iso:
            by_year[int(y)][iso] = by_year[int(y)].get(iso, 0) + float(v) * mult
    return by_year


def fao_rankings(df, element, mapping, kind, unit, mult):
    out = []
    for item, gen in mapping.items():
        d = df[(df["Item Code"] == item) & (df["Element Code"] == element)
               & (df["Value"] > 0)]
        if d.empty:
            log(f"  FAO {kind} {item}: нет данных")
            continue
        by_year = defaultdict(dict)
        for m49, y, v in zip(d["Area Code (M49)"], d["Year"], d["Value"]):
            iso = m49_to_iso2(m49)
            if iso:
                by_year[int(y)][iso] = by_year[int(y)].get(iso, 0) + float(v) * mult
        y = pick_year(by_year)
        if not y:
            continue
        title = {"prod": f"Крупнейшие производители {gen}",
                 "exp": f"Крупнейшие экспортёры {gen}",
                 "imp": f"Крупнейшие импортёры {gen}"}[kind]
        rk = make_ranking(f"fao_{kind}_{item}", "agro", title, unit, y,
                          "FAOSTAT", "FAOSTAT, ФАО ООН", by_year[y])
        rk["hook_tpl"] = {"prod": f"{{L}} производит больше всех {gen}: [v]",
                          "exp": f"{{L}} продаёт больше всех {gen}: [v]",
                          "imp": f"{{L}} покупает больше всех {gen}: [v]"}[kind]
        out.append(rk)
        log(f"  fao_{kind}_{item}: {y}, стран {len(by_year[y])}")
    return out


def build_fao():
    out = []
    try:
        q = fao_load("QCL", list(FAO_PROD), [5510], min_year=2000)
        out += fao_rankings(q, 5510, FAO_PROD, "prod", "t", 1)
        for item, gen in FAO_TRENDS.items():
            t = make_trend(f"line_agro_prod_{item}", "agro",
                           f"Производство {gen}: крупнейшие производители",
                           f"{{G}}: производство {gen} выросло [v] с {{S}} года", "t",
                           fao_by_year(q, item, 5510, 1), "FAOSTAT", "FAOSTAT, ФАО ООН", 2000)
            if t:
                out.append(t)
                log(f"  line_agro_prod_{item}: {t['start']}-{t['year']}")
        # 20.12: производство по странам бывшего СССР (просьба Александра: больше гонок из FAO, СНГ и мир)
        for item, (gen, isos) in FAO_CIS_PROD.items():
            t = make_trend(f"line_cis_agro_prod_{item}", "cis",
                           f"Производство {gen}: страны бывшего СССР",
                           f"{{G}}: производство {gen} выросло [v] с {{S}} года", "t",
                           fao_by_year(q, item, 5510, 1), "FAOSTAT", "FAOSTAT, ФАО ООН", 2000, isos=isos)
            if t:
                out.append(t)
                log(f"  line_cis_agro_prod_{item}: {t['start']}-{t['year']}, {t['hook_text']}")
        del q
    except Exception as e:  # noqa: BLE001
        log(f"FAO QCL ошибка: {e}")
    try:
        t = fao_load("TCL", list(FAO_TRADE), [5922, 5622], min_year=2000)  # 20.12: с 2000 года, для гонок экспортёров и импортёров
        out += fao_rankings(t, 5922, FAO_TRADE, "exp", "usd", 1000)
        out += fao_rankings(t, 5622, FAO_TRADE, "imp", "usd", 1000)
        for item, gen in FAO_SHARES.items():
            by_year = fao_by_year(t, item, 5922, 1000)
            y = pick_year(by_year)
            if not y:
                continue
            sh = make_share(f"share_exp_{item}", "agro", f"Доли в мировом экспорте {gen}",
                            f"Пять стран дают [v] мирового экспорта {gen}", "usd",
                            by_year[y], y, "FAOSTAT", "FAOSTAT, ФАО ООН")
            if sh:
                out.append(sh)
                log(f"  share_exp_{item}: {y}, топ-5 {sh['top_sum']:.1f}%")
        # 20.12: экспортёры и импортёры по годам (из них reel.py делает «гонку по годам»)
        for item, gen in FAO_TRADE_TRENDS.items():
            for kind, el, word, who in (("exp", 5922, "экспорт", "экспортёры"), ("imp", 5622, "импорт", "импортёры")):
                tr = make_trend(f"line_agro_{kind}_{item}", "agro",
                                f"{word.capitalize()} {gen}: крупнейшие {who}",
                                f"{{G}}: {word} {gen} вырос [v] с {{S}} года", "usd",
                                fao_by_year(t, item, el, 1000), "FAOSTAT", "FAOSTAT, ФАО ООН", 2000, max_ratio=100, prefer=CIS_HOOK)
                if tr:
                    out.append(tr)
                    log(f"  line_agro_{kind}_{item}: {tr['start']}-{tr['year']}, {tr['hook_text']}")
                else:
                    log(f"  line_agro_{kind}_{item}: мало данных")
        for item, (gen, isos) in FAO_CIS_EXP.items():
            tr = make_trend(f"line_cis_agro_exp_{item}", "cis", f"Экспорт {gen}: страны бывшего СССР",
                            f"{{G}}: экспорт {gen} вырос [v] с {{S}} года", "usd",
                            fao_by_year(t, item, 5922, 1000), "FAOSTAT", "FAOSTAT, ФАО ООН", 2000, isos=isos, max_ratio=100, prefer=CIS_HOOK)
            if tr:
                out.append(tr)
                log(f"  line_cis_agro_exp_{item}: {tr['start']}-{tr['year']}, {tr['hook_text']}")
    except Exception as e:  # noqa: BLE001
        log(f"FAO TCL ошибка: {e}")
    return out


# ---------------------------------------------------------------- линии и доли
def growth_text(ratio):
    if ratio >= 1.5:
        txt = fmt_value(ratio, "num1")
        if "," in txt:
            word = "раза"  # дробное: «в 8,4 раза»
        else:
            n = int(txt.replace("\u00a0", ""))
            word = "раза" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "раз"
        return f"в {txt} {word}"
    return "на " + fmt_value((ratio - 1) * 100, "pct0")


def make_trend(rid, block, title, hook_tpl, unit, by_year, source, source_full,
               start, isos=None, n=5, note="", pad=True, max_ratio=None, prefer=None):
    """Линейный график: n стран за период start..последний полный год."""
    y_end = pick_year(by_year) if isos is None else max(
        (yy for yy in by_year if sum(1 for k in isos if k in by_year[yy]) >= max(3, len(isos) - 2)),
        default=None)
    if not y_end or y_end < MIN_YEAR:
        return None
    s0 = min((yy for yy in by_year if yy >= start), default=None)
    if s0 is None:
        return None
    if isos:
        pool = [k for k in EX_USSR if k not in isos and not ("без России" in title and k == "RU")]
        pool.sort(key=lambda k: by_year[y_end].get(k, 0), reverse=True)
        cand = list(isos) + (pool if pad else [])  # pad=False: только названные страны (группы: «Большая семёрка», БРИКС)
    else:
        cand = sorted(by_year[y_end], key=lambda k: by_year[y_end][k], reverse=True)[:14]
    series = []
    for k in cand:
        if len(series) == 10:
            break
        if k not in by_year[y_end]:
            continue
        pts = [[yy, by_year[yy][k]] for yy in range(s0, y_end + 1) if k in by_year.get(yy, {})]
        if len(pts) < 0.7 * (y_end - s0 + 1) or pts[0][0] > s0 + 2 or pts[0][1] <= 0:
            continue
        ratio = pts[-1][1] / pts[0][1]
        series.append({"iso2": k, "name": ru_name(k), "flag": flag(k), "points": pts,
                       "ratio": ratio, "start": pts[0][0],
                       "value": pts[-1][1], "text": fmt_value(pts[-1][1], unit),
                       "growth": growth_text(ratio) if ratio > 1 else ""})
    if len(series) < 3:
        return None
    series.sort(key=lambda x: x["value"], reverse=True)
    for i, r in enumerate(series, 1):
        r["rank"] = i
    # max_ratio: рост с почти нулевой базы («в 3 000 раз») в крючок не берём, выделяем следующую страну
    g = max([x for x in series if not max_ratio or x["ratio"] <= max_ratio] or series, key=lambda x: x["ratio"])
    # prefer: если в десятке есть страна аудитории (бывший СССР) с ростом от 1,5 раза, крючок про неё (самую крупную из них)
    pref = [x for x in series if x["iso2"] in (prefer or ()) and 1.5 <= x["ratio"] <= 1000]
    if pref:
        g = max(pref, key=lambda x: x["value"])
    if g["ratio"] <= 1:
        return None
    g["hl"] = True
    # на графике 5 крупнейших + самая быстрорастущая, в тексте все (до 10)
    chart = series[:n] + ([g] if g not in series[:n] else [])
    before, after = hook_tpl.replace("{G}", g["name"]).replace("{S}", str(g["start"])).split("[v]")
    # рост больше чем в 1 000 раз (экспорт с почти нулевой базы) в таблице не показываем: число верное, но выглядит ошибкой
    top = [dict(x, text=f"{x['text']}" + (f", рост {x['growth']}" if x["growth"] and x["ratio"] <= 1000 else "")) for x in series]
    return {
        "id": rid, "block": block, "type": "line", "title": title, "unit": unit,
        "year": int(y_end), "start": int(s0), "source": source, "source_full": source_full,
        "note": note, "countries": len(series), "series": chart, "series_all": series,
        "top": top, "cis": [],
        "hook": [x for x in [[before.strip(), False], [g["growth"], True], [after.strip(), False]] if x[0]],
        "hook_text": (before + g["growth"] + after).strip(),
    }


def make_share(rid, block, title, hook_tpl, unit, vals, year, source, source_full, n=5):
    total = sum(vals.values())
    if total <= 0 or len(vals) < 10:
        return None
    rows = sorted(vals.items(), key=lambda kv: kv[1], reverse=True)
    top10 = []
    for i, (k, v) in enumerate(rows[:10], 1):
        sh = v / total * 100
        top10.append({"iso2": k, "name": ru_name(k), "flag": flag(k), "rank": i, "value": v,
                      "share": sh, "text": fmt_value(sh, "pct")})
    top = top10[:n]
    top_sum = sum(x["share"] for x in top)
    rest = 100 - top_sum
    hv = fmt_value(top_sum, "pct0")
    before, after = hook_tpl.split("[v]")
    return {
        "id": rid, "block": block, "type": "donut", "title": title, "unit": unit,
        "year": int(year), "source": source, "source_full": source_full, "note": "",
        "countries": len(vals), "top": top, "top10": top10, "rest": rest, "top_sum": top_sum, "cis": [],
        "hook": [x for x in [[before.strip(), False], [hv, True], [after.strip(), False]] if x[0]],
        "hook_text": (before + hv + after).strip(),
    }


WDI_TRENDS = [
    # код, блок, заголовок, крючок, единица, страны (None = топ-5 по последнему году)
    ("NY.GDP.MKTP.CD", "economy", "Как росли крупнейшие экономики мира, ВВП",
     "{G}: экономика выросла [v] с {S} года", "usd", None),
    ("NE.EXP.GNFS.CD", "economy", "Экспорт товаров и услуг: крупнейшие экспортёры",
     "{G}: экспорт вырос [v] с {S} года", "usd", None),
    ("FI.RES.TOTL.CD", "money", "Резервы стран, включая золото: лидеры",
     "{G}: резервы выросли [v] с {S} года", "usd", None),
    ("BX.TRF.PWKR.CD.DT", "money", "Переводы мигрантов: крупнейшие получатели",
     "{G}: переводы мигрантов выросли [v] с {S} года", "usd", None),
    ("NY.GDP.PCAP.CD", "cis", "ВВП на душу населения: страны бывшего СССР",
     "{G}: ВВП на человека вырос [v] с {S} года", "usd_pc", ["RU", "KZ", "BY", "AZ", "UZ", "AM", "GE"]),
    ("NY.GDP.MKTP.CD", "cis", "Размер экономики: страны бывшего СССР без России",
     "{G}: экономика выросла [v] с {S} года", "usd", ["KZ", "UZ", "BY", "AZ", "GE", "AM"]),
    ("BX.TRF.PWKR.CD.DT", "cis", "Переводы мигрантов: страны бывшего СССР",
     "{G}: переводы мигрантов выросли [v] с {S} года", "usd", ["UZ", "TJ", "KG", "AM", "GE", "AZ"]),
    ("FI.RES.TOTL.CD", "cis", "Резервы, включая золото: страны бывшего СССР",
     "{G}: резервы выросли [v] с {S} года", "usd", ["RU", "KZ", "UZ", "AZ", "BY", "GE"]),
    # 30.11: в Instagram лайки и комментарии собирают ролики со странами бывшего СССР, расширяем запас тем
    ("NE.EXP.GNFS.CD", "cis", "Экспорт товаров и услуг: страны бывшего СССР",
     "{G}: экспорт вырос [v] с {S} года", "usd", ["RU", "KZ", "AZ", "UZ", "BY", "GE"]),
    ("NY.GDP.PCAP.PP.CD", "cis", "ВВП на человека по паритету покупательной способности: страны бывшего СССР",
     "{G}: ВВП на человека по паритету вырос [v] с {S} года", "usd_pc", ["RU", "KZ", "BY", "GE", "AM", "AZ"]),
    ("NY.GDP.MKTP.CD", "cis", "Размер экономики: Центральная Азия",
     "{G}: экономика выросла [v] с {S} года", "usd", ["KZ", "UZ", "TM", "KG", "TJ"]),
    ("NY.GDP.MKTP.CD", "cis", "Размер экономики: Кавказ",
     "{G}: экономика выросла [v] с {S} года", "usd", ["AZ", "GE", "AM"]),
]
# 14.11: дуэли стран на линиях (просьба Александра: «одна страна против другой, как растёт ВВП»)
# код, блок, заголовок (что сравниваем), единица, страны (2-4, первая обычно лидер)
DUELS = [
    ("NY.GDP.MKTP.CD", "economy", "ВВП", "usd", ["US", "CN"]),
    ("NY.GDP.MKTP.CD", "economy", "ВВП", "usd", ["JP", "CN"]),
    ("NY.GDP.MKTP.CD", "economy", "ВВП", "usd", ["GB", "IN"]),
    ("NY.GDP.MKTP.CD", "economy", "ВВП", "usd", ["JP", "DE"]),
    ("NY.GDP.MKTP.CD", "economy", "ВВП", "usd", ["RU", "BR", "CA"]),
    ("NY.GDP.MKTP.CD", "economy", "ВВП", "usd", ["SA", "AE", "QA"]),
    ("NY.GDP.MKTP.CD", "economy", "ВВП", "usd", ["TR", "RU"]),
    ("NY.GDP.MKTP.CD", "cis", "ВВП", "usd", ["KZ", "UZ"]),
    ("NY.GDP.PCAP.CD", "economy", "ВВП на человека", "usd_pc", ["RU", "CN"]),
    ("NY.GDP.PCAP.CD", "economy", "ВВП на человека", "usd_pc", ["PL", "RU"]),
    ("NY.GDP.PCAP.CD", "economy", "ВВП на человека", "usd_pc", ["JP", "KR"]),
    ("NY.GDP.PCAP.CD", "economy", "ВВП на человека", "usd_pc", ["AE", "SA"]),
    ("NY.GDP.PCAP.CD", "cis", "ВВП на человека", "usd_pc", ["RU", "KZ", "BY"]),
    ("NY.GDP.PCAP.CD", "cis", "ВВП на человека", "usd_pc", ["GE", "AM", "AZ"]),
    ("NY.GDP.PCAP.CD", "cis", "ВВП на человека", "usd_pc", ["UZ", "KG", "TJ"]),
    ("NE.EXP.GNFS.CD", "economy", "экспорт", "usd", ["US", "CN"]),
    ("NE.EXP.GNFS.CD", "economy", "экспорт", "usd", ["MX", "CA"]),
    ("NE.EXP.GNFS.CD", "economy", "экспорт", "usd", ["VN", "TH"]),
    ("FI.RES.TOTL.CD", "money", "резервы", "usd", ["CN", "JP"]),
    ("FI.RES.TOTL.CD", "money", "резервы", "usd", ["CH", "RU", "IN"]),
    ("SP.POP.TOTL", "economy", "население", "num", ["CN", "IN"]),
    ("SP.POP.TOTL", "economy", "население", "num", ["US", "ID"]),
    ("BX.TRF.PWKR.CD.DT", "cis", "переводы мигрантов", "usd", ["UZ", "TJ", "KG"]),
    # 30.11: новые дуэли стран бывшего СССР
    ("NY.GDP.MKTP.CD", "cis", "ВВП", "usd", ["BY", "UZ"]),
    ("NY.GDP.MKTP.CD", "cis", "ВВП", "usd", ["AZ", "GE", "AM"]),
    ("NY.GDP.PCAP.CD", "cis", "ВВП на человека", "usd_pc", ["TR", "RU", "KZ"]),
    ("NY.GDP.PCAP.CD", "cis", "ВВП на человека", "usd_pc", ["CN", "KZ"]),
    ("NY.GDP.PCAP.CD", "cis", "ВВП на человека", "usd_pc", ["GE", "UZ"]),
    ("NE.EXP.GNFS.CD", "cis", "экспорт", "usd", ["KZ", "UZ", "AZ"]),
    ("FI.RES.TOTL.CD", "cis", "резервы", "usd", ["KZ", "UZ", "AZ"]),
    ("SP.POP.TOTL", "cis", "население", "num", ["UZ", "KZ", "AZ"]),
    ("NY.GDP.PCAP.PP.CD", "cis", "ВВП на человека по паритету", "usd_pc", ["RU", "TR", "PL"]),
    ("CM.MKT.LCAP.CD", "money", "капитализация фондового рынка", "usd", ["US", "CN", "JP"]),
    # 01.12: мировая экономика через сравнение с Россией (просьба Александра: не только СНГ)
    ("NY.GDP.MKTP.PP.CD", "economy", "ВВП по паритету", "usd", ["RU", "DE", "JP"]),
    ("NY.GDP.MKTP.PP.CD", "economy", "ВВП по паритету", "usd", ["US", "CN", "IN"]),
    ("NY.GDP.MKTP.PP.CD", "economy", "ВВП по паритету", "usd", ["RU", "FR", "GB"]),
    ("NY.GDP.PCAP.PP.CD", "economy", "ВВП на человека по паритету", "usd_pc", ["RU", "US"]),
    ("NY.GDP.PCAP.PP.CD", "economy", "ВВП на человека по паритету", "usd_pc", ["RU", "DE", "FR"]),
    ("NY.GDP.PCAP.PP.CD", "economy", "ВВП на человека по паритету", "usd_pc", ["RU", "CN", "BR"]),
    ("NY.GDP.PCAP.CD", "economy", "ВВП на человека", "usd_pc", ["RU", "US"]),
    ("NY.GDP.MKTP.CD", "economy", "ВВП", "usd", ["RU", "DE", "FR"]),
    ("NY.GDP.MKTP.CD", "economy", "ВВП", "usd", ["RU", "IT", "ES"]),
    ("NY.GDP.MKTP.CD", "economy", "ВВП", "usd", ["RU", "IN", "KR"]),
    ("NE.EXP.GNFS.CD", "economy", "экспорт", "usd", ["RU", "US"]),
    ("NE.EXP.GNFS.CD", "economy", "экспорт", "usd", ["RU", "DE"]),
    ("NE.EXP.GNFS.CD", "economy", "экспорт", "usd", ["RU", "SA", "AE"]),
    ("FI.RES.TOTL.CD", "money", "резервы", "usd", ["RU", "US"]),
    ("FI.RES.TOTL.CD", "money", "резервы", "usd", ["RU", "SA", "KR"]),
    ("SP.POP.TOTL", "economy", "население", "num", ["RU", "US"]),
    ("SP.POP.TOTL", "economy", "население", "num", ["RU", "JP", "DE"]),
    ("CM.MKT.LCAP.CD", "money", "капитализация фондового рынка", "usd", ["US", "DE", "IN"]),
]
FAO_TRENDS = {
    15: "пшеницы", 56: "кукурузы", 27: "риса", 236: "соевых бобов", 656: "кофе",
    661: "какао-бобов", 257: "пальмового масла", 267: "подсолнечника", 1058: "курятины",
    572: "авокадо",
}
# 20.12: гонки экспортёров и импортёров по годам (стоимость, доллары)
FAO_TRADE_TRENDS = {
    15: "пшеницы", 56: "кукурузы", 31: "риса", 236: "соевых бобов", 656: "кофе", 661: "какао-бобов",
    667: "чая", 162: "сахара-сырца", 268: "подсолнечного масла", 257: "пальмового масла", 564: "вина",
    486: "бананов", 767: "хлопка", 44: "ячменя",
}
# товар: (родительный падеж, три страны-лидера); остальные места займут другие страны бывшего СССР
FAO_CIS_PROD = {
    116: ("картофеля", ["RU", "KZ", "BY"]), 882: ("коровьего молока", ["RU", "BY", "KZ"]),
    767: ("хлопка", ["UZ", "TM", "TJ"]), 515: ("яблок", ["RU", "UZ", "MD"]),
    560: ("винограда", ["UZ", "MD", "GE"]), 1062: ("куриных яиц", ["RU", "KZ", "BY"]),
    867: ("говядины", ["RU", "UZ", "KZ"]), 388: ("томатов", ["RU", "UZ", "AZ"]),
}
FAO_CIS_EXP = {
    15: ("пшеницы", ["RU", "KZ", "LT"]), 268: ("подсолнечного масла", ["RU", "KZ", "MD"]), 44: ("ячменя", ["RU", "KZ", "LT"]),
}
FAO_SHARES = {
    15: "пшеницы", 56: "кукурузы", 31: "риса", 236: "соевых бобов", 656: "кофе",
    661: "какао-бобов", 162: "сахара-сырца", 268: "подсолнечного масла",
    257: "пальмового масла", 564: "вина", 486: "бананов", 572: "авокадо", 767: "хлопка",
}


def make_duel(code, block, what, unit, isos, by_year, start=2000):
    """Линии 2-4 стран за период. Крючок: год, когда одна страна обогнала другую, иначе кто вырос сильнее."""
    years = [y for y in sorted(by_year) if y >= start and all(k in by_year[y] for k in isos)]
    if len(years) < 10 or years[-1] < MIN_YEAR:
        return None
    s0, y_end = years[0], years[-1]
    series = []
    for k in isos:
        pts = [[y, by_year[y][k]] for y in range(s0, y_end + 1) if k in by_year.get(y, {})]
        if pts[0][1] <= 0:
            return None
        ratio = pts[-1][1] / pts[0][1]
        series.append({"iso2": k, "name": ru_name(k), "flag": flag(k), "points": pts, "ratio": ratio,
                       "start": pts[0][0], "value": pts[-1][1], "text": fmt_value(pts[-1][1], unit),
                       "growth": growth_text(ratio) if ratio > 1 else ""})
    names = " и ".join(x["name"] for x in series) if len(series) == 2 else ", ".join(x["name"] for x in series)
    title = f"{what[:1].upper() + what[1:]}: {names}"  # capitalize() превращал «ВВП» в «Ввп»
    # обгон: пара (a, b), где b был ниже a в начале и выше в конце
    hook, hl = None, None
    for a in series:
        for b in series:
            if a is b:
                continue
            va = dict((y, v) for y, v in a["points"]); vb = dict((y, v) for y, v in b["points"])
            if vb.get(s0, 0) < va.get(s0, 0) and vb.get(y_end, 0) > va.get(y_end, 0):
                cross = next((y for y in years if vb.get(y, 0) > va.get(y, 0)), None)
                if cross and cross >= s0 + 3 and (hook is None or cross < hook[2]):  # обгон в первые годы не интересен
                    hook, hl = (b, a, cross), b
    if hook:
        b, a, cross = hook
        hook_parts = [[f"{b['name']} обогнал{'и' if b['name'] in PLURAL else 'а' if b['name'][-1] in 'аяь' else ''} {gen(a['name'])}:", False], [f"{cross} год", True]]
        hook_text = f"{b['name']} обогнал{'и' if b['name'] in PLURAL else 'а' if b['name'][-1] in 'аяь' else ''} {gen(a['name'])} в {cross} году"
    else:
        hl = max(series, key=lambda x: x["ratio"])
        if hl["ratio"] <= 1:
            return None
        verb = {"население": "выросло", "резервы": "выросли", "переводы мигрантов": "выросли"}.get(what, "вырос")
        hook_parts = [[f"{hl['name']}: {what} {verb}", False], [hl["growth"], True], [f"с {s0} года", False]]
        hook_text = " ".join(x[0] for x in hook_parts)
    hl["hl"] = True
    series.sort(key=lambda x: x["value"], reverse=True)
    for i, r in enumerate(series, 1):
        r["rank"] = i
    top = [dict(x, text=f"{x['text']}" + (f", рост {x['growth']}" if x["growth"] else "")) for x in series]
    rid = ("duel_" + code.replace(".", "_") + "_" + "_".join(isos)).lower()
    return {"id": rid, "block": block, "type": "line", "title": title, "unit": unit, "year": int(y_end),
            "start": int(s0), "source": "World Bank", "source_full": "World Bank, World Development Indicators",
            "note": "", "countries": len(series), "series": series, "series_all": series, "top": top, "cis": [],
            "hook": hook_parts, "hook_text": hook_text, "duel": True}


GEN = {"США": "США", "Китай": "Китай", "Япония": "Японию", "Великобритания": "Великобританию", "Германия": "Германию",
       "Россия": "Россию", "Бразилия": "Бразилию", "Канада": "Канаду", "Саудовская Аравия": "Саудовскую Аравию",
       "Турция": "Турцию", "Казахстан": "Казахстан", "Узбекистан": "Узбекистан", "Польша": "Польшу",
       "Южная Корея": "Южную Корею", "Беларусь": "Беларусь", "Грузия": "Грузию", "Армения": "Армению",
       "Азербайджан": "Азербайджан", "Киргизия": "Киргизию", "Таджикистан": "Таджикистан", "Мексика": "Мексику",
       "Вьетнам": "Вьетнам", "Таиланд": "Таиланд", "Швейцария": "Швейцарию", "Индия": "Индию",
       "Индонезия": "Индонезию", "ОАЭ": "ОАЭ", "Катар": "Катар", "Туркменистан": "Туркменистан",
       "Франция": "Францию", "Испания": "Испанию", "Италия": "Италию", "Украина": "Украину", "Литва": "Литву",
       "Латвия": "Латвию", "Эстония": "Эстонию", "Молдова": "Молдову"}
PLURAL = {"США", "ОАЭ"}  # «ОАЭ обогнали», а не «ОАЭ обогнал»


def gen(name):
    return GEN.get(name, name)


def build_duels(cache, real=None):
    out = []
    for code, block, what, unit, isos in DUELS:
        if code not in cache:
            cache[code] = wdi_series(code, real or wdi_countries())
        d = make_duel(code, block, what, unit, isos, cache[code])
        if d:
            out.append(d)
            log(f"  {d['id']}: {d['start']}-{d['year']}, {d['hook_text']}")
        else:
            log(f"  дуэль {code} {isos}: мало данных")
    return out


# 20.12: сравнения групп стран (просьба Александра: национальные сравнения, крупнейшие экономики, регионы).
# ключ, блок, название группы, страны. В ролике только названные страны (pad=False).
WDI_GROUPS = [
    ("top10", "economy", "десять крупнейших экономик мира", ["US", "CN", "DE", "JP", "IN", "GB", "FR", "IT", "BR", "RU"]),
    ("g7", "economy", "страны Большой семёрки", ["US", "JP", "DE", "GB", "FR", "IT", "CA"]),
    ("brics", "economy", "страны БРИКС", ["CN", "IN", "RU", "BR", "ZA", "EG", "ET", "IR", "AE", "ID"]),
    ("europe", "economy", "крупнейшие экономики Европы", ["DE", "GB", "FR", "IT", "ES", "NL", "CH", "PL", "SE", "BE"]),
    ("gulf", "economy", "страны Персидского залива", ["SA", "AE", "QA", "KW", "OM", "BH"]),
    ("asia", "economy", "Юго-Восточная Азия", ["ID", "TH", "SG", "VN", "MY", "PH"]),
    ("turkic", "cis", "тюркские страны", ["TR", "KZ", "UZ", "AZ", "TM", "KG"]),
    ("east", "cis", "Восточная Европа и Россия", ["RU", "PL", "RO", "CZ", "HU", "BG", "RS", "BY"]),
]
WDI_GROUP_METRICS = [
    ("NY.GDP.MKTP.CD", "Размер экономики", "{G}: экономика выросла [v] с {S} года", "usd"),
    ("NY.GDP.PCAP.CD", "ВВП на человека", "{G}: ВВП на человека вырос [v] с {S} года", "usd_pc"),
    ("NE.EXP.GNFS.CD", "Экспорт товаров и услуг", "{G}: экспорт вырос [v] с {S} года", "usd"),
]


def build_groups_wdi(cache):
    out = []
    for key, block, name, isos in WDI_GROUPS:
        for code, what, hook, unit in WDI_GROUP_METRICS:
            if code not in cache:
                try:
                    cache[code] = wdi_series(code, wdi_countries())
                except Exception as e:  # noqa: BLE001
                    log(f"  {code}: не загрузился ({e})")
            by_year = cache.get(code)
            if not by_year:
                continue
            rid = f"line_{block}_{code}_{key}".replace(".", "_").lower()
            t = make_trend(rid, block, f"{what}: {name}", hook, unit, by_year, "World Bank",
                           "World Bank, World Development Indicators", 2000, isos=isos, pad=False)
            if t:
                out.append(t)
                log(f"  {rid}: {t['start']}-{t['year']}, стран {len(t['series_all'])}, {t['hook_text']}")
            else:
                log(f"  {rid}: мало данных")
    return out


def build_trends_wdi(cache):
    out = []
    seen = {}
    for code, block, title, hook, unit, isos in WDI_TRENDS:
        if code not in cache:
            try:
                cache[code] = wdi_series(code, wdi_countries())
            except Exception as e:
                log(f"  {code}: не загрузился ({e})")
        by_year = cache.get(code)
        if not by_year:
            continue
        rid = f"line_{block}_{code}".replace(".", "_").lower()
        # 20.12: три записи блока cis с ВВП (без России, Центральная Азия, Кавказ) получали один id, две последние
        # не могли выйти роликом. Первая сохраняет id, следующие получают номер.
        seen[rid] = seen.get(rid, 0) + 1
        if seen[rid] > 1:
            rid = f"{rid}_{seen[rid]}"
        t = make_trend(rid, block, title, hook, unit, by_year, "World Bank",
                       "World Bank, World Development Indicators", 2005, isos=isos)
        if t:
            out.append(t)
            log(f"  {rid}: {t['start']}-{t['year']}, линий {len(t['series'])}")
        else:
            log(f"  {rid}: мало данных")
    return out


# ---------------------------------------------------------------- крючки
# {L} страна №1, [v] выделенная цифра
HOOKS = {
    "wdi_ny_gdp_mktp_cd_desc": "{L}: ВВП [v], первое место в мире",
    "wdi_ny_gdp_mktp_pp_cd_desc": "{L}: ВВП по паритету покупательной способности [v], №1 в мире",
    "wdi_ny_gdp_pcap_cd_desc": "{L}: [v] ВВП на человека, больше всех в мире",
    "wdi_ny_gdp_mktp_kd_zg_desc": "{L}: экономика выросла на [v] за год, быстрее всех",
    "wdi_sl_uem_totl_zs_desc": "{L}: безработица [v], самая высокая в мире",
    "wdi_sl_uem_totl_zs_asc": "{L}: безработица всего [v], самая низкая в мире",
    "wdi_ny_gns_ictr_zs_desc": "{L} сберегает [v] ВВП, больше всех в мире",
    "wdi_gc_tax_totl_gd_zs_desc": "{L}: налоги забирают [v] ВВП, больше всех в мире",
    "wdi_fi_res_totl_cd_desc": "{L}: резервы [v], больше всех в мире",
    "wdi_cm_mkt_lcap_cd_desc": "{L}: компании на бирже стоят [v], №1 в мире",
    "wdi_bx_klt_dinv_cd_wd_desc": "{L}: [v] прямых иностранных инвестиций за год, №1 в мире",
    "wdi_bx_trf_pwkr_cd_dt_desc": "{L}: мигранты прислали домой [v] за год, больше всех в мире",
    "wdi_bm_trf_pwkr_cd_dt_desc": "{L}: мигранты отправили отсюда [v] за год, №1 в мире",
    "wdi_bx_trf_pwkr_dt_gd_zs_desc": "{L}: переводы мигрантов равны [v] ВВП, больше всех в мире",
    "wdi_ne_exp_gnfs_cd_desc": "{L}: экспорт [v] за год, №1 в мире",
    "wdi_tx_val_tech_cd_desc": "{L}: экспорт высоких технологий [v], №1 в мире",
    "wdi_bn_cab_xoka_gd_zs_desc": "{L}: профицит [v] ВВП, №1 в мире",
    "cis_ny_gdp_pcap_cd": "{L}: [v] ВВП на человека, №1",
    "cis_ny_gdp_mktp_cd": "{L}: ВВП [v], №1",
    "cis_fp_cpi_totl_zg": "{L}: инфляция [v], самая высокая",
    "cis_ny_gdp_mktp_kd_zg": "{L}: рост экономики [v], быстрее всех",
    "cis_bx_trf_pwkr_dt_gd_zs": "{L}: переводы мигрантов равны [v] ВВП, больше всех",
    "cis_bx_klt_dinv_cd_wd": "{L}: [v] прямых иностранных инвестиций, №1",
    "cis_fi_res_totl_cd": "{L}: резервы [v], №1",
    "cis_sl_uem_totl_zs": "{L}: безработица [v], самая высокая",
}


def make_hook(r):
    if r.get("hook"):
        return
    tpl = r.pop("hook_tpl", None) or HOOKS.get(r["id"]) or (r["title"] + ": №1 {L}, [v]")
    lead = r["top"][0]
    before, after = tpl.split("[v]")
    before = before.replace("{L}", lead["name"])
    after = after.replace("{L}", lead["name"])
    r["hook"] = [[before.strip(), False], [lead["text"], True], [after.strip(), False]]
    r["hook"] = [x for x in r["hook"] if x[0]]
    r["hook_text"] = (before + lead["text"] + after).strip()


# ---------------------------------------------------------------- тексты
QUESTIONS = [
    "Кто удивил в этом списке?",
    "Кого не хватает в топе, по-вашему?",
    "Кто поднимется выше через 5 лет?",
]


def cis_line(items):
    parts = [f"{c['name']} на {c['rank']}-м" for c in items]
    return parts[0] + " месте" + "".join(", " + p for p in parts[1:]) + "."


def threads_text(r, i):
    period = f"{r['start']}-{r['year']}" if r.get("type") == "line" else str(r["year"])
    lines = [r["hook_text"] + ".", "", f"{r['title']} · {period}"]
    for row in r["top"][:5]:
        lines.append(f"{row['rank']}. {flag(row['iso2'])} {row['name']} · {row['text']}")
    lines.append("")
    hook = [c for c in r["cis"] if c["rank"] > 5]
    if hook:
        lines.append(cis_line(hook))
    lines.append(QUESTIONS[i % len(QUESTIONS)])
    lines.append("")
    lines.append("Рынки и данные 24/7 в Telegram @osnovafin, ссылка в профиле.")
    lines.append(f"{r['source']} · #данные")
    text = "\n".join(lines)
    if len(text) > 500:
        text = text.replace("\n" + QUESTIONS[i % len(QUESTIONS)], "")
    return text


# ---------------------------------------------------------------- main
def main():
    rankings = []
    rankings += build_wdi()
    rankings += build_fao()
    rankings += build_trends_wdi(WDI_CACHE)
    rankings += build_groups_wdi(WDI_CACHE)
    rankings += build_duels(WDI_CACHE)
    log(f"Итого рейтингов: {len(rankings)}")
    for i, r in enumerate(rankings):
        make_hook(r)
        r["threads"] = threads_text(r, i)
        r["threads_len"] = len(r["threads"])
        r["card"] = f"cards/{r['id']}.png"
        try:
            render_card(r, os.path.join(OUT, r["card"]), theme=i % 3)
        except Exception as e:  # noqa: BLE001
            log(f"  карточка {r['id']}: {e}")
    key = os.environ.get("PIXABAY_KEY", "")
    if key:
        pdir = os.path.join(CACHE, "photos")
        os.makedirs(pdir, exist_ok=True)
        os.makedirs(os.path.join(OUT, "covers"), exist_ok=True)
        used, ok = set(), 0
        for r in rankings:
            try:
                p = photos.fetch_photo(key, r, pdir, used, log)
                if p:
                    r["cover"] = f"covers/{r['id']}.jpg"
                    render_cover(r, p, os.path.join(OUT, r["cover"]))
                    ok += 1
            except Exception as e:  # noqa: BLE001
                log(f"  обложка {r['id']}: {e}")
        log(f"Обложки: {ok} из {len(rankings)}")
    else:
        log("Обложки: PIXABAY_KEY не задан, пропускаю")
    with open(os.path.join(OUT, "rankings.json"), "w", encoding="utf-8") as f:
        json.dump(rankings, f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "threads.md"), "w", encoding="utf-8") as f:
        for r in rankings:
            f.write(f"## {r['id']} ({r['threads_len']} симв.)\n\n{r['threads']}\n\n")
    blocks = defaultdict(int)
    for r in rankings:
        blocks[r["block"]] += 1
    log("По блокам: " + ", ".join(f"{k} {v}" for k, v in sorted(blocks.items())))


if __name__ == "__main__":
    main()

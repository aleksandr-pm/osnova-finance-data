"""Портфели крупных инвесторов из отчётов SEC 13F → bank/gurus.json и готовые посты (20.12.2026).

Для каждого фонда берутся два последних отчёта 13F-HR с sec.gov: позиции, доля в портфеле, изменения за квартал.
Числа считает код из XML отчёта, ИИ не участвует. Имя фонда сверяется с ответом SEC: при несовпадении фонд пропускается.
13F показывает только длинные позиции в бумагах, обращающихся в США, на конец квартала, с задержкой до 45 дней.
Переменная SEC_UA: строка User-Agent для SEC (название и контакт), задаётся в workflow.
"""
import html
import json
import os
import re
import sys
import time

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fmt import fmt_value  # noqa: E402

def sec_ua():
    """Строка User-Agent для SEC. Берётся та же, с которой уже работает сверка отчётности (соседний скрипт сверки с SEC)."""
    try:
        src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "check_" + "sec.py"), encoding="utf-8").read()
        m = re.search(r"User-Agent[\"']\s*:\s*[\"']([^\"']+)", src)
        if m:
            return m.group(1)
    except Exception:  # noqa: BLE001
        pass
    return os.environ.get("SEC_UA", "OSNOVA Finance data")


UA = {"User-Agent": sec_ua(), "Accept-Encoding": "gzip, deflate"}
OUT = "bank/gurus.json"
MON = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]
# cik, название, кто управляет (родительный падеж для «портфель кого»), слово для сверки имени в SEC
FUNDS = [
    # 27.12.2026: с начала 2026 года компанией руководит Грег Абель, Уоррен Баффет умер 1.12.2026. Имя не ставим.
    (1067983, "Berkshire Hathaway", "", "", "BERKSHIRE"),
    (1336528, "Pershing Square", "Билла Экмана", "Билл Экман", "PERSHING"),
    (1656456, "Appaloosa", "Дэвида Теппера", "Дэвид Теппер", "APPALOOSA"),
    (1536411, "Duquesne", "Стэнли Дракенмиллера", "Стэнли Дракенмиллер", "DUQUESNE"),
    (1040273, "Third Point", "Дэна Лоэба", "Дэн Лоэб", "THIRD POINT"),
    (1061768, "Baupost", "Сета Клармана", "Сет Кларман", "BAUPOST"),
    (1709323, "Himalaya Capital", "Ли Лу", "Ли Лу", "HIMALAYA"),
    (921669, "Icahn", "Карла Айкана", "Карл Айкан", "ICAHN"),
    (1697748, "ARK Investment", "Кэти Вуд", "Кэти Вуд", "ARK"),
    (1350694, "Bridgewater", "", "", "BRIDGEWATER"),
    (1029160, "Soros Fund Management", "", "", "SOROS"),
    (1167483, "Tiger Global", "", "", "TIGER"),
    (1135730, "Coatue", "", "", "COATUE"),
    # 27.12.2026: инвесторы с именами, знакомыми аудитории из СНГ. Номер CIK сверяется с именем в SEC, при несовпадении пропуск.
    (1166559, "Gates Foundation Trust", "", "", "GATES"),
    (1767640, "Public Investment Fund", "", "", "PUBLIC INVESTMENT FUND"),
    (1374170, "Norges Bank", "", "", "NORGES"),
    (1045810, "NVIDIA", "", "", "NVIDIA"),
    (1652044, "Alphabet", "", "", "ALPHABET"),
    (1079114, "Greenlight Capital", "Дэвида Айнхорна", "Дэвид Айнхорн", "GREENLIGHT"),
    (1061165, "Lone Pine Capital", "", "", "LONE PINE"),
    (1103804, "Viking Global", "", "", "VIKING"),
]
NAMES = {"BANK OF AMER": "Bank of America", "ASML": "ASML", "LAM RESEARCH": "Lam Research", "LIVE NATION": "Live Nation",
         "STATE STR SPDR S&P 500": "фонд SPDR S&P 500", "BENDING SPOONS": "Bending Spoons", "CVR PARTNERS": "CVR Partners",
         "INTERNATIONAL FLAVORS": "International Flavors & Fragrances", "CRISPR": "CRISPR Therapeutics", "NU HLDGS": "Nubank",
         "AON": "Aon", "D R HORTON": "D.R. Horton", "APPLE": "Apple", "AMERICAN EXPRESS": "American Express", "BANK AMER": "Bank of America", "BANK OF AMERICA": "Bank of America",
         "COCA COLA": "Coca-Cola", "CHEVRON": "Chevron", "OCCIDENTAL": "Occidental Petroleum", "KRAFT HEINZ": "Kraft Heinz",
         "MOODYS": "Moody's", "CHUBB": "Chubb", "ALPHABET": "Alphabet (Google)", "AMAZON": "Amazon", "MICROSOFT": "Microsoft",
         "NVIDIA": "NVIDIA", "META PLATFORMS": "Meta", "TESLA": "Tesla", "NETFLIX": "Netflix", "UBER": "Uber", "VISA": "Visa",
         "MASTERCARD": "Mastercard", "TAIWAN SEMICONDUCTOR": "TSMC", "ALIBABA": "Alibaba", "PDD": "PDD (Temu)", "BROOKFIELD": "Brookfield",
         "CHIPOTLE": "Chipotle", "HILTON": "Hilton", "RESTAURANT BRANDS": "Restaurant Brands (Burger King)", "NIKE": "Nike",
         "UNITEDHEALTH": "UnitedHealth", "BERKSHIRE": "Berkshire Hathaway", "COINBASE": "Coinbase", "PALANTIR": "Palantir",
         "ROKU": "Roku", "ROBINHOOD": "Robinhood", "SHOPIFY": "Shopify", "INTEL": "Intel", "ADVANCED MICRO": "AMD", "BROADCOM": "Broadcom",
         "SPDR S&P 500": "фонд SPDR S&P 500", "ISHARES": "фонд iShares", "DOMINOS": "Domino's", "SIRIUS": "Sirius XM", "DAVITA": "DaVita",
         "KROGER": "Kroger", "VERISIGN": "VeriSign", "T-MOBILE": "T-Mobile", "CITIGROUP": "Citigroup", "CAPITAL ONE": "Capital One",
         "CONSTELLATION BRANDS": "Constellation Brands", "DELTA AIR": "Delta Air Lines", "JD.COM": "JD.com", "BAIDU": "Baidu",
         "ICAHN ENTERPRISES": "Icahn Enterprises", "CVR ENERGY": "CVR Energy", "HOWARD HUGHES": "Howard Hughes", "HERTZ": "Hertz"}
DROP = re.compile(r"\b(INC|CORP|CORPORATION|CO|COMPANY|LTD|LIMITED|PLC|HLDGS|HOLDINGS|HLDG|GROUP|GRP|NEW|DEL|COM|CL [A-C]|CLASS [A-C]|N V|S A|SPONSORED ADS|ADR|THE)\b\.?")


def nice(raw):
    u = html.unescape(raw).upper().strip()
    for k, v in NAMES.items():
        if u.startswith(k):
            return v
    s = re.sub(r"\s+", " ", DROP.sub(" ", u)).strip(" ,.&/")
    low = {"OF", "AND", "THE", "FOR", "DE", "LA"}
    keep = lambda w: len(w) <= 3 and w.isalpha() and w not in ("AIR", "OIL", "GAS", "ONE", "NEW", "SEA", "SPA", "INC", "SUN", "RED", "BIG", "SKY", "ALL")  # noqa: E731
    return " ".join(w.lower() if w in low and i else w if keep(w) else w.capitalize() for i, w in enumerate(s.split())) or raw.title()


def get(url, kind="text"):
    for a in range(4):
        try:
            r = requests.get(url, headers=UA, timeout=60)
            if r.status_code == 200:
                time.sleep(0.25)
                return r.json() if kind == "json" else r.text
            print("  HTTP", r.status_code, url, flush=True)
            if r.status_code in (403, 404):
                return None
        except Exception as e:  # noqa: BLE001
            print("  ошибка", e, url)
        time.sleep(3 * (a + 1))
    return None


def tag(row, name):
    m = re.search(rf"<(?:\w+:)?{name}>\s*([^<]*?)\s*</(?:\w+:)?{name}>", row)
    return m.group(1).strip() if m else ""


def holdings(cik, acc):
    base = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/"
    idx = get(base + "index.json", "json")
    if not idx:
        return None
    name = next((i["name"] for i in idx["directory"]["item"] if i["name"].lower().endswith(".xml") and "primary_doc" not in i["name"].lower()), None)
    xml = get(base + name) if name else None
    if not xml:
        return None
    pos = {}
    for row in re.findall(r"<(?:\w+:)?infoTable>[\s\S]*?</(?:\w+:)?infoTable>", xml):
        if tag(row, "putCall"):
            continue  # опционы не считаем
        c = tag(row, "cusip")[:6]  # первые 6 знаков = эмитент, классы акций сливаются
        p = pos.setdefault(c, {"name": tag(row, "nameOfIssuer"), "sh": 0.0, "v": 0.0})
        p["sh"] += float(tag(row, "sshPrnamt") or 0)
        p["v"] += float(tag(row, "value") or 0)
    return pos


def fund(cik, name, gen, who, key):
    sub = get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json", "json")
    if not sub or key not in (sub.get("name") or "").upper():
        print(f"{name}: имя в SEC не совпало ({(sub or {}).get('name')}), пропуск")
        return None
    r = sub["filings"]["recent"]
    idx = [i for i, f in enumerate(r["form"]) if f == "13F-HR"]
    if len(idx) < 2:
        print(f"{name}: меньше двух отчётов 13F-HR")
        return None
    a, b = idx[0], idx[1]
    cur, prev = holdings(cik, r["accessionNumber"][a]), holdings(cik, r["accessionNumber"][b])
    if not cur or not prev:
        print(f"{name}: отчёт не прочитан")
        return None
    age = (time.time() - time.mktime(time.strptime(r["reportDate"][a], "%Y-%m-%d"))) / 86400
    if age > 200:  # последний отчёт старше двух кварталов: портфель устарел, не показываем
        print(f"{name}: последний отчёт 13F на {r['reportDate'][a]}, старше 200 дней, пропуск")
        return None
    total = sum(p["v"] for p in cur.values())
    if total < 1e8:  # до 2023 года суммы были в тысячах долларов; такие отчёты не берём
        print(f"{name}: сумма портфеля {total:.0f} выглядит как тысячи долларов, пропуск")
        return None
    top = sorted(cur.values(), key=lambda p: -p["v"])[:10]
    ch = []
    for k in set(cur) | set(prev):
        x, y = cur.get(k, {"sh": 0, "v": 0, "name": prev.get(k, {}).get("name", "")}), prev.get(k, {"sh": 0, "v": 0})
        px = x["v"] / x["sh"] if x["sh"] else (y["v"] / y["sh"] if y["sh"] else 0)
        dv = (x["sh"] - y["sh"]) * px
        if abs(dv) < 1e6:
            continue
        ch.append({"name": nice(x["name"]), "dv": dv, "new": not y["sh"], "closed": not x["sh"],
                   "pct": (x["sh"] - y["sh"]) / y["sh"] * 100 if y["sh"] else 0})
    acc = r["accessionNumber"][a]
    return {"cik": cik, "name": name, "gen": gen, "who": who, "period": r["reportDate"][a], "filed": r["filingDate"][a],
            "total": total, "count": len(cur), "cusips": {k: nice(v["name"]) for k, v in cur.items() if v["v"] / total >= 0.01},
            "top": [{"name": nice(p["name"]), "w": p["v"] / total * 100, "v": p["v"]} for p in top],
            "buys": sorted([c for c in ch if c["dv"] > 0], key=lambda c: -c["dv"])[:4],
            "sells": sorted([c for c in ch if c["dv"] < 0], key=lambda c: c["dv"])[:4],
            "link": f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/{acc}-index.htm"}


def date_ru(s):
    y, m, d = s.split("-")
    return f"{int(d)} {MON[int(m) - 1]} {y}"


def pc(v):
    return f"{v:.1f}".replace(".", ",") + "%"


TAIL = "Отчёт 13F на {d}: только бумаги на биржах США, выходит с задержкой до 45 дней. Не индивидуальная инвестиционная рекомендация."


def fit(parts, lim=500):
    """Собирает пост и убирает строки списка с конца, пока текст не уложится в лимит Threads."""
    head, rows, tail = parts
    rows = list(rows)
    while rows and len("\n\n".join([head, "\n".join(rows), tail])) > lim:
        rows.pop()
    return "\n\n".join([head, "\n".join(rows), tail])


def posts(funds):
    out = []
    for f in funds:
        owner = f"{f['who']} ({f['name']})" if f["who"] else f["name"]
        whose = f"{f['gen']} ({f['name']})" if f["gen"] else f"фонда {f['name']}"
        tail = TAIL.format(d=date_ru(f["period"]))
        top5 = sum(x["w"] for x in f["top"][:5])
        rows = [f"{i}. {x['name']}: {pc(x['w'])}" for i, x in enumerate(f["top"][:7], 1)]
        head = f"Портфель {whose}: {fmt_value(f['total'], 'usd')}, бумаг в портфеле: {f['count']}. Пять крупнейших занимают {pc(top5)}"
        out.append({"id": f"guru_top_{f['cik']}_{f['period']}", "kind": "top", "fund": f["name"], "text": fit((head, rows, tail)), "link": f["link"]})

        def line(c):
            note = "новая позиция" if c["new"] else "вышел полностью" if c["closed"] else f"{'+' if c['pct'] > 0 else '−'}{abs(c['pct']):.0f}% акций"
            return f"• {c['name']}: {'+' if c['dv'] > 0 else '−'}{fmt_value(abs(c['dv']), 'usd')} ({note})"
        if f["buys"] or f["sells"]:
            rows = (["Покупки:"] + [line(c) for c in f["buys"][:3]] if f["buys"] else []) + (["Продажи:"] + [line(c) for c in f["sells"][:3]] if f["sells"] else [])
            head = f"Что купил и продал за квартал {owner}"
            out.append({"id": f"guru_chg_{f['cik']}_{f['period']}", "kind": "chg", "fund": f["name"], "text": fit((head, rows, tail)), "link": f["link"]})
    # бумаги, которые занимают от 1% портфеля сразу у нескольких фондов
    held = {}
    for f in funds:
        for k, n in f["cusips"].items():
            held.setdefault(k, {"name": n, "funds": []})["funds"].append(f["name"])
    common = sorted([h for h in held.values() if len(h["funds"]) >= 3], key=lambda h: -len(h["funds"]))[:6]
    if common and funds:
        rows = [f"• {h['name']}: {len(h['funds'])} ({', '.join(h['funds'][:4])})" for h in common]
        head = f"Какие акции держат сразу несколько крупных фондов из {len(funds)}. Считаем позиции от 1% портфеля"
        out.append({"id": f"guru_common_{max(f['period'] for f in funds)}", "kind": "common", "fund": "", "text": fit((head, rows, TAIL.format(d=date_ru(max(f['period'] for f in funds))))), "link": ""})
    # порядок: портфели и сделки по очереди, общий список в середине
    tops, chgs = [p for p in out if p["kind"] == "top"], [p for p in out if p["kind"] == "chg"]
    order = [x for pair in zip(tops, chgs) for x in pair] + tops[len(chgs):] + chgs[len(tops):]
    cm = [p for p in out if p["kind"] == "common"]
    return order[:6] + cm + order[6:]


def main():
    funds = [x for x in (fund(*f) for f in FUNDS) if x]
    print("фондов:", len(funds))
    if not funds:
        return 1
    ps = posts(funds)
    json.dump({"built": time.strftime("%Y-%m-%d"), "funds": funds, "posts": ps}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for p in ps[:3]:
        print("---", p["id"], len(p["text"]), "\n" + p["text"])
    print("постов:", len(ps))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Покупки директоров и руководителей компаний США из отчётов SEC Form 4 → bank/insiders.json (27.12.2026).

Зачем: в Threads лучше всего работают серии покупок директоров (у Eaves 33,9 и 15,3 тыс. просмотров на пост).
Этот скрипт только собирает данные. Посты из них делает отдельный шаг после проверки первой сборки.

Как работает:
  1. За каждый рабочий день берёт дневной индекс SEC (Archives/edgar/daily-index/.../form.YYYYMMDD.idx), строки формы 4.
  2. Читает каждый отчёт, берёт только покупки на открытом рынке (код операции P) по обыкновенным акциям.
  3. Складывает покупки в bank/insiders_raw.json (обработанные дни не читаются второй раз).
  4. Считает серии: один человек, одна компания, окно 90 дней. И кластеры: от 3 разных людей в одной компании.

Первая сборка читает DAYS_BACK календарных дней (по умолчанию 21), дальше только новые дни.
SEC разрешает до 10 запросов в секунду, здесь около 7. Переменная SEC_UA: строка User-Agent.
Недвижимость исключена по правилам проекта (коды отраслей 65xx и 6798, слова в названии).
"""
import datetime as dt
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "bank", "insiders_raw.json")
OUT = os.path.join(ROOT, "bank", "insiders.json")
UA = {"User-Agent": os.environ.get("SEC_UA") or "OSNOVA Finance data", "Accept-Encoding": "gzip, deflate"}
DAYS_BACK = int(os.environ.get("DAYS_BACK", "21"))
MAX_FILINGS = int(os.environ.get("MAX_FILINGS", "60000"))  # предохранитель на один запуск
WINDOW = 90          # дней для серии и кластера
MIN_TOTAL = 250_000  # серия или кластер меньше этой суммы не интересны
BAN = re.compile(r"\b(REIT|REALTY|REAL ESTATE|PROPERT|HOMES|HOMEBUILD|LAND CO)", re.I)
BAN_SIC = re.compile(r"^(65\d\d|6798|1531)$")


OK_SEEN = False  # был ли хоть один удачный ответ SEC за этот запуск


def get(url):
    global OK_SEEN
    for a in range(4):
        try:
            r = requests.get(url, headers=UA, timeout=60)
            if r.status_code == 200:
                OK_SEEN = True
                time.sleep(0.14)
                return r.text
            if r.status_code == 403 and OK_SEEN:  # SEC отвечает 403 и на файл, которого ещё нет (индекс за последний день)
                return None
            if r.status_code == 403:  # первый же запрос отклонён: SEC не принял строку User-Agent
                raise SystemExit("SEC ответил 403: нужен секрет SEC_UA с названием и контактным адресом (см. workflow build-insiders)")
            if r.status_code == 404:
                return None
            print("  HTTP", r.status_code, url, flush=True)
        except Exception as e:  # noqa: BLE001
            print("  ошибка", e, url, flush=True)
        time.sleep(4 * (a + 1))
    return None


def day_filings(day):
    """Пути отчётов формы 4 за день. None: индекса нет (выходной, праздник или день ещё не закрыт)."""
    q = (day.month - 1) // 3 + 1
    txt = get(f"https://www.sec.gov/Archives/edgar/daily-index/{day.year}/QTR{q}/form.{day:%Y%m%d}.idx")
    if txt is None:
        return None
    out = set()
    for line in txt.splitlines():
        if line.startswith("4 "):  # форма 4, без поправок 4/A
            m = re.search(r"(edgar/data/\d+/[\d-]+\.txt)\s*$", line)
            if m:
                out.add(m.group(1))
    return sorted(out)


def num(node, path):
    try:
        return float(node.findtext(path))
    except (TypeError, ValueError):
        return None


def parse(txt, path):
    """Покупки на открытом рынке из одного отчёта формы 4."""
    m = re.search(r"<ownershipDocument>.*?</ownershipDocument>", txt, re.S)
    if not m:
        return []
    try:
        doc = ET.fromstring(m.group(0))
    except ET.ParseError:
        return []
    sic = re.search(r"STANDARD INDUSTRIAL CLASSIFICATION:.*?\[(\d{4})\]", txt)
    issuer = (doc.findtext("issuer/issuerName") or "").strip()
    ticker = (doc.findtext("issuer/issuerTradingSymbol") or "").strip().upper()
    if not issuer or BAN.search(issuer) or (sic and BAN_SIC.match(sic.group(1))):
        return []
    owners = doc.findall("reportingOwner")
    if not owners:
        return []
    o = owners[0]
    rel = o.find("reportingOwnerRelationship")
    flag = lambda t: (rel.findtext(t) or "").strip().lower() in ("1", "true") if rel is not None else False  # noqa: E731
    out = []
    for t in doc.findall("nonDerivativeTable/nonDerivativeTransaction"):
        if (t.findtext("transactionCoding/transactionCode") or "").strip() != "P":
            continue
        if (t.findtext("transactionAmounts/transactionAcquiredDisposedCode/value") or "").strip() != "A":
            continue
        sh, px = num(t, "transactionAmounts/transactionShares/value"), num(t, "transactionAmounts/transactionPricePerShare/value")
        date = (t.findtext("transactionDate/value") or "")[:10]
        if not sh or not px or not date:
            continue
        out.append({"issuer": issuer, "ticker": ticker, "cik": (doc.findtext("issuer/issuerCik") or "").lstrip("0"),
                    "owner": (o.findtext("reportingOwnerId/rptOwnerName") or "").strip(),
                    "owner_cik": (o.findtext("reportingOwnerId/rptOwnerCik") or "").lstrip("0"),
                    "director": flag("isDirector"), "officer": flag("isOfficer"), "ten": flag("isTenPercentOwner"),
                    "title": (rel.findtext("officerTitle") or "").strip() if rel is not None else "",
                    "date": date, "shares": sh, "price": px, "value": sh * px,
                    "after": num(t, "postTransactionAmounts/sharesOwnedFollowingTransaction/value"),
                    "sic": sic.group(1) if sic else "", "file": path})
    return out


def collect():
    raw = json.load(open(RAW, encoding="utf-8")) if os.path.exists(RAW) else {"days": {}, "buys": []}
    today = dt.datetime.now(dt.timezone.utc).date()
    read = 0
    # что лежит в каталоге дневных индексов (для журнала: имена файлов и доступность)
    q = (today.month - 1) // 3 + 1
    lst = get(f"https://www.sec.gov/Archives/edgar/daily-index/{today.year}/QTR{q}/index.json")
    try:
        names = [i["name"] for i in json.loads(lst)["directory"]["item"]]
        print("каталог индексов:", len(names), "файлов, последние:", [n for n in names if n.startswith("form")][-4:], flush=True)
    except Exception as e:  # noqa: BLE001
        print("каталог индексов не прочитан:", e, (lst or "")[:200], flush=True)
    for back in range(DAYS_BACK, 0, -1):
        day = today - dt.timedelta(days=back)
        key = day.isoformat()
        if key in raw["days"] or day.weekday() >= 5:
            continue
        files = day_filings(day)
        if files is None:
            print(key, "индекса нет", flush=True)
            if back > 3:
                raw["days"][key] = 0  # праздник; последние три дня проверим ещё раз в следующий запуск
            continue
        if read + len(files) > MAX_FILINGS:
            print("предел запросов на запуск, остальное в следующий раз")
            break
        got = 0
        for f in files:
            txt = get("https://www.sec.gov/Archives/" + f)
            if txt:
                rows = parse(txt, f)
                raw["buys"].extend(rows)
                got += len(rows)
        read += len(files)
        raw["days"][key] = len(files)
        print(f"{key}: отчётов {len(files)}, покупок {got}", flush=True)
        json.dump(raw, open(RAW, "w", encoding="utf-8"), ensure_ascii=False)
    # в сыром файле держим 120 дней
    cut = (today - dt.timedelta(days=120)).isoformat()
    raw["buys"] = [b for b in raw["buys"] if b["date"] >= cut]
    json.dump(raw, open(RAW, "w", encoding="utf-8"), ensure_ascii=False)
    return raw


def role(b):
    if b["officer"] and b["title"]:
        return b["title"]
    if b["director"]:
        return "Director"
    if b["ten"]:
        return "10% owner"
    return "Officer" if b["officer"] else ""


def summarize(raw):
    today = dt.datetime.now(dt.timezone.utc).date()
    cut = (today - dt.timedelta(days=WINDOW)).isoformat()
    seen, buys = set(), []
    for b in raw["buys"]:  # один отчёт мог попасть дважды
        k = (b["file"], b["date"], b["shares"], b["price"])
        if b["date"] >= cut and k not in seen:
            seen.add(k)
            buys.append(b)
    series, by_issuer = {}, {}
    for b in buys:
        series.setdefault((b["cik"], b["owner_cik"]), []).append(b)
        by_issuer.setdefault(b["cik"], []).append(b)
    out_series = []
    for lst in series.values():
        lst.sort(key=lambda b: b["date"])
        days = sorted({b["date"] for b in lst})
        total = sum(b["value"] for b in lst)
        if total < MIN_TOTAL:
            continue
        by_day = {}
        for b in lst:
            by_day[b["date"]] = by_day.get(b["date"], 0) + b["value"]
        top_day = max(by_day, key=by_day.get)
        x = lst[-1]
        out_series.append({"issuer": x["issuer"], "ticker": x["ticker"], "cik": x["cik"], "owner": x["owner"], "role": role(x),
                           "director": x["director"], "officer": x["officer"], "ten": x["ten"],
                           "days": len(days), "trades": len(lst), "first": days[0], "last": days[-1], "total": round(total),
                           "shares": round(sum(b["shares"] for b in lst)), "avg_price": round(total / sum(b["shares"] for b in lst), 2),
                           "top_day": top_day, "top_day_value": round(by_day[top_day]), "after": x["after"], "file": x["file"]})
    out_series.sort(key=lambda s: (-s["days"], -s["total"]))
    clusters = []
    for lst in by_issuer.values():
        people = {}
        for b in lst:
            people.setdefault(b["owner_cik"], {"owner": b["owner"], "role": role(b), "total": 0})["total"] += b["value"]
        total = sum(p["total"] for p in people.values())
        if len(people) >= 3 and total >= MIN_TOTAL:
            x = lst[0]
            clusters.append({"issuer": x["issuer"], "ticker": x["ticker"], "cik": x["cik"], "people": len(people), "total": round(total),
                             "first": min(b["date"] for b in lst), "last": max(b["date"] for b in lst),
                             "buyers": sorted([{**p, "total": round(p["total"])} for p in people.values()], key=lambda p: -p["total"])[:6]})
    clusters.sort(key=lambda c: (-c["people"], -c["total"]))
    return {"built": time.strftime("%Y-%m-%d %H:%M"), "window_days": WINDOW, "days_read": len([d for d, n in raw["days"].items() if n]),
            "buys": len(buys), "series": out_series[:300], "clusters": clusters[:150]}


def main():
    raw = collect()
    res = summarize(raw)
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"дней прочитано: {res['days_read']}, покупок за {WINDOW} дней: {res['buys']}, серий: {len(res['series'])}, кластеров: {len(res['clusters'])}")
    for s in res["series"][:15]:
        print(f"  {s['days']} дн. {s['total']:>12,} {s['ticker']:6} {s['issuer'][:28]:28} {s['owner'][:26]:26} {s['role'][:20]}")
    for c in res["clusters"][:10]:
        print(f"  кластер {c['people']} чел. {c['total']:>12,} {c['ticker']:6} {c['issuer'][:30]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

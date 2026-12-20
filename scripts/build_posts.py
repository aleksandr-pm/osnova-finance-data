"""Разборы компаний для @osnova_report из данных (20.12.2026).

Берёт companies/data/<тикер>.json (Yahoo Finance), оставляет только компании, у которых выручка и прибыль сошлись с отчётом
SEC 10-K (companies/sec_check.txt, строка «ТИКЕР OK»), и дописывает посты в companies/posts.json.
Числа в тексте считает код. Одна строка «чем зарабатывает компания» написана вручную в DESCR, без чисел.
Запуск: python scripts/build_posts.py [--dry]. Компании, у которых пост уже есть, пропускаются.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fmt import fmt_value  # noqa: E402

CTA = "Разборы компаний и рынки 24/7 в Telegram @osnovafin"
# тикер: (id, название, чем зарабатывает)
DESCR = {
    "AAPL": ("apple", "Apple", "Apple продаёт iPhone, Mac, iPad и часы, а ещё зарабатывает на App Store, облаке и подписках"),
    "MSFT": ("microsoft", "Microsoft", "Microsoft зарабатывает на облаке Azure, Office, Windows, LinkedIn и играх Xbox"),
    "GOOGL": ("alphabet", "Alphabet (Google)", "Alphabet владеет Google и YouTube. Основные деньги приносит реклама в поиске, затем облако Google Cloud"),
    "AMZN": ("amazon", "Amazon", "Amazon: крупнейший интернет-магазин мира и облако AWS, которое даёт основную операционную прибыль"),
    "NVDA": ("nvidia", "NVIDIA", "NVIDIA делает графические процессоры. Главный покупатель: дата-центры, где обучают и запускают искусственный интеллект"),
    "TSLA": ("tesla", "Tesla", "Tesla выпускает электромобили, а также накопители энергии и солнечные панели"),
    "META": ("meta", "Meta", "Meta владеет Facebook, Instagram и WhatsApp. Почти вся выручка: реклама"),
    "NFLX": ("netflix", "Netflix", "Netflix: видеосервис по подписке, работает почти во всех странах мира, с недавних пор продаёт и рекламу"),
    "KO": ("cocacola", "Coca-Cola", "Coca-Cola продаёт концентрат и напитки под марками Coca-Cola, Sprite, Fanta и ещё около двухсот"),
    "COST": ("costco", "Costco", "Costco: сеть складов-магазинов, куда пускают по платной членской карте. Заметная часть прибыли: сами членские взносы"),
    "NKE": ("nike", "Nike", "Nike: крупнейший в мире производитель спортивной обуви и одежды, ему же принадлежат Jordan и Converse"),
    "UBER": ("uber", "Uber", "Uber: сервис заказа такси и доставки еды, берёт комиссию с каждой поездки и заказа"),
    "JNJ": ("jnj", "Johnson & Johnson", "Johnson & Johnson выпускает лекарства и медицинскую технику: от онкологических препаратов до хирургических роботов"),
    "PG": ("pg", "Procter & Gamble", "Procter & Gamble: Tide, Pampers, Gillette, Head & Shoulders и ещё десятки марок бытовых товаров"),
    "PEP": ("pepsico", "PepsiCo", "PepsiCo продаёт не только Pepsi: больше половины выручки дают снеки Lay's, Doritos и Cheetos"),
    "WMT": ("walmart", "Walmart", "Walmart: крупнейшая розничная сеть мира и крупнейший частный работодатель"),
    "JPM": ("jpmorgan", "JPMorgan Chase", "JPMorgan Chase: крупнейший банк США, зарабатывает на кредитах, картах, инвестиционном банкинге и управлении активами"),
    "XOM": ("exxon", "ExxonMobil", "ExxonMobil: крупнейшая нефтегазовая компания США, добывает нефть и газ, перерабатывает их и выпускает химию"),
    "CVX": ("chevron", "Chevron", "Chevron: вторая нефтегазовая компания США, добыча от Техаса до Казахстана и Австралии"),
    "HD": ("homedepot", "Home Depot", "Home Depot: крупнейшая в мире сеть магазинов товаров для ремонта и строительства"),
    "DIS": ("disney", "Disney", "Disney зарабатывает на парках развлечений, кино, телеканалах и видеосервисе Disney+"),
    "MA": ("mastercard", "Mastercard", "Mastercard не выдаёт кредиты: компания берёт небольшую комиссию с каждой оплаты картой"),
    "UNH": ("unitedhealth", "UnitedHealth", "UnitedHealth: крупнейший медицинский страховщик США, ему же принадлежит сеть клиник и аптечных сервисов Optum"),
    "ABBV": ("abbvie", "AbbVie", "AbbVie: фармацевтическая компания, известная препаратом Humira и ботоксом"),
    "MRK": ("merck", "Merck", "Merck: фармацевтическая компания, главный продукт которой онкологический препарат Keytruda"),
    "PFE": ("pfizer", "Pfizer", "Pfizer: одна из крупнейших фармацевтических компаний мира, после пандемии выручка от вакцин резко упала"),
    "INTC": ("intel", "Intel", "Intel делает процессоры для компьютеров и серверов и строит собственные заводы по выпуску чипов"),
    "CSCO": ("cisco", "Cisco", "Cisco продаёт сетевое оборудование и программы для защиты сетей"),
    "ORCL": ("oracle", "Oracle", "Oracle: базы данных и корпоративные программы, в последние годы быстро растёт облачное подразделение"),
    "IBM": ("ibm", "IBM", "IBM зарабатывает на корпоративных программах, консалтинге и мейнфреймах"),
    "ADBE": ("adobe", "Adobe", "Adobe продаёт по подписке Photoshop, Illustrator, Premiere и Acrobat"),
    "CRM": ("salesforce", "Salesforce", "Salesforce: облачные программы для отделов продаж и поддержки клиентов"),
    "AMD": ("amd", "AMD", "AMD делает процессоры и графические чипы для компьютеров, серверов и игровых приставок"),
    "QCOM": ("qualcomm", "Qualcomm", "Qualcomm делает чипы для смартфонов и получает лицензионные платежи за патенты на мобильную связь"),
    "TXN": ("texasinstruments", "Texas Instruments", "Texas Instruments выпускает простые аналоговые чипы, которые стоят в автомобилях, станках и бытовой технике"),
    "AVGO": ("broadcom", "Broadcom", "Broadcom делает чипы для сетей и дата-центров и продаёт корпоративные программы, включая VMware"),
    "BA": ("boeing", "Boeing", "Boeing строит пассажирские самолёты, военную технику и космические аппараты"),
    "CAT": ("caterpillar", "Caterpillar", "Caterpillar: крупнейший производитель строительной и горной техники"),
    "GE": ("ge", "GE Aerospace", "GE Aerospace делает авиационные двигатели и зарабатывает на их обслуживании"),
    "MMM": ("3m", "3M", "3M выпускает клейкие ленты, абразивы, фильтры и тысячи других промышленных товаров"),
    "HON": ("honeywell", "Honeywell", "Honeywell: авионика, автоматика для зданий и заводов, промышленные материалы"),
    "UPS": ("ups", "UPS", "UPS: крупнейшая в мире компания экспресс-доставки посылок"),
    "FDX": ("fedex", "FedEx", "FedEx: экспресс-доставка посылок и грузов по всему миру"),
    "T": ("att", "AT&T", "AT&T: мобильная связь и домашний интернет в США"),
    "VZ": ("verizon", "Verizon", "Verizon: крупнейший оператор мобильной связи США"),
    "CMCSA": ("comcast", "Comcast", "Comcast: кабельный интернет в США, телеканалы NBC, киностудия Universal и парки развлечений"),
    "PYPL": ("paypal", "PayPal", "PayPal: онлайн-платежи, берёт комиссию с каждой оплаты"),
    "GS": ("goldmansachs", "Goldman Sachs", "Goldman Sachs: инвестиционный банк, зарабатывает на сделках, торговле ценными бумагами и управлении активами"),
    "MS": ("morganstanley", "Morgan Stanley", "Morgan Stanley: инвестиционный банк и один из крупнейших управляющих частным капиталом"),
    "BAC": ("bankofamerica", "Bank of America", "Bank of America: второй по размеру банк США"),
    "AXP": ("amex", "American Express", "American Express выпускает платёжные карты и сама обрабатывает платежи по ним"),
    "BLK": ("blackrock", "BlackRock", "BlackRock: крупнейший в мире управляющий активами, владелец фондов iShares"),
    "LOW": ("lowes", "Lowe's", "Lowe's: вторая в США сеть магазинов товаров для ремонта"),
    "TGT": ("target", "Target", "Target: сеть универмагов в США"),
    "MDLZ": ("mondelez", "Mondelez", "Mondelez выпускает Oreo, Milka, Alpen Gold и другие сладости и снеки"),
    "KHC": ("kraftheinz", "Kraft Heinz", "Kraft Heinz: кетчуп Heinz, сыр Philadelphia и десятки других продуктовых марок"),
    "GIS": ("generalmills", "General Mills", "General Mills выпускает сухие завтраки Cheerios, мороженое Häagen-Dazs и корма для животных"),
    "CL": ("colgate", "Colgate-Palmolive", "Colgate-Palmolive: зубная паста Colgate, мыло Palmolive и корма для животных Hill's"),
    "PM": ("philipmorris", "Philip Morris", "Philip Morris International продаёт Marlboro за пределами США и систему нагревания табака IQOS"),
    "MO": ("altria", "Altria", "Altria продаёт сигареты Marlboro в США"),
    "ABT": ("abbott", "Abbott", "Abbott выпускает медицинские приборы, тесты, детское питание и датчики глюкозы"),
    "LLY": ("elililly", "Eli Lilly", "Eli Lilly: фармацевтическая компания, выручка которой резко выросла на препаратах от диабета и ожирения"),
    "AMGN": ("amgen", "Amgen", "Amgen: одна из крупнейших биотехнологических компаний мира"),
    "BKNG": ("booking", "Booking Holdings", "Booking Holdings владеет сервисами Booking.com, Agoda и Kayak и берёт комиссию с бронирований"),
    "F": ("ford", "Ford", "Ford выпускает автомобили, главный источник прибыли: пикапы серии F"),
    "GM": ("gm", "General Motors", "General Motors: Chevrolet, GMC, Cadillac и Buick"),
    "DE": ("deere", "Deere", "Deere выпускает тракторы и комбайны John Deere"),
    "LMT": ("lockheed", "Lockheed Martin", "Lockheed Martin: крупнейший оборонный подрядчик мира, производитель истребителя F-35"),
    "EBAY": ("ebay", "eBay", "eBay: онлайн-площадка, берёт комиссию с продавцов"),
    "INTU": ("intuit", "Intuit", "Intuit продаёт программы для налогов и бухгалтерии: TurboTax и QuickBooks"),
    "SPGI": ("spglobal", "S&P Global", "S&P Global присваивает кредитные рейтинги и рассчитывает индексы, включая S&P 500"),
    "MCO": ("moodys", "Moody's", "Moody's присваивает кредитные рейтинги компаниям и странам и продаёт аналитику"),
    "CVS": ("cvs", "CVS Health", "CVS Health: аптечная сеть, медицинская страховка Aetna и управление аптечными льготами"),
    "DAL": ("delta", "Delta Air Lines", "Delta Air Lines: одна из трёх крупнейших авиакомпаний США"),
    "EA": ("ea", "Electronic Arts", "Electronic Arts выпускает игры: футбольную серию EA Sports FC, Madden, Apex Legends, The Sims"),
}


def pct(a, b):
    if not a or not b or b <= 0 or a <= 0:
        return ""
    v = round((a / b - 1) * 100)
    if v == 0:
        return "без изменений"
    return ("+" if v > 0 else "−") + f"{abs(v)}%"


def cents(c):
    w = "цент" if c % 10 == 1 and c % 100 != 11 else "цента" if c % 10 in (2, 3, 4) and c % 100 not in (12, 13, 14) else "центов"
    return f"{c} {w}"


def sec_ok():
    try:
        return {m.group(1) for m in re.finditer(r"^([A-Z.\-]+) OK\s*$", open("companies/sec_check.txt", encoding="utf-8").read(), re.M)}
    except FileNotFoundError:
        return set()


def build(t):
    pid, name, what = DESCR[t]
    d = json.load(open(f"companies/data/{t}.json", encoding="utf-8"))
    rev, ni = d.get("revenue") or {}, d.get("net_income") or {}
    ys = sorted(set(rev) & set(ni))[-4:]
    if len(ys) < 3 or d.get("currency") != "USD":
        return None
    y, y1, y0 = ys[-1], ys[-2], ys[0]
    r, n = rev[y], ni[y]
    if r <= 0:
        return None
    l1 = f"Выручка: {fmt_value(r, 'usd')}" + "".join(f", {p} {w}" for p, w in ((pct(r, rev[y1]), "за год"), (pct(r, rev[y0]), "за три года" if len(ys) == 4 else "за два года")) if p)
    if n >= 0:
        l2 = f"Чистая прибыль: {fmt_value(n, 'usd')}" + (f", {pct(n, ni[y1])}" if pct(n, ni[y1]) else (", годом раньше был убыток" if ni[y1] < 0 else ""))
        c, c1 = round(n / r * 100), round(ni[y1] / rev[y1] * 100)
        l3 = f"Из каждого доллара выручки в прибыли {'остаётся' if c % 10 == 1 and c % 100 != 11 else 'остаются'} {cents(c)}" + (f", годом раньше было {c1}" if ni[y1] > 0 and abs(c - c1) >= 3 else "") if c >= 1 else ""
        ch = pct(n, ni[y1])
        hook2 = f"прибыль {ch} за год" if ch and abs(n / ni[y1] - 1) >= 0.15 else f"{cents(c)} прибыли с каждого доллара выручки" if c >= 1 else f"выручка {fmt_value(r, 'usd')}"
    else:
        l2 = f"Чистый убыток: {fmt_value(-n, 'usd')}" + (f", годом раньше убыток был {fmt_value(-ni[y1], 'usd')}" if ni[y1] < 0 else f", годом раньше была прибыль {fmt_value(ni[y1], 'usd')}")
        l3 = ""
        hook2 = f"убыток при выручке {fmt_value(r, 'usd')}"
    fy = f"Финансовый год компании закончился в {y}." if int(y) > 2025 else ""
    text = "\n\n".join(x for x in [what, l1 + "\n" + l2, l3, fy, CTA] if x)
    if len(text) > 500:
        text = "\n\n".join(x for x in [what, l1 + "\n" + l2, l3, CTA] if x)
    if len(text) > 500:
        return None
    return {"id": pid, "ticker": t, "chart": "rev_ni", "hook": [[f"{name}:", True], [hook2, False]], "text": text, "auto": True}


def main():
    posts = json.load(open("companies/posts.json", encoding="utf-8"))
    have = {p["ticker"] for p in posts} | {p["id"] for p in posts}
    ok, add = sec_ok(), []
    for t in DESCR:
        if t in have or DESCR[t][0] in have or not os.path.exists(f"companies/data/{t}.json"):
            continue
        if t not in ok:
            print(t, "пропуск: нет строки OK в сверке с SEC")
            continue
        p = build(t)
        print(t, "готов" if p else "пропуск: мало данных или длинный текст")
        if p:
            add.append(p)
    print("новых постов:", len(add))
    if add and "--dry" not in sys.argv:
        json.dump(posts + add, open("companies/posts.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return add


if __name__ == "__main__":
    for p in main()[:3]:
        print("---\n" + " ".join(h[0] for h in p["hook"]) + "\n" + p["text"])

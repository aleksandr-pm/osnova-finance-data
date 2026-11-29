"""Банк «Акции»: во что превратились $1 000, вложенные в акции 10, 15 и 20 лет назад.

Цены: Yahoo Finance (yfinance), месячные, с учётом дивидендов и сплитов (auto_adjust). Акции не из США
пересчитываются в доллары по курсу Yahoo на те же даты. Компании и их названия: bank/raw_markets/cmc_all.csv.
Выход: bank/rankings_stocks.json (тип line, блок stocks) и bank/stocks_log.txt.
Запуск: GitHub Actions, workflow build-stocks (по понедельникам и при изменении скрипта)."""
import csv, html, json, os, re, sys, time, datetime as dt
import yfinance as yf

BANK = "bank"
NB = " "
NOW = dt.date.today()
YEAR = NOW.year
LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.append(s)


# ---------------------------------------------------------------- компании
ROWS = list(csv.DictReader(open(f"{BANK}/raw_markets/cmc_all.csv", encoding="utf-8")))
RE = {r["Symbol"] for r in csv.DictReader(open(f"{BANK}/raw_markets/cmc_realestate.csv", encoding="utf-8"))}
BY_SYM = {r["Symbol"]: r for r in ROWS}
RU_NAMES = {}
try:
    RU_NAMES = json.load(open(f"{BANK}/raw_markets/ru_names.json", encoding="utf-8"))
except Exception:  # noqa: BLE001
    pass

COUNTRY = {  # страна в cmc_all: (iso2, название по-русски, родительный падеж)
    "United States": ("US", "США", "США"), "Japan": ("JP", "Япония", "Японии"), "Germany": ("DE", "Германия", "Германии"),
    "United Kingdom": ("GB", "Великобритания", "Великобритании"), "France": ("FR", "Франция", "Франции"),
    "Switzerland": ("CH", "Швейцария", "Швейцарии"), "India": ("IN", "Индия", "Индии"), "China": ("CN", "Китай", "Китая"),
    "South Korea": ("KR", "Южная Корея", "Южной Кореи"), "Taiwan": ("TW", "Тайвань", "Тайваня"),
    "Saudi Arabia": ("SA", "Саудовская Аравия", "Саудовской Аравии"), "United Arab Emirates": ("AE", "ОАЭ", "ОАЭ"),
    "Canada": ("CA", "Канада", "Канады"), "Brazil": ("BR", "Бразилия", "Бразилии"), "Turkey": ("TR", "Турция", "Турции"),
    "Netherlands": ("NL", "Нидерланды", "Нидерландов"), "Italy": ("IT", "Италия", "Италии"), "Spain": ("ES", "Испания", "Испании"),
    "Denmark": ("DK", "Дания", "Дании"), "Sweden": ("SE", "Швеция", "Швеции"), "Australia": ("AU", "Австралия", "Австралии"),
    "Mexico": ("MX", "Мексика", "Мексики"), "Indonesia": ("ID", "Индонезия", "Индонезии"), "Israel": ("IL", "Израиль", "Израиля"),
    "Hong Kong": ("HK", "Гонконг", "Гонконга"), "Singapore": ("SG", "Сингапур", "Сингапура"), "Kazakhstan": ("KZ", "Казахстан", "Казахстана"),
}
LIST_COUNTRIES = ["Japan", "Germany", "United Kingdom", "France", "Switzerland", "India", "China", "South Korea", "Taiwan",
                  "Saudi Arabia", "United Arab Emirates", "Canada", "Brazil", "Turkey", "Netherlands", "Italy", "Spain",
                  "Denmark", "Sweden", "Australia", "Mexico", "Indonesia", "Hong Kong", "Singapore"]
# Узнаваемые компании США для рейтинга падений и дуэлей
BRANDS = ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "NFLX", "DIS", "KO", "PEP", "MCD", "SBUX", "NKE", "INTC",
          "AMD", "IBM", "ORCL", "BA", "F", "GM", "T", "VZ", "PFE", "WBA", "WMT", "COST", "TGT", "XOM", "CVX", "JPM", "GS",
          "BAC", "C", "WFC", "V", "MA", "PYPL", "MMM", "GE", "CAT", "HD", "LOW", "UPS", "FDX", "PARA", "WBD", "EBAY",
          "ETSY", "UBER", "ABNB", "SNAP", "PINS", "SPOT", "ADBE", "CRM", "CSCO", "QCOM", "MU", "AVGO", "LLY", "JNJ",
          "MRK", "ABBV", "CVS", "UNH", "KHC", "MDLZ", "HSY", "GIS", "K", "CPB", "MO", "PM", "TSN", "DAL", "AAL", "UAL",
          "LUV", "CCL", "RCL", "MAR", "HLT", "MSTR", "PLTR", "COIN", "HOOD", "AXON", "ANET", "DECK", "LULU", "CMG",
          "ODFL", "MNST", "NOW", "INTU", "ISRG", "BKNG", "TM", "SONY", "BABA", "TSM", "ASML", "NVO", "SHEL", "BP"]
DUELS = [  # тикеры, крючок по сравнению
    ["AAPL", "MSFT"], ["NVDA", "INTC", "AMD"], ["KO", "PEP"], ["MCD", "SBUX", "CMG"], ["NFLX", "DIS", "PARA"],
    ["TSLA", "TM", "F"], ["AMZN", "WMT", "TGT"], ["V", "MA", "PYPL"], ["GOOGL", "META"], ["JPM", "GS", "BAC"],
    ["XOM", "CVX", "SHEL"], ["COST", "WMT"], ["MSFT", "ORCL", "IBM"], ["BA", "GE"], ["NVO", "LLY", "PFE"],
    ["TSM", "INTC"], ["HD", "LOW"], ["UPS", "FDX"], ["MAR", "HLT", "ABNB"], ["DAL", "UAL", "AAL"], ["NKE", "LULU", "DECK"],
]
CUR = {".T": "JPY", ".DE": "EUR", ".F": "EUR", ".PA": "EUR", ".AS": "EUR", ".MI": "EUR", ".MC": "EUR", ".BR": "EUR",
       ".L": "GBP", ".SW": "CHF", ".NS": "INR", ".BO": "INR", ".HK": "HKD", ".SS": "CNY", ".SZ": "CNY", ".KS": "KRW",
       ".KQ": "KRW", ".TW": "TWD", ".TWO": "TWD", ".SR": "SAR", ".AE": "AED", ".AD": "AED", ".TO": "CAD", ".SA": "BRL",
       ".IS": "TRY", ".MX": "MXN", ".TA": "ILS", ".CO": "DKK", ".ST": "SEK", ".OL": "NOK", ".JK": "IDR", ".BK": "THB",
       ".KL": "MYR", ".SI": "SGD", ".AX": "AUD", ".JO": "ZAR", ".HE": "EUR", ".VI": "EUR", ".IR": "EUR", ".LS": "EUR"}
PEG = {"AED": 3.6725, "SAR": 3.75, "HKD": None}


def cur_of(sym):
    for suf, c in CUR.items():
        if sym.endswith(suf):
            return c
    return "USD"


SHORT = {"GOOGL": "Google", "GOOG": "Google", "META": "Meta", "MCD": "McDonald's", "LULU": "Lululemon", "PEP": "PepsiCo",
         "DECK": "Deckers", "UNH": "UnitedHealth", "BRK-B": "Berkshire Hathaway", "CMG": "Chipotle", "UPS": "UPS",
         "LOW": "Lowe's", "UAL": "United Airlines", "HD": "Home Depot", "JPM": "JPMorgan", "XOM": "ExxonMobil",
         "KO": "Coca-Cola", "PG": "Procter & Gamble", "WMT": "Walmart", "TM": "Toyota", "F": "Ford", "GM": "General Motors"}


def name_of(sym):
    """Короткое имя: без юрформы и скобок, известные бренды как их знают."""
    if sym in SHORT:
        return SHORT[sym]
    n = html.unescape(BY_SYM.get(sym, {}).get("Name", sym)).replace("\n", " ")
    n = re.sub(r"\s*\(.*?\)", "", n).strip()
    n = re.sub(r"\s+(Inc\.?|Corporation|Corp\.?|Holdings|Holding|Group|plc|PLC|AG|SE|SA|S\.A\.|N\.V\.|Ltd\.?|Limited|Companies|Company|AB|A/S|ON)$", "", n)
    return RU_NAMES.get(n, n)


def flag_of(country):
    iso = COUNTRY.get(country, ("",))[0]
    return "".join(chr(0x1F1E6 + ord(ch) - 65) for ch in iso) if len(iso) == 2 else ""


# ---------------------------------------------------------------- цены
def yearly(sym):
    """{год: цена на конец года}, последний год = последняя цена. С учётом дивидендов и сплитов."""
    h = yf.Ticker(sym).history(period="max", interval="1mo", auto_adjust=True)
    if h is None or h.empty:
        return {}
    h = h["Close"].dropna()
    out = {}
    for ts, v in h.items():
        out[ts.year] = float(v)  # месяцы по порядку: остаётся последний месяц года
    return out


FX = {}


def usd_per(cur):
    """{год: долларов за единицу валюты}."""
    if cur == "USD":
        return None
    if cur in FX:
        return FX[cur]
    if PEG.get(cur):
        FX[cur] = {y: 1 / PEG[cur] for y in range(1990, YEAR + 1)}
        return FX[cur]
    y = yearly(f"{cur}=X")  # сколько единиц валюты за доллар
    FX[cur] = {k: 1 / v for k, v in y.items() if v}
    return FX[cur]


PRICES = {}


def prices_usd(sym):
    if sym in PRICES:
        return PRICES[sym]
    try:
        p = yearly(sym)
    except Exception as e:  # noqa: BLE001
        log("  нет цен", sym, e)
        p = {}
    c = cur_of(sym)
    if p and c != "USD":
        fx = usd_per(c)
        p = {y: v * fx[y] for y, v in p.items() if fx and y in fx}
    PRICES[sym] = p
    time.sleep(0.3)
    return p


def path(sym, start):
    """$1 000 в конце года start: значения по годам start..YEAR."""
    p = prices_usd(sym)
    if start not in p or YEAR not in p or p[start] <= 0:
        return None
    pts = [[y, round(1000 * p[y] / p[start], 2)] for y in range(start, YEAR + 1) if y in p]
    if len(pts) < (YEAR - start) * 0.8:
        return None
    ratio = pts[-1][1] / 1000
    if ratio > 3000 or ratio < 0.001:  # ошибка данных
        log("  подозрительный рост", sym, round(ratio, 1))
        return None
    return pts


# ---------------------------------------------------------------- тексты
def k(x):
    s = f"{x:,.1f}".replace(",", " ").replace(".", ",").replace(",0", "")
    return s.replace(" ", NB)


def money(v):
    return "$" + f"{v:,.0f}".replace(",", NB)


def times(r):
    if r >= 10:
        n = int(round(r))
        w = "раза" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "раз"
        return f"в{NB}{n:,}".replace(",", NB) + f"{NB}{w}"
    if r >= 1.5:
        return f"в{NB}{k(r)}{NB}раза"
    return (f"+{(r - 1) * 100:.0f}%" if r >= 1 else f"−{(1 - r) * 100:.0f}%")


def item(sym, pts, country):
    r = pts[-1][1] / 1000
    return {"iso2": COUNTRY.get(country, ("",))[0], "name": name_of(sym), "symbol": sym, "flag": flag_of(country),
            "points": pts, "ratio": r, "start": pts[0][0], "value": pts[-1][1], "text": money(pts[-1][1]),
            "growth": times(r)}


def record(rid, title, series, start, hook, note="", duel=False, extra_all=None):
    for i, x in enumerate(series, 1):
        x["rank"] = i
    allx = extra_all or series
    top = [dict(x, text=f"{x['text']}, {x['growth']}") for x in allx]
    return {"id": rid, "block": "stocks", "type": "line", "title": title, "unit": "usd_pc", "year": YEAR, "start": start,
            "source": "Yahoo Finance", "source_full": "Yahoo Finance, цены акций с учётом дивидендов",
            "note": note or f"цены на {NOW:%d.%m.%Y}", "countries": len(allx), "series": series, "series_all": allx,
            "top": top, "cis": [], "hook": hook, "hook_text": " ".join(t for t, _ in hook), "duel": duel}


def lead_hook(x, n):
    return [[f"{x['name']}: $1{NB}000 за {n} лет превратились в", False], [money(x["value"]), True]]


# ---------------------------------------------------------------- рейтинги
def us_leaders(n, out):
    start = YEAR - n
    us = [r["Symbol"] for r in ROWS if r["country"] == "United States" and r["Symbol"] not in RE][:80]
    got = [(s, path(s, start)) for s in us]
    got = [item(s, p, "United States") for s, p in got if p]
    got.sort(key=lambda x: -x["ratio"])
    if len(got) < 5:
        return
    s5 = got[:5]
    s5[0]["hl"] = True
    out.append(record(f"stk_us_top_{n}", f"$1{NB}000 в акции крупнейших компаний США {n} лет назад: лидеры роста",
                      s5, start, lead_hook(s5[0], n), extra_all=got[:10]))
    log(f"  US top {n}: " + ", ".join(f"{x['name']} {x['growth']}" for x in got[:5]))


def us_losers(n, out):
    start = YEAR - n
    got = [(s, path(s, start)) for s in BRANDS if BY_SYM.get(s, {}).get("country") == "United States"]
    got = [item(s, p, "United States") for s, p in got if p]
    lose = sorted([x for x in got if x["ratio"] < 1], key=lambda x: x["ratio"])
    if len(lose) < 4:
        return
    s5 = lose[:5]
    s5[0]["hl"] = True
    hook = [[f"{s5[0]['name']}: $1{NB}000 за {n} лет стали", False], [money(s5[0]["value"]), True]]
    out.append(record(f"stk_us_worst_{n}", f"Известные компании США, акции которых подешевели за {n} лет", s5, start, hook,
                      extra_all=lose[:10]))
    log(f"  US worst {n}: " + ", ".join(f"{x['name']} {x['growth']}" for x in lose[:5]))


def countries(n, out):
    start = YEAR - n
    for c in LIST_COUNTRIES:
        syms = [r["Symbol"] for r in ROWS if r["country"] == c and r["Symbol"] not in RE][:20]
        got = [(s, path(s, start)) for s in syms]
        got = [item(s, p, c) for s, p in got if p]
        got.sort(key=lambda x: -x["ratio"])
        if len(got) < 5:
            log(f"  {c}: мало данных ({len(got)})")
            continue
        iso, ru, gen_ = COUNTRY[c]
        s5 = got[:5]
        s5[0]["hl"] = True
        out.append(record(f"stk_{iso.lower()}_top_{n}", f"$1{NB}000 в акции крупнейших компаний {gen_} {n} лет назад, в долларах",
                          s5, start, lead_hook(s5[0], n), note=f"пересчёт в доллары по курсу, цены на {NOW:%d.%m.%Y}",
                          extra_all=got[:10]))
        log(f"  {c} {n}: " + ", ".join(f"{x['name']} {x['growth']}" for x in got[:5]))


def duels(out):
    for syms in DUELS:
        for n in (20, 15, 10):
            start = YEAR - n
            ps = [(s, path(s, start)) for s in syms]
            if all(p for _, p in ps):
                break
        else:
            log("  дуэль", syms, "мало данных")
            continue
        ser = sorted([item(s, p, BY_SYM.get(s, {}).get("country", "United States")) for s, p in ps], key=lambda x: -x["value"])
        ser[0]["hl"] = True
        a, b = ser[0], ser[-1]
        hook = [[f"$1{NB}000 за {n} лет: {a['name']}", False], [money(a["value"]), True], [f"против {money(b['value'])} у {b['name']}", False]]
        title = " против ".join(x["name"] for x in ser) + f": $1{NB}000 за {n} лет"
        out.append(record("stk_duel_" + "_".join(s.lower() for s in syms), title, ser, start, hook, duel=True))
        log(f"  дуэль {n}: " + ", ".join(f"{x['name']} {money(x['value'])}" for x in ser))


def main():
    # Порядок = приоритет в Reels при прочих равных: узнаваемые компании раньше лидеров других стран
    out = []
    for n in (10, 15, 20):
        us_leaders(n, out)
    duels(out)
    for n in (10, 15, 20):
        us_losers(n, out)
    countries(10, out)
    countries(20, out)
    json.dump(out, open(f"{BANK}/rankings_stocks.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log(f"Итого: {len(out)}")
    open(f"{BANK}/stocks_log.txt", "w", encoding="utf-8").write("\n".join(LOG) + "\n")


if __name__ == "__main__":
    main()

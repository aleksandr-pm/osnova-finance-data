"""Банк «Если бы вы вложили $10 000» (05.12.2026).

Формат по образцу datahabibi («If you'd put AED 7.0M into a villa in 2021, you'd be sitting on AED 21.7M today»):
одна бумага или один актив, вложение на конец месяца N лет назад, цена с учётом дивидендов и сплитов (Yahoo Finance).
Для каждой записи считаются: путь по месяцам, итог, кратность, годовая доходность, худшая просадка (с датами),
лучший и худший календарный год, и тот же вклад в другие активы за тот же срок (для слайда сравнения).

Запуск в GitHub Actions (workflow build-invest): python scripts/build_invest.py → bank/invest.json
"""
import datetime as dt
import json
import time

import yfinance as yf

BANK = "bank"
NB = " "
TODAY = dt.date.today()
AMOUNT = 10_000
LOG = []

# тикер Yahoo: (название, в падеже «вложили в …», категория, фото для обложки)
ASSETS = {
    "^SP500TR": ("S&P 500", "индекс S&P 500", "index", "stock exchange"),
    "QQQ": ("Nasdaq-100", "индекс Nasdaq-100", "index", "stock market"),
    "URTH": ("MSCI World", "мировой рынок акций", "index", "world map"),
    "EEM": ("Развивающиеся рынки", "акции развивающихся стран", "index", "city skyline"),
    "GC=F": ("Золото", "золото", "metal", "gold bars"),
    "SI=F": ("Серебро", "серебро", "metal", "silver"),
    "BTC-USD": ("Биткоин", "биткоин", "crypto", "bitcoin"),
    "ETH-USD": ("Эфир", "эфир", "crypto", "cryptocurrency"),
    "TLT": ("Облигации США 20+ лет", "долгосрочные облигации США", "bonds", "government building"),
    "NVDA": ("NVIDIA", "акции NVIDIA", "stock", "computer chip"),
    "AAPL": ("Apple", "акции Apple", "stock", "iphone"),
    "MSFT": ("Microsoft", "акции Microsoft", "stock", "office computer"),
    "AMZN": ("Amazon", "акции Amazon", "stock", "warehouse"),
    "GOOGL": ("Alphabet", "акции Alphabet (Google)", "stock", "laptop"),
    "META": ("Meta", "акции Meta", "stock", "smartphone social"),
    "TSLA": ("Tesla", "акции Tesla", "stock", "electric car"),
    "NFLX": ("Netflix", "акции Netflix", "stock", "television"),
    "KO": ("Coca-Cola", "акции Coca-Cola", "stock", "soda"),
    "MCD": ("McDonald's", "акции McDonald's", "stock", "burger"),
    "BRK-B": ("Berkshire Hathaway", "акции Berkshire Hathaway", "stock", "business meeting"),
    "COST": ("Costco", "акции Costco", "stock", "supermarket"),
    "V": ("Visa", "акции Visa", "stock", "credit card"),
    "LLY": ("Eli Lilly", "акции Eli Lilly", "stock", "pharmacy"),
    "INTC": ("Intel", "акции Intel", "stock", "processor"),
    "DIS": ("Disney", "акции Disney", "stock", "amusement park"),
    "NKE": ("Nike", "акции Nike", "stock", "sneakers"),
    "PFE": ("Pfizer", "акции Pfizer", "stock", "laboratory"),
    "BA": ("Boeing", "акции Boeing", "stock", "airplane"),
}
COMPARE = ["^SP500TR", "GC=F", "BTC-USD", "TLT"]  # тот же вклад в эти активы для слайда сравнения
YEARS = [10, 5, 3]


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    LOG.append(s)


def monthly(sym):
    h = yf.Ticker(sym).history(period="max", interval="1mo", auto_adjust=True)
    if h is None or h.empty:
        return []
    s = h["Close"].dropna()
    out = {}
    for ts, v in s.items():
        out[(ts.year, ts.month)] = float(v)  # один пункт на месяц
    time.sleep(0.4)
    return [((y, m), v) for (y, m), v in sorted(out.items())]


def money(v):
    return "$" + f"{v:,.0f}".replace(",", NB)


def times(r):
    if r >= 10:
        n = int(round(r))
        w = "раза" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "раз"
        return f"в{NB}{n}{NB}{w}"
    if r >= 1.5:
        return f"в{NB}" + f"{r:.1f}".replace(".", ",").replace(",0", "") + f"{NB}раза"
    return f"+{(r - 1) * 100:.0f}%" if r >= 1 else f"−{(1 - r) * 100:.0f}%"


MON = ["январе", "феврале", "марте", "апреле", "мае", "июне", "июле", "августе", "сентябре", "октябре", "ноябре", "декабре"]
MON_GEN = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]


def build_path(series, years):
    """Вложение на конец месяца ровно N лет назад до последнего месяца."""
    if len(series) < 12 * years:
        return None
    (ly, lm), _ = series[-1]
    start = (ly - years, lm)
    idx = next((i for i, (k, _) in enumerate(series) if k >= start), None)
    if idx is None or series[idx][0] != start:
        return None
    base = series[idx][1]
    if base <= 0:
        return None
    return [[f"{y}-{m:02d}", round(AMOUNT * v / base, 2)] for (y, m), v in series[idx:]]


def stats(pts):
    vals = [v for _, v in pts]
    peak, peak_i, dd, dd_from, dd_to = vals[0], 0, 0.0, 0, 0
    for i, v in enumerate(vals):
        if v > peak:
            peak, peak_i = v, i
        d = v / peak - 1
        if d < dd:
            dd, dd_from, dd_to = d, peak_i, i
    years = {}
    for k, v in pts:
        years.setdefault(int(k[:4]), []).append(v)
    ys = sorted(years)
    yr = []
    for a, b in zip(ys, ys[1:]):
        yr.append((b, years[b][-1] / years[a][-1] - 1))
    n_years = (len(pts) - 1) / 12
    cagr = (vals[-1] / vals[0]) ** (1 / n_years) - 1 if n_years > 0 else 0
    best = max(yr, key=lambda x: x[1]) if yr else None
    worst = min(yr, key=lambda x: x[1]) if yr else None
    ym = lambda i: pts[i][0]  # noqa: E731
    return {"max_drawdown": round(dd * 100, 1), "dd_from": ym(dd_from), "dd_to": ym(dd_to),
            "dd_from_value": round(vals[dd_from]), "dd_to_value": round(vals[dd_to]),
            "cagr": round(cagr * 100, 1), "best_year": best and [best[0], round(best[1] * 100, 1)],
            "worst_year": worst and [worst[0], round(worst[1] * 100, 1)]}


def ru_month(k):
    y, m = k.split("-")
    return f"{MON[int(m) - 1]} {y} года"


def main():
    data = {}
    for sym in ASSETS:
        try:
            data[sym] = monthly(sym)
            log(sym, len(data[sym]), "мес.")
        except Exception as e:  # noqa: BLE001
            log("нет данных", sym, repr(e)[:120])
    out = []
    for years in YEARS:
        for sym, (name, acc, cat, photo) in ASSETS.items():
            pts = build_path(data.get(sym) or [], years)
            if not pts:
                continue
            r = pts[-1][1] / AMOUNT
            if r > 5000 or r < 0.001:
                log("подозрительный результат", sym, years, r)
                continue
            st = stats(pts)
            comp = []
            for c in COMPARE:
                if c == sym:
                    continue
                cp = build_path(data.get(c) or [], years)
                if cp and cp[0][0] == pts[0][0]:
                    comp.append({"symbol": c, "name": ASSETS[c][0], "value": round(cp[-1][1]), "text": money(cp[-1][1]),
                                 "growth": times(cp[-1][1] / AMOUNT)})
            start_k, end_k = pts[0][0], pts[-1][0]
            y0, m0 = start_k.split("-")
            out.append({
                "id": f"inv_{sym.lower().replace('^', '').replace('=', '').replace('-', '')}_{years}y",
                "block": "invest", "type": "invest", "symbol": sym, "name": name, "acc": acc, "category": cat, "photo": photo,
                "years": years, "start": start_k, "end": end_k, "start_text": f"{MON_GEN[int(m0) - 1]} {y0}",
                "amount": AMOUNT, "amount_text": money(AMOUNT), "value": round(pts[-1][1]), "value_text": money(pts[-1][1]),
                "ratio": round(r, 3), "growth": times(r), "points": pts, "stats": st, "compare": comp,
                "hook_text": f"Если бы вы вложили {money(AMOUNT)} в {acc} {years} лет назад, сегодня у вас было бы {money(pts[-1][1])}",
                "source": "Yahoo Finance", "source_full": "Yahoo Finance, цены с учётом дивидендов и сплитов, без налогов и комиссий",
                "note": f"данные на {ru_month(end_k)}",
            })
            log(out[-1]["id"], out[-1]["value_text"], out[-1]["growth"], "просадка", st["max_drawdown"], "%")
    json.dump(out, open(f"{BANK}/invest.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("Итого:", len(out))
    open(f"{BANK}/logs/invest_log.txt", "w", encoding="utf-8").write("\n".join(LOG) + "\n")


if __name__ == "__main__":
    main()

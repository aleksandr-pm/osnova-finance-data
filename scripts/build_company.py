"""Банк «Как зарабатывает компания» для @osnovatrade (13.12.2026).

Из годовой отчётности (companies/data/<тикер>.json, Yahoo Finance) и расчёта «$10 000 за 10 лет» (bank/invest.json)
собирает запись в формате глав ролика (как bank/country.json): выручка по годам, «из $100 выручки», чистая прибыль,
$10 000 за 10 лет. Там же текст диктора: числа словами, только из данных.

python scripts/build_company.py → bank/company.json; с аргументом --print показывает сценарии.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import voice as V  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# тикер: (название на экране, как произносит диктор, родительный падеж для диктора, логотип в assets/logos, темы вставок trade-media/broll)
CO = {
    "NVDA": ("NVIDIA", "Энвидиа", "Энвидиа", "NVIDIA", ["chips", "datacenter", "tech"]),
    "AAPL": ("Apple", "Эпл", "Эпл", "Apple", ["smartphone", "tech", "city"]),
    "MSFT": ("Microsoft", "Майкрософт", "Майкрософт", "Microsoft", ["datacenter", "office", "tech"]),
    "GOOGL": ("Alphabet (Google)", "Гугл", "Гугл", "Alphabet (Google)", ["datacenter", "phoneapp", "tech"]),
    "AMZN": ("Amazon", "Амазон", "Амазон", "Amazon", ["warehouse", "delivery", "datacenter"]),
    "META": ("Meta", "Мета", "Мета", "Meta Platforms (Facebook)", ["social", "phoneapp", "datacenter"]),
    "TSLA": ("Tesla", "Тесла", "Теслы", "Tesla", ["evcar", "carplant", "factory"]),
    "NFLX": ("Netflix", "Нетфликс", "Нетфликс", "Netflix", ["streaming", "cinema", "tech"]),
    "KO": ("Coca-Cola", "Кока-Кола", "Кока-Колы", "Coca-Cola", ["soda", "factory", "shop"]),
    "MCD": ("McDonald's", "Макдоналдс", "Макдоналдс", "McDonald", ["burger", "fastfood", "city"]),
    "V": ("Visa", "Виза", "Визы", "Visa", ["card", "bank", "shop"]),
    "COST": ("Costco", "Костко", "Костко", "Costco", ["supermarket", "warehouse", "shop"]),
    "NKE": ("Nike", "Найк", "Найк", "Nike", ["sneakers", "running", "shop"]),
    "SBUX": ("Starbucks", "Старбакс", "Старбакс", "Starbucks", ["coffee", "cafe", "city"]),
    "UBER": ("Uber", "Убер", "Убер", "Uber", ["taxi", "phoneapp", "city"]),
    "ABNB": ("Airbnb", "Эйрбиэнби", "Эйрбиэнби", "Airbnb", ["travel", "apartment", "city"]),
}
BILL = lambda v: (f"${v / 1e12:.1f} трлн" if v >= 1e12 else f"${v / 1e9:.0f} млрд").replace(".", ",")  # noqa: E731


DOL = lambda n: V.card(n) + " " + V.plural(n, "доллар", "доллара", "долларов")  # noqa: E731  13.12: «пятьдесят шесть» без «долларов» звучало коряво


def build(t):
    name, say, say_gen, logo, topics = CO[t]
    d = json.load(open(os.path.join(ROOT, "companies", "data", f"{t}.json"), encoding="utf-8"))
    yrs = sorted(d["revenue"])
    y, y0 = yrs[-1], yrs[0]
    rev, ni = d["revenue"], d["net_income"]
    gp = (d.get("gross_profit") or {}).get(y)
    margin = ni[y] / rev[y] * 100
    k = rev[y] / rev[y0]
    n = int(y) - int(y0)
    fy = f"финансовый {y} год"
    ch = [{"code": "rev", "title": "Выручка за год", "unit": "usd", "kind": "cols", "points": [[int(a), rev[a] / 1e9] for a in yrs],
           "year": int(y), "value": rev[y], "sub": fy + ", столбцы в млрд $",
           "note": (f"За {n} {V.plural(n, 'год', 'года', 'лет')}: " +
                    ((f"рост в {round(k)} {V.plural(round(k), 'раз', 'раза', 'раз')}" if abs(k - round(k)) < 0.05 else f"рост в {str(round(k, 1)).replace('.', ',')} раза") if k >= 2 else f"{'+' if k >= 1 else '−'}{abs(round((k - 1) * 100))}%"))}]
    # из $100 выручки
    cost = (rev[y] - gp) / rev[y] * 100 if gp else None
    net100 = margin
    parts = ([["Себестоимость", cost], ["Расходы, налоги, прочее", 100 - cost - net100]] if cost is not None and 100 - cost - net100 >= 0
             else [["Все расходы и налоги", 100 - net100]]) + [["Чистая прибыль", net100]]
    ch.append({"code": "split", "title": "Из $100 выручки", "unit": "usd100", "kind": "split", "parts": parts, "year": int(y), "value": net100,
               "sub": "остаётся чистой прибыли · " + fy, "note": ""})
    ch.append({"code": "ni", "title": "Чистая прибыль за год", "unit": "usd", "kind": "cols", "signed": True,
               "points": [[int(a), ni[a] / 1e9] for a in yrs if a in ni], "year": int(y), "value": ni[y], "sub": fy + ", столбцы в млрд $",
               "note": f"Капитализация: {BILL(d['market_cap'])}" if d.get("market_cap") else ""})
    inv = next((x for x in json.load(open(os.path.join(ROOT, "bank", "invest.json"), encoding="utf-8"))
                if x["symbol"] == t.replace(".", "-") and x["years"] == 10), None)
    if inv:
        ch.append({"code": "inv", "title": "$10 000 в акции 10 лет назад", "unit": "usd_int", "kind": "line",
                   "points": [[p[0], p[1]] for p in inv["points"]], "year": int(inv["end"][:4]), "value": inv["value"],
                   "sub": f"с {inv['start_text']}, с дивидендами", "note": f"Худшая просадка по пути: −{abs(inv['stats']['max_drawdown']):.0f}%".replace(".", ",")})
    # диктор
    m = round(margin)
    if margin >= 15:
        hook = f"Из каждых ста долларов выручки {say} оставляет себе {DOL(m)} чистой прибыли."
    elif margin < 0:
        hook = f"{say} теряет {V.card(-m)} {V.plural(-m, 'доллар', 'доллара', 'долларов')} на каждые сто долларов выручки."
    elif k >= 1.5:
        hook = f"Выручка {say_gen} выросла {V.times_round(k) if k >= 2 else 'на ' + V.pct(round((k - 1) * 100), acc=True)} за {V.years_w(n)}."
    else:
        hook = f"Из каждых ста долларов выручки {say} оставляет себе только {DOL(max(m, 0))}."
    script = [hook + f" Как зарабатывает {say}: за минуту.",
              f"Выручка за год: {V.money(rev[y])}. " + (f"За {V.years_w(n)} она выросла {V.times_round(k)}." if k >= 2 else
                                                         f"За {V.years_w(n)} она выросла на {V.pct(round((k - 1) * 100), acc=True)}." if k >= 1.03 else
                                                         f"За {V.years_w(n)} она почти не изменилась." if k >= 0.97 else
                                                         f"За {V.years_w(n)} она снизилась на {V.pct(round((1 - k) * 100), acc=True)}.")]
    if cost is not None and 100 - cost - net100 >= 0:
        script.append(f"Куда уходят сто долларов выручки. Себестоимость: {DOL(round(cost))}. Остальные расходы и налоги: {DOL(round(100 - cost - net100))}. "
                      + (f"Остаётся {DOL(m)}." if m > 0 else "Прибыли не остаётся."))
    else:
        script.append(f"Куда уходят сто долларов выручки. Расходы и налоги: {DOL(round(100 - net100))}. Остаётся {DOL(m)}.")
    script.append(f"Чистая прибыль: {V.money(ni[y])} за год." if ni[y] >= 0 else f"Чистый убыток: {V.money(-ni[y])} за год.")
    if inv:
        script.append(f"Десять тысяч долларов в акциях за десять лет: сегодня это {V.money(round(inv['value'], -3))}. "
                      f"Худшая просадка по пути: {V.pct(round(abs(inv['stats']['max_drawdown'])))}.")
    script.append("Какую компанию разобрать следующей? Пишите в комментариях. Рынки каждый день: в нашем Телеграме, ссылка в профиле.")
    return {"id": f"how_{t.lower()}", "block": "company", "fmt": "company", "ticker": t, "name": name, "logo": logo, "topics": topics,
            "intro_label": f"КОМПАНИЯ ЗА МИНУТУ · {len(ch)} ГРАФИКА", "intro_lines": ["Как зарабатывает", name],
            "intro_sub": "Выручка, расходы, прибыль, акции", "sum_title": f"{name} в цифрах", "chapters": ch, "script": script,
            "hook_text": f"{name}: из $100 выручки ${m} чистой прибыли" if margin >= 0 else f"{name}: убыток ${-m} на $100 выручки",
            "src_line": f"Источник: Yahoo Finance, отчётность за {fy}.",
            "source": "Yahoo Finance", "source_full": "Yahoo Finance, годовая отчётность и цены с учётом дивидендов"}


def main():
    out = []
    for t in CO:
        try:
            out.append(build(t))
        except Exception as e:  # noqa: BLE001
            print("пропуск", t, repr(e))
    json.dump(out, open(os.path.join(ROOT, "bank", "company.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("Компаний:", len(out))
    if "--print" in sys.argv:
        for r in out:
            print(f"\n== {r['name']} · {sum(len(x) for x in r['script'])} знаков · {r['hook_text']}")
            for x in r["script"]:
                print("  " + x)


if __name__ == "__main__":
    main()

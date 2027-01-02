"""Итоги года для @osnova_report: как изменилась цена акций компаний из разборов за календарный год (02.01.2027).

Данные: companies/data/<тикер>.json, поле price_year (пишет fetch_companies.py: последнее закрытие прошлого года
и последнее закрытие этого, без дивидендов). Посты текстовые (chart = "text"), числа считает код.
Запуск: python scripts/build_itogi.py [--dry]. Новые посты ставятся в начало очереди вперемешку с разборами:
после каждых двух неопубликованных разборов один пост с итогами.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_posts import DESCR  # noqa: E402

YEAR = 2026
GROUPS = [
    ("giants", "крупнейшие технологические компании", "AAPL MSFT GOOGL AMZN NVDA META TSLA NFLX ORCL AVGO"),
    ("chips", "производители чипов", "NVDA AMD INTC QCOM TXN MU AVGO ADI MRVL ON MCHP NXPI"),
    ("chipgear", "оборудование для выпуска чипов", "AMAT LRCX KLAC TER CDNS SNPS"),
    ("software", "корпоративные программы", "CRM ADBE NOW WDAY INTU ADSK TEAM HUBS SNOW PLTR DDOG MDB"),
    ("cyber", "защита сетей и данных", "PANW CRWD FTNT ZS NET OKTA"),
    ("hardware", "компьютеры и серверы", "DELL HPQ HPE SMCI NTAP WDC STX ANET IBM CSCO"),
    ("social", "соцсети и интернет-сервисы", "META PINS SNAP RDDT MTCH BMBL YELP DUOL RBLX ROKU"),
    ("ecom", "интернет-торговля", "AMZN EBAY ETSY CHWY W SHOP MELI CPNG CVNA"),
    ("fintech", "платежи и финтех", "V MA PYPL XYZ COIN HOOD AFRM TOST GPN FIS"),
    ("crypto", "компании, связанные с криптовалютой", "COIN HOOD MSTR MARA RIOT"),
    ("fastfood", "сети быстрого питания", "MCD SBUX YUM QSR CMG DPZ WEN PZZA WING SHAK CAVA BROS"),
    ("restaurants", "рестораны", "DRI TXRH CAKE SG CMG CAVA SHAK WING"),
    ("drinks", "напитки", "KO PEP KDP MNST CELH STZ TAP SAM"),
    ("food", "продукты питания", "MDLZ KHC HSY MKC HRL CPB CAG SJM TSN LW POST UTZ"),
    ("household", "бытовые товары и косметика", "PG CL KMB CLX CHD EL COTY ELF ULTA"),
    ("clothes", "одежда и обувь", "NKE LULU DECK CROX LEVI UAA VFC PVH RL TPR GAP ANF AEO"),
    ("discount", "магазины низких цен", "WMT COST TGT DG DLTR FIVE OLLI BJ ROST TJX BURL"),
    ("grocery", "продуктовые сети", "WMT COST KR ACI SFM BJ"),
    ("shops", "специализированные магазины", "HD LOW BBY DKS TSCO ORLY AZO AAP WSM RH GME ULTA"),
    ("airlines", "авиакомпании", "DAL UAL AAL LUV ALK JBLU"),
    ("travel", "отели, круизы и бронирование", "BKNG EXPE TRIP MAR HLT H RCL CCL NCLH"),
    ("casino", "казино и ставки", "LVS WYNN MGM CZR DKNG PENN"),
    ("fun", "развлечения и спорт", "DIS LYV TKO MSGS FUN PRKS MTN PLNT LTH IMAX CNK AMC"),
    ("games", "игры и игрушки", "TTWO RBLX U MAT HAS GME BBW"),
    ("media", "медиа и связь", "NFLX DIS CMCSA FOXA NWSA NYT TMUS CHTR SIRI ROKU"),
    ("pharma", "фармацевтика", "LLY MRK PFE ABBV AMGN GILD BMY REGN VRTX BIIB MRNA ABT"),
    ("medtech", "медицинская техника", "ISRG SYK BSX MDT ZBH EW DXCM PODD ALGN GEHC BDX RMD"),
    ("healthcare", "медицинские страховщики и клиники", "UNH CVS CI ELV HUM CNC HCA MCK COR CAH"),
    ("defense", "оборонные компании", "LMT GD NOC RTX LHX HII TDG HWM TXT AXON"),
    ("industry", "промышленность", "CAT DE HON MMM ETN EMR ROK PH ITW CMI PCAR GNRC"),
    ("transport", "перевозки грузов", "UPS UNP CSX NSC ODFL JBHT CHRW EXPD"),
    ("cars", "автомобили", "TSLA F RIVN LCID CVNA KMX HOG THO PII"),
    ("oil", "нефть и газ", "COP OXY EOG SLB HAL BKR MPC PSX VLO KMI WMB LNG"),
    ("metals", "металлы и сырьё", "NUE STLD CLF AA FCX NEM ALB MOS CF"),
    ("energy", "электроэнергетика и солнечные панели", "NEE DUK SO FSLR ENPH VRT GNRC"),
    ("exchanges", "биржи и рейтинги", "CME ICE NDAQ CBOE MSCI SPGI MCO FICO"),
]


def load():
    names = {t: v[1] for t, v in DESCR.items()}
    for p in json.load(open("companies/posts.json", encoding="utf-8")):  # разборы, написанные вручную
        if p.get("ticker") and "." not in p["ticker"] and p.get("hook"):
            names.setdefault(p["ticker"], p["hook"][0][0].rstrip(":").strip())
    out = {}
    for t, name in names.items():
        try:
            py = json.load(open(f"companies/data/{t}.json", encoding="utf-8")).get("price_year")
        except FileNotFoundError:
            continue
        if py and py.get("year") == YEAR and py.get("start", 0) > 0:
            out[t] = (name, py["change"])
    return out


def pc(v):
    p = round(v * 100)
    return "без изменений" if p == 0 else ("+" if p > 0 else "−") + f"{abs(p)}%"


def short(name):
    return name.replace(" (Google)", "").replace("Holdings", "").strip()


def post(pid, title, rows, note, first):
    lines = [f"{i}. {short(n)}: {pc(c)}" for i, (n, c) in enumerate(rows, 1)]
    foot = f"Цена акции на конец {YEAR} года против конца {YEAR - 1}, без дивидендов."
    text = "\n\n".join(x for x in [title, "\n".join(lines), note, foot] if x)
    while len(text) > 500 and len(lines) > 4:
        lines.pop()
        text = "\n\n".join(x for x in [title, "\n".join(lines), note, foot] if x)
    return {"id": pid, "ticker": "", "chart": "text", "hook": [[title, True]], "text": text, "auto": True, "n": len(lines), "lead": first}


def build():
    d = load()
    out = []
    if len(d) >= 40:
        rank = sorted(d.values(), key=lambda x: -x[1])
        up = sum(1 for _, c in rank if round(c * 100) > 0)
        out.append(post(f"itogi{YEAR}-top", f"Итоги {YEAR}: 10 акций, которые выросли сильнее всего", rank[:10],
                        f"Считали {len(rank)} известных компаний США: подорожали {up}, подешевели {sum(1 for _, c in rank if round(c * 100) < 0)}.", rank[0][0]))
        out.append(post(f"itogi{YEAR}-bottom", f"Итоги {YEAR}: 10 акций, которые упали сильнее всего", rank[::-1][:10], f"Считали {len(rank)} известных компаний США.", rank[-1][0]))
    for gid, title, ts in GROUPS:
        rows = sorted((d[t] for t in dict.fromkeys(ts.split()) if t in d), key=lambda x: -x[1])
        if len(rows) < 4:
            print(gid, "пропуск: данных по", len(rows), "компаниям")
            continue
        out.append(post(f"itogi{YEAR}-{gid}", f"Итоги {YEAR}: {title}", rows, "", rows[0][0]))
    return out


def main():
    posts = json.load(open("companies/posts.json", encoding="utf-8"))
    st = json.load(open("companies/state.json", encoding="utf-8")) if os.path.exists("companies/state.json") else {"done": []}
    have = {p["id"] for p in posts}
    add = [p for p in build() if p["id"] not in have]
    print("постов с итогами:", len(add))
    if add and "--dry" not in sys.argv:
        done = [p for p in posts if p["id"] in st["done"]]
        todo = [p for p in posts if p["id"] not in st["done"]]
        mix, q = [], list(add)
        for i, p in enumerate(todo):
            mix.append(p)
            if i % 2 == 1 and q:
                mix.append(q.pop(0))
        json.dump(done + mix + q, open("companies/posts.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return add


if __name__ == "__main__":
    for p in main():
        print("---", p["id"], len(p["text"]), "\n" + p["text"])

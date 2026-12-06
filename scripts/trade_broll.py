"""OSNOVA Trade: стоковые видео Pixabay для вставок в ролики (бесплатная лицензия Pixabay).

Запускается в GitHub Actions (workflow trade-broll, есть секрет PIXABAY_KEY и доступ к Pixabay).
Качает по 3 ролика на тему (ширина до 1280), кладёт в ветку trade-media: broll/<тема>_<n>.mp4 и broll/credits.json.
"""
import json
import os
import sys
import time

import requests

TOPICS = {
    "floor": "stock exchange trading floor",
    "ticker": "stock ticker board",
    "chartscreen": "stock chart laptop",
    "trader": "trader monitors",
    "phoneapp": "stock trading app phone",
    "nyse": "new york stock exchange",
    "wallst": "wall street sign",
    "skyline": "manhattan skyline",
    "dollars": "dollar bills counting",
    "cash": "money cash hands",
    "coinsgold": "gold coins",
    "goldbar": "gold bullion bars",
    "vault": "bank vault",
    "bankhall": "bank building columns",
    "card": "credit card payment",
    "debt": "bills debt stress",
    "piggy": "piggy bank savings",
    "newspaper": "financial newspaper",
    "contract": "signing contract business",
    "handshake": "business handshake",
    "meeting": "business meeting boardroom",
    "ceo": "businessman office window",
    "factoryw": "factory workers production line",
    "industry": "industrial machinery steel",
    "carplant": "car assembly plant",
    "windfarm": "wind farm turbines",
    "soy": "soybean field",
    "harvest": "combine harvester grain",
    "port": "container port cargo",
    "insurance": "insurance agent office",
    "campus": "university campus",
    "lecture": "lecture hall students",
    "books": "old books library",
    "reading": "man reading book",
    "vintagecity": "vintage black and white street",
    "oldfilm": "old film footage 1930s",
    "farmold": "old farm countryside",
    "shanghai": "shanghai skyline",
    "bitcoin": "bitcoin coin",
    "calculator": "calculator accounting",
    "writing": "writing notes notebook",
    "chess": "chess game strategy",
    "office": "office workers computers",
    "dataroom": "data analysis charts screen",
    "graduation": "graduation ceremony",
    "family": "family home dinner",
    "young": "young people working laptop",
}


def main(out):
    key = os.environ["PIXABAY_KEY"]
    os.makedirs(out, exist_ok=True)
    credits = {}
    for name, q in TOPICS.items():
        r = requests.get("https://pixabay.com/api/videos/", params={"key": key, "q": q, "per_page": 10, "safesearch": "true"}, timeout=60)
        r.raise_for_status()
        n = 0
        for h in r.json().get("hits", []):
            v = h["videos"].get("medium") or h["videos"].get("small")
            if not v or not v.get("url") or h.get("duration", 0) < 5:
                continue
            path = os.path.join(out, f"{name}_{n}.mp4")
            with requests.get(v["url"], stream=True, timeout=120) as d:
                d.raise_for_status()
                with open(path, "wb") as f:
                    for ch in d.iter_content(1 << 20):
                        f.write(ch)
            if os.path.getsize(path) > 25e6:
                os.remove(path)
                continue
            credits[f"{name}_{n}"] = {"source": "Pixabay", "id": h["id"], "user": h.get("user"), "page": h.get("pageURL"), "query": q}
            n += 1
            if n == 3:
                break
        print(name, n, flush=True)
        time.sleep(1)
    json.dump(credits, open(os.path.join(out, "credits.json"), "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1])

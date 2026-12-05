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
    "money": "money cash dollars",
    "coins": "coins money",
    "stocks": "stock market chart",
    "trading": "trading screen monitor",
    "wallstreet": "wall street new york",
    "newyork": "new york skyline",
    "gold": "gold bars",
    "bank": "bank building",
    "vintage": "old black and white city",
    "tech": "technology computer code",
    "factory": "car factory assembly line",
    "university": "university campus students",
    "library": "library books",
    "office": "business office meeting",
    "wind": "wind turbines",
    "farm": "soybean field harvest",
    "math": "mathematics formulas chalkboard",
    "bitcoin": "bitcoin",
    "calculator": "calculator finance",
    "documents": "documents signing contract",
    "storm": "storm clouds",
    "family": "family walking park",
    "china": "shanghai skyline",
    "ship": "cargo ship port containers",
    "city": "city traffic night",
    "chess": "chess strategy",
    "clock": "clock time",
    "graph": "graph growth business",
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

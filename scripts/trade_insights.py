"""Просмотры публикаций Instagram @osnovatrade по каждой записи плана (10.12.2026).
Сопоставляет публикации с bank/state_trade.json по id поста. Пишет bank/logs/trade_posts.csv и сводку bank/logs/trade_posts.txt.
Переменные: IG_TOKEN, необязательно IG_USER_ID_TRADE."""
import csv
import datetime as dt
import json
import os
import re

import requests

IG = "https://graph.facebook.com/v25.0"
T = os.environ["IG_TOKEN"]
U = os.environ.get("IG_USER_ID_TRADE") or "17841472627156756"

ours = {str(v): k for k, v in json.load(open("bank/state_trade.json"))["posted"].items()}


def group(rid):
    if rid.startswith("clip_"):
        return "клип спикера"
    if rid.startswith("co_inv_") and rid.endswith("_10y"):
        return "ролик «$10 000 за 10 лет»"
    if rid.startswith("co_inv_"):
        return "карусель за 5 лет"
    return "пост" if rid else "прочее"


rows, url = [], f"{IG}/{U}/media"
params = {"fields": "id,caption,timestamp,media_product_type,media_type,like_count,comments_count", "limit": 50, "access_token": T}
while url:
    js = requests.get(url, params=params, timeout=60).json()
    if "error" in js:
        raise SystemExit("Instagram: " + str(js["error"])[:300])
    for m in js.get("data", []):
        ts = dt.datetime.fromisoformat(m["timestamp"].replace("+0000", "+00:00"))
        v = {}
        for metrics in ("views,reach,saved,shares,total_interactions", "reach,saved,shares,total_interactions"):
            ins = requests.get(f"{IG}/{m['id']}/insights", params={"metric": metrics, "access_token": T}, timeout=60).json()
            if ins.get("data"):
                v = {d["name"]: d["values"][0]["value"] for d in ins["data"]}
                break
        rid = ours.get(m["id"], "")
        rows.append({"date": (ts + dt.timedelta(hours=4)).strftime("%Y-%m-%d %H:%M"), "id": rid, "group": group(rid),
                     "type": m["media_product_type"], "views": v.get("views", ""), "reach": v.get("reach", ""),
                     "likes": m.get("like_count", 0), "comments": m.get("comments_count", 0), "saved": v.get("saved", ""),
                     "shares": v.get("shares", ""), "caption": re.sub(r"\s+", " ", (m.get("caption") or "")[:90])})
    url = js.get("paging", {}).get("next")
    params = None

if not rows:
    raise SystemExit("публикаций не найдено")
with open("bank/logs/trade_posts.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
num = lambda x: int(x or 0)  # noqa: E731
agg = {}
for r in rows:
    a = agg.setdefault(r["group"], [0, 0, 0])
    a[0] += 1
    a[1] += num(r["views"])
    a[2] += num(r["reach"])
out = [f"Instagram @osnovatrade: {len(rows)} публикаций, {sum(num(r['views']) for r in rows)} просмотров"]
for k, (n, v, rch) in sorted(agg.items(), key=lambda x: -x[1][1] / x[1][0]):
    out.append(f"{k}: {n} шт., просмотров {v}, в среднем {v // n}, охват {rch}")
out.append("По публикациям:")
for r in sorted(rows, key=lambda r: -num(r["views"])):
    out.append(f"{r['date']} {r['id'] or r['type']}: {r['views']} просм., охват {r['reach']}, {r['likes']} лайков, "
               f"{r['shares']} репостов, {r['saved']} сохр.: {r['caption'][:60]}")
open("bank/logs/trade_posts.txt", "w", encoding="utf-8").write("\n".join(out) + "\n")
print("\n".join(out))

"""Просмотры роликов и каруселей Instagram за 14 дней по рубрикам (08.12.2026).
Сопоставляет публикации Instagram с bank/state_reels.json и bank/state_carousel.json по id поста.
Пишет bank/logs/ig_reels.csv и сводку bank/logs/ig_reels.txt. Переменные: IG_TOKEN, IG_USER_ID."""
import csv
import datetime as dt
import json
import os
import re

import requests

IG = "https://graph.facebook.com/v25.0"
T, U = os.environ["IG_TOKEN"], os.environ["IG_USER_ID"]
since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=14)

ours = {}
for p in json.load(open("bank/state_reels.json"))["posted"]:
    ours[str(p.get("post"))] = (p["id"], p.get("fmt") or "", p.get("block") or "")
for p in json.load(open("bank/state_carousel.json"))["posted"]:
    ours[str(p.get("post"))] = (p["id"], "carousel", "invest")

rows, url = [], f"{IG}/{U}/media"
params = {"fields": "id,caption,timestamp,media_product_type,media_type,like_count,comments_count", "limit": 50, "access_token": T}
while url:
    js = requests.get(url, params=params, timeout=60).json()
    stop = False
    for m in js.get("data", []):
        ts = dt.datetime.fromisoformat(m["timestamp"].replace("+0000", "+00:00"))
        if ts < since:
            stop = True
            break
        ins = requests.get(f"{IG}/{m['id']}/insights", params={"metric": "views,reach,saved,shares,total_interactions", "access_token": T}, timeout=60).json()
        v = {d["name"]: d["values"][0]["value"] for d in ins.get("data", [])}
        rid, fmt, block = ours.get(m["id"], ("", "", ""))
        first = re.sub(r"\s+", " ", (m.get("caption") or "")[:90])
        rows.append({"date": (ts + dt.timedelta(hours=4)).strftime("%Y-%m-%d %H:%M"), "type": m["media_product_type"], "id": rid, "fmt": fmt,
                     "block": block, "views": v.get("views", ""), "reach": v.get("reach", ""), "likes": m.get("like_count", 0),
                     "comments": m.get("comments_count", 0), "saved": v.get("saved", ""), "shares": v.get("shares", ""), "caption": first})
    url = None if stop else js.get("paging", {}).get("next")
    params = None
with open("bank/logs/ig_reels.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
agg = {}
for r in rows:
    k = r["fmt"] or r["type"]
    a = agg.setdefault(k, [0, 0])
    a[0] += 1
    a[1] += int(r["views"] or 0)
out = [f"Instagram за 14 дней: {len(rows)} публикаций, {sum(int(r['views'] or 0) for r in rows)} просмотров"]
for k, (n, v) in sorted(agg.items(), key=lambda x: -x[1][1] / x[1][0]):
    out.append(f"{k}: {n} шт., {v} просмотров, в среднем {v // n}")
out.append("Лучшие 8:")
for r in sorted(rows, key=lambda r: -int(r["views"] or 0))[:8]:
    out.append(f"{r['date']} {r['fmt'] or r['type']} {r['views']} просм., {r['likes']} лайков, {r['shares']} репостов: {r['caption'][:60]}")
open("bank/logs/ig_reels.txt", "w", encoding="utf-8").write("\n".join(out) + "\n")
print("\n".join(out))

"""Что набирает просмотры у чужих публичных аккаунтов (официальный Business Discovery, только чтение). -> property/research/peers.json"""
import json, os, time, datetime as dt, requests
IG = "https://graph.facebook.com/v25.0"
HERE = os.path.dirname(os.path.abspath(__file__))
TOK, UID = os.environ["IG_TOKEN"], os.environ.get("IG_USER_ID_PROP") or open(os.path.join(HERE, "ig_user_id.txt")).read().strip()
names = [l.strip() for l in open(os.path.join(HERE, "research", "request.txt")) if l.strip() and not l.startswith("#")]
out = {}
F = "caption,like_count,comments_count,media_type,media_product_type,timestamp,permalink"
for n in names:
    for extra in (",view_count", ""):
        r = requests.get(f"{IG}/{UID}", params={"access_token": TOK, "fields": f"business_discovery.username({n}){{username,name,biography,followers_count,media_count,media.limit(60){{{F}{extra}}}}}"}, timeout=60).json()
        if "business_discovery" in r:
            break
    d = r.get("business_discovery")
    out[n] = d if d else {"error": (r.get("error") or {}).get("message", "?")[:160]}
    print(n, d and (d.get("followers_count"), len((d.get("media") or {}).get("data", []))) or out[n], flush=True)
    time.sleep(1.5)
json.dump({"at": dt.datetime.now(dt.timezone.utc).isoformat(), "accounts": out}, open(os.path.join(HERE, "research", "peers.json"), "w", encoding="utf-8"), ensure_ascii=False)

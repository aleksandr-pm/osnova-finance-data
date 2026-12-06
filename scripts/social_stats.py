"""Статистика соцсетей через официальные API (без браузера). v1 06.12.2026
Instagram Graph API: 4 аккаунта (подписчики, публикации, просмотры и охват за 7/30/90 дней).
Threads API: 2 аккаунта.
Пишет bank/logs/social_stats.json. Если заданы CRM_URL и CRM_KEY, сразу отправляет в CRM (/v1/social/save).
"""
import os, json, time, datetime as dt
import requests

IG = "https://graph.facebook.com/v25.0"
TH = "https://graph.threads.net/v1.0"
NOW = int(time.time())
DAY = (dt.datetime.utcnow() + dt.timedelta(hours=4)).strftime("%Y-%m-%d")  # Дубай

IG_ACCOUNTS = [  # handle в CRM, токен, id
    ("osnova_finance", "IG_TOKEN", "IG_USER_ID"),
    ("osnova.property", "IG_TOKEN_PROP", "IG_USER_ID_PROP"),
    ("aleksandr_markets", "IG_TOKEN_AM", "IG_USER_ID_AM"),
    ("osnovatrade", "IG_TOKEN", "IG_USER_ID_TRADE"),
]
BUSINESS_ID = "167573054295268"  # бизнес-портфолио «Александр Максименко»
KNOWN_UID = {"osnova_finance": "17841410889815757", "osnova.property": "17841467268195031",
             "aleksandr_markets": "17841475463760764"}  # ID аккаунтов (не секрет)

def find_uid(handle, tok):
    if KNOWN_UID.get(handle):
        return KNOWN_UID[handle]
    for edge in ("owned_instagram_accounts", "instagram_accounts"):
        for a in get(f"{IG}/{BUSINESS_ID}/{edge}", fields="id,username", access_token=tok).get("data", []):
            if a.get("username") == handle:
                return a["id"]
    # запасной путь: business_discovery через известный аккаунт
    r = get(f"{IG}/{KNOWN_UID['osnova_finance']}", fields=f"business_discovery.username({handle}){{id}}", access_token=tok)
    return (r.get("business_discovery") or {}).get("id")

TH_ACCOUNTS = [("osnova_finance", "THREADS_TOKEN"), ("osnova_report", "THREADS_TOKEN_REPORT")]

def get(url, **params):
    try:
        return requests.get(url, params=params, timeout=40).json()
    except Exception as e:
        return {"error": {"message": str(e)}}

def ig_total(uid, tok, metric, days):
    """Сумма метрики за последние days дней (запросы окнами до 30 дней, как отдаёт Instagram)."""
    total, end = 0, NOW
    left = days
    while left > 0:
        span = min(30, left)
        start = end - span * 86400
        r = get(f"{IG}/{uid}/insights", metric=metric, period="day", metric_type="total_value",
                since=start, until=end, access_token=tok)
        if "error" in r:
            return None, r["error"].get("message", "")[:120]
        v = next((d.get("total_value", {}).get("value") for d in r.get("data", []) if d.get("name") == metric), None)
        if v is None:
            return None, "нет данных"
        total += v
        end, left = start, left - span
    return total, None

rows, errors = [], []

for handle, tvar, uvar in IG_ACCOUNTS:
    tok = os.environ.get("IG_TOKEN") or os.environ.get(tvar)  # один токен osnova-publisher на все 4 аккаунта
    uid = os.environ.get(uvar) or (find_uid(handle, tok) if tok else None)
    if not tok or not uid:
        errors.append(f"instagram {handle}: нет токена или ID аккаунта"); continue
    acc = get(f"{IG}/{uid}", fields="username,followers_count,media_count", access_token=tok)
    if "error" in acc:
        errors.append(f"instagram {handle}: {acc['error'].get('message','')[:120]}"); continue
    w = {}
    for days in (7, 30, 90):
        v, e1 = ig_total(uid, tok, "views", days)
        # охват уникальный: суммировать окна нельзя, поэтому только до 30 дней (как в отчёте Instagram)
        r, e2 = ig_total(uid, tok, "reach", days) if days <= 30 else (None, None)
        if e1 or e2:
            errors.append(f"instagram {handle} {days}д: {e1 or e2}")
            if "permission" in (e1 or e2 or ""):  # у токена нет instagram_manage_insights: дальше не спрашиваем
                break
        w[days] = (v, r)
    notes = "; ".join(f"w{d} v={w[d][0]}" + (f" r={w[d][1]}" if w[d][1] is not None else "")
                      for d in (7, 90) if w.get(d, (None,))[0] is not None)
    rows.append({"platform": "instagram", "handle": handle, "day": DAY,
                 "followers": acc.get("followers_count"), "posts": acc.get("media_count"),
                 "views": w.get(30, (None, None))[0], "reach": w.get(30, (None, None))[1], "notes": (notes + "; api").strip("; ")})

for handle, tvar in TH_ACCOUNTS:
    tok = os.environ.get(tvar)
    if not tok:
        errors.append(f"threads {handle}: нет секрета {tvar}"); continue
    res = {}
    for days in (7, 30, 90):
        r = get(f"{TH}/me/threads_insights", metric="views,followers_count",
                since=NOW - days * 86400, until=NOW, access_token=tok)
        if "error" in r:
            errors.append(f"threads {handle} {days}д: {r['error'].get('message','')[:120]}"); continue
        m = {}
        for d in r.get("data", []):
            v = d.get("total_value", {}).get("value")
            if v is None: v = sum(x.get("value", 0) for x in d.get("values", []))
            m[d["name"]] = v
        res[days] = m
    if not res: continue
    fol = next((res[d].get("followers_count") for d in res if res[d].get("followers_count") is not None), None)
    notes = "; ".join(f"w{d} v={res[d].get('views')}" for d in (7, 90) if d in res)
    rows.append({"platform": "threads", "handle": handle, "day": DAY, "followers": fol,
                 "views": res.get(30, {}).get("views"), "notes": (notes + "; api").strip("; ")})

out = {"collected_at": dt.datetime.utcnow().isoformat(timespec="seconds") + "Z", "day": DAY,
       "rows": rows, "errors": errors, "crm": None}

url, key = os.environ.get("CRM_URL"), os.environ.get("CRM_KEY")
if url and key:
    sent = []
    for row in rows:
        body = {k: v for k, v in row.items() if v is not None}
        try:
            r = requests.post(url.rstrip("/") + "/v1/social/save", json=body,
                              headers={"authorization": "Bearer " + key}, timeout=40)
            sent.append(f"{row['platform']} {row['handle']}: {r.status_code}")
        except Exception as e:
            sent.append(f"{row['platform']} {row['handle']}: {e}")
    out["crm"] = sent

os.makedirs("bank/logs", exist_ok=True)
json.dump(out, open("bank/logs/social_stats.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False, indent=1))

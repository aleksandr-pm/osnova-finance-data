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


# ---------- Telegram: публичная лента t.me/s (сервер, без браузера) ----------
import re
TG_CHANNELS = ["osnovafin", "aleksandr_markets"]
UA = {"user-agent": "Mozilla/5.0 (compatible; OSNOVA-stats)"}

def tg_num(t):
    t = t.strip().upper().replace(",", ".").replace(" ", "")
    m = 1000 if t.endswith("K") else 1_000_000 if t.endswith("M") else 1
    return int(float(t.rstrip("KM")) * m)

for ch in TG_CHANNELS:
    try:
        posts, before, fol = [], None, None
        for _ in range(15):  # до ~300 последних постов
            url = f"https://t.me/s/{ch}" + (f"?before={before}" if before else "")
            h = requests.get(url, headers=UA, timeout=30).text
            if fol is None:
                for v, typ in re.findall(r'counter_value">([^<]+)</span>\s*<span class="counter_type">([^<]+)', h):
                    if "subscriber" in typ or "подписчик" in typ:
                        fol = tg_num(v)
            ids = re.findall(r'data-post="[^"/]+/(\d+)"', h)
            blocks = re.split(r'data-post="', h)[1:]
            for b in blocks:
                pid = re.match(r'[^"/]+/(\d+)"', b)
                vw = re.search(r'tgme_widget_message_views">([^<]+)<', b)
                tm = re.search(r'<time datetime="([^"]+)"', b)
                if pid and tm:
                    posts.append((int(pid.group(1)), tm.group(1), tg_num(vw.group(1)) if vw else 0))
            if not ids:
                break
            oldest = min(int(i) for i in ids)
            if before == oldest:
                break
            before = oldest
            ts = min(dt.datetime.fromisoformat(p[1]) for p in posts)
            if (dt.datetime.now(dt.timezone.utc) - ts).days > 92:
                break
        uniq = {p[0]: p for p in posts}.values()
        now = dt.datetime.now(dt.timezone.utc)
        win = {}
        for d in (7, 30, 90):
            v = [p[2] for p in uniq if (now - dt.datetime.fromisoformat(p[1])).days < d]
            win[d] = (len(v), round(sum(v) / len(v)) if v else None)
        notes = "; ".join(f"w{d} v={win[d][1]}" for d in (7, 90) if win[d][1] is not None)
        rows.append({"platform": "telegram", "handle": ch, "day": DAY, "followers": fol,
                     "posts": win[30][0], "views": win[30][1], "notes": (notes + "; api").strip("; ")})
    except Exception as e:
        errors.append(f"telegram {ch}: {str(e)[:120]}")

# ---------- YouTube: YouTube Analytics API (доступ каналов в bank/yt_tokens, зашифрован ключом YT_CLIENT_SECRET) ----------
import glob, base64, hashlib
YT_HANDLE = {"UCAtOXrNDnlNq5ZmwRMv9xUg": "unclesasha_ru", "UCdeXx2LRad_ZR3sxs7BPB1g": "osnovafin", "UCpzxkCmzPO9v0Sb9wHWN4SQ": "osnovatrade"}
cid, csec = os.environ.get("YT_CLIENT_ID"), os.environ.get("YT_CLIENT_SECRET")
files = sorted(glob.glob("bank/yt_tokens/*.enc"))
if not files:
    errors.append("youtube: ни один канал ещё не подключён (workflow yt-auth)")
for f in files:
    chid = os.path.basename(f)[:-4]
    handle = YT_HANDLE.get(chid, chid)
    try:
        from cryptography.fernet import Fernet
        key = base64.urlsafe_b64encode(hashlib.sha256((csec or "").encode()).digest())
        rt = json.loads(Fernet(key).decrypt(open(f, "rb").read()))["refresh_token"]
        tk = requests.post("https://oauth2.googleapis.com/token", data={"client_id": cid, "client_secret": csec,
             "refresh_token": rt, "grant_type": "refresh_token"}, timeout=30).json()
        if "access_token" not in tk:
            errors.append(f"youtube {handle}: {tk.get('error_description') or tk.get('error')}"); continue
        hd = {"authorization": "Bearer " + tk["access_token"]}
        chs = requests.get("https://www.googleapis.com/youtube/v3/channels", params={"part": "statistics,snippet", "mine": "true"},
                           headers=hd, timeout=30).json().get("items", [])
        st = chs[0]["statistics"] if chs else {}
        end = (dt.datetime.utcnow() - dt.timedelta(days=1)).date()
        win = {}
        for d in (7, 28, 90):
            start = end - dt.timedelta(days=d - 1)
            r = requests.get("https://youtubeanalytics.googleapis.com/v2/reports", params={"ids": "channel==MINE",
                 "startDate": start.isoformat(), "endDate": end.isoformat(), "metrics": "views"}, headers=hd, timeout=30).json()
            if "error" in r:
                errors.append(f"youtube {handle} {d}д: {r['error'].get('message','')[:120]}"); continue
            win[d] = int(r["rows"][0][0]) if r.get("rows") else 0
        notes = "; ".join(f"w{d} v={win[d]}" for d in (7, 90) if d in win)
        rows.append({"platform": "youtube", "handle": handle, "day": DAY, "followers": int(st.get("subscriberCount", 0)),
                     "posts": int(st.get("videoCount", 0)), "views": win.get(28), "notes": (notes + "; api").strip("; ")})
    except Exception as e:
        errors.append(f"youtube {handle}: {str(e)[:120]}")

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

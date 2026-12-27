"""Статистика соцсетей через официальные API (без браузера). v1 06.12.2026
Instagram Graph API: 4 аккаунта (подписчики, публикации, просмотры и охват за 7/30/90 дней).
Threads API: 3 аккаунта.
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

TH_ACCOUNTS = [("osnova_finance", "THREADS_TOKEN"), ("osnova_report", "THREADS_TOKEN_REPORT"),
               ("aleksandr_markets", "THREADS_TOKEN_AM")]

# Разница «профиль минус API» по Threads. Начальное значение 10.12.2026: профиль 785, API 777. Обновляется сама, когда страница профиля читается.
TH_OFFSET_FILE = "bank/logs/threads_offset.json"
try:
    TH_OFFSET = json.load(open(TH_OFFSET_FILE))
except Exception:
    TH_OFFSET = {"aleksandr_markets": 8}

def threads_public_followers(handle):
    """Подписчики с публичной страницы профиля Threads (как в приложении). None, если страница не отдалась."""
    import re
    ua = {"user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
          "accept-language": "en-US,en;q=0.9"}
    for host in ("www.threads.com", "www.threads.net"):
        try:
            t = requests.get(f"https://{host}/@{handle}", headers=ua, timeout=30).text
        except Exception:
            continue
        m = re.search(r'"follower_count"\s*:\s*(\d+)', t) or re.search(r'content="([\d.,]+)\s*([KkMm]?)\s+Followers', t)
        if not m:
            continue
        if len(m.groups()) == 1:
            return int(m.group(1))
        num, suf = m.group(1).replace(",", ""), m.group(2).lower()
        if suf:  # 1.2K округлено, точного числа нет
            continue
        try:
            return int(float(num))
        except ValueError:
            continue
    return None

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
    for days in (1, 7, 30, 90):  # 27.12.2026: добавлены сутки, Александру нужны просмотры за день, 7, 30 и 90 дней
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
    notes = "; ".join(f"w{d} v={res[d].get('views')}" for d in (1, 7, 90) if d in res)
    # 10.12.2026: API Threads отдаёт подписчиков меньше, чем профиль в приложении (по-видимому, без подписчиков из Fediverse).
    # Берём цифру с публичной страницы профиля; если страница не отдалась, API + последняя известная разница.
    pub = threads_public_followers(handle)
    if pub is not None:
        if fol is not None: TH_OFFSET[handle] = pub - fol
        fol, notes = pub, notes + "; профиль"
    elif fol is not None and TH_OFFSET.get(handle):
        fol, notes = fol + TH_OFFSET[handle], notes + f"; API+{TH_OFFSET[handle]}"
    rows.append({"platform": "threads", "handle": handle, "day": DAY, "followers": fol,
                 "views": res.get(30, {}).get("views"), "notes": (notes + "; api").strip("; ")})


# DEBUG_IG_WINDOW (временно, 27.12.2026): сверка окна Instagram с отчётом в приложении
try:
    _tok = os.environ.get("IG_TOKEN"); _uid = KNOWN_UID["aleksandr_markets"]
    _dxb0 = (NOW + 4 * 3600) // 86400 * 86400 - 4 * 3600   # сегодня 00:00 Дубай
    _utc0 = NOW // 86400 * 86400
    _pt0 = (NOW - 8 * 3600) // 86400 * 86400 + 8 * 3600      # последняя граница 08:00 UTC
    for name, until in (("now", NOW), ("dxb0", _dxb0), ("utc0", _utc0), ("pt0", _pt0), ("dxb0+1d", _dxb0 + 86400), ("pt0+1d", _pt0 + 86400)):
        for d in (30, 29, 31, 7):
            for metric in ("views", "reach"):
                r = get(f"{IG}/{_uid}/insights", metric=metric, period="day", metric_type="total_value",
                        since=until - d * 86400, until=until, access_token=_tok)
                v = next((x.get("total_value", {}).get("value") for x in r.get("data", [])), r.get("error", {}).get("message", "")[:80])
                print("DEBUGIG", name, d, metric, v)
except Exception as e:
    print("DEBUGIG error", e)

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

# YouTube собирает Apps Script Александра в таблицу «OSNOVA YouTube статистика» (Google Drive), в CRM её переносит облачная задача.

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
json.dump(TH_OFFSET, open(TH_OFFSET_FILE, "w"), ensure_ascii=False)
json.dump(out, open("bank/logs/social_stats.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False, indent=1))

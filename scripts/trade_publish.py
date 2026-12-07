"""OSNOVA Trade: публикация готовых роликов и каруселей в Instagram @osnovatrade по расписанию.

Ролики и слайды собраны заранее (scripts/trade_render.py, scripts/trade_build.py) и лежат в ветке trade-media.
Расписание: bank/trade_plan.json, состояние: bank/state_trade.json.
Один запуск = одна публикация: самая ранняя запись, время которой уже наступило и которая ещё не вышла.
Если запуски пропускались, очередь догоняет по одной записи за запуск (ничего не теряется).
YouTube @osnovatrade получает ролики из Instagram через Repurpose.io.

Секреты: IG_TOKEN (системный пользователь osnova-publisher; @osnovatrade назначен ему в бизнес-портфолио),
необязательно IG_USER_ID_TRADE. DRY_RUN=yes: только показать, что вышло бы.
"""
import datetime as dt
import json
import os
import sys
import tempfile
import time

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAN = os.path.join(ROOT, "bank", "trade_plan.json")
STATE = os.path.join(ROOT, "bank", "state_trade.json")
REPO = os.environ.get("GITHUB_REPOSITORY", "aleksandr-pm/osnova-finance-data")
RAW = f"https://raw.githubusercontent.com/{REPO}/trade-media/"
IG = "https://graph.facebook.com/v25.0"
BUSINESS_ID = "167573054295268"
IG_USERNAME = "osnovatrade"
DUBAI = dt.timezone(dt.timedelta(hours=4))


def log(*a):
    print(*a, flush=True)


def check(r, what):
    try:
        j = r.json()
    except Exception:  # noqa: BLE001
        j = {}
    if r.status_code >= 400 or "error" in j:
        raise RuntimeError(f"{what}: {r.status_code} {str(j)[:400]}")
    return j


def ig_uid(token):
    uid = os.environ.get("IG_USER_ID_TRADE", "")
    if uid:
        return uid
    for edge in ("owned_instagram_accounts", "instagram_accounts"):
        r = requests.get(f"{IG}/{BUSINESS_ID}/{edge}", params={"fields": "id,username", "access_token": token}, timeout=30)
        for a in r.json().get("data", []):
            if a.get("username") == IG_USERNAME:
                return a["id"]
    # запасной путь: business_discovery через основной аккаунт @osnova_finance
    r = requests.get(f"{IG}/17841410889815757", params={
        "fields": f"business_discovery.username({IG_USERNAME}){{id,username}}", "access_token": token}, timeout=30)
    bd = r.json().get("business_discovery") or {}
    if bd.get("id"):
        log(f"ID @{IG_USERNAME}: {bd['id']} (business_discovery)")
        return bd["id"]
    log(f"business_discovery: {str(r.json())[:300]}")
    raise RuntimeError(f"@{IG_USERNAME} не найден в бизнес-портфолио: назначьте его системному пользователю osnova-publisher")


def wait(token, cid, what):
    for _ in range(60):
        time.sleep(10)
        s = check(requests.get(f"{IG}/{cid}", params={"fields": "status_code,status", "access_token": token}, timeout=30), what)
        if s.get("status_code") == "FINISHED":
            return
        if s.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"{what}: обработка не прошла {s}")
    raise RuntimeError(f"{what}: не обработано за 10 минут")


def publish_reel(token, uid, path, cap):
    c = check(requests.post(f"{IG}/{uid}/media", data={
        "media_type": "REELS", "upload_type": "resumable", "caption": cap,
        "share_to_feed": "true", "thumb_offset": "1500", "access_token": token}, timeout=60), "контейнер Reels")
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        check(requests.post(f"https://rupload.facebook.com/ig-api-upload/{IG.rsplit('/', 1)[1]}/{c['id']}", data=f, headers={
            "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size),
            "Content-Type": "application/octet-stream"}, timeout=600), "загрузка видео")
    wait(token, c["id"], "Reels")
    return c["id"]


def publish_reel_url(token, uid, url, cap):
    """Запасной путь: Instagram сам скачивает ролик по ссылке."""
    c = check(requests.post(f"{IG}/{uid}/media", data={
        "media_type": "REELS", "video_url": url, "caption": cap,
        "share_to_feed": "true", "thumb_offset": "1500", "access_token": token}, timeout=60), "контейнер Reels (ссылка)")
    wait(token, c["id"], "Reels (ссылка)")
    return c["id"]


def publish_carousel(token, uid, urls, cap):
    kids = []
    for u in urls:
        k = check(requests.post(f"{IG}/{uid}/media", data={"image_url": u, "is_carousel_item": "true", "access_token": token},
                                timeout=60), "слайд")
        wait(token, k["id"], "слайд")
        kids.append(k["id"])
    c = check(requests.post(f"{IG}/{uid}/media", data={"media_type": "CAROUSEL", "children": ",".join(kids), "caption": cap,
                                                        "access_token": token}, timeout=60), "карусель")
    wait(token, c["id"], "карусель")
    return c["id"]


def upload_test():
    """Проверка загрузки без публикации: контейнер, загрузка, статус обработки."""
    token = os.environ["IG_TOKEN"]
    uid = ig_uid(token)
    me = requests.get(f"{IG}/{uid}", params={"fields": "username,account_type,media_count", "access_token": token}, timeout=30)
    log(f"Аккаунт: {me.text[:300]}")
    cap0 = json.load(open(PLAN, encoding="utf-8"))[0]["caption"]
    for m in ["clips/c00.mp4"]:
        try:
            cid = publish_reel_url(token, uid, RAW + m + f"?t={int(time.time())}", "test")
            log(f"{m} по ссылке: прошло, контейнер {cid} (не опубликован)")
        except RuntimeError as e:
            log(f"{m} по ссылке: {e}")
    for m, cap in [("co/inv_nvda_10y.mp4", "test")]:
        path = os.path.join(tempfile.mkdtemp(), "t.mp4")
        open(path, "wb").write(requests.get(RAW + m + f"?t={int(time.time())}", timeout=300).content)
        log(f"{m}: {os.path.getsize(path)} байт, подпись {len(cap)} знаков")
        try:
            cid = publish_reel(token, uid, path, cap)
            log(f"{m}: загрузка и обработка прошли, контейнер {cid} (не опубликован)")
        except RuntimeError as e:
            log(f"{m}: {e}")


def main():
    if os.environ.get("DRY_RUN", "").lower() == "test" or os.path.exists(os.path.join(ROOT, "bank", "trade_test")):
        upload_test()
        return 0
    dry = os.environ.get("DRY_RUN", "").lower() in ("yes", "1", "true")
    plan = json.load(open(PLAN, encoding="utf-8"))
    st = json.load(open(STATE, encoding="utf-8")) if os.path.exists(STATE) else {"posted": {}}
    now = dt.datetime.now(DUBAI)
    plan = [p for p in plan if not p.get("hold")]  # hold: ролик ещё пересобирается
    due = [p for p in plan if p["id"] not in st["posted"] and dt.datetime.fromisoformat(p["at"]) <= now]
    left = len([p for p in plan if p["id"] not in st["posted"]])
    if not due:
        log(f"Нечего публиковать сейчас. В очереди {left}.")
        return 0
    last = st.get("last_at")
    if last and (now - dt.datetime.fromisoformat(last)).total_seconds() < 40 * 60:
        log(f"Прошлая публикация в {last}, ждём 40 минут. Готово к выходу: {len(due)}")
        return 0
    item = min(due, key=lambda p: p["at"])
    log(f"Публикация {item['id']} ({item['kind']}, по плану {item['at']}), в очереди {left}\n---\n{item['caption']}\n---")
    if dry:
        log("dry-run: без публикации")
        return 0
    token = os.environ["IG_TOKEN"]
    uid = ig_uid(token)
    if item["kind"] == "reel":
        path = os.path.join(tempfile.mkdtemp(), "r.mp4")
        # ?t= обходит кэш raw.githubusercontent: после замены файла он отдавал старую версию
        with requests.get(RAW + item["media"][0] + f"?t={int(time.time())}", stream=True, timeout=300) as r:
            r.raise_for_status()
            with open(path, "wb") as f:
                for ch in r.iter_content(1 << 20):
                    f.write(ch)
        # 06.12: для @osnovatrade загрузка файлом (rupload) отклоняется, по ссылке проходит. Сначала ссылка.
        cid = None
        try:
            cid = publish_reel_url(token, uid, RAW + item["media"][0] + f"?t={int(time.time())}", item["caption"])
        except RuntimeError as e:
            log(f"По ссылке: {e}")
        for attempt in range(3 if not cid else 0):
            try:
                cid = publish_reel(token, uid, path, item["caption"])
                break
            except RuntimeError as e:
                log(f"Попытка {attempt + 1}: {e}")
                if attempt < 2:
                    time.sleep(90)
        if not cid:
            st["posted"][item["id"]] = "upload_failed"
            json.dump(st, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            log("Загрузка не прошла 3 раза, запись пропущена")
            return 1
    elif item["kind"] == "image":
        c = check(requests.post(f"{IG}/{uid}/media", data={"image_url": RAW + item["media"][0], "caption": item["caption"],
                                                            "access_token": token}, timeout=60), "пост")
        wait(token, c["id"], "пост")
        cid = c["id"]
    else:
        cid = publish_carousel(token, uid, [RAW + m for m in item["media"]], item["caption"])
    # публикация без повторов: после ошибки media_publish пост мог выйти (11.11 карусель вышла 5 раз)
    st["posted"][item["id"]] = "pending"
    try:
        pid = check(requests.post(f"{IG}/{uid}/media_publish", data={"creation_id": cid, "access_token": token}, timeout=60),
                    "публикация")["id"]
        st["posted"][item["id"]] = pid
        st["last_at"] = now.isoformat(timespec="minutes")
        log(f"Опубликовано: {pid}")
    except RuntimeError as e:
        st["posted"][item["id"]] = "error"
        log(f"Ошибка публикации, запись помечена и не повторяется: {e}")
    json.dump(st, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())

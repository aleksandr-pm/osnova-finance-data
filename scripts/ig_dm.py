"""Ссылка на Telegram в личные сообщения по слову в комментарии (20.12.2026).

Зритель пишет под роликом слово «таблица» (или «канал», «ссылка», «телеграм»), скрипт отправляет ему одно личное сообщение
со ссылкой на канал @osnovafin (Private Reply Instagram API: одно сообщение на комментарий, в течение 7 дней).
Работает для @osnova_finance и @osnovatrade. Запуск каждые 10 минут (workflow dm).

Нужно право токена IG_TOKEN: instagram_manage_comments (читать комментарии) и instagram_manage_messages (личные сообщения).
Пока прав нет, скрипт пишет причину в bank/logs/dm.txt и завершается без ошибки.
Когда первое сообщение ушло, создаётся bank/dm_on.txt: с этого момента reel.py добавляет призыв в подпись ролика.

Состояние bank/state_dm.json: replied (комментарий → время), by_media (публикация → число запросов).
Число запросов по ролику читает scripts/learn.py: это прямой сигнал «зритель хочет в Telegram».
"""
import datetime as dt
import json
import os
import re
import sys

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IG = "https://graph.facebook.com/v25.0"
STATE = os.path.join(ROOT, "bank", "state_dm.json")
LOG = os.path.join(ROOT, "bank", "logs", "dm.txt")
ON = os.path.join(ROOT, "bank", "dm_on.txt")
T = os.environ.get("IG_TOKEN", "")
DRY = os.environ.get("DRY_RUN", "no") == "yes"
ACCOUNTS = [("finance", os.environ.get("IG_USER_ID") or "17841410889815757"),
            ("trade", os.environ.get("IG_USER_ID_TRADE") or "17841472627156756")]
WORDS = re.compile(r"таблиц|канал|ссылк|телеграм|telegram|\bтг\b", re.I)
LINK = "https://osnova-finance-feed.maximenko-aleksander-p.workers.dev/go/rl"  # счётчик кликов, код rl
TEXT = ("Здравствуйте. Подпишитесь на OSNOVA Finance в Telegram: там полные таблицы к роликам и каждый день мировая "
        "макроэкономика, облигации и разборы компаний.\n{link}")
PUBLIC = "Отправили ссылку в личные сообщения. Если не видно, проверьте папку «Запросы»."
MEDIA_N = 20      # сколько последних публикаций проверять
MAX_SEND = 40     # не больше сообщений за запуск
out = []


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    out.append(s)


def get(path, **params):
    r = requests.get(f"{IG}/{path}", params=dict(params, access_token=T), timeout=30)
    return r.json()


def post(path, token=None, **data):
    r = requests.post(f"{IG}/{path}", data=dict(data, access_token=token or T), timeout=30)
    return r.json()


def err(j):
    e = j.get("error") if isinstance(j, dict) else None
    return f"{e.get('code')}/{e.get('error_subcode')}: {e.get('message')}"[:220] if e else ""


def page_of(uid):
    """Страница Facebook, к которой привязан аккаунт: запасной путь отправки (сообщения через Page)."""
    j = get("me/accounts", fields="id,access_token,instagram_business_account")
    for p in j.get("data", []):
        if (p.get("instagram_business_account") or {}).get("id") == uid:
            return p["id"], p.get("access_token")
    return None, None


def send(uid, comment_id, text):
    """Личное сообщение автору комментария. Сначала через аккаунт Instagram, затем через страницу Facebook."""
    body = dict(recipient=json.dumps({"comment_id": comment_id}), message=json.dumps({"text": text}))
    j = post(f"{uid}/messages", **body)
    if not err(j):
        return True, ""
    first = err(j)
    pid, ptoken = page_of(uid)
    if pid:
        j = post(f"{pid}/messages", token=ptoken, **body)
        if not err(j):
            return True, ""
        return False, f"{first} | страница: {err(j)}"
    perms = [x["permission"] for x in get("me/permissions").get("data", []) if x.get("status") == "granted"]
    pages = get("me/accounts", fields="id,name,instagram_business_account")
    return False, f"{first} | права токена: {', '.join(perms) or 'не прочитаны'} | страниц у токена: {len(pages.get('data', []))} {err(pages)}"


def table_for(media_id):
    """Таблица ролика для личного сообщения: заголовок и первые места. Лимит Instagram: 1 000 байт на сообщение,
    поэтому строк столько, сколько помещается; полная таблица лежит в канале (пост #рейтинг к каждому ролику)."""
    try:
        posted = json.load(open(os.path.join(ROOT, "bank", "state_reels.json"), encoding="utf-8"))["posted"]
        rid = next((p["id"] for p in posted if str(p.get("post")) == str(media_id)), None)
        if not rid:
            return ""
        for pre in ("cmp_", "race_", "rad_", "tbl_", "col_", "one_", "dyr_", "slp_"):
            rid = rid.removeprefix(pre)
        rec = None
        for fn in ("rankings.json", "rankings_markets.json", "rankings_stocks.json"):
            fp = os.path.join(ROOT, "bank", fn)
            if os.path.exists(fp):
                rec = rec or next((r for r in json.load(open(fp, encoding="utf-8")) if r["id"] == rid), None)
        if not rec or not rec.get("top"):
            return ""
        head = f"{rec['title']}, {rec['year']}"
        lines = [f"{i}. {x['name']}: {x['text']}" for i, x in enumerate(rec["top"][:10], 1)]
        return head + "\n" + "\n".join(lines)
    except Exception as e:  # noqa: BLE001
        log(f"таблица для {media_id} не собрана: {e!r}")
        return ""


def message(media_id):
    # 20.12 (просьба Александра): в сообщении прямой призыв подписаться, ссылка в конце отдельной строкой
    tail = ("Подпишитесь на OSNOVA Finance в Telegram: там полная таблица с источником и каждый день мировая "
            f"макроэкономика, облигации и разборы компаний.\n{LINK}")
    tb = table_for(media_id)
    if not tb:
        return TEXT.format(link=LINK)
    rows = tb.split("\n")
    while len(rows) > 1 and len(("\n".join(rows) + "\n\n" + tail).encode("utf-8")) > 980:
        rows.pop()
    return "\n".join(rows) + "\n\n" + tail


def main():
    if not T:
        log("IG_TOKEN не задан")
        return 0
    try:
        st = json.load(open(STATE, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        st = {"replied": {}, "by_media": {}, "failed": {}}
    now = dt.datetime.now(dt.timezone.utc)
    sent, fails = 0, False
    for name, uid in ACCOUNTS:
        m = get(f"{uid}/media", fields="id,timestamp,comments_count", limit=MEDIA_N)
        if err(m):
            log(f"{name}: публикации не прочитаны: {err(m)}")
            continue
        found = 0
        for media in m.get("data", []):
            if not media.get("comments_count"):
                continue
            c = get(f"{media['id']}/comments", fields="id,text,username,timestamp", limit=50)
            if err(c):
                log(f"{name}: комментарии не прочитаны (нужно право instagram_manage_comments): {err(c)}")
                break
            for cm in c.get("data", []):
                cid = cm["id"]
                if cid in st["replied"] or not WORDS.search(cm.get("text") or ""):
                    continue
                if fails or sent >= MAX_SEND:  # после первого отказа в этом запуске больше не пробуем: прав нет
                    continue
                age = now - dt.datetime.fromisoformat(cm["timestamp"].replace("+0000", "+00:00"))
                if age > dt.timedelta(days=6, hours=20):
                    continue
                found += 1
                if DRY:
                    log(f"{name}: отправил бы @{cm.get('username')}: «{(cm.get('text') or '')[:60]}»")
                    continue
                ok, why = send(uid, cid, message(media["id"]))
                if ok:
                    st["replied"][cid] = now.isoformat()
                    st["by_media"][media["id"]] = st["by_media"].get(media["id"], 0) + 1
                    sent += 1
                    log(f"{name}: ссылка отправлена @{cm.get('username')}")
                    r = post(f"{cid}/replies", message=PUBLIC)
                    if err(r):
                        log(f"{name}: ответ под комментарием не поставлен: {err(r)}")
                else:
                    fails = True
                    log(f"{name}: сообщение не ушло (нужно право instagram_manage_messages): {why}")
        log(f"{name}: новых запросов {found}")
    # старые записи не храним: личное сообщение возможно только 7 дней
    keep = (now - dt.timedelta(days=40)).isoformat()
    st["replied"] = {k: v for k, v in st["replied"].items() if v > keep}
    if sent and not os.path.exists(ON):
        open(ON, "w").write(now.isoformat())
        log("Первое сообщение ушло: призыв в подписи роликов включён (bank/dm_on.txt)")
    if not DRY:
        if sent or not os.path.exists(STATE):
            json.dump(st, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        if sent or any("не " in x for x in out) or not os.path.exists(LOG):  # лог обновляется только при событии, чтобы не плодить коммиты
            os.makedirs(os.path.dirname(LOG), exist_ok=True)
            body = "\n".join(out) + "\n"
            try:
                same = open(LOG, encoding="utf-8").read().split("\n", 1)[1] == body
            except Exception:  # noqa: BLE001
                same = False
            if sent or not same:  # одна и та же ошибка не переписывается каждые 10 минут
                open(LOG, "w", encoding="utf-8").write(f"{now:%Y-%m-%d %H:%M} UTC\n" + body)
    return 0


if __name__ == "__main__":
    sys.exit(main())

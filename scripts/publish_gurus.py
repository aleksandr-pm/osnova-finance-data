"""Портфели инвесторов в Threads (20.12.2026). Посты готовит scripts/build_gurus.py (bank/gurus.json).

python scripts/publish_gurus.py <аккаунт>   аккаунт: finance (@osnova_finance) или econ (новый аккаунт об экономике и компаниях)
Один пост за запуск, первым ответом ссылка на Telegram. Если токена аккаунта нет, запуск молча пропускается.
Состояние bank/state_gurus.json: аккаунт → опубликованные id. Секреты: THREADS_TOKEN (finance), THREADS_TOKEN_ECON (econ).
"""
import json
import os
import sys
import time

import requests

THREADS = "https://graph.threads.net/v1.0"
STATE = "bank/state_gurus.json"
DRY = os.environ.get("DRY_RUN") == "yes"
TOKEN = {"finance": "THREADS_TOKEN", "econ": "THREADS_TOKEN_ECON"}
LINK = {"finance": "https://t.me/+sUoaHcDSC5NjNTQ6",
        "econ": "https://osnova-finance-feed.maximenko-aleksander-p.workers.dev/go/x"}
REPLY = "Портфели фондов, сделки инсайдеров и разборы компаний каждый день в Telegram OSNOVA Finance: {}"


def check(r, what):
    if r.status_code != 200:
        raise RuntimeError(f"{what}: HTTP {r.status_code} {r.text[:300]}")
    return r.json()


def post(tok, text, reply_to=None):
    data = {"media_type": "TEXT", "text": text, "access_token": tok}
    if reply_to:
        data["reply_to_id"] = reply_to
    c = check(requests.post(f"{THREADS}/me/threads", data=data, timeout=60), "контейнер")
    time.sleep(10)
    return check(requests.post(f"{THREADS}/me/threads_publish", data={"creation_id": c["id"], "access_token": tok}, timeout=60), "публикация")["id"]


def main():
    acc = sys.argv[1] if len(sys.argv) > 1 else "finance"
    tok = os.environ.get(TOKEN[acc], "")
    if not tok and not DRY:
        print(f"{acc}: токена {TOKEN[acc]} нет, пропуск")
        return 0
    if not os.path.exists("bank/gurus.json"):
        print("bank/gurus.json ещё не собран")
        return 0
    posts = json.load(open("bank/gurus.json", encoding="utf-8"))["posts"]
    st = json.load(open(STATE, encoding="utf-8")) if os.path.exists(STATE) else {}
    done = st.setdefault(acc, [])
    todo = [p for p in posts if p["id"] not in done]
    if not todo:
        print(f"{acc}: все посты о портфелях вышли, новые появятся со свежими отчётами 13F")
        return 0
    p = todo[0]
    print(f"{acc}: {p['id']}, осталось после него {len(todo) - 1}\n{p['text']}")
    if DRY:
        return 0
    pid = post(tok, p["text"])
    with_link = len(done) % 2 == 0  # 20.12: ссылка на Telegram под каждым вторым постом
    done.append(p["id"])
    st.setdefault("log", []).append({"acc": acc, "id": p["id"], "post": pid, "t": time.strftime("%Y-%m-%d %H:%M"), "link": with_link})
    json.dump(st, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    try:
        if with_link:
            post(tok, REPLY.format(LINK[acc]), reply_to=pid)
    except Exception as e:  # noqa: BLE001  ссылка в ответе не должна ломать пост
        print("ответ со ссылкой не вышел:", e)
    print("опубликовано:", pid)
    return 0


if __name__ == "__main__":
    sys.exit(main())

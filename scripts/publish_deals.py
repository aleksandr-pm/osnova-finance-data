"""Сделки инвесторов в Threads @osnova_finance (27.12.2026). Посты и карточки готовит scripts/build_deals.py (bank/deals.json).

python scripts/publish_deals.py          один пост за запуск: карточка + текст, первым ответом ссылка на Telegram и оговорка про 13F
DRY_RUN=yes                              только показать, что выйдет
Состояние bank/state_deals.json. Секрет THREADS_TOKEN. Картинка берётся по raw-ссылке GitHub (репозиторий публичный).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from publish import post_threads, raw  # noqa: E402

SRC = "bank/deals.json"
PEOPLE = "bank/people.json"
STATE = "bank/state_deals.json"
DRY = os.environ.get("DRY_RUN") == "yes"
LINK = "https://t.me/+sUoaHcDSC5NjNTQ6"  # пригласительная ссылка Telegram для Threads @osnova_finance (код th)
REPLY = ("Сделки инсайдеров и новости рынков каждый день в Telegram OSNOVA Finance: {}\n\n"
         "Отчёт 13F показывает только бумаги на биржах США и выходит с задержкой до 45 дней. "
         "Не индивидуальная инвестиционная рекомендация.")


def main():
    if not os.path.exists(SRC):
        print("bank/deals.json ещё не собран")
        return 0
    posts = json.load(open(SRC, encoding="utf-8"))["posts"]
    st = json.load(open(STATE, encoding="utf-8")) if os.path.exists(STATE) else {"done": [], "log": []}
    todo = [p for p in posts if p["id"] not in st["done"]]
    # 27.12: посты о людях (bank/people.json) идут каждым третьим, пока не кончатся
    if os.path.exists(PEOPLE):
        ppl = [p for p in json.load(open(PEOPLE, encoding="utf-8"))["posts"] if p["id"] not in st["done"]]
        if ppl and (len(st["done"]) % 3 == 2 or not todo):
            todo = [ppl[0]] + todo
        if ppl and todo and todo[0]["kind"] != "people":
            print(f"в очереди людей: {len(ppl)}")
    if not todo:
        print("все сделки вышли, новые появятся со свежими отчётами 13F")
        return 0
    if len(todo) <= 8:
        print(f"ВНИМАНИЕ: в очереди осталось {len(todo)} постов")
    p = todo[0]
    img = raw(p["card"])
    print(f"{p['id']}, осталось после него {len(todo) - 1}\n{img}\n{p['text']}")
    if DRY:
        return 0
    tok = os.environ.get("THREADS_TOKEN", "")
    if not tok:
        print("нет THREADS_TOKEN")
        return 1
    pid = post_threads(tok, p["text"], [img])
    st["done"].append(p["id"])
    st["log"].append({"id": p["id"], "kind": p["kind"], "post": pid, "t": time.strftime("%Y-%m-%d %H:%M"), "link": True, "img": True})
    json.dump(st, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    try:
        post_threads(tok, p["reply"].format(link=LINK) if p.get("reply") else REPLY.format(LINK), [], reply_to=pid)
    except Exception as e:  # noqa: BLE001  ссылка в ответе не должна ломать пост
        print("ответ со ссылкой не вышел:", e)
    print("опубликовано:", pid)
    return 0


if __name__ == "__main__":
    sys.exit(main())

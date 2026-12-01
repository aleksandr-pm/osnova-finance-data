"""Сводка из Telegram-канала в Threads (01.12.2026).

Соцсети должны показывать то, что человек получит в Telegram. Утром пост «Главное за ночь» из @osnovafin
уходит в Threads @osnova_finance, вечером «Главное за день» в @osnova_report. Первым ответом ссылка-приглашение
со своим кодом. Текст берётся с открытой страницы канала (scripts/tg_dump.py), ключ Telegram не нужен.

  python scripts/threads_digest.py morning    @osnova_finance, секрет THREADS_TOKEN
  python scripts/threads_digest.py evening    @osnova_report, секрет THREADS_TOKEN_REPORT
"""
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from publish import post_threads  # noqa: E402
from tg_dump import dump  # noqa: E402

STATE = "bank/state_digest.json"
MON = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]
MODES = {
    "morning": dict(mark="☀️ Главное за ночь", head="Главное на рынках за ночь", env="THREADS_TOKEN",
                    link="https://t.me/+sUoaHcDSC5NjNTQ6"),
    "evening": dict(mark="🌙 Главное за день", head="Главное на рынках за день", env="THREADS_TOKEN_REPORT",
                    link="https://t.me/+pfrKty7hzGM0OTli"),
}
REPLY = "Такая сводка каждое утро и вечер, между ними новости рынков без повторов. Telegram: {}"


def build(mode, now=None):
    """(текст поста, id поста в Telegram) или (None, причина)."""
    m = MODES[mode]
    now = now or dt.datetime.now(dt.timezone.utc)
    for p in reversed(dump(4)):
        if not p["text"].startswith(m["mark"]):
            continue
        age = now - dt.datetime.fromisoformat(p["t"]).replace(tzinfo=dt.timezone.utc)
        if age > dt.timedelta(hours=5):
            return None, f"сводка старше 5 часов ({p['t']})"
        bullets = [l.lstrip("• ").strip() for l in p["text"].split("\n") if l.strip().startswith("•")]
        if len(bullets) < 3:
            return None, "в сводке меньше 3 строк"
        d = now + dt.timedelta(hours=4)
        text = f"{m['head']}, {d.day} {MON[d.month - 1]}:"
        for b in bullets:  # Threads: до 500 знаков
            if len(text) + len(b) + 4 > 495:
                break
            text += "\n\n• " + b
        return text, p["id"]
    return None, "сводка не найдена"


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "morning"
    dry = os.environ.get("DRY_RUN") == "yes"
    st = json.load(open(STATE)) if os.path.exists(STATE) else {"done": []}
    text, ref = build(mode)
    if not text:
        print("пропуск:", ref)
        return 0
    key = f"{mode}-{ref}"
    print(text, "\n---")
    if key in st["done"]:
        print("уже публиковали:", key)
        return 0
    if dry:
        return 0
    m = MODES[mode]
    tok = os.environ[m["env"]]
    pid = post_threads(tok, text, [])
    st["done"] = (st["done"] + [key])[-60:]
    json.dump(st, open(STATE, "w"), ensure_ascii=False, indent=1)  # состояние сразу: повтор поста хуже, чем пост без ссылки
    try:
        print("ответ со ссылкой:", post_threads(tok, REPLY.format(m["link"]), [], reply_to=pid))
    except Exception as e:  # noqa: BLE001
        print("ответ со ссылкой не вышел:", e)
    print("опубликовано:", pid)
    return 0


if __name__ == "__main__":
    sys.exit(main())

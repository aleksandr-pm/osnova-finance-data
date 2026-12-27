"""Посты о покупках директоров для Threads @osnova_finance (27.12.2026). Данные: bank/insiders_raw.json (scripts/build_insiders.py, SEC Form 4).

Пишет bank/insider_posts.json и карточки bank/cards_insiders/<id>.jpg. В публикатор НЕ подключён: первые посты утверждает Александр.
В пост попадает только компания, для которой в ISSUERS есть строка «что это за компания» (пишется вручную):
аудитория не знает американские компании по названию, без пояснения пост не выходит.
Берём людей, а не фонды (кроме тех, что названы в ISSUERS явно). Недвижимость и каннабис не берём.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_deals import card, date_ru  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "bank", "insiders_raw.json")
OUT = os.path.join(ROOT, "bank", "insider_posts.json")
# тикер → (как назвать компанию, что это за компания, {CIK покупателя или "*": (кто это, должность по-русски)})
ISSUERS = {
    "TEAM": ("Atlassian", "Atlassian делает Jira и Trello, программы для командной работы. Ими пользуются сотни тысяч компаний.",
             {"*": ("Майк Кэннон-Брукс, сооснователь и глава Atlassian", "глава компании")}),
    "DAL": ("Delta Air Lines", "Delta, одна из трёх крупнейших авиакомпаний США.",
            {"*": ("Berkshire Hathaway, холдинг Уоррена Баффета. С 2026 года им руководит Грег Абель", "крупный акционер")}),
    "MTDR": ("Matador Resources", "Matador Resources добывает нефть и газ в Техасе и Нью-Мексико.", {}),
    "BORR": ("Borr Drilling", "Borr Drilling сдаёт в аренду морские буровые установки нефтяным компаниям.", {}),
    "LOGC": ("ContextLogic", "ContextLogic, бывший владелец маркетплейса Wish. Сам маркетплейс продан в 2024 году.", {}),
}
ROLE = {"chief executive officer": "глава компании", "ceo": "глава компании", "chairman and ceo": "председатель совета и глава компании",
        "chief financial officer": "финансовый директор", "chief operating officer": "операционный директор", "director": "член совета директоров",
        "10% owner": "крупный акционер", "president": "президент"}


def money(v):
    """Суммы от тысяч до миллиардов: у директоров покупки бывают мелкими."""
    a = abs(v)
    if a >= 1e9:
        return f"${a / 1e9:.1f} млрд".replace(".0 ", " ").replace(".", ",")
    if a >= 1e7:
        return f"${a / 1e6:.0f} млн"
    if a >= 1e6:
        return f"${a / 1e6:.1f} млн".replace(".0 ", " ").replace(".", ",")
    return f"${a / 1e3:.0f} тыс."


def days_ru(n):
    return f"{n} торговых дня" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else f"{n} торговый день" if n % 10 == 1 and n % 100 != 11 else f"{n} торговых дней"


def brole(b):
    return role_ru(b["title"] or ("director" if b["director"] else "10% owner" if b["ten"] else ""))


def role_ru(r):
    k = r.lower().split(",")[0].strip()
    return ROLE.get(k, ROLE.get(r.lower(), "руководитель компании"))


def person(n):
    """«Foran Joseph Wm» → «Joseph Foran»: в отчётах SEC фамилия идёт первой."""
    p = n.replace(",", "").split()
    return f"{p[1].capitalize()} {p[0].capitalize()}" if len(p) >= 2 else n


def main():
    raw = json.load(open(RAW, encoding="utf-8"))
    seen, buys = set(), []
    for b in raw["buys"]:
        k = (b["file"], b["date"], b["shares"], b["price"])
        if k not in seen and b["ticker"] in ISSUERS:
            seen.add(k)
            buys.append(b)
    posts = []
    for t, (name, what, who) in ISSUERS.items():
        lst = [b for b in buys if b["ticker"] == t]
        if not lst:
            continue
        people = {}
        for b in lst:
            people.setdefault(b["owner_cik"], []).append(b)
        total = sum(b["value"] for b in lst)
        first, last = min(b["date"] for b in lst), max(b["date"] for b in lst)
        src = f"Источник: SEC, отчёты Form 4 за {date_ru(first).rsplit(' ', 1)[0]} - {date_ru(last)}"
        top = max(people.values(), key=lambda v: sum(b["value"] for b in v))
        days = {}
        for b in top:
            days[b["date"]] = days.get(b["date"], 0) + b["value"]
        tsum = sum(days.values())
        if len(people) >= 3:  # кластер: покупают сразу несколько руководителей
            head = f"{name}: акции своей компании купили сразу {len(people)} руководителей, всего на {money(total)}."
            rows = sorted(((person(v[0]["owner"]), sum(b["value"] for b in v), brole(v[0]))
                           for v in people.values()), key=lambda r: -r[1])[:5]
            body = "\n".join(f"• {n}, {r}: {money(v)}" for n, v, r in rows[:4])
            hook = [(f"{name}: акции купили", False), (f"{len(people)} руководителей", True)]
            sub = f"Покупки с {date_ru(first).rsplit(' ', 1)[0]} по {date_ru(last)} · всего {money(total)}"
            kind = "cluster"
        else:  # серия: один человек покупает много дней подряд
            w, r = who.get("*", (person(top[0]["owner"]), brole(top[0])))
            dd = sorted(days)
            head = (f"{name}: {r} покупает акции {days_ru(len(dd))} подряд, уже на {money(tsum)}." if len(dd) >= 5
                    else f"{name}: {r} купил акций на {money(tsum)} за {days_ru(len(dd))}." if len(dd) >= 3
                    else f"{name}: {r} купил акций на {money(tsum)} за {len(dd)} дня.")
            mx = max(days, key=days.get)
            body = f"Покупки с {date_ru(dd[0]).rsplit(' ', 1)[0].split()[0] if dd[0][:7] == dd[-1][:7] else date_ru(dd[0]).rsplit(' ', 1)[0]} по {date_ru(dd[-1])}.\nСамый крупный день: {date_ru(mx).rsplit(' ', 1)[0]}, {money(days[mx])}.\n\nКто покупает: {w}."
            rows = [(date_ru(d).rsplit(" ", 1)[0], days[d], "") for d in sorted(days, key=days.get, reverse=True)[:5]]
            rows.sort(key=lambda x: dd.index(next(d for d in dd if date_ru(d).rsplit(" ", 1)[0] == x[0])))
            hook = [(f"{name}: {r} покупает акции", False), (f"{days_ru(len(dd)).replace('торговых ', '').replace('торговый ', '')}, {money(tsum)}", True)] if len(dd) >= 5 else \
                   [(f"{name}: {r} купил акций", False), (f"на {money(tsum)}", True)]
            sub = f"Покупки на открытом рынке · {date_ru(dd[0]).rsplit(' ', 1)[0]} - {date_ru(dd[-1])}"
            kind = "series"
        pid = f"ins_{kind}_{t.lower()}_{last}"
        text = head + "\n" + body + "\n\nЧто это за компания: " + what + f"\n\nSEC, отчёты Form 4 по {date_ru(last)}."
        posts.append({"id": pid, "kind": "insider", "fund": "", "known": True, "text": text,
                      "card": card(pid, hook, sub, rows, src, label="ПОКУПКИ ДИРЕКТОРОВ", lead=rows[0][0] if kind == "cluster" else None, folder="cards_insiders"),
                      "reply": "Сделки инсайдеров и новости рынков каждый день в Telegram OSNOVA Finance: {link}\n\n" + src
                               + ". Покупка акций руководителем не говорит о будущей цене. Не индивидуальная инвестиционная рекомендация.",
                      "link": ""})
    bad = [p["id"] for p in posts if len(p["text"]) > 500]
    json.dump({"built": time.strftime("%Y-%m-%d"), "posts": posts}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for p in posts:
        print("---", p["id"], len(p["text"]), "\n" + p["text"])
    print("постов:", len(posts), "длиннее 500:", bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

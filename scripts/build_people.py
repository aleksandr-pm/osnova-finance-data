"""Посты о людях для Threads @osnova_finance (27.12.2026): богатейшие люди бывшего СССР и мира.

Читает bank/rankings_markets.json (Forbes Real-Time Billionaires, его собирает scripts/build_markets.py), сети не требует.
Пишет bank/people.json и карточки bank/cards_people/<id>.jpg. Публикует их scripts/publish_deals.py вперемешку со сделками.
Числа из Forbes, строка «Кто это» написана вручную: только устойчивые факты (что основал, чем владеет).
Без политики: чиновники, сенаторы и члены семей глав государств не берутся.
Тимур Турлов (Freedom Holding) не берётся: Александр работает во Freedom, решение за ним.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_deals import card, money  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "bank", "people.json")
# имя как в банке Forbes → (как назвать, первая строка-крючок с местом для суммы, кто это)
PEOPLE = {
    "Алексей Мордашов с семьёй": ("Алексей Мордашов", "Самый богатый человек бывшего СССР: {m}.", "Алексей Мордашов с семьёй, основной владелец «Северстали», одной из крупнейших сталелитейных компаний России."),
    "Яан Таллинн": ("Яан Таллинн", "Второй по богатству человек бывшего СССР живёт не в России: {m}.", "Яан Таллинн из Эстонии, один из создателей Skype. Позже стал инвестором в технологические компании."),
    "Владимир Потанин": ("Владимир Потанин", "«Норильский никель»: его главный владелец стоит {m}.", "Владимир Потанин, президент и крупнейший акционер «Норникеля», крупнейшего в мире производителя палладия и никеля высокого сорта."),
    "Вагит Алекперов": ("Вагит Алекперов", "«Лукойл»: состояние его основателя {m}.", "Вагит Алекперов родился в Баку, создал «Лукойл» в 1991 году и остаётся его крупнейшим акционером."),
    "Леонид Михельсон с семьёй": ("Леонид Михельсон", "Газ и нефтехимия: {m} у владельца «Новатэка».", "Леонид Михельсон с семьёй, основной владелец «Новатэка» и совладелец «Сибура»."),
    "Владимир Лисин": ("Владимир Лисин", "Сталь: {m} у владельца НЛМК.", "Владимир Лисин начинал подручным сталевара, сейчас владеет Новолипецким металлургическим комбинатом."),
    "Андрей Мельниченко с семьёй": ("Андрей Мельниченко", "Удобрения и уголь: {m}.", "Андрей Мельниченко, основатель «Еврохима» и угольной компании СУЭК."),
    "Михаил Фридман": ("Михаил Фридман", "«Альфа-Групп»: состояние её сооснователя {m}.", "Михаил Фридман родился во Львове, сооснователь «Альфа-Групп»: банк, розница, телеком."),
    "Алишер Усманов": ("Алишер Усманов", "Родился в Узбекистане, сейчас его состояние {m}.", "Алишер Усманов родился в Чусте, Узбекистан. Основной владелец «Металлоинвеста»."),
    "Вячеслав Ким": ("Вячеслав Ким", "Kaspi.kz: состояние его сооснователя {m}.", "Вячеслав Ким, сооснователь и председатель совета директоров Kaspi.kz, главного финансового приложения Казахстана."),
    "Владимир Ким": ("Владимир Ким", "Медь Казахстана: {m}.", "Владимир Ким, основной владелец KAZ Minerals, крупного производителя меди в Казахстане."),
    "Булат Утемуратов": ("Булат Утемуратов", "Банк, медь и отели в Казахстане: {m}.", "Булат Утемуратов, владелец ForteBank и инвестиционной группы Verny Capital."),
    "Сергей Брин": ("Сергей Брин", "Родился в Москве, создал Google: {m}.", "Сергей Брин родился в Москве в 1973 году, в шесть лет уехал с семьёй в США. В 1998 году вместе с Ларри Пейджем основал Google."),
    "Илон Маск": ("Илон Маск", "Состояние Илона Маска: {m}.", "Илон Маск, глава Tesla и SpaceX."),
}
LISTS = ["bil_region_exussr", "bil_country_ru", "bil_country_kz", "bil_world"]


def main():
    bank = {r["id"]: r for r in json.load(open(os.path.join(ROOT, "bank", "rankings_markets.json"), encoding="utf-8"))}
    posts, seen = [], set()
    for lid in LISTS:
        r = bank.get(lid)
        if not r:
            continue
        top = r["top"]
        where = {"bil_region_exussr": "в бывшем СССР", "bil_country_ru": "в России", "bil_country_kz": "в Казахстане", "bil_world": "в мире"}[lid]
        src = f"Источник: Forbes Real-Time Billionaires {r['note']}"
        for t in top:
            if t["name"] not in PEOPLE or t["name"] in seen:
                continue
            seen.add(t["name"])
            nm, hook, bio = PEOPLE[t["name"]]
            head = hook.format(m=money(t["value"]))
            place = f"№{t['rank']} {where} по оценке Forbes {r['note']}."
            # в список рядом берём только тех, о ком пишем сами (без политики и без Турлова); места настоящие
            near = [x for x in top if x["name"] in PEOPLE and (abs(x["rank"] - t["rank"]) <= 3 or x["rank"] <= 3)][:5]
            if lid == "bil_world":  # мировой список целиком: там нет тех, кого мы обходим
                near = [x for x in top if x["rank"] <= 3 or abs(x["rank"] - t["rank"]) <= 1][:5]
            lines = [f"{x['rank']}. {PEOPLE.get(x['name'], (x['name'].replace(' с семьёй', ''),))[0]}: {money(x['value'])}" for x in near]
            extra = ""
            if nm == "Илон Маск":
                s3 = sum(x["value"] for x in top[1:4])
                if t["value"] > s3:
                    extra = f"\nЭто больше, чем у трёх следующих в списке вместе: {money(s3)}."
            pid = "people_" + lid.split("_")[-1] + "_" + str(t["rank"])
            text = head + extra + "\n\nКто это: " + bio + "\n\n" + place + "\n" + "\n".join(lines)
            if len(text) > 500:
                text = head + extra + "\n\nКто это: " + bio + "\n\n" + place
            posts.append({"id": pid, "kind": "people", "fund": "", "known": True, "text": text,
                          "card": card(pid, [(nm + ":", False), (money(t["value"]), True)], f"№{t['rank']} {where} · Forbes, {r['note']}",
                                       [(PEOPLE.get(x["name"], (x["name"].replace(" с семьёй", ""),))[0], x["value"], "") for x in near], src,
                                       label="ЛЮДИ И ДЕНЬГИ", lead=nm, folder="cards_people"),
                          "reply": "Рынки, компании и деньги каждый день в Telegram OSNOVA Finance: {link}\n\n" + src + ". Оценка состояния меняется каждый день.",
                          "link": ""})
    bad = [p["id"] for p in posts if len(p["text"]) > 500]
    if bad:
        print("длиннее 500 знаков:", bad)
        return 1
    # порядок: сначала самые цепляющие для аудитории из СНГ
    first = ["Сергей Брин", "Яан Таллинн", "Алишер Усманов", "Вячеслав Ким", "Илон Маск", "Алексей Мордашов"]
    key = lambda p: next((i for i, n in enumerate(first) if p["text"].find(n) >= 0), 99)  # noqa: E731
    posts.sort(key=key)
    json.dump({"built": time.strftime("%Y-%m-%d"), "posts": posts}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for p in posts:
        print("---", p["id"], len(p["text"]), "\n" + p["text"])
    print("постов:", len(posts))
    return 0


if __name__ == "__main__":
    sys.exit(main())

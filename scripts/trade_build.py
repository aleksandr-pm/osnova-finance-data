"""OSNOVA Trade: сборка очереди на месяц (запускает Claude у себя, не GitHub Actions).

python scripts/trade_build.py <папка клипов> <папка расшифровок> <рабочая копия ветки trade-media>
Пишет ролики и слайды в ветку, план в bank/trade_plan.json.

Сетка (время Дубая): 6-10.12 три клипа в день (10:15, 15:15, 20:15), с 11.12 два (10:15, 20:15);
каждый день в 17:45 компания США: через день ролик «Если бы вы вложили $10 000» и карусель.
Клипы чередуются по спикерам (группы ниже), подряд один спикер не идёт.
В каждом клипе около половины времени вставки: стоковое видео Pixabay (ветка trade-media/broll) и графические карточки.
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trade_render  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAN = os.path.join(ROOT, "bank", "trade_plan.json")
# анимированные схемы и графики по смыслу каждого клипа (пишет Claude по расшифровке)
BMAP = json.load(open(os.path.join(ROOT, "bank", "trade_broll_map.json"), encoding="utf-8"))


def broll_for(idx):
    """Вставки клипа: файлы его тем по очереди (тема 1, тема 2, ...), без повторов."""
    lists = [BMAP["groups"][g] for g in BMAP["clips"].get(str(idx), ["MARKET", "MONEY"])]
    out, i = [], 0
    while any(i < len(x) for x in lists):
        out += [x[i] for x in lists if i < len(x) and x[i] not in out]
        i += 1
    return out


GRAPHICS = json.load(open(os.path.join(ROOT, "bank", "trade_graphics.json"), encoding="utf-8"))
MUSIC = sorted(os.path.join(ROOT, "assets", "music", f) for f in os.listdir(os.path.join(ROOT, "assets", "music")))

# спикер по индексу клипа в списке (по кадрам); 43 не используется: та же фраза, что в 53
GROUPS = {
    "A": [0, 1, 2, 5, 10, 13, 16, 20, 22, 30, 33, 34, 35, 37, 40, 41, 44, 46, 48, 49, 53, 54],
    "B": [3, 4, 6, 7, 11, 14, 17, 23, 26, 28, 32, 50, 52, 55, 56],
    "C": [15, 19, 21, 24, 25, 29, 31, 36, 45, 57],
    "D": [18, 27, 38, 42, 47, 51],
    "E": [8, 9, 12, 39],
}
CO_REELS = ["nvda", "tsla", "meta", "aapl", "nflx", "amzn", "msft", "lly", "googl", "cost", "intc", "nke", "ba"]
CO_CAROUSELS = ["brkb", "ko", "mcd", "v", "dis", "pfe", "sp500tr", "qqq", "urth", "gcf", "tlt", "eem", "sif"]
QUESTIONS = ["Согласны с ним?", "А вы как думаете?", "Какой вывод для себя сделали?", "Было у вас так?",
             "Что бы вы сделали на его месте?", "С чем не согласны?", "Какую ошибку вы бы назвали главной?"]
CTA = "Новости рынков США 24/7, сделки инсайдеров и разборы компаний в Telegram @osnovafin. Ссылка в профиле."
TAGS_CLIP = "#трейдинг #инвестиции #фондовыйрынок #финансы #акции #трейдер #деньги"


FIX = {"Бергши": "Беркшир", "Бёркша": "Беркшира", "Бергшир": "Беркшир", "Уорн": "Уоррен", "Бенегрема": "Бена Грэма",
       "Амахе": "Омахе", "Медельан": "Medallion", "поршивого": "паршивого", "Уэлчей": "Уэлч", "Изусловно": "Безусловно",
       "Пасность": "Опасность", "Вист,": "", "Рит,": ""}


def fix_tr(tr):
    for s in tr["segs"]:
        for a, b in FIX.items():
            s["t"] = s["t"].replace(a, b)
        for w in s.get("w", []):
            for a, b in FIX.items():
                w[2] = w[2].replace(a, b)
    return tr


def hook_of(name):
    s = os.path.splitext(name)[0].replace("_ ", ": ")
    if s.endswith("_"):
        s = s[:-1] + "?"
    return s.replace("_", ":").replace(" — ", ", ").replace("—", ",")


def quote_of(tr):
    text = " ".join(s["t"] for s in tr["segs"]).strip()
    m = re.match(r"(.{40,170}?[.?])\s", text + " ")
    q = (m.group(1) if m else text[:150].rsplit(" ", 1)[0] + "…").replace("—", ",").replace("!", ".")
    return q


def order():
    """Равномерное чередование: каждый спикер распределён по всей очереди."""
    keyed = []
    for g, idx in GROUPS.items():
        n = len(idx)
        keyed += [((i + 0.5) / n, g, x) for i, x in enumerate(idx)]
    keyed.sort()
    seq = [x for _, _, x in keyed]
    gof = {x: g for g, v in GROUPS.items() for x in v}
    for i in range(1, len(seq) - 1):  # соседи одного спикера: меняем со следующим
        if gof[seq[i]] == gof[seq[i - 1]]:
            seq[i], seq[i + 1] = seq[i + 1], seq[i]
    return seq


def slots():
    res = []
    for d in range(6, 32):
        day = dt.date(2026, 12, d)
        times = ["10:15", "15:15", "20:15"] if d <= 10 else ["10:15", "20:15"]
        res += [(day, t) for t in times]
    return res


def at(day, t):
    return f"{day.isoformat()}T{t}:00+04:00"


def main():
    clips_dir, tr_dir, media = sys.argv[1:4]
    files = [fix_tr(json.load(open(os.path.join(tr_dir, f)))) for f in sorted(os.listdir(tr_dir)) if f.endswith(".json")]
    os.makedirs(os.path.join(media, "clips"), exist_ok=True)
    plan = []
    for k, ((day, t), idx) in enumerate(zip(slots(), order())):
        tr = files[idx]
        name = tr["file"]
        hook = hook_of(name)
        out = os.path.join(media, "clips", f"c{idx:02d}.mp4")
        if not os.path.exists(out):
            trade_render.render(os.path.join(clips_dir, name), tr, hook, out, MUSIC[k % len(MUSIC)],
                                os.path.join(media, "broll"), seed=0, specs=GRAPHICS.get(str(idx)),
                                broll_files=broll_for(idx))
            print(k, idx, hook, flush=True)
        cap = "\n\n".join([hook, f"«{quote_of(tr)}»", QUESTIONS[k % len(QUESTIONS)], CTA,
                           "Не индивидуальная инвестиционная рекомендация.", TAGS_CLIP])
        plan.append({"id": f"clip_{idx:02d}", "at": at(day, t), "kind": "reel", "media": [f"clips/c{idx:02d}.mp4"],
                     "caption": cap, "source": name})
    # компании США
    import reel
    import invest_carousel as ic
    inv = {x["id"]: x for x in reel.load_invest()}
    os.makedirs(os.path.join(media, "co"), exist_ok=True)
    ri = ci = 0
    for d in range(6, 32):
        day = dt.date(2026, 12, d)
        if d % 2 == 0:
            iid = f"inv_{CO_REELS[ri]}_10y"
            ri += 1
            out = os.path.join(media, "co", f"{iid}.mp4")
            if not os.path.exists(out):
                subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "reel.py"), "--id", iid, "--dry-run", "--out", out],
                               check=True, capture_output=True)
            r = inv[iid]
            cap = "\n\n".join([r["hook_text"].replace("\xa0", " ") + ".", f"Это рост {r['growth']} за {r['years']} лет.".replace("\xa0", " "),
                               "А сколько было бы у вас? Пишите в комментариях.", CTA,
                               "Цены с учётом дивидендов, без налогов и комиссий. Источник: Yahoo Finance. "
                               "Прошлая доходность не гарантирует будущую. Не индивидуальная инвестиционная рекомендация.",
                               "#инвестиции #акции #фондовыйрынок #сложныйпроцент #трейдинг"])
            plan.append({"id": f"co_{iid}", "at": at(day, "17:45"), "kind": "reel", "media": [f"co/{iid}.mp4"], "caption": cap})
        else:
            iid = f"inv_{CO_CAROUSELS[ci]}_5y"
            ci += 1
            r = inv[iid]
            d_out = os.path.join(media, "co", iid)
            paths = ic.render(r, d_out) if not os.path.isdir(d_out) else sorted(
                os.path.join(d_out, f) for f in os.listdir(d_out))
            cap = ic.caption(r).replace(reel.CTA_TEXT.replace(", там же полная таблица этого выпуска", ""), CTA)
            plan.append({"id": f"co_{iid}", "at": at(day, "17:45"), "kind": "carousel",
                         "media": [os.path.relpath(p, media) for p in paths], "caption": cap})
    plan.sort(key=lambda p: p["at"])
    json.dump(plan, open(PLAN, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"План: {len(plan)} записей, до {plan[-1]['at']}")


if __name__ == "__main__":
    main()

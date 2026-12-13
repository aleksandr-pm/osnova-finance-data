"""Озвучка роликов через ElevenLabs (13.12.2026).

Текст диктора собирает код из данных банка: числа переводятся в слова до отправки, ИИ в числах не участвует.
Каждая реплика кешируется в assets/voice/<id>/ (manifest.json: текст → файл), повторная сборка денег не тратит.

Секрет ELEVENLABS_API_KEY. Голос: assets/voice/voice_id.txt (id голоса из библиотеки ElevenLabs).
VOICE_FAKE=1: вместо синтеза тон нужной длины (проверка монтажа без ключа).
"""
import hashlib
import json
import os
import re
import subprocess
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VDIR = os.path.join(ROOT, "assets", "voice")
MODEL = "eleven_multilingual_v2"

# ---------- числа словами ----------
ONES_M = ["ноль", "один", "два", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять", "десять", "одиннадцать",
          "двенадцать", "тринадцать", "четырнадцать", "пятнадцать", "шестнадцать", "семнадцать", "восемнадцать", "девятнадцать"]
TENS = ["", "", "двадцать", "тридцать", "сорок", "пятьдесят", "шестьдесят", "семьдесят", "восемьдесят", "девяносто"]
HUND = ["", "сто", "двести", "триста", "четыреста", "пятьсот", "шестьсот", "семьсот", "восемьсот", "девятьсот"]
FEM = {"один": "одна", "два": "две"}
NEU = {"один": "одно"}
ORD_N = {1: "первое", 2: "второе", 3: "третье", 4: "четвёртое", 5: "пятое", 6: "шестое", 7: "седьмое", 8: "восьмое", 9: "девятое",
         10: "десятое", 11: "одиннадцатое", 12: "двенадцатое", 13: "тринадцатое", 14: "четырнадцатое", 15: "пятнадцатое",
         16: "шестнадцатое", 17: "семнадцатое", 18: "восемнадцатое", 19: "девятнадцатое", 20: "двадцатое", 30: "тридцатое",
         40: "сороковое", 50: "пятидесятое", 60: "шестидесятое", 70: "семидесятое", 80: "восьмидесятое", 90: "девяностое",
         100: "сотое", 200: "двухсотое"}


def plural(n, one, few, many):
    n = abs(int(n)) % 100
    if 11 <= n <= 14:
        return many
    return one if n % 10 == 1 else few if 2 <= n % 10 <= 4 else many


def _lt1000(n, gender="m"):
    w = [HUND[n // 100]] if n >= 100 else []
    n %= 100
    if n >= 20:
        w.append(TENS[n // 10])
        n %= 10
        if n == 0:
            return w
    if n or not w:
        x = ONES_M[n]
        w.append(FEM.get(x, x) if gender == "f" else NEU.get(x, x) if gender == "n" else x)
    return w


def card(n, gender="m"):
    """Целое число словами: 2561 → «две тысячи пятьсот шестьдесят один»."""
    n = int(n)
    if n < 0:
        return "минус " + card(-n, gender)
    if n < 1000:
        return " ".join(_lt1000(n, gender))
    out = []
    for k, (one, few, many, g) in ((3, ("миллиард", "миллиарда", "миллиардов", "m")), (2, ("миллион", "миллиона", "миллионов", "m")),
                                   (1, ("тысяча", "тысячи", "тысяч", "f"))):
        q = n // 1000 ** k % 1000
        if q:
            out += _lt1000(q, g) + [plural(q, one, few, many)]
    if n % 1000:
        out += _lt1000(n % 1000, gender)
    return re.sub(r"^одна тысяча", "тысяча", " ".join(out))


def ordinal_n(n):
    """Порядковое среднего рода: 63 → «шестьдесят третье» (для «место»)."""
    n = int(n)
    if n in ORD_N:
        return ORD_N[n]
    if n < 100:
        return TENS[n // 10] + " " + ORD_N[n % 10]
    if n < 300:
        rest = n % 100
        return (HUND[n // 100] + " " + ordinal_n(rest)) if rest else ORD_N.get(n, card(n))
    return card(n)


def qty(v, one, few, many, gender="m", acc=False):
    """Число с существительным. Не больше одного знака после запятой: 2,6 → «две целых шесть десятых триллиона».
    acc: винительный падеж после «на» и «в» («на одну целую две десятых процента»)."""
    neg = "минус " if v < 0 else ""
    v = abs(v)
    r = round(v, 1) if v < 20 else round(v)
    whole, tenth = int(r), int(round((r - int(r)) * 10))
    if tenth == 0:
        return neg + card(whole, gender) + " " + plural(whole, one, few, many)
    one_w = plural(whole, 1, 2, 5) == 1
    w = card(whole, "f") + " " + (("целую" if acc else "целая") if one_w else "целых")
    t = card(tenth, "f") + " " + (("десятую" if acc else "десятая") if tenth == 1 else "десятых")
    if acc:
        w, t = (re.sub(r"одна(?= цел)", "одну", w), re.sub(r"одна(?= десят)", "одну", t))
    return f"{neg}{w} {t} {few}"


def money(v):
    """Сумма в долларах: 2,56e12 → «две целых шесть десятых триллиона долларов»."""
    a = abs(v)
    for lim, forms in ((1e12, ("триллион", "триллиона", "триллионов")), (1e9, ("миллиард", "миллиарда", "миллиардов")),
                       (1e6, ("миллион", "миллиона", "миллионов"))):
        if a >= lim:
            return qty(v / lim, *forms) + " долларов"
    if a >= 10000:
        return card(round(v, -2)) + " " + plural(round(v, -2), "доллар", "доллара", "долларов")
    return card(round(v, -1) if a >= 1000 else round(v)) + " " + plural(round(v, -1) if a >= 1000 else round(v), "доллар", "доллара", "долларов")


def people(v):
    a = abs(v)
    if a >= 1e9:
        return qty(v / 1e9, "миллиард", "миллиарда", "миллиардов") + " человек"
    if a >= 1e6:
        return qty(v / 1e6, "миллион", "миллиона", "миллионов") + " человек"
    return card(round(v, -3)) + " человек"


def pct(v, acc=False):
    return qty(v, "процент", "процента", "процентов", acc=acc)


def times_w(r):
    """Во сколько раз: 22,4 → «в двадцать два раза»."""
    r = round(r) if r >= 10 else round(r, 1)
    if r == int(r):
        return "в " + card(int(r)) + " " + plural(int(r), "раз", "раза", "раз")
    return "в " + qty(r, "раз", "раза", "раз", acc=True)


def times_round(r):
    """Для крючка: 9,9 → «почти в десять раз», 7,3 → «более чем в семь раз», 17,1 → «в семнадцать раз»."""
    if r < 3:
        return times_w(r)
    lo, fr = int(r), r - int(r)
    if fr >= 0.75:
        return "почти в " + card(lo + 1) + " " + plural(lo + 1, "раз", "раза", "раз")
    pre = "" if fr < 0.25 else "более чем "
    return pre + "в " + card(lo) + " " + plural(lo, "раз", "раза", "раз")


def years_w(n):
    return card(n) + " " + plural(n, "год", "года", "лет")


# ---------- синтез ----------
def voice_id():
    p = os.path.join(VDIR, "voice_id.txt")
    return open(p, encoding="utf-8").read().split()[0] if os.path.exists(p) else ""


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True).stdout.strip()
    return float(out or 0)


def _tts(text, out, speed):
    key = os.environ.get("ELEVENLABS_API_KEY", "")
    if os.environ.get("VOICE_FAKE"):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"sine=frequency=220:duration={len(text) / 15:.2f}",
                        "-ar", "44100", "-b:a", "128k", out], check=True)
        return
    if not key or not voice_id():
        raise RuntimeError("нет ELEVENLABS_API_KEY или assets/voice/voice_id.txt")
    body = json.dumps({"text": text, "model_id": MODEL, "language_code": "ru",
                       "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "style": 0.2, "speed": speed}}).encode()
    req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id()}?output_format=mp3_44100_128", data=body,
                                 headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            open(out, "wb").write(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 400 and "language_code" in body.decode():  # модель без language_code: повтор без него
            body2 = json.loads(body)
            body2.pop("language_code")
            req = urllib.request.Request(req.full_url, data=json.dumps(body2).encode(), headers=dict(req.header_items()))
            with urllib.request.urlopen(req, timeout=120) as r:
                open(out, "wb").write(r.read())
        else:
            raise RuntimeError(f"ElevenLabs {e.code}: {e.read()[:200].decode('utf-8', 'replace')}") from e


def speak(rid, parts, speed=1.08):
    """Реплики → [(файл, длительность)]. Кеш по тексту, голосу и скорости."""
    d = os.path.join(VDIR, rid)
    os.makedirs(d, exist_ok=True)
    mp = os.path.join(d, "manifest.json")
    man = json.load(open(mp, encoding="utf-8")) if os.path.exists(mp) else {}
    res = []
    for text in parts:
        h = hashlib.sha1(f"{voice_id()}|{speed}|{text}".encode()).hexdigest()[:12]
        f = os.path.join(d, h + ".mp3")
        if not os.path.exists(f):
            _tts(text, f, speed)
        man[h] = text
        res.append((f, duration(f)))
    if not os.environ.get("VOICE_FAKE"):
        json.dump(man, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return res


# ---------- сценарий «Экономика страны за минуту» ----------
# Instagram API не принимает ролики длиннее ~50 с, поэтому текст не длиннее ~600 знаков (около 45 с).
SAY_GEN = {"US": "Соединённых Штатов", "AE": "Эмиратов", "GB": "Великобритании", "KR": "Южной Кореи", "SA": "Саудовской Аравии"}
SAY_NOM = {"US": "Соединённые Штаты", "AE": "Эмираты"}
GROW = {"NY.GDP.MKTP.CD": ("Экономика {gen} выросла", "выросла"), "NE.EXP.GNFS.CD": ("Экспорт {gen} вырос", "вырос"),
        "FI.RES.TOTL.CD": ("Резервы {gen} выросли", "выросли")}


def _ratio(ch):
    y0, v0 = ch["points"][0]
    return (ch["value"] / v0 if v0 else 0), ch["year"] - y0


def country_script(r):
    """Реплики диктора: крючок, по одной на главу, финал. Только числа из банка.
    Крючок: самый сильный рост за период (ВВП, экспорт или резервы), если он не меньше чем вдвое."""
    gen = SAY_GEN.get(r["iso2"], r["gen"])
    chs = {ch["code"]: ch for ch in r["chapters"]}
    gdp = chs.get("NY.GDP.MKTP.CD")
    best = max((ch for ch in r["chapters"] if ch["code"] in GROW), key=lambda ch: _ratio(ch)[0], default=None)
    if gdp and _ratio(gdp)[0] >= 5:
        k, n = _ratio(gdp)
        hook = f"Экономика {gen} выросла {times_round(k)} за {years_w(n)}."
    elif gdp and gdp.get("rank") and gdp["rank"] <= 20:
        o = ordinal_n(gdp["rank"])
        o = o[:-2] + ("ья" if o.endswith("ье") else "ая")
        hook = f"{SAY_NOM.get(r['iso2'], r['name'])}: {o} экономика мира."
    elif best and _ratio(best)[0] >= 2:
        k, n = _ratio(best)
        hook = f"{GROW[best['code']][0].format(gen=gen)} {times_round(k)} за {years_w(n)}."
    else:
        hook = f"Экономика {gen}."
    parts = [hook + " Главные цифры за минуту."]
    for ch in r["chapters"]:
        c, v = ch["code"], ch["value"]
        rank = f" {ordinal_n(ch['rank']).capitalize()} место в мире." if ch.get("rank") else ""
        if c == "NY.GDP.MKTP.CD":
            t = f"Размер экономики: {money(v)}.{rank}"
        elif c == "NY.GDP.PCAP.CD":
            t = f"На одного жителя: {money(v)} в год.{rank}"
        elif c == "NY.GDP.MKTP.KD.ZG":
            t = f"За год экономика выросла на {pct(v, acc=True)}." if v >= 0 else f"За год экономика сократилась на {pct(-v, acc=True)}."
        elif c == "FP.CPI.TOTL.ZG":
            t = f"Инфляция: {pct(v)} за год." if v >= 0 else f"Цены за год снизились на {pct(-v, acc=True)}."
        elif c == "NE.EXP.GNFS.CD":
            t = f"Экспорт: {money(v)} в год."
        elif c == "FI.RES.TOTL.CD":
            t = f"Резервы: {money(v)}."
        elif c == "SP.POP.TOTL":
            t = f"Население: {people(v)}."
        else:
            t = ch["title"] + "."
        parts.append(t)
    parts.append("Какую страну разобрать следующей? Пишите в комментариях. Рынки каждый день: в нашем Телеграме, ссылка в профиле.")
    return parts


def gen_company():
    """Озвучка всех сценариев bank/company.json (workflow voice). Уже озвученные реплики берутся из кеша."""
    for r in json.load(open(os.path.join(ROOT, "bank", "company.json"), encoding="utf-8")):
        try:
            for speed in (1.08, 1.18):
                parts = speak(r["id"], r["script"], speed)
                if sum(x[1] for x in parts) <= 41.5:
                    break
            print(r["id"], f"{sum(x[1] for x in parts):.1f} с, скорость {speed}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(r["id"], "ошибка", repr(e)[:200], flush=True)


if __name__ == "__main__":
    import sys
    if "--gen-company" in sys.argv:
        gen_company()
        sys.exit(0)
    bank = json.load(open(os.path.join(ROOT, "bank", "country.json"), encoding="utf-8"))
    for r in bank:
        if len(sys.argv) < 2 or r["id"] in sys.argv[1:]:
            p = country_script(r)
            print(f"\n== {r['id']} · {r['name']} · {sum(len(x) for x in p)} знаков")
            for x in p:
                print(" ", x)

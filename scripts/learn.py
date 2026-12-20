"""Самообучение сетки роликов (13.12.2026).

Раз в неделю и вручную: берёт статистику Instagram по каждой публикации @osnova_finance и @osnovatrade за 28 дней
(просмотры, охват, репосты, сохранения, подписки с ролика, среднее время просмотра), относит каждую к программе
(reel.prog_of) и считает вес программы. По весам scripts/reel.py решает, какая программа выходит чаще.

Вес программы = её оценка / лучшая оценка в категории, не ниже LEARN_FLOOR (слабое выходит редко, но проверяется).
Оценка = медиана просмотров + 300 × подписок на ролик + 300 × запросов ссылки на Telegram на ролик + 40 × репостов на ролик.
Подписка стоит дорого, потому что цель проекта подписчики, а не просмотры.
Программа с числом роликов меньше 3 получает вес 0,6: данных мало, её надо показывать, чтобы измерить.

Пишет bank/learn.json (веса), bank/logs/learn.csv (все публикации), bank/logs/learn.txt (отчёт словами).
Переменные: IG_TOKEN, IG_USER_ID, необязательно IG_USER_ID_TRADE.
"""
import csv
import datetime as dt
import json
import os
import re
import statistics
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reel  # noqa: E402

IG = "https://graph.facebook.com/v25.0"
T = os.environ["IG_TOKEN"]
DAYS = 28
try:
    DM = json.load(open(os.path.join(reel.BANK, "state_dm.json"), encoding="utf-8")).get("by_media", {})
except Exception:  # noqa: BLE001
    DM = {}
MIN_AGE_H = 48  # ролик моложе двух суток ещё набирает просмотры, в веса не идёт
SETS = ["views,reach,saved,shares,total_interactions,follows,ig_reels_avg_watch_time",
        "views,reach,saved,shares,total_interactions,ig_reels_avg_watch_time",
        "views,reach,saved,shares,total_interactions", "reach,saved,shares,total_interactions"]
NAMES = {"country": "Экономика страны за минуту", "overtake": "Кто кого обогнал", "growth": "Во сколько раз выросло",
         "race": "Гонка по годам", "stocks1000": "$1 000 в акции за 10-20 лет", "invest_stock": "$10 000 в акцию",
         "invest_asset": "$10 000 в индекс, золото, биткоин", "company_top": "Рейтинг компаний", "billionaires": "Миллиардеры", "bil_region": "Миллиардеры регионов",
         "markets": "Рынки за день", "insiders": "Инсайдеры за сутки", "carousel": "Карусель", "other": "Прочее",
         "clip": "Клип спикера", "co_reel": "Компания: $10 000 за 10 лет", "co_carousel": "Компания: карусель за 5 лет",
         "co_voice": "Как зарабатывает компания, с диктором", "post": "Пост"}


def fetch(uid):
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=DAYS)
    rows, url = [], f"{IG}/{uid}/media"
    params = {"fields": "id,caption,timestamp,media_product_type,like_count,comments_count", "limit": 50, "access_token": T}
    ok_set = 0
    while url:
        js = requests.get(url, params=params, timeout=60).json()
        if "error" in js:
            raise SystemExit("Instagram: " + str(js["error"])[:300])
        stop = False
        for m in js.get("data", []):
            ts = dt.datetime.fromisoformat(m["timestamp"].replace("+0000", "+00:00"))
            if ts < since:
                stop = True
                break
            v = {}
            for k in range(ok_set, len(SETS)):
                ins = requests.get(f"{IG}/{m['id']}/insights", params={"metric": SETS[k], "access_token": T}, timeout=60).json()
                if ins.get("data"):
                    v = {d["name"]: d["values"][0]["value"] for d in ins["data"]}
                    if m["media_product_type"] == "REELS":
                        ok_set = k  # набор метрик, который API принял для роликов, дальше с него и начинаем
                    break
            rows.append({"post": m["id"], "at": ts, "type": m["media_product_type"], "views": int(v.get("views") or 0),
                         "reach": int(v.get("reach") or 0), "likes": m.get("like_count", 0), "comments": m.get("comments_count", 0),
                         "saved": int(v.get("saved") or 0), "shares": int(v.get("shares") or 0),
                         "follows": v.get("follows"), "watch_s": round((v.get("ig_reels_avg_watch_time") or 0) / 1000, 1),
                         "caption": re.sub(r"\s+", " ", (m.get("caption") or "")[:80])})
        url = None if stop else js.get("paging", {}).get("next")
        params = None
    return rows


def finance_rows():
    by_id = {r["id"]: r for r in reel.variants(reel.load_rankings())}
    ours = {}
    for p in json.load(open("bank/state_reels.json"))["posted"]:
        g = p.get("prog") or reel.prog_of(p["id"], p.get("fmt") or "", p.get("block") or "", (by_id.get(p["id"]) or {}).get("hook_text") or "")
        ours[str(p.get("post"))] = (p["id"], g, bool(p.get("voice")))
    if os.path.exists("bank/state_carousel.json"):
        for p in json.load(open("bank/state_carousel.json"))["posted"]:
            ours[str(p.get("post"))] = (p["id"], "carousel", False)
    rows = fetch(os.environ["IG_USER_ID"])
    for r in rows:
        r["id"], r["prog"], r["voice"] = ours.get(r["post"], ("", "other", False))
        r["acc"] = "finance"
    return rows


def trade_rows():
    ours = {str(v): k for k, v in json.load(open("bank/state_trade.json"))["posted"].items()}

    def g(rid):
        return ("clip" if rid.startswith("clip_") else "co_voice" if rid.startswith("how_") else
                "co_reel" if rid.startswith("co_inv_") and rid.endswith("_10y") else "co_carousel" if rid.startswith("co_inv_") else "post" if rid else "other")
    rows = fetch(os.environ.get("IG_USER_ID_TRADE") or "17841472627156756")
    for r in rows:
        r["id"] = ours.get(r["post"], "")
        r["prog"], r["voice"], r["acc"] = g(r["id"]), r["id"].startswith("how_"), "trade"
    return rows


def stats(rows):
    now = dt.datetime.now(dt.timezone.utc)
    out = {}
    for g in sorted({r["prog"] for r in rows}):
        rs = [r for r in rows if r["prog"] == g and r["at"] < now - dt.timedelta(hours=MIN_AGE_H)]
        if not rs:
            continue
        fol = [r["follows"] for r in rs if r["follows"] is not None]
        med = statistics.median(r["views"] for r in rs)
        out[g] = {"n": len(rs), "median_views": int(med), "max_views": max(r["views"] for r in rs),
                  "shares_avg": round(sum(r["shares"] for r in rs) / len(rs), 2), "saved_avg": round(sum(r["saved"] for r in rs) / len(rs), 2),
                  "follows_avg": round(sum(fol) / len(fol), 2) if fol else None,
                  "watch_s": round(statistics.median(r["watch_s"] for r in rs), 1)}
        # 20.12: запросы ссылки на Telegram словом в комментарии (scripts/ig_dm.py) весят как подписка: цель проекта Telegram
        out[g]["dm_avg"] = round(sum(DM.get(str(r.get("post")), 0) for r in rs) / len(rs), 2)
        out[g]["score"] = round(med + 300 * (out[g]["follows_avg"] or 0) + 300 * out[g]["dm_avg"] + 40 * out[g]["shares_avg"])
    return out


def weights(st):
    for progs in reel.PROGRAMS.values():
        best = max((st[g]["score"] for g in progs if g in st and st[g]["n"] >= 3), default=0)
        for g in progs:
            s = st.setdefault(g, {"n": 0, "score": 0})
            s["weight"] = 0.6 if s["n"] < 3 or not best else round(max(reel.LEARN_FLOOR, s["score"] / best), 2)
    return st


def report(title, st, rows, cats=None):
    out = [title]
    if not st:
        return out + ["  нет публикаций старше двух суток"]
    for g, s in sorted(st.items(), key=lambda x: -x[1].get("score", 0)):
        if not s["n"]:
            out.append(f"  {NAMES.get(g, g)}: ещё не выходило, вес {s.get('weight', '')}")
            continue
        fol = "" if s.get("follows_avg") is None else f", подписок на ролик {s['follows_avg']}"
        fol += f", запросов ссылки на Telegram {s['dm_avg']}" if s.get("dm_avg") else ""
        w = f", вес {s['weight']}" if "weight" in s else ""
        out.append(f"  {NAMES.get(g, g)}: {s['n']} шт., медиана {s['median_views']} просм., максимум {s['max_views']}, "
                   f"репостов {s['shares_avg']}{fol}, смотрят {s['watch_s']} с{w}")
    top = sorted(rows, key=lambda r: -(r["views"] + 300 * (r["follows"] or 0)))[:7]
    out.append("  Лучшие:")
    out += [f"    {(r['at'] + dt.timedelta(hours=4)).strftime('%d.%m')} {NAMES.get(r['prog'], r['prog'])}: {r['views']} просм., "
            f"{r['shares']} реп., {'' if r['follows'] is None else str(r['follows']) + ' подп., '}{r['caption'][:60]}" for r in top]
    vo, nv = [r["views"] for r in rows if r["voice"]], [r["views"] for r in rows if not r["voice"] and r["type"] == "REELS"]
    if len(vo) >= 3 and nv:
        out.append(f"  С диктором: {len(vo)} шт., медиана {int(statistics.median(vo))}; без диктора: медиана {int(statistics.median(nv))}")
    return out


def main():
    fin, trd = finance_rows(), trade_rows()
    sf, stt = weights(stats(fin)), stats(trd)
    today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=4)).date().isoformat()
    json.dump({"date": today, "days": DAYS, "programs": sf, "trade": stt}, open("bank/learn.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.makedirs("bank/logs", exist_ok=True)
    with open("bank/logs/learn.csv", "w", encoding="utf-8", newline="") as f:
        cols = ["acc", "at", "id", "prog", "voice", "type", "views", "reach", "likes", "comments", "saved", "shares", "follows", "watch_s", "caption", "post"]
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in fin + trd:
            w.writerow({**{k: r[k] for k in cols if k != "at"}, "at": (r["at"] + dt.timedelta(hours=4)).strftime("%Y-%m-%d %H:%M")})
    txt = [f"Самообучение OSNOVA, {today}, окно {DAYS} дней. Вес: чем выше, тем чаще программа выходит."]
    txt += report(f"@osnova_finance: {len(fin)} публикаций, {sum(r['views'] for r in fin)} просмотров", sf, fin)
    for cat, progs in reel.PROGRAMS.items():
        txt.append(f"  Очередь «{cat}»: " + ", ".join(f"{NAMES.get(g, g)} {sf[g]['weight']}" for g in sorted(progs, key=lambda g: -sf[g]["weight"])))
    txt += report(f"@osnovatrade: {len(trd)} публикаций, {sum(r['views'] for r in trd)} просмотров", stt, trd)
    if all(r["follows"] is None for r in fin):
        txt.append("Подписки с ролика API не отдал: оценка только по просмотрам и репостам.")
    open("bank/logs/learn.txt", "w", encoding="utf-8").write("\n".join(txt) + "\n")
    print("\n".join(txt))


if __name__ == "__main__":
    main()

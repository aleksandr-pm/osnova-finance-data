"""Ежедневный замер конверсии в Telegram (01.12.2026).

Раз в сутки пишет строку в bank/logs/conversion.csv: подписчики по площадкам, вступления и клики по источникам
(ig, th, rp, yt, tt и без ссылки), число постов ленты за сутки. Вступления берутся с открытой страницы воркера
/pub/stats (только числа). Сводка за 7 дней печатается в лог и в bank/logs/conversion.txt.

Переменные: STATS_URL (адрес /pub/stats), THREADS_TOKEN, THREADS_TOKEN_REPORT, IG_TOKEN, IG_USER_ID.
"""
import csv
import datetime as dt
import os
import re

import requests

TH = "https://graph.threads.net/v1.0"
IG = "https://graph.facebook.com/v25.0"
CSV = "bank/logs/conversion.csv"
TXT = "bank/logs/conversion.txt"
SRC = ["ig", "th", "rp", "yt", "tt", "rl", "ad", "x"]
COLS = (["date", "telegram", "instagram", "youtube", "tiktok", "threads_finance", "threads_report", "tg_posts_24h",
         "joins_total", "joins_organic"] + [f"joins_{s}" for s in SRC] + [f"clicks_{s}" for s in SRC])


def safe(fn):
    try:
        return fn()
    except Exception as e:  # noqa: BLE001
        print("нет данных:", repr(e)[:160])
        return ""


def threads_followers(tok):
    r = requests.get(f"{TH}/me/threads_insights", params={"metric": "followers_count", "access_token": tok}, timeout=30).json()
    return r["data"][0]["total_value"]["value"]


def youtube():
    t = requests.get("https://www.youtube.com/@osnovafin", headers={"Accept-Language": "ru", "User-Agent": "Mozilla/5.0"}, timeout=30).text
    m = re.search(r"([\d\s,.]+)(тыс\.)?\s*подписчик", t)
    v = float(m.group(1).replace("\xa0", "").replace(" ", "").replace(",", "."))
    return int(v * (1000 if m.group(2) else 1))


def tiktok():
    t = requests.get("https://www.tiktok.com/@osnovafinance", headers={"User-Agent": "Mozilla/5.0"}, timeout=30).text
    return int(re.search(r'"followerCount":(\d+)', t).group(1))


def telegram_public():
    t = requests.get("https://t.me/s/osnovafin", headers={"User-Agent": "Mozilla/5.0"}, timeout=30).text
    m = re.search(r'counter_value">([^<]+)</span> <span class="counter_type">subscribers', t)
    v = m.group(1).strip()
    return int(float(v[:-1]) * 1000) if v.endswith("K") else int(v)


def main():
    today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=4)).date().isoformat()
    row = dict.fromkeys(COLS, "")
    row["date"] = today
    pub = safe(lambda: requests.get(os.environ["STATS_URL"], timeout=30).json()) or {}
    row["telegram"] = pub.get("members") or safe(telegram_public)
    row["tg_posts_24h"] = pub.get("posted_24h", "")
    if pub.get("sources"):
        row["joins_organic"] = pub.get("organic_joins", 0)
        for s in SRC:
            row[f"joins_{s}"] = pub["sources"].get(s, {}).get("joins", 0)
            row[f"clicks_{s}"] = pub["sources"].get(s, {}).get("clicks", 0)
        row["joins_total"] = row["joins_organic"] + sum(row[f"joins_{s}"] for s in SRC)
    row["instagram"] = safe(lambda: requests.get(f"{IG}/{os.environ['IG_USER_ID']}", params={
        "fields": "followers_count", "access_token": os.environ["IG_TOKEN"]}, timeout=30).json()["followers_count"])
    row["youtube"] = safe(youtube)
    row["tiktok"] = safe(tiktok)
    row["threads_finance"] = safe(lambda: threads_followers(os.environ["THREADS_TOKEN"]))
    row["threads_report"] = safe(lambda: threads_followers(os.environ["THREADS_TOKEN_REPORT"]))

    rows = list(csv.DictReader(open(CSV, encoding="utf-8"))) if os.path.exists(CSV) else []
    rows = [r for r in rows if r["date"] != today] + [{k: str(v) for k, v in row.items()}]
    os.makedirs(os.path.dirname(CSV), exist_ok=True)
    with open(CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows([{k: r.get(k, "") for k in COLS} for r in rows])

    # сводка: сегодня против 7 дней назад
    old = next((r for r in reversed(rows[:-1]) if r["date"] <= (dt.date.fromisoformat(today) - dt.timedelta(days=7)).isoformat()), rows[0])
    num = lambda r, k: int(float(r[k])) if str(r.get(k, "")).strip() not in ("",) else None  # noqa: E731
    out = [f"Конверсия OSNOVA Finance, {today} (сравнение с {old['date']})"]
    for k, name in [("telegram", "Telegram"), ("instagram", "Instagram"), ("youtube", "YouTube"), ("tiktok", "TikTok"),
                    ("threads_finance", "Threads @osnova_finance"), ("threads_report", "Threads @osnova_report")]:
        a, b = num(rows[-1], k), num(old, k)
        out.append(f"{name}: {a if a is not None else 'нет данных'}" + (f" ({a - b:+d})" if a is not None and b is not None and old is not rows[-1] else ""))
    if row["joins_total"] != "":
        by = ", ".join(f"{s} {row[f'joins_{s}']} (клики {row[f'clicks_{s}']})" for s in ("ig", "th", "rp", "yt", "tt"))
        out.append(f"Вступления в Telegram за всё время: {row['joins_total']}, из них без ссылки {row['joins_organic']}. По ссылкам: {by}")
    out.append(f"Постов в ленте за сутки: {row['tg_posts_24h']}")
    text = "\n".join(out)
    open(TXT, "w", encoding="utf-8").write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()

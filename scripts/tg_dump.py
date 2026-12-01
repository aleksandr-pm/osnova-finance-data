"""Выгрузка последних постов открытого канала @osnovafin со страницы t.me/s (без токена).
python scripts/tg_dump.py 20  → JSON-строки в stdout: id, t (UTC), views, photo, text."""
import html, json, re, sys
import requests

CH = "osnovafin"


def page(before=None):
    r = requests.get(f"https://t.me/s/{CH}" + (f"?before={before}" if before else ""), timeout=30,
                     headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    out = []
    for b in r.text.split('<div class="tgme_widget_message_wrap')[1:]:
        m = re.search(rf'data-post="{CH}/(\d+)"', b)
        if not m:
            continue
        t = re.search(r'<time datetime="([^"]+)"', b)
        v = re.search(r'tgme_widget_message_views">([^<]+)<', b)
        x = re.search(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>\s*(?:<div class="tgme_widget_message_(?:footer|reactions)|<a class="tgme_widget_message_link_preview)', b, re.S)
        txt = x.group(1) if x else ""
        txt = re.sub(r"<br\s*/?>", "\n", txt)
        txt = html.unescape(re.sub(r"<[^>]+>", "", txt)).strip()
        out.append({"id": int(m.group(1)), "t": t.group(1)[:16] if t else "", "views": v.group(1) if v else "",
                    "photo": "tgme_widget_message_photo_wrap" in b, "text": txt})
    return out


def dump(pages=5):
    rows, before = [], None
    for _ in range(pages):
        p = page(before)
        if not p:
            break
        rows = p + rows
        before = p[0]["id"]
    return rows


if __name__ == "__main__":
    for r in dump(int(sys.argv[1]) if len(sys.argv) > 1 else 5):
        print("TG " + json.dumps(r, ensure_ascii=False))

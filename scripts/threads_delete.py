"""Удаление постов Threads @osnova_finance по списку id из bank/threads_delete.txt (по одному в строке).
Запускается только вручную (workflow threads-delete). Удаление необратимо. Секрет THREADS_TOKEN."""
import os
import sys

import requests

tok = os.environ.get("THREADS_TOKEN", "")
ids = [x.strip() for x in open("bank/threads_delete.txt", encoding="utf-8") if x.strip() and not x.startswith("#")]
bad = 0
for i in ids:
    r = requests.delete(f"https://graph.threads.net/v1.0/{i}", params={"access_token": tok}, timeout=60)
    print(i, r.status_code, r.text[:200])
    bad += r.status_code != 200
sys.exit(1 if bad else 0)

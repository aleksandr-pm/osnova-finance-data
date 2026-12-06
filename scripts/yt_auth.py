"""Подключение канала YouTube: обмен кода Google на постоянный доступ. v1 06.12.2026
Вход: AUTH_URL (адрес страницы localhost после входа в Google, целиком) или сам код.
Доступ сохраняется зашифрованным в bank/yt_tokens/<channel_id>.enc (ключ = секрет YT_CLIENT_SECRET)."""
import os, json, base64, hashlib, urllib.parse, requests
from cryptography.fernet import Fernet
raw = os.environ["AUTH_URL"].strip()
code = urllib.parse.parse_qs(urllib.parse.urlparse(raw).query).get("code", [raw])[0]
cid, csec = os.environ["YT_CLIENT_ID"], os.environ["YT_CLIENT_SECRET"]
tk = requests.post("https://oauth2.googleapis.com/token", data={"code": code, "client_id": cid, "client_secret": csec,
     "redirect_uri": "http://localhost:8765", "grant_type": "authorization_code"}, timeout=30).json()
if "refresh_token" not in tk:
    raise SystemExit("Google не выдал доступ: " + str(tk.get("error_description") or tk.get("error") or tk)[:200])
ch = requests.get("https://www.googleapis.com/youtube/v3/channels", params={"part": "snippet,statistics", "mine": "true"},
                  headers={"authorization": "Bearer " + tk["access_token"]}, timeout=30).json().get("items", [])
if not ch:
    raise SystemExit("К этому входу не привязан канал YouTube")
c = ch[0]
key = base64.urlsafe_b64encode(hashlib.sha256(csec.encode()).digest())
os.makedirs("bank/yt_tokens", exist_ok=True)
open(f"bank/yt_tokens/{c['id']}.enc", "wb").write(Fernet(key).encrypt(json.dumps({"refresh_token": tk["refresh_token"]}).encode()))
print("ПОДКЛЮЧЁН:", c["snippet"]["title"], c["id"], "подписчиков", c["statistics"].get("subscriberCount"))

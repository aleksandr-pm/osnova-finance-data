"""Проверка Instagram без публикации: доступ, лимит публикаций, лайки и комментарии по последним 100 публикациям,
попытка прочитать статистику (views, reach, follows), если у приложения есть право instagram_manage_insights."""
import os, json, requests
IG = "https://graph.facebook.com/v25.0"
tok, uid = os.environ["IG_TOKEN"], os.environ["IG_USER_ID"]


def get(path, **params):
    r = requests.get(f"{IG}/{path}", params={**params, "access_token": tok}, timeout=30)
    return r.status_code, r.json()


print("account", *get(uid, fields="username,followers_count,follows_count,media_count"))
print("limit", *get(f"{uid}/content_publishing_limit", fields="config,quota_usage"))
print("permissions", *get("me/permissions"))

media, url = [], f"{uid}/media"
params = dict(fields="id,media_product_type,timestamp,caption,like_count,comments_count", limit=50)
while url and len(media) < 100:
    code, d = get(url, **params)
    media += d.get("data", [])
    nxt = d.get("paging", {}).get("next")
    if not nxt: break
    url, params = nxt.replace(IG + "/", "").split("?")[0], dict(x.split("=", 1) for x in nxt.split("?")[1].split("&") if not x.startswith("access_token"))

ins_ok = None
print("media", len(media))
for x in media:
    m = {}
    if ins_ok is not False:
        code, ins = get(f"{x['id']}/insights", metric="views,reach,saved,shares,follows,profile_visits")
        if "error" in ins:
            code, ins = get(f"{x['id']}/insights", metric="views,reach")
        ins_ok = "error" not in ins
        m = {d["name"]: d["values"][0]["value"] for d in ins.get("data", []) if d.get("values")}
    cap = (x.get("caption") or "")[:70].replace("\n", " ").replace("\t", " ")
    print("\t".join(str(v) for v in (x["timestamp"][:16], x.get("media_product_type"), x.get("like_count"), x.get("comments_count"),
                                    m.get("views", ""), m.get("reach", ""), m.get("follows", ""), m.get("shares", ""), m.get("saved", ""), cap)))
print("insights_available", ins_ok)

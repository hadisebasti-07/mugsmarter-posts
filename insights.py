#!/usr/bin/env python3
"""Read-only: pull account + per-post Instagram insights to insights.json (run by .github/workflows/insights.yml, which encrypts it).
Every call is tried separately; failures are recorded, never fatal. Needs IG_ACCESS_TOKEN."""
import json, os, urllib.parse, urllib.request, time
T = os.environ["IG_ACCESS_TOKEN"]; G = "https://graph.instagram.com/v21.0"
def get(path, **p):
    p["access_token"] = T
    try:
        with urllib.request.urlopen(f"{G}/{path}?{urllib.parse.urlencode(p)}", timeout=60) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        return {"error": e.read().decode()[:400].replace(T, "***")}
    except Exception as e: return {"error": str(e).replace(T, "***")[:300]}
out = {"pulled_at": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())}
out["account"] = get("me", fields="username,followers_count,follows_count,media_count,account_type")
now = int(time.time())
out["daily"] = {m: get("me/insights", metric=m, period="day", since=now - 30 * 86400, until=now) for m in ("follower_count", "reach")}
out["totals"] = {m: get("me/insights", metric=m, period="day", metric_type="total_value", since=now - 30 * 86400, until=now) for m in ("views", "reach", "profile_views", "accounts_engaged", "total_interactions", "follows_and_unfollows")}
out["demographics"] = {k: get("me/insights", metric=m, period="lifetime", metric_type="total_value", timeframe="last_30_days", breakdown=k) for m, k in (("follower_demographics", "age"), ("follower_demographics", "gender"), ("follower_demographics", "country"))}
out["online"] = get("me/insights", metric="online_followers", period="lifetime")
media, url = [], None
r = get("me/media", fields="id,caption,media_type,media_product_type,permalink,timestamp,like_count,comments_count", limit=50)
media += r.get("data", []); out["media_error"] = r.get("error")
for m in media:
    mt = ["reach", "views", "likes", "comments", "shares", "saved", "total_interactions"]
    if m.get("media_product_type") == "REELS": mt += ["ig_reels_avg_watch_time", "ig_reels_video_view_total_time"]
    ins = get(f"{m['id']}/insights", metric=",".join(mt))
    if "error" in ins:  # retry with a smaller set
        ins = get(f"{m['id']}/insights", metric="reach,likes,comments,shares,saved")
    m["insights"] = {d["name"]: (d["values"][0]["value"] if d.get("values") else None) for d in ins.get("data", [])} if "data" in ins else ins
    m["caption"] = (m.get("caption") or "")[:90]
json.dump(out | {"media": media}, open("insights.json", "w"), indent=1)
print("wrote insights.json:", len(media), "posts")

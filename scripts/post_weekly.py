#!/usr/bin/env python3
"""Post this week's ad for one brand (or all) to a Facebook Page and, optionally, Instagram.

The week's ad is picked automatically from content/config.json "start_date":
week 1 uses ad 01, week 2 uses ad 02 ... after week 13 it starts again at 01.

Environment variables (store them as GitHub Actions secrets):
  FB_PAGE_ID      Facebook Page id
  FB_PAGE_TOKEN   long-lived Page access token (pages_manage_posts, pages_read_engagement,
                  instagram_basic, instagram_content_publish)
  IG_USER_ID      optional: Instagram professional account id linked to the Page
  DRY_RUN=1       print what would be posted without posting

Usage: python3 scripts/post_weekly.py --brand johnson|ais|vk|hikoki|all [--week N]
"""
import argparse, datetime, json, os, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(os.path.join(ROOT, "content", "config.json")))
ADS = json.load(open(os.path.join(ROOT, "content", "ads.json")))
GRAPH = "https://graph.facebook.com/" + os.environ.get("GRAPH_VERSION", "v24.0")
BRANDS = ["johnson", "ais", "vk", "hikoki"]


def current_week():
    start = datetime.date.fromisoformat(CFG["start_date"])
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=6))).date()  # Bhutan time
    return max(0, (today - start).days // 7) + 1


def build_caption(brand, ad):
    contact = f"📞 {CFG['phone']}"
    if CFG.get("whatsapp"):
        contact += f" | WhatsApp {CFG['whatsapp']}"
    return (f"{ad['cap']}\n\n👉 {ad['cta']}\n{contact}\n📍 {CFG['business_name']}, {CFG['location']}"
            f"\n\n{ADS['hashtags'][brand]}")


def pick(brand, week):
    ads = ADS[brand]
    idx = (week - 1) % len(ads)
    return idx + 1, ads[idx]


def check(r):
    if r.status_code >= 400:
        sys.exit(f"Graph API error {r.status_code}: {r.text}")
    return r.json()


def post(brand, week):
    n, ad = pick(brand, week)
    img = os.path.join(ROOT, "images", f"{brand}-{n:02d}.png")
    caption = build_caption(brand, ad)
    print(f"== {brand} week {week} -> ad {n:02d} ({img})\n{caption}\n")
    if os.environ.get("DRY_RUN"):
        return
    import requests
    token, page = os.environ["FB_PAGE_TOKEN"], os.environ["FB_PAGE_ID"]

    with open(img, "rb") as f:
        res = check(requests.post(f"{GRAPH}/{page}/photos", data={"caption": caption, "access_token": token},
                                  files={"source": f}, timeout=120))
    photo_id = res.get("id")
    print("Facebook posted:", res)

    ig = os.environ.get("IG_USER_ID")
    if not ig:
        return
    # Instagram needs a public image URL: reuse the Facebook photo's CDN copy.
    images = check(requests.get(f"{GRAPH}/{photo_id}", params={"fields": "images", "access_token": token}, timeout=60))
    url = max(images["images"], key=lambda i: i["width"])["source"]
    c = check(requests.post(f"{GRAPH}/{ig}/media", data={"image_url": url, "caption": caption,
                                                        "access_token": token}, timeout=60))
    for _ in range(20):  # wait for the container to finish processing
        st = check(requests.get(f"{GRAPH}/{c['id']}", params={"fields": "status_code", "access_token": token},
                                timeout=60))
        if st.get("status_code") == "FINISHED":
            break
        time.sleep(6)
    print("Instagram posted:", check(requests.post(f"{GRAPH}/{ig}/media_publish",
                                                    data={"creation_id": c["id"], "access_token": token}, timeout=60)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--brand", default="all", choices=BRANDS + ["all"])
    ap.add_argument("--week", type=int, default=None)
    a = ap.parse_args()
    week = a.week or current_week()
    for b in (BRANDS if a.brand == "all" else [a.brand]):
        post(b, week)


if __name__ == "__main__":
    main()

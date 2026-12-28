#!/usr/bin/env python3
"""Post this week's ad for one brand (or all) to a Facebook Page and, optionally, Instagram.

The week's ad is picked automatically from content/config.json "start_date":
week 1 uses ad 01, week 2 uses ad 02 ... after week 13 it starts again at 01.

Environment variables (store them as GitHub Actions secrets):
  FB_PAGE_ID      Facebook Page id (overridden by "page_id" in content/config.json if set)
  FB_PAGE_TOKEN   system-user token (recommended) or long-lived Page access token (pages_manage_posts, pages_read_engagement,
                  instagram_basic, instagram_content_publish)
  IG_USER_ID      optional: Instagram professional account id linked to the Page
  META_AD_ACCOUNT_ID  optional: ad account id (digits only) to turn on weekly paid boosts
  META_ADS_TOKEN      token with ads_management for that ad account (system user token is best)
  DRY_RUN=1       print what would be posted without posting

Boosting: the Monday post is boosted each week (whichever brand is on Monday).
Budget: "per_boost_nu" if set, otherwise "monthly_budget_nu" split across the Mondays
in the current month, so the month's spend never exceeds it.

Usage: python3 scripts/post_weekly.py --brand johnson|ais|vk|hikoki|all [--week N]
"""
import argparse, datetime, json, os, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(os.path.join(ROOT, "content", "config.json")))
ADS = json.load(open(os.path.join(ROOT, "content", "ads.json")))
GRAPH = "https://graph.facebook.com/" + os.environ.get("GRAPH_VERSION", "v24.0")
BRANDS = ["johnson", "ais", "vk", "hikoki"]


def brand_for_day(week, weekday):
    """Monday-Thursday: one brand a day. The order shifts by one day each week,
    so every brand takes every weekday in turn (week 1: Mon Johnson, week 2: Mon AIS, ...)."""
    if weekday > 3:
        return None
    return BRANDS[(weekday + week - 1) % len(BRANDS)]


def brand_for_today(week):
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=6))).date()
    start = CFG.get("daily_posting_from")
    if start and today < datetime.date.fromisoformat(start):
        return None
    return brand_for_day(week, today.weekday())


def current_week():
    start = datetime.date.fromisoformat(CFG["start_date"])
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=6))).date()  # Bhutan time
    return max(0, (today - start).days // 7) + 1


def build_caption(brand, ad):
    contact = f"📞 {CFG['phone']}"
    if CFG.get("whatsapp"):
        contact += f" | WhatsApp {CFG['whatsapp']}"
    lines = [f"{ad['cap']}", "", f"👉 {ad['cta']}", contact]
    if CFG.get("location"):
        lines.append(f"📍 {CFG['business_name']}, {CFG.get('address') or CFG['location']}")
    else:
        lines.append(f"🏢 {CFG['business_name']}")
    if CFG.get("website"):
        lines.append(f"🌐 {CFG['website']}")
    if CFG.get("email"):
        lines.append(f"✉️ {CFG['email']}")
    return "\n".join(lines) + f"\n\n{ADS['hashtags'][brand]}"


def pick(brand, week):
    """This week's AI-written ad if there is one, otherwise the library rotation."""
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=6))).date()
    monday = today - datetime.timedelta(days=today.weekday())
    gen = os.path.join(ROOT, "content", "generated", f"week-{monday.isoformat()}.json")
    if os.path.exists(gen):
        for ad in json.load(open(gen)).get("ads", []):
            if ad.get("brand") == brand:
                return "new", ad
    ads = ADS[brand]
    idx = (week - 1) % len(ads)
    return idx + 1, ads[idx]


def check(r):
    if r.status_code >= 400:
        sys.exit(f"Graph API error {r.status_code}: {r.text}")
    return r.json()


def post(brand, week):
    n, ad = pick(brand, week)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import render
    img = os.path.join(ROOT, "images", "this-week", f"{brand}.png")
    render.render_ad(brand, ad, week - 1, img, photo_n=None if n == "new" else n)
    caption = build_caption(brand, ad)
    label = "new AI-written ad" if n == "new" else f"library ad {n:02d}"
    print(f"== {brand} week {week} -> {label} ({img})\n{caption}\n")
    plan = boost_plan(brand, week)
    if plan:
        print(f"Boost planned: {plan['nu']} Nu ({plan['amount_minor'] / 100:.2f} {plan['currency']}) "
              f"for {plan['days']} day(s), targeting {plan['targeting']}\n")
    if os.environ.get("DRY_RUN"):
        return
    # Never post the same brand twice on one day (e.g. a late scheduled run after a manual one).
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=6))).date()
    marker = os.path.join(ROOT, "content", "posted", f"{today.isoformat()}-{brand}.json")
    if os.path.exists(marker):
        print(f"Already posted {brand} today ({marker}); skipping.")
        return
    import requests
    token = os.environ["FB_PAGE_TOKEN"]
    page = str(CFG.get("page_id") or os.environ["FB_PAGE_ID"])  # config.json "page_id" wins if set
    # FB_PAGE_TOKEN may be a system-user token: swap it for the Page's own token if we can.
    pt = requests.get(f"{GRAPH}/{page}", params={"fields": "access_token", "access_token": token}, timeout=60)
    if pt.ok and pt.json().get("access_token"):
        token = pt.json()["access_token"]

    with open(img, "rb") as f:
        res = check(requests.post(f"{GRAPH}/{page}/photos", data={"caption": caption, "access_token": token},
                                  files={"source": f}, timeout=120))
    photo_id = res.get("id")
    print("Facebook posted:", res)
    os.makedirs(os.path.dirname(marker), exist_ok=True)
    json.dump({"brand": brand, "week": week, "post": res}, open(marker, "w"), indent=2)
    if plan:
        boost(res.get("post_id") or f"{page}_{photo_id}", plan, brand, week, n if n != "new" else "AI")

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


def mondays_in_month(d):
    first = d.replace(day=1)
    nxt = (first + datetime.timedelta(days=32)).replace(day=1)
    return sum(1 for k in range((nxt - first).days) if (first + datetime.timedelta(days=k)).weekday() == 0)


def boost_plan(brand, week):
    """Return the boost settings if this brand is the one boosted this week, else None."""
    b = CFG.get("boost") or {}
    if not b.get("enabled"):
        return None
    if not os.environ.get("DRY_RUN") and not os.environ.get("META_AD_ACCOUNT_ID"):
        return None
    # Only the ad that goes out on Monday is boosted, whichever brand that is this week.
    if brand != brand_for_day(week, 0):
        return None
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=6))).date()
    if b.get("per_boost_nu"):
        nu = int(b["per_boost_nu"])
    else:  # split the monthly cap over the Mondays in this month
        nu = int(b["monthly_budget_nu"] // mondays_in_month(today))
    amount = nu / float(b.get("nu_per_account_currency_unit", 1))
    t = b["targeting"]
    geo = {"cities": t["cities"]} if t.get("cities") else {"countries": t.get("countries", ["BT"])}
    targeting = {"geo_locations": geo, "age_min": t.get("age_min", 18), "age_max": t.get("age_max", 65),
                 "publisher_platforms": ["facebook"],
                 "targeting_automation": {"advantage_audience": 0}}
    return dict(nu=nu, amount_minor=int(round(amount * 100)), currency=b.get("account_currency", "INR"),
                days=int(b.get("boost_days", 1)), targeting=targeting)


def resolve_ad_account(tok):
    """The ad account from META_AD_ACCOUNT_ID; if that can't be opened and the token can see
    exactly one ad account, use that one instead (and say so in the log)."""
    import requests
    want = os.environ.get("META_AD_ACCOUNT_ID", "").strip().replace("act_", "")
    if want:
        r = requests.get(f"{GRAPH}/act_{want}", params={"fields": "id", "access_token": tok}, timeout=60)
        if r.ok:
            return f"act_{want}"
    r = requests.get(f"{GRAPH}/me/adaccounts", params={"fields": "account_id,name", "access_token": tok}, timeout=60)
    accounts = r.json().get("data", []) if r.ok else []
    if len(accounts) == 1:
        print(f"Note: META_AD_ACCOUNT_ID could not be opened; using the only ad account this token can see: "
              f"{accounts[0]['name']} ({accounts[0]['account_id']}).")
        return f"act_{accounts[0]['account_id']}"
    sys.exit("No usable ad account: check the META_AD_ACCOUNT_ID secret.")


def adset_fields(plan, campaign_id, label):
    start = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=10)
    end = start + datetime.timedelta(days=plan["days"])
    return {"name": label, "campaign_id": campaign_id, "lifetime_budget": plan["amount_minor"],
            "start_time": start.isoformat(), "end_time": end.isoformat(),
            "billing_event": "IMPRESSIONS", "optimization_goal": "POST_ENGAGEMENT", "destination_type": "ON_POST",
            "bid_strategy": "LOWEST_COST_WITHOUT_CAP", "targeting": json.dumps(plan["targeting"]),
            "status": "ACTIVE"}


def boost(post_id, plan, brand, week, n):
    import requests
    tok = os.environ.get("META_ADS_TOKEN") or os.environ["FB_PAGE_TOKEN"]
    act = resolve_ad_account(tok)
    label = f"Weekly boost W{week} {brand}-{n}"
    camp = check(requests.post(f"{GRAPH}/{act}/campaigns", data={
        "name": label, "objective": "OUTCOME_ENGAGEMENT", "status": "ACTIVE",
        "special_ad_categories": "[]", "is_adset_budget_sharing_enabled": "false", "access_token": tok}, timeout=60))
    adset = check(requests.post(f"{GRAPH}/{act}/adsets",
                                data={**adset_fields(plan, camp["id"], label), "access_token": tok}, timeout=60))
    creative = check(requests.post(f"{GRAPH}/{act}/adcreatives", data={
        "name": label, "object_story_id": post_id, "access_token": tok}, timeout=60))
    ad = check(requests.post(f"{GRAPH}/{act}/ads", data={
        "name": label, "adset_id": adset["id"], "creative": json.dumps({"creative_id": creative["id"]}),
        "status": "ACTIVE", "access_token": tok}, timeout=60))
    print(f"Boost started: {plan['nu']} Nu for {plan['days']} day(s), ad {ad['id']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--brand", default="all", choices=BRANDS + ["all", "today"],
                    help="'today' = the brand scheduled for today (Mon-Thu rotation)")
    ap.add_argument("--week", type=int, default=None)
    a = ap.parse_args()
    week = a.week or current_week()
    if a.brand == "today":
        b = brand_for_today(week)
        if not b:
            print("No post scheduled today (posts run Monday to Thursday).")
            return
        brands = [b]
    else:
        brands = BRANDS if a.brand == "all" else [a.brand]
    for b in brands:
        post(b, week)


if __name__ == "__main__":
    main()

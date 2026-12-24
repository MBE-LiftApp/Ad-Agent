#!/usr/bin/env python3
"""Read-only check of the Facebook setup: which Page the token posts to, what the token
is allowed to do, and whether an ad account is reachable. Changes nothing; prints no secrets."""
import json, os, requests

GRAPH = "https://graph.facebook.com/" + os.environ.get("GRAPH_VERSION", "v24.0")
tok = os.environ.get("FB_PAGE_TOKEN", "")
page = os.environ.get("FB_PAGE_ID", "")
act = os.environ.get("META_AD_ACCOUNT_ID", "").replace("act_", "")


def get(path, **params):
    params["access_token"] = tok
    r = requests.get(f"{GRAPH}/{path}", params=params, timeout=60)
    try:
        return r.json()
    except ValueError:
        return {"error": r.text[:300]}


def show(title, data):
    print(f"\n=== {title}\n{json.dumps(data, indent=2, ensure_ascii=False)}")


if not tok or not page:
    raise SystemExit("FB_PAGE_TOKEN or FB_PAGE_ID secret is missing")

d = get("debug_token", input_token=tok).get("data", {})
show("Token", {k: d.get(k) for k in ("type", "application", "is_valid", "expires_at", "data_access_expires_at",
                                      "profile_id", "scopes", "granular_scopes")})
show("Page the ads post to (FB_PAGE_ID)", get(page, fields="id,name,link,username,followers_count,fan_count"))
show("Older BPS Page (bpsthimphu2011)", get("bpsthimphu2011", fields="id,name,link,followers_count"))
pt = get(page, fields="access_token")
print("\n=== Can get a posting token for that Page:", bool(pt.get("access_token")), "" if pt.get("access_token") else pt)
show("Token's own identity (/me)", get("me", fields="id,name"))
show("Ad accounts reachable with this token", get("me/adaccounts", fields="account_id,name,account_status,currency,timezone_name"))
show("Page-linked ad accounts / tasks", get(f"{page}", fields="instagram_business_account,ad_campaign"))
if act:
    show("Ad account from META_AD_ACCOUNT_ID", get(f"act_{act}", fields="name,account_status,currency,timezone_name,"
                                                   "spend_cap,amount_spent,funding_source_details,disable_reason"))
else:
    print("\n=== META_AD_ACCOUNT_ID secret is not set")
print("\nAds token secret set:", bool(os.environ.get("META_ADS_TOKEN")))

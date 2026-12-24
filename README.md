# Weekly social media ads for Bhutan

Four brands, a new ad for each brand every Monday, posted automatically to Facebook (and Instagram if linked).

One brand is posted each day, **Monday to Thursday at 9:07 AM Bhutan time**. The order shifts by one day every week, so no brand always gets the same day:

| Week | Mon | Tue | Wed | Thu |
|---|---|---|---|---|
| 1 (21 Dec 2026) | all four were posted together on Monday | | | |
| 2 | AIS Windows | V.K Industries | HiKOKI | Johnson Lifts |
| 3 | V.K Industries | HiKOKI | Johnson Lifts | AIS Windows |
| 4 | HiKOKI | Johnson Lifts | AIS Windows | V.K Industries |

Then the cycle repeats.

Every Monday, before the first post of the week, the ad agent asks Claude (Anthropic's AI) to write four brand-new ads, one per brand. It uses the fact sheet in `content/brand_facts.json`, the time of year in Bhutan, and a list of past ads so ideas don't repeat. The new ads are saved in `content/generated/`, so you have a record of everything that was posted. The 52 built-in ads are a backup: if the AI step fails in any week, that week's backup ad is posted, so posting never stops. The full 52-week plan is in `content/calendar.csv` (week 1 starts Monday 21 December 2026).

## What's in this folder

- `content/ads.json`: all headlines, image text and post captions. Edit to change wording.
- `content/config.json`: company details, start date and boost budget.
- `images/`: 52 ready-to-post 1080x1080 images (Facebook + Instagram square).
- `scripts/render.py`: rebuilds the images from the two files above.
- `scripts/generate_ads.py`: writes the four new ads each Monday with Claude.
- `scripts/post_weekly.py`: renders and posts this week's ad for a brand (the new ad if there is one, otherwise the backup).
- `content/brand_facts.json`: the only facts the AI may use. Edit it to steer the ads.
- `content/generated/`: every AI-written week, saved automatically.
- `.github/workflows/weekly-ads.yml`: the schedule that runs it every Monday, with no one needing to touch it.

## Setup guide for Bhutan Professional Services (about 45 minutes, on a computer)

Company details are already filled in (Bhutan Professional Services, 02-340345 / 331184, www.bps.bt, info@smartbuilding4u.com). Still missing: WhatsApp number and town, which you can add in `content/config.json` later.

### Step 1. Make sure you are a full admin of the Page
On Facebook, open the Bhutan Professional Services Page > Settings > **Page setup > Page access**. Your name must be listed under "People with Facebook access" with **Full control**. If you can't open that screen, ask whoever created the Page to give you full control.

### Step 2. Put the Page into a Meta business portfolio
Go to **business.facebook.com**, sign in, and create a business portfolio called "Bhutan Professional Services" if you don't have one. Then go to **Settings > Accounts > Pages > Add > Add a Page** and choose the Page. While you're there, copy the **Page ID** shown on that screen.

### Step 3. Create the ad account and payment (for the Nu. 500/month boosts)
1. **Settings > Accounts > Ad accounts > Add > Create a new ad account.** Name it "BPS weekly ads", time zone **Asia/Thimphu**, currency **INR** (the Ngultrum is pegged 1:1 to INR). Copy the **ad account ID** (just the number).
2. **Billing & payments > Payment methods:** add a Visa or Mastercard that your bank (BoB, BNB, Druk PNB, T-Bank, BDBL) has enabled for international online payments. Ask your bank to switch this on if it's off.
3. **Billing & payments > Account spending limit:** set it to 500 INR a month as a safety cap.

### Step 4. Create a Meta app (one time, free)
Go to **developers.facebook.com > My Apps > Create App**. Choose "Other" and then "Business", name it "BPS Auto Poster", and connect it to your business portfolio. You don't need to publish or submit the app, because it's only used by your own business.

### Step 5. Create the robot user and its token
In **business.facebook.com > Settings > Users > System users > Add**: name it "autoposter", role **Admin**.
- **Assign assets:** the Page (full control) and the ad account (full control).
- **Generate token:** choose the "BPS Auto Poster" app, expiry **Never**, and tick `pages_manage_posts`, `pages_read_engagement`, `pages_show_list` and `ads_management`.
- Copy the token and keep it secret. Facebook only shows it once.

### Step 6. Put the files on GitHub (free)
1. Create an account at **github.com**, then **New repository**. Name it `bps-weekly-ads` and set it to **Private**.
2. Click **"uploading an existing file"** and drag in everything from this folder (`content`, `images`, `scripts`, `README.md`).
3. Hidden folders often don't upload by drag-and-drop, so add the schedule by hand: **Add file > Create new file**, name it `.github/workflows/weekly-ads.yml`, paste in the contents of that file from this zip, and click **Commit**.

### Step 7. Give GitHub the keys
In the repository, go to **Settings > Secrets and variables > Actions > New repository secret** and add:
| Name | Value |
|---|---|
| `FB_PAGE_ID` | Page ID from step 2 |
| `FB_PAGE_TOKEN` | token from step 5 |
| `META_AD_ACCOUNT_ID` | ad account number from step 3 |

### Step 8. Test, then let it run
1. Open **Actions > Weekly social ads > Run workflow**, keep brand `all` and dry_run `1`. It should go green and show the four captions. Nothing gets posted.
2. To check a real post once, run it again with brand `johnson` and dry_run `0`, then look at the Page.
3. That's it. From now on it posts one brand a day, Monday to Thursday at 9:07 AM, and boosts one brand a week. GitHub emails you if a run ever fails.

Instagram (optional, later): convert the Instagram account to Business and link it to the Page, then add `IG_USER_ID` as a secret.

## New ads every week (AI copywriter)

- **Secret needed:** `ANTHROPIC_API_KEY`. Create one at **platform.claude.com**: sign up, go to Billing and add about USD 5 of credit (an international card works), then go to API keys > Create key. Add it in GitHub under Settings > Secrets and variables > Actions.
- **Cost:** one request a week, roughly USD 0.10 to 0.20 a week (under USD 1 a month).
- **Safety checks:** every ad is checked automatically before it's used. It must use only facts from `brand_facts.json`, contain no prices, discounts, percentages, warranty lengths or "best/No.1" claims, fit the image, and not repeat an earlier headline. A failed ad is rewritten once. If it fails again, the backup ad is used.
- **Steering it:** edit `content/brand_facts.json`, for example to add a new product, a project you finished, or a town you serve. The next Monday's ads will use it.
- **Model:** `claude-opus-5-5`, with Anthropic's server-side fallback switched on, so a declined request is retried on another model. The default is fine for most uses.

## Paid boosting (Nu. 500 a month)

Each week, **the Monday post gets a paid boost**, whichever brand is on Monday that week. By default the monthly budget (`monthly_budget_nu`, Nu. 500) is divided by the number of Mondays in that month, so the month's total never goes over it. That works out to Nu. 125 per boost in a 4-Monday month and Nu. 100 in a 5-Monday month. To spend a fixed amount on every Monday boost instead, set `per_boost_nu` (for example `500`). Each boost runs for `boost_days` (1 day by default). Meta needs roughly USD 1 (about Nu. 90) per day at minimum. Default targeting is all of Bhutan, ages 25 to 60. You can change it in `content/config.json` under `"boost"`. Set `"enabled": false` to stop boosting. If `META_AD_ACCOUNT_ID` isn't set, posting still works without boosts. Each boost shows up in Ads Manager as "Weekly boost W<week> <brand>".

## Changing things later

- New contact details: edit `content/config.json`. Images are rebuilt automatically on every run.
- New ad wording: edit `content/ads.json`. Adding more ads to a brand lengthens its cycle automatically.
- Real product photos: put a cut-out PNG (transparent background) in `content/photos/`, named after the brand (`hikoki.png`) or one ad (`hikoki-03.png`). It replaces the illustration automatically.
- Pause: Actions tab > "Weekly social ads" > "..." > Disable workflow.

## Notes

- Image text is in English; captions open with "Kuzuzangpo la!".
- Claims are kept general (no prices or offers). Check brand-specific details with each principal before running paid boosts.
- If the token ever stops working (e.g. a Page admin changes their password), the run fails and GitHub emails the repo owner. Make a new token and update the secret.

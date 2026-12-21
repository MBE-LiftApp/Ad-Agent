#!/usr/bin/env python3
"""Write this week's four brand-new ads with Claude and save them to content/generated/.

Runs every Monday before posting (see .github/workflows/weekly-ads.yml).
Needs the ANTHROPIC_API_KEY environment variable. If anything goes wrong
(no key, API error, refusal, copy that fails the checks), it writes nothing and
the poster falls back to the built-in 52-ad library, so posting never stops.

Usage: python3 scripts/generate_ads.py [--date 2026-12-28] [--force]
"""
import argparse, datetime, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, "content")
GEN = os.path.join(CONTENT, "generated")
BRANDS = ["johnson", "ais", "vk", "hikoki"]
MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")

LIMITS = {"h": 34, "s": 80, "b": 28, "cta": 30, "cap": 650}
BANNED = re.compile(r"(\bNu\.?\s?\d|₹|\$\s?\d|\b\d+\s?%|\bdiscount|\boffer\b|\bsale\b|\bfree gift|\bcheapest|\bbest price"
                    r"|\bguarantee|\bno\.?\s?1\b|\bnumber one\b|\b\d+\s?(year|yr)s?\s+warranty)", re.I)

AD_SCHEMA = {
    "type": "object",
    "properties": {
        "brand": {"type": "string", "enum": BRANDS},
        "theme": {"type": "string", "description": "2-5 word internal label for the idea, used to avoid repeats"},
        "h": {"type": "string", "description": f"Headline, max {LIMITS['h']} characters"},
        "s": {"type": "string", "description": f"Sub-line under the headline, max {LIMITS['s']} characters"},
        "b": {"type": "array", "items": {"type": "string"}, "description": f"Exactly 3 short selling points, each max {LIMITS['b']} characters"},
        "cta": {"type": "string", "description": f"Call to action for the button, max {LIMITS['cta']} characters, no arrow"},
        "cap": {"type": "string", "description": f"Facebook caption body, 2-4 sentences, max {LIMITS['cap']} characters, no hashtags, no phone numbers"},
    },
    "required": ["brand", "theme", "h", "s", "b", "cta", "cap"],
    "additionalProperties": False,
}
SCHEMA = {
    "type": "object",
    "properties": {"ads": {"type": "array", "items": AD_SCHEMA}},
    "required": ["ads"],
    "additionalProperties": False,
}

SYSTEM = """You are the in-house copywriter for Bhutan Professional Services (BPS), Thimphu, Bhutan.
Every week you write one new Facebook ad for each of the four brands BPS sells:
- johnson: Johnson Lifts (lifts and escalators)
- ais: AIS Windows (uPVC windows and doors)
- vk: Home Automation by V.K Industries (smart home)
- hikoki: HiKOKI power tools (formerly Hitachi Power Tools)

Audience: Bhutanese homeowners, builders, contractors, hotel owners and businesses. Write in clear, warm,
simple English that reads well to Bhutanese readers. You may use a Dzongkha greeting such as "Kuzuzangpo la!"
at the start of a caption, and local references (Thimphu, Paro, Phuentsholing, Gelephu, dzongkhags, tshechus,
Losar, monsoon, cold winters, bukhari, choesham, rabsel, Apa and Ama) where they fit naturally. Be respectful
of Bhutanese culture, religion and the monarchy: never use them as jokes or to sell, and never mention the
royal family.

Hard rules (ads that break them are thrown away):
1. Use only the facts in the brand fact sheet. Do not invent features, numbers, certifications, awards,
   customers, projects or locations.
2. No prices, discounts, offers, sales, percentages, warranty lengths, "best"/"No.1"/"cheapest" claims,
   guarantees, or comparisons with other brands.
3. Respect the character limits exactly. Headlines are short and punchy, with no full stop needed.
4. Each ad must be a genuinely new idea: a different angle, audience or season from every ad in the
   "recent ads" list. Do not reuse their headlines or close variations of them.
5. Tie at least two of the four ads to the season or time of year in Bhutan given in the request.
6. Calls to action invite contact: a site visit, a demo, a quote, a showroom visit, a call.
Return exactly four ads, one per brand, in the order johnson, ais, vk, hikoki."""


def load(path, default):
    try:
        return json.load(open(path))
    except FileNotFoundError:
        return default


def monday_of(d):
    return d - datetime.timedelta(days=d.weekday())


def recent_ads(limit_weeks=26):
    """Library ads plus the most recent generated weeks, newest first, as compact lines."""
    lines = []
    files = sorted((f for f in os.listdir(GEN) if f.startswith("week-")), reverse=True) if os.path.isdir(GEN) else []
    for f in files[:limit_weeks]:
        for ad in load(os.path.join(GEN, f), {}).get("ads", []):
            lines.append(f"{ad['brand']}: {ad['h']} ({ad.get('theme', '')})")
    lib = load(os.path.join(CONTENT, "ads.json"), {})
    for b in BRANDS:
        for ad in lib.get(b, []):
            lines.append(f"{b}: {ad['h']}")
    return lines


def check_ad(ad):
    problems = []
    if not ad["h"].strip():
        problems.append("empty headline")
    for k in ("h", "s", "cta", "cap"):
        if len(ad[k]) > LIMITS[k]:
            problems.append(f"{k} too long ({len(ad[k])})")
    if len(ad["b"]) != 3 or any(len(x) > LIMITS["b"] or not x.strip() for x in ad["b"]):
        problems.append("bullets must be 3 short items")
    text = " ".join([ad["h"], ad["s"], ad["cta"], ad["cap"], *ad["b"]])
    if BANNED.search(text):
        problems.append(f"banned claim: {BANNED.search(text).group(0)!r}")
    if re.search(r"#|\+975|\b\d{2}-\d{6}\b|www\.|https?://", text):
        problems.append("contact details or hashtags belong to the template, not the copy")
    return problems


def generate(week_monday):
    import anthropic

    facts = load(os.path.join(CONTENT, "brand_facts.json"), {})
    recent = recent_ads()
    request = (
        f"Write the ads for the week starting Monday {week_monday:%d %B %Y}.\n"
        f"Time of year in Bhutan: {week_monday:%B}. Think about the weather, festivals and building season this month.\n\n"
        f"Brand fact sheet (the only facts you may use):\n{json.dumps(facts, indent=1, ensure_ascii=False)}\n\n"
        f"Recent ads (do not repeat these ideas or headlines):\n" + "\n".join(recent)
    )
    client = anthropic.Anthropic()
    last_problems = None
    for attempt in range(2):
        content = request if last_problems is None else (
            request + f"\n\nYour previous attempt was rejected for: {last_problems}. Fix these and try again.")
        resp = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            system=SYSTEM,
            messages=[{"role": "user", "content": content}],
            output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if resp.stop_reason == "refusal":
            print("Claude declined the request; using the library instead.")
            return None
        if resp.stop_reason == "max_tokens":
            last_problems = "the answer was cut off"
            continue
        text = "".join(b.text for b in resp.content if b.type == "text")
        ads = json.loads(text)["ads"]
        by_brand = {a["brand"]: a for a in ads}
        problems = {}
        if sorted(by_brand) != sorted(BRANDS):
            problems["all"] = ["need exactly one ad per brand"]
        seen = {l.split(": ", 1)[1].split(" (")[0].strip().lower() for l in recent}
        for b, ad in by_brand.items():
            p = check_ad(ad)
            if ad["h"].strip().lower() in seen:
                p.append("headline already used")
            if p:
                problems[b] = p
        if not problems:
            return [by_brand[b] for b in BRANDS]
        last_problems = json.dumps(problems)
        print("Rejected attempt:", last_problems)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="any date in the target week (default: today, Bhutan time)")
    ap.add_argument("--force", action="store_true", help="overwrite this week's file if it exists")
    a = ap.parse_args()
    today = (datetime.date.fromisoformat(a.date) if a.date else
             datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=6))).date())
    monday = monday_of(today)
    os.makedirs(GEN, exist_ok=True)
    out = os.path.join(GEN, f"week-{monday.isoformat()}.json")
    if os.path.exists(out) and not a.force:
        print("Already generated:", out)
        return
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY not set; the library ads will be used this week.")
        return
    try:
        ads = generate(monday)
    except Exception as e:  # never block posting
        print(f"Generation failed ({type(e).__name__}: {e}); the library ads will be used this week.")
        return
    if not ads:
        print("No usable ads this week; the library ads will be used.")
        return
    json.dump({"week_of": monday.isoformat(), "model": MODEL, "ads": ads}, open(out, "w"), indent=2, ensure_ascii=False)
    print("Saved", out)
    for ad in ads:
        print(f"  {ad['brand']}: {ad['h']}")


if __name__ == "__main__":
    sys.exit(main())

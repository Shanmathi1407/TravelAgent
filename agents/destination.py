"""Destination Agent: suggests duration-scaled attractions and local food recommendations."""

import json
import os
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
GROQ_MODEL = (os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b").strip()

ATTRACTION_RANGES = {1: "3–4", 2: "5–6", 3: "7–9", 4: "10–12", 5: "12–15", 6: "14–17", 7: "16–20", 8: "18–22", 9: "20–23", 10: "22–25"}
_FOOD_SPLIT = "===LOCAL_FOOD_JSON==="


def _target_count(days: int) -> str:
    return ATTRACTION_RANGES.get(days, f"{min(22 + (days - 10) * 2, 28)}–{min(25 + (days - 10) * 2, 32)}")


def _wiki_image(dish_name: str, wiki_title: str = "") -> str | None:
    """Fetch a verified thumbnail image URL from Wikipedia, or None if unavailable."""
    headers = {"User-Agent": "TravelPlanningAssistant/1.0"}
    for title in (wiki_title.strip(), dish_name.strip()):
        if not title:
            continue
        url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(title.replace(' ', '_'))}"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=3) as res:
                thumb = (json.loads(res.read().decode("utf-8")).get("thumbnail") or {}).get("source")
                if isinstance(thumb, str) and thumb.startswith("https://"):
                    return thumb
        except Exception:
            continue
    query = urllib.parse.quote(f"{dish_name.strip()} food dish")
    search_url = f"https://en.wikipedia.org/w/api.php?action=query&generator=search&gsrsearch={query}&gsrlimit=1&prop=pageimages&pithumbsize=500&format=json"
    try:
        with urllib.request.urlopen(urllib.request.Request(search_url, headers=headers), timeout=3) as res:
            pages = (json.loads(res.read().decode("utf-8")).get("query") or {}).get("pages") or {}
            for page in pages.values():
                thumb = (page.get("thumbnail") or {}).get("source")
                if isinstance(thumb, str) and thumb.startswith("https://"):
                    return thumb
    except Exception:
        pass
    return None


def _parse_food_json(raw: str) -> list[dict]:
    m = re.search(r"\[[\s\S]*\]", raw)
    if not m:
        return []
    try:
        items = json.loads(m.group(0))
    except json.JSONDecodeError:
        return []
    cleaned = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict) or not str(item.get("name", "")).strip():
            continue
        cleaned.append({
            "name": str(item["name"]).strip(),
            "type": str(item.get("type") or "Local Speciality").strip(),
            "description": str(item.get("description") or "").strip(),
            "wiki_title": str(item.get("wiki_title") or "").strip(),
        })
    return cleaned[:7]


def suggest_destinations_and_food(destination: str, days: int) -> tuple[str, list[dict]]:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "your_groq_api_key_here":
        raise ValueError("GROQ_API_KEY is missing in Travel/.env.")
    target = _target_count(days)
    prompt = (
        f"Provide TWO things for a {days}-day trip to {destination}:\n\n"
        f"PART 1 — Tourist Attractions:\n"
        f"Recommend {target} unique, real tourist attractions and experiences in {destination}.\n"
        "- Include a balanced mix of beaches, historical/cultural sites, nature spots, sightseeing, and popular local experiences where relevant.\n"
        "- List ONLY real places that actually exist in the destination; no duplicates and no made-up spots.\n"
        "- Group the attractions by geographic area/zone (or island) so nearby places can be visited together.\n"
        "- For each place give: name, area/zone, short 1-line description, and estimated visit duration.\n"
        "- Provide enough places for the Itinerary Agent to schedule ~3–4 activities per day (lighter arrival/departure).\n"
        "- Do not create a day-wise schedule. Do not invent live ticket prices or exact hours; note briefly to verify before travel.\n"
        "- Do not use raw HTML tags such as <br>. Keep formatting clean and concise.\n\n"
        f"PART 2 — Local Food Recommendations:\n"
        f"Immediately after Part 1, write a single line containing EXACTLY `{_FOOD_SPLIT}`, followed by a valid JSON array of 5 to 7 popular, authentic local dishes/specialities specifically associated with {destination}.\n"
        "- Include traditional dishes and well-known regional specialities (avoid generic items unless genuinely iconic to the place).\n"
        "- Do NOT invent dishes or falsely claim an unrelated dish as a local speciality.\n"
        '- Each JSON object must have: "name", "type" (e.g. "Traditional Dish", "Street Food", "Dessert", "Beverage"), "description" (1 short simple sentence), and "wiki_title" (exact English Wikipedia article title for the dish if one exists, otherwise "").'
    )
    res = Groq(api_key=api_key).chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": "You are an accurate travel destination and local cuisine guide with strong geographic and culinary knowledge."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.35,
        max_tokens=min(3600, 1400 + days * 250),
        reasoning_effort="low",
    )
    full = (res.choices[0].message.content or "").strip()
    if _FOOD_SPLIT in full:
        attractions, food_raw = full.split(_FOOD_SPLIT, 1)
    else:
        attractions, food_raw = full, ""

    foods = _parse_food_json(food_raw)
    if foods:
        with ThreadPoolExecutor(max_workers=len(foods)) as pool:
            images = list(pool.map(lambda f: _wiki_image(f["name"], f.pop("wiki_title", "")), foods))
        for f, img in zip(foods, images):
            f["image"] = img
    return attractions.strip(), foods


def suggest_destinations(destination: str, days: int) -> str:
    return suggest_destinations_and_food(destination, days)[0]


if __name__ == "__main__":
    places, foods = suggest_destinations_and_food("Jaipur", 3)
    print(places)
    print("\n=== LOCAL FOOD ===")
    for item in foods:
        print(f"- {item['name']} ({item['type']}): {item['description']} | img={bool(item['image'])}")

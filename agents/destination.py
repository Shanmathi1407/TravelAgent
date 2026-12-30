"""Destination Agent: returns structured attractions and local food with model fallback."""

import json
import os
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq, RateLimitError

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
GROQ_MODEL = (os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b").strip()
FALLBACK_MODEL = "openai/gpt-oss-20b"

ATTRACTION_RANGES = {1: "3–4", 2: "5–6", 3: "7–9", 4: "10–12", 5: "12–15", 6: "14–17", 7: "16–20", 8: "18–22", 9: "20–23", 10: "22–25"}


def _target_count(days: int) -> str:
    return ATTRACTION_RANGES.get(days, f"{min(22 + (days - 10) * 2, 28)}–{min(25 + (days - 10) * 2, 32)}")


def _call_json(client: Groq, messages: list[dict], max_tokens: int, temperature: float = 0.3) -> dict:
    models = list(dict.fromkeys([GROQ_MODEL, FALLBACK_MODEL]))
    last_err = None
    for model in models:
        try:
            res = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                reasoning_effort="low",
                response_format={"type": "json_object"},
            )
            raw = (res.choices[0].message.content or "{}").strip()
            m = re.search(r"\{[\s\S]*\}", raw)
            return json.loads(m.group(0) if m else raw)
        except RateLimitError as exc:
            last_err = exc
            continue
        except json.JSONDecodeError as exc:
            raise ValueError("Could not parse destination data. Please try again.") from exc
    raise last_err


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


def _clean(val: object) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<br\s*/?>", " ", str(val or ""), flags=re.I)).strip()


def _format_attractions_md(attractions: list[dict], note: str) -> str:
    if not attractions:
        return ""
    lines = ["| Attraction | Zone / Area | Description | Visit Time |", "| --- | --- | --- | --- |"]
    for a in attractions:
        lines.append(f"| **{a['name'].replace('|', '/')}** | {a['zone'].replace('|', '/')} | {a['description'].replace('|', '/')} | {a['duration'].replace('|', '/')} |")
    if note:
        lines.append(f"\n*{note}*")
    return "\n".join(lines)


def suggest_destinations_full(destination: str, days: int) -> tuple[str, list[dict], list[dict], str]:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "your_groq_api_key_here":
        raise ValueError("GROQ_API_KEY is missing in Travel/.env.")
    target = _target_count(days)
    prompt = (
        f"Provide strict JSON for a {days}-day trip to {destination}:\n"
        f"- \"attractions\": array of {target} unique, REAL tourist attractions in {destination}, grouped by geographic area/zone (or island). "
        "Include a balanced mix of beaches, historical/cultural sites, nature spots, sightseeing, and local experiences where relevant. "
        "No duplicates, no invented places. Each object: {\"name\", \"zone\", \"category\", \"description\" (1 concise line), \"duration\" (e.g. \"1.5–2 hrs\")}.\n"
        "- \"note\": 1 short sentence reminding to verify opening hours and entry fees before travel.\n"
        "- \"local_food\": array of 5 to 7 popular, authentic traditional dishes/specialities specifically associated with "
        f"{destination} (no generic unrelated items, no invented dishes). "
        "Each object: {\"name\", \"type\" (e.g. \"Traditional Dish\", \"Street Food\", \"Dessert\", \"Beverage\"), \"description\" (1 short simple sentence), \"wiki_title\" (exact English Wikipedia title if known, else \"\")}."
    )
    data = _call_json(
        Groq(api_key=api_key),
        [
            {"role": "system", "content": "You are an accurate travel destination and local cuisine guide returning strict JSON only."},
            {"role": "user", "content": prompt},
        ],
        max_tokens=min(3600, 1400 + days * 250),
        temperature=0.35,
    )

    attractions = []
    seen = set()
    for a in (data.get("attractions") or []):
        if not isinstance(a, dict) or not _clean(a.get("name")):
            continue
        name = _clean(a["name"])
        if name.lower() in seen:
            continue
        seen.add(name.lower())
        attractions.append({
            "name": name,
            "zone": _clean(a.get("zone")),
            "category": _clean(a.get("category")),
            "description": _clean(a.get("description")),
            "duration": _clean(a.get("duration")),
        })

    note = _clean(data.get("note")) or "Verify current opening hours and entry fees before travel."
    foods = []
    for f in (data.get("local_food") or [])[:7]:
        if not isinstance(f, dict) or not _clean(f.get("name")):
            continue
        foods.append({
            "name": _clean(f["name"]),
            "type": _clean(f.get("type") or "Local Speciality"),
            "description": _clean(f.get("description")),
            "wiki_title": _clean(f.get("wiki_title")),
        })

    if foods:
        with ThreadPoolExecutor(max_workers=len(foods)) as pool:
            images = list(pool.map(lambda f: _wiki_image(f["name"], f.pop("wiki_title", "")), foods))
        for f, img in zip(foods, images):
            f["image"] = img

    return _format_attractions_md(attractions, note), attractions, foods, note


def suggest_destinations_and_food(destination: str, days: int) -> tuple[str, list[dict]]:
    md, _, foods, _ = suggest_destinations_full(destination, days)
    return md, foods


def suggest_destinations(destination: str, days: int) -> str:
    return suggest_destinations_full(destination, days)[0]


if __name__ == "__main__":
    md, cards, foods, note = suggest_destinations_full("Jaipur", 3)
    print(f"ATTRACTIONS ({len(cards)}):\n{md}")
    print(f"\nLOCAL FOOD ({len(foods)}):")
    for item in foods:
        print(f"- {item['name']} ({item['type']}): {item['description']} | img={bool(item['image'])}")

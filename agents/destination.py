"""Destination Agent: suggests a realistic, duration-scaled list of attractions."""

import os
from pathlib import Path
from dotenv import load_dotenv
from groq import Groq

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
GROQ_MODEL = (os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b").strip()

ATTRACTION_RANGES = {1: "3–4", 2: "5–6", 3: "7–9", 4: "10–12", 5: "12–15", 6: "14–17", 7: "16–20", 8: "18–22", 9: "20–23", 10: "22–25"}


def _target_count(days: int) -> str:
    return ATTRACTION_RANGES.get(days, f"{min(22 + (days - 10) * 2, 28)}–{min(25 + (days - 10) * 2, 32)}")


def suggest_destinations(destination: str, days: int) -> str:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "your_groq_api_key_here":
        raise ValueError("GROQ_API_KEY is missing in Travel/.env.")
    target = _target_count(days)
    prompt = (
        f"Recommend {target} unique, real tourist attractions and experiences in {destination} for a {days}-day trip.\n"
        "- Include a balanced mix of beaches, historical/cultural sites, nature spots, sightseeing, and popular local experiences where relevant.\n"
        "- List ONLY real places that actually exist in the destination; no duplicates and no made-up spots.\n"
        "- Group the attractions by geographic area/zone (or island) so nearby places can be visited together.\n"
        "- For each place give: name, area/zone, short 1-line description, and estimated visit duration.\n"
        "- Provide enough places for the Itinerary Agent to schedule ~3–4 activities per day (lighter arrival/departure).\n"
        "- Do not create a day-wise schedule. Do not invent live ticket prices or exact hours; note briefly to verify before travel.\n"
        "- Do not use raw HTML tags such as <br>. Keep formatting clean and concise."
    )
    res = Groq(api_key=api_key).chat.completions.create(
        model=GROQ_MODEL,
        messages=[{"role": "system", "content": "You are an accurate, well-organized travel destination guide with strong geographic knowledge."}, {"role": "user", "content": prompt}],
        temperature=0.35, max_tokens=min(3200, 1000 + days * 250),
    )
    return (res.choices[0].message.content or "").strip()


if __name__ == "__main__":
    print(suggest_destinations("Jaipur", 3))

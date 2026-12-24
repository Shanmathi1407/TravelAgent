"""Destination Agent: suggests places to visit based on destination and trip duration."""

import os
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")


def suggest_destinations(destination: str, days: int) -> str:
    """Return recommended tourist places for the given destination and number of days."""
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "your_groq_api_key_here":
        raise ValueError("GROQ_API_KEY is missing in Travel/.env.")

    prompt = (
        f"Suggest the best places to visit in {destination} for a {days}-day trip.\n"
        "Requirements:\n"
        "- Group suggestions cleanly into must-see attractions and local experiences.\n"
        "- Match the number of places to what can realistically be visited in the given days.\n"
        "- Do not create a day-wise schedule (another agent handles the itinerary).\n"
        "- For each place, give a short 1-line description and estimated visit duration.\n"
        "- Do not invent live ticket prices, opening hours, or real-time availability. "
        "Note briefly that timings/entry fees should be verified before travel.\n"
        "- Keep the response concise, clear, and well-formatted."
    )

    client = Groq(api_key=api_key)
    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": "You are a knowledgeable and honest travel destination guide."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.4,
        max_tokens=1500,
    )
    return (response.choices[0].message.content or "").strip()


if __name__ == "__main__":
    print(suggest_destinations("Jaipur", 3))

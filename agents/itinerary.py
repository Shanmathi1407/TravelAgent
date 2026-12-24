"""Itinerary Agent: builds a day-wise travel schedule using Destination Agent output."""

import os
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")


def create_itinerary(destination: str, days: int, destination_suggestions: str) -> str:
    """Return a day-wise travel itinerary based on the Destination Agent's suggestions."""
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "your_groq_api_key_here":
        raise ValueError("GROQ_API_KEY is missing in Travel/.env.")

    prompt = (
        f"Create a realistic {days}-day travel itinerary for {destination} using the suggested places below.\n\n"
        f"Suggested places:\n{destination_suggestions}\n\n"
        "Requirements:\n"
        f"- Organize clearly into Day 1 through Day {days}.\n"
        "- Break each day into Morning, Afternoon, and Evening.\n"
        "- Group nearby attractions together logically and keep the pace comfortable.\n"
        "- Use the suggested places above rather than inventing unrelated attractions.\n"
        "- Do not invent live ticket prices or exact opening hours; remind the user briefly to confirm timings before visiting.\n"
        "- Keep the response concise, clear, and well-formatted."
    )

    client = Groq(api_key=api_key)
    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": "You are a practical travel itinerary planner."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=1800,
    )
    return (response.choices[0].message.content or "").strip()


if __name__ == "__main__":
    sample_places = (
        "Must-See: Amber Fort, City Palace, Jantar Mantar, Hawa Mahal, Jal Mahal, Albert Hall Museum. "
        "Local Experiences: Johari & Bapu Bazaars, Rajasthani dinner with folk music, artisan block-printing workshop."
    )
    print(create_itinerary("Jaipur", 3, sample_places))

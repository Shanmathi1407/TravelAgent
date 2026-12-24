"""Budget Agent: estimates trip expenses and breaks down the total budget."""

import os
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")


def estimate_budget(destination: str, starting_location: str, days: int, travellers: int, budget: str) -> str:
    """Return an estimated expense breakdown for accommodation, food, transportation, and activities."""
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "your_groq_api_key_here":
        raise ValueError("GROQ_API_KEY is missing in Travel/.env.")

    prompt = (
        f"Create an estimated travel budget breakdown for this trip:\n"
        f"- Starting location: {starting_location}\n"
        f"- Destination: {destination}\n"
        f"- Duration: {days} days\n"
        f"- Travellers: {travellers}\n"
        f"- Total budget: {budget}\n\n"
        "Requirements:\n"
        "- Break down the budget into exactly these 4 categories: Accommodation, Food, Transportation, and Activities.\n"
        "- Show estimated amount per category, percentage share, and approximate per-person cost.\n"
        "- Ensure the category estimates add up to the total budget using realistic travel proportions "
        "(typically Accommodation and Transportation are the largest shares, Food moderate, and Activities smaller).\n"
        "- State honestly whether the budget looks tight, comfortable, or generous for this trip.\n"
        "- Add 2-3 brief money-saving tips relevant to this route.\n"
        "- Clearly label all figures as rough ESTIMATES (not live/verified prices) and advise verifying actual fares and rates before booking.\n"
        "- Keep the response concise, clear, and well-formatted."
    )

    client = Groq(api_key=api_key)
    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": "You are an honest, practical travel budget planner."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=1500,
    )
    return (response.choices[0].message.content or "").strip()


if __name__ == "__main__":
    print(estimate_budget("Jaipur", "Chennai", 3, 2, "₹25,000"))

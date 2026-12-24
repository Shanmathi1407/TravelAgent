"""Hotel Agent: suggests suitable accommodation based on destination and budget."""

import os
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")


def suggest_hotels(
    destination: str,
    days: int,
    travellers: int,
    budget: str,
    budget_breakdown: str = "",
) -> str:
    """Return suitable hotel/stay recommendations based on destination and budget info."""
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "your_groq_api_key_here":
        raise ValueError("GROQ_API_KEY is missing in Travel/.env.")

    nights = max(days - 1, 1)
    budget_context = f"\nBudget breakdown from Budget Agent:\n{budget_breakdown}\n" if budget_breakdown else ""

    prompt = (
        f"Suggest suitable hotels or accommodations in {destination} for {travellers} traveller(s) "
        f"staying approximately {nights} night(s) ({days} days), with a total trip budget of {budget}.\n"
        f"{budget_context}\n"
        "Requirements:\n"
        "- Recommend 3 to 5 realistic stay options or hotel categories matched to the accommodation share of the budget.\n"
        "- Prioritize well-known areas/neighborhoods convenient for sightseeing.\n"
        "- For each option, give the property/type, area, why it fits, and a rough ESTIMATED nightly range.\n"
        "- Do NOT claim live/real-time prices, ratings, or room availability. "
        "Clearly label all figures as rough ESTIMATES (not verified prices) and remind the user to verify current rates and availability before booking.\n"
        "- Keep the response concise, clear, and well-formatted."
    )

    client = Groq(api_key=api_key)
    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": "You are an honest, practical accommodation advisor."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=1500,
    )
    return (response.choices[0].message.content or "").strip()


if __name__ == "__main__":
    sample_budget = "Total ₹25,000 for 2 travellers (3 days). Accommodation share: ~₹8,000 (32%)."
    print(suggest_hotels("Jaipur", 3, 2, "₹25,000", sample_budget))

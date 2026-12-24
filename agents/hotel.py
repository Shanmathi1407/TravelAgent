"""Hotel Agent: suggests accommodation from destination and budget info."""

import os
from pathlib import Path
from dotenv import load_dotenv
from groq import Groq

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
GROQ_MODEL = (os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b").strip()


def suggest_hotels(destination: str, days: int, travellers: int, budget: str, budget_breakdown: str = "") -> str:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "your_groq_api_key_here":
        raise ValueError("GROQ_API_KEY is missing in Travel/.env.")
    budget_ctx = f"\nBudget breakdown:\n{budget_breakdown}\n" if budget_breakdown else ""
    prompt = (
        f"Suggest suitable stays in {destination} for {travellers} traveller(s), ~{max(days - 1, 1)} night(s) "
        f"({days} days), total trip budget {budget}.{budget_ctx}\n"
        "- Recommend 3 to 5 realistic options matched to the accommodation budget in convenient areas.\n"
        "- Give property/type, area, why it fits, and a rough ESTIMATED nightly range.\n"
        "- Do NOT claim live prices, ratings, or availability; label all figures as rough ESTIMATES and remind to verify before booking.\n"
        "- Keep it concise, clear, and well-formatted."
    )
    res = Groq(api_key=api_key).chat.completions.create(
        model=GROQ_MODEL,
        messages=[{"role": "system", "content": "You are an honest, practical accommodation advisor."}, {"role": "user", "content": prompt}],
        temperature=0.3, max_tokens=1500,
    )
    return (res.choices[0].message.content or "").strip()


if __name__ == "__main__":
    print(suggest_hotels("Jaipur", 3, 2, "₹25,000", "Total ₹25,000 for 2 travellers (3 days). Accommodation share: ~₹8,000 (32%)."))

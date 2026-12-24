"""Budget Agent: simple 4-category local trip expense estimate with exact totals."""

import json
import os
import re
from pathlib import Path
from dotenv import load_dotenv
from groq import Groq

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
GROQ_MODEL = (os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b").strip()

CATEGORIES = [
    ("accommodation", "Accommodation", "Hotel or room expenses"),
    ("food", "Food", "Breakfast, lunch and dinner"),
    ("transportation", "Transportation", "Local travelling expenses"),
    ("activities", "Activities", "Sightseeing and entry fees"),
]


def _parse_budget(budget: str) -> tuple[str, float | None]:
    raw = budget.strip()
    sym = next((c for c in ("₹", "$", "€", "£") if c in raw), "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*([kKlL]?)", raw.replace(",", ""))
    if not m:
        return sym, None
    val, unit = float(m.group(1)), m.group(2).lower()
    if unit == "k":
        val *= 1_000
    elif unit == "l":
        val *= 100_000
    return sym, val


def _fmt(amount: float, sym: str) -> str:
    n = round(amount)
    return f"-{sym}{abs(n):,}" if n < 0 else f"{sym}{n:,}"


def estimate_budget(destination: str, starting_location: str, days: int, travellers: int, budget: str) -> str:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "your_groq_api_key_here":
        raise ValueError("GROQ_API_KEY is missing in Travel/.env.")

    sym, user_total = _parse_budget(budget)
    nights = max(days - 1, 1)
    currency_hint = f'"{sym}"' if sym else f'the currency of "{budget}" (e.g., "₹", "$", "€")'
    prompt = (
        f"Estimate realistic, typical local trip expenses (standard budget-to-midrange, for all {travellers} traveller(s) combined) for:\n"
        f"- Destination: {destination}\n"
        f"- Duration: {days} day(s) ({nights} night(s))\n"
        f"- Travellers: {travellers}\n"
        f"- Currency to use: {currency_hint}\n\n"
        "Use ONLY these 4 categories (NO flights or intercity travel):\n"
        "- accommodation: hotel or room expenses (realistic total for all nights and rooms needed)\n"
        "- food: breakfast, lunch and dinner (realistic daily meals for everyone)\n"
        "- transportation: local travelling expenses only\n"
        "- activities: sightseeing and entry fees\n\n"
        "Rules:\n"
        "- Estimate honest real-world typical costs for this specific destination, duration, and group size (do NOT use fixed percentages).\n"
        'Return ONLY a JSON object with keys: "currency" (symbol string like "₹" or "$"), "accommodation", "food", "transportation", "activities" (positive numbers).'
    )
    res = Groq(api_key=api_key).chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": "You return realistic travel cost estimates as strict JSON only."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
        max_tokens=400,
        reasoning_effort="low",
        response_format={"type": "json_object"},
    )
    raw_json = (res.choices[0].message.content or "{}").strip()
    m = re.search(r"\{[\s\S]*\}", raw_json)
    try:
        data = json.loads(m.group(0) if m else raw_json)
    except json.JSONDecodeError as exc:
        raise ValueError("Budget Agent returned invalid data. Please try again.") from exc
    currency = sym or str(data.get("currency") or "").strip()
    amounts = {k: max(0.0, float(data.get(k, 0))) for k, _, _ in CATEGORIES}
    total_est = sum(amounts.values())
    per_person = total_est / max(travellers, 1)

    rows = [
        f"| **{label}** ({desc}) | {_fmt(amounts[key], currency)} | {_fmt(amounts[key] / max(travellers, 1), currency)} |"
        for key, label, desc in CATEGORIES
    ]
    summary = [
        f"- **User's total budget:** {_fmt(user_total, currency) if user_total is not None else budget}",
        f"- **Total estimated expenses:** {_fmt(total_est, currency)}",
        f"- **Cost per person:** {_fmt(per_person, currency)}",
    ]
    if user_total is not None:
        remaining = user_total - total_est
        status = f"Within budget" if remaining >= 0 else f"Over budget by {_fmt(abs(remaining), currency)}"
        summary.append(f"- **Remaining budget:** {_fmt(remaining, currency)} (**{status}**)")

    return (
        "| Expense Category | Estimated Amount | Cost per Person |\n"
        "| --- | --- | --- |\n"
        + "\n".join(rows)
        + f"\n| **Total** | **{_fmt(total_est, currency)}** | **{_fmt(per_person, currency)}** |\n\n"
        + "\n".join(summary)
        + "\n\n*Note: All amounts are rough estimates, not verified live prices.*"
    )


if __name__ == "__main__":
    print(estimate_budget("Jaipur", "Chennai", 3, 2, "₹25,000"))

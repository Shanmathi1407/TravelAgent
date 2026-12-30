"""Budget Agent: budget-first 4-category expense estimates with honest feasibility check."""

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


def _parse_budget(budget: str) -> float | None:
    raw = re.sub(r"(?i)\b(?:inr|rs\.?)\b", "", budget.strip()).replace("₹", "").replace(",", "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*([kKlL]?)", raw)
    if not m:
        return None
    val, unit = float(m.group(1)), m.group(2).lower()
    if unit == "k":
        val *= 1_000
    elif unit == "l":
        val *= 100_000
    return val


def _fmt(amount: float) -> str:
    n = round(amount)
    return f"-₹{abs(n):,}" if n < 0 else f"₹{n:,}"


def _clean_text(val: object) -> str:
    return re.sub(r"\s*<br\s*/?>\s*", " · ", str(val or "").replace("\n", " "), flags=re.I).strip()


def _fit_within_budget(amounts: dict[str, int], limit: int) -> dict[str, int]:
    """Scale amounts down slightly only for small rounding overshoots so sum <= limit."""
    total = sum(amounts.values())
    if total <= limit or total == 0:
        return amounts
    ratio = limit / total
    return {k: int(amounts[k] * ratio) for k in amounts}


def estimate_budget(destination: str, starting_location: str, days: int, travellers: int, budget: str) -> str:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "your_groq_api_key_here":
        raise ValueError("GROQ_API_KEY is missing in Travel/.env.")

    user_total = _parse_budget(budget)
    nights = max(days - 1, 1)
    trav_count = max(travellers, 1)
    budget_inr = _fmt(user_total) if user_total is not None else budget
    prompt = (
        f"You are doing BUDGET-FIRST trip planning in INDIAN RUPEES (INR / ₹) for all {trav_count} traveller(s) combined:\n"
        f"- Destination: {destination}\n"
        f"- Duration: {days} day(s) ({nights} night(s))\n"
        f"- Travellers: {trav_count}\n"
        f"- User's total budget (MAIN CONSTRAINT, in INR): {budget_inr}\n"
        f"- Currency: ALWAYS Indian Rupees (INR / ₹) — NEVER use USD ($), EUR (€), or GBP (£). Convert international destination costs into realistic INR.\n\n"
        "Expense rules (ONLY these 4 categories — NO flights or intercity travel):\n"
        "- accommodation: hotel, hostel, or room expenses for all nights and rooms needed\n"
        "- food: breakfast, lunch and dinner for everyone\n"
        "- transportation: local travelling expenses only\n"
        "- activities: sightseeing and entry fees\n\n"
        "Budget-first planning rules:\n"
        "- Match the travel tier to the user's budget for this trip duration and group size:\n"
        "  * Low budget: economical (hostels/budget guesthouses, street/local eateries, public transit, free/low-cost sights).\n"
        "  * Medium budget: comfortable mid-range (3-star hotels, sit-down local restaurants, cabs/autos, main paid attractions).\n"
        "  * High budget: upscale/comfort (4-star hotels, nicer restaurants, private car/driver, full experiences) — still staying <= the user's total budget.\n"
        "- Do NOT use fixed percentages — reflect realistic market costs for the chosen tier, destination, duration, and group size.\n"
        "- Do NOT invent fake or unrealistically cheap prices just to fit the budget.\n"
        "- If the user's budget CAN realistically cover an economical trip, set feasible=true and keep (accommodation + food + transportation + activities) <= the user's total budget.\n"
        "- If the user's budget is GENUINELY TOO LOW even for bare-bones economical options, set feasible=false, put the MINIMUM realistic economical estimates in the 4 categories, and briefly explain why in feasibility_note.\n\n"
        "Return ONLY a JSON object with keys:\n"
        '- "feasible": boolean\n'
        '- "feasibility_note": string (empty if feasible, short honest explanation if not, using ₹ for any amounts)\n'
        '- "accommodation", "food", "transportation", "activities": non-negative whole numbers in INDIAN RUPEES (INR).'
    )
    res = Groq(api_key=api_key).chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": "You are a realistic, budget-first travel cost planner returning strict JSON only."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
        max_tokens=500,
        reasoning_effort="low",
        response_format={"type": "json_object"},
    )
    raw_json = (res.choices[0].message.content or "{}").strip()
    m = re.search(r"\{[\s\S]*\}", raw_json)
    try:
        data = json.loads(m.group(0) if m else raw_json)
    except json.JSONDecodeError as exc:
        raise ValueError("Budget Agent returned invalid data. Please try again.") from exc

    amounts = {k: max(0, round(float(data.get(k, 0)))) for k, _, _ in CATEGORIES}
    raw_total = sum(amounts.values())
    feasible = bool(data.get("feasible", True))

    if user_total is not None:
        limit = max(0, round(user_total))
        if feasible and raw_total > limit:
            if raw_total <= limit * 1.10:
                amounts = _fit_within_budget(amounts, limit)
            else:
                feasible = False
    else:
        limit = None

    total_est = sum(amounts.values())
    per_person = total_est / trav_count
    rows = [
        f"| **{label}** ({desc}) | {_fmt(amounts[key])} | {_fmt(amounts[key] / trav_count)} |"
        for key, label, desc in CATEGORIES
    ]

    if limit is not None and not feasible:
        shortfall = max(0, total_est - limit)
        main_key = max(amounts, key=lambda k: amounts[k])
        main_label = next(label for k, label, _ in CATEGORIES if k == main_key)
        note = _clean_text(data.get("feasibility_note")) or (
            f"Even economical options for {days} day(s) and {trav_count} traveller(s) in {destination} typically cost more than {_fmt(limit)}."
        )
        output = (
            f"> **Budget Too Low — Not Feasible as Entered**\n"
            f"> {note}\n"
            f"> Main expense driving the cost: **{main_label}** ({_fmt(amounts[main_key])}).\n\n"
            "| Expense Category | Min. Realistic Estimate | Cost per Person |\n"
            "| --- | --- | --- |\n"
            + "\n".join(rows)
            + f"\n| **Minimum Realistic Total** | **{_fmt(total_est)}** | **{_fmt(per_person)}** |\n\n"
            + f"- **User's total budget:** {_fmt(limit)}\n"
            + f"- **Minimum realistic estimated amount:** {_fmt(total_est)}\n"
            + f"- **Additional budget needed:** {_fmt(shortfall)}\n"
            + f"- **Cost per person (minimum estimate):** {_fmt(per_person)}"
        )
    else:
        summary = [
            f"- **User's total budget:** {_fmt(limit) if limit is not None else budget}",
            f"- **Total estimated expenses:** {_fmt(total_est)}",
            f"- **Cost per person:** {_fmt(per_person)}",
        ]
        if limit is not None:
            remaining = max(0, limit - total_est)
            summary.append(f"- **Remaining budget:** {_fmt(remaining)} (**Within budget**)")
        output = (
            "| Expense Category | Estimated Amount | Cost per Person |\n"
            "| --- | --- | --- |\n"
            + "\n".join(rows)
            + f"\n| **Total** | **{_fmt(total_est)}** | **{_fmt(per_person)}** |\n\n"
            + "\n".join(summary)
        )

    return output + "\n\n*Note: All amounts are rough estimates in Indian Rupees (₹), not verified live prices.*"


if __name__ == "__main__":
    print(estimate_budget("Jaipur", "Chennai", 3, 2, "₹25,000"))

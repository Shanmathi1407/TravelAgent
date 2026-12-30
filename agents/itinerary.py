"""Itinerary Agent: builds a geographically grouped day-wise schedule table."""

import os
import re
from pathlib import Path
from dotenv import load_dotenv
from groq import Groq

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
GROQ_MODEL = (os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b").strip()


def create_itinerary(destination: str, days: int, destination_suggestions: str, budget_plan: str = "") -> str:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "your_groq_api_key_here":
        raise ValueError("GROQ_API_KEY is missing in Travel/.env.")
    budget_ctx = f"\nBudget context:\n{budget_plan}\n" if budget_plan else ""
    prompt = (
        f"Create a realistic {days}-day itinerary for {destination} using the full attraction list below:\n"
        f"{destination_suggestions}\n{budget_ctx}\n"
        "Planning rules:\n"
        f"- Cover every day from Day 1 to Day {days}; aim for 3–4 activities per full day when practical, keeping Day 1 (arrival) and Day {days} (departure) genuinely lighter (avoid long out-of-town day-trips on departure day).\n"
        "- Use the provided attractions without repeating places or inventing unnecessary ones. If fewer fit realistically, prioritize realism.\n"
        "- Group nearby attractions in the same zone/area on the same day to avoid back-and-forth travel; do not pair distant locations just to fill a day.\n"
        "- Include approximate road travel time from the previous stop (and approx. ferry/transfer duration for island destinations — do NOT invent exact ferry clock times).\n"
        "- For each activity include: place name, short description, approx. duration, and approx. travel time from previous stop. Include reasonable meal breaks (matched to the budget; avoid luxury restaurants on tight budgets) and rest time.\n"
        "- Place time-sensitive activities sensibly (e.g., sunsets, markets, and light-and-sound shows in Evening; forts/hikes in Morning) when reliable.\n"
        "- Do not invent live prices or ferry fares; remind briefly at the end to verify timings, schedules, and entry fees.\n\n"
        "Output format:\n"
        "- Start with a short 1-line note on pace/area grouping, then ALWAYS output ONE clean Markdown table with this exact header row:\n"
        "  | Day | Morning | Afternoon | Evening |\n"
        "  | --- | --- | --- | --- |\n"
        "- Put one row per day (Day 1 through Day {days}). Inside each cell, separate multiple items with ' · ' — NEVER output HTML tags like <br>.\n"
        "- Add a short closing reminder to confirm timings and travel/ferry schedules."
    ).replace("{days}", str(days))
    res = Groq(api_key=api_key).chat.completions.create(
        model=GROQ_MODEL,
        messages=[{"role": "system", "content": "You are a practical travel itinerary planner skilled in geographic routing and realistic pacing."}, {"role": "user", "content": prompt}],
        temperature=0.3, max_tokens=min(4096, 1500 + days * 350), reasoning_effort="low",
    )
    text = (res.choices[0].message.content or "").strip()
    text = re.sub(r"\s*<br\s*/?>\s*", " · ", text, flags=re.I)
    return re.sub(r"(\|)[ \t]*\r?\n(?:[ \t]*\r?\n)+(?=[ \t]*\|)", r"\1\n", text)


if __name__ == "__main__":
    sample = (
        "Zone A (Old City): City Palace (2h), Jantar Mantar (1h), Hawa Mahal (45m), Johari Bazaar (1.5h), Bapu Bazaar (1h). "
        "Zone B (Amber Hills): Amber Fort (2.5h), Jaigarh Fort (1.5h), Jal Mahal viewpoint (30m). "
        "Zone C (Central/South): Albert Hall Museum (1.5h), Birla Mandir (1h), Chokhi Dhani dinner (2.5h)."
    )
    print(create_itinerary("Jaipur", 3, sample))

"""Itinerary Agent: returns structured day-wise Morning/Afternoon/Evening schedule with model fallback."""

import json
import os
import re
from pathlib import Path
from dotenv import load_dotenv
from groq import Groq, RateLimitError

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
GROQ_MODEL = (os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b").strip()
FALLBACK_MODEL = "openai/gpt-oss-20b"


def _clean(val: object) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<br\s*/?>", " · ", str(val or ""), flags=re.I)).strip()


def _call_json(client: Groq, messages: list[dict], max_tokens: int) -> dict:
    models = list(dict.fromkeys([GROQ_MODEL, FALLBACK_MODEL]))
    last_err = None
    for model in models:
        try:
            res = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0.3,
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
            raise ValueError("Could not parse itinerary data. Please try again.") from exc
    raise last_err


def _format_itinerary_md(days_list: list[dict], pace_note: str, reminder: str) -> str:
    lines = []
    if pace_note:
        lines.append(f"*{pace_note}*\n")
    lines.append("| Day | Morning | Afternoon | Evening |")
    lines.append("| --- | --- | --- | --- |")
    for d in days_list:
        lines.append(f"| **{d['day'].replace('|', '/')}** | {d['morning'].replace('|', '/')} | {d['afternoon'].replace('|', '/')} | {d['evening'].replace('|', '/')} |")
    if reminder:
        lines.append(f"\n*{reminder}*")
    return "\n".join(lines)


def create_itinerary_full(destination: str, days: int, destination_suggestions: str, budget_plan: str = "") -> tuple[str, dict]:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "your_groq_api_key_here":
        raise ValueError("GROQ_API_KEY is missing in Travel/.env.")
    budget_ctx = f"\nBudget context:\n{budget_plan}\n" if budget_plan else ""
    prompt = (
        f"Create a realistic {days}-day itinerary for {destination} using the full attraction list below:\n"
        f"{destination_suggestions}\n{budget_ctx}\n"
        "Planning rules:\n"
        f"- Cover every day from Day 1 to Day {days}; aim for 3–4 activities per full day when practical, keeping Day 1 (arrival) and Day {days} (departure) genuinely lighter.\n"
        "- Use the provided attractions without repeating places or inventing unnecessary ones.\n"
        "- Group nearby attractions in the same zone/area on the same day to avoid back-and-forth travel.\n"
        "- Include approximate road travel time from the previous stop (and approx. ferry/transfer duration for island destinations — do NOT invent exact ferry clock times).\n"
        "- Include place name, short description, approx. duration, meal breaks (matched to the budget), and rest time.\n"
        "- Place time-sensitive activities sensibly (e.g., sunsets, markets, light-and-sound shows in Evening; forts/hikes in Morning).\n"
        "- Never invent live prices or ferry fares. Never use HTML tags like <br>; separate multiple items inside a slot with ' · '.\n\n"
        "Return ONLY a JSON object with keys:\n"
        '- "pace_note": 1 short sentence summarizing the pace/area grouping\n'
        f'- "days": array of EXACTLY {days} objects, each with "day" (e.g. "Day 1 – Arrival & Old City"), "morning", "afternoon", "evening" strings\n'
        '- "reminder": 1 short closing sentence reminding to verify opening hours, entry fees, and transport schedules.'
    )
    data = _call_json(
        Groq(api_key=api_key),
        [
            {"role": "system", "content": "You are a practical travel itinerary planner skilled in geographic routing and realistic pacing. Return strict JSON only."},
            {"role": "user", "content": prompt},
        ],
        max_tokens=min(4096, 1500 + days * 350),
    )

    days_list = []
    for idx, d in enumerate(data.get("days") or [], 1):
        if not isinstance(d, dict):
            continue
        days_list.append({
            "day": _clean(d.get("day") or f"Day {idx}"),
            "morning": _clean(d.get("morning") or "—"),
            "afternoon": _clean(d.get("afternoon") or "—"),
            "evening": _clean(d.get("evening") or "—"),
        })

    pace_note = _clean(data.get("pace_note"))
    reminder = _clean(data.get("reminder")) or "Verify current opening hours, entry fees, and transport schedules before departure."
    structured = {"pace_note": pace_note, "days": days_list, "reminder": reminder}
    return _format_itinerary_md(days_list, pace_note, reminder), structured


def create_itinerary(destination: str, days: int, destination_suggestions: str, budget_plan: str = "") -> str:
    return create_itinerary_full(destination, days, destination_suggestions, budget_plan)[0]


if __name__ == "__main__":
    sample = "Zone A (Old City): City Palace (2h), Jantar Mantar (1h), Hawa Mahal (45m), Johari Bazaar (1.5h). Zone B (Amber Hills): Amber Fort (2.5h), Jaigarh Fort (1.5h), Jal Mahal (30m)."
    print(create_itinerary("Jaipur", 3, sample))

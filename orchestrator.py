"""LangGraph Orchestrator: coordinates all 4 travel agents into one plan."""

import os
from pathlib import Path
from typing import TypedDict

from dotenv import load_dotenv
from groq import Groq
from langgraph.graph import END, START, StateGraph

from agents.budget import estimate_budget
from agents.destination import suggest_destinations
from agents.hotel import suggest_hotels
from agents.itinerary import create_itinerary

load_dotenv(Path(__file__).resolve().parent / ".env")
GROQ_MODEL = (os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b").strip()


class TravelState(TypedDict, total=False):
    destination: str
    starting_location: str
    days: int
    travellers: int
    budget: str
    destinations: str
    budget_plan: str
    itinerary: str
    hotels: str
    travel_tips: str


def combine_node(s: TravelState) -> dict:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "your_groq_api_key_here":
        raise ValueError("GROQ_API_KEY is missing in Travel/.env.")
    prompt = (
        f"Give 5 to 7 concise, practical travel tips for a {s['days']}-day trip from {s['starting_location']} "
        f"to {s['destination']} for {s['travellers']} traveller(s) with a total budget of {s['budget']}.\n"
        "Cover local transport, packing/weather awareness, safety, booking advice, and saving money.\n"
        "Do not invent live prices or real-time alerts. Remind the user to verify current prices, "
        "timings, and travel advisories before departure. Format as concise bullet points."
    )
    res = Groq(api_key=api_key).chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": "You are an honest, practical travel advisor."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=800,
    )
    return {"travel_tips": (res.choices[0].message.content or "").strip()}


graph = StateGraph(TravelState)
graph.add_node("destination", lambda s: {"destinations": suggest_destinations(s["destination"], s["days"])})
graph.add_node("budget", lambda s: {"budget_plan": estimate_budget(s["destination"], s["starting_location"], s["days"], s["travellers"], s["budget"])})
graph.add_node("itinerary", lambda s: {"itinerary": create_itinerary(s["destination"], s["days"], s["destinations"], s["budget_plan"])})
graph.add_node("hotel", lambda s: {"hotels": suggest_hotels(s["destination"], s["days"], s["travellers"], s["budget"], s["budget_plan"])})
graph.add_node("combine", combine_node)

graph.add_edge(START, "destination")
graph.add_edge(START, "budget")
graph.add_edge("destination", "itinerary")
graph.add_edge("budget", "itinerary")
graph.add_edge("destination", "hotel")
graph.add_edge("budget", "hotel")
graph.add_edge("itinerary", "combine")
graph.add_edge("hotel", "combine")
graph.add_edge("combine", END)
travel_graph = graph.compile()


def plan_trip(destination: str, starting_location: str, days: int, travellers: int, budget: str) -> dict:
    """Run the LangGraph workflow and return the complete travel plan."""
    trip = {"destination": destination.strip(), "starting_location": starting_location.strip(), "days": int(days), "travellers": int(travellers), "budget": budget.strip()}
    result = travel_graph.invoke(trip)
    return {"trip": trip, **{k: result.get(k, "") for k in ("destinations", "budget_plan", "itinerary", "hotels", "travel_tips")}}


if __name__ == "__main__":
    plan = plan_trip("Jaipur", "Chennai", 3, 2, "₹25,000")
    for k in ("destinations", "budget_plan", "itinerary", "hotels", "travel_tips"):
        print(f"\n=== {k.upper()} ===\n{plan[k]}")

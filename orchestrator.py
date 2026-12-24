"""LangGraph Orchestrator: coordinates all 4 travel agents into one complete plan."""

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

GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")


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


def destination_node(state: TravelState) -> dict:
    return {"destinations": suggest_destinations(state["destination"], state["days"])}


def budget_node(state: TravelState) -> dict:
    return {
        "budget_plan": estimate_budget(
            state["destination"],
            state["starting_location"],
            state["days"],
            state["travellers"],
            state["budget"],
        )
    }


def itinerary_node(state: TravelState) -> dict:
    return {
        "itinerary": create_itinerary(
            state["destination"],
            state["days"],
            state["destinations"],
        )
    }


def hotel_node(state: TravelState) -> dict:
    return {
        "hotels": suggest_hotels(
            state["destination"],
            state["days"],
            state["travellers"],
            state["budget"],
            state["budget_plan"],
        )
    }


def combine_node(state: TravelState) -> dict:
    """Generate concise travel tips from the combined trip context."""
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "your_groq_api_key_here":
        raise ValueError("GROQ_API_KEY is missing in Travel/.env.")

    prompt = (
        f"Give 5 to 7 concise, practical travel tips for a {state['days']}-day trip "
        f"from {state['starting_location']} to {state['destination']} "
        f"for {state['travellers']} traveller(s) with a total budget of {state['budget']}.\n"
        "Cover local transport, packing/weather awareness, safety, booking advice, and saving money.\n"
        "Do not invent live prices or real-time alerts. Remind the user to verify current prices, "
        "timings, and travel advisories before departure.\n"
        "Keep it clean and formatted as concise bullet points."
    )

    client = Groq(api_key=api_key)
    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": "You are an honest, practical travel advisor."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=800,
    )
    return {"travel_tips": (response.choices[0].message.content or "").strip()}


def build_graph():
    graph = StateGraph(TravelState)
    graph.add_node("destination", destination_node)
    graph.add_node("budget", budget_node)
    graph.add_node("itinerary", itinerary_node)
    graph.add_node("hotel", hotel_node)
    graph.add_node("combine", combine_node)

    # Destination and Budget run independently in parallel
    graph.add_edge(START, "destination")
    graph.add_edge(START, "budget")

    # Itinerary uses Destination output; Hotel uses Destination + Budget output
    graph.add_edge("destination", "itinerary")
    graph.add_edge("destination", "hotel")
    graph.add_edge("budget", "hotel")

    # Combine all outputs into one complete travel plan
    graph.add_edge("itinerary", "combine")
    graph.add_edge("hotel", "combine")
    graph.add_edge("combine", END)

    return graph.compile()


travel_graph = build_graph()


def plan_trip(
    destination: str,
    starting_location: str,
    days: int,
    travellers: int,
    budget: str,
) -> dict:
    """Run the multi-agent LangGraph workflow and return the complete travel plan."""
    result = travel_graph.invoke(
        {
            "destination": destination.strip(),
            "starting_location": starting_location.strip(),
            "days": int(days),
            "travellers": int(travellers),
            "budget": budget.strip(),
        }
    )
    return {
        "trip": {
            "destination": result["destination"],
            "starting_location": result["starting_location"],
            "days": result["days"],
            "travellers": result["travellers"],
            "budget": result["budget"],
        },
        "destinations": result.get("destinations", ""),
        "budget_plan": result.get("budget_plan", ""),
        "itinerary": result.get("itinerary", ""),
        "hotels": result.get("hotels", ""),
        "travel_tips": result.get("travel_tips", ""),
    }


if __name__ == "__main__":
    plan = plan_trip("Jaipur", "Chennai", 3, 2, "₹25,000")
    for section in ("destinations", "budget_plan", "itinerary", "hotels", "travel_tips"):
        print(f"\n=== {section.upper()} ===\n{plan[section]}")

"""LangGraph Orchestrator: coordinates all 3 travel agents with structured JSON outputs."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from agents.budget import estimate_budget_full
from agents.destination import suggest_destinations_full
from agents.itinerary import create_itinerary_full


class TravelState(TypedDict, total=False):
    destination: str
    starting_location: str
    days: int
    travellers: int
    budget: str
    destinations: str
    attraction_cards: list[dict]
    attraction_note: str
    local_food: list[dict]
    budget_plan: str
    budget_data: dict
    itinerary: str
    itinerary_data: dict


def destination_node(s: TravelState) -> dict:
    md, cards, foods, note = suggest_destinations_full(s["destination"], s["days"])
    return {"destinations": md, "attraction_cards": cards, "local_food": foods, "attraction_note": note}


def budget_node(s: TravelState) -> dict:
    md, data = estimate_budget_full(s["destination"], s["starting_location"], s["days"], s["travellers"], s["budget"])
    return {"budget_plan": md, "budget_data": data}


def itinerary_node(s: TravelState) -> dict:
    md, data = create_itinerary_full(s["destination"], s["days"], s["destinations"], s["budget_plan"])
    return {"itinerary": md, "itinerary_data": data}


graph = StateGraph(TravelState)
graph.add_node("destination", destination_node)
graph.add_node("budget", budget_node)
graph.add_node("itinerary", itinerary_node)

graph.add_edge(START, "destination")
graph.add_edge(START, "budget")
graph.add_edge("destination", "itinerary")
graph.add_edge("budget", "itinerary")
graph.add_edge("itinerary", END)
travel_graph = graph.compile()


def plan_trip(destination: str, starting_location: str, days: int, travellers: int, budget: str) -> dict:
    """Run the LangGraph workflow and return both structured and Markdown travel outputs."""
    trip = {
        "destination": destination.strip(),
        "starting_location": starting_location.strip(),
        "days": int(days),
        "travellers": int(travellers),
        "budget": budget.strip(),
    }
    result = travel_graph.invoke(trip)
    return {
        "trip": trip,
        "destinations": result.get("destinations", ""),
        "attraction_cards": result.get("attraction_cards", []),
        "attraction_note": result.get("attraction_note", ""),
        "budget_plan": result.get("budget_plan", ""),
        "budget_data": result.get("budget_data", {}),
        "itinerary": result.get("itinerary", ""),
        "itinerary_data": result.get("itinerary_data", {}),
        "local_food": result.get("local_food", []),
    }


if __name__ == "__main__":
    plan = plan_trip("Jaipur", "Chennai", 3, 2, "₹25,000")
    print(f"Attractions: {len(plan['attraction_cards'])}, Foods: {len(plan['local_food'])}, Days: {len(plan['itinerary_data'].get('days', []))}")

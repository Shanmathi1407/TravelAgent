"""LangGraph Orchestrator: coordinates all 3 travel agents into one plan."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from agents.budget import estimate_budget
from agents.destination import suggest_destinations
from agents.itinerary import create_itinerary


class TravelState(TypedDict, total=False):
    destination: str
    starting_location: str
    days: int
    travellers: int
    budget: str
    destinations: str
    budget_plan: str
    itinerary: str


graph = StateGraph(TravelState)
graph.add_node("destination", lambda s: {"destinations": suggest_destinations(s["destination"], s["days"])})
graph.add_node("budget", lambda s: {"budget_plan": estimate_budget(s["destination"], s["starting_location"], s["days"], s["travellers"], s["budget"])})
graph.add_node("itinerary", lambda s: {"itinerary": create_itinerary(s["destination"], s["days"], s["destinations"], s["budget_plan"])})

graph.add_edge(START, "destination")
graph.add_edge(START, "budget")
graph.add_edge("destination", "itinerary")
graph.add_edge("budget", "itinerary")
graph.add_edge("itinerary", END)
travel_graph = graph.compile()


def plan_trip(destination: str, starting_location: str, days: int, travellers: int, budget: str) -> dict:
    """Run the LangGraph workflow and return the complete travel plan."""
    trip = {"destination": destination.strip(), "starting_location": starting_location.strip(), "days": int(days), "travellers": int(travellers), "budget": budget.strip()}
    result = travel_graph.invoke(trip)
    return {"trip": trip, **{k: result.get(k, "") for k in ("destinations", "budget_plan", "itinerary")}}


if __name__ == "__main__":
    plan = plan_trip("Jaipur", "Chennai", 3, 2, "₹25,000")
    for k in ("destinations", "budget_plan", "itinerary"):
        print(f"\n=== {k.upper()} ===\n{plan[k]}")

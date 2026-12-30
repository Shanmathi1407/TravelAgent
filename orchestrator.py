"""LangGraph Orchestrator: coordinates all 3 travel agents into one plan."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from agents.budget import estimate_budget
from agents.destination import suggest_destinations_and_food
from agents.itinerary import create_itinerary


class TravelState(TypedDict, total=False):
    destination: str
    starting_location: str
    days: int
    travellers: int
    budget: str
    destinations: str
    local_food: list[dict]
    budget_plan: str
    itinerary: str


def destination_node(s: TravelState) -> dict:
    destinations, local_food = suggest_destinations_and_food(s["destination"], s["days"])
    return {"destinations": destinations, "local_food": local_food}


graph = StateGraph(TravelState)
graph.add_node("destination", destination_node)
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
    return {
        "trip": trip,
        "destinations": result.get("destinations", ""),
        "budget_plan": result.get("budget_plan", ""),
        "itinerary": result.get("itinerary", ""),
        "local_food": result.get("local_food", []),
    }


if __name__ == "__main__":
    plan = plan_trip("Jaipur", "Chennai", 3, 2, "₹25,000")
    for k in ("destinations", "budget_plan", "itinerary"):
        print(f"\n=== {k.upper()} ===\n{plan[k]}")
    print(f"\n=== LOCAL FOOD ({len(plan['local_food'])}) ===")
    for f in plan["local_food"]:
        print(f"- {f['name']}: {f['description']}")

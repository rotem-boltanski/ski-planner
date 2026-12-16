"""Compare routes on the toy resort for different skier profiles."""

from pathlib import Path

from ski_planner.graph import load_graph
from ski_planner.profile import Discipline, Profile
from ski_planner.routing import shortest_path

DATA = Path(__file__).resolve().parent.parent / "data" / "toy_resort.json"

PROFILES = {
    "ski level 1": Profile(Discipline.SKI, 1),
    "ski level 3": Profile(Discipline.SKI, 3),
    "ski level 5": Profile(Discipline.SKI, 5),
    "snowboard level 3": Profile(Discipline.SNOWBOARD, 3),
}

TRIPS = [
    ("base", "top"),
    ("top", "base"),
    ("top", "lake"),
    ("restaurant", "ridge"),
    ("restaurant", "cliff"),
]

graph = load_graph(DATA)

for start, goal in TRIPS:
    print(f"== {start} -> {goal} ==")
    for name, profile in PROFILES.items():
        result = shortest_path(graph, start, goal, profile)
        if result is None:
            print(f"  {name:18} no route")
        else:
            minutes, path = result
            print(f"  {name:18} {minutes:5.1f} min  {' > '.join(path)}")
    print()

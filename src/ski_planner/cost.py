"""Cost of using an edge for a given skier profile."""

from ski_planner.graph import Edge
from ski_planner.profile import ALLOWED_DIFFICULTIES, SPEED_FACTOR, Discipline, Profile

# Snowboarders are slower on easy runs (flat parts) and on drag lifts.
SNOWBOARD_EASY_RUN_FACTOR = 1.2
SNOWBOARD_DRAG_LIFT_FACTOR = 1.25
EASY_DIFFICULTIES = {"green", "blue"}
DRAG_LIFT_TYPES = {"drag", "drag_lift", "platter", "t-bar"}


def edge_cost(edge: Edge, profile: Profile) -> float | None:
    """Return the minutes this edge takes for this skier, or None if it cannot be used."""
    # Never use an edge unless we know it is open.
    if edge.status != "open":
        return None

    minutes = edge.minutes

    # Walks (short transfers): same time for everyone.
    if edge.type == "walk":
        return minutes

    # Lifts: same time for everyone, except snowboarders on drag lifts.
    if edge.type == "lift":
        if profile.discipline == Discipline.SNOWBOARD and edge.lift_type in DRAG_LIFT_TYPES:
            minutes = minutes * SNOWBOARD_DRAG_LIFT_FACTOR
        return minutes

    # Runs: the skier must be allowed on this difficulty.
    if edge.difficulty is None or edge.difficulty not in ALLOWED_DIFFICULTIES[profile.level]:
        return None

    # Better skiers are faster. Snowboarders are slower on easy runs.
    minutes = minutes * SPEED_FACTOR[profile.level]
    if profile.discipline == Discipline.SNOWBOARD and edge.difficulty in EASY_DIFFICULTIES:
        minutes = minutes * SNOWBOARD_EASY_RUN_FACTOR

    return minutes

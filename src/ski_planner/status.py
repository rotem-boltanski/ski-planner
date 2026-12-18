"""Which status should an edge have on a given day?

Today we use the real (live) status. For a FUTURE day nobody can know, so
we assume the normal case: everything is open. The caller must tell the
user clearly that this is an assumption (see PLANNING_NOTE).
"""

from dataclasses import replace
from datetime import date

from ski_planner.graph import Edge

PLANNING_NOTE = (
    "Planning mode: every lift and run is assumed open (a normal day). "
    "Check the real status on the day."
)


def status_for_day(edge: Edge, day: date, today: date) -> str:
    """Return "open", "closed" or "unknown" for this edge on this day."""
    if day < today:
        raise ValueError("cannot plan a day in the past")
    if day == today:
        return edge.status  # live status; "unknown" stays unknown
    return "open"  # future day: assumption, never a fact


def edge_for_day(edge: Edge, day: date, today: date) -> Edge:
    """Return a copy of the edge carrying the status to use on that day."""
    return replace(edge, status=status_for_day(edge, day, today))

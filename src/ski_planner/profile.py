from dataclasses import dataclass
from enum import StrEnum


class Discipline(StrEnum):
    SKI = "ski"
    SNOWBOARD = "snowboard"


@dataclass(frozen=True)
class Profile:
    discipline: Discipline
    level: int  # 1 (beginner) to 5 (expert)

    def __post_init__(self):
        if not isinstance(self.discipline, Discipline):
            raise ValueError(f"invalid discipline: {self.discipline!r}")
        if not (1 <= self.level <= 5):
            raise ValueError(f"invalid level: {self.level!r}")


ALLOWED_DIFFICULTIES = {
    1: {"green"},
    2: {"green", "blue"},
    3: {"green", "blue", "red"},
    4: {"green", "blue", "red", "black"},
    5: {"green", "blue", "red", "black", "double black"},
}

SPEED_FACTOR = {
    1: 1.6,
    2: 1.4,
    3: 1.0,
    4: 0.9,
    5: 0.8,
}

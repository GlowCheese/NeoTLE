import time
from enum import Enum
from dataclasses import dataclass

_NONSTANDARD_INDICATORS = [
    "wild", "fools", "surprise", "unknown", "friday", "testing",
    "q#", "marathon", "kotlin", "onsite", "experimental", "abbyy"
]

@dataclass
class Contest:
    """
    Represent a Codeforces contest.
    https://codeforces.com/apiHelp/objects#Contest

    Attributes
    ----------
    - id (`int`): ID of the contest
    - name (`str`): Name of the contest
    - type (`Contest.Type`): CF, IOI or ICPC
    - phase (`Contest.Phase`): Phase of the contest
    - duration (`int`): Duration of the contest
    - startTime (`int`): Start time of the contest
    """
    class Phase(Enum):
        BEFORE = 0
        CODING = 1
        FINISHED = 2
        SYSTEM_TEST = 3
        PENDING_SYSTEM_TEST = 4

    class Type(Enum):
        CF = 0
        IOI = 1
        ICPC = 2

    id: int
    name: str
    type: Type
    phase: Phase
    duration: int
    startTime: int

    @staticmethod
    def from_dict(contest: dict):
        return Contest(
            id=contest["id"],
            name=contest["name"],
            type=Contest.Type[contest["type"]],
            phase=Contest.Phase[contest["phase"]],
            duration=contest["durationSeconds"],
            startTime=contest["startTimeSeconds"]
        )

    @property
    def endTime(self) -> int:
        return self.startTime + self.duration
    
    @property
    def url(self) -> str:
        return f'https://codeforces.com/contest/{self.id}'
    
    @property
    def register_url(self) -> str:
        return f'https://codeforces.com/contests/{self.id}'
    
    @property
    def is_nonstandard(self) -> bool:
        return any(
            indicator in self.name.lower()
            for indicator in _NONSTANDARD_INDICATORS
        )
    
    @property
    def remainingTime(self) -> str:
        return self.endTime - time.time()
    
    def __str__(self) -> str:
        return f"{self.id} - {self.name}"
    
    def __hash__(self) -> int:
        return hash(self.id)
    
    def __eq__(self, other) -> bool:
        if not isinstance(other, Contest):
            return False
        return self.id == other.id
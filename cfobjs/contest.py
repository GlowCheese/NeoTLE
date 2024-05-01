import time
from dataclasses import dataclass

_NONSTANDARD_INDICATORS = [
    "wild", "fools", "surprise", "unknown", "friday", "testing",
    "q#", "marathon", "kotlin", "onsite", "experimental", "abbyy"
]

@dataclass
class Contest:
    id: int
    name: str
    type: str
    phase: str
    duration: int
    startTime: int

    PHASES = [
        "BEFORE", "CODING", "FINISHED",
        "PENDING_SYSTEM_TEST", "SYSTEM_TEST"
    ]
    TYPES = ["CF", "IOI", "ICPC"]

    @staticmethod
    def from_dict(contest: dict):
        return Contest(
            id=contest["id"],
            name=contest["name"],
            type=contest["type"],
            phase=contest["phase"],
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
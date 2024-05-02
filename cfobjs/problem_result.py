from enum import Enum
from dataclasses import dataclass

@dataclass
class ProblemResult:
    class Type(Enum):
        FINAL = 0
        PRELIMINARY = 1

    points: float
    penalty: int | None
    rejected: int
    type: Type

    @staticmethod
    def from_dict(result: dict):
        return ProblemResult(
            points=result["points"],
            penalty=result.get("penalty"),
            rejected=result["rejectedAttemptCount"],
            type=ProblemResult.Type[result["type"]],
        )
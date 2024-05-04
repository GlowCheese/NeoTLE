from enum import Enum
from dataclasses import dataclass


@dataclass
class ProblemResult:
    """
    Represents a cell in contest standings.
    https://codeforces.com/apiHelp/objects#ProblemResult

    Attributes
    ----------
    - points (`float`): 1114
    - penalty (`int | None`): None
    - rejected (`int`): 4
    - type (`ProblemResult.Type`): FINAL
    """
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

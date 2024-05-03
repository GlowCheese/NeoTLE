from enum import Enum
from dataclasses import dataclass

@dataclass
class ProblemResult:
    """
    Represents a cell in contest standings.
    https://codeforces.com/apiHelp/objects#ProblemResult

    Attributes
    ----------
    - points (`float`)
    - penalty (`int | None`): ICPC only
    - rejected (`int`): Incorrect subsmisions
    - type (`ProblemResult.Type`)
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
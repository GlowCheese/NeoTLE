from .party import Party
from dataclasses import dataclass
from .problem_result import ProblemResult

@dataclass 
class RanklistRow:
    """
    Represents a row in contest standings.
    https://codeforces.com/apiHelp/objects#RanklistRow
    
    Attributes
    ----------
    - party (`Party`)
    - rank (`int`): 60
    - points (`int`): 4513
    - penalty (`int`): 0
    - results (`list[ProblemResult]`)
    """

    party: Party
    rank: int
    points: int 
    penalty: int 
    results: list[ProblemResult]

    @staticmethod
    def from_dict(row: dict):
        return RanklistRow(
            party=Party.from_dict(row["party"]),
            rank=row["rank"],
            points=row["points"],
            penalty=row["penalty"],
            results=[
                ProblemResult.from_dict(result)
                for result in row["problemResults"]
            ]
        )
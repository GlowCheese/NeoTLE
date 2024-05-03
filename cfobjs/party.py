from enum import Enum
from dataclasses import dataclass

@dataclass
class Party:
    """
    Represents a party, participating in a contest.
    https://codeforces.com/apiHelp/objects#ProblemResult

    Attributes
    ----------
    - contestId (`int`): 104017
    - type (`Party.Type`): VIRTUAL
    - ghost (`bool`): false
    - members (`list[str]`): ["DylanSmith", "Kuroni"]
    - teamId (`int | None`): 153551
    - teamName (`str | None`): "UT trollers"
    """
    class Type(Enum):
        MANAGER = "+manager"
        VIRTUAL = "+virtual"
        PRACTICE = "+practice"
        CONTESTANT = "+contest"
        OUT_OF_COMPETITION = "+outofcomp"

    contestId: int | None
    members: list[str]
    type: Type
    teamId: int | None
    teamName: str | None
    ghost: bool

    @staticmethod
    def from_dict(party: dict):
        return Party(
            contestId=party.get("contestId"),
            members=[member["handle"] for member in party["members"]],
            type=Party.Type[party["participantType"]],
            teamId=party.get("teamId"),
            teamName=party.get("teamName"),
            ghost=party.get("ghost", False),
        )    
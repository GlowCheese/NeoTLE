from enum import Enum
from .party import Party
from .problem import Problem
from dataclasses import dataclass

@dataclass
class Submission:
    """
    Represents a Codeforces submission.
    https://codeforces.com/apiHelp/objects#Submission

    Attributes
    ----------
    - id (`int`): 256537678
    - contestId (`int`): 1956
    - party (`Party`):
    - problem (`Problem`):
    - language (`str`): C++17 (GCC 7-32)
    - verdict (`Verdict`): OK
    - solveTime (`int`): 7102
    - creationTime (`int`): 1713026002
    """

    class Verdict(Enum):
        OK = "+ac"
        WRONG_ANSWER = "+wa"
        RUNTIME_ERROR = "+rte"
        COMPILATION_ERROR = "+ce"
        TIME_LIMIT_EXCEEDED = "+tle"
        MEMORY_LIMIT_EXCEEDED = "+mle"

    id: int
    contestId: int
    problem: Problem
    party: Party
    language: str
    verdict: Verdict | None
    solveTime: int
    creationTime: int

    @staticmethod
    def from_dict(sub: dict):
        try:
            verdict = sub.get("verdict")
            verdict = Submission.Verdict[verdict]
        except KeyError:
            verdict = None
        return Submission(
            id=sub["id"],
            contestId=sub["contestId"],
            problem=Problem.from_dict(sub["problem"]),
            party=Party.from_dict(sub["author"]),
            language=sub["programmingLanguage"],
            verdict=verdict,
            solveTime=sub["relativeTimeSeconds"],
            creationTime=sub["creationTimeSeconds"]
        )
    
    @staticmethod
    def classify_by_type(
        submissions: list["Submission"]
    ) -> dict[str, list["Submission"]]:
        subs_by_type = {sub_type: [] for sub_type in Party.Type}
        for submission in submissions:
            subs_by_type[submission.author.type].append(submission)
        return subs_by_type
    
    @staticmethod
    def classify_by_contest(
        submissions: list["Submission"]
    ) -> dict[int, list["Submission"]]:
        contest_ids = set(sub.contestId for sub in submissions)
        subs_by_contest = {contest: [] for contest in contest_ids}
        for submission in submissions:
            subs_by_contest[submission.contestId].append(submission)
        return subs_by_contest
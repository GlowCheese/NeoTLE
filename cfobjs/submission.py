from enum import Enum
from .party import Party
from .problem import Problem
from dataclasses import dataclass

@dataclass
class Submission:
    class Verdict(Enum):
        AC = "+ok"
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
    verdict: Verdict
    solveTime: int
    creationTime: int

    @staticmethod
    def from_dict(sub: dict):
        if verdict := sub.get("verdict"):
            verdict = Submission.Verdict[verdict]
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
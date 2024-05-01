import logging
import disnake
from .time_utils import *
from cfobjs import Problem
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class Member:
    handle: str


@dataclass
class Party:
    contestId: int
    members: list[Member]
    participantType: str
    teamId: int
    teamName: str
    ghost: bool
    room: int
    startTimeSeconds: int

    PARTICIPANT_TYPES = "CONTESTANT PRACTICE VIRTUAL MANAGER OUT_OF_COMPETITION".split()


@dataclass
class Submission:
    id: int
    contestId: int
    problem: Problem
    author: Party
    programmingLanguage: str
    verdict: str
    creationTimeSeconds: int
    relativeTimeSeconds: int
    
    @staticmethod
    def classify_by_type(submissions: list) -> dict[str, list]:
        subs_by_type = {sub_type: [] for sub_type in Party.PARTICIPANT_TYPES}
        for submission in submissions:
            assert isinstance(submission, Submission)
            subs_by_type[submission.author.participantType].append(submission)
        return subs_by_type
    
    @staticmethod
    def classify_by_contest(submissions: list) -> dict[int, list]:
        subs_by_contest = {contest_id: [] for contest_id in set(sub.contestId for sub in submissions)}
        for submission in submissions:
            assert isinstance(submission, Submission)
            subs_by_contest[submission.contestId].append(submission)
        return subs_by_contest


@dataclass
class ProblemResult:
   points: float 
   penalty: int 
   rejectedAttemptCount: int 
   type: str 
   bestSubmissionTimeSeconds: int 


@dataclass 
class RanklistRow:
   party: Party
   rank: int
   points: int 
   penalty: int 
   problemResults: list[ProblemResult]


@dataclass
class RatingChange:
    contestId: int
    contestName: str
    handle: str
    rank: int
    ratingUpdateTimeSeconds: int
    oldRating: int
    newRating: int

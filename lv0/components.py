import logging
import disnake
from .time_utils import *
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class Member:
    handle: str


@dataclass
class Problem:
    contestId: int
    index: str
    name: str
    type: str
    points: float
    rating: int
    tags: list[str]

    @property
    def alias(self) -> str:
        return f'{self.contestId}{self.index}'

    @property
    def long_name(self) -> str:
        return f'{self.alias}. {self.name}'

    @property
    def url(self) -> str:
        return f'https://codeforces.com/contest/{self.contestId}/problem/{self.index}'

    def matching_tags(self, query_tags) -> list[str]:
        matches = set()
        for query_tag in query_tags:
            if query_tag in self.tags:
                matches.add(query_tag)
        return list(matches)

    def all_tag_matched(self, query_tags) -> bool:
        return len(query_tags) == len(self.matching_tags(query_tags))
    
    def __hash__(self):
        return hash(self.alias)
    
    def __eq__(self, other):
        if isinstance(other, Problem):
            return self.alias == other.alias
        return False
    
    
@dataclass
class ProblemStatistics:
    contestId: int
    index: str
    solvedCount: int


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


_NONSTANDARD_CONTEST_INDICATORS = \
    "wild fools surprise unknown friday q# testing" \
    "marathon kotlin onsite experimental abbyy".split()

@dataclass
class Contest:
    id: int
    name: str
    startTimeSeconds: int
    durationSeconds: int
    type: str
    phase: str
    preparedBy: str

    PHASES = 'BEFORE CODING PENDING_SYSTEM_TEST SYSTEM_TEST FINISHED'.split()

    @property
    def end_time(self) -> int:
        return self.startTimeSeconds + self.durationSeconds

    @property
    def url(self) -> str:
        return f'https://codeforces.com/contest/{self.id}'

    @property
    def register_url(self) -> str:
        return f'https://codeforces.com/contests/{self.id}'
    
    @property
    def is_nonstandard(self) -> bool:
        return any(indicator in self.name.lower() for indicator in _NONSTANDARD_CONTEST_INDICATORS)

    def duration_format(self):
        return pretty_time_format(self.durationSeconds, always_seconds=False)

    def remaining_time(self):
        return pretty_time_format(self.end_time - time.time(), always_seconds=False)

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

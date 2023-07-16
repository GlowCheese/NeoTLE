from util.cf_common import *
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

@dataclass
class User:
    handle: str
    firstName: str
    lastName: str
    country: str
    city: str
    organization: str
    contribution: int
    rating: int
    maxRating: int
    lastOnlineTimeSeconds: int
    registrationTimeSeconds: int
    friendOfCount: int
    titlePhoto: str

    @property
    def effective_rating(self):
        if not self.rating: return 800
        return round(max(800, min(3500, self.rating)), -2)
    
    @property
    def rank(self):
        return rating2rank(self.rating)

    @property
    def url(self):
        return f'https://codeforces.com/profile/{self.handle}'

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
    def alias(self):
        return f'{self.contestId}{self.index}'

    @property
    def url(self):
        return f'https://codeforces.com/contest/{self.contestId}/problem/{self.index}'
    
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

    PARTICIPANT_TYPES = 'CONTESTANT PRACTICE VIRTUAL MANAGER OUT_OF_COMPETITION'.split()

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
    def end_time(self):
        return self.startTimeSeconds + self.durationSeconds

    @property
    def url(self):
        return f'https://codeforces.com/contest/{self.id}'

    @property
    def register_url(self):
        return f'https://codeforces.com/contests/{self.id}'

@dataclass
class Submission:
    id: int
    contestId: int
    problem: Problem
    author: str
    programmingLanguage: str
    verdict: str
    creationTimeSeconds: int
    relativeTimeSeconds: int

@dataclass
class ProblemResult:
   points: float 
   penalty: int 
   rejectedAttemptCount:int 
   type:str 
   bestSubmissionTimeSeconds:int 

@dataclass 
class RanklistRow:
   party:Party
   rank:int
   points:int 
   penalty:int 
   problemResults:list[ProblemResult]
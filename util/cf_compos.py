import logging

from typing import Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# local imports
from util.common_utils import *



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
    def opt_rating(self) -> int:
        if not self.rating: return 800
        return round(max(800, min(3500, self.rating)), -2)
    
    @property
    def rank(self) -> Rank:
        return rating2rank(self.rating)
    
    @property
    def color(self) -> disnake.Colour:
        return get_rating_color(self.rating)

    @property
    def url(self):
        return f'https://codeforces.com/profile/{self.handle}'
    
    @property
    def ratingrank(self):
        return 'Unrated' if self.rating == 0 \
        else f"{str(self.rating)} ({self.rank.title_abbr})" 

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

    def tag_matches_or(self, query_tags) -> Optional[list[str]]:
        """If any query tag is a substring of any problem tag, returns a list of matched tags."""
        matches = set()
        for query_tag in query_tags:
            curmatch = [tag for tag in self.tags if query_tag in tag]
            if not curmatch: 
                continue
            matches.update(curmatch)
        if len(matches) == 0:
            return None
        return list(matches)

    def tag_matches(self, query_tags) -> Optional[list[str]]:
        """If every query tag is a substring of any problem tag, returns a list of matched tags."""
        matches = set()
        for query_tag in query_tags:
            curmatch = [tag for tag in self.tags if query_tag in tag]
            if not curmatch:
                return None
            matches.update(curmatch)
        return list(matches)
    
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
    def end_time(self) -> int:
        return self.startTimeSeconds + self.durationSeconds

    @property
    def url(self) -> str:
        return f'https://codeforces.com/contest/{self.id}'

    @property
    def register_url(self) -> str:
        return f'https://codeforces.com/contests/{self.id}'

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
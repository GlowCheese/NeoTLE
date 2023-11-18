import logging

from typing import List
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
    tags: List[str]

    @property
    def alias(self) -> str:
        return f'{self.contestId}{self.index}'

    @property
    def long_name(self) -> str:
        return f'{self.alias}. {self.name}'

    @property
    def url(self) -> str:
        return f'https://codeforces.com/contest/{self.contestId}/problem/{self.index}'

    def matching_tags(self, query_tags) -> List[str]:
        matches = set()
        for query_tag in query_tags:
            if query_tag in self.tags:
                matches.add(query_tag)
        return list(matches)

    def all_tag_matched(self, query_tags) -> bool:
        return len(query_tags) == len(self.matching_tags(query_tags))
    
    @staticmethod
    def filter(
        problems: List,
        *,
        min_rating: int = 800,
        max_rating: int = 3500,
        tags: List[str] = [],
        excluded: List[str] = [],
        strict: bool = False,
        mini: bool = False,
    ):
        clone = problems.copy()
        problems.clear()

        for problem in clone:
            assert isinstance(problem, Problem)
            if "*special" in problem.tags: continue
            if problem.rating < min_rating: continue
            if problem.rating > max_rating: continue
            if problem.matching_tags(excluded): continue
            if strict and not problem.all_tag_matched(tags): continue
            if not strict and tags and not problem.matching_tags(tags): continue
            
            problems.append(problem)

        if mini and problems:
            min_rating = min(problem.rating for problem in problems)

            l = 0
            for p in problems:
                if p.rating == min_rating:
                    problems[l] = p
                    l += 1
            problems[l:] = []
        
    
@dataclass
class ProblemStatistics:
    contestId: int
    index: str
    solvedCount: int

@dataclass
class Party:
    contestId: int
    members: List[Member]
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

    @staticmethod
    def filter(
        submissions: List,
        *,
        since: int = None,
        rated: bool = False,
        verdict: str = None,
        unique: bool = False,
        partyType: str = None,
        min_rating: int = 800,
        max_rating: int = 3500,
        tags: List[str] = None,
        partyInclude: List[str] = None,
        partyExclude: List[str] = None,
    ):
        clone, vis = submissions.copy(), set()
        submissions.clear()  

        for s in clone:
            assert isinstance(s, Submission)
            if rated and not s.problem.rating: continue
            if verdict and s.verdict != verdict: continue
            if unique and s.problem.alias in vis: continue
            if rated and s.problem.rating < min_rating: continue
            if rated and s.problem.rating > max_rating: continue
            if since and s.creationTimeSeconds < since: continue
            if partyType and s.author.participantType != partyType: continue
            if tags is not None and not s.problem.all_tag_matched(tags): continue
            if partyExclude and s.author.participantType in partyExclude: continue
            if partyInclude and s.author.participantType not in partyInclude: continue

            if unique: vis.add(s.problem.alias)
            submissions.append(s)
    
    @staticmethod
    def classify_by_type(submissions: List) -> dict[str, List]:
        subs_by_type = {sub_type: [] for sub_type in Party.PARTICIPANT_TYPES}
        for submission in submissions:
            assert isinstance(submission, Submission)
            subs_by_type[submission.author.participantType].append(submission)
        return subs_by_type
    
    @staticmethod
    def classify_by_contest(submissions: List) -> dict[int, List]:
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
   problemResults: List[ProblemResult]

@dataclass
class RatingChange:
    contestId: int
    contestName: str
    handle: str
    rank: int
    ratingUpdateTimeSeconds: int
    oldRating: int
    newRating: int

    @staticmethod
    def filter(
        changes: List, *,
        since: int = None,
        handles: List[str] = None
    ):
        clone = changes.copy()
        changes.clear()

        for change in clone:
            assert isinstance(change, RatingChange)
            if since and change.ratingUpdateTimeSeconds < since: continue
            if handles is not None and change.handle not in handles: continue
            changes.append(change)
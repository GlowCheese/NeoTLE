import logging
import disnake
from .time_utils import *
from dataclasses import dataclass
from cfobjs import Problem, ProblemResult, Party

logger = logging.getLogger(__name__)


@dataclass
class Member:
    handle: str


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

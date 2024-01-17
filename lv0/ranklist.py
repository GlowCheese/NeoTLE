from .components import *
from .error_handler import *
from .ratingcalc import *


class Ranklist:
    def __init__(
        self, contest: Contest,
        problems: list[Problem],
        standings: list[RanklistRow],
        is_rated: bool = False
    ):
        self.contest = contest
        self.is_rated = is_rated
        self.problems = problems
        self.standings = standings

        self.standing_by_id: dict[str, RanklistRow] = {}
        for row in self.standings:
            self.standing_by_id[self.get_id(row)] = row

        self.deltas_status: str = None
        self.delta_by_handle: dict[str, int] = None

    
    def get_id(self, row: RanklistRow):
        if row.party.ghost:
            return row.party.teamName
        else:
            return row.party.teamId or row.party.members[0].handle


    def set_deltas(self, delta_by_handle: dict[str, int]):
        if not self.is_rated:
            raise ContestNotRatedError(self.contest)

        self.deltas_status = 'Final'
        self.delta_by_handle = delta_by_handle.copy()


    def predict(self, current_rating: list[int]):
        if not self.is_rated:
            raise ContestNotRatedError(self.contest)
        
        standings = [(id, row.points, row.penalty, current_rating[id])
                     for id, row in self.standing_by_id.items() if id in current_rating]
        if standings:
            self.delta_by_handle = RatingCalculator(standings).fetch()
        self.deltas_status = 'Predicted'


    def get_delta(self, handle: str) -> int:
        if not self.is_rated:
            raise ContestNotRatedError(self.contest)
        if handle not in self.standing_by_id:
            raise HandleNotPresentError(self.contest, handle)
        return self.delta_by_handle.get(handle)


    def get_standing_row(self, handle: str) -> RanklistRow:
        try:
            return self.standing_by_id[handle]
        except KeyError:
            raise HandleNotPresentError(self.contest, handle)

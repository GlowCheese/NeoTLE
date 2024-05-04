import time

from .contest import Contest
from .problem import Problem
from .ranklist_row import RanklistRow
from lv0.ratingcalc import RatingCalculator
from lv0.error_handler import OrdinaryWarning


class ContestNotRated(OrdinaryWarning):
    def __init__(self, contest: Contest):
        super().__init__(f"Contest `{contest.name}` is not rated!")


class HandleNotPresent(OrdinaryWarning):
    def __init__(self, contest: Contest, handle):
        super().__init__(
            f"Handle `{handle}` not present "
            f"in contest `{contest.name}`"
        )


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
        self.cache_time = int(time.time())

        self.rows_by_id: dict[str, RanklistRow] = {}
        for row in self.standings:
            if row.party.ghost:
                row_id = row.party.teamName
            else:
                row_id = row.party.teamId or row.party.members[0]
            self.rows_by_id[row_id] = row

        self.deltas_status: str = None
        self.delta_by_handle: dict[str, int] = None

    def set_deltas(self, delta_by_handle: dict[str, int]):
        if not self.is_rated:
            raise ContestNotRated(self.contest)

        self.deltas_status = 'Final'
        self.delta_by_handle = delta_by_handle.copy()

    def predict(self, current_rating: list[int]):
        if not self.is_rated:
            raise ContestNotRated(self.contest)

        standings = [(id, row.points, row.penalty, current_rating[id])
                     for id, row in self.rows_by_id.items() if id in current_rating]
        if standings:
            self.delta_by_handle = RatingCalculator(standings).fetch()
        self.deltas_status = 'Predicted'

    def get_delta(self, handle: str) -> int:
        if not self.is_rated:
            raise ContestNotRated(self.contest)
        if handle not in self.rows_by_id:
            raise HandleNotPresent(self.contest, handle)
        return self.delta_by_handle.get(handle)

    def get_row(self, handle: str) -> RanklistRow:
        try:
            return self.rows_by_id[handle]
        except KeyError:
            raise HandleNotPresent(self.contest, handle)

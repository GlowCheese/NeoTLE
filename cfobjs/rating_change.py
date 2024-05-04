from dataclasses import dataclass


@dataclass
class RatingChange:
    contestId: int
    contestName: str
    handle: str
    rank: int
    updateTime: int
    oldRating: int
    newRating: int

    @staticmethod
    def from_dict(row: dict):
        return RatingChange(
            contestId=row["contestId"],
            contestName=row["contestName"],
            handle=row["handle"],
            rank=row["rank"],
            updateTime=row["ratingUpdateTimeSeconds"],
            oldRating=row["oldRating"],
            newRating=row["newRating"],
        )

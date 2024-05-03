import disnake
from dataclasses import dataclass
from .rank import Rank, rating2color

@dataclass
class User:
    """
    Represents a user on Codeforces
    
    Attributes
    ----------
    - handle (`str`): GlowCheese
    - rank (`Rank`): Master
    - rating (`int`): 2182
    - avatar (`str`): url of titlePhoto
    - contribution (`int`): 55
    - country (`str | None`): "Vietnam"
    - lastOnline (`int`): 1714698608
    """

    handle: str
    rank: Rank
    rating: int
    avatar: str
    contribution: int
    country: str | None
    lastOnline: int

    @staticmethod
    def from_dict(user: dict):
        rating = user.get("rating", 0)
        return User(
            handle=user["handle"],
            rank=Rank.from_rating(rating),
            rating=rating,
            avatar=user["titlePhoto"],
            contribution=user["contribution"],
            country=user.get("country"),
            lastOnline=user["lastOnlineTimeSeconds"]
        )
    
    @property
    def color(self) -> disnake.Color:
        return rating2color(self.rating)
    
    @property
    def url(self):
        base = "https://codeforces.com/profile/{}"
        return base.format(self.handle)
    
    @property
    def opt_rating(self) -> int:
        if not self.rating: return 800
        return round(max(800, min(3500, self.rating)), -2)

    def __str__(self) -> str:
        return f"{self.handle} ({self.rating})"
    
    def __hash__(self) -> int:
        return hash(self.handle)
    
    def __eq__(self, other) -> bool:
        if not isinstance(other, User):
            return False
        return self.handle == other.handle
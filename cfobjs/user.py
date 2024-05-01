from .rank import *
from dataclasses import dataclass

@dataclass
class User:
    handle: str
    rank: Rank
    rating: int
    avatar: str
    contribution: int
    country: str | None
    lastOnline: int

    @staticmethod
    def from_dict(user_dict: dict):
        rating = user_dict.get('rating', 0)
        return User(
            handle=user_dict['handle'],
            rank=rating2rank(rating),
            rating=rating,
            avatar=user_dict['titlePhoto'],
            contribution=user_dict['contribution'],
            country=user_dict.get('country'),
            lastOnline=user_dict["lastOnlineTimeSeconds"]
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
import disnake
from dataclasses import dataclass

@dataclass
class Rank:
    """
    Represents a Codeforces rank.
    
    Attributes
    ----------
    - low, high (`int`)
    - title (`str`): "Master"
    - abbr (`str`): "M"
    - color_graph (`str`)
    - color_embed (`int`)
    """
    low: int
    high: int
    title: str
    abbr: str
    color_graph: str
    color_embed: int

    @staticmethod
    def from_rating(rating: int):
        for rank in RANKS:
            if rank.low <= rating < rank.high:
                return rank
        else:
            raise ValueError

    def __str__(self):
        return self.title
    
    def __hash__(self) -> int:
        return hash(self.title)
    
    def __eq__(self, other) -> bool:
        if not isinstance(other, Rank):
            return False
        return self.title == other.title

RANKS = (
    Rank(-999, 1,    "Unrated",                   "U",   "#101010", 0x101010),
    Rank(   1, 1200, "Newbie",                    "N",   "#CCCCCC", 0x808080),
    Rank(1200, 1400, "Pupil",                     "P",   "#77FF77", 0x008000),
    Rank(1400, 1600, "Specialist",                "S",   "#77DDBB", 0x03a89e),
    Rank(1600, 1900, "Expert",                    "E",   "#AAAAFF", 0x0000ff),
    Rank(1900, 2100, "Candidate Master",          "CM",  "#FF88FF", 0xaa00aa),
    Rank(2100, 2300, "Master",                    "M",   "#FFCC88", 0xff8c00),
    Rank(2300, 2400, "International Master",      "IM",  "#FFBB55", 0xf57500),
    Rank(2400, 2600, "Grandmaster",               "GM",  "#FF7777", 0xff3030),
    Rank(2600, 3000, "International Grandmaster", "IGM", "#FF3333", 0xff0000),
    Rank(3000, 9999, "Legendary Grandmaster",     "LGM", "#AA0000", 0xcc0000)
)
    
def rating2color(rating: int) -> disnake.Color:
    rank = Rank.from_rating(rating)
    return disnake.Colour(rank.color_embed)
from dataclasses import dataclass

@dataclass
class Problem:
    contestId: int
    index: str
    name: str
    rating: int | None
    tags: list[str]
    solvedCount: int

    @staticmethod
    def from_dict(prob: dict):
        return Problem(
            contestId=prob["contestId"],
            index=prob["index"],
            name=prob["name"],
            rating=prob.get("rating"),
            tags=prob["tags"],
            solvedCount=prob.get("solvedCount", 0)
        )

    @property
    def long_name(self) -> str:
        return f'{str(self)}. {self.name}'

    @property
    def url(self) -> str:
        return f'https://codeforces.com/contest/{self.contestId}/problem/{self.index}'
    
    def __str__(self) -> str:
        return f'{self.contestId}{self.index}'

    def __hash__(self):
        return hash(str(self))
    
    def __eq__(self, other):
        if not isinstance(other, Problem):
            return False
        return str(self) == str(other)
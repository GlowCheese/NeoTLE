from lv0.common import translate_tags
from lv0.time_utils import parse_date
from lv0.error_handler import InvalidArgument
from cfobjs import Party, Problem, RatingChange, Submission


class SubFilter:
    def __init__(self, args: str = None):
        self.rated: bool = False
        self.unique: bool = False
        self.types: list[Party.Type] = []
        self.verdicts: list[Submission.Verdict] = []
        self.tags: set[str] = set()
        self.handles: list[str] = []
        self.notags = set(["*special"])
        self.dlo, self.dhi = 0, 10**10
        self.rlo, self.rhi = 800, 3500

        if args:
            self.parse_args(args)

    def parse_args(self, args: str) -> list[str]:
        rest = []
        for arg in args.split():
            try:
                if arg[0] == "+":
                    if len(arg) == 1:
                        continue
                    if arg == "+rated":
                        self.rated = True
                    elif arg == "+unique":
                        self.unique = True
                    elif arg[1:] in Party.Type:
                        self.types.append(Party.Type(arg[1:]))
                    elif arg[1:] in Submission.Verdict:
                        self.verdicts.append(Submission.Verdict(arg[1:]))
                    elif tags := translate_tags([arg[1:]]):
                        self.tags.update(tags)
                    else:
                        rest.append(arg)
                elif arg[0] == "!":
                    if len(arg) == 1:
                        continue
                    self.handles.append(arg[1:])
                elif arg[0] == "~":
                    if len(arg) == 1:
                        continue
                    elif tags := translate_tags([arg[1:]]):
                        self.notags.update(tags)
                    else:
                        rest.append(arg)
                elif arg[0:3] == "d<=":
                    if len(arg) == 3:
                        continue
                    self.dhi = min(self.dhi, parse_date(arg[3:]))
                elif arg[0:3] == "d>=":
                    if len(arg) == 3:
                        continue
                    self.dlo = max(self.dlo, parse_date(arg[3:]))
                elif arg[0:4] == "df<=":
                    if len(arg) == 4:
                        continue
                    self.dhi = min(self.dhi, float(arg[4:]))
                elif arg[0:4] == "df>=":
                    if len(arg) == 4:
                        continue
                    self.dlo = max(self.dlo, float(arg[4:]))
                elif arg[0:3] == "r<=":
                    if len(arg) == 3:
                        continue
                    self.rated = True
                    self.rhi = min(self.rhi, int(arg[3:]))
                elif arg[0:3] == "r>=":
                    if len(arg) == 3:
                        continue
                    self.rated = True
                    self.rlo = max(self.rlo, int(arg[3:]))
                else:
                    rest.append(arg)
            except Exception as e:
                raise InvalidArgument(arg) from e

        self.tags -= self.notags
        return rest

    def parse(self, arr: list) -> list:
        if not arr:
            return arr
        if isinstance(arr[0], Problem):
            return self._parse_problems(arr)
        if isinstance(arr[0], RatingChange):
            return self._parse_rating_changes(arr)
        if isinstance(arr[0], Submission):
            return self._parse_submissions(arr)

    def _parse_problems(self, problems: list[Problem]):
        clone = problems.copy()
        problems.clear()

        for p in clone:
            if self.rated and not p.rating:
                continue
            if self.rated and p.rating < self.rlo:
                continue
            if self.rated and p.rating > self.rhi:
                continue
            if set(p.tags) & self.notags:
                continue
            if not self.tags.issubset(set(p.tags)):
                continue
            problems.append(p)

        return problems

    def _parse_rating_changes(
        self, rating_changes: list[RatingChange]
    ) -> list[RatingChange]:
        clone = rating_changes.copy()
        rating_changes.clear()

        for r in clone:
            if r.newRating < self.rlo:
                continue
            if r.newRating > self.rhi:
                continue
            if r.updateTime < self.dlo:
                continue
            if r.updateTime > self.dhi:
                continue
            if self.handles and r.handle not in self.handles:
                continue
            rating_changes.append(r)

        return rating_changes

    def _parse_submissions(
            self,
            submissions: list[Submission]) -> list[Submission]:
        clone, vis = submissions.copy(), set()
        submissions.clear()

        for s in clone:
            if self.unique and str(s.problem) in vis:
                continue

            if s.creationTime < self.dlo:
                continue
            if s.creationTime > self.dhi:
                continue
            if self.rated and not s.problem.rating:
                continue
            if self.rated and s.problem.rating < self.rlo:
                continue
            if self.rated and s.problem.rating > self.rhi:
                continue

            if set(s.problem.tags) & set(self.notags):
                continue
            if not self.tags.issubset(set(s.problem.tags)):
                continue
            if self.verdicts and s.verdict not in self.verdicts:
                continue
            if self.types and s.party.type not in self.types:
                continue
            if self.handles and s.party.members[0] not in self.handles:
                continue

            submissions.append(s)
            if self.unique:
                vis.add(str(s.problem))

        return submissions

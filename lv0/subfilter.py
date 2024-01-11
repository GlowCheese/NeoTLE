from lv0.components import *
from lv0.common import translate_tags
from lv0.time_utils import parse_date


class SubFilter:
    def __init__(self, args: str = None):
        self.rated = False
        self.unique = False
        self.types = []
        self.verdicts = []
        self.tags = []
        self.handles = []
        self.notags = ["*special"]
        self.dlo, self.dhi = 0, 10**10
        self.rlo, self.rhi = 800, 3500

        if args: self.parse(args)

    def parse(self, args: str):
        args = args.split()
        rest = []

        for arg in args:
            if arg == '+rated':
                self.rated = True
            elif arg == '+unique':
                self.unique = True
            elif arg == '+ac':
                self.verdicts.append('OK')
            elif arg == '+wa':
                self.verdicts.append('WRONG_ANSWER')
            elif arg == '+tle':
                self.verdicts.append('TIME_LIMIT_EXCEEDED')
            elif arg == '+mle':
                self.verdicts.append('MEMORY_LIMIT_EXCEEDED')
            elif arg == '+rte':
                self.verdicts.append('RUNTIME_ERROR')
            elif arg == '+ce':
                self.verdicts.append('COMPILATION_ERROR')
            elif arg == '+contest':
                self.types.append('CONTESTANT')
            elif arg == '+practice':
                self.types.append('PRACTICE')
            elif arg == '+virtual':
                self.types.append('VIRTUAL')
            elif arg[0] == '!':
                if len(arg) == 1: continue
                self.handles.append(arg[1:])
            elif arg[0] == '+':
                if len(arg) == 1: continue
                self.tags.append(arg[1:])
            elif arg[0] == '~':
                if len(arg) == 1: continue
                self.notags.append(arg[1:])
            elif arg[0:3] == 'd<=':
                if len(arg) == 3: continue
                self.dhi = min(self.dhi, parse_date(arg[3:]))
            elif arg[0:3] == 'd>=':
                if len(arg) == 3: continue
                self.dlo = max(self.dlo, parse_date(arg[3:]))
            elif arg[0:4] == 'df<=':
                if len(arg) == 4: continue
                self.dhi = min(self.dhi, float(arg[4:]))
            elif arg[0:4] == 'df>=':
                if len(arg) == 4: continue
                self.dlo = max(self.dlo, float(arg[4:]))
            elif arg[0:3] == 'r<=':
                if len(arg) == 3: continue
                self.rated = True
                self.rhi = min(self.rhi, int(arg[3:]))
            elif arg[0:3] == 'r>=':
                if len(arg) == 3: continue
                self.rated = True
                self.rlo = max(self.rlo, int(arg[3:]))
            else:
                rest.append(arg)

        self.tags = translate_tags(self.tags)
        self.notags = translate_tags(self.notags)
        self.tags = list(set(self.tags) - set(self.notags))

        return rest
    

    def filter_problems(self, problems: list[Problem]) -> list[Problem]:
        clone = problems.copy()
        problems.clear()

        for p in clone:
            if self.rated and not p.rating: continue
            if self.rated and p.rating < self.rlo: continue
            if self.rated and p.rating > self.rhi: continue

            if p.matching_tags(self.notags): continue
            if not p.all_tag_matched(self.tags): continue

            problems.append(p)

        return problems


    def filter_submissions(self, submissions: list[Submission]) -> list[Submission]:
        clone, vis = submissions.copy(), set()
        submissions.clear()

        for s in clone:
            if self.unique and s.problem.alias in vis: continue

            if s.creationTimeSeconds < self.dlo: continue
            if s.creationTimeSeconds > self.dhi: continue
            if self.rated and not s.problem.rating: continue
            if self.rated and s.problem.rating < self.rlo: continue
            if self.rated and s.problem.rating > self.rhi: continue

            if s.problem.matching_tags(self.notags): continue
            if not s.problem.all_tag_matched(self.tags): continue
            if self.verdicts and s.verdict not in self.verdicts: continue
            if self.types and s.author.participantType not in self.types: continue
            if self.handles and s.author.members[0].handle not in self.handles: continue

            submissions.append(s)
            if self.unique: vis.add(s.problem.alias)

        return submissions

    def filter_rating_changes(self, rating_changes: list[RatingChange]) -> list[RatingChange]:
        clone = rating_changes.copy()
        rating_changes.clear()

        for r in clone:
            if r.newRating < self.rlo: continue
            if r.newRating > self.rhi: continue
            if r.ratingUpdateTimeSeconds < self.dlo: continue
            if r.ratingUpdateTimeSeconds > self.dhi: continue
            if self.handles and r.handle not in self.handles: continue

            rating_changes.append(r)

        return rating_changes
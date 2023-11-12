import disnake
import collections
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator

# local imports
from util import cf_api
from util.cf_compos import *
import util.graph_common as gc
from util.common_utils import *
from util.error_handler import *
from database.cache import userdat

def plot(resp: List[List[Submission]], handles: List[str]):
    plt.clf()
    plt.xlabel('Rating')
    plt.ylabel('Minutes spent')

    max_time = 0  # for ylim

    for submissions in resp:
        scatter_points = []  # only matters if +scatter

        solved_by_contest = collections.defaultdict(lambda: [])
        for submission in submissions:
            # [solve_time, problem rating, problem index] for each solved problem
            solved_by_contest[submission.contestId].append([
                submission.relativeTimeSeconds,
                submission.problem.rating,
                submission.problem.index
            ])

        time_by_rating = collections.defaultdict(lambda: [])
        for events in solved_by_contest.values():
            events.sort()
            solved_subproblems = dict()
            last_ac_time = 0

            for (current_ac_time, rating, problem_index) in events:
                time_to_solve = current_ac_time - last_ac_time
                last_ac_time = current_ac_time

                # if there are subproblems, add total time for previous subproblems to current one
                if len(problem_index) == 2 and problem_index[1].isdigit():
                    time_to_solve += solved_subproblems.get(problem_index[0], 0)
                    solved_subproblems[problem_index[0]] = time_to_solve

                time_by_rating[rating].append(time_to_solve / 60)  # in minutes

        for rating in time_by_rating.keys():
            times = time_by_rating[rating]
            time_by_rating[rating] = sum(times) / len(times)

        xs = sorted(time_by_rating.keys())
        ys = [time_by_rating[rating] for rating in xs]

        max_time = max(max_time, max(ys, default=0))
        plt.plot(xs, ys)

    labels = [gc.StrWrap(handle) for handle in handles]
    plt.legend(labels)
    plt.ylim(0, max_time + 5)

    # make xticks divisible by 100
    ticks = plt.gca().get_xticks()
    base = ticks[1] - ticks[0]
    plt.gca().get_xaxis().set_major_locator(MultipleLocator(base = max(base // 100 * 100, 100)))

    return gc.get_current_figure_as_file()

async def fun(
    self, inter: disnake.ApplicationCommandInteraction,
    handles: str, args: str, since: str
):
    await inter.response.defer()

    if handles:
        handles = handles.split()
    else:
        cfuser = userdat.get(user_id=inter.author.id)
        if not cfuser: raise NoHandleSet(inter.author)
        handles = [cfuser.handle]
    
    args = args.split() if args else []
    partyInclude = []
    if '+contest' in args: partyInclude.append('CONTESTANT')
    if '+virtual' in args: partyInclude.append('VIRTUAL')
    since = 0 if not since else parse_date(since)

    resp = [await cf_api.user.status(handle=handle, silent=True) for handle in handles]
    for x in resp: Submission.filter(x, since=since, rated=True, verdict='OK', unique=True,
                                        partyInclude=partyInclude, partyExclude=["PRACTICE"])

    image = plot(resp, handles)

    embed = cf_color_embed(title='Plot of average time spent on a problem')
    attach_image(embed, image)
    set_author_footer(embed, inter.author)
    await inter.edit_original_message(embed=embed, file=image)
import disnake
import matplotlib.pyplot as plt
from disnake.ext import commands

# local imports
from util import cf_api
from util.cf_compos import *
import util.graph_common as gc
from util.error_handler import *
from database.cache import userdat


def get_party_types(args: List[str]):
    partyTypes = []
    if '+contest' in args: args.remove('+contest'); partyTypes.append('CONTESTANT')
    if '+virtual' in args: args.remove('+virtual'); partyTypes.append('VIRTUAL')
    if '+practice' in args: args.remove('+practice'); partyTypes.append('PRACTICE')
    return partyTypes or ['CONTESTANT', 'OUT_OF_COMPETITION', 'VIRTUAL', 'PRACTICE']


def nice_sub_type(types):
    nice_map = {'CONTESTANT':'Contest: {}',
                'OUT_OF_COMPETITION':'Unofficial: {}',
                'VIRTUAL':'Virtual: {}',
                'PRACTICE':'Practice: {}'}
    return [nice_map[t] for t in types]


async def fun(
    self, inter: disnake.ApplicationCommandInteraction,
    handles: str = None, args: str = "", since: str = None,
    min_rating: commands.Range[int, 800, 3500] = 800,
    max_rating: commands.Range[int, 800, 3500] = 3500
):
    await inter.response.defer()

    if handles:
        handles = handles.split()
    else:
        cfuser = userdat.get(user_id=inter.author.id)
        if not cfuser: raise NoHandleSet(inter.author)
        handles = [cfuser.handle]

    args = args.split() if args else []
    partyTypes = get_party_types(args)
    since = 0 if not since else parse_date(since)
    tags = translate_tags([arg[1:] for arg in args])

    all_solved_subs: List[List[Submission]] = []
    for handle in handles:
        submissions = await cf_api.user.status(handle=handle, silent=True)
        Submission.filter(submissions,
                            since=since, verdict='OK', unique=True,
                            min_rating=min_rating, max_rating=max_rating,
                            rated=True, partyInclude=partyTypes, tags=tags)
        if not submissions: raise OrdinaryError(f'No problems solved by `{handle}`')

        all_solved_subs.append(submissions)

    # plot
    plt.clf()
    plt.xlabel('Problem rating')
    plt.ylabel('Number solved')
    if len(handles) == 1:
        # Display solved problem separately by type for a single user.
        handle, solved_by_type = handles[0], Submission.classify(all_solved_subs[0])
        all_ratings = [[sub.problem.rating for sub in solved_by_type[sub_type]]
                        for sub_type in partyTypes]

        nice_names = nice_sub_type(partyTypes)
        labels = [name.format(len(ratings)) for name, ratings in zip(nice_names, all_ratings)]

        step = 100
        # shift the range to center the text
        hist_bins = list(range(min_rating - step // 2, max_rating + step // 2 + 1, step))
        plt.hist(all_ratings, stacked=True, bins=hist_bins, label=labels)
        total = sum(map(len, all_ratings))
        plt.legend(title=f'{handle}: {total}', title_fontsize=plt.rcParams['legend.fontsize'],
                    loc='upper right')

    else:
        all_ratings = [[sub.problem.rating for sub in solved_subs]
                        for solved_subs in all_solved_subs]
        labels = [gc.StrWrap(f'{handle}: {len(ratings)}')
                    for handle, ratings in zip(handles, all_ratings)]

        step = 200 if max_rating - min_rating > 3000 // len(handles) else 100
        hist_bins = list(range(min_rating - step // 2, max_rating + step // 2 + 1, step))
        plt.hist(all_ratings, bins=hist_bins)
        plt.legend(labels, loc='upper right')

    image = gc.get_current_figure_as_file()
    embed = cf_color_embed(title='Histogram of problems solved on Codeforces')
    attach_image(embed, image)
    set_author_footer(embed, inter.author)
    await inter.edit_original_message(embed=embed, file=image)
import logging
import disnake
import itertools
import datetime as dt
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

from typing import List

# local imports
from util import cf_api
import util.graph_common as gc
from util.common_utils import *
from util.error_handler import *
from database.cache import userdat
from util.cf_compos import Submission

logger = logging.getLogger(__name__)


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


def plot(handles: List[str], resp: List[List[Submission]], partyTypes: List[str], phase_time: dt.timedelta):
    plt.clf()
    plt.xlabel('Time')
    plt.ylabel('Number solved')
    if len(handles) == 1:
        handle, submissions = handles[0], resp[0]
        solved_by_type = Submission.classify_by_type(submissions)

        all_times = [[dt.datetime.fromtimestamp(sub.creationTimeSeconds) for sub in solved_by_type[sub_type]]
                        for sub_type in partyTypes]

        nice_names = nice_sub_type(partyTypes)
        labels = [name.format(len(times)) for name, times in zip(nice_names, all_times)]

        dlo = min(itertools.chain.from_iterable(all_times)).date()
        dhi = (dt.datetime.today() + dt.timedelta(days=1)).date()
        phase_cnt = math.ceil((dhi - dlo) / phase_time)
        plt.hist(
            all_times,
            stacked=True,
            label=labels,
            range=(dhi - phase_cnt * phase_time, dhi),
            bins=min(40, phase_cnt))

        total = sum(map(len, all_times))
        plt.legend(title=f'{handle}: {total}', title_fontsize=plt.rcParams['legend.fontsize'])
    else:
        all_times = [[dt.datetime.fromtimestamp(sub.creationTimeSeconds) for sub in solved_subs]
                        for solved_subs in resp]

        labels = [gc.StrWrap(f'{handle}: {len(times)}')
                    for handle, times in zip(handles, all_times)]

        dlo = min(itertools.chain.from_iterable(all_times)).date()
        dhi = (dt.datetime.today() + dt.timedelta(days=1)).date()
        phase_cnt = math.ceil((dhi - dlo) / phase_time)
        plt.hist(
            all_times,
            range=(dhi - phase_cnt * phase_time, dhi),
            bins=min(40 // len(handles), phase_cnt))
        plt.legend(labels)

    locator = mdates.AutoDateLocator()
    plt.gca().xaxis.set_major_locator(locator)
    plt.gca().xaxis.set_major_formatter(mdates.AutoDateFormatter(locator))

    plt.gcf().autofmt_xdate()
    return gc.get_current_figure_as_file()


async def fun(self, inter: disnake.ApplicationCommandInteraction, handles: List[str] = None):
    await inter.response.defer()
    
    phase_time = dt.timedelta(days=1)

    if handles:
        handles = handles.split()
    else:
        cfuser = userdat.get(user_id=inter.author.id)
        if not cfuser: raise NoHandleSet(inter.author)
        handles = [cfuser.handle]

    partyTypes = get_party_types([])
    resp = [await cf_api.user.status(handle=handle, silent=True) for handle in handles]
    for submissions in resp: Submission.filter(submissions, verdict='OK')

    image = plot(handles, resp, partyTypes, phase_time)
    embed = cf_color_embed(title='Histogram of number of solved problems over time')

    attach_image(embed, image)
    set_author_footer(embed, inter.author)
    await inter.send(embed=embed, file=image)
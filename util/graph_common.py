import os
import io
import time
import disnake
import matplotlib

from cycler import cycler
from matplotlib import pyplot as plt

# local imports
import constants



matplotlib.use('agg')
fontprop = matplotlib.font_manager.FontProperties(fname=constants.CJK_REGULAR)
rating_color_cycler = cycler('color', ['#5d4dff', '#009ccc', '#00ba6a', '#b99d27', '#cb2aff'])


class StrWrap:
    def __init__(self, s):
        self.string = s
    def __str__(self):
        return self.string


def get_current_figure_as_file():
    filename = os.path.join(constants.TEMP_DIR, f'tempplot_{time.time()}.png')
    plt.savefig(filename, facecolor=plt.gca().get_facecolor(), bbox_inches='tight', pad_inches=0.25)

    with open(filename, 'rb') as file:
        discord_file = disnake.File(io.BytesIO(file.read()), filename='plot.png')

    os.remove(filename)
    return discord_file


def plot_rating_bg(ranks):
    ymin, ymax = plt.gca().get_ylim()
    bgcolor = plt.gca().get_facecolor()
    for rank in ranks:
        plt.axhspan(rank.low, rank.high, facecolor=rank.color_graph, alpha=0.8, edgecolor=bgcolor, linewidth=0.5)
    plt.ylim(ymin, ymax)
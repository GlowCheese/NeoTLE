import os
import io
import time
import disnake
import constants
import matplotlib
import seaborn as sns

from PIL import Image
from cycler import cycler
import matplotlib.pyplot as plt


matplotlib.use('agg')
plt.rcParams['figure.figsize'] = 7.0, 3.5
sns.set_theme()
options = {
    'axes.edgecolor': '#A0A0C5',
    'axes.spines.top': False,
    'axes.spines.right': False,
}
sns.set_style('darkgrid', options)
fontprop = matplotlib.font_manager.FontProperties(fname=constants.CJK_REGULAR)
rating_color_cycler = cycler(
    'color', ['#5d4dff', '#009ccc', '#00ba6a', '#b99d27', '#cb2aff'])


class StrWrap:
    def __init__(self, s):
        self.string = s

    def __str__(self):
        return self.string


def image_to_file(img: Image):
    filename = os.path.join(constants.TEMP_DIR, f'tempimg_{time.time()}.png')
    img.save(filename)
    with open(filename, 'rb') as file:
        discord_file = disnake.File(
            io.BytesIO(
                file.read()),
            filename='image.png')
    os.remove(filename)
    return discord_file


def get_current_figure_as_file():
    filename = os.path.join(constants.TEMP_DIR, f'tempplot_{time.time()}.png')
    plt.savefig(
        filename,
        facecolor=plt.gca().get_facecolor(),
        bbox_inches='tight',
        pad_inches=0.25)

    with open(filename, 'rb') as file:
        discord_file = disnake.File(
            io.BytesIO(
                file.read()),
            filename='plot.png')

    os.remove(filename)
    return discord_file


def plot_rating_bg(ranks):
    ymin, ymax = plt.gca().get_ylim()
    bgcolor = plt.gca().get_facecolor()
    for rank in ranks:
        plt.axhspan(
            ymin=rank.low, ymax=rank.high,
            facecolor=rank.color_graph,
            alpha=0.8, edgecolor=bgcolor, linewidth=0.5
        )

    locs, labels = plt.xticks()
    for loc in locs:
        plt.axvline(loc, color=bgcolor, linewidth=0.5)
    plt.ylim(ymin, ymax)


def draw_line_graph(*, horz: list, vert: list, mark='o'):
    plt.plot(
        horz, vert, linestyle='-', marker=mark,
        markersize=3, markerfacecolor='white', markeredgewidth=0.5
    )

import time
import math
import disnake

from typing import List
from datetime import datetime
from dataclasses import dataclass

# local imports
from util.error_handler import OrdinaryError


#------------------#
#    RANK UTILS    #
#------------------#

@dataclass
class Rank:
    low: int; high: int
    title: str; title_abbr: str
    color_graph: str; color_embed: str
    
RATED_RANKS = (
    Rank(   1, 1200, 'Newbie',                    'N',   '#CCCCCC', 0x808080),
    Rank(1200, 1400, 'Pupil',                     'P',   '#77FF77', 0x008000),
    Rank(1400, 1600, 'Specialist',                'S',   '#77DDBB', 0x03a89e),
    Rank(1600, 1900, 'Expert',                    'E',   '#AAAAFF', 0x0000ff),
    Rank(1900, 2100, 'Candidate Master',          'CM',  '#FF88FF', 0xaa00aa),
    Rank(2100, 2300, 'Master',                    'M',   '#FFCC88', 0xff8c00),
    Rank(2300, 2400, 'International Master',      'IM',  '#FFBB55', 0xf57500),
    Rank(2400, 2600, 'Grandmaster',               'GM',  '#FF7777', 0xff3030),
    Rank(2600, 3000, 'International Grandmaster', 'IGM', '#FF3333', 0xff0000),
    Rank(3000, 9999, 'Legendary Grandmaster',     'LGM', '#AA0000', 0xcc0000)
)
UNRATED_RANK = Rank(-9999, 1, 'Unrated', 'U', '#101010', 0x101010)

ALL_RANKS = list(RATED_RANKS) + [UNRATED_RANK]
ALL_RANKS_TITLE = [rank.title for rank in RATED_RANKS] + [UNRATED_RANK.title]

def rating2rank(rating) -> Rank:
    for rank in RATED_RANKS:
        if rank.low <= rating < rank.high:
            return rank
    return UNRATED_RANK

def get_rating_color(rating) -> disnake.Colour:
    rank = rating2rank(rating)
    return disnake.Colour(rank.color_embed)


#--------------------------#
#    TIME-RELATED UTILS    #
#--------------------------#

def time_format(seconds):
    seconds = int(seconds)
    days, seconds = divmod(seconds, 86400)
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)
    return days, hours, minutes, seconds

def pretty_time_format(seconds, *, shorten=False, only_most_significant=False, always_seconds=False):
    days, hours, minutes, seconds = time_format(seconds)
    timespec = [
        (days, 'day', 'days'),
        (hours, 'hour', 'hours'),
        (minutes, 'minute', 'minutes'),
    ]
    timeprint = [(cnt, singular, plural) for cnt, singular, plural in timespec if cnt]
    if not timeprint or always_seconds:
        timeprint.append((seconds, 'second', 'seconds'))
    if only_most_significant:
        timeprint = [timeprint[0]]

    def format_(triple):
        cnt, singular, plural = triple
        return f'{cnt}{singular[0]}' if shorten else f'{cnt} {singular if cnt == 1 else plural}'

    return ' '.join(map(format_, timeprint))

def days_ago(t):
    days = (time.time() - t)/(60*60*24)
    if days < 1:
        return 'today'
    if days < 2:
        return 'yesterday'
    return f'{math.floor(days)} days ago'

def parse_date(arg):
    try:
        if len(arg) == 8:
            fmt = '%d%m%Y'
        elif len(arg) == 6:
            fmt = '%m%Y'
        elif len(arg) == 4:
            fmt = '%Y'
        else:
            raise ValueError
        return time.mktime(datetime.strptime(arg, fmt).timetuple())
    except ValueError:
        raise OrdinaryError(f'{arg} is an invalid date argument')
    

#---------------------#
#    MISCELLANEOUS    #
#---------------------#

CF_ALL_TAGS = [
    "2-sat",
    "binary search",
    "bitmasks",
    "brute force",
    "chinese remainder theorem",
    "combinatorics",
    "constructive algorithms",
    "data structures",
    "dfs and similar",
    "divide and conquer",
    "dp",
    "dsu",
    "expression parsing",
    "fft",
    "flows",
    "games",
    "geometry",
    "graph matchings",
    "graphs",
    "greedy",
    "hashing",
    "implementation",
    "interactive",
    "math",
    "matrices",
    "meet-in-the-middle",
    "number theory",
    "probabilities",
    "schedules",
    "shortest paths",
    "sortings",
    "string suffix structures",
    "strings",
    "ternary search",
    "trees",
    "two pointers",
]

def translate_tags(arr: List[str]) -> List[str]:
    result = []
    for tag in CF_ALL_TAGS:
        tmp = tag.split(' ')
        for tag2 in arr:
            if any(t.startswith(tag2) for t in tmp):
                result.append(tag)
                break
    return result

def make_from_dict(classname, json):
    field_vals = [json.get(field.name) for field in classname.__dataclass_fields__.values()]
    return classname(*field_vals) # helper function to convert a json to dictionary
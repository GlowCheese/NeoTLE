import random
import disnake
import itertools

from logging import Logger
from disnake.ext import commands
from typing import TypeVar, List, Any, Set



INF = int(2e9)
EM = "\N{EN SPACE}"
SlashInteraction = disnake.ApplicationCommandInteraction


_intents = disnake.Intents.default()
_intents.members = True
bot = commands.AutoShardedInteractionBot(intents=_intents, shard_count=2)


PROBLEM_TAGS = (
    "2-sat;binary search;bitmasks;brute force;chinese remainder theorem;"
    "combinatorics;constructive algorithms;data structures;dfs and similar;"
    "divide and conquer;dp;dsu;expression parsing;fft;flows;games;geometry;"
    "graph matchings;graphs;greedy;hashing;implementation;interactive;math;"
    "matrices;meet-in-the-middle;number theory;probabilities;schedules;"
    "shortest paths;sortings;string suffix structures;strings;two pointers;"
    "trees;ternary search;*special".split(";")
)


def translate_tags(arr: List[str]) -> Set[str]:
    """Translate a list of str into their actual tags."""
    result = set()
    if "string" in arr:
        result.add("strings")
        arr.remove("string")
    if "graph" in arr:
        result.add("graphs")
        arr.remove("graph")
    if "bfs" in arr:
        result.add("dfs and similar")
        arr.remove("bfs")

    for fixed in PROBLEM_TAGS:
        tags = fixed.split()
        for prefix in arr:
            if any(tag.startswith(prefix) for tag in tags):
                result.add(fixed)
                break

    return result


def chunkify(sequence: List[Any], chunk_size: int) -> List[List[Any]]:
    """Split a sequence of elements into fixed-size chunks."""
    assert len(sequence) >= chunk_size
    return [sequence[i: i + chunk_size] for i in range(0, len(sequence), chunk_size)]


def shrink(s: str, maxlen: int) -> str:
    """Shrink a string if its size exceeds `maxlen`"""
    assert maxlen > 0
    return s if len(s) <= maxlen else s[: maxlen - 3] + "..."


def log_error(logger: Logger, msg: str, e: Exception, extra=None):
    """Log critical errors with traceback in case of failure"""
    exc_info = type(e), e, e.__traceback__
    logger.exception(msg, exc_info=exc_info, extra=extra)


def LNP(s: str) -> str:
    """
    LNP = Longest Numeric Prefix

    ### Examples:
    >>> LNP("123ABC")
    123
    >>> LNP("2021E3. Digital Village")
    2021
    """
    return int("".join(itertools.takewhile(str.isdigit, s)))


T = TypeVar('T')

def enhanced_choices(arr: List[T], takes: int) -> List[T]:
    """
    Randomly choose elements in (approximately) equally-sized ranges.
    """
    result = []
    tots = len(arr)

    for i in range(takes):
        lf = i * tots // takes
        rg = min(tots, (i + 1) * tots // takes)
        result.append(arr[random.randrange(lf, rg)])

    return result

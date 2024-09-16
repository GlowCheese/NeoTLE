import random
import disnake
import itertools

from logging import Logger
from typing import TypeVar
from disnake.ext import commands

from constants import SHARD_ID

INF = int(2e9)
EM = "\N{EN SPACE}"
SlashInteraction = disnake.ApplicationCommandInteraction


intents = disnake.Intents.default()
intents.members = True
bot = commands.AutoShardedInteractionBot(
    intents=intents,
    shard_count=2,
    shard_ids=(SHARD_ID,)
)


PROBLEM_TAGS = (
    "2-sat;binary search;bitmasks;brute force;chinese remainder theorem;"
    "combinatorics;constructive algorithms;data structures;dfs and similar;"
    "divide and conquer;dp;dsu;expression parsing;fft;flows;games;geometry;"
    "graph matchings;graphs;greedy;hashing;implementation;interactive;math;"
    "matrices;meet-in-the-middle;number theory;probabilities;schedules;"
    "shortest paths;sortings;string suffix structures;strings;two pointers;"
    "trees;ternary search;*special".split(";")
)


def translate_tags(arr: list[str]) -> set[str]:
    result = set()
    if "string" in arr:
        result.add("strings")
        arr.remove("string")
    if "graph" in arr:
        result.add("graphs")
        arr.remove("graph")
    return set(
        fixed
        for fixed in PROBLEM_TAGS
        if any(any(tag.startswith(pre) for tag in fixed.split()) for pre in arr)
    )


def chunkify(sequence: list[any], chunk_size: int) -> list[list[any]]:
    return [sequence[i: i + chunk_size]
            for i in range(0, len(sequence), chunk_size)]


def shrink(s: str, maxlen: int) -> str:
    return s if len(s) <= maxlen else s[: maxlen - 3] + "..."


def log_error(logger: Logger, msg, exception, extra=None):
    exc_info = type(exception), exception, exception.__traceback__
    logger.exception(msg, exc_info=exc_info, extra=extra)


def LNP(s: str) -> str:
    """LNP = Longest Numeric Prefix"""
    return int("".join(itertools.takewhile(str.isdigit, s)))


T = TypeVar('T')

def enhanced_choices(arr: list[T], takes: int) -> list[T]:
    result = []
    tots = len(arr)

    for i in range(takes):
        lf = i * tots // takes
        rg = min(tots, (i + 1) * tots // takes)
        result.append(arr[random.randrange(lf, rg)])

    return result
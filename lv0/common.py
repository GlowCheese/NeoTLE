import itertools
from logging import Logger

EM = '\N{EN SPACE}'

CF_ALL_TAGS = \
    "2-sat;binary search;bitmasks;brute force;chinese remainder theorem;"\
    "combinatorics;constructive algorithms;data structures;dfs and similar;"\
    "divide and conquer;dp;dsu;expression parsing;fft;flows;games;geometry;"\
    "graph matchings;graphs;greedy;hashing;implementation;interactive;math;"\
    "matrices;meet-in-the-middle;number theory;probabilities;schedules;"\
    "shortest paths;sortings;string suffix structures;strings;two pointers;"\
    "trees;ternary search;*special".split(';')

def translate_tags(arr: list[str]) -> list[str]:
    result = set()
    if "string" in arr:
        result.add("strings")
        arr.remove("string")
    if "graph" in arr:
        result.add("graphs")
        arr.remove("graph")
    for tag in CF_ALL_TAGS:
        tmp = tag.split()
        for tag2 in arr:
            if any(t.startswith(tag2) for t in tmp):
                result.add(tag)
                break
    return list(result)

def make_from_dict(classname, json):
    field_vals = [json.get(field.name) for field in classname.__dataclass_fields__.values()]
    return classname(*field_vals) # helper function to convert a json to dictionary

def shrink(s: str, maxlen: int) -> str:
    return s if len(s) <= maxlen else s[:maxlen-3] + '...'

def log_error(logger: Logger, msg, exception, extra=None):
    exc_info = type(exception), exception, exception.__traceback__
    logger.exception(msg, exc_info=exc_info, extra=extra)

def LNP(s: str) -> str:
    """LNP = Longest Numeric Prefix"""
    return int(''.join(itertools.takewhile(str.isdigit, s)))
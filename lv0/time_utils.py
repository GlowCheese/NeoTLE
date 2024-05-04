import math
import time

from datetime import datetime

from .error_handler import InvalidArgument


def time_format(seconds):
    seconds = int(seconds)
    days, seconds = divmod(seconds, 86400)
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)
    return days, hours, minutes, seconds


def pretty_time_format(seconds, *, shorten=False,
                       significant=4, always_seconds=True):
    days, hours, minutes, seconds = time_format(seconds)
    timespec = [
        (days, 'day', 'days'),
        (hours, 'hour', 'hours'),
        (minutes, 'minute', 'minutes'),
    ]
    timeprint = [(cnt, singular, plural)
                 for cnt, singular, plural in timespec if cnt]
    if not timeprint or always_seconds:
        timeprint.append((seconds, 'second', 'seconds'))
    if significant > 0:
        timeprint = timeprint[:significant]

    def format_(triple):
        cnt, singular, plural = triple
        return f'{cnt}{singular[0]}' if shorten else f'{
            cnt} {singular if cnt == 1 else plural}'

    return ' '.join(map(format_, timeprint))


def days_ago(t):
    days = (time.time() - t) / (60 * 60 * 24)
    if days < 1:
        return 'today'
    if days < 2:
        return 'yesterday'
    return f'{math.floor(days)} days ago'


def parse_date(arg):
    if len(arg) == 8:
        fmt = '%d%m%Y'
    elif len(arg) == 6:
        fmt = '%m%Y'
    elif len(arg) == 4:
        fmt = '%Y'
    else:
        raise InvalidArgument(arg)

    try:
        return time.mktime(datetime.strptime(arg, fmt).timetuple())
    except ValueError:
        raise InvalidArgument(arg)

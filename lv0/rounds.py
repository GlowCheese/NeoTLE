import pytz
from pytz import tzinfo
import logging
import datetime as dt
from .time_utils import *

logger = logging.getLogger(__name__)


class ContestRound:
    def __init__(self, contest):
        self.name: str = contest['event']
        self.url: str = contest['href']
        self.id: int = int(self.url.split('/')[-1])
        self.start_time: dt.datetime = dt.datetime.strptime(
            contest['start'], '%Y-%m-%dT%H:%M:%S')
        self.duration: dt.timedelta = dt.timedelta(seconds=contest['duration'])
        self.website: str = contest['resource']
        self.website_id: int = contest['resource_id']

    def __str__(self):
        return (
            f"(ID = {self.id}, "
            f"Name = {self.name}, "
            f"Start_time = {self.start_time}, "
            f"Duration = {self.duration}, "
            f"URL = {self.url}, "
            f"Website = {self.website}, "
            f"Website_id = {self.website_id})"
        )

    def __repr__(self):
        return "Round - " + self.name
    
    def start_time_format(self, tz: tzinfo.DstTzInfo = None):
        start = self.start_time.replace(tzinfo=dt.timezone.utc).astimezone(tz)
        tz_abbr = tz.localize(dt.datetime.now()).tzname()
        return f'{start.strftime("%d %b %y, %H:%M")} ({tz_abbr})'

    def duration_format(self):
        days, hrs, mins, _ = time_format(self.duration.total_seconds())
        duration = f'{hrs}h {mins}m'
        return duration if days == 0 else f'{days}d {duration}'
    
    def description(self, max_duration_len: int = 0, tz: tzinfo.DstTzInfo = None):
        em = '\N{EN SPACE}'
        sq = '\N{WHITE SQUARE WITH UPPER RIGHT QUADRANT}'

        duration = self.duration_format()

        return (
            f'`{em}{self.start_time_format(tz)}{em}|'
            f'{em}{duration.rjust(max_duration_len, em)}{em}|'
            f'{em}`[`link {sq}`]({self.url} "Link to contest page")'
        )
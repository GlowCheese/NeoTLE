import pytz
import logging

from pytz import tzinfo
from datetime import timedelta, UTC
from datetime import datetime, timezone

from .common import EM
from .time_utils import pretty_time_format


utc = pytz.timezone('UTC')
logger = logging.getLogger(__name__)


class Round:
    def __init__(self, contest):
        self.name: str = contest['event']
        self.url: str = contest['href']
        self.id: str = self.url.split('/')[-1]
        self.startTime = utc.localize(
            datetime.strptime(contest['start'], '%Y-%m-%dT%H:%M:%S')
        )
        self.duration: timedelta = timedelta(seconds=contest['duration'])
        self.endTime: datetime = self.startTime + self.duration
        self.website: str = contest['resource']

    def __str__(self):
        return (
            f"(ID = {self.id}, "
            f"Name = {self.name}, "
            f"Start_time = {self.startTime}, "
            f"Duration = {self.duration}, "
            f"URL = {self.url}, "
            f"Website = {self.website}, "
        )

    def __repr__(self):
        return "Round - " + self.name

    def start_time_format(self, localtz: tzinfo.DstTzInfo = None):
        start = self.startTime.replace(tzinfo=timezone.utc).astimezone(localtz)
        tz_abbr = localtz.localize(datetime.now()).tzname()
        return f'{start.strftime("%d %b %y, %H:%M")} ({tz_abbr})'

    def duration_format(self):
        duration = self.duration.total_seconds()
        return pretty_time_format(duration, shorten=True, significant=2)

    def description(self, max_duration_len: int = 0,
                    localtz: tzinfo.DstTzInfo = None):

        duration = self.duration_format()
        sq = '\N{WHITE SQUARE WITH UPPER RIGHT QUADRANT}'
        return (
            f'`{EM}{self.start_time_format(localtz)}{EM}|'
            f'{EM}{duration:{EM}>{max_duration_len}}{EM}|'
            f'{EM}`[`link {sq}`]({self.url} "Link to contest page")'
        )

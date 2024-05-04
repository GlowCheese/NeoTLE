import logging

from pytz import tzinfo
from datetime import datetime
from datetime import timezone
from datetime import timedelta

from .time_utils import pretty_time_format

logger = logging.getLogger(__name__)


class ContestRound:
    def __init__(self, contest):
        self.name: str = contest['event']
        self.url: str = contest['href']
        self.id: str = self.url.split('/')[-1]
        self.startTime: datetime = datetime.strptime(
            contest['start'], '%Y-%m-%dT%H:%M:%S')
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
        em = '\N{EN SPACE}'
        sq = '\N{WHITE SQUARE WITH UPPER RIGHT QUADRANT}'

        duration = self.duration_format()

        return (
            f'`{em}{self.start_time_format(localtz)}{em}|'
            f'{em}{duration.rjust(max_duration_len, em)}{em}|'
            f'{em}`[`link {sq}`]({self.url} "Link to contest page")'
        )

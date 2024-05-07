import pytz
import aiohttp
import asyncio

from datetime import datetime
from bs4 import BeautifulSoup

from lv0.rounds import ContestRound


def make_contest(soup):
    base = "https://oj.vnoi.info"
    
    time = soup.find("div", {"class": "time time-left"}).text
    time = time.split("Thời gian làm bài:")

    if '-' in time[0]:
        time[0] = time[0].split('-')[0]
        time[1] = time[1].split('(')[0]
    start = datetime.strptime(time[0].strip(), "%d Tháng %m, %Y, %H:%M")
    start = pytz.timezone("Asia/Ho_Chi_Minh").localize(start)

    if 'ngày' in time[1]:
        duration = 24 * 3600 * int(time[1].strip().split('ngày')[0])
    else:
        duration = datetime.strptime(time[1].strip(), "%H giờ, %M phút")
        duration = 3600 * duration.hour + 60 * duration.minute

    return {
        "duration": duration,
        "resource": "oj.vnoi.info",
        "event": soup.find("a", {"class": "contest-list-title"}).text,
        "start": start.astimezone(pytz.utc).strftime("%Y-%m-%dT%H:%M:%S"),
        "href": base + soup.find("a", {"class": "contest-list-title"})["href"],
    }


async def query():
    url = "https://oj.vnoi.info/contests"
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as resp:
            assert resp.status == 200

            html = await resp.text()
            soup = BeautifulSoup(html, "html.parser")
            contests_html = soup.find_all(
                name="div",
                attrs={"class": "contest-block"}
            )

            contests = []
            for contest in contests_html:
                contests.append(make_contest(contest))

            return contests

import pytz
import time
import random
import asyncio
import logging
import disnake

from pytz import tzinfo
from disnake.ext import commands
from datetime import UTC, datetime
from collections import defaultdict

from database import reminder
from api import dc_api, cf_dat, clist_api
from cfobjs import Contest, RanklistRow, Party

from lv0.rounds import ContestRound
from lv0.time_utils import pretty_time_format
from lv0.common import chunkify, EM, log_error, shrink
from lv0.embeds_etc import embed_random, embed_success
from lv0.error_handler import OrdinaryWarning, OrdinaryError

from lv1.subfilter import SubFilter
from lv1.paginator import paginate, tableblock
from lv1.wrapper import is_administrator, no_dm_channel


logger = logging.getLogger(__name__)


_CONTESTS_PER_PAGE = 5
_CONTEST_REFRESH_PERIOD = 20 * 60  # seconds


class NoReminderSet(OrdinaryWarning):
    def __init__(self) -> None:
        super().__init__(
            "Contest reminder has not been set in this server.\n"
            "Set a contest reminder by using `/remind create`."
        )


def _contests_embed_fields(
        contests: list[ContestRound], localtz: tzinfo.DstTzInfo):
    max_duration_len = max(len(x.duration_format()) for x in contests)
    return [
        (contest.name, desc) for contest in contests
        for desc in [contest.description(max_duration_len, localtz)]
    ]


class Remind:
    bot: commands.AutoShardedInteractionBot = None
    task_map: dict[int, list[asyncio.Task]] = defaultdict(list)
    start_time_map: dict[int, list[ContestRound]] = defaultdict(list)

    @staticmethod
    def initialize(bot: commands.AutoShardedInteractionBot):
        Remind.bot = bot
        asyncio.create_task(Remind._update_task())

    @staticmethod
    async def _update_task():
        Remind.start_time_map.clear()
        for contest in clist_api.future(["codeforces.com"]):
            start_time = time.mktime(contest.startTime.timetuple())
            Remind.start_time_map[start_time].append(contest)
        Remind._reschedule_all_tasks()

        logger.info("Reminder tasks updated.")
        await asyncio.sleep(_CONTEST_REFRESH_PERIOD)
        asyncio.create_task(Remind._update_task())

    @staticmethod
    def _reschedule_all_tasks():
        for guild in Remind.bot.guilds:
            try:
                Remind._reschedule_tasks(guild.id)
            except BaseException:
                pass

    @staticmethod
    def _reschedule_tasks(guild_id: int):
        for task in Remind.task_map[guild_id]:
            task.cancel()
        Remind.task_map[guild_id].clear()
        if not Remind.start_time_map:
            return

        settings = reminder.get(guild_id)
        if settings is None:
            return
        guild = Remind.bot.get_guild(guild_id)

        before = settings['before']
        role = guild.get_role(settings['role_id'])
        channel = guild.get_channel(settings['channel_id'])
        localtz = pytz.timezone(settings['timezone'])

        for start_time, contests in Remind.start_time_map.items():
            if not contests:
                continue
            before_secs = 60 * before
            task = asyncio.create_task(
                Remind._send_reminder(
                    channel, role, contests,
                    before_secs, start_time, localtz
                )
            )
            Remind.task_map[guild_id].append(task)

    @staticmethod
    async def _send_reminder(
        channel: disnake.TextChannel,
        role: disnake.Role,
        contests: ContestRound,
        before_secs: int,
        start_time: int,
        localtz: tzinfo.DstTzInfo
    ):
        send_time = start_time - before_secs
        delay = send_time - datetime.now(UTC).timestamp()

        if delay <= 0:
            return
        await asyncio.sleep(delay)

        desc = f'About to start <t:{int(start_time)}:R>!'
        embed = embed_random(description=desc)
        contests = _contests_embed_fields(contests, localtz)
        for name, value in contests:
            embed.add_field(name, value)

        message = await channel.send(embed=embed)
        if role:
            await message.edit(role.mention)


class Reminder(commands.Cog,
               description="Follow upcoming CP contests with our contest reminders"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_ready(self):
        Remind.initialize(self.bot)

    @staticmethod
    def _make_contest_pages(contests, localtz: tzinfo.DstTzInfo):
        pages = []
        chunks = chunkify(contests, _CONTESTS_PER_PAGE)
        for chunk in chunks:
            embed = embed_random()
            contests = _contests_embed_fields(chunk, localtz)
            for name, value in contests:
                embed.add_field(name, value, inline=False)
            pages.append(embed)

        return pages

    async def _send_contest_list(self, inter: disnake.ApplicationCommandInteraction,
                                 contests, *, title, empty_msg):
        if contests is None:
            raise OrdinaryWarning('Contest list not present')
        if len(contests) == 0:
            raise OrdinaryWarning(empty_msg)

        try:
            zone = reminder.get(inter.guild.id)["timezone"]
        except BaseException:
            zone = 'UTC'

        await inter.edit_original_response(title)
        pages = self._make_contest_pages(contests, pytz.timezone(zone))
        await paginate(inter.author.id, await inter.original_response(), pages)

    async def _verify_reminder_settings(
            self, inter, channel: disnake.TextChannel, role):
        err = None
        if role and not role.mentionable:
            err = f"Role `{role.name}` must be mentionable."
        if channel.type not in [
                disnake.ChannelType.text, disnake.ChannelType.news]:
            err = f"Channel `{channel.name}` is not a text channel."
        if not channel.permissions_for(inter.guild.me).send_messages:
            err = (
                "`Send Messages` permission is required\n"
                "to send contest reminders in this channel!"
            )
        if not channel.permissions_for(inter.guild.me).view_channel:
            err = (
                "`View Channel` permission is required\n"
                "to send contest reminders in this channel!"
            )
        if not channel.permissions_for(inter.guild.me).embed_links:
            err = (
                "`Embed Links` permission is required\n"
                "to send contest reminders in this channel!"
            )

        if err:
            raise OrdinaryWarning(err)

    @commands.slash_command(description='Commands for contest reminders')
    async def remind(self, inter):
        pass

    @remind.sub_command(description='Set contest reminder in a specified channel')
    @is_administrator
    async def create(
        self,
        inter: disnake.ApplicationCommandInteraction,
        channel: disnake.TextChannel = None,
        role: disnake.Role = None,
        before: commands.Range[int, 0, ...] = None
    ):
        """
        Parameters
        ----------
        channel: Channel to send the reminder
        role: Role to be mentioned in a reminder
        before: Time before contest to send reminder (in minutes)
        """

        await inter.response.defer(ephemeral=True)

        role_id = role.id if role else None
        channel_id = channel.id if channel else None

        if settings := reminder.get(inter.guild.id):
            if not before:
                before = settings['before']
            if not role_id:
                role_id = settings['role_id']
            if not channel_id:
                channel_id = settings['channel_id']

        if not channel_id:
            channel_id = inter.channel.id

        role = inter.guild.get_role(role_id)
        channel = inter.guild.get_channel(channel_id)
        await self._verify_reminder_settings(inter, channel, role)
        reminder.set(inter.guild.id, channel_id, role_id, before or 300)

        await inter.edit_original_response(
            embed=embed_success(description=(
                "Contest reminder has successfully been created!\n"
                "Type `/remind settings` to show current settings."
            ))
        )

        Remind._reschedule_tasks(inter.guild.id)

    @remind.sub_command(description='Show reminder settings')
    @is_administrator
    async def settings(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()

        settings = reminder.get(inter.guild.id)
        if not settings:
            raise NoReminderSet()

        channel = inter.guild.get_channel(settings['channel_id'])
        role = inter.guild.get_role(settings['role_id'])
        before, localtz = settings['before'], settings['timezone']

        embed = embed_success(
            title='Current reminder settings',
            description='Type `/remind create` to change these settings.'
        )
        embed.add_field('Channel', channel.mention, inline=False)
        embed.add_field(
            'Role',
            role.mention if role else 'Not set',
            inline=False)
        embed.add_field(
            'Before',
            f'`{before} mins` before starts',
            inline=False)
        embed.add_field('Timezone', f'`{localtz}`', inline=False)
        await inter.edit_original_response('', embed=embed)

    @remind.sub_command(description='Clear all reminder settings')
    @is_administrator
    async def disable(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()

        reminder.remove(inter.guild.id)
        await inter.send(embed=embed_success(description=(
            f"**ℹ️{EM}|{EM}**Contest reminder "
            "has been disabled for this server."
        )))
        Remind._reschedule_tasks(inter.guild.id)

    @remind.sub_command(description="Set the server\'s timezone")
    @is_administrator
    async def timezone(
            self, inter: disnake.ApplicationCommandInteraction, timezone: str = None):
        """
        Parameters
        ----------
        timezone: Your local area's timezone (leave blank for instructions)
        """

        if timezone in pytz.all_timezones:
            await inter.response.defer()
            if not reminder.get(inter.guild.id):
                raise NoReminderSet()

            reminder.update_timezone(inter.guild.id, timezone)
            await inter.edit_original_response(
                embed=embed_success(description=(
                    f'**ℹ️{EM}|{EM}**Succesfully set the server timezone to `{timezone}`'
                ))
            )

        else:
            desc = 'The given timezone is invalid\n'
            desc += 'All valid timezones can be found [here](https://pastes.io/raw/x14fms3z0o)\n\n'
            desc += 'Examples of valid timezones:\n'
            desc += '```\n' + \
                '\n'.join(random.sample(pytz.all_timezones, 5)) + '\n```'
            raise OrdinaryWarning(desc)

    @commands.slash_command(description='Commands for listing contests')
    async def clist(self, inter: disnake.ApplicationCommandInteraction):
        pass

    @clist.sub_command(description='List future contests')
    async def future(
        self, inter: disnake.ApplicationCommandInteraction,
        resource: commands.option_enum(
            clist_api.SUPPORTED_RESOURCES) = "codeforces.com"  # type: ignore
    ):
        """List future contests."""
        await inter.response.defer()

        contests = clist_api.future([resource])
        await self._send_contest_list(
            inter, contests, title='Future contests',
            empty_msg='No future contests scheduled')

    @clist.sub_command(description='List active contests')
    async def active(
        self, inter: disnake.ApplicationCommandInteraction,
        resource: commands.option_enum(
            clist_api.SUPPORTED_RESOURCES) = "codeforces.com"  # type: ignore
    ):
        """List active contests."""
        await inter.response.defer()

        contests = clist_api.active([resource])
        await self._send_contest_list(
            inter, contests, title='Active contests',
            empty_msg='No contests currently active')

    @clist.sub_command(description='List recent finished contests')
    async def finished(
        self, inter: disnake.ApplicationCommandInteraction,
        resource: commands.option_enum(
            clist_api.SUPPORTED_RESOURCES) = "codeforces.com"  # type: ignore
    ):
        """List recently concluded contests."""
        await inter.response.defer()

        contests = clist_api.finished([resource])
        await self._send_contest_list(
            inter, contests, title='Recently finished contests',
            empty_msg='No finished contests found')

    @commands.slash_command(description="Show ranklist for given contest")
    @no_dm_channel
    async def ranklist(
        self, inter: disnake.ApplicationCommandInteraction,
        contest_id: commands.Range[int, 1, ...] = None,
        handles: str = "", server: bool = True
    ):
        """
        Parameters
        ----------
        contest_id: Contest's ID (or ongoing contest if blank)
        handles: Handles to show their ranks (separated by spaces)
        server: True/False (default is True)
        """
        await inter.response.defer()

        filt = SubFilter()
        filt.handles = handles.split()
        if server:
            for _, cf in await dc_api.from_guild(inter.guild):
                filt.handles.append(cf.handle)
            if not filt.handles:
                raise OrdinaryWarning(
                    "No member of this server has "
                    "participated in this contest."
                )

        if contest_id:
            ranklist = await cf_dat.ranklist.info(contest_id)
        else:
            try:
                ranklist = await cf_dat.ranklist.top()
                contest_id = ranklist.contest.id
            except Exception as e:
                log_error(logger, "ranklist", e)
                raise OrdinaryError("No ongoing contest found.")

        now = time.time()
        contest = ranklist.contest

        # -----------------------#
        # create embed number 1 #
        # -----------------------#

        embed = embed_random(title=contest.name, url=contest.url)
        phase = contest.phase.name.capitalize().replace('_', ' ')
        embed.add_field('Phase', value=phase)
        if ranklist.is_rated:
            embed.add_field('Deltas', ranklist.deltas_status)

        if contest.phase == Contest.Phase.CODING:
            when = f'Started <t:{contest.startTime}:R>'
            remaining = pretty_time_format(
                contest.remainingTime,
                always_seconds=False
            )
            when += f'{EM}|{EM}`{remaining}` left'
            embed.add_field('Tick tock', when, inline=False)
        else:
            when = f'Ended <t:{contest.endTime}:R>{EM}|{EM}'
            duration = pretty_time_format(
                contest.duration,
                always_seconds=False
            )
            when += f'Lasted for `{duration}`'
            embed.add_field("When", when, inline=False)

        # -----------------------#
        # create embed number 2 #
        # -----------------------#

        standings = ranklist.rows_by_id
        if filt.handles:
            standings = {
                handle: ranklist.get_standing_row(handle)
                for handle in filt.handles if handle in standings
            }
        standings = [row for row in standings.values()][:100]
        standings.sort(key=lambda row: row.rank)

        if not standings:
            desc = "None of the provided handles are present in this ranklist."
            raise OrdinaryWarning(desc)

        deltas = None
        if ranklist.is_rated:
            deltas = [
                ranklist.get_delta(handle)
                for row in standings
                if (handle := row.party.members[0])
            ]

        indices = [problem.index for problem in ranklist.problems]
        pages = self._make_standings_pages(contest, indices, standings, deltas)
        cache_age = pretty_time_format(
            now - ranklist.cache_time,
            shorten=True, significant=1
        )
        for embed_ in pages:
            embed_.set_footer(
                icon_url=self.bot.user.display_avatar,
                text=f"Fetched {cache_age} ago"
            )
        await paginate(inter.author.id, await inter.original_response(), pages, [embed])

    def _make_standings_pages(
            self, contest: Contest, indices: list[str], standings: list[RanklistRow], deltas=None):
        standings_chunks = chunkify(standings, 10)
        deltas_chunks = [None] * len(standings_chunks)

        if contest.type == Contest.Type.ICPC:
            header_style = "><^^" + "^" * len(indices)
            body_style = "><>>" + "^" * len(indices)
            header = ['#', 'Handle', '=', '-'] + indices
        else:
            header_style = "><^" + "^" * len(indices)
            body_style = "><>" + ">" * len(indices)
            header = ['#', 'Handle', '='] + indices
        if deltas:
            header_style += "^"
            body_style += ">"
            header += ['\N{INCREMENT}']
            deltas_chunks = chunkify(deltas, 10)

        def maybe_int(x):
            return x if contest.type == Contest.Type.IOI else int(x)

        pages: list[disnake.Embed] = []
        for standings, deltas in zip(standings_chunks, deltas_chunks):
            matrix = []
            for i, row in enumerate(standings):
                handle = shrink(row.party.members[0], 12)
                virtual = '#' if row.party.type == Party.Type.VIRTUAL else ''

                tokens = [row.rank, handle + ':' + virtual]
                tokens.append(maybe_int(row.points))
                if contest.type == Contest.Type.ICPC:
                    tokens.append(row.penalty)

                for problem_result in row.results:
                    if contest.type != Contest.Type.ICPC:
                        score = ''
                        if problem_result.points:
                            score = maybe_int(problem_result.points)
                    else:
                        score = '+' if problem_result.points else ''
                        if problem_result.rejected:
                            penalty = str(problem_result.rejected)
                            if problem_result.points:
                                score += penalty
                            else:
                                score = '-' + penalty
                    tokens.append(score)

                if deltas:
                    tokens.append(
                        '' if deltas[i] is None else f'{
                            deltas[i]:+}')
                matrix.append(tokens)

            content = tableblock(header, matrix, header_style, body_style)
            pages.append(embed_random(description=content))

        return pages


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Reminder(bot))
